import itertools
import random
from fractions import Fraction as F

import pytest

from backend.analysis import trajets as tr
from backend.analysis.exact import LIBRE, exact


def iv(a, b, x=True, y=True):
    return {"min": a, "max": b, "min_inclus": x, "max_inclus": y}


def test_fenetre_contre_enumeration_exhaustive():
    """Grille au quart, bornes entières : les points de grille suffisent à décider, bornes exclues comprises."""
    alea = random.Random(11)
    vus = {"compatible": 0, "incompatible": 0}
    for _ in range(600):
        def borne(bas):
            a = alea.randint(bas, 5)
            b = alea.randint(a, 6)
            return iv(a, b, a == b or alea.random() < .7, a == b or alea.random() < .7)
        d = {"depart": borne(0), "duree": borne(0), "arrivee": borne(0)}
        dep, dur, arr, _ = tr.lire(d)
        grille = [F(k, 4) for k in range(-4, 53)]
        sol = [(x, t, x + t) for x in grille if dep.contient(x) for t in grille if dur.contient(t) and arr.contient(x + t)]
        r = tr.fenetre(d)
        vus[r["verdict"]] += 1
        ecarts = {y - x for x in grille if dep.contient(x) for y in grille if arr.contient(y)}
        dispo = tr.Intervalle.lu(r["duree_disponible"])
        assert all(dispo.contient(e) for e in ecarts)
        assert (dispo.min in ecarts) == dispo.min_inclus
        assert (dispo.max in ecarts) == dispo.max_inclus
        assert (r["verdict"] == "compatible") == bool(sol), d
        if sol:
            for cle, k in (("depart", 0), ("duree", 1), ("arrivee", 2)):
                vals, b = {s[k] for s in sol}, r[cle]
                if b["min_inclus"]:
                    assert min(vals) == exact(b["min"])
                else:
                    assert min(vals) > exact(b["min"])
                assert (max(vals) == exact(b["max"])) if b["max_inclus"] else (max(vals) < exact(b["max"]))
            assert tr.verifier(d, r["temoin"])
        elif exact(r["deficit"]) > 0:  # élargir l'arrivée du déficit annoncé suffit, et rien de moins
            cote, sens = ("max", 1) if r["sens"].startswith("arrivee_au_plus_tot") else ("min", -1)
            for part, attendu in ((F(1), True), (F(3, 4), False)):
                e = {**d, "depart": iv(d["depart"]["min"], d["depart"]["max"]), "duree": iv(d["duree"]["min"], d["duree"]["max"]),
                     "arrivee": iv(d["arrivee"]["min"], d["arrivee"]["max"])}
                e["arrivee"][cote] = e["arrivee"][cote] + sens * part * exact(r["deficit"])
                assert (tr.fenetre(e)["verdict"] == "compatible") == attendu
    assert min(vus.values()) > 50


def test_frontiere_et_sens():
    f = tr.fenetre({"depart": iv(0, 10), "duree": iv(20, 30), "arrivee": iv(5, 20)})
    assert f["verdict"] == "compatible"
    assert f["frontiere"]
    assert f["temoin"] == {"depart": 0, "duree": 20, "arrivee": 20}
    g = tr.fenetre({"depart": iv(0, 10), "duree": iv(20, 30), "arrivee": iv(5, 20, True, False)})
    assert (g["verdict"], g["deficit"], g["frontiere"]) == ("incompatible", 0, True)
    h = tr.fenetre({"depart": iv(0, 10), "duree": iv(1, 3), "arrivee": iv(50, 60)})
    assert (h["deficit"], h["sens"]) == (37, "arrivee_au_plus_tard_avant_le_debut")


def test_libre_inconnu_et_zero_sont_distincts():
    base = {"depart": iv(0, 0), "arrivee": iv(1000, 2000)}
    libre, inconnu, zero = (tr.fenetre({**base, "duree": iv(0, m)}) for m in (LIBRE, None, 0))
    assert libre["verdict"] == "compatible"
    assert libre["duree_max_libre"]
    assert libre["duree"]["max"] == 2000
    assert inconnu["verdict"] == "non_tranche"
    assert inconnu["bornes_inconnues"] == ["duree.max"]
    assert (zero["duree_disponible"]["min"], zero["duree_disponible"]["max"]) == (1000, 2000)
    assert tr.fenetre({"depart": iv(0, None), "duree": iv(0, 1), "arrivee": iv(5, 9)})["duree_disponible"]["min"] is None
    assert (zero["verdict"], zero["deficit"]) == ("incompatible", 1000)
    # Une borne inconnue n'efface pas un conflit entre bornes connues.
    assert tr.fenetre({"depart": iv(50, None), "duree": iv(10, LIBRE), "arrivee": iv(None, 55)})["verdict"] == "incompatible"
    with pytest.raises(ValueError, match="libre"):
        tr.fenetre({"depart": iv(0, LIBRE), "duree": iv(0, 1), "arrivee": iv(0, 1)})
    with pytest.raises(ValueError, match="inversées"):
        tr.fenetre({"depart": iv(5, 1), "duree": iv(0, 1), "arrivee": iv(0, 1)})


def test_seuil_confirme_par_recalcul():
    alea, n = random.Random(23), 0
    for _ in range(400):
        a, u, c = alea.randint(0, 20), alea.randint(0, 20), alea.randint(0, 50)
        d = {"depart": iv(a, a + alea.randint(0, 9)), "duree": iv(u, u + alea.randint(0, 9)), "arrivee": iv(c, c + alea.randint(0, 9), True, alea.random() < .5)}
        if d["arrivee"]["min"] == d["arrivee"]["max"]:
            d["arrivee"]["max_inclus"] = True
        leviers = alea.choice([{"arrivee.min": 1, "arrivee.max": 1}, {"duree.min": 1}, {"depart.max": 2}, {"duree.min": "1/3", "duree.max": "1/3"}])
        s = tr.seuil(d, leviers)
        for t in (F(k, 3) for k in range(-90, 91, 7)):
            e = tr.sensibilite(d, leviers, [t])[0]["verdict"]
            p = s["possible"]
            dedans = p is not None and tr.Intervalle.lu(p).contient(t)
            assert dedans == (e == "compatible"), (d, leviers, t)
            n += dedans
        if s["temoin_au_seuil"]:
            w = s["temoin_au_seuil"]
            assert tr.verifier(tr.varier(d, leviers, w["variation"]), w)
    assert n > 100


def test_seuil_refuse_une_borne_sans_valeur():
    d = {"depart": iv(0, 1), "duree": iv(2, LIBRE), "arrivee": iv(0, 9)}
    with pytest.raises(ValueError, match="sans valeur"):
        tr.seuil(d, {"duree.max": 1})
    with pytest.raises(ValueError, match="inconnu"):
        tr.seuil(d, {"vitesse": 1})


# --- Graphe ----------------------------------------------------------------------------------------

def graphe_alea(alea):
    lieux, ps = "ABCDE", []
    for i, (x, y) in enumerate(itertools.combinations(lieux, 2)):
        if alea.random() < .65:
            acces = None if alea.random() < .5 else [[s := alea.randint(0, 12), s + alea.randint(0, 12)]]
            ps.append({"id": f"p{i}", "de": x, "vers": y, "duree": alea.randint(1, 6), "sens_unique": alea.random() < .3, "acces": acces})
    return ps


def test_plus_court_et_points_obliges_contre_enumeration():
    alea, atteints = random.Random(4), 0
    for _ in range(300):
        g = graphe_alea(alea)
        tous = tr.itineraires(g, "A", "E")
        assert not tous["partiel"]
        fins = [(tr.evaluer(g, i["passages"], "A", 0), i["lieux"]) for i in tous["itineraires"]]
        ok = [(exact(e["fin"]), lx) for e, lx in fins if e["compatible"]]
        r = tr.plus_court(g, [{"lieu": "A"}, {"lieu": "E"}], 0)
        assert r["atteignable"] == bool(ok)
        if not ok:
            assert not tr.points_obliges(g, "A", "E", 0)["possible"]
            continue
        atteints += 1
        assert exact(r["arrivee"]) == min(f for f, _ in ok)
        for limite in (None, min(f for f, _ in ok), min(f for f, _ in ok) + 3):
            dans = [set(lx) for f, lx in ok if limite is None or f <= limite]
            assert set(tr.points_obliges(g, "A", "E", 0, limite)["obliges"]) == set.intersection(*dans)
    assert atteints > 80


def test_acces_attente_arret_et_violations():
    g = [{"id": "porte", "de": "hall", "vers": "cour", "duree": 10, "acces": [[100, 130]]}, {"id": "allee", "de": "cour", "vers": "quai", "duree": 20, "sens_unique": True}]
    r = tr.plus_court(g, [{"lieu": "hall", "arret": 5}, {"lieu": "cour", "arret": 30}, {"lieu": "quai"}], 0)
    assert r["arrivee"] == 160
    assert r["segments"][1]["attente"] == 95
    assert not tr.plus_court(g, [{"lieu": "hall"}, {"lieu": "quai"}], 0, attente=False)["atteignable"]
    assert not tr.plus_court(g, [{"lieu": "hall"}, {"lieu": "cour"}], 121)["atteignable"]       # la traversée déborderait
    assert tr.evaluer(g, ["porte", "allee"], "hall", 121)["violation"]["type"] == "acces"
    assert tr.evaluer(g, ["allee"], "quai", 0)["violation"]["type"] == "discontinuite"
    assert tr.evaluer(g, ["porte"], "hall", 100, {"quai": 5})["violation"]["type"] == "etape_absente"
    assert tr.evaluer(g, ["porte", "allee"], "hall", 100, {"cour": 7}, arrivee_max=130)["violation"]["depassement"] == 7


def test_enumeration_bornee_se_dit_partielle():
    g = [{"id": f"{a}{b}", "de": a, "vers": b, "duree": 1} for a, b in itertools.combinations("ABCDEF", 2)]
    assert tr.itineraires(g, "A", "F", limite=5)["partiel"]
    assert len(tr.itineraires(g, "A", "F")["itineraires"]) == 1 + 4 + 12 + 24 + 24


def test_taches_paralleles_et_successives():
    r = tr.duree_taches([{"nom": "trier", "personne": "P", "min": 60, "max": 90}, {"nom": "bouillir", "personne": "P", "min": 300, "max": 300, "parallele": "cuisine"},
                         {"nom": "couper", "personne": "P", "min": 120, "max": "libre", "parallele": "cuisine"}, {"nom": "lire", "personne": "Q", "min": 5, "max": 5}])
    assert (r["P"]["min"], r["P"]["max"]) == (360, None)
    assert r["Q"]["max"] == 5


def test_autres_instants_disent_l_ecart_qui_leve_le_conflit():
    from backend.analysis import trajets
    d = {"depart": {"min": 0, "max": 0}, "duree": {"min": 600, "max": "libre"}, "arrivee": {"min": 300, "max": 300}}
    r = {(x["sur"], x["lecture"]): x for x in trajets.autres_instants(d, ["depart", "arrivee"])}
    assert [k for k, x in r.items() if x["leve_le_conflit"]] == [("depart", "fin_ou_constat"), ("arrivee", "debut")]
    assert all(x["ecart_necessaire"] == (300 if x["leve_le_conflit"] else None) for x in r.values())
    for e, v in ((299, "incompatible"), (300, "compatible")):
        assert trajets.fenetre({**d, "depart": {"min": -e, "max": 0}})["verdict"] == v
    assert d["depart"] == {"min": 0, "max": 0}
