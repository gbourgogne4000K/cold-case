"""Pistes à vérifier : une seule liste pour tous les modules et extensions.

Une piste est une vérification documentaire, jamais une accusation ni une prise de contact. Les demandes identiques (même document, même
dépositaire, même point) n'en font qu'une, qui garde tous ses motifs. Une piste rejetée ne revient que si ses prémisses changent ou si un
humain la rouvre.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import unicodedata
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.domain.objets import MODELES, Contenu
from backend.storage import depot
from backend.storage.models import Extrait, Lien, Objet, Source

Nouveaute = Literal["deja_traite", "partiellement_traite", "nouveau_depuis_la_decision", "traitement_anterieur_inconnu"]
Genre = Literal["relire", "demander", "clarifier", "preserver", "controler"]
CATEGORIE = "PISTE"


class Premisse(Contenu):
    ref: str
    texte: str | None = None


class Origine(Contenu):
    module: str
    fiche: str
    motif: str
    parametres: dict = {}


class Action(Contenu):
    genre: Genre
    libelle: str = Field(min_length=3)
    document: str | None = None
    depositaire: str | None = None
    point: str | None = None
    cout: str | None = None      # None = inconnu
    delai: str | None = None


class Consequences(Contenu):
    favorable: str
    defavorable: str
    inexploitable: str
    reste_indetermine: str


class Piste(Contenu):
    question: str = Field(min_length=5)
    actes: list[str] = []
    periode: str | None = None
    decision_anterieure: str | None = None
    hypotheses: list[str] = []
    premisses: list[Premisse]
    documente: list[str]
    deduit: list[str] = []
    inconnu: list[str] = Field(min_length=1)
    origines: list[Origine]
    familles: list[str] = []
    nouveaute: dict
    explication_ordinaire: str = Field(min_length=3)
    decharge: str | None = None
    affaiblirait: str = Field(min_length=3)
    action: Action
    urgence_conservation: str | None = None
    consequences: Consequences
    cle: str
    empreinte: str
    decision: dict | None = None
    comblee_par: list[str] = []


MODELES[CATEGORIE] = Piste


def _plat(t: str | None) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFD", (t or "").casefold()) if not unicodedata.combining(c)).split())


def cle(action: dict, question: str) -> str:
    """Même document, même dépositaire, même point = même piste. Sans document, la question fait foi."""
    base = [_plat(action.get("document")), _plat(action.get("depositaire")), _plat(action.get("point"))] if action.get("document") else ["question", _plat(question)]
    return hashlib.sha256(json.dumps(base).encode()).hexdigest()[:24]


def empreinte(premisses: list[dict], decision: str | None, consequences: dict) -> str:
    return hashlib.sha256(json.dumps([sorted(p["ref"] for p in premisses), decision, consequences], sort_keys=True).encode()).hexdigest()[:24]


def nouveaute(ctx: Ctx, refs: list[str], decision: str | None, sauf: str | None = None) -> dict:
    """Ce qui a déjà été traité se lit dans les dépendances des décisions du dossier, pas dans une impression.

    « Non trouvé » ne vaut pas « jamais examiné » : sans décision retrouvée, le traitement antérieur reste inconnu.
    """
    base = {r.split("[")[0].split("#")[0] for r in refs if ":" in r}
    vus: set[str] = set()
    masques = depot.objets_masques(ctx)
    q = (select(Objet, Extrait.ref).join(Lien, (Lien.objet_id == Objet.id) & (Lien.objet_rev == Objet.rev)).join(Extrait, Extrait.id == Lien.cible_extrait)
         .where(Objet.case_id == ctx.case.id))
    for o, ref in ctx.db.execute(q):
        decide = o.categorie == "MOD" and o.module in ("M03", "M50") or o.categorie == "T" and o.etat == "realise" or o.categorie == CATEGORIE and o.etat in ("rejetee", "close")
        if decide and o.code != sauf and o.id not in masques:
            vus.add(ref.split("[")[0].split("#")[0])
    communs = base & vus
    vis = depot.sources_visibles(ctx)
    perimetre = {"pieces_accessibles": len(vis), "passages_cites": len(base)}
    if base and communs == base:
        return {"etat": "deja_traite", "motif": "Chaque passage cité a déjà servi à une décision du dossier.", **perimetre}
    if communs:
        return {"etat": "partiellement_traite", "motif": f"{len(communs)} passage(s) sur {len(base)} ont déjà servi à une décision.", **perimetre}
    if decision:
        v = depot.objet(ctx, decision)
        recentes = sorted(s.code for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id, Source.cree_le > v.revision.cree_le)) if s.id in vis and any(r.startswith(f"{s.code}@") or r.startswith(f"{s.code}:") for r in base))
        if recentes:
            return {"etat": "nouveau_depuis_la_decision", "motif": f"{', '.join(recentes)} est arrivée après {decision}.", **perimetre}
    return {"etat": "traitement_anterieur_inconnu", "motif": "Aucune décision du dossier ne cite ces passages. Cela ne prouve pas qu'ils n'ont jamais été examinés.", **perimetre}


def par_cle(ctx: Ctx, k: str) -> depot.Vue | None:
    return next((v for v in depot.lister(ctx, CATEGORIE) if v.donnees["cle"] == k), None)


def proposer(op, *, question: str, premisses: list[str], documente: list[str], inconnu: list[str], action: dict, consequences: dict, explication_ordinaire: str, affaiblirait: str, motif: str,
             deduit: list[str] = (), actes: list[str] = (), periode: str | None = None, decision_anterieure: str | None = None, hypotheses: list[str] = (), decharge: str | None = None,
             urgence_conservation: str | None = None, parametres: dict | None = None) -> dict:
    """Crée la piste, ou complète celle qui demande déjà la même chose. Rend {code, etat, nouvelle}."""
    ctx = op.ctx
    ps = []
    for r in dict.fromkeys(premisses):
        ps.append(op.citer(r) if ":" in r else {"ref": op.objet(r).code, "texte": None})
    for h in hypotheses:
        op.objet(h, "H")
    if decision_anterieure:
        op.objet(decision_anterieure)
    k, emp = cle(action, question), empreinte(ps, decision_anterieure, consequences)
    familles = sorted({f for p in ps if ":" not in p["ref"] and (f := depot.objet(ctx, p["ref"]).donnees.get("famille"))})
    origine = {"module": op.definition.id, "fiche": op.art.code, "motif": motif, "parametres": parametres or {}}
    v = par_cle(ctx, k)
    deps = [p["ref"] for p in ps] + list(hypotheses) + ([decision_anterieure] if decision_anterieure else [])
    if v is None:
        d = {"question": question, "actes": list(actes), "periode": periode, "decision_anterieure": decision_anterieure, "hypotheses": list(hypotheses), "premisses": ps, "documente": documente,
             "deduit": list(deduit), "inconnu": inconnu, "origines": [origine], "familles": familles, "nouveaute": nouveaute(ctx, [p["ref"] for p in ps], decision_anterieure),
             "explication_ordinaire": explication_ordinaire, "decharge": decharge, "affaiblirait": affaiblirait, "action": action, "urgence_conservation": urgence_conservation,
             "consequences": consequences, "cle": k, "empreinte": emp}
        n = op.creer(CATEGORIE, d, titre=question[:200], etat="a_verifier", deps=deps)
        return {"code": n.code, "etat": "a_verifier", "nouvelle": True}
    d = dict(v.donnees)
    autres = [o for o in d["origines"] if (o["fiche"], o["motif"]) != (origine["fiche"], motif)]
    meme = d["empreinte"] == emp or set(p["ref"] for p in ps) <= {p["ref"] for p in d["premisses"]} and d["consequences"] == consequences
    if meme and len(autres) < len(d["origines"]):
        op.dependre(v.code)
        return {"code": v.code, "etat": v.objet.etat, "nouvelle": False}     # rien de neuf : pas de deuxième alerte
    fusion = {p["ref"]: p for p in [*d["premisses"], *ps]}
    d.update(premisses=list(fusion.values()), origines=[*autres, origine], documente=list(dict.fromkeys([*d["documente"], *documente])), inconnu=list(dict.fromkeys([*d["inconnu"], *inconnu])),
             familles=sorted({*d["familles"], *familles}), empreinte=emp, hypotheses=list(dict.fromkeys([*d["hypotheses"], *hypotheses])), actes=list(dict.fromkeys([*d["actes"], *actes])))
    change = not meme
    etat = "a_revoir" if change and v.objet.etat in ("rejetee", "close", "retenue", "en_attente") else v.objet.etat
    d["nouveaute"] = nouveaute(ctx, list(fusion), d["decision_anterieure"], sauf=v.code)
    anciennes = [x["ref"] for x in depot.dependances(ctx, v.code)]
    op.reviser(v.code, d, etat=etat, deps=list(dict.fromkeys([*anciennes, *deps])), motif=f"{op.definition.id} : {'prémisses changées' if change else 'même demande, autre motif'}", propager_impacts=False)
    return {"code": v.code, "etat": etat, "nouvelle": False}


def combler(op, code: str, par: list[str], motif: str) -> str:
    """Une pièce répond à la piste : elle passe à revoir. La lacune et la décision passées restent dans ses révisions."""
    v = op.objet(code, CATEGORIE)
    nouveaux = [p for p in par if p not in v.donnees["comblee_par"]]
    if not nouveaux:
        return v.objet.etat
    anciennes = [x["ref"] for x in depot.dependances(op.ctx, code)]
    op.reviser(code, {**v.donnees, "comblee_par": [*v.donnees["comblee_par"], *nouveaux]}, etat="a_revoir", deps=list(dict.fromkeys([*anciennes, *nouveaux])), motif=motif, propager_impacts=False)
    return "a_revoir"


TRANSITIONS = {"retenir": "retenue", "mettre_en_attente": "en_attente", "rejeter": "rejetee", "clore": "close", "rouvrir": "a_verifier"}


def decider(ctx: Ctx, code: str, decision: str, motif: str, reouverture: str | None, rev_base: int | None = None) -> depot.Vue:
    ctx.exiger(droits.DECIDER)
    v = depot.objet(ctx, code)
    if v.objet.categorie != CATEGORIE:
        raise Invalide(f"{code} n'est pas une piste.")
    if len(motif.strip()) < 5:
        raise Invalide("Une décision sur une piste doit être motivée.")
    if decision in ("rejeter", "clore", "mettre_en_attente") and not (reouverture or "").strip():
        raise Invalide("Indiquez la condition qui rouvrirait cette piste.")
    if decision == "rouvrir" and v.objet.etat not in ("rejetee", "close", "en_attente", "a_revoir"):
        raise Invalide("Cette piste est déjà ouverte.")
    d = {**v.donnees, "decision": {"decision": decision, "motif": motif.strip(), "reouverture": reouverture, "responsable": ctx.user.nom if ctx.user else None,
                                  "le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "precedente": v.donnees["decision"]}}
    return depot.reviser(ctx, code, d, rev_base=rev_base, etat=TRANSITIONS[decision], motif=f"{decision} : {motif.strip()}", propager_impacts=False)


def _accessible(d: dict) -> str:
    return "dans_le_dossier" if d["action"]["genre"] in ("relire", "controler", "clarifier") else "a_demander"


def presenter(ctx: Ctx, v: depot.Vue) -> dict:
    deps = depot.dependances(ctx, v.code)
    return {"code": v.code, "rev": v.objet.rev, "etat": v.objet.etat, "a_reexaminer": v.objet.a_reexaminer, "motif_reexamen": v.objet.motif_reexamen, "accessibilite": _accessible(v.donnees),
            "sources": sorted({x["source"] for x in deps if "source" in x}), "dependances_perimees": [x["ref"] for x in deps if x.get("perime")], "modifie_le": v.revision.cree_le.isoformat(),
            **{k: x for k, x in v.donnees.items() if k not in ("cle", "empreinte")}}


def liste(ctx: Ctx, **f) -> dict:
    """Toutes les pistes visibles après filtres, et zéro à trois vérifications en tête. Aucune place n'est remplie pour faire nombre."""
    toutes = [presenter(ctx, v) for v in depot.lister(ctx, CATEGORIE)]
    def garde(p):
        return ((not f.get("etat") or p["etat"] == f["etat"]) and (not f.get("nouveaute") or p["nouveaute"]["etat"] == f["nouveaute"]) and (not f.get("source") or f["source"] in p["sources"])
                and (not f.get("accessibilite") or p["accessibilite"] == f["accessibilite"]) and (not f.get("acte") or any(_plat(f["acte"]) in _plat(a) for a in [*p["actes"], p["question"]]))
                and (not f.get("periode") or _plat(f["periode"]) in _plat(p["periode"])) and (f.get("objection") is None or bool(p["decharge"]) == f["objection"]))
    def eligible(p):
        c = p["consequences"]
        return (p["etat"] in ("a_verifier", "a_revoir", "retenue") and not p["a_reexaminer"] and p["nouveaute"]["etat"] != "deja_traite" and _plat(c["favorable"]) != _plat(c["defavorable"])
                and bool(p["decision_anterieure"] or p["hypotheses"] or p["actes"]))
    tete = sorted(filter(eligible, toutes), key=lambda p: (p["etat"] != "a_revoir", p["nouveaute"]["etat"] != "nouveau_depuis_la_decision", p["decision_anterieure"] is None, p["accessibilite"] != "dans_le_dossier", p["code"]))[:3]
    for p in tete:
        p["pourquoi"] = [t for c, t in ((p["etat"] == "a_revoir", "une pièce ou une prémisse a changé"), (p["nouveaute"]["etat"] == "nouveau_depuis_la_decision", "élément nouveau depuis la décision"),
                                        (p["decision_anterieure"], f"peut changer {p['decision_anterieure']}"), (p["accessibilite"] == "dans_le_dossier", "réalisable avec les pièces présentes")) if c] or ["issue favorable et défavorable conduisent à des décisions différentes"]
    return {"prioritaires": tete, "urgences_de_conservation": [{"code": p["code"], "urgence": p["urgence_conservation"]} for p in toutes if p["urgence_conservation"] and p["etat"] not in ("rejetee", "close")],
            "total": len(toutes), "pistes": [p for p in toutes if garde(p)], "avertissement": "Une piste est une vérification à faire, pas une accusation."}


