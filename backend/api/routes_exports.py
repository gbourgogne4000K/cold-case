"""Exports conservés, téléchargement contrôlé, restauration dans un dossier neuf, état de reprise."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import Response

from backend.api.commun import Db, Export, Lecture, Utilisateur
from backend.api.routes_dossiers import presenter_objet
from backend.domain.contexte import Ctx
from backend.modules import cadre
from backend.reports import exports, sauvegarde
from backend.storage import depot

router = APIRouter(tags=["exports"])


def _sans_chemin(v: depot.Vue) -> dict:
    d = presenter_objet(v)
    d["donnees"] = {k: x for k, x in d["donnees"].items() if k != "chemin"}
    return d


@router.get("/cases/{case}/exports")
def liste(ctx: Export) -> list[dict]:
    return [_sans_chemin(v) for v in depot.lister(ctx, "EXP")]


@router.get("/cases/{case}/exports/{code}/fichier")
def telecharger(code: str, ctx: Export) -> Response:
    o, mime, nom = exports.lire(ctx, code)
    return Response(o, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{nom}"'})


@router.post("/restaurations/controle")
def controler(_: Utilisateur, archive: Annotated[UploadFile, File()]) -> dict:
    r = sauvegarde.controler(archive.file)
    m = r.pop("manifeste")
    return {**r, "code": m["code"], "revision": m["revision"], "cree_le": m["cree_le"], "nombres": m["nombres"]}


@router.post("/restaurations", status_code=201)
def restaurer(db: Db, user: Utilisateur, archive: Annotated[UploadFile, File()]) -> dict:
    r = sauvegarde.restaurer(db, archive.file, user)
    from backend.storage.models import Case
    import uuid
    c = db.get(Case, uuid.UUID(r["dossier"]))
    ctx = Ctx(db, c, user, "responsable")
    depot.journaliser(ctx, objet=c.code, avant=None, apres="complet" if r["complete"] else "incomplet", motif="restauration de contrôle")
    return {**r, "controles": sauvegarde.verifier_citations(ctx)}


@router.get("/cases/{case}/resume")
def reprise(ctx: Lecture) -> dict:
    """Premier point ouvert, sans relancer ce qui est terminé."""
    fs = cadre.artefacts(ctx, "M52")
    e = cadre.etats(ctx)
    ouverts = [x for x in e.values() if x["etat"] in ("en_attente", "partielle", "a_reexaminer")]
    return {"revision": ctx.case.revision, "note": fs[-1].sortie(4) if fs else None, "premier_point_ouvert": ouverts[0] if ouverts else None,
            "ouverts": len(ouverts), "realisees": sum(x["etat"] == "realisee" for x in e.values())}


