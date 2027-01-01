"""Un cas sans anomalie par extension : aucune piste ne doit sortir. Puis une seule variable changée, qui doit changer la conclusion."""
import pytest

from tests.modules.outils import hypothese, test_t

pytestmark = pytest.mark.recette("X06")


def _deposer(c, *pieces):
    for i, t in enumerate(pieces, 1):
        c.importer(f"p{i}.txt", t)


def _rien(c):
    p = c.get("/pistes")
    assert p["total"] == 0 and p["prioritaires"] == []


def test_x01_demande_entierement_couverte(client):
    _deposer(client, "L01 - Affaire 3-14. Peser les lots 1 et 2.", "L01 - Affaire 3-14. Lot 1 : 12 kg.\nL02 - Affaire 3-14. Lot 2 : 9 kg.")
    a = {"affaire": "3-14"}
    f = client.op("X01.1", {"question": "Peser les deux lots", **a, "lignes": [{"id": f"l{i}", "objet": f"lot {i}", "examen": "pesée", "citation": "S001@1:L01"} for i in (1, 2)]})["code"]
    client.op("X01.2", {"reponses": [{"id": f"r{i}", "citation": f"S002@1:L0{i}", **a, "objet": f"lot {i}", "examen": "pesée", "nature": "resultat", "contenu": t} for i, t in ((1, "12 kg"), (2, "9 kg"))]}, f)
    client.op("X01.3", {}, f)
    assert client.op("X01.4", {}, f)["sections"]["4"]["sortie"]["sans_lacune"]
    _rien(client)


def test_x02_reprise_fidele(client):
    _deposer(client, "L01 - Le portail a été fermé vers 19 h.", "L01 - Selon le gardien, le portail a été fermé vers 19 h.")
    m = {"mode": "direct", "debut": "2022-05-04T19:00:00+02:00", "marge": True}
    f = client.op("X02.1", {"decisive": "reprise", "maillons": [{"id": "premier", "citation": "S001@1:L01", **m}, {"id": "reprise", "citation": "S002@1:L01", "reprend": ["premier"], **m}]})["code"]
    assert client.op("X02.2", {}, f)["sections"]["2"]["sortie"]["precisions"] == []
    client.op("X02.3", {}, f), client.op("X02.4", {}, f, statut=(200, 409))
    _rien(client)


def test_x03_fragment_qui_n_ecarte_rien(client):
    _deposer(client, "L01 - étiquette ZB-??", "L01 - ZB-11\nL02 - ZB-27")
    f = client.op("X03.1", {"fragments": [{"id": "a", "citation": "S001@1:L01", "lecture": "ZB-??", "genre": "reference"}]})["code"]
    client.op("X03.2", {"nom": "registre", "complet": "non", "candidats": [{"code": "ZB-11", "citation": "S002@1:L01"}, {"code": "ZB-27", "citation": "S002@1:L02"}]}, f)
    client.op("X03.3", {"meme_identifiant": True}, f), client.op("X03.4", {"controle": "relire l'étiquette", "document": "étiquette"}, f, statut=409)
    _rien(client)


def test_x04_position_insensible_aux_cotes(client):
    _deposer(client, "L01 - Muret à trois mètres de l'axe. Le témoin voit l'enseigne.")
    f = client.op("X04.1", {"zone": "cour", "positions": [{"nom": "Q1", "x": "0", "y": "0", "z": "1,60"}], "obstacles": [{"nom": "muret", "x1": "1", "y1": "3", "x2": "2", "y2": "3", "haut": "1", "citation": "S001@1:L01"}],
                            "variantes": [{"nom": "plus haut", "changements": {"muret.haut": "2"}, "raison": "autre relevé"}]})["code"]
    client.op("X04.2", {"regards": [{"id": "v", "details": [{"nom": "enseigne", "x": "5", "y": "0", "z": "1,60", "citation": "S001@1:L01"}]}]}, f)
    client.op("X04.3", {}, f)
    s = client.op("X04.4", {"document_cotes": "plan de la cour"}, f)["sections"]["4"]["sortie"]
    assert s["cotes_sensibles"] == [] and s["piste"] is None
    _rien(client)


def test_x05_aucun_test_ne_separe(client):
    hs = [hypothese(client, x) for x in ("parti à pied", "parti à vélo")]
    t = test_t(client, hs)
    f = client.op("X05.1", {"question": "Comment est-il parti ?", "hypotheses": hs, "exclusifs": True, "exhaustifs": True})["code"]
    client.op("X05.2", {"tests": [{"test": t, "document": "photographie du hall", "issues": [{"nom": "nette", "restent": hs}, {"nom": "floue", "restent": hs}], "si_inexploitable": "rien ne change", "risque_inexploitable": "cliché perdu", "autorise": True}]}, f)
    assert client.op("X05.3", {}, f)["sections"]["3"]["sortie"]["sans_effet"] == [t]
    client.op("X05.4", {"conditions_comparables": True}, f, statut=(200, 409))
    _rien(client)


@pytest.mark.parametrize("retard, verdict", [("0 s", "incompatible"), ("4 min", "compatible")])
def test_seul_le_decalage_d_horloge_change(client, retard, verdict):
    """Mêmes pièces, mêmes trajets. Seul le décalage de la caméra d'arrivée varie, et la conclusion doit suivre."""
    _deposer(client, f"L01 - Sortie de la halle à 20 h 00 min 00 s, horloge contrôlée.\nL02 - Caméra du dépôt : passage affiché à 20 h 05 min 00 s.\nL03 - La caméra du dépôt retarde de {retard}.\nL04 - Il faut au moins 8 min à pied.")
    o = "2023-03-09T00:00:00+01:00"
    hor = client.op("M18.1", {"nom": "Caméra du dépôt", "date": "2023-03-09", "fuseau": "Europe/Paris", "lectures": [{"cle": "a", "affichage": "20 h 05 min 00 s", "libelle": "passage", "citation": "S001@1:L02"}]})
    client.op("M18.2", {"sens": "retarde", "ecart_min": retard, "ecart_max": retard, "citation": "S001@1:L03"}, hor["code"])
    ev = lambda nom, h, ref, **k: client.op("M19.1", {"origine": o, "actions": [{"libelle": nom, "debut_min": h, "debut_max": h, "citation": ref, **k}]})["crees"][0]  # noqa: E731
    dep, arr = ev("sortie", "20 h 00 min 00 s", "S001@1:L01"), ev("passage", "20 h 05 min 00 s", "S001@1:L02", horloge=hor["crees"][0])
    f = client.op("M20.1", {"depart": {"evenement": dep}, "arrivee": {"evenement": arr}, "duree": {"min": "8 min", "libre": True, "citation": "S001@1:L04"}})["code"]
    client.op("M20.2", {}, f)
    assert client.op("M20.3", {}, f)["sections"]["3"]["sortie"]["verdict"] == verdict
