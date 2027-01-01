"""Filiation des récits et des pièces : racines, chaînes, ruptures, cycles sans origine, familles et retrait. Fonctions pures."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

VERSION = "1.0"


def _composantes(noeuds: Sequence[str], suivants: Mapping[str, Iterable[str]]) -> list[list[str]]:
    """Composantes fortement connexes, sans récursion (Tarjan)."""
    rang, bas, pile, sur, res, n = {}, {}, [], set(), [], 0
    for depart in noeuds:
        if depart in rang:
            continue
        travail = [(depart, iter(suivants.get(depart, ())))]
        rang[depart] = bas[depart] = n = n + 1
        pile.append(depart)
        sur.add(depart)
        while travail:
            x, it = travail[-1]
            for y in it:
                if y not in rang:
                    rang[y] = bas[y] = n = n + 1
                    pile.append(y)
                    sur.add(y)
                    travail.append((y, iter(suivants.get(y, ()))))
                    break
                if y in sur:
                    bas[x] = min(bas[x], rang[y])
            else:
                travail.pop()
                if travail:
                    bas[travail[-1][0]] = min(bas[travail[-1][0]], bas[x])
                if bas[x] == rang[x]:
                    c = []
                    while True:
                        y = pile.pop()
                        sur.discard(y)
                        c.append(y)
                        if y == x:
                            break
                    res.append(sorted(c))
    return res


def remonter(liens: Sequence[Mapping], noeuds: Sequence[str], premieres: Iterable[str]) -> dict:
    """Remonte chaque passage jusqu'à ses origines.

    Lien : {de (la reprise), vers (ce qu'elle reprend), certitude: certain | possible | inconnu}. `premieres` : passages reconnus comme
    première observation. Un passage sans antécédent qui n'est pas une première observation est une rupture de chaîne. Un cycle
    dont aucun membre n'a d'issue vers une origine ne prouve rien : il est signalé, jamais compté comme une origine.
    """
    noeuds, premieres = list(dict.fromkeys(noeuds)), set(premieres)
    certains = {x: [y["vers"] for y in liens if y["de"] == x and y["certitude"] == "certain"] for x in noeuds}
    tous = {x: [y["vers"] for y in liens if y["de"] == x] for x in noeuds}

    def atteints(x, suiv):
        vus, pile = set(), [x]
        while pile:
            for z in suiv.get(pile.pop(), ()):
                if z not in vus:
                    vus.add(z)
                    pile.append(z)
        return vus
    cycles = [c for c in _composantes(noeuds, tous) if len(c) > 1 or c[0] in tous[c[0]]]
    en_cycle = {x for c in cycles for x in c}
    terminaux = {x for x in noeuds if not tous[x]}
    sans_racine = [c for c in cycles if not any(({x} | atteints(x, tous)) & (terminaux | premieres) for x in c)]
    racines, origines, chaines = {}, {}, {}
    for x in noeuds:
        sures = ({x} | atteints(x, certains)) & (terminaux | premieres)
        possibles = (({x} | atteints(x, tous)) & (terminaux | premieres)) - sures
        origines[x] = {"certaines": sorted(sures), "possibles": sorted(possibles)}
        chaines[x] = _chemin(x, tous, sures | possibles)
    for r in sorted({r for o in origines.values() for r in (*o["certaines"], *o["possibles"])}):
        racines[r] = {"premiere_observation": r in premieres,
                      "membres": sorted(x for x in noeuds if r in origines[x]["certaines"]),
                      "possibles": sorted(x for x in noeuds if r in origines[x]["possibles"])}
    return {"racines": racines, "origines": origines, "chaines": chaines, "cycles": cycles, "cycles_sans_racine": sans_racine,
            "ruptures": sorted(x for x in terminaux - premieres if x not in en_cycle)}


def _chemin(x: str, suiv: Mapping, buts: set) -> list[str]:
    """Un plus court chemin vers une origine, du dernier récit au premier."""
    avant, file = {x: None}, [x]
    for y in file:
        if y in buts and (y != x or not suiv.get(x)):
            res = []
            while y is not None:
                res.append(y)
                y = avant[y]
            return res[::-1]
        for z in suiv.get(y, ()):
            if z not in avant:
                avant[z] = y
                file.append(z)
    return [x]


def regrouper(elements: Sequence[str], paires: Iterable[tuple[str, str]]) -> list[list[str]]:
    """Composantes connexes : ce qui partage une origine compte une fois."""
    chef = {x: x for x in elements}

    def tete(x):
        while chef[x] != x:
            x = chef[x]
        return x
    for a, b in paires:
        if a in chef and b in chef:
            chef[tete(a)] = tete(b)
    res: dict[str, list[str]] = {}
    for x in elements:
        res.setdefault(tete(x), []).append(x)
    return sorted((sorted(v) for v in res.values()), key=lambda v: v[0])


def retirer(points: Mapping[str, Mapping[str, Sequence[str]]], dependances: Iterable[tuple[str, str]], retirees: Iterable[str] | None = None) -> dict:
    """Ce qui reste attesté après retrait de familles, point par point.

    `points` : {point: {assertion: [familles]}}. Une assertion tombe quand toutes ses familles connues sont retirées. Une assertion sans
    famille reste debout mais son origine est inconnue : elle ne compte jamais comme un appui indépendant. Les familles dépendantes
    entre elles ne font qu'une origine. Sans `retirees`, la famille dominante du point est retirée, et toutes les ex æquo à tour de rôle.
    """
    toutes_f = sorted({f for a in points.values() for fs in a.values() for f in fs})
    groupes = regrouper(toutes_f, dependances)
    groupe = {f: i for i, g in enumerate(groupes) for f in g}

    def bilan(aa: Mapping[str, Sequence[str]]) -> dict:
        connues = {a: fs for a, fs in aa.items() if fs}
        return {"assertions": sorted(aa), "familles": sorted({f for fs in connues.values() for f in fs}),
                "origines": len({groupe[f] for fs in connues.values() for f in fs}), "sans_famille": sorted(set(aa) - set(connues))}

    def sans(aa, off):
        off = {f for f in toutes_f if groupe[f] in {groupe[x] for x in off if x in groupe}}
        return {a: [f for f in fs if f not in off] for a, fs in aa.items() if not fs or any(f not in off for f in fs)}
    res = {}
    for p, aa in points.items():
        poids: dict[int, int] = {}
        for fs in aa.values():
            for g in {groupe[f] for f in fs}:
                poids[g] = poids.get(g, 0) + 1
        fort = max(poids.values(), default=0)
        dominantes = [groupes[g] for g in sorted(poids) if poids[g] == fort]
        essais = [list(retirees)] if retirees is not None else dominantes
        res[p] = {"avant": bilan(aa), "dominantes": dominantes, "retraits": [
            {"retirees": sorted(x), "apres": (b := bilan(sans(aa, x))), "tombees": sorted(set(aa) - set(b["assertions"]))} for x in essais]}
    return res
