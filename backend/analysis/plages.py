"""Union, différence et intersection de plages, en exact.

Plage discrète : couple d'entiers (debut, fin), les deux bornes incluses. (3, 5) couvre 3, 4 et 5 ; (1, 2) et (3, 4) se fusionnent.
Plage continue (`continu=True`) : intervalle demi-ouvert [debut, fin[ de nombres exacts. Une plage vide (debut = fin) est ignorée.
Les résultats sont des listes triées, disjointes et non adjacentes. Une plage renversée est refusée.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from fractions import Fraction
from numbers import Rational

VERSION = "1.0"
Plage = tuple  # (debut, fin)


def _normaliser(plages: Iterable[Sequence], continu: bool) -> list[tuple]:
    """Ramène toute plage à une forme demi-ouverte triée."""
    res = []
    for p in plages:
        if len(p) != 2:
            raise ValueError(f"Une plage a deux bornes : {p!r}")
        a, b = p
        if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, Rational) or not isinstance(b, Rational):
            raise ValueError(f"Bornes exactes attendues (entier ou rationnel), reçu {p!r}")
        if not continu and (Fraction(a).denominator != 1 or Fraction(b).denominator != 1):
            raise ValueError(f"Une plage discrète a des bornes entières : {p!r}")
        if b < a:
            raise ValueError(f"Plage renversée : {a} après {b}")
        fin = b if continu else b + 1
        if fin > a:
            res.append((a, fin))
    return sorted(res)


def _rendre(demi: list[tuple], continu: bool) -> list[tuple]:
    return demi if continu else [(a, b - 1) for a, b in demi]


def _fusionner(demi: list[tuple]) -> list[tuple]:
    res: list[tuple] = []
    for a, b in demi:
        if res and a <= res[-1][1]:
            res[-1] = (res[-1][0], max(b, res[-1][1]))
        else:
            res.append((a, b))
    return res


def union(plages: Iterable[Sequence], continu: bool = False) -> list[tuple]:
    """Plages fusionnées, chevauchements et adjacences compris. Chaque élément n'est présent qu'une fois."""
    return _rendre(_fusionner(_normaliser(plages, continu)), continu)


def difference(a: Iterable[Sequence], b: Iterable[Sequence], continu: bool = False) -> list[tuple]:
    """Ce qui est dans `a` et pas dans `b`."""
    retire, res = _fusionner(_normaliser(b, continu)), []
    for debut, fin in _fusionner(_normaliser(a, continu)):
        for x, y in retire:
            if y <= debut:
                continue
            if x >= fin:
                break
            if x > debut:
                res.append((debut, x))
            debut = y
            if debut >= fin:
                break
        if debut < fin:
            res.append((debut, fin))
    return _rendre(res, continu)


def intersection(a: Iterable[Sequence], b: Iterable[Sequence], continu: bool = False) -> list[tuple]:
    """Ce qui est à la fois dans `a` et dans `b`."""
    u, v, res, i, j = _fusionner(_normaliser(a, continu)), _fusionner(_normaliser(b, continu)), [], 0, 0
    while i < len(u) and j < len(v):
        debut, fin = max(u[i][0], v[j][0]), min(u[i][1], v[j][1])
        if debut < fin:
            res.append((debut, fin))
        if u[i][1] <= v[j][1]:
            i += 1
        else:
            j += 1
    return _rendre(res, continu)


def compter(plages: Iterable[Sequence], continu: bool = False):
    """Nombre d'éléments distincts (discret) ou longueur totale exacte (continu), sans double compte."""
    return sum((b - a for a, b in _fusionner(_normaliser(plages, continu))), 0)


def trous(plages: Iterable[Sequence], debut, fin, continu: bool = False) -> list[tuple]:
    """Ce qui manque entre `debut` et `fin`."""
    return difference([(debut, fin)], plages, continu)


def chevauchements(plages: Iterable[Sequence], continu: bool = False) -> list[tuple]:
    """Zones couvertes au moins deux fois, par exemple des pages lues deux fois."""
    demi, res, atteint = _normaliser(plages, continu), [], None
    for a, b in demi:
        if atteint is not None and a < atteint:
            res.append((a, min(b, atteint)))
        atteint = b if atteint is None else max(atteint, b)
    return _rendre(_fusionner(res), continu)
