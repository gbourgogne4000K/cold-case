"""Méthode : 52 modules, une route typée par opération (générée depuis le registre)."""
from __future__ import annotations

from typing import Generic, TypeVar

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.api.commun import Administration, Cle, Ecriture, Lecture, idempotent
from backend.domain.erreurs import EnAttente, Introuvable
from backend.modules import cadre
from backend.storage import depot

cadre.charger()
router = APIRouter(tags=["methode"])
T = TypeVar("T", bound=BaseModel)


class Appel(BaseModel, Generic[T]):
    donnees: T
    artefact: str | None = None
    rev_base: int | None = None
    motif: str = ""


@router.get("/methode")
def methode() -> list[dict]:
    """Catalogue de méthode et schéma d'entrée de chaque opération."""
    return [{**m, "operations": [{**o, "disponible": o["id"] in cadre.OPERATIONS, "droit": cadre.OPERATIONS[o["id"]].permission if o["id"] in cadre.OPERATIONS else None,
                                  "schema": cadre.OPERATIONS[o["id"]].entree.model_json_schema() if o["id"] in cadre.OPERATIONS else None}
                                 for o in m["operations"]]} for m in cadre.catalogue().values()]


@router.get("/extensions")
def extensions() -> list[dict]:
    """Extensions transversales, avec le schéma d'entrée de chaque opération."""
    return [{**m, "operations": [{**o, "disponible": o["id"] in cadre.OPERATIONS, "droit": cadre.OPERATIONS[o["id"]].permission if o["id"] in cadre.OPERATIONS else None, "schema": cadre.OPERATIONS[o["id"]].entree.model_json_schema() if o["id"] in cadre.OPERATIONS else None}
                                 for o in m["operations"]]} for m in cadre.extensions().values()]


@router.get("/cases/{case}/extensions")
def extensions_du_dossier(ctx: Lecture) -> dict:
    return {"actives": {x: cadre.extension_active(ctx, x) for x in cadre.extensions()}, "operations": list(cadre.etats(ctx, annexe=True).values())}


class Activation(BaseModel):
    inactives: list[str]


@router.put("/cases/{case}/extensions")
def activer(a: Activation, ctx: Administration) -> dict:
    if inconnues := set(a.inactives) - set(cadre.extensions()):
        raise Introuvable(f"Extension inconnue : {sorted(inconnues)[0]}.")
    depot.verrouiller(ctx.db, ctx.case)
    avant = (ctx.case.politiques or {}).get("extensions_inactives", [])
    ctx.case.politiques = {**(ctx.case.politiques or {}), "extensions_inactives": sorted(set(a.inactives))}
    depot.journaliser(ctx, objet=ctx.case.code, avant=avant, apres=sorted(set(a.inactives)), motif="extensions désactivées modifiées")
    return extensions_du_dossier(ctx)


@router.get("/cases/{case}/operations")
def operations(ctx: Lecture) -> list[dict]:
    return list(cadre.etats(ctx).values())


@router.get("/cases/{case}/modules/{module}")
def module(module: str, ctx: Lecture) -> dict:
    d = cadre.definition(module)
    e = cadre.etats(ctx, annexe=module[0] == "X")
    return {"module": d, "operations": [x for x in e.values() if x["module"] == module],
            "fiches": [cadre.presenter(a) for a in cadre.artefacts(ctx, module)]}


@router.get("/cases/{case}/fiches/{code}")
def fiche(code: str, ctx: Lecture, rev: int | None = None) -> dict:
    return {**cadre.presenter(cadre.lire(ctx, code, rev)), "dependances": depot.dependances(ctx, code)}


class Rejeu(BaseModel):
    motif: str = Field(min_length=3)


@router.post("/cases/{case}/fiches/{code}/recalcul")
def recalcul(code: str, r: Rejeu, ctx: Ecriture, cle: Cle) -> dict:
    return idempotent(ctx, f"recalcul:{code}", cle, lambda: cadre.rejouer(ctx, code, r.motif))


class SansObjet(BaseModel):
    motif: str = Field(min_length=3)


@router.post("/cases/{case}/operations/{op}/sans-objet")
def sans_objet(op: str, s: SansObjet, ctx: Ecriture) -> dict:
    return cadre.sans_objet(ctx, op, s.motif)


def _route(d: cadre.DefOperation):
    Corps = Appel[d.entree]  # type: ignore[name-defined]

    def f(corps: Corps, ctx: Lecture, cle: Cle) -> dict:  # type: ignore[valid-type]
        def action():
            try:
                return cadre.executer(ctx, d.id, corps.donnees, artefact=corps.artefact, rev_base=corps.rev_base, motif=corps.motif)
            except EnAttente:
                ctx.db.commit()  # l'état « en attente » et son motif sont conservés
                raise
        return idempotent(ctx, d.id, cle, action)
    f.__annotations__["corps"] = Corps
    return f


for _d in cadre.OPERATIONS.values():
    _m, _k = _d.id.split(".")
    router.add_api_route(f"/cases/{{case}}/modules/{_m}/operations/{_k}", _route(_d), methods=["POST"], name=_d.id,
                         operation_id=f"{_m}_{_k}", summary=next(o["consigne"] for o in cadre.definition(_m)["operations"] if o["id"] == _d.id))
