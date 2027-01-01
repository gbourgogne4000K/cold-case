import pytest

from tests.documents import fabrique as fab

from tests.documents.outils_recits import section

P = [{"code": "W", "role": "entendu"}, {"code": "EQ", "role": "enqueteur"}]
SAC = "L01 — Q : Racontez votre soirée.\nL02 — R : J'ai marché vers le quai.\nL03 — Q : Avez-vous vu un sac rouge ?\nL04 — R : Peut-être."


def entretien(c, texte=SAC, **kw):
    s = c.importer(f"{len(c.get('/sources')['sources'])}.txt", texte)["source"]
    return c.op("M13.1", {"source": s, "date": "2001-03-10", "date_faits": "2001-03-01", "participants": P, "langue": "fr", "support": "complet", "conservation": "greffe", **kw})


@pytest.mark.recette("M13")
@pytest.mark.couvre("M13.1", "M13.2", "M13.3")
def test_sac_rouge_introduit_par_la_question(client):
    r = entretien(client)
    f = r["code"]
    assert section(r, 1)["delai_jours"] == 9 and section(r, 1)["entretien"] == "ENTR01" and r["etat_operation"] == "realisee"
    s = section(client.op("M13.2", {}, f), 2)["segments"]
    assert [(x["role"], x["type"]) for x in s] == [("question", "ouverte"), ("reponse", "relance_ouverte"), ("question", "fermee"), ("reponse", "acquiescement_ambigu")]
    assert s[3]["question"] == "S001@1:L03" and s[3]["nuances"] == [{"nature": "doute", "mots": "Peut-être"}]
    client.op("M13.3", {"details": ["sac rouge", "quai"]}, f)
    d = section(client.get(f"/fiches/{f}"), 3)
    sac, quai = d["details"]
    assert (sac["initiateur"], sac["premiere_occurrence"], sac["repris_par_la_personne"]) == ("question", "S001@1:L03", False) and "ne vaut pas souvenir spontané" in sac["constat"]
    assert sac["reponse_immediate"]["type"] == "acquiescement_ambigu" and sac["reponse_immediate"]["nuances"][0]["nature"] == "doute"
    assert (quai["initiateur"], quai["premiere_occurrence"]) == ("reponse", "S001@1:L02") and "publication" in d["voies_inconnues"]
    e = client.get("/interviews")["elements"][0]
    assert e["donnees"]["details"][0]["initiateur"] == "question" and not client.get(f"/fiches/{f}")["a_reexaminer"]


@pytest.mark.limite("M13.1", "M13.2", "M13.3")
def test_refus_du_contexte(client):
    client.importer("a.txt", "x")
    for kw in ({"date": "2000-01-01"}, {"date": "mars"}, {"participants": P[1:]}, {"participants": [P[0], P[0]]}):
        client.op("M13.1", {"source": "S001", "date": "2001-03-10", "date_faits": "2001-03-01", "participants": P, **kw}, statut=422)
    r = client.op("M13.1", {"source": "S001", "participants": P, "langue": "de", "langue_support": "fr"})
    assert r["etat_operation"] == "partielle" and section(r, 1)["delai_jours"] is None and any("traduction n'a pas d'auteur" in a for a in r["alertes"])
    client.op("M13.1", {"source": "S001", "participants": P}, statut=422)
    f = entretien(client)["code"]
    client.op("M13.3", {"details": ["sac"]}, f, statut=409)
    for p, q in (("S002@1:L04", "ambiguë"), ("S002@1:L02", "")):
        r = client.op("M13.2", {"corrections": [{"passage": p, "type": "souvenir_spontane", "motif": "ton assuré"}]}, f, statut=422 if q else 200)
    client.op("M13.2", {"corrections": [{"passage": "S001@1:l1", "motif": "essai"}]}, f, statut=422)
    client.op("M13.2", {}, f)
    x = {"nature": "publication", "description": "article du matin"}
    client.op("M13.3", {"details": ["sac"], "expositions": [{**x, "date": "2001-04-01"}]}, f, statut=422)
    client.op("M13.3", {"details": ["sac"], "expositions": [{**x, "statut": "etabli"}]}, f, statut=422)
    r = client.op("M13.3", {"details": ["parapluie"], "expositions": [x]}, f)
    assert r["etat_operation"] == "partielle" and section(r, 3)["details_absents"] == ["parapluie"] and section(r, 3)["expositions"][0]["statut"] == "inconnu"


@pytest.mark.couvre("M13.4")
@pytest.mark.limite("M13.4")
def test_alignement_repere_la_negation_perdue_et_la_coupure(client):
    f = entretien(client, "L01 — R : Je n'ai pas vu la porte à 21h07 [silence]\nL02 — Q : Et ensuite ?\nL03 — R : Rien.")["code"]
    client.importer("notes.txt", "L01 — A vu la porte à 21 h 10")
    client.importer("son.wav", fab.wav(200))
    client.op("M13.4", {"rangs": [{"transcription": "S001@1:L01"}]}, f, statut=422)
    client.op("M13.4", {"rangs": [{"transcription": "S002@1:L01", "enregistrement": "S003@1:t0-60"}]}, f, statut=422)
    r = client.op("M13.4", {"rangs": [{"transcription": "S001@1:L01", "notes": "S002@1:L01", "enregistrement": "S003@1:t0-60"},
                                      {"transcription": "S001@1:L03", "enregistrement": "S003@1:t180-200"}]}, f)
    s = section(r, 4)
    assert {(d["genre"], d["sens"]) for d in s["rangs"][0]["ecarts"]} == {("negation", "absent"), ("heure", "absent"), ("heure", "ajoute")}
    assert s["rangs"][0]["marques"][0]["nature"] == "silence" and s["rangs"][1]["coupure_avant"].startswith("2 segment") and s["non_alignes"] == ["L02"]
    assert r["etat_operation"] == "partielle"
    client.op("M13.4", {"rangs": [{"transcription": "S001@1:L03", "enregistrement": "S003@1:t0-60"}, {"transcription": "S001@1:L01", "notes": "S002@1:L01"}]}, f, statut=422)


@pytest.mark.couvre("M13.5")
@pytest.mark.limite("M13.5")
def test_mineur_conditions_documentees_sans_evaluation(client):
    f = entretien(client, "L01 — L'enfant, 9 ans, est entendu avec sa tante.\nL02 — R : J'ai vu le quai.")["code"]
    b = {"situation": "mineur", "age": 9, "fondement": "S001@1:L01"}
    for kw in ({"fondement": None}, {"age": 30}, {"limites": "L'enfant paraît sincère"}, {"mesures": [{"mesure": "enregistrement", "statut": "documentee"}]}):
        client.op("M13.5", {**b, **kw}, f, statut=422)
    r = client.op("M13.5", {**b, "mesures": [{"mesure": "accompagnement", "statut": "documentee", "preuve": "S001@1:L01"}]}, f)
    s = section(r, 5)
    assert r["etat_operation"] == "partielle" and "enregistrement" in r["sections"]["5"]["motif"] and "professionnel habilité" in s["renvoi"]
    assert [m["statut"] for m in s["mesures"]] == ["documentee"] + ["non_documentee"] * 4
    assert client.op("M13.5", {"situation": "ni_l_un_ni_l_autre", "age": 40}, f)["etat_operation"] == "realisee"


@pytest.mark.couvre("M08.4")
def test_exposition_d_entretien_ouvre_une_dependance_possible(client):
    client.importer("presse.txt", "L01 — Un sac rouge a été retrouvé sur le quai.")
    f = entretien(client)["code"]
    client.op("M13.2", {}, f)
    client.op("M13.3", {"details": ["sac rouge"], "expositions": [{"nature": "publication", "description": "article lu la veille", "ref": "S001@1:L01", "statut": "possible", "date": "2001-03-09"}]}, f)
    g = client.op("M08.1", {"information": "Le sac rouge", "maillons": [{"passage": "S001@1:L01", "premiere_observation": True}, {"passage": "S002@1:L02", "premiere_observation": True}]})["code"]
    client.op("M08.2", {}, g)
    r = client.op("M08.4", {}, g)
    p = section(r, 4)["paires"][0]
    assert p["statut"] == "possible" and p["expositions"][0]["entretien"] == "ENTR01"
    client.op("M08.4", {"dependances": [{"g1": "G01", "g2": "G02", "statut": "independante", "preuve": "S001@1:L01"}]}, g, statut=422)
