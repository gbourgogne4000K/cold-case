import pytest


@pytest.fixture
def c(client):
    client.importer("cible.txt", "L01 — Rendez-vous au vieux port ce soir.")
    client.importer("ref.txt", "Au vieux port au vieux port")
    client.importer("copie.txt", "Au vieux port  au vieux port\n")
    client.importer("temoin.txt", "La halle est fermée depuis hier matin.")
    client.f = client.op("M31.1", {"cible": "S001@1:L01", "suites": ["au vieux port"], "exploratoire": False})["code"]
    return client


def _t(s, g="reference"):
    return {"source": s, "groupe": g, "origine": "verifiee", "genre": "courrier", "langue": "fr"}


@pytest.mark.recette("M31")
@pytest.mark.couvre("M31.1", "M31.2", "M31.3", "M31.4", "M31.5")
def test_comptage_sur_quatre_fenetres(c):
    f = c.f
    r = c.op("M31.2", {"textes": [_t("S002"), _t("S003"), _t("S004", "temoin_exterieur")]}, f)["sections"]
    assert r["1"]["sortie"]["fixee_le"] and r["2"]["sortie"]["copies_ecartees"] == [{"source": "S003", "copie_de": "S002"}]
    assert c.op("M31.3", {"controle_positif": "halle est fermée", "source_controle": "S004"}, f)["sections"]["3"]["sortie"]["occurrences_controle"] == 1
    c.op("M31.4", {}, f)
    s = c.get(f"/fiches/{f}")["sections"]["4"]["sortie"]
    x = s["lignes"][0]
    assert (x["exact"]["occurrences"], x["normalise"]["occurrences"], x["exact"]["fenetres"], x["normalise"]["fenetres"]) == (1, 2, 4, 4)
    assert s["attribution"] == "aucune" and s["descriptif"] and s["lignes"][1]["normalise"]["occurrences"] == 0
    r = c.op("M31.5", {"conclusion": "La suite existe ailleurs, sans portée sur l'auteur."}, f)["sections"]["5"]["sortie"]
    assert r["sensibles_a_la_normalisation"] == ["au vieux port"] and r["auteur"] == "indéterminé"


@pytest.mark.limite("M31.1", "M31.2", "M31.3", "M31.4", "M31.5")
def test_corpus_refuse(c):
    f = c.f
    c.op("M31.1", {"cible": "S001@1:L01", "suites": ["au nouveau port"], "exploratoire": False}, statut=422)
    c.op("M31.2", {"textes": [_t("S001")]}, f, statut=422)
    c.op("M31.2", {"textes": [_t("S002")]}, f)
    c.op("M31.4", {}, f, statut=409)
    c.op("M31.3", {"controle_positif": "absent partout", "source_controle": "S002"}, f, statut=422)
    assert c.op("M31.3", {"controle_positif": "vieux port", "source_controle": "S002"}, f)["etat_operation"] == "partielle"
    c.op("M31.4", {}, f)
    c.op("M31.5", {"conclusion": "Cette suite prouve que le même homme a écrit."}, f, statut=422)
    c.op("M31.5", {"conclusion": "Rien à dire ici.", "formules_courantes": ["Au vieux port"]}, f, statut=409)
    # Changer les suites après avoir vu les résultats rend la recherche exploratoire.
    r = c.op("M31.1", {"cible": "S001@1:L01", "suites": ["vieux port"], "exploratoire": False}, f)
    assert r["sections"]["1"]["sortie"]["exploratoire"] is True


@pytest.fixture
def e(client):
    client.importer("e.txt", "L01 — La lune tombe sur le quai désert.\nL02 — Écrit daté du 5 mai.")
    client.importer("j.txt", "L01 — La lune tombe sur le port endormi.\nL02 — Édition publiée le 8 mai.\nL03 — Chanson de 1950 : la lune tombe sur la ville.")
    client.f = client.op("M32.1", {"cible": "S001@1:L01", "langue_cible": "fr", "rapprochements": [{"id": "journal", "passage": "S002@1:L01", "langue": "fr", "version": "édition du 8 mai"}]})["code"]
    return client


ED = {"rapprochement": "journal", "edition": "8 mai", "publiee_le": "2014-05-08", "lieu": "port", "canal": "papier", "citation": "S002@1:L02", "exposition": "diffusion_possible"}


@pytest.mark.recette("M32")
@pytest.mark.couvre("M32.1", "M32.2", "M32.3", "M32.4", "M32.5")
def test_edition_posterieure(e):
    f = e.f
    x = e.op("M32.2", {}, f)["sections"]
    assert x["1"]["sortie"]["rapprochements"][0]["passage"]["ref"] == "S002@1:L01"
    k = x["2"]["sortie"]["comparaisons"][0]
    assert k["genre"] == "proximité de formulation" and k["plus_longue"] == 5 and "quai" in k["propres_a_la_cible"]
    r = e.op("M32.3", {"ecrit_le": "2014-05-05", "editions": [ED]}, f)
    assert r["etat_operation"] == "partielle" and r["sections"]["3"]["sortie"]["editions"][0]["anterieure"] is False and "reste ouverte" in r["sections"]["3"]["motif"]
    assert e.op("M32.4", {"source_commune": "S002@1:L03"}, f)["sections"]["4"]["sortie"]["emprunt_direct_necessaire"] is False
    e.op("M32.5", {"renforcerait": "édition du 4 mai", "affaiblirait": "brouillon de 2010"}, f)
    s = e.get(f"/fiches/{f}")["sections"]["5"]["sortie"]
    assert s["rapprochements"][0]["etat"].startswith("emprunt antérieur non expliqué") and s["auteur_de_l_ecrit"] == "indéterminé"
    r = e.op("M32.3", {"ecrit_le": "2014-05-05", "editions": [ED, {**ED, "edition": "1er mai", "publiee_le": "2014-05-01"}]}, f)
    assert r["etat_operation"] == "realisee"


@pytest.mark.limite("M32.1", "M32.2", "M32.3", "M32.4", "M32.5")
def test_emprunt_refuse(e):
    f = e.f
    e.op("M32.1", {"cible": "S001@1:L01", "langue_cible": "fr", "rapprochements": [{"id": "x", "passage": "S001@1:L01", "langue": "fr", "version": "1"}]}, statut=422)
    e.op("M32.5", {"renforcerait": "abcdef", "affaiblirait": "ghijkl"}, f, statut=409)
    e.op("M32.2", {"narratif": ["zz"]}, f, statut=422)
    e.op("M32.3", {"ecrit_le": "2014-05-05", "editions": [{**ED, "exposition": "exposition_attestee"}]}, f, statut=422)
    e.op("M32.4", {}, f, statut=409)
    e.op("M32.2", {}, f)
    e.op("M32.4", {}, f, statut=409)
