"""Fournisseur simulé, réservé aux dossiers fictifs. Il applique des règles de lecture simples aux passages reçus, sans réponse écrite d'avance.

Ses sorties sont balisées « simulation ». Il ne mesure pas ce que vaudrait un modèle. Injections possibles, toutes par paramètre :
`retard_s`, `erreur` (temporaire, definitive, issue_inconnue, tronquee, refus, hors_schema) avec `fois` (nombre de tentatives touchées, toutes par défaut),
`desaccord` (omet une phrase sur deux), `citation_invalide`, `outils` (appels d'outils à faire avant de répondre).
"""
from __future__ import annotations

import json
import re
import threading
from collections.abc import Callable
from fractions import Fraction

from pydantic import BaseModel, ConfigDict, Field

from backend.analysis import temps

from .base import (
    SANS_IMAGE,
    Definitive,
    IssueInconnue,
    OutilsDemandes,
    Passagere,
    Reponse,
    Requete,
)

MODELE = "regles-1.0"
# Points d'observation des tests : appelés avec la requête finale, avant la réponse.
OBSERVATEURS: list[Callable[[Requete], None]] = []

_DOUTE = re.compile(r"\b(je ne sais (?:plus|pas)|je ne me (?:rappelle|souviens) (?:plus|pas)|aucun souvenir|peut[- ]être)\b", re.IGNORECASE)
_RESERVE = re.compile(r"\b(je crois|il me semble|je pense|vers|environ|à peu près|probablement|peu après|peu avant)\b", re.IGNORECASE)
_NEGATION = re.compile(r"(?:\bne\b|\bn['’])\s*\S+.*?\b(?:pas|plus|jamais|aucune?|rien|personne)\b|\b(?:aucune?|jamais|personne)\b", re.IGNORECASE)
_PHRASE = re.compile(r"[^.!?]+(?:[.!?](?=[^\s.!?»\"])[^.!?]*)*[.!?]+")   # un point suivi d'une lettre ou d'un chiffre ne finit pas la phrase
_QUANTITE = re.compile(r"\d[\d\s]*(?:[.,]\d+)?\s*(?:m|km|cm|s|min|h|m/s|km/h|kg|g|l|ans?|jours?)\b")
_DISTANCE = re.compile(r"(?<![\d,.])(\d+(?:[.,]\d+)?)\s*(?:m|mètres)(?![/\w])")
_VITESSE = re.compile(r"(?<![\d,.])(\d+(?:[.,]\d+)?)\s*m/s\b")


class Injection(BaseModel):
    """Réglages d'essai. Aucun n'écrit le contenu d'une réponse."""
    model_config = ConfigDict(extra="forbid")
    retard_s: float = Field(0, ge=0, le=60)
    erreur: str | None = Field(None, pattern="^(temporaire|definitive|issue_inconnue|tronquee|refus|hors_schema)$")
    fois: int | None = Field(None, ge=1)
    desaccord: bool = False
    citation_invalide: bool = False
    outils: list[dict] = Field([], max_length=10)
    roles: list[str] | None = Field(None, description="Rôles touchés par l'injection ; tous par défaut")


class Simule:
    nom, distant, simulation, modele = "simule", False, True, MODELE

    def __init__(self, parametres: dict):
        self.tentative = parametres.get("tentative", 1)
        self.injection = Injection.model_validate({k: v for k, v in parametres.items() if k != "tentative"})

    def capacites(self) -> dict:
        return {"joignable": True, "modele_present": True, "sortie_json": True, "outils": True}

    def ouvrir(self, requete: Requete) -> ConversationSimulee:
        if requete.images:   # des règles sur du texte n'ont rien à dire d'une image
            raise Definitive(SANS_IMAGE)
        return ConversationSimulee(self, requete)


class ConversationSimulee:
    def __init__(self, f: Simule, r: Requete):
        self.r = r
        i = f.injection
        touche = (i.roles is None or r.contrat["role_id"] in i.roles) and (i.fois is None or f.tentative <= i.fois)
        self.i = i if touche else Injection()
        self.outils = list(self.i.outils)
        self.correction = False

    def generer(self, annule: threading.Event) -> Reponse:
        for o in OBSERVATEURS:
            o(self.r)
        if self.i.retard_s and annule.wait(self.i.retard_s):
            raise Passagere("Appel abandonné après annulation.")
        entree = len(json.dumps([self.r.consignes, self.r.contrat, self.r.donnees], ensure_ascii=False)) // 4
        e = self.i.erreur
        if e == "temporaire":
            raise Passagere("Erreur temporaire simulée.")
        if e == "definitive":
            raise Definitive("Refus net simulé.")
        if e == "issue_inconnue":
            raise IssueInconnue("Réponse perdue, panne simulée.")
        if e in ("tronquee", "refus"):
            return Reponse(e, detail="simulation", jetons_entree=entree, jetons_sortie=10, modele=MODELE)
        if self.outils:
            demandes = [OutilsDemandes(f"outil-{n}", o.get("nom", ""), o.get("arguments", {})) for n, o in enumerate(self.outils, 1)]
            self.outils = []
            return Reponse("outils", outils=demandes, jetons_entree=entree, jetons_sortie=10, modele=MODELE)
        texte = "{\"schema_version\": \"1.0\", \"outcome\":" if e == "hors_schema" else json.dumps(self._lire(), ensure_ascii=False)
        return Reponse("fin", texte, jetons_entree=entree, jetons_sortie=len(texte) // 4, modele=MODELE)

    def repondre(self, resultats) -> None:
        pass

    def corriger(self, motif: str) -> None:
        self.correction = True

    def fermer(self) -> None:
        pass

    def _lire(self) -> dict:
        ops = [o["id"] for o in self.r.contrat["operations"]]
        props: list[dict] = []
        for module in dict.fromkeys(o.split(".")[0] for o in ops):
            regle = REGLES.get(module, _sans_saisie)
            props += regle(self, {o["id"]: o for o in self.r.contrat["operations"] if o["id"].startswith(module)}, len(props))
        if self.i.citation_invalide and props:
            props[0]["source_spans"] = [re.sub(r":.*", ":L9999", r) for r in props[0]["source_spans"]] or ["S999@1:L1"]
        faites = [o for o in ops if any(p["operation_id"] == o for p in props)]
        reste = [o for o in self.r.contrat["operation_ids"] if o not in faites]
        return {"schema_version": "1.0", "task_id": self.r.contrat["task_id"], "outcome": "blocked" if not props else "partial" if reste else "completed", "proposals": props,
                "unresolved": [f"{o} : les règles simulées n'établissent rien ici, lecture humaine ou modèle nécessaire." for o in reste],
                "completed_operations": faites, "pending_operations": reste, "simulation": True}

    # lectures communes
    def phrases(self) -> list[tuple[str, str]]:
        """(repère, phrase) pour les passages rédigés ; un titre sans ponctuation n'est pas une phrase."""
        res = [(p["ref"], m[0].strip().strip("«»\" ").strip()) for p in self.r.donnees["passages"] for m in _PHRASE.finditer(p["texte"])]
        res = [(r, t) for r, t in res if len(t.split()) >= 3]
        return res[::2] if self.i.desaccord else res

    def fiche(self, module: str, k: int) -> str | None:
        """Fiche reçue dont la section k reste à faire et la précédente est faite."""
        return next((f["code"] for f in reversed(self.r.donnees.get("fiches", [])) if f["module"] == module and str(k) not in f["sections"] and str(k - 1) in f["sections"]), None)


def _prop(op: str, statut: str, enonce: str, refs: list[str], entree: dict, **kw) -> dict:
    return {"kind": "regle_simulee", "operation_id": op, "status": statut, "statement": enonce[:3900], "source_spans": list(dict.fromkeys(refs)), "entree": entree, **kw}


def polarite(t: str) -> tuple[str, str]:
    if _DOUTE.search(t):
        return "indeterminee", "ne_sait_plus" if re.search("sais|souv|rappelle", t, re.IGNORECASE) else "incertaine"
    return ("negative" if _NEGATION.search(t) else "affirmative"), ("approximative" if _RESERVE.search(t) else "non_precisee")


def _sans_saisie(c: ConversationSimulee, ops: dict, deja: int) -> list[dict]:
    """Opérations purement calculées, et inventaires dont l'entrée vide signifie « toutes les pièces »."""
    res, refs = [], [p["ref"] for p in c.r.donnees["passages"][:1]]
    for op, o in ops.items():
        champs, k = o["schema_entree"].get("properties", {}), int(op[4:])
        tout = any(str(x.get("description", "")).startswith("Vide : toutes les pièces") for x in champs.values()) and not o["schema_entree"].get("required")
        if champs and not tout:
            continue
        precedente = next((deja + i + 1 for i, p in enumerate(res) if p["operation_id"] == f"{op[:4]}{k - 1}"), None)
        fiche = None if k == 1 or precedente else c.fiche(op[:3], k)
        if k == 1 or precedente or fiche:
            res.append(_prop(op, "observation", f"{o['consigne'][:200]} (calcul du serveur sur le lot accessible)", refs, {}, suite_de=precedente, artefact=fiche))
    return res


def _assertions(c: ConversationSimulee, ops: dict, deja: int) -> list[dict]:
    """Un passage par fiche, une phrase par proposition."""
    res: list[dict] = []
    par: dict[str, list[str]] = {}
    for ref, t in c.phrases():
        par.setdefault(ref, []).append(t)
    textes = {p["ref"]: p["texte"] for p in c.r.donnees["passages"]}
    for ref, ts in par.items():
        question = textes[ref].rstrip(" »\"").endswith("?")
        cite = "«" in textes[ref] or re.search(r"\b(je|j['’]|nous)\b", textes[ref], re.IGNORECASE)
        attributs = []
        for i, t in enumerate(ts, 1):
            p, q = polarite(t)
            h = temps.heures_du_texte(t)
            attributs.append({"rang": i, "polarite": p, "certitude": q, **({"temps": h[0]["texte"]} if h else {})})
        natures = [{"rang": i, "nature": "question" if question or t.endswith("?") else "declaration" if cite else "mesure" if _QUANTITE.search(t) else "autre"} for i, t in enumerate(ts, 1)]
        entrees = {"M09.1": {"citation": ref}, "M09.2": {"propositions": [{"enonce": t, "fragment": t} for t in ts]}, "M09.3": {"codages": natures},
                   "M09.4": {"attributs": attributs}, "M09.5": {}}
        suite = None
        for op, e in entrees.items():
            if op not in ops or (op != "M09.1" and suite is None):
                break
            res.append(_prop(op, "declaration" if cite else "observation", f"{' / '.join(ts)}", [ref], e, suite_de=suite,
                             counterpoint="Lecture par règles : le sens du passage n'a pas été compris, seulement sa forme."))
            suite = deja + len(res)
    return res


def _heures(c: ConversationSimulee, ops: dict, deja: int) -> list[dict]:
    if "M17.1" not in ops:
        return []
    occ = []
    for ref, t in c.phrases():
        for h in temps.heures_du_texte(t):
            if h["secondes"] is not None:
                avant = re.search(r"(?:vers|environ)\s+$", t[:h["debut"]], re.IGNORECASE)
                occ.append({"cle": f"h{len(occ) + 1}", "citation": ref, "expression": (avant[0] if avant else "") + h["texte"], "evenement": t[:200]})
    return [_prop("M17.1", "observation", f"{len(occ)} heure(s) écrite(s) dans le lot, origine à remonter.", [o["citation"] for o in occ], {"occurrences": occ},
                  next_test="Identifier l'horloge de chaque heure et sa calibration.")] if occ else []


def _trajet(c: ConversationSimulee, ops: dict, deja: int) -> list[dict]:
    """Deux événements bornés, une distance et une vitesse écrites : le calcul revient au serveur."""
    ev = sorted((o for o in c.r.donnees.get("objets", []) if o["categorie"] == "E" and o["donnees"].get("min_s") is not None and o["donnees"].get("max_s") is not None),
                key=lambda o: (o["donnees"]["origine"], Fraction(str(o["donnees"]["min_s"])), o["code"]))
    d, v = ([(r, m[1]) for r, t in c.phrases() if (m := motif.search(t))] for motif in (_DISTANCE, _VITESSE))
    if "M20.1" not in ops or len(ev) < 2 or not d or not v:
        return []
    refs = [d[0][0], v[0][0]]
    res = [_prop("M20.1", "calculation", f"De {ev[0]['code']} à {ev[1]['code']}, {d[0][1]} m à {v[0][1]} m/s au plus.", refs,
                 {"depart": {"evenement": ev[0]["code"]}, "arrivee": {"evenement": ev[1]["code"]},
                  "duree": {"distance": d[0][1], "vitesse_max": v[0][1], "libre": True, "citation": refs[0], "citation_vitesse": refs[1]}},
                 assumptions=["Les deux événements concernent la même personne", "Les deux horloges sont à l'heure, faute de calibration citée"],
                 counterpoint="L'identité et la synchronisation ne sont pas établies par ce calcul.", next_test="Obtenir la calibration de chaque horloge.")]
    for op in ("M20.2", "M20.3"):
        if op in ops:
            res.append(_prop(op, "calculation", "Calcul du serveur sur les bornes proposées.", refs, {}, suite_de=deja + len(res)))
    return res


def _seconde_lecture(c: ConversationSimulee, ops: dict, deja: int) -> list[dict]:
    ph = c.phrases()
    if not {"M43.1", "M43.2"} <= set(ops) or not ph:
        return []
    refs = [r for r, _ in ph]
    releves = []
    for ref, t in ph:
        h = [x["texte"] for x in temps.heures_du_texte(t)]
        p, q = polarite(t)
        releves.append({"citation": ref, "texte": t, "lecture": t, "borne_min": h[0] if h else None, "borne_max": h[-1] if h else None,
                        "incertitude": None if (p, q) == ("affirmative", "non_precisee") else f"polarité {p}, certitude {q}"})
    sources = list(dict.fromkeys(x["source"] for x in c.r.contrat["input_refs"]))
    return [_prop("M43.1", "observation", "Lot de la lecture distincte, tel qu'il a été reçu.", refs[:1], {"sources": sources, "question": c.r.contrat["question"]}),
            _prop("M43.2", "observation", f"{len(releves)} relevé(s), un par phrase.", refs,
                  {"rang": "seconde", "lecteur": c.r.contrat["role_id"], "releves": releves}, suite_de=deja + 1)]


REGLES = {"M09": _assertions, "M17": _heures, "M20": _trajet, "M43": _seconde_lecture}
