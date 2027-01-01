"""M43 : lot neutre, dépôts scellés, statut d'exposition, comparaison et arbitrage."""
import json

import pytest

from tests.agents.outils import file_vide, Observateur, lancer, taches, vider  # noqa: F401
from tests.analysis.vues import verifier_vues
from tests.modules.outils import hypothese


@pytest.fixture
def dossier(client):
    client.importer("narval.txt", "La barque part à 21 h 07.\nPersonne ne reste sur le quai.\nLe feu est rouge.\n", droit="autorise", titre="Preuve du NARVAL")
    return client


PREMIERE = [{"citation": "S001@1:l1", "lecture": "Départ à 21 h 07", "borne_min": "21 h 07", "borne_max": "21 h 07"}, {"citation": "S001@1:l2", "lecture": "Quai vide"}]


def _pret(c, **kw):
    return c.op("M43.1", {"sources": ["S001"], "question": "Que dit chaque passage ?", **kw})["code"]


def _deposer(c, f, rang, releves, lecteur, **kw):
    return c.op("M43.2", {"rang": rang, "lecteur": lecteur, "releves": releves}, f, **kw)


@pytest.mark.couvre("M43.1", "M43.2", "M43.3", "M43.4", "M43.5")
def test_deux_lectures_scellees_puis_arbitrees(dossier, compte):
    c, b = dossier, compte()
    c.envoyer("PUT", "/members", {"login": b.login, "role": "analyste"})
    b.case = c.case
    f = _pret(c, termes_exclus=["NARVAL"])
    s = c.get(f"/fiches/{f}")["sections"]["1"]["sortie"]
    assert s["passages"] == ["S001@1:l1", "S001@1:l2", "S001@1:l3"] and s["passages_des_pieces"] == 3
    r = _deposer(c, f, "premiere", PREMIERE, c.login)
    assert r["etat_operation"] == "partielle" and "releves" not in r["sections"]["2"]["sortie"]["lectures"]["premiere"]
    # Scellée : ni la fiche, ni ses dépendances, ni les propositions ne montrent le contenu au second lecteur.
    vu = json.dumps([b.get(f"/fiches/{f}"), b.get("/proposals"), b.get(f"/proposals/{b.get('/proposals')['elements'][0]['code']}"), b.get(f"/objects/{f}"), b.get("/events")], ensure_ascii=False)
    assert "Quai vide" not in vu and "S001@1:l2" not in json.dumps(b.get(f"/fiches/{f}")["sections"]["2"])
    r = _deposer(b, f, "seconde", [{"citation": "S001@1:l1", "lecture": "Départ à 21 h 07", "borne_min": "21 h 05", "borne_max": "21 h 10", "incertitude": "minute ronde"},
                                   {"citation": "S001@1:l3", "lecture": "Feu rouge"}], b.login)
    lect = r["sections"]["2"]["sortie"]["lectures"]
    assert r["sections"]["2"]["sortie"]["ouvertes"] and lect["premiere"]["releves"][1]["lecture"] == "Quai vide" and lect["premiere"]["depose_le"] <= lect["seconde"]["depose_le"]
    r = c.op("M43.3", {"a_vu_les_conclusions": False}, f)
    assert r["sections"]["3"]["sortie"]["statut"] == "sans_exposition_connue"
    r = c.op("M43.4", {}, f)
    assert r["etat_operation"] == "partielle" and [(x["ref"], x["genre"]) for x in r["sections"]["4"]["sortie"]["divergences"]] == [
        ("S001@1:l1", "bornes"), ("S001@1:l2", "absent_de_la_seconde"), ("S001@1:l3", "absent_de_la_premiere")]
    r = c.op("M43.4", {"qualifications": [{"ref": "S001@1:l1", "nature": "interpretation", "motif": "marge ajoutée"}, {"ref": "S001@1:l2", "nature": "erreur_de_saisie", "motif": "ligne oubliée"},
                                          {"ref": "S001@1:l3", "nature": "desaccord_reel", "motif": "portée discutée"}]}, f)
    assert r["etat_operation"] == "realisee"
    r = c.op("M43.5", {"arbitrages": [{"ref": "S001@1:l1", "decision": "conserver_le_desaccord", "motif": "le support ne donne pas de marge"},
                                      {"ref": "S001@1:l2", "decision": "corriger_la_seconde", "motif": "la ligne existe"},
                                      {"ref": "S001@1:l3", "decision": "confier_a_un_specialiste", "motif": "code des feux", "responsable": "Service du port"}]}, f)
    s = r["sections"]["5"]["sortie"]
    assert r["etat_operation"] == "realisee" and s["divergences_restantes"] == ["S001@1:l1", "S001@1:l3"] and s["arbitrages"][1]["support"] == "Personne ne reste sur le quai."
    relue = c.get(f"/fiches/{f}")
    assert relue["sections"]["2"]["sortie"]["lectures"]["seconde"]["releves"][0]["borne_min"] == "21 h 05"
    verifier_vues(relue["vues"], "comparaison", "tableau", "liste", "texte")


@pytest.mark.limite("M43.1", "M43.2", "M43.3", "M43.4", "M43.5")
def test_refus_de_la_relecture(dossier, compte):
    c = dossier
    assert "NARVAL" in c.op("M43.1", {"sources": ["S001"], "question": "Le NARVAL explique-t-il tout ?", "termes_exclus": ["NARVAL"]}, statut=422)["erreur"]["message"]
    f = _pret(c, reperes={"S001": ["l1", "l2"]})
    c.op("M43.3", {}, f, statut=409)
    e = _deposer(c, f, "premiere", [{"citation": "S001@1:l3", "lecture": "Feu rouge"}], c.login, statut=422)
    assert "passages préparés" in e["erreur"]["message"]
    assert _deposer(c, f, "premiere", [{"citation": "S001@1:l2", "texte": "Quelqu'un reste", "lecture": "Quai occupé"}], c.login, statut=422)["erreur"]["code"] == "citation_invalide"
    _deposer(c, f, "premiere", PREMIERE, c.login)
    assert "scellée" in _deposer(c, f, "premiere", PREMIERE, c.login, statut=422)["erreur"]["message"]
    assert "même lecteur" in _deposer(c, f, "seconde", PREMIERE, c.login, statut=422)["erreur"]["message"]
    c.op("M43.4", {}, f, statut=409)
    _deposer(c, f, "seconde", PREMIERE[:1], "R14")
    r = c.op("M43.3", {}, f)
    assert r["sections"]["3"]["sortie"]["statut"] == "exposition_inconnue" and r["etat_operation"] == "partielle"
    assert "Aucune divergence" in c.op("M43.4", {"qualifications": [{"ref": "S001@1:l1", "nature": "interpretation", "motif": "rien"}]}, f, statut=422)["erreur"]["message"]
    c.op("M43.4", {}, f)
    assert "rien relevé" in c.op("M43.5", {"arbitrages": [{"ref": "S001@1:l2", "decision": "corriger_la_premiere", "motif": "essai"}]}, f, statut=422)["erreur"]["message"]


@pytest.mark.recette("M43")
@pytest.mark.couvre("M43.2", "M43.3")
@pytest.mark.transversal("Q05")
def test_marqueur_du_premier_lecteur_absent_du_second(dossier):
    """Marqueurs dans le titre, une note de registre et la question : rien n'atteint la requête réelle ni les recherches du lecteur aveugle."""
    c = dossier
    c.envoyer("PATCH", "", {"question": "Le NARVAL a-t-il tout fait ?", "revision_base": c.get("")["revision"]})
    h = hypothese(c, "Note du premier lecteur : NARVAL")
    c.op("M09.1", {"citation": "S001@1:l1", "reserve": "Note NARVAL du premier lecteur"})
    with Observateur() as vu:
        r = lancer(c, "/EXPLORER", modules=["M09", "M43"], question="NARVAL, toujours", simulation={"outils": [{"nom": "chercher", "arguments": {"texte": "narval"}}], "roles": ["R14"]})
        vider()
    assert len(vu.requetes) >= 3 and "NARVAL" not in vu.texte() and h not in vu.texte("R14") and "S001" not in vu.texte("R14")
    ts = {t["role"] or t["genre"]: t for t in taches(c, r["code"]).values()}
    d = c.get(f"/runs/{r['code']}/tasks/{ts['R14']['code']}")
    assert d["acces"][0]["requete"]["echanges"][0]["reponse"] == {"ok": True, "resultat": {"total": 0, "passages_cherches": 3, "resultats": []}}
    # Les propositions du second lecteur deviennent sa lecture, puis celle du premier est versée depuis son dépôt.
    p1, p2 = ts["R14"]["propositions"]
    f = c.post(f"/proposals/{p1}/review", {"decision": "approuver"})["fiche"]["code"]
    c.post(f"/proposals/{p2}/review", {"decision": "approuver"})
    premiers = [p["code"] for p in c.get("/proposals", params={"role": "R03", "operation": "M09.2"})["elements"]]
    r2 = c.op("M43.2", {"rang": "premiere", "lecteur": "R03", "propositions": premiers}, f)
    assert r2["sections"]["2"]["sortie"]["ouvertes"] and len(r2["sections"]["2"]["sortie"]["lectures"]["premiere"]["releves"]) == 3
    s = c.op("M43.3", {"a_vu_les_conclusions": False}, f)["sections"]["3"]["sortie"]
    assert s["statut"] == "sans_exposition_connue" and s["manifeste_controle"] is True
    # Le même lecteur, s'il avait reçu la conclusion, fait une relecture informée.
    assert c.op("M43.3", {"a_vu_les_conclusions": True}, f)["sections"]["3"]["sortie"]["statut"] == "relecture_informee"


@pytest.mark.limite("M43.3")
def test_exposition_enregistree_l_emporte(dossier, compte):
    c, b = dossier, compte()
    c.envoyer("PUT", "/members", {"login": b.login, "role": "analyste"})
    h = hypothese(c, "Conclusion favorite")
    c.op("M04.1", {"lecteurs": [{"lecteur": b.login, "deja_vus": [h]}]})
    f = _pret(c, conclusions_exclues=[h])
    _deposer(c, f, "premiere", PREMIERE, c.login)
    _deposer(c, f, "seconde", PREMIERE, b.login)
    s = c.op("M43.3", {"a_vu_les_conclusions": False}, f)["sections"]["3"]["sortie"]
    assert s["statut"] == "relecture_informee" and h in s["constats"][0]
