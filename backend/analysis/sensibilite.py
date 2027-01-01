"""Variantes isolées, retrait d'un groupe d'appuis et recherche de seuil.

La référence n'est jamais modifiée. Une part de variantes réalisables n'est pas une probabilité.
"""
from __future__ import annotations

import copy
from collections.abc import Callable, Collection, Mapping, Sequence
from fractions import Fraction
from typing import Any

from .exact import exact, rendre

VERSION = "1.0"


def variante(reference: Mapping, changements: Mapping[str, Any]) -> dict:
    """Copie profonde où chaque chemin « a.b.0.c » reçoit une nouvelle valeur. Un chemin absent est refusé, jamais créé."""
    res = copy.deepcopy(dict(reference))
    for chemin, valeur in changements.items():
        *tete, fin = chemin.split(".")
        cible: Any = res
        try:
            for k in tete:
                cible = cible[int(k) if isinstance(cible, list) else k]
            fin = int(fin) if isinstance(cible, list) else fin
            cible[fin]
        except (KeyError, IndexError, ValueError, TypeError):
            raise ValueError(f"Paramètre absent de la référence : {chemin}") from None
        cible[fin] = copy.deepcopy(valeur)
    return res


def essayer(reference: Mapping, variantes: Mapping[str, Mapping[str, Any]], calcul: Callable[[dict], str]) -> dict:
    """Applique chaque variante et compare son verdict à celui de la référence."""
    ref = calcul(copy.deepcopy(dict(reference)))
    lignes = []
    for nom, ch in variantes.items():
        try:
            v = calcul(variante(reference, ch))
            lignes.append({"variante": nom, "changements": rendre(dict(ch)), "verdict": v, "change": v != ref})
        except ValueError as e:
            lignes.append({"variante": nom, "changements": rendre(dict(ch)), "verdict": "indetermine", "change": None, "motif": str(e)})
    return {"reference": ref, "variantes": lignes, "classement": classer(ref, [x["verdict"] for x in lignes])}


def classer(reference: str, verdicts: Sequence[str]) -> str:
    """« sensible » dès qu'un essai change le résultat. Sans essai, ou si un essai reste indéterminé, on ne dit pas « stable »."""
    if any(v not in (reference, "indetermine") for v in verdicts):
        return "sensible"
    return "indetermine" if not verdicts or reference == "indetermine" or "indetermine" in verdicts else "stable_sur_les_essais"


def retirer_groupe(conclusions: Mapping[str, Sequence[Collection[str]]], retires: Collection[str]) -> dict:
    """Retire des appuis et recalcule ce qui tient encore.

    Chaque conclusion a des ensembles d'appuis suffisants ; un appui peut être une pièce ou une autre conclusion. Une conclusion tient
    si un ensemble est entièrement debout. Plus petit point fixe : deux conclusions qui ne s'appuient que l'une sur l'autre tombent.
    """
    off = set(retires)

    def tenir(exclus):
        debout: set[str] = set()
        while True:
            plus = {c for c, ens in conclusions.items() if c not in exclus and c not in debout
                    and any(ens_i and all(a in debout if a in conclusions else a not in exclus for a in ens_i) for ens_i in ens)}
            if not plus:
                return debout
            debout |= plus
    avant, apres = tenir(set()), tenir(off)
    return {"retires": sorted(off), "avant": sorted(avant), "apres": sorted(apres), "perdues": sorted(avant - apres),
            "maintenues": sorted(avant & apres), "deja_sans_appui": sorted(set(conclusions) - avant)}


def chercher_seuil(verdict: Callable[[Fraction], str], bas, haut, pas=1) -> dict:
    """Premier multiple de `pas` depuis `bas` où le verdict change, avec la dernière valeur avant bascule.

    Dichotomie : exacte si le verdict ne change qu'une fois sur l'intervalle. Les deux valeurs voisines sont toujours réellement calculées.
    Si les extrémités donnent le même verdict, aucune bascule n'est annoncée ; `explorer` parcourt alors toutes les valeurs.
    """
    b, h, p = exact(bas), exact(haut), exact(pas)
    if p <= 0 or h <= b:
        raise ValueError("Il faut bas < haut et un pas positif.")
    g, d, essais = 0, int((h - b) / p), 2
    vg, vd = verdict(b), verdict(b + d * p)
    if vg == vd:
        return {"trouve": False, "verdict": vg, "domaine": rendre([b, b + d * p]), "pas": rendre(p), "essais": essais}
    while d - g > 1:
        m = (g + d) // 2
        vm = verdict(b + m * p)
        essais += 1
        if vm == vg:
            g = m
        else:
            d, vd = m, vm
    return {"trouve": True, "derniere_avant": rendre(b + g * p), "seuil": rendre(b + d * p), "verdict_avant": vg, "verdict_apres": vd,
            "domaine": rendre([b, h]), "pas": rendre(p), "essais": essais}


def explorer(verdict: Callable[[Fraction], str], bas, haut, pas=1, maximum: int = 10_000) -> dict:
    """Parcourt toutes les valeurs et relève chaque bascule. Partiel au-delà de `maximum` essais."""
    b, h, p = exact(bas), exact(haut), exact(pas)
    if p <= 0 or h < b:
        raise ValueError("Il faut bas ≤ haut et un pas positif.")
    total = int((h - b) / p) + 1
    prec, bascules = None, []
    for i in range(min(total, maximum)):
        v = verdict(b + i * p)
        if prec is not None and v != prec:
            bascules.append({"derniere_avant": rendre(b + (i - 1) * p), "seuil": rendre(b + i * p), "de": prec, "vers": v})
        prec = v
    return {"bascules": bascules, "essais": min(total, maximum), "partiel": total > maximum}
