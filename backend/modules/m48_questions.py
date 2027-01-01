"""M48 • Préparer des questions non suggestives. Un guide réservé au professionnel habilité, jamais un contact."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

COULEURS = r"\b(roug|bleu|vert|jaun|noir|blanc|blanch|gris|marron|brun|orang|ros|violet|beig)(e|s|es|he|hes|te|tes)?\b"
HEURE = r"\b\d{1,2}\s*(h|heures?|:)\s*(\d{2})?\b|\b(midi|minuit)\b"
FERMEE = r"^\s*(avez|aviez|était|étiez|est-ce|a-t|êtes|y a|n['’]avez|n['’]était|savez|pouviez)\b|\b(avez|aviez)-vous\b"
OUVRE = r"\b(comment|quand|où|d['’]où|pourquoi|combien|que|qui|quoi|quel(le)?s?|lequel|laquelle)\b|\bqu['’]"


def fermee(question: str) -> bool:
    """Une phrase au moins appelle un oui ou un non. « Comment en avez-vous eu connaissance ? » reste ouverte : le mot interrogatif précède."""
    for p in re.split(r"[.?!;]", question):
        m = re.search(FERMEE, p, re.I)
        if m and not re.search(OUVRE, p[:m.start()], re.I):
            return True
    return False


STOP = {"vous", "avez", "êtes", "était", "dans", "avec", "pour", "cette", "quel", "quelle", "comment", "quand", "passage", "moment", "rappelez", "souvenez"}


def _mots(t: str) -> set[str]:
    return {m.lower() for m in re.findall(r"[^\W\d_]{4,}", t)} - STOP


def suggestions(question: str, sensibles: list[str] = ()) -> list[dict]:
    """Détails qu'une question apporte d'elle-même : couleur, heure, nom propre, terme déjà signalé, forme fermée."""
    res = [{"terme": m.group(0), "genre": "couleur"} for m in re.finditer(COULEURS, question, re.I)]
    res += [{"terme": m.group(0).strip(), "genre": "heure"} for m in re.finditer(HEURE, question, re.I)]
    res += [{"terme": m.group(0), "genre": "nom propre"} for m in re.finditer(r"(?<=[a-zà-ÿ,’'] )[A-ZÉÈÀ][\wà-ÿ-]+", question)]
    res += [{"terme": s, "genre": "détail signalé"} for s in sensibles if re.search(rf"(?<!\w){re.escape(s)}(?!\w)", question, re.I)]
    if fermee(question):
        res.append({"terme": question.split()[0], "genre": "question fermée"})
    return res


class Point(Entree):
    point: str = Field(min_length=5, title="Point matériel encore ouvert")
    mots_cles: list[str] = Field(min_length=1, title="Mots à chercher dans les auditions")
    audition_complete_consultee: bool = Field(title="Version complète de l'audition consultée")


@operation("M48.1", Point)
def point(op: Op, e: Point) -> Sortie:
    trouves = []
    for v in op.lister("A"):
        t = f"{v.donnees['enonce']} {v.donnees['extrait']}".lower()
        if v.donnees["nature"] in ("declaration", "propos_rapporte", "observation") and any(m.lower() in t for m in e.mots_cles):
            op.dependre(v.code)   # l'extrait est recopié : la fiche suit les droits de l'assertion
            trouves.append({"assertion": v.code, "citation": v.donnees["citation"], "extrait": v.donnees["extrait"], "locuteur": v.donnees["locuteur"]})
    return Sortie({**e.model_dump(), "reponses_existantes": trouves}, "realisee" if e.audition_complete_consultee else "partielle",
                  "" if e.audition_complete_consultee else "Consultez d'abord la version complète de l'échange.",
                  ["Une audition existante traite déjà ce point."] if trouves else [], titre=e.point[:200])


class Relance(Entree):
    question: str = Field(min_length=5, title="Relance ouverte")
    theme: Literal["contexte", "perception", "ordre", "connaissance", "reperes"] = Field(title="Thème")
    lacune: str = Field(min_length=5, title="Lacune qui la justifie")


class Guide(Entree):
    deja_evoque: bool = Field(title="Le passage a déjà été évoqué par la personne")
    invitation: str = Field(min_length=10, title="Invitation au récit libre")
    relances: list[Relance] = Field(min_length=1, title="Relances ouvertes")


@operation("M48.2", Guide)
def guide(op: Op, e: Guide) -> Sortie:
    op.section(1)
    if fermee(e.invitation):
        raise Invalide("L'invitation doit ouvrir un récit, pas appeler un oui ou un non.")
    if not e.deja_evoque and re.search(r"\bce (passage|moment|jour)|cette\b", e.invitation, re.I):
        raise Invalide("La personne n'a pas évoqué ce passage : l'invitation ne peut pas le supposer.")
    return Sortie(e.model_dump(), titre=None)


class Origine(Entree):
    comment_su: str = Field(min_length=10, title="Question sur l'origine du détail")
    reperes_date: str = Field(min_length=10, title="Question sur les repères de datation")
    vecu_ou_appris: str = Field(min_length=10, title="Question séparant le vécu de l'appris")


@operation("M48.3", Origine)
def origine(op: Op, e: Origine) -> Sortie:
    op.section(2)
    for q in (e.comment_su, e.reperes_date, e.vecu_ou_appris):
        if fermee(q):
            raise Invalide(f"Question fermée : « {q} ».")
    if not re.search(r"appri|entend|lu\b|racont|par la suite|ensuite", e.vecu_ou_appris, re.I):
        raise Invalide("La question doit distinguer ce qui a été vécu de ce qui a été appris ensuite.")
    return Sortie(e.model_dump())


class Nettoyer(Entree):
    questions: list[str] = Field(default=[], title="Autres questions envisagées")
    details_sensibles: list[str] = Field(default=[], title="Détails à ne pas apporter", description="Noms, objets, caractéristiques")


@operation("M48.4", Nettoyer)
def nettoyer(op: Op, e: Nettoyer) -> Sortie:
    """Montre ce que chaque question suggère et propose une forme ouverte sans ce détail."""
    s2, s3 = op.section(2), op.art.sortie(3)
    toutes = [s2["invitation"], *(r["question"] for r in s2["relances"]), *((s3["comment_su"], s3["reperes_date"], s3["vecu_ou_appris"]) if s3 else ()), *e.questions]
    res = []
    for q in dict.fromkeys(toutes):
        sug = suggestions(q, e.details_sensibles)
        prop = None
        if sug:
            prop = "Que vous rappelez-vous de ce passage ?" if s2["deja_evoque"] else "Que pouvez-vous raconter de cette période, avec vos propres mots ?"
        res.append({"question": q, "suggere": sug, "proposition": prop})
    gardees = [s2["invitation"], *(r["question"] for r in s2["relances"])]
    fautives = [r["question"] for r in res if r["suggere"] and r["question"] in gardees]
    return Sortie({"analyse": res, "reponses_admises": ["Je ne sais pas", "Je ne m'en souviens pas", "Je n'ai pas fait attention"]},
                  "partielle" if fautives else "realisee", f"{len(fautives)} question(s) du guide apportent encore un détail." if fautives else "")


class Risques(Entree):
    exposition: str = Field(min_length=3, title="Risque d'exposition à un détail")
    repetition: str = Field(min_length=3, title="Risque de répétition")
    vulnerabilite: str = Field(min_length=3, title="Vulnérabilité connue ou inconnue")
    professionnel: str = Field(min_length=5, title="Fonction du professionnel qui décidera")


@operation("M48.5", Risques)
def risques(op: Op, e: Risques) -> Sortie:
    s4 = op.section(4)
    if any(r["suggere"] and r["question"] == op.section(2)["invitation"] for r in s4["analyse"]):
        raise EnAttente("L'invitation suggère encore un détail. Corrigez-la avant de clore le guide.")
    return Sortie({**e.model_dump(), "statut": "brouillon réservé au professionnel habilité", "contact": "aucun contact initié"})


@vues("M48")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": "Réponses déjà disponibles", "colonnes": ["Assertion", "Passage", "Extrait"],
                    "lignes": [[{"ref": r["assertion"]}, {"ref": r["citation"]}, r["extrait"]] for r in s1["reponses_existantes"]]})
    if s2 := art.sortie(2):
        res.append({"type": "liste", "titre": "Guide, brouillon", "elements": [s2["invitation"], *(f"{r['question']} ({r['lacune']})" for r in s2["relances"])]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Détails suggérés", "colonnes": ["Question", "Apporte", "Forme ouverte"],
                    "lignes": [[a["question"], ", ".join(f"{s['terme']} ({s['genre']})" for s in a["suggere"]) or "rien", a["proposition"]] for a in s4["analyse"]]})
    return res
