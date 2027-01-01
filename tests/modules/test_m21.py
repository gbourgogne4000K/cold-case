import pytest

from tests.analysis.vues import verifier_vues

TXT = """L01 - Plan du 3 mars, rez-de-chaussée. La porte mesure 90 cm.
L02 - Cliché de 8 h : la lampe est sur la table.
L03 - Cliché de 8 h 30 : un agent masque la table.
L04 - Cliché de 9 h : la lampe est au sol.
L05 - L'agent K est dans la pièce de 8 h 20 à 8 h 40.
L06 - Un secouriste déplace la chaise à 8 h 10."""


def carre(x, y, c=4):
    return [[x, y], [x + c, y], [x + c, y + c], [x, y + c]]


PLAN = {"nom": "Atelier", "date": "3 mars", "citation": "S001@1:L01", "niveaux": ["RDC", "étage"], "nord": "haut",
        "zones": [{"nom": "salle", "niveau": "RDC", "contour": carre(0, 0)}, {"nom": "couloir", "niveau": "RDC", "contour": carre(4, 0)}],
        "acces": [{"nom": "porte", "de": "salle", "vers": "couloir", "position": [4, 2]}],
        "cotes": [{"nom": "porte", "nature": "mesuree", "valeur_m": "0,90", "citation": "S001@1:L01"}, {"nom": "plafond", "nature": "inconnue"}],
        "echelle": {"a": [0, 0], "b": [4, 0], "distance_m": "5", "citation": "S001@1:L01"}}


def obs(cit, t, etat, objet="lampe", **kw):
    return {"objet": objet, "instant_min": t, "visibilite": "visible" if etat else "masque", "etat": etat, "zone": "salle", "citation": f"S001@1:{cit}", **kw}


ETATS = {"origine": "2026-03-04T00:00:00+01:00", "periodes": [
    {"nom": "matin", "type": "premier_constat", "debut": "8 h", "fin": "8 h 15", "zones_couvertes": ["salle"]},
    {"nom": "milieu", "type": "photographies", "debut": "8 h 20", "fin": "8 h 45"},
    {"nom": "fin", "type": "apres_interventions", "debut": "8 h 50", "fin": "9 h 10", "zones_couvertes": ["salle"]}],
    "observations": [obs("L04", "9 h", "sol"), obs("L02", "8 h", "sur la table"), obs("L03", "8 h 30", None), obs("L06", "8 h 12", "contre le mur", "chaise")]}


@pytest.fixture
def lieux(client):
    client.importer("constat.txt", TXT)
    return client


def faire(c, k):
    f = c.op("M21.1", PLAN)["code"]
    if k >= 2:
        c.op("M21.2", ETATS, f)
    if k >= 3:
        c.op("M21.3", {"presences": [{"personne": "K", "debut": "8 h 20", "fin": "8 h 40", "citation": "S001@1:L05"}]}, f)
    return f


@pytest.mark.recette("M21")
@pytest.mark.couvre("M21.1", "M21.2", "M21.3", "M21.5")
def test_recette_vue_masquee_ne_resserre_rien(lieux):
    f = faire(lieux, 3)
    lieux.op("M21.5", {"gauche": "matin", "droite": "milieu"}, f)
    lu = lieux.get(f"/fiches/{f}")
    s = {k: v["sortie"] for k, v in lu["sections"].items()}
    lampe = next(o for o in s["3"]["objets"] if o["objet"] == "lampe")
    (c,) = lampe["changements"]
    verifier_vues(lu["vues"], "plan", "comparaison", "matrice", "frise")
    r = lieux.post(f"/fiches/{f}/recalcul", {"motif": "rejeu à l'identique"})
    assert (r["changees"], r["erreurs"]) == ([], {})
    assert (c["avant"], c["apres"], c["min"], c["max"]) == ("sur la table", "sol", 8 * 3600, 9 * 3600)
    assert c["sans_visibilite"] == ["S001@1:L03"]
    assert [p["personne"] for p in c["presents"]] == ["K"]
    assert s["5"]["matrice"]["lampe"]["milieu"] == {"statut": "indetermine", "etats": [], "refs": ["S001@1:L02", "S001@1:L04"], "encadre_par": ["sol", "sur la table"],
                                                    "vues_muettes": ["S001@1:L03"]}
    assert s["5"]["zones_inconnues"]["milieu"] == ["couloir", "salle"]
    assert next(d for d in s["5"]["differences"] if d["objet"] == "lampe")["issue"] == "indetermine"
    assert s["1"]["metres_par_unite"] == "5/4"
    assert s["1"]["zones"][0]["surface_m2"] == 25
    assert next(p for p in s["2"]["periodes"] if p["nom"] == "matin")["zones_inconnues"] == ["couloir"]
    sc = lieux.get(f"/objects/{s['1']['scene']}")
    assert (sc["categorie"], sc["donnees"]["niveaux"]) == ("SCENE", ["RDC", "étage"])
    d = lieux.op("M21.5", {"gauche": "matin", "droite": "fin"}, f)["sections"]["5"]["sortie"]["differences"]
    assert {x["objet"]: x["issue"] for x in d} == {"lampe": "different", "chaise": "indetermine"}


@pytest.mark.limite("M21.1")
def test_plan_sans_echelle_ou_incoherent(lieux):
    r = lieux.op("M21.1", {**PLAN, "echelle": None})
    assert r["etat_operation"] == "partielle"
    assert r["sections"]["1"]["sortie"]["zones"][0]["surface_m2"] is None
    for ch in ({"cotes": [{"nom": "porte", "nature": "mesuree", "valeur_m": "1"}]}, {"cotes": [{"nom": "porte", "nature": "inconnue", "valeur_m": "1"}]},
               {"zones": [{"nom": "z", "niveau": "cave", "contour": carre(0, 0)}]}, {"zones": [{"nom": "z", "niveau": "RDC", "contour": [[0, 0], [1, 1], [2, 2]]}], "acces": []},
               {"echelle": {**PLAN["echelle"], "b": [3, 4]}}):
        lieux.op("M21.1", {**PLAN, **ch}, statut=422)


@pytest.mark.limite("M21.2")
def test_masque_ne_vaut_pas_absent_et_zone_non_couverte(lieux):
    f = faire(lieux, 1)
    for o in ({**obs("L03", "8 h 30", None), "etat": "absente"}, obs("L02", "8 h 30", "sur la table"), obs("L02", "8 h", "sur la table", zone="grenier")):
        lieux.op("M21.2", {**ETATS, "observations": [o]}, f, statut=422)
    chev = [ETATS["periodes"][0], {**ETATS["periodes"][1], "debut": "8 h 10"}]
    lieux.op("M21.2", {**ETATS, "periodes": chev}, f, statut=422)


@pytest.mark.limite("M21.3")
def test_etats_contradictoires_au_meme_instant(lieux):
    f = faire(lieux, 1)
    lieux.op("M21.3", {}, f, statut=409)
    lieux.op("M21.2", {**ETATS, "observations": [obs("L02", "8 h", "sur la table"), obs("L04", "8 h", "sol")]}, f)
    r = lieux.op("M21.3", {}, f)
    assert r["etat_operation"] == "partielle"
    assert r["sections"]["3"]["sortie"]["objets"][0]["changements"] == []


@pytest.mark.couvre("M21.4")
@pytest.mark.limite("M21.4")
def test_intervention_ne_restaure_pas_l_etat_initial(lieux):
    f = faire(lieux, 3)
    chaise = {"nom": "Déplacement de la chaise", "type": "secours", "debut": "8 h 10", "fin": "8 h 11", "objets": ["chaise"], "citation": "S001@1:L06"}
    r = lieux.op("M21.4", {"interventions": [{**chaise, "etat_initial_deduit": "devant la porte"}]}, f, statut=422)
    assert "ne restaure pas" in r["erreur"]["message"]
    rangement = {"nom": "Rangement", "type": "rangement", "debut": "8 h 35", "fin": "8 h 40", "citation": "S001@1:L05"}
    r = lieux.op("M21.4", {"interventions": [chaise, rangement]}, f)
    s = r["sections"]["4"]["sortie"]
    assert {x["objet"]: x["etat"] for x in s["etats_initiaux"]} == {"lampe": "sur la table", "chaise": None}
    assert r["etat_operation"] == "partielle"
    assert [(i["nom"], i["designe_l_objet"]) for i in s["changements"][0]["interventions_possibles"]] == [("Rangement", False)]


@pytest.mark.limite("M21.5")
def test_comparaison_de_periodes_inconnues(lieux):
    f = faire(lieux, 2)
    lieux.op("M21.5", {"gauche": "matin", "droite": "fin"}, f, statut=409)
    lieux.op("M21.3", {}, f)
    lieux.op("M21.5", {"gauche": "matin", "droite": "matin"}, f, statut=422)
    lieux.op("M21.5", {"gauche": "matin", "droite": "hier"}, f, statut=422)
