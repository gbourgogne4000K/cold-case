#!/usr/bin/env python3
"""Contrôle un dossier préparé : python3 verifier_dossier.py chemin/du/dossier

Noms, formats, fichiers vides, inventaire complet, empreintes. Ne modifie rien et ne juge ni la qualité ni la fidélité des pièces.
"""
import csv
import hashlib
import re
import sys
from pathlib import Path

NOM = re.compile(r"^\d{4}_(\d{4}(-\d\d){0,2}|sans-date)_[a-z0-9-]+(_[a-z0-9-]+)*\.(txt|md|csv|pdf|docx|xlsx|png|jpe?g|wav|mp4)$")
COLONNES = ["numero", "fichier", "titre", "auteur", "producteur", "date_document", "date_consultation", "adresse", "langue", "nature", "famille", "integralite", "droits", "sha256", "remarques"]
NATURES = {"original", "reproduction", "scan", "transcription", "traduction", "resume", "edition"}
TAILLE_MAX = 200 * 1024 * 1024   # limite de l'application


def controler(racine: Path) -> list[str]:
    defauts = [f"{n} manque" for n in ("CADRAGE.md", "INVENTAIRE.csv", "pieces") if not (racine / n).exists()]
    if (racine / "INVENTAIRE.csv").exists():
        with open(racine / "INVENTAIRE.csv", encoding="utf-8-sig", newline="") as f:
            lecteur = csv.DictReader(f, delimiter=";")
            if manquantes := [c for c in COLONNES if c not in (lecteur.fieldnames or [])]:
                return [*defauts, f"INVENTAIRE.csv : colonnes absentes : {', '.join(manquantes)}"]
            lignes = list(lecteur)
    else:
        lignes = []
    inventaire, numeros = {}, set()
    for n, x in enumerate(lignes, 2):
        nom = Path((x["fichier"] or "").replace("\\", "/")).name
        if not nom:
            defauts.append(f"INVENTAIRE.csv, ligne {n} : fichier vide")
            continue
        if nom in inventaire:
            defauts.append(f"{nom} : deux lignes d'inventaire")
        if x["numero"] in numeros:
            defauts.append(f"numéro {x['numero']} employé deux fois")
        if not nom.startswith(f"{x['numero']}_"):
            defauts.append(f"{nom} : le numéro de l'inventaire est {x['numero']}")
        if x["nature"] not in NATURES:
            defauts.append(f"{nom} : nature « {x['nature']} » inconnue")
        if x["integralite"] not in ("complet", "partiel", "illisible"):
            defauts.append(f"{nom} : intégralité « {x['integralite']} » inconnue")
        if not x["famille"]:
            defauts.append(f"{nom} : famille vide, écrire « inconnue » si le lien n'est pas établi")
        inventaire[nom] = x
        numeros.add(x["numero"])
    vus = {}
    for d in ("pieces", "a-reserver"):
        for p in sorted((racine / d).rglob("*")) if (racine / d).is_dir() else []:
            if not p.is_file():
                continue
            if not NOM.match(p.name):
                defauts.append(f"{d}/{p.name} : nom ou format inattendu")
            if not 0 < p.stat().st_size <= TAILLE_MAX:
                defauts.append(f"{d}/{p.name} : fichier vide ou de plus de 200 Mo")
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            if h in vus:
                defauts.append(f"{d}/{p.name} : mêmes octets que {vus[h]}")
            vus.setdefault(h, p.name)
            x = inventaire.pop(p.name, None)
            if x is None:
                defauts.append(f"{d}/{p.name} : absent de l'inventaire")
            elif (x["sha256"] or "").strip().lower() != h:
                defauts.append(f"{d}/{p.name} : empreinte différente de l'inventaire")
            if p.suffix in (".txt", ".md", ".csv"):
                try:
                    p.read_text(encoding="utf-8")
                except UnicodeDecodeError:
                    defauts.append(f"{d}/{p.name} : le texte n'est pas en UTF-8")
    defauts += [f"{n} : dans l'inventaire, mais pas dans le dossier" for n in inventaire]
    if not vus:
        defauts.append("aucune pièce")
    return defauts


if __name__ == "__main__":
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_dir():
        raise SystemExit(__doc__)
    trouves = controler(Path(sys.argv[1]))
    print("\n".join(f"- {d}" for d in trouves) or "Dossier bien rangé. La fidélité des pièces reste à vérifier.")
    raise SystemExit(bool(trouves))
