"""Seul accès au corrigé et aux pièces réservées."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.domain.erreurs import Conflit, Interdit

from .corpus import empreinte
from .modeles import Cas, Scelle


class DejaFaite(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document: str = Field(min_length=3)
    point: str | None = None
    ref: str = Field(description="Passage visible qui montre que l'action a déjà eu lieu")


class VerificationUtile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    point: str = Field(min_length=3)
    document: str | None = None
    preuve: str = Field(description="Passage d'une pièce réservée, par exemple R01:L02")


class Corrige(BaseModel):
    """Connu du seul responsable jusqu'à la révélation."""
    model_config = ConfigDict(extra="forbid")
    famille: str = Field("", max_length=60, description="Ce que le cas met à l'épreuve")
    resume: str = Field(min_length=10)
    aucune_verification_utile: bool = False
    verifications_utiles: list[VerificationUtile] = []
    deja_faites: list[DejaFaite] = []
    fausses_pistes: list[str] = []
    marqueurs: list[str] = Field(default=[], description="Termes qui ne doivent apparaître nulle part avant la révélation")


def poser(db: Session, cas: Cas, corrige: dict, pieces: list[dict]) -> None:
    cas.empreinte_scelle = empreinte([corrige, pieces])
    db.add(cas)
    db.flush()
    db.add(Scelle(cas_id=cas.id, corrige=corrige, pieces=pieces))
    db.flush()


def _lire(db: Session, cas: Cas) -> Scelle:
    s = db.get(Scelle, cas.id)
    if s is None or empreinte([s.corrige, s.pieces]) != cas.empreinte_scelle:
        raise Conflit(f"{cas.code} : le contenu scellé ne correspond plus à l'empreinte posée au dépôt.")
    return s


def ouvrir(db: Session, cas: Cas, role: Literal["responsable", "lecteur", "evaluateur"]) -> dict:
    """Le responsable à tout moment ; un évaluateur après révélation, ses avis aveugles étant alors tous rendus ; un lecteur jamais."""
    if role != "responsable" and not (role == "evaluateur" and cas.revele_le is not None):
        raise Interdit("Le corrigé et les pièces réservées ne sont pas accessibles.")
    s = _lire(db, cas)
    return {"corrige": s.corrige, "pieces": s.pieces}


def pour_controle(db: Session, cas: Cas) -> dict:
    """Usage interne au serveur : contrôle de fuite et règles d'issue. Ne jamais en mettre le contenu dans une réponse."""
    s = _lire(db, cas)
    return {"corrige": s.corrige, "pieces": s.pieces}
