"""M12 • Reconstituer la dernière période documentée. La personne, ses appareils et les récits restent sur des lignes distinctes."""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

Genre = Literal["contact_direct", "signe_attribue", "activite_appareil", "evenement_inhabituel", "signalement"]
LIB = {"contact_direct": "Contact direct", "signe_attribue": "Signe attribué", "activite_appareil": "Activité d'un appareil", "evenement_inhabituel": "Événement inhabituel", "signalement": "Signalement"}
CARACTERE = re.compile(r"\b(menteu|instable|dépressi|volage|paresseu|étrange|bizarre|immature|sérieu[xs]e?|gentil|agressi|fragile|caractérie)", re.I)
C = {"widget": "citation"}


class Habitude(Entree):
    activite: str = Field(min_length=3, title="Activité ou habitude pertinente")
    frequence: str = Field(min_length=2, title="Fréquence ou horaire, tel que décrit")
    citation: str = Field(title="Passage daté", json_schema_extra=C)
    utilite: str = Field(min_length=5, title="En quoi elle sert à dater la dernière période")


class Habitudes(Entree):
    habitudes: list[Habitude] = Field(default=[], title="Habitudes")
    aucune_documentee: bool = Field(default=False, title="Aucune habitude documentée")


@operation("M12.1", Habitudes)
def habitudes(op: Op, e: Habitudes) -> Sortie:
    if not e.habitudes and not e.aucune_documentee:
        raise EnAttente("Citez les habitudes datées utiles, ou indiquez qu'aucune n'est documentée.")
    for h in e.habitudes:
        if CARACTERE.search(h.activite) or CARACTERE.search(h.utilite):
            raise Invalide(f"« {h.activite} » porte un jugement de caractère : décrivez une activité observée.")
    return Sortie({"habitudes": [{**h.model_dump(), "citation": op.citer(h.citation)["ref"]} for h in e.habitudes], "aucune_documentee": not e.habitudes},
                  titre="Dernière période documentée")


class Point(Entree):
    genre: Genre = Field(title="Genre")
    evenement: str = Field(title="Événement", json_schema_extra={"widget": "ref:E"})
    citation: str = Field(title="Passage", json_schema_extra=C)
    appareil: str | None = Field(None, title="Appareil, pour une activité technique")


class Points(Entree):
    points: list[Point] = Field(min_length=1, title="Points de la dernière période")


def _bornes(op: Op, code: str) -> dict:
    """Heure de référence : la calibration courante de l'horloge s'applique, une seule fois."""
    from backend.modules.m18_horloges import lire_evenement
    x = lire_evenement(op, code)
    b = x["reference"].json()
    return {"origine": x["origine"], "min": None if b["min"] is None else str(b["min"]), "max": None if b["max"] is None else str(b["max"]), "libelle": x["libelle"]}


def _derniers(ps: list[dict]) -> list[str]:
    """Le plus tardif, avec tous ceux dont l'intervalle le recouvre encore. Une borne haute inconnue peut toujours être la dernière."""
    datees = [p for p in ps if p["min"] is not None]
    if not datees:
        return [p["evenement"] for p in ps]
    seuil = max(Fraction(p["min"]) for p in datees)
    return [p["evenement"] for p in ps if p["max"] is None or Fraction(p["max"]) >= seuil]


def _premiers(ps: list[dict]) -> list[str]:
    datees = [p for p in ps if p["max"] is not None]
    if not datees:
        return [p["evenement"] for p in ps]
    seuil = min(Fraction(p["max"]) for p in datees)
    return [p["evenement"] for p in ps if p["min"] is None or Fraction(p["min"]) <= seuil]


def _points(op: Op) -> list[dict]:
    """Relit les bornes courantes : une horloge corrigée change la dernière période sans nouvelle saisie."""
    return [{**p, **_bornes(op, p["evenement"])} for p in op.section(2)["points"]]


@operation("M12.2", Points)
def points(op: Op, e: Points) -> Sortie:
    ps = []
    for p in e.points:
        if (p.genre == "activite_appareil") != bool(p.appareil):
            raise Invalide(f"{p.evenement} : une activité technique nomme son appareil, les autres points n'en portent pas.")
        ps.append({**p.model_dump(), "citation": op.citer(p.citation)["ref"], **_bornes(op, p.evenement)})
    if len({p["evenement"] for p in ps}) != len(ps):
        raise Invalide("Un événement ne peut pas figurer sous deux genres.")
    if len({p["origine"] for p in ps}) > 1:
        raise EnAttente("Ces événements n'ont pas la même origine de temps. Ramenez-les à une origine commune (M18).")
    par = {g: [p for p in ps if p["genre"] == g] for g in LIB}
    reperes = {"dernier_contact_direct": _derniers(par["contact_direct"]), "dernier_signe_attribue": _derniers(par["signe_attribue"]),
               "derniere_activite_appareil": _derniers(par["activite_appareil"]), "premier_evenement_inhabituel": _premiers(par["evenement_inhabituel"]), "premier_signalement": _premiers(par["signalement"])}
    return Sortie({"points": ps, "reperes": reperes}, "realisee" if par["contact_direct"] else "partielle", "" if par["contact_direct"] else "Aucun contact direct documenté.",
                  [f"{k.replace('_', ' ')} : plusieurs événements se recouvrent, aucun n'est privilégié." for k, v in reperes.items() if len(v) > 1])


class Verif(Entree):
    evenement: str = Field(title="Événement", json_schema_extra={"widget": "ref:E"})
    identite: Literal["etablie", "supposee", "inconnue"] = Field(title="Identité de la personne")
    appui_identite: str | None = Field(None, title="Passage qui l'établit", json_schema_extra=C)
    independant: bool | None = Field(None, title="Source indépendante des autres points")
    horloge_controlee: bool = Field(title="Horloge contrôlée")
    automatisme: Literal["exclu", "possible", "sans_objet"] = Field(title="Envoi programmé ou synchronisation automatique")


class Verifs(Entree):
    verifications: list[Verif] = Field(min_length=1, title="Vérifications")


@operation("M12.3", Verifs)
def verifs(op: Op, e: Verifs) -> Sortie:
    ps = {p["evenement"]: p for p in _points(op)}
    res = []
    for v in e.verifications:
        if v.evenement not in ps:
            raise Invalide(f"{v.evenement} ne figure pas parmi les points.")
        g = ps[v.evenement]["genre"]
        if v.identite == "etablie" and not v.appui_identite:
            raise Invalide(f"{v.evenement} : une identité établie doit citer son passage.")
        if g == "activite_appareil" and v.identite == "etablie" and v.automatisme != "exclu":
            raise Invalide(f"{v.evenement} : l'activité d'un appareil n'identifie personne tant qu'un automatisme reste possible.")
        if g in ("activite_appareil", "signe_attribue") and v.automatisme == "sans_objet":
            raise Invalide(f"{v.evenement} : dites si un envoi programmé ou automatique est possible.")
        solide = g == "contact_direct" and v.identite == "etablie" and v.horloge_controlee
        res.append({**v.model_dump(), "appui_identite": op.citer(v.appui_identite)["ref"] if v.appui_identite else None, "genre": g, "solide": solide})
    man = [c for c in ps if c not in {r["evenement"] for r in res}]
    return Sortie({"verifications": res}, "partielle" if man else "realisee", f"Points non vérifiés : {', '.join(man)}" if man else "")


class Projet(Entree):
    annonce: str = Field(min_length=3, title="Projet annoncé")
    citation: str = Field(title="Passage", json_schema_extra=C)
    observe: str | None = Field(None, title="Événement observé correspondant", json_schema_extra={"widget": "ref:E"})
    explication_ordinaire: str | None = Field(None, title="Changement ordinaire ou empêchement à vérifier")


class Projets(Entree):
    projets: list[Projet] = Field(default=[], title="Projets annoncés")
    fenetre_sans_couverture_min: int = Field(default=3600, ge=1, title="Signaler les trous d'au moins (s)")


@operation("M12.4", Projets)
def projets(op: Op, e: Projets) -> Sortie:
    ps = _points(op)
    res = []
    for p in e.projets:
        if p.observe:
            op.objet(p.observe, "E")
        elif not p.explication_ordinaire:
            raise EnAttente(f"« {p.annonce} » n'a pas été observé : indiquez le changement ordinaire à vérifier avant d'y voir une anomalie.")
        res.append({**p.model_dump(), "citation": op.citer(p.citation)["ref"], "situation": "observé" if p.observe else "non observé dans le corpus"})
    dat = sorted((p for p in ps if p["min"] is not None and p["max"] is not None), key=lambda p: Fraction(p["min"]))
    trous, fin = [], None
    for p in dat:
        if fin is not None and Fraction(p["min"]) - fin[0] >= e.fenetre_sans_couverture_min:
            trous.append({"apres": fin[1], "avant": p["evenement"], "debut": str(fin[0]), "fin": p["min"], "duree_s": str(Fraction(p["min"]) - fin[0])})
        if fin is None or Fraction(p["max"]) > fin[0]:
            fin = (Fraction(p["max"]), p["evenement"])
    return Sortie({"projets": res, "periodes_sans_couverture": trous, "constat": "Un projet non observé n'est pas un projet non réalisé."})


class Borne(Entree):
    premier_point_a_verifier: str = Field(min_length=5, title="Premier point à vérifier")
    piece_qui_preciserait: str = Field(min_length=3, title="Pièce qui préciserait l'intervalle")


@operation("M12.5", Borne)
def borne(op: Op, e: Borne) -> Sortie:
    vs = {v["evenement"]: v for v in op.section(3)["verifications"]}
    ps = _points(op)
    solides = [p for p in ps if vs.get(p["evenement"], {}).get("solide") and p["max"] is not None]
    if not solides:
        raise EnAttente("Aucun contact direct n'a une identité établie et une horloge contrôlée : la dernière borne solide reste inconnue.")
    der = _derniers(solides)
    seuil = max(Fraction(p["min"] if p["min"] is not None else p["max"]) for p in solides if p["evenement"] in der)
    tard = [{"evenement": p["evenement"], "genre": p["genre"], "motif": "activité technique non attribuée à une personne" if p["genre"] == "activite_appareil" else
             f"identité {vs.get(p['evenement'], {}).get('identite', 'non vérifiée')}"} for p in ps
            if p["evenement"] not in der and p["genre"] in ("contact_direct", "signe_attribue", "activite_appareil") and (p["max"] is None or Fraction(p["max"]) > seuil)]
    return Sortie({**e.model_dump(), "derniere_borne_solide": [{"evenement": p["evenement"], "min": p["min"], "max": p["max"], "origine": p["origine"]} for p in solides if p["evenement"] in der],
                   "plus_tardifs_contestes": tard, "suite": "ouverte"})


@vues("M12")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s2 := art.sortie(2):
        n = lambda x: None if x is None else float(Fraction(x))  # noqa: E731 - affichage seulement
        el = lambda p: {"libelle": p["libelle"], "min": n(p["min"]), "max": n(p["max"]), "ref": p["evenement"]}  # noqa: E731
        app = sorted({p["appareil"] for p in s2["points"] if p["appareil"]})
        res.append({"type": "frise", "titre": "Dernière période", "origine": s2["points"][0]["origine"], "unite": "s",
                    "pistes": [{"nom": "Personne, contacts directs", "elements": [el(p) for p in s2["points"] if p["genre"] == "contact_direct"]},
                               *({"nom": f"Appareil : {a}", "elements": [el(p) for p in s2["points"] if p["appareil"] == a]} for a in app),
                               {"nom": "Signes attribués et récits", "elements": [{**el(p), "suppose": True} for p in s2["points"] if p["genre"] in ("signe_attribue", "evenement_inhabituel", "signalement")]}]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Bornes", "colonnes": ["Repère", "Événement", "Remarque"],
                    "lignes": [["Dernière borne solide", {"ref": b["evenement"]}, "contact direct vérifié"] for b in s5["derniere_borne_solide"]] + [["Plus tardif, contesté", {"ref": t["evenement"]}, t["motif"]] for t in s5["plus_tardifs_contestes"]]})
        res.append({"type": "texte", "titre": "À vérifier d'abord", "paragraphes": [s5["premier_point_a_verifier"], f"Pièce : {s5['piece_qui_preciserait']}"]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Périodes sans couverture", "colonnes": ["Après", "Avant", "Durée (s)"], "lignes": [[{"ref": t["apres"]}, {"ref": t["avant"]}, t["duree_s"]] for t in s4["periodes_sans_couverture"]]})
    return res
