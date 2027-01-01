"""Exports conservés, téléchargement contrôlé, restauration dans un dossier neuf, état de reprise."""
from __future__ import annotations

import json
from functools import partial
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select

from backend.agents import revue
from backend.api.commun import Cle, Db, Ecriture, Export, Lecture, Utilisateur, idempotent
from backend.api.routes_dossiers import presenter_objet
from backend.domain.contexte import Ctx
from backend.modules import cadre
from backend.domain.erreurs import Invalide
from backend.reports import exports, rapport, registre, sauvegarde
from backend.storage import depot
from backend.storage.models import Proposition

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
    r = sauvegarde.restaurer(db, archive.file, user, relire=_relire)
    from backend.storage.models import Case
    import uuid
    c = db.get(Case, uuid.UUID(r["dossier"]))
    ctx = Ctx(db, c, user, "responsable")
    r = sauvegarde.conclure(r, sauvegarde.verifier_citations(ctx))
    noms = "Auteurs d'origine, sans compte rattaché : " + ", ".join(r["auteurs_origine"]) + "." if r["auteurs_origine"] else ""
    depot.journaliser(ctx, objet=c.code, avant=None, apres="complet" if r["complete"] else "incomplet", motif="restauration de contrôle", consequences=f"{r['message']} {noms}".strip())
    return r


def _relire(ctx: Ctx) -> None:
    """Ouvre les écrans du dossier reçu. Toute erreur, même métier, fait refuser l'archive avant qu'elle soit enregistrée."""
    from backend.agents.planificateur import Options, planifier
    from backend.api import routes_agents, routes_documents, routes_dossiers, routes_modules, routes_pistes, routes_vues
    def propositions():
        codes = [p.code for p in routes_agents.lister_propositions(ctx, limite=1_000_000).elements]
        for p in ctx.db.scalars(select(Proposition).where(Proposition.case_id == ctx.case.id, Proposition.code.in_(codes))):
            routes_agents.PropositionVue(**revue.presenter(ctx, p, detail=True))

    def executions():
        for r in routes_agents.lister_runs(ctx, limite=10_000):
            for t in routes_agents.lire_run(r.code, ctx).liste:
                routes_agents.lire_tache(r.code, t.code, ctx)

    def fiches():
        for v in depot.lister(ctx, "MOD"):
            cadre.presenter(cadre._artefact(v))
    lectures = {f.__name__: partial(f, ctx) for f in (
        routes_dossiers.sources, routes_dossiers.evenements, routes_dossiers.impacts, routes_vues.tableau, routes_vues.activite, routes_vues.graphe,
        routes_vues.chronologie, routes_documents.couverture, routes_documents.hors_circuit, routes_modules.operations, routes_modules.extensions_du_dossier, reprise, liste)}
    lectures |= {"revisions": partial(routes_dossiers.revisions, ctx, limite=1_000_000), "objets": partial(routes_vues.objets, ctx, limite=1_000_000),
                 "pistes": partial(routes_pistes.lister, ctx), "fiches": fiches, "exécutions": executions, "propositions": propositions, "plan": partial(planifier, ctx, Options(commande="/LOT"))}
    for nom, lire in lectures.items():
        try:
            lire()
        except Exception as e:  # noqa: BLE001 - contenu non fiable
            raise Invalide(f"Archive refusée : cette version ne sait pas afficher son contenu ({nom}).") from e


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
