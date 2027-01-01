"""Droits d'usage, restriction nominative, retrait et quarantaine d'une pièce. Chaque geste est une décision J."""
from __future__ import annotations

from sqlalchemy import func, select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.storage import depot
from backend.storage.models import CaseMember, Contenu, Objet, Reserve, Source, User

DROITS = ("public", "autorise", "restreint", "extrait", "mention", "indetermine")


def _toute(ctx: Ctx, code: str) -> Source:
    """La pièce si elle est visible, retirée ou en quarantaine. Réservée ou restreinte à d'autres, elle reste introuvable."""
    s = ctx.db.scalar(select(Source).where(Source.case_id == ctx.case.id, Source.code == code))
    if s is None or (s.etat not in ("retire", "quarantaine") and s.id not in depot.sources_visibles(ctx)) or not _nominatif(ctx, s):
        raise Introuvable(f"Pièce {code} introuvable ou non accessible.", ref=code)
    return s


def _nominatif(ctx: Ctx, s: Source) -> bool:
    return s.restreinte_a is None or (ctx.user is not None and str(ctx.user.id) in s.restreinte_a)


def _marquer(ctx: Ctx, s: Source, motif: str) -> list[str]:
    return depot.propager(ctx, source_id=s.id, motif=motif)


def _encore_visibles(ctx: Ctx, codes: list[str]) -> list[str]:
    masques = depot.objets_masques(ctx)
    return sorted(o.code for o in ctx.db.scalars(select(Objet).where(Objet.case_id == ctx.case.id, Objet.code.in_(codes))) if o.id not in masques)


def changer_droits(ctx: Ctx, code: str, changements: dict, motif: str) -> dict:
    """`changements` : droit, transmissible, restreinte_a (liste d'identifiants de connexion, ou null pour tous les membres)."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    s = _toute(ctx, code)
    ctx.db.refresh(s)
    avant, apres = {}, {}
    if (d := changements.get("droit")) is not None:
        if d not in DROITS:
            raise Invalide("Droit d'usage inconnu.", admis=list(DROITS))
        avant["droit"], apres["droit"] = s.droit, d
        s.droit = d
    if (t := changements.get("transmissible")) is not None:
        avant["transmissible"], apres["transmissible"] = s.transmissible, t
        s.transmissible = t
    if s.transmissible and s.droit in ("indetermine", "restreint", "mention"):
        raise Invalide(f"Une pièce au droit « {s.droit} » ne peut pas être transmissible.")
    acces = "restreinte_a" in changements
    if acces:
        ids = None
        if changements["restreinte_a"] is not None:
            membres = {u.login: (str(u.id), r) for u, r in ctx.db.execute(
                select(User, CaseMember.role).join(CaseMember, CaseMember.user_id == User.id).where(CaseMember.case_id == ctx.case.id))}
            logins = [x.strip().lower() for x in changements["restreinte_a"]]
            if inconnus := sorted(set(logins) - set(membres)):
                raise Invalide("Ces comptes ne sont pas membres du dossier.", comptes=inconnus)
            if not any(membres[x][1] == "responsable" for x in logins):
                raise Invalide("Au moins un responsable doit garder l'accès, sinon personne ne pourrait lever la restriction.")
            ids = sorted(membres[x][0] for x in logins)
        avant["acces"], apres["acces"] = "tous" if s.restreinte_a is None else f"{len(s.restreinte_a)} membre(s)", "tous" if ids is None else f"{len(ids)} membre(s)"
        s.restreinte_a = ids
    if not apres:
        raise Invalide("Aucun changement demandé.")
    if avant == apres and not acces:
        raise Invalide("Ces droits sont déjà en place.")
    ctx.db.flush()
    depot.avancer_revision(ctx)
    touches = _marquer(ctx, s, "Droits d'une pièce utilisée modifiés")
    ctx.oublier_droits()
    j = depot.journaliser(ctx, objet=s.code, avant=avant, apres=apres, motif=motif, consequences=f"{len(touches)} élément(s) à réexaminer", decision="droits")
    return {"source": s.code, "droit": s.droit, "transmissible": s.transmissible, "restreinte": s.restreinte_a is not None, "decision": j,
            "impacts": _encore_visibles(ctx, touches)}


def retirer(ctx: Ctx, code: str, motif: str) -> dict:
    """La pièce et tout ce qui en dépend cessent d'être visibles. Les octets et l'historique restent, sous droits."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    s = _toute(ctx, code)
    ctx.db.refresh(s)
    if s.etat == "retire":
        raise Conflit(f"{code} est déjà retirée.", ref=code)
    avant = s.etat
    s.meta = {**s.meta, "retrait": {"etat_avant": avant, "motif": motif, "par": ctx.user.nom if ctx.user else ctx.origine}}
    touches = _marquer(ctx, s, "Une pièce utilisée a été retirée")
    j = depot.journaliser(ctx, objet=s.code, avant=avant, apres="retire", motif=motif, consequences=f"{len(touches)} élément(s) touché(s)", decision="retrait")
    s.etat = "retire"
    ctx.db.flush()
    depot.avancer_revision(ctx)
    ctx.oublier_droits()
    restent = _encore_visibles(ctx, touches)
    return {"source": s.code, "etat": "retire", "decision": j, "impacts": restent, "masques": sorted(set(touches) - set(restent))}


def retablir(ctx: Ctx, code: str, motif: str) -> dict:
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    s = _toute(ctx, code)
    if s.etat != "retire":
        raise Conflit(f"{code} n'est pas retirée.", ref=code)
    s.etat = (s.meta.get("retrait") or {}).get("etat_avant", "recu")
    s.meta = {k: v for k, v in s.meta.items() if k != "retrait"}
    ctx.db.flush()
    depot.avancer_revision(ctx)
    ctx.oublier_droits()
    touches = _marquer(ctx, s, "Une pièce utilisée a été rétablie")
    j = depot.journaliser(ctx, objet=s.code, avant="retire", apres=s.etat, motif=motif, decision="rétablissement")
    return {"source": s.code, "etat": s.etat, "decision": j, "impacts": _encore_visibles(ctx, touches)}


def hors_circuit(ctx: Ctx) -> list[dict]:
    """Pièces retirées ou en quarantaine, pour le seul responsable. Les pièces réservées n'y figurent pas."""
    ctx.exiger(droits.DECIDER)
    reservees = select(Reserve.source_id).where(Reserve.case_id == ctx.case.id, Reserve.etat == "reservee")
    res = []
    for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id, Source.etat.in_(("retire", "quarantaine")), Source.id.not_in(reservees))
                            .order_by(Source.code)):
        if _nominatif(ctx, s):
            c = ctx.db.get(Contenu, s.contenu_id)
            r = s.meta.get("retrait")
            res.append({"code": s.code, "titre": s.titre, "etat": s.etat, "motif": r["motif"] if r else " ".join(s.meta.get("avertissements", [])),
                        "mime": c.mime, "taille": c.taille, "sha256": c.sha256})
    return res


def reexaminer(ctx: Ctx, code: str) -> dict:
    """Relance la lecture d'une pièce en quarantaine, par exemple après une panne passagère du lecteur."""
    from .importer import indexer
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    s = _toute(ctx, code)
    if s.etat != "quarantaine":
        raise Conflit(f"{code} n'est pas en quarantaine.", ref=code)
    indexer(ctx, s)
    ctx.db.flush()
    ctx.oublier_droits()
    depot.avancer_revision(ctx)
    depot.journaliser(ctx, objet=code, avant="quarantaine", apres=s.etat, motif="nouvelle lecture de la pièce")
    return {"source": code, "etat": s.etat, "avertissements": s.meta.get("avertissements", [])}


def nombre_indexe(ctx: Ctx, ids) -> tuple[int, int]:
    """(unités avec texte, unités encore sans lecture) dans les pièces données, à leur transcription courante."""
    from backend.storage.models import Unite
    base = (select(func.count()).select_from(Unite).join(Source, (Source.id == Unite.source_id) & (Source.transcription_rev == Unite.transcription_rev))
            .where(Source.id.in_(ids)))
    non_lue = (Unite.moteur == "aucun") | Unite.illisible
    return ctx.db.scalar(base.where(~non_lue)) or 0, ctx.db.scalar(base.where(non_lue)) or 0
