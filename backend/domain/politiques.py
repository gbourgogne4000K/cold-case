"""Réglages d'un dossier. Tout ce qui est écrit dans `cases.politiques`, par l'interface ou par une archive, passe par ce modèle."""
from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Politiques(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conservation_jours: int | None = Field(None, ge=1, le=36500)
    extensions_inactives: list[Annotated[str, Field(pattern=r"^X\d\d$")]] | None = Field(None, max_length=20)
    fournisseurs_autorises: list[Literal["simule", "local", "anthropic", "claude_code"]] | None = None
    ferme_le: Annotated[str, Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?\+00:00$")] | None = Field(None, description="Passé cet instant, seul un responsable ouvre encore le dossier")
    plafond_monetaire: Annotated[str, Field(pattern=r"^\d{1,9}(\.\d{1,2})?$")] | None = None


def ferme(politiques: dict | None) -> bool:
    """Vrai si l'accès des membres non responsables est échu. Une date illisible ferme aussi."""
    if not (v := (politiques or {}).get("ferme_le")):
        return False
    try:
        return dt.datetime.now(dt.UTC) > dt.datetime.fromisoformat(v)
    except (TypeError, ValueError):
        return True


def fusionner(courantes: dict | None, changements: dict) -> dict:
    """Seules les clés données changent. Une valeur nulle retire le réglage."""
    return {k: v for k, v in {**(courantes or {}), **changements}.items() if v is not None}
