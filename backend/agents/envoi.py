"""Conditions d'une destination distante : politique du dossier, droits, pièces transmissibles, aperçu exact, accord explicite.

Tout est revérifié au moment de l'envoi. Une seule condition manquante arrête la tâche ; aucune pièce n'est retirée en silence.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Interdit, Invalide
from backend.storage import depot
from backend.storage.models import CaseMember, Execution, Source, Tache, User

from . import contexte
from .fournisseurs import reglage

TRANSMISSIBLES = frozenset({"public", "autorise", "extrait"})


def refus_dossier(ctx: Ctx, fournisseur: str) -> list[str]:
    res = []
    if ctx.case.mode_traitement != "distant":
        res.append("Le dossier est en traitement local : aucun envoi n'est permis.")
    admis = ctx.case.politiques.get("fournisseurs_autorises")
    if admis is not None and fournisseur not in admis:
        res.append(f"La politique du dossier n'autorise pas {fournisseur}.")
    if ctx.case.politiques.get("plafond_monetaire") is not None and not reglage(ctx.db, fournisseur).get("tarif"):
        res.append("Le dossier impose un plafond monétaire et le tarif est inconnu : le plafond ne peut pas être vérifié.")
    return res


def refus_pieces(ctx: Ctx, codes) -> list[dict]:
    """Une pièce invisible ou inconnue donne la même réponse. Un droit indéterminé bloque."""
    res, vis = [], depot.sources_visibles(ctx)
    for c in sorted(set(codes)):
        s = ctx.db.scalar(select(Source).where(Source.case_id == ctx.case.id, Source.code == c).execution_options(populate_existing=True))
        if s is None or s.id not in vis:
            res.append({"source": c, "motif": "non accessible"})
        elif s.droit not in TRANSMISSIBLES:
            res.append({"source": c, "motif": f"droit d'usage « {s.droit} »"})
        elif not s.transmissible:
            res.append({"source": c, "motif": "transmission non autorisée"})
    return res


def _taches(ctx: Ctx, run: Execution) -> list[Tache]:
    return [t for t in ctx.db.scalars(select(Tache).where(Tache.run_id == run.id, Tache.genre == "agent").order_by(Tache.code)) if t.parametres.get("distant")]


def apercu(ctx: Ctx, run: Execution) -> dict:
    """Requête complète de chaque tâche distante, telle qu'elle partirait maintenant."""
    lignes = []
    for t in _taches(ctx, run):
        c = contexte.ouvrir(ctx.db, t, run)
        refus = [{"source": None, "motif": m} for m in [*refus_dossier(c, t.parametres["fournisseur"]), *contexte.perimes(c, t.lot)]] + refus_pieces(c, contexte.sources_du_lot(t.lot))
        x = None if refus else contexte.construire(c, t, run)
        lignes.append({"tache": t.code, "role": t.role, "destination": t.parametres["fournisseur"], "modele": t.parametres.get("modele"), "refus": refus,
                       "empreinte": x.empreinte() if x else None, "fragments": [{"ref": p.ref, "montre": p.alias, "texte": p.texte} for p in x.passages] if x else [],
                       "substitutions": x.masques.appliques if x else 0, "requete": x.requete() if x else None})
    return {"run": run.code, "envois": lignes, "envoyable": bool(lignes) and not any(x["refus"] for x in lignes),
            "empreinte": contexte.empreinte([[x["tache"], x["empreinte"]] for x in lignes]), "accord": run.plan.get("accord")}


def accorder(ctx: Ctx, run: Execution, empreinte: str) -> dict:
    """L'accord porte sur l'empreinte de ce qui a été montré. Un contenu différent en demandera un autre."""
    ctx.exiger(droits.EXPORTER)
    a = apercu(ctx, run)
    if not a["envois"]:
        raise Invalide("Cette exécution n'envoie rien à l'extérieur.")
    if not a["envoyable"]:
        raise Interdit("L'envoi n'est pas permis.", refus=[{"tache": x["tache"], **r} for x in a["envois"] for r in x["refus"]])
    if empreinte != a["empreinte"]:
        raise Conflit("Le contenu a changé depuis l'aperçu. Relisez-le avant d'accorder l'envoi.", empreinte=a["empreinte"])
    run.plan = {**run.plan, "accord": {"par": str(ctx.user.id), "nom": ctx.user.nom, "le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                                       "empreintes": {x["tache"]: x["empreinte"] for x in a["envois"]}}}
    depot.auditer(ctx.db, "envoi_accorde", user=ctx.user, case=ctx.case, objet=run.code, politique="distant-v1", correlation=ctx.correlation)
    ctx.db.flush()
    return a | {"accord": run.plan["accord"]}


def controler_depart(ctx: Ctx, run: Execution, t: Tache, c: contexte.Contexte) -> None:
    """Dernier contrôle avant chaque appel distant."""
    if r := refus_dossier(ctx, t.parametres["fournisseur"]):
        raise Interdit(r[0])
    if p := refus_pieces(ctx, contexte.sources_du_lot(t.lot)):
        raise Interdit("Envoi refusé : " + " ; ".join(f"{x['source']}, {x['motif']}" for x in p) + ".")
    accord = run.plan.get("accord")
    if not accord:
        raise Interdit("Aucun accord d'envoi n'a été donné pour cette exécution.")
    u = ctx.db.get(User, accord["par"], populate_existing=True)
    role = ctx.db.scalar(select(CaseMember.role).where(CaseMember.case_id == ctx.case.id, CaseMember.user_id == u.id)) if u and u.actif else None
    if droits.EXPORTER not in droits.PERMISSIONS.get(role, ()):
        raise Interdit("La personne qui a accordé l'envoi n'a plus ce droit.")
    if accord["empreintes"].get(t.code) != c.empreinte():
        raise Interdit("Le contenu à envoyer diffère de celui qui a été accordé.")
