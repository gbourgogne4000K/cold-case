"""M43 • Organiser une relecture indépendante : lot minimal, dépôts scellés, statut d'exposition, comparaison, arbitrage."""
from __future__ import annotations

import datetime as dt
import re
from typing import Literal

from pydantic import Field
from sqlalchemy import func, select

from backend.agents import concordance, contexte
from backend.agents.roles import registre
from backend.analysis import relectures
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m04_lectures import identifier
from backend.storage import depot
from backend.storage.models import (
    Exposition,
    Manifeste,
    Proposition,
    Source,
    Tache,
    Unite,
)

COTES = ("premiere", "seconde")
NOMS = {"premiere": "première lecture", "seconde": "seconde lecture"}


# --- M43.1 -----------------------------------------------------------------------------------------

class Preparer(Entree):
    sources: list[str] = Field(min_length=1, max_length=100, title="Pièces", json_schema_extra={"widget": "source"})
    reperes: dict[str, list[str]] = Field(default={}, title="Passages retenus par pièce", description="Vide : la pièce entière")
    question: str = Field(min_length=10, title="Consigne neutre", description="Ne laisse pas deviner la réponse attendue")
    termes_exclus: list[str] = Field(default=[], title="Termes de la théorie favorite", description="Aucun ne doit figurer dans la consigne")
    conclusions_exclues: list[str] = Field(default=[], title="Éléments qui portent la première conclusion", description="Codes du registre ou fiches, retirés du lot")


@operation("M43.1", Preparer)
def preparer(op: Op, e: Preparer) -> Sortie:
    """Construit exactement ce que recevra le second lecteur, puis vérifie que rien d'interdit n'y figure hors des passages eux-mêmes."""
    if t := next((t for t in e.termes_exclus if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", e.question, re.IGNORECASE)), None):
        raise Invalide(f"La consigne contient « {t} », qui appartient à la théorie à retirer.")
    for c in e.conclusions_exclues:
        op.objet(c)
    for c in dict.fromkeys(e.sources):
        op.source(c)
    x, lot = concordance.preparer(op.ctx, e.sources, e.reperes, "R14", [], e.question)
    alertes = []
    for t in e.termes_exclus:
        refs = [p.ref for p in x.passages if re.search(rf"(?<!\w){re.escape(t)}(?!\w)", p.texte, re.IGNORECASE)]
        if refs:
            alertes.append(f"« {t} » figure dans la pièce elle-même ({', '.join(refs[:5])}) : ce mot fait partie du support, il reste.")
    total = op.ctx.db.scalar(select(func.count()).select_from(Unite).join(Source, (Source.id == Unite.source_id) & (Source.transcription_rev == Unite.transcription_rev))
                             .where(Source.case_id == op.ctx.case.id, Source.code.in_(e.sources)))
    return Sortie({"lot": lot, "question": e.question, "passages": [p.ref for p in x.passages], "passages_des_pieces": total, "substitutions": x.masques.appliques, "empreinte": x.empreinte(),
                   "retire": ["titres et noms de fichiers", "métadonnées", "annotations et registre", "sorties de l'autre lecteur", "question du dossier"],
                   "conclusions_exclues": e.conclusions_exclues}, alertes=alertes, titre="Relecture distincte")


# --- M43.2 -----------------------------------------------------------------------------------------

class Releve(Entree):
    citation: str = Field(title="Passage", json_schema_extra={"widget": "citation"})
    texte: str | None = Field(None, title="Mots exacts retenus")
    lecture: str = Field(min_length=2, title="Ce que le lecteur en tire")
    borne_min: str | None = Field(None, title="Borne basse", description="Telle que lue, heure, durée ou quantité")
    borne_max: str | None = Field(None, title="Borne haute")
    incertitude: str | None = Field(None, title="Incertitude ou ambiguïté")
    valeur: str | None = Field(None, title="Valeur lue", description="Nombre ou mesure, avec son unité, tels qu'écrits")
    heure: str | None = Field(None, title="Heure lue", description="Telle qu'écrite")
    negation: bool | None = Field(None, title="Le passage nie-t-il ?", description="Vrai si le passage dit qu'une chose n'est pas, n'a pas eu lieu ou n'a pas été vue")


class Deposer(Entree):
    rang: Literal["premiere", "seconde"] = Field(title="Quelle lecture")
    lecteur: str = Field(title="Lecteur", description="Identifiant d'un membre, ou rôle d'analyse")
    releves: list[Releve] = Field(default=[], max_length=500, title="Relevés")
    propositions: list[str] = Field(default=[], title="Ou propositions d'une tâche de lecture", description="Codes P d'un même dépôt", max_length=500)


def _sceau(op: Op, rang: str) -> Proposition | None:
    """Dépôt scellé, tenu hors de la fiche tant que l'autre lecture manque."""
    return op.ctx.db.scalar(select(Proposition).where(Proposition.case_id == op.ctx.case.id, Proposition.operation == "M43.2", Proposition.tache_id.is_(None),
                                                      Proposition.etat == "brouillon", Proposition.contenu["fiche"].astext == op.art.code, Proposition.contenu["rang"].astext == rang))


@operation("M43.2", Deposer, rejouable=False)
def deposer(op: Op, e: Deposer) -> Sortie:
    """Chaque lecture est figée à son dépôt. La fiche n'en montre que l'empreinte jusqu'au dépôt de l'autre."""
    s1, ctx = op.section(1), op.ctx
    avant = op.art.sortie(2) or {"lectures": {}}
    if e.rang in avant["lectures"]:
        raise Invalide(f"La {NOMS[e.rang]} est scellée. Elle ne se remplace pas, même pour la corriger : le désaccord se traite à l'arbitrage.")
    if any(x["lecteur"] == e.lecteur for x in avant["lectures"].values()):
        raise Invalide("Le même lecteur ne peut pas déposer les deux lectures.")
    humain = e.lecteur not in registre()
    pour_autrui = humain and (ctx.user is None or identifier(op, e.lecteur) != str(ctx.user.id))
    identifier(op, e.lecteur)
    if bool(e.releves) == bool(e.propositions):
        raise Invalide("Donnez des relevés, ou les propositions d'une tâche de lecture, pas les deux.")
    releves = [r.model_dump() for r in e.releves] or _depuis_propositions(op, e.propositions)
    lot = {x["source"]: x for x in s1["lot"]}
    for r in releves:
        ex = depot.citer(ctx, r["citation"], r["texte"])   # sans dépendance visible : elle trahirait les passages retenus
        code, repere = re.match(r"(S\d+)@\d+:([^\[#]+)", ex.ref).groups()
        if code not in lot:
            raise Invalide(f"{ex.ref} n'appartient pas au lot préparé.", ref=ex.ref)
        if lot[code]["reperes"] is not None and repere not in lot[code]["reperes"]:
            raise Invalide(f"{ex.ref} n'appartient pas aux passages préparés.", ref=ex.ref)
        r["citation"], r["texte"] = ex.ref, r["texte"] or ex.texte
    sceau = {"lecteur": e.lecteur, "depose_le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "empreinte": contexte.empreinte(releves), "nombre": len(releves), "depose_par": ctx.user.login if ctx.user else None, "pour_autrui": pour_autrui}
    lectures = {**avant["lectures"], e.rang: sceau}
    autre = COTES[1 - COTES.index(e.rang)]
    e.releves, e.propositions = [], []   # l'entrée conservée dans la fiche ne doit pas révéler le dépôt
    if autre not in lectures:
        ctx.db.add(Proposition(case_id=ctx.case.id, code=depot.prochain_code(ctx.db, ctx.case.id, "P", Proposition, Proposition.code), operation="M43.2", role=e.lecteur if e.lecteur in registre() else None,
                               case_revision=ctx.case.revision, etat="brouillon", contenu={"statement": f"{NOMS[e.rang].capitalize()} scellée", "status": "observation", "source_spans": [], "assumptions": [],
                                                                                          "result_refs": [], "counterpoint": None, "next_test": None, "fiche": op.art.code, "rang": e.rang, "releves": releves}))
        ctx.db.flush()
        return Sortie({"lectures": lectures, "ouvertes": False}, "partielle", f"La {NOMS[autre]} n'est pas encore déposée. Celle-ci reste scellée.")
    p = _sceau(op, autre)
    contenus = {e.rang: releves, autre: p.contenu["releves"]}
    if contexte.empreinte(contenus[autre]) != lectures[autre]["empreinte"]:
        raise Invalide("Le dépôt scellé ne correspond plus à son empreinte.")
    p.etat, p.motif_revue = "remplacee", f"Publiée dans {op.art.code}."
    for r in [r for c in COTES for r in contenus[c]]:
        op.dependre(r["citation"])
    return Sortie({"lectures": {c: {**lectures[c], "releves": contenus[c]} for c in COTES}, "ouvertes": True})


def _depuis_propositions(op: Op, codes: list[str]) -> list[dict]:
    from backend.agents import revue
    from backend.agents.rapprochement import releves
    ps = [revue.lire(op.ctx, c) for c in dict.fromkeys(codes)]
    if len({p.tache_id for p in ps}) != 1:
        raise Invalide("Ces propositions viennent de plusieurs tâches : une lecture est un seul dépôt.")
    if any(p.etat in ("invalide", "perimee") for p in ps):
        raise Invalide("Une proposition invalide ou périmée ne vaut pas relevé.")
    # Les citations se relient par les rangs du dépôt entier, même si une partie seulement est retenue.
    toutes = list(op.ctx.db.scalars(select(Proposition).where(Proposition.tache_id == ps[0].tache_id).order_by(Proposition.rang)))
    retenus = [x for x in releves(toutes) if x["proposition"] in codes]
    if not retenus:
        raise Invalide("Aucun relevé dans ces propositions.")
    return [{"citation": x["ref"], "texte": x["texte"], "lecture": x["texte"], "borne_min": None, "borne_max": None, "incertitude": None} for x in retenus]


# --- M43.3 -----------------------------------------------------------------------------------------

class Statut(Entree):
    a_vu_les_conclusions: bool | None = Field(None, title="Le second lecteur avait-il vu les conclusions ?", description="Vide : on ne sait pas")
    meme_conversation: bool = Field(False, title="Même conversation que la première lecture", description="Deux rôles joués dans un même échange ne sont pas deux lectures distinctes")
    elements_vus: list[str] = Field(default=[], title="Éléments déjà vus", description="Codes du registre ou pièces")


@operation("M43.3", Statut)
def statut(op: Op, e: Statut) -> Sortie:
    """Confronte la déclaration aux expositions enregistrées et au manifeste des agents. « Informée » l'emporte toujours."""
    s1, s2, db, ctx = op.section(1), op.section(2), op.ctx.db, op.ctx
    if "seconde" not in s2["lectures"]:
        raise EnAttente("La seconde lecture n'est pas déposée.")
    lecteur = s2["lectures"]["seconde"]["lecteur"]
    ident, constats = identifier(op, lecteur), []
    exclues = set(s1["conclusions_exclues"])
    for x in db.scalars(select(Exposition).where(Exposition.case_id == ctx.case.id, Exposition.lecteur == ident, Exposition.objet.is_not(None))):
        if x.objet in exclues or x.statut == "informee":
            constats.append(f"exposition {x.statut} à {x.objet}")
    for v in e.elements_vus:
        if v[:1] == "S" and v[1:].isdigit():
            op.source(v)
        else:
            op.objet(v)
        if v in exclues:
            constats.append(f"déclare avoir vu {v}")
    verifie = None
    if lecteur in registre():
        sources = {x["source"] for x in s1["lot"]}
        ms = [m for m, t in db.execute(select(Manifeste, Tache).join(Tache, Tache.id == Manifeste.tache_id).where(Manifeste.case_id == ctx.case.id, Tache.role == lecteur))
              if contexte.sources_du_lot(t.lot) == sources]
        recus = {f["ref"] for m in ms for f in m.fragments if "ref" in f}
        verifie = bool(ms) and not (recus & exclues) and all(":" in r for r in recus)
        if recus & exclues:
            constats.append("le manifeste montre un élément exclu")
    autres = [s2["lectures"][k] for k in COTES]
    meme_main = any(x["pour_autrui"] for x in autres) or len({x["depose_par"] for x in autres if x["lecteur"] not in registre()}) < sum(x["lecteur"] not in registre() for x in autres)
    if e.a_vu_les_conclusions or e.meme_conversation or constats:
        etat = "relecture_informee"
    elif meme_main:
        etat = "exposition_inconnue"   # une personne a tenu les deux dépôts : rien n'établit deux lectures
    elif e.a_vu_les_conclusions is None and not verifie:
        etat = "exposition_inconnue"
    else:
        etat = "sans_exposition_connue"
    if etat == "relecture_informee" and db.scalar(select(Exposition.id).where(Exposition.case_id == ctx.case.id, Exposition.lecteur == ident, Exposition.objet == op.art.code)) is None:
        db.add(Exposition(case_id=ctx.case.id, lecteur=ident, objet=op.art.code, statut="informee"))
    partages = len(s1["passages"])
    return Sortie({"lecteur": lecteur, "statut": etat, "constats": constats, "manifeste_controle": verifie, "meme_conversation": e.meme_conversation, "depots_par_une_meme_personne": meme_main, "contexte_partage": f"{partages} passage(s) lus par les deux",
                   "portee": "Une lecture distincte n'est pas un témoin de plus, et aucune indépendance de pensée n'est établie."},
                  "partielle" if etat == "exposition_inconnue" else "realisee", ("Une même personne a déposé les deux lectures. " if meme_main else "") + "L'exposition du second lecteur reste inconnue." if etat == "exposition_inconnue" else "")


# --- M43.4 -----------------------------------------------------------------------------------------

class Qualifiee(Entree):
    ref: str = Field(title="Passage", json_schema_extra={"widget": "citation"})
    nature: Literal["erreur_de_saisie", "interpretation", "source_manquante", "desaccord_reel"] = Field(title="Nature de la divergence")
    motif: str = Field(min_length=3, title="Motif")


class Comparer(Entree):
    qualifications: list[Qualifiee] = Field(default=[], title="Divergences qualifiées", description="Laissez vide pour voir d'abord la liste")


@operation("M43.4", Comparer)
def comparer(op: Op, e: Comparer) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    if not s2["ouvertes"]:
        raise EnAttente("Les deux lectures doivent être déposées avant toute comparaison.")
    a, b = ({} for _ in COTES)
    for d, c in ((a, "premiere"), (b, "seconde")):
        for r in s2["lectures"][c]["releves"]:
            d.setdefault(r["citation"].split("[")[0], []).append(r)
    groupes = relectures.regrouper([*a, *b])   # « l5-l9 » d'un côté et « l6 » de l'autre se comparent ensemble
    a, b = ({} if not d else _reunir(d, groupes) for d in (a, b))
    quali = {groupes.get(r, r): q for q in e.qualifications for r in [op.citer(q.ref)["ref"].split("[")[0]]}
    accords, accords_detail, ecarts = [], [], []
    for ref in sorted({*a, *b}):
        x, y = a.get(ref, []), b.get(ref, [])
        genre, precision = relectures.comparer(x, y)
        if genre in relectures.ACCORDS:
            accords.append(ref)
            accords_detail.append({"ref": ref, "genre": genre, "precision": precision, "premiere": [r["lecture"] for r in x], "seconde": [r["lecture"] for r in y]})
            continue
        q = quali.pop(ref, None)
        ecarts.append({"ref": ref, "genre": genre, "precision": precision, "premiere": [_montrer(r) for r in x], "seconde": [_montrer(r) for r in y], "nature": q.nature if q else None, "motif": q.motif if q else None})
        op.dependre(ref)
    if quali:
        raise Invalide(f"Aucune divergence en {next(iter(quali))}.")
    sans = [x["ref"] for x in ecarts if not x["nature"]]
    lus = len({*a, *b})
    return Sortie({"accords": accords, "accords_detail": accords_detail, "divergences": ecarts, "compte": {"passages_du_lot": len(s1["passages"]), "passages_releves": lus, "accords": len(accords), "divergences": len(ecarts)}},
                  "partielle" if sans else "realisee", f"Divergences à qualifier : {', '.join(sans[:20])}." if sans else "")


def _reunir(d: dict[str, list], groupes: dict[str, str]) -> dict[str, list]:
    res: dict[str, list] = {}
    for ref, rs in d.items():
        res.setdefault(groupes.get(ref, ref), []).extend(rs)
    return res


def _montrer(r: dict) -> dict:
    return {k: r[k] for k in ("lecture", "borne_min", "borne_max", "incertitude")}


# --- M43.5 -----------------------------------------------------------------------------------------

class Arbitrage(Entree):
    ref: str = Field(title="Passage", json_schema_extra={"widget": "citation"})
    decision: Literal["corriger_la_premiere", "corriger_la_seconde", "conserver_le_desaccord", "confier_a_un_specialiste"] = Field(title="Décision")
    motif: str = Field(min_length=3, title="Motif, après retour au support")
    responsable: str | None = Field(None, title="Personne qualifiée", description="Exigée pour un point spécialisé")


class Arbitrer(Entree):
    arbitrages: list[Arbitrage] = Field(min_length=1, title="Arbitrages")


@operation("M43.5", Arbitrer, rejouable=False)
def arbitrer(op: Op, e: Arbitrer) -> Sortie:
    """Relit le support pour chaque point. Les deux versions d'origine restent dans la fiche, même après correction."""
    s4 = {x["ref"]: x for x in op.section(4)["divergences"]}
    res = {x["ref"]: x for x in (op.art.sortie(5) or {}).get("arbitrages", [])}
    for a in e.arbitrages:
        c = op.citer(a.ref)
        ref = c["ref"].split("[")[0]
        if ref not in s4:
            raise Invalide(f"Aucune divergence en {ref}.")
        if a.decision == "confier_a_un_specialiste" and not a.responsable:
            raise Invalide(f"{ref} : nommez la personne qualifiée.")
        if a.decision == "corriger_la_premiere" and not s4[ref]["seconde"] or a.decision == "corriger_la_seconde" and not s4[ref]["premiere"]:
            raise Invalide(f"{ref} : l'autre lecture n'a rien relevé ici, elle ne peut pas servir de correction.")
        res[ref] = {"ref": ref, "support": c["texte"], "decision": a.decision, "motif": a.motif, "responsable": a.responsable, "par": op.ctx.user.login if op.ctx.user else None}
    ouverts = [r for r in s4 if r not in res]
    gardes = [r for r, x in res.items() if x["decision"] in ("conserver_le_desaccord", "confier_a_un_specialiste")]
    return Sortie({"arbitrages": list(res.values()), "sans_arbitrage": ouverts, "divergences_restantes": gardes}, "partielle" if ouverts else "realisee",
                  f"Divergences sans arbitrage : {', '.join(ouverts[:20])}." if ouverts else "")


@vues("M43")
def _vues(art: Artefact) -> list[dict]:
    res, s1, s2 = [], art.sortie(1), art.sortie(2)
    if s1:
        res.append({"type": "liste", "titre": "Passages du lot distinct", "elements": [{"ref": r} for r in s1["passages"]]})
    if s2:
        res.append({"type": "tableau", "titre": "Dépôts", "colonnes": ["Lecture", "Lecteur", "Déposée le", "Relevés", "Empreinte"],
                    "lignes": [[NOMS[c].capitalize(), x["lecteur"], x["depose_le"], x["nombre"], x["empreinte"][:12]] for c, x in s2["lectures"].items()]})
        if s2["ouvertes"]:
            def cote(c):
                x = s2["lectures"][c]
                return {"titre": f"{NOMS[c].capitalize()}, {x['lecteur']}", "blocs": [{"type": "tableau", "titre": "Relevés", "colonnes": ["Passage", "Lecture", "Bornes", "Incertitude"],
                        "lignes": [[{"ref": r["citation"]}, r["lecture"], " à ".join(v for v in (r["borne_min"], r["borne_max"]) if v) or None, r["incertitude"]] for r in x["releves"]]}]}
            res.append({"type": "comparaison", "titre": "Les deux lectures", "gauche": cote("premiere"), "droite": cote("seconde")})
    if s := art.sortie(3):
        res.append({"type": "texte", "titre": "Statut de la seconde lecture", "paragraphes": [s["statut"].replace("_", " ").capitalize() + ".", *s["constats"], s["portee"]]})
    if s := art.sortie(4):
        dec = {x["ref"]: x for x in (art.sortie(5) or {}).get("arbitrages", [])}
        res.append({"type": "tableau", "titre": "Divergences", "colonnes": ["Passage", "Genre", "Nature", "Décision"],
                    "lignes": [[{"ref": x["ref"]}, x["genre"].replace("_", " "), x["nature"].replace("_", " ") if x["nature"] else {"etat": "a_revoir", "texte": "À qualifier"},
                                dec[x["ref"]]["decision"].replace("_", " ") if x["ref"] in dec else None] for x in s["divergences"]]})
    return res


