import pytest

from tests.modules.outils import hypothese


@pytest.fixture
def t(client):
    client.importer("journal.txt", "L01 — 2014-10-12 03:10:00 SYNC_AUTO terminal=T1 compte=C1\nL02 — SYNC_AUTO : synchronisation automatique, sans action de l'utilisateur.\nL03 — Le terminal T1 est partagé par deux personnes.\nL04 — Secteur nord, rayon de 3 km.")
    client.f = client.op("M27.1", {"brut": "S001@1:L01", "systeme": "messagerie", "champ": "SYNC_AUTO", "signification": "synchronisation automatique", "documentation": "S001@1:L02", "documentation_valable": True})["code"]
    return client


TMP = {"etape": "synchronisation", "brut": "03:10:00", "instant": "2014-10-12T03:10:00+02:00", "version_export": "1", "horloge": "serveur"}
DIS = {"attributions": [{"niveau": "compte", "valeur": "C1", "citation": "S001@1:L01"}, {"niveau": "appareil", "valeur": "T1", "citation": "S001@1:L01"}],
       "appareil_partage": "oui", "automatisme": "certain", "synchronisation_differee": "inconnue", "donnee_dupliquee": "inconnue"}


@pytest.mark.recette("M27")
@pytest.mark.couvre("M27.1", "M27.2", "M27.3", "M27.4", "M27.5")
def test_synchronisation_sans_utilisateur(t):
    f = t.f
    r = t.op("M27.2", TMP, f)
    assert r["sections"]["1"]["sortie"]["interpretation"] == "synchronisation automatique"
    e = t.get(f"/objects/{r['crees'][0]}")
    assert e["code"] == "E001" and e["etat"] == "technique" and e["donnees"]["acteurs"] == []
    t.op("M27.3", DIS, f)
    assert t.op("M27.4", {"zone": "secteur nord", "incertitude": "3 km", "citation": "S001@1:L04"}, f)["sections"]["4"]["sortie"]["localisation"] == "terminal dans une zone"
    t.op("M27.5", {"trace_independante": "vidéo de l'entrée", "moment": "2014-10-12", "dans_le_perimetre": True, "demande": "service des archives"}, f)
    s = t.get(f"/fiches/{f}")["sections"]
    n = s["3"]["sortie"]["niveaux"]
    assert n["appareil"]["etat"] == "établi" and n["utilisateur"]["etat"] == n["action_humaine"]["etat"] == "indéterminé" and s["3"]["sortie"]["utilisateur_present"] == "indéterminé"
    assert "automatisme non exclu" in s["5"]["sortie"]["obstacles_restants"]


@pytest.mark.limite("M27.1", "M27.2", "M27.3", "M27.4", "M27.5")
def test_traces_refusees(t):
    f = t.f
    t.op("M27.1", {"brut": "S001@1:L01", "systeme": "xx", "champ": "x", "signification": "action"}, statut=422)
    t.op("M27.2", {**TMP, "brut": "04:10:00"}, f, statut=422)
    assert t.op("M27.2", {**TMP, "instant": None}, f)["etat_operation"] == "partielle"
    t.op("M27.4", {"sans_objet": True}, f, statut=409)
    t.op("M27.3", {**DIS, "attributions": [{"niveau": "utilisateur", "valeur": "P1", "citation": "S001@1:L03"}]}, f, statut=422)
    t.op("M27.3", {**DIS, "automatisme": "exclu"}, f, statut=422)
    t.op("M27.3", DIS, f)
    t.op("M27.4", {"zone": "nord", "citation": "S001@1:L04", "personne_placee_en_un_point": True}, f, statut=422)
    assert t.op("M27.5", {"trace_independante": "compte privé", "moment": "2014", "dans_le_perimetre": False, "demande": "aucun service"}, f)["etat_operation"] == "partielle"


@pytest.fixture
def a(client):
    client.importer("camera.txt", "L01 — Caméra en service de 19 h 30 à 20 h 04 et de 20 h 11 à 21 h.\nL02 — Aucun passage relevé.\nL03 — Bande conservée depuis l'origine.")
    hypothese(client, "Passage par le quai"), hypothese(client, "Autre chemin")
    client.f = client.op("M28.1", {"trace": "image d'un passage", "sous_hypotheses": [{"hypothese": "H01", "attendue": True, "mecanisme": "passe devant la caméra", "sans_trace_si": "caméra arrêtée"},
                                                                                 {"hypothese": "H02", "attendue": False, "mecanisme": "autre chemin", "sans_trace_si": "toujours"}]})["code"]
    return client


COV = {"zone_visee": "quai", "zone_couverte": "oui", "vise_de": "20 h 08", "vise_a": "20 h 08", "observees": [{"debut": "19 h 30", "fin": "20 h 04"}, {"debut": "20 h 11", "fin": "21 h"}],
       "fonctionnement": "verifie", "detection": "possible", "citation": "S001@1:L01"}
PER = {"delai": "12 ans", "conservation": "documentee", "citation": "S001@1:L03"}
FIN = {"controle_manquant": "autre caméra entre 20 h 04 et 20 h 11"}


@pytest.mark.recette("M28")
@pytest.mark.couvre("M28.1", "M28.2", "M28.3", "M28.4", "M28.5")
def test_passage_hors_couverture(a):
    f = a.f
    assert a.op("M28.2", PER, f)["sections"]["2"]["sortie"]["maillon"] == "établi"
    assert a.op("M28.3", COV, f)["sections"]["3"]["sortie"]["statut"] == "hors_couverture"
    assert a.op("M28.4", {"genre": "negatif_explicite", "citation": "S001@1:L02"}, f)["sections"]["4"]["sortie"]["maillon"] == "établi"
    a.op("M28.5", FIN, f)
    s = a.get(f"/fiches/{f}")["sections"]
    assert s["1"]["sortie"]["sous_hypotheses"][0]["attendue"] and s["5"]["sortie"]["statut"] == "hors couverture"
    assert s["5"]["sortie"]["hypotheses_ouvertes"] == ["H01", "H02"] and not s["5"]["sortie"]["utilisable_comme_exclusion"]
    # Même recherche, instant réellement filmé : la non-détection prend un sens, sous condition.
    a.op("M28.3", {**COV, "vise_de": "20 h", "vise_a": "20 h 02"}, f)
    r = a.op("M28.5", FIN, f)["sections"]["5"]["sortie"]
    assert r["utilisable_comme_exclusion"] and r["fragilisees_sous_condition"] == ["H01"] and a.get("/objects/H01")["etat"] == "ouverte"
    a.op("M28.3", {**COV, "vise_de": "20 h", "vise_a": "20 h 20"}, f)
    assert a.get(f"/fiches/{f}")["sections"]["3"]["sortie"]["lacunes"] == [[72240, 72660]]


@pytest.mark.limite("M28.1", "M28.2", "M28.3", "M28.4", "M28.5")
def test_absence_refusee(a):
    f = a.f
    h = {"hypothese": "H01", "attendue": True, "mecanisme": "abcdef", "sans_trace_si": "abc"}
    a.op("M28.1", {"trace": "abc", "sous_hypotheses": [h, h]}, statut=422)
    a.op("M28.5", FIN, f, statut=409)
    a.op("M28.2", {**PER, "citation": None}, f, statut=422)
    a.op("M28.3", {**COV, "vise_a": "20 h"}, f, statut=422)
    a.op("M28.4", {"genre": "negatif_explicite"}, f, statut=422)
    a.op("M28.2", {"delai": "x", "conservation": "inconnue"}, f), a.op("M28.3", {**COV, "vise_de": "20 h", "vise_a": "20 h 01"}, f), a.op("M28.4", {"genre": "document_absent"}, f)
    r = a.op("M28.5", FIN, f)
    assert not r["sections"]["5"]["sortie"]["utilisable_comme_exclusion"] and "conservation" in r["alertes"][0]
