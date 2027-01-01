"""Gestes communs aux modules documentaires et aux modules de récit."""
from __future__ import annotations

import re

from sqlalchemy import func, select

from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.modules.cadre import Op
from backend.storage import depot
from backend.storage.depot import Dep, Vue
from backend.storage.models import Extrait, Objet, OperationMethode, Source

from . import fidelite

_JUGEMENT = re.compile(r"\b(sinc[èe]re?s?|sinc[ée]rit[ée]|cr[ée]dib\w+|fiable|menteu[rs]\w*|ment(ir|i|ait|ent)?|mensonge\w*|coupable\w*|culpabilit[ée]|suspect\w*"
                       r"|nerveu\w+|mal à l['’]aise|fuyant\w*|louche|credible|liar|lying)\b", re.I)


def citer(op: Op, ref: str, texte: str | None = None, **kw) -> tuple[dict, list[str]]:
    """Citation vérifiée, avec les alertes de troncature et de lecture fragile."""
    c = op.citer(ref, texte, **kw)
    ex = op.ctx.db.scalar(select(Extrait).where(Extrait.case_id == op.ctx.case.id, Extrait.ref == c["ref"]))
    alertes = [f"{c['ref']} : {a}" for a in fidelite.alertes(op.ctx, ex, texte)]
    alertes += [f"{c['ref']} : « {f['texte']} » ({f['nature']}) lu avec une faible confiance, à contrôler sur l'image." for f in fidelite.fragilite(op.ctx, c["ref"])]
    return c, alertes


def piece(ref: str) -> str:
    return re.split(r"[@:]", ref, maxsplit=1)[0]


def sans_jugement(*textes: str | None) -> None:
    """Refuse tout jugement de sincérité ou de culpabilité dans un champ libre."""
    for t in textes:
        if t and (m := _JUGEMENT.search(t)):
            raise Invalide(f"« {m.group()} » juge une personne. Décrivez ce qui est dit, vu ou mesuré, sans apprécier la sincérité ni la culpabilité.")


def enrichir(op: Op, v: Vue, donnees: dict, ajouter: list[Dep] = (), **kw) -> Vue:
    """Révise un objet partagé en signalant ce qui en dépend, sauf la fiche en cours et celles qui ont créé l'objet.

    Sans changement réel, aucune révision n'est écrite : un recalcul reste sans effet de bord.
    """
    if donnees == v.donnees and not kw.get("etat"):
        return v
    if ajouter:   # les dépendances déjà inscrites restent, les nouvelles s'y joignent
        kw["deps"] = [Dep(d["ref"], d["nature"]) for d in depot.dependances(op.ctx, v.code)] + list(ajouter)
    n = op.reviser(v.code, donnees, propager_impacts=False, **kw)
    epargnes = {op.art.code}
    for f in depot.lister(op.ctx, "MOD"):
        if any(v.code in s["crees"] for s in f.donnees["sections"].values()):
            epargnes.add(f.code)
    signaler(op.ctx, depot.descendants(op.ctx, objet_id=v.objet.id), f"{v.code} complété par {op.art.code}", epargnes)
    return n


def signaler(ctx: Ctx, ids: list, motif: str, epargnes: set[str]) -> list[str]:
    codes = set()
    for i in ids:
        o = ctx.db.get(Objet, i)
        if o.categorie == "J" or o.code in epargnes:
            continue
        o.a_reexaminer, o.motif_reexamen = True, motif
        codes.add(o.code)
    if codes:
        for e in ctx.db.scalars(select(OperationMethode).where(OperationMethode.case_id == ctx.case.id, OperationMethode.etat.in_(("realisee", "partielle")))):
            if any(x.split("#")[0] in codes for x in e.sorties):
                e.etat, e.motif, e.modifie_le = "a_reexaminer", motif, func.now()
        depot.evenement(ctx, "impacts", {"codes": sorted(codes)})
    ctx.db.flush()
    return sorted(codes)


def toutes(op: Op, codes: list[str] | None = None) -> list[Source]:
    """Pièces demandées, ou toutes les pièces visibles. Chacune devient une dépendance de périmètre."""
    if codes:
        return [op.source(c) for c in dict.fromkeys(codes)]
    ss = list(op.ctx.db.scalars(select(Source).where(Source.id.in_(depot.sources_visibles(op.ctx))).order_by(Source.code)))
    for s in ss:
        op.dependre(s.code, "perimetre")
    return ss


def lignes(titre: str, colonnes: list[str], rangs: list[list]) -> dict:
    return {"type": "tableau", "titre": titre, "colonnes": colonnes, "lignes": rangs}
