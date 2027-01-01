"""Archive de reprise d'un dossier et restauration de contrôle dans un dossier neuf.

L'archive ne contient que ce que son auteur voit : ni pièce réservée ou restreinte à d'autres, ni ce qui en dérive, ni leur titre, leur nom
ou leur empreinte ; seul leur nombre est déclaré. Elle n'emporte ni compte, ni mot de passe, ni session, ni clé, ni table de correspondance
des identités. La sauvegarde intégrale de l'installation est celle de la ligne de commande.

Une archive reçue est une donnée non fiable : chaque identifiant est remplacé, chaque contenu validé, et rien ne peut viser un autre dossier.
Les textes sont relus sur les originaux quand c'est possible. Les décisions, elles, ne se vérifient pas : elles entrent sous l'origine « import ».
"""
from __future__ import annotations

import datetime as dt
import decimal
import hashlib
import io
import json
import re
import shutil
import uuid
import zipfile
import zlib
import zoneinfo
from collections.abc import Callable
from typing import BinaryIO

from pydantic import ValidationError
from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, Integer, Numeric, String, Text, Uuid, insert, select, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import SQLAlchemyError

from backend.config import config
from backend.domain import comptes, objets, pistes
from backend.domain.contexte import Ctx
from backend.domain.erreurs import ErreurMetier, Invalide
from backend.domain.politiques import Politiques
from backend.modules import cadre
from backend.reports import recus
from backend.storage import depot, fichiers
from backend.storage.base import Base
from backend.storage.models import MENTIONS, Case, CaseMember, Contenu, Objet, Revision, Source, User

FORMAT = "coldcase-dossier/1"
ANCIENS_SCHEMAS = {"0001", "0002", "0003", "0004"}   # lisibles : 0002 ajoute des colonnes facultatives et des liens recalculables, 0003 ne touche pas aux dossiers, 0004 n'ajoute qu'une origine et une table jamais exportée, 0005 l'espace provisoire, absent des anciennes
EXCLUES = {"users", "sessions", "parametres", "idempotences", "audit", "correspondances_identites", "termes_examines", "case_members"}
# Tables sans case_id : rattachées par leur parent.
PARENTS = {"revisions": ("objet_id", "objets"), "taches_dependances": ("tache_id", "taches"), "tentatives": ("tache_id", "taches")}
MAX = 4 * 1024**3
MAX_DONNEES = 256 * 1024**2


def _tables():
    """Tables d'un dossier. L'évaluation à l'aveugle est tenue à part : ses scellés n'entrent dans aucune archive."""
    return [t for t in Base.metadata.sorted_tables if t.name not in EXCLUES and not t.name.startswith("evaluation_")]


def _valeur(v):
    if isinstance(v, (uuid.UUID, dt.datetime, dt.date, decimal.Decimal)):
        return str(v) if not isinstance(v, (dt.datetime, dt.date)) else v.isoformat()
    return v


def _lignes(ctx: Ctx) -> dict[str, list[dict]]:
    res: dict[str, list[dict]] = {}
    for t in _tables():
        cols = [c for c in t.columns if c.computed is None]
        q = select(*cols)
        if t.name == "cases":
            q = q.where(t.c.id == ctx.case.id)
        elif "case_id" in t.c:
            q = q.where(t.c.case_id == ctx.case.id)
        elif t.name in PARENTS:
            col, parent = PARENTS[t.name]
            p = Base.metadata.tables[parent]
            q = q.where(t.c[col].in_(select(p.c.id).where(p.c.case_id == ctx.case.id)))
        else:
            raise RuntimeError(f"Table {t.name} non prévue par la sauvegarde")
        res[t.name] = [{k: _valeur(v) for k, v in r._mapping.items()} for r in ctx.db.execute(q)]
    return res


def _comptes_de(t) -> list[str]:
    return [c.name for c in t.columns if any(fk.column.table.name == "users" for fk in c.foreign_keys)]


def _restreindre(ctx: Ctx, tables: dict[str, list[dict]]) -> dict[str, int]:
    """Retire de `tables` ce que l'auteur ne voit pas et rend le nombre de lignes écartées par registre."""
    from backend.agents import revue
    avant = {k: len(ls) for k, ls in tables.items()}
    vis = {str(i) for i in depot.sources_visibles(ctx)}
    masquees = {(str(i), rev) for i, rev in depot.revisions_masquees(ctx)}
    caches = depot.codes_masques(ctx) | revue.caches(ctx) | {r["code"] for r in tables["reserves"] if r["source_id"] not in vis}
    nomme = lambda v: depot.nomme_masque(v, caches)  # noqa: E731

    def garder(nom, test):
        tables[nom] = [x for x in tables[nom] if test(x)]
        return {x.get("id") for x in tables[nom]}

    garder("sources", lambda s: s["id"] in vis)
    for s in tables["sources"]:
        for c in ("parent_id", "precedente_id"):
            s[c] = s[c] if s[c] in vis else None
    employes = {s["contenu_id"] for s in tables["sources"]}
    garder("contenus", lambda c: c["id"] in employes)
    for nom in ("acquisitions", "reserves", "unites", "extraits", "couvertures"):
        garder(nom, lambda x: x["source_id"] in vis)
    garder("expositions", lambda x: (x["source_id"] is None or x["source_id"] in vis) and x["objet"] not in caches)
    os = garder("objets", lambda o: (o["id"], o["rev"]) not in masquees)
    for o in tables["objets"]:
        if nomme(o["motif_reexamen"]):
            o["motif_reexamen"] = "Un élément dont il dépend a changé."
    garder("revisions", lambda r: r["objet_id"] in os and (r["objet_id"], r["rev"]) not in masquees)
    garder("liens", lambda x: x["objet_id"] in os and (x["objet_id"], x["objet_rev"]) not in masquees and (x["cible_objet"] in os or x["cible_source"] in vis))
    for m in tables["operations_methode"]:
        m["sorties"] = [x for x in m["sorties"] if x.split("#")[0] not in caches]
        m["motif"] = "" if nomme(m["motif"]) else m["motif"]
        if (not m["sorties"] and m["etat"] == "realisee") or (not m["motif"] and m["etat"] == "sans_objet"):
            m["etat"] = "a_traiter"
    for x in tables["executions"]:
        if isinstance((x["plan"].get("perimetre") or {}).get("sources"), list):
            x["plan"]["perimetre"]["sources"] = [s for s in x["plan"]["perimetre"]["sources"] if s not in caches]
    runs = garder("executions", lambda x: not nomme(x["plan"]))
    ts = garder("taches", lambda t: t["run_id"] in runs and not nomme([t["lot"], t["parametres"], t["resultat"], t["motif"]]))
    garder("taches_dependances", lambda d: d["tache_id"] in ts and d["parent_id"] in ts)
    garder("tentatives", lambda x: x["tache_id"] in ts)
    garder("manifestes", lambda x: x["tache_id"] in ts and not nomme([x["fragments"], x["requete"]]))
    ps = garder("propositions", lambda p: p["code"] not in caches and (p["tache_id"] is None or p["tache_id"] in ts) and not nomme([p["contenu"], p["entree"], p["erreurs"], p["motif_revue"]]))
    garder("provisoires", lambda x: x["proposition_id"] in ps and not nomme(x["contenu"]))
    for p in tables["propositions"]:
        if p["etat"] == "brouillon" and p["contenu"].get("releves"):   # lecture scellée (M43) : personne ne la voit avant l'autre dépôt
            p["contenu"]["releves"] = []
        p["remplace"] = p["remplace"] if p["remplace"] in ps else None
    garder("evenements", lambda e: (e["run_id"] is None or e["run_id"] in runs) and not nomme(e["donnees"]))
    return {k: n for k in avant if (n := avant[k] - len(tables[k]))}


def sauvegarder(ctx: Ctx, flux: BinaryIO) -> dict:
    """Instantané cohérent de ce que l'auteur voit : le verrou du dossier est tenu pendant la lecture."""
    depot.verrouiller(ctx.db, ctx.case)
    from alembic.migration import MigrationContext
    schema = MigrationContext.configure(ctx.db.connection()).get_current_revision()
    tables = _lignes(ctx)
    ecartees = _restreindre(ctx, tables)
    chemins = {c["id"]: c["chemin"] for c in tables["contenus"]}
    for c in tables["contenus"]:
        c["chemin"] = ""   # l'emplacement dans ce stockage ne regarde personne
    for r in tables["revisions"]:
        r["donnees"] = {k: x for k, x in r["donnees"].items() if k not in ("chemin", "manifeste")}
    ids = {x[c] for t in _tables() for c in _comptes_de(t) for x in tables[t.name] if x[c]}
    noms = {str(u.id): u.nom for u in ctx.db.scalars(select(User).where(User.id.in_(ids)))}
    man = {"format": FORMAT, "schema": schema, "cree_le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "code": ctx.case.code, "revision": ctx.case.revision, "auteurs": noms,
           "exclusions": {"pieces": ecartees.get("sources", 0), "elements": ecartees.get("objets", 0), "portee": "Ce que l'auteur de l'archive ne voit pas n'y figure pas."}, "fichiers": []}
    codes = {}
    for s in tables["sources"]:
        codes.setdefault(s["contenu_id"], s["code"])
    with zipfile.ZipFile(flux, "w", zipfile.ZIP_DEFLATED) as z:
        brut = json.dumps(tables, ensure_ascii=False).encode()
        if len(brut) > MAX_DONNEES:
            raise Invalide("Ce dossier dépasse la taille d'une archive de reprise. Employez la sauvegarde intégrale de l'installation.")
        z.writestr("donnees.json", brut)
        man["fichiers"].append({"nom": "donnees.json", "taille": len(brut), "sha256": hashlib.sha256(brut).hexdigest()})
        for c in tables["contenus"]:
            nom = f"originaux/{c['id']}"
            e = {"nom": nom, "taille": c["taille"], "sha256": c["sha256"], "piece": codes.get(c["id"])}
            try:
                z.write(fichiers.ouvrir(chemins[c["id"]]), nom)
            except (ErreurMetier, OSError):   # une pièce manquante se signale, elle n'interrompt pas la sauvegarde
                e["absent"] = True
            man["fichiers"].append(e)
        man["nombres"] = {k: len(v) for k, v in tables.items() if v}
        man["complete"] = not any(f.get("absent") for f in man["fichiers"])
        z.writestr("manifeste.json", json.dumps(man, ensure_ascii=False, indent=1))
    return man


_ZIP = (zipfile.BadZipFile, zlib.error, KeyError, ValueError, RuntimeError, NotImplementedError, EOFError, OSError, RecursionError)


def _manifeste(man) -> dict:
    """Forme exacte attendue ; tout le reste est refusé avant usage."""
    def est(v, t):
        return isinstance(v, t) and not (t is int and isinstance(v, bool))
    if not est(man, dict) or man.get("format") != FORMAT:
        raise Invalide("Format d'archive inconnu.")
    fs = man.get("fichiers")
    bon = est(fs, list) and bool(fs) and all(est(f, dict) and est(f.get("nom"), str) and est(f.get("taille"), int) and est(f.get("sha256"), str) and est(f.get("piece"), (str, type(None))) for f in fs)
    bon = bon and all(est(man.get(k), t) for k, t in (("schema", str), ("code", str), ("revision", int), ("cree_le", str), ("nombres", dict))) and re.fullmatch(r"[\w-]{1,48}", man["code"])
    bon = bon and est(man.get("auteurs", {}), dict) and all(est(x, str) for x in man.get("auteurs", {}).values())
    if not bon or "donnees.json" not in {f["nom"] for f in fs}:
        raise Invalide("Le manifeste de l'archive est incomplet ou mal formé.")
    return man


def controler(flux: BinaryIO) -> dict:
    """Compare l'archive à son manifeste, sans rien écrire."""
    try:
        z = zipfile.ZipFile(flux)
        if sum(i.file_size for i in z.infolist()) > MAX or z.getinfo("manifeste.json").file_size > 64 * 1024**2:
            raise Invalide("Archive trop volumineuse.")
        man = json.loads(z.read("manifeste.json"))
    except _ZIP:
        raise Invalide("Archive de reprise illisible.") from None
    man = _manifeste(man)
    noms, manquants, alteres = set(z.namelist()), [], []
    for f in man["fichiers"]:
        ident = f.get("piece") or f["nom"]
        if f["nom"] not in noms:
            manquants.append(ident)
            continue
        h, n = hashlib.sha256(), 0
        try:
            with z.open(f["nom"]) as x:
                while b := x.read(1 << 20):
                    h.update(b)
                    n += len(b)
        except _ZIP:
            n = -1
        if h.hexdigest() != f["sha256"] or n != f["taille"]:
            alteres.append(ident)
    intrus = sorted(noms - {f["nom"] for f in man["fichiers"]} - {"manifeste.json"})
    return {"manifeste": man, "manquants": sorted(manquants), "alteres": sorted(alteres), "intrus": intrus, "complete": not (manquants or alteres or intrus)}


# --- Validation d'une archive reçue ----------------------------------------------------------------

LIBRES = {"ENT", "HOR", "SCENE", "MEDIA", "OBJ", "ENTR", "CORPUS", "VAR", "CONF", "CONCL", "JR", "J", "CALC", "MOD", "EXP", "LOT", "AUT"}
CLES = {"J": {"objet", "avant", "apres", "motif", "consequences", "decision"}, "CALC": {"moteur", "parametres", "resultat", "empreinte"}, "LOT": {"lignes", "nombres"}, "EXP": {"genre", "ext", "sha256"},
        "AUT": {"destinataire", "refs"}}
ETATS = {**objets.ETATS, "PISTE": ("a_verifier", "a_revoir", *pistes.TRANSITIONS.values())}
REPRISE = "Décision reprise d'une archive, non vérifiable ici."
HORS_BASE = {"jeton": None, "remplace": "propositions", "run_id": "executions"}   # identifiants sans clé étrangère en base


def _refus(quoi: str) -> Invalide:
    return Invalide(f"Archive refusée : {quoi}.")


def _ids(tables: dict) -> dict[str, dict[str, uuid.UUID]]:
    """Ancien identifiant vers nouveau, table par table. Un identifiant absent de sa table sera refusé, jamais recopié."""
    res: dict[str, dict[str, uuid.UUID]] = {}
    for nom, ls in tables.items():
        if not isinstance(ls, list) or not all(isinstance(x, dict) for x in ls):
            raise _refus(f"table {nom} mal formée")
        res[nom] = {}
        if "id" not in Base.metadata.tables[nom].c or nom == "evenements":
            continue
        for x in ls:
            try:
                cle = str(uuid.UUID(x["id"]))
            except (KeyError, ValueError, TypeError, AttributeError):
                raise _refus(f"identifiant illisible dans {nom}") from None
            if cle != x["id"] or cle in res[nom]:
                raise _refus(f"identifiant répété ou non canonique dans {nom}")
            res[nom][cle] = uuid.uuid4()
    return res


def _traduire(t, col, v, nouveau: dict, cid: uuid.UUID):
    """Une valeur de l'archive vers sa valeur en base, selon le type de la colonne."""
    lieu = f"{t.name}.{col.name}"
    if col.name == "case_id":
        if v not in nouveau["cases"]:
            raise _refus(f"{lieu} vise un autre dossier")
        return cid
    if v is None:
        return None
    if isinstance(col.type, Uuid):   # le type générique : une colonne sans clé étrangère n'a pas celui de PostgreSQL
        fk = next((f.column.table.name for f in col.foreign_keys), None)
        cible = t.name if col.name == "id" else fk or HORS_BASE.get(col.name, "")
        if cible is None:
            return uuid.uuid4()   # jeton de bail : sans objet dans une copie
        if not isinstance(v, str) or v not in nouveau.get(cible, {}):
            raise _refus(f"{lieu} porte un identifiant inconnu")
        return nouveau[cible][v]
    attendu = {JSONB: (dict, list), Boolean: bool, Integer: int, BigInteger: int, Float: (int, float), Numeric: (str, int, float), String: str, Text: str, DateTime: str, Date: str}
    genre = next((g for k, g in attendu.items() if isinstance(col.type, k)), None)
    if genre is None or not isinstance(v, genre) or (isinstance(v, bool) and genre is not bool):
        raise _refus(f"{lieu} n'a pas le type attendu")
    if isinstance(v, str) and (len(v) > (getattr(col.type, "length", None) or len(v)) or "\x00" in v):
        raise _refus(f"{lieu} dépasse la longueur permise ou contient un caractère interdit")
    try:
        if isinstance(col.type, DateTime):
            return dt.datetime.fromisoformat(v)
        if isinstance(col.type, Date):
            return dt.date.fromisoformat(v)
        if isinstance(col.type, Numeric) and not isinstance(col.type, Float):
            d = decimal.Decimal(str(v))
            if not d.is_finite():
                raise ValueError
            return d
    except (ValueError, decimal.InvalidOperation):
        raise _refus(f"{lieu} est illisible") from None
    return v


def _valider_objets(tables: dict) -> None:
    """Catégories, codes, états et contenus : ce que l'application aurait refusé d'écrire ne rentre pas par une archive."""
    os = {o["id"]: o for o in tables["objets"]}
    courantes = set()
    for r in tables["revisions"]:
        o = os.get(r.get("objet_id"))
        if o is None:
            raise _refus("révision sans objet")
        cat, code, etat, d = o.get("categorie"), o.get("code"), r.get("etat"), r.get("donnees")
        if not isinstance(code, str) or not isinstance(cat, str) or (cat not in objets.MODELES and cat not in LIBRES):
            raise _refus("catégorie d'élément inconnue")
        if not re.fullmatch(r"[MX]\d\d-\d+" if cat == "MOD" else r"[A-Z]{1,8}\d{1,9}", code) or re.fullmatch(r"[SR]\d+", code):
            raise _refus(f"code inattendu en {cat}")
        permis = ETATS.get(cat)
        for e in (etat, o.get("etat")):
            if not isinstance(e, str) or (e not in permis if permis else not re.fullmatch(r"[a-z_]{3,30}", e)):
                raise _refus(f"état inconnu pour {code}")
        if not isinstance(d, dict) or not CLES.get(cat, set()) <= set(d):
            raise _refus(f"contenu mal formé pour {code}")
        try:
            objets.valider(cat, d)
        except ValidationError:
            raise _refus(f"contenu invalide pour {code}") from None
        if r.get("rev") == o.get("rev"):
            if etat != o["etat"]:
                raise _refus(f"état incohérent pour {code}")
            courantes.add(o["id"])
        if cat == "MOD":
            _valider_fiche(o, d, r.get("rev") == o.get("rev"))
    if sans := [o.get("code") for i, o in os.items() if i not in courantes]:
        raise _refus(f"{sans[0]} n'a pas de révision courante")


def _valider_fiche(o: dict, d: dict, courante: bool) -> None:
    code, sections = o["code"], d.get("sections")
    connues = cadre._toutes_operations()
    bon = o.get("module") == code[:3] and isinstance(sections, dict) and all(
        f"{code[:3]}.{k}" in connues and isinstance(s, dict) and isinstance(s.get("entree"), dict) and isinstance(s.get("sortie"), dict) and s.get("etat") in ("realisee", "partielle")
        and isinstance(s.get("motif"), str) and all(isinstance(s.get(x), list) for x in ("alertes", "calculs", "crees", "deps")) for k, s in sections.items())
    if not bon:
        raise _refus(f"fiche {code} mal formée")
    f = cadre.VUES.get(code[:3])
    if courante and f:
        try:
            f(cadre.Artefact(code, code[:3], sections))
        except Exception:  # noqa: BLE001 - contenu non fiable : une fiche qui ne s'affiche pas ne rentre pas
            raise _refus(f"fiche {code} illisible par cette version") from None


def _valider_reste(tables: dict) -> None:
    c, connues = tables["cases"][0], cadre._toutes_operations()
    try:
        Politiques.model_validate(c.get("politiques"))
        if not (c.get("fuseau") is None or c["fuseau"] in zoneinfo.available_timezones()):
            raise ValueError
    except (ValueError, TypeError):
        raise _refus("cadre du dossier invalide") from None
    liste = lambda v, t: isinstance(v, list) and all(isinstance(x, t) for x in v)  # noqa: E731
    for nom, test in {
        "sources": lambda s: re.fullmatch(r"S\d{1,9}", s["code"]) and recus.MetaPiece.model_validate(s["meta"]) and (s["contenu_id"] is None or isinstance(s["contenu_id"], str)) and (s["restreinte_a"] is None or liste(s["restreinte_a"], str)),
        "reserves": lambda r: re.fullmatch(r"R\d{1,9}", r["code"]),
        "contenus": lambda x: re.fullmatch(r"[0-9a-f]{64}", x["sha256"]) and isinstance(x["mime"], str),
        "acquisitions": lambda a: isinstance(a["source_id"], str),
        "unites": lambda u: True,
        "evenements": lambda e: isinstance(e["donnees"], dict) and all(liste(v, str) for v in e["donnees"].values() if isinstance(v, list)),
        "operations_methode": lambda m: m["operation"] in connues and liste(m["sorties"], str),
        "executions": lambda x: recus.Plan.model_validate(x["plan"]),
        "taches": lambda t: set(t["operations"]) <= connues,
        "manifestes": lambda m: liste(m["fragments"], dict),
        "propositions": lambda p: p["operation"] in connues,
    }.items():
        try:
            bon = all(test(x) for x in tables[nom])
            if forme := recus.FORMES.get(nom):
                for x in tables[nom]:
                    forme.model_validate(x)
        except (KeyError, TypeError, AttributeError, ValueError):
            bon = False
        if not bon:
            raise _refus(f"{nom} : contenu mal formé")


def restaurer(db, flux: BinaryIO, user, nom: str | None = None, relire: Callable[[Ctx], None] | None = None) -> dict:
    """Recrée le dossier sous de nouveaux identifiants. L'original, s'il existe encore, n'est pas touché.

    Une pièce obligatoire absente n'empêche pas la restauration, mais l'état rendu est « incomplet » et la pièce est nommée.
    Aucun travail n'est attribué à celui qui restaure : l'auteur reste vide, son nom d'origine est conservé comme texte.
    `relire` affiche le dossier reçu avant sa validation : une archive qui ferait échouer un écran est refusée en entier.
    """
    comptes.exiger_personne(db, user, "Ce compte est utilisé par une IA : il ne peut pas restaurer une archive, car il deviendrait responsable du dossier.")
    ctrl = controler(flux)
    man = ctrl["manifeste"]
    if "donnees.json" in ctrl["manquants"] + ctrl["alteres"]:
        raise Invalide("Les données de l'archive sont absentes ou altérées : restauration refusée.")
    from alembic.migration import MigrationContext
    schema = MigrationContext.configure(db.connection()).get_current_revision()
    if man["schema"] != schema and man["schema"] not in ANCIENS_SCHEMAS:
        raise Invalide(f"Archive au schéma {man['schema'][:20]}, installation au schéma {schema}.")
    z = zipfile.ZipFile(flux)
    if z.getinfo("donnees.json").file_size > MAX_DONNEES:
        raise Invalide("Archive trop volumineuse.")
    try:
        tables = json.loads(z.read("donnees.json"))
    except _ZIP:
        raise _refus("données illisibles") from None
    if not isinstance(tables, dict) or set(tables) != {t.name for t in _tables()}:
        raise Invalide("L'archive ne contient pas les tables attendues.")
    nouveau = _ids(tables)
    if len(tables["cases"]) != 1:
        raise _refus("elle doit décrire un dossier et un seul")
    _valider_objets(tables)
    _valider_reste(tables)
    cid = next(iter(nouveau["cases"].values()))
    try:
        chemins, absents = _recevoir(z, tables, cid)
        # Avant le verrou : relire de gros documents ne doit pas empêcher les autres d'ouvrir un dossier.
        textes = recus.relire_textes(tables, {c: config().donnees / p for c, p in chemins.items() if c not in absents})
        db.execute(text("select pg_advisory_xact_lock(731)"))
        n = 1
        while db.scalar(select(Case.id).where(Case.code == f"{man['code']}-R{n}")):
            n += 1
        decisions = _inserer(db, tables, nouveau, cid, user, f"{man['code']}-R{n}", nom, man.get("auteurs", {}), chemins)
        if man["schema"] in ANCIENS_SCHEMAS:
            db.execute(text(MENTIONS), {"c": cid})
        db.add(CaseMember(case_id=cid, user_id=user.id, role="responsable"))
        db.flush()
        if relire is not None:
            relire(Ctx(db, db.get(Case, cid), user, "responsable"))
    except SQLAlchemyError:
        db.rollback()
        shutil.rmtree(config().donnees / str(cid), ignore_errors=True)
        raise _refus("ses lignes se contredisent ou sortent des valeurs permises") from None
    except BaseException:
        shutil.rmtree(config().donnees / str(cid), ignore_errors=True)
        raise
    manq = sorted(s.code for s in db.scalars(select(Source).where(Source.case_id == cid, Source.contenu_id.in_([nouveau["contenus"][a] for a in absents])))) if absents else []
    complete = ctrl["complete"] and not absents and not textes["rectifiees"]
    return {"dossier": str(cid), "code": f"{man['code']}-R{n}", "complete": complete, "pieces_manquantes": manq, "exclusions": man.get("exclusions"), "auteurs_origine": sorted(set(man.get("auteurs", {}).values())),
            "alteres": ctrl["alteres"], "intrus": ctrl["intrus"], "textes": textes, "decisions_importees": decisions,
            "message": "Restauration complète." if complete else "Restauration incomplète : " + ", ".join(manq or ctrl["alteres"] or ctrl["intrus"] or ["textes différents des originaux"]) + "."}


def conclure(r: dict, controles: dict) -> dict:
    """Le message ne dit que ce qui a été contrôlé. Il nomme ce qui ne peut pas l'être."""
    faux = [*controles["citations_infideles"], *controles["originaux_absents_ou_alteres"]]
    t, ds = r["textes"], r["decisions_importees"]
    phrases = [r["message"] if not (faux and r["complete"]) else "Restauration incomplète : des citations ne correspondent pas à leur passage."]
    if t["rectifiees"]:
        phrases.append(f"{len(t['rectifiees'])} texte(s) différai(en)t de l'original : celui de l'original a été rétabli.")
    if n := sum(t["non_verifiables"].values()):
        phrases.append(f"{n} texte(s) non vérifiable(s) sur l'original (correction humaine, lecture optique ou original non lu).")
    if ds:
        phrases.append(f"{len(ds)} décision(s) reprise(s) telles quelles de l'archive, marquée(s) « import » : ni leur auteur ni leur date ne sont vérifiables ici.")
    return {**r, "complete": r["complete"] and not faux, "message": " ".join(phrases), "controles": controles}


def _recevoir(z: zipfile.ZipFile, tables: dict, cid: uuid.UUID) -> tuple[dict[str, str], list[str]]:
    """Range les originaux dont l'empreinte est juste. Renvoie (chemins par contenu, contenus absents)."""
    absents, chemins, presents = [], {}, set(z.namelist())
    for c in tables["contenus"]:
        a = f"originaux/{c['id']}"
        if a in presents:
            try:
                with z.open(a) as x:
                    tmp, sha, taille = fichiers.recevoir(cid, x)
            except _ZIP:
                sha = None
            else:
                if sha == c["sha256"]:
                    chemins[c["id"]], c["taille"] = fichiers.finaliser(cid, tmp), taille
                    continue
                tmp.unlink(missing_ok=True)
        chemins[c["id"]] = f"{cid}/originaux/absent-{uuid.uuid4().hex}"
        absents.append(c["id"])
    return chemins, absents


def _inserer(db, tables: dict, nouveau: dict, cid: uuid.UUID, user, code: str, nom: str | None, auteurs: dict[str, str], chemins: dict[str, str]) -> list[str]:
    """Écrit les lignes. Renvoie les codes des éléments dont la décision courante vient de l'archive."""
    os = {o["id"]: o for o in tables["objets"]}
    for t in _tables():
        lignes, comptes = [], set(_comptes_de(t))
        for r in tables[t.name]:
            if inconnues := set(r) - {c.name for c in t.columns if c.computed is None}:
                raise _refus(f"colonne inconnue dans {t.name}, {min(inconnues)[:40]}")
            d = {c.name: None if c.name in comptes else _traduire(t, c, r[c.name], nouveau, cid) for c in t.columns if c.computed is None and c.name in r}
            if t.name == "cases":
                d.update(id=cid, code=code, pseudonyme=(nom or f"{d.get('pseudonyme')} (restauré)")[:200], mode_traitement="local")
            if t.name == "contenus":
                d["chemin"] = chemins[r["id"]]
            if t.name == "sources" and d.get("restreinte_a") is not None:
                d["restreinte_a"] = [str(user.id)]
            if t.name == "revisions":
                d["donnees"] = {k: x for k, x in d["donnees"].items() if k != "chemin"}   # un chemin de stockage ne se reçoit pas
                auteur, o = auteurs.get(r.get("auteur_id")) or r.get("auteur_origine") or "", os[r["objet_id"]]
                # Ce qu'une IA a écrit le reste. Une relecture, elle, est une décision J : elle entre comme « import » et ne compte plus ici.
                if d["origine"] != "ia" and recus.est_decision(o["categorie"], r["etat"]):
                    auteur += f" ({d['origine']})" if d["origine"] in ("agent", "calcul") else ""
                    d["origine"] = "import"
                d["auteur_origine"] = auteur[:120] or None
            if t.name == "propositions" and d["etat"] in ("approuvee", "rejetee") and not d["motif_revue"].startswith(REPRISE):
                d["motif_revue"] = f"{REPRISE} {d['motif_revue']}".strip()
            if t.name == "executions":
                d["plan"] = {k: x for k, x in d["plan"].items() if k != "accord"}   # un accord d'envoi ne se reçoit pas
            if t.name == "evenements":
                d.pop("id", None)
            if t.name in ("taches", "executions") and d["etat"] in ("planifie", "pret", "actif", "nouvelle_tentative", "attente_entree", "pause", "rapprochement"):
                d["etat"] = "annule"  # aucun travail ne repart seul dans une copie
            lignes.append(d)
        if t.name == "sources":  # parents et versions précédentes d'abord
            lignes = _par_dependance(lignes)
        # Une insertion groupée exige les mêmes colonnes sur chaque ligne.
        for cles in {tuple(x) for x in lignes}:
            paquet = [x for x in lignes if tuple(x) == cles]
            for i in range(0, len(paquet), 500):
                db.execute(insert(t), paquet[i:i + 500])
    return sorted([o["code"] for o in tables["objets"] if o["categorie"] != "J" and recus.est_decision(o["categorie"], o["etat"])]
                  + [p["code"] for p in tables["propositions"] if p["etat"] in ("approuvee", "rejetee")])


def _par_dependance(ls: list[dict]) -> list[dict]:
    res, faits = [], set()
    while ls:
        prets = [x for x in ls if all(x.get(k) is None or x[k] in faits for k in ("parent_id", "precedente_id"))]
        if not prets:
            raise Invalide("Versions de pièces circulaires dans l'archive.")
        res += prets
        faits |= {x["id"] for x in prets}
        ls = [x for x in ls if x["id"] not in faits]
    return res


def verifier_citations(ctx: Ctx, tout: bool = False) -> dict:
    """Relit chaque passage cité sur le support et compare le texte enregistré. Vérifie aussi la présence et l'empreinte des originaux.

    `tout` : sans égard aux droits, pour l'exploitant qui contrôle une sauvegarde. Le résultat ne porte alors que des codes et des nombres."""
    from backend.storage.models import Extrait, Unite
    vis = frozenset(ctx.db.scalars(select(Source.id).where(Source.case_id == ctx.case.id))) if tout else depot.sources_visibles(ctx)
    bons, faux, codes = 0, [], dict(ctx.db.execute(select(Source.id, Source.code).where(Source.case_id == ctx.case.id)).all())
    for ex in ctx.db.scalars(select(Extrait).where(Extrait.case_id == ctx.case.id)):
        if ex.source_id not in vis:
            continue
        a, b = ctx.db.get(Unite, ex.unite_debut), ctx.db.get(Unite, ex.unite_fin)
        if a.id == b.id:
            t = a.texte if ex.debut is None else a.texte[ex.debut:ex.fin]
        else:
            t = "\n".join(ctx.db.scalars(select(Unite.texte).where(Unite.source_id == ex.source_id, Unite.transcription_rev == ex.transcription_rev, Unite.type == a.type, Unite.numero.between(a.numero, b.numero)).order_by(Unite.numero)))
        ref = f"{codes.get(ex.source_id)}@{ex.transcription_rev}:{a.repere}" + (f"-{b.repere}" if a.id != b.id else "") + (f"[{ex.debut}:{ex.fin}]" if ex.debut is not None else "")
        situe = {a.source_id, b.source_id} == {ex.source_id} and {a.transcription_rev, b.transcription_rev} == {ex.transcription_rev} and ex.ref.split("#")[0] == ref
        if t == ex.texte and situe:
            bons += 1
        else:
            faux.append(ex.ref)
    # L'extrait porté par une assertion doit se lire dans son passage, pas seulement le passage dans la pièce.
    refs, non_verifiees = {e.ref: e.texte for e in ctx.db.scalars(select(Extrait).where(Extrait.case_id == ctx.case.id))}, []
    if tout:
        assertions = ctx.db.execute(select(Objet.code, Revision.donnees).join(Revision, (Revision.objet_id == Objet.id) & (Revision.rev == Objet.rev)).where(Objet.case_id == ctx.case.id, Objet.categorie == "A")).all()
    else:
        assertions = [(x.code, x.donnees) for x in depot.lister(ctx, "A")]
    for code, d in assertions:
        if d["citation"] not in refs:
            non_verifiees.append(code)
        elif not depot._contient(refs[d["citation"]], d["extrait"]) and d["extrait"] != refs[d["citation"]]:
            faux.append(f"{code} ({d['citation']})")
    absents = []
    for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)):
        if s.id not in vis or s.contenu_id is None:
            continue
        c = ctx.db.get(Contenu, s.contenu_id)
        if not _intact(c.chemin, c.sha256):
            absents.append(s.code)
    return {"citations_conformes": bons, "citations_infideles": faux, "assertions_non_verifiees": non_verifiees, "originaux_absents_ou_alteres": absents}


def _intact(chemin: str, sha256: str) -> bool:
    try:
        with open(fichiers.ouvrir(chemin), "rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == sha256
    except Exception:  # noqa: BLE001 - absent, illisible ou hors du stockage : même conclusion
        return False


def verifier_stockage(db) -> tuple[int, list[str]]:
    """(fichiers contrôlés, anomalies). Toutes les lignes qui désignent un fichier, tous dossiers et tous droits confondus : ni titre ni contenu n'en sort."""
    n, pbs = 0, []
    codes: dict = {}
    for cid, code in db.execute(select(Source.contenu_id, Source.code).where(Source.contenu_id.is_not(None)).order_by(Source.code)):
        codes.setdefault(cid, []).append(code)
    for dossier, c in db.execute(select(Case.code, Contenu).join(Case, Case.id == Contenu.case_id).order_by(Case.code)):
        n += 1
        if not _intact(c.chemin, c.sha256):
            pbs.append(f"{dossier}, original absent ou altéré : {', '.join(codes.get(c.id, ['contenu sans pièce']))}")
    for dossier, code, d in db.execute(select(Case.code, Objet.code, Revision.donnees).join(Objet, Objet.case_id == Case.id).join(Revision, Revision.objet_id == Objet.id)
                                       .where(Objet.categorie == "EXP").order_by(Case.code, Objet.code)):
        if d.get("chemin"):   # un export reçu d'une archive n'a jamais eu de fichier ici
            n += 1
            if not _intact(d["chemin"], d.get("sha256", "")):
                pbs.append(f"{dossier}, export absent ou altéré : {code}")
    return n, pbs


def tampon() -> io.BytesIO:
    return io.BytesIO()
