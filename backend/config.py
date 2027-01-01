"""Configuration lue dans l'environnement. Aucun secret par défaut, tout est local."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def _base_defaut() -> str:
    sock = os.environ.get("CC_PG_SOCKET", str(RACINE / "var" / "pgsock"))
    return f"postgresql+psycopg://coldcase@/coldcase?host={sock}"


@dataclass(frozen=True)
class Config:
    url_base: str = field(default_factory=lambda: os.environ.get("CC_DATABASE_URL") or _base_defaut())
    donnees: Path = field(default_factory=lambda: Path(os.environ.get("CC_DATA_DIR", RACINE / "var" / "donnees")))
    hote: str = field(default_factory=lambda: os.environ.get("CC_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.environ.get("CC_PORT", "8730")))
    taille_max: int = field(default_factory=lambda: int(os.environ.get("CC_TAILLE_MAX", str(200 * 1024 * 1024))))
    duree_session_h: int = field(default_factory=lambda: int(os.environ.get("CC_SESSION_H", "12")))
    travailleurs: int = field(default_factory=lambda: int(os.environ.get("CC_TRAVAILLEURS", "2")))
    cookie_securise: bool = field(default_factory=lambda: os.environ.get("CC_COOKIE_SECURE", "0") == "1")
    dossier_web: Path = field(default_factory=lambda: RACINE / "frontend" / "dist")


def config() -> Config:
    """Relue à chaque appel : les tests changent l'environnement."""
    return Config()
