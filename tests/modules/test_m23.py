import pytest

from tests.analysis.vues import verifier_vues

TXT = """L01 - Relevé : yeux et cible à 1,60 m, sol horizontal.
L02 - La cloison vitrée était ouverte à 22 h, fermée par un volet plein à 23 h.
L03 - Le témoin décrit l'objet et l'a reconnu.
L04 - Cellule photo : 12 lux à 22 h."""


def pos(x, y, z, **kw):
    return {"x": x, "y": y, "z": z, "citation": "S001@1:L01", "incertitude_z": 0, **kw}


def ecran(haut, **kw):
    return {"type": "boite", "nom": "écran", "haut": haut, "x_min": 4, "x_max": "4,1", "y_min": -1, "y_max": 1, "hypothese": True, "incertitude_haut": 0, **kw}


MUR = {"type": "mur", "nom": "mur", "de": [6, -5], "a": [6, 5], "haut": 3, "ouvertures": [{"nom": "baie", "debut": "2/5", "fin": "3/5", "bas": 1, "haut": 2}], "citation": "S001@1:L02",
       "incertitude_haut": 0}
CHAMP = {"direction": [1, 0, 0], "demi_largeur": "1/2", "hypothese": True}


@pytest.fixture
def lieu(client):
    client.importer("cotes.txt", TXT)
    return client


def scene(c, obstacles, k=2, **kw):
    f = c.op("M23.1", {"oeil": pos(0, 0, "1,60"), "cible": pos(10, 0, "1,60"), "obstacles": obstacles, "champ": CHAMP, **kw})["code"]
    if k >= 2:
        c.op("M23.2", {}, f)
    return f


@pytest.mark.recette("M23")
@pytest.mark.couvre("M23.1", "M23.2", "M23.4")
def test_recette_ecran_bloque_puis_libere_sans_reconnaissance(lieu):
    f = scene(lieu, [ecran("1,80")])
    r = lieu.op("M23.4", {"variations": [{"parametre": "écran.haut", "valeurs": ["1,80", "1,60", "1,40"], "motif": "hauteur incertaine"}]}, f)
    lieu.op("M23.3", {"conditions": [{"nom": "soir", "instant": "22 h", "eclairage": "inconnu", "hypothese": True}]}, f)
    lieu.op("M23.5", {}, f)
    lu = lieu.get(f"/fiches/{f}")
    verifier_vues(lu["vues"], "coupe", "scene3d", "calcul", "comparaison", "liste")
    rejeu = lieu.post(f"/fiches/{f}/recalcul", {"motif": "rejeu à l'identique"})
    assert (rejeu["changees"], rejeu["erreurs"]) == ([], {})
    s = {k: v["sortie"] for k, v in lu["sections"].items()}
    assert s["1"]["oeil"] == [0, 0, "8/5"]
    assert s["2"]["ligne"]["bloquants"] == ["écran"] == s["2"]["coupe"]["bloquants"]
    assert s["2"]["dans_le_champ"] is True
    assert [x["etat"] for x in s["4"]["variations"][0]["essais"]] == ["bloque", "rasant", "libre"]
    assert s["4"]["variations"][0]["seuil"]["valeur"] == "8/5"
    assert r["etat_operation"] == "realisee"
    f = scene(lieu, [ecran("1,40")])
    assert lieu.get(f"/fiches/{f}")["sections"]["2"]["sortie"]["ligne"]["degage"]
    lieu.op("M23.3", {"conditions": [{"nom": "soir", "instant": "22 h", "eclairage": "inconnu", "hypothese": True}]}, f)
    n = {x["niveau"]: x["statut"] for x in lieu.op("M23.5", {}, f)["sections"]["5"]["sortie"]["niveaux"]}
    assert n == {"zone": "geometriquement_possible", "objet": "non_etabli", "identification": "non_etabli", "souvenir": "non_etabli"}


@pytest.mark.limite("M23.1")
def test_cotes_sans_source_ou_impossibles(lieu):
    ok = {"oeil": pos(0, 0, "1,60"), "cible": pos(10, 0, "1,60"), "champ": CHAMP}
    for ch in ({"oeil": {"x": 0, "y": 0, "z": 1}}, {"cible": pos(0, 0, "1,60")}, {"obstacles": [ecran("1,8", x_min=-1, y_min=-1)]}, {"obstacles": [ecran("1,8"), ecran("1,7")]},
               {"obstacles": [ecran("0")]}, {"obstacles": [{**MUR, "ouvertures": [{"nom": "b", "debut": 0, "fin": 2, "bas": 1, "haut": 2}]}]}, {"champ": {**CHAMP, "demi_largeur": 0}}):
        lieu.op("M23.1", {**ok, **ch}, statut=422)
    r = lieu.op("M23.1", {**ok, "champ": None, "oeil": pos(0, 0, "1,60", incertitude_z=None)})
    assert r["etat_operation"] == "partielle"
    assert "oeil.z" in r["sections"]["1"]["motif"].casefold()


@pytest.mark.limite("M23.2")
def test_part_visible_avec_denominateur_et_surface_plate(lieu):
    f = scene(lieu, [ecran("1,80")], k=1)
    surface = {"coin": [10, -1, 0], "cote_u": [0, 2, 0], "cote_v": [0, 0, 4], "colonnes": 2, "lignes": 4, "hypothese": True}
    p = lieu.op("M23.2", {"surface": surface}, f)["sections"]["2"]["sortie"]["part_visible"]
    assert (p["visibles"], p["rasants"], p["masques"], p["denominateur"]) == (4, 0, 4, 8)      # seules les deux rangées hautes passent l'écran
    assert "2 × 4" in p["echantillonnage"]
    lieu.op("M23.2", {"surface": {**surface, "cote_v": [0, 1, 0]}}, f, statut=422)
    f = lieu.op("M23.1", {"oeil": pos(0, 0, "1,60"), "cible": pos(0, 9, "1,60"), "champ": CHAMP})["code"]
    assert "hors du champ" in lieu.op("M23.2", {}, f)["alertes"][0]


@pytest.mark.couvre("M23.3")
def test_moments_portes_et_lumiere_separes(lieu):
    f = scene(lieu, [MUR])
    c = [{"nom": "22 h", "instant": "22 h", "eclairage": "artificiel", "contraste": "fort", "duree_exposition_s": "3", "eclairement_lux": "12", "citation": "S001@1:L04"},
         {"nom": "23 h", "instant": "23 h", "eclairage": "artificiel", "fermes": ["baie"], "citation": "S001@1:L02"}]
    r = lieu.op("M23.3", {"conditions": c}, f)
    m = r["sections"]["3"]["sortie"]["moments"]
    assert [(x["occultation"], x["eclairage"]) for x in m] == [("libre", "artificiel"), ("bloque", "artificiel")]
    assert m[0]["a_documenter"] == []
    assert "perception non établie" in m[0]["lecture"]
    assert r["etat_operation"] == "partielle"


@pytest.mark.limite("M23.3", "M23.4", "M23.5")
def test_lux_sans_mesure_cote_inconnue_et_identification_sans_piece(lieu):
    f = scene(lieu, [MUR], k=1)
    c = {"nom": "x", "instant": "22 h", "eclairage": "jour", "hypothese": True}
    lieu.op("M23.4", {"variations": [{"parametre": "mur.haut", "valeurs": [1], "motif": "essai"}]}, f, statut=409)
    lieu.op("M23.2", {}, f)
    lieu.op("M23.5", {}, f, statut=409)
    lieu.op("M23.3", {"conditions": [{**c, "eclairement_lux": "50"}]}, f, statut=422)
    lieu.op("M23.3", {"conditions": [{**c, "fermes": ["lucarne"]}]}, f, statut=422)
    lieu.op("M23.4", {"variations": [{"parametre": "mur.largeur", "valeurs": [1], "motif": "essai"}]}, f, statut=422)
    lieu.op("M23.5", {"etablis": [{"niveau": "identification", "citation": "S001@1:L03"}]}, f, statut=422)


@pytest.mark.couvre("M23.5")
def test_niveaux_etablis_par_pieces_et_incertitude_qui_bascule(lieu):
    f = scene(lieu, [ecran("1,55", incertitude_haut="0,10")])
    r = lieu.op("M23.4", {"variations": [{"parametre": "oeil.z", "valeurs": ["1,50", "1,70"], "motif": "posture"}]}, f)
    s = r["sections"]["4"]["sortie"]
    assert s["incertitudes"]["etats"] == ["bloque", "libre"]
    assert "n'est pas établi" in r["alertes"][0]
    assert s["variations"][0]["camera"].startswith("déplacée")
    r = lieu.op("M23.5", {"etablis": [{"niveau": n, "citation": "S001@1:L03"} for n in ("zone", "objet", "identification")]}, f)
    n = r["sections"]["5"]["sortie"]
    assert [x["statut"] for x in n["niveaux"]] == ["etabli_par_piece"] * 3 + ["non_etabli"]
    assert "Mesurer la cote de « écran », aujourd'hui supposée" in n["plan_d_essai"]
    g = scene(lieu, [ecran("1,80")])
    assert "bloquée" in lieu.op("M23.5", {"etablis": [{"niveau": "zone", "citation": "S001@1:L03"}]}, g, statut=422)["erreur"]["message"]
