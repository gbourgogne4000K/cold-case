"""Une commande métier devient un graphe de tâches prévisualisable, puis lancé. Le même calcul sert aux deux : rien n'est lancé qui n'ait été montré."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from backend.documents.ocr import en_attente
from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, ErreurMetier, Invalide
from backend.jobs import file
from backend.modules import cadre
from backend.storage import depot
from backend.storage.models import (
    Execution,
    Proposition,
    Source,
    Tache,
    TacheDependance,
    Unite,
)

from . import (
    besoins,
    contexte,
    couverture_lignes,
    envoi,
    images,
    partage,
    provisoire,
)
from .fournisseurs import LISENT_LES_IMAGES, SANS_IMAGE, lister, reglage
from .roles import VERSION, proposable, registre, role_du_module


TRANSVERSALES = ("X01", "X02", "X07")   # ajoutées à une étude enchaînée


def _m(a: int, b: int) -> list[str]:
    return [f"M{i:02d}" for i in range(a, b + 1)]


COMMANDES: dict[str, tuple[str, list[str]]] = {
    "/OUVRIR": ("Cadrer, inventorier et préparer les premiers lots", _m(1, 5)),
    "/LOT": ("Lire un lot précis, de l'inventaire au dernier contact", _m(5, 12)),
    "/EXPLORER": ("Premier cycle : question, lectures distinctes, branches, objection, test, reprise",
                  ["M01", "M05", "M07", "M08", "M09", "M17", "M20", "M37", "M39", "M41", "M43", "M45", "M50", "M52"]),
    "/AUDIT_COMPLET": ("Passer les 52 modules en revue", _m(1, 52)),
    "/CONFRONTER": ("Origines, assertions, entretiens et écarts", ["M08", "M09", *_m(13, 16)]),
    "/HORLOGES": ("Recalage, propagation et seuil critique", _m(17, 20)),
    "/RECONSTITUER": ("Parcours, états et perception", [*_m(17, 26), "M38"]),
    "/TRACES": ("Traces techniques et matérielles", [*_m(25, 28), *_m(33, 36)]),
    "/ECRIT": ("Textes, corpus, fréquences et disponibilité", _m(29, 32)),
    "/HYPOTHESES": ("Scénarios, prédictions et matrice", _m(37, 40)),
    "/CONTRE": ("Rivale, retrait des appuis, lecture distincte, biais", _m(41, 44)),
    "/PISTES": ("Priorités et brouillons non envoyés", _m(45, 48)),
    "/NOUVEAU": ("Intégrer une nouveauté et recalculer ce qu'elle touche", ["M49"]),
    "/BILAN": ("Constats, prochaine vérification, attribution et reprise", _m(50, 52)),
    "/SUIVANT": ("Aller au premier point ouvert", []),
}
# Gestes de la palette qui ne lancent aucun agent : l'interface ouvre l'action correspondante.
DIRECTES = {"/GELER": "POST /cases/{case}/tests/{test}/freeze, après décision du responsable", "/REGISTRE": "Écran des rapports et exports",
            "/REPRISE": "Dernier état enregistré du dossier, puis /SUIVANT", "/MODULE": "Écran du module Mnn"}
# Suites utiles, toutes facultatives : une branche muette ne bloque pas les autres.
APRES = {"R07": ("R06",), "R11": ("rapprochement", "R04", "R05", "R06"), "R13": ("R11",), "R12": ("R11",), "R16": ("R11", "R12", "R13", "rapprochement")}
NIVEAUX = [("R01", "R02", "R03", "R14", "R04", "R05", "R06", "R08", "R09", "R10", "R15"), ("R07",), ("R11",), ("R12", "R13"), ("R16",)]


class Options(BaseModel):
    """Périmètre et réglages d'un plan. Sans pièce nommée, le lot est l'ensemble des pièces visibles au moment du plan."""
    model_config = ConfigDict(extra="forbid")
    commande: str = Field(description="Commande de la palette, par exemple /LOT")
    sources: list[str] = Field([], max_length=500, title="Pièces du lot")
    reperes: dict[str, list[str]] = Field({}, title="Passages retenus par pièce", description="Vide : la pièce entière")
    images: list[str] = Field([], max_length=images.PAR_PLAN, title="Images jointes", description="Images préparées, nommées une par une. Aucune ne part d'office")
    fournisseur: Literal["simule", "local", "anthropic", "claude_code"] | None = Field(None, title="Fournisseur", description="Vide : travail manuel et calculs du serveur")
    question: str | None = Field(None, max_length=2000, title="Question d'analyse", description="Jamais transmise aux lectures cloisonnées")
    question_lecture: str | None = Field(None, max_length=1000, title="Question neutre des lectures", description="Transmise telle quelle aux deux lecteurs")
    branche: str = Field("base", pattern=r"^[a-zA-Z0-9_-]{1,60}$")
    modules: list[str] | None = Field(None, max_length=52, title="Restreindre aux modules")
    roles: list[str] | None = Field(None, max_length=16, title="Restreindre aux rôles")
    refaire: bool = Field(False, title="Reprendre aussi les opérations déjà réalisées")
    nouvelle_lecture: bool = Field(False, title="Nouvelle lecture volontaire", description="Sinon, une tâche identique déjà faite est réemployée")
    pieces_par_tache: int = Field(8, ge=1, le=50)
    concurrence: int = Field(2, ge=1, le=16)
    budget_appels: int | None = Field(None, ge=0)
    budget_jetons: int | None = Field(None, ge=0)
    sortie_max: int = Field(4000, ge=200, le=64000, title="Jetons de sortie par appel")
    delai_s: int = Field(120, ge=1, le=3600)
    jamais_citees: bool = Field(False, title="Relire seulement les lignes jamais citées", description="Lignes remises à un agent, ou jamais lues, dont aucun relevé ne parle")
    enchainer: bool = Field(False, title="Enchaîner les étapes", description="Chaque étape part des résultats de la précédente, encore non relus et signalés comme tels")
    simulation: dict | None = Field(None, description="Injections d'essai du fournisseur simulé, dossiers fictifs seulement")


@dataclass
class TachePrevue:
    code: str
    genre: str
    role: str | None
    categorie: str
    operations: list[str]
    lot: list[dict]
    parametres: dict = field(default_factory=dict)
    parents: list[tuple[str, bool]] = field(default_factory=list)
    branche: str = "base"
    priorite: int = 100
    appels_max: int = 0
    jetons_max: int = 0
    libelle: str = ""
    cle: str = ""
    deja: str | None = None


LECTURE_MAX = 60_000   # caractères lus par une tâche de lecture cloisonnée : au-delà, la réponse risque d'être tronquée


def _suivant(ctx: Ctx) -> dict | None:
    """Premier point ouvert : proposition à examiner, élément à réexaminer, puis opération dans l'ordre de la méthode."""
    from .revue import caches
    masquees = caches(ctx)
    for p in ctx.db.scalars(select(Proposition).where(Proposition.case_id == ctx.case.id, Proposition.etat == "a_examiner").order_by(func.length(Proposition.code), Proposition.code)):
        if p.code not in masquees:
            return {"type": "proposition", "ref": p.code, "operation": p.operation, "module": p.operation[:3], "motif": "Une proposition attend votre décision."}
    etats = cadre.etats(ctx)
    for voulu, motif in (("a_reexaminer", "Une entrée a changé."), ("en_attente", "Une entrée ou une décision manque."), ("partielle", "Le résultat est incomplet."), ("a_traiter", "")):
        for o in etats.values():
            if o["etat"] == voulu and o["disponible"]:
                return {"type": "operation", "ref": o["operation"], "operation": o["operation"], "module": o["module"], "motif": o["motif"] or motif or "Opération à traiter."}
    return None


def _lot_sources(ctx: Ctx, o: Options) -> tuple[list[dict], list[Source]]:
    if o.sources:
        ss = [depot.source(ctx, c) for c in dict.fromkeys(o.sources)]
    else:
        ss = list(ctx.db.scalars(select(Source).where(Source.id.in_(depot.sources_visibles(ctx))).order_by(Source.code)))
    if hors := set(o.reperes) - {s.code for s in ss}:
        raise Invalide("Des passages visent une pièce hors du lot.", pieces=sorted(hors))
    if not o.sources:   # une image préparée n'entre dans un lot que si on la nomme
        remplacees = images.remplacees(ctx, o.images)
        ss = [s for s in ss if ("preparation" not in s.meta or s.code in o.images) and s.code not in remplacees]
    jointes = {c: images.nommer(ctx, c) for c in dict.fromkeys(o.images)}
    ss += [depot.source(ctx, c) for c in jointes if c not in {s.code for s in ss}]
    return [{"source": s.code, "rev": s.transcription_rev, "reperes": o.reperes.get(s.code), **({"image": jointes[s.code]} if s.code in jointes else {})} for s in ss], ss


def _estimer(ctx: Ctx, t: TachePrevue, o: Options) -> None:
    """Réservation prudente : un jeton pour trois caractères, plus la sortie, pour chaque appel permis."""
    ids = [x["source"] for x in t.lot if "source" in x]
    n = ctx.db.scalar(select(func.coalesce(func.sum(func.length(Unite.texte)), 0)).join(Source, (Source.id == Unite.source_id) & (Source.transcription_rev == Unite.transcription_rev))
                      .where(Source.case_id == ctx.case.id, Source.code.in_(ids))) if ids else 0
    n += sum(len(json.dumps(cadre.OPERATIONS[x].entree.model_json_schema())) for x in t.operations) + 1200 * sum("objet" in x for x in t.lot) + 6000
    n += 3 * images.JETONS * len(images.du_lot(t.lot))
    t.appels_max = 2 if t.parametres["fournisseur"] == "simule" else 6
    if t.parametres.get("simulation", {}).get("outils"):
        t.appels_max += 1
    t.jetons_max = t.appels_max * (n // 3 + o.sortie_max)


def _laisses(agents: list[TachePrevue]) -> list[dict]:
    return [{"tache": t.code, "role": t.role, "categorie": c, "nombre": len(x), "codes": partage.plages(x)} for t in agents for c, x in t.parametres.get("absents", {}).get("omis", {}).items()]


def _ajuster(o: Options) -> Options:
    """Claude Code rend sa réponse d'un bloc, réflexion comprise : il lui faut plus de temps et de place qu'un appel suivi au fil de l'eau."""
    if o.fournisseur != "claude_code":
        return o
    return o.model_copy(update={"delai_s": max(o.delai_s, 900), "sortie_max": max(o.sortie_max, 16000)})


def planifier(ctx: Ctx, o: Options) -> dict:
    """Plan complet et son empreinte. Aucune écriture."""
    o = _ajuster(o)
    ctx.exiger(droits.LANCER)
    commande = o.commande.strip().upper()
    if commande not in COMMANDES:
        if commande.split()[0] in DIRECTES:
            raise Invalide(f"{commande.split()[0]} n'est pas un plan d'agents.", action=DIRECTES[commande.split()[0]])
        raise Invalide("Commande inconnue.", admises=sorted([*COMMANDES, *DIRECTES]))
    libelle, modules = COMMANDES[commande]
    suivant = _suivant(ctx) if commande == "/SUIVANT" else None
    if suivant and suivant["type"] == "operation":
        modules = [suivant["module"]]
    if o.enchainer and "M37" in modules and "M51" in modules:   # une étude entière regarde toute l'affaire avant de bâtir des explications
        modules = [*modules, *TRANSVERSALES]
    if o.modules is not None:
        modules = [*modules, *(m for m in o.modules if m[0] == "X" and m not in modules)]   # une extension se demande par son nom, avec n'importe quelle commande
        if inconnus := set(o.modules) - set(cadre.catalogue()) - set(cadre.extensions()):
            raise Invalide("Modules inconnus.", modules=sorted(inconnus))
        modules = [m for m in modules if m in o.modules]
    if o.simulation is not None:
        from .fournisseurs.simule import Injection
        if o.fournisseur != "simule":
            raise Invalide("Les injections d'essai ne concernent que le fournisseur simulé.")
        try:
            Injection.model_validate(o.simulation)
        except ValueError:
            raise Invalide("Injection d'essai invalide.") from None
    if o.jamais_citees:
        reste = {x["source"]: x["jamais_citees"] for x in couverture_lignes.relever(ctx, o.sources or None) if x["jamais_citees"]}
        if not reste:
            raise Invalide("Toutes les lignes ont déjà été citées au moins une fois.")
        o = o.model_copy(update={"sources": list(reste), "reperes": {**reste, **{k: [r for r in v if r in reste.get(k, [])] for k, v in o.reperes.items() if k in reste}}, "refaire": True, "nouvelle_lecture": True})
    lot, sources = _lot_sources(ctx, o)
    modules = [m for m in modules if cadre.extension_active(ctx, m)]
    etats, operations, ecartees = {**cadre.etats(ctx), **cadre.etats(ctx, annexe=True)}, {}, {"indisponibles": [], "deja_faites": [], "decisions_humaines": []}
    for m in modules:
        for op in (x["id"] for x in cadre.definition(m)["operations"]):
            e = etats[op]
            if not e["disponible"]:
                ecartees["indisponibles"].append(op)
            elif not proposable(op):
                ecartees["decisions_humaines"].append(op)
            elif e["etat"] in ("realisee", "sans_objet") and not o.refaire and m not in ("M08", "M09", "M43"):   # ces trois-là se refont à chaque lot
                ecartees["deja_faites"].append({"operation": op, "etat": e["etat"], "motif": e["motif"] or "Déjà réalisée."})
            else:
                operations.setdefault(m, []).append(op)
    sans_objet: list[str] = []
    etapes = _vagues(operations) if o.enchainer else []
    ts = _graphe(ctx, o, commande, etapes[0][1] if etapes else operations, lot, sources, sans_objet, vague=0 if etapes else None)
    if len(etapes) > 1:
        ts.append(_relais(ts, 1, etapes[1][0]))
    fournisseur = _fournisseur(ctx, o, ts)
    for t in ts:
        t.cle = _cle(ctx, t, o)
    if not o.nouvelle_lecture:
        _reemployer(ctx, ts)
    refus = [] if not fournisseur or not fournisseur["distant"] else [{"source": None, "motif": m} for m in envoi.refus_dossier(ctx, fournisseur["nom"])] + envoi.refus_pieces(ctx, [x["source"] for x in lot])
    if fournisseur and fournisseur["distant"]:
        refus += images.refus(ctx, lot)
    agents = [t for t in ts if t.genre == "agent" and not t.deja]
    budget = {"appels": o.budget_appels if o.budget_appels is not None else sum(t.appels_max for t in agents) * 2,
              "jetons": o.budget_jetons if o.budget_jetons is not None else sum(t.jetons_max for t in agents) * 2}
    avert = []
    if not fournisseur and any(t.genre == "agent" for t in ts):
        avert.append("Aucun fournisseur choisi : les lectures attendront un travail manuel. Les calculs du serveur partiront.")
    if o.images and not etapes and not any(images.du_lot(t.lot) for t in ts):
        avert.append("Aucune tâche de ce plan ne regarde les images. Choisissez une commande qui lit les pièces, comme /LOT, ou les photographies, comme /TRACES.")
    if not o.sources and (r := images.remplacees(ctx, o.images)):
        avert.append("Remplacées dans ce lot par leur image préparée : " + ", ".join(f"{a} par {b}" for a, b in r.items()) + ".")
    if not o.images and not o.sources and (n := ctx.db.scalar(select(func.count()).select_from(Source).where(Source.id.in_(depot.sources_visibles(ctx)), Source.meta.has_key("preparation")))):
        avert.append(f"{n} image(s) préparée(s) ne sont pas jointes : elles ne partent que si vous les choisissez une par une.")
    if not lot:
        avert.append("Aucune pièce accessible dans ce lot.")
    if ecartees["indisponibles"]:
        avert.append(f"{len(ecartees['indisponibles'])} opération(s) ne sont pas encore disponibles dans cette installation.")
    if sans_objet:
        avert.append(f"{', '.join(sans_objet)} : ces rapprochements portent sur des éléments du registre, encore vide. Ils seront proposés quand des lectures auront été approuvées.")
    if any(t.appels_max > budget["appels"] or t.jetons_max > budget["jetons"] for t in agents):
        avert.append("Le budget ne couvre pas toutes les tâches : certaines attendront, sans appel.")
    laisses = _laisses(agents)
    if laisses:
        avert.append("Trop d'éléments pour tout transmettre. Laissé de côté : " + " ; ".join(f"{x['tache']} ({x['role']}), {x['nombre']} {x['categorie']} ({', '.join(x['codes'][:3])}{'…' if len(x['codes']) > 3 else ''})" for x in laisses[:8])
                     + (f" ; et {len(laisses) - 8} autre(s) cas." if len(laisses) > 8 else ".") + " La liste complète est dans le plan.")
    plan = {"commande": commande, "libelle": libelle, "case_revision": ctx.case.revision, "suivant": suivant, "modules": modules,
            "perimetre": {"sources": [x["source"] for x in lot], "reperes": {k: v for k, v in o.reperes.items() if v}, **({"images": {x["source"]: x["image"] for x in images.du_lot(lot)}} if o.images else {})},
            "fournisseur": fournisseur, "mode": "manuel" if not fournisseur else "distant" if fournisseur["distant"] else "local",
            "taches": [{"code": t.code, "genre": t.genre, "role": t.role, "libelle": t.libelle, "categorie": t.categorie, "operations": t.operations, "branche": t.branche,
                        "lot": t.lot, "parents": [{"tache": c, "obligatoire": x} for c, x in t.parents], "appels_max": t.appels_max, "jetons_max": t.jetons_max,
                        "deja_faite": t.deja} for t in ts],
            "nombre_taches": len(ts), "operations": sorted({x for t in ts for x in t.operations}), **ecartees,
            "droits": {"lancer": True, "approuver_envoi": droits.EXPORTER in droits.PERMISSIONS[ctx.role], "revoir": droits.REVOIR in droits.PERMISSIONS[ctx.role]},
            "refus_envoi": refus, "cout": _cout(fournisseur, agents), "budget": budget, "concurrence": o.concurrence, "avertissements": avert, "laisses_de_cote": laisses, "attendent_le_registre": sans_objet,
            "vagues": [{"nom": n, "operations": sorted(x for ops in os_.values() for x in ops)} for n, os_ in etapes]}
    plan["empreinte"] = contexte.empreinte([plan, [t.cle for t in ts]])
    plan["_taches"] = ts
    return plan


# Étapes d'une étude enchaînée. Chacune lit ce que les précédentes ont déposé. Une opération va dans la première où ses entrées peuvent exister.
VAGUES: list[tuple[str, tuple[str, ...]]] = [
    ("Lectures", (*_m(1, 9), "M12", "M43")), ("Registre", (*_m(10, 11), *_m(13, 19), *_m(25, 27), *_m(29, 36))), ("Scènes et trajets", tuple(_m(20, 24))),
    ("Couverture", ("X07",)), ("Scénarios", ("M37",)), ("Séquences", ("M28", "M38")), ("Épreuves", (*_m(39, 42), *_m(44, 49), "X01", "X02", "X03", "X04", "X05")), ("Synthèse", (*_m(50, 52),))]
_CROISEMENTS = {"M08": 1, "M09": 1, "M12": 2}   # rapprochements : dès que les familles, puis les événements, existent


def _vagues(operations: dict[str, list[str]]) -> list[tuple[str, dict[str, list[str]]]]:
    res: list[dict[str, list[str]]] = [{} for _ in VAGUES]
    for i, (_, modules) in enumerate(VAGUES):
        for m in modules:
            if ops := operations.get(m):
                r = role_du_module(m)
                apres = set(besoins.croisements(r, ops)) if r.cloisonne and not r.aveugle else set()
                if lus := [o for o in ops if o not in apres]:
                    res[i][m] = lus
                if apres:
                    res[_CROISEMENTS.get(m, i)][m] = [o for o in ops if o in apres]
    return [(VAGUES[i][0], x) for i, x in enumerate(res) if x]


def _relais(ts: list[TachePrevue], rang: int, nom: str, decalage: int = 0) -> TachePrevue:
    """Tâche du serveur qui prépare l'étape suivante quand la précédente est finie, avec ce qui existe réellement à ce moment-là."""
    return TachePrevue(code=f"TA{decalage + len(ts) + 1:03d}", genre="vague", role=None, categorie="cpu", operations=[], lot=[], parametres={"vague": rang}, priorite=90,
                       parents=[(t.code, False) for t in ts], libelle=f"Préparer l'étape suivante : {nom}")


ACCORD = "Accord d'envoi attendu : lisez ce que cette étape ajoute."


def poursuivre(ctx: Ctx, run: Execution, rang: int) -> dict:
    """Écrit les tâches de l'étape `rang`. Une étape vide laisse la place à la suivante. Le registre n'est pas modifié."""
    o = _ajuster(Options.model_validate(run.plan["options"]))
    etats = {**cadre.etats(ctx), **cadre.etats(ctx, annexe=True)}
    lot = [{"source": x, "rev": depot.source(ctx, x).transcription_rev, "reperes": run.plan["perimetre"]["reperes"].get(x),
            **({"image": i} if (i := run.plan["perimetre"].get("images", {}).get(x)) else {})} for x in run.plan["perimetre"]["sources"]]
    sources = [depot.source(ctx, x["source"]) for x in lot]
    vagues = run.plan["vagues"]
    while rang < len(vagues):
        v = vagues[rang]
        ops: dict[str, list[str]] = {}
        for op in v["operations"]:
            if etats[op]["disponible"] and (o.refaire or etats[op]["etat"] not in ("realisee", "sans_objet")):
                ops.setdefault(op[:3], []).append(op)
        decalage = max(int(c[2:]) for c in ctx.db.scalars(select(Tache.code).where(Tache.run_id == run.id)))
        sans_objet: list[str] = []
        ts = _graphe(ctx, o, run.commande, ops, lot, sources, sans_objet, vague=rang, run=run, decalage=decalage)
        if ts:
            break
        rang += 1
    else:
        return {"etape": None, "taches": []}
    _fournisseur(ctx, o, ts)
    for t in ts:
        t.cle = _cle(ctx, t, o)
    if rang + 1 < len(vagues):
        ts.append(_relais(ts, rang + 1, vagues[rang + 1]["nom"], decalage))
    agents = [t for t in ts if t.genre == "agent"]
    if o.budget_appels is None:
        run.budget_appels = (run.budget_appels or 0) + 2 * sum(t.appels_max for t in agents)
    if o.budget_jetons is None:
        run.budget_jetons = (run.budget_jetons or 0) + 2 * sum(t.jetons_max for t in agents)
    run.plan = {**run.plan, "etape": rang, "laisses_de_cote": [*run.plan.get("laisses_de_cote", []), *_laisses(agents)], "attendent_le_registre": sans_objet}
    attend = (run.plan.get("fournisseur") or {}).get("distant") and not all(envoi.accord_etude(run, t.lot) for t in agents)
    _ecrire(ctx, run, ts, o, attente=ACCORD if attend else None)
    return {"etape": vagues[rang]["nom"], "taches": [t.code for t in ts]}


def _sujets(ctx: Ctx, provisoires: list) -> list[dict]:
    """Lignes de la dernière couverture à développer en scénarios, celle de l'étude en cours d'abord."""
    fiches = [v for v in [*depot.lister(ctx, "MOD", module="X07"), *(v for v in provisoires if v.objet.module == "X07")] if "1" in v.donnees["sections"]]
    if not fiches:
        return []
    derniere = max(fiches, key=lambda v: v.revision.cree_le)
    return [x for x in derniere.donnees["sections"]["1"]["sortie"]["lignes"] if x["scenario"] and x["question"]][:SUJETS_MAX]


SUJETS_MAX = 4


def _servies(ctx: Ctx, operations: list[str], sans_objet: list[str], provisoires: list) -> tuple[list[str], list[str]]:
    """(rapprochements à faire, opérations rendues à la lecture). Quand le registre n'a rien à nommer, une opération qui peut s'en passer se fait pendant la
    lecture ; les autres ne pourraient rien rendre : elles ne partent pas, et le plan le dit."""
    gardees, lues = [], []
    for op in sorted(operations):
        cats, _ = besoins.exigences(op)
        if any(depot.lister(ctx, c) for c in cats) or any(v.objet.categorie in cats for v in provisoires):
            gardees.append(op)
        else:
            perdue = any(x[:3] == op[:3] for x in sans_objet)   # sa fiche s'arrête à l'opération précédente
            (sans_objet if perdue or not besoins.facultative(op) else lues).append(op)
    return gardees, lues


def _morceaux(ctx: Ctx, lot: list[dict], pieces: int | None, caracteres: int) -> list[list[dict]]:
    """Découpe avant l'envoi ce qui ferait déborder une réponse. Une pièce trop longue se partage entre plusieurs tâches, par unités entières."""
    res: list[list[dict]] = [[]]
    taille = 0
    for x in lot:
        us = ctx.db.execute(select(Unite.repere, func.length(Unite.texte)).join(Source, Source.id == Unite.source_id).where(
            Source.case_id == ctx.case.id, Source.code == x["source"], Unite.transcription_rev == x["rev"]).order_by(Unite.type, Unite.numero)).all()
        us = [u for u in us if x.get("reperes") is None or u[0] in x["reperes"]]
        n = sum(u[1] for u in us)
        if res[-1] and (taille + n > caracteres or (pieces and len(res[-1]) >= pieces)):
            res.append([])
            taille = 0
        if n <= caracteres:
            res[-1].append(x)
            taille += n
            continue
        part, t = [], 0
        for repere, k in us:
            if part and t + k > caracteres:
                res[-1].append({**x, "reperes": part})
                res.append([])
                part, t = [], 0
            part.append(repere)
            t += k
        res[-1].append({**x, "reperes": part})
        taille = t
    return res


def _graphe(ctx: Ctx, o: Options, commande: str, operations: dict[str, list[str]], lot: list[dict], sources: list[Source], sans_objet: list[str], *, vague: int | None = None, run=None, decalage: int = 0) -> list[TachePrevue]:
    ts: list[TachePrevue] = []
    par_role: dict[str, list[str]] = {}
    for m, ops in operations.items():
        par_role.setdefault(role_du_module(m).id, []).extend(ops)
    if o.roles is not None:
        par_role = {r: x for r, x in par_role.items() if r in o.roles}

    def ajouter(**kw) -> TachePrevue:
        t = TachePrevue(code=f"TA{decalage + len(ts) + 1:03d}", branche=o.branche, **kw)
        ts.append(t)
        return t
    lecteurs_utiles = any(r in par_role for r in registre())
    attente = {s.code: ajouter(genre="extraction", role=None, categorie="extraction", operations=[], lot=[], parametres={"source": s.code}, priorite=50,
                               libelle=f"Lecture automatique de {s.code}") for s in sources if lecteurs_utiles and en_attente(ctx, s)}
    faites: dict[str, list[TachePrevue]] = {}
    # Un rôle cloisonné lit d'abord sans rien savoir. Ce qui nomme un élément du registre vient ensuite, dans une seconde tâche au contexte neuf.
    croises = {r: x for r in par_role if registre()[r].cloisonne and not registre()[r].aveugle and (x := besoins.croisements(registre()[r], par_role[r]))}
    travaux = {r: [x for x in ops if x not in croises.get(r, ())] for r, ops in par_role.items()}
    if vague == 0:   # le registre va se remplir : ces opérations attendent leur étape
        croises = {}
    for r, ops in list(croises.items()):
        gardees, lues = _servies(ctx, ops, sans_objet, provisoire.vues(ctx, run.id) if run else [])
        if run:   # dans une étude, la lecture est passée : ce qui peut se faire sans élément nommé se fait ici, avec les fiches déjà déposées
            gardees, lues = sorted([*gardees, *lues]), []
        travaux[r] = sorted([*travaux[r], *lues])
        croises[r] = gardees
    croises = {r: x for r, x in croises.items() if x}
    etapes = [(r, False) for niveau in NIVEAUX[:1] for r in niveau if travaux.get(r)], [(r, True) for r in croises], *([(r, False) for r in niveau if travaux.get(r)] for niveau in NIVEAUX[1:])
    for rang_etape, etape in enumerate(etapes):
        for r, croise in ((registre()[x], c) for x, c in etape):
            cloisonne, ops_tache = r.cloisonne and not croise, croises[r.id] if croise else travaux[r.id]
            morceaux = _morceaux(ctx, lot, o.pieces_par_tache, LECTURE_MAX) if cloisonne else _morceaux(ctx, lot, None, contexte.CARACTERES_MAX * 9 // 10)
            parents = [(t.code, False) for cle in ((r.id,) if croise else APRES.get(r.id, ())) for t in faites.get(cle, [])]
            for morceau in morceaux:
                c = depot_restreint(ctx, morceau)
                categories, modules = besoins.recus(r, ops_tache)
                provisoires = provisoire.vues(c, run.id) if run and not cloisonne else []
                parties = [partage.Partie()] if cloisonne else partage.repartir(c, categories, modules, provisoires=provisoires)
                variantes = [(f" • partie {i} sur {len(parties)}" if len(parties) > 1 else "", {}, p) for i, p in enumerate(parties, 1)]
                hs = [v for v in [*depot.lister(c, "H"), *(x for x in provisoires if x.objet.categorie == "H")] if v.objet.etat != "ecartee_sous_condition"]
                if r.id == "R11" and "M38" in operations and "M37" not in operations and hs:   # une séquence par hypothèse, mêmes contraintes
                    variantes = [(f" • {v.code}", {"question": f"Séquence de {v.code} : {v.donnees['proposition']}", "question_de": v.code},
                                  partage.repartir(c, categories, modules, autour=v.code, provisoires=provisoires)[0]) for v in hs]
                if r.id == "R11" and "M37" in operations and (sujets := _sujets(c, provisoires)):   # un arbre par sujet retenu dans la couverture
                    variantes = [(f" • {x['sujet']}", {"question": x["question"], "sujet": x["sujet"]}, parties[0]) for x in sujets]
                for suffixe, extra, partie in variantes:
                    absents = {k: x for k, x in (("omis", partie.omis), ("ailleurs", partie.ailleurs)) if x}
                    q = o.question_lecture if cloisonne else o.question
                    t = ajouter(genre="agent", role=r.id, categorie="inference", operations=ops_tache, lot=[*(morceau if not croise and images.recoit(r.id, ops_tache) else images.sans(morceau)), *partie.lot],
                                parametres={"outils": list(r.outils), "sortie_max": o.sortie_max, **({"question": q} if q else {}), **extra, **({"croisement": True} if croise else {}), **({"etude": True} if vague is not None else {}), **({"absents": absents} if absents else {})},
                                parents=[*((attente[x["source"]].code, False) for x in morceau if x["source"] in attente), *parents], libelle=f"{r.nom}{', rapprochements' if croise else ''}{suffixe}")
                    faites.setdefault(r.id, []).append(t)
        if rang_etape == 0 and "R03" in faites and "R14" in faites:
            # Une jonction par lot commun : elle attend les deux dépôts, sans exiger que les deux réussissent.
            for a, b in zip(faites["R03"], faites["R14"], strict=True):
                faites.setdefault("rapprochement", []).append(ajouter(genre="jonction", role=None, categorie="cpu", operations=[], lot=[x for x in a.lot if "source" in x],
                                                                      parents=[(a.code, False), (b.code, False)], priorite=80, libelle="Rapprochement des deux lectures"))
    if commande == "/NOUVEAU":
        for v in depot.lister(ctx, "MOD"):
            if v.objet.a_reexaminer:
                ajouter(genre="calcul", role=None, categorie="cpu", operations=[], lot=[{"objet": v.code, "rev": v.objet.rev}], priorite=60,
                        parametres={"fiche": v.code, "motif": v.objet.motif_reexamen or "entrée changée"}, libelle=f"Recalcul de {v.code}")
    return ts


def depot_restreint(ctx: Ctx, lot: list[dict]) -> Ctx:
    """Mêmes droits, réduits aux pièces du lot : ce qui dépend d'une autre pièce n'y paraît pas."""
    return Ctx(ctx.db, ctx.case, ctx.user, ctx.role, origine="agent", lot=contexte.sources_du_lot(lot))


def _fournisseur(ctx: Ctx, o: Options, ts: list[TachePrevue]) -> dict | None:
    if o.fournisseur is None:
        for t in ts:
            if t.genre == "agent":
                t.parametres["fournisseur"] = None
        return None
    f = next(x for x in lister(ctx.db) if x["nom"] == o.fournisseur)
    if f["simulation"] and not ctx.case.fictif:
        raise Invalide("Le fournisseur simulé est réservé aux dossiers déclarés fictifs.")
    if not f["disponible"]:
        raise Invalide(f"Le fournisseur {o.fournisseur} n'est pas disponible. {f['motif']}")
    if o.images and o.fournisseur not in LISENT_LES_IMAGES:
        raise Invalide(SANS_IMAGE, champ="images")
    r = reglage(ctx.db, o.fournisseur)
    for t in ts:
        if t.genre == "agent":
            t.parametres |= {"fournisseur": o.fournisseur, "distant": f["distant"], **({"modele": r["modele"]} if r.get("modele") else {}),
                             **({"simulation": o.simulation} if o.simulation else {})}
            _estimer(ctx, t, o)
    return {"nom": f["nom"], "distant": f["distant"], "simulation": f["simulation"], "modele": r.get("modele"), "tarif": r.get("tarif"), "tarif_connu": f["tarif_connu"]}


def _cout(f: dict | None, agents: list[TachePrevue]) -> dict:
    res = {"appels_max": sum(t.appels_max for t in agents), "jetons_max": sum(t.jetons_max for t in agents), "montant_max": None, "devise": None}
    if f is None or f["simulation"]:
        return {**res, "montant_max": "0", "mention": "Aucun coût de modèle."}
    tarif = f["tarif"]
    if not tarif:
        return {**res, "mention": "Tarif inconnu : seuls les plafonds d'appels et de jetons s'appliquent."}
    from fractions import Fraction
    montant = sum(t.jetons_max for t in agents) * max(Fraction(str(tarif["entree"])), Fraction(str(tarif["sortie"]))) / 1_000_000
    return {**res, "montant_max": f"{float(montant):.2f}", "devise": tarif.get("devise", "EUR"), "mention": "Majorant calculé avec le tarif saisi par l'administrateur."}


def _cle(ctx: Ctx, t: TachePrevue, o: Options) -> str:
    """Même dossier, mêmes droits de lecture, mêmes versions, mêmes consignes et même configuration : même travail."""
    v = registre()[t.role].version if t.role else VERSION
    return hashlib.sha256(json.dumps([str(ctx.case.id), t.genre, t.role, v, t.branche, t.operations, t.lot, t.parametres],
                                     sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _reemployer(ctx: Ctx, ts: list[TachePrevue]) -> None:
    """Un travail identique déjà déposé n'est pas refait. Une reprise se distingue d'une nouvelle lecture voulue."""
    for t in ts:
        if t.genre != "agent" or t.parents and any(x.genre == "extraction" for x in ts if x.code in {c for c, _ in t.parents}):
            continue
        x = ctx.db.execute(select(Tache, Execution.code).join(Execution, Execution.id == Tache.run_id).where(
            Tache.case_id == ctx.case.id, Tache.cle_logique == t.cle, Tache.etat.in_(tuple(file.DEPOSEE)), Tache.resultat.is_not(None)).order_by(Tache.termine_le.desc()).limit(1)).first()
        if x and not x[0].resultat.get("reprise_de"):
            t.deja = f"{x[1]}/{x[0].code}"


def lancer(ctx: Ctx, o: Options, empreinte: str | None, *, demarrer: bool = True) -> Execution:
    """Recalcule le plan, vérifie qu'il est celui qui a été montré, puis l'écrit. Un envoi distant attend son accord."""
    o = _ajuster(o)
    depot.verrouiller(ctx.db, ctx.case)
    plan = planifier(ctx, o)
    if empreinte is not None and empreinte != plan["empreinte"]:
        raise Conflit("Le dossier a changé depuis l'aperçu du plan. Relisez le nouveau plan.", plan={k: v for k, v in plan.items() if k != "_taches"})
    ts: list[TachePrevue] = plan.pop("_taches")
    if not ts:
        raise Invalide("Ce plan ne contient aucune tâche.", suivant=plan["suivant"], indisponibles=plan["indisponibles"], deja_faites=len(plan["deja_faites"]))
    if plan["refus_envoi"]:
        raise ErreurEnvoi("L'envoi à un fournisseur distant n'est pas permis pour ce lot.", refus=plan["refus_envoi"])
    run = Execution(case_id=ctx.case.id, code=depot.prochain_code(ctx.db, ctx.case.id, "RUN-", Execution, Execution.code), commande=plan["commande"], etat="planifie",
                    plan={k: v for k, v in plan.items() if k != "taches"} | {"options": o.model_dump(mode="json")}, branche=o.branche, case_revision=ctx.case.revision,
                    concurrence=o.concurrence, budget_appels=plan["budget"]["appels"], budget_jetons=plan["budget"]["jetons"], lance_par=ctx.user.id)
    ctx.db.add(run)
    ctx.db.flush()
    _ecrire(ctx, run, ts, o)
    depot.auditer(ctx.db, "execution_creee", user=ctx.user, case=ctx.case, objet=run.code, correlation=ctx.correlation)
    file.signaler(ctx.db, run, "execution", {"etat": "planifie", "commande": run.commande})
    if demarrer and not (plan["fournisseur"] or {}).get("distant"):
        file.demarrer(ctx.db, run)
    return run


def _ecrire(ctx: Ctx, run: Execution, ts: list[TachePrevue], o: Options, attente: str | None = None) -> None:
    par_code = {}
    for t in ts:
        etat, motif, resultat = "planifie", "", None
        if t.deja:
            etat, motif, resultat = "reussi", f"Travail identique déjà déposé par {t.deja}.", {"reprise_de": t.deja}
        elif t.genre == "agent" and not t.parametres["fournisseur"]:
            etat, motif = "attente_entree", "Aucun fournisseur : travail manuel dans les modules, puis clôture de la tâche."
        elif t.genre == "agent" and attente:
            etat, motif = "attente_entree", attente
        x = Tache(case_id=ctx.case.id, run_id=run.id, code=t.code, genre=t.genre, role=t.role, categorie=t.categorie, branche=t.branche, operations=t.operations,
                  parametres={**t.parametres, "libelle": t.libelle}, lot=t.lot, etat=etat, motif=motif, resultat=resultat, priorite=t.priorite, case_revision=ctx.case.revision,
                  cle_logique=t.cle, appels_max=t.appels_max, jetons_max=t.jetons_max, delai_s=o.delai_s)
        ctx.db.add(x)
        par_code[t.code] = x
    ctx.db.flush()
    for t in ts:
        for c, oblig in t.parents:
            ctx.db.add(TacheDependance(tache_id=par_code[t.code].id, parent_id=par_code[c].id, obligatoire=oblig))
    ctx.db.flush()


class ErreurEnvoi(ErreurMetier):
    statut, code = 403, "envoi_interdit"


__all__ = ["COMMANDES", "DIRECTES", "Options", "lancer", "planifier"]
