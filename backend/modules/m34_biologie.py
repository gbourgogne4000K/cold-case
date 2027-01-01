"""M34 • Séparer origine biologique et activité : quatre champs étanches, limités au texte du rapport."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

C = {"widget": "citation"}
CHAMPS = ("contribution", "nature_du_materiau", "mode_de_depot", "periode_de_depot", "activite")
Champ = Literal["contribution", "nature_du_materiau", "mode_de_depot", "periode_de_depot", "activite"]
LIB = {"contribution": "Contribution possible", "nature_du_materiau": "Nature du matériau", "mode_de_depot": "Mode de dépôt", "periode_de_depot": "Période du dépôt", "activite": "Activité"}
CULPABILITE = re.compile(r"\b(coupable|culpabilité|auteur des faits|a commis|probabilité (que|qu['’])\s*(il|elle|la personne|le suspect))", re.I)


# Mots qu'un passage doit contenir pour pouvoir traiter du champ. Condition nécessaire, jamais suffisante : la relecture reste humaine.
PROPRE = {
    "nature_du_materiau": re.compile(r"salive|sang|sperme|épithél|cheveu|poil|cellul|matériau|matériel biologique|fluide|sécrétion|tissu", re.I),
    "mode_de_depot": re.compile(r"dépôt|dépos|transfert|contact|projection|frottement|essuy|éclabouss", re.I),
    "periode_de_depot": re.compile(r"\bdat(e|é|ation)|ancienneté|récent|période|délai|avant|après|moment du dépôt", re.I),
    "activite": re.compile(r"activité|action|geste|manipul|port(ait|é|er) |frapp|saisi|tenu|usage|utilis", re.I),
}


class Rapport(Entree):
    conclusion: str = Field(title="Passage de la conclusion", json_schema_extra=C)
    texte: str = Field(min_length=5, title="Conclusion recopiée", description="Vérifiée mot à mot")
    echantillon: str = Field(min_length=1, title="Échantillon")
    date: str | None = Field(None, title="Date du rapport")
    methode: str | None = Field(None, title="Méthode rapportée")
    personnes_comparees: list[str] = Field(default=[], title="Personnes codées comparées", json_schema_extra={"widget": "ref:ENT"})
    reserves: list[str] = Field(default=[], title="Passages des réserves", json_schema_extra=C)
    complement: str | None = Field(None, title="Passage d'un complément", json_schema_extra=C)


@operation("M34.1", Rapport)
def rapport(op: Op, e: Rapport) -> Sortie:
    c = op.citer(e.conclusion, e.texte)
    for p in e.personnes_comparees:
        op.objet(p, "ENT")
    rs = [op.citer(r) for r in e.reserves]
    return Sortie({**e.model_dump(), "conclusion": c["ref"], "contexte": c["texte"], "reserves": rs, "complement": op.citer(e.complement) if e.complement else None},
                  alertes=[t for v, t in ((e.methode, "Méthode non rapportée."), (e.reserves, "Aucune réserve relevée : vérifiez le rapport complet.")) if not v], titre=f"Échantillon {e.echantillon}")


class Distinction(Entree):
    champ: Champ = Field(title="Champ")
    conclusion: str = Field(min_length=3, title="Ce que dit le rapport sur ce champ")
    citation: str = Field(title="Passage qui traite expressément de ce champ", json_schema_extra=C)


class Distinguer(Entree):
    distinctions: list[Distinction] = Field(min_length=1, title="Champs traités par le rapport")


@operation("M34.2", Distinguer)
def distinguer(op: Op, e: Distinguer) -> Sortie:
    s1 = op.section(1)
    vus: dict[str, dict] = {}
    contributions = [op.citer(d.citation)["ref"] for d in e.distinctions if d.champ == "contribution"]
    for d in e.distinctions:
        if d.champ in vus:
            raise Invalide(f"« {LIB[d.champ]} » est saisi deux fois.")
        if CULPABILITE.search(d.conclusion):
            raise Invalide("Un résultat biologique ne se convertit pas en attribution d'un acte.")
        ref = op.citer(d.citation)["ref"]
        texte = op.citer(d.citation)["texte"]
        if d.champ != "contribution" and not PROPRE[d.champ].search(texte):
            raise Invalide(f"Ce passage ne traite pas de « {LIB[d.champ]} ». Citez un passage propre à ce champ ou laissez-le indéterminé.")
        if d.champ != "contribution" and ref.split("[")[0] in {c.split("[")[0] for c in contributions}:
            raise Invalide(f"Le même passage établit déjà la contribution : il ne vaut pas aussi pour « {LIB[d.champ]} ».")
        vus[d.champ] = {"conclusion": d.conclusion, "citation": ref, "etat": "traité par le rapport"}
    return Sortie({"champs": {c: vus.get(c, {"conclusion": "indéterminé", "citation": None, "etat": "indéterminé"}) for c in CHAMPS}, "niveau": f"échantillon {s1['echantillon']}", "attribution_de_l_acte": "indéterminée"},
                  alertes=[f"Non traités par le rapport : {', '.join(LIB[c].lower() for c in CHAMPS if c not in vus)}."] if len(vus) < len(CHAMPS) else [])


class Limite(Entree):
    genre: Literal["melange", "qualite", "controle", "comparaison", "quantite"] = Field(title="Genre")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Limites(Entree):
    support: Literal["rapport_complet", "extrait", "resume"] = Field(title="Support consulté")
    limites: list[Limite] = Field(default=[], title="Limites décrites par le rapport")


@operation("M34.3", Limites)
def limites(op: Op, e: Limites) -> Sortie:
    op.section(1)
    if not e.limites and e.support == "rapport_complet":
        raise EnAttente("Un rapport complet décrit ses limites : relevez-les, ou indiquez que vous lisez un extrait.")
    ls = [{"genre": x.genre, **op.citer(x.citation)} for x in e.limites]
    return Sortie({"support": e.support, "limites": ls}, "realisee" if e.support == "rapport_complet" else "partielle",
                  "" if e.support == "rapport_complet" else "Lecture d'un extrait ou d'un résumé : aucune expertise ne peut en être tirée.")


class Scenario(Entree):
    genre: Literal["depot_pertinent", "contact_ordinaire_anterieur", "transfert_indirect", "manipulation_ulterieure"] = Field(title="Scénario")
    suppose: str = Field(min_length=5, title="Ce qu'il suppose")
    observation: str = Field(min_length=5, title="Observation qui le différencierait")
    appui: str | None = Field(None, title="Passage déjà disponible", json_schema_extra=C)


class Scenarios(Entree):
    scenarios: list[Scenario] = Field(min_length=2, title="Scénarios de dépôt")


@operation("M34.4", Scenarios)
def scenarios(op: Op, e: Scenarios) -> Sortie:
    op.section(2)
    if len({s.observation.casefold() for s in e.scenarios}) != len(e.scenarios):
        raise Invalide("Deux scénarios prévoient la même observation : elle ne les différencie pas.")
    res = [{**s.model_dump(), "appui": op.citer(s.appui)["ref"] if s.appui else None, "etat": "documenté en partie" if s.appui else "à documenter"} for s in e.scenarios]
    man = [g for g in ("depot_pertinent", "contact_ordinaire_anterieur", "transfert_indirect", "manipulation_ulterieure") if g not in {s.genre for s in e.scenarios}]
    return Sortie({"scenarios": res}, "partielle" if man else "realisee", "Scénarios non examinés : " + ", ".join(m.replace("_", " ") for m in man) if man else "")


class Portee(Entree):
    exclusions: list[str] = Field(default=[], title="Personnes exclues par la comparaison", json_schema_extra={"widget": "ref:ENT"})
    chiffre: str | None = Field(None, title="Chiffre d'expertise, tel qu'écrit")
    propositions_d_origine: list[str] = Field(default=[], title="Les deux propositions comparées par l'expert")
    citation_chiffre: str | None = Field(None, title="Passage", json_schema_extra=C)
    questions: list[str] = Field(min_length=1, title="Questions ouvertes pour le spécialiste")


@operation("M34.5", Portee)
def portee(op: Op, e: Portee) -> Sortie:
    s1 = op.section(1)
    if hors := [x for x in e.exclusions if x not in s1["personnes_comparees"]]:
        raise Invalide(f"{hors[0]} n'a pas été comparée : elle ne peut pas être exclue.")
    if e.chiffre:
        if len(e.propositions_d_origine) != 2 or not e.citation_chiffre:
            raise Invalide("Un chiffre d'expertise se cite avec ses deux propositions d'origine et son passage.")
        if any(CULPABILITE.search(p) for p in e.propositions_d_origine):
            raise Invalide("Ces propositions portent sur un acte : reprenez celles du rapport.")
        op.citer(e.citation_chiffre, e.chiffre)
    return Sortie({**e.model_dump(), "portee_des_exclusions": f"limitée à l'échantillon {s1['echantillon']} et à la comparaison effectuée" if e.exclusions else "aucune exclusion"})


@vues("M34")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "citation", "titre": f"Conclusion, échantillon {s1['echantillon']}", "ref": s1["conclusion"], "texte": s1["texte"]})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "Ce que le rapport établit, champ par champ", "colonnes": ["Champ", "Conclusion", "Passage"],
                    "lignes": [[LIB[c], s2["champs"][c]["conclusion"], {"ref": s2["champs"][c]["citation"]} if s2["champs"][c]["citation"] else None] for c in CHAMPS] + [["Attribution de l'acte", s2["attribution_de_l_acte"], None]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Scénarios de dépôt", "colonnes": ["Scénario", "Suppose", "Différencié par", "État"], "lignes": [[s["genre"].replace("_", " "), s["suppose"], s["observation"], s["etat"]] for s in s4["scenarios"]]})
    if s5 := art.sortie(5):
        res.append({"type": "liste", "titre": "Questions au spécialiste", "elements": s5["questions"]})
    return res
