"""Recherche, couverture, lecture automatique, corrections, droits et retrait des pièces."""
from __future__ import annotations

import base64
from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from backend.api.commun import Cle, Decision, Ecriture, Lecture, idempotent
from backend.documents import fidelite, ocr, pieces, plages_source, recherche, revisions
from backend.documents.isolement import Douteux, isoler
from backend.domain.erreurs import Invalide
from backend.storage import depot, fichiers
from backend.storage.models import Contenu, Source

router = APIRouter(tags=["documents"])
Liste = Annotated[list[str], Query(max_length=50)]


@router.get("/cases/{case}/search")
def chercher(ctx: Lecture, q: Annotated[str, Query(max_length=300)], exact: bool = False, accents: bool = False, flou: bool = False, variante: Liste = [],
             source: Liste = [], type: Liste = [], support: Liste = [], droit: Liste = [], producteur: str | None = None, date: str | None = None,
             personne: Annotated[str | None, Query(max_length=200, description="Code ENT ou nom : passages où elle est mentionnée, ses propos, ses entretiens")] = None,
             phase: Annotated[int | None, Query(ge=1, le=13, description="Passages cités par les fiches de cette phase")] = None,
             statut: Annotated[list[Literal["pret", "partiel", "cite", "non_cite", "examine", "non_examine", "verifie"]], Query(max_length=7)] = [],  # noqa: B006
             depuis: Annotated[int, Query(ge=0)] = 0, limite: Annotated[int, Query(ge=1, le=200)] = 50,
             voisins: Annotated[int, Query(ge=0, le=5)] = 1) -> dict:
    """Plein texte dans les pièces accessibles. `exact` : expression dans l'ordre. `accents` : accents exigés. `flou` : ajoute des suggestions."""
    return recherche.chercher(ctx, q, exact=exact, accents=accents, flou=flou, variantes=variante, sources=source, types=type, supports=support, droits=droit,
                              producteur=producteur, date=date, depuis=depuis, limite=limite, voisins=voisins, personne=personne, phase=phase, statuts=statut)


@router.get("/cases/{case}/coverage")
def couverture(ctx: Lecture, source: str | None = None) -> dict:
    """Par pièce et par type d'unité : plages attendues, reçues, indexées, examinées, vérifiées, trous et repère de reprise."""
    if source:
        ss = [depot.source(ctx, source)]
    else:
        ss = ctx.db.scalars(select(Source).where(Source.id.in_(depot.sources_visibles(ctx))).order_by(Source.code))
    return {"pieces": [{"source": s.code, "titre": s.titre, "support": s.support, "etat": s.etat, "transcription_rev": s.transcription_rev,
                        "bilans": plages_source.bilan(ctx, s)} for s in ss]}


class Declaration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str
    unite: str
    etat: Literal["attendu", "examine", "verifie"]
    debut: int = Field(ge=1)
    fin: int = Field(ge=1)
    note: str = ""


@router.post("/cases/{case}/coverage", status_code=201)
def declarer(d: Declaration, ctx: Ecriture, cle: Cle) -> dict:
    return idempotent(ctx, "couverture", cle, lambda: plages_source.declarer(ctx, d.source, d.unite, d.etat, d.debut, d.fin, d.note))


class DemandeOcr(BaseModel):
    model_config = ConfigDict(extra="forbid")
    unites: list[str] | None = Field(None, max_length=ocr.PAR_APPEL)
    langues: Literal["fra", "eng", "fra+eng"] | None = None
    limite: int = Field(5, ge=1, le=ocr.PAR_APPEL)


@router.post("/cases/{case}/sources/{source}/ocr")
def lire(source: str, d: DemandeOcr, ctx: Ecriture, cle: Cle) -> dict:
    """Lecture automatique par petits lots, hors de l'import. `restantes` dit combien d'unités attendent encore."""
    return idempotent(ctx, f"ocr:{source}", cle, lambda: ocr.ocr(ctx, source, d.unites, langues=d.langues, limite=len(d.unites) if d.unites else d.limite))


class Correction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repere: str
    texte: str = Field(max_length=200_000)
    motif: str = Field(min_length=3)
    rev_base: int | None = None


@router.post("/cases/{case}/sources/{source}/corrections", status_code=201)
def corriger(source: str, c: Correction, ctx: Ecriture, cle: Cle) -> dict:
    """Corrige, transcrit ou confirme une unité après contrôle sur le support. Crée une révision de transcription."""
    return idempotent(ctx, f"correction:{source}", cle, lambda: revisions.corriger(ctx, source, c.repere, c.texte, c.motif, c.rev_base))


@router.get("/cases/{case}/sources/{source}/pages/{page}/image")
def image_page(source: str, page: int, ctx: Lecture, ppp: Annotated[int, Query(ge=50, le=300)] = 110) -> Response:
    """Image d'une page PDF, produite dans le processus isolé, pour la revue visuelle."""
    s = depot.source(ctx, source)
    c = ctx.db.get(Contenu, s.contenu_id)
    if c.mime != "application/pdf":
        raise Invalide("Seules les pièces PDF ont des pages à afficher.")
    depot.constater_ouverture(ctx, s.id)
    try:
        r = isoler("rendre", {"chemin": str(fichiers.ouvrir(c.chemin)), "page": page, "ppp": ppp})
    except Douteux as e:
        raise Invalide(str(e)) from None
    return Response(base64.b64decode(r["png"]), media_type="image/png")


class Controle(BaseModel):
    ref: str
    texte: str | None = None


@router.post("/cases/{case}/citation/controle")
def controle(c: Controle, ctx: Ecriture) -> dict:
    """Vérifie un extrait mot à mot et signale la négation, la réserve ou la lecture fragile laissée de côté."""
    r = fidelite.controler(ctx, c.ref, c.texte)
    return {**r, "fragilites": fidelite.fragilite(ctx, r["ref"])}


class Droits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    droit: Literal["public", "autorise", "restreint", "extrait", "mention", "indetermine"] | None = None
    transmissible: bool | None = None
    restreinte_a: list[str] | None = Field(None, description="Comptes autorisés ; null rend la pièce à tous les membres.")
    motif: str = Field(min_length=3)


@router.post("/cases/{case}/sources/{source}/droits")
def droits(source: str, d: Droits, ctx: Decision, cle: Cle) -> dict:
    ch = d.model_dump(exclude_unset=True, exclude={"motif"})
    return idempotent(ctx, f"droits:{source}", cle, lambda: pieces.changer_droits(ctx, source, ch, d.motif))


class Motif(BaseModel):
    model_config = ConfigDict(extra="forbid")
    motif: str = Field(min_length=3)


@router.post("/cases/{case}/sources/{source}/retrait")
def retirer(source: str, m: Motif, ctx: Decision, cle: Cle) -> dict:
    return idempotent(ctx, f"retrait:{source}", cle, lambda: pieces.retirer(ctx, source, m.motif))


@router.post("/cases/{case}/sources/{source}/retablissement")
def retablir(source: str, m: Motif, ctx: Decision, cle: Cle) -> dict:
    return idempotent(ctx, f"retablissement:{source}", cle, lambda: pieces.retablir(ctx, source, m.motif))


@router.get("/cases/{case}/hors-circuit")
def hors_circuit(ctx: Decision) -> dict:
    """Pièces retirées ou en quarantaine, avec leur motif. Réservé au responsable."""
    return {"pieces": pieces.hors_circuit(ctx)}


@router.post("/cases/{case}/sources/{source}/relecture")
def relire(source: str, ctx: Decision) -> dict:
    return pieces.reexaminer(ctx, source)
