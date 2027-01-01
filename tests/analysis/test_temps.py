import datetime as dt
import random
from fractions import Fraction as F

import pytest

from backend.analysis import temps as t
from backend.analysis.exact import Intervalle, exact, lisible, racine_affichee, rendre

iv = Intervalle.de


@pytest.mark.parametrize(("texte", "s"), [
    ("21 h 04 min 30 s", 75870), ("21:04:30", 75870), ("21 h 04", 75840), ("21h", 75600), ("7 h 5 min", 25500), ("0 h 10 (+1 j)", 87000),
    ("08:00:12,5", F(57625, 2)), ("midi", 43200), ("24 h 00", 86400), ("21\u00a0h\u00a007", 76020)])
def test_lire_heure(texte, s):
    assert t.lire_heure(texte) == s


@pytest.mark.parametrize("texte", ["25 h 00", "21 h 61", "24 h 01", "12:30:60", "vers 21 h", "minuit", ""])
def test_heure_refusee(texte):
    with pytest.raises(ValueError):
        t.lire_heure(texte)


def test_aller_retour_affichage():
    alea = random.Random(3)
    for _ in range(500):
        s = alea.randrange(0, 3 * 86400)
        assert t.lire_heure(t.afficher_heure(s)) == s
    assert t.afficher_heure(-60) == "23 h 59 (-1 j)"
    assert t.afficher_heure(F(75871, 1) + F(1, 2)) == "21 h 04 min 31,5 s"


def test_heures_du_texte_garde_les_mots():
    r = t.heures_du_texte("Vu vers 21 h 30, puis entre 20 h 59 min 45 s et 21 h ; minuit sonnait, 12 heures après.")
    assert [x["texte"] for x in r] == ["21 h 30", "20 h 59 min 45 s", "21 h", "minuit", "12 heures"]
    assert r[3]["secondes"] is None
    assert t.heures_du_texte("Le 21 hommes de 15 hectares") == []


@pytest.mark.parametrize(("texte", "s"), [("2 min 45 s", 165), ("1 h 30", 5400), ("7,5 min", 450), ("91/2", F(91, 2)), (12, 12), ("3 s", 3)])
def test_lire_duree(texte, s):
    assert t.lire_duree(texte) == s


@pytest.mark.parametrize("texte", ["", "-3", "longtemps", "3 j"])
def test_duree_refusee(texte):
    with pytest.raises(ValueError):
        t.lire_duree(texte)


def test_correction_signee_et_double_correction():
    corr = t.correction(iv(1000, 1010), iv(900, 900))
    assert corr == iv(100, 110)                                   # l'appareil retarde : positif
    assert t.corriger(iv(900, 900), corr) == iv(1000, 1010)
    with pytest.raises(t.DoubleCorrection):
        t.corriger(iv(1000, 1010), corr, deja_corrige=True)
    assert t.verifier_signe(iv(100, 110), iv(50, 50), iv(150, 155)) == "confirme"
    assert t.verifier_signe(iv(-110, -100), iv(50, 50), iv(150, 155)) == "inverse"
    assert t.verifier_signe(iv(5, 6), iv(50, 50), iv(150, 155)) == "desaccord"


def test_decalage_commun_contre_enumeration():
    """Toutes les valeurs entières : un décalage partagé donne exactement la différence annoncée."""
    alea = random.Random(5)
    for _ in range(200):
        a, c, d = (sorted(alea.sample(range(-8, 9), 2)) for _ in range(3))
        b1, b2, k = iv(*a), iv(*c), iv(*d)
        vrai = {(y + z) - (x + z) for x in range(a[0], a[1] + 1) for y in range(c[0], c[1] + 1) for z in range(d[0], d[1] + 1)}
        faux = {(y + z) - (x + w) for x in range(a[0], a[1] + 1) for y in range(c[0], c[1] + 1) for z in d for w in d}
        r = t.difference_meme_horloge(b1, b2, k)
        assert (r["difference"].min, r["difference"].max) == (min(vrai), max(vrai))
        assert (r["independants"].min, r["independants"].max) == (min(faux), max(faux))


def test_calibration_change_de_periode():
    def p(nom, aff, rmin, rmax):
        return {"nom": nom, "affichage": iv(aff, aff), "reference": iv(rmin, rmax)}
    un = t.calibrer([p("a", 0, 10, 12), p("b", 100, 111, 115)])
    assert len(un) == 1
    assert un[0]["correction"] == iv(11, 12)
    r = t.calibrer([p("c", 900, 950, 951), p("a", 0, 10, 12), p("b", 100, 111, 115)])
    assert [x["type"] for x in r] == ["stable", "transition", "stable"]
    assert r[1]["debut"] == 100
    assert r[1]["fin"] == 900
    assert r[1]["correction"] == iv(11, 51)


def test_minuit_par_deroulement():
    r = t.derouler([t.lire_heure(h) for h in ("23 h 50", "23 h 58", "0 h 04", "0 h 30")])
    assert [x["jour"] for x in r] == [0, 0, 1, 1]
    assert [x["minuit_suppose"] for x in r] == [False, False, True, False]
    assert r[2]["secondes"] - r[1]["secondes"] == 360


def test_heure_ambigue_inexistante_et_unique():
    amb = t.instants_locaux("2026-10-25", t.lire_heure("2 h 30"), "Europe/Paris")
    assert amb["statut"] == "ambigue"
    assert amb["variantes"][1]["utc_s"] - amb["variantes"][0]["utc_s"] == 3600
    trou = t.instants_locaux("2026-03-29", t.lire_heure("2 h 30"), "Europe/Paris")
    assert trou["statut"] == "inexistante"
    assert len(trou["variantes"]) == 2
    assert not any(v["existe"] for v in trou["variantes"])
    assert t.instants_locaux("2026-06-01", F(91, 2), "Europe/Paris")["statut"] == "unique"
    # Londres gardait l'heure d'été tout l'hiver 1970 : le décalage historique compte.
    assert t.instants_locaux("1970-01-15", 43200, "Europe/London")["variantes"][0]["decalage_utc_s"] == 3600
    with pytest.raises(ValueError, match="Fuseau"):
        t.instants_locaux("2026-06-01", 0, "Mars/Base")


def test_duree_reelle_a_travers_le_changement_d_heure():
    assert t.secondes_entre("2026-10-25T01:00:00+02:00", "2026-10-25T04:00:00+01:00") == 4 * 3600
    with pytest.raises(ValueError, match="fuseau"):
        t.secondes_entre("2026-10-25T01:00:00", "2026-10-25T04:00:00+01:00")
    assert dt.datetime.fromisoformat(t.iso_depuis("2026-10-25T23:59:00+01:00", 120)).day == 26


@pytest.mark.parametrize("v", [1.5, True, "1e3", "a", "1/0", "", None])
def test_exact_refuse(v):
    with pytest.raises(ValueError):
        exact(v)


def test_exact_et_affichage():
    assert exact("1,80") == F(9, 5)
    assert rendre({"a": [F(4, 2), F(91, 2)]}) == {"a": [2, "91/2"]}
    assert lisible(F(-15, 2), "min") == "-7,5 min"
    assert lisible(F(1, 3)) == "1/3"
    assert lisible(F(1, 20)) == "0,05"
    assert lisible(100) == "100"
    assert racine_affichee(F(2)) == F(141, 100)


@pytest.mark.parametrize(("texte", "bornes", "attendu"), [
    ("Il est sorti vers 20 h.", ["20 h", "20 h"], "vers 20 h"), ("Il est sorti vers 20 h.", ["19 h 50", "20 h 10"], "vers 20 h"), ("Sortie à 20 h environ", ["20 h"], "20 h environ"),
    ("Sortie aux alentours de 20 h 15", ["20 h 15"], "aux alentours de 20 h 15"), ("Vers huit heures du soir, elle part", ["20 h"], "Vers huit heures"), ("She left around 8:30 pm", ["20 h 30"], "around 8:30"),
    ("vers 20 h ou 20 h 30", ["20 h 30"], "20 h 30"), ("peu après 21 h 07", ["21 h 07"], "peu après 21 h 07"),
    ("Sortie à 20 h, retour vers 23 h.", ["20 h", "20 h"], None), ("Sortie à 20 h, retour vers 23 h.", ["23 h"], "vers 23 h"), ("entre 20 h et 20 h 15", ["20 h", "20 h 15"], None),
    ("au plus tard à 20 h", ["20 h"], None), ("Il marche vers la halle à 20 h.", ["20 h"], None), ("Départ à 20 h", ["19 h 55", "20 h 05"], None), ("Il marche vers 12 personnes", ["20 h"], None)])
def test_heure_approchee(texte, bornes, attendu):
    assert t.heure_approchee(texte, [t.lire_heure(b) for b in bornes]) == attendu
