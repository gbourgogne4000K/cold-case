"""M09 • Transformer un passage en assertions. Module de référence pour l'écriture des autres."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.analysis import concordance
from backend.domain.erreurs import EnAttente, Invalide
from backend.domain.objets import Nature, Polarite
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

Certitude = Literal["ferme", "approximative", "incertaine", "ne_sait_plus", "non_precisee"]
_NE_SAIT = re.compile(r"\b(je ne sais (plus|pas)|je ne me (rappelle|souviens) (plus|pas)|aucun souvenir|peut[- ]être)\b", re.I)
_DOUTE = re.compile(r"\b(je crois|il me semble|je pense|vers|environ|à peu près|peut[- ]être|probablement)\b", re.I)
_NEGATION = re.compile(r"\b(ne|n['’])\s*\S+.*?\b(pas|plus|jamais|aucune?|rien|personne)\b|\b(aucune?|jamais|personne)\b", re.I)


class Extraire(Entree):
    citation: str = Field(title="Passage", description="Repère de la ligne, ou de la plage de lignes, qui porte ce passage", json_schema_extra={"widget": "citation"})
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
    citation: str | None = Field(None, title="Passage exact de cette proposition", description="Repère de la ligne qui porte cet énoncé, ou d'une plage de lignes si plusieurs le portent ensemble. "
                                 "Même pièce que la fiche. Vide : le passage de la fiche", json_schema_extra={"widget": "citation"})
    fragment: str | None = Field(None, title="Mots du passage qui la portent", description="Recopiés du passage cité pour cette proposition")


class Separer(Entree):
    propositions: list[Proposition] = Field(min_length=1, title="Propositions atomiques")


@operation("M09.2", Separer)
def separer(op: Op, e: Separer) -> Sortie:
    s1 = op.section(1)
    lignes, alertes, dehors = [], [], []
    for i, p in enumerate(e.propositions, 1):
        propre = _citer_dans_la_piece(op, s1["passage"]["ref"], p.citation, i) if p.citation else None
        passage = propre or s1["passage"]
        if p.fragment:
            op.citer(passage["ref"], p.fragment)
        debut, fin = _reperes(passage["ref"])
        ici = debut if debut == fin else f"{debut}-{fin}"
        if ecrit := concordance.renvoi_different(p.enonce, debut, fin, passage["texte"]):
            raise Invalide(f"Proposition {i} : l'énoncé renvoie à « {ecrit} », mais le passage cité est {ici}. Donnez à cette proposition sa propre « citation », "
                           "sur la ligne ou la plage qui la porte, ou retirez ce renvoi de l'énoncé.", rang=i)
        lignes.append({"rang": i, "enonce": p.enonce, "fragment": p.fragment, "citation": propre and propre["ref"], "passage": propre and propre["texte"]})
        ailleurs = not _dans_la_fiche(s1, lignes[-1])
        if re.search(r"\bet\b", p.enonce):
            alertes.append(f"Proposition {i} : plusieurs verbes reliés par « et », à scinder ?")
        if passage["texte"] and concordance.sans_appui(p.enonce, passage["texte"], *([] if ailleurs else [s1["traduction"], (s1["question"] or {}).get("texte")])):
            alertes.append(f"Proposition {i} : aucun nombre ni mot important de l'énoncé ne se retrouve dans le passage cité ({ici}). Vérifiez la ligne, ou donnez à cette proposition sa propre citation.")
        dehors += [i] if ailleurs else []
    perdus = [n for n in ("question", "traduction") if s1[n]]
    if dehors and (perdus or s1["locuteur"]):
        alertes.append(f"Proposition{'s' if len(dehors) > 1 else ''} {', '.join(map(str, dehors))} : passage hors de celui de la fiche."
                       + (f" Locuteur conservé, à vérifier : {s1['locuteur']}." if s1["locuteur"] else "") + (f" Non reporté : {' et '.join(perdus)}." if perdus else ""))
    return Sortie({"propositions": lignes}, alertes=alertes)


def _reperes(ref: str) -> tuple[str, str]:
    """Premier et dernier repère d'une citation canonique."""
    a = re.split(r"[\[#]", ref.split(":", 1)[1])[0]
    m = re.fullmatch(r"([lLp]\d+)-([lLp]\d+)", a)
    return (m[1], m[2]) if m else (a, a)


def _citer_dans_la_piece(op: Op, fiche: str, ref: str, rang: int) -> dict:
    """Citation propre à une proposition, vérifiée comme les autres. Le locuteur et la famille de la fiche ne valent que pour sa pièce."""
    piece, _, ou = ref.partition(":")
    if "@" not in piece and piece == fiche.split("@")[0]:
        ref = f"{fiche.split(':')[0]}:{ou}"
    c = op.citer(ref)
    if c["ref"].split(":")[0] != fiche.split(":")[0]:
        raise Invalide(f"Proposition {rang} : sa citation vise une autre pièce, ou une autre version, que la fiche. Ouvrez une nouvelle fiche pour ce passage.", rang=rang)
    return c


def _passage(s1: dict, p: dict) -> dict:
    """Passage qui porte une proposition : le sien, sinon celui de la fiche. Les sections antérieures à ce champ n'ont que le second."""
    return {"ref": p["citation"], "texte": p["passage"]} if p.get("citation") else s1["passage"]


def _dans_la_fiche(s1: dict, p: dict) -> bool:
    return not p.get("citation") or p["passage"] in s1["passage"]["texte"]


class Codage(Entree):
    rang: int = Field(ge=1, title="Proposition n°")
    nature: Nature = Field(title="Nature")


class Coder(Entree):
    codages: list[Codage] = Field(min_length=1, title="Nature de chaque proposition")


@operation("M09.3", Coder)
def coder(op: Op, e: Coder) -> Sortie:
    s1, props = op.section(1), {p["rang"]: p for p in op.section(2)["propositions"]}
    res = {}
    for c in e.codages:
        if c.rang not in props:
            raise Invalide(f"Proposition {c.rang} inconnue.")
        if _passage(s1, props[c.rang])["texte"].rstrip(" »\"").endswith("?") and c.nature != "question":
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
        t = props[a.rang]["fragment"] or _passage(s1, props[a.rang])["texte"]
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
    codes = []
    for p in props:
        passage, ici = _passage(s1, p), _dans_la_fiche(s1, p)
        a = {k: v for k, v in attrs[p["rang"]].items() if k != "rang"}
        v = op.creer("A", {"enonce": p["enonce"], "citation": passage["ref"], "extrait": p["fragment"] or passage["texte"],
                           "nature": natures[p["rang"]], "locuteur": s1["locuteur"], "famille": e.famille, "traduction": s1["traduction"] if ici else None,
                           "question_adjacente": (s1["question"] or {}).get("ref") if ici else None, "reserve": s1["reserve"], **a},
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
        res.append({"type": "tableau", "titre": "Propositions", "colonnes": ["N°", "Énoncé", "Passage cité", "Nature", "Polarité", "Certitude", "Assertion"],
                    "lignes": [[p["rang"], p["enonce"], {"ref": _passage(s1, p)["ref"]}, nat.get(p["rang"]), att.get(p["rang"], {}).get("polarite"),
                                att.get(p["rang"], {}).get("certitude"), {"ref": cod[p["rang"]]} if p["rang"] in cod else None] for p in props]})
    return res
