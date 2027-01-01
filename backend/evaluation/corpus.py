"""Pièces d'un cas : lignes numérotées, dates de disponibilité, citations vérifiées, détection de fuites. Fonctions pures."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable

from backend.domain.erreurs import CitationInvalide, Invalide

_PREFIXE = re.compile(r"^L\d+\s*[-\u2013\u2014]\s*")
_REF = re.compile(r"^(?P<s>[SR]\d+)(?:@(?P<r>\d+))?:L(?P<a>\d+)(?:-L(?P<b>\d+))?(?:\[(?P<d>\d+):(?P<f>\d+)\])?$")


def empreinte(contenu) -> str:
    return hashlib.sha256(json.dumps(contenu, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def plat(t: str | None) -> str:
    sans = "".join(c for c in unicodedata.normalize("NFD", (t or "").casefold()) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", sans).split())


def lignes(texte: str) -> list[str]:
    """Lignes non vides, sans leur ancien numéro : la copie les renumérote."""
    return [x for ligne in texte.splitlines() if (x := _PREFIXE.sub("", ligne.strip()).strip())]


def rendre(ls: list[str]) -> str:
    return "\n".join(f"L{i:02d} - {t}" for i, t in enumerate(ls, 1)) + "\n"


def separer(pieces: list[dict], coupure: dt.date) -> tuple[list[dict], list[dict]]:
    """(visibles, réservées). `pieces` : {texte, disponible_le, reservee, nom}. Une date inconnue ou tardive n'est jamais montrée d'office."""
    visibles, reservees = [], []
    for n, p in enumerate(pieces, 1):
        ls, le = lignes(p["texte"]), p.get("disponible_le")
        if not ls:
            raise Invalide(f"Pièce {n} sans texte. Seules les pièces transcrites entrent dans une évaluation.")
        if p.get("reservee"):
            reservees.append({"code": f"R{len(reservees) + 1:02d}", "nom": p.get("nom"), "disponible_le": le.isoformat() if le else None, "lignes": ls})
            continue
        if le is None:
            raise Invalide(f"Pièce {n} : sa date de disponibilité est inconnue. Datez-la ou réservez-la.")
        if le > coupure:
            raise Invalide(f"Pièce {n} : disponible après la date de coupure. Réservez-la.")
        visibles.append({"code": f"S{len(visibles) + 1:03d}", "lignes": ls})
    if not visibles:
        raise Invalide("Aucune pièce lisible à la date de coupure.")
    return visibles, reservees


def citer(ref: str, pieces: list[dict]) -> dict:
    """Passage exact dans le corpus donné. Une source inventée, une ligne absente ou une transcription modifiée échouent."""
    m = _REF.match(ref.strip())
    p = next((p for p in pieces if m and p["code"] == m["s"]), None)
    if p is None or int(m["r"] or 1) != 1:
        raise CitationInvalide(f"{ref[:60]} ne désigne aucune pièce de ce dossier.", ref=ref[:60])
    a, b = int(m["a"]), int(m["b"] or m["a"])
    if not 1 <= a <= b <= len(p["lignes"]):
        raise CitationInvalide(f"{ref[:60]} : ligne absente de la pièce.", ref=ref[:60])
    t = "\n".join(p["lignes"][a - 1:b])
    if m["d"] is not None:
        d, f = int(m["d"]), int(m["f"])
        if a != b or not 0 <= d < f <= len(t):
            raise CitationInvalide(f"{ref[:60]} : sélection hors de la ligne.", ref=ref[:60])
        t = t[d:f]
    canon = f"{p['code']}@1:L{a:02d}" + (f"-L{b:02d}" if b != a else "") + (f"[{m['d']}:{m['f']}]" if m["d"] is not None else "")
    return {"ref": canon, "texte": t}


def fuites(visibles: Iterable[str], marqueurs: list[str], reservees: list[dict]) -> list[str]:
    """Ce qui trahirait la solution dans ce que voit un lecteur : un marqueur du corrigé, ou une ligne recopiée d'une pièce réservée."""
    bloc = f" {plat(' '.join(visibles))} "
    res = [f"marqueur n° {i}" for i, m in enumerate(marqueurs, 1) if f" {plat(m)} " in bloc]
    for p in reservees:
        res += [f"{p['code']}, ligne {i}" for i, t in enumerate(p["lignes"], 1) if len(plat(t)) >= 25 and f" {plat(t)} " in bloc]
    return res


# Ce qui trahirait la condition de production aux évaluateurs.
_TRACES = re.compile(r"\b[MXR]\d{2}(?:[.-]\d+)?\b|\b(?:[AEGDHTJP]|PISTE|CALC|RUN|ENT|HOR|SCENE|VAR|EX)-?\d{1,4}\b"
                     r"|\b(?:cold ?case|module|extension|agent|ia|intelligence artificielle|simulation|recherche documentaire|recherche seule|plein texte|"
                     r"application (?:initiale|augment[ée]e)|le logiciel|l['’]application)\b", re.IGNORECASE)


def traces(textes: Iterable[str], corpus: Iterable[str]) -> list[str]:
    """Termes qui nomment un outil ou un code interne. Un terme que les pièces emploient elles-mêmes reste permis."""
    lus = f" {plat(' '.join(corpus))} "
    return sorted({m[0] for t in textes for m in _TRACES.finditer(t) if f" {plat(m[0])} " not in lus})
