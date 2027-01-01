import pytest

Q = {"question": "Le courrier trouvé le 4 mai a-t-il été déposé avant midi ?", "evenement": "dépôt d'un courrier", "periode": "4 mai", "precision": "à l'heure"}


@pytest.fixture
def fiche(client):
    client.importer("constat.txt", "L01 — Le gardien a vu déposer l'enveloppe à 11 h 20.\nL02 — L'enveloppe contient une lettre non datée.")
    return client.op("M01.1", Q)["code"]


def _actes(c, f):
    return c.op("M01.2", {"actes": [{"id": "redaction", "libelle": "Rédaction du courrier"},
                                    {"id": "depot", "libelle": "Dépôt du courrier", "parent": "redaction", "connus": {"temps": "S001@1:L01"}}]}, f)


@pytest.mark.recette("M01")
@pytest.mark.couvre("M01.1", "M01.2", "M01.4")
def test_redaction_et_depot_separes(client, fiche):
    _actes(client, fiche)
    client.op("M01.4", {"roles": [{"acte": "redaction", "role": "auteur_ecrit"}, {"acte": "depot", "role": "deposant"}]}, fiche)
    s = client.get(f"/fiches/{fiche}")["sections"]
    assert s["1"]["sortie"]["premisses_contestees"] == [] and s["1"]["etat"] == "realisee"
    q = {a["id"]: {x["dimension"]: x for x in a["questions"]} for a in s["2"]["sortie"]["actes"]}
    assert q["depot"]["temps"]["statut"] == "etabli" and "11 h 20" in q["depot"]["temps"]["reponse"]
    assert q["redaction"]["temps"]["statut"] == "indetermine" and q["redaction"]["temps"]["motif"]
    assert q["redaction"]["attribution"]["statut"] == "indetermine"
    r = s["4"]["sortie"]
    assert {x["statut"] for x in r["roles"]} == {"inconnu"} and r["nombre_de_personnes"] == "indéterminé"


@pytest.mark.limite("M01.1")
def test_premisse_et_nom(client):
    r = client.op("M01.1", {**Q, "question": "Qui est le meurtrier du quai ce soir-là ?"})
    assert r["etat_operation"] == "partielle" and "personne en cause" in r["sections"]["1"]["sortie"]["libelle_neutre"]
    client.op("M01.1", {**Q, "question": "Dupont a-t-il déposé le courrier ?", "noms": ["Dupont"]}, statut=422)
    client.op("M01.1", {**Q, "question": "Le dépôt a-t-il eu lieu ? Par qui a-t-il été fait ?"}, statut=422)


@pytest.mark.limite("M01.2")
def test_boucle_d_actes(client, fiche):
    r = client.op("M01.2", {"actes": [{"id": "aa", "libelle": "Acte un", "parent": "bb"}, {"id": "bb", "libelle": "Acte deux", "parent": "aa"}]}, fiche, statut=422)
    assert "boucle" in r["erreur"]["message"]


@pytest.mark.couvre("M01.3", "M01.5")
@pytest.mark.limite("M01.3", "M01.5", "M01.4")
def test_alternatives_et_conclusions(client, fiche):
    client.op("M01.3", {"alternatives": [{"acte": "depot", "pas_eu_lieu": "a b", "mal_date": "c d", "ordinaire": "e f"}]}, fiche, statut=409)
    _actes(client, fiche)
    un = {"acte": "depot", "pas_eu_lieu": "Aucune trace au registre", "mal_date": "Le registre décale d'un jour", "ordinaire": "Courrier remis par le service habituel"}
    r = client.op("M01.3", {"alternatives": [un]}, fiche)
    assert r["etat_operation"] == "partielle" and r["sections"]["3"]["motif"] == "Actes sans autre lecture : redaction" and r["sections"]["3"]["sortie"]["alternatives"] == [un]
    deux = {**un, "acte": "redaction", "ordinaire": "Brouillon ancien"}
    assert client.op("M01.3", {"alternatives": [un, deux]}, fiche)["etat_operation"] == "realisee"
    client.op("M01.3", {"alternatives": [{**un, "mal_date": un["ordinaire"]}]}, fiche, statut=422)
    client.op("M01.4", {"roles": [{"acte": "depot", "role": "deposant", "titulaire": "ENT01"}]}, fiche, statut=422)
    fin = {"si_mal_posee": "L'enveloppe n'a pas été déposée", "si_indetermine": "Registre illisible"}
    client.op("M01.5", {"reponses": [{"libelle": "Avant midi", "piece_minimale": "registre"}], **fin}, fiche, statut=422)
    r = client.op("M01.5", {"reponses": [{"libelle": "Avant midi", "piece_minimale": "registre"}, {"libelle": "Après midi", "piece_minimale": "vidéo"}], **fin}, fiche)
    assert [x["type"] for x in r["sections"]["5"]["sortie"]["reponses"]] == ["reponse", "reponse", "mal_posee", "indetermine"]
