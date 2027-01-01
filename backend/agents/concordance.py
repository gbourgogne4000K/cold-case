"""Table des identités réelles et aperçu exact d'un contexte. La concordance ne sort que par la route du responsable."""
from __future__ import annotations

from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Introuvable
from backend.storage import depot
from backend.storage.models import CorrespondanceIdentite, Execution, Tache

from . import contexte, envoi
from .fournisseurs import DISTANTS
from .roles import role


def lire(ctx: Ctx) -> list[dict]:
    ctx.exiger(droits.DECIDER)
    depot.auditer(ctx.db, "concordance_lue", user=ctx.user, case=ctx.case, correlation=ctx.correlation)
    return [{"code": c.code, "valeur": c.valeur} for c in ctx.db.scalars(select(CorrespondanceIdentite).where(CorrespondanceIdentite.case_id == ctx.case.id).order_by(CorrespondanceIdentite.code))]


def _trouver(ctx: Ctx, code: str) -> CorrespondanceIdentite | None:
    return ctx.db.scalar(select(CorrespondanceIdentite).where(CorrespondanceIdentite.case_id == ctx.case.id, CorrespondanceIdentite.code == code))


def ecrire(ctx: Ctx, code: str, valeur: str) -> dict:
    """Le journal ne reçoit que le code."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    c = _trouver(ctx, code)
    if c:
        c.valeur = valeur.strip()
    else:
        ctx.db.add(CorrespondanceIdentite(case_id=ctx.case.id, code=code, valeur=valeur.strip()))
    depot.avancer_revision(ctx)
    depot.auditer(ctx.db, "concordance_ecrite", user=ctx.user, case=ctx.case, objet=code, correlation=ctx.correlation)
    return {"code": code, "enregistre": True}


def retirer(ctx: Ctx, code: str) -> dict:
    ctx.exiger(droits.DECIDER)
    c = _trouver(ctx, code)
    if c is None:
        raise Introuvable("Code absent de la concordance.")
    ctx.db.delete(c)
    depot.avancer_revision(ctx)
    depot.auditer(ctx.db, "concordance_retiree", user=ctx.user, case=ctx.case, objet=code, correlation=ctx.correlation)
    return {"code": code, "enregistre": False}


def codes(ctx: Ctx) -> set[str]:
    """Codes seuls, pour contrôler qu'une personne a bien une substitution. Aucune valeur."""
    return set(ctx.db.scalars(select(CorrespondanceIdentite.code).where(CorrespondanceIdentite.case_id == ctx.case.id)))


def preparer(ctx: Ctx, sources: list[str], reperes: dict, role_id: str, operations: list[str], question: str | None) -> tuple[contexte.Contexte, list[dict]]:
    """Contexte qu'aurait une tâche sur ce lot, sans l'écrire."""
    r = role(role_id)
    lot = [{"source": s.code, "rev": s.transcription_rev, "reperes": reperes.get(s.code)} for s in (depot.source(ctx, c) for c in dict.fromkeys(sources))]
    t = Tache(case_id=ctx.case.id, code="APERCU", role=r.id, branche="base", operations=operations, lot=lot, parametres={"question": question} if question else {},
              case_revision=ctx.case.revision, cle_logique=contexte.empreinte(lot), appels_max=1, delai_s=120)
    c = Ctx(ctx.db, ctx.case, ctx.user, ctx.role, origine="agent", lot=contexte.sources_du_lot(lot))
    return contexte.construire(c, t, Execution(code="APERCU")), lot


def apercu(ctx: Ctx, sources: list[str], reperes: dict, role_id: str, operations: list[str], destination: str, question: str | None) -> dict:
    x, lot = preparer(ctx, sources, reperes, role_id, operations, question)
    distant = destination in DISTANTS
    refus = [{"source": None, "motif": m} for m in envoi.refus_dossier(ctx, destination)] + envoi.refus_pieces(ctx, [e["source"] for e in lot]) if distant else []
    if destination == "simule" and not ctx.case.fictif:
        refus.append({"source": None, "motif": "Le fournisseur simulé est réservé aux dossiers fictifs."})
    return {"role": role_id, "destination": destination, "distant": distant, "permis": not refus, "refus": refus, "requete": x.requete(), "empreinte": x.empreinte(),
            "fragments": [{"ref": p.ref, "montre": p.alias, "texte": p.texte} for p in x.passages], "substitutions": x.masques.appliques, "revision": ctx.case.revision}
