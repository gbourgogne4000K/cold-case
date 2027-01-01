"""Noms et identifiants à protéger avant un envoi distant. Responsable seulement. Un terme ne passe jamais par une adresse, un journal ou une réponse gardée."""
from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from backend.agents import concordance
from backend.api.commun import Decision

router = APIRouter(tags=["termes"])
Terme = Annotated[str, StringConstraints(min_length=1, max_length=300)]


class Corps(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PassageVu(BaseModel):
    ref: str
    extrait: str


class TermeATraiter(BaseModel):
    terme: str
    genre: Literal["nom", "telephone", "courriel", "adresse", "compte", "identifiant"]
    nombre: int
    passages: list[PassageVu]
    code_propose: str


class TermeCode(BaseModel):
    terme: str
    code: str


class TermeDeclare(BaseModel):
    terme: str
    par: str | None
    le: str


class Termes(BaseModel):
    fictif: bool
    avertissement: str
    a_traiter: list[TermeATraiter]
    codes: list[TermeCode]
    pas_personnels: list[TermeDeclare]


class ListeTermes(Corps):
    termes: list[Terme] = Field(min_length=1, max_length=2000)


class EcrituresTerme(Corps):
    termes: list[Terme] = Field(min_length=1, max_length=100, description="Écritures d'une même personne ou d'une même donnée")
    code: str | None = Field(None, pattern=r"^[A-Z]{1,5}-\d{1,4}$", description="Vide : proposé par le serveur")


class CodageTermes(Corps):
    groupes: list[EcrituresTerme] = Field(min_length=1, max_length=2000)


@router.get("/cases/{case}/termes")
def lire_termes(ctx: Decision) -> Termes:
    """Termes du dossier : à traiter, avec leurs passages, puis codés, puis déclarés sans donnée personnelle."""
    return Termes.model_validate(concordance.termes(ctx))


@router.post("/cases/{case}/termes/declarations")
def declarer_termes(d: ListeTermes, ctx: Decision) -> dict[str, int]:
    """« Ce n'est pas une donnée personnelle », pour ces termes exacts."""
    return concordance.declarer(ctx, d.termes)


@router.post("/cases/{case}/termes/codes")
def coder_termes(d: CodageTermes, ctx: Decision) -> dict[str, list[str]]:
    """Remplace chaque groupe par un code dans tout ce que les agents liront."""
    return concordance.coder(ctx, [(g.termes, g.code) for g in d.groupes])


@router.post("/cases/{case}/termes/retour")
def remettre_termes(d: ListeTermes, ctx: Decision) -> dict[str, int]:
    """Annule une déclaration ou un code : le terme est de nouveau à traiter."""
    return concordance.remettre(ctx, d.termes)
