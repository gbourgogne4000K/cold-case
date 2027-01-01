"""Agents : plans, exécutions, tâches, propositions, envois distants, fournisseurs, capacités et flux d'événements."""
from __future__ import annotations

import asyncio
import json
import time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text

from backend.agents import comparaison, concordance, envoi, examen, partage, revue
from backend.agents import fournisseurs as fourn
from backend.agents.planificateur import (
    ACCORD,
    COMMANDES,
    DIRECTES,
    Options,
    lancer,
    planifier,
)
from backend.agents.roles import presenter as presenter_role
from backend.agents.roles import registre
from backend.api.commun import (
    COOKIE,
    Cle,
    Db,
    Decision,
    Ecriture,
    Export,
    Lancement,
    Lecture,
    Revue,
    Utilisateur,
    idempotent,
)
from backend.api.routes_dossiers import presenter_evenement
from backend.domain import comptes, droits
from backend.domain import contexte as domaine
from backend.domain.contexte import Ctx
from backend.domain.erreurs import EnAttente, ErreurMetier, Interdit, Introuvable
from backend.jobs import file
from backend.jobs.reglages import Reglages, capacites, regler_capacites
from backend.modules import cadre
from backend.storage import depot
from backend.storage.base import transaction
from backend.storage.models import (
    Evenement,
    Execution,
    Manifeste,
    Proposition,
    Tache,
    TacheDependance,
    Tentative,
    User,
)

router = APIRouter(tags=["agents"])


class Corps(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- Schémas de réponse ----------------------------------------------------------------------------

class RoleVue(BaseModel):
    id: str
    nom: str
    version: str
    modules: list[str]
    entrees: str
    mission: str
    sortie: str
    limites: str
    outils: list[str]
    objets_recus: list[str]
    lecture_aveugle: bool
    cloisonne: bool
    consigne: str


class FournisseurVue(BaseModel):
    nom: str
    distant: bool
    simulation: bool
    disponible: bool
    motif: str
    tarif_connu: bool
    reglages: dict[str, Any]


class Parent(BaseModel):
    tache: str
    obligatoire: bool


class TachePlan(BaseModel):
    code: str
    genre: Literal["agent", "calcul", "extraction", "jonction", "vague"]
    role: str | None
    libelle: str
    categorie: str
    operations: list[str]
    branche: str
    lot: list[dict[str, Any]]
    parents: list[Parent]
    appels_max: int
    jetons_max: int
    deja_faite: str | None


class Plan(BaseModel):
    commande: str
    libelle: str
    case_revision: int
    suivant: dict[str, Any] | None
    modules: list[str]
    perimetre: dict[str, Any]
    fournisseur: dict[str, Any] | None
    mode: Literal["manuel", "local", "distant"]
    taches: list[TachePlan]
    nombre_taches: int
    operations: list[str]
    indisponibles: list[str]
    deja_faites: list[dict[str, str]]
    decisions_humaines: list[str]
    droits: dict[str, bool]
    refus_envoi: list[dict[str, Any]]
    cout: dict[str, Any]
    budget: dict[str, int]
    concurrence: int
    avertissements: list[str]
    laisses_de_cote: list[dict[str, Any]] = []
    attendent_le_registre: list[str] = []
    vagues: list[dict[str, Any]] = []
    empreinte: str


class Budget(BaseModel):
    appels: int | None
    appels_engages: int
    jetons: int | None
    jetons_engages: int


class Resume(BaseModel):
    code: str
    commande: str
    etat: Literal["planifie", "actif", "pause", "termine", "partiel", "echoue", "annule"]
    motif: str = ""
    branche: str
    mode: str
    simulation: bool
    lance_par: str | None
    lance_par_ia: bool = Field(False, description="Lancée par un compte utilisé par une IA")
    cree_le: str
    termine_le: str | None
    case_revision: int
    taches: dict[str, int] = Field(description="Nombre de tâches par état")
    budget: Budget
    propositions: dict[str, int] = Field(description="Nombre de propositions visibles par état")
    accord_requis: bool
    etape: str | None = Field(None, description="Étape en cours d'une étude enchaînée")


class TacheVue(BaseModel):
    code: str
    genre: str
    role: str | None
    libelle: str
    etat: str
    motif: str
    branche: str
    operations: list[str]
    lot: list[dict[str, Any]]
    lot_masque: bool = Field(description="Vrai si une partie du lot ne vous est pas accessible")
    parents: list[Parent]
    tentative: int
    tentatives_max: int
    travailleur: str | None
    debut: str | None
    fin: str | None
    attente_s: float | None
    appels_max: int
    jetons_max: int
    consommation: dict[str, int] | None
    propositions: list[str]


class Detail(Resume):
    plan: dict[str, Any]
    liste: list[TacheVue]
    travailleurs_actifs: list[str]
    dernier_evenement: int


class Acces(BaseModel):
    tentative: int
    empreinte: str
    le: str
    fragments: list[dict[str, Any]]
    requete: dict[str, Any] | None = Field(description="Requête finale, pour les dossiers fictifs et les relecteurs")


class TacheDetail(TacheVue):
    resultat: dict[str, Any] | None
    tentatives: list[dict[str, Any]]
    acces: list[Acces]


class ReconnaissanceProposition(BaseModel):
    directe: bool
    passages: list[str]


class PropositionVue(BaseModel):
    model_config = ConfigDict(extra="allow")
    code: str
    operation: str
    module: str
    role: str | None
    etat: Literal["brouillon", "validation", "invalide", "a_examiner", "approuvee", "rejetee", "remplacee", "perimee"]
    simulation: bool
    exploratoire: bool
    enonce: str
    nature: str
    citations: list[str]
    branche: str
    run: str | None
    tache: str | None
    case_revision: int
    revue: dict[str, Any] | None
    perime: bool
    suite_de: str | None
    reconnaissance: ReconnaissanceProposition | None = Field(None, description="L'agent pense reconnaître l'affaire, lui-même ou par une lecture dont il part")
    attend: list[str] = Field(default=[], description="Propositions à décider d'abord : même fiche, ou élément encore provisoire")
    cree_le: str


class Propositions(BaseModel):
    total: int
    elements: list[PropositionVue]


class PassageVue(BaseModel):
    ref: str
    texte: str
    coupe: bool


class PieceVue(BaseModel):
    code: str
    titre: str


class GroupeVue(BaseModel):
    """Une fiche : les propositions qui la construisent, et ce qu'elles citent."""
    module: str
    titre: str
    fiche: str | None
    piece: PieceVue | None
    passages: list[PassageVue]
    propositions: list[PropositionVue]
    acceptables: list[str] = Field(description="Relevés simples de cette fiche, acceptables d'un seul geste")


Rubrique = Literal["conclusions", "ecarts", "analyses", "releves"]


class FileRelecture(BaseModel):
    rubrique: Rubrique
    rubriques: dict[Rubrique, int] = Field(description="Nombre de propositions par rubrique, dans l'ordre de lecture")
    total: int = Field(description="Nombre de fiches dans la rubrique")
    depuis: int
    groupes: list[GroupeVue]


class OrigineProvisoire(BaseModel):
    code: str
    titre: str
    reel: str | None = Field(description="Élément validé né de cette proposition")
    proposition: PropositionVue
    passages: list[PassageVue]


class RevueFaite(BaseModel):
    proposition: PropositionVue
    fiche: dict[str, Any] | None


# --- Rôles, fournisseurs, capacités ----------------------------------------------------------------

@router.get("/roles")
def roles(_: Utilisateur) -> list[RoleVue]:
    return [RoleVue(**presenter_role(r)) for r in registre().values()]


@router.get("/commandes")
def commandes(_: Utilisateur) -> dict:
    return {"plans": [{"commande": k, "libelle": v, "modules": m} for k, (v, m) in COMMANDES.items()], "directes": DIRECTES}


def _admin(user: User) -> User:
    if not user.admin_technique:
        raise Interdit("Réservé à l'administrateur technique.")
    return user


@router.get("/fournisseurs")
def fournisseurs(db: Db, _: Utilisateur) -> list[FournisseurVue]:
    return [FournisseurVue(**x) for x in fourn.lister(db)]


class Tarif(Corps):
    entree: str = Field(pattern=r"^\d+(\.\d+)?$", title="Prix par million de jetons reçus")
    sortie: str = Field(pattern=r"^\d+(\.\d+)?$", title="Prix par million de jetons produits")
    devise: str = "EUR"


class ReglageFournisseur(Corps):
    actif: bool | None = None
    adresse: str | None = Field(None, max_length=300)
    modele: str | None = Field(None, max_length=120)
    sortie_json: Literal["schema", "objet", "libre"] | None = None
    outils: bool | None = None
    effort: Literal["low", "medium", "high", "xhigh", "max"] | None = None
    tarif: Tarif | None = None


@router.put("/fournisseurs/{nom}")
def regler_fournisseur(nom: str, r: ReglageFournisseur, db: Db, user: Utilisateur) -> list[FournisseurVue]:
    """Aucune clé n'est acceptée ici : elle se place dans l'environnement du serveur."""
    _admin(user)
    fourn.regler(db, nom, r.model_dump(exclude_unset=True))
    depot.auditer(db, "fournisseur_regle", user=user, objet=nom)
    return [FournisseurVue(**x) for x in fourn.lister(db)]


@router.post("/fournisseurs/{nom}/verification")
def verifier_fournisseur(nom: str, user: Utilisateur) -> dict:
    """Interroge le fournisseur sans donnée de dossier et consigne ses capacités."""
    _admin(user)
    with transaction() as db:
        r = fourn.reglage(db, nom)
    try:
        v = fourn.creer(nom, {**r, "actif": True}, {}, fictif=True).capacites()
    except fourn.Definitive as e:
        v = {"joignable": False, "modele_present": False, "motif": str(e)}
    if nom != "simule":
        with transaction() as db:
            fourn.regler(db, nom, {"verifie": v})
    return v


class Plafonds(Corps):
    serveur: int | None = None
    categorie: dict[str, int] = {}
    fournisseur: dict[str, int] = {}
    dossier: int | None = None
    utilisateur: int | None = None


@router.get("/capacites")
def lire_capacites(db: Db, _: Utilisateur) -> dict:
    actives = db.scalar(select(func.count()).select_from(Tache).where(Tache.etat == "actif")) or 0
    return {**capacites(db), "actives": actives}


@router.put("/capacites")
def ecrire_capacites(p: Plafonds, db: Db, user: Utilisateur) -> dict:
    _admin(user)
    return regler_capacites(db, p.model_dump())


# --- Plans et exécutions ---------------------------------------------------------------------------

@router.post("/cases/{case}/plans")
def prevoir(o: Options, ctx: Lancement) -> Plan:
    """Aperçu : rien n'est écrit. `empreinte` se renvoie au lancement pour garantir que le plan lancé est celui qui a été lu."""
    p = planifier(ctx, o)
    p.pop("_taches")
    return Plan(**p)


class Lancer(Options):
    empreinte: str | None = Field(None, description="Empreinte de l'aperçu accepté")
    demarrer: bool = True


def _caches(ctx: Ctx) -> set[str]:
    return depot.codes_masques(ctx)


def _run(ctx: Ctx, code: str) -> Execution:
    r = ctx.db.scalar(select(Execution).where(Execution.case_id == ctx.case.id, Execution.code == code))
    if r is None:
        raise Introuvable("Exécution introuvable.")
    return r


def _tache(ctx: Ctx, run: Execution, code: str) -> Tache:
    t = ctx.db.scalar(select(Tache).where(Tache.run_id == run.id, Tache.code == code))
    if t is None:
        raise Introuvable("Tâche introuvable.")
    return t


def _resume(ctx: Ctx, r: Execution, props_cachees: set[str]) -> dict:
    etats = dict(ctx.db.execute(select(Tache.etat, func.count()).where(Tache.run_id == r.id).group_by(Tache.etat)).all())
    props: dict[str, int] = {}
    for code, etat in ctx.db.execute(select(Proposition.code, Proposition.etat).join(Tache, Tache.id == Proposition.tache_id).where(Tache.run_id == r.id)):
        if code not in props_cachees:
            props[etat] = props.get(etat, 0) + 1
    u = ctx.db.get(User, r.lance_par) if r.lance_par else None
    f = r.plan.get("fournisseur") or {}
    attend = ctx.db.scalar(select(func.count()).select_from(Tache).where(Tache.run_id == r.id, Tache.etat == "attente_entree", Tache.motif == ACCORD))
    vagues = r.plan.get("vagues") or []
    etape = f"{r.plan.get('etape', 0) + 1} sur {len(vagues)}, {vagues[r.plan.get('etape', 0)]['nom']}" if vagues else None
    return {"code": r.code, "commande": r.commande, "etat": r.etat, "branche": r.branche, "mode": r.plan.get("mode", "manuel"), "simulation": bool(f.get("simulation")),
            "motif": r.motif, "lance_par": u.nom if u else None, "lance_par_ia": r.plan.get("lance_par_ia", bool(u and u.automate)), "cree_le": r.cree_le.isoformat(), "termine_le": r.termine_le.isoformat() if r.termine_le else None, "case_revision": r.case_revision,
            "taches": etats, "propositions": props, "accord_requis": bool(f.get("distant")) and (r.etat == "planifie" and not r.plan.get("accord") or bool(attend)), "etape": etape,
            "budget": {"appels": r.budget_appels, "appels_engages": r.appels_reserves, "jetons": r.budget_jetons, "jetons_engages": r.jetons_reserves}}


def _vue_tache(ctx: Ctx, t: Tache, masques: set[str], props_cachees: set[str], codes: dict) -> dict:
    lot = [x for x in t.lot if (x.get("source") or x.get("objet")) not in masques]
    cache = len(lot) != len(t.lot) or t.parametres.get("source") in masques or t.parametres.get("fiche") in masques
    debut, fin = t.demarre_le, t.termine_le
    return {"code": t.code, "genre": t.genre, "role": t.role, "libelle": t.genre if cache else t.parametres.get("libelle", ""), "etat": t.etat,
            "motif": "Une partie de cette tâche ne vous est pas accessible." if cache and t.motif else t.motif, "branche": t.branche, "operations": t.operations, "lot": lot, "lot_masque": cache,
            "parents": [{"tache": codes[p], "obligatoire": o} for p, o in ctx.db.execute(select(TacheDependance.parent_id, TacheDependance.obligatoire).where(TacheDependance.tache_id == t.id))],
            "tentative": t.tentative, "tentatives_max": t.tentatives_max, "travailleur": t.travailleur if t.etat == "actif" else None,
            "debut": debut.isoformat() if debut else None, "fin": fin.isoformat() if fin else None, "attente_s": round((debut - t.cree_le).total_seconds(), 3) if debut else None,
            "appels_max": t.appels_max, "jetons_max": t.jetons_max, "consommation": (t.resultat or {}).get("consommation"),
            "propositions": [c for c in ctx.db.scalars(select(Proposition.code).where(Proposition.tache_id == t.id).order_by(Proposition.rang)) if c not in props_cachees]}


MOTIF_MASQUE = "Motif non accessible : il porte sur un élément que vous ne pouvez pas voir."   # la phrase de cadre.etats


def _filtrer_plan(ctx: Ctx, plan: dict, caches: set[str]) -> None:
    """Le plan a été écrit avec les droits de qui l'a lancé, à ce moment-là. Ses motifs sont relus avec ceux du lecteur, comme sur /operations."""
    etats = cadre.etats(ctx)
    faites = []
    for x in plan.get("deja_faites") or []:
        cache = depot.nomme_masque(x["motif"], caches) or etats.get(x["operation"], {}).get("motif") == MOTIF_MASQUE
        faites.append({**x, "motif": MOTIF_MASQUE} if cache else x)
    plan["deja_faites"] = faites
    if depot.nomme_masque(plan.get("suivant"), caches):
        plan["suivant"] = None
    if laisses := plan.get("laisses_de_cote"):
        # Les codes viennent des droits de qui a lancé. Un lecteur qui en a moins n'apprend que les siens.
        etroit = any(c in caches for x in laisses for c in partage.codes_de(x["codes"])) if caches else False
        if etroit:
            plan["laisses_de_cote"], plan["avertissements"] = [], [a for a in plan["avertissements"] if not a.startswith("Trop d'éléments")]
    plan["refus_envoi"] = [x for x in plan.get("refus_envoi") or [] if not depot.nomme_masque(x, caches)]


def _detail(ctx: Ctx, r: Execution) -> Detail:
    ctx.db.flush()
    ctx.db.refresh(r)
    masques, props = _caches(ctx), revue.caches(ctx)
    ts = file.taches(ctx.db, r.id)
    codes = {t.id: t.code for t in ts}
    plan = {k: v for k, v in r.plan.items() if k not in ("perimetre", "options")}
    plan["perimetre"] = {"sources": [s for s in r.plan["perimetre"]["sources"] if s not in masques]}
    _filtrer_plan(ctx, plan, masques | props)
    return Detail(**_resume(ctx, r, props), plan=plan, liste=[_vue_tache(ctx, t, masques, props, codes) for t in ts],
                  travailleurs_actifs=sorted({t.travailleur for t in ts if t.etat == "actif"}),
                  dernier_evenement=ctx.db.scalar(select(func.max(Evenement.id)).where(Evenement.run_id == r.id)) or 0)


@router.post("/cases/{case}/runs", status_code=201)
def creer_run(o: Lancer, ctx: Lancement, cle: Cle) -> Detail:
    def action():
        r = lancer(ctx, Options(**o.model_dump(exclude={"empreinte", "demarrer"})), o.empreinte, demarrer=o.demarrer)
        r.plan = {**r.plan, "lance_par_ia": ctx.automate}   # au moment du lancement : le compte peut changer de main ensuite
        return _detail(ctx, r).model_dump(mode="json")
    return Detail(**idempotent(ctx, "runs", cle, action))


@router.get("/cases/{case}/runs")
def lister_runs(ctx: Lecture, limite: Annotated[int, Query(ge=1, le=200)] = 50, depuis: Annotated[int, Query(ge=0)] = 0) -> list[Resume]:
    caches = revue.caches(ctx)
    q = select(Execution).where(Execution.case_id == ctx.case.id).order_by(Execution.cree_le.desc()).offset(depuis).limit(limite)
    return [Resume(**_resume(ctx, r, caches)) for r in ctx.db.scalars(q)]


@router.get("/cases/{case}/runs/{run}")
def lire_run(run: str, ctx: Lecture) -> Detail:
    return _detail(ctx, _run(ctx, run))


class Portee(Corps):
    branche: str | None = Field(None, description="Vide : toute l'exécution")


def _geste(ctx: Ctx, run: str, f, **kw) -> Detail:
    r = file.verrouiller_run(ctx.db, _run(ctx, run).id)
    f(ctx.db, r, **kw)
    depot.auditer(ctx.db, f"execution_{f.__name__}", user=ctx.user, case=ctx.case, objet=run, correlation=ctx.correlation)
    return _detail(ctx, r)


@router.post("/cases/{case}/runs/{run}/start")
def demarrer(run: str, ctx: Lancement) -> Detail:
    r = _run(ctx, run)
    if (r.plan.get("fournisseur") or {}).get("distant") and not r.plan.get("accord"):
        raise Interdit("Un envoi distant exige d'abord la lecture de l'aperçu et l'accord.")
    return _geste(ctx, run, file.demarrer)


@router.post("/cases/{case}/runs/{run}/cancel")
def annuler(run: str, p: Portee, ctx: Lancement) -> Detail:
    return _geste(ctx, run, file.annuler, branche=p.branche)


@router.post("/cases/{case}/runs/{run}/pause")
def suspendre(run: str, p: Portee, ctx: Lancement) -> Detail:
    return _geste(ctx, run, file.suspendre, branche=p.branche)


@router.post("/cases/{case}/runs/{run}/resume")
def reprendre(run: str, p: Portee, ctx: Lancement) -> Detail:
    return _geste(ctx, run, file.reprendre, branche=p.branche)


class NouveauBudget(Corps):
    appels: int | None = Field(None, ge=0)
    jetons: int | None = Field(None, ge=0)


@router.post("/cases/{case}/runs/{run}/budget")
def budget(run: str, b: NouveauBudget, ctx: Lancement) -> Detail:
    """Change les plafonds, puis relance les tâches arrêtées faute de budget."""
    r = file.verrouiller_run(ctx.db, _run(ctx, run).id)
    r.budget_appels = b.appels if b.appels is not None else r.budget_appels
    r.budget_jetons = b.jetons if b.jetons is not None else r.budget_jetons
    for t in file.taches(ctx.db, r.id):
        if t.etat == "attente_entree" and t.motif.startswith("Budget"):
            file.reprendre(ctx.db, r, tache=t.code)
    return _detail(ctx, r)


@router.get("/cases/{case}/runs/{run}/envoi")
def apercu_envoi(run: str, ctx: Lancement) -> dict:
    """Ce qui partirait vers un fournisseur distant, requête par requête, avec les refus éventuels."""
    return envoi.apercu(ctx, _run(ctx, run))


class Accord(Corps):
    empreinte: str
    etude: bool = Field(False, title="Pour toute l'étude", description="Couvre les étapes suivantes, sur les mêmes pièces et ce que les agents en tirent")


@router.post("/cases/{case}/runs/{run}/accord")
def accorder(run: str, a: Accord, ctx: Export) -> Detail:
    """Accord explicite sur l'aperçu lu, puis départ. Réservé à qui peut exporter."""
    r = file.verrouiller_run(ctx.db, _run(ctx, run).id)
    attendent = [t.code for t in file.taches(ctx.db, r.id) if t.etat == "attente_entree" and t.parametres.get("distant")]
    envoi.accorder(ctx, r, a.empreinte, etude=a.etude)
    if r.etat == "planifie":
        file.demarrer(ctx.db, r)
    elif r.etat != "pause":
        for code in attendent:
            file.reprendre(ctx.db, r, tache=code)
    return _detail(ctx, r)


# --- Tâches ----------------------------------------------------------------------------------------

@router.get("/cases/{case}/runs/{run}/tasks/{task}")
def lire_tache(run: str, task: str, ctx: Lecture) -> TacheDetail:
    """Détail d'une tâche. Les accès fournis sont réservés aux rôles qui lancent ou relisent."""
    r = _run(ctx, run)
    t = _tache(ctx, r, task)
    masques, permis = _caches(ctx), droits.PERMISSIONS[ctx.role]
    v = _vue_tache(ctx, t, masques, revue.caches(ctx), {x.id: x.code for x in file.taches(ctx.db, r.id)})
    tentatives = [{"numero": x.numero, "issue": x.issue, "erreur": None if v["lot_masque"] else x.erreur, "fournisseur": x.fournisseur, "modele": x.modele, "version_role": x.version_role,
                   "jetons_entree": x.jetons_entree, "jetons_sortie": x.jetons_sortie, "debut": x.debut.isoformat(), "fin": x.fin.isoformat() if x.fin else None}
                  for x in ctx.db.scalars(select(Tentative).where(Tentative.tache_id == t.id).order_by(Tentative.numero))]
    acces = []
    if not v["lot_masque"] and permis & {droits.LANCER, droits.REVOIR}:
        acces = [{"tentative": m.tentative, "empreinte": m.empreinte, "le": m.cree_le.isoformat(), "fragments": m.fragments, "requete": m.requete if droits.REVOIR in permis else None}
                 for m in ctx.db.scalars(select(Manifeste).where(Manifeste.tache_id == t.id).order_by(Manifeste.tentative))]
    return TacheDetail(**v, resultat=None if v["lot_masque"] else t.resultat, tentatives=tentatives, acces=acces)


class GesteTache(Corps):
    motif: str = ""


@router.post("/cases/{case}/runs/{run}/tasks/{task}/cancel")
def annuler_tache(run: str, task: str, g: GesteTache, ctx: Lancement) -> Detail:
    return _geste(ctx, run, file.annuler, tache=task, motif=g.motif or "Annulée à la demande.")


@router.post("/cases/{case}/runs/{run}/tasks/{task}/pause")
def suspendre_tache(run: str, task: str, g: GesteTache, ctx: Lancement) -> Detail:
    return _geste(ctx, run, file.suspendre, tache=task)


@router.post("/cases/{case}/runs/{run}/tasks/{task}/resume")
def reprendre_tache(run: str, task: str, g: GesteTache, ctx: Lancement) -> Detail:
    return _geste(ctx, run, file.reprendre, tache=task)


class Cloture(Corps):
    motif: str = Field(min_length=3, description="Ce qui a été fait à la main")


@router.post("/cases/{case}/runs/{run}/tasks/{task}/close")
def clore_tache(run: str, task: str, c: Cloture, ctx: Ecriture) -> Detail:
    return _geste(ctx, run, file.clore_a_la_main, tache=task, motif=c.motif)


class Rapprochement(Corps):
    decision: Literal["relancer", "abandonner"]
    appels: int | None = Field(None, ge=0, description="Consommation relevée chez le fournisseur, si connue")
    jetons_entree: int = Field(0, ge=0)
    jetons_sortie: int = Field(0, ge=0)


@router.post("/cases/{case}/runs/{run}/tasks/{task}/reconcile")
def rapprocher_tache(run: str, task: str, d: Rapprochement, ctx: Lancement) -> Detail:
    u = file.Usage(d.appels, d.jetons_entree, d.jetons_sortie) if d.appels is not None else None
    return _geste(ctx, run, file.regler_rapprochement, tache=task, decision=d.decision, usage=u)


# --- Propositions ----------------------------------------------------------------------------------

@router.get("/cases/{case}/proposals")
def lister_propositions(ctx: Lecture, etat: str | None = None, run: str | None = None, operation: str | None = None, role: str | None = None,
                        depuis: Annotated[int, Query(ge=0)] = 0, limite: Annotated[int, Query(ge=1, le=500)] = 100) -> Propositions:
    q = select(Proposition).where(Proposition.case_id == ctx.case.id)
    for colonne, v in ((Proposition.etat, etat), (Proposition.operation, operation), (Proposition.role, role)):
        if v:
            q = q.where(colonne == v)
    if run:
        q = q.join(Tache, Tache.id == Proposition.tache_id).where(Tache.run_id == _run(ctx, run).id)
    if caches := revue.caches(ctx):
        q = q.where(Proposition.code.not_in(caches))
    ps = list(ctx.db.scalars(q.order_by(func.length(Proposition.code), Proposition.code).offset(depuis).limit(limite)))
    return Propositions(total=ctx.db.scalar(select(func.count()).select_from(q.subquery())), elements=[PropositionVue(**x) for x in revue.presenter_lot(ctx, ps)])


@router.get("/cases/{case}/proposals/groupes")
def lister_groupes(ctx: Lecture, etat: str = "a_examiner", run: str | None = None, role: str | None = None, rubrique: Rubrique | None = None, autour: str | None = None,
                   depuis: Annotated[int, Query(ge=0)] = 0, limite: Annotated[int, Query(ge=1, le=100)] = 20) -> FileRelecture:
    """File de relecture : une fiche par groupe, avec les passages cités. `etat=tous` : quel que soit l'état. `autour` : la page qui contient cette proposition."""
    return FileRelecture(**examen.page(ctx, etat=None if etat == "tous" else etat, run_id=_run(ctx, run).id if run else None, role=role, rubrique=rubrique, autour=autour, depuis=depuis, limite=limite))


@router.get("/cases/{case}/provisoires/{code}")
def lire_provisoire(code: str, ctx: Lecture) -> OrigineProvisoire:
    """D'où vient un élément provisoire (H5001) : la proposition qui le créerait."""
    return OrigineProvisoire(**examen.origine(ctx, code))


class Acceptation(Corps):
    codes: list[str] = Field(min_length=1, max_length=examen.GROUPE_MAX, title="Relevés à accepter")


class Acceptee(BaseModel):
    proposition: str
    fiche: str
    alertes: list[str]


class NonAcceptee(BaseModel):
    proposition: str
    motif: str


class Acceptations(BaseModel):
    acceptees: list[Acceptee]
    non_acceptees: list[NonAcceptee]


@router.post("/cases/{case}/proposals/acceptation")
def accepter_releves(a: Acceptation, ctx: Revue, cle: Cle) -> Acceptations:
    """Accepte d'un geste des relevés simples. Le groupe est refusé s'il contient autre chose. Chaque proposition garde sa propre décision."""
    return Acceptations(**idempotent(ctx, "revue-groupe", cle, lambda: examen.accepter(ctx, a.codes)))


@router.get("/cases/{case}/proposals/{proposal}")
def lire_proposition(proposal: str, ctx: Lecture) -> PropositionVue:
    return PropositionVue(**revue.presenter(ctx, revue.lire(ctx, proposal), detail=True))


class DecisionRevue(Corps):
    decision: Literal["approuver", "rejeter", "corriger", "garder_desaccord"]
    motif: str = Field("", max_length=2000)
    entree: dict | None = Field(None, description="Entrée corrigée de l'opération, pour « corriger »")
    avec: str | None = Field(None, description="Autre proposition, pour « garder_desaccord »")


@router.post("/cases/{case}/proposals/{proposal}/review")
def revoir(proposal: str, d: DecisionRevue, ctx: Revue, cle: Cle) -> RevueFaite:
    """Approuver exécute l'opération et rend la fiche produite. Aucune approbation n'est automatique."""
    def action():
        try:
            return json.loads(json.dumps(revue.revoir(ctx, proposal, d.decision, d.motif, d.entree, d.avec), default=str))
        except EnAttente:
            ctx.db.commit()
            raise
    return RevueFaite(**idempotent(ctx, f"revue:{proposal}", cle, action))


# --- Aperçu de contexte, concordance, comparaison entre dossiers -----------------------------------

class DemandeApercu(Corps):
    sources: list[str] = Field(min_length=1, max_length=100)
    reperes: dict[str, list[str]] = {}
    role: str = "R03"
    operations: list[str] = []
    destination: Literal["simule", "local", "anthropic", "claude_code"] = "local"
    question: str | None = None


@router.post("/cases/{case}/apercu-contexte")
def apercu_contexte(d: DemandeApercu, ctx: Lecture) -> dict:
    """Exactement ce que recevrait un agent, avec les substitutions et les masquages, sans rien lancer."""
    return concordance.apercu(ctx, d.sources, d.reperes, d.role, d.operations, d.destination, d.question)


class Correspondance(Corps):
    code: str = Field(pattern=r"^[A-Z]{1,5}-\d{1,4}$", description="Code de substitution, par exemple P-01")
    valeur: str = Field(min_length=2, max_length=300)


@router.get("/cases/{case}/correspondances")
def lire_correspondances(ctx: Decision) -> list[dict]:
    """Concordance réelle. Responsable seulement, chaque lecture est consignée, rien ne part dans un export."""
    return concordance.lire(ctx)


@router.put("/cases/{case}/correspondances")
def ecrire_correspondance(c: Correspondance, ctx: Decision) -> dict:
    return concordance.ecrire(ctx, c.code, c.valeur)


@router.delete("/cases/{case}/correspondances/{code}")
def retirer_correspondance(code: str, ctx: Decision) -> dict:
    return concordance.retirer(ctx, code)


class NouvelleAutorisation(Corps):
    destinataire: str = Field(description="Code du dossier qui pourra comparer, par exemple DOS-0002")
    refs: list[str] = Field(min_length=1, max_length=50, title="Extraits autorisés")
    motif: str = Field(min_length=3, max_length=1000)


@router.get("/cases/{case}/autorisations-comparaison")
def lister_autorisations(ctx: Lecture) -> dict:
    """Extraits que ce dossier prête, et extraits que d'autres dossiers lui prêtent."""
    return comparaison.lister(ctx)


@router.post("/cases/{case}/autorisations-comparaison", status_code=201)
def autoriser(a: NouvelleAutorisation, ctx: Decision) -> dict:
    return comparaison.autoriser(ctx, a.destinataire, a.refs, a.motif)


@router.post("/cases/{case}/autorisations-comparaison/{code}/retrait")
def retirer_autorisation(code: str, g: Cloture, ctx: Decision) -> dict:
    return comparaison.retirer(ctx, code, g.motif)


@router.get("/cases/{case}/fiches/{code}/extraits-compares")
def extraits_compares(code: str, ctx: Lecture) -> dict:
    """Textes des extraits d'une fiche M44, relus maintenant sous les autorisations du moment."""
    return comparaison.extraits_de_fiche(ctx, code)


# --- Flux ------------------------------------------------------------------------------------------

_ECRIVAINS = text("""select count(*) from pg_locks where locktype = 'relation' and relation = 'evenements'::regclass and mode = 'RowExclusiveLock' and granted
                     and database = (select oid from pg_database where datname = current_database())""")
_ANCIENS = text("age(evenements.xmin) > age(pg_snapshot_xmin(pg_current_snapshot())::xid)")


def _lire_flux(case: str, run: str | None, jeton: str | None, apres: int) -> tuple[list[str], int]:
    """Un pas du flux, dans sa propre transaction. Session, droits et masquages sont relus à chaque pas.

    Un numéro plus petit ne doit pas apparaître après coup. Les événements d'une exécution sont écrits sous son verrou, donc dans l'ordre.
    Pour le dossier entier : on relève le dernier numéro visible, on vérifie que plus personne n'écrit, puis on relit jusqu'à ce numéro.
    S'il reste un écrivain, seuls passent les événements plus anciens que toute transaction ouverte.
    """
    with transaction() as db:
        u, _ = comptes.session(db, jeton)
        ctx = domaine.ouvrir(db, case, u, droits.LIRE)
        q = select(Evenement).where(Evenement.case_id == ctx.case.id, Evenement.id > apres)
        if run is not None:
            q = q.where(Evenement.run_id == _run(ctx, run).id)
        else:
            dernier = db.scalar(select(func.max(Evenement.id)).where(Evenement.case_id == ctx.case.id, Evenement.id > apres))
            if dernier is None:
                return [], apres
            q = q.where(Evenement.id <= dernier, *([_ANCIENS] if db.scalar(_ECRIVAINS) else []))
        es = list(db.scalars(q.order_by(Evenement.id).limit(200)))
        if not es:
            return [], apres
        caches = depot.codes_masques(ctx) | revue.caches(ctx)
        res = []
        for e in es:
            if (v := presenter_evenement(e, caches)) is not None:
                res.append(f"id: {e.id}\nevent: {e.type}\ndata: {json.dumps(v, ensure_ascii=False)}\n\n")
        return res, es[-1].id


def _flux(request: Request, case: str, run: str | None, apres: int, une_fois: bool) -> StreamingResponse:
    jeton, r = request.cookies.get(COOKIE), Reglages()
    _lire_flux(case, run, jeton, 2**62)   # refus immédiat, avec un vrai code HTTP, avant d'ouvrir le flux

    async def generer():
        curseur, fin, silence = apres, time.monotonic() + r.flux_duree_s, time.monotonic()
        yield "retry: 1000\n\n"
        while True:
            try:
                blocs, curseur = await run_in_threadpool(_lire_flux, case, run, jeton, curseur)
            except ErreurMetier as e:
                yield f"event: acces_retire\ndata: {json.dumps({'code': e.code, 'message': 'Accès retiré ou session terminée.'}, ensure_ascii=False)}\n\n"
                return
            for b in blocs:
                yield b
            if blocs:
                silence = time.monotonic()
                continue
            if une_fois or time.monotonic() > fin:
                return
            if time.monotonic() - silence > 15:
                silence = time.monotonic()
                yield ": toujours là\n\n"
            await asyncio.sleep(r.flux_pause_s)
    return StreamingResponse(generer(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})


Curseur = Annotated[int | None, Header(alias="Last-Event-ID", ge=0)]


@router.get("/cases/{case}/flux", response_class=StreamingResponse)
def flux(case: str, request: Request, last_event_id: Curseur = None, apres: Annotated[int, Query(ge=0)] = 0, une_fois: bool = False):
    """Événements du dossier. Reprise par Last-Event-ID ou `apres`. `une_fois` rend l'arriéré puis ferme."""
    return _flux(request, case, None, last_event_id if last_event_id is not None else apres, une_fois)


@router.get("/cases/{case}/runs/{run}/events", response_class=StreamingResponse)
def evenements_run(case: str, run: str, request: Request, last_event_id: Curseur = None, apres: Annotated[int, Query(ge=0)] = 0, une_fois: bool = False):
    return _flux(request, case, run, last_event_id if last_event_id is not None else apres, une_fois)
