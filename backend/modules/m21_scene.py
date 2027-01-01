"""M21 • Refaire les états successifs d'une scène : plan daté, observations, changements encadrés, zones inconnues conservées."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import etats, geometrie, temps
from backend.analysis.exact import Exact, exact, rendre
from backend.domain.erreurs import Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import CITATION, Heure, Justifie, appui, calculer

# --- M21.1 -----------------------------------------------------------------------------------------


class Zone(Entree):
    nom: str = Field(min_length=1, title="Zone")
    niveau: str = Field(title="Niveau")
    contour: list[tuple[Exact, Exact]] = Field(min_length=3, title="Contour", description="Points x, y dans l'unité du plan")


class Acces(Entree):
    nom: str = Field(min_length=1, title="Accès")
    de: str = Field(title="Depuis la zone")
    vers: str = Field(title="Vers la zone", description="Une autre zone, ou « extérieur »")
    position: tuple[Exact, Exact] | None = Field(None, title="Position sur le plan")


class Cote(Entree):
    nom: str = Field(min_length=1, title="Dimension")
    nature: Literal["mesuree", "estimee", "inconnue"] = Field(title="Nature")
    valeur_m: Exact | None = Field(None, title="Valeur (m)")
    citation: str | None = Field(None, title="Passage source", json_schema_extra=CITATION)


class Echelle(Justifie):
    a: tuple[Exact, Exact] = Field(title="Premier repère sur le plan")
    b: tuple[Exact, Exact] = Field(title="Second repère", description="Sur la même horizontale ou la même verticale que le premier")
    distance_m: Exact = Field(title="Distance réelle (m)")


class Plan(Entree):
    nom: str = Field(min_length=2, title="Plan")
    date: str = Field(title="Date du plan", description="Date à laquelle le plan décrit les lieux, telle qu'écrite")
    citation: str = Field(title="Passage ou pièce du plan", json_schema_extra=CITATION)
    niveaux: list[str] = Field(min_length=1, title="Niveaux")
    zones: list[Zone] = Field(min_length=1, title="Zones")
    acces: list[Acces] = Field([], title="Accès")
    cotes: list[Cote] = Field([], title="Dimensions")
    nord: str | None = Field(None, title="Orientation", description="Direction du nord sur le plan, vide si inconnue")
    echelle: Echelle | None = Field(None, title="Échelle", description="Distance documentée entre deux repères. Sans elle, l'échelle reste indéterminée")


@operation("M21.1", Plan)
def plan(op: Op, e: Plan) -> Sortie:
    ref, noms = op.citer(e.citation)["ref"], {z.nom for z in e.zones}
    if len(noms) != len(e.zones):
        raise Invalide("Deux zones portent le même nom.")
    for z in e.zones:
        if z.niveau not in e.niveaux:
            raise Invalide(f"Zone « {z.nom} » : niveau {z.niveau} absent du plan.")
        if geometrie.aire(z.contour) == 0:
            raise Invalide(f"Zone « {z.nom} » : contour sans surface.")
    for a in e.acces:
        if a.de not in noms or a.vers not in noms | {"extérieur"} or a.de == a.vers:
            raise Invalide(f"Accès « {a.nom} » : zones inconnues ou identiques.")
    cotes = []
    for c in e.cotes:
        if c.nature == "inconnue" and c.valeur_m is not None:
            raise Invalide(f"« {c.nom} » est déclarée inconnue et porte une valeur.")
        if c.nature != "inconnue" and (c.valeur_m is None or exact(c.valeur_m) <= 0):
            raise Invalide(f"« {c.nom} » : donnez une valeur positive, ou déclarez-la inconnue.")
        if c.nature == "mesuree" and not c.citation:
            raise Invalide(f"« {c.nom} » : une dimension mesurée se prouve par un passage. Sinon, elle est estimée.")
        cotes.append({**c.model_dump(), "citation": op.citer(c.citation)["ref"] if c.citation else None})
    m_par_unite, source = None, None
    if e.echelle:
        source = appui(op, e.echelle, "Échelle")
        dx, dy = (abs(exact(p) - exact(q)) for p, q in zip(e.echelle.a, e.echelle.b, strict=True))
        if (dx and dy) or not (dx or dy):
            raise Invalide("Prenez deux repères distincts alignés sur l'horizontale ou la verticale : l'échelle reste ainsi exacte.")
        if exact(e.echelle.distance_m) <= 0:
            raise Invalide("La distance réelle doit être positive.")
        m_par_unite = rendre(exact(e.echelle.distance_m) / (dx or dy))
    zones = [{"nom": z.nom, "niveau": z.niveau, "contour": [list(p) for p in z.contour],
              "surface_m2": None if m_par_unite is None else rendre(geometrie.aire(z.contour) * exact(m_par_unite) ** 2)} for z in e.zones]
    donnees = {"nom": e.nom, "date": e.date, "plan": ref, "niveaux": e.niveaux, "zones": zones, "acces": [a.model_dump(mode="json") for a in e.acces], "cotes": cotes, "nord": e.nord,
               "metres_par_unite": m_par_unite, "source_echelle": source}
    deja = op.art.sortie(1)
    deps = [d for d in op.deps if d.nature != "perimetre"]
    code = op.reviser(deja["scene"], donnees, titre=e.nom, deps=deps).code if deja else op.creer("SCENE", donnees, titre=e.nom, etat="a_examiner", deps=deps).code
    motifs = (["Échelle indéterminée : aucune distance ne se lit sur ce plan"] if m_par_unite is None else []) + (["Orientation inconnue"] if not e.nord else [])
    return Sortie({"scene": code, **donnees}, "partielle" if motifs else "realisee", ". ".join(motifs), titre=f"Scène {e.nom}")


# --- M21.2 -----------------------------------------------------------------------------------------

class Periode(Entree):
    nom: str = Field(min_length=1, title="Période")
    type: Literal["avant_alerte", "premier_constat", "apres_interventions", "photographies", "autre"] = Field(title="Moment")
    debut: Heure = Field(title="Début")
    fin: Heure = Field(title="Fin")
    zones_couvertes: list[str] = Field([], title="Zones documentées", description="Les autres restent inconnues pour cette période")


class Observation(Entree):
    objet: str = Field(min_length=1, title="Objet")
    instant_min: Heure = Field(title="Vu au plus tôt")
    instant_max: Heure | None = Field(None, title="Vu au plus tard", description="Vide si l'instant est précis")
    visibilite: Literal["visible", "masque", "hors_champ"] = Field("visible", title="Visibilité")
    zone: str | None = Field(None, title="Zone observée")
    etat: str | None = Field(None, title="Position ou état", description="Seulement si l'objet est visible")
    citation: str = Field(title="Cliché ou témoignage", json_schema_extra=CITATION)


class Etablir(Entree):
    origine: str = Field(title="Date des heures", description="ISO avec fuseau, par exemple 2026-03-02T00:00:00+01:00")
    periodes: list[Periode] = Field(min_length=1, title="Périodes")
    observations: list[Observation] = Field(min_length=1, title="Observations")


@operation("M21.2", Etablir)
def etablir(op: Op, e: Etablir) -> Sortie:
    scene = op.objet(op.section(1)["scene"], "SCENE").donnees
    calculer(temps.secondes_entre, e.origine, e.origine)
    zones, ps = {z["nom"] for z in scene["zones"]}, sorted(e.periodes, key=lambda p: (exact(p.debut), exact(p.fin)))
    if len({p.nom for p in ps}) != len(ps):
        raise Invalide("Deux périodes portent le même nom.")
    for p in ps:
        if exact(p.fin) < exact(p.debut):
            raise Invalide(f"Période « {p.nom} » : fin avant le début.")
        if inconnues := set(p.zones_couvertes) - zones:
            raise Invalide(f"Période « {p.nom} » : zones absentes du plan : {', '.join(sorted(inconnues))}.")
    for a, b in zip(ps, ps[1:], strict=False):
        if exact(b.debut) < exact(a.fin):
            raise Invalide(f"Les périodes « {a.nom} » et « {b.nom} » se recouvrent.")
    obs = []
    for i, o in enumerate(e.observations, 1):
        fin = o.instant_max if o.instant_max is not None else o.instant_min
        if exact(fin) < exact(o.instant_min):
            raise Invalide(f"Observation {i} : instants inversés.")
        if (o.visibilite == "visible") != (o.etat is not None):
            raise Invalide(f"Observation {i} : un état se note si l'objet est visible, et seulement dans ce cas. Masqué ne veut pas dire absent.")
        if o.zone is not None and o.zone not in zones:
            raise Invalide(f"Observation {i} : zone « {o.zone} » absente du plan.")
        dans = next((p.nom for p in ps if exact(p.debut) <= exact(o.instant_min) and exact(fin) <= exact(p.fin)), None)
        couverture = next((p.zones_couvertes for p in ps if p.nom == dans), [])
        if o.etat and o.zone and dans and o.zone not in couverture:
            raise Invalide(f"Observation {i} : la zone « {o.zone} » est déclarée non documentée pendant « {dans} ».")
        obs.append({**o.model_dump(), "instant_max": fin, "citation": op.citer(o.citation)["ref"], "periode": dans})
    return Sortie({"origine": e.origine, "periodes": [{**p.model_dump(), "zones_inconnues": sorted(zones - set(p.zones_couvertes))} for p in ps], "observations": obs},
                  alertes=[f"Observation de « {o['objet']} » en dehors des périodes définies." for o in obs if o["periode"] is None])


# --- M21.3 -----------------------------------------------------------------------------------------

class Presence(Entree):
    personne: str = Field(min_length=1, title="Personne")
    debut: Heure = Field(title="Présente de")
    fin: Heure = Field(title="à")
    citation: str = Field(title="Passage", json_schema_extra=CITATION)


class Historiser(Entree):
    presences: list[Presence] = Field([], title="Personnes documentées sur place")


def _par_objet(observations: list[dict]) -> dict[str, list[dict]]:
    res: dict[str, list] = {}
    for o in observations:
        res.setdefault(o["objet"], []).append({"instant_min": o["instant_min"], "instant_max": o["instant_max"], "etat": o["etat"], "ref": o["citation"]})
    return {k: sorted(v, key=lambda o: (exact(o["instant_min"]), exact(o["instant_max"]), o["ref"])) for k, v in res.items()}


def _dernier_etat(vus: list[dict]) -> dict | None:
    """Dernière vue, si l'état qu'elle donne est certain : toutes celles qui ont pu être la dernière doivent dire la même chose."""
    if not vus:
        return None
    plancher = max(exact(x["instant_min"]) for x in vus)
    possibles = [x for x in vus if exact(x["instant_max"]) >= plancher]
    return possibles[-1] if len({x["etat"] for x in possibles}) == 1 else None


def _touche(a, b, c, d) -> bool:
    return exact(a) <= exact(d) and exact(c) <= exact(b)


@operation("M21.3", Historiser)
def historiser(op: Op, e: Historiser) -> Sortie:
    s2, pres, res, alertes = op.section(2), [], [], []
    for p in e.presences:
        if exact(p.fin) < exact(p.debut):
            raise Invalide(f"Présence de {p.personne} : fin avant le début.")
        pres.append({**p.model_dump(), "citation": op.citer(p.citation)["ref"]})
    series = _par_objet(s2["observations"])
    for objet, obs in series.items():
        h = etats.encadrer(obs)
        for c in h["changements"]:
            c["presents"] = [{"personne": p["personne"], "ref": p["citation"]} for p in pres if _touche(c["min"], c["max"], p["debut"], p["fin"])]
            if c["sans_visibilite"]:
                alertes.append(f"« {objet} » : {len(c['sans_visibilite'])} vue(s) sans visibilité dans l'intervalle, qui ne le resserrent pas.")
        if h["conflits"]:
            alertes.append(f"« {objet} » : deux états différents aux mêmes instants, à départager.")
        res.append({"objet": objet, **h})
    op.calcul("etats", etats.VERSION, {"observations": series}, {"objets": [{k: v for k, v in r.items() if k != "changements"} | {"changements": [
        {k: c[k] for k in ("avant", "apres", "min", "max")} for c in r["changements"]]} for r in res]}, "Changements encadrés")
    conflit = any(r["conflits"] for r in res)
    return Sortie({"objets": res, "presences": pres, "portee": "Une présence documentée n'attribue le changement à personne."}, "partielle" if conflit else "realisee",
                  "États contradictoires aux mêmes instants." if conflit else "", alertes)


# --- M21.4 -----------------------------------------------------------------------------------------

class Intervention(Entree):
    nom: str = Field(min_length=2, title="Intervention")
    type: Literal["ordinaire", "secours", "deplacement", "rangement", "manipulation_du_support"] = Field(title="Nature")
    debut: Heure = Field(title="Début")
    fin: Heure = Field(title="Fin")
    objets: list[str] = Field([], title="Objets touchés selon la pièce", description="Vide si la pièce ne le dit pas")
    citation: str = Field(title="Passage", json_schema_extra=CITATION)
    etat_initial_deduit: str | None = Field(None, title="État initial proposé", description="Refusé s'il n'est attesté par aucune observation antérieure")


class Integrer(Entree):
    interventions: list[Intervention] = Field(title="Interventions", description="Liste vide si aucune n'est connue")


@operation("M21.4", Integrer)
def integrer(op: Op, e: Integrer) -> Sortie:
    s2, s3 = op.section(2), op.section(3)
    series, lignes = _par_objet(s2["observations"]), []
    for i in e.interventions:
        if exact(i.fin) < exact(i.debut):
            raise Invalide(f"« {i.nom} » : fin avant le début.")
        if inconnus := set(i.objets) - set(series):
            raise Invalide(f"« {i.nom} » : objets jamais observés : {', '.join(sorted(inconnus))}.")
        if i.etat_initial_deduit:
            attestes = {o["etat"] for x in i.objets for o in series[x] if o["etat"] and exact(o["instant_max"]) <= exact(i.debut)}
            if i.etat_initial_deduit not in attestes:
                raise Invalide(f"« {i.nom} » : l'état « {i.etat_initial_deduit} » n'est attesté par aucune observation antérieure. Inverser l'intervention ne restaure pas l'état initial.")
        lignes.append({**i.model_dump(exclude={"etat_initial_deduit"}), "citation": op.citer(i.citation)["ref"]})
    initiaux, explications = [], []
    for o in s3["objets"]:
        touchantes = [i for i in lignes if o["objet"] in i["objets"] or not i["objets"]]
        premiere = min((exact(i["debut"]) for i in touchantes), default=None)
        avant = [x for x in series[o["objet"]] if x["etat"] and (premiere is None or exact(x["instant_max"]) <= premiere)]
        d = _dernier_etat(avant)
        initiaux.append({"objet": o["objet"], "etat": d and d["etat"], "statut": "atteste_avant_intervention" if d else "indetermine", "ref": d and d["ref"]})
        for c in o["changements"]:
            pendant = [{"nom": i["nom"], "type": i["type"], "designe_l_objet": o["objet"] in i["objets"], "ref": i["citation"]} for i in touchantes if _touche(c["min"], c["max"], i["debut"], i["fin"])]
            explications.append({"objet": o["objet"], "de": c["avant"], "a": c["apres"], "interventions_possibles": pendant})
    sans = [x["objet"] for x in initiaux if x["etat"] is None]
    return Sortie({"interventions": lignes, "etats_initiaux": initiaux, "changements": explications}, "partielle" if sans else "realisee",
                  f"État initial indéterminé pour : {', '.join(sans)}" if sans else "",
                  [] if lignes else ["Aucune intervention connue : ce n'est pas la preuve qu'il n'y en a pas eu."])


# --- M21.5 -----------------------------------------------------------------------------------------

class ComparerVersions(Entree):
    gauche: str = Field(title="Première période")
    droite: str = Field(title="Seconde période")


def _cellule(obs: list[dict], periode: dict) -> dict:
    """État d'un objet pendant une période : attesté par une vue de la période, sinon indéterminé avec ce qui l'encadre."""
    dedans = [o for o in obs if exact(periode["debut"]) <= exact(o["instant_min"]) and exact(o["instant_max"]) <= exact(periode["fin"])]
    vus = [o for o in dedans if o["etat"]]
    if vus:
        suite = list(dict.fromkeys(o["etat"] for o in vus))
        return {"statut": "atteste" if len(suite) == 1 else "change", "etats": suite, "refs": [o["ref"] for o in vus]}
    a, b = (etats.etat_a(obs, periode[k]) for k in ("debut", "fin"))
    refs = [r for r in (a.get("avant"), b.get("apres")) if r]
    return {"statut": "indetermine", "etats": [], "refs": refs, "encadre_par": sorted({*a["etats"], *b["etats"]}), "vues_muettes": [o["ref"] for o in dedans]}


@operation("M21.5", ComparerVersions)
def comparer_versions(op: Op, e: ComparerVersions) -> Sortie:
    s2, _ = op.section(2), op.section(3)
    ps = {p["nom"]: p for p in s2["periodes"]}
    if e.gauche not in ps or e.droite not in ps or e.gauche == e.droite:
        raise Invalide("Choisissez deux périodes différentes de cette fiche.")
    matrice = {objet: {n: _cellule(obs, p) for n, p in ps.items()} for objet, obs in _par_objet(s2["observations"]).items()}
    diff = []
    for objet, ligne in matrice.items():
        a, b = ligne[e.gauche], ligne[e.droite]
        issue = ("indetermine" if "indetermine" in (a["statut"], b["statut"]) else "identique" if a["etats"] == b["etats"] else "different")
        diff.append({"objet": objet, "issue": issue, "gauche": a["etats"], "droite": b["etats"], "refs": [*a["refs"], *b["refs"]]})
    inconnues = {n: p["zones_inconnues"] for n, p in ps.items()}
    return Sortie({"gauche": e.gauche, "droite": e.droite, "matrice": matrice, "differences": diff, "zones_inconnues": inconnues},
                  alertes=[f"« {d['objet']} » : la comparaison reste ouverte, une des deux périodes ne le montre pas." for d in diff if d["issue"] == "indetermine"])


@vues("M21")
def _vues(art: Artefact) -> list[dict]:
    s1, s2, s3, s5 = (art.sortie(k) for k in (1, 2, 3, 5))
    if not s1:
        return []

    def dessin(periode: dict | None) -> dict:
        inc = set(periode["zones_inconnues"]) if periode else set()
        return {"type": "plan", "titre": s1["nom"] + (f", {periode['nom']}" if periode else f", {s1['date']}"), "unite": "unité du plan" if s1["metres_par_unite"] is None else f"1 unité = {s1['metres_par_unite']} m",
                "niveaux": s1["niveaux"], "points": [{"id": a["nom"], "x": a["position"][0], "y": a["position"][1], "libelle": a["nom"]} for a in s1["acces"] if a["position"]], "segments": [],
                "zones": [{"points": z["contour"], "libelle": z["nom"] + (" (non documentée)" if z["nom"] in inc else ""), "niveau": z["niveau"], "etat": "inconnue" if z["nom"] in inc else "documentee"}
                          for z in s1["zones"]]}
    res = [dessin(None)]
    if s5:
        ps = {p["nom"]: p for p in s2["periodes"]}

        def cote(n):
            return {"titre": n, "blocs": [dessin(ps[n]), {"type": "tableau", "titre": "Objets", "colonnes": ["Objet", "État"], "lignes": [
                [o, {"etat": li[n]["statut"], "texte": ", ".join(li[n]["etats"]) or "indéterminé"}] for o, li in s5["matrice"].items()]}]}
        res.append({"type": "comparaison", "titre": f"{s5['gauche']} et {s5['droite']}", "gauche": cote(s5["gauche"]), "droite": cote(s5["droite"])})
        res.append({"type": "matrice", "titre": "Objet par période", "lignes": list(s5["matrice"]), "colonnes": list(ps), "cellules": [
            [{"etat": li[p]["statut"], "texte": ", ".join(li[p]["etats"]) or "indéterminé", "refs": li[p]["refs"]} for p in ps] for li in s5["matrice"].values()]})
    if s3:
        res.append({"type": "frise", "titre": "Changements encadrés", "origine": s2["origine"], "unite": "s", "pistes": [
            {"nom": o["objet"], "elements": [{"libelle": f"{c['avant']} > {c['apres']}", "min": c["min"], "max": c["max"], "ref": c["ref_apres"], "etat": "encadre"} for c in o["changements"]]}
            for o in s3["objets"]]})
    return res
