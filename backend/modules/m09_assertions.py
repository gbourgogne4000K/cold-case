"""M09 • Transformer un passage en assertions. Module de référence pour l'écriture des autres."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.domain.objets import Nature, Polarite
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

Certitude = Literal["ferme", "approximative", "incertaine", "ne_sait_plus", "non_precisee"]
_NE_SAIT = re.compile(r"\b(je ne sais (plus|pas)|je ne me (rappelle|souviens) (plus|pas)|aucun souvenir|peut[- ]être)\b", re.I)
_DOUTE = re.compile(r"\b(je crois|il me semble|je pense|vers|environ|à peu près|peut[- ]être|probablement)\b", re.I)
_NEGATION = re.compile(r"\b(ne|n['’])\s*\S+.*?\b(pas|plus|jamais|aucune?|rien|personne)\b|\b(aucune?|jamais|personne)\b", re.I)


class Extraire(Entree):
    citation: str = Field(title="Passage", description="Repère du passage, par exemple S001@1:L02", json_schema_extra={"widget": "citation"})
    texte: str | None = Field(None, title="Texte exact", description="Vérifié mot à mot contre le support")
    locuteur: str | None = Field(None, title="Locuteur")
    question: str | None = Field(None, title="Question adjacente", description="Repère de la question posée juste avant", json_schema_extra={"widget": "citation"})
    reserve: str | None = Field(None, title="Réserve utile")
    traduction: str | None = Field(None, title="Traduction", description="Conservée à côté de l'original, jamais à sa place")


@operation("M09.1", Extraire)
def extraire(op: Op, e: Extraire) -> Sortie:
    passage = op.citer(e.citation, e.texte)
    question = op.citer(e.question) if e.question else None
    alertes = []
    if question is None and passage["texte"].rstrip(" »\"").endswith("?"):
        alertes.append("Le passage est une question : il ne vaut pas réponse.")
    return Sortie({"passage": passage, "locuteur": e.locuteur, "question": question, "reserve": e.reserve, "traduction": e.traduction},
                  alertes=alertes, titre=f"Assertions tirées de {passage['ref']}")


class Proposition(Entree):
    enonce: str = Field(min_length=3, title="Proposition vérifiable")
    fragment: str | None = Field(None, title="Mots du passage qui la portent")


class Separer(Entree):
    propositions: list[Proposition] = Field(min_length=1, title="Propositions atomiques")


@operation("M09.2", Separer)
def separer(op: Op, e: Separer) -> Sortie:
    passage = op.section(1)["passage"]
    lignes = []
    for i, p in enumerate(e.propositions, 1):
        if p.fragment:
            op.citer(passage["ref"], p.fragment)
        lignes.append({"rang": i, "enonce": p.enonce, "fragment": p.fragment})
    alertes = [f"Proposition {x['rang']} : plusieurs verbes reliés par « et », à scinder ?" for x in lignes if re.search(r"\bet\b", x["enonce"])]
    return Sortie({"propositions": lignes}, alertes=alertes)


class Codage(Entree):
    rang: int = Field(ge=1, title="Proposition n°")
    nature: Nature = Field(title="Nature")


class Coder(Entree):
    codages: list[Codage] = Field(min_length=1, title="Nature de chaque proposition")


@operation("M09.3", Coder)
def coder(op: Op, e: Coder) -> Sortie:
    s1, props = op.section(1), {p["rang"]: p for p in op.section(2)["propositions"]}
    est_question = s1["passage"]["texte"].rstrip(" »\"").endswith("?")
    res = {}
    for c in e.codages:
        if c.rang not in props:
            raise Invalide(f"Proposition {c.rang} inconnue.")
        if est_question and c.nature != "question":
            raise Invalide("Le contenu d'une question ne peut pas devenir une réponse.", rang=c.rang)
        res[c.rang] = c.nature
    manquent = sorted(set(props) - set(res))
    return Sortie({"natures": [{"rang": r, "nature": n} for r, n in sorted(res.items())]},
                  "partielle" if manquent else "realisee", f"Propositions sans nature : {manquent}" if manquent else "")


class Attributs(Entree):
    rang: int = Field(ge=1, title="Proposition n°")
    sujet: str | None = Field(None, title="Sujet")
    action: str | None = Field(None, title="Action")
    objet: str | None = Field(None, title="Objet")
    lieu: str | None = Field(None, title="Lieu")
    temps: str | None = Field(None, title="Temps, tel qu'écrit")
    polarite: Polarite = Field(title="Polarité")
    certitude: Certitude = Field(title="Degré de certitude")


class Conserver(Entree):
    attributs: list[Attributs] = Field(min_length=1, title="Attributs")


@operation("M09.4", Conserver)
def conserver(op: Op, e: Conserver) -> Sortie:
    s1, props = op.section(1), {p["rang"]: p for p in op.section(2)["propositions"]}
    lignes, alertes = [], []
    for a in e.attributs:
        if a.rang not in props:
            raise Invalide(f"Proposition {a.rang} inconnue.")
        t = props[a.rang]["fragment"] or s1["passage"]["texte"]
        if _NE_SAIT.search(t) and a.certitude in ("ferme", "non_precisee"):
            raise Invalide("Le passage exprime une absence de souvenir ou un doute : la certitude ne peut pas être ferme.", rang=a.rang)
        if _NE_SAIT.search(t) and a.certitude == "ne_sait_plus" and a.polarite != "indeterminee":
            raise Invalide("« Je ne sais plus » n'affirme ni ne nie : la polarité doit rester indéterminée.", rang=a.rang)
        if _NEGATION.search(t) and a.polarite == "affirmative" and not _NE_SAIT.search(t):
            alertes.append(f"Proposition {a.rang} : le passage contient une négation, vérifiez la polarité affirmative.")
        if _DOUTE.search(t) and a.certitude == "ferme":
            alertes.append(f"Proposition {a.rang} : le passage contient une réserve, vérifiez la certitude ferme.")
        lignes.append(a.model_dump())
    manquent = sorted(set(props) - {x["rang"] for x in lignes})
    return Sortie({"attributs": lignes}, "partielle" if manquent else "realisee",
                  f"Propositions sans attributs : {manquent}" if manquent else "", alertes)


class Lier(Entree):
    famille: str | None = Field(None, title="Famille d'origine", json_schema_extra={"widget": "ref:G"})


@operation("M09.5", Lier, rejouable=False)
def lier(op: Op, e: Lier) -> Sortie:
    s1 = op.section(1)
    natures = {x["rang"]: x["nature"] for x in op.section(3)["natures"]}
    attrs = {x["rang"]: x for x in op.section(4)["attributs"]}
    deja = op.art.sortie(5)
    if deja:
        raise Invalide("Ces assertions existent déjà. Révisez-les une par une.", assertions=[a["code"] for a in deja["assertions"]])
    if e.famille:
        op.objet(e.famille, "G", nature="famille")
    props = op.section(2)["propositions"]
    if any(p["rang"] not in natures or p["rang"] not in attrs for p in props):
        raise EnAttente("Chaque proposition doit avoir sa nature et ses attributs.")
    passage, codes = s1["passage"], []
    for p in props:
        a = {k: v for k, v in attrs[p["rang"]].items() if k != "rang"}
        v = op.creer("A", {"enonce": p["enonce"], "citation": passage["ref"], "extrait": p["fragment"] or passage["texte"],
                           "nature": natures[p["rang"]], "locuteur": s1["locuteur"], "famille": e.famille, "traduction": s1["traduction"],
                           "question_adjacente": (s1["question"] or {}).get("ref"), "reserve": s1["reserve"], **a},
                     titre=p["enonce"][:200], etat="a_examiner", deps=[passage["ref"], *([e.famille] if e.famille else [])])
        codes.append({"rang": p["rang"], "code": v.code, "citation": passage["ref"], "famille": e.famille})
    return Sortie({"assertions": codes}, alertes=[] if e.famille else ["Aucune famille d'origine : l'indépendance reste inconnue (voir M08)."])


@vues("M09")
def _vues(art: Artefact) -> list[dict]:
    s1, res = art.sortie(1), []
    if s1:
        res.append({"type": "citation", "titre": "Passage", "ref": s1["passage"]["ref"], "texte": s1["passage"]["texte"], "locuteur": s1["locuteur"]})
    props = (art.sortie(2) or {}).get("propositions", [])
    if props:
        nat = {x["rang"]: x["nature"] for x in (art.sortie(3) or {}).get("natures", [])}
        att = {x["rang"]: x for x in (art.sortie(4) or {}).get("attributs", [])}
        cod = {x["rang"]: x["code"] for x in (art.sortie(5) or {}).get("assertions", [])}
        res.append({"type": "tableau", "titre": "Propositions", "colonnes": ["N°", "Énoncé", "Nature", "Polarité", "Certitude", "Assertion"],
                    "lignes": [[p["rang"], p["enonce"], nat.get(p["rang"]), att.get(p["rang"], {}).get("polarite"),
                                att.get(p["rang"], {}).get("certitude"), {"ref": cod[p["rang"]]} if p["rang"] in cod else None] for p in props]})
    return res
