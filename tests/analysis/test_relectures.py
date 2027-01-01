"""Deux lectures des mêmes vingt lignes : quinze reformulées, trois contraires, deux absentes. Le compte doit être exact."""
import pytest

from backend.analysis.relectures import ACCORDS, comparer, regrouper

REFORMULEES = [
    ("La barque part à 21 h 07", "Départ de la barque vers vingt et une heures sept"), ("Le quai est vide", "Le quai était désert, vide de tout passant"),
    ("Le gardien ferme la grille à minuit", "Fermeture de la grille par le gardien, à minuit"), ("Une lanterne brûle sur le ponton", "Le ponton est éclairé par une lanterne"),
    ("Le sac pèse 12 kg", "Poids du sac : douze kilos"), ("Le témoin n'a vu personne", "Aucune personne vue par le témoin"), ("La porte n'était pas verrouillée", "Porte trouvée sans verrou, pas verrouillée"),
    ("Le registre porte trois signatures", "3 signatures figurent au registre"), ("La pluie cesse avant 20 h", "Fin de la pluie avant 20 heures"), ("Le passeur connaît le chemin du moulin", "Chemin du moulin connu du passeur"),
    ("La clé est retrouvée sous le banc", "On retrouve la clé sous un banc"), ("Le bac transporte deux chevaux", "Deux chevaux sont transportés par le bac"), ("Le chien aboie pendant dix minutes", "Aboiements du chien pendant 10 minutes"),
    ("La lettre est datée du 4 mars", "Lettre datée du quatre mars"), ("Le feu du phare est rouge", "Phare : feu rouge")]
CONTRAIRES = [("Le témoin reconnaît le manteau", "Le témoin ne reconnaît pas le manteau"), ("Le train arrive à 18 h 10", "Le train arrive à 18 h 40"), ("Deux hommes montent à bord", "Trois hommes montent à bord")]


def r(t, **kw):
    return {"lecture": t, **kw}


@pytest.mark.parametrize("a,b", REFORMULEES)
def test_reformuler_est_un_accord(a, b):
    assert comparer([r(a)], [r(b)])[0] in ACCORDS


@pytest.mark.parametrize("a,b", CONTRAIRES)
def test_contredire_est_un_ecart(a, b):
    assert comparer([r(a)], [r(b)])[0] in ("negation", "valeur")


def test_compte_exact_sur_vingt_lignes():
    from backend.agents.rapprochement import comparer as compter
    un = [{"ref": f"S001@1:l{i}", "texte": a, "proposition": f"P{i:03d}"} for i, (a, _) in enumerate([*REFORMULEES, *CONTRAIRES, ("Le coffre est ouvert", None), ("Le coffre est lourd", None)], 1)]
    deux = [{"ref": f"S001@1:l{i}", "texte": b, "proposition": f"P{i + 100}"} for i, (_, b) in enumerate([*REFORMULEES, *CONTRAIRES], 1)]
    assert compter(un, deux)["compte"] == {"communs": 15, "ecarts": 3, "premiere_seule": 2, "seconde_seule": 0}


def test_champs_dits_par_le_lecteur_priment():
    assert comparer([r("Le quai, vu du bac", negation=False)], [r("Le quai, vu du bac, sans doute", negation=False)])[0] in ACCORDS
    assert comparer([r("Distance au quai", valeur="40 m")], [r("Distance au quai, lue", valeur="60 m")])[0] == "valeur"


def test_bornes_differentes():
    assert comparer([r("Départ à 21 h 07")], [r("Départ à 21 h 07", borne_min="21 h 05", borne_max="21 h 10")])[0] == "bornes"


def test_plage_et_ligne_se_comparent_ensemble():
    g = regrouper(["S001@1:l5-l9", "S001@1:l6", "S001@1:l12", "S002@1:l6", "S001@1:p2#z1"])
    assert g["S001@1:l5-l9"] == g["S001@1:l6"] == "S001@1:l6" and g["S001@1:l12"] == "S001@1:l12" and g["S002@1:l6"] == "S002@1:l6" and g["S001@1:p2#z1"] == "S001@1:p2#z1"
