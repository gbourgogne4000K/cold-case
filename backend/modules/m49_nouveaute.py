"""M49 • Intégrer une pièce nouvelle : nature du changement, passages touchés, descendants, recalcul, journal."""
from __future__ import annotations

from difflib import SequenceMatcher
from typing import Literal

from pydantic import Field
from sqlalchemy import func, select

from backend.domain.erreurs import Interdit, Invalide
from backend.modules import cadre
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.models import Acquisition, Objet, Source, Unite


def _unites(op: Op, s: Source) -> list[Unite]:
    return list(op.ctx.db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev).order_by(Unite.type, Unite.numero)))


def _norme(t: str) -> str:
    return " ".join(t.split()).casefold()


class Nouvelle(Entree):
    source: str = Field(title="Pièce nouvelle ou corrigée", json_schema_extra={"widget": "source"})
    remplace: str | None = Field(None, title="Pièce qu'elle corrige", json_schema_extra={"widget": "source"})


@operation("M49.1", Nouvelle, rejouable=False)
def nouvelle(op: Op, e: Nouvelle) -> Sortie:
    """Fige l'état précédent par ses numéros de révision et qualifie le contenu reçu."""
    s = op.source(e.source)
    db, ctx = op.ctx.db, op.ctx
    remises = db.scalar(select(func.count()).select_from(Acquisition).where(Acquisition.source_id == s.id))
    prec = depot.source(ctx, e.remplace) if e.remplace else db.get(Source, s.precedente_id) if s.precedente_id else None
    if prec is not None and prec.id == s.id:
        raise Invalide("Une pièce ne se remplace pas elle-même.")
    mien = " ".join(_norme(u.texte) for u in _unites(op, s))
    jumelle = next((x.code for x in db.scalars(select(Source).where(Source.case_id == ctx.case.id, Source.id != s.id).order_by(Source.code))
                    if x.id in depot.sources_visibles(ctx) and mien and " ".join(_norme(u.texte) for u in _unites(op, x)) == mien), None)
    statut = "reformate" if jumelle else "corrige" if prec is not None else "identique_rejoue" if remises > 1 else "inedit"
    gel = {o.code: [o.rev, o.etat] for o in db.scalars(select(Objet).where(Objet.case_id == ctx.case.id, Objet.categorie.notin_(("J", "MOD")))
                                                      .order_by(Objet.code)) if o.id not in depot.objets_masques(ctx)}
    return Sortie({"source": s.code, "remplace": prec.code if prec is not None else None, "statut": statut, "contenu_semblable": jumelle, "remises": remises,
                   "revision_precedente": ctx.case.revision, "etat_precedent": gel},
                  alertes=["Contenu déjà présent : aucun appui supplémentaire."] if statut in ("reformate", "identique_rejoue") else [],
                  titre=f"Intégration de {s.code}")


class Sort(Entree):
    assertion: str = Field(title="Assertion", json_schema_extra={"widget": "ref:A"})
    devenir: Literal["maintenue", "remplacee", "retractee"] = Field(title="Devient")
    nouvelle_citation: str | None = Field(None, title="Nouveau passage", json_schema_extra={"widget": "citation"})
    nouvel_enonce: str | None = Field(None, title="Nouvel énoncé")
    motif: str = Field(min_length=3, title="Motif")


class Changements(Entree):
    sorts: list[Sort] = Field(default=[], title="Devenir des assertions touchées")


@operation("M49.2", Changements, rejouable=False)
def changements(op: Op, e: Changements) -> Sortie:
    s1 = op.section(1)
    neuve = op.source(s1["source"])
    diff, touches = [], []
    if s1["remplace"]:
        vieille = op.source(s1["remplace"])   # son texte est recopié dans les différences
        a, b = _unites(op, vieille), _unites(op, neuve)
        for tag, i1, i2, j1, j2 in SequenceMatcher(None, [_norme(u.texte) for u in a], [_norme(u.texte) for u in b], autojunk=False).get_opcodes():
            if tag != "equal":
                diff.append({"genre": {"replace": "modifie", "delete": "retire", "insert": "ajoute"}[tag],
                             "avant": [{"ref": f"{vieille.code}@{vieille.transcription_rev}:{u.repere}", "texte": u.texte} for u in a[i1:i2]],
                             "apres": [{"ref": f"{neuve.code}@{neuve.transcription_rev}:{u.repere}", "texte": u.texte} for u in b[j1:j2]]})
        reperes = {x["ref"] for d in diff for x in d["avant"]}
        for v in depot.lister(op.ctx, "A"):
            if v.donnees["citation"].split("[")[0] in reperes:
                touches.append(v.code)
    else:
        diff = [{"genre": "ajoute", "avant": [], "apres": [{"ref": f"{neuve.code}@{neuve.transcription_rev}:{u.repere}", "texte": u.texte} for u in _unites(op, neuve)]}] \
            if s1["statut"] == "inedit" else []
    sorts = {x.assertion: x for x in e.sorts}
    if hors := [c for c in sorts if c not in touches]:
        raise Invalide(f"{hors[0]} n'est pas touchée par ce changement.")
    faits = []
    for code, x in sorts.items():
        v = op.objet(code, "A")
        d = dict(v.donnees)
        if x.devenir == "remplacee":
            if not x.nouvelle_citation:
                raise Invalide(f"{code} : le nouveau passage est requis.")
            p = op.citer(x.nouvelle_citation)
            if p["ref"].split("@")[0] != neuve.code:
                raise Invalide(f"{code} : le nouveau passage doit venir de {neuve.code}.")
            d.update(citation=p["ref"], extrait=p["texte"], enonce=x.nouvel_enonce or d["enonce"])
            depot.reviser(op.ctx, code, d, deps=[p["ref"], *([d["famille"]] if d.get("famille") else [])], motif=x.motif)
        elif x.devenir == "retractee":
            depot.reviser(op.ctx, code, d, etat="remplacee", motif=f"rétractée : {x.motif}")
        faits.append({"assertion": code, "devenir": x.devenir, "rev_avant": v.revision.rev, "motif": x.motif})
    restent = [c for c in touches if c not in sorts]
    return Sortie({"differences": diff, "assertions_touchees": touches, "sorts": faits, "identique": not diff}, "partielle" if restent else "realisee",
                  f"Devenir à décider pour : {', '.join(restent)}" if restent else "")


class Suivre(Entree):
    motif: str = Field(default="pièce nouvelle", min_length=3, title="Motif inscrit sur les éléments à réexaminer")
    elements: list[str] = Field(default=[], title="Éléments modifiés à la main", description="Codes corrigés après l'arrivée de la pièce (horloge, événement)", json_schema_extra={"objets": ["E", "HOR", "A"]})


@operation("M49.3", Suivre, rejouable=False)
def suivre(op: Op, e: Suivre) -> Sortie:
    s1 = op.section(1)
    ctx = op.ctx
    departs = [{"source_id": depot.source(ctx, c, visible=False).id} for c in (s1["remplace"], s1["source"]) if c]
    departs += [{"objet_id": depot.objet(ctx, c).objet.id} for c in e.elements]
    departs += [{"objet_id": depot.objet(ctx, x["assertion"]).objet.id} for x in (op.art.sortie(2) or {}).get("sorts", []) if x["devenir"] != "maintenue"]
    propre = op.art.vue.objet.id
    touches: dict[str, dict] = {}
    masques, caches = depot.objets_masques(ctx), False
    if s1["statut"] not in ("identique_rejoue", "reformate") or e.elements:
        for d in departs:
            for oid in depot.descendants(ctx, **d):
                o = ctx.db.get(Objet, oid)
                if oid == propre or o.categorie == "J":
                    continue
                o.a_reexaminer, o.motif_reexamen = True, e.motif
                if oid in masques:   # marqué pour ceux qui le voient, jamais nommé ici
                    caches = True
                    continue
                touches[o.code] = {"code": o.code, "categorie": o.categorie, "titre": o.titre}
    intacts = [c for c in s1["etat_precedent"] if c not in touches]
    aretes = [{"de": x["ref"].split("@")[0], "vers": c} for c in touches for x in depot.dependances(ctx, c)]
    return Sortie({"touches": [touches[c] for c in sorted(touches)], "liens": aretes, "inchanges": intacts, "impact_partiel": caches}, "partielle" if caches else "realisee",
                  "Impact partiel : des éléments qui ne vous sont pas accessibles dépendent aussi de ce changement. Un responsable doit les revoir." if caches else "",
                  alertes=[] if touches or caches else ["Aucun élément du dossier ne dépend de ce changement."])


class Refaire(Entree):
    motif: str = Field(default="intégration d'une pièce", min_length=3, title="Motif du recalcul")


@operation("M49.4", Refaire, rejouable=False)
def refaire(op: Op, e: Refaire) -> Sortie:
    fiches = [t["code"] for t in op.section(3)["touches"] if t["categorie"] == "MOD"]
    res = []
    for c in sorted(fiches, key=lambda c: (c[1:3], c)):  # amont avant aval : les phases se suivent
        if c[:3] == "M49":
            continue
        r = cadre.rejouer(op.ctx, c, e.motif)
        res.append({"fiche": c, "rev_avant": r["rev_avant"], "rev_apres": r["rev_apres"], "changees": r["changees"], "a_revoir": r["a_revoir"], "erreurs": r["erreurs"]})
        op.dependre(c)
    incomplets = [x["fiche"] for x in res if x["erreurs"]]
    masques = depot.objets_masques(op.ctx)
    encore = [o.code for o in op.ctx.db.scalars(select(Objet).where(Objet.case_id == op.ctx.case.id, Objet.a_reexaminer).order_by(Objet.code)) if o.id not in masques]
    return Sortie({"recalculs": res, "controle_global": {"encore_a_reexaminer": encore}}, "partielle" if incomplets else "realisee",
                  f"Recalcul impossible pour : {', '.join(incomplets)}" if incomplets else "")


class Inscrire(Entree):
    nature: Literal["decouverte", "revision", "rejeu_identique"] = Field(title="Découverte ou révision")
    conclusion: str = Field(min_length=5, title="Ce que cela change", json_schema_extra={"widget": "texte_long"})
    valide_par_humain: bool = Field(title="J'ai relu les éléments touchés")


@operation("M49.5", Inscrire, rejouable=False)
def inscrire(op: Op, e: Inscrire) -> Sortie:
    if e.valide_par_humain and op.ctx.automate:
        raise Interdit("Une IA ne peut pas déclarer une relecture faite par une personne. Laissez ce point à valider.")
    s1, s3 = op.section(1), op.section(3)
    s4 = op.art.sortie(4) or {"recalculs": []}
    attendu = {"inedit": "decouverte", "corrige": "revision"}.get(s1["statut"], "rejeu_identique")
    if e.nature != attendu:
        raise Invalide(f"Cette pièce est de statut « {s1['statut']} » : la nature attendue est « {attendu} ».")
    avant = {c: s1["etat_precedent"].get(c) for c in (t["code"] for t in s3["touches"]) if c in s1["etat_precedent"]}
    apres = {}
    visibles = {v.code: v.objet for v in depot.lister(op.ctx)}
    avant = {c: x for c, x in avant.items() if c in visibles}
    for c in avant:
        apres[c] = [visibles[c].rev, visibles[c].etat]
    j = depot.journaliser(op.ctx, objet=s1["source"], avant=avant, apres=apres, motif=f"{e.nature} : {e.conclusion}",
                          consequences=", ".join(t["code"] for t in s3["touches"]) or "aucune", decision="validée" if e.valide_par_humain else "à valider")
    op.dependre(j)
    return Sortie({"journal": j, "nature": e.nature, "avant": avant, "apres": apres, "recalculs": [r["fiche"] for r in s4["recalculs"]],
                   "inchanges": s3["inchanges"], "valide": e.valide_par_humain}, "realisee" if e.valide_par_humain else "partielle",
                  "" if e.valide_par_humain else "Validation humaine en attente.")


@vues("M49")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "texte", "titre": "Pièce", "paragraphes": [f"{s1['source']} : {s1['statut'].replace('_', ' ')}, {s1['remises']} remise(s).",
                                                                       f"État précédent figé à la révision {s1['revision_precedente']}."]})
    if s2 := art.sortie(2):
        for d in s2["differences"]:
            res.append({"type": "comparaison", "titre": f"Passage {d['genre']}",
                        **{cote: {"titre": t, "blocs": [{"type": "citation", "titre": x["ref"], "ref": x["ref"], "texte": x["texte"]} for x in d[k]]}
                           for cote, t, k in (("gauche", "Avant", "avant"), ("droite", "Après", "apres"))}})
    if s3 := art.sortie(3):
        ids = {t["code"] for t in s3["touches"]} | {a["de"] for a in s3["liens"]}
        types = {t["code"]: t["categorie"] for t in s3["touches"]}
        res.append({"type": "graphe", "titre": "Éléments à réexaminer", "noeuds": [{"id": i, "libelle": i, "type": types.get(i, "amont"), "ref": i} for i in sorted(ids)],
                    "aretes": [{**a, "libelle": "", "type": "dependance"} for a in s3["liens"]]})
        res.append({"type": "liste", "titre": "Éléments inchangés", "elements": [{"ref": c} for c in s3["inchanges"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Recalculs", "colonnes": ["Fiche", "Avant", "Après", "Sections changées", "Gestes humains à revoir"],
                    "lignes": [[{"ref": r["fiche"]}, r["rev_avant"], r["rev_apres"], ", ".join(r["changees"]) or "aucune", ", ".join(r["a_revoir"])] for r in s4["recalculs"]]})
    return res
