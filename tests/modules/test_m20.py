import pytest

from tests.analysis.vues import verifier_vues


def borne(a, b, **kw):
    return {"min": a, "max": b, "hypothese": True, **kw}


def trajet(c, depart, duree, arrivee, k=3, **kw):
    f = c.op("M20.1", {"depart": depart, "duree": duree, "arrivee": arrivee, **kw})["code"]
    return f, {i: c.op(f"M20.{i}", {}, f)["sections"][str(i)]["sortie"] for i in range(2, k + 1)}


@pytest.mark.recette("M20")
@pytest.mark.couvre("M20.1", "M20.2", "M20.3", "M20.5")
def test_recette_fenetre_et_deficit(client):
    dep, arr = borne("21 h 02", "21 h 04"), borne("21 h 07", "21 h 09")
    f, s = trajet(client, dep, borne("6 min", "9 min"), arr)
    assert client.get(f"/fiches/{f}")["sections"]["1"]["sortie"]["bornes"]["duree"] == {"min": 360, "max": 540, "min_inclus": True, "max_inclus": True}
    assert s[2]["heures"] == ["21 h 08", "21 h 09"]
    assert s[2]["arrivee_calculee"]["max"] == 76380
    assert (s[3]["verdict"], s[3]["deficit"]) == ("compatible", 0)
    b = client.op("M20.5", {"parametre": "duree_min", "essais": ["60", "61"]}, f)["sections"]["5"]["sortie"]
    assert b["bascule_haut"] == 60
    verifier_vues(client.get(f"/fiches/{f}")["vues"], "frise", "calcul", "tableau")
    r = client.post(f"/fiches/{f}/recalcul", {"motif": "rejeu à l'identique"})
    assert (r["changees"], r["erreurs"]) == ([], {})
    assert {x["variation"]: x["verdict"] for x in b["essais"]}[61] == "incompatible"
    f, s = trajet(client, dep, borne("8 min", "9 min"), arr)
    assert (s[3]["verdict"], s[3]["deficit"]) == ("incompatible", 60)
    assert "1 min" in s[3]["phrase"]
    assert (s[3]["duree_disponible"]["min"], s[3]["duree_disponible"]["max"]) == (180, 420)
    v = next(b for b in client.get(f"/fiches/{f}")["vues"] if b["type"] == "calcul")
    assert v["resultat"]["durée disponible"] == "3 min à 7 min"


@pytest.mark.couvre("M20.4")
def test_couple_temoin_et_attente_documentee(client):
    client.importer("n.txt", "L01 - Travaux : attente de 90 s à 2 min devant le pont.")
    f, s = trajet(client, borne("21 h 02", "21 h 04"), borne("6 min", "9 min"), borne("21 h 07", "21 h 09"))
    r = client.op("M20.4", {}, f)["sections"]["4"]["sortie"]
    assert (r["duree"]["min"], r["duree"]["max"]) == (360, 420)
    w = r["temoin"]
    assert w["depart"] + w["duree"] == w["arrivee"]
    assert r["couple_impossible"]["manque"] == 180
    r = client.op("M20.4", {"complements": [{"libelle": "attente au pont", "min": "90 s", "max": "2 min", "citation": "S001@1:L01"}]}, f)["sections"]["4"]["sortie"]
    assert (r["avec_complement"]["verdict"], r["avec_complement"]["deficit"]) == ("incompatible", 30)
    assert r["sans_complement"]["verdict"] == "compatible"


@pytest.mark.limite("M20.1")
def test_bornes_sans_source_inversees_ou_ambigues(client):
    ok = {"depart": borne("21 h", "21 h 01"), "duree": borne("1 min", "2 min"), "arrivee": borne("21 h", "22 h")}
    for champ, v in (("depart", {"min": "21 h", "max": "22 h"}), ("depart", borne("22 h", "21 h")), ("depart", borne("21", "22")), ("duree", borne("1 min", "2 min", libre=True)),
                     ("duree", borne(None, None, distance="100")), ("duree", borne(None, None, distance="100", vitesse_max="0"))):
        client.op("M20.1", {**ok, champ: v}, statut=422)


@pytest.mark.limite("M20.2", "M20.3", "M20.4", "M20.5")
def test_ordre_des_operations_bornes_inconnues_et_dependances(client):
    f = client.op("M20.1", {"depart": borne("21 h", None), "duree": borne("1 min", None, libre=True), "arrivee": borne(None, "21 h 30"), "dependances": ["durée lue sur la caméra d'arrivée"]})["code"]
    for k, e in ((3, {}), (4, {}), (5, {"parametre": "duree_min"})):
        assert client.op(f"M20.{k}", e, f, statut=409)["erreur"]["code"] == "en_attente"
    r = client.op("M20.2", {}, f)
    assert r["etat_operation"] == "partielle"
    assert "M19" in r["sections"]["2"]["motif"]
    s = client.op("M20.3", {}, f)["sections"]["3"]
    assert (s["etat"], s["sortie"]["verdict"]) == ("partielle", "non_tranche")
    assert s["sortie"]["bornes_inconnues"] == ["depart.max", "arrivee.min"]
    assert s["sortie"]["duree_max"].startswith("libre")
    client.op("M20.5", {"parametre": "depart_max"}, f, statut=422)
    assert client.op("M20.4", {}, f)["etat_operation"] == "partielle"


def test_frontiere_exclue_et_distance(client):
    f, s = trajet(client, borne("10 h", "10 h"), borne(None, None, distance="1,5", vitesse_max="0,4", libre=True), borne("9 h 50", "10 h 00 min 03,75 s", max_inclus=False))
    assert (s[3]["verdict"], s[3]["deficit"], s[3]["instant_frontiere"], s[3]["frontiere_permise"]) == ("incompatible", 0, True, False)
    f, s = trajet(client, borne("10 h", "10 h"), borne(None, None, distance="1,5", vitesse_max="0,4", libre=True), borne("9 h 50", "10 h 00 min 03,75 s"))
    assert s[3]["frontiere_permise"]


TXT = """L01 - Badge de sortie du laboratoire à 18 h 10.
L02 - Portique du parking, affichage 18 h 12. Son réglage retarde de 1 à 2 min.
L03 - Portique du parking, affichage 18 h 20."""


def scene(client):
    client.importer("r.txt", TXT)
    r = client.op("M18.1", {"nom": "Portique", "date": "2026-02-10", "lectures": [{"cle": "p", "affichage": "18 h 12", "libelle": "passage", "citation": "S001@1:L02"}]})
    h, hor = r["code"], r["crees"][0]
    client.op("M18.2", {"sens": "retarde", "ecart_min": "1 min", "ecart_max": "2 min", "citation": "S001@1:L02"}, h)
    es = client.op("M19.1", {"origine": "2026-02-10T00:00:00+01:00", "actions": [
        {"libelle": "Sortie", "debut_min": "18 h 10", "debut_max": "18 h 10", "citation": "S001@1:L01"},
        {"libelle": "Portique aller", "debut_min": "18 h 12", "debut_max": "18 h 12", "citation": "S001@1:L02"},
        {"libelle": "Portique retour", "debut_min": "18 h 20", "debut_max": "18 h 20", "citation": "S001@1:L03", "horloge": hor}]})["crees"]
    client.op("M18.5", {"evenements": [{"evenement": es[1]}]}, h)
    return h, hor, es


def test_trajet_depuis_evenements_recalcule_quand_l_horloge_change(client):
    h, hor, (sortie, portique, _) = scene(client)
    f, s = trajet(client, {"evenement": sortie}, borne("5 min", None, libre=True), {"evenement": portique})
    assert (s[3]["verdict"], s[3]["deficit"]) == ("incompatible", 60)                            # 18 h 14 au plus tard, 18 h 15 au plus tôt
    client.op("M20.5", {"parametre": "decalage_arrivee"}, f)
    assert client.get(f"/fiches/{f}")["sections"]["5"]["sortie"]["bascule_haut"] == 60
    client.op("M18.2", {"sens": "retarde", "ecart_min": "1 min", "ecart_max": "4 min", "citation": "S001@1:L02"}, h)
    lu = client.get(f"/fiches/{f}")
    assert lu["a_reexaminer"]
    assert lu["sections"]["3"]["sortie"]["verdict"] == "incompatible"                            # l'ancien résultat reste lisible
    r = client.post(f"/fiches/{f}/recalcul", {"motif": "horloge révisée"})
    assert not r["erreurs"]
    assert "M20.3" in r["changees"]
    assert (r["avant"]["3"]["verdict"], r["apres"]["3"]["verdict"]) == ("incompatible", "compatible")
    assert r["apres"]["1"]["bornes"]["arrivee"]["max"] - r["avant"]["1"]["bornes"]["arrivee"]["max"] == 120
    assert client.get(f"/fiches/{f}", params={"rev": lu["rev"]})["sections"]["3"]["sortie"]["verdict"] == "incompatible"
    assert not client.get(f"/fiches/{f}")["a_reexaminer"]


@pytest.mark.transversal("Q12")
def test_horloge_commune_le_decalage_ne_donne_pas_de_marge(client):
    """Huit minutes entre deux lectures du même portique : aucune incertitude de réglage n'en fait neuf."""
    h, hor, (_, aller, retour) = scene(client)
    f, s = trajet(client, {"evenement": aller}, borne("8 min 30 s", None, libre=True), {"evenement": retour})
    assert client.get(f"/fiches/{f}")["sections"]["1"]["sortie"]["repere"]["type"] == "horloge_partagee"
    assert (s[3]["verdict"], s[3]["deficit"]) == ("incompatible", 30)
    client.op("M20.5", {"parametre": "decalage_arrivee"}, f, statut=409)
    f, s = trajet(client, {"evenement": aller}, borne("8 min", None, libre=True), {"evenement": retour})
    assert s[3]["verdict"] == "compatible"
    assert s[2]["heures"] == ["18 h 21", "18 h 22"]


@pytest.mark.transversal("Q19")
@pytest.mark.parametrize(("distance", "retard", "verdict", "deficit"), [(600, 0, "incompatible", 60), (600, 60, "compatible", 0), (480, 0, "compatible", 0), (720, 61, "incompatible", 59)])
def test_le_moteur_suit_les_parametres(client, distance, retard, verdict, deficit):
    arr = 75600 + 240 + retard
    _, s = trajet(client, borne("21 h", "21 h"), borne(None, None, distance=str(distance), vitesse_max="2", libre=True), borne(f"{arr}/1", f"{arr}/1"))
    assert (s[3]["verdict"], s[3]["deficit"]) == (verdict, deficit)
