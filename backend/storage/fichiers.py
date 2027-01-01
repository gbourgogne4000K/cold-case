"""Stockage privé des octets reçus : dépôt temporaire, empreinte, finalisation atomique, lecture seule."""
from __future__ import annotations

import hashlib
import os
import uuid
from pathlib import Path
from typing import BinaryIO

from backend.config import config
from backend.domain.erreurs import Introuvable, Invalide


def racine(case_id) -> Path:
    p = config().donnees / str(uuid.UUID(str(case_id)))
    p.mkdir(parents=True, exist_ok=True, mode=0o700)
    return p


def recevoir(case_id, flux: BinaryIO) -> tuple[Path, str, int]:
    """Écrit dans une zone d'attente. Rien n'est lisible tant que `finaliser` n'a pas été appelé."""
    att = racine(case_id) / "attente"
    att.mkdir(exist_ok=True, mode=0o700)
    chemin, h, n, limite = att / uuid.uuid4().hex, hashlib.sha256(), 0, config().taille_max
    try:
        with open(chemin, "xb") as f:
            while bloc := flux.read(1 << 20):
                n += len(bloc)
                if n > limite:
                    raise Invalide("Fichier trop volumineux.", limite=limite)
                h.update(bloc)
                f.write(bloc)
            f.flush()
            os.fsync(f.fileno())
    except BaseException:
        chemin.unlink(missing_ok=True)
        raise
    return chemin, h.hexdigest(), n


def finaliser(case_id, attente: Path) -> str:
    """Renvoie le chemin relatif définitif, au nom opaque."""
    d = racine(case_id) / "originaux"
    d.mkdir(exist_ok=True, mode=0o700)
    cible = d / uuid.uuid4().hex
    os.chmod(attente, 0o400)
    os.replace(attente, cible)
    return str(cible.relative_to(config().donnees))


def ouvrir(chemin: str) -> Path:
    base = config().donnees.resolve()
    p = (base / chemin).resolve()
    if base not in p.parents:
        raise Invalide("Chemin hors du stockage.")
    if not p.is_file():
        raise Introuvable("Fichier absent du stockage.")
    return p


def effacer(chemins: list[str]) -> int:
    """Supprime des octets conservés. À appeler une fois la transaction validée. Aucune promesse sur les copies du support physique."""
    n, base = 0, config().donnees.resolve()
    for c in chemins:
        p = (base / c).resolve()
        if base in p.parents and p.is_file():
            p.unlink()
            n += 1
    return n


def du_dossier(case_id, chemin: str) -> bool:
    """Le chemin désigne bien un fichier de ce dossier, et pas celui d'un autre."""
    d = (config().donnees / str(uuid.UUID(str(case_id)))).resolve()
    return d in (config().donnees.resolve() / chemin).resolve().parents


def purger_attente(age_s: int = 3600) -> int:
    """Répare les dépôts interrompus."""
    import time
    n = 0
    for f in config().donnees.glob("*/attente/*"):
        if time.time() - f.stat().st_mtime > age_s:
            f.unlink(missing_ok=True)
            n += 1
    return n
