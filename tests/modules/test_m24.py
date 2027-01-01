import json

import pytest

from tests.analysis.vues import verifier_vues

TXT = """L01 - « J'ai entendu un moteur pendant une minute, vers 23 h. »
L02 - La voisine écoutait la radio.
L03 - La fenêtre du salon était ouverte ce soir-là selon le gardien.
L04 - Station de l'aérodrome, vent 12 km/h à 21 h 30.
L05 - Question au gardien sur un bruit de moteur : « Non, rien entendu. »
L06 - Sonomètre de rue, 38 dB à 23 h."""


def perception(**kw):
    return {"nature": "son", "affirmation": "S001@1:L01", "mots": "J'ai entendu un moteur", "temoin": "V", "source": {"libelle": "chemin", "x": 0, "y": 0, "hypothese": True},
            "recepteur": {"libelle": "salon", "x": 30, "y": 40, "citation": "S001@1:L03"}, "debut": "22 h 50", "fin": "23 h 10", "duree": "1 min",
            "activites": [{"libelle": "radio de la voisine", "citation": "S001@1:L02"}], **kw}


FENETRE = {"nom": "fenêtre", "type": "ouverture"}
SITUATIONS = [{"nom": "ouverte", "etats": {"fenêtre": "ouverte"}, "sens": "favorable", "hypothese": True}, {"nom": "fermée", "etats": {"fenêtre": "fermée"}, "sens": "defavorable", "hypothese": True}]


@pytest.fixture
def maison(client):
    client.importer("notes.txt", TXT)
    return client


def faire(c, k, element=FENETRE, releves=()):
    f = c.op("M24.1", perception())["code"]
    if k >= 2:
        c.op("M24.2", {"elements": [element], "releves": list(releves)}, f)
    if k >= 3:
        c.op("M24.3", {"etapes": [], "autres_origines": [{"libelle": "groupe électrogène", "hypothese": True}]}, f)
    if k >= 4:
        c.op("M24.4", {"situations": SITUATIONS}, f)
    return f


@pytest.mark.recette("M24")
@pytest.mark.couvre("M24.1", "M24.4", "M24.5")
def test_recette_deux_possibilites_sans_niveau_ni_exclusion(maison):
    f = faire(maison, 4)
    temoins = [{"nom": "voisine", "present": "oui", "en_mesure": "inconnu", "interroge": "non", "reponse": "sans_reponse"},
               {"nom": "gardien", "x": 0, "y": 20, "present": "oui", "en_mesure": "oui", "interroge": "oui", "reponse": "non_percu", "citation": "S001@1:L05"}]
    r = maison.op("M24.5", {"observateurs": temoins, "usage": "exclure_le_phenomene"}, f, statut=422)
    assert "n'exclut pas" in r["erreur"]["message"]
    maison.op("M24.5", {"observateurs": temoins}, f)
    lu = maison.get(f"/fiches/{f}")
    verifier_vues(lu["vues"], "citation", "plan", "matrice", "tableau")
    r = maison.post(f"/fiches/{f}/recalcul", {"motif": "rejeu à l'identique"})
    assert (r["changees"], r["erreurs"]) == ([], {})
    s = {k: v["sortie"] for k, v in lu["sections"].items()}
    assert s["1"]["distance_m"] == 50
    assert s["4"]["restent_possibles"] == ["ouverte", "fermée"]
    assert s["4"]["niveau_sonore"] is None
    assert all(x["niveau"] is None for x in s["4"]["situations"])
    assert len(s["4"]["mesures_manquantes"]) == 3
    assert {x["nom"]: x["qualification"] for x in s["5"]["observateurs"]} == {"voisine": "silence_non_interprete", "gardien": "non_detection_explicite"}
    assert s["5"]["observateurs"][1]["par_rapport_au_temoin"] == "aussi proche ou plus proche"
    assert s["5"]["exclusion"] is None
    assert "dB" not in json.dumps(lu, ensure_ascii=False)


@pytest.mark.limite("M24.1")
def test_mots_absents_du_passage_et_durees_inconnues(maison):
    maison.op("M24.1", perception(mots="J'ai entendu deux moteurs"), statut=422)
    maison.op("M24.1", perception(fin="22 h"), statut=422)
    r = maison.op("M24.1", perception(duree=None, source={"libelle": "chemin", "hypothese": True}))
    assert r["etat_operation"] == "partielle"
    assert r["sections"]["1"]["sortie"]["distance_m"] is None


@pytest.mark.couvre("M24.2")
@pytest.mark.limite("M24.2")
def test_releves_dates_et_etat_actuel_distinct(maison):
    f = faire(maison, 1)
    vent = {"station": "aérodrome", "grandeur": "vent", "valeur": 12, "unite": "km/h", "instant": "21 h 30", "x": 30, "y": 1040, "citation": "S001@1:L04"}
    r = maison.op("M24.2", {"elements": [{**FENETRE, "etat_epoque": "ouverte", "citation": "S001@1:L03", "etat_actuel": "murée"}, {"nom": "haie", "type": "relief", "etat_actuel": "2 m"}], "releves": [vent]}, f)
    s = r["sections"]["2"]["sortie"]
    assert (s["releves"][0]["ecart_temporel_s"], s["releves"][0]["sens"], s["releves"][0]["distance_recepteur_m"]) == (4800, "avant", 1000)
    assert s["elements"][0]["ecart_actuel"] is True
    assert s["inconnus_a_l_epoque"] == ["haie"]
    assert r["etat_operation"] == "partielle"
    maison.op("M24.2", {"elements": [{**FENETRE, "etat_epoque": "ouverte"}]}, f, statut=422)
    maison.op("M24.2", {"elements": [{**FENETRE, "etat_actuel": "atténue de 20 dB"}]}, f, statut=422)
    maison.op("M24.2", {}, f, statut=409)


@pytest.mark.couvre("M24.3")
@pytest.mark.limite("M24.3")
def test_etapes_dans_l_ordre_et_autre_origine(maison):
    f = faire(maison, 2)

    def et(nom, statut="etablie", cit="S001@1:L01"):
        return {"etape": nom, "statut": statut, "citation": cit}
    m = maison.op("M24.3", {"etapes": [et("reconnaissance")]}, f, statut=422)
    assert "suppose" in m["erreur"]["message"]
    maison.op("M24.3", {"etapes": [et("transmission", cit=None)]}, f, statut=422)
    r = maison.op("M24.3", {"etapes": [et("transmission"), et("audibilite")]}, f)
    assert r["etat_operation"] == "partielle"
    r = maison.op("M24.3", {"etapes": [et("transmission"), et("audibilite")], "autres_origines": [{"libelle": "groupe électrogène", "hypothese": True}]}, f)
    s = r["sections"]["3"]["sortie"]
    assert {x["etape"]: x["statut"] for x in s["etapes"]} == {"transmission": "etablie", "audibilite": "etablie", "reconnaissance": "ouverte", "localisation": "ouverte", "datation": "ouverte"}
    assert r["etat_operation"] == "realisee"


@pytest.mark.limite("M24.4")
def test_situation_contredite_niveau_ecrit_et_mesures(maison):
    bruit = {"station": "rue", "grandeur": "bruit de fond", "role": "bruit_de_fond", "valeur": 38, "unite": "dB", "instant": "23 h", "x": 30, "y": 40, "citation": "S001@1:L06"}
    f = faire(maison, 2, {**FENETRE, "etat_epoque": "ouverte", "citation": "S001@1:L03"}, [bruit])
    maison.op("M24.4", {"situations": SITUATIONS}, f, statut=409)
    maison.op("M24.3", {"etapes": [], "recherche": "registres de chantier"}, f)
    maison.op("M24.4", {"situations": SITUATIONS, "commentaire": "environ 45 dB au salon"}, f, statut=422)
    maison.op("M24.4", {"situations": [SITUATIONS[0], {**SITUATIONS[0], "nom": "b"}]}, f, statut=422)
    s = maison.op("M24.4", {"situations": SITUATIONS}, f)["sections"]["4"]["sortie"]
    assert s["restent_possibles"] == ["ouverte"]
    assert s["situations"][1]["contredite_par"][0]["ref"] == "S001@1:L03"
    assert [m["mesure"].split()[0] for m in s["mesures_manquantes"]] == ["niveau", "atténuation"]


@pytest.mark.limite("M24.5")
def test_reponse_sans_question_ou_sans_piece(maison):
    f = faire(maison, 4)
    o = {"nom": "g", "present": "oui", "en_mesure": "oui"}
    for x in ({"interroge": "oui", "reponse": "non_percu"}, {"interroge": "non", "reponse": "non_percu", "citation": "S001@1:L05"}):
        maison.op("M24.5", {"observateurs": [{**o, **x}]}, f, statut=422)
    r = maison.op("M24.5", {"observateurs": [{**o, "en_mesure": "non", "interroge": "oui", "reponse": "non_percu", "citation": "S001@1:L05"}]}, f)
    assert r["sections"]["5"]["sortie"]["observateurs"][0]["qualification"] == "detection_impossible"
