"""Lecture des formats complexes dans un processus séparé : mémoire, temps, taille de sortie et réseau bornés.

Le processus ne reçoit ni l'environnement du serveur ni l'adresse de la base. Il rend du JSON, rien d'autre.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from dataclasses import dataclass

from backend.config import RACINE

Mo = 1024 * 1024


class Douteux(Exception):
    """Le fichier met en défaut un contrôle de sécurité ou ne se laisse pas lire dans les limites : quarantaine."""


class Protege(Exception):
    """Support chiffré ou protégé : sain mais illisible en l'état."""


@dataclass(frozen=True)
class Bornes:
    memoire: int = 1536 * Mo     # espace d'adressage du processus et de ses enfants
    cpu_s: int = 60
    delai_s: int = 90
    sortie: int = 256 * Mo


LECTURE = Bornes()
REGISTRE = Bornes(memoire=640 * Mo, cpu_s=30, delai_s=45, sortie=64 * Mo)
OCR = Bornes(memoire=1536 * Mo, cpu_s=120, delai_s=180)

_AMORCE = "import sys; sys.path.insert(0, sys.argv[1]); from backend.documents.ouvrier import main; main()"


def isoler(tache: str, params: dict, bornes: Bornes = LECTURE) -> dict:
    """Exécute `tache` (voir ouvrier.TACHES). Tout dépassement ou arrêt anormal devient un motif de quarantaine."""
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "OMP_THREAD_LIMIT": "1", "OPENBLAS_NUM_THREADS": "1"}
    if "TESSDATA_PREFIX" in os.environ:
        env["TESSDATA_PREFIX"] = os.environ["TESSDATA_PREFIX"]
    commande = [sys.executable, "-I", "-c", _AMORCE, str(RACINE)]
    demande = json.dumps({"tache": tache, "params": params, "bornes": bornes.__dict__}).encode()
    p = subprocess.Popen(commande, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, cwd="/",
                         start_new_session=True, close_fds=True)
    try:
        sortie, _ = p.communicate(demande, timeout=bornes.delai_s)
    except subprocess.TimeoutExpired:
        raise Douteux(f"Lecture interrompue après {bornes.delai_s} secondes.") from None
    finally:
        # Tesseract est un petit-enfant : on arrête tout le groupe, puis on récolte l'enfant.
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.stdout.close()
        p.wait()
    try:
        r = json.loads(sortie)
    except ValueError:
        raise Douteux("Le lecteur s'est arrêté avant la fin : mémoire, temps de calcul ou structure hors limites.") from None
    if "douteux" in r:
        raise Douteux(r["douteux"])
    if "protege" in r:
        raise Protege(r["protege"])
    return r["resultat"]
