"""Réglages d'un dossier. Tout ce qui est écrit dans `cases.politiques`, par l'interface ou par une archive, passe par ce modèle."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Politiques(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    conservation_jours: int | None = Field(None, ge=1, le=36500)
    extensions_inactives: list[Annotated[str, Field(pattern=r"^X\d\d$")]] | None = Field(None, max_length=20)
    fournisseurs_autorises: list[Literal["simule", "local", "anthropic", "claude_code"]] | None = None
    plafond_monetaire: Annotated[str, Field(pattern=r"^\d{1,9}(\.\d{1,2})?$")] | None = None


def fusionner(courantes: dict | None, changements: dict) -> dict:
    """Seules les clés données changent. Une valeur nulle retire le réglage."""
    return {k: v for k, v in {**(courantes or {}), **changements}.items() if v is not None}
