"""Ordre partiel depuis des antériorités justifiées. Un numéro de vue ou d'archive n'est pas une antériorité."""
from __future__ import annotations

from collections.abc import Mapping, Sequence

VERSION = "1.0"


def ordonner(elements: Sequence[str], anteriorites: Sequence[Mapping], memes_instants: Sequence[Sequence[str]] = ()) -> dict:
    """Ordre partiel de `elements`.

    `anteriorites` : {avant, apres, justification}. Une antériorité sans justification est refusée.
    `memes_instants` : groupes d'éléments issus du même instant (recadrages, copies) ; ils ne comptent que pour un instant.
    Renvoie classes, chaînes indépendantes, rangs, paires sans ordre établi, ou les cycles si l'ordre est contradictoire.
    """
    if len(set(elements)) != len(elements):
        raise ValueError("Élément en double.")
    chef = {e: e for e in elements}

    def racine(e):
        if e not in chef:
            raise ValueError(f"Élément inconnu : {e}")
        while chef[e] != e:
            e = chef[e]
        return e
    for groupe in memes_instants:
        for e in groupe[1:]:
            a, b = sorted((racine(groupe[0]), racine(e)), key=elements.index)
            chef[b] = a
    classes: dict[str, list[str]] = {}
    for e in elements:
        classes.setdefault(racine(e), []).append(e)
    suiv: dict[str, dict[str, str]] = {c: {} for c in classes}
    for x in anteriorites:
        if not str(x.get("justification") or "").strip():
            raise ValueError(f"Antériorité sans justification : {x['avant']} avant {x['apres']}")
        suiv[racine(x["avant"])][racine(x["apres"])] = x["justification"]
    cycles = _cycles(suiv)
    base = {"classes": [{"instant": c, "elements": m} for c, m in classes.items()], "instants": len(classes), "cycles": cycles}
    if cycles:
        return {**base, "statut": "contradictoire", "chaines": [], "rangs": {}, "sans_ordre": [], "ordre_total": False, "relations": []}
    apres = {c: _atteints(suiv, c) for c in classes}
    noms = list(classes)
    sans = [[a, b] for i, a in enumerate(noms) for b in noms[i + 1:] if b not in apres[a] and a not in apres[b]]
    rangs: dict[str, int] = {}

    def rang(c):
        if c not in rangs:
            rangs[c] = 1 + max((rang(p) for p in noms if c in suiv[p]), default=0)
        return rangs[c]
    for c in sorted(noms, key=lambda c: len(apres[c]), reverse=True):
        rang(c)
    # Relations utiles à l'affichage : celles qu'aucun chemin plus long n'implique déjà.
    relations = [{"avant": a, "apres": b, "justification": j} for a in noms for b, j in suiv[a].items() if not any(b in apres[c] for c in suiv[a] if c != b)]
    chaines = [sorted(g, key=lambda c: (rangs[c], noms.index(c))) for g in _composantes(suiv)]
    return {**base, "statut": "ordre_total" if not sans else "ordre_partiel", "chaines": chaines, "rangs": {c: rangs[c] for c in noms}, "sans_ordre": sans,
            "ordre_total": not sans, "relations": relations}


def _atteints(suiv, depart) -> set[str]:
    vus, pile = set(), list(suiv[depart])
    while pile:
        c = pile.pop()
        if c not in vus:
            vus.add(c)
            pile += suiv[c]
    return vus


def _composantes(suiv) -> list[list[str]]:
    vois = {c: set(s) for c, s in suiv.items()}
    for c, s in suiv.items():
        for x in s:
            vois[x].add(c)
    vus, res = set(), []
    for c in suiv:
        if c not in vus:
            groupe, pile = [], [c]
            while pile:
                x = pile.pop()
                if x not in vus:
                    vus.add(x)
                    groupe.append(x)
                    pile += vois[x]
            res.append(groupe)
    return res


def _cycles(suiv) -> list[list[str]]:
    """Un cycle par composante fortement connexe, le plus court depuis son premier élément."""
    res, traites = [], set()
    for c in suiv:
        if c in traites or c not in _atteints(suiv, c):
            continue
        traites |= {x for x in _atteints(suiv, c) if c in _atteints(suiv, x)}
        file, pred = [c], {}
        while file:
            x = file.pop(0)
            if c in suiv[x]:
                chemin = [x]
                while chemin[-1] != c:
                    chemin.append(pred[chemin[-1]])
                res.append(chemin[::-1])
                break
            for y in suiv[x]:
                if y not in pred and y != c:
                    pred[y] = x
                    file.append(y)
    return res


def relation(ordre: Mapping, a: str, b: str) -> str:
    """« avant », « apres », « meme_instant » ou « non_etabli » entre deux éléments d'un résultat de `ordonner`."""
    de = {e: c["instant"] for c in ordre["classes"] for e in c["elements"]}
    x, y = de[a], de[b]
    if x == y:
        return "meme_instant"
    suiv: dict[str, dict] = {c["instant"]: {} for c in ordre["classes"]}
    for r in ordre["relations"]:
        suiv[r["avant"]][r["apres"]] = ""
    return "avant" if y in _atteints(suiv, x) else "apres" if x in _atteints(suiv, y) else "non_etabli"
