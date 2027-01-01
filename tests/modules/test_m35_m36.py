import pytest

T = "L01 — Trois fibres bleues trouvées dans le même emballage.\nL02 — Examen visuel : couleur semblable au pull.\nL03 — Analyse instrumentale : composition indistincte.\nL04 — Emballage rouvert le 4 mars."


@pytest.fixture
def m(client):
    client.importer("fibres.txt", T)
    client.f = client.op("M35.1", {"traces": [{"id": f"f{i}", "description": f"Fibre bleue {i}", "collecte": "emballage 2", "compare_a": "pull", "citation": "S001@1:L01"} for i in (1, 2, 3)]})["code"]
    return client


VIS = {"niveau": "ressemblance_visuelle", "conclusion": "couleur semblable"}
GR = {"traces": ["f1", "f2", "f3"], "transfert_commun": "un seul contact avec l'emballage", "autres_sources": ["autre textile bleu"], "temoin": "non_teste"}


@pytest.mark.recette("M35")
@pytest.mark.couvre("M35.1", "M35.2", "M35.3", "M35.4", "M35.5")
def test_trois_fibres_une_observation(m):
    f = m.f
    c = m.op("M35.2", {"comparaisons": [{"trace": f"f{i}", **VIS} for i in (1, 2, 3)]}, f)["sections"]["2"]["sortie"]["comparaisons"]
    assert not any(x["identification"] for x in c)
    assert m.op("M35.3", {"contacts": [{"traces": ["f1", "f2", "f3"], "moment": "emballage", "description": "emballage rouvert", "citation": "S001@1:L04"}]}, f)["sections"]["3"]["sortie"]["contacts"][0]["etat"] == "documenté"
    g = m.op("M35.4", {"groupes": [GR]}, f)["sections"]["4"]["sortie"]
    assert (g["traces_inventoriees"], g["observations_a_comparer"], g["groupes"][0]["famille"]) == (3, 1, "G01")
    m.op("M35.5", {"retirer": "G01", "dependances": [{"conclusion": "contact avec le pull", "appuis": ["G01"]}], "annexe_necessaire": "rapport instrumental"}, f)
    s = m.get(f"/fiches/{f}")["sections"]
    assert len(s["1"]["sortie"]["traces"]) == 3 and s["5"]["sortie"]["effets"][0]["situation"] == "sans appui matériel" and s["5"]["sortie"]["rapport_manquant_pour"] == ["f1", "f2", "f3"]


@pytest.mark.limite("M35.1", "M35.2", "M35.3", "M35.4", "M35.5")
def test_matieres_refusees(m):
    f = m.f
    t = {"id": "a", "description": "abc", "collecte": "abc", "citation": "S001@1:L01"}
    m.op("M35.1", {"traces": [t, t]}, statut=422)
    m.op("M35.2", {"comparaisons": [{"trace": "f1", "niveau": "comparaison_instrumentale", "conclusion": "identique"}]}, f, statut=422)
    m.op("M35.2", {"comparaisons": [{"trace": "f1", "niveau": "comparaison_instrumentale", "conclusion": "composition identique", "citation": "S001@1:L03"}]}, f, statut=422)
    m.op("M35.3", {"contacts": [{"traces": ["f1"], "moment": "transport", "description": "abcdef"}]}, f, statut=422)
    m.op("M35.4", {"groupes": [{**GR, "traces": ["f1"]}]}, f, statut=409)
    m.op("M35.4", {"groupes": [GR, {**GR, "traces": ["f1"]}]}, f, statut=422)
    m.op("M35.5", {"retirer": "G01", "dependances": [{"conclusion": "abcdef", "appuis": ["G01"]}], "annexe_necessaire": "abc"}, f, statut=409)


O = "2014-10-12T00:00:00+02:00"


@pytest.fixture
def a(client):
    client.importer("avis.txt", "L01 — Découverte à 6 h 20.\nL02 — Déclaration administrative à 7 h 15.\nL03 — Constat de l'état du corps.\nL04 — Le délai serait de 2 à 4 h.\nL05 — Second avis, délai de 10 à 12 h.\nL06 — Vu en vie à minuit trente.")
    client.f = client.op("M36.1", {"avis": [{"id": "un", "version": "1", "elements": [{"nature": "constat", "citation": "S001@1:L03"}]}, {"id": "deux", "version": "1", "elements": [{"nature": "interpretation", "citation": "S001@1:L05"}]}]})["code"]
    return client


def _r(g, h, c, **k):
    return {"genre": g, "debut": f"2014-10-12T{h}:00+02:00", "fin": f"2014-10-12T{h}:00+02:00", "citation": c, **k}


DEC, ADM = _r("decouverte", "06:20", "S001@1:L01"), _r("heure_administrative", "07:15", "S001@1:L02")
VIE = _r("dernier_signe_de_vie", "00:30", "S001@1:L06", sert_de_borne=True, justification_borne="contact direct vérifié")


def _d(av, mi, ma, c, **k):
    return {"avis": av, "jusqu_a": "decouverte", "min": mi, "max": ma, "citation": c, "methode": "m", "conditions": "c", "population": "p", "incertitude": "i", **k}


@pytest.mark.recette("M36")
@pytest.mark.couvre("M36.1", "M36.2", "M36.3")
def test_aucune_heure_de_deces_creee(a):
    f = a.f
    a.op("M36.2", {"origine": O, "reperes": [DEC, ADM]}, f)
    a.op("M36.3", {"aucun": True}, f)
    a.op("M36.4", {}, f)
    s = {k: v["sortie"] for k, v in a.get(f"/fiches/{f}")["sections"].items()}
    assert s["1"]["avis"][0]["elements"][0]["nature"] == "constat"
    assert s["2"]["heure_de_l_evenement"].startswith("inconnue") and [(r["genre"], r["min"]) for r in s["2"]["reperes"]] == [("decouverte", 22800), ("heure_administrative", 26100)]
    assert s["3"]["delais"] == [] and s["4"]["exclus_du_calcul"] == ["heure_administrative"]
    assert "evenement_suppose" not in str(s["4"]["ordres"][0]["resultat"].get("temoin")) and a.get("/events-list")["total"] == 0


@pytest.mark.couvre("M36.4", "M36.5")
def test_avis_incompatibles_montres(a):
    f = a.f
    a.op("M36.2", {"origine": O, "reperes": [DEC, VIE]}, f)
    a.op("M36.3", {"delais": [_d("un", "2 h", "4 h", "S001@1:L04"), _d("deux", "10 h", "12 h", "S001@1:L05")]}, f)
    r = a.op("M36.4", {}, f)["sections"]["4"]["sortie"]
    par = {o["selon"]: o["resultat"]["statut"] for o in r["ordres"]}
    assert par == {"un": "coherent", "deux": "conflit", "ensemble des avis": "conflit"}
    q = a.op("M36.5", {"questions": ["Quelles conditions de température ont été retenues ?"], "service": "médecin légiste"}, f)["sections"]["5"]["sortie"]
    assert "datation clinique" in q["reserve_au_specialiste"]


@pytest.mark.limite("M36.1", "M36.2", "M36.3", "M36.4", "M36.5")
def test_medico_legal_refuse(a):
    f = a.f
    e = {"citation": "S001@1:L03"}
    a.op("M36.1", {"avis": [{"id": "un", "version": "1", "elements": [{"nature": "constat", **e}, {"nature": "interpretation", **e}]}]}, statut=422)
    a.op("M36.4", {}, f, statut=409)
    a.op("M36.2", {"origine": O, "reperes": [{**ADM, "sert_de_borne": True, "justification_borne": "seule heure"}]}, f, statut=422)
    a.op("M36.3", {}, f, statut=409)
    r = a.op("M36.3", {"delais": [_d("un", "2 h", "4 h", "S001@1:L04", methode=None)]}, f)
    assert r["etat_operation"] == "partielle" and r["sections"]["3"]["sortie"]["delais"][0]["min_s"] is None
    a.op("M36.5", {"questions": ["Confirmez l'heure de 2 h ?"], "service": "médecin légiste"}, f, statut=422)
