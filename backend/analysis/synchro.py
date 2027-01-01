"""Alignement de deux flux A et B par repères communs. Décalage = temps dans B moins temps dans A.

Un seul repère fixe un décalage et n'en vérifie aucun. L'alignement n'est dit cohérent que si d'autres repères le confirment.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

from .exact import Intervalle, exact, rendre

VERSION = "1.0"


def aligner(reperes: Sequence[Mapping], *, calage: str | None = None, tolerance=0) -> dict:
    """Repères {nom, a, b, marge_a?, marge_b?} en secondes.

    Le décalage est pris sur le repère de calage (le premier dans A par défaut) ; le résidu de chaque autre repère est
    b − (a + décalage). Un résidu qui dépasse la tolérance et les marges de lecture est un désaccord.
    """
    if not reperes:
        raise ValueError("Aucun repère commun.")
    noms = [r["nom"] for r in reperes]
    if len(set(noms)) != len(noms):
        raise ValueError("Deux repères portent le même nom.")
    tol = exact(tolerance)
    rs = sorted(({"nom": r["nom"], "a": exact(r["a"]), "b": exact(r["b"]), "marge": exact(r.get("marge_a") or 0) + exact(r.get("marge_b") or 0)} for r in reperes),
                key=lambda r: (r["a"], r["b"]))
    if tol < 0 or any(r["marge"] < 0 for r in rs):
        raise ValueError("Une marge n'est pas négative.")
    cale = next((r for r in rs if r["nom"] == calage), None) if calage else rs[0]
    if cale is None:
        raise ValueError(f"Repère de calage inconnu : {calage}")
    dec = cale["b"] - cale["a"]
    lignes, communs = [], Intervalle(None, None)
    for r in rs:
        e = r["b"] - r["a"]
        communs = communs.inter(Intervalle(e - r["marge"] - tol, e + r["marge"] + tol))
        residu = e - dec
        lignes.append({"nom": r["nom"], "a": r["a"], "b": r["b"], "decalage": e, "residu": residu, "marge": r["marge"],
                       "calage": r is cale, "accord": abs(residu) <= r["marge"] + (0 if r is cale else cale["marge"]) + tol})
    inversions = [[x["nom"], y["nom"]] for x, y in zip(rs, rs[1:], strict=False) if x["a"] < y["a"] and x["b"] > y["b"]]
    constant = not communs.vide
    statut = "non_verifiable" if len(rs) == 1 else "ordre_inverse" if inversions else "aligne" if constant and all(x["accord"] for x in lignes) else "desaccord"
    return rendre({"statut": statut, "decalage": dec, "calage": cale["nom"], "residus": lignes, "residu_max": max(abs(x["residu"]) for x in lignes),
                   "decalage_constant_possible": constant, "decalages_possibles": communs.json() if constant else None, "inversions": inversions, "derive": derive(rs)})


def derive(reperes: Sequence[Mapping]) -> dict | None:
    """Vitesse relative de B entre le premier et le dernier repère, contrôlée sur les repères intermédiaires.

    Avec deux repères seulement, une dérive régulière passe toujours par les points : elle est « non contrôlée ».
    """
    rs = sorted(reperes, key=lambda r: exact(r["a"]))
    if len(rs) < 2 or exact(rs[0]["a"]) == exact(rs[-1]["a"]):
        return None
    a0, b0, a1, b1 = exact(rs[0]["a"]), exact(rs[0]["b"]), exact(rs[-1]["a"]), exact(rs[-1]["b"])
    pente = (b1 - b0) / (a1 - a0)
    residus = [{"nom": r["nom"], "residu": exact(r["b"]) - (b0 + pente * (exact(r["a"]) - a0))} for r in rs[1:-1]]
    return rendre({"secondes_par_seconde": pente - 1, "rapport": pente, "controle": bool(residus), "residus_intermediaires": residus,
                   "reguliere": all(r["residu"] == 0 for r in residus) if residus else None})


def convertir(t, decalage) -> object:
    """Temps de A vers B avec un décalage constant."""
    return rendre(exact(t) + exact(decalage))
