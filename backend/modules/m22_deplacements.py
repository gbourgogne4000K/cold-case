"""M22 • Rejouer les déplacements dans un graphe temporel de lieux. Un itinéraire compatible n'est pas un itinéraire suivi."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import temps, trajets
from backend.analysis.exact import Exact, exact, rendre
from backend.domain.erreurs import Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import CITATION, Duree, Heure, Justifie, appui, calculer
from backend.modules.reserves import (
    PAR_HYPOTHESE,
    TENSION,
    lisible,
    nuancer,
    raisons_du_passage,
)

# --- M22.1 -----------------------------------------------------------------------------------------


class Lieu(Entree):
    nom: str = Field(min_length=1, title="Lieu")
    niveau: str = Field("0", title="Niveau")
    zone: str | None = Field(None, title="Zone du plan M21")
    x: Exact | None = Field(None, title="x")
    y: Exact | None = Field(None, title="y")


class PeriodeAcces(Justifie):
    debut: Heure = Field(title="De")
    fin: Heure = Field(title="à")
    etat: Literal["ouvert", "ferme", "inconnu"] = Field(title="État")


class Passage(Justifie):
    nom: str = Field(min_length=1, title="Passage")
    de: str = Field(title="De")
    vers: str = Field(title="À")
    sens_unique: bool = Field(False, title="Sens unique")
    duree: Duree | None = Field(None, title="Durée de traversée", description="Ou bien une distance et une vitesse")
    distance: Exact | None = Field(None, title="Distance (m)")
    vitesse: Exact | None = Field(None, title="Vitesse (m/s)", description="Une vitesse est une hypothèse de calcul")
    toujours_ouvert: bool = Field(False, title="Accès permanent attesté")
    acces: list[PeriodeAcces] = Field([], title="Accès par période", description="Une période non décrite reste inconnue")


class Relier(Entree):
    scene: str | None = Field(None, title="Plan M21", json_schema_extra={"widget": "ref:SCENE"})
    lieux: list[Lieu] = Field(min_length=2, title="Lieux")
    passages: list[Passage] = Field(min_length=1, title="Passages")


@operation("M22.1", Relier)
def relier(op: Op, e: Relier) -> Sortie:
    noms = {x.nom for x in e.lieux}
    if len(noms) != len(e.lieux) or len({p.nom for p in e.passages}) != len(e.passages):
        raise Invalide("Deux lieux ou deux passages portent le même nom.")
    if e.scene:
        sc = op.objet(e.scene, "SCENE").donnees
        zones = {z["nom"]: z["niveau"] for z in sc["zones"]}
        for x in e.lieux:
            if x.zone is not None and zones.get(x.zone) != x.niveau:
                raise Invalide(f"« {x.nom} » : la zone {x.zone} n'est pas au niveau {x.niveau} du plan {e.scene}.")
    lignes, inconnus = [], []
    for p in e.passages:
        if {p.de, p.vers} - noms or p.de == p.vers:
            raise Invalide(f"Passage « {p.nom} » : lieux inconnus ou identiques.")
        if (p.duree is None) == (p.distance is None or p.vitesse is None) or (p.duree is not None and p.vitesse is not None):
            raise Invalide(f"Passage « {p.nom} » : donnez une durée, ou une distance et une vitesse.")
        if p.duree is None and (exact(p.vitesse) <= 0 or exact(p.distance) < 0):
            raise Invalide(f"Passage « {p.nom} » : distance ou vitesse impossible.")
        if p.toujours_ouvert and p.acces:
            raise Invalide(f"Passage « {p.nom} » : permanent ou par période, pas les deux.")
        acces = []
        for a in sorted(p.acces, key=lambda a: exact(a.debut)):
            if exact(a.fin) < exact(a.debut) or (acces and exact(a.debut) < exact(acces[-1]["fin"])):
                raise Invalide(f"Passage « {p.nom} » : périodes inversées ou qui se recouvrent.")
            acces.append({"debut": a.debut, "fin": a.fin, "etat": a.etat, **(appui(op, a, f"Accès de « {p.nom} »") if a.etat != "inconnu" else {"ref": None, "hypothese": False})})
        if not p.toujours_ouvert and not acces:
            inconnus.append(p.nom)
        lignes.append({"id": p.nom, "de": p.de, "vers": p.vers, "sens_unique": p.sens_unique, "duree": p.duree if p.duree is not None else rendre(exact(p.distance) / exact(p.vitesse)),
                       "distance_m": p.distance, "vitesse": p.vitesse, "toujours_ouvert": p.toujours_ouvert, "acces": acces, **appui(op, p, f"Passage « {p.nom} »")})
    return Sortie({"scene": e.scene, "lieux": [x.model_dump() for x in e.lieux], "passages": lignes}, "partielle" if inconnus else "realisee",
                  f"Accès inconnu à l'époque pour : {', '.join(inconnus)}" if inconnus else "", titre=f"Déplacements entre {len(noms)} lieux")


def _passages(s1: dict, optimiste: bool) -> list[dict]:
    """Passages pour le moteur. Strict : seules les ouvertures attestées comptent. Optimiste : tout ce qui n'est pas attesté fermé est tenté."""
    res = []
    for p in s1["passages"]:
        ouvertures = None
        if not p["toujours_ouvert"]:
            if optimiste:
                ouvertures, t = [], 0
                for a in p["acces"]:
                    if a["etat"] == "ferme":
                        ouvertures.append([t, a["debut"]])
                        t = a["fin"]
                ouvertures.append([t, 10 * 86400])
            else:
                ouvertures = _joindre([[a["debut"], a["fin"]] for a in p["acces"] if a["etat"] == "ouvert"])
        res.append({"id": p["id"], "de": p["de"], "vers": p["vers"], "duree": p["duree"], "sens_unique": p["sens_unique"], "acces": ouvertures})
    return res


def _joindre(ps: list[list]) -> list[list]:
    """Deux ouvertures qui se touchent n'en font qu'une : une traversée peut passer de l'une à l'autre."""
    from backend.analysis.plages import union
    return [rendre(list(x)) for x in union([(exact(a), exact(b)) for a, b in ps], continu=True)]


def _supposes(s1: dict) -> list[str]:
    noms = [p["id"] for p in s1["passages"] if p.get("hypothese") or any(a.get("hypothese") for a in p["acces"])]
    return [f"passages {PAR_HYPOTHESE} : {', '.join(noms)}"] if noms else []


# --- M22.2 -----------------------------------------------------------------------------------------

class Repere(Entree):
    personne: str = Field(min_length=1, title="Personne")
    lieu: str = Field(title="Lieu")
    au_plus_tot: Heure = Field(title="Au plus tôt")
    au_plus_tard: Heure = Field(title="Au plus tard")
    presence: Literal["entree_dans_le_lieu", "regard_depuis_le_seuil", "examen_complet"] = Field(title="Nature", description="Regarder depuis le seuil ne veut pas dire entrer")
    seuil: str | None = Field(None, title="Lieu d'où l'on regarde", description="Obligatoire pour un regard depuis le seuil")
    citation: str = Field(title="Passage", json_schema_extra=CITATION)


class Suivi(Entree):
    personne: str = Field(title="Personne")
    passage: str = Field(title="Passage emprunté")
    citation: str = Field(title="Pièce qui l'atteste", json_schema_extra=CITATION)


class Tracer(Entree):
    reperes: list[Repere] = Field(min_length=1, title="Repères documentés")
    passages_attestes: list[Suivi] = Field([], title="Passages attestés")


@operation("M22.2", Tracer)
def tracer(op: Op, e: Tracer) -> Sortie:
    s1 = op.section(1)
    lieux, ids, strict, large = {x["nom"] for x in s1["lieux"]}, {p["id"] for p in s1["passages"]}, _passages(s1, False), _passages(s1, True)
    par: dict[str, list] = {}
    for r in e.reperes:
        if r.lieu not in lieux or (r.seuil and r.seuil not in lieux):
            raise Invalide(f"Lieu inconnu dans un repère de {r.personne}.")
        if exact(r.au_plus_tard) < exact(r.au_plus_tot):
            raise Invalide(f"Repère de {r.personne} à « {r.lieu} » : bornes inversées.")
        if (r.presence == "regard_depuis_le_seuil") != (r.seuil is not None):
            raise Invalide("Un regard depuis le seuil indique d'où l'on regarde, les autres présences non.")
        c = op.citer(r.citation)
        par.setdefault(r.personne, []).append({**r.model_dump(), "citation": c["ref"], "position": r.seuil or r.lieu, "non_etablie": raisons_du_passage(c["texte"], [r.au_plus_tot, r.au_plus_tard])})
    attestes: dict[str, dict] = {}
    for a in e.passages_attestes:
        if a.passage not in ids:
            raise Invalide(f"Passage inconnu : {a.passage}.")
        attestes.setdefault(a.personne, {})[a.passage] = op.citer(a.citation)["ref"]
    personnes, alertes = [], []
    for qui, rs in par.items():
        rs.sort(key=lambda r: (exact(r["au_plus_tot"]), exact(r["au_plus_tard"])))
        segments = []
        for a, b in zip(rs, rs[1:], strict=False):
            dispo = exact(b["au_plus_tard"]) - exact(a["au_plus_tot"])
            etapes = [{"lieu": a["position"]}, {"lieu": b["position"]}]
            au_plus_tot = {n: trajets.plus_court(g, etapes, a["au_plus_tot"]) for n, g in (("strict", strict), ("large", large))}
            ok = {n: x["atteignable"] and exact(x["arrivee"]) <= exact(b["au_plus_tard"]) for n, x in au_plus_tot.items()}
            chemins = trajets.itineraires(large, a["position"], b["position"], 20)
            prouves = [c["passages"] for c in chemins["itineraires"] if c["passages"] and set(c["passages"]) <= set(attestes.get(qui, {}))]
            nature = "sur_place" if a["position"] == b["position"] else "documente" if prouves else "possible" if ok["strict"] else "possible_si_acces_inconnus" if ok["large"] else "impossible"
            vagues = [*a["non_etablie"], *b["non_etablie"]]
            if prouves and not ok["large"] or nature == "impossible":
                alertes.append(f"{qui} : de {a['position']} à {b['position']}, {temps.afficher_duree(dispo)} au plus ne suffisent pas. Repère, identité ou accès à revoir."
                               + (f" Tension seulement, heure non établie : {', '.join(vagues)}." if vagues else ""))
            nature = TENSION if nature == "impossible" and vagues else nature
            segments.append({"de": a["position"], "vers": b["position"], "nature": nature, "disponible_max": rendre(dispo), "itineraires": prouves or [c["passages"] for c in chemins["itineraires"]],
                             "autres_possibles": bool(chemins["partiel"]) or len(chemins["itineraires"]) > 1, "refs": [a["citation"], b["citation"], *(attestes[qui][p] for c in prouves for p in c)]})
        entres = [r["lieu"] for r in rs if r["presence"] != "regard_depuis_le_seuil"]
        personnes.append({"personne": qui, "reperes": rs, "segments": segments, "lieux_visites": list(dict.fromkeys(entres)),
                          "examines": [r["lieu"] for r in rs if r["presence"] == "examen_complet"],
                          "vus_sans_entrer": [r["lieu"] for r in rs if r["presence"] == "regard_depuis_le_seuil" and r["lieu"] not in entres]})
    op.calcul("parcours", trajets.VERSION, {"passages": strict, "larges": large, "reperes": par}, {"segments": {p["personne"]: [s["nature"] for s in p["segments"]] for p in personnes}},
              "Segments entre repères", reserves=[*[f"heure non établie pour {q} à « {r['lieu']} » ({', '.join(r['non_etablie'])})" for q, rs in par.items() for r in rs if r["non_etablie"]], *_supposes(s1)])
    return Sortie({"personnes": personnes}, alertes=alertes)


# --- M22.3 -----------------------------------------------------------------------------------------

class Tache(Justifie):
    nom: str = Field(min_length=1, title="Arrêt ou tâche")
    personne: str = Field(title="Personne")
    lieu: str | None = Field(None, title="Lieu")
    min: Duree = Field(title="Au moins")
    max: Duree | None = Field(None, title="Au plus", description="Vide si inconnu")
    parallele: str | None = Field(None, title="Groupe d'actions parallèles", description="Même groupe : actions menées en même temps par cette personne. Vide : successives")


class Parcours(Entree):
    nom: str = Field(min_length=1, title="Itinéraire")
    personne: str = Field(title="Personne")
    depart: str = Field(title="Lieu de départ")
    passages: list[str] = Field(min_length=1, title="Passages, dans l'ordre")
    taches: list[Tache] = Field([], title="Arrêts et tâches")


class Additionner(Entree):
    parcours: list[Parcours] = Field(min_length=1, title="Itinéraires")


@operation("M22.3", Additionner)
def additionner(op: Op, e: Additionner) -> Sortie:
    s1 = op.section(1)
    passages, res = {p["id"]: p for p in s1["passages"]}, []
    if len({p.nom for p in e.parcours}) != len(e.parcours):
        raise Invalide("Deux itinéraires portent le même nom.")
    for p in e.parcours:
        lieu, marche, segments, lieux = p.depart, exact(0), [], [p.depart]
        if lieu not in {x["nom"] for x in s1["lieux"]}:
            raise Invalide(f"Lieu de départ inconnu : {lieu}.")
        for n in p.passages:
            x = passages.get(n)
            if x is None or lieu not in (x["de"], x["vers"]) or (x["sens_unique"] and lieu != x["de"]):
                raise Invalide(f"« {p.nom} » : « {n} » ne part pas de {lieu}.")
            suiv = x["vers"] if x["de"] == lieu else x["de"]
            segments.append({"passage": n, "de": lieu, "vers": suiv, "duree": x["duree"]})
            marche, lieu = marche + exact(x["duree"]), suiv
            lieux.append(lieu)
        if len({t.nom for t in p.taches}) != len(p.taches):
            raise Invalide(f"« {p.nom} » : deux tâches portent le même nom.")
        for t in p.taches:
            if t.lieu is not None and t.lieu not in lieux:
                raise Invalide(f"« {t.nom} » se passe à « {t.lieu} », hors de l'itinéraire « {p.nom} ».")
            if t.parallele and len({(x.lieu) for x in p.taches if x.parallele == t.parallele and x.personne == t.personne}) > 1:
                raise Invalide(f"Groupe « {t.parallele} » : une même personne ne mène pas des actions parallèles dans deux lieux.")
        taches = [{**t.model_dump(exclude={"citation", "hypothese"}), **appui(op, t, f"« {t.nom} »")} for t in p.taches]
        cumul = calculer(trajets.duree_taches, taches)
        siennes = cumul.get(p.personne, {"min": 0, "max": 0, "blocs": []})
        res.append({"nom": p.nom, "personne": p.personne, "depart": p.depart, "arrivee": lieu, "passages": p.passages, "segments": segments, "marche": rendre(marche), "taches": taches,
                    "arrets": siennes, "autres_personnes": {k: v for k, v in cumul.items() if k != p.personne}, "total_min": rendre(marche + exact(siennes["min"])),
                    "total_max": None if siennes["max"] is None else rendre(marche + exact(siennes["max"]))})
    op.calcul("durees", trajets.VERSION, {"parcours": [{k: r[k] for k in ("nom", "segments", "taches")} for r in res]},
              {"totaux": [[r["nom"], r["total_min"], r["total_max"]] for r in res]}, "Décomposition des durées")
    return Sortie({"parcours": res}, alertes=[f"« {r['nom']} » : durée d'arrêt sans maximum connu, le total haut reste ouvert." for r in res if r["total_max"] is None])


# --- M22.4 -----------------------------------------------------------------------------------------

class Interruption(Entree):
    nom: str = Field(min_length=1, title="Interruption plausible")
    duree: Duree = Field(title="Durée")


class Eprouver(Justifie):
    depart_min: Heure = Field(title="Départ au plus tôt", description="Repère indépendant avant le trajet")
    arrivee_max: Heure = Field(title="Arrivée au plus tard", description="Repère indépendant après le trajet")
    interruptions: list[Interruption] = Field([], title="Interruptions à essayer")


def _rejouer(s1: dict, r: dict, depart, fin, plus=0) -> dict:
    """Rejoue l'itinéraire : arrêts comptés au lieu indiqué, sinon au départ. Strict d'abord, puis en supposant ouverts les accès inconnus."""
    arrets: dict = {}
    blocs = {n: b for b in r["arrets"]["blocs"] for n in b["taches"]}
    comptes = set()
    for t in r["taches"]:
        if t["personne"] == r["personne"] and id(blocs[t["nom"]]) not in comptes:
            comptes.add(id(blocs[t["nom"]]))
            lieu = t["lieu"] or r["depart"]
            arrets[lieu] = arrets.get(lieu, 0) + exact(blocs[t["nom"]]["min"])
    arrets[r["depart"]] = arrets.get(r["depart"], 0) + exact(plus)
    strict, large = (trajets.evaluer(_passages(s1, o), r["passages"], r["depart"], depart, arrets, fin) for o in (False, True))
    return {**(strict if strict["compatible"] else large), "sous_reserve_d_acces": large["compatible"] and not strict["compatible"]}


@operation("M22.4", Eprouver)
def eprouver(op: Op, e: Eprouver) -> Sortie:
    s1, s3 = op.section(1), op.section(3)
    if exact(e.arrivee_max) < exact(e.depart_min):
        raise Invalide("L'arrivée au plus tard précède le départ au plus tôt.")
    source, lignes = appui(op, e, "Repères avant et après"), []
    vagues = ([PAR_HYPOTHESE] if e.hypothese else []) + (raisons_du_passage(op.citer(e.citation)["texte"], [e.depart_min, e.arrivee_max]) if e.citation else [])
    taches = [f"« {t['nom']} »" for r in s3["parcours"] for t in r["taches"] if t["hypothese"]]
    reserves = [*([f"heures de départ et d'arrivée non établies ({', '.join(vagues)})"] if vagues else []), *_supposes(s1),
                *([f"arrêts et tâches {PAR_HYPOTHESE} : {', '.join(dict.fromkeys(taches))}"] if taches else [])]
    for r in s3["parcours"]:
        for nom, duree in [("sans interruption", 0), *((i.nom, i.duree) for i in e.interruptions)]:
            x = _rejouer(s1, r, e.depart_min, e.arrivee_max, duree)
            lignes.append({"parcours": r["nom"], "interruption": nom, "compatible": x["compatible"], "verdict": "compatible" if x["compatible"] else nuancer("incompatible", vagues), "sous_reserve_d_acces": x["sous_reserve_d_acces"], "fin_au_plus_tot": x["fin"],
                           "marge": rendre(exact(e.arrivee_max) - exact(x["fin"])) if x["compatible"] else None, "violation": x["violation"], "segments": x["segments"]})
    op.calcul("parcours", trajets.VERSION, {"passages": _passages(s1, False), "parcours": s3["parcours"], "depart": e.depart_min, "fin": e.arrivee_max,
                                            "interruptions": [i.model_dump() for i in e.interruptions]},
              {"essais": [[x["parcours"], x["interruption"], x["compatible"], x["fin_au_plus_tot"]] for x in lignes]}, "Itinéraires dans la fenêtre", reserves=reserves)
    bons = sorted({x["parcours"] for x in lignes if x["compatible"]})
    return Sortie({"fenetre": [e.depart_min, e.arrivee_max], "disponible": rendre(exact(e.arrivee_max) - exact(e.depart_min)), "source": source, "reserves": reserves, "essais": lignes, "parcours_compatibles": bons,
                   "itineraire_realise": None, "portee": "Compatible avec la fenêtre ne veut pas dire suivi, même si un seul itinéraire reste."})


# --- M22.5 -----------------------------------------------------------------------------------------

class Obliger(Entree):
    de: str = Field(title="Lieu de départ")
    vers: str = Field(title="Lieu d'arrivée")


@operation("M22.5", Obliger)
def obliger(op: Op, e: Obliger) -> Sortie:
    s1, s4 = op.section(1), op.section(4)
    if {e.de, e.vers} - {x["nom"] for x in s1["lieux"]} or e.de == e.vers:
        raise Invalide("Choisissez deux lieux différents du graphe.")
    depart, fin = s4["fenetre"]
    large, strict = _passages(s1, True), _passages(s1, False)
    o = trajets.points_obliges(large, e.de, e.vers, depart, fin)
    if not o["possible"]:
        raise Invalide(f"Aucun parcours de {e.de} à {e.vers} ne tient dans cette fenêtre, même en supposant ouverts les accès inconnus.")
    tous = trajets.itineraires(large, e.de, e.vers)
    echec, bon = None, None
    for c in tous["itineraires"]:
        x = trajets.evaluer(large, c["passages"], e.de, depart, None, fin)
        if x["compatible"]:
            bon = bon or {"passages": c["passages"], "lieux": c["lieux"], "fin": x["fin"]}
        elif echec is None:
            echec = {"passages": c["passages"], "lieux": c["lieux"], "violation": x["violation"], "fin": x["fin"]}
    if echec is None:  # un itinéraire déjà essayé en M22.4 peut servir de variante rejetée, arrêts compris
        rejet = next((x for x in s4["essais"] if not x["compatible"]), None)
        echec = rejet and {"passages": [s["passage"] for s in rejet["segments"] if s["type"] == "passage"], "lieux": None, "violation": rejet["violation"], "fin": rejet["fin_au_plus_tot"],
                           "depuis": f"{rejet['parcours']}, {rejet['interruption']}"}
    op.calcul("points_obliges", trajets.VERSION, {"passages": large, "de": e.de, "vers": e.vers, "depart": depart, "fin": fin}, o, "Lieux obligés et facultatifs",
              reserves=s4.get("reserves", []))
    certains = trajets.points_obliges(strict, e.de, e.vers, depart, fin)["possible"]
    motifs = (["Aucune variante essayée n'échoue : élargissez le graphe ou ajoutez des interruptions en M22.4"] if echec is None else []) + (["Énumération des itinéraires limitée"] if tous["partiel"] else [])
    return Sortie({"de": e.de, "vers": e.vers, "obliges": o["obliges"], "facultatifs": o["facultatifs"], "hors_atteinte": o["hors_atteinte"], "variante_retenue": bon, "variante_rejetee": echec,
                   "acces_attestes_suffisants": certains}, "partielle" if motifs else "realisee", ". ".join(motifs),
                  [] if certains else ["Ce résultat suppose ouverts des passages dont l'accès n'est pas attesté."])


@vues("M22")
def _vues(art: Artefact) -> list[dict]:
    s1, s2, s3, s4, s5 = (art.sortie(k) for k in range(1, 6))
    if not s1:
        return []
    attestes = {p for x in (s2 or {}).get("personnes", []) for s in x["segments"] if s["nature"] == "documente" for c in s["itineraires"] for p in c}
    obl = set((s5 or {}).get("obliges", []))
    res = [{"type": "graphe", "titre": "Lieux et passages", "noeuds": [{"id": x["nom"], "libelle": x["nom"] + (" (obligé)" if x["nom"] in obl else ""), "type": "oblige" if x["nom"] in obl else "lieu"} for x in s1["lieux"]],
            "aretes": [{"de": p["de"], "vers": p["vers"], "libelle": f"{p['id']}, {temps.afficher_duree(p['duree'])}", "type": "atteste" if p["id"] in attestes else "possible",
                        "incertain": not p["toujours_ouvert"] and not any(a["etat"] == "ouvert" for a in p["acces"])} for p in s1["passages"]]}]
    places = {x["nom"]: x for x in s1["lieux"] if x["x"] is not None and x["y"] is not None}
    if places:
        res.append({"type": "plan", "titre": "Parcours sur le plan", "unite": "unité du plan", "niveaux": sorted({x["niveau"] for x in s1["lieux"]}),
                    "points": [{"id": n, "x": x["x"], "y": x["y"], "niveau": x["niveau"], "libelle": n} for n, x in places.items()],
                    "segments": [{"de": [places[p["de"]]["x"], places[p["de"]]["y"]], "a": [places[p["vers"]]["x"], places[p["vers"]]["y"]], "type": "passage", "libelle": p["id"],
                                  "suppose": p["id"] not in attestes, "niveau": places[p["de"]]["niveau"]} for p in s1["passages"] if p["de"] in places and p["vers"] in places], "zones": []})
    if s3:
        res.append({"type": "tableau", "titre": "Décomposition du temps", "colonnes": ["Itinéraire", "Marche", "Arrêts et tâches", "Total au moins"],
                    "lignes": [[r["nom"], temps.afficher_duree(r["marche"]), temps.afficher_duree(r["arrets"]["min"]), temps.afficher_duree(r["total_min"])] for r in s3["parcours"]]})
    if s4:
        res.append({"type": "tableau", "titre": "Essais dans la fenêtre", "colonnes": ["Itinéraire", "Interruption", "Résultat", "Contrainte violée"], "lignes": [
            [x["parcours"], x["interruption"], {"etat": (v := x.get("verdict") or ("compatible" if x["compatible"] else "incompatible")), "texte": "compatible si accès ouverts" if x["sous_reserve_d_acces"] and x["compatible"]
                                                else lisible(v)}, x["violation"] and x["violation"]["texte"]] for x in s4["essais"]]})
        if s4.get("reserves"):
            res.append({"type": "liste", "titre": "Réserves de ce calcul", "elements": s4["reserves"]})
        pire = next((x for x in s4["essais"] if x["compatible"]), None)
        if pire:
            res.append({"type": "frise", "titre": f"Un déroulement possible : {pire['parcours']}", "origine": None, "unite": "s", "pistes": [{"nom": pire["parcours"], "elements": [
                {"libelle": s.get("passage") or f"arrêt à {s['lieu']}", "min": s["debut"], "max": s["fin"], "suppose": True} for s in pire["segments"]]}]})
    return res
