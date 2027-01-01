"""M52 • Transmettre un état reproductible : inventaire, contrôle des citations, archive restaurable, synthèse expurgée, reprise."""
from __future__ import annotations

from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.domain import droits
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules import cadre
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.reports import expurgation, exports, rapport, sauvegarde
from backend.storage import depot
from backend.storage.models import Couverture, Objet, Source


class Inventaire(Entree):
    limites: list[str] = Field(min_length=1, title="Limites connues")
    a_verifier: list[str] = Field(default=[], title="Points à vérifier")


@operation("M52.1", Inventaire)
def inventaire(op: Op, e: Inventaire) -> Sortie:
    ctx = op.ctx
    vis = depot.sources_visibles(ctx)
    ss = [s for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)) if s.id in vis]
    for s in ss:
        op.dependre(s.code, "perimetre")
    masques = depot.objets_masques(ctx)
    reg: dict[str, list[dict]] = {}
    for o in ctx.db.scalars(select(Objet).where(Objet.case_id == ctx.case.id, Objet.code != op.art.code).order_by(Objet.code)):
        if o.id not in masques:
            reg.setdefault(o.categorie, []).append({"code": o.code, "rev": o.rev, "etat": o.etat, "a_reexaminer": o.a_reexaminer})
    return Sortie({"revision_dossier": ctx.case.revision, "pieces": [{"code": s.code, "transcription": s.transcription_rev, "etat": s.etat} for s in ss], "registres": {k: v for k, v in reg.items() if k != "J"},
                   "decisions": len(reg.get("J", [])), "calculs": [x["code"] for x in reg.get("CALC", [])], "a_reexaminer": [x["code"] for v in reg.values() for x in v if x["a_reexaminer"]],
                   "limites": e.limites, "a_verifier": e.a_verifier}, titre="Transmission du dossier")


class Controler(Entree):
    unites_et_signes_relus: bool = Field(title="Unités et signes des calculs relus")
    conclusions_negatives_relues: bool = Field(title="Conclusions négatives relues (M28)")


@operation("M52.2", Controler)
def controler(op: Op, e: Controler) -> Sortie:
    op.section(1)
    r = sauvegarde.verifier_citations(op.ctx)
    perimees = sorted({f"{v.code} vers {d['ref']}" for c in ("H", "D", "T", "CONCL") for v in depot.lister(op.ctx, c) for d in depot.dependances(op.ctx, v.code) if d.get("perime") and v.objet.etat != "gele"})
    non_faits = [t for ok, t in ((e.unites_et_signes_relus, "relecture des unités et des signes"), (e.conclusions_negatives_relues, "relecture des conclusions négatives")) if not ok]
    ko = r["citations_infideles"] + r["originaux_absents_ou_alteres"]
    motif = "; ".join(x for x in (f"Citations infidèles : {', '.join(r['citations_infideles'])}" if r["citations_infideles"] else "",
                                  f"Originaux absents ou altérés : {', '.join(r['originaux_absents_ou_alteres'])}" if r["originaux_absents_ou_alteres"] else "",
                                  f"Contrôles non faits : {', '.join(non_faits)}" if non_faits else "") if x)
    return Sortie({**r, "references_a_une_ancienne_revision": perimees, "controles_non_faits": non_faits, "conforme": not ko and not non_faits}, "partielle" if motif else "realisee", motif)


class Produire(Entree):
    conclusion: str | None = Field(None, title="Fiche M51 à expurger", description="Par exemple M51-01", json_schema_extra={"fiches": ["M51"]})
    details_a_retirer: list[str] = Field(default=[], title="Détails sensibles à retirer")
    format: Literal["pdf", "md"] = Field("pdf", title="Format de la synthèse")


@operation("M52.3", Produire, permission=droits.EXPORTER, rejouable=False)
def produire(op: Op, e: Produire) -> Sortie:
    op.section(2)
    ctx = op.ctx
    # La synthèse d'abord : un blocage ne doit pas laisser d'archive derrière lui.
    exp = None
    if e.conclusion:
        c = expurgation.composer(ctx, e.conclusion, motifs_retires=e.details_a_retirer)
        if c["perime"]:
            raise EnAttente(f"{e.conclusion} est à réexaminer : la synthèse attend cette revue.")
        o = expurgation.pdf(c) if e.format == "pdf" else expurgation.markdown(c)
        if trouves := expurgation.controler(f"{ctx.case.code}.{e.format}", o, c["interdits"]):
            raise Invalide("Export expurgé bloqué, élément à retirer retrouvé : " + ", ".join(trouves) + ".")
        x = exports.conserver(ctx, "synthese_expurgee", e.format, o, deps=[e.conclusion], expurge=True, infos={"fiche": e.conclusion, "rev_fiche": c["rev"]})
        exp = {"code": x.code, "sha256": x.donnees["sha256"], "fiche": e.conclusion}
        op.dependre(x.code)
    b = sauvegarde.tampon()
    man = sauvegarde.sauvegarder(ctx, b)
    a = exports.conserver(ctx, "archive_de_reprise", "zip", b.getvalue(), deps=rapport.sources_citees(ctx), expurge=False,
                         infos={"fichiers": len(man["fichiers"]), "complete": man["complete"], "exclusions": man["exclusions"]})
    op.dependre(a.code, "perimetre")
    absents = [f["piece"] for f in man["fichiers"] if f.get("absent")]
    return Sortie({"archive": {"code": a.code, "sha256": a.donnees["sha256"], "taille": a.donnees["taille"], "fichiers": len(man["fichiers"]), "revision": man["revision"], "complete": man["complete"], "exclusions": man["exclusions"]}, "synthese": exp},
                  "partielle" if absents else "realisee", "Pièces absentes de l'archive : " + ", ".join(map(str, absents)) if absents else "",
                  ["L'archive contient les pièces et les décisions : accès restreint, à protéger par l'opérateur."] + ([f"{n} pièce(s) que vous ne voyez pas n'y figurent pas. La sauvegarde intégrale se fait depuis l'installation."] if (n := man["exclusions"]["pieces"]) else []) + (["La synthèse expurgée est une proposition à relire."] if exp else []))


class Reprendre(Entree):
    dernier_lot: str = Field(min_length=3, title="Dernier lot achevé")
    prochains_tests: list[str] = Field(default=[], max_length=3, title="Prochains tests, trois au plus", json_schema_extra={"widget": "ref:T"})
    premiere_action: str = Field(min_length=5, title="Première action à poursuivre")


@operation("M52.4", Reprendre)
def reprendre(op: Op, e: Reprendre) -> Sortie:
    op.section(1)
    ctx = op.ctx
    for t in e.prochains_tests:
        if op.objet(t, "T").objet.etat == "realise":
            raise Invalide(f"{t} est déjà réalisé.")
    from backend.analysis import plages
    vis, attente = depot.sources_visibles(ctx), []
    for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)):
        if s.id not in vis:
            continue
        for u in ctx.db.scalars(select(Couverture.unite).where(Couverture.source_id == s.id).distinct()):
            p = lambda et: [(int(a), int(b)) for a, b in ctx.db.execute(select(Couverture.debut, Couverture.fin).where(Couverture.source_id == s.id, Couverture.unite == u, Couverture.etat == et))]  # noqa: B023, E731
            if r := plages.difference(p("recu"), p("examine")):
                attente.append({"piece": s.code, "unite": u, "plages": [list(x) for x in r]})
    etats = cadre.etats(ctx)
    return Sortie({**e.model_dump(), "plages_en_attente": attente, "desaccords": [v.code for v in depot.lister(ctx, "D") if v.donnees["statut"] != "resolu"],
                   "operations_en_attente": [k for k, v in etats.items() if v["etat"] in ("en_attente", "partielle", "a_reexaminer")], "commande": "/REPRISE", "revision": ctx.case.revision})


class Soumettre(Entree):
    decision: Literal["valider_la_diffusion", "refuser"] = Field(title="Décision sur la synthèse expurgée")
    relue: bool = Field(title="J'ai relu le fichier produit")
    motif: str = Field(min_length=5, title="Motif")
    note_service: str | None = Field(None, title="Note factuelle pour le service compétent", json_schema_extra={"widget": "texte_long"})
    appuis_note: list[str] = Field(default=[], title="Passages cités par la note", json_schema_extra={"widget": "citation"})


@operation("M52.5", Soumettre, permission=droits.DECIDER, rejouable=False)
def soumettre(op: Op, e: Soumettre) -> Sortie:
    s3 = op.section(3)
    if e.decision == "valider_la_diffusion":
        if not s3["synthese"]:
            raise Invalide("Seule une synthèse expurgée peut être validée pour diffusion. L'archive de reprise reste restreinte.")
        if not e.relue:
            raise EnAttente("Relisez le fichier produit avant de le valider.")
        v = op.objet(s3["synthese"]["code"], "EXP")
        if v.objet.a_reexaminer:
            raise EnAttente(f"{v.code} est périmé : produisez une nouvelle synthèse.")
        op.reviser(v.code, {**v.donnees, "validation": {"par": op.ctx.user.nom, "motif": e.motif}}, etat="valide", motif=f"diffusion validée : {e.motif}")
    if e.note_service:
        if not e.appuis_note:
            raise Invalide("La note doit citer ses sources.")
        from backend.modules.m46_demandes import ACCUSATOIRE
        if any(x in e.note_service.casefold() for x in ACCUSATOIRE):
            raise Invalide("La note doit rester factuelle, sans terme accusatoire.")
    return Sortie({**e.model_dump(), "appuis_note": [op.citer(a) for a in e.appuis_note], "envoi": "aucun envoi effectué par le logiciel", "auteur": op.ctx.user.nom if op.ctx.user else None})


@vues("M52")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": f"Inventaire à la révision {s1['revision_dossier']}", "colonnes": ["Registre", "Éléments", "À réexaminer"], "lignes": [["Pièces", len(s1["pieces"]), None]] + [[k, len(v), sum(x["a_reexaminer"] for x in v)] for k, v in s1["registres"].items()]})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "Contrôles", "colonnes": ["Contrôle", "Résultat"], "lignes": [["Citations conformes au support", s2["citations_conformes"]], ["Citations infidèles", ", ".join(s2["citations_infideles"]) or "aucune"],
                    ["Originaux absents ou altérés", ", ".join(s2["originaux_absents_ou_alteres"]) or "aucun"], ["Non faits", ", ".join(s2["controles_non_faits"]) or "aucun"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Fichiers produits", "colonnes": ["Fichier", "Nature", "Empreinte"], "lignes": [[{"ref": s3["archive"]["code"]}, "Archive de reprise, accès restreint", s3["archive"]["sha256"][:16]], *([[{"ref": s3["synthese"]["code"]}, "Synthèse expurgée", s3["synthese"]["sha256"][:16]]] if s3["synthese"] else [])]})
    if s4 := art.sortie(4):
        res.append({"type": "texte", "titre": "Reprise", "paragraphes": [f"Dernier lot : {s4['dernier_lot']}", f"Première action : {s4['premiere_action']}", f"Commande : {s4['commande']}"]})
        res.append({"type": "tableau", "titre": "Plages à examiner", "colonnes": ["Pièce", "Unité", "Plages"], "lignes": [[{"ref": p["piece"]}, p["unite"], ", ".join(f"{a} à {b}" for a, b in p["plages"])] for p in s4["plages_en_attente"]]})
    return res


