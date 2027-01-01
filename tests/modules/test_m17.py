import pytest

from tests.analysis.vues import verifier_vues

TEXTE = """L01 - « Il est parti vers 21 h 30, je crois. »
L02 - Le voisin confirme que la personne est partie vers 21 h 30.
L03 - Badge du portail, sortie enregistrée à 21 h 12 min 08 s."""
RAPPORT = "L01 - L'arrivée de la personne au quai est fixée à 21 h 30.\nL02 - Selon B, l'homme serait parti le lendemain, avant midi."


def occ(cle, citation, expression, evenement="Départ de la personne", **kw):
    return {"cle": cle, "citation": citation, "expression": expression, "evenement": evenement, **kw}


@pytest.fixture
def dossier(client):
    client.importer("audition.txt", TEXTE, titre="Audition", date_document="2026-03-02")
    client.importer("rapport.txt", RAPPORT, titre="Rapport", date_document="2026-03-09")
    return client


CHAINE = [occ("audition", "S001@1:L01", "vers 21 h 30", locuteur="A"),
          occ("rapport", "S002@1:L01", "21 h 30", "Arrivée au quai", reprend="audition", attribue_a="B"),
          occ("badge", "S001@1:L03", "21 h 12 min 08 s", "Passage du portail")]


def jusqu_a(c, k, occurrences=None):
    f = c.op("M17.1", {"occurrences": occurrences or CHAINE})["code"]
    if k >= 2:
        c.op("M17.2", {"types": [{"cle": "audition", "type": "depart"}, {"cle": "rapport", "type": "arrivee"}, {"cle": "badge", "type": "enregistrement"}]}, f)
    if k >= 3:
        c.op("M17.3", {"qualites": [{"cle": "audition", "qualite": "estimee"}, {"cle": "rapport", "qualite": "rapportee"}, {"cle": "badge", "qualite": "mesuree"}]}, f)
    if k >= 4:
        c.op("M17.4", {}, f)
    return f


@pytest.mark.recette("M17")
@pytest.mark.couvre("M17.1", "M17.2", "M17.3", "M17.4")
def test_recette_depart_approche_devenu_arrivee_precise(dossier):
    f = jusqu_a(dossier, 4)
    lu = dossier.get(f"/fiches/{f}")
    verifier_vues(lu["vues"], "tableau", "graphe")
    r = dossier.post(f"/fiches/{f}/recalcul", {"motif": "rejeu à l'identique"})
    assert (r["changees"], r["erreurs"]) == ([], {})
    s = {k: v["sortie"] for k, v in lu["sections"].items()}
    o = {x["cle"]: x for x in s["1"]["occurrences"]}
    assert (o["audition"]["expression"], o["rapport"]["expression"]) == ("vers 21 h 30", "21 h 30")
    assert o["rapport"]["premiere"] == "audition"
    assert s["1"]["premieres_retrouvees"] == ["audition", "badge"]
    assert [x["ref"] for x in s["1"]["meme_heure_ailleurs"]] == ["S001@1:L02"]
    assert s["2"]["migrations"] == [{"de": "audition", "vers": "rapport", "avant": "depart", "apres": "arrivee"}]
    assert next(x for x in s["3"]["qualites"] if x["cle"] == "audition")["approximations"] == ["vers"]
    r = {x["cle"]: x for x in s["4"]["reprises"]}
    assert {a["type"] for a in r["rapport"]["alterations"]} == {"approximation_devenue_exacte", "evenement_change", "temoin_change"}
    assert not r["rapport"]["borne_certaine"]
    assert r["badge"]["borne_certaine"]
    # L'interdiction vaut dans le calcul de trajet, sauf si l'heure y est déclarée hypothèse.
    bornes = {"depart": {"min": "21 h", "max": "21 h", "hypothese": True}, "duree": {"min": "5 min", "libre": True, "hypothese": True}}
    err = dossier.op("M20.1", {**bornes, "arrivee": {"min": "21 h 30", "max": "21 h 30", "citation": "S002@1:L01"}}, statut=422)
    assert f in err["erreur"]["message"]
    dossier.op("M20.1", {**bornes, "arrivee": {"min": "21 h 30", "max": "21 h 30", "citation": "S002@1:L01", "hypothese": True}})


@pytest.mark.limite("M17.1")
def test_expression_absente_reprise_circulaire_ou_anterieure(dossier):
    dossier.op("M17.1", {"occurrences": [occ("x", "S001@1:L01", "21 h 30 précises")]}, statut=422)
    dossier.op("M17.1", {"occurrences": [occ("x", "S001@1:L01", "je crois")]}, statut=422)
    boucle = [occ("a", "S001@1:L01", "vers 21 h 30", reprend="b"), occ("b", "S001@1:L02", "vers 21 h 30", reprend="a")]
    assert "circulaire" in dossier.op("M17.1", {"occurrences": boucle}, statut=422)["erreur"]["message"]
    inverse = [occ("a", "S001@1:L01", "vers 21 h 30", reprend="b"), occ("b", "S002@1:L01", "21 h 30")]
    assert "avant la pièce" in dossier.op("M17.1", {"occurrences": inverse}, statut=422)["erreur"]["message"]


@pytest.mark.limite("M17.2")
def test_type_manquant_ou_contraire_au_passage(dossier):
    f = jusqu_a(dossier, 1)
    r = dossier.op("M17.2", {"types": [{"cle": "audition", "type": "arrivee"}]}, f)
    assert r["etat_operation"] == "partielle"
    assert "depart" in r["alertes"][0]
    dossier.op("M17.2", {"types": [{"cle": "zut", "type": "arrivee"}]}, f, statut=422)


@pytest.mark.limite("M17.3")
def test_approximation_jamais_mesure(dossier):
    f = jusqu_a(dossier, 2)
    dossier.op("M17.3", {"qualites": [{"cle": "audition", "qualite": "mesuree"}]}, f, statut=422)
    r = dossier.op("M17.3", {"qualites": [{"cle": "rapport", "qualite": "lue"}]}, f, statut=422)
    assert "rapportée" in r["erreur"]["message"]


@pytest.mark.limite("M17.4")
def test_comparaison_attend_types_et_qualites(dossier):
    f = jusqu_a(dossier, 2)
    assert dossier.op("M17.4", {}, f, statut=409)["erreur"]["code"] == "en_attente"


def test_repere_relatif_conserve_dans_sa_langue(dossier):
    r = dossier.op("M17.1", {"occurrences": [occ("r", "S002@1:L02", "le lendemain, avant midi")]})
    o = r["sections"]["1"]["sortie"]["occurrences"][0]
    assert o["relatifs"] == ["le lendemain"]
    assert o["min"] == 43200


@pytest.mark.couvre("M17.5")
def test_deux_branches_sans_moyenne(dossier):
    f = jusqu_a(dossier, 4)
    r = dossier.op("M17.5", {"branches": [{"cle": "audition", "motif": "Témoin direct", "document": "Notes d'audition d'origine"},
                                          {"cle": "badge", "motif": "Relevé automatique", "document": "Réglage de l'horloge du portail"}]}, f)
    b = r["sections"]["5"]["sortie"]
    assert [x["min"] for x in b["branches"]] == [77400, 76328]
    assert b["valeur_retenue"] is None
    assert not b["origine_commune"]


@pytest.mark.limite("M17.5")
def test_branche_hors_piece_ou_sans_document(dossier):
    f = jusqu_a(dossier, 4)
    m = dossier.op("M17.5", {"branches": [{"cle": "audition", "motif": "abc"}, {"cle": "moyenne", "motif": "abc"}]}, f, statut=422)
    assert "moyenne" in m["erreur"]["message"]
    a = dossier.op("M17.5", {"branches": [{"cle": "audition", "motif": "abc"}, {"cle": "badge", "motif": "abc"}]}, f, statut=409)
    assert "départagerait" in a["erreur"]["message"]
