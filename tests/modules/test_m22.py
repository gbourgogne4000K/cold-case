import pytest

from tests.analysis.vues import verifier_vues

TXT = """L01 - La passerelle nord est ouverte de 20 h à 20 h 05, puis fermée jusqu'à 21 h.
L02 - P entre au hall à 20 h.
L03 - P est vu à l'atelier à 20 h 06.
L04 - Depuis le couloir, P regarde dans la réserve à 20 h 08."""


def passage(nom, de, vers, duree, **kw):
    return {"nom": nom, "de": de, "vers": vers, "duree": duree, "toujours_ouvert": True, "hypothese": True, **kw}


def lieux(*noms):
    return [{"nom": n} for n in noms]


def parcours(nom, *passages, arret="2 min", depart="A", **kw):
    return {"nom": nom, "personne": "P", "depart": depart, "passages": list(passages),
            "taches": [{"nom": "arrêt", "personne": "P", "min": arret, "max": arret, "hypothese": True, **kw}]}


@pytest.mark.recette("M22")
@pytest.mark.couvre("M22.3", "M22.4")
def test_recette_un_seul_parcours_compatible_sans_le_dire_realise(client):
    f = client.op("M22.1", {"lieux": lieux("A", "B", "C"), "passages": [passage("direct", "A", "B", "4 min"), passage("détour 1", "A", "C", "3 min"), passage("détour 2", "C", "B", "4 min")]})["code"]
    s = client.op("M22.3", {"parcours": [parcours("court", "direct"), parcours("long", "détour 1", "détour 2")]}, f)["sections"]["3"]["sortie"]
    assert [(p["marche"], p["total_min"]) for p in s["parcours"]] == [(240, 360), (420, 540)]
    client.op("M22.4", {"depart_min": "20 h", "arrivee_max": "20 h 06", "hypothese": True, "interruptions": [{"nom": "salut", "duree": "1"}]}, f)
    s = client.get(f"/fiches/{f}")
    verifier_vues(s["vues"], "graphe", "tableau", "frise")
    r = client.post(f"/fiches/{f}/recalcul", {"motif": "rejeu à l'identique"})
    assert (r["changees"], r["erreurs"]) == ([], {})
    s = s["sections"]["4"]["sortie"]
    r = {(x["parcours"], x["interruption"]): x for x in s["essais"]}
    assert r["court", "sans interruption"]["compatible"]
    assert r["court", "sans interruption"]["marge"] == 0
    assert r["long", "sans interruption"]["violation"]["depassement"] == 180
    assert not r["court", "salut"]["compatible"]
    assert s["parcours_compatibles"] == ["court"]
    assert s["itineraire_realise"] is None


@pytest.fixture
def site(client):
    client.importer("plan.txt", TXT)
    acces = [{"debut": "20 h", "fin": "20 h 05", "etat": "ouvert", "citation": "S001@1:L01"}, {"debut": "20 h 05", "fin": "21 h", "etat": "ferme", "citation": "S001@1:L01"}]
    f = client.op("M22.1", {"lieux": lieux("hall", "atelier", "couloir", "réserve"), "passages": [
        passage("nord", "hall", "atelier", "2 min", toujours_ouvert=False, acces=acces), passage("galerie", "hall", "couloir", None, distance="120", vitesse="1,5"),
        passage("coude", "couloir", "atelier", "1 min", toujours_ouvert=False), passage("porte", "couloir", "réserve", "5")]})
    assert f["etat_operation"] == "partielle"
    assert f["sections"]["1"]["sortie"]["passages"][1]["duree"] == 80
    return client, f["code"]


REPERES = [{"personne": "P", "lieu": "hall", "au_plus_tot": "20 h", "au_plus_tard": "20 h", "presence": "entree_dans_le_lieu", "citation": "S001@1:L02"},
           {"personne": "P", "lieu": "atelier", "au_plus_tot": "20 h 06", "au_plus_tard": "20 h 06", "presence": "entree_dans_le_lieu", "citation": "S001@1:L03"},
           {"personne": "P", "lieu": "réserve", "au_plus_tot": "20 h 08", "au_plus_tard": "20 h 08", "presence": "regard_depuis_le_seuil", "seuil": "couloir", "citation": "S001@1:L04"}]


@pytest.mark.couvre("M22.1", "M22.2", "M22.5")
def test_segments_documentes_possibles_et_points_obliges(site):
    client, f = site
    s = client.op("M22.2", {"reperes": REPERES}, f)["sections"]["2"]["sortie"]["personnes"][0]
    assert [x["nature"] for x in s["segments"]] == ["possible", "possible_si_acces_inconnus"]
    assert s["lieux_visites"] == ["hall", "atelier"]
    assert s["vus_sans_entrer"] == ["réserve"]
    s = client.op("M22.2", {"reperes": REPERES, "passages_attestes": [{"personne": "P", "passage": "nord", "citation": "S001@1:L03"}]}, f)["sections"]["2"]["sortie"]["personnes"][0]
    assert s["segments"][0]["nature"] == "documente"
    client.op("M22.3", {"parcours": [parcours("nord", "nord", depart="hall")]}, f)
    client.op("M22.4", {"depart_min": "20 h 04", "arrivee_max": "20 h 10", "hypothese": True}, f)
    r = client.op("M22.5", {"de": "hall", "vers": "atelier"}, f)
    s = r["sections"]["5"]["sortie"]
    assert s["obliges"] == ["atelier", "couloir", "hall"]                       # le nord ferme pendant la traversée
    assert s["facultatifs"] == ["réserve"]
    assert s["variante_rejetee"]["violation"]["attente_devant"] == ["nord"]
    assert s["variante_retenue"]["passages"] == ["galerie", "coude"]
    assert not s["acces_attestes_suffisants"]
    assert r["alertes"]


@pytest.mark.limite("M22.1", "M22.2")
def test_graphe_et_reperes_incoherents(site):
    client, f = site
    for p in (passage("x", "A", "Z", "1 min"), passage("x", "A", "B", None, distance="10"), passage("x", "A", "B", "1 min", hypothese=False)):
        client.op("M22.1", {"lieux": lieux("A", "B"), "passages": [p]}, statut=422)
    client.op("M22.2", {"reperes": [{**REPERES[2], "seuil": None}]}, f, statut=422)
    tot = {**REPERES[1], "au_plus_tot": "20 h 01", "au_plus_tard": "20 h 01"}
    r = client.op("M22.2", {"reperes": [REPERES[0], tot]}, f)
    assert r["sections"]["2"]["sortie"]["personnes"][0]["segments"][0]["nature"] == "impossible"
    assert "ne suffisent pas" in r["alertes"][0]


@pytest.mark.limite("M22.3", "M22.4", "M22.5")
def test_taches_paralleles_et_operations_en_attente(site):
    client, f = site
    client.op("M22.4", {"depart_min": "20 h", "arrivee_max": "21 h", "hypothese": True}, f, statut=409)
    client.op("M22.5", {"de": "hall", "vers": "atelier"}, f, statut=409)
    client.op("M22.3", {"parcours": [parcours("x", "porte", depart="hall")]}, f, statut=422)
    t = [{"nom": n, "personne": "P", "min": d, "max": d, "parallele": "g", "lieu": x, "hypothese": True} for n, d, x in (("a", "3 min", "hall"), ("b", "1 min", "hall"))]
    p = {"nom": "x", "personne": "P", "depart": "hall", "passages": ["galerie"], "taches": t}
    assert client.op("M22.3", {"parcours": [p]}, f)["sections"]["3"]["sortie"]["parcours"][0]["total_min"] == 260
    client.op("M22.4", {"depart_min": "21 h", "arrivee_max": "20 h", "hypothese": True}, f, statut=422)
    x = client.op("M22.4", {"depart_min": "20 h", "arrivee_max": "20 h 10", "hypothese": True}, f)["sections"]["4"]["sortie"]["essais"][0]
    assert x["fin_au_plus_tot"] - 72000 == 260
    t[1]["lieu"] = "couloir"
    assert "deux lieux" in client.op("M22.3", {"parcours": [p]}, f, statut=422)["erreur"]["message"]
    client.op("M22.5", {"de": "hall", "vers": "hall"}, f, statut=422)
    client.op("M22.4", {"depart_min": "20 h", "arrivee_max": "20 h 01", "hypothese": True}, f)
    assert "Aucun parcours" in client.op("M22.5", {"de": "hall", "vers": "atelier"}, f, statut=422)["erreur"]["message"]


def test_heures_approchees_ne_rendent_pas_un_parcours_impossible(client):
    client.importer("p.txt", "L01 - P quitte le hall vers 20 h.\nL02 - P est à l'atelier à 20 h 01.\nL03 - P quitte le hall à 20 h.")
    f = client.op("M22.1", {"lieux": lieux("hall", "atelier"), "passages": [passage("nord", "hall", "atelier", "5 min", hypothese=False, citation="S001@1:L02")]})["code"]
    def rep(lieu, h, ref):
        return {"personne": "P", "lieu": lieu, "au_plus_tot": h, "au_plus_tard": h, "presence": "entree_dans_le_lieu", "citation": ref}
    for ref, nature in (("S001@1:L01", "tension_sous_hypotheses"), ("S001@1:L03", "impossible")):
        r = client.op("M22.2", {"reperes": [rep("hall", "20 h", ref), rep("atelier", "20 h 01", "S001@1:L02")]}, f)
        assert r["sections"]["2"]["sortie"]["personnes"][0]["segments"][0]["nature"] == nature
        assert ("vers 20 h" in str(client.get(f"/objects/{r['calculs'][0]}")["donnees"].get("reserves", []))) == (ref == "S001@1:L01")
    client.op("M22.3", {"parcours": [{"nom": "x", "personne": "P", "depart": "hall", "passages": ["nord"]}]}, f)
    for ref, verdict in (("S001@1:L01", "tension_sous_hypotheses"), ("S001@1:L03", "incompatible")):
        r = client.op("M22.4", {"depart_min": "20 h", "arrivee_max": "20 h 01", "citation": ref}, f)
        assert r["sections"]["4"]["sortie"]["essais"][0]["verdict"] == verdict and bool(r["sections"]["4"]["sortie"]["reserves"]) == (ref == "S001@1:L01")
        assert ("Réserves de ce calcul" in str(r["vues"])) == (ref == "S001@1:L01")
