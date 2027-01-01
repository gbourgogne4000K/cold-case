"""Sauvegarde d'un dossier et restauration de contrôle dans un dossier neuf.

L'archive contient toutes les lignes du dossier et les octets reçus, avec un manifeste (tailles et empreintes).
Elle n'emporte ni compte, ni mot de passe, ni session, ni clé, ni table de correspondance des identités.
"""
from __future__ import annotations

import datetime as dt
import decimal
import hashlib
import io
import json
import uuid
import zipfile
from typing import BinaryIO

from sqlalchemy import DateTime, Date, Numeric, insert, select
from sqlalchemy.dialects.postgresql import UUID

from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.storage import depot, fichiers
from backend.storage.base import Base
from backend.storage.models import Case, CaseMember, Contenu, Source

FORMAT = "coldcase-dossier/1"
EXCLUES = {"users", "sessions", "parametres", "idempotences", "audit", "correspondances_identites", "case_members"}
# Tables sans case_id : rattachées par leur parent.
PARENTS = {"revisions": ("objet_id", "objets"), "taches_dependances": ("tache_id", "taches"), "tentatives": ("tache_id", "taches")}
MAX = 4 * 1024**3


def _tables():
    return [t for t in Base.metadata.sorted_tables if t.name not in EXCLUES]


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


def sauvegarder(ctx: Ctx, flux: BinaryIO) -> dict:
    """Instantané cohérent : le verrou du dossier est tenu pendant la lecture."""
    depot.verrouiller(ctx.db, ctx.case)
    from alembic.migration import MigrationContext
    schema = MigrationContext.configure(ctx.db.connection()).get_current_revision()
    tables = _lignes(ctx)
    man = {"format": FORMAT, "schema": schema, "cree_le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "code": ctx.case.code, "revision": ctx.case.revision, "fichiers": []}
    codes = {}
    for s in tables["sources"]:
        codes.setdefault(s["contenu_id"], s["code"])
    with zipfile.ZipFile(flux, "w", zipfile.ZIP_DEFLATED) as z:
        brut = json.dumps(tables, ensure_ascii=False).encode()
        z.writestr("donnees.json", brut)
        man["fichiers"].append({"nom": "donnees.json", "taille": len(brut), "sha256": hashlib.sha256(brut).hexdigest()})
        for c in tables["contenus"]:
            nom = f"originaux/{c['id']}"
            e = {"nom": nom, "taille": c["taille"], "sha256": c["sha256"], "piece": codes.get(c["id"])}
            try:
                z.write(fichiers.ouvrir(c["chemin"]), nom)
            except Exception:  # noqa: BLE001 - une pièce manquante se signale, elle n'interrompt pas la sauvegarde
                e["absent"] = True
            man["fichiers"].append(e)
        man["nombres"] = {k: len(v) for k, v in tables.items() if v}
        man["complete"] = not any(f.get("absent") for f in man["fichiers"])
        z.writestr("manifeste.json", json.dumps(man, ensure_ascii=False, indent=1))
    return man


def controler(flux: BinaryIO) -> dict:
    """Compare l'archive à son manifeste, sans rien écrire."""
    try:
        z = zipfile.ZipFile(flux)
        man = json.loads(z.read("manifeste.json"))
    except (zipfile.BadZipFile, KeyError, ValueError):
        raise Invalide("Archive de reprise illisible.") from None
    if man.get("format") != FORMAT:
        raise Invalide("Format d'archive inconnu.")
    if sum(i.file_size for i in z.infolist()) > MAX:
        raise Invalide("Archive trop volumineuse.")
    noms, manquants, alteres = set(z.namelist()), [], []
    for f in man["fichiers"]:
        ident = f.get("piece") or f["nom"]
        if f["nom"] not in noms:
            manquants.append(ident)
            continue
        h, n = hashlib.sha256(), 0
        with z.open(f["nom"]) as x:
            while b := x.read(1 << 20):
                h.update(b)
                n += len(b)
        if h.hexdigest() != f["sha256"] or n != f["taille"]:
            alteres.append(ident)
    intrus = sorted(noms - {f["nom"] for f in man["fichiers"]} - {"manifeste.json"})
    return {"manifeste": man, "manquants": sorted(manquants), "alteres": sorted(alteres), "intrus": intrus, "complete": not (manquants or alteres or intrus)}


def restaurer(db, flux: BinaryIO, user, nom: str | None = None) -> dict:
    """Recrée le dossier sous de nouveaux identifiants. L'original, s'il existe encore, n'est pas touché.

    Une pièce obligatoire absente n'empêche pas la restauration, mais l'état rendu est « incomplet » et la pièce est nommée.
    """
    ctrl = controler(flux)
    z = zipfile.ZipFile(flux)
    if "donnees.json" in ctrl["manquants"] + ctrl["alteres"]:
        raise Invalide("Les données de l'archive sont absentes ou altérées : restauration refusée.")
    from alembic.migration import MigrationContext
    schema = MigrationContext.configure(db.connection()).get_current_revision()
    if ctrl["manifeste"]["schema"] != schema:
        raise Invalide(f"Archive au schéma {ctrl['manifeste']['schema']}, installation au schéma {schema}.")
    tables = json.loads(z.read("donnees.json"))
    attendues = {t.name for t in _tables()}
    if set(tables) != attendues:
        raise Invalide("L'archive ne contient pas les tables attendues.")
    nouveau: dict[str, uuid.UUID] = {r["id"]: uuid.uuid4() for ls in tables.values() for r in ls if isinstance(r.get("id"), str)}
    cid = nouveau[tables["cases"][0]["id"]]
    from sqlalchemy import text
    db.execute(text("select pg_advisory_xact_lock(731)"))
    n = 1
    while db.scalar(select(Case.id).where(Case.code == f"{ctrl['manifeste']['code']}-R{n}")):
        n += 1
    absents = []
    chemins = {}
    for c in tables["contenus"]:
        a = f"originaux/{c['id']}"
        if a in z.namelist():
            with z.open(a) as x:
                tmp, sha, _ = fichiers.recevoir(cid, x)
            if sha == c["sha256"]:
                chemins[c["id"]] = fichiers.finaliser(cid, tmp)
                continue
            tmp.unlink(missing_ok=True)
        chemins[c["id"]] = f"{cid}/originaux/absent-{uuid.uuid4().hex}"
        absents.append(c["id"])
    for t in _tables():
        lignes = []
        for r in tables[t.name]:
            d = {}
            for c in t.columns:
                if c.computed is not None or c.name not in r:
                    continue
                v = r[c.name]
                if any(fk.column.table.name == "users" for fk in c.foreign_keys):
                    v = user.id if v else None  # les comptes ne voyagent pas
                elif v is not None and isinstance(c.type, UUID):
                    v = nouveau.get(v) or uuid.UUID(v)
                elif v is not None and isinstance(c.type, DateTime):
                    v = dt.datetime.fromisoformat(v)
                elif v is not None and isinstance(c.type, Date):
                    v = dt.date.fromisoformat(v)
                elif v is not None and isinstance(c.type, Numeric) and c.type.asdecimal:
                    v = decimal.Decimal(str(v))
                d[c.name] = v
            if t.name == "cases":
                d.update(code=f"{ctrl['manifeste']['code']}-R{n}", pseudonyme=(nom or f"{d['pseudonyme']} (restauré)")[:200], mode_traitement="local")
            if t.name == "contenus":
                d["chemin"] = chemins[r["id"]]
            if t.name == "sources" and d.get("restreinte_a") is not None:
                d["restreinte_a"] = [str(user.id)]
            if t.name == "evenements":
                d.pop("id")
            if t.name in ("taches", "executions") and d["etat"] in ("planifie", "pret", "actif", "nouvelle_tentative", "attente_entree", "pause", "rapprochement"):
                d["etat"] = "annule"  # aucun travail ne repart seul dans une copie
            lignes.append(d)
        if t.name == "sources":  # parents et versions précédentes d'abord
            lignes = _par_dependance(lignes)
        for i in range(0, len(lignes), 500):
            db.execute(insert(t), lignes[i:i + 500])
    db.add(CaseMember(case_id=cid, user_id=user.id, role="responsable"))
    db.flush()
    manq = sorted(s.code for s in db.scalars(select(Source).where(Source.case_id == cid, Source.contenu_id.in_([nouveau[a] for a in absents])))) if absents else []
    return {"dossier": str(cid), "code": f"{ctrl['manifeste']['code']}-R{n}", "complete": ctrl["complete"] and not absents, "pieces_manquantes": manq,
            "alteres": ctrl["alteres"], "intrus": ctrl["intrus"], "message": "Restauration complète." if ctrl["complete"] and not absents else "Restauration incomplète : " + ", ".join(manq or ctrl["alteres"] or ctrl["intrus"])}


def _par_dependance(ls: list[dict]) -> list[dict]:
    res, faits = [], set()
    while ls:
        prets = [x for x in ls if all(x[k] is None or x[k] in faits for k in ("parent_id", "precedente_id"))]
        if not prets:
            raise Invalide("Versions de pièces circulaires dans l'archive.")
        res += prets
        faits |= {x["id"] for x in prets}
        ls = [x for x in ls if x["id"] not in faits]
    return res


def verifier_citations(ctx: Ctx) -> dict:
    """Relit chaque passage cité sur le support et compare le texte enregistré. Vérifie aussi la présence et l'empreinte des originaux."""
    from backend.storage.models import Extrait, Unite
    vis = depot.sources_visibles(ctx)
    bons, faux = 0, []
    for ex in ctx.db.scalars(select(Extrait).where(Extrait.case_id == ctx.case.id)):
        if ex.source_id not in vis:
            continue
        a, b = ctx.db.get(Unite, ex.unite_debut), ctx.db.get(Unite, ex.unite_fin)
        if a.id == b.id:
            t = a.texte if ex.debut is None else a.texte[ex.debut:ex.fin]
        else:
            t = "\n".join(ctx.db.scalars(select(Unite.texte).where(Unite.source_id == ex.source_id, Unite.transcription_rev == ex.transcription_rev, Unite.type == a.type, Unite.numero.between(a.numero, b.numero)).order_by(Unite.numero)))
        if t == ex.texte:
            bons += 1
        else:
            faux.append(ex.ref)
    absents = []
    for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)):
        if s.id not in vis or s.contenu_id is None:
            continue
        c = ctx.db.get(Contenu, s.contenu_id)
        try:
            with open(fichiers.ouvrir(c.chemin), "rb") as f:
                ok = hashlib.file_digest(f, "sha256").hexdigest() == c.sha256
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            absents.append(s.code)
    return {"citations_conformes": bons, "citations_infideles": faux, "originaux_absents_ou_alteres": absents}


def tampon() -> io.BytesIO:
    return io.BytesIO()


