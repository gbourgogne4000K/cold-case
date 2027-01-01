import random
from fractions import Fraction as F

import pytest

from backend.analysis import plages as p


def ens(ps):
    return {x for a, b in ps for x in range(a, b + 1)}


def test_contre_enumeration_exhaustive():
    alea = random.Random(7)
    for _ in range(1500):
        a, b = ([(d, d + alea.randint(0, 5)) for d in (alea.randint(-10, 25) for _ in range(alea.randint(0, 6)))] for _ in range(2))
        A, B = ens(a), ens(b)
        for res, attendu in ((p.union(a), A), (p.difference(a, b), A - B), (p.intersection(a, b), A & B)):
            assert ens(res) == attendu
            assert all(y[0] > x[1] + 1 for x, y in zip(res, res[1:], strict=False))
        assert p.compter(a) == len(A)
        assert ens(p.chevauchements(a)) == {x for x in A if sum(u <= x <= v for u, v in a) > 1}
        assert ens(p.trous(a, -3, 12)) == set(range(-3, 13)) - A


def test_discret_inclusif_et_adjacence():
    assert p.union([(13, 20), (1, 12), (40, 41)]) == [(1, 20), (40, 41)]
    assert p.compter([(7, 7)]) == 1
    assert p.difference([(1, 9)], [(4, 4)]) == [(1, 3), (5, 9)]


def test_continu_demi_ouvert():
    assert p.union([(0, F(1, 3)), (F(1, 3), 1)], continu=True) == [(0, 1)]
    assert p.intersection([(0, 2)], [(2, 3)], continu=True) == []
    assert p.compter([(0, F(7, 2)), (3, 4)], continu=True) == 4
    assert p.difference([(0, 10)], [(F(5, 2), 4)], continu=True) == [(0, F(5, 2)), (4, 10)]


@pytest.mark.parametrize("mauvaise", [[(5, 2)], [(1, 2, 3)], [(0.5, 2)], [(F(1, 2), 2)], [(True, 2)]])
def test_entrees_refusees(mauvaise):
    with pytest.raises(ValueError):
        p.union(mauvaise)
