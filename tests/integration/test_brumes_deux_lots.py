"""Recette des Brumes de bout en bout. Les valeurs attendues viennent de recette/, jamais du code métier."""
import json

import pytest

from tests.conftest import RACINE

ATT = json.loads((RACINE / "recette" / "brumes-attendus.json").read_text())
LOT2 = RACINE / "fixtures" / "brumes" / "lot-02" / "S006.txt"
ORIGINE = "2014-10-11T00:00:00+02:00"  # date civile inventée, seule l'heure vient des pièces
BASE = 20 * 3600 + 59 * 60             # origine de l'exercice, 20 h 59


@pytest.fixture
def traversee(brumes):
    """Lot 1 : événements, hypothèses, calcul sous synchronisation supposée, test gelé sur la pièce réservée."""
    c = brumes
    c.reserve = c.importer("x.txt", LOT2.read_bytes(), reserver=True, non_lue=True)["reserve"]
    f = c.op("M19.1", {"origine": ORIGINE, "actions": [
        {"libelle": "Passage en A", "debut_min": "20 h 59 min 45 s", "debut_max": "21 h 00 min 15 s", "citation": "S001@1:L02"},
        {"libelle": "Passage filmé en B", "debut_min": "21 h 04 min 30 s", "debut_max": "21 h 04 min 30 s", "citation": "S002@1:L02"}]})
    c.a, c.b = f["crees"]
    c.trajet = c.op("M20.1", {"depart": {"evenement": c.a}, "arrivee": {"evenement": c.b},
                              "duree": {"distance": "810", "vitesse_max": "1,80", "libre": True, "citation": "S005@1:L01", "citation_vitesse": "S005@1:L02"}})["code"]
    c.op("M20.2", {}, c.trajet)
    c.op("M20.3", {}, c.trajet)
    c.op("M20.4", {}, c.trajet)
    h = c.op("M37.1", {"question": "La silhouette en B peut-elle être R ?", "proposition": "R a marché de A à B", "contraire": "Une autre personne est passée en B",
                       "objet": "silhouette", "lieu": "repère B", "periode": "la soirée"})["code"]
    c.op("M37.2", {"dimensions": [{"nom": "personne", "valeurs": ["r", "autre"], "change_prediction": "continuité des images"}]}, h)
    c.op("M37.3", {"branches": [{"nom": "marche", "proposition": "R a marché de A à B", "conditions": {"personne": ["r"]}},
                                {"nom": "autre", "proposition": "Une autre personne est passée en B", "conditions": {"personne": ["autre"]}}]}, h)
    c.op("M37.5", {"fiches": [{"branche": b, "argument": "compatible avec l'image", "objection": "visage masqué", "refutation": "séquence continue"} for b in ("marche", "autre")]}, h)
    p = c.op("M39.1", {"question": "Quel était le retard de la caméra de B ?", "conditions_communes": "même heure de référence",
                       "attentes": [{"hypothese": "H01", "attendu": "retard d'au moins 165 s"}, {"hypothese": "H02", "attendu": "retard quelconque"}]})["code"]
    c.op("M39.2", {"support": "registre d'horloge", "zone": "caméra de B", "periode": "la séquence", "critere": "retard en secondes, seuil 165 s",
                   "facteurs_inutilisables": ["période non couverte"], "reserve": c.reserve}, p)
    c.op("M39.3", {"si_favorable": "Au moins une combinaison devient possible", "si_defavorable": "La marche demeure incompatible", "si_inexploitable": "Garder les variantes ouvertes"}, p)
    c.prevision = p
    return c


def _calcul(c):
    return {k: v["sortie"] for k, v in c.get(f"/fiches/{c.trajet}")["sections"].items()}


def _intervalle(d):
    return [d["min"], d["max"]]


def test_avant_revelation(traversee):
    c, s = traversee, _calcul(traversee)
    assert s["1"]["bornes"]["duree"]["min"] == ATT["duree_minimale"]
    assert (s["3"]["verdict"], s["3"]["deficit"]) == ("incompatible", ATT["avant"]["deficit"])
    assert _intervalle(s["3"]["duree_disponible"]) == ATT["avant"]["disponible"]
    # Un essai sous synchronisation supposée n'écarte aucune hypothèse.
    assert {h["etat"] for h in c.get("/hypotheses")["elements"]} == {"ouverte"}
    for ch in ("/sources", "/events", "/revisions", "/tests", "/search?q=registre", "/search?q=retard"):
        assert "atteste un retard" not in str(c.get(ch)) and "S006" not in str(c.get(ch))
    c.post(f"/holds/{c.reserve}/release", statut=409)


@pytest.mark.recette("M49")
@pytest.mark.couvre("M49.1", "M49.2", "M49.3", "M49.4", "M49.5")
@pytest.mark.transversal("Q19")
def test_revelation_correction_et_rejeu(traversee):
    c = traversee
    c.op("M39.4", {"resultat_deja_connu": False}, c.prevision)
    assert c.post(f"/holds/{c.reserve}/release")["source"] == "S006"
    transcription = c.get("/sources/S002/units")
    n = c.op("M49.1", {"source": "S006"})["code"]
    assert c.get(f"/fiches/{n}")["sections"]["1"]["sortie"]["statut"] == "inedit"
    assert c.op("M49.2", {}, n)["sections"]["2"]["sortie"]["differences"][0]["genre"] == "ajoute"
    # La calibration vient de S006 ; la copie S002 garde l'heure brute.
    h = c.op("M18.1", {"nom": "Caméra de B", "date": "2014-10-11", "fuseau": "Europe/Paris", "lectures": [
        {"cle": "b", "affichage": "21 h 04 min 30 s", "libelle": "passage en B", "citation": "S002@1:L02"}]})["code"]
    c.op("M18.2", {"sens": "retarde", "ecart_min": "2 min 45 s", "ecart_max": "3 min 15 s", "citation": "S006@1:L01"}, h)
    c.op("M18.5", {"evenements": [{"evenement": c.b}]}, h)
    r = c.op("M49.3", {"elements": [c.b]}, n)["sections"]["3"]["sortie"]
    assert c.trajet in {t["code"] for t in r["touches"]} and c.a in r["inchanges"]
    c.op("M49.4", {}, n)
    s = _calcul(c)
    assert (s["3"]["verdict"], s["3"]["deficit"]) == ("compatible", 0)
    b = c.get(f"/objects/{c.b}")["donnees"]
    assert [int(b["min_s"]) - BASE, int(b["max_s"]) - BASE] == ATT["apres"]["arrivee"]
    assert _intervalle(s["3"]["duree_disponible"]) == ATT["apres"]["disponible"]
    assert _intervalle(s["4"]["duree"]) == ATT["apres"]["duree_compatible"]
    assert s["4"]["couple_impossible"]["manque"] == 30 and s["4"]["temoin_verifie"]
    j = c.op("M49.5", {"nature": "decouverte", "conclusion": "La marche devient réalisable, l'identité reste ouverte", "valide_par_humain": True}, n)["sections"]["5"]["sortie"]
    assert j["valide"] and c.get(f"/objects/{j['journal']}")["donnees"]["objet"] == "S006"
    assert {x["etat"] for x in c.get("/hypotheses")["elements"]} <= {"ouverte"}
    assert c.get("/sources/S002/units") == transcription
    # Même pièce une seconde fois : ni nouvelle source, ni seconde correction.
    assert c.importer("encore.txt", LOT2.read_bytes())["source"] == "S006"
    assert len(c.get("/sources")["sources"]) == 6
    n2 = c.op("M49.1", {"source": "S006"})
    assert n2["sections"]["1"]["sortie"]["statut"] == "identique_rejoue"
    assert c.op("M49.3", {}, n2["code"])["sections"]["3"]["sortie"]["touches"] == []
    assert c.get(f"/objects/{c.b}")["donnees"] == b
    # Décalage corrigé : le trajet suit, la transcription ne bouge pas.
    c.op("M18.2", {"sens": "retarde", "ecart_min": "100", "ecart_max": "164", "citation": "S006@1:L01"}, h)
    c.post(f"/fiches/{c.trajet}/recalcul", {"motif": "décalage corrigé"})
    assert (_calcul(c)["3"]["verdict"], _calcul(c)["3"]["deficit"]) == ("incompatible", 1)
    assert c.get("/sources/S002/units") == transcription


@pytest.mark.limite("M49.1", "M49.2", "M49.3", "M49.4", "M49.5")
def test_integration_refusee_ou_incomplete(client):
    from tests.modules.outils import assertion
    client.importer("a.txt", "L01 — La lampe est allumée.\nL02 — La porte est fermée.")
    a, b = assertion(client, "S001@1:L01", "La lampe est allumée"), assertion(client, "S001@1:L02", "La porte est fermée")
    client.importer("b.txt", "L01 — La lampe est éteinte.\nL02 — La porte est fermée.", precedente="S001")
    client.op("M49.1", {"source": "S002", "remplace": "S002"}, statut=422)
    f = client.op("M49.1", {"source": "S002"})["code"]
    client.op("M49.3", {}, client.op("M09.1", {"citation": "S001@1:L01"})["code"], statut=422)
    client.op("M49.4", {}, f, statut=409)
    r = client.op("M49.2", {}, f)
    assert r["etat_operation"] == "partielle" and r["sections"]["2"]["sortie"]["assertions_touchees"] == [a]
    s = {"assertion": a, "devenir": "remplacee", "motif": "version corrigée"}
    client.op("M49.2", {"sorts": [{**s, "assertion": b}]}, f, statut=422)
    client.op("M49.2", {"sorts": [s]}, f, statut=422)
    client.op("M49.2", {"sorts": [{**s, "nouvelle_citation": "S002@1:L01", "nouvel_enonce": "La lampe est éteinte"}]}, f)
    assert client.get(f"/objects/{a}")["donnees"]["citation"] == "S002@1:L01"
    assert client.get(f"/objects/{a}", params={"rev": 1})["donnees"]["citation"] == "S001@1:L01"
    client.op("M49.3", {}, f)
    client.op("M49.5", {"nature": "decouverte", "conclusion": "abcdef", "valide_par_humain": True}, f, statut=422)
