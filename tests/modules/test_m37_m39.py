import pytest

CADRE = {"question": "Un passage a-t-il eu lieu au repère B ?", "proposition": "Un passage a eu lieu", "contraire": "Aucun passage n'a eu lieu",
         "objet": "silhouette", "lieu": "repère B", "periode": "soirée"}
DIMS = [{"nom": "passage", "valeurs": ["oui", "non"], "change_prediction": "trace au repère B"},
        {"nom": "modalite", "valeurs": ["a_pied", "autre"], "change_prediction": "durée minimale"}]
BR = [{"nom": "pied", "proposition": "Passage à pied", "conditions": {"passage": ["oui"], "modalite": ["a_pied"]}},
      {"nom": "passage", "proposition": "Passage", "conditions": {"passage": ["oui"]}},
      {"nom": "aucun", "proposition": "Aucun passage", "conditions": {"passage": ["non"]}}]


def _branches(c, br=BR):
    f = c.op("M37.1", CADRE)["code"]
    c.op("M37.2", {"dimensions": DIMS}, f)
    c.op("M37.3", {"branches": br}, f)
    c.op("M37.4", {"incluses": [{"branche": br[-1]["nom"], "genre": "erreur_de_source", "motif": "Image mal datée"}], "possibilites_restantes": ["Autre repère"]}, f)
    c.op("M37.5", {"fiches": [{"branche": b["nom"], "argument": "Le plus simple", "objection": "Non vérifié", "refutation": "Séquence continue"} for b in br]}, f)
    return f


@pytest.fixture
def hyp(client):
    _branches(client)
    return client


@pytest.mark.recette("M37")
@pytest.mark.couvre("M37.1", "M37.2", "M37.3", "M37.4", "M37.5")
def test_inclusion_et_incompatibilite(client):
    f = client.get(f"/fiches/{_branches(client)}")
    assert f["sections"]["1"]["sortie"]["contraire"] == CADRE["contraire"] and len(f["sections"]["2"]["sortie"]["dimensions"]) == 2
    rel = {(r["a"], r["b"]): r["relation"] for r in f["sections"]["3"]["sortie"]["relations"]}
    assert rel == {("pied", "passage"): "incluse", ("pied", "aucun"): "incompatible", ("passage", "aucun"): "incompatible"}
    assert f["sections"]["4"]["sortie"]["valeurs_sans_branche"] == []
    hs = {h["code"]: h for h in client.get("/hypotheses")["elements"]}
    assert set(hs) == {"H01", "H02", "H03"} and {"avec": "H01", "relation": "contient"} in hs["H02"]["donnees"]["relations"]
    assert hs["H03"]["donnees"]["explication_ordinaire"] is True
    assert {(a["de"], a["vers"], a["type"]) for a in f["vues"][1]["aretes"]} >= {("pied", "passage", "inclusion")}


@pytest.mark.limite("M37.1", "M37.2", "M37.3", "M37.4", "M37.5")
def test_branches_refusees(client):
    client.op("M37.1", {**CADRE, "contraire": CADRE["proposition"]}, statut=422)
    f = client.op("M37.1", CADRE)["code"]
    client.op("M37.3", {"branches": BR}, f, statut=409)
    client.op("M37.2", {"dimensions": [{**DIMS[0], "valeurs": ["oui", "oui"]}]}, f, statut=422)
    client.op("M37.2", {"dimensions": DIMS}, f)
    r = client.op("M37.3", {"branches": [BR[1], {**BR[1], "nom": "double", "proposition": "Autre rédaction"}]}, f, statut=422)
    assert "critère" in r["erreur"]["message"]
    client.op("M37.3", {"branches": BR[:2]}, f)
    client.op("M37.4", {"possibilites_restantes": ["x"]}, f, statut=409)
    assert client.op("M37.4", {"motif_absence": "sans pertinence ici", "possibilites_restantes": ["x"]}, f)["sections"]["4"]["sortie"]["valeurs_sans_branche"] == ["passage = non"]
    client.op("M37.5", {"fiches": [{"branche": "pied", "argument": "abc", "objection": "abc", "refutation": "abc"}]}, f, statut=409)
    assert client.get("/hypotheses")["total"] == 0


PREV = {"question": "Quel était le retard de la caméra ?", "conditions_communes": "même horloge de référence",
        "attentes": [{"hypothese": "H01", "attendu": "retard d'au moins 165 s"}, {"hypothese": "H03", "attendu": "retard quelconque"}]}
LECT = {"support": "registre d'horloge", "zone": "caméra B", "periode": "la soirée", "critere": "retard en secondes, seuil 165 s", "facteurs_inutilisables": ["page absente"]}
ISS = {"si_favorable": "La marche redevient possible", "si_defavorable": "La marche reste incompatible", "si_inexploitable": "Garder les variantes ouvertes"}


def _prediction(c, reserve=None):
    f = c.op("M39.1", PREV)["code"]
    c.op("M39.2", {**LECT, "reserve": reserve}, f)
    return f, c.op("M39.3", ISS, f)["sections"]["3"]["sortie"]["test"]


@pytest.mark.recette("M39")
@pytest.mark.couvre("M39.1", "M39.2", "M39.3", "M39.4")
def test_gel_revelation_puis_modification_retrospective(hyp):
    hyp.importer("registre.txt", "MARQUEUR : retard de 3 min", reserver=True, non_lue=True)
    f, t = _prediction(hyp, "R01")
    s = hyp.get(f"/fiches/{f}")["sections"]
    assert s["1"]["sortie"]["attentes"][0]["hypothese"] == "H01" and s["2"]["sortie"]["critere"] == LECT["critere"]
    hyp.post("/holds/R01/release", statut=409)
    g = hyp.op("M39.4", {"resultat_deja_connu": False, "lecteurs_exposes": ["lecteur-b"]}, f)["sections"]["4"]["sortie"]
    assert g["qualification"] == "prospective" and g["nombre_de_lecteurs_exposes"] == 1
    assert "MARQUEUR" not in str(hyp.get(f"/fiches/{f}"))
    hyp.post("/holds/R01/release")
    r = hyp.op("M39.3", {**ISS, "si_favorable": "Autre décision écrite après coup"}, f)
    assert r["sections"]["3"]["sortie"]["qualification"] == "retrospective"
    gelee = hyp.get(f"/objects/{t}", params={"rev": g["rev_gelee"]})
    assert gelee["donnees"]["si_favorable"] == ISS["si_favorable"] and gelee["donnees"]["qualification"] == "prospective"
    assert hyp.get(f"/objects/{t}")["donnees"]["si_favorable"].startswith("Autre")


@pytest.mark.limite("M39.1", "M39.2", "M39.3", "M39.4")
def test_predictions_refusees(hyp):
    hyp.op("M39.1", {**PREV, "attentes": [{"hypothese": h, "attendu": "la même chose"} for h in ("H01", "H03")]}, statut=422)
    f = hyp.op("M39.1", PREV)["code"]
    hyp.op("M39.2", {**LECT, "reserve": "R09"}, f, statut=422)
    hyp.op("M39.3", ISS, f, statut=409)
    hyp.op("M39.2", LECT, f)
    hyp.op("M39.3", {**ISS, "si_defavorable": ISS["si_favorable"]}, f, statut=422)
    hyp.op("M39.4", {"resultat_deja_connu": True}, f, statut=409)
    hyp.op("M39.3", ISS, f)
    assert hyp.op("M39.4", {"resultat_deja_connu": True}, f)["sections"]["4"]["sortie"]["qualification"] == "retrospective"


@pytest.mark.couvre("M39.5")
@pytest.mark.limite("M39.5")
def test_prevision_rivale(hyp):
    f, _ = _prediction(hyp)
    hyp.op("M39.5", {"lecteur": hyp.login, "prevision_rivale": "un retard nul", "difference": "distincte"}, f, statut=409)
    assert hyp.op("M39.5", {"lecteur": "R13", "prevision_rivale": PREV["attentes"][0]["attendu"], "difference": "distincte"}, f)["etat_operation"] == "partielle"
    hyp.op("M39.5", {"lecteur": f" {hyp.login.upper()} ", "prevision_rivale": "un retard nul", "difference": "distincte"}, f, statut=409)
    r = hyp.op("M39.5", {"lecteur": "R13", "prevision_rivale": "un retard nul", "difference": "distincte"}, f)
    assert r["etat_operation"] == "realisee" and r["sections"]["5"]["sortie"]["lecteur_reconnu"] == "role" and "déclaré, pas vérifié" not in str(r["sections"]["5"])
    r = hyp.op("M39.5", {"lecteur": "un ami", "prevision_rivale": "un retard nul", "difference": "distincte"}, f)
    assert r["sections"]["5"]["sortie"]["lecteur_reconnu"] is None and "déclaré, pas vérifié" in str(r["sections"]["5"])
