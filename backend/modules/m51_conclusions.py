"""M51 • Écrire trois conclusions distinctes : mécanisme, prochaine vérification, attribution par acte."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules import cadre
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.reserves import Levee, contient, exiger
from backend.modules.x07_couverture import manques
from backend.storage import depot
from backend.storage.models import Couverture, Source

Marque = Literal["Pièce", "Calcul", "Déduction", "Spéculation", "Non vérifié"]
CLASSEMENT = re.compile(r"\b(coupable|culpabilité|principal suspect|suspect n|probabilité que .* (soit|ait)|\d+\s*% de chances)\b", re.I)


def _controle(texte: str) -> None:
    if CLASSEMENT.search(texte):
        raise Invalide("Aucun classement ni degré de culpabilité dans une conclusion.")


class Proposition(Entree):
    texte: str = Field(min_length=10, title="Proposition")
    marque: Marque = Field(title="Nature")
    appuis: list[str] = Field(default=[], title="Passages, assertions ou calculs", json_schema_extra={"widget": "citation", "objets": ["A", "E", "CALC"], "fiches": ["M20", "M28", "M40", "X07", "M37"]})
    conditions: list[str] = Field(default=[], title="Conditions dont elle dépend", description="Recopiez ici, telle quelle, chaque réserve portée par un calcul cité")
    reserves_levees: list[Levee] = Field(default=[], title="Réserves de calcul levées", description="Celles qui ne tiennent plus, avec le motif. Toute autre réserve d'un calcul cité se reprend dans les conditions")
    objection: str = Field(min_length=3, title="Meilleure objection")


def _proposition(op: Op, p: Proposition) -> dict:
    """Une marque [Pièce] sans passage vérifiable, ou [Calcul] sans calcul, est refusée."""
    _controle(p.texte)
    refs, cats = [], set()
    for a in p.appuis:
        if ":" in a:
            refs.append(op.citer(a)["ref"])
            cats.add("S")
        else:
            v = op.objet(a)
            refs.append(v.code)
            cats.add(v.objet.categorie)
            if v.objet.a_reexaminer:
                raise EnAttente(f"{a} est à réexaminer : la proposition ne peut pas s'y appuyer.")
    if p.marque == "Pièce" and not cats & {"S", "A"}:
        raise Invalide("La marque [Pièce] exige un passage ou une assertion.")
    if p.marque == "Calcul" and "CALC" not in cats:
        raise Invalide("La marque [Calcul] exige un résultat de calcul enregistré.")
    suivies = exiger(op, f"« {p.texte} »", refs, [p.texte, *p.conditions], p.reserves_levees)
    return {**p.model_dump(), "appuis": refs, "sans_repere": not refs, "reserves": suivies}


class Mecanisme(Entree):
    propositions: list[Proposition] = Field(min_length=1, title="Mécanisme et ordre des événements")
    rivale: str = Field(title="Meilleure réponse rivale", json_schema_extra={"widget": "ref:H"})
    desaccord: str = Field(min_length=5, title="Point de désaccord")


@operation("M51.1", Mecanisme)
def mecanisme(op: Op, e: Mecanisme) -> Sortie:
    op.objet(e.rivale, "H")
    ps = [_proposition(op, p) for p in e.propositions]
    nues = [p["texte"] for p in ps if p["sans_repere"] and p["marque"] not in ("Spéculation", "Non vérifié")]
    return Sortie({"propositions": ps, "rivale": e.rivale, "desaccord": e.desaccord}, "partielle" if nues else "realisee",
                  f"{len(nues)} affirmation(s) sans repère." if nues else "", titre="Bilan du dossier")


class Recherche(Entree):
    action: str = Field(min_length=10, title="Action de recherche la plus utile")
    document: str = Field(min_length=3, title="Document visé")
    responsable: str = Field(min_length=3, title="Responsable")
    changerait: str = Field(min_length=5, title="Résultat susceptible de changer la lecture")
    limite: str = Field(min_length=3, title="Limite")
    test: str | None = Field(None, title="Test lié", json_schema_extra={"widget": "ref:T"})


@operation("M51.2", Recherche)
def recherche(op: Op, e: Recherche) -> Sortie:
    _controle(e.action)
    if e.test:
        t = op.objet(e.test, "T")
        if t.objet.etat == "realise":
            raise Invalide(f"{e.test} est déjà réalisé : il ne peut pas être la prochaine vérification.")
    return Sortie(e.model_dump())


class Attribution(Entree):
    acte: str = Field(min_length=3, title="Acte")
    personne: str | None = Field(None, title="Entité", description="Vide = identité indéterminée", json_schema_extra={"widget": "ref:ENT"})
    periode: str | None = Field(None, title="Période")
    lien: str | None = Field(None, title="Élément reliant personne, acte et période", json_schema_extra={"widget": "ref:A"})
    confirmation: str | None = Field(None, title="Confirmation indépendante", json_schema_extra={"widget": "ref:A"})
    decharge: list[str] = Field(default=[], title="Éléments à décharge", json_schema_extra={"widget": "ref:A"})


class Attributions(Entree):
    attributions: list[Attribution] = Field(min_length=1, title="Une ligne par acte")


@operation("M51.3", Attributions)
def attributions(op: Op, e: Attributions) -> Sortie:
    res, alertes = [], []
    for a in e.attributions:
        _controle(a.acte)
        manque = []
        if a.personne:
            op.objet(a.personne, "ENT")
            manque += [t for v, t in ((a.periode, "période"), (a.lien, "lien personne, acte, période"), (a.confirmation, "confirmation indépendante")) if not v]
            if a.lien and a.confirmation:
                x, y = op.objet(a.lien, "A"), op.objet(a.confirmation, "A")
                gx, gy = x.donnees.get("famille"), y.donnees.get("famille")
                if x.code == y.code or (gx and gx == gy):
                    manque.append("confirmation indépendante (même origine que le lien)")
                elif not (gx and gy):
                    manque.append("indépendance des origines non établie (voir M08)")
        for d in a.decharge:
            op.objet(d, "A")
        ouverte = not a.personne or bool(manque)
        res.append({**a.model_dump(), "statut": "indeterminee" if ouverte else "proposition_a_controler", "manque": manque or ([] if a.personne else ["aucun lien établi"])})
        if a.personne and manque:
            alertes.append(f"« {a.acte} » : identité laissée indéterminée, il manque {', '.join(manque)}.")
    return Sortie({"attributions": res}, alertes=alertes)


class Annexe(Entree):
    decharge: list[str] = Field(default=[], title="Éléments à décharge", json_schema_extra={"widget": "ref:A"})
    incertitudes: list[str] = Field(min_length=1, title="Incertitudes")
    corrections: list[str] = Field(default=[], title="Corrections apportées", description="Décisions J", json_schema_extra={"objets": ["J"]})


@operation("M51.4", Annexe)
def annexe(op: Op, e: Annexe) -> Sortie:
    """Couverture, sources décisives et dépendances sont lues dans la base, pas saisies."""
    s1 = op.section(1)
    ctx = op.ctx
    for x in e.decharge + e.corrections:
        op.objet(x)
    vis = depot.sources_visibles(ctx)
    from backend.analysis import plages
    couv = []
    for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)):
        if s.id not in vis:
            continue
        op.dependre(s.code, "perimetre")
        par: dict[tuple, list] = {}
        for c in ctx.db.scalars(select(Couverture).where(Couverture.source_id == s.id)):
            par.setdefault((c.unite, c.etat), []).append((int(c.debut), int(c.fin)))
        for unite in sorted({u for u, _ in par}):
            couv.append({"source": s.code, "unite": unite, **{et: plages.compter(plages.union(par.get((unite, et), []))) for et in ("recu", "indexe", "examine", "verifie")}})
    decisives = sorted({a.split(":")[0].split("@")[0] if ":" in a else a for p in s1["propositions"] for a in p["appuis"]})
    reex = [o.code for o in (depot.objet(ctx, a).objet for p in s1["propositions"] for a in p["appuis"] if ":" not in a) if o.a_reexaminer]
    return Sortie({**e.model_dump(), "couverture": couv, "sources_decisives": decisives, "dependances_a_reexaminer": reex}, "partielle" if reex else "realisee",
                  "Dépendances à réexaminer : " + ", ".join(reex) if reex else "", [] if e.decharge else ["Aucun élément à décharge cité : vérifiez M41.3."])


class Synthese(Entree):
    resume: str = Field(min_length=30, title="Synthèse courte", json_schema_extra={"widget": "texte_long"})


@operation("M51.5", Synthese)
def synthese(op: Op, e: Synthese) -> Sortie:
    s1, s2, s3 = op.section(1), op.section(2), op.section(3)
    op.section(4)
    _controle(e.resume)
    conds = list(dict.fromkeys(c for p in s1["propositions"] for c in [*p["conditions"], *(r["reserve"] for r in p.get("reserves", []) if r["etat"] == "reprise" and not any(contient(x, r["reserve"]) for x in p["conditions"]))]))
    perdues = [c for c in conds if not contient(e.resume, c)]
    ouverts = [a["acte"] for a in s3["attributions"] if a["statut"] == "indeterminee"]
    if ouverts and not re.search(r"indétermin|inconnu|non établi", e.resume, re.I):
        perdues.append("identité indéterminée")
    # Une synthèse ne se termine pas sur une affaire regardée en partie.
    oublis = manques(op.ctx, s1) if cadre.extension_active(op.ctx, "X07") else []
    for m in ("X07", "M37"):
        for a in cadre.artefacts(op.ctx, m):
            op.dependre(a.code, "perimetre")
    motifs = [*(["Le résumé perd ces conditions : " + ", ".join(perdues)] if perdues else []), *(["L'affaire n'est pas couverte en entier : " + " ; ".join(oublis)] if oublis else [])]
    return Sortie({"resume": e.resume, "conditions_du_developpement": conds, "conditions_absentes_du_resume": perdues, "couverture_incomplete": oublis,
                   "verification": {"propositions": len(s1["propositions"]), "sans_repere": sum(p["sans_repere"] for p in s1["propositions"]), "prochaine": s2["document"], "indeterminees": ouverts}},
                  "partielle" if motifs else "realisee", ". ".join(motifs) + "." if motifs else "")


@vues("M51")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s5 := art.sortie(5):
        res.append({"type": "texte", "titre": "Synthèse", "paragraphes": [s5["resume"]]})
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": "1. Mécanisme", "colonnes": ["Proposition", "Appuis", "Conditions", "Objection"],
                    "lignes": [[f"[{p['marque']}] {p['texte']}", {"ref": p["appuis"][0]} if len(p["appuis"]) == 1 else ", ".join(p["appuis"]) or {"etat": "a_revoir", "texte": "sans repère"}, " ; ".join([*p["conditions"], *(f"réserve levée, {r['reserve']} : {r['motif']}" for r in p.get("reserves", []) if r["etat"] == "levee")]), p["objection"]] for p in s1["propositions"]]})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "2. Prochaine vérification", "colonnes": ["Action", "Document", "Responsable", "Changerait", "Limite"], "lignes": [[s2["action"], s2["document"], s2["responsable"], s2["changerait"], s2["limite"]]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "3. Attribution, acte par acte", "colonnes": ["Acte", "Identité", "Manque"],
                    "lignes": [[a["acte"], {"ref": a["personne"]} if a["statut"] != "indeterminee" else "indéterminée", ", ".join(a["manque"])] for a in s3["attributions"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Couverture réelle", "colonnes": ["Pièce", "Unité", "Reçu", "Indexé", "Examiné", "Vérifié"],
                    "lignes": [[{"ref": c["source"]}, c["unite"], c["recu"], c["indexe"], c["examine"], c["verifie"]] for c in s4["couverture"]]})
        res.append({"type": "liste", "titre": "Incertitudes", "elements": s4["incertitudes"]})
    return res
