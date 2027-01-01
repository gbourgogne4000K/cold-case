from backend.analysis.temps import heures_du_texte


def test_heure_collee_et_mot_en_h():
    assert [h["secondes"] for h in heures_du_texte("vu à 21h07, puis 21 h 08 et 9h")] == [76020, 76080, 32400]
    assert heures_du_texte("3 hommes et 2 hangars") == []
