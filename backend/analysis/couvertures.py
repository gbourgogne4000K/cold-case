"""Répartitions minimales : quels groupes réunissent ensemble toutes les conditions, sans membre superflu ?"""
from __future__ import annotations

from collections.abc import Hashable, Mapping, Set

MAX_ETAPES = 20_000
MAX_GROUPES = 200


def minimales(apports: Mapping[str, Set[Hashable]], besoin: Set[Hashable]) -> tuple[list[list[str]], bool]:
    """Groupes dont la réunion des apports couvre `besoin` et dont aucun membre ne peut être retiré. Le booléen dit si la liste est complète.

    L'ordre des membres et des groupes suit celui de `apports`, les groupes les plus petits d'abord.
    """
    rang, trouves, vus, etapes = {x: i for i, x in enumerate(apports)}, set(), set(), 0
    pile = [frozenset()]
    while pile:
        g = pile.pop()
        if g in vus:
            continue
        vus.add(g)
        etapes += 1
        if etapes > MAX_ETAPES or len(trouves) >= MAX_GROUPES:
            break
        manque = besoin - set().union(*(apports[x] for x in g))
        if not manque:
            if all(besoin - set().union(*(apports[y] for y in g if y != x)) for x in g):
                trouves.add(g)
            continue
        cible = min(manque, key=lambda c: (sum(c in a for a in apports.values()), str(c)))
        pile += [g | {x} for x, a in apports.items() if cible in a]
    groupes = sorted((sorted(g, key=rang.get) for g in trouves if g), key=lambda g: (len(g), [rang[x] for x in g]))
    return groupes, etapes <= MAX_ETAPES and len(trouves) < MAX_GROUPES
