import pytest

DEM = [{"id": "examen", "genre": "analyse", "libelle": "Examen de la trace", "demandee_le": "2005", "faite_le": "2007-02", "consignee_le": "2007-03", "citation": "S001@1:L01"},
       {"id": "audition", "genre": "entretien", "libelle": "Audition du gardien", "demandee_le": "2004"}]
PIS = {"id": "trace", "libelle": "Origine de la trace", "ouverture": "trace visible", "travail": ["examen"], "reponse": "non concluant", "abandon": "quantité insuffisante", "abandon_le": "2008", "citation_abandon": "S001@1:L02"}


@pytest.fixture
def d(client):
    client.importer("r.txt", "L01 — Rapport de 2007 : examen non concluant.\nL02 — Piste abandonnée, quantité insuffisante.\nL03 — Aucune audition du gardien n'a eu lieu.")
    client.f = client.op("M03.1", {"demarches": DEM})["code"]
    return client


@pytest.mark.recette("M03")
@pytest.mark.couvre("M03.1", "M03.2", "M03.3", "M03.4", "M03.5")
def test_vue_de_2006(d):
    f = d.f
    assert [x["etat"] for x in d.get(f"/fiches/{f}")["sections"]["1"]["sortie"]["demarches"]] == ["demandee", "documentee"]
    p = d.op("M03.2", {"pistes": [PIS, {"id": "gardien", "libelle": "Gardien", "ouverture": "présent", "travail": ["audition"]}]}, f)["sections"]["2"]["sortie"]["pistes"]
    assert p[1]["non_faits"] == ["audition"]
    c = d.op("M03.3", {"classements": [{"piste": "trace", "statut": "verifiee_sans_resultat"}, {"piste": "gardien", "statut": "jamais_effectuee", "preuve_d_absence": "S001@1:L03"}]}, f)
    assert c["etat_operation"] == "realisee" and {x["piste"]: (x["statut"], x["preuve_d_absence"]) for x in c["sections"]["3"]["sortie"]["classements"]} == {"trace": ("verifiee_sans_resultat", None), "gardien": ("jamais_effectuee", "S001@1:L03")}
    v = d.op("M03.4", {"date": "2006", "informations": [{"libelle": "x fait public", "publique_le": "2010", "citation": "S001@1:L01"}]}, f)["sections"]["4"]["sortie"]
    ex = next(x for x in v["etat_documentaire"] if x["id"] == "examen")
    assert ex["etat"] == "demandée, résultat encore indisponible" and ex["citation"] is None and ex["ulterieur"] and v["informations"][0]["publique"] is False
    assert "2007" in d.get("/sources/S001/units")["unites"][0]["texte"]
    v = d.op("M03.4", {"date": "2007"}, f)["sections"]["4"]["sortie"]
    assert next(x for x in v["etat_documentaire"] if x["id"] == "examen")["etat"] == "résultat disponible"
    d.importer("n.txt", "Annexe retrouvée")
    d.op("M03.5", {"comparaisons": [{"piste": "trace", "alors": "méthode de 2007", "aujourd_hui": "annexe disponible", "pieces_nouvelles": ["S002"], "condition": "support encore conservé"}]}, f)
    c = d.get(f"/fiches/{f}")["sections"]["5"]["sortie"]["comparaisons"][0]
    assert c["reexamen_propose"] and c["statut"] == "à approuver par le responsable" and c["abandon_initial"] == "quantité insuffisante"


@pytest.mark.limite("M03.1", "M03.2", "M03.3", "M03.4", "M03.5")
def test_historique_refuse(d):
    f = d.f
    d.op("M03.1", {"demarches": [{**DEM[0], "faite_le": "2003"}]}, statut=422)
    d.op("M03.3", {"classements": [{"piste": "trace", "statut": "en_attente"}]}, f, statut=409)
    d.op("M03.2", {"pistes": [{**PIS, "travail": ["audition"]}]}, f, statut=422)
    d.op("M03.2", {"pistes": [PIS]}, f)
    d.op("M03.3", {"classements": [{"piste": "trace", "statut": "jamais_effectuee", "preuve_d_absence": "S001@1:L03"}]}, f, statut=422)
    d.op("M03.3", {"classements": [{"piste": "trace", "statut": "ecartee_sur_hypothese"}]}, f, statut=422)
    d.op("M03.4", {"date": "mars 2006"}, f, statut=422)
    d.op("M03.5", {"comparaisons": [{"piste": "trace", "alors": "idem", "aujourd_hui": "idem", "condition": "aucune idée"}]}, f, statut=409)
    # À l'année près, une demande et sa réalisation la même année ne se trient pas.
    g = d.op("M03.1", {"demarches": [{"id": "aa", "genre": "saisie", "libelle": "Saisie", "faite_le": "2006"}]})["code"]
    assert d.op("M03.4", {"date": "2006-05"}, g)["sections"]["4"]["sortie"]["etat_documentaire"][0]["etat"] == "indéterminé à cette précision"
