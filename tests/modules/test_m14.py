import pytest

from tests.documents.outils_recits import section


def entr(c, texte, date, personne="W", langue="fr"):
    s = c.importer(f"{personne}{date}.txt", texte)["source"]
    f = c.op("M13.1", {"source": s, "date": date, "participants": [{"code": personne, "role": "entendu"}], "langue": langue})["code"]
    c.op("M13.2", {}, f)
    return c.get("/interviews")["elements"][-1]["code"]


def deux(c, un="L01 — Q : À quelle heure êtes-vous parti ?\nL02 — R : À 19 h.\nL03 — Q : Par quelle porte ?\nL04 — R : Non, pardon, c'était à 20 h.",
         deux="L01 — Q : À quelle heure êtes-vous parti ?\nL02 — R : À 20 h."):
    entr(c, un, "2001-03-01"), entr(c, deux, "2001-04-01")
    return c.op("M14.1", {"personne": "W", "themes": [{"theme": "départ", "question": "À quelle heure est-il parti ?",
                                                      "cellules": [{"entretien": "ENTR01", "reponse": "S001@1:L02"}, {"entretien": "ENTR02", "reponse": "S002@1:L02"}]}]})["code"]


@pytest.mark.recette("M14")
@pytest.mark.couvre("M14.1", "M14.3", "M14.4")
def test_heure_rectifiee_dans_la_meme_audition(client):
    f = deux(client)
    g = section(client.get(f"/fiches/{f}"), 1)
    assert [x["code"] for x in g["entretiens"]] == ["ENTR01", "ENTR02"] and g["themes"][0]["cellules"][0]["question"]["ref"] == "S001@1:L01"
    s3 = section(client.op("M14.3", {}, f), 3)["themes"][0]
    assert [x["valeur"] for x in s3["suite"]] == ["19 h 00", "20 h 00"] and s3["ecarts_a_verifier"] == ["ENTR02"]
    r = client.op("M14.4", {}, f)
    assert r["etat_operation"] == "partielle" and [c["ref"] for c in section(r, 4)["candidats"]] == ["S001@1:L04"]
    client.op("M14.4", {"corrections": [{"theme": "départ", "entretien": "ENTR01", "passage": "S001@1:L04", "valeur": "20 h"}]}, f)
    lu = client.get(f"/fiches/{f}")
    s4 = section(lu, 4)
    assert s4["ecarts_persistants"] == [] and s4["candidats"] == [] and lu["sections"]["4"]["etat"] == "realisee"
    un, dx = s4["themes"][0]["suite"]
    assert (un["rectification"]["avant"], un["rectification"]["apres"], dx["evolution"]) == ("19 h 00", "20 h", "stabilite")
    # Les trois extraits restent accessibles.
    assert {un["rectification"]["premiere_formulation"], un["rectification"]["passage"]["ref"], dx["ref"]} == {"S001@1:L02", "S001@1:L04", "S002@1:L02"}
    assert lu["vues"][0]["cellules"][0][0]["texte"] == "19 h 00, rectifié en 20 h" and client.get("/discrepancies")["total"] == 0


@pytest.mark.limite("M14.1", "M14.4")
def test_grille_et_corrections_refusees(client):
    client.op("M14.1", {"personne": "W", "themes": [{"theme": "départ", "question": "Quand ?", "cellules": [{"entretien": "ENTR01"}]}]}, statut=409)
    f = deux(client)
    entr(client, "L01 — R : Rien.", "2001-05-01", personne="V")
    t = {"theme": "départ", "question": "À quelle heure ?", "cellules": [{"entretien": "ENTR01", "reponse": "S002@1:L02"}]}
    client.op("M14.1", {"personne": "W", "themes": [t]}, statut=422)
    client.op("M14.1", {"personne": "W", "entretiens": ["ENTR01", "ENTR03"], "themes": [t]}, statut=422)
    k = {"theme": "départ", "entretien": "ENTR01", "passage": "S001@1:L04", "valeur": "20 h"}
    client.op("M14.4", {"corrections": [k]}, f, statut=409)
    client.op("M14.3", {}, f)
    for kw in ({"passage": "S002@1:L02"}, {"passage": "S001@1:L01"}, {"valeur": "21 h"}, {"theme": "arrivée"}):
        client.op("M14.4", {"corrections": [{**k, **kw}]}, f, statut=422)
    # Sans correction, le candidat écarté laisse l'écart ouvert.
    s = section(client.op("M14.4", {"ecartees": ["S001@1:L04"]}, f), 4)
    assert s["ecarts_persistants"][0]["evolution"] == "variation"


@pytest.mark.couvre("M14.2")
@pytest.mark.limite("M14.2")
def test_formulations_et_nuances(client):
    f = deux(client, deux="L01 — Q : À quelle heure êtes-vous parti ?\nL02 — R : Je crois que c'était vers 20 h.")
    client.op("M14.2", {"themes": ["inconnu"]}, f, statut=422)
    a, b = section(client.op("M14.2", {}, f), 2)["themes"][0]["versions"]
    assert a["premiere"] and a["texte"] == "R : À 19 h." and {n["nature"] for n in b["nuances"]} == {"doute", "approximation"}
    assert "À 19 h." in a["texte"] and any("crois" in x for x in b["ajoute"]) and b["question"]["ref"] == "S002@1:L01"


@pytest.mark.couvre("M14.3")
@pytest.mark.limite("M14.3")
def test_omission_non_demande_et_dementi_sont_distincts(client):
    entr(client, "L01 — Q : Portait-il un sac ?\nL02 — R : Il portait un sac rouge.", "2001-01-01")
    entr(client, "L01 — Q : Où étiez-vous ?\nL02 — R : Au port.", "2001-02-01")
    entr(client, "L01 — Q : Portait-il un sac ?\nL02 — R : J'étais fatigué.", "2001-03-01")
    entr(client, "L01 — Q : Portait-il un sac ?\nL02 — R : Il ne portait pas de sac rouge.\nL03 — R : Je ne sais plus pour la couleur", "2001-04-01")
    c = [{"entretien": "ENTR01", "reponse": "S001@1:L02"}, {"entretien": "ENTR03", "question": "S003@1:L01"}, {"entretien": "ENTR04", "reponse": "S004@1:L02"}]
    f = client.op("M14.1", {"personne": "W", "themes": [{"theme": "sac", "question": "Portait-il un sac ?", "cellules": c}]})["code"]
    r = client.op("M14.3", {}, f)
    assert r["etat_operation"] == "partielle"
    v = [{"theme": "sac", "entretien": "ENTR01", "valeur": "sac rouge"}, {"theme": "sac", "entretien": "ENTR04", "valeur": "sac rouge", "polarite": "negative"}]
    client.op("M14.3", {"valeurs": [{**v[0], "valeur": "sac bleu"}]}, f, statut=422)
    client.op("M14.3", {"valeurs": [{**v[0], "entretien": "ENTR02"}]}, f, statut=422)
    t = section(client.op("M14.3", {"valeurs": v}, f), 3)["themes"][0]
    assert [x["evolution"] for x in t["suite"]] == ["premiere_mention", "non_demande", "omission", "dementi"]
    assert t["disparitions"] == ["ENTR03"] and t["ecarts_a_verifier"] == ["ENTR04"]


@pytest.mark.couvre("M14.5")
@pytest.mark.limite("M14.5")
def test_exposition_entre_deux_entretiens(client):
    f = deux(client, un="L01 — Q : À quelle heure êtes-vous parti ?\nL02 — R : À 19 h.")
    client.importer("journal.txt", "Départ à 20 h", date_document="2001-03-15")
    entr(client, "L01 — R : Il est parti à 20 h.", "2001-03-20", personne="V")
    client.op("M14.5", {}, f, statut=409)
    client.op("M14.3", {}, f)
    client.op("M14.4", {}, f)
    r = client.op("M14.5", {}, f)
    s = section(r, 5)
    assert r["etat_operation"] == "partielle" and s["intervalles"][0]["pieces_de_la_periode"] == ["S003"] and s["intervalles"][0]["entretiens_d_autres_personnes"] == ["ENTR03"]
    x = {"theme": "départ", "resultat": "n_explique_pas", "constat": "même départ évoqué"}
    client.op("M14.5", {"essais": [{**x, "test": "instant", "resultat": "explique"}]}, f, statut=422)
    r = client.op("M14.5", {"essais": [{**x, "test": t} for t in ("referent", "instant", "traduction", "contexte")]}, f)
    assert r["etat_operation"] == "realisee" and section(r, 5)["ecarts"] == {"départ": "écart ouvert"}
