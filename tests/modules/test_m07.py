import pytest

from tests.documents import fabrique as fab


def fiche(c, pages):
    c.importer("d.pdf", fab.pdf(pages))
    return c.op("M07.1", {})["code"]


def plage(etat, a, b, **kw):
    return {"source": "S001", "unite": "page", "etat": etat, "debut": a, "fin": b, **kw}


@pytest.mark.recette("M07")
@pytest.mark.couvre("M07.2", "M07.5")
def test_cent_pages_deux_lectures_qui_se_chevauchent(client):
    f = fiche(client, [f"Texte {n}." for n in range(1, 101)])
    b = client.op("M07.2", {"plages": [plage("examine", 1, 20), plage("examine", 16, 30)]}, f)["sections"]["2"]["sortie"]
    assert [d["nouvelles"] for d in b["declarations"]] == [20, 10] and b["bilans"][0]["examine_lisible"] == 30 and b["bilans"][0]["relues"] == [[16, 20]]
    r = client.op("M07.5", {}, f)
    t = r["sections"]["5"]["sortie"]["par_type"]["page"]
    assert (t["recu"], t["indexe"], t["examine"], t["restants"], t["attendu"], t["pourcentage_examine"]) == (100, 100, 30, 70, None, None)
    assert r["etat_operation"] == "partielle" and r["sections"]["5"]["sortie"]["reprise"]["repere"] == "p31"
    client.op("M07.2", {"plages": [plage("attendu", 1, 100, note="sommaire du dossier")]}, f)
    client.post(f"/fiches/{f}/recalcul", {"motif": "total connu"})
    lu = client.get(f"/fiches/{f}")
    t = lu["sections"]["5"]["sortie"]["par_type"]["page"]
    assert (t["pourcentage_examine"], t["restants"]) == ("30", 70)
    assert next(v for v in lu["vues"] if v["type"] == "bandes")["total"] == 100


@pytest.mark.limite("M07.2", "M07.5")
def test_illisible_et_denominateur_partiel(client):
    client.op("M07.5", {}, client.op("M09.1", {"citation": client.importer("a.txt", "un")["source"] + ":l1"})["code"], statut=422)
    client.op("M07.5", {}, statut=409)
    client.importer("d.pdf", fab.pdf(["a b", fab.image("z", taille=(40, 30), corps=10), "c d"]))
    f = client.op("M07.1", {})["code"]
    p = {"source": "S002", "unite": "page", "etat": "examine"}
    r = client.op("M07.2", {"plages": [{**p, "debut": 1, "fin": 3}]}, f)
    assert r["etat_operation"] == "partielle" and "S002 : 2" in r["sections"]["2"]["motif"]
    client.op("M07.2", {"plages": [{**p, "debut": 2, "fin": 2}]}, f, statut=422)
    client.op("M07.2", {"plages": [{**p, "etat": "attendu", "debut": 1, "fin": 4, "note": "bordereau"}]}, f)
    r = client.op("M07.5", {}, f)
    s = r["sections"]["5"]["sortie"]
    assert s["par_type"]["page"]["pourcentage_examine"] == "50" and s["par_type"]["ligne"]["pourcentage_examine"] is None
    assert any("1 page(s) attendue(s) et non reçue(s)" in a for a in r["alertes"]) and s["sans_total_attendu"] == ["S001 (ligne)"]


@pytest.mark.couvre("M07.1")
@pytest.mark.limite("M07.1")
def test_types_d_unites_jamais_additionnes(client):
    client.op("M07.1", {}, statut=409)
    client.importer("a.txt", "un\ndeux")
    client.importer("t.xlsx", fab.xlsx())
    client.importer("z.bin", b"\x00\x01\x02")
    r = client.op("M07.1", {})
    s = r["sections"]["1"]["sortie"]
    assert s["totaux_par_type"] == {"ligne": 2, "cellule": 5, "commentaire": 1} and "total" not in s
    assert r["etat_operation"] == "partielle" and s["sans_unite"] == ["S003"] and s["supports"][0]["bornes"]["ligne"] == ["l1", "l2"]


@pytest.mark.couvre("M07.3")
@pytest.mark.limite("M07.3")
def test_elements_sensibles_et_verdict_sur_l_image(client):
    client.importer("scan.png", fab.image("R : il n'était pas là à 21h07\navec Martin, 1,80 m"))
    f = client.op("M07.1", {})["code"]
    assert "en attente" in client.op("M07.3", {"source": "S001"}, f, statut=409)["erreur"]["message"]
    client.post("/sources/S001/ocr", {})
    s = client.op("M07.3", {"source": "S001"}, f)["sections"]["3"]["sortie"]
    assert {"heure", "negation", "decimale", "nom", "locuteur"} <= {x["categorie"] for x in s["elements"]}
    h = next(x for x in s["elements"] if x["categorie"] == "heure")
    assert h["element"] == "21h07" and h["confiance"] is not None
    client.op("M07.3", {"source": "S001", "verdicts": [{"repere": "img1", "element": "22h07", "lecture": "21h07"}]}, f, statut=422)
    r = client.op("M07.3", {"source": "S001", "verdicts": [{"repere": "img1", "element": "21h07", "lecture": "21h01"}]}, f)
    s = r["sections"]["3"]["sortie"]
    assert r["etat_operation"] == "partielle" and s["ecarts"] == [{"repere": "img1", "texte": "21h07", "image": "21h01"}]
    assert next(x for x in s["elements"] if x["categorie"] == "heure")["etat"] == "controle"


@pytest.mark.couvre("M07.4")
@pytest.mark.limite("M07.4")
def test_phrase_a_cheval_et_union_des_lots(client):
    f = fiche(client, ["Il est parti. La porte du hangar était", "ouverte ce soir. Qui l'a vu ?", "Personne.", "Fin du texte."])
    client.op("M07.4", {"source": "S001", "lots": [{"debut": 3, "fin": 9}]}, f, statut=422)
    r = client.op("M07.4", {"source": "S001", "lots": [{"debut": 1, "fin": 1}, {"debut": 2, "fin": 3}, {"debut": 3, "fin": 3}]}, f)
    s = r["sections"]["4"]["sortie"]
    assert (s["compte"], s["somme_des_lots"], s["lus_deux_fois"], s["trous"]) == (3, 4, [[3, 3]], [[4, 4]])
    assert s["coupures"][0]["texte"] == "La porte du hangar était ouverte ce soir." and s["a_reprendre"] == [["p1", "p2"]]
    assert s["coupures"][1]["genre"] == "question et réponse séparées" and s["coupures"][1]["lue_ensemble"]
    assert r["etat_operation"] == "partielle" and r["calculs"]
    assert client.op("M07.4", {"source": "S001", "lots": [{"debut": 1, "fin": 2}, {"debut": 2, "fin": 3}]}, f)["etat_operation"] == "realisee"
