"""Recherche de suites de mots et échéances relatives.

Découpage : un mot est une suite de lettres ou de chiffres, trait d'union interne compris. L'apostrophe coupe et reste avec le mot
qui précède (« l'eau » donne « l' » et « eau »). La ponctuation ne compte pas.
Forme exacte : casse et accents conservés, seule l'apostrophe typographique est unifiée.
Une correspondance n'attribue aucun texte à personne.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata
from collections.abc import Collection, Sequence

VERSION = "1.0"
REGLES = {
    "minuscules": "passage en minuscules (casefold)",
    "accents": "suppression des accents et cédilles",
    "ligatures": "œ vers oe, æ vers ae",
    "traits": "trait d'union remplacé par une coupure de mots",
}
NORMALISATION = ("minuscules",)
_MOT = re.compile(r"[^\W_]+(?:-[^\W_]+)*'?")


def _apostrophes(t: str) -> str:
    return re.sub("[\u2019\u2018\u02bc]", "'", t)


def normaliser(texte: str, regles: Collection[str] = NORMALISATION) -> str:
    """Applique les règles nommées dans REGLES. Toujours : composition Unicode NFC et apostrophe droite."""
    if inconnues := set(regles) - set(REGLES):
        raise ValueError(f"Règle inconnue : {', '.join(sorted(inconnues))}")
    t = _apostrophes(unicodedata.normalize("NFC", texte))
    if "ligatures" in regles:
        for a, b in (("œ", "oe"), ("Œ", "Oe"), ("æ", "ae"), ("Æ", "Ae")):
            t = t.replace(a, b)
    if "accents" in regles:
        t = unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c)))
    if "traits" in regles:
        t = re.sub(r"(?<=\w)-(?=\w)", " ", t)
    return t.casefold() if "minuscules" in regles else t


def decouper(texte: str, regles: Collection[str] = ()) -> list[dict]:
    """Mots avec leur position dans le texte d'origine. La normalisation s'applique mot par mot."""
    res = []
    for m in _MOT.finditer(_apostrophes(texte)):
        for forme in normaliser(m[0], regles).split():
            res.append({"mot": forme, "debut": m.start(), "fin": m.end()})
    return res


def compter(texte: str, suite: str, regles: Collection[str] = (), contexte: int = 5) -> dict:
    """Occurrences d'une suite de mots, chevauchements compris. Dénominateur : nombre de fenêtres de même longueur."""
    mots, cible = decouper(texte, regles), [m["mot"] for m in decouper(suite, regles)]
    if not cible:
        raise ValueError("La suite recherchée ne contient aucun mot.")
    n, k, occ = len(mots), len(cible), []
    for i in range(n - k + 1):
        if [m["mot"] for m in mots[i:i + k]] == cible:
            a, b = mots[i]["debut"], mots[i + k - 1]["fin"]
            occ.append({"rang": i, "debut": a, "fin": b, "extrait": texte[a:b], "avant": texte[mots[max(0, i - contexte)]["debut"]:a],
                        "apres": texte[b:mots[min(n - 1, i + k - 1 + contexte)]["fin"]]})
    return {"occurrences": len(occ), "fenetres": max(0, n - k + 1), "mots": n, "longueur": k, "regles": sorted(regles), "positions": occ}


def rechercher(textes: Sequence[dict], suite: str, regles: Collection[str] = NORMALISATION, contexte: int = 5) -> dict:
    """Recherche exacte puis normalisée sur un corpus [{code, texte}]. Les deux dénominateurs portent sur le même corpus."""
    lignes, tot = [], {"exact": [0, 0], "normalise": [0, 0]}
    for t in textes:
        r = {"exact": compter(t["texte"], suite, (), contexte), "normalise": compter(t["texte"], suite, regles, contexte)}
        for k, v in r.items():
            tot[k][0] += v["occurrences"]
            tot[k][1] += v["fenetres"]
        lignes.append({"code": t["code"], **r})
    return {"suite": suite, "regles": sorted(regles), "textes": len(textes), "par_texte": lignes,
            **{k: {"occurrences": a, "fenetres": b, "textes_avec": sum(x[k]["occurrences"] > 0 for x in lignes)} for k, (a, b) in tot.items()}}


# --- Échéances relatives ---------------------------------------------------------------------------

_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "dix": 10, "quinze": 15}
_FIXES = (("apres-demain", 2), ("avant-hier", -2), ("aujourd'hui", 0), ("ce jour", 0), ("ce matin", 0), ("ce soir", 0), ("cette nuit", 0), ("demain", 1), ("hier", -1))


def _jour_relatif(t: str, d: dt.date) -> list[tuple[dt.date, str]]:
    for mot, n in _FIXES:
        if re.search(rf"(?<![\w-]){mot}(?!\w)", t):
            return [(d + dt.timedelta(days=n), mot)]
    if m := re.search(r"(?:dans|sous|d'ici)\s+(\d+|" + "|".join(_NOMBRES) + r")\s+(jours?|semaines?)", t):
        n = int(m[1]) if m[1].isdigit() else _NOMBRES[m[1]]
        return [(d + dt.timedelta(days=n * (7 if m[2].startswith("semaine") else 1)), m[0])]
    for i, nom in enumerate(_JOURS):
        if re.search(rf"(?<!\w){nom}(?!\w)", t):
            ecart = (i - d.weekday()) % 7
            if re.search(rf"{nom}\s+(dernier|passe)", t):
                return [(d - dt.timedelta(days=(d.weekday() - i) % 7 or 7), f"{nom} dernier")]
            if re.search(rf"{nom}\s+prochain", t):
                proche = ecart or 7
                return [(d + dt.timedelta(days=proche), "le plus proche"), (d + dt.timedelta(days=proche + 7), "celui de la semaine d'après")]
            return [(d, "le jour même"), (d + dt.timedelta(days=7), "huit jours après")] if ecart == 0 else [(d + dt.timedelta(days=ecart), "le plus proche")]
    return []


def echeances(expression: str, redactions: Sequence[str]) -> dict:
    """Échéances d'une expression relative pour chaque date de rédaction possible (ISO). Aucune n'est privilégiée.

    Une lecture ambiguë (« minuit », « lundi prochain ») produit plusieurs variantes. Sans heure écrite, l'heure reste inconnue.
    """
    from .temps import heures_du_texte
    if not redactions:
        raise ValueError("Au moins une date de rédaction possible est nécessaire.")
    t = re.sub(r"\s+", " ", normaliser(expression, ("minuscules", "accents")))
    t = re.sub(r"(?<!\w)(apres|avant) (?=demain|hier)", r"\1-", t)
    heures = heures_du_texte(t)
    if len(heures) > 1:
        raise ValueError("Plusieurs heures dans l'expression : séparez les échéances.")
    res = []
    for r in redactions:
        d = dt.date.fromisoformat(r[:10])
        jours = _jour_relatif(t, d)
        if not jours:
            raise ValueError(f"Aucun repère relatif reconnu dans « {expression} ».")
        for j, lecture in jours:
            if heures and heures[0]["secondes"] is None:  # minuit
                moments = [(j, "00:00:00", "début de ce jour"), (j + dt.timedelta(days=1), "00:00:00", "fin de ce jour")]
            elif heures:
                s = int(heures[0]["secondes"])
                moments = [(j + dt.timedelta(days=s // 86400), f"{s // 3600 % 24:02d}:{s // 60 % 60:02d}:{s % 60:02d}", "")]
            else:
                moments = [(j, None, "heure non écrite")]
            for jj, h, note in moments:
                res.append({"redaction": r, "echeance": f"{jj.isoformat()}T{h}" if h else jj.isoformat(), "jour": _JOURS[jj.weekday()], "heure_connue": h is not None,
                            "lecture": " ; ".join(x for x in (lecture, note) if x)})
    return {"expression": expression, "variantes": res, "distinctes": len({x["echeance"] for x in res}), "privilegiee": None}
