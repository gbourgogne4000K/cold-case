"""Analyse de surface des entretiens : questions, réponses, nuances, corrections, détails introduits. Fonctions pures, règles lisibles.

Ces règles proposent et signalent. Elles ne jugent ni la mémoire ni la sincérité de quelqu'un.

Objet ENTR partagé par M13 à M16 :
  {personne, source, date, date_faits, delai_jours, participants, langue, interprete, support, conservation,
   segments: [{ref, role, locuteur, type, question}], details: [...], expositions: [...], vulnerabilite: {...} | null}
"""
from __future__ import annotations

import re
from fractions import Fraction

from backend.analysis import temps

from .recherche import sans_accent

VERSION = "1.0"
_ESP = r"[\s\u00a0\u202f]*"
_HEURE = re.compile(rf"(?<![\w:,.])\d{{1,2}}{_ESP}(?:h|heures?)(?:{_ESP}\d{{2}}(?!\d))?(?:{_ESP}(?:min|mn|minutes?)(?!\w))?(?:{_ESP}\d{{1,2}}{_ESP}(?:s|secondes?))?(?!\w)"
                    r"|(?<![\d:])\d{1,2}:\d{2}(?::\d{2})?(?![\d:])", re.I)
_LOCUTEUR = re.compile(r"^\s*(?P<l>Q|R|Question|R[ée]ponse|Enqu[êe]teur|Enqu[êe]trice|T[ée]moin|[A-ZÉÈ][\w-]{0,24})\s*(?:[:]|\s[-–—]\s)\s*(?P<t>.+)$", re.S)
_ENQUETEUR = re.compile(r"^(q|question|enqu[êe]teur|enqu[êe]trice|juge|policier|gendarme|avocat)$", re.I)
_FERMEE = re.compile(r"(?<!\w)(avez|aviez|êtes|étiez|est|était|a|ont|savez|portait|portiez|voyiez|y avait|y a)-(vous|t-il|t-elle|il|elle|ils|elles|ce)(?!\w)|\best-ce qu(e|['’])", re.I)
_OUVERTE = re.compile(r"\b(que|qu['’]est-ce|quoi|comment|pourquoi|racontez|d[ée]crivez|expliquez|dites|o[ùu]|quand|combien|quel(le)?s?|qui)\b", re.I)
_CHOIX = re.compile(r"(?<!\w)ou(?!\w)(?! bien pas)", re.I)
_REFORMULE = re.compile(r"\b(donc|si je comprends|si je r[ée]sume|vous (me )?dites (donc|bien)|autrement dit|vous confirmez|c['’]est bien)\b", re.I)
_AMBIGU = re.compile(r"^\W*(oui|si|ouais|hum+|mmh+|euh+|peut-être|sans doute|probablement|c['’]est possible|possible|d['’]accord|je crois|je suppose|si vous le dites|admettons)"
                     r"(\W+(oui|peut-être|je crois|sans doute|c['’]est possible|possible|hum+|euh+))*\W*$", re.I)
NUANCES = {
    "absence de souvenir": re.compile(r"\bje ne (sais|me rappelle|me souviens|me rappelle) (plus|pas)\b|\baucun souvenir\b", re.I),
    "doute": re.compile(r"(?<!\w)(peut-être|je crois|il me semble|je pense|sans doute|probablement|je suppose|possible)(?!\w)", re.I),
    "approximation": re.compile(r"(?<!\w)(vers|environ|à peu près|aux alentours|autour de|presque|entre)(?!\w)", re.I),
    "ouï-dire": re.compile(r"\b(on m['’]a dit|on m['’]a raconté|j['’]ai (appris|entendu dire|lu)|il para[iî]t|d['’]apr[èe]s (?!la pendule|l['’]horloge|ma montre)|para[iî]t-il|selon)", re.I),
}
CORRECTION = re.compile(r"(?<!\w)(non,? pardon|pardon|je (me )?(rectifie|corrige|reprends|suis tromp[ée]e?|trompe)|je me suis tromp[ée]e?|plutôt|en fait|finalement|c['’]était plutôt|erreur de ma part|je reviens sur)(?!\w)", re.I)
MARQUES = {
    "silence": re.compile(r"[\[(]\s*(silence|pause|long silence)[^\])]*[\])]", re.I),
    "ellipse": re.compile(r"\[\s*(?:…|\.\.\.)\s*\]|(?<!\w)\(\s*(?:…|\.\.\.)\s*\)"),
    "inaudible": re.compile(r"[\[(]\s*(inaudible|incompr[ée]hensible|illisible|mot perdu)[^\])]*[\])]", re.I),
    "chevauchement": re.compile(r"[\[(]\s*(chevauchement|parlent en même temps|interruption|coupe la parole)[^\])]*[\])]|//"),
    "traduction": re.compile(r"[\[(]\s*(traduit|traduction|interpr[èe]te)[^\])]*[\])]", re.I),
    "coupure": re.compile(r"[\[(]\s*(coupure|interruption de l['’]enregistrement|fin de bande|reprise)[^\])]*[\])]", re.I),
}
_MOT = re.compile(r"\w+")
_VIDES = frozenset("le la les l un une des du de d a à au aux et ou en dans sur sous ce cet cette ces il elle on je vous nous ils elles y est etait avait avez vu ai as que qui quoi ne pas se s n c qu".split())


def heures(texte: str) -> list[dict]:
    """Heures écrites, « 21h07 » compris, en secondes exactes depuis 0 h."""
    res = []
    for m in _HEURE.finditer(texte):
        try:
            v = temps.lire_heure(m[0])
        except ValueError:
            v = None
        res.append({"texte": m[0], "secondes": v, "debut": m.start(), "fin": m.end()})
    return res


def locuteur(texte: str) -> tuple[str | None, str]:
    """Étiquette de locuteur en tête de ligne, et parole sans elle."""
    m = _LOCUTEUR.match(texte)
    return (m["l"], m["t"].strip()) if m else (None, texte.strip())


def est_question(texte: str) -> bool:
    l, t = locuteur(texte)
    return bool(l and _ENQUETEUR.match(l)) or t.rstrip(" »\"\u00a0").endswith("?")


def genre_question(texte: str) -> str:
    """ouverte, fermee, choix ou reformulation."""
    t = locuteur(texte)[1]
    if _REFORMULE.search(t):
        return "reformulation"
    fermee = _FERMEE.search(t)
    if _CHOIX.search(t) and t.rstrip(" »\"\u00a0").endswith("?") and not re.match(r"\W*o[ùu]", t, re.I):
        return "choix"
    ouverte = _OUVERTE.search(t)
    if fermee and not (ouverte and ouverte.start() < fermee.start()):
        return "fermee"
    return "ouverte" if ouverte else "fermee"


def est_ambigue(texte: str) -> bool:
    return _AMBIGU.match(locuteur(texte)[1]) is not None


def classer(reponse: str, question: str | None) -> tuple[str, str]:
    """Type de réponse proposé et raison, à partir de la question immédiatement précédente."""
    if question is None:
        return "souvenir_spontane", "aucune question juste avant"
    genre = genre_question(question)
    if est_ambigue(reponse):
        return ("acquiescement_ambigu", "réponse brève et incertaine à une question") if genre != "ouverte" else ("relance_ouverte", "réponse brève à une question ouverte")
    if genre == "choix":
        return "choix_impose", "la question propose les réponses"
    if genre == "reformulation":
        return "reformulation", "l'enquêteur reformule avant la réponse"
    return "relance_ouverte" if genre == "ouverte" else "reponse_a_question_fermee", f"question {genre}"


def porte(texte: str, detail: str) -> bool:
    """Tous les mots pleins du détail sont dans le texte, accents, casse et pluriel en s mis à part."""
    def racines(t):
        return {m.rstrip("s") or m for m in _MOT.findall(sans_accent(t))}
    cherche = {m for m in racines(detail) if m not in _VIDES}
    return bool(cherche) and cherche <= racines(texte)


def nuances(texte: str) -> list[dict]:
    return [{"nature": n, "mots": m.group().strip()} for n, r in NUANCES.items() for m in r.finditer(texte)]


def marques(texte: str) -> list[dict]:
    return [{"nature": n, "texte": m.group().strip()} for n, r in MARQUES.items() for m in r.finditer(texte)]


_NEG = re.compile(r"(?<!\w)(n['’](?=\w)|ne|pas|jamais|aucune?|rien|plus|sans|non)(?!\w)", re.I)


def mots_decisifs(texte: str) -> dict[str, list]:
    """Négations, nombres et heures : ce qu'une note ou une synthèse perd le plus dangereusement."""
    hs = heures(texte)
    reste = list(texte)
    for h in hs:
        reste[h["debut"]:h["fin"]] = " " * (h["fin"] - h["debut"])
    nu = "".join(reste)
    return {"heure": sorted({str(h["secondes"]) for h in hs if h["secondes"] is not None}), "nombre": sorted({n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", nu)}),
            "negation": ["oui"] if _NEG.search(re.sub(r"(?i)\bsans doute\b|\bnon,? pardon\b", "", nu)) else []}


def ecarts_de_version(reference: str, autre: str) -> list[dict]:
    """Ce que l'autre version perd ou ajoute sur ces points par rapport à la référence."""
    a, b, res = mots_decisifs(reference), mots_decisifs(autre), []
    for genre in a:
        for sens, x, y in (("absent", a, b), ("ajoute", b, a)):
            perdus = [v for v in x[genre] if v not in y[genre]]
            if perdus:
                res.append({"genre": genre, "sens": sens, "valeurs": [temps.afficher_heure(Fraction(v)) for v in perdus] if genre == "heure" else [] if genre == "negation" else perdus})
    return res


def valeur_heure(v: str) -> Fraction | None:
    try:
        return temps.lire_heure(v)
    except ValueError:
        return None


def dans_le_texte(valeur: str, texte: str) -> bool:
    """La valeur codée se lit-elle dans l'extrait ? Une heure se compare en secondes, le reste mot à mot."""
    h = valeur_heure(valeur)
    if h is not None:
        return any(x["secondes"] == h for x in heures(texte))
    return porte(texte, valeur)


def evolution(avant: dict | None, apres: dict) -> str:
    """Compare deux états d'un même point : {demande, repondu, valeur, polarite}. Absence de question, silence et négation restent distincts."""
    if avant is None:
        return "premiere_mention" if apres["repondu"] else "non_demande" if not apres["demande"] else "demande_sans_reponse"
    if not apres["repondu"]:
        return ("omission" if apres["demande"] else "non_demande") if avant["repondu"] else ("non_demande" if not apres["demande"] else "demande_sans_reponse")
    if not avant["repondu"]:
        return "apparition_tardive" if avant["demande"] else "premiere_mention"
    if apres["valeur"] is None or avant["valeur"] is None:
        return "indetermine"
    meme = _egales(avant["valeur"], apres["valeur"])
    if {avant["polarite"], apres["polarite"]} == {"affirmative", "negative"}:
        return "dementi" if meme else "inversion"
    if "indeterminee" in (avant["polarite"], apres["polarite"]) and avant["polarite"] != apres["polarite"]:
        return "certitude_modifiee"
    if meme:
        return "stabilite"
    if valeur_heure(avant["valeur"]) is None and porte(apres["valeur"], avant["valeur"]):
        return "precision"
    if valeur_heure(apres["valeur"]) is None and porte(avant["valeur"], apres["valeur"]):
        return "perte_de_precision"
    return "variation"


def _egales(a: str, b: str) -> bool:
    ha, hb = valeur_heure(a), valeur_heure(b)
    return ha == hb if ha is not None and hb is not None else porte(a, b) and porte(b, a)


# Évolutions qui opposent deux dires, à la différence d'un silence ou d'une question jamais posée.
OPPOSEES = ("variation", "inversion", "dementi")
