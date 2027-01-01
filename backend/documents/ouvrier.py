"""Corps du processus isolé. Rien ici n'accède à la base ni à la configuration du serveur."""
from __future__ import annotations

import json
import os
import resource
import sys
from dataclasses import asdict
from pathlib import Path


def _borner(b: dict) -> bool:
    for quoi, v in ((resource.RLIMIT_AS, b["memoire"]), (resource.RLIMIT_CPU, b["cpu_s"]), (resource.RLIMIT_FSIZE, b["sortie"]),
                    (resource.RLIMIT_NOFILE, 64), (resource.RLIMIT_CORE, 0)):
        resource.setrlimit(quoi, (v, v))
    try:
        # Espace réseau vide. Certains noyaux l'interdisent : les lecteurs n'ouvrent de toute façon aucune adresse.
        os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNET)
        return True
    except OSError:
        return False


def _extraire(mime: str, chemin: str) -> dict:
    from . import extraction
    return asdict(extraction.LECTEURS[mime](Path(chemin)))


def _ocr(**kw) -> dict:
    from .ocr import lire_image
    return lire_image(**kw)


def _rendre(**kw) -> dict:
    from .pdf import rendre_page
    return rendre_page(**kw)


def _preparer(**kw) -> dict:
    from .image_preparee import preparer
    return preparer(**kw)


def _classeur(**kw) -> dict:
    from .classeur import grilles
    return grilles(**kw)


def _epreuve(mode: str) -> dict:
    """Sert aux essais des limites : consommer la mémoire, le temps, ou tenter une connexion."""
    if mode == "memoire":
        return {"n": len(bytearray(1 << 36))}
    if mode == "temps":
        while True:
            pass
    if mode == "reseau":
        import socket
        with socket.socket() as s:
            s.settimeout(1)
            return {"code": s.connect_ex(("127.0.0.1", 9))}
    return {"env": sorted(os.environ)}


TACHES = {"extraire": _extraire, "ocr": _ocr, "rendre": _rendre, "preparer": _preparer, "classeur": _classeur, "epreuve": _epreuve}


def main() -> None:
    from .isolement import Douteux, Protege
    d = json.loads(sys.stdin.buffer.read())
    _borner(d["bornes"])
    # Une bibliothèque bavarde ne doit pas se mêler au JSON rendu.
    sortie = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    try:
        r = {"resultat": TACHES[d["tache"]](**d["params"])}
    except Douteux as e:
        r = {"douteux": str(e)}
    except Protege as e:
        r = {"protege": str(e)}
    except MemoryError:
        r = {"douteux": "Lecture au-delà de la mémoire permise."}
    except Exception as e:  # noqa: BLE001 - le type suffit, le message pourrait citer la pièce
        r = {"douteux": f"Structure illisible ({type(e).__name__})."}
    sortie.write(json.dumps(r, ensure_ascii=False).encode("utf-8", "replace"))
    sortie.flush()
    os._exit(0)
