import pytest

from backend.analysis.cotes import comparer, comparer_termes, evoque, nomme


@pytest.mark.parametrize("a, b, attendu", [
    ("1/12", "11/2", "non"), ("24-117", "241-17", "non"), ("annexe 7", "annexe 71", "non"), ("A", "B", "non"), ("3", "3 bis", "non"), ("3", "3 A", "non"),
    ("annexe 7", "scellé 7", "non"), ("AX-734", "AX-743", "non"), ("1/12", "1/12/3", "non"),
    ("D 24/117", "D24/117", "oui"), ("D. 24/117", "D 24/117", "oui"), ("scellé n° 3", "Scellé 3", "oui"), ("annexe n°7", "annexe 7", "oui"), ("scellé n° 3", "objet 3", "oui"),
    ("objet E", "E", "oui"), ("AX-734", "AX 734", "oui"), ("1 / 12", "1/12", "oui"), ("scellés numéro 4", "4", "oui"),
    ("24/117", "24-117", "doute"), ("D 24/117", "24/117", "doute"), ("2024/117", "24/117", "doute"), ("003", "3", "doute"), ("24117", "24-117", "doute"), ("E, sac rouge", "E", "doute"),
])
def test_comparer(a, b, attendu):
    assert comparer(a, b) == comparer(b, a) == attendu


@pytest.mark.parametrize("texte, cote, attendu", [
    ("Le laboratoire a comparé les fibres : indistinctes.", "A", "non"), ("À 20 h 12, la porte s'ouvre.", "A", "non"), ("D'après le rapport, rien.", "D", "non"),
    ("Objet D : aucune fibre relevée.", "E", "non"), ("Scellé 11/2 : sang humain.", "1/12", "non"), ("Scellé 1/12 : voir annexe 71.", "annexe 7", "non"), ("Scellé 7 : rien.", "annexe 7", "non"),
    ("Affaire 241-17.", "24-117", "non"),
    ("Objet A : fibres indistinctes.", "A", "oui"), ("A : fibres indistinctes.", "A", "oui"), ("Les fibres de A et de B sont distinctes.", "B", "oui"), ("Objets D et E : rien.", "objet E", "oui"),
    ("Cote D 24/117 versée.", "D 24/117", "oui"), ("Voir cote D24/117.", "D 24/117", "oui"), ("Le scellé n° 3 est ouvert.", "scellé n° 3", "oui"), ("Scellés nos 2, 3 et 4 : néant.", "scellé 4", "oui"),
    ("Voir l'annexe 7.", "annexe 7", "oui"), ("Renvoi aux annexes 6 et 7.", "annexe n° 7", "oui"), ("Second enregistrement transmis séparément.", "second enregistrement", "oui"), ("Le scellé 1/12 est vide.", "1/12", "oui"),
    ("Lot ax-734 reçu.", "AX-734", "oui"), ("objet e : rien", "E", "oui"),
    ("Trois traces et 3 fibres.", "3", "doute"), ("Scellé 3 bis : sang.", "3", "doute"), ("Scellés 1 à 5 : néant.", "scellé 3", "doute"), ("Scellé 1/12/3 : néant.", "1/12", "doute"), ("A comparé les fibres.", "A", "doute"),
    ("Cote D24/117.", "24/117", "doute"), ("Affaire 24/117.", "24-117", "doute"), ("Objets A à E : néant.", "C", "doute"),
])
def test_nommer(texte, cote, attendu):
    assert nomme(texte, cote) == attendu


def test_termes_d_examen():
    assert comparer_termes("comparaison de fibres", "Comparaison des fibres") == "oui" and comparer_termes("quai", "quai nord") == "doute" and comparer_termes("quai", "hangar") == "non"
    assert evoque("fibres indistinctes du témoin", "comparaison de fibres") and not evoque("aucune fibre relevée", "recherche de sang")
