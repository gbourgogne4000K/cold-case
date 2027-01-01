"""Rapprochement de fragments partiels. « ? » vaut exactement un caractère inconnu, « * » un nombre inconnu de caractères.

Un candidat unique dans un registre ne prouve pas l'identité : cela dépend du registre et de l'hypothèse que les fragments se suivent.
"""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from itertools import combinations

VERSION = "1.0"


def motif(fragment: str) -> re.Pattern:
    return re.compile("".join("." if c == "?" else ".*" if c == "*" else re.escape(c) for c in fragment.strip().upper()) + r"\Z", re.S)


def raison(fragment: str, candidat: str) -> str | None:
    """None si compatible ; sinon la première différence lisible."""
    f, c = fragment.strip().upper(), candidat.strip().upper()
    if motif(f).match(c):
        return None
    if "*" in f:
        return f"ne suit pas « {fragment} »"
    if len(f) != len(c):
        return f"{len(c)} caractères au lieu de {len(f)}"
    i = next(i for i, (x, y) in enumerate(zip(f, c, strict=True)) if x != "?" and x != y)
    return f"caractère {i + 1} : « {c[i]} » au lieu de « {f[i]} »"


def resoudre(fragments: Sequence[Mapping], candidats: Sequence[Mapping]) -> dict:
    """Fragments {id, lectures: [texte], contraintes: {champ: valeur}}, candidats {code, champs: {…}}.

    Un candidat convient à un fragment si une de ses lectures convient et si aucune contrainte connue des deux côtés ne diffère.
    Une contrainte que le registre ne renseigne pas n'élimine rien : elle est comptée comme non vérifiable.
    """
    par, ecartes, non_verifiables = {}, {}, {}
    for f in fragments:
        ok = []
        for c in candidats:
            rs = [raison(x, c["code"]) for x in f["lectures"]]
            pourquoi = [] if any(r is None for r in rs) else [rs[0]]
            for k, v in (f.get("contraintes") or {}).items():
                w = (c.get("champs") or {}).get(k)
                if w is None or w == "":
                    non_verifiables.setdefault(c["code"], set()).add(k)
                elif str(w).strip().casefold() != str(v).strip().casefold():
                    pourquoi.append(f"{k} : « {w} » au lieu de « {v} »")
            if pourquoi:
                ecartes.setdefault(c["code"], []).append({"fragment": f["id"], "raisons": pourquoi})
            else:
                ok.append(c["code"])
        par[f["id"]] = ok
    tous = [c["code"] for c in candidats if all(c["code"] in v for v in par.values())]
    # Sans supposer que tous les fragments décrivent le même identifiant : combien d'associations restent possibles ?
    independants = 1
    for v in par.values():
        independants *= len(v)
    paires = {f"{a}+{b}": [x for x in par[a] if x in par[b]] for a, b in combinations(par, 2)}
    return {"par_fragment": par, "communs": tous, "ecartes": [{"code": k, "motifs": v} for k, v in ecartes.items()], "non_verifiables": {k: sorted(v) for k, v in non_verifiables.items()},
            "associations_si_objets_distincts": independants, "paires": paires, "volume": len(candidats)}
