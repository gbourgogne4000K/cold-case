"""« Pistes à vérifier » : liste commune, filtres, décision humaine."""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.api.commun import Cle, Decision, Lecture, idempotent
from backend.domain import pistes
from backend.domain.erreurs import Introuvable
from backend.storage import depot

router = APIRouter(tags=["pistes"])


@router.get("/cases/{case}/pistes")
def lister(ctx: Lecture, acte: str | None = None, periode: str | None = None, source: str | None = None, nouveaute: pistes.Nouveaute | None = None, objection: bool | None = None,
           accessibilite: Literal["dans_le_dossier", "a_demander"] | None = None, etat: Literal["a_verifier", "a_revoir", "retenue", "en_attente", "rejetee", "close"] | None = None) -> dict:
    return pistes.liste(ctx, acte=acte, periode=periode, source=source, nouveaute=nouveaute, objection=objection, accessibilite=accessibilite, etat=etat)


@router.get("/cases/{case}/pistes/{code}")
def lire(code: str, ctx: Lecture) -> dict:
    v = depot.objet(ctx, code)
    if v.objet.categorie != pistes.CATEGORIE:
        raise Introuvable("Piste introuvable.")
    return pistes.presenter(ctx, v)


class DecisionPiste(BaseModel):
    decision: Literal["retenir", "mettre_en_attente", "rejeter", "clore", "rouvrir"]
    motif: str = Field(min_length=5)
    reouverture: str | None = None
    rev_base: int | None = None


@router.post("/cases/{case}/pistes/{code}/decision")
def decider(code: str, d: DecisionPiste, ctx: Decision, cle: Cle) -> dict:
    return idempotent(ctx, f"piste:{code}", cle, lambda: pistes.presenter(ctx, pistes.decider(ctx, code, d.decision, d.motif, d.reouverture, d.rev_base)))
