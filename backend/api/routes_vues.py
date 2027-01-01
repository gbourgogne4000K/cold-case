"""Lectures d'ensemble pour l'interface : capacités, tableau de bord, activité, liste d'objets, graphe, chronologie, démonstration.

Aucune règle métier ici. Tout passe par `depot` et ses règles de visibilité ; seuls des codes, des états et des comptes sortent des tables techniques.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from collections import Counter, deque
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, select

from backend.analysis.exact import Intervalle, rendre
from backend.api.commun import Db, Lecture, Utilisateur
from backend.api.routes_dossiers import (
    DossierNouveau,
    creer,
    presenter_evenement,
    presenter_objet,
)
from backend.config import RACINE
from backend.documents import importer as imp
from backend.documents import plages_source
from backend.domain.contexte import Ctx
from backend.domain.erreurs import EnAttente, ErreurMetier, Introuvable, Invalide
from backend.domain.objets import MODELES
from backend.modules import cadre
from backend.modules.m18_horloges import decalage_origines, lire_evenement
from backend.storage import depot
from backend.storage.models import (
    Case,
    CaseMember,
    Evenement,
    Extrait,
    Lien,
    Objet,
    Reserve,
    Source,
    Tache,
    Unite,
)

router = APIRouter(tags=["vues"])
Liste = Annotated[list[str], Query(max_length=60)]
RIEN: list[str] = []
TACHES_VIVES = ("planifie", "pret", "actif", "attente_entree", "a_revoir", "nouvelle_tentative", "pause", "rapprochement")


# --- Installation ----------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _langues() -> list[str]:
    if not shutil.which("tesseract"):
        return []
    r = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10, check=False)
    return [x for x in r.stdout.splitlines()[1:] if x in ("fra", "eng")]


@router.get("/installation")
def installation(_: Utilisateur) -> dict:
    """Ce que cette installation sait faire, constaté et non annoncé."""
    ops = [o["id"] for m in cadre.catalogue().values() for o in m["operations"]]
    complets = [m["id"] for m in cadre.catalogue().values() if all(o["id"] in cadre.OPERATIONS for o in m["operations"])]
    return {"modules": {"disponibles": len(complets), "total": len(cadre.catalogue()), "absents": [m for m in cadre.catalogue() if m not in complets]},
            "operations": {"disponibles": sum(o in cadre.OPERATIONS for o in ops), "total": len(ops)},
            "lecture_automatique": {"disponible": bool(_langues()), "langues": _langues()},
            "demonstration": _demonstration() is not None}


@router.get("/objets/schemas")
def schemas_objets(_: Utilisateur) -> dict:
    """Forme des objets partagés, pour le formulaire de révision."""
    return {cat: m.model_json_schema() for cat, m in MODELES.items()}


def _demonstration():
    return next(iter(sorted((RACINE / "fixtures").glob("*/lot-01"))), None)


@router.post("/demonstration", status_code=201)
def demonstration(db: Db, user: Utilisateur) -> dict:
    """Ouvre le dossier fictif livré avec le logiciel, à part des autres dossiers. Seul le lot initial est lu."""
    lot = _demonstration()
    if lot is None:
        raise Introuvable("Cette installation ne contient pas de dossier de démonstration.")
    mandat = lot.parent / "mandat.txt"
    texte = mandat.read_text(encoding="utf-8") if mandat.is_file() else ""
    titre = (texte.splitlines() or [""])[0].lstrip("# ").split(" · ")[-1].strip() or "Dossier de démonstration"
    deja = db.scalar(select(Case).join(CaseMember, CaseMember.case_id == Case.id)
                     .where(CaseMember.user_id == user.id, Case.fictif, Case.pseudonyme == titre).order_by(Case.cree_le).limit(1))
    if deja is not None:
        return {"id": str(deja.id), "nouveau": False}
    q = re.search(r"[^.?!\n]+\?", texte)
    d = creer(DossierNouveau(pseudonyme=titre, question=q[0].strip() if q else "", fictif=True), db, user)
    ctx = Ctx(db, db.scalar(select(Case).where(Case.code == d["code"])), user, "responsable")
    for p in sorted(lot.iterdir()):
        with p.open("rb") as f:
            premiere = p.read_text(encoding="utf-8").splitlines()[0]
            imp.importer(ctx, f, imp.Depot(nom=p.name, titre=premiere.split(" · ")[-1].strip() or p.stem, droit="autorise"))
    return {"id": d["id"], "nouveau": True}


# --- Tableau de bord -------------------------------------------------------------------------------

@router.get("/cases/{case}/vues/tableau")
def tableau(ctx: Lecture) -> dict:
    """Indicateurs du dossier. Chacun nomme l'écran et le filtre qui montrent exactement les éléments comptés."""
    vis = depot.sources_visibles(ctx)
    sources = list(ctx.db.scalars(select(Source).where(Source.id.in_(vis)).order_by(Source.code)))
    supports: dict[tuple[str, str], Counter] = {}
    reprise, ocr = None, []
    for s in sources:
        bs = plages_source.bilan(ctx, s)
        if s.support in ("pdf", "image") and any(b["illisibles"] for b in bs):
            ocr.append(s.code)
        for b in bs:
            c = supports.setdefault((s.support, b["unite"]), Counter())
            c["pieces"] += 1
            for k in ("recu", "indexe", "examine", "verifie"):
                c[k] += b["comptes"][k]
            c["restants"] += b["compte_restants"]
            if b["attendu"] is not None:
                c["attendu"] += b["attendu"]
                c["pieces_attendu"] += 1
            if reprise is None and b["reprise"]:
                reprise = {"source": s.code, "repere": b["reprise"]["repere"], "unite": b["unite"]}
    objets = [v for v in depot.lister(ctx) if v.objet.categorie != "J"]
    par = {cat: Counter(v.objet.etat for v in objets if v.objet.categorie == cat) for cat in ("A", "D", "H", "T")}
    reexamen = [v for v in objets if v.objet.a_reexaminer]
    ops = cadre.etats(ctx)
    etats_ops = Counter(o["etat"] for o in ops.values())
    taches = Counter(dict(ctx.db.execute(select(Tache.etat, func.count()).where(Tache.case_id == ctx.case.id, Tache.etat.in_(TACHES_VIVES)).group_by(Tache.etat)).all()))
    reserves = Counter(dict(ctx.db.execute(select(Reserve.etat, func.count()).where(Reserve.case_id == ctx.case.id).group_by(Reserve.etat)).all()))
    fragiles = [{"code": v.code, "titre": v.objet.titre, "etat": v.objet.etat, "a_reexaminer": v.objet.a_reexaminer, "motif": v.objet.motif_reexamen, "ia": v.ia}
                for v in objets if v.objet.categorie == "H" and (v.objet.a_reexaminer or v.objet.etat in ("fragilisee", "a_reexaminer"))]
    attente = [{"operation": o["operation"], "motif": o["motif"]} for o in ops.values() if o["etat"] == "en_attente"]
    res = {
        "revision": ctx.case.revision, "pieces": len(sources), "reservees": reserves["reservee"],
        "supports": [{"support": s, "unite": u, "pieces": c["pieces"], "attendu": c["attendu"] if c["pieces_attendu"] == c["pieces"] else None,
                      **{k: c[k] for k in ("recu", "indexe", "examine", "verifie", "restants")}} for (s, u), c in sorted(supports.items())],
        "operations": {"total": len(ops), "disponibles": sum(o["disponible"] for o in ops.values()), **{e: etats_ops[e] for e in
                       ("realisee", "partielle", "en_attente", "a_reexaminer", "sans_objet", "en_cours", "a_traiter")}},
        "attente": attente, "taches": dict(taches), "a_reexaminer": [{"code": v.code, "categorie": v.objet.categorie, "titre": v.objet.titre, "motif": v.objet.motif_reexamen, "ia": v.ia} for v in reexamen],
        "ia_non_relus": sum(v.ia == "non_relu" for v in objets),
        "assertions": {"total": sum(par["A"].values()), "a_examiner": par["A"]["a_examiner"] + par["A"]["brouillon"]},
        "ecarts": {"total": sum(par["D"].values()), "ouverts": sum(v.objet.categorie == "D" and v.donnees.get("statut") == "ouvert" for v in objets)},
        "hypotheses": {"total": sum(par["H"].values()), "fragiles": fragiles},
        "tests": {"total": sum(par["T"].values()), **{e: par["T"][e] for e in ("brouillon", "gele", "en_attente", "realise", "inexploitable")}},
        "lecture_en_attente": ocr, "reprise_lecture": reprise,
    }
    return {**res, "prochaine": _prochaine(ctx, res, ops)}


def _prochaine(ctx: Ctx, t: dict, ops: dict[str, dict]) -> dict:
    """Première action utile selon un ordre fixe et lisible. Ce n'est pas une appréciation du dossier."""
    def a(texte, raison, ecran, **filtre):
        return {"texte": texte, "raison": raison, "ecran": ecran, "filtre": filtre}
    if not t["pieces"]:
        return a("Importer les premières pièces", "Le dossier ne contient encore aucune pièce lisible.", "pieces")
    if t["a_reexaminer"]:
        x = t["a_reexaminer"][0]
        return a(f"Réexaminer {x['code']}", x["motif"] or "Un élément dont il dépend a changé.", "ref", code=x["code"])
    if t["lecture_en_attente"]:
        return a(f"Lire {t['lecture_en_attente'][0]}", "Des unités de cette pièce n'ont pas encore de texte.", "piece", code=t["lecture_en_attente"][0])
    if t["assertions"]["a_examiner"]:
        return a("Valider les assertions en attente", f"{t['assertions']['a_examiner']} assertion(s) attendent une décision humaine.", "assertions", etat="a_examiner")
    if ops["M01.1"]["etat"] in ("a_traiter", "en_attente") and ops["M01.1"]["disponible"]:
        return a("Cadrer la question", "La question du dossier n'a pas encore été décomposée (M01).", "module", module="M01")
    if t["attente"]:
        x = t["attente"][0]
        return a(f"Débloquer {x['operation']}", x["motif"], "module", module=x["operation"].split(".")[0])
    if t["reprise_lecture"]:
        r = t["reprise_lecture"]
        return a(f"Reprendre la lecture de {r['source']}", "Première unité qui n'a pas encore été déclarée examinée.", "piece", code=r["source"], rep=r["repere"])
    return a("Choisir la prochaine vérification", "Aucun élément n'attend de décision immédiate (M45).", "module", module="M45")


@router.get("/cases/{case}/vues/activite")
def activite(ctx: Lecture, apres: Annotated[int, Query(ge=0)] = 0) -> dict:
    """Dernier événement et tâches vivantes. `apres` = 0 donne le repère courant et les vingt derniers événements."""
    caches = depot.codes_masques(ctx)
    q = select(Evenement).where(Evenement.case_id == ctx.case.id)
    es = list(reversed(list(ctx.db.scalars(q.order_by(Evenement.id.desc()).limit(20))))) if not apres else \
        list(ctx.db.scalars(q.where(Evenement.id > apres).order_by(Evenement.id).limit(200)))
    taches = dict(ctx.db.execute(select(Tache.etat, func.count()).where(Tache.case_id == ctx.case.id, Tache.etat.in_(TACHES_VIVES)).group_by(Tache.etat)).all())
    return {"revision": ctx.case.revision, "dernier": es[-1].id if es else apres, "taches": taches,
            "evenements": [x for e in es if (x := presenter_evenement(e, caches)) is not None]}


# --- Objets ----------------------------------------------------------------------------------------

@router.get("/cases/{case}/vues/objets")
def objets(ctx: Lecture, categorie: Liste = RIEN, module: Liste = RIEN, etat: str | None = None, a_reexaminer: bool | None = None,
           ia: Literal["non_relu", "relu"] | None = None, depuis: Annotated[int, Query(ge=0)] = 0, limite: Annotated[int, Query(ge=1, le=500)] = 200) -> dict:
    """Tous les objets citables, toutes catégories, avec filtres. Le journal a sa propre route."""
    vs = [v for v in depot.lister(ctx, etat=etat) if v.objet.categorie != "J" and (not categorie or v.objet.categorie in categorie)
          and (not module or v.objet.module in module) and (a_reexaminer is None or v.objet.a_reexaminer is a_reexaminer) and (ia is None or v.ia == ia)]
    return {"total": len(vs), "categories": dict(Counter(v.objet.categorie for v in vs)),
            "elements": [{**p, "donnees": {k: d for k, d in p["donnees"].items() if k != "sections"}} for p in map(presenter_objet, vs[depuis:depuis + limite])]}


@router.get("/cases/{case}/vues/pieces/{source}/usages")
def usages(source: str, ctx: Lecture) -> dict:
    """Passages déjà cités dans une pièce et éléments qui s'en servent : la lecture dans l'autre sens."""
    s = depot.source(ctx, source)
    masques, ia = depot.objets_masques(ctx), depot.EtiquettesIA(ctx)
    q = (select(Extrait, Objet).join(Lien, Lien.cible_extrait == Extrait.id).join(Objet, (Lien.objet_id == Objet.id) & (Lien.objet_rev == Objet.rev))
         .where(Extrait.source_id == s.id, Objet.categorie != "J").order_by(Extrait.cree_le, Objet.code))
    res: dict[str, dict] = {}
    for ex, o in ctx.db.execute(q):
        if o.id in masques:
            continue
        x = res.setdefault(ex.ref, {"ref": ex.ref, "rev": ex.transcription_rev, "repere": ctx.db.get(Unite, ex.unite_debut).repere, "debut": ex.debut, "fin": ex.fin,
                                    "zone": ex.zone, "usages": []})
        if o.code not in [u["code"] for u in x["usages"]]:
            x["usages"].append({"code": o.code, "categorie": o.categorie, "titre": o.titre, "etat": o.etat, "ia": ia.de(o)})
    return {"source": s.code, "passages": list(res.values())}


# --- Graphe ----------------------------------------------------------------------------------------

@router.get("/cases/{case}/graph")
def graphe(ctx: Lecture, centre: Liste = RIEN, profondeur: Annotated[int, Query(ge=1, le=6)] = 2, type: Liste = RIEN, perimetre: bool = False,
           limite: Annotated[int, Query(ge=10, le=1000)] = 300) -> dict:
    """Liens de provenance entre éléments visibles. Avec `centre`, sous-graphe à `profondeur` liens au plus, dans les deux sens.

    Le nombre de connexions d'un nœud n'est ni calculé ni mis en avant.
    """
    vis = depot.sources_visibles(ctx)
    noeuds = {s.id: {"id": s.code, "libelle": s.titre, "type": "S", "etat": s.etat, "ref": s.code}
              for s in ctx.db.scalars(select(Source).where(Source.id.in_(vis)).order_by(Source.code))}
    noeuds |= {v.objet.id: {"id": v.code, "libelle": v.objet.titre or v.code, "type": v.objet.categorie, "etat": v.objet.etat, "ref": v.code, "ia": v.ia}
               for v in depot.lister(ctx) if v.objet.categorie != "J"}
    aretes, voisins = [], {}
    q = select(Lien, Extrait.ref).join(Objet, (Lien.objet_id == Objet.id) & (Lien.objet_rev == Objet.rev)).join(Extrait, Extrait.id == Lien.cible_extrait, isouter=True) \
        .where(Lien.case_id == ctx.case.id)
    if not perimetre:
        q = q.where(Lien.nature.not_in(("perimetre", "mention")))
    for li, ref in ctx.db.execute(q):
        cible = li.cible_objet or li.cible_source
        if li.objet_id in noeuds and cible in noeuds:
            aretes.append((li.objet_id, cible, li.nature, ref))
    codes = {n["id"]: i for i, n in noeuds.items()}
    if inconnus := [c for c in centre if c not in codes]:
        raise Introuvable(f"Élément introuvable ou non accessible : {', '.join(inconnus)}.", ref=inconnus[0])
    departs = {codes[c] for c in centre}
    admis = {i for i, n in noeuds.items() if not type or n["type"] in type or i in departs}
    aretes = [a for a in aretes if a[0] in admis and a[1] in admis]
    for a, b, *_ in aretes:
        voisins.setdefault(a, set()).add(b)
        voisins.setdefault(b, set()).add(a)
    if centre:
        distance, file = {i: 0 for i in departs}, deque(sorted(departs, key=str))
        while file:
            i = file.popleft()
            if distance[i] < profondeur:
                for j in voisins.get(i, ()):
                    if j not in distance:
                        distance[j] = distance[i] + 1
                        file.append(j)
        retenus = sorted(distance, key=lambda i: (distance[i], noeuds[i]["id"]))
    else:
        retenus = [i for i in noeuds if i in admis and i in voisins]
    total, retenus = len(retenus), set(retenus[:limite])
    vues = {}
    for a, b, nature, ref in aretes:
        if a in retenus and b in retenus:
            x = vues.setdefault((a, b, nature), {"de": noeuds[a]["id"], "vers": noeuds[b]["id"], "type": nature, "libelle": nature, "refs": []})
            if ref and ref not in x["refs"]:
                x["refs"].append(ref)
    return {"total": total, "tronque": total > limite, "isoles": 0 if centre else len([i for i in noeuds if i in admis and i not in voisins]),
            "noeuds": [noeuds[i] for i in noeuds if i in retenus], "aretes": list(vues.values())}


# --- Chronologie -----------------------------------------------------------------------------------

def _mn(iv, glisse=0) -> dict | None:
    return None if iv is None else {"min": None if iv.min is None else rendre(iv.min + glisse), "max": None if iv.max is None else rendre(iv.max + glisse)}


@router.get("/cases/{case}/timeline")
def chronologie(ctx: Lecture) -> dict:
    """Événements E du dossier, heure de référence et heure brute séparées, rapportés à une origine commune."""
    es = depot.lister(ctx, "E")
    if not es:
        return {"origine": None, "evenements": []}
    origine = min(v.donnees["origine"] for v in es)
    lecteur = cadre.Op(ctx, cadre.Artefact("", "M18", {}), cadre.OPERATIONS["M18.1"])
    res = []
    for v in es:
        d = v.donnees
        x = {"code": v.code, "libelle": d["libelle"], "lieu": d["lieu"], "acteurs": d["acteurs"], "horloge": d["horloge"], "assertions": d["assertions"], "reserves": d["reserves"],
             "etat": v.objet.etat, "ia": v.ia, "a_reexaminer": v.objet.a_reexaminer, "origine": d["origine"], "bornes_incluses": d["bornes_incluses"],
             "corrige": None, "brut": None, "statut": "non_calibre", "motif": None, "citations": sorted({y["ref"] for y in depot.dependances(ctx, v.code) if ":" in y["ref"]})}
        try:
            g = decalage_origines(d["origine"], origine)
        except ErreurMetier:
            x["motif"] = "Origine sans fuseau : cet événement ne se place pas sur l'axe commun."
            res.append(x)
            continue
        brut = Intervalle.de(d["min_s"], d["max_s"])
        try:
            e = lire_evenement(lecteur, v.code)
            x["corrige"], x["statut"] = _mn(e["reference"], g), e["statut"]
            if e["horloge"]:
                suivi = depot.objet(ctx, d["horloge"]).donnees["corrections"].get(v.code)
                x["brut"] = _mn(Intervalle.de(suivi["brut"]["min"], suivi["brut"]["max"]) if suivi else brut, g)
        except (EnAttente, Invalide, Introuvable) as err:
            x["brut"], x["motif"] = _mn(brut, g), err.message
        res.append(x)
    return {"origine": origine, "evenements": res}
