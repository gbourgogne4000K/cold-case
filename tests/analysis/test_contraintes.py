import itertools
import random
from fractions import Fraction as F

import pytest

from backend.analysis import contraintes as ct
from backend.analysis.exact import Intervalle, exact


def c(i, de, vers, mi=None, ma=None, **kw):
    return {"id": i, "de": de, "vers": vers, "min": mi, "max": ma, **kw}


def brut(cs, noms, pas=F(1, 2), m=8):
    """Énumération complète sur une grille au demi, pour trois instants et des bornes entières."""
    grille = [k * pas for k in range(-2 * m, 2 * m + 1)]
    return [dict(zip(noms, v, strict=True)) for v in itertools.product(grille, repeat=len(noms)) if not ct.verifier(cs, dict(zip(noms, v, strict=True)))]


def test_reseau_contre_enumeration():
    alea, n = random.Random(9), {"coherent": 0, "conflit": 0}
    noms = ["x", "y"]
    for _ in range(250):
        cs = [ct.borne("bx", "x", 0, 4), ct.borne("by", "y", -3, 5)]
        for k in range(alea.randint(1, 4)):
            de, vers = alea.sample([ct.ORIGINE, *noms], 2)
            a = alea.randint(-4, 4)
            cs.append(c(f"c{k}", de, vers, a if alea.random() < .8 else None, a + alea.randint(0, 3) if alea.random() < .8 else None,
                        min_inclus=alea.random() < .7, max_inclus=alea.random() < .7))
        r, sol = ct.resoudre(cs), brut(cs, noms)
        n[r["statut"]] += 1
        assert (r["statut"] == "coherent") == bool(sol), cs
        if sol:
            assert ct.verifier(cs, r["temoin"]) == []
            for x in noms:
                b, vals = Intervalle.lu(r["bornes"][x]), [s[x] for s in sol]
                assert (min(vals) == b.min) if b.min_inclus else (min(vals) > b.min)
                assert (max(vals) == b.max) if b.max_inclus else (max(vals) < b.max)
        else:
            assert r["minimal"]
            en_cause = [x for x in cs if x["id"] in r["conflit"]]
            assert ct.resoudre(en_cause)["statut"] == "conflit"
            for x in en_cause:  # minimal : tout retrait rétablit la cohérence
                assert ct.resoudre([y for y in en_cause if y is not x])["statut"] == "coherent"
    assert min(n.values()) > 30


def test_compatibles_deux_a_deux_mais_pas_ensemble():
    cs = [c("ab", "a", "b", 40), c("bc", "b", "c", 40), c("ac", "a", "c", 0, 70)]
    assert ct.paires_compatibles(cs)
    r = ct.resoudre(cs)
    assert (r["statut"], r["deficit"], sorted(r["conflit"]), r["minimal"]) == ("conflit", 10, ["ab", "ac", "bc"], True)
    assert ct.resoudre(cs, desactivees=["bc"])["statut"] == "coherent"
    with pytest.raises(ValueError, match="inconnue"):
        ct.resoudre(cs, desactivees=["zz"])


def test_horloge_partagee_et_trajet_equivalent():
    """Deux lectures à 60 s d'écart sur la même horloge : l'écart reste 60 quel que soit le décalage."""
    cs = [ct.horloge("K", 165, 195), ct.lecture("l1", "e1", "K", 100, 100), ct.lecture("l2", "e2", "K", 160, 160)]
    assert ct.resoudre(cs)["bornes"]["e1"]["min"] == 265
    assert ct.resoudre([*cs, c("d", "e1", "e2", 61)])["statut"] == "conflit"
    assert ct.resoudre([*cs, c("d", "e1", "e2", 60, 60)])["statut"] == "coherent"
    # Traitées comme indépendantes, les mêmes lectures accepteraient à tort 61 s.
    faux = [ct.borne("l1", "e1", 265, 295), ct.borne("l2", "e2", 325, 355), c("d", "e1", "e2", 61)]
    assert ct.resoudre(faux)["statut"] == "coherent"


def test_limite_atteinte_n_etablit_rien():
    cs = [c(f"k{i}", f"n{i}", f"n{i + 1}", 1, 2) for i in range(50)]
    r = ct.resoudre(cs, limite=10)
    assert r["statut"] == "calcul_partiel"
    assert "conflit" not in r
    assert ct.relation(cs, "n0", "n3", limite=10) == "calcul_partiel"
    assert ct.ordres(cs, ["n0", "n1"], limite=10)["partiel"]


def test_relations_et_ordres():
    cs = [c("ab", "a", "b", 1), c("ca", ct.ORIGINE, "c", 0, 100), ct.borne("a", "a", 0, 50), c("eg", "d", "a", 0, 0)]
    assert ct.relation(cs, "a", "b") == "avant"
    assert ct.relation(cs, "b", "a") == "apres"
    assert ct.relation(cs, "c", "b") == "libre"
    assert ct.relation(cs, "a", "d") == "simultane"
    assert ct.relation([c("x", "a", "b", 0)], "a", "b") == "avant_ou_ensemble"
    assert ct.relation([c("x", "a", "b", 0)], "b", "a") == "apres_ou_ensemble"
    assert ct.relation([c("x", "a", "b", 2, 1)], "b", "a") == "conflit"
    r = ct.ordres(cs, ["c", "b", "a"])
    assert sorted("".join(o["ordre"]) for o in r["ordres"]) == ["abc", "acb", "cab"]
    for o in r["ordres"]:
        v = [exact(o["temoin"][e]) for e in o["ordre"]]
        assert v == sorted(v)
    assert ct.ordres(cs, ["a", "b", "c"], maximum=2)["partiel"]
    assert ct.ordres([], ["p", "q"])["ordres"][1]["ordre"] == ["q", "p"]


def test_reseau_de_taille_realiste():
    cs = [ct.borne("o", "n0", 0, 0)] + [c(f"k{i}", f"n{i}", f"n{i + 1}", "1/3", "1/2") for i in range(400)]
    r = ct.resoudre(cs)
    assert r["bornes"]["n400"] == {"min": "400/3", "max": 200, "min_inclus": True, "max_inclus": True}
    k = ct.resoudre([*cs, c("fin", "n0", "n400", None, 133)])
    assert k["deficit"] == "1/3"
    assert len(k["conflit"]) == 401
