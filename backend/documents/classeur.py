"""Lecture d'un registre importé (XLSX, CSV) en grilles de texte. S'exécute dans le processus isolé, jamais dans le serveur."""
from __future__ import annotations

import csv
import datetime as dt
import io
import zipfile
from decimal import Decimal
from itertools import islice
from pathlib import Path

from .isolement import Douteux

LIGNES, COLONNES, ONGLETS, TEXTE = 5000, 40, 40, 32_767
ACTIFS = ("=", "+", "-", "@", "\t", "\r")


def _texte(v) -> str | None:
    """Une cellule en texte, sans perdre zéros, dates ni accents."""
    if v is None:
        return None
    if isinstance(v, bool):
        return "VRAI" if v else "FAUX"
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, float):
        return format(Decimal(repr(v)).normalize(), "f")
    t = str(v)[:TEXTE]
    return t if t.strip() else None


def _lever(c: str) -> str | None:
    """Retire l'apostrophe de neutralisation posée par nos propres exports."""
    c = c[:TEXTE]
    return (c[1:] if c[:1] == "'" and c[1:2] in ACTIFS else c) if c.strip() else None


def grilles(chemin: str, nom: str) -> dict[str, list[list]]:
    """Onglet vers lignes de [texte, est_formule]. Aucune formule n'est évaluée."""
    octets = Path(chemin).read_bytes()
    if octets[:4] == b"PK\x03\x04":
        z = zipfile.ZipFile(io.BytesIO(octets))
        if sum(i.file_size for i in z.infolist()) > 200 * 1024 * 1024 or len(z.infolist()) > 2000:
            raise Douteux("Classeur trop volumineux une fois décompressé.")
        import openpyxl
        w = openpyxl.load_workbook(io.BytesIO(octets), read_only=True, data_only=False, keep_vba=False, keep_links=False)
        return {s.title: [[(_texte(c.value), c.data_type == "f") for c in r] for r in s.iter_rows(max_row=LIGNES, max_col=COLONNES)] for s in w.worksheets[:ONGLETS]}
    try:
        t = octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        t = octets.decode("cp1252", errors="replace")
    sep = max("\t;,", key=t.split("\n", 1)[0].count)
    return {nom.rsplit(".", 1)[0]: [[(_lever(c), False) for c in r[:COLONNES]] for r in islice(csv.reader(io.StringIO(t), delimiter=sep), LIGNES)]}
