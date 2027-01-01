"""Prêt d'extraits entre dossiers, pour M44 seulement. Chaque responsable autorise les siens, et peut se reprendre.

Le texte d'un autre dossier n'est jamais recopié dans celui qui compare : il est relu à la demande, sous l'autorisation du moment.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import ErreurMetier, Introuvable, Invalide
from backend.modules import cadre
from backend.storage import depot
from backend.storage.models import Case, Objet, Revision

CATEGORIE = "AUT"


@dataclass(frozen=True)
class Extrait:
    dossier: str
    autorisation: str
    ref: str
    texte: str


def autoriser(ctx: Ctx, destinataire: str, refs: list[str], motif: str) -> dict:
    """Le destinataire peut être ce dossier même : ses propres extraits aussi demandent un accord pour être comparés."""
    ctx.exiger(droits.DECIDER)
    cible = destinataire.strip().upper()
    if not re.fullmatch(r"DOS-\d{4,}", cible):   # sans dire si ce dossier existe
        raise Invalide("Code de dossier illisible. Exemple : DOS-0002.")
    canon = list(dict.fromkeys(depot.citer(ctx, r).ref for r in refs))
    v = depot.creer(ctx, CATEGORIE, {"destinataire": cible, "refs": canon, "motif": motif}, titre=f"Extraits prêtés à {cible}", etat="accordee", deps=canon, motif=motif)
    return {"code": v.code, "dossier": ctx.case.code, "destinataire": cible, "refs": canon, "etat": "accordee"}


def retirer(ctx: Ctx, code: str, motif: str) -> dict:
    ctx.exiger(droits.DECIDER)
    v = depot.objet(ctx, code)
    if v.objet.categorie != CATEGORIE:
        raise Invalide(f"{code} n'est pas une autorisation.")
    n = depot.reviser(ctx, code, v.donnees, etat="retiree", motif=motif)
    return {"code": code, "etat": n.objet.etat}


def lister(ctx: Ctx) -> dict:
    donnees = [{"code": v.code, "etat": v.objet.etat, **v.donnees} for v in depot.lister(ctx, CATEGORIE)]
    recues = []
    for o, r, c in ctx.db.execute(select(Objet, Revision, Case).join(Revision, (Revision.objet_id == Objet.id) & (Revision.rev == Objet.rev)).join(Case, Case.id == Objet.case_id)
                                  .where(Objet.categorie == CATEGORIE, Objet.etat == "accordee", Objet.case_id != ctx.case.id,
                                         Revision.donnees["destinataire"].astext == ctx.case.code).order_by(Case.code, Objet.code)):
        recues.append({"dossier": c.code, "autorisation": o.code, "refs": r.donnees["refs"]})
    return {"accordees": donnees, "recues": recues}


def lire(ctx: Ctx, dossier: str, autorisation: str, ref: str) -> Extrait:
    """Un extrait, et lui seul, si son dossier l'a prêté à celui-ci et si la pièce est toujours en circuit."""
    case = ctx.db.scalar(select(Case).where(Case.code == dossier))
    refus = Introuvable("Extrait non autorisé pour cette comparaison.", dossier=dossier, ref=ref)
    if case is None:
        raise refus
    # Contexte sans personne : une pièce à accès nominatif ne se prête pas.
    autre = Ctx(ctx.db, case, None, "service")
    try:
        v = depot.objet(autre, autorisation)
    except ErreurMetier:
        raise refus from None
    if v.objet.categorie != CATEGORIE or v.objet.etat != "accordee" or v.donnees["destinataire"] != ctx.case.code or ref not in v.donnees["refs"]:
        raise refus
    return Extrait(dossier, autorisation, ref, depot.citer(autre, ref).texte)


def extraits_de_fiche(ctx: Ctx, code: str) -> dict:
    art = cadre.lire(ctx, code)
    if art.module != "M44":
        raise Invalide("Cette vue concerne les fiches M44.")
    res = []
    for x in (art.sortie(3) or {}).get("extraits", []):
        try:
            res.append({**{k: x[k] for k in ("cle", "dossier", "ref")}, "texte": lire(ctx, x["dossier"], x["autorisation"], x["ref"]).texte, "disponible": True})
        except ErreurMetier:
            res.append({**{k: x[k] for k in ("cle", "dossier", "ref")}, "texte": None, "disponible": False})
    return {"fiche": code, "extraits": res, "mention": "Comparaison isolée : aucun lien n'est créé entre les dossiers."}
