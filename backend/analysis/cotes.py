"""Cotes, numéros d'affaire et noms d'annexe : sont-ils les mêmes, et un passage les nomme-t-il ?

Trois réponses : « oui », « non », « doute ». Un doute se tranche à la main : il n'est ni un refus, ni un accord.
Les séparateurs entre nombres comptent (1/12 n'est pas 11/2), ceux qui collent une lettre à un nombre ne comptent pas (AX-734, AX 734).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from itertools import pairwise

VERSION = "1.0"
# Ce qu'une même chose peut s'appeler. « annexe » et « affaire » ne désignent pas un objet saisi.
GENRES = {**dict.fromkeys(("objet", "scelle", "piece", "element", "prelevement", "echantillon", "cote"), "objet"), "annexe": "annexe",
          **dict.fromkeys(("affaire", "dossier", "procedure", "pv", "rg", "enquete", "parquet"), "affaire")}
SUITES = {"bis", "ter", "quater", "quinquies"}
_NUMERO = re.compile(r"\b(?:n\s?[°º]s?|num[ée]ros?\b|nos?\b\.?)(?=\s*\w*\d)", re.I)
_MOT = re.compile(r"\d+|[^\W\d_]+")
_LISTE = {"et", "ou", "a", "au", "aux"}


def _sans_accent(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.casefold()) if not unicodedata.combining(c))


@dataclass(frozen=True)
class Mot:
    t: str        # forme comparable
    brut: str
    avant: str    # ce qui le sépare du mot précédent, tel qu'écrit
    apres: str    # ce qui le sépare du mot suivant

    @property
    def nombre(self) -> bool:
        return self.t[0].isdigit()

    @property
    def genre(self) -> str | None:
        return GENRES.get(self.t) or GENRES.get(self.t[:-1] if self.t.endswith("s") else self.t)


def mots(texte: str) -> list[Mot]:
    t = _NUMERO.sub(lambda m: " " * len(m[0]), texte or "")
    ms = list(_MOT.finditer(t))
    fins = [0, *(m.end() for m in ms)]
    debuts = [*(m.start() for m in ms), len(t)]
    return [Mot(_sans_accent(m[0]), m[0], t[fins[i]:m.start()], t[m.end():debuts[i + 1]]) for i, m in enumerate(ms)]


def _trait(sep: str) -> str:
    """Séparateur significatif entre deux nombres : barre, tiret ou point ; sinon un blanc."""
    return next((s for s in ("/", "-", ".") if s in re.sub(r"[–—‑_]", "-", sep)), " ")


def _coeur(ms: list[Mot]) -> tuple[str | None, list[Mot]]:
    """Genre annoncé (« scellé », « annexe », « affaire ») et cote elle-même."""
    genre = None
    while len(ms) > 1 and ms[0].genre:
        genre, ms = ms[0].genre, ms[1:]
    return genre, ms


def _meme_nombre(a: str, b: str) -> str:
    if a == b:
        return "oui"
    # Zéros de tête, et année sur deux ou quatre chiffres : la même cote, ou une autre. À contrôler.
    return "doute" if int(a) == int(b) or {len(a), len(b)} == {2, 4} and max(a, b, key=len)[:2] in ("19", "20") and a[-2:] == b[-2:] else "non"


def _pire(*rs: str) -> str:
    return "non" if "non" in rs else "doute" if "doute" in rs else "oui"


def _aligner(x: list[Mot], y: list[Mot]) -> str:
    rs = []
    for a, b in zip(x, y, strict=True):
        rs.append(_meme_nombre(a.t, b.t) if a.nombre and b.nombre else "oui" if a.t == b.t else "non")
    for (a, a2), (b, _) in zip(pairwise(x), pairwise(y), strict=True):
        if a.nombre and a2.nombre and _trait(a.apres) != _trait(b.apres):
            rs.append("doute")
    return _pire(*rs)


def comparer(a: str, b: str) -> str:
    """Deux cotes écrites désignent-elles la même chose ?"""
    (ga, x), (gb, y) = _coeur(mots(a)), _coeur(mots(b))
    if not x or not y:
        return "doute"
    genres = "non" if ga and gb and ga != gb else "oui"
    if len(x) == len(y):
        return _pire(genres, _aligner(x, y))
    court, long = sorted((x, y), key=len)
    if all(m.nombre for m in x + y) and "".join(m.t for m in x) == "".join(m.t for m in y):
        # « 24117 » pour « 24-117 » : un séparateur oublié reste possible, à condition qu'un des deux n'en porte aucun.
        return _pire(genres, "doute" if len(court) == 1 else "non")
    n = len(court)
    devant, derriere = long[:-n], long[n:]
    if _aligner(court, long[-n:]) != "non" and all(not m.nombre for m in devant):
        return _pire(genres, "doute")              # « D 24/117 » et « 24/117 »
    if _aligner(court, long[:n]) != "non" and all(not m.nombre and len(m.t) > 1 and m.t not in SUITES for m in derriere):
        return _pire(genres, "doute")              # « E » et « E, sac rouge » ; « 3 bis » et « 3 A » sont d'autres cotes
    return "non"


def _genre_annonce(ms: list[Mot], i: int) -> str | None:
    """Genre qui gouverne le mot i : « scellés 2, 3 et 4 » annonce un scellé pour 4. « ? » si un autre mot s'interpose."""
    for m in reversed(ms[:i]):
        if m.genre:
            return m.genre
        if not (m.nombre or len(m.t) == 1 or m.t in _LISTE):
            return None
    return None


def _colle(sep: str) -> bool:
    return bool(re.fullmatch(r"[-–‑_./]|\s*/\s*", sep)) or sep == ""


def nomme(texte: str, cote: str) -> str:
    """Le texte nomme-t-il cette cote, en mots et nombres entiers ?"""
    genre, c = _coeur(mots(cote))
    ms = mots(texte)
    if not c or not ms:
        return "non"
    n, trouve = len(c), "non"
    for i in range(len(ms) - n + 1):
        vu = ms[i:i + n]
        r = _aligner(c, vu)
        if r == "non":
            continue
        annonce = _genre_annonce(ms, i)
        if n == 1 and len(c[0].t) == 1 and not c[0].nombre:
            if c[0].brut.upper() != vu[0].brut and not (annonce and vu[0].brut.upper() == c[0].brut.upper() and vu[0].t != "a") or vu[0].apres[:1] in ("'", "’"):
                continue      # le verbe « a », la préposition « À », l'élision « D' »
            debut = not vu[0].avant.strip(" \t«\"(") and i == 0 or re.search(r"[.!?\n]\s*$", vu[0].avant)
            if not annonce and debut and re.fullmatch(r"\s+", vu[0].apres) and i + 1 < len(ms) and ms[i + 1].brut.islower():
                r = "doute"   # « A comparé les fibres »
        if annonce and genre and annonce != genre:
            continue
        if all(m.nombre for m in c) and n == 1 and not annonce:
            r = "doute"       # « 3 » dans « 3 fibres »
        if genre and not annonce:
            r = "doute"
        # Un prolongement collé (« 1/12/3 », « 3 bis », « 7.2 ») désigne peut-être autre chose.
        suite, avant = ms[i + n] if i + n < len(ms) else None, ms[i - 1] if i else None
        if suite and (suite.t in SUITES or _colle(vu[-1].apres) and (vu[-1].nombre or suite.nombre)):
            r = "doute"
        if avant and not avant.genre and _colle(vu[0].avant) and (vu[0].nombre or avant.nombre):
            r = "doute"
        if r == "oui":
            return "oui"
        trouve = "doute"
    if trouve == "non":
        if n == 1:
            for i, (a, lien, b) in enumerate(zip(ms, ms[1:], ms[2:], strict=False)):   # « scellés 1 à 5 », « objets A à E »
                if lien.t == "a" and _genre_annonce(ms, i) and _entre(a, c[0], b):
                    return "doute"
        elif not any(m.nombre or len(m.t) == 1 for m in c) and {m.t for m in c if len(m.t) > 2} <= {m.t for m in ms}:
            return "doute"    # les mots y sont, dans un autre ordre
    return trouve


def _entre(a: Mot, x: Mot, b: Mot) -> bool:
    if a.nombre and x.nombre and b.nombre:
        return int(a.t) < int(x.t) < int(b.t)
    return all(len(m.t) == 1 and not m.nombre for m in (a, x, b)) and a.t < x.t < b.t


_VIDES = {"de", "des", "du", "la", "le", "les", "un", "une", "et", "ou", "au", "aux", "en", "sur", "par", "pour", "dans"}


def _utiles(t: str) -> set[str]:
    return {m.t.rstrip("s") or m.t for m in mots(t) if m.t not in _VIDES and (len(m.t) > 1 or m.nombre)}


def comparer_termes(a: str, b: str) -> str:
    """Examen ou lieu : mêmes mots pleins, l'un plus précis que l'autre (doute), ou autre chose."""
    x, y = _utiles(a), _utiles(b)
    return "oui" if x == y else "doute" if x <= y or y <= x else "non"


def evoque(texte: str, terme: str) -> bool:
    """Le texte porte au moins un mot plein du terme. « comparaison de fibres » est évoquée par « fibres indistinctes »."""
    return bool(_utiles(terme) & _utiles(texte))
