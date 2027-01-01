"""Revue humaine des propositions. Approuver exécute l'opération sous le nom du relecteur ; rien ne s'approuve seul.

Le rôle « relecteur » ne peut pas écrire librement dans le dossier. Approuver telle quelle une proposition déjà validée lui est permis ;
la corriger, donc en écrire le contenu, exige en plus le droit d'écriture.
"""
from __future__ import annotations

import json
import re
from dataclasses import replace

from sqlalchemy import Text, cast, func, or_, select, text

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.jobs import file
from backend.modules import cadre
from backend.storage import depot
from backend.storage.models import (
    Execution,
    Objet,
    Proposition,
    Provisoire,
    Source,
    Tache,
)

from . import contexte, provisoire
from .roles import proposable


def caches(ctx: Ctx) -> set[str]:
    """Propositions tirées d'un lot que ce lecteur ne voit pas en entier, ou qui citent une pièce qu'il ne voit pas. Sert aussi aux flux et aux archives.

    La base cherche, aucune proposition n'est relue ici : ce contrôle précède chaque page, chaque lecture et chaque pas d'un flux.
    """
    masques = depot.codes_masques(ctx)
    if not masques:
        return set()
    props = select(Proposition.code).where(Proposition.case_id == ctx.case.id)
    res: set[str] = set()
    par_lot = text("""select t.id from taches t cross join lateral jsonb_array_elements(t.lot) x where t.case_id = :c
                      and (x->>'source' = any(:m) or x->>'objet' = any(:m) or x->>'provisoire' = any(:p))""")
    while True:   # un élément provisoire du lot vient d'une proposition : si elle est cachée, ce qu'on en tire l'est aussi
        taches = list(ctx.db.scalars(par_lot, {"c": ctx.case.id, "m": list(masques), "p": list(res)}))
        nouvelles = set(ctx.db.scalars(props.where(Proposition.tache_id.in_(taches)))) - res if taches else set()
        if not nouvelles:
            break
        res |= nouvelles
    if pieces := sorted(c for c in masques if re.fullmatch(r"S\d+", c)):
        motif = rf"(^|[^A-Za-z0-9_])({'|'.join(pieces)})[@:]"
        res |= set(ctx.db.scalars(props.where(or_(Proposition.contenu["source_spans"].astext.regexp_match(motif), cast(Proposition.entree, Text).regexp_match(motif)))))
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
    return contexte.perimes(replace(ctx, lot=None, _visibles=None), _employes(p, t.lot))


def _employes(p: Proposition, lot: list[dict]) -> list[dict]:
    codes = set(re.findall(r'"([A-Z]+\d+)"', json.dumps(p.entree or {})))
    return [x for x in lot if "source" in x or x["objet"] in codes]


def _lots_changes(ctx: Ctx, lots: dict[str, list[dict]]) -> set[str]:
    """Clés des lots dont un élément a changé : la réponse de `contexte.perimes`, sans les phrases, pour une page entière."""
    tous = [x for lot in lots.values() for x in lot]
    vis = depot.sources_visibles(replace(ctx, lot=None, _visibles=None))
    revs = {c: rev for i, c, rev in ctx.db.execute(select(Source.id, Source.code, Source.transcription_rev).where(Source.case_id == ctx.case.id)) if i in vis}
    if objets := {x["objet"] for x in tous if "objet" in x and "provisoire" not in x}:
        revs |= dict(ctx.db.execute(select(Objet.code, Objet.rev).where(Objet.case_id == ctx.case.id, Objet.code.in_(objets))).all())
    ecartes = set(provisoire.ecartes(ctx.db, ctx.case.id, codes)) if (codes := {x["objet"] for x in tous if "provisoire" in x}) else set()
    return {k for k, lot in lots.items() if any(x["objet"] in ecartes if "provisoire" in x else revs.get(x.get("source") or x["objet"]) != x["rev"] for x in lot)}


def presenter_lot(ctx: Ctx, ps: list[Proposition]) -> list[dict]:
    """Une page de propositions, lue en un nombre fixe de requêtes."""
    if not ps:
        return []
    ids = {p.tache_id for p in ps if p.tache_id}
    ts = {t.id: t for t in ctx.db.execute(select(Tache.id, Tache.code, Tache.lot, Execution.code.label("run")).join(Execution, Execution.id == Tache.run_id).where(Tache.id.in_(ids)))}
    voisines = list(ctx.db.execute(select(Proposition.id, Proposition.tache_id, Proposition.rang, Proposition.code, Proposition.etat, Proposition.remplace).where(Proposition.tache_id.in_(ids))))
    par_rang, corrigee = {(v.tache_id, v.rang): v for v in voisines}, {v.remplace: v for v in voisines if v.remplace}
    changes = _lots_changes(ctx, {p.code: _employes(p, ts[p.tache_id].lot) for p in ps if p.etat == "a_examiner" and p.tache_id})
    provisoires = {p.code: provisoire.codes_dans([p.entree, p.contenu.get("artefact") or ""]) for p in ps if p.etat == "a_examiner"}
    a_naitre: dict[str, str] = {}   # code provisoire → proposition encore à décider qui le créerait
    if codes := set().union(*provisoires.values()):
        a_naitre = dict(ctx.db.execute(select(Provisoire.code, Proposition.code).join(Proposition, Proposition.id == Provisoire.proposition_id).where(
            Provisoire.case_id == ctx.case.id, Provisoire.code.in_(codes), Provisoire.cree, Provisoire.reel.is_(None), Proposition.etat == "a_examiner")).all())
    lisibles = {c for i, c in ctx.db.execute(select(Source.id, Source.code).where(Source.case_id == ctx.case.id)) if i in depot.sources_visibles(ctx)}
    res = []
    for p in ps:
        c, t = p.contenu, ts.get(p.tache_id)
        prec = par_rang.get((p.tache_id, c["suite_de"])) if c.get("suite_de") is not None else None
        while prec is not None and prec.etat == "remplacee":
            prec = corrigee.get(prec.id)
        attend = {a_naitre[x] for x in provisoires.get(p.code, ()) if x in a_naitre} | ({prec.code} if prec is not None and prec.etat == "a_examiner" else set())
        res.append({"code": p.code, "operation": p.operation, "module": p.operation[:3], "role": p.role, "etat": p.etat, "simulation": p.simulation, "exploratoire": bool(c.get("exploratoire")),
                    "enonce": c["statement"], "nature": c["status"], "citations": c["source_spans"], "branche": p.branche, "run": t.run if t else None, "tache": t.code if t else None,
                    "case_revision": p.case_revision, "revue": {"le": p.revu_le.isoformat(), "motif": p.motif_revue} if p.revu_le else None,
                    "perime": p.etat == "perimee" or p.code in changes, "suite_de": prec.code if prec is not None else None,
                    "reconnaissance": {"directe": bool(s.get("directe")), "passages": [x for x in s.get("passages", []) if re.split("[@:]", x)[0] in lisibles]} if (s := c.get("reconnaissance")) else None,
                    "attend": sorted(attend - {p.code}) if p.etat == "a_examiner" else [], "cree_le": p.cree_le.isoformat()})
    return res


def presenter(ctx: Ctx, p: Proposition, *, detail: bool = False) -> dict:
    r, c = presenter_lot(ctx, [p])[0], p.contenu
    if detail:
        t = ctx.db.get(Tache, p.tache_id) if p.tache_id else None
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


def _perimer(ctx: Ctx, p: Proposition, changements: list[str]) -> None:
    _marquer(ctx, p, "perimee", "Entrées changées depuis la lecture.")
    p.erreurs = changements
    ctx.db.flush()


def _approuver(ctx: Ctx, p: Proposition, motif: str) -> dict:
    _exiger_ouverte(p)
    if c := _changements(ctx, p):
        _perimer(ctx, p, c)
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
