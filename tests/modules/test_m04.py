"""M04 : connaissances à part, lots, accès, contrôles humains, reprise et état réel des lectures."""
import json

import pytest

from tests.agents.outils import file_vide, Observateur, lancer, taches, vider  # noqa: F401
from tests.analysis.vues import verifier_vues


@pytest.fixture
def dossier(client):
    for n, t in (("S001", "La barque part à 21 h 07."), ("S002", "Le quai est vide à 22 h 10."), ("S003", "Le registre manque.")):
        client.importer(f"{n}.txt", t + "\n", droit="autorise")
    client.reserve = client.importer("R.txt", "Mot réservé QUETZAL dans la pièce.\n", reserver=True)["reserve"]
    return client


def _plan(c, lecteurs=("R03", "R14")):
    f = c.op("M04.1", {"lecteurs": [{"lecteur": x, "rien_a_declarer": True} for x in lecteurs]})["code"]
    c.op("M04.2", {"lots": [{"nom": "fond", "sources": ["S001", "S002"], "limite": "ne dit rien du registre"}]}, f)
    return f


@pytest.mark.couvre("M04.1", "M04.2", "M04.3", "M04.4", "M04.5")
def test_plan_de_lecture_relu(dossier):
    c = dossier
    f = c.op("M04.1", {"lecteurs": [{"lecteur": c.login, "connaissances": ["Article de presse"], "preferences": ["Thèse du départ NARVAL"], "deja_vus": ["S002"]}, {"lecteur": "R14", "rien_a_declarer": True}]})
    assert [x["statut"] for x in f["sections"]["1"]["sortie"]["lecteurs"]] == ["informe", "rien_declare"] and f["alertes"]
    f = f["code"]
    r = c.op("M04.2", {"lots": [{"nom": "courant", "sources": ["S001"], "limite": "une seule pièce"},
                                {"nom": "urgent", "sources": ["S002", "S001"], "priorite": "conservation_urgente", "motif": "support fragile", "limite": "deux pièces"}]}, f)
    lots = r["sections"]["2"]["sortie"]["lots"]
    assert [x["nom"] for x in lots] == ["urgent", "courant"] and len({x["empreinte"] for x in lots}) == 2
    assert any("partagent S001" in a for a in r["alertes"])
    r = c.op("M04.3", {"acces": [{"lecteur": c.login, "lots": ["urgent"]}, {"lecteur": "R14", "lots": ["courant"]}], "reserves": [c.reserve]}, f)
    s = r["sections"]["3"]["sortie"]
    assert r["etat_operation"] == "realisee" and s["reserves"] == [{"reserve": c.reserve, "etat": "reservee", "test": None, "prediction_figee": False, "revelable": False}]
    assert [x["informe"] for x in s["lecteurs"]] == [True, False] and s["lecteurs"][1]["pieces"] == ["S001"]
    r = c.op("M04.4", {"controles": [{"controle": k, "par": c.login, "moment": "avant toute conclusion"} for k in ("citations_decisives", "conversions", "elements_a_decharge", "desaccords")]}, f)
    assert r["etat_operation"] == "realisee" and "sa propre lecture" in r["alertes"][0]
    r = c.op("M04.5", {"points": [{"lot": "urgent", "reprise": "S002", "blocage": "copie illisible", "questions_independantes": ["Qui tient le registre ?"]}, {"lot": "courant", "reprise": "S001:l1"}]}, f)
    s = r["sections"]["5"]["sortie"]
    assert s["premier_lot_exploitable"] == "courant" and s["premiere_question"] == "Qui tient le registre ?"
    relue = c.get(f"/fiches/{f}")
    assert set(relue["sections"]) == set("12345")
    verifier_vues(relue["vues"], "tableau", "matrice")


@pytest.mark.limite("M04.1", "M04.2", "M04.3", "M04.4", "M04.5")
def test_refus_du_plan(dossier):
    c = dossier
    assert "rien à déclarer" in c.op("M04.1", {"lecteurs": [{"lecteur": "R03"}]}, statut=422)["erreur"]["message"]
    c.op("M04.1", {"lecteurs": [{"lecteur": "inconnu", "rien_a_declarer": True}]}, statut=404)
    f = _plan(c)
    assert "prioritaire" in c.op("M04.2", {"lots": [{"nom": "xx", "sources": ["S001"], "priorite": "original_decisif", "limite": "aucune"}]}, f, statut=422)["erreur"]["message"]
    e = c.op("M04.2", {"lots": [{"nom": "xx", "sources": ["S004"], "limite": "pièce réservée"}]}, f, statut=404)
    assert "QUETZAL" not in json.dumps(e)
    acces = [{"lecteur": "R03", "lots": ["fond"]}]
    assert c.op("M04.3", {"acces": acces}, f, statut=409)["erreur"]["code"] == "en_attente"
    assert "aucune lecture distincte" in c.op("M04.3", {"acces": acces, "reserves": [c.reserve]}, f)["sections"]["3"]["motif"]
    assert "rôle d'analyse" in c.op("M04.4", {"controles": [{"controle": "conversions", "par": "R06", "moment": "après calcul"}]}, f, statut=422)["erreur"]["message"]
    assert c.op("M04.4", {"controles": [{"controle": "conversions", "par": c.login, "moment": "après calcul"}]}, f)["etat_operation"] == "partielle"
    assert "peut avancer sans lui" in c.op("M04.5", {"points": [{"lot": "fond", "reprise": "début", "blocage": "accès refusé"}]}, f, statut=422)["erreur"]["message"]


@pytest.mark.recette("M04")
@pytest.mark.couvre("M04.5")
def test_reserve_invisible_et_panne_d_un_lecteur(dossier):
    """Aucun des deux lecteurs ne retrouve la pièce réservée, et la panne du premier laisse le résultat du second."""
    c = dossier
    f = _plan(c)
    c.op("M04.3", {"acces": [{"lecteur": x, "lots": ["fond"]} for x in ("R03", "R14")], "reserves": [c.reserve]}, f)
    with Observateur() as vu:
        r = lancer(c, "/EXPLORER", modules=["M09", "M43"], sources=["S001", "S002"], simulation={"outils": [{"nom": "chercher", "arguments": {"texte": "quetzal"}}, {"nom": "lire_passage", "arguments": {"ref": "S004@1:l1"}}]})
        vider()
    ts = {t["role"]: t for t in taches(c, r["code"]).values()}
    assert "QUETZAL" not in vu.texte() and "S004" not in vu.texte()
    for role in ("R03", "R14"):
        d = c.get(f"/runs/{r['code']}/tasks/{ts[role]['code']}")
        ech = d["acces"][0]["requete"]["echanges"]
        assert ech[0]["reponse"]["resultat"]["total"] == 0 and ech[1]["reponse"]["ok"] is False and "QUETZAL" not in json.dumps(ech)
    r2 = lancer(c, "/EXPLORER", modules=["M09", "M43"], sources=["S001", "S002"], nouvelle_lecture=True, simulation={"erreur": "definitive", "roles": ["R03"]})
    vider()
    ts = {t["role"] or "jonction": t for t in taches(c, r2["code"]).values()}
    assert ts["R03"]["etat"] == "echoue" and ts["R14"]["etat"] == "a_revoir" and ts["R14"]["propositions"] and ts["jonction"]["etat"] == "partiel"
    lectures = c.op("M04.5", {"points": [{"lot": "fond", "reprise": "S001:l1"}]}, f)["sections"]["5"]["sortie"]["points"][0]["lectures"]
    assert {(x["run"], x["role"], x["etat"]) for x in lectures} >= {(r2["code"], "R03", "echoue"), (r2["code"], "R14", "a_revoir")}
