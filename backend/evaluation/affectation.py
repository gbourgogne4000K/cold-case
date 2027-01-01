"""Affectation des dossiers aux lecteurs, reproductible par graine. Fonctions pures.

Les lecteurs vont par groupes d'autant de personnes qu'il y a de conditions. Dans un groupe, chaque dossier est vu sous chaque condition,
une fois, par trois personnes différentes : la comparaison se fait donc à dossier identique. À chaque rang, les conditions sont aussi
toutes représentées une fois, ce qui répartit la fatigue et l'apprentissage.
"""
from __future__ import annotations

import random
from collections import Counter
from collections.abc import Sequence

from backend.domain.erreurs import Invalide


def _verifier(cas: Sequence[tuple[str, int]], lecteurs: Sequence[str], conditions: Sequence[str]) -> None:
    k, n, m = len(conditions), len(lecteurs), len(cas)
    if k < 2 or len(set(conditions)) != k:
        raise Invalide("Il faut au moins deux conditions distinctes à comparer.")
    if len(set(lecteurs)) != n or len({c for c, _ in cas}) != m:
        raise Invalide("Un lecteur ou un dossier figure deux fois.")
    if n == 0 or n % k:
        manque = k - n % k
        raise Invalide(f"{n} lecteur(s) pour {k} conditions : chaque dossier doit être vu sous les {k} conditions par des personnes différentes. "
                       f"Ajoutez {manque} lecteur(s)" + (f" ou retirez-en {n % k}." if n > k else "."), lecteurs=n, conditions=k)
    if m == 0 or m % k:
        manque = k - m % k
        raise Invalide(f"{m} dossier(s) pour {k} conditions : chaque lecteur doit passer autant de dossiers sous chaque condition. "
                       f"Ajoutez {manque} dossier(s)" + (f" ou retirez-en {m % k}." if m > k else "."), dossiers=m, conditions=k)


def affecter(cas: Sequence[tuple[str, int]], lecteurs: Sequence[str], conditions: Sequence[str], graine: int) -> list[dict]:
    """`cas` : (code, difficulté). Rend une ligne {lecteur, cas, condition, ordre} par passage, ou refuse en expliquant l'effectif."""
    _verifier(cas, lecteurs, conditions)
    g, k = random.Random(graine), len(conditions)
    # Dossiers rangés par difficulté, mélangés dans chaque niveau, puis coupés en blocs de k.
    suite: list[str] = []
    for d in sorted({d for _, d in cas}):
        niveau = sorted(c for c, x in cas if x == d)
        g.shuffle(niveau)
        suite += niveau
    blocs = [suite[i:i + k] for i in range(0, len(suite), k)]
    g.shuffle(blocs)
    ls, cs = sorted(lecteurs), list(conditions)
    g.shuffle(ls)
    g.shuffle(cs)
    res = []
    for i, lecteur in enumerate(ls):
        depart = i % len(blocs)
        for b in range(len(blocs)):
            for j, c in enumerate(blocs[(depart + b) % len(blocs)]):
                res.append({"lecteur": lecteur, "cas": c, "condition": cs[(j + i) % k], "ordre": b * k + j + 1})
    return res


def controle(cas: Sequence[tuple[str, int]], passages: Sequence[dict]) -> dict:
    """Comptes de l'équilibre, recalculés depuis l'affectation elle-même. Ils sont publiés avec les résultats."""
    dif = dict(cas)
    par_condition_et_difficulte = Counter((p["condition"], dif[p["cas"]]) for p in passages)
    par_lecteur = Counter((p["lecteur"], p["condition"]) for p in passages)
    rangs = Counter((p["condition"], p["ordre"]) for p in passages)
    conditions = sorted({p["condition"] for p in passages})
    fin = {c: [par_lecteur[l, c] for l in sorted({p["lecteur"] for p in passages})] for c in conditions}  # noqa: E741
    return {"passages": len(passages), "par_condition": dict(sorted(Counter(p["condition"] for p in passages).items())),
            "par_condition_et_difficulte": {c: {str(d): par_condition_et_difficulte[c, d] for d in sorted(set(dif.values()))} for c in conditions},
            "par_lecteur_et_condition": {c: {"min": min(v), "max": max(v)} for c, v in fin.items()},
            "ecart_de_rang_max": max(max(rangs[c, o] for c in conditions) - min(rangs[c, o] for c in conditions) for o in {p["ordre"] for p in passages}),
            "dossier_vu_deux_fois_par_un_lecteur": max(Counter((p["lecteur"], p["cas"]) for p in passages).values()) > 1,
            "lecteurs_par_dossier_et_condition": sorted(set(Counter((p["cas"], p["condition"]) for p in passages).values()))}
