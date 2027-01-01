"""Une citation exacte par assertion : cinq lignes citées restent cinq citations, un renvoi faux se refuse."""
import json

import pytest

from backend.agents import besoins
from backend.modules import cadre
from tests.modules.outils import objet

cadre.charger()
TXT = "\n".join(["La barque part à 21 h 07.", "Le quai est vide.", "Une lanterne brûle.", "Le gardien ferme la grille.", "Un chien aboie.", "Fait à la capitainerie.", "Le greffier.", "Signature illisible."])
ENONCES = ["La barque part à 21 h 07", "Le quai est vide", "Une lanterne brûle", "Le gardien ferme la grille", "Un chien aboie"]


@pytest.fixture
def piece(client):
    client.importer("carnet.txt", TXT)
    return client


def _finir(c, f, n, nature="observation", **kw):
    c.op("M09.3", {"codages": [{"rang": i, "nature": nature} for i in range(1, n + 1)]}, f)
    c.op("M09.4", {"attributs": [{"rang": i, "polarite": "affirmative", "certitude": "ferme", **kw} for i in range(1, n + 1)]}, f)
    return c.op("M09.5", {}, f)


@pytest.mark.couvre("M09.2", "M09.5")
@pytest.mark.parametrize("fiche", ["S001@1:l8", "S001@1:l1-l8"])
def test_cinq_lignes_gardent_cinq_citations(piece, fiche):
    f = piece.op("M09.1", {"citation": fiche})["code"]
    r = piece.op("M09.2", {"propositions": [{"enonce": e, "citation": f"S001@1:l{i}"} for i, e in enumerate(ENONCES, 1)]}, f)
    assert not [a for a in r["alertes"] if "mot important" in a]
    r = _finir(piece, f, 5)
    assert [a["citation"] for a in r["sections"]["5"]["sortie"]["assertions"]] == [f"S001@1:l{i}" for i in range(1, 6)]
    lues = [piece.get(f"/objects/{c}")["donnees"] for c in r["crees"]]
    assert [x["citation"] for x in lues] == [f"S001@1:l{i}" for i in range(1, 6)]
    assert [x["extrait"] for x in lues] == TXT.split("\n")[:5]
    assert r["crees"][2] in piece.get("/citation", params={"ref": "S001@1:l3"})["usages"]
    vue = next(v for v in piece.get(f"/fiches/{f}")["vues"] if v["type"] == "tableau")
    assert [x[vue["colonnes"].index("Passage cité")] for x in vue["lignes"]] == [{"ref": f"S001@1:l{i}"} for i in range(1, 6)]


@pytest.mark.limite("M09.2")
def test_renvoi_a_une_autre_ligne_refuse(piece):
    f = piece.op("M09.1", {"citation": "S001@1:l8"})["code"]
    m = piece.op("M09.2", {"propositions": [{"enonce": "Le quai est vide (l2)"}]}, f, statut=422)["erreur"]["message"]
    assert "l2" in m and "l8" in m and "citation" in m and "S001" not in m
    piece.op("M09.2", {"propositions": [{"enonce": "Le quai est vide (l2)", "citation": "S001@1:l3"}]}, f, statut=422)
    piece.op("M09.2", {"propositions": [{"enonce": "Le quai est vide (l2)", "citation": "S001@1:l2"}]}, f)
    # Une plage est une citation comme une autre, et la révision de la fiche est reprise si elle n'est pas écrite.
    r = piece.op("M09.2", {"propositions": [{"enonce": "Le quai est vide et une lanterne y brûle (l2-l3)", "citation": "S001:l2-l3"}]}, f)
    assert r["sections"]["2"]["sortie"]["propositions"][0]["citation"] == "S001@1:l2-l3"


@pytest.mark.limite("M09.2")
def test_citation_propre_verifiee(piece):
    piece.importer("autre.txt", "Une autre pièce.")
    f = piece.op("M09.1", {"citation": "S001@1:l8"})["code"]
    for p, motif in (({"citation": "S001@1:l99"}, "l99"), ({"citation": "S002@1:l1"}, "nouvelle fiche"), ({"citation": "S001@1:l2", "fragment": "lanterne brûle"}, "extrait")):
        assert motif in piece.op("M09.2", {"propositions": [{"enonce": "Le quai est vide", **p}]}, f, statut=422)["erreur"]["message"]


def test_alerte_sans_refus_quand_le_passage_ne_porte_rien(piece):
    f = piece.op("M09.1", {"citation": "S001@1:l8"})["code"]
    r = piece.op("M09.2", {"propositions": [{"enonce": "La barque part à 21 h 07"}, {"enonce": "La signature ne se lit pas"}]}, f)
    a = [x for x in r["alertes"] if "mot important" in x]
    assert r["etat_operation"] == "realisee" and len(a) == 1 and a[0].startswith("Proposition 1") and "l8" in a[0]


def test_nature_et_attributs_lus_dans_le_passage_de_la_proposition(client):
    client.importer("audition.txt", "Avez-vous vu la barque ?\nJe ne sais plus.\nLa barque était verte.")
    f = client.op("M09.1", {"citation": "S001@1:l3"})["code"]
    client.op("M09.2", {"propositions": [{"enonce": "La barque a été vue", "citation": "S001@1:l1"}]}, f)
    client.op("M09.3", {"codages": [{"rang": 1, "nature": "observation"}]}, f, statut=422)
    client.op("M09.2", {"propositions": [{"enonce": "Le témoin ne sait plus", "citation": "S001@1:l2"}]}, f)
    client.op("M09.3", {"codages": [{"rang": 1, "nature": "declaration"}]}, f)
    client.op("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "ferme"}]}, f, statut=422)


def test_traduction_de_la_fiche_non_reportee_hors_de_son_passage(client):
    client.importer("lettre.txt", "The boat left.\nThe quay was empty.")
    f = client.op("M09.1", {"citation": "S001@1:l1", "traduction": "Le bateau est parti."})["code"]
    r = client.op("M09.2", {"propositions": [{"enonce": "Le bateau est parti"}, {"enonce": "Le quai était vide", "citation": "S001@1:l2"}]}, f)
    assert any("Proposition 2" in a and "traduction" in a for a in r["alertes"])
    a, b = (client.get(f"/objects/{c}")["donnees"] for c in _finir(client, f, 2)["crees"])
    assert a["traduction"] == "Le bateau est parti." and b["traduction"] is None


def test_ancienne_fiche_sans_citation_propre(piece):
    """Une section écrite avant ce champ se lit et se termine sans migration."""
    passage = {"ref": "S001@1:l1", "texte": "La barque part à 21 h 07."}
    s1 = {"passage": passage, "locuteur": None, "question": None, "reserve": None, "traduction": None}
    props = [{"rang": 1, "enonce": "La barque part à 21 h 07", "fragment": None}]
    sec = lambda e, s: {"entree": e, "sortie": s, "etat": "realisee", "motif": "", "alertes": [], "calculs": [], "crees": [], "deps": [["S001@1:l1", "derivation"]]}  # noqa: E731
    f = objet(piece, "MOD", {"sections": {"1": sec({"citation": "S001@1:l1"}, s1), "2": sec({"propositions": [{"enonce": props[0]["enonce"]}]}, {"propositions": props})}}, code="M09-01", module="M09", deps=["S001@1:l1"])
    assert piece.get(f"/fiches/{f}")["vues"][1]["lignes"][0][2] == {"ref": "S001@1:l1"}
    a = _finir(piece, f, 1)["crees"][0]
    assert piece.get(f"/objects/{a}")["donnees"]["citation"] == "S001@1:l1"


@pytest.mark.parametrize("op", ["M09.1", "M09.2", "M43.1", "M43.2"])
def test_aucun_code_de_piece_dans_la_consigne(op):
    """Une lecture aveugle reçoit ce schéma avec des codes d'emprunt : un vrai code l'égarerait."""
    s = json.dumps(besoins.schema(op), ensure_ascii=False)
    assert "S00" not in s
    if op == "M09.2":
        assert "plage" in s
