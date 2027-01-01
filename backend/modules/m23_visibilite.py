"""M23 • Tester la visibilité en 2D et en 3D. Une ligne dégagée n'établit ni perception, ni reconnaissance, ni souvenir."""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from backend.analysis import geometrie as geo
from backend.analysis import temps
from backend.analysis.exact import Exact, exact, lisible, rendre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import CITATION, Heure, Justifie, appui, calculer

MENTION = "Illustration, pas une observation"


# --- M23.1 -----------------------------------------------------------------------------------------

class Position(Justifie):
    x: Exact = Field(title="x (m)")
    y: Exact = Field(title="y (m)")
    z: Exact = Field(title="Hauteur (m)", description="Hauteur des yeux, de la caméra ou de la cible")
    incertitude_z: Exact | None = Field(None, title="Incertitude sur la hauteur (± m)", description="Vide si elle n'est pas connue")


class Ouverture(Entree):
    nom: str = Field(min_length=1, title="Baie")
    debut: Exact = Field(title="Début", description="Part de la longueur du mur, de 0 à 1")
    fin: Exact = Field(title="Fin", description="Part de la longueur du mur, de 0 à 1")
    bas: Exact = Field(title="Bas (m)")
    haut: Exact = Field(title="Haut (m)")


class Base(Justifie):
    nom: str = Field(min_length=1, pattern=r"^[^.]+$", title="Obstacle")
    bas: Exact = Field(0, title="Bas (m)")
    haut: Exact = Field(title="Haut (m)")
    incertitude_haut: Exact | None = Field(None, title="Incertitude sur le haut (± m)")


class Boite(Base):
    type: Literal["boite"] = "boite"
    x_min: Exact = Field(title="x min (m)")
    x_max: Exact = Field(title="x max (m)")
    y_min: Exact = Field(title="y min (m)")
    y_max: Exact = Field(title="y max (m)")


class Prisme(Base):
    type: Literal["prisme"] = "prisme"
    contour: list[tuple[Exact, Exact]] = Field(min_length=3, title="Contour au sol")


class Mur(Base):
    type: Literal["mur"] = "mur"
    de: tuple[Exact, Exact] = Field(title="De")
    a: tuple[Exact, Exact] = Field(title="À")
    ouvertures: list[Ouverture] = Field([], title="Portes et fenêtres, ouvertes")


class Champ(Justifie):
    direction: tuple[Exact, Exact, Exact] = Field(title="Direction regardée", description="Vecteur x, y, z")
    demi_largeur: Exact = Field(title="Demi-largeur couverte à 1 m", description="Par exemple 1 pour un champ de 90 degrés")


class Coter(Entree):
    oeil: Position = Field(title="Yeux ou caméra")
    cible: Position = Field(title="Cible")
    obstacles: list[Annotated[Boite | Prisme | Mur, Field(discriminator="type")]] = Field([], title="Obstacles opaques")
    champ: Champ | None = Field(None, title="Orientation et ouverture", description="Vide si l'orientation n'est pas connue")


def _volume(o) -> dict:
    v = {"nom": o.nom, "type": o.type}
    if o.type == "boite":
        return v | {"min": [o.x_min, o.y_min, o.bas], "max": [o.x_max, o.y_max, o.haut]}
    if o.type == "prisme":
        return v | {"base": [list(p) for p in o.contour], "bas": o.bas, "haut": o.haut}
    return v | {"de": list(o.de), "a": list(o.a), "bas": o.bas, "haut": o.haut, "ouvertures": [b.model_dump() for b in o.ouvertures]}


@operation("M23.1", Coter)
def coter(op: Op, e: Coter) -> Sortie:
    if len({o.nom for o in e.obstacles} | {"oeil", "cible"}) != len(e.obstacles) + 2:
        raise Invalide("Chaque obstacle a un nom distinct, différent de « oeil » et « cible ».")
    sources, incertitudes, inconnues = {}, {}, []
    for nom, p in (("oeil", e.oeil), ("cible", e.cible)):
        sources[nom] = appui(op, p, nom)
        _incertitude(f"{nom}.z", p.incertitude_z, incertitudes, inconnues)
    for o in e.obstacles:
        sources[o.nom] = appui(op, o, f"Obstacle « {o.nom} »")
        if exact(o.bas) >= exact(o.haut):
            raise Invalide(f"« {o.nom} » : le haut doit dépasser le bas.")
        for b in getattr(o, "ouvertures", []):
            if not (0 <= exact(b.debut) < exact(b.fin) <= 1 and exact(o.bas) <= exact(b.bas) < exact(b.haut) <= exact(o.haut)):
                raise Invalide(f"Baie « {b.nom} » hors du mur « {o.nom} ».")
        _incertitude(f"{o.nom}.haut", o.incertitude_haut, incertitudes, inconnues)
    scene = {"oeil": [e.oeil.x, e.oeil.y, e.oeil.z], "cible": [e.cible.x, e.cible.y, e.cible.z], "volumes": [_volume(o) for o in e.obstacles]}
    calculer(geo.visee, **scene)
    for v in scene["volumes"]:
        if v["type"] == "boite" and all(exact(a) < exact(x) < exact(b) for a, x, b in zip(v["min"], scene["oeil"], v["max"], strict=True)):
            raise Invalide(f"L'œil se trouve à l'intérieur de « {v['nom']} ».")
    champ = e.champ and {"direction": list(e.champ.direction), "demi_largeur": e.champ.demi_largeur, **appui(op, e.champ, "Orientation")}
    if champ and exact(champ["demi_largeur"]) <= 0:
        raise Invalide("La demi-largeur du champ doit être positive.")
    manque = ([f"incertitude inconnue sur {', '.join(inconnues)}"] if inconnues else []) + (["orientation et ouverture inconnues"] if champ is None else [])
    return Sortie({"unite": "m", **scene, "champ": champ, "sources": sources, "incertitudes": incertitudes, "incertitudes_inconnues": inconnues}, "partielle" if manque else "realisee",
                  f"{'. '.join(manque).capitalize()}" if manque else "", titre=f"Visée avec {len(e.obstacles)} obstacle(s)")


def _incertitude(cle: str, v, connues: dict, inconnues: list) -> None:
    if v is None:
        inconnues.append(cle)
    elif exact(v) < 0:
        raise Invalide(f"Incertitude négative sur {cle}.")
    elif exact(v) > 0:
        connues[cle] = v


def _scene(s1: dict) -> dict:
    return {k: s1[k] for k in ("oeil", "cible", "volumes")}


# --- M23.2 -----------------------------------------------------------------------------------------

class Surface(Justifie):
    coin: tuple[Exact, Exact, Exact] = Field(title="Coin de la surface")
    cote_u: tuple[Exact, Exact, Exact] = Field(title="Premier côté", description="Vecteur depuis le coin")
    cote_v: tuple[Exact, Exact, Exact] = Field(title="Second côté", description="Vecteur depuis le coin")
    colonnes: int = Field(10, ge=1, le=100, title="Colonnes d'échantillonnage")
    lignes: int = Field(10, ge=1, le=100, title="Lignes d'échantillonnage")


class Viser(Entree):
    surface: Surface | None = Field(None, title="Surface de la cible", description="Vide : seule la ligne de vue est testée")


@operation("M23.2", Viser)
def viser(op: Op, e: Viser) -> Sortie:
    s1 = op.section(1)
    scene = _scene(s1)
    v = calculer(geo.visee, **scene)
    plate = scene["oeil"][:2] != scene["cible"][:2]
    coupe = calculer(geo.coupe, **scene) if plate else None
    if coupe and set(coupe["bloquants"]) != set(v["bloquants"]):  # deux calculs distincts de la même scène
        raise AssertionError("La coupe et le volume ne donnent pas le même résultat.")
    champ = None if s1["champ"] is None else calculer(geo.dans_champ, scene["oeil"], s1["champ"]["direction"], s1["champ"]["demi_largeur"], scene["cible"])
    part, source = None, None
    if e.surface:
        source = appui(op, e.surface, "Surface de la cible")
        part = calculer(geo.part_visible, scene["oeil"], e.surface.model_dump(include={"coin", "cote_u", "cote_v", "colonnes", "lignes"}), scene["volumes"])
    res = {"ligne": v, "dans_le_champ": champ, "coupe": coupe, "part_visible": part, "source_surface": source,
           "portee": "Dégagement géométrique seulement. Perception et identification ne sont pas établies."}
    code = op.calcul("visee", geo.VERSION, {**scene, "champ": s1["champ"], "surface": e.surface and e.surface.model_dump(mode="json")},
                     {"ligne": v, "dans_le_champ": champ, "part": part and [part["visibles"], part["denominateur"]]}, "Ligne de vue et surface visible")
    alertes = (["La ligne touche un bord : la limite n'est ni dégagée ni bloquée."] if v["etat"] == "rasant" else []) + (["La cible est hors du champ déclaré."] if champ is False else [])
    return Sortie({"calcul": code, **res}, alertes=alertes)


# --- M23.3 -----------------------------------------------------------------------------------------

Eclairement = Literal["jour", "crepuscule", "nuit_sans_source", "artificiel", "inconnu"]


class Condition(Justifie):
    nom: str = Field(min_length=1, title="Moment comparé")
    instant: Heure = Field(title="Heure")
    eclairage: Eclairement = Field(title="Éclairage")
    fermes: list[str] = Field([], title="Baies fermées", description="Noms des portes ou fenêtres fermées à cette heure")
    absents: list[str] = Field([], title="Obstacles absents")
    contraste: Literal["fort", "faible", "inconnu"] = Field("inconnu", title="Contraste")
    duree_exposition_s: Exact | None = Field(None, title="Durée d'exposition (s)")
    eclairement_lux: Exact | None = Field(None, title="Éclairement mesuré (lux)", description="Seulement avec le passage de la mesure")


class Eclairer(Entree):
    conditions: list[Condition] = Field(min_length=1, title="Moments à comparer")


def _etat_des_lieux(scene: dict, fermes: list[str], absents: list[str]) -> dict:
    baies = {b["nom"] for v in scene["volumes"] for b in v.get("ouvertures", [])}
    if inconnus := (set(fermes) - baies) | (set(absents) - {v["nom"] for v in scene["volumes"]}):
        raise Invalide(f"Éléments absents de la scène : {', '.join(sorted(inconnus))}.")
    vs = [{**v, "ouvertures": [b for b in v["ouvertures"] if b["nom"] not in fermes]} if v.get("ouvertures") else v for v in scene["volumes"] if v["nom"] not in absents]
    return {**scene, "volumes": vs}


@operation("M23.3", Eclairer)
def eclairer(op: Op, e: Eclairer) -> Sortie:
    scene, _ = _scene(op.section(1)), op.section(2)
    if len({c.nom for c in e.conditions}) != len(e.conditions):
        raise Invalide("Deux moments portent le même nom.")
    lignes = []
    for c in sorted(e.conditions, key=lambda c: exact(c.instant)):
        if c.eclairement_lux is not None and (not c.citation or c.hypothese):
            raise Invalide(f"« {c.nom} » : un éclairement chiffré vient d'une mesure citée, jamais d'une hypothèse.")
        v = calculer(geo.visee, **_etat_des_lieux(scene, c.fermes, c.absents))
        manque = [t for t, absent in (("éclairage", c.eclairage == "inconnu"), ("contraste", c.contraste == "inconnu"), ("durée d'exposition", c.duree_exposition_s is None),
                                      ("mesure d'éclairement", c.eclairement_lux is None)) if absent]
        lignes.append({"nom": c.nom, "instant": c.instant, "occultation": v["etat"], "bloquants": v["bloquants"], "eclairage": c.eclairage, "eclairement_lux": c.eclairement_lux, "contraste": c.contraste,
                       "duree_exposition_s": c.duree_exposition_s, "fermes": c.fermes, "absents": c.absents, "a_documenter": manque, "source": appui(op, c, f"Moment « {c.nom} »"),
                       "lecture": "occulté, quelle que soit la lumière" if v["etat"] == "bloque" else "ligne libre, sans lumière documentée" if c.eclairage in ("inconnu", "nuit_sans_source")
                       else "ligne libre et lumière présente, perception non établie" if v["etat"] == "libre" else "limite non tranchée"})
    op.calcul("visee", geo.VERSION, {**scene, "conditions": [[x["nom"], x["fermes"], x["absents"]] for x in lignes]}, {"etats": [[x["nom"], x["occultation"]] for x in lignes]}, "Occultation par moment")
    incomplets = [x["nom"] for x in lignes if x["a_documenter"]]
    return Sortie({"moments": lignes}, "partielle" if incomplets else "realisee", f"Conditions à documenter pour : {', '.join(incomplets)}" if incomplets else "")


# --- M23.4 -----------------------------------------------------------------------------------------

class Variation(Entree):
    parametre: str = Field(title="Cote", description="oeil.x, oeil.y, oeil.z, cible.z, ou le nom d'un obstacle suivi de .haut ou .bas")
    valeurs: list[Exact] = Field(min_length=1, max_length=100, title="Valeurs essayées (m)")
    motif: str = Field(min_length=3, title="Pourquoi cette plage")


class Angle(Entree):
    nom: str = Field(min_length=1, title="Orientation essayée")
    direction: tuple[Exact, Exact, Exact] = Field(title="Direction regardée", description="Vecteur x, y, z")
    demi_largeur: Exact = Field(title="Demi-largeur couverte à 1 m")
    motif: str = Field(min_length=3, title="Pourquoi cette orientation")


class Luminaire(Justifie):
    nom: str = Field(min_length=1, title="Luminaire")
    x: Exact = Field(title="x (m)")
    y: Exact = Field(title="y (m)")
    z: Exact = Field(title="Hauteur (m)")
    motif: str = Field(min_length=3, title="Pourquoi cette lumière")


class Varier(Entree):
    variations: list[Variation] = Field(default=[], title="Variations, une cote à la fois")
    angles: list[Angle] = Field(default=[], title="Orientations essayées", description="Même position, autre direction ou autre ouverture")
    luminaires: list[Luminaire] = Field(default=[], title="Luminaires essayés", description="Seul l'éclairage direct de la cible est calculé, pas son intensité")


@operation("M23.4", Varier)
def varier(op: Op, e: Varier) -> Sortie:
    s1 = op.section(1)
    scene, ref, res = _scene(s1), op.section(2)["ligne"], []
    if not (e.variations or e.angles or e.luminaires):
        raise EnAttente("Donnez au moins une cote, une orientation ou un luminaire à faire varier.")
    for quoi, xs in (("orientations", e.angles), ("luminaires", e.luminaires)):
        if len({x.nom for x in xs}) != len(xs):
            raise Invalide(f"Deux {quoi} portent le même nom.")
    for v in e.variations:
        r = calculer(geo.faire_varier, scene, v.parametre, v.valeurs)
        res.append({**r, "motif": v.motif, "camera": "inchangée" if not v.parametre.startswith("oeil.") else "déplacée : vues non superposables", "change": any(x["etat"] != ref["etat"] for x in r["essais"])})
    angles = []
    for a in e.angles:
        if exact(a.demi_largeur) <= 0:
            raise Invalide(f"« {a.nom} » : la demi-largeur du champ doit être positive.")
        angles.append({**a.model_dump(mode="json"), "dans_le_champ": calculer(geo.dans_champ, scene["oeil"], a.direction, a.demi_largeur, scene["cible"])})
    lumieres = []
    for x in e.luminaires:
        v = calculer(geo.visee, [x.x, x.y, x.z], scene["cible"], scene["volumes"])
        lumieres.append({"nom": x.nom, "position": [x.x, x.y, x.z], "motif": x.motif, "source": appui(op, x, f"Luminaire « {x.nom} »"), "eclaire_directement": v["etat"], "bloquants": v["bloquants"]})
    extremes = calculer(geo.cotes_extremes, scene, s1["incertitudes"]) if s1["incertitudes"] else None
    op.calcul("sensibilite_visee", geo.VERSION, {**scene, "variations": [v.model_dump(mode="json") for v in e.variations], "incertitudes": s1["incertitudes"],
                                                     **({"angles": [[a["direction"], a["demi_largeur"]] for a in angles]} if angles else {}), **({"luminaires": [x["position"] for x in lumieres]} if lumieres else {})},
              {"seuils": [r["seuil"] for r in res], "extremes": extremes, **({"dans_le_champ": [a["dans_le_champ"] for a in angles]} if angles else {}), **({"eclairage_direct": [x["eclaire_directement"] for x in lumieres]} if lumieres else {})}, "Variation des cotes")
    alertes = []
    if extremes and not extremes["stable_sur_les_essais"]:
        alertes.append("Le résultat change à l'intérieur des incertitudes déclarées : il n'est pas établi.")
    if len({a["dans_le_champ"] for a in angles}) > 1:
        alertes.append("La cible entre dans le champ ou en sort selon l'orientation : celle-ci doit être établie.")
    partiel = bool(extremes and extremes["partiel"])
    return Sortie({"reference": ref["etat"], "variations": res, "angles": angles, "luminaires": lumieres, "incertitudes": extremes}, "partielle" if partiel else "realisee", "Toutes les incertitudes n'ont pas été combinées." if partiel else "", alertes)


# --- M23.5 -----------------------------------------------------------------------------------------

Niveau = Literal["zone", "objet", "identification", "souvenir"]
NIVEAUX = {"zone": "voir une zone", "objet": "remarquer l'objet", "identification": "l'identifier", "souvenir": "s'en souvenir"}


class Acquis(Entree):
    niveau: Niveau = Field(title="Niveau")
    citation: str = Field(title="Pièce qui l'établit", description="Une géométrie dégagée ne suffit pas", json_schema_extra=CITATION)


class Conclure(Entree):
    etablis: list[Acquis] = Field([], title="Niveaux établis par une pièce")


@operation("M23.5", Conclure)
def conclure(op: Op, e: Conclure) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    s3, s4 = op.facultative(3), op.facultative(4)
    if not e.etablis and s3 is None:
        raise EnAttente("Décrivez d'abord au moins un moment en M23.3, ou citez une pièce qui établit la perception.", manque="M23.3")
    refs: dict[str, str] = {}
    for a in e.etablis:
        refs[a.niveau] = op.citer(a.citation)["ref"]
    ordre, plafond = list(NIVEAUX), True
    for n in ordre:
        if n in refs and not plafond:
            raise Invalide(f"« {NIVEAUX[n]} » suppose les niveaux précédents, qui ne sont pas établis.")
        plafond = plafond and n in refs
    ligne = s2["ligne"]["etat"]
    if refs and ligne == "bloque":
        raise Invalide("La ligne de vue est bloquée dans cette scène et une pièce affirme la perception : cotes, positions ou témoignage sont à reprendre avant de conclure.")
    niveaux = [{"niveau": n, "libelle": NIVEAUX[n], "statut": "etabli_par_piece" if n in refs else "geometriquement_possible" if n == "zone" and ligne == "libre" else
                "geometriquement_impossible_ici" if ligne == "bloque" and n == "zone" else "non_etabli", "ref": refs.get(n)} for n in ordre]
    essai = [f"Mesurer {c} sur place" for c in s1["incertitudes_inconnues"]]
    essai += [f"Mesurer la cote de « {n} », aujourd'hui supposée" for n, x in s1["sources"].items() if x["hypothese"]]
    if s1["champ"] is None:
        essai.append("Relever l'orientation et l'ouverture du champ")
    for m in (s3 or {}).get("moments", []):
        essai += [f"{m['nom']} : documenter {x}" for x in m["a_documenter"]]
    relatif = [f"{r['parametre']} : bascule à {lisible(r['seuil']['valeur'], 'm')}" for r in (s4 or {}).get("variations", []) if r["seuil"]]
    return Sortie({"niveaux": niveaux, "plan_d_essai": list(dict.fromkeys(essai)), "resultats_relatifs": relatif, "mesures_suffisantes": not essai}, "partielle" if essai else "realisee",
                  f"{len(dict.fromkeys(essai))} mesures manquent : résultat relatif et plan d'essai." if essai else "")


def _boite_vue(v: dict) -> dict:
    """Volume englobant pour l'affichage 3D. Le calcul n'utilise jamais cette simplification."""
    if v["type"] == "boite":
        return {"min": v["min"], "max": v["max"]}
    pts = v["base"] if v["type"] == "prisme" else [v["de"], v["a"]]
    xs, ys = ([exact(p[i]) for p in pts] for i in (0, 1))
    return rendre({"min": [min(xs), min(ys), exact(v["bas"])], "max": [max(xs), max(ys), exact(v["haut"])]})


@vues("M23")
def _vues(art: Artefact) -> list[dict]:
    s1, s2, s3, s4, s5 = (art.sortie(k) for k in range(1, 6))
    if not s1:
        return []
    res, src = [], s1["sources"]
    if s2 and s2["coupe"]:
        c = s2["coupe"]
        res.append({"type": "coupe", "titre": "Coupe dans le plan de visée", "unite": "m", "oeil": c["oeil"], "cible": c["cible"],
                    "obstacles": [{"x": o["x"], "bas": o["bas"], "haut": o["haut"], "libelle": o["nom"], "x_fin": o["x_fin"]} for o in c["obstacles"]], "resultat": s2["ligne"]})
    res.append({"type": "scene3d", "titre": "Même scène en volume", "unite": "m", "oeil": s1["oeil"], "cible": s1["cible"], "mention": MENTION,
                "volumes": [{**_boite_vue(v), "libelle": v["nom"], "suppose": src[v["nom"]]["hypothese"], "forme": v} for v in s1["volumes"]],
                "lignes": [{"de": s1["oeil"], "a": s1["cible"], "degage": s2["ligne"]["degage"]}] if s2 else []})
    if s2:
        entrees = {n: " ; ".join(lisible(x) for x in s1[n]) for n in ("oeil", "cible")}
        resultat = {"ligne de vue": s2["ligne"]["etat"]}
        if p := s2["part_visible"]:
            resultat["part visible"] = f"{p['visibles']} points sur {p['denominateur']} ({p['echantillonnage']})"
        res.append({"type": "calcul", "titre": "Visée géométrique", "code": s2["calcul"], "entrees": entrees, "resultat": resultat, "phrase": s2["portee"]})
    if s3:
        res.append({"type": "tableau", "titre": "Occultation et lumière, séparées", "colonnes": ["Moment", "Heure", "Occultation", "Éclairage", "Lecture"],
                    "lignes": [[m["nom"], temps.afficher_heure(m["instant"]), {"etat": m["occultation"], "texte": m["occultation"]}, m["eclairage"].replace("_", " "), m["lecture"]] for m in s3["moments"]]})
    if s4:
        if s4.get("angles"):
            res.append({"type": "tableau", "titre": "Orientations essayées", "colonnes": ["Orientation", "Cible", "Motif"],
                        "lignes": [[a["nom"], "dans le champ" if a["dans_le_champ"] else "hors du champ", a["motif"]] for a in s4["angles"]]})
        if s4.get("luminaires"):
            res.append({"type": "tableau", "titre": "Éclairage direct de la cible", "colonnes": ["Luminaire", "Trajet de la lumière", "Masqué par", "Motif"],
                        "lignes": [[x["nom"], {"etat": x["eclaire_directement"], "texte": x["eclaire_directement"]}, ", ".join(x["bloquants"]), x["motif"]] for x in s4["luminaires"]]})
        res.append({"type": "tableau", "titre": "Variations documentées", "colonnes": ["Cote", "Valeur (m)", "Ligne de vue", "Caméra"],
                    "lignes": [[v["parametre"], lisible(x["valeur"]), {"etat": x["etat"], "texte": x["etat"]}, v["camera"]] for v in s4["variations"] for x in v["essais"]]})
        for v in s4["variations"]:
            if v["camera"] == "inchangée" and len(v["essais"]) > 1:
                def cote(x, v=v):
                    sc = geo.modifier(_scene(s1), v["parametre"], x["valeur"])
                    return {"titre": f"{v['parametre']} = {lisible(x['valeur'], 'm')}", "blocs": [{"type": "scene3d", "titre": x["etat"], "unite": "m", "oeil": sc["oeil"], "cible": sc["cible"], "mention": MENTION,
                            "volumes": [{**_boite_vue(o), "libelle": o["nom"]} for o in sc["volumes"]], "lignes": [{"de": sc["oeil"], "a": sc["cible"], "degage": x["degage"]}]}]}
                res.append({"type": "comparaison", "titre": "Même caméra, une seule cote change", "gauche": cote(v["essais"][0]), "droite": cote(v["essais"][-1])})
                break
    if s5:
        res.append({"type": "tableau", "titre": "Ce qui est établi", "colonnes": ["Niveau", "Statut", "Pièce"],
                    "lignes": [[n["libelle"], {"etat": n["statut"], "texte": n["statut"].replace("_", " ")}, {"ref": n["ref"]} if n["ref"] else None] for n in s5["niveaux"]]})
        res.append({"type": "liste", "titre": "Plan d'essai", "elements": s5["plan_d_essai"]})
    return res
