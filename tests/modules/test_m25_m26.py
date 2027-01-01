import pytest


def _v(i, serie, n):
    return {"id": i, "libelle": f"Vue {i}", "support": "S001", "serie": serie, "numero": n}


@pytest.fixture
def p(client):
    client.importer("planches.txt", "L01 — Planche A : vues 1 puis 2.\nL02 — Planche B : vues 1 puis 2.\nL03 — La vue A2 précède la vue B1, même lampe remplacée.")
    client.f = client.op("M25.1", {"vues": [_v("a1", "A", "1"), _v("a2", "A", "2"), _v("b1", "B", "1"), _v("b2", "B", "2")]})["code"]
    return client


ORD = {"ordres": [{"nature": "prise_de_vue", "suite": ["a1", "a2"], "justification": "planche-contact", "citation": "S001@1:L01"}, {"nature": "prise_de_vue", "suite": ["b1", "b2"], "justification": "planche-contact", "citation": "S001@1:L02"}]}
FIN = {"resoudrait": "registre du photographe"}


@pytest.mark.recette("M25")
@pytest.mark.couvre("M25.1", "M25.2", "M25.3", "M25.4", "M25.5")
def test_deux_chaines_et_un_recadrage(p):
    f = p.f
    assert p.op("M25.2", ORD, f)["sections"]["2"]["sortie"]["ordres"][0]["vaut_anteriorite"]
    s = p.op("M25.5", FIN, f)["sections"]["5"]["sortie"]
    assert sorted(s["chaines"]) == [["a1", "a2"], ["b1", "b2"]] and len(s["sans_ordre"]) == 4 and s["instants"] == 4
    assert "auteur" in p.op("M25.1", {"vues": [_v("a1", "A", "1"), _v("a2", "A", "2"), _v("b1", "B", "1"), _v("b2", "B", "2"), _v("a1x", None, None)]}, f)["sections"]["1"]["sortie"]["vues"][4]["inconnus"]
    q = p.op("M25.3", {"parentes": [{"vue": "a1x", "parente": "a1", "genre": "recadrage", "indice": "même grain"}], "cadrages": [{"vue": "a2", "objet": "porte", "visibilite": "zone_non_visible"}]}, f)
    assert (q["sections"]["3"]["sortie"]["vues"], q["sections"]["3"]["sortie"]["prises_distinctes"]) == (5, 4)
    p.op("M25.5", FIN, f)
    s = p.get(f"/fiches/{f}")["sections"]["5"]["sortie"]
    assert s["instants"] == 4 and len(s["chaines"]) == 2
    m = p.op("M25.4", {"fixes": ["fenêtre"], "mobiles": [{"objet": "lampe", "etats": [{"vue": "a1", "etat": "debout"}, {"vue": "a2", "etat": "couchée"}, {"vue": "b1", "etat": "debout"}]}]}, f)["sections"]["4"]["sortie"]["mobiles"][0]
    assert m["changements"] == [{"dernier_avant": "a1", "etat_avant": "debout", "premier_apres": "a2", "etat_apres": "couchée"}] and m["sens_inconnu"] == [["a2", "b1"]]
    r = p.op("M25.5", {**FIN, "raccords": [{"avant": "a2", "apres": "b1", "justification": "lampe remplacée", "citation": "S001@1:L03"}]}, f)["sections"]["5"]["sortie"]
    assert r["sans_ordre"] == [] and r["statut"] == "ordre_total"


@pytest.mark.limite("M25.1", "M25.2", "M25.3", "M25.4", "M25.5")
def test_photographies_refusees(p):
    f = p.f
    p.op("M25.1", {"vues": [_v("a1", "A", "1")] * 2}, statut=422)
    o = ORD["ordres"][0]
    p.op("M25.2", {"ordres": [{**o, "citation": None}]}, f, statut=422)
    assert "aucune antériorité" in p.op("M25.2", {"ordres": [{**o, "nature": "archive"}]}, f)["alertes"][0]
    p.op("M25.3", {}, f, statut=409)
    d = lambda a, b: {"vue": a, "parente": b, "genre": "doublon", "indice": "abc"}  # noqa: E731
    p.op("M25.3", {"parentes": [d("a1", "a2"), d("a2", "a1")]}, f, statut=422)
    p.op("M25.2", {"ordres": [o, {**o, "suite": ["a2", "a1"]}]}, f)
    r = p.op("M25.5", FIN, f)
    assert r["etat_operation"] == "partielle" and r["sections"]["5"]["sortie"]["cycles"]
    p.op("M25.4", {"fixes": ["mur"], "mobiles": [{"objet": "lampe", "etats": [{"vue": "a1", "etat": "x"}, {"vue": "a2", "etat": "y"}]}]}, f, statut=409)


@pytest.fixture
def m(client):
    client.importer("notes.txt", "L01 — Contrôle de l'horloge du lecteur à 21 h.\nL02 — « on y va maintenant »")
    client.f = client.op("M26.1", {"flux": [{"id": "a", "source": "S001", "piste": "vidéo", "duree": "120", "natif": True}, {"id": "b", "source": "S001", "piste": "audio", "duree": "120", "natif": False}]})["code"]
    return client


@pytest.mark.recette("M26")
@pytest.mark.couvre("M26.1", "M26.2", "M26.3", "M26.4", "M26.5")
def test_residu_de_deux_secondes(m):
    f = m.f
    assert "copie" in m.get(f"/fiches/{f}")["sections"]["1"]["alertes"][0]
    s = m.op("M26.2", {"horodatages": [{"flux": "a", "genre": "incruste", "valeur": "21:04"}], "discontinuites": [{"flux": "a", "genre": "coupure", "debut": "30", "fin": "31"}], "lecture_complete": True}, f)["sections"]["2"]["sortie"]
    assert s["horodatages"][0]["citation"] is None and s["discontinuites"][0]["fin"] == 31 or s["discontinuites"][0]["fin"] == "31"
    t = m.op("M26.3", {"passages": [{"flux": "b", "debut": "5", "fin": "8", "texte": "on y va demain", "incertain": ["demain"], "transcription_vue_avant": False, "transcription_existante": "S001@1:L02"}]}, f)["sections"]["3"]["sortie"]["passages"][0]
    assert t["ecoute"] == "sans suggestion" and t["accord"] is False
    g = m.op("M26.4", {"traitements": [{"flux": "a", "derive": "visage.png", "outil": "outil 1", "reglages": {"force": "2"}, "genre": "reconstruction_generative"}]}, f)["sections"]["4"]["sortie"]["traitements"][0]
    assert g["details_recevables"] is False
    r = m.op("M26.5", {"flux_a": "a", "flux_b": "b", "reperes": [{"nom": "claquement", "a": "10", "b": "13"}, {"nom": "sirène", "a": "70", "b": "75"}]}, f)
    assert r["etat_operation"] == "partielle"
    s = m.get(f"/fiches/{f}")["sections"]["5"]["sortie"]
    assert s["decalage"] == 3 and [x["residu"] for x in s["residus"]] == [0, 2] and s["aligne"] is False


@pytest.mark.limite("M26.1", "M26.2", "M26.3", "M26.4", "M26.5")
def test_enregistrements_refuses(m):
    f = m.f
    m.op("M26.1", {"flux": [{"id": "a", "source": "S001", "piste": "v", "natif": True, "copie_de": "zz"}]}, statut=422)
    m.op("M26.2", {"horodatages": [{"flux": "a", "genre": "heure_reelle", "valeur": "21:04"}], "lecture_complete": True}, f, statut=422)
    m.op("M26.3", {"passages": [{"flux": "b", "debut": "100", "fin": "130", "texte": "x", "transcription_vue_avant": False}]}, f, statut=422)
    m.op("M26.4", {}, f, statut=409)
    un = {"flux_a": "a", "flux_b": "b", "reperes": [{"nom": "x", "a": "10", "b": "13"}]}
    assert "un autre" in m.op("M26.5", un, f)["sections"]["5"]["motif"]
    m.op("M26.5", {**un, "flux_b": "a"}, f, statut=422)
