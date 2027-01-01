import pytest

from tests.modules.outils import objet

T = """L01 — Veste saisie, cote police P-12, cote laboratoire L-7.
L02 — Prélèvement sur la face interne, fraction F1.
L03 — Prélèvement sur la face externe, fraction F2.
L04 — Rapport : la fraction F1 est négative.
L05 — Remise de la veste au laboratoire le 3 mars 2006."""
N = [{"id": "veste", "niveau": "objet", "libelle": "Veste", "cotes": {"police": "P-12", "labo": "L-7"}, "citation": "S001@1:L01"},
     {"id": "f1", "niveau": "prelevement", "parent": "veste", "libelle": "Prélèvement interne", "face": "interne", "cotes": {"labo": "F1"}, "citation": "S001@1:L02"},
     {"id": "f2", "niveau": "prelevement", "parent": "veste", "libelle": "Prélèvement externe", "face": "externe", "cotes": {"labo": "F2"}, "citation": "S001@1:L03"}]
R = {"id": "r1", "rapport": "S001@1:L04", "cote_citee": "F1", "organisme": "labo", "affectations": ["f1"]}
X = {"id": "x1", "reference": "r1", "execute_le": "2006-04", "signe_le": "2006-05", "resultat": "négatif", "citation": "S001@1:L04", "consommation": "totale"}


@pytest.fixture
def s(client):
    client.importer("scelle.txt", T)
    client.f = client.op("M33.1", {"noeuds": N})["code"]
    return client


@pytest.mark.recette("M33")
@pytest.mark.couvre("M33.1", "M33.2", "M33.3", "M33.4", "M33.5")
def test_resultat_limite_a_la_face_interne(s):
    f = s.f
    assert s.get(f"/fiches/{f}")["sections"]["1"]["sortie"]["noeuds"][0]["cotes"] == {"police": "P-12", "labo": "L-7"}
    t = s.op("M33.2", {"transferts": [{"element": "veste", "date": "2006-03-03", "de": "greffe", "a": "laboratoire", "etat": "fermé", "lieu": "accueil", "citation": "S001@1:L05"}]}, f)
    assert t["etat_operation"] == "realisee" and t["sections"]["2"]["sortie"]["lacunes"] == []
    assert [(x["element"], x["date"], x["de"], x["a"], x["citation"]) for x in t["sections"]["2"]["sortie"]["transferts"]] == [("veste", "2006-03-03", "greffe", "laboratoire", "S001@1:L05")]
    assert s.op("M33.3", {"references": [R]}, f)["sections"]["3"]["sortie"]["references"][0]["porte_sur"] == "partie (prelevement)"
    s.op("M33.4", {"examens": [X]}, f)
    s.op("M33.5", {"conclusions": [{"conclusion": "face interne négative", "reference": "r1", "suppose": "f1"}]}, f)
    lu = s.get(f"/fiches/{f}")["sections"]
    c = {x["element"]: x["constat"] for x in lu["4"]["sortie"]["couverture"]}
    assert c == {"veste": "sans résultat documenté", "f1": "résultat documenté", "f2": "sans résultat documenté"}
    assert lu["5"]["sortie"]["conclusions"][0]["statut"] == "peut être examinée"


@pytest.mark.limite("M33.1", "M33.2", "M33.3", "M33.4", "M33.5")
def test_scelles_refuses(s):
    f = s.f
    s.op("M33.1", {"noeuds": [N[0], {**N[1], "niveau": "objet"}]}, statut=422)
    s.op("M33.2", {}, f, statut=409)
    r = s.op("M33.2", {"transferts": [{"element": "veste", "date": "2006-03-03", "a": "laboratoire", "citation": "S001@1:L05"}]}, f)
    assert r["etat_operation"] == "partielle" and "remettant" in r["sections"]["2"]["motif"]
    s.op("M33.3", {"references": [{**R, "affectations": ["f2"]}]}, f, statut=422)
    s.op("M33.4", {"examens": [X]}, f, statut=409)
    s.op("M33.3", {"references": [R, {**R, "id": "r2", "cote_citee": "F?", "affectations": ["f1", "f2"]}]}, f)
    s.op("M33.4", {"examens": [{**X, "signe_le": None}]}, f, statut=422)
    s.op("M33.4", {"examens": [X, {**X, "id": "x2", "execute_le": "2007-01", "signe_le": "2007-02"}]}, f, statut=422)
    s.op("M33.5", {"conclusions": [{"conclusion": "face externe négative", "reference": "r1", "suppose": "f2"}]}, f, statut=422)
    assert s.op("M33.5", {"conclusions": [{"conclusion": "même fraction", "reference": "r2"}]}, f)["sections"]["5"]["sortie"]["conclusions"][0]["statut"] == "suspendue"


@pytest.fixture
def b(client):
    client.importer("bio.txt", "L01 — La personne P1 peut être un contributeur du mélange.\nL02 — Le mélange est partiel.\nL03 — Rapport de vraisemblance de 1200 entre les deux propositions.\nL04 — Le matériau est de la salive.")
    objet(client, "ENT", {"libelle": "P1"}), objet(client, "ENT", {"libelle": "P2"})
    client.f = client.op("M34.1", {"conclusion": "S001@1:L01", "texte": "La personne P1 peut être un contributeur du mélange", "echantillon": "E4", "personnes_comparees": ["ENT01"], "reserves": ["S001@1:L02"]})["code"]
    return client


def _sc(g, o):
    return {"genre": g, "suppose": "abcdef", "observation": o}


@pytest.mark.recette("M34")
@pytest.mark.couvre("M34.1", "M34.2", "M34.3", "M34.4", "M34.5")
def test_contribution_seule(b):
    f = b.f
    b.op("M34.2", {"distinctions": [{"champ": "contribution", "conclusion": "contribution possible", "citation": "S001@1:L01"}]}, f)
    assert b.op("M34.3", {"support": "rapport_complet", "limites": [{"genre": "melange", "citation": "S001@1:L02"}]}, f)["etat_operation"] == "realisee"
    g = ("depot_pertinent", "contact_ordinaire_anterieur", "transfert_indirect", "manipulation_ulterieure")
    assert b.op("M34.4", {"scenarios": [{**_sc(x, f"observation {i}"), "appui": "S001@1:L04" if i == 1 else None} for i, x in enumerate(g)]}, f)["etat_operation"] == "realisee"
    b.op("M34.5", {"exclusions": [], "chiffre": "1200", "citation_chiffre": "S001@1:L03", "propositions_d_origine": ["P1 contribue", "un inconnu contribue"], "questions": ["Le dépôt indirect est-il évalué ?"]}, f)
    s = {k: v["sortie"] for k, v in b.get(f"/fiches/{f}")["sections"].items()}
    assert s["3"] == {"support": "rapport_complet", "limites": [{"genre": "melange", "ref": "S001@1:L02", "texte": "Le mélange est partiel."}]}
    assert [(x["genre"], x["observation"], x["etat"], x["appui"]) for x in s["4"]["scenarios"]] == [(x, f"observation {i}", "documenté en partie" if i == 1 else "à documenter", "S001@1:L04" if i == 1 else None) for i, x in enumerate(g)]
    assert s["1"]["reserves"][0]["texte"] == "Le mélange est partiel." and s["2"]["niveau"] == "échantillon E4"
    ch = s["2"]["champs"]
    assert ch["contribution"]["etat"] == "traité par le rapport" and {ch[c]["etat"] for c in ("mode_de_depot", "periode_de_depot", "activite")} == {"indéterminé"}
    assert s["2"]["attribution_de_l_acte"] == "indéterminée" and s["5"]["chiffre"] == "1200"


@pytest.mark.limite("M34.1", "M34.2", "M34.3", "M34.4", "M34.5")
def test_biologie_refusee(b):
    f = b.f
    b.op("M34.1", {"conclusion": "S001@1:L01", "texte": "P1 est le contributeur", "echantillon": "E4"}, statut=422)
    d = {"champ": "contribution", "conclusion": "possible", "citation": "S001@1:L01"}
    b.op("M34.4", {"scenarios": [_sc("depot_pertinent", "aaaaa"), _sc("transfert_indirect", "bbbbb")]}, f, statut=409)
    b.op("M34.2", {"distinctions": [d, {**d, "champ": "activite"}]}, f, statut=422)
    b.op("M34.2", {"distinctions": [{**d, "conclusion": "P1 est coupable"}]}, f, statut=422)
    b.op("M34.3", {"support": "rapport_complet"}, f, statut=409)
    assert b.op("M34.3", {"support": "resume"}, f)["etat_operation"] == "partielle"
    b.op("M34.2", {"distinctions": [d]}, f)
    b.op("M34.4", {"scenarios": [_sc("depot_pertinent", "aaaaa"), _sc("transfert_indirect", "aaaaa")]}, f, statut=422)
    b.op("M34.5", {"exclusions": ["ENT02"], "questions": ["Et P2 ?"]}, f, statut=422)
    b.op("M34.5", {"chiffre": "1200", "questions": ["Quoi ?"]}, f, statut=422)
