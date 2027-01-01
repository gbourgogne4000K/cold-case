"""Signal de reconnaissance : un agent pense connaître l'affaire réelle derrière les pièces. Sa lecture n'est alors plus neuve.

Le signal ne nomme rien : il porte les passages qui l'ont déclenché. Il suit la proposition, ce qui en naît à l'approbation et tout ce qui s'y appuie, jusque dans les exports.
"""
from __future__ import annotations

from sqlalchemy import select

from backend.domain.contexte import Ctx
from backend.storage import depot
from backend.storage.models import Objet, Proposition

PHRASE = "Un agent a signalé qu'il pensait reconnaître l'affaire. Sa lecture peut reprendre ce qu'il en savait déjà : ce qui en découle demande une vérification sur les pièces."


def herite(db, case_id, codes: set[str]) -> list[str]:
    """Passages déclencheurs portés par les propositions dont viennent ces éléments provisoires."""
    from . import provisoire
    return sorted({r for _, p in provisoire.lignes(db, case_id, codes).values() for r in (p.contenu.get("reconnaissance") or {}).get("passages", ["passage non précisé"] if p.contenu.get("reconnaissance") else [])})


def marques(ctx: Ctx) -> dict:
    """Ce que le signal touche, limité à ce que ce lecteur voit."""
    from . import revue
    ps = [p for p in ctx.db.scalars(select(Proposition).where(Proposition.case_id == ctx.case.id, Proposition.contenu.has_key("reconnaissance"), Proposition.etat.in_(("a_examiner", "approuvee"))).order_by(Proposition.code))]
    if not ps:
        return {"signal": False, "passages": [], "propositions": [], "elements": []}
    caches, masques = revue.caches(ctx), depot.codes_masques(ctx)
    ps = [p for p in ps if p.code not in caches]
    nes = {c for p in ps if p.etat == "approuvee" for c in [p.contenu["resultat"]["fiche"], *p.contenu["resultat"]["crees"]]}
    ids = set(ctx.db.scalars(select(Objet.id).where(Objet.case_id == ctx.case.id, Objet.code.in_(nes)))) if nes else set()
    tous = ids | {x for i in ids for x in depot.descendants(ctx, objet_id=i)}
    codes = sorted(set(ctx.db.scalars(select(Objet.code).where(Objet.id.in_(tous), Objet.categorie.not_in(("J", "EXP"))))) - masques) if tous else []
    return {"signal": bool(ps), "passages": sorted({r for p in ps for r in p.contenu["reconnaissance"]["passages"]}), "propositions": [p.code for p in ps], "elements": codes, "phrase": PHRASE if ps else None}
