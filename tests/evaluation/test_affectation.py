"""Affectation vérifiée par énumération, sans supposer comment elle est construite."""
from collections import Counter
from itertools import product

import pytest

from backend.domain.erreurs import Invalide
from backend.evaluation.affectation import affecter, controle
from backend.evaluation.version import CONDITIONS


def _cas(*niveaux):
    return [(f"c{i}", d) for i, d in enumerate(niveaux)]


PLANS = [(3, _cas(1, 2, 3)), (3, _cas(1, 1, 1, 2, 2, 2, 3, 3, 3)), (6, _cas(1, 1, 2, 2, 3, 3)), (9, _cas(1, 2, 2, 2, 3, 3)), (6, _cas(*[1] * 5, *[3] * 7))]


@pytest.mark.recette("X06")
@pytest.mark.parametrize("plan, graine", list(product(range(len(PLANS)), range(40))))
def test_proprietes_de_toute_affectation(plan, graine):
    n, cas = PLANS[plan]
    dif, lecteurs = dict(cas), [f"l{i}" for i in range(n)]
    ps = affecter(cas, lecteurs, CONDITIONS, graine)
    assert len(ps) == n * len(cas) and {(p["lecteur"], p["cas"]) for p in ps} == set(product(lecteurs, dif))       # un dossier, une seule fois par lecteur
    assert set(Counter((p["cas"], p["condition"]) for p in ps).values()) == {n // 3}                              # chaque dossier sous chaque condition, autant de fois
    assert set(Counter((p["ordre"], p["condition"]) for p in ps).values()) == {n // 3}                            # aucune condition toujours première ou dernière
    for lec in lecteurs:
        miens = [p for p in ps if p["lecteur"] == lec]
        assert sorted(p["ordre"] for p in miens) == list(range(1, len(cas) + 1)) and set(Counter(p["condition"] for p in miens).values()) == {len(cas) // 3}
        for d in set(dif.values()):
            k = Counter({c: 0 for c in CONDITIONS}) + Counter(p["condition"] for p in miens if dif[p["cas"]] == d)
            vus = [k[c] for c in CONDITIONS]
            assert max(vus) - min(vus) <= 1, (lec, d, vus)
    assert ps == affecter(list(reversed(cas)), list(reversed(lecteurs)), CONDITIONS, graine)                       # la graine suffit, l'ordre de saisie ne joue pas
    c = controle(cas, ps)
    assert not c["dossier_vu_deux_fois_par_un_lecteur"] and c["ecart_de_rang_max"] == 0 and len({str(v) for v in c["par_condition_et_difficulte"].values()}) == 1


def test_la_graine_change_l_affectation():
    _, cas = PLANS[1]
    vus = {str(affecter(cas, ["a", "b", "c"], CONDITIONS, g)) for g in range(30)}
    assert len(vus) > 20


@pytest.mark.parametrize("n, m, mot", [(2, 3, "Ajoutez 1 lecteur"), (4, 3, "Ajoutez 2 lecteur(s) ou retirez-en 1"), (0, 3, "lecteur"), (3, 4, "Ajoutez 2 dossier(s) ou retirez-en 1"), (3, 2, "Ajoutez 1 dossier"), (3, 0, "dossier")])
def test_effectif_insuffisant_explique(n, m, mot):
    with pytest.raises(Invalide) as e:
        affecter(_cas(*[1] * m), [f"l{i}" for i in range(n)], CONDITIONS, 1)
    assert mot in e.value.message and "chaque" in e.value.message
