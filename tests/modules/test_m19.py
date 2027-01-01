import pytest

from tests.analysis.vues import verifier_vues

ORIGINE = "2026-06-02T00:00:00+02:00"


def action(cle, libelle=None, **kw):
    return {"cle": cle, "libelle": libelle or f"Action {cle}", "hypothese": True, **kw}


def chaine(c, total):
    """Trois instants, six minutes au moins entre voisins, `total` au plus entre le premier et le dernier."""
    r = c.op("M19.1", {"origine": ORIGINE, "actions": [action(x) for x in "abc"],
                       "relations": [{"de": "a", "type": "avant", "vers": "b", "hypothese": True}, {"de": "c", "type": "apres", "vers": "b", "hypothese": True}]})
    f = r["code"]
    c.op("M19.2", {"durees": [{"evenement": x, "instant": True, "hypothese": True} for x in "abc"],
                   "ecarts": [{"de": "a", "vers": "b", "min": "6 min", "hypothese": True}, {"de": "b", "vers": "c", "min": "6 min", "hypothese": True},
                              {"de": "a", "vers": "c", "max": total, "hypothese": True}]}, f)
    return f, r["crees"]


@pytest.mark.recette("M19")
@pytest.mark.couvre("M19.5")
def test_recette_deficit_de_deux_minutes_puis_sequence(client):
    f, es = chaine(client, "10 min")
    client.op("M19.5", {"essais": [{"nom": "sans plafond", "desactiver": ["I3"]}]}, f)
    s = client.get(f"/fiches/{f}")
    verifier_vues(s["vues"], "graphe", "tableau")
    r = client.post(f"/fiches/{f}/recalcul", {"motif": "rejeu à l'identique"})
    assert (r["changees"], r["erreurs"]) == ([], {})
    s = s["sections"]["5"]["sortie"]
    assert (s["statut"], s["deficit"], s["minimal"]) == ("conflit", 120, True)
    assert sorted(x["id"] for x in s["conflit"]) == ["I1", "I2", "I3"]
    assert s["compatibles_deux_a_deux"]
    assert {v["variante"]: v["statut"] for v in s["variantes"]} == {"sans plafond": "coherent", "sans I1": "coherent", "sans I2": "coherent", "sans I3": "coherent"}
    f, es = chaine(client, "12 min")
    s = client.op("M19.5", {}, f)["sections"]["5"]["sortie"]
    assert s["statut"] == "coherent"
    t = {x["evenement"]: x["debut"] for x in s["temoin"]}
    assert [t[es[1]] - t[es[0]], t[es[2]] - t[es[1]]] == [360, 360]


@pytest.mark.limite("M19.5")
def test_limite_de_calcul_et_contrainte_inconnue(client):
    f, _ = chaine(client, "10 min")
    r = client.op("M19.5", {"limite": 3}, f)
    assert r["etat_operation"] == "partielle"
    assert r["sections"]["5"]["sortie"]["statut"] == "calcul_partiel"
    client.op("M19.5", {"essais": [{"nom": "x", "desactiver": ["I9"]}]}, f, statut=422)


@pytest.mark.couvre("M19.1", "M19.2", "M19.3", "M19.4")
def test_propagation_ordres_et_periodes_vides(client):
    client.importer("n.txt", "L01 - P ferme la grille entre 20 h et 20 h 10.\nL02 - P arrive au dépôt avant 21 h.")
    r = client.op("M19.1", {"origine": "2026-06-02T12:00:00+02:00", "actions": [
        {"cle": "grille", "libelle": "P ferme la grille", "acteurs": ["P"], "debut_min": "20 h", "debut_max": "20 h 10", "citation": "S001@1:L01"},
        {"cle": "depot", "libelle": "P arrive au dépôt", "acteurs": ["P"], "debut_max": "21 h", "citation": "S001@1:L02"},
        {"cle": "appel", "libelle": "Q téléphone", "acteurs": ["Q"], "debut_min": "20 h 30", "debut_max": "20 h 30", "hypothese": True}],
        "relations": [{"de": "grille", "type": "avant", "vers": "depot", "citation": "S001@1:L02"}, {"de": "appel", "type": "ordre_inconnu", "vers": "depot"}]})
    f, (g, d, a) = r["code"], r["crees"]
    o = client.get(f"/objects/{g}")
    assert o["donnees"]["min_s"] == str(8 * 3600)                       # compté depuis midi
    assert client.get(f"/objects/{d}")["donnees"]["min_s"] is None      # borne ouverte, aucun milieu inventé
    assert client.get(f"/objects/{a}")["etat"] == "suppose"
    r = client.op("M19.2", {"durees": [{"evenement": "grille", "min": "5 min", "max": "5 min", "hypothese": True}, {"evenement": "depot", "instant": True, "hypothese": True},
                                       {"evenement": "appel", "min": "1 min", "libre": True, "hypothese": True}],
                            "ecarts": [{"de": "grille", "vers": "depot", "min": "40 min", "depuis_fin": True, "hypothese": True}]}, f)
    s = r["sections"]["2"]["sortie"]
    assert s["bornes_ouvertes"] == [f"{d} : début au plus tôt inconnu"]
    assert {x["evenement"]: x["max"] for x in s["durees"]} == {g: 300, d: 0, a: "libre"}
    s = client.op("M19.3", {}, f)["sections"]["3"]["sortie"]
    rel = {(p["de"], p["vers"]): p["relation"] for p in s["paires"]}
    assert rel == {(g, d): "avant", (g, a): "avant", (d, a): "apres"}
    assert [o["ordre"] for o in s["ordres"]] == [[g, a, d]]
    assert [(p["de"], p["vers"]) for p in s["imposees"]] == [(g, d)]    # Q n'est qu'une hypothèse
    s = client.op("M19.4", {}, f)["sections"]["4"]["sortie"]
    b = {x["evenement"]: x["apres"] for x in s["evenements"]}
    assert (b[d]["min"], b[d]["max"]) == (8 * 3600 + 2700, 9 * 3600)    # aval : 20 h 45
    assert b[g]["max"] == 8 * 3600 + 600
    assert {v["acteur"] for v in s["vides"]} == {"P"}
    verifier_vues(client.get(f"/fiches/{f}")["vues"], "frise")


@pytest.mark.limite("M19.1")
def test_action_sans_source_ou_double(client):
    client.op("M19.1", {"origine": ORIGINE, "actions": [{"libelle": "Sortie de A"}]}, statut=422)
    client.op("M19.1", {"actions": [action("a")]}, statut=422)
    client.op("M19.1", {"origine": ORIGINE, "actions": [action("a", debut_min="21 h", debut_max="20 h")]}, statut=422)
    r = client.op("M19.1", {"origine": ORIGINE, "actions": [action("a", "Sortir et fermer")]})
    assert "deux actions" in r["alertes"][0]


@pytest.mark.limite("M19.2")
def test_instant_zero_libre_et_inconnu_ne_se_melangent_pas(client):
    f = client.op("M19.1", {"origine": ORIGINE, "actions": [action("a"), action("b")]})["code"]
    for d in ({"instant": True, "min": "1 min"}, {"libre": True, "max": "1 min"}, {"min": "3 min", "max": "2 min"}):
        client.op("M19.2", {"durees": [{"evenement": "a", "hypothese": True, **d}]}, f, statut=422)
    client.op("M19.2", {"ecarts": [{"de": "a", "vers": "b", "hypothese": True}]}, f, statut=422)
    s = client.op("M19.2", {"durees": [{"evenement": "a", "min": "1 min", "hypothese": True}]}, f)["sections"]["2"]["sortie"]
    assert any("maximale inconnue" in x for x in s["bornes_ouvertes"])


@pytest.mark.limite("M19.3", "M19.4")
def test_conflit_et_liste_partielle(client):
    f, _ = chaine(client, "10 min")
    r3, r4 = client.op("M19.3", {}, f), client.op("M19.4", {}, f)
    assert r3["sections"]["3"]["sortie"]["ordres"] == []
    assert r3["etat_operation"] == "partielle"
    assert r4["sections"]["4"]["sortie"]["evenements"] == []
    assert "I3" in r4["sections"]["4"]["motif"]
    f = client.op("M19.1", {"origine": ORIGINE, "actions": [action(x) for x in "abcd"]})["code"]
    client.op("M19.3", {}, f, statut=409)
    client.op("M19.4", {}, f, statut=409)
    client.op("M19.2", {"durees": [{"evenement": "a", "instant": True, "hypothese": True}]}, f)
    r = client.op("M19.3", {"maximum": 5}, f)
    assert r["sections"]["3"]["sortie"]["partiel"]
    assert len(r["sections"]["3"]["sortie"]["ordres"]) == 5


@pytest.mark.transversal("Q12")
def test_horloge_commune_dans_le_reseau(client):
    """Deux lectures à 60 s d'écart : un écart imposé de 61 s est impossible, même avec 30 s d'incertitude de réglage."""
    client.importer("c.txt", "L01 - La borne affiche 10 h 00 puis 10 h 01. Elle retarde de 10 à 40 s.")
    lec = [{"cle": k, "affichage": h, "libelle": "badge", "citation": "S001@1:L01"} for k, h in (("x", "10 h 00"), ("y", "10 h 01"))]
    r = client.op("M18.1", {"nom": "Borne", "date": "2026-06-02", "lectures": lec})
    h, hor = r["code"], r["crees"][0]
    r = client.op("M19.1", {"origine": ORIGINE, "actions": [{"cle": k, "libelle": f"Badge {k}", "debut_min": t, "debut_max": t, "citation": "S001@1:L01", "horloge": hor}
                                                            for k, t in (("x", "10 h"), ("y", "10 h 01"))]})
    f = r["code"]
    client.op("M19.2", {"ecarts": [{"de": "x", "vers": "y", "min": "61", "hypothese": True}]}, f)
    assert hor in client.op("M19.5", {}, f, statut=409)["erreur"]["message"]                     # décalage non établi
    client.op("M18.2", {"sens": "retarde", "ecart_min": "10", "ecart_max": "40", "citation": "S001@1:L01"}, h)
    s = client.op("M19.5", {}, f)["sections"]["5"]["sortie"]
    assert (s["statut"], s["deficit"]) == ("conflit", 1)
    client.op("M18.5", {"evenements": [{"evenement": x} for x in r["crees"]]}, h)                # correction posée : même résultat
    assert client.op("M19.5", {}, f)["sections"]["5"]["sortie"]["deficit"] == 1


def test_conflit_fonde_sur_une_heure_approchee_garde_sa_reserve(client):
    client.importer("h.txt", "L01 - Départ vers 20 h.\nL02 - Arrivée à 20 h 05.\nL03 - Il faut 10 min.\nL04 - Départ à 20 h.")
    for ref, attendu in (("S001@1:L01", ["heures non établies : Départ"]), ("S001@1:L04", [])):
        f = client.op("M19.1", {"origine": "2026-02-10T00:00:00+01:00", "actions": [{"cle": "d", "libelle": "Départ", "debut_min": "20 h", "debut_max": "20 h", "citation": ref},
                                                                                {"cle": "a", "libelle": "Arrivée", "debut_min": "20 h 05", "debut_max": "20 h 05", "citation": "S001@1:L02"}]})["code"]
        client.op("M19.2", {"ecarts": [{"de": "d", "vers": "a", "min": "10 min", "citation": "S001@1:L03"}]}, f)
        r = client.op("M19.5", {}, f)
        s = r["sections"]["5"]["sortie"]
        assert s["statut"] == "conflit" and s["reserves"] == attendu and client.get(f"/objects/{r['calculs'][0]}")["donnees"].get("reserves", []) == attendu
        assert any("sous ces hypothèses" in a for a in r["alertes"]) == bool(attendu)
