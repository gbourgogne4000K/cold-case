"""Deux lectures du même passage : disent-elles la même chose ? La forme ne compte pas ; une valeur, une heure ou une négation qui change, si.

Le rapprochement se fait par passage. Il ne dit pas qui a raison, et un accord n'est pas une preuve : les deux lecteurs avaient les mêmes lignes sous les yeux.
"""
from __future__ import annotations

import re

from backend.analysis.concordance import nombres
from backend.analysis.textes import normaliser

_ABSENCE = re.compile(r"\b(absence|absente?s?|aucune?s?|nulle?|sans|jamais|personne ne|ni)\b", re.IGNORECASE)
_NEGATION = re.compile(r"(?:\bne\b|\bn['’])\s*\S+.*?\b(?:pas|plus|jamais|aucune?|rien|personne)\b", re.IGNORECASE)
_VIDES = {"avec", "dans", "pour", "cette", "elle", "elles", "leur", "leurs", "mais", "donc", "dont", "etre", "avoir", "fait", "plus", "moins", "tout", "tous", "comme", "ainsi", "alors",
          "passage", "ligne", "indique", "declare", "affirme", "precise", "mentionne", "selon", "heure", "heures", "minute", "minutes"}


def negative(t: str) -> bool:
    return bool(_NEGATION.search(t) or _ABSENCE.search(t))


def _mots(t: str) -> set[str]:
    return {m[:5] for m in re.findall(r"[a-z]{4,}", normaliser(t, ("minuscules", "accents", "ligatures"))) if m not in _VIDES}


def _uni(t: str) -> str:
    return " ".join(normaliser(t or "").split())


def _valeurs(rs: list[dict]) -> set[int]:
    return set().union(*(nombres(" ".join(x for x in (r["lecture"], r.get("valeur"), r.get("heure")) if x)) for r in rs))


def _bornes(rs: list[dict]) -> list[set[int]]:
    return sorted((nombres(f"{r.get('borne_min') or ''} ; {r.get('borne_max') or ''}") for r in rs if r.get("borne_min") or r.get("borne_max")), key=sorted)


def comparer(a: list[dict], b: list[dict]) -> tuple[str, str]:
    """(issue, précision). Issues : identique, reformule, precision, bornes, valeur, negation, lecture, absent_de_la_premiere, absent_de_la_seconde."""
    if not a or not b:
        return ("absent_de_la_premiere" if not a else "absent_de_la_seconde"), ""
    ba, bb = _bornes(a), _bornes(b)
    bornes = bool(ba and bb) and ba != bb
    if sorted(_uni(r["lecture"]) for r in a) == sorted(_uni(r["lecture"]) for r in b):
        ecrites = nombres(" ".join(r["lecture"] for r in a))   # noter à part une heure déjà lue dans la phrase n'ajoute rien
        autres = [x for x in [*ba, *bb] if not x <= ecrites]
        return ("bornes", "les mêmes mots, mais d'autres bornes") if ba != bb and (autres or (ba and bb)) else ("identique", "")
    na, nb = any(_niee(r) for r in a), any(_niee(r) for r in b)
    if na != nb and not (len(a) > 1 or len(b) > 1):
        return "negation", "l'une affirme ce que l'autre nie"
    va, vb = _valeurs(a), _valeurs(b)
    if va and vb and not (va <= vb or vb <= va):
        return "valeur", f"{_dire(va - vb)} d'un côté, {_dire(vb - va)} de l'autre"
    ma, mb = set().union(*(_mots(r["lecture"]) for r in a)), set().union(*(_mots(r["lecture"]) for r in b))
    if not ma & mb and not va & vb:
        return "lecture", "aucun mot ni nombre commun"
    if na != nb:
        return "negation", "une négation n'apparaît que d'un côté"
    if bornes:
        return "bornes", "le même contenu, mais d'autres bornes"
    return ("precision", f"{_dire(va ^ vb)} n'apparaît que d'un côté") if va != vb else ("reformule", "")


def _niee(r: dict) -> bool:
    return r["negation"] if r.get("negation") is not None else negative(r["lecture"])


def _dire(v: set[int]) -> str:
    return ", ".join(map(str, sorted(v))) or "rien"


ACCORDS = ("identique", "reformule", "precision")


# --- Passages qui se recouvrent --------------------------------------------------------------------

_PLAGE = re.compile(r"(S\d+@\d+):([A-Za-z]+)(\d+)(?:-[A-Za-z]*(\d+))?$")


def regrouper(refs) -> dict[str, str]:
    """ref → passage commun. Une plage et une ligne qu'elle contient se comparent ensemble ; le plus court des passages donne son nom au groupe."""
    plages, seuls = [], {}
    for r in sorted(set(refs)):
        m = _PLAGE.fullmatch(r)
        if m:
            plages.append([m[1], m[2], int(m[3]), int(m[4] or m[3]), r])
        else:
            seuls[r] = r
    res, groupe, fin = dict(seuls), [], None
    for p in sorted(plages, key=lambda x: (x[0], x[1], x[2], x[3])):
        if groupe and (p[0], p[1]) == (groupe[0][0], groupe[0][1]) and p[2] <= fin:
            groupe.append(p)
            fin = max(fin, p[3])
        else:
            if groupe:
                res.update(dict.fromkeys((x[4] for x in groupe), _nom(groupe)))
            groupe, fin = [p], p[3]
    if groupe:
        res.update(dict.fromkeys((x[4] for x in groupe), _nom(groupe)))
    return res


def _nom(groupe: list) -> str:
    return min(groupe, key=lambda x: (x[3] - x[2], x[2]))[4]
