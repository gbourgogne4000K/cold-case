"""Signal de reconnaissance, et état réel de chaque ligne après le passage des agents."""
from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from backend.agents import couverture_lignes, reconnaissance
from backend.api.commun import Lecture

router = APIRouter(tags=["agents"])


class Reconnaissance(BaseModel):
    signal: bool
    passages: list[str]
    propositions: list[str]
    elements: list[str]
    phrase: str | None = None


@router.get("/cases/{case}/reconnaissance")
def lire_reconnaissance(ctx: Lecture) -> Reconnaissance:
    return Reconnaissance(**reconnaissance.marques(ctx))


class LigneCouverte(BaseModel):
    repere: str
    etat: Literal["jamais_remise", "remise", "citee", "controlee"]
    texte: str


class PieceCouverte(BaseModel):
    source: str
    titre: str
    lignes: int
    remises: int
    citees: int
    controlees: int
    jamais_citees: list[str]
    detail: list[LigneCouverte] = []


@router.get("/cases/{case}/lignes-couvertes")
def lignes_couvertes(ctx: Lecture, source: Annotated[str | None, Query(description="Une pièce, avec le détail de chaque ligne")] = None) -> list[PieceCouverte]:
    res: list[dict[str, Any]] = couverture_lignes.relever(ctx, [source] if source else None)
    return [PieceCouverte(**(x if source else x | {"detail": []})) for x in res]
