"""M50 • Fermer provisoirement une piste : la portée, la condition et le déclencheur restent attachés à la décision."""
from __future__ import annotations

from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.domain import droits
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.models import Source

Conclusion = Literal["reponse_etayee", "piste_possible", "blocage_documentaire", "refutation_sous_conditions"]


class Verifier(Entree):
    cible: str = Field(title="Piste ou test", description="Hypothèse H ou test T", json_schema_extra={"objets": ["H", "T"]})
    conclusion: Conclusion = Field(title="Situation")
    issue: Literal["favorable", "defavorable", "inexploitable", "aucune"] = Field(title="Issue prévue obtenue")
    resultat: str = Field(min_length=5, title="Résultat constaté")
    appuis: list[str] = Field(default=[], title="Passages ou éléments", json_schema_extra={"widget": "ref:A"})


@operation("M50.1", Verifier)
def verifier(op: Op, e: Verifier) -> Sortie:
    v = op.objet(e.cible, ("H", "T"))
    for a in e.appuis:
        op.citer(a) if ":" in a else op.objet(a)
    if e.conclusion in ("reponse_etayee", "refutation_sous_conditions"):
        if not e.appuis:
            raise Invalide("Une réponse étayée ou une réfutation exige au moins un passage ou un élément.")
        if e.issue in ("aucune", "inexploitable"):
            raise Invalide("Sans issue exploitable, la piste ne peut être ni étayée ni réfutée : choisissez blocage ou piste possible.")
    if e.conclusion == "blocage_documentaire" and e.issue not in ("aucune", "inexploitable"):
        raise Invalide("Un blocage documentaire suppose qu'aucune issue n'a été obtenue.")
    return Sortie({**e.model_dump(), "etat_au_moment": v.objet.etat, "rev_cible": v.objet.rev}, titre=f"Fermeture provisoire de {e.cible}")


class Ecartee(Entree):
    branche: str = Field(title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    fait_contraire: str = Field(title="Fait contraire", description="Passage ou élément", json_schema_extra={"widget": "citation", "objets": ["A"]})
    condition: str = Field(min_length=5, title="Condition obligatoire")
    bornes: str = Field(min_length=2, title="Bornes testées")
    rouvrirait: str = Field(min_length=5, title="Changement qui la rouvrirait")


class Ecartees(Entree):
    branches: list[Ecartee] = Field(default=[], title="Branches écartées")


@operation("M50.2", Ecartees)
def ecartees(op: Op, e: Ecartees) -> Sortie:
    s1 = op.section(1)
    if s1["conclusion"] != "refutation_sous_conditions" and e.branches:
        raise Invalide("Aucune branche ne peut être écartée : la piste n'est pas réfutée, elle est suspendue ou étayée.")
    if s1["conclusion"] == "refutation_sous_conditions" and not e.branches:
        raise EnAttente("Indiquez le fait contraire et la condition de la réfutation.")
    for b in e.branches:
        op.objet(b.branche, "H")
        op.citer(b.fait_contraire) if ":" in b.fait_contraire else op.objet(b.fait_contraire)
    return Sortie({"branches": [b.model_dump() for b in e.branches], "constat": "Aucune branche écartée." if not e.branches else f"{len(e.branches)} branche(s) écartée(s) sous condition."})


class NonFait(Entree):
    element: str = Field(min_length=3, title="Non examiné")
    raison: Literal["defaut_d_acces", "absence_de_moyen", "priorite_faible", "risque_injustifie"] = Field(title="Raison")
    detail: str = Field(min_length=3, title="Précision")


class Manques(Entree):
    manques: list[NonFait] = Field(default=[], title="Ce qui n'a pas été examiné")
    rien_d_autre: bool = Field(default=False, title="Tout le périmètre a été examiné")


@operation("M50.3", Manques)
def manques(op: Op, e: Manques) -> Sortie:
    s1 = op.section(1)
    if not e.manques and not e.rien_d_autre:
        raise EnAttente("Consignez ce qui n'a pas été examiné, ou confirmez que tout l'a été.")
    if e.rien_d_autre and (e.manques or s1["conclusion"] == "blocage_documentaire"):
        raise Invalide("Un périmètre entièrement examiné est incompatible avec un manque ou un blocage.")
    return Sortie(e.model_dump())


class Declencheur(Entree):
    genre: Literal["piece", "correction", "avis"] = Field(title="Genre")
    description: str = Field(min_length=5, title="Événement précis")
    motif_titre: str | None = Field(None, title="Cote ou mots du titre attendu", description="Sert à reconnaître la pièce à son import")


class Declencheurs(Entree):
    declencheurs: list[Declencheur] = Field(min_length=1, title="Déclencheurs de reprise")


@operation("M50.4", Declencheurs)
def declencheurs(op: Op, e: Declencheurs) -> Sortie:
    """Rejouée après un import, cette opération dit si un déclencheur est survenu. Elle ne rouvre rien seule."""
    op.section(1)
    ctx = op.ctx
    deja = op.art.sortie(4)
    connues = set((deja or {}).get("pieces_au_depart", [])) if deja else None
    vis = depot.sources_visibles(ctx)
    pieces = [s for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)) if s.id in vis]
    depart = sorted(connues) if connues is not None else [s.code for s in pieces]
    for d in e.declencheurs:
        if d.genre == "piece" and not d.motif_titre:
            raise Invalide("Un déclencheur sur une pièce doit dire comment la reconnaître.")
    survenus = []
    for d in e.declencheurs:
        for s in pieces:
            if d.genre == "piece" and s.code not in depart and d.motif_titre.lower() in f"{s.titre} {s.cote or ''}".lower():
                op.dependre(s.code, "perimetre")
                survenus.append({"declencheur": d.description, "piece": s.code})
    return Sortie({"declencheurs": [d.model_dump() for d in e.declencheurs], "pieces_au_depart": depart, "survenus": survenus,
                   "reexamen_propose": bool(survenus)},
                  alertes=[f"{x['piece']} correspond au déclencheur « {x['declencheur']} » : réexamen proposé." for x in survenus])


class Decider(Entree):
    decision: Literal["suspendre", "conclure", "ecarter_sous_condition", "maintenir_ouverte", "rouvrir"] = Field(title="Décision")
    motif: str = Field(min_length=10, title="Motif", json_schema_extra={"widget": "texte_long"})
    indetermination: str | None = Field(None, title="Si rien ne départage, pièce qui aurait le plus de valeur")


@operation("M50.5", Decider, permission=droits.DECIDER, rejouable=False)
def decider(op: Op, e: Decider) -> Sortie:
    s1, s2, s4 = op.section(1), op.art.sortie(2), op.section(4)
    op.section(3)
    v = op.objet(s1["cible"])
    attendu = {"suspendre": ("blocage_documentaire", "piste_possible"), "conclure": ("reponse_etayee",), "ecarter_sous_condition": ("refutation_sous_conditions",),
               "maintenir_ouverte": ("piste_possible", "blocage_documentaire"), "rouvrir": tuple(Conclusion.__args__)}[e.decision]
    if s1["conclusion"] not in attendu:
        raise Invalide(f"« {e.decision} » ne correspond pas à la situation « {s1['conclusion']} ».")
    if e.decision == "ecarter_sous_condition" and not (s2 and s2["branches"]):
        raise EnAttente("Il faut d'abord M50.2 : fait contraire, condition et bornes.")
    hist = (op.art.sortie(5) or {}).get("historique", [])
    if e.decision == "rouvrir" and not hist:
        raise Invalide("Rien n'a encore été fermé.")
    if e.decision in ("suspendre", "maintenir_ouverte") and not e.indetermination:
        raise EnAttente("Nommez la pièce qui aurait le plus de valeur pour trancher.")
    etats = {"H": {"ecarter_sous_condition": "ecartee_sous_condition", "suspendre": "indeterminee", "rouvrir": "a_reexaminer"}, "T": {"suspendre": "en_attente", "rouvrir": "brouillon"}}
    nouvel = etats[v.objet.categorie].get(e.decision)
    if v.objet.etat == "gele":
        nouvel = None  # un test gelé reste gelé ; seule la piste est suspendue
    if nouvel and nouvel != v.objet.etat:
        depot.reviser(op.ctx, v.code, v.donnees, etat=nouvel, motif=f"M50 : {e.motif}", propager_impacts=False)
    return Sortie({"decision": e.decision, "motif": e.motif, "indetermination": e.indetermination, "auteur": op.ctx.user.nom if op.ctx.user else None,
                   "portee": s2["constat"] if s2 else "Aucune branche écartée.", "declencheurs": s4["declencheurs"],
                   "historique": [*hist, {"decision": e.decision, "motif": e.motif, "revision": op.ctx.case.revision}]})


@vues("M50")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": "Situation", "colonnes": ["Piste", "Situation", "Résultat"], "lignes": [[{"ref": s1["cible"]}, s1["conclusion"].replace("_", " "), s1["resultat"]]]})
    if (s2 := art.sortie(2)) and s2["branches"]:
        res.append({"type": "tableau", "titre": "Écartées sous condition", "colonnes": ["Hypothèse", "Fait contraire", "Condition", "Bornes", "Rouvrirait"],
                    "lignes": [[{"ref": b["branche"]}, {"ref": b["fait_contraire"]}, b["condition"], b["bornes"], b["rouvrirait"]] for b in s2["branches"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Déclencheurs", "colonnes": ["Événement attendu", "Survenu"],
                    "lignes": [[d["description"], next(({"ref": x["piece"]} for x in s4["survenus"] if x["declencheur"] == d["description"]), "non")] for d in s4["declencheurs"]]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Décisions", "colonnes": ["Décision", "Motif", "Révision"], "lignes": [[h["decision"].replace("_", " "), h["motif"], h["revision"]] for h in s5["historique"]]})
    return res
