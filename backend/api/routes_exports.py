"""Exports conservés, téléchargement contrôlé, restauration dans un dossier neuf, état de reprise."""
from __future__ import annotations

import json
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from backend.api.commun import Cle, Db, Ecriture, Export, Lecture, Utilisateur, idempotent
from backend.api.routes_dossiers import presenter_objet
from backend.domain.contexte import Ctx
from backend.modules import cadre
from backend.domain.erreurs import Invalide
from backend.reports import exports, rapport, registre, sauvegarde
from backend.storage import depot

router = APIRouter(tags=["exports"])


@router.get("/cases/{case}/exports")
def liste(ctx: Export) -> list[dict]:
    return [presenter_objet(v) for v in depot.lister(ctx, "EXP")]


@router.get("/cases/{case}/exports/{code}/fichier")
def telecharger(code: str, ctx: Export) -> Response:
    o, mime, nom = exports.lire(ctx, code)
    return Response(o, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{nom}"'})


@router.post("/restaurations/controle")
def controler(_: Utilisateur, archive: Annotated[UploadFile, File()]) -> dict:
    r = sauvegarde.controler(archive.file)
    m = r.pop("manifeste")
    return {**r, "code": m["code"], "revision": m["revision"], "cree_le": m["cree_le"], "nombres": m["nombres"], "exclusions": m.get("exclusions")}


@router.post("/restaurations", status_code=201)
def restaurer(db: Db, user: Utilisateur, archive: Annotated[UploadFile, File()]) -> dict:
    r = sauvegarde.restaurer(db, archive.file, user)
    from backend.storage.models import Case
    import uuid
    c = db.get(Case, uuid.UUID(r["dossier"]))
    ctx = Ctx(db, c, user, "responsable")
    depot.journaliser(ctx, objet=c.code, avant=None, apres="complet" if r["complete"] else "incomplet", motif="restauration de contrôle",
                      consequences="auteurs d'origine, sans compte rattaché : " + ", ".join(r["auteurs_origine"]) if r["auteurs_origine"] else "")
    return {**r, "controles": sauvegarde.verifier_citations(ctx)}


@router.get("/cases/{case}/resume")
def reprise(ctx: Lecture) -> dict:
    """Premier point ouvert, sans relancer ce qui est terminé."""
    fs = cadre.artefacts(ctx, "M52")
    e = cadre.etats(ctx)
    ouverts = [x for x in e.values() if x["etat"] in ("en_attente", "partielle", "a_reexaminer")]
    return {"revision": ctx.case.revision, "note": fs[-1].sortie(4) if fs else None, "premier_point_ouvert": ouverts[0] if ouverts else None,
            "ouverts": len(ouverts), "realisees": sum(x["etat"] == "realisee" for x in e.values())}




class Demande(BaseModel):
    genre: Literal["registre", "tables", "json", "rapport"]
    format: Literal["pdf", "md"] = "pdf"


@router.post("/cases/{case}/exports", status_code=201)
def exporter(d: Demande, ctx: Export, cle: Cle) -> dict:
    """Registre Excel, tables CSV, JSON exhaustif ou rapport interne. La synthèse expurgée passe par M52.3."""
    def faire() -> dict:
        perdus: list[str] = []
        if d.genre == "registre":
            (o, perdus), ext = registre.xlsx(ctx), "xlsx"
        elif d.genre == "tables":
            (o, perdus), ext = registre.csv_zip(ctx), "zip"
        elif d.genre == "json":
            o, ext = rapport.exhaustif(ctx), "json"
        else:
            o, ext = rapport.interne(ctx, d.format), d.format
        v = exports.conserver(ctx, {"registre": "registre_excel", "tables": "tables_ouvertes", "json": "json_exhaustif", "rapport": "rapport_interne"}[d.genre], ext, o,
                              deps=rapport.sources_citees(ctx), expurge=False, infos={"non_representes": perdus})
        return presenter_objet(v)
    return idempotent(ctx, f"export:{d.genre}:{d.format}", cle, faire)


@router.post("/cases/{case}/registre/apercu", status_code=201)
def apercu(ctx: Ecriture, fichier: Annotated[UploadFile, File()], correspondance: Annotated[str, Form()] = "{}") -> dict:
    """Lecture dans une zone temporaire. Rien n'entre au dossier avant la confirmation."""
    try:
        c = json.loads(correspondance)
        if not isinstance(c, dict):
            raise ValueError
    except ValueError:
        raise Invalide("Correspondance de colonnes invalide.") from None
    o = fichier.file.read(30 * 1024 * 1024 + 1)
    if len(o) > 30 * 1024 * 1024:
        raise Invalide("Registre trop volumineux.")
    return registre.apercu(ctx, fichier.filename or "registre", o, c)


@router.post("/cases/{case}/registre/{lot}/integrer")
def integrer(lot: str, ctx: Ecriture) -> dict:
    return registre.integrer(ctx, lot)
