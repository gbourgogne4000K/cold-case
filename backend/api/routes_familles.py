"""Lectures par famille de travaux : résolutions temporelles, médias, corpus, comparaisons, rapports.

Chaque route réunit les fiches des modules concernés et les objets qui leur correspondent, par les mêmes lectures que les écrans. Aucune règle métier ici.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from backend.api.commun import Lecture
from backend.api.routes_dossiers import presenter_objet, presenter_source
from backend.domain import droits
from backend.modules import cadre
from backend.storage import depot
from backend.storage.models import Source

router = APIRouter(tags=["familles"])

# chemin : (modules, catégories d'objets, supports de pièce)
FAMILLES: dict[str, tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]] = {
    "time-solves": (("M17", "M18", "M19", "M20", "M22"), ("E", "HOR", "VAR", "CALC"), ()),
    "media": (("M24", "M25", "M26", "M27"), ("MEDIA",), ("image", "audio", "video")),
    "corpora": (("M29", "M30", "M31", "M32"), ("CORPUS",), ()),
    "comparisons": (("M14", "M15", "M16", "M40", "M43", "M44"), ("D", "CONF"), ()),
    "reports": (("M51", "M52"), ("CONCL", "EXP"), ()),
}


def _lecture(chemin: str):
    modules, categories, supports = FAMILLES[chemin]

    def f(ctx: Lecture, module: str | None = None, depuis: Annotated[int, Query(ge=0)] = 0, limite: Annotated[int, Query(ge=1, le=500)] = 200) -> dict:
        retenus = [m for m in modules if module is None or m == module]
        fiches = [{k: x for k, x in cadre.presenter(a).items() if k not in ("sections", "vues")} | {"operations": sorted(a.sections)} for m in retenus for a in cadre.artefacts(ctx, m)]
        # Les exports restent réservés à qui peut exporter.
        permises = [c for c in categories if c != "EXP" or droits.EXPORTER in droits.PERMISSIONS[ctx.role]]
        objets = [v for c in permises for v in depot.lister(ctx, c) if c != "CALC" or v.objet.module in modules]
        if module:
            objets = [v for v in objets if v.objet.module == module]
        res = {"modules": [{"id": m, "titre": cadre.catalogue()[m]["titre"]} for m in retenus], "fiches": fiches[depuis:depuis + limite], "total_fiches": len(fiches),
               "objets": [presenter_objet(v) for v in objets[depuis:depuis + limite]], "total_objets": len(objets)}
        if supports:
            vis = depot.sources_visibles(ctx)
            res["pieces"] = [presenter_source(ctx, s) for s in ctx.db.scalars(select(Source).where(Source.id.in_(vis), Source.support.in_(supports)).order_by(Source.code))]
        return res
    return f


for _c in FAMILLES:
    router.add_api_route(f"/cases/{{case}}/{_c}", _lecture(_c), methods=["GET"], name=f"famille_{_c}", operation_id=f"famille_{_c.replace('-', '_')}")
