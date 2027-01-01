"""Pouvoir de séparation d'un test : combien de scénarios restent, dans le pire cas interprétable.

Aucun scénario n'est pondéré. Un nombre de scénarios n'est pas une probabilité.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import combinations

VERSION = "1.0"


def fusionner(scenarios: Sequence[str], copies: Sequence[tuple[str, str]]) -> dict[str, str]:
    """Représentant de chaque scénario : les copies d'une même branche ne comptent qu'une fois."""
    chef = {s: s for s in scenarios}

    def racine(x):
        while chef[x] != x:
            x = chef[x]
        return x
    for a, b in copies:
        x, y = sorted((racine(a), racine(b)), key=list(scenarios).index)
        chef[y] = x
    return {s: racine(s) for s in scenarios}


def evaluer(tests: Sequence[Mapping], scenarios: Sequence[str]) -> list[dict]:
    """Tests {id, issues: [{nom, restent: [scénarios]}]}. L'issue inexploitable laisse toujours tout ouvert."""
    tous, res = set(scenarios), []
    for t in tests:
        tailles, couverts = [], set()
        for i in t["issues"]:
            r = set(i["restent"])
            if r - tous:
                raise ValueError(f"{t['id']} : scénario inconnu {sorted(r - tous)[0]}.")
            tailles.append(len(r))
            couverts |= r
        if manque := tous - couverts:
            raise ValueError(f"{t['id']} : aucune issue ne laisse {', '.join(sorted(manque))}. Chaque scénario doit rester possible dans au moins une issue.")
        separees = [[a, b] for a, b in combinations(scenarios, 2) if any((a in i["restent"]) != (b in i["restent"]) for i in t["issues"])]
        res.append({"id": t["id"], "pire_cas": max(tailles), "meilleur_cas": min(tailles), "si_inexploitable": len(tous), "separe": max(tailles) < len(tous), "paires_separees": separees})
    return res


def strategies(tests: Sequence[Mapping], scenarios: Sequence[str]) -> list[dict]:
    """« A, puis B seulement si l'issue le justifie » : taille du pire cas après la seconde étape, et issues où B devient inutile."""
    res = []
    for a in tests:
        for b in tests:
            if a["id"] == b["id"]:
                continue
            pire, branches = 0, []
            for i in a["issues"]:
                apres = [len(set(i["restent"]) & set(j["restent"])) for j in b["issues"]]
                utile = len(i["restent"]) > 1 and max(apres) < len(i["restent"])
                branches.append({"issue": i["nom"], "restent": list(i["restent"]), "puis": b["id"] if utile else None})
                pire = max(pire, max(apres) if utile else len(i["restent"]))
            res.append({"d_abord": a["id"], "ensuite": b["id"], "pire_cas": pire, "branches": branches, "conditionnelle": any(x["puis"] is None for x in branches)})
    return sorted(res, key=lambda r: (r["pire_cas"], -sum(x["puis"] is None for x in r["branches"]), r["d_abord"], r["ensuite"]))
