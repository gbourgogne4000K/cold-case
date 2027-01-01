"""Images préparées pour les agents : masquage, aperçu du résultat exact, confirmation par une personne."""
from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.api.commun import Cle, Ecriture, idempotent
from backend.documents import preparation

router = APIRouter(tags=["images"])
Pourcent = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]
Etendue = Annotated[float, Field(gt=0, le=100, allow_inf_nan=False)]


class Corps(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Rectangle(Corps):
    """En pourcentage de l'image affichée, depuis le coin haut gauche."""
    x: Pourcent
    y: Pourcent
    largeur: Etendue
    hauteur: Etendue

    @model_validator(mode="after")
    def _dedans(self):
        if self.x + self.largeur > 100.01 or self.y + self.hauteur > 100.01:
            raise ValueError("Ce rectangle sort de l'image.")
        return self


class Masquage(Corps):
    page: int | None = Field(None, ge=1, description="Page du PDF ; vide pour une image")
    masques: list[Rectangle] = Field(max_length=50, title="Rectangles noirs")


class ImageApercue(BaseModel):
    image: str = Field(description="PNG en base64")
    largeur: int
    hauteur: int
    empreinte: str


class Confirmee(Masquage):
    empreinte: str = Field(description="Empreinte de l'image vérifiée, rendue par l'aperçu")
    confirmation: Literal[True] = Field(title=preparation.CONFIRMATION)
    droit: Literal["public", "autorise", "restreint", "extrait", "mention", "indetermine"] = Field(title="Droit d'usage")
    transmissible: bool = Field(title="Peut être envoyée à un agent distant")


class ImagePreparee(BaseModel):
    source: str
    original: str
    droit: str
    transmissible: bool
    empreinte: str


def _liste(m: Masquage) -> list[dict]:
    return [x.model_dump() for x in m.masques]


@router.post("/cases/{case}/sources/{source}/image-preparee/apercu")
def apercu(source: str, m: Masquage, ctx: Ecriture) -> ImageApercue:
    """L'image telle qu'elle serait gardée, puis envoyée. Rien n'est écrit."""
    return ImageApercue(**preparation.apercevoir(ctx, source, m.page, _liste(m)))


@router.post("/cases/{case}/sources/{source}/image-preparee", status_code=201)
def enregistrer(source: str, m: Confirmee, ctx: Ecriture, cle: Cle) -> ImagePreparee:
    """Garde l'image vérifiée comme pièce dérivée. Refusé à un compte utilisé par une IA."""
    return ImagePreparee(**idempotent(ctx, f"image-preparee:{source}", cle,
                                      lambda: preparation.enregistrer(ctx, source, m.page, _liste(m), m.empreinte, m.droit, m.transmissible)))
