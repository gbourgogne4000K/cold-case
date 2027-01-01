import pytest

from tests.modules.outils import hypothese, test_t


@pytest.fixture
def d(client):
    client.importer("rapport.txt", "L01 — La porte du hall était fermée.\nL02 — Le rapport de 2015 conclut sans préciser la quantité restante.")
    hypothese(client, "a"), hypothese(client, "b"), hypothese(client, "c")
    return client


P = {"privilegiee": "H01", "rivale": "H02", "limites": "une seule source", "constat_genant": "porte fermée", "appui_genant": "S001@1:L01"}
V = {"version": "La rivale explique le passage par une autre entrée.", "contraintes": [{"critere": "marge horaire", "unite": "min", "privilegiee": "5", "rivale": "0"}]}


@pytest.mark.recette("M41")
@pytest.mark.couvre("M41.1", "M41.2", "M41.3", "M41.4", "M41.5")
def test_asymetrie_de_tolerance(d):
    f = d.op("M41.1", P)["code"]
    r = d.op("M41.2", V, f)
    assert r["etat_operation"] == "partielle" and r["sections"]["2"]["sortie"]["asymetries"][0]["justifiee"] is False
    assert d.op("M41.3", {"elements": [{"element": "S001@1:L01", "genre": "fait_disculpant", "portee": "le hall seul", "couvre": "la soirée"}]}, f)["sections"]["3"]["sortie"]["elements"][0]["ref"] == "S001@1:L01"
    r = d.op("M41.4", {"mesures": [{"critere": "marge horaire", "requis": "10", "disponible_privilegiee": "6", "disponible_rivale": "7"}]}, f)
    x = r["sections"]["4"]["sortie"]["recalculs"][0]
    assert x["initial"]["privilegiee"]["compatible"] and not x["initial"]["rivale"]["compatible"]
    assert [(c["privilegiee"]["compatible"], c["rivale"]["compatible"]) for c in x["communs"]] == [(True, True), (False, False)]
    assert x["communs"][1]["privilegiee"]["deficit"] == "4" and x["change"] and d.get("/calculations")["total"] == 1
    t = test_t(d)
    d.op("M41.5", {"contre_conclusion": "À tolérance égale, rien ne départage les deux lectures.", "test": t, "objection_conservee": "horloge non vérifiée"}, f)
    s = d.get(f"/fiches/{f}")["sections"]
    assert s["5"]["sortie"]["desaccord"] == "conservé" and s["1"]["sortie"]["constat_genant"] == "porte fermée"


@pytest.mark.limite("M41.1", "M41.2", "M41.3", "M41.4", "M41.5")
def test_rivale_refusee(d):
    d.op("M41.1", {**P, "rivale": "H01"}, statut=422)
    f = d.op("M41.1", P)["code"]
    d.op("M41.2", {**V, "contraintes": [{**V["contraintes"][0], "rivale": "peu"}]}, f, statut=422)
    d.op("M41.3", {}, f, statut=409)
    d.op("M41.4", {}, f, statut=409)
    d.op("M41.2", V, f)
    assert "marge horaire" in d.op("M41.4", {}, f)["sections"]["4"]["motif"]
    d.op("M41.3", {"recherches": ["alibi dans les auditions"]}, f)
    d.op("M41.5", {"contre_conclusion": "x" * 30, "test": test_t(d, ("H01", "H03"))}, f, statut=422)


A = {"rapport": "S001@1:L02", "ancienne_question": "La trace est-elle exploitable ?", "resultat": "non concluant", "nouvelle_question": "Une relecture des données brutes change-t-elle la conclusion ?"}
G = {"gains": [{"hypothese": "H01", "si_confirme": "branche maintenue", "si_different": "branche à revoir"}], "controles": ["témoin négatif"], "risque_equivoque": "mélange ininterprétable"}


@pytest.mark.recette("M47")
@pytest.mark.couvre("M47.1", "M47.2", "M47.3", "M47.4", "M47.5")
def test_disponibilite_jamais_inferee(d):
    f = d.op("M47.1", A)["code"]
    d.op("M47.2", {"element": "scellé 4"}, f)
    d.op("M47.3", {**G, "capacite_source": "laboratoire compétent"}, f)
    d.op("M47.4", {"service": "service habilité", "relecture_suffisante": "a_evaluer", "destructif": "a_evaluer_par_le_service"}, f)
    d.op("M47.5", {"autre_explication": "contamination ordinaire", "donnees_a_reproduire": ["tracés"], "conditions": "seuils d'analyse"}, f)
    s = {k: v["sortie"] for k, v in d.get(f"/fiches/{f}")["sections"].items()}
    assert s["1"]["rapport"]["texte"].startswith("Le rapport de 2015") and s["2"]["disponibilite"] == "disponibilité à confirmer"
    assert s["3"]["gains"][0]["hypothese"] == "H01" and s["4"]["faisabilite"] == "à évaluer par le service"
    assert s["5"]["statut"].startswith("préparatoire") and "non précisée" in " ".join(s["5"]["note"])


@pytest.mark.limite("M47.1", "M47.2", "M47.3", "M47.4", "M47.5")
def test_reexamen_refuse(d):
    d.op("M47.1", {**A, "nouvelle_question": A["ancienne_question"]}, statut=422)
    f = d.op("M47.1", A)["code"]
    d.op("M47.4", {"service": "service", "relecture_suffisante": "oui", "destructif": "a_evaluer_par_le_service"}, f, statut=409)
    d.op("M47.2", {"element": "scellé 4", "quantite_restante": "2 mg"}, f, statut=422)
    d.op("M47.3", {**G, "gains": [{**G["gains"][0], "si_different": "branche maintenue"}]}, f, statut=422)
    d.op("M47.5", {"autre_explication": "abcde", "donnees_a_reproduire": ["x"], "conditions": "abcde"}, f, statut=409)
