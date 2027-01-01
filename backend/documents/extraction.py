"""Extraction par type de support. Chaque extracteur rend des unités stables et localisables.

`EXTRACTEURS` est ce que l'import appelle. Les formats simples y sont lus sur place ; les formats complexes y sont inscrits
par `lecteur(...)`, qui garde la fonction réelle dans `LECTEURS` et la fait tourner dans un processus isolé.
"""
from __future__ import annotations

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class UniteExtraite:
    type: str            # ligne, page, paragraphe, cellule, commentaire, note, image, segment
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
    etat: str = "pret"            # pret, partiel, illisible, non_reconnu, quarantaine
    attendu: dict[str, int] = field(default_factory=dict)   # {"ligne": 2}
    meta: dict = field(default_factory=dict)
    avertissements: list[str] = field(default_factory=list)


# Bornes de lecture. Au-delà, la pièce est « partielle » et la partie non lue est annoncée.
MAX_UNITES = 200_000
MAX_CARACTERES = 200_000      # par unité : au-delà, l'index plein texte refuserait la ligne

EXTRACTEURS: dict[str, Callable[[Path], Extraction]] = {}
LECTEURS: dict[str, Callable[[Path], Extraction]] = {}


def extracteur(*mimes: str):
    def deco(f):
        for m in mimes:
            EXTRACTEURS[m] = f
        return f
    return deco


def lecteur(*mimes: str):
    """Format complexe : la fonction ne tourne que dans le processus isolé."""
    def deco(f):
        for m in mimes:
            LECTEURS[m] = f
            EXTRACTEURS[m] = lambda chemin, m=m: _a_distance(m, chemin)
        return f
    return deco


def _a_distance(mime: str, chemin: Path) -> Extraction:
    from .isolement import Douteux, Protege, isoler
    try:
        r = isoler("extraire", {"mime": mime, "chemin": str(chemin)})
    except Douteux as e:
        return Extraction("inconnu", [], "quarantaine", avertissements=[str(e)])
    except Protege as e:
        return Extraction("inconnu", [], "illisible", avertissements=[str(e)])
    return Extraction(**{**r, "unites": [UniteExtraite(**u) for u in r["unites"]]})


def decoder(chemin: Path) -> tuple[str, list[str]]:
    octets = chemin.read_bytes()
    try:
        return octets.decode("utf-8-sig"), []
    except UnicodeDecodeError:
        return octets.decode("cp1252", errors="replace"), ["Encodage non UTF-8, lu en Windows-1252."]


def borner(unites: list[UniteExtraite], total: int, avert: list[str]) -> bool:
    """Coupe une unité démesurée. Renvoie vrai si une partie du support n'a pas été lue."""
    coupe = total > len(unites)
    if coupe:
        avert.append(f"Lecture arrêtée à {len(unites)} unités sur {total}. Le reste n'est pas indexé.")
    for u in unites:
        if len(u.texte) > MAX_CARACTERES:
            avert.append(f"{u.repere} : seuls les {MAX_CARACTERES} premiers caractères sont indexés.")
            u.texte, u.brut, coupe = u.texte[:MAX_CARACTERES], None, True
    return coupe


_ETIQUETTE = re.compile(r"^\s*(?:[-*]\s*)?(L\d{1,5})\s*[—–:-]\s*(.*)$")


@extracteur("text/plain", "text/markdown")
def texte(chemin: Path) -> Extraction:
    """Une unité par ligne non vide. Une étiquette écrite (« L02 — ») devient le repère ; sinon « l<numéro physique> »."""
    t, avert = decoder(chemin)
    unites, vus, total = [], set(), 0
    for n, ligne in enumerate(t.splitlines(), 1):
        if not ligne.strip():
            continue
        total += 1
        if total > MAX_UNITES:
            continue
        m = _ETIQUETTE.match(ligne)
        repere, contenu = (m[1], m[2].strip()) if m and m[1] not in vus else (f"l{n}", ligne.strip())
        vus.add(repere)
        unites.append(UniteExtraite("ligne", n, repere, contenu, brut=ligne))
    partiel = borner(unites, total, avert)
    return Extraction("texte", unites, ("partiel" if partiel else "pret") if unites else "illisible", {"ligne": total}, avertissements=avert)


@extracteur("text/csv", "text/tab-separated-values")
def tableau(chemin: Path) -> Extraction:
    """Une unité par ligne de données, cellules jointes par « | ». `geometrie.cellules` garde colonne et intervalle de chacune.

    Aucune conversion : « 007 », « 1,80 » ou « =A1 » restent les caractères reçus.
    """
    t, avert = decoder(chemin)
    sep = _separateur(t)
    csv.field_size_limit(MAX_CARACTERES * 5)
    unites, entetes, total, debut, largeurs = [], [], 0, 1, set()
    formules = False
    lecture = csv.reader(io.StringIO(t, newline=""), delimiter=sep)
    try:
        for ligne in lecture:
            n, debut = debut, lecture.line_num + 1
            if not any(c.strip() for c in ligne):
                continue
            total += 1
            if total > MAX_UNITES:
                continue
            entetes = entetes or ligne
            largeurs.add(len(ligne))
            cellules, position = [], 0
            for i, c in enumerate(ligne):
                cellules.append([_colonne(i + 1), position, position + len(c)])
                position += len(c) + 3
                formules |= c[:1] in "=+@" and len(c) > 1 and not _NOMBRE.match(c)
            unites.append(UniteExtraite("ligne", n, f"l{n}", " | ".join(ligne), geometrie={"cellules": cellules}))
    except csv.Error as e:
        return Extraction("tableau", unites, "partiel", {}, avertissements=[*avert, f"Lecture arrêtée vers la ligne {debut} : {e}."])
    if len(largeurs) > 1:
        avert.append(f"Nombre de colonnes variable d'une ligne à l'autre ({min(largeurs)} à {max(largeurs)}).")
    if formules:
        avert.append("Des cellules ressemblent à des formules. Elles sont gardées comme texte, jamais calculées.")
    partiel = borner(unites, total, avert)
    return Extraction("tableau", unites, ("partiel" if partiel else "pret") if unites else "illisible", {"ligne": total},
                      {"separateur": sep, "colonnes": entetes[:200]}, avert)


_NOMBRE = re.compile(r"^[+-]?[\d\s.,]+$")


def _separateur(t: str) -> str:
    """Le séparateur qui donne le même nombre de colonnes, supérieur à un, sur les premières lignes."""
    lignes = [x for x in t.splitlines()[:50] if x.strip()]
    def note(s):
        ns = [len(r) for r in csv.reader(lignes, delimiter=s)]
        courant = max(set(ns), key=ns.count) if ns else 1
        return (ns.count(courant) if courant > 1 else 0, courant)
    return max(";\t,|", key=note)


def _colonne(n: int) -> str:
    r = ""
    while n:
        n, k = divmod(n - 1, 26)
        r = chr(65 + k) + r
    return r


from . import bureautique, image, media, pdf  # noqa: F401 - inscrivent leurs lecteurs
