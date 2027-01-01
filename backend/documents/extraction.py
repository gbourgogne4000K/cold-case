"""Extraction par type de support. Chaque extracteur rend des unités stables et localisables."""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class UniteExtraite:
    type: str            # ligne, page, paragraphe, cellule, image, segment
    numero: int          # position physique, à partir de 1
    repere: str          # L02, p3, Feuil1!B8…
    texte: str = ""
    brut: str | None = None
    moteur: str = "natif"
    confiance: float | None = None
    geometrie: dict = field(default_factory=dict)
    illisible: bool = False


@dataclass
class Extraction:
    support: str
    unites: list[UniteExtraite]
    etat: str = "pret"            # pret, partiel, illisible, non_reconnu
    attendu: dict[str, int] = field(default_factory=dict)   # {"ligne": 2}
    meta: dict = field(default_factory=dict)
    avertissements: list[str] = field(default_factory=list)


EXTRACTEURS: dict[str, Callable[[Path], Extraction]] = {}


def extracteur(*mimes: str):
    def deco(f):
        for m in mimes:
            EXTRACTEURS[m] = f
        return f
    return deco


_ETIQUETTE = re.compile(r"^\s*(?:[-*]\s*)?(L\d{1,5})\s*[—–:-]\s*(.*)$")


@extracteur("text/plain", "text/markdown")
def texte(chemin: Path) -> Extraction:
    """Une unité par ligne non vide. Une étiquette écrite (« L02 — ») devient le repère ; sinon « l<numéro physique> »."""
    octets = chemin.read_bytes()
    avert = []
    try:
        t = octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        t = octets.decode("cp1252", errors="replace")
        avert.append("Encodage non UTF-8, lu en Windows-1252.")
    unites, vus = [], set()
    for n, ligne in enumerate(t.splitlines(), 1):
        if not ligne.strip():
            continue
        m = _ETIQUETTE.match(ligne)
        repere, contenu = (m[1], m[2].strip()) if m and m[1] not in vus else (f"l{n}", ligne.strip())
        vus.add(repere)
        unites.append(UniteExtraite("ligne", n, repere, contenu, brut=ligne))
    return Extraction("texte", unites, "pret" if unites else "illisible", {"ligne": len(unites)}, avertissements=avert)
