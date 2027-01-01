"""M15 • Comparer plusieurs observateurs d'un même micro-événement."""
from __future__ import annotations

from fractions import Fraction
from typing import Literal

from pydantic import Field

from backend.analysis import etats, geometrie, temps
from backend.analysis.exact import Exact, exact, rendre
from backend.documents import recits
from backend.documents.partage import citer, lignes, sans_jugement
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules import cadre
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

C = {"widget": "citation"}


class Obstacle(Entree):
    nom: str = Field(title="Obstacle")
    de: tuple[Exact, Exact] = Field(title="Début (x, y)")
    a: tuple[Exact, Exact] = Field(title="Fin (x, y)")


class Observateur(Entree):
    personne: str = Field(min_length=1, title="Observateur codé")
    assertion: str = Field(title="Ce qu'il dit", json_schema_extra={"widget": "ref:A"})
    debut: str = Field(title="Début", description="Date et heure, par exemple 2001-03-01T07:10", json_schema_extra={"widget": "heure"})
    fin: str | None = Field(None, title="Fin", description="Vide : un seul instant", json_schema_extra={"widget": "heure"})
    duree: Literal["pendant", "entre"] = Field("pendant", title="Sens des bornes", description="Il a regardé pendant toute la période, ou à un moment compris entre les deux")
    position: tuple[Exact, Exact] | None = Field(None, title="Position (x, y)")
    regarde: tuple[Exact, Exact] | None = Field(None, title="Point regardé (x, y)")
    demi_ouverture: Exact | None = Field(None, title="Demi-largeur vue à une unité de distance")
    portee: Exact | None = Field(None, title="Portée utile documentée")
    obstacles: list[Obstacle] = Field(default=[], title="Obstacles opaques connus")
    conditions: str | None = Field(None, title="Conditions de perception décrites", description="Éclairage, pluie, lunettes, attention")


class Placer(Entree):
    evenement: str = Field(min_length=3, title="Micro-événement")
    lieu: str = Field(min_length=2, title="Lieu")
    objet: str = Field(min_length=2, title="Objet observé")
    cible: tuple[Exact, Exact] | None = Field(None, title="Position de l'objet (x, y)")
    unite: str = Field("m", title="Unité du plan")
    observateurs: list[Observateur] = Field(min_length=2, title="Observateurs")


def _visibilite(o: Observateur, cible) -> dict:
    """Dégagement géométrique dans le plan. Il dit ce qui était possible, jamais ce qui a été perçu."""
    if o.position is None or cible is None:
        return {"etat": "inconnue", "motifs": ["position de l'observateur ou de l'objet inconnue"]}
    p, c = [exact(x) for x in o.position], [exact(x) for x in cible]
    if p == c:
        return {"etat": "possible", "motifs": []}
    motifs, limite = [], False
    d2 = sum(((a - b) ** 2 for a, b in zip(p, c, strict=True)), Fraction(0))
    if o.portee is not None and d2 > exact(o.portee) ** 2:
        motifs.append("objet au-delà de la portée documentée")
    if o.regarde is not None and o.demi_ouverture is not None:
        if [exact(x) for x in o.regarde] == p:
            raise Invalide(f"{o.personne} : le point regardé est sa propre position.")
        if not geometrie.dans_champ(p, [exact(a) - b for a, b in zip(o.regarde, p, strict=True)], o.demi_ouverture, c):
            motifs.append("objet hors du champ décrit")
    if o.obstacles:
        try:
            v = geometrie.visee([*p, 0], [*c, 0], [{"type": "mur", "nom": x.nom, "de": x.de, "a": x.a, "bas": -1, "haut": 1} for x in o.obstacles])
        except ValueError as err:
            raise Invalide(f"{o.personne} : {err}") from None
        motifs += [f"masqué par {n}" for n in v["bloquants"]]
        limite = bool(v["rasants"])
    return {"etat": "masquee" if motifs else "limite" if limite else "possible", "motifs": motifs or (["ligne de vue au ras d'un obstacle"] if limite else [])}


@operation("M15.1", Placer)
def placer(op: Op, e: Placer) -> Sortie:
    try:
        origine = min((o.debut for o in e.observateurs), key=lambda d: temps.secondes_entre(e.observateurs[0].debut, d))
        instants = [(temps.secondes_entre(origine, o.debut), temps.secondes_entre(origine, o.fin or o.debut)) for o in e.observateurs]
    except (ValueError, TypeError) as err:
        raise Invalide(f"Instant illisible ou fuseaux mélangés : {err}") from None
    res, manque, alertes, vus = [], {}, [], set()
    for o, (a, b) in zip(e.observateurs, instants, strict=True):
        if b < a:
            raise Invalide(f"{o.personne} : la fin précède le début.")
        v = op.objet(o.assertion, "A")
        if v.donnees["nature"] == "question":
            raise Invalide(f"{o.assertion} est le contenu d'une question : personne n'y observe rien.")
        if o.assertion in vus:
            raise Invalide(f"{o.assertion} est attribuée à deux observateurs.")
        vus.add(o.assertion)
        if v.donnees["locuteur"] and v.donnees["locuteur"] != o.personne:
            alertes.append(f"{o.assertion} est attribuée à {v.donnees['locuteur']} dans le dossier, et à {o.personne} ici.")
        c, al = citer(op, v.donnees["citation"])
        alertes += al
        vis = _visibilite(o, e.cible)
        absents = [n for n, x in (("position", o.position), ("direction du regard", o.regarde), ("ouverture du champ", o.demi_ouverture), ("portée", o.portee), ("conditions de perception", o.conditions)) if x is None]
        if absents:
            manque[o.personne] = absents
        res.append({"personne": o.personne, "assertion": o.assertion, "enonce": v.donnees["enonce"], "citation": c, "famille": v.donnees["famille"], "min": rendre(a), "max": rendre(b), "duree": o.duree if b > a else "pendant",
                    "position": o.position, "regarde": o.regarde, "obstacles": [x.model_dump() for x in o.obstacles], "conditions": o.conditions, "visibilite": vis, "inconnus": absents})
    op.calcul("champs_d_observation", geometrie.VERSION, {"cible": e.cible, "observateurs": [o.model_dump(mode="json") for o in e.observateurs]}, {x["personne"] + ":" + x["assertion"]: x["visibilite"] for x in res})
    alertes += [f"{x['personne']} : {', '.join(x['visibilite']['motifs'])}. Son récit suppose une autre position, un autre instant ou une autre source." for x in res if x["visibilite"]["etat"] == "masquee"]
    return Sortie({"evenement": e.evenement, "lieu": e.lieu, "objet": e.objet, "cible": e.cible, "unite": e.unite, "origine": origine, "observateurs": res, "conditions_inconnues": manque},
                  "partielle" if manque else "realisee", "Conditions de perception inconnues : " + " ; ".join(f"{p} ({', '.join(x)})" for p, x in manque.items()) + "." if manque else "", alertes, titre=f"Observateurs : {e.evenement[:150]}")


class Qualite(Entree):
    personne: str = Field(title="Observateur")
    assertion: str = Field(title="Assertion", json_schema_extra={"widget": "ref:A"})
    nature: Literal["observation_personnelle", "information_entendue", "souvenir_reconstruit", "conclusion", "inconnue"] = Field(title="Nature du propos")
    tient_de: str | None = Field(None, title="Tient l'information de", description="Code d'un autre observateur ou d'une autre personne")
    preuve: str | None = Field(None, title="Passage qui le montre", json_schema_extra=C)


class Separer(Entree):
    propos: list[Qualite] = Field(min_length=1, title="Nature de chaque propos")


@operation("M15.2", Separer)
def separer(op: Op, e: Separer) -> Sortie:
    obs = {(o["personne"], o["assertion"]): o for o in op.section(1)["observateurs"]}
    res, transmissions, alertes = {}, [], []
    for q in e.propos:
        o = obs.get((q.personne, q.assertion))
        if o is None:
            raise Invalide(f"{q.personne} et {q.assertion} ne figurent pas ensemble dans cette fiche.")
        ouie = [n["mots"] for n in recits.nuances(o["citation"]["texte"]) if n["nature"] == "ouï-dire"]
        if q.nature == "observation_personnelle" and (ouie or q.tient_de):
            raise Invalide(f"{q.assertion} : « {ouie[0] if ouie else q.tient_de} » renvoie à une information reçue. Ce n'est pas une observation personnelle.")
        if q.nature == "information_entendue" and not q.tient_de and not ouie:
            alertes.append(f"{q.assertion} : information entendue, sans personne ni mot du passage qui le montre.")
        if q.tient_de == q.personne:
            raise Invalide("Une personne ne tient pas une information d'elle-même.")
        preuve = op.citer(q.preuve)["ref"] if q.preuve else None
        if q.tient_de:
            transmissions.append({"de": q.tient_de, "vers": q.personne, "assertion": q.assertion, "preuve": preuve, "certitude": "etablie" if preuve else "possible"})
        res[q.assertion] = {"personne": q.personne, "assertion": q.assertion, "nature": q.nature, "tient_de": q.tient_de, "indices": ouie, "preuve": preuve}
    boucle = [t for t in transmissions if any(u["de"] == t["vers"] and u["vers"] == t["de"] for u in transmissions)]
    if boucle:
        alertes.append("Deux personnes disent tenir l'information l'une de l'autre : aucune origine n'est établie.")
    reste = [a for _, a in obs if a not in res] + [a for a, x in res.items() if x["nature"] == "inconnue"]
    return Sortie({"propos": list(res.values()), "transmissions": transmissions, "observations_personnelles": [a for a, x in res.items() if x["nature"] == "observation_personnelle"]},
                  "partielle" if reste else "realisee", f"Nature inconnue : {', '.join(reste)}." if reste else "", alertes)


class Etat(Entree):
    assertion: str = Field(title="Assertion", json_schema_extra={"widget": "ref:A"})
    etat: str = Field(min_length=2, title="État décrit", description="ouverte, fermée, présent, absent…")


class Continu(Entree):
    passage: str = Field(title="Passage qui atteste la surveillance", json_schema_extra=C)
    debut: str = Field(title="Début", json_schema_extra={"widget": "heure"})
    fin: str = Field(title="Fin", json_schema_extra={"widget": "heure"})
    etat: str = Field(min_length=2, title="État constaté pendant toute la période")


class Comparer(Entree):
    etats: list[Etat] = Field(min_length=1, title="État décrit par chacun")
    couverture_continue: list[Continu] = Field(default=[], title="Observation continue", description="Caméra, gardien resté sur place")


@operation("M15.3", Comparer)
def comparer(op: Op, e: Comparer) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    obs, natures = {o["assertion"]: o for o in s1["observateurs"]}, {x["assertion"]: x for x in s2["propos"]}
    dits = {}
    for x in e.etats:
        if x.assertion not in obs or x.assertion in dits:
            raise Invalide(f"{x.assertion} est absente de la fiche ou donnée deux fois.")
        if not recits.porte(obs[x.assertion]["citation"]["texte"], x.etat) and not recits.porte(obs[x.assertion]["enonce"], x.etat):
            raise Invalide(f"« {x.etat} » ne se lit ni dans le passage ni dans l'énoncé de {x.assertion}.")
        dits[x.assertion] = recits.sans_accent(x.etat).strip()
    noms = {recits.sans_accent(x.etat).strip(): x.etat for x in e.etats} | {recits.sans_accent(x.etat).strip(): x.etat for x in e.couverture_continue}
    points, ecartes, alertes = [], [], []
    for a, etat in dits.items():
        o = obs[a]
        if natures.get(a, {}).get("nature") in ("information_entendue", "conclusion"):
            ecartes.append({"assertion": a, "motif": "propos reçu ou déduit : il ne date pas un état"})
        elif o["visibilite"]["etat"] == "masquee":
            ecartes.append({"assertion": a, "motif": "l'objet n'était pas visible de sa position : " + ", ".join(o["visibilite"]["motifs"])})
        else:
            points.append({"ref": a, "min": exact(o["min"]), "max": exact(o["max"]), "sens": o["duree"], "etat": etat, "famille": o["famille"], "personne": o["personne"]})
    for c in e.couverture_continue:
        p = op.citer(c.passage)
        a, b = temps.secondes_entre(s1["origine"], c.debut), temps.secondes_entre(s1["origine"], c.fin)
        if b <= a:
            raise Invalide("Une observation continue a une durée.")
        points.append({"ref": p["ref"], "min": a, "max": b, "sens": "pendant", "etat": recits.sans_accent(c.etat).strip(), "famille": None, "personne": p["ref"]})
    transmis = {(t["de"], t["vers"]) for t in s2["transmissions"]}
    paires, conflit, jointures = [], set(), {}
    for i, x in enumerate(points):
        for y in points[i + 1:]:
            commun = [max(x["min"], y["min"]), min(x["max"], y["max"])]
            chevauche, sur = commun[0] <= commun[1], x["sens"] == y["sens"] == "pendant"
            # Deux périodes qui se suivent partagent leur borne : l'état change à cet instant, il ne se contredit pas.
            p = commun[0]
            bout_a_bout = p == commun[1] and not any(z["min"] < p < z["max"] for z in (x, y)) and any(z["min"] < z["max"] for z in (x, y))
            lies = (x["famille"] and x["famille"] == y["famille"]) or (x["personne"], y["personne"]) in transmis or (y["personne"], x["personne"]) in transmis
            if x["etat"] == y["etat"]:
                r = "reprise" if lies else "convergence"
                motif = "même origine : un seul appui" if lies else "même état décrit" + (", au même moment" if chevauche else ", à des moments différents")
            elif bout_a_bout and sur:
                r, motif = "changement_possible", "les deux périodes se touchent en un seul instant : l'objet a pu changer d'état à ce moment"
                avant, apres = (x, y) if x["min"] < p or y["max"] > p else (y, x)
                jointures |= {(avant["ref"], p): "fin", (apres["ref"], p): "debut"}
            elif chevauche and sur:
                r, motif = "desaccord", "deux états opposés pendant une période commune"
                conflit |= {x["ref"], y["ref"]}
            elif chevauche:
                r, motif = "ordre_indetermine", "les deux instants peuvent se succéder dans un sens ou dans l'autre"
            else:
                r, motif = "changement_possible", "aucune période commune : l'objet a pu changer d'état entre les deux"
            paires.append({"a": x["ref"], "b": y["ref"], "relation": r, "motif": motif, "periode_commune": [rendre(v) for v in commun] if chevauche else None,
                           "independance": "non" if lies else "distincte" if x["famille"] and y["famille"] else "inconnue"})
    # Une période observée en continu vaut deux constats, à son début et à sa fin.
    suite = []
    for x in points:
        if x["ref"] in conflit:
            continue
        bornes = [(x["min"], x["min"]), (x["max"], x["max"])] if x["sens"] == "pendant" and x["max"] > x["min"] else [(x["min"], x["max"])]
        suite += [{"instant_min": rendre(a), "instant_max": rendre(b), "etat": x["etat"], "ref": x["ref"], **({"borne": jointures[x["ref"], a]} if a == b and (x["ref"], a) in jointures else {})} for a, b in bornes]
    r = etats.encadrer(suite)
    op.calcul("changements_d_etat", etats.VERSION, {"observations": suite}, r)
    changements = [{**c, "avant": noms[c["avant"]], "apres": noms[c["apres"]], "entre": [temps.iso_depuis(s1["origine"], exact(c["min"])), temps.iso_depuis(s1["origine"], exact(c["max"]))], "heure": None,
                    "constat": "Un changement d'état entre ces deux vues suffit à concilier les récits. Son heure reste ouverte." if c["min"] != c["max"] else
                     "Un changement d'état à l'instant où les deux périodes se touchent suffit à concilier les récits."} for c in r["changements"]]
    if conflit:
        alertes.append("Deux états opposés sur une période commune : vérifiez l'objet, l'horloge et la position de chacun avant de conclure.")
    reste = sorted(set(obs) - set(dits))
    return Sortie({"etats": {a: noms[x] for a, x in dits.items()}, "paires": paires, "changements": changements, "ecartes": ecartes, "couverture_continue": bool(e.couverture_continue)},
                  "partielle" if reste else "realisee", f"État non renseigné : {', '.join(reste)}." if reste else "", alertes)


class Exterieur(Entree):
    passage: str = Field(title="Élément extérieur", json_schema_extra=C)
    famille: str | None = Field(None, title="Famille d'origine", json_schema_extra={"widget": "ref:G"})
    lieu: str = Field(title="Lieu concerné")
    objet: str = Field(title="Objet concerné")
    debut: str = Field(title="Début de la période attestée", json_schema_extra={"widget": "heure"})
    fin: str = Field(title="Fin de la période attestée", json_schema_extra={"widget": "heure"})
    datation: str = Field(min_length=3, title="Ce qui date cet élément")


class Chercher(Entree):
    elements: list[Exterieur] = Field(default=[], title="Éléments extérieurs")
    recherche: str | None = Field(None, title="Recherche faite", description="Où l'on a cherché, si rien n'a été trouvé")


def _statuts(op: Op) -> dict[tuple, str]:
    """Indépendances consignées en M08.4."""
    res = {}
    for a in cadre.artefacts(op.ctx, "M08"):
        for p in (a.sortie(4) or {}).get("paires", []):
            op.dependre(a.code, "perimetre")
            res[(p["g1"], p["g2"])] = res[(p["g2"], p["g1"])] = p["statut"]
    return res


@operation("M15.4", Chercher)
def exterieur(op: Op, e: Chercher) -> Sortie:
    s1 = op.section(1)
    obs = s1["observateurs"]
    a0, b0 = min(exact(o["min"]) for o in obs), max(exact(o["max"]) for o in obs)
    if not e.elements:
        if not e.recherche:
            raise EnAttente("Donnez un élément extérieur, ou dites où il a été cherché.")
        return Sortie({"elements": [], "recherche": e.recherche, "portee": "Rien trouvé dans ce périmètre. Cela ne soutient aucune des versions."}, "partielle", "Aucun élément extérieur indépendant.")
    statuts, familles, res = _statuts(op), {o["famille"] for o in obs if o["famille"]}, []
    for x in e.elements:
        p, al = citer(op, x.passage)
        if x.famille:
            op.objet(x.famille, "G", nature="famille")
        a, b = temps.secondes_entre(s1["origine"], x.debut), temps.secondes_entre(s1["origine"], x.fin)
        if b < a:
            raise Invalide(f"{p['ref']} : période renversée.")
        motifs = []
        for nom, u, v in (("lieu", x.lieu, s1["lieu"]), ("objet", x.objet, s1["objet"])):
            if not (recits.porte(u, v) and recits.porte(v, u)):
                motifs.append(f"autre {nom} : « {u} » au lieu de « {v} »")
        if a > b0 or b < a0:
            motifs.append("hors de la période examinée")
        meme_piece = [o["personne"] for o in obs if o["citation"]["ref"].split("@")[0] == p["ref"].split("@")[0]]
        if meme_piece:
            motifs.append(f"même pièce que le récit de {', '.join(meme_piece)}")
        if x.famille in familles:
            motifs.append(f"même origine que les récits ({x.famille})")
        elif x.famille and any(statuts.get((x.famille, f)) == "dependante" for f in familles):
            motifs.append("origine dépendante de celle des récits")
        independant = bool(x.famille) and bool(familles) and all(statuts.get((x.famille, f)) == "independante" for f in familles) and all(o["famille"] for o in obs)
        res.append({"passage": p, "famille": x.famille, "lieu": x.lieu, "objet": x.objet, "min": rendre(a), "max": rendre(b), "datation": x.datation, "statut": "ecarte" if motifs else "independant" if independant else "independance_inconnue",
                    "motifs": motifs, "couvre_toute_la_periode": a <= a0 and b >= b0, "alertes": al})
    bons = [x for x in res if x["statut"] == "independant"]
    return Sortie({"elements": res, "recherche": e.recherche, "periode": [rendre(a0), rendre(b0)]}, "realisee" if bons else "partielle",
                  "" if bons else "Aucun élément à la fois pertinent et d'indépendance établie (voir M08.4).", [m for x in res for m in x["alertes"]])


class Conclure(Entree):
    explication: str | None = Field(None, title="Différence de point de vue qui concilierait les récits")
    reserves: list[str] = Field(default=[], title="Réserves")


@operation("M15.5", Conclure)
def conclure(op: Op, e: Conclure) -> Sortie:
    sans_jugement(e.explication, *e.reserves)
    s1, s3 = op.section(1), op.section(3)
    tri = {k: [[p["a"], p["b"]] for p in s3["paires"] if p["relation"] == r] for k, r in (("convergences", "convergence"), ("reprises", "reprise"), ("desaccords", "desaccord"), ("changements_possibles", "changement_possible"), ("ordre_indetermine", "ordre_indetermine"))}
    compares = {x for p in s3["paires"] for x in (p["a"], p["b"])}
    sans = [{"assertion": o["assertion"], "motif": next((x["motif"] for x in s3["ecartes"] if x["assertion"] == o["assertion"]), "état non décrit")} for o in s1["observateurs"] if o["assertion"] not in compares]
    dependantes = [[p["a"], p["b"]] for p in s3["paires"] if p["relation"] == "convergence" and p["independance"] == "inconnue"]
    desaccord = bool(tri["desaccords"])
    return Sortie({**tri, "sans_comparaison": sans, "convergences_d_independance_inconnue": dependantes, "explication": e.explication, "reserves": e.reserves, "elements_exterieurs": [x["passage"]["ref"] for x in (op.facultative(4) or {"elements": []})["elements"] if x["statut"] == "independant"],
                   "mention": "Aucune conclusion n'est tirée de l'attitude ou du style des personnes."},
                  "partielle" if desaccord and not e.explication else "realisee", "Un désaccord subsiste sans explication proposée par la position, l'instant ou l'objet." if desaccord and not e.explication else "",
                  ["Convergence d'indépendance inconnue : elle ne compte pas comme deux confirmations."] if dependantes else [])


@vues("M15")
def _vues(art: Artefact) -> list[dict]:
    res, s1, s3 = [], art.sortie(1), art.sortie(3)
    if not s1:
        return res
    etat = (s3 or {}).get("etats", {})
    res.append({"type": "frise", "titre": s1["evenement"], "origine": s1["origine"], "unite": "s",
                "pistes": [*({"nom": o["personne"], "elements": [{"libelle": etat.get(o["assertion"]) or o["enonce"], "min": o["min"], "max": o["max"], "ref": o["assertion"], "etat": o["visibilite"]["etat"]}]} for o in s1["observateurs"]),
                           *([{"nom": "Changement d'état", "elements": [{"libelle": f"{c['avant']} puis {c['apres']}, heure ouverte", "min": c["min"], "max": c["max"], "suppose": True} for c in s3["changements"]]}] if s3 and s3["changements"] else [])]})
    places = [o for o in s1["observateurs"] if o["position"]]
    if places:
        pts = [{"id": o["personne"], "x": o["position"][0], "y": o["position"][1], "libelle": o["personne"], "suppose": False} for o in places]
        segs = [{"de": x["de"], "a": x["a"], "type": "obstacle", "libelle": x["nom"]} for o in places for x in o["obstacles"]]
        if s1["cible"]:
            pts.append({"id": "objet", "x": s1["cible"][0], "y": s1["cible"][1], "libelle": s1["objet"]})
            segs += [{"de": o["position"], "a": s1["cible"], "type": "vue_" + o["visibilite"]["etat"], "suppose": o["visibilite"]["etat"] != "possible"} for o in places]
        res.append({"type": "plan", "titre": "Positions et lignes de vue", "unite": s1["unite"], "niveaux": [], "points": pts, "segments": segs, "zones": []})
    nat = {x["assertion"]: x for x in (art.sortie(2) or {}).get("propos", [])}
    res.append(lignes("Ce que chacun pouvait percevoir", ["Observateur", "Assertion", "Nature", "État décrit", "Visibilité", "Inconnu"],
                      [[o["personne"], {"ref": o["assertion"]}, nat.get(o["assertion"], {}).get("nature", "à préciser").replace("_", " "), etat.get(o["assertion"]), ", ".join(o["visibilite"]["motifs"]) or o["visibilite"]["etat"], ", ".join(o["inconnus"])] for o in s1["observateurs"]]))
    if s3:
        res.append(lignes("Comparaisons deux à deux", ["A", "B", "Relation", "Motif", "Indépendance"], [[{"ref": p["a"]}, {"ref": p["b"]}, p["relation"].replace("_", " "), p["motif"], p["independance"]] for p in s3["paires"]]))
    if s := art.sortie(4):
        res.append(lignes("Éléments extérieurs", ["Passage", "Statut", "Motifs", "Datation"], [[{"ref": x["passage"]["ref"]}, x["statut"].replace("_", " "), " ; ".join(x["motifs"]), x["datation"]] for x in s["elements"]]))
    if s := art.sortie(5):
        res.append(lignes("Bilan", ["Rubrique", "Paires"], [[n, " ; ".join(" et ".join(p) for p in s[k]) or "aucune"] for k, n in (("convergences", "Convergences"), ("reprises", "Reprises d'une même origine"), ("desaccords", "Désaccords"), ("changements_possibles", "Changements d'état possibles"), ("ordre_indetermine", "Ordre indéterminé"))]))
    return res
