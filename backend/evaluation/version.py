"""Empreinte du logiciel, par condition. Un passage ne démarre que sur la version figée avec la campagne."""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import RACINE, config
from backend.storage.models import Parametre

CONDITIONS = ("recherche_seule", "application_initiale", "application_augmentee")


def _fichiers(condition: str) -> list[Path]:
    base = RACINE / "backend"
    moi = [*base.glob("evaluation/**/*.py"), base / "api" / "routes_evaluation.py"]
    if condition == "recherche_seule":
        return [*moi, *(f for d in ("storage", "documents", "domain") for f in base.glob(f"{d}/**/*.py")), RACINE / "requirements.lock"]
    fs = set(base.rglob("*.py")) - set(moi)
    if condition == "application_initiale":   # les extensions y sont inactives : les modifier ne change pas cette condition
        fs = {f for f in fs if not (f.parent.name == "modules" and f.name[0] == "x")}
        return [*fs, RACINE / "spec" / "modules.json", RACINE / "requirements.lock"]
    return [*fs, RACINE / "spec" / "modules.json", RACINE / "spec" / "extensions.json", RACINE / "requirements.lock"]


@lru_cache(maxsize=8)
def _code(condition: str) -> str:
    """Lu une fois par processus : c'est le code chargé qui compte, pas celui qu'un éditeur vient d'enregistrer."""
    h = hashlib.sha256()
    for f in sorted(f for f in _fichiers(condition) if f.is_file()):
        h.update(str(f.relative_to(RACINE)).encode() + b"\0" + f.read_bytes())
    return h.hexdigest()


def _interface() -> bytes:
    """La page d'entrée nomme ses fichiers par leur empreinte : elle change à chaque construction différente."""
    index = config().dossier_web / "index.html"
    return index.read_bytes() if index.is_file() else b""


def empreintes(db: Session) -> dict[str, str]:
    """Code, et pour les deux conditions qui emploient l'application, interface construite et réglages des fournisseurs."""
    interface = _interface()
    reglages = json.dumps([[p.nom, p.valeur] for p in db.scalars(select(Parametre).where(Parametre.nom.startswith("fournisseur:")).order_by(Parametre.nom))], sort_keys=True).encode()
    return {c: hashlib.sha256(_code(c).encode() + (b"" if c == "recherche_seule" else interface + reglages)).hexdigest() for c in CONDITIONS}
