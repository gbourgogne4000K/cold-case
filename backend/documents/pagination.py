"""Contrôle de la pagination et des annexes annoncées. Fonctions pures."""
from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from .recherche import sans_accent

_ANNEXE = re.compile(r"(?<!\w)(annexes?|pi[èe]ces? jointes?|PJ)\s*(?:n[°ºo]\s*)?([A-Z]{1,3}\d*|\d{1,3}|[IVX]{1,5})(?!\w)", re.I)


def examiner(pages: Sequence[tuple[int, str | None]]) -> dict:
    """`pages` : (numéro dans le fichier, page imprimée ou None). Les pages sans numéro imprimé ne créent ni trou ni inversion."""
    lues = [(n, int(p)) for n, p in pages if p is not None and re.fullmatch(r"\d+", p)]
    trous, inversions, doubles, vus = [], [], [], {}
    for (n0, p0), (n1, p1) in zip(lues, lues[1:]):
        muettes = n1 - n0 - 1   # pages sans numéro entre les deux : elles peuvent porter les numéros manquants
        if p1 < p0:
            inversions.append({"fichier": [n0, n1], "imprimees": [p0, p1]})
        elif p1 - p0 - 1 > muettes:
            trous.append({"apres_page_fichier": n0, "imprimees": [p0 + 1, p1 - 1], "manquantes": p1 - p0 - 1 - muettes, "sans_numero_entre": muettes})
    for n, p in lues:
        if p in vus:
            doubles.append({"imprimee": p, "fichier": [vus[p], n]})
        vus.setdefault(p, n)
    presentes = {p for _, p in lues}
    # Une page manquante qui réapparaît plus loin est déplacée, pas absente.
    for t in trous:
        a, b = t["imprimees"]
        t["retrouvees_ailleurs"] = sorted(p for p in range(a, b + 1) if p in presentes)
        t["manquantes"] = max(0, t["manquantes"] - len(t["retrouvees_ailleurs"]))
    return {"numerotees": len(lues), "sans_numero": [n for n, p in pages if p is None], "non_numeriques": [n for n, p in pages if p and not re.fullmatch(r"\d+", p)],
            "premiere": lues[0][1] if lues else None, "derniere": lues[-1][1] if lues else None, "trous": [t for t in trous if t["manquantes"] or t["retrouvees_ailleurs"]],
            "inversions": inversions, "doubles": doubles}


def annexes_citees(textes: Iterable[tuple[str, str]]) -> dict[str, list[str]]:
    """Annexes nommées dans les textes : {« annexe 3 »: [repères]}. Le numéro seul fait foi, la casse non."""
    res: dict[str, list[str]] = {}
    for ref, t in textes:
        for m in _ANNEXE.finditer(t):
            genre = "annexe" if m[1].lower().startswith("annexe") else "pièce jointe"
            if m[2].islower():
                continue   # « annexe du » : pas un numéro
            r = res.setdefault(f"{genre} {m[2].upper()}", [])
            if ref not in r:
                r.append(ref)
    return res


def designe(libelle: str, texte: str) -> bool:
    """Le texte nomme-t-il exactement cet élément ? « annexe 1 » n'est pas dans « annexe 12 »."""
    a = r"\W+(?:n\W*)?".join(map(re.escape, re.findall(r"\w+", sans_accent(libelle))))
    return bool(a) and re.search(rf"(?<!\w){a}(?!\w)", sans_accent(texte)) is not None
