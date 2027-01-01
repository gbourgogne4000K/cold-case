"""Gel d'une prédiction : décision humaine, version non modifiable, rattachement à la pièce réservée."""
from __future__ import annotations

from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.storage import depot
from backend.storage.models import Exposition, Reserve


def geler(ctx: Ctx, code: str, rev_base: int | None = None) -> dict:
    ctx.exiger(droits.DECIDER)
    v = depot.objet(ctx, code)
    if v.objet.categorie != "T":
        raise Invalide(f"{code} n'est pas un test.")
    if v.objet.etat == "gele":
        raise Conflit(f"{code} est déjà gelé (révision {v.objet.rev}).", ref=code)
    d = dict(v.donnees)
    r = None
    if d.get("reserve"):
        r = ctx.db.scalar(select(Reserve).where(Reserve.case_id == ctx.case.id, Reserve.code == d["reserve"]))
        if r is None:
            raise Introuvable(f"Réserve {d['reserve']} introuvable.")
        if r.etat == "revelee":
            d["qualification"] = "retrospective"
        elif ctx.db.scalar(select(Exposition.id).where(Exposition.case_id == ctx.case.id, Exposition.source_id == r.source_id,
                                                       Exposition.lecteur == str(ctx.user.id), Exposition.statut.in_(("constatee", "declaree", "informee")))):
            # Le responsable a déjà vu la pièce : la prédiction n'est plus prospective.
            d["qualification"] = "retrospective"
    n = depot.reviser(ctx, code, d, rev_base=rev_base, etat="gele", motif="gel de la prédiction", propager_impacts=False)
    if r is not None and r.etat == "reservee":
        r.test_code = code
    depot.evenement(ctx, "gel", {"test": code, "rev": n.objet.rev})
    return {"code": code, "rev": n.objet.rev, "etat": "gele", "qualification": d.get("qualification"), "reserve": d.get("reserve")}
