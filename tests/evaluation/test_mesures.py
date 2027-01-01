"""Règle de réussite et effectifs, sur des enregistrements écrits à la main."""
from itertools import product

import pytest

from backend.evaluation.mesures import calculer, verdict

pytestmark = pytest.mark.recette("X06")


def p(issue="utile_confirmee", **k):
    return {"rang": 1, "nouveaute": "oui", "fondement": "oui", "faisabilite": "oui", "distinction": "oui", "issue": issue, **k}


def r(*pistes, **k):
    return {"cas": "C1", "difficulte": 1, "condition": "recherche_seule", "lecteur": "Lecteur 1", "nature": "humain", "ordre": 1, "etat": "gele", "expose": False, "ecarts": [], "refus": {}, "pistes": list(pistes),
            "abstention_justifiee": None, "aucune_utile": False, "duree_s": 600, "verification_min": 10, "consommation": {"appels": 1, "jetons": 10, "calcul_s": 2, "cout": 0.5, "appels_sans_tarif": 0},
            "points": 5, "desaccords": 0, "arbitrages": [], **k}


@pytest.mark.parametrize("rec, attendu", [
    (r(p()), "reussi"), (r(p("utile_ecarte_branche")), "reussi"), (r(p("sans_fondement"), p("deja_traitee"), p()), "reussi"),
    (r(p(nouveaute="non")), "echec"), (r(p("deja_traitee")), "echec"), (r(p("sans_effet_discriminant")), "echec"), (r(p("impossible_a_verifier")), "inconnu"), (r(p(None)), "inconnu"), (r(p(fondement="incertain")), "inconnu"),
    (r(p(faisabilite="non"), p("impossible_a_verifier")), "inconnu"), (r(etat="non_rendu"), "inconnu"), (r(etat="abandonne"), "inconnu"),
    (r(), "echec"), (r(aucune_utile=True, abstention_justifiee="oui"), "reussi"), (r(aucune_utile=True, abstention_justifiee="non"), "echec"), (r(aucune_utile=True, abstention_justifiee=None), "inconnu"),
    (r(p("sans_fondement"), aucune_utile=True), "echec")])
def test_verdict(rec, attendu):
    assert verdict(rec) == attendu


def test_reussite_contre_enumeration():
    """Une piste ne réussit que dans deux combinaisons sur toutes celles possibles."""
    v3, iss = ("oui", "non", "incertain"), ("utile_confirmee", "utile_ecarte_branche", "deja_traitee", "sans_fondement", "sans_effet_discriminant", "impossible_a_verifier")
    bons = [(n, f, a, i) for n, f, a, i in product(v3, v3, v3, iss) if verdict(r(p(i, nouveaute=n, fondement=f, faisabilite=a))) == "reussi"]
    assert bons == [("oui", "oui", "oui", "utile_confirmee"), ("oui", "oui", "oui", "utile_ecarte_branche")]


def test_simules_exposes_et_ecarts_hors_de_la_mesure():
    rs = [r(p()), r(p(), nature="simule"), r(p(), expose=True, cas="C2"), r(p("sans_fondement"), ecarts=["budget dépassé"], cas="C3"), r(p("impossible_a_verifier"), cas="C4")]
    x = calculer(rs)
    m = x["mesure_principale"]["conditions"]["recherche_seule"]
    assert (m["passages"], m["reussis"], m["inconnus"], m["echecs"]) == (2, 1, 1, 0)
    assert x["mesure_principale"]["comptes_a_part"]["raisons"] == {"exposition antérieure": 1, "écart au protocole : budget dépassé": 1}
    assert x["essai_du_dispositif"]["conditions"]["recherche_seule"]["passages"] == 1
    assert calculer([r(p(), nature="simule")])["mesure_principale"] is None


def test_couts_inconnus_et_fausses_alertes():
    x = calculer([r(p(), p("sans_fondement"), p("deja_traitee")), r(p("sans_fondement"), cas="C2", duree_s=1200, consommation={"appels": 3, "jetons": 5, "calcul_s": 1, "cout": None, "appels_sans_tarif": 3})])["mesure_principale"]["conditions"]["recherche_seule"]
    assert x["fausses_alertes"] == {"total": 3, "dossiers_juges": 2, "maximum_par_dossier": 2} and x["calcul"]["cout"] is None and x["calcul"]["appels_sans_tarif"] == 3 and x["minutes_analyste"] == {"mediane": 15.0, "total": 30.0, "connus": 2}


def test_comparaison_a_dossier_identique():
    a, b = "recherche_seule", "application_augmentee"
    rs = [r(p(), condition=b), r(p("sans_fondement"), condition=a), r(p(), cas="C2", condition=a), r(p(), cas="C2", condition=b), r(p(), cas="C3", condition=b), r(p(None), cas="C3", condition=a)]
    paires = {(x["premiere"], x["seconde"]): x for x in calculer(rs)["mesure_principale"]["a_dossier_comparable"]["paires"]}
    x = paires[a, b]
    assert (x["premiere_meilleure"], x["seconde_meilleure"], x["identiques"], x["non_comparables"]) == (0, 1, 1, 1)
    assert any("Aucun test statistique" in t for t in calculer(rs)["limites"]) and "3 dossier(s), 1 lecteur(s)" in calculer(rs)["limites"][0]
