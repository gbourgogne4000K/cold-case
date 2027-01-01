import pytest

LACUNE = {"question": "Le registre des marées du mois est-il conservé ?", "organisme": "Service du port", "cote": "W 120", "epoque_debut": 1998, "epoque_fin": 1999,
          "titres": [{"texte": "Le Registre des marées", "langue": "fr"}]}


def preparer(c):
    f = c.op("M06.1", LACUNE)["code"]
    return f, c.op("M06.2", {"contraire": "panne du marégraphe"}, f)["sections"]["2"]["sortie"]["requetes"]


def fait(q, resultat, **kw):
    return {"requete": q, "resultat": resultat, "autorisee": True, "url": "salle de lecture", "date": "2020-01-10", "page": "3", "auteur": "Service", **kw}


@pytest.mark.recette("M06")
@pytest.mark.couvre("M06.2", "M06.3")
def test_trois_reponses_un_seul_document_compte_apres_examen(client):
    f, qs = preparer(client)
    assert {q["famille"] for q in qs} == {"document", "annexes", "corrections", "inventaires", "contradiction"} and {q["etat"] for q in qs} == {"prevue"}
    assert '"W 120"' in [q["texte"] for q in qs] and any("panne du marégraphe" in q["texte"] for q in qs)
    client.importer("registre.txt", "Hauteur relevée\nSuite")
    corps = {"consultations": [fait("Q1", "document_accessible", source="S001"), fait("Q2", "notice"), fait("Q3", "refus", limite="communicable en 2049")]}
    s = client.op("M06.3", corps, f)["sections"]["3"]["sortie"]
    assert (s["documents_lus"], s["documents_accessibles"], s["notices"], s["refus"]) == (0, 1, 1, 1) and s["consultations"][0]["statut"] == "accessible_non_examine"
    client.post("/coverage", {"source": "S001", "unite": "ligne", "etat": "examine", "debut": 1, "fin": 1})
    client.post(f"/fiches/{f}/recalcul", {"motif": "document examiné"})
    s = client.get(f"/fiches/{f}")["sections"]["3"]["sortie"]
    assert s["documents_lus"] == 1 and s["consultations"][0]["unites_examinees"] == 1 and s["consultations"][1]["examine"] is False


@pytest.mark.couvre("M06.1")
@pytest.mark.limite("M06.1")
def test_lacune_precise_et_recherche_d_abord_dans_le_dossier(client):
    client.op("M06.1", {"question": "Que s'est-il passé ?"}, statut=409)
    client.op("M06.1", {**LACUNE, "epoque_fin": 1900}, statut=422)
    client.importer("a.txt", "Voir le registre des marées du port", cote="w 120")
    r = client.op("M06.1", {**LACUNE, "langue_origine": "en"})
    s = r["sections"]["1"]["sortie"]
    assert s["pieces_de_meme_cote"] == ["S001"] and s["mentions_au_dossier"] == {"Le Registre des marées": ["S001@1:l1"]}
    assert s["titres"][0]["variantes"] == ["Le Registre des marées", "Registre des marées", "registre des marees"]
    assert any("langue d'origine (en)" in a for a in r["alertes"])


@pytest.mark.limite("M06.2", "M06.3")
def test_terme_protege_et_consultation_non_faite(client):
    f = client.op("M06.1", LACUNE)["code"]
    r = client.op("M06.2", {"contraire": "Jean Exemple absent", "termes_prives": ["jean exemple"]}, f, statut=422)
    assert "exemple" not in r["erreur"]["message"].lower()
    client.op("M06.2", {"contraire": "panne"}, f)
    client.importer("a.txt", "x")
    for mauvais in (fait("Q99", "notice"), fait("Q1", "notice", source="S001"), fait("Q1", "refus"), fait("Q1", "notice", date=None), fait("Q1", "notice", date="2999-01-01"),
                    {"requete": "Q1", "resultat": "document_accessible", "source": "S001"}):
        client.op("M06.3", {"consultations": [mauvais]}, f, statut=422)
    s = client.op("M06.3", {"consultations": [{"requete": "Q1", "resultat": "document_accessible"}]}, f)["sections"]["3"]["sortie"]
    assert s["consultations"][0]["statut"] == "prevue" and "Q1" in s["requetes_prevues"] and s["documents_accessibles"] == 0


@pytest.mark.couvre("M06.4")
@pytest.mark.limite("M06.4")
def test_trois_controles_separes(client):
    f, _ = preparer(client)
    client.op("M06.3", {"consultations": [fait("Q2", "notice")]}, f)
    c = {"source": "S001", "site": "officiel", "site_motif": "site du service", "version_lue": "édition 2"}
    client.op("M06.4", {"controles": [c]}, f, statut=409)
    client.importer("a.txt", "Hauteur 2,10 m")
    client.importer("b.txt", "Hauteur 2,20 m", precedente="S001")
    client.op("M06.3", {"consultations": [fait("Q1", "document_accessible", source="S001")]}, f)
    client.op("M06.4", {"controles": [{**c, "site": "reprise"}]}, f, statut=422)
    client.op("M06.4", {"controles": [{**c, "contenu": "S001@1:l1", "contenu_texte": "Hauteur 2,20 m"}]}, f, statut=422)
    client.op("M06.4", {"controles": [{**c, "contenu": "S002@1:l1"}]}, f, statut=422)
    r = client.op("M06.4", {"controles": [c]}, f)
    x = r["sections"]["4"]["sortie"]["controles"][0]
    assert r["etat_operation"] == "partielle" and (x["provenance"]["etat"], x["version"]["etat"], x["contenu"]["etat"]) == ("officiel", "depassee", "non_verifie")
    assert x["version"]["au_dossier"] == ["S002"]
    r = client.op("M06.4", {"controles": [{**c, "site": "reprise", "source_citee": "Annales 1998", "contenu": "S001@1:l1", "contenu_texte": "2,10 m"}]}, f)
    assert r["etat_operation"] == "realisee" and r["sections"]["4"]["sortie"]["a_obtenir"] == ["Annales 1998"]


@pytest.mark.couvre("M06.5")
@pytest.mark.limite("M06.5")
def test_recherche_vide_ne_prouve_pas_l_absence(client):
    f, qs = preparer(client)
    v = {"requete": "Q1", "perimetre": "catalogue en ligne, fonds W, 1998 à 1999", "date": "2020-01-10"}
    client.op("M06.5", {"infructueuses": [{**v, "constat": "Le registre a été détruit"}]}, f, statut=422)
    client.op("M06.5", {"infructueuses": [{**v, "perimetre": None}]}, f, statut=422)
    r = client.op("M06.5", {"infructueuses": [{**v, "constat": "Aucune notice sous cette cote"}]}, f)
    s = r["sections"]["5"]["sortie"]
    assert r["etat_operation"] == "partielle" and "contradiction" in r["sections"]["5"]["motif"] and s["executees"] == 1 and len(s["prevues"]) == len(qs) - 1
    r = client.op("M06.5", {"infructueuses": [{**v, "requete": q["id"]} for q in qs]}, f)
    assert r["etat_operation"] == "realisee" and "rien de plus" in r["sections"]["5"]["sortie"]["portee"]
