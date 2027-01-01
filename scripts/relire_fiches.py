"""Lancé dans un processus neuf à la fin des tests : relit chaque fiche de module depuis la base et affiche les modules retrouvés."""
import json

from sqlalchemy import select

from backend.domain.contexte import Ctx
from backend.modules import cadre
from backend.storage import depot
from backend.storage.base import transaction
from backend.storage.models import Case, Objet

cadre.charger()
res: dict[str, int] = {}
with transaction() as db:
    for c in db.scalars(select(Case)):
        ctx = Ctx(db, c, None, "responsable")
        masques = depot.objets_masques(ctx)
        for o in db.scalars(select(Objet).where(Objet.case_id == c.id, Objet.categorie == "MOD")):
            if o.id in masques:
                continue
            p = cadre.presenter(cadre.lire(ctx, o.code))
            if p["sections"] and p["vues"] is not None and all(s["sortie"] for s in p["sections"].values()):
                res[o.module] = res.get(o.module, 0) + 1
print(json.dumps(res))
