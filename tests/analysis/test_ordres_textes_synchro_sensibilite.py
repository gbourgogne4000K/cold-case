import itertools
import random
from fractions import Fraction as F

import pytest

from backend.analysis import etats, ordres, sensibilite, synchro, textes
from backend.analysis.exact import exact


def ant(a, b, j="registre"):
    return {"avant": a, "apres": b, "justification": j}


def test_ordre_partiel_contre_permutations():
    alea, noms = random.Random(1), "ABCDE"
    for _ in range(200):
        rel = [ant(*alea.sample(noms, 2)) for _ in range(alea.randint(0, 5))]
        lin = [p for p in itertools.permutations(noms) if all(p.index(r["avant"]) < p.index(r["apres"]) for r in rel)]
        o = ordres.ordonner(list(noms), rel)
        assert bool(o["cycles"]) == (not lin)
        if not lin:
            cyc = o["cycles"][0]
            assert all(any((r["avant"], r["apres"]) == (x, y) for r in rel) for x, y in zip(cyc, cyc[1:] + cyc[:1], strict=True))
            continue
        for a, b in itertools.combinations(noms, 2):
            av = {p.index(a) < p.index(b) for p in lin}
            assert ordres.relation(o, a, b) == ("non_etabli" if len(av) == 2 else "avant" if av == {True} else "apres")
            assert ([a, b] in o["sans_ordre"]) == (len(av) == 2)
        assert o["ordre_total"] == (len(lin) == 1)


def test_series_sans_raccord_et_recadrage():
    o = ordres.ordonner(["v1", "v2", "w1", "w2", "v1-recadree"], [ant("v1", "v2"), ant("w1", "w2")], [["v1", "v1-recadree"]])
    assert o["chaines"] == [["v1", "v2"], ["w1", "w2"]]
    assert o["instants"] == 4
    assert ordres.relation(o, "v1-recadree", "v2") == "avant"
    assert ordres.relation(o, "v1", "v1-recadree") == "meme_instant"
    with pytest.raises(ValueError, match="justification"):
        ordres.ordonner(["a", "b"], [ant("a", "b", " ")])
    assert ordres.ordonner(["a", "b"], [ant("a", "b")], [["a", "b"]])["statut"] == "contradictoire"


def obs(ref, t, etat, fin=None):
    return {"ref": ref, "instant_min": t, "instant_max": t if fin is None else fin, "etat": etat}


def test_encadrement_des_changements():
    r = etats.encadrer([obs("p3", 90, "sol"), obs("p1", 10, "etagere"), obs("p2", 50, None), obs("p4", 95, "sol")])
    assert r["changements"] == [{"avant": "etagere", "apres": "sol", "min": 10, "max": 90, "ref_avant": "p1", "ref_apres": "p3", "sans_visibilite": ["p2"]}]
    assert etats.etat_a([obs("a", 10, "x"), obs("b", 50, None), obs("c", 90, "x")], 50) == {
        "statut": "indetermine", "etats": ["x"], "avant": "a", "apres": "c", "extremes_identiques": True}
    c = etats.encadrer([obs("a", 10, "x", 30), obs("b", 20, "y", 40)])
    assert c["conflits"]
    assert not c["changements"]
    assert etats.etat_a([obs("a", 10, "x")], 10)["statut"] == "atteste"


def test_textes_comptes_contre_fenetres():
    alea = random.Random(6)
    for _ in range(300):
        ms, k = [alea.choice(["A", "a", "b"]) for _ in range(alea.randint(0, 12))], alea.randint(1, 3)
        cible = [alea.choice(["A", "a", "b"]) for _ in range(k)]
        fen = [ms[i:i + k] for i in range(len(ms) - k + 1)]
        e, n = textes.compter(", ".join(ms), " ".join(cible)), textes.compter(" ".join(ms), " ".join(cible), ["minuscules"])
        assert (e["occurrences"], e["fenetres"]) == (fen.count(cible), len(fen))
        assert n["occurrences"] == [[m.lower() for m in f] for f in fen].count([m.lower() for m in cible])


def test_textes_positions_regles_et_corpus():
    t = "L’œuvre, c'est l'ŒUVRE ! Porte-clé."
    r = textes.compter(t, "l'oeuvre", ["minuscules", "ligatures"])
    assert [t[p["debut"]:p["fin"]] for p in r["positions"]] == ["L’œuvre", "l'ŒUVRE"]
    assert textes.compter(t, "cle", ["accents", "traits"])["occurrences"] == 1
    assert textes.compter(t, "clé")["occurrences"] == 0
    with pytest.raises(ValueError, match="Règle"):
        textes.normaliser("x", ["synonymes"])
    with pytest.raises(ValueError, match="aucun mot"):
        textes.compter("x", " ! ")
    c = textes.rechercher([{"code": "a", "texte": "Oui oui"}, {"code": "b", "texte": "non"}], "oui")
    assert c["exact"] == {"occurrences": 1, "fenetres": 3, "textes_avec": 1}
    assert c["normalise"]["occurrences"] == 2


@pytest.mark.parametrize(("expr", "attendu"), [
    ("après-demain à 8 h 15", ["2027-03-03T08:15:00"]), ("après demain", ["2027-03-03"]), ("hier", ["2027-02-28"]), ("dans trois semaines", ["2027-03-22"]),
    ("demain à minuit", ["2027-03-02T00:00:00", "2027-03-03T00:00:00"]), ("mercredi à midi", ["2027-03-03T12:00:00"]),
    ("lundi", ["2027-03-01", "2027-03-08"]), ("vendredi prochain", ["2027-03-05", "2027-03-12"]), ("vendredi dernier", ["2027-02-26"])])
def test_echeances(expr, attendu):
    assert [v["echeance"] for v in textes.echeances(expr, ["2027-03-01"])["variantes"]] == attendu  # un lundi


def test_echeances_plusieurs_redactions():
    r = textes.echeances("demain à midi", ["2024-02-28", "2024-02-29"])
    assert [v["echeance"] for v in r["variantes"]] == ["2024-02-29T12:00:00", "2024-03-01T12:00:00"]
    assert r["privilegiee"] is None
    with pytest.raises(ValueError, match="repère"):
        textes.echeances("bientôt", ["2024-02-28"])
    with pytest.raises(ValueError, match="rédaction"):
        textes.echeances("demain", [])


def rep(n, a, b, m=0):
    return {"nom": n, "a": a, "b": b, "marge_b": m}


def test_synchro_residus_derive_et_marges():
    r = synchro.aligner([rep("r1", 20, 24), rep("r2", 120, 129), rep("r3", 220, 234)])
    assert (r["statut"], r["decalage"], r["residu_max"]) == ("desaccord", 4, 10)
    assert r["derive"]["secondes_par_seconde"] == "1/20"
    assert r["derive"]["reguliere"] is True
    assert synchro.aligner([rep("r1", 20, 24), rep("r2", 120, 129)])["derive"]["controle"] is False
    assert synchro.aligner([rep("seul", 1, 2)])["statut"] == "non_verifiable"
    assert synchro.aligner([rep("a", 0, 5), rep("b", 10, 16, 1)])["statut"] == "aligne"
    assert synchro.aligner([rep("a", 0, 5), rep("b", 10, 3)])["statut"] == "ordre_inverse"
    with pytest.raises(ValueError, match="calage"):
        synchro.aligner([rep("a", 0, 1)], calage="z")


def test_variantes_isolees():
    ref = {"bornes": [{"max": 10}], "duree": 7}

    def calcul(d):
        if d["duree"] is None:
            raise ValueError("durée absente")
        return "compatible" if d["duree"] <= d["bornes"][0]["max"] else "incompatible"
    r = sensibilite.essayer(ref, {"v1": {"duree": 9}, "v2": {"bornes.0.max": 3}, "v3": {"duree": None}}, calcul)
    assert [x["change"] for x in r["variantes"]] == [False, True, None]
    assert r["classement"] == "sensible"
    assert ref == {"bornes": [{"max": 10}], "duree": 7}
    assert sensibilite.classer("x", []) == "indetermine"
    assert sensibilite.classer("x", ["x"]) == "stable_sur_les_essais"
    with pytest.raises(ValueError, match="absent"):
        sensibilite.variante(ref, {"vitesse": 2})


def test_retrait_de_groupe_et_appuis_circulaires():
    c = {"K1": [["G1"]], "K2": [["K1", "S5"], ["S9"]], "K3": [["K1"]], "K4": [["K5"]], "K5": [["K4"]], "K6": [[]]}
    r = sensibilite.retirer_groupe(c, ["G1"])
    assert r["perdues"] == ["K1", "K3"]
    assert r["maintenues"] == ["K2"]
    assert r["deja_sans_appui"] == ["K4", "K5", "K6"]


def test_seuil_et_exploration():
    def v(x):
        return "non" if x < F(17, 2) else "oui"
    s = sensibilite.chercher_seuil(v, 0, 100, "1/2")
    assert (s["derniere_avant"], s["seuil"]) == (8, "17/2")
    assert exact(s["seuil"]) == next(F(k, 2) for k in range(201) if v(F(k, 2)) == "oui")
    assert not sensibilite.chercher_seuil(v, 20, 30)["trouve"]
    assert len(sensibilite.explorer(lambda x: "oui" if 3 <= x <= 5 else "non", 0, 9)["bascules"]) == 2
    assert sensibilite.explorer(v, 0, 9, maximum=3)["partiel"]
