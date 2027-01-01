"""Revue humaine des propositions. Approuver exécute l'opération sous le nom du relecteur ; rien ne s'approuve seul.

Le rôle « relecteur » ne peut pas écrire librement dans le dossier. Approuver telle quelle une proposition déjà validée lui est permis ;
la corriger, donc en écrire le contenu, exige en plus le droit d'écriture.
"""
from __future__ import annotations

import json
import re
from dataclasses import replace

from sqlalchemy import func, select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.jobs import file
from backend.modules import cadre
from backend.storage import depot
from backend.storage.models import Execution, Proposition, Tache

from . import contexte, provisoire
from .roles import proposable


def _sources(p: Proposition, t: Tache | None) -> frozenset[str]:
    cites = {re.split("[@:]", r)[0] for r in [*p.contenu.get("source_spans", []), *contexte.citations_de(p.entree or {})]}
    return frozenset(cites) | (contexte.sources_du_lot(t.lot) if t else frozenset())


def caches(ctx: Ctx) -> set[str]:
    """Propositions tirées d'un lot que ce lecteur ne voit pas en entier. Sert aussi au filtrage des flux."""
    masques = depot.codes_masques(ctx)
    res = set()
    for p, t in ctx.db.execute(select(Proposition, Tache).outerjoin(Tache, Tache.id == Proposition.tache_id).where(Proposition.case_id == ctx.case.id)):
        objets = {x["objet"] for x in t.lot if "objet" in x} if t else set()
        if (_sources(p, t) | objets) & masques:
            res.add(p.code)
    return res


def lire(ctx: Ctx, code: str) -> Proposition:
    p = ctx.db.scalar(select(Proposition).where(Proposition.case_id == ctx.case.id, Proposition.code == code).execution_options(populate_existing=True))
    if p is None or code in caches(ctx):
        raise Introuvable(f"Proposition {code} introuvable ou non accessible.", ref=code)
    return p


def _changements(ctx: Ctx, p: Proposition) -> list[str]:
    """Pièces du lot et objets employés par l'entrée, qui ont changé depuis la lecture. La fiche continuée a son propre contrôle de version."""
    t = ctx.db.get(Tache, p.tache_id) if p.tache_id else None
    if t is None:
        return []
    employes = set(re.findall(r'"([A-Z]+\d+)"', json.dumps(p.entree or {})))
    return contexte.perimes(replace(ctx, lot=None, _visibles=None), [x for x in t.lot if "source" in x or x["objet"] in employes])


def presenter(ctx: Ctx, p: Proposition, *, detail: bool = False) -> dict:
    t = ctx.db.get(Tache, p.tache_id) if p.tache_id else None
    run = ctx.db.get(Execution, t.run_id) if t else None
    c = p.contenu
    r = {"code": p.code, "operation": p.operation, "module": p.operation[:3], "role": p.role, "etat": p.etat, "simulation": p.simulation, "exploratoire": bool(c.get("exploratoire")),
         "enonce": c["statement"], "nature": c["status"], "citations": c["source_spans"], "branche": p.branche, "run": run.code if run else None, "tache": t.code if t else None,
         "case_revision": p.case_revision, "revue": {"le": p.revu_le.isoformat(), "motif": p.motif_revue} if p.revu_le else None,
         "perime": p.etat == "perimee" or (p.etat == "a_examiner" and bool(_changements(ctx, p))), "suite_de": _precedente_code(ctx, p), "cree_le": p.cree_le.isoformat()}
    if detail:
        r |= {"hypotheses": c["assumptions"], "calculs": c["result_refs"], "contrepoint": c["counterpoint"], "prochaine_verification": c["next_test"], "entree": p.entree,
              "erreurs": p.erreurs, "artefact": c.get("artefact"), "resultat": c.get("resultat"), "desaccord_avec": c.get("desaccord_avec"),
              "remplace": ctx.db.scalar(select(Proposition.code).where(Proposition.id == p.remplace)) if p.remplace else None,
              "changements": _changements(ctx, p) if p.etat == "a_examiner" else p.erreurs,
              "details_calculs": {k: v for k, v in ((t.resultat or {}).get("calculs", {}) if t else {}).items() if k in c["result_refs"]}}
    return r


def _precedente(ctx: Ctx, p: Proposition) -> Proposition | None:
    """Proposition du même dépôt dont celle-ci continue la fiche, ou la version corrigée qui l'a remplacée."""
    rang = p.contenu.get("suite_de")
    if rang is None:
        return None
    q = ctx.db.scalar(select(Proposition).where(Proposition.tache_id == p.tache_id, Proposition.rang == rang))
    while q is not None and q.etat == "remplacee":
        q = ctx.db.scalar(select(Proposition).where(Proposition.remplace == q.id))
    return q


def _precedente_code(ctx: Ctx, p: Proposition) -> str | None:
    q = _precedente(ctx, p)
    return q.code if q else None


def _fiche(ctx: Ctx, p: Proposition) -> tuple[str | None, int | None]:
    q = _precedente(ctx, p)
    if q is not None:
        if q.etat != "approuvee":
            raise Conflit(f"Approuvez d'abord {q.code}, dont celle-ci est la suite.", ref=q.code, etat=q.etat)
        return q.contenu["resultat"]["fiche"], None
    fiche, rev = p.contenu.get("artefact"), p.contenu.get("fiche_rev")
    if fiche and provisoire.est_provisoire(fiche):
        return provisoire.traduire(ctx, p, {"fiche": fiche})["fiche"], None
    # Les approbations du même dépôt font avancer la fiche sans la rendre étrangère à cette lecture.
    for q in ctx.db.scalars(select(Proposition).where(Proposition.tache_id == p.tache_id, Proposition.etat == "approuvee")):
        if fiche and q.contenu["resultat"]["fiche"] == fiche:
            rev = max(rev or 0, q.contenu["resultat"]["rev"])
    return fiche, rev


def _verrouiller(ctx: Ctx, p: Proposition) -> None:
    """Dossier, puis exécution : l'ordre commun à toute la file."""
    depot.verrouiller(ctx.db, ctx.case)
    if p.tache_id:
        file.verrouiller_run(ctx.db, ctx.db.get(Tache, p.tache_id).run_id)
    ctx.db.refresh(p)


def _marquer(ctx: Ctx, p: Proposition, etat: str, motif: str) -> None:
    p.etat, p.motif_revue, p.revu_par, p.revu_le = etat, motif, ctx.user.id if ctx.user else None, func.now()
    ctx.db.flush()
    ctx.db.refresh(p)
    t = ctx.db.get(Tache, p.tache_id) if p.tache_id else None
    if t is None:
        depot.evenement(ctx, "proposition", {"proposition": p.code, "etat": etat})
        return
    run = ctx.db.get(Execution, t.run_id)
    file.signaler(ctx.db, run, "proposition", {"proposition": p.code, "tache": t.code, "operation": p.operation, "etat": etat})
    file.apres_revue(ctx.db, run, t)


def _exiger_ouverte(p: Proposition) -> None:
    if p.etat != "a_examiner":
        raise Conflit(f"{p.code} n'est plus à examiner.", etat=p.etat)


def _approuver(ctx: Ctx, p: Proposition, motif: str) -> dict:
    _exiger_ouverte(p)
    if c := _changements(ctx, p):
        _marquer(ctx, p, "perimee", "Entrées changées depuis la lecture.")
        p.erreurs = c
        ctx.db.commit()   # l'état « périmée » est conservé même si l'approbation est refusée
        raise Conflit(f"{p.code} repose sur des entrées qui ont changé : " + " ; ".join(c) + ". Demandez une nouvelle lecture.", ref=p.code, changements=c)
    if not proposable(p.operation) or p.entree is None:
        raise Invalide(f"{p.code} n'a pas d'opération exécutable.")
    fiche, rev = _fiche(ctx, p)
    # Approuver une entrée déjà validée vaut écriture pour cette seule exécution.
    acte = replace(ctx, origine="agent", role=ctx.role if droits.ECRIRE in droits.PERMISSIONS[ctx.role] else "analyste", lot=None, _visibles=None)
    entree = provisoire.traduire(ctx, p, p.entree)
    r = cadre.executer(acte, p.operation, entree, artefact=fiche, rev_base=rev, motif=f"{p.code} approuvée : {motif or p.operation}"[:500])
    p.contenu = {**p.contenu, "resultat": {"fiche": r["code"], "rev": r["rev"], "etat": r["etat_operation"], "crees": r["crees"], "alertes": r["alertes"]}}
    provisoire.lier(ctx, p, r)
    _marquer(ctx, p, "approuvee", motif)
    return r


def _rejeter(ctx: Ctx, p: Proposition, motif: str) -> None:
    _exiger_ouverte(p)
    _marquer(ctx, p, "rejetee", motif)
    for q in ctx.db.scalars(select(Proposition).where(Proposition.tache_id == p.tache_id, Proposition.etat == "a_examiner").order_by(Proposition.rang)):
        prec = _precedente(ctx, q)
        if prec is not None and prec.etat in ("rejetee", "perimee"):
            _marquer(ctx, q, "perimee", f"Suite de {prec.code}, écartée.")


def _corriger(ctx: Ctx, p: Proposition, entree: dict, motif: str) -> Proposition:
    """La version d'origine reste lisible, remplacée par celle du relecteur."""
    ctx.exiger(droits.ECRIRE)
    _exiger_ouverte(p)
    fiche, _ = _fiche(ctx, p)
    essai = cadre.verifier_entree(replace(ctx, lot=None, _visibles=None), p.operation, provisoire.traduire(ctx, p, entree), artefact=fiche)
    if not essai["valide"]:
        raise Invalide(f"Correction refusée : {essai['message']}", **essai["details"])
    rang = (ctx.db.scalar(select(func.max(Proposition.rang)).where(Proposition.tache_id == p.tache_id)) or 0) + 1
    n = Proposition(case_id=ctx.case.id, code=depot.prochain_code(ctx.db, ctx.case.id, "P", Proposition, Proposition.code), tache_id=p.tache_id, rang=rang, role=p.role,
                    operation=p.operation, branche=p.branche, case_revision=ctx.case.revision, etat="a_examiner", simulation=p.simulation, entree=entree, remplace=p.id,
                    contenu={**p.contenu, "corrigee_par": ctx.user.nom, "source_spans": list(dict.fromkeys([*p.contenu["source_spans"], *contexte.citations_de(entree)]))})
    ctx.db.add(n)
    ctx.db.flush()
    _marquer(ctx, p, "remplacee", motif)
    return n


def revoir(ctx: Ctx, code: str, decision: str, motif: str = "", entree: dict | None = None, avec: str | None = None) -> dict:
    ctx.exiger(droits.REVOIR)
    p = lire(ctx, code)
    _verrouiller(ctx, p)
    if decision != "approuver" and len(motif.strip()) < 3:
        raise Invalide("Cette décision exige un motif.")
    fiche = None
    if decision == "approuver":
        fiche = _approuver(ctx, p, motif)
    elif decision == "rejeter":
        _rejeter(ctx, p, motif)
    elif decision == "corriger":
        if entree is None:
            raise Invalide("Donnez l'entrée corrigée.")
        p = _corriger(ctx, p, entree, motif)
        fiche = _approuver(ctx, p, motif)
    elif decision == "garder_desaccord":
        if not avec or avec == code:
            raise Invalide("Indiquez l'autre lecture.")
        q = lire(ctx, avec)
        _verrouiller(ctx, q)
        # Deux fiches distinctes : aucune lecture ne remplace l'autre, aucune majorité n'est comptée.
        for x in (p, q):
            if x.etat == "a_examiner":
                fiche = _approuver(ctx, x, motif)
            elif x.etat != "approuvee":
                raise Conflit(f"{x.code} ne peut pas être conservée.", etat=x.etat)
        for x, y in ((p, q), (q, p)):
            x.contenu = {**x.contenu, "desaccord_avec": y.code}
        depot.journaliser(ctx, objet=p.contenu["resultat"]["fiche"], avant=None, apres="desaccord_conserve", motif=motif, decision=f"{p.code} et {q.code} conservées toutes deux")
    else:
        raise Invalide("Décision inconnue.", admis=["approuver", "rejeter", "corriger", "garder_desaccord"])
    ctx.db.flush()
    depot.auditer(ctx.db, f"revue_{decision}", user=ctx.user, case=ctx.case, objet=p.code, correlation=ctx.correlation)
    return {"proposition": presenter(ctx, p, detail=True), "fiche": fiche}
