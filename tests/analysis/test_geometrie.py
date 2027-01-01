import random
from fractions import Fraction as F

import pytest

from backend.analysis import geometrie as g
from backend.analysis.exact import exact


def boite(nom, mi, ma):
    return {"nom": nom, "type": "boite", "min": mi, "max": ma}


def hasard(alea):
    def q(a=0, b=8):
        return F(alea.randint(a * 2, b * 2), 2)
    t = alea.randint(0, 2)
    if t == 0:
        x, y, z = (sorted((q(), q())) for _ in range(3))
        return boite("v", [x[0], y[0], z[0]], [x[1], y[1], z[1]])
    bas, haut = sorted((q(), q()))
    if t == 1:
        while True:
            b = [[q(), q()] for _ in range(alea.choice((3, 4)))]
            if g.aire(b) and (len(b) == 3 or simple(b)):
                return {"nom": "v", "type": "prisme", "base": b, "bas": bas, "haut": haut}
    a, c = [q(), q()], [q(), q()]
    if a == c or bas == haut:
        return hasard(alea)
    return {"nom": "v", "type": "mur", "de": a, "a": c, "bas": bas, "haut": haut,
            "ouvertures": [{"debut": "1/4", "fin": "3/4", "bas": bas, "haut": (bas + haut) / 2}] if alea.random() < .5 else []}


def simple(b):
    """Quadrilatère sans arêtes opposées qui se touchent."""
    def cote(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return (v > 0) - (v < 0)

    def coupe(p, q, r, s):
        return cote(p, q, r) * cote(p, q, s) <= 0 and cote(r, s, p) * cote(r, s, q) <= 0
    return not coupe(b[0], b[1], b[2], b[3]) and not coupe(b[1], b[2], b[3], b[0])


def test_coupe_2d_et_noyau_3d_disent_la_meme_chose():
    alea, n = random.Random(17), {"bloque": 0, "libre": 0, "rasant": 0}
    for _ in range(4000):
        o, c = ([F(alea.randint(0, 16), 2) for _ in range(3)] for _ in range(2))
        if o[:2] == c[:2]:
            continue
        v = hasard(alea)
        r = g.visee(o, c, [v])
        n[r["etat"]] += 1
        assert (r["etat"] == "bloque") == (g.coupe(o, c, [v])["bloquants"] == ["v"]), (o, c, v, r)
        # Symétrie : la visée ne dépend pas du sens.
        assert g.croiser(c, o, v) == r["etat"]
    assert min(n.values()) > 80


def test_boite_contre_echantillons_le_long_du_segment():
    """Un point du segment strictement à l'intérieur suffit à bloquer ; aucun point dans le volume fermé exclut le blocage."""
    alea = random.Random(2)
    for _ in range(800):
        o, c, a = ([alea.randint(0, 6) for _ in range(3)] for _ in range(3))
        if o == c:
            continue
        b = [x + alea.randint(1, 3) for x in a]
        pts = [[x + F(k, 60) * (y - x) for x, y in zip(o, c, strict=True)] for k in range(61)]
        etat = g.croiser(o, c, boite("v", a, b))
        if any(all(p < q < r for p, q, r in zip(a, x, b, strict=True)) for x in pts):
            assert etat == "bloque"
        if etat == "libre":
            assert not any(all(p <= q <= r for p, q, r in zip(a, x, b, strict=True)) for x in pts)


def test_boite_et_prisme_equivalents():
    alea = random.Random(8)
    for _ in range(800):
        o, c, a = ([F(alea.randint(0, 12), 2) for _ in range(3)] for _ in range(3))
        if o == c:
            continue
        b = [x + alea.randint(1, 3) for x in a]
        p = {"nom": "v", "type": "prisme", "base": [[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]]], "bas": a[2], "haut": b[2]}
        assert g.croiser(o, c, p) == g.croiser(o, c, boite("v", a, b)), (o, c, a, b)


def test_ecran_mince_et_seuil_exact():
    scene = {"oeil": [0, 0, "1,20"], "cible": [10, 0, "2,20"], "volumes": [boite("haie", [5, -1, 0], [5, 1, 2])]}
    assert g.visee(**scene)["bloquants"] == ["haie"]
    r = g.faire_varier(scene, "haie.haut", ["1,6", "1,7", "1,8"])
    assert r["seuil"]["valeur"] == "17/10"
    assert [e["etat"] for e in r["essais"]] == ["libre", "rasant", "bloque"]
    assert not r["essais"][1]["degage"]
    assert scene["volumes"][0]["max"] == [5, 1, 2]


def test_seuil_hauteur_coherent_avec_la_visee():
    alea, n = random.Random(31), 0
    for _ in range(600):
        o, c = ([F(alea.randint(0, 16), 2) for _ in range(3)] for _ in range(2))
        v = hasard(alea)
        if o[:2] == c[:2] or v.get("ouvertures"):
            continue
        h = g.seuil_hauteur(o, c, v)
        bas = exact(v["min"][2] if v["type"] == "boite" else v["bas"])
        sc = {"oeil": o, "cible": c, "volumes": [v]}
        for z in (bas + F(1, 4), bas + 2, bas + 20):
            m = g.modifier(sc, "v.haut", z)
            assert (g.visee(**m)["etat"] == "bloque") == (h is not None and z > h)
            n += 1
    assert n > 500


def test_mur_perce_et_prisme_creux():
    mur = {"nom": "m", "type": "mur", "de": [0, 5], "a": [10, 5], "bas": 0, "haut": 3, "ouvertures": [{"debut": "2/5", "fin": "3/5", "bas": 1, "haut": 2}]}
    assert g.visee([5, 0, "3/2"], [5, 10, "3/2"], [mur])["degage"]
    assert g.visee([1, 0, "3/2"], [1, 10, "3/2"], [mur])["etat"] == "bloque"
    assert g.visee([5, 0, 1], [5, 10, 1], [mur])["etat"] == "rasant"
    creux = {"nom": "u", "type": "prisme", "base": [[0, 0], [9, 0], [9, 9], [6, 9], [6, 3], [3, 3], [3, 9], [0, 9]], "bas": 0, "haut": 2}
    assert g.croiser([4, 10, 1], [5, 4, 1], creux) == "libre"
    assert g.croiser([4, 10, 1], [5, 1, 1], creux) == "bloque"


def test_part_visible_denominateur_et_champ():
    s = {"coin": [10, -2, 0], "cote_u": [0, 4, 0], "cote_v": [0, 0, 2], "colonnes": 4, "lignes": 2}
    r = g.part_visible([0, 0, 1], s, [boite("caisse", [9, 0, -1], [9, 5, 5])])
    assert (r["visibles"], r["denominateur"], r["part"]) == (4, 8, "1/2")
    assert r["visibles"] + r["rasants"] + r["masques"] == 8
    with pytest.raises(ValueError, match="plate"):
        g.part_visible([0, 0, 1], {**s, "cote_v": [0, 2, 0]}, [])
    assert g.dans_champ([0, 0, 0], [1, 0, 0], 1, [3, 3, 0])
    assert not g.dans_champ([0, 0, 0], [1, 0, 0], "9/10", [3, 3, 0])
    assert not g.dans_champ([0, 0, 0], [1, 0, 0], 9, [-3, 0, 0])


def test_incertitudes_et_erreurs():
    sc = {"oeil": [0, 0, 1], "cible": [4, 0, 1], "volumes": [boite("b", [2, -1, 0], [3, 1, "9/10"])]}
    assert g.cotes_extremes(sc, {"b.haut": "1/20"})["stable_sur_les_essais"]
    r = g.cotes_extremes(sc, {"b.haut": "1/5", "oeil.z": 0})
    assert r["etats"] == ["bloque", "libre"]
    assert r["essais"] == 4
    assert g.cotes_extremes(sc, {"b.haut": 0, "oeil.z": 0}, maximum=1)["partiel"]
    with pytest.raises(ValueError, match="même point"):
        g.visee([1, 1, 1], [1, 1, 1], [])
    with pytest.raises(ValueError, match="verticale"):
        g.coupe([1, 1, 1], [1, 1, 5], [])
    with pytest.raises(ValueError, match="nommé"):
        g.modifier(sc, "x.haut", 1)
