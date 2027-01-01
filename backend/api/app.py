"""Application : une seule origine pour l'API et l'interface. Chaque fichier routes_*.py expose `router`."""
from __future__ import annotations

import importlib
import logging
import pkgutil
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

import backend.api as paquet
from backend.config import config
from backend.domain.erreurs import EnAttente, ErreurMetier
from backend.modules import cadre

log = logging.getLogger("coldcase")
VERSION = "1.0.0"
CSP = ("default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "worker-src 'self' blob:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")


def erreur(request: Request, statut: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    cor = getattr(request.state, "correlation", "")
    return JSONResponse({"erreur": {"code": code, "message": message, "details": details or {}, "correlation": cor}}, statut)


def creer_app() -> FastAPI:
    cadre.charger()
    app = FastAPI(title="Cold Case", version=VERSION, openapi_url="/api/v1/openapi.json", docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def enveloppe(request: Request, suite):
        request.state.correlation = uuid.uuid4().hex[:16]
        try:
            r = await suite(request)
        except Exception as e:  # noqa: BLE001 - le détail reste hors de la réponse et sans contenu de pièce
            log.error("erreur interne %s %s", request.state.correlation, type(e).__name__, exc_info=config().__dict__.get("debug"))
            r = erreur(request, 500, "interne", "Erreur interne. Donnez cet identifiant à l'administrateur.")
        r.headers.update({"X-Correlation-Id": request.state.correlation, "Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff",
                          "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY"})
        if request.url.path.startswith("/api/"):
            r.headers["Cache-Control"] = "no-store"
        return r

    @app.exception_handler(ErreurMetier)
    async def metier(request: Request, e: ErreurMetier):
        return erreur(request, e.statut, e.code, e.message, e.details)

    @app.exception_handler(RequestValidationError)
    async def validation(request: Request, e: RequestValidationError):
        champs = [{"champ": ".".join(str(x) for x in err["loc"][1:]), "message": err["msg"]} for err in e.errors()]
        return erreur(request, 422, "invalide", "Requête invalide.", {"champs": champs})

    for info in sorted(pkgutil.iter_modules(paquet.__path__), key=lambda i: i.name):
        if info.name.startswith("routes_"):
            app.include_router(importlib.import_module(f"backend.api.{info.name}").router, prefix="/api/v1")

    @app.get("/{chemin:path}", include_in_schema=False)
    def web(chemin: str, request: Request):
        racine = config().dossier_web.resolve()
        f = (racine / chemin).resolve()
        if chemin.startswith("api/"):
            return erreur(request, 404, "introuvable", "Route inconnue.")
        if f.is_file() and racine in f.parents:
            return FileResponse(f)
        if (racine / "index.html").is_file():
            return FileResponse(racine / "index.html", headers={"Cache-Control": "no-cache"})
        return erreur(request, 404, "introuvable", "Interface non construite. Lancez « make build ».")

    return app


__all__ = ["creer_app", "EnAttente"]
