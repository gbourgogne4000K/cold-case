"""Recherche plein texte, expression exacte, filtres, suggestions, et étanchéité des pièces non accessibles."""
import pytest


def s(c, q, **kw):
    return c.get("/search", params={"q": q, **kw})


def test_accents_expression_et_filtres(client):
    client.importer("a.txt", "La grève du phare a cessé.\nL’horloge du cœur de ville retarde.\nLe phare du port est éteint.", producteur="Capitainerie", droit="public")
    client.importer("b.txt", "Une greve de sable devant le phare.\nDu port au phare.", date_document="1999-05")
    r = s(client, "greve")
    assert r["total"] == 2 and r["par_source"] == {"S001": 1, "S002": 1}
    assert [x["ref"] for x in s(client, "grève", accents=True)["resultats"]] == ["S001@1:l1"]
    assert s(client, "horloge")["total"] == 1 and s(client, "l'horloge")["total"] == 1
    c = s(client, "coeur")["resultats"][0]
    a, b = c["concordances"][0]
    assert c["texte"][a:b] == "cœur"
    assert s(client, "phare port")["total"] == 2
    exact = s(client, "phare du port", exact=True)
    assert [x["ref"] for x in exact["resultats"]] == ["S001@1:l3"] and [v["repere"] for v in exact["resultats"][0]["voisins"]] == ["l2"]
    assert s(client, "phar", exact=True)["total"] == 0
    assert s(client, "sable", variante=["éteint"])["total"] == 2
    assert s(client, "phare", source="S002")["total"] == 2 and s(client, "phare", droit="public")["total"] == 2
    assert s(client, "phare", producteur="capitain")["total"] == 2 and s(client, "phare", date="1999")["total"] == 2
    assert s(client, "phare", type="page")["total"] == 0 and s(client, "phare", support="texte")["total"] == 4
    p = s(client, "phare", limite=1)
    assert p["suite"] == 1 and len(p["resultats"]) == 1 and p["perimetre"]["unites_indexees"] == 5


def test_suggestions_a_part_et_resultat_vide_situe(client):
    client.importer("a.txt", "Le manutentionnaire a fermé le hangar.")
    r = s(client, "manutentionaire")
    assert r["total"] == 0 and r["resultats"] == []
    assert r["suggestions"][0]["statut"] == "suggestion" and r["suggestions"][0]["termes_proches"] == ["manutentionnaire"]
    r = s(client, "zibeline")
    assert r["suggestions"] == [] and "ne dit rien des documents absents" in r["perimetre"]["phrase"] and "1 pièce" in r["perimetre"]["phrase"]
    client.get("/search", statut=422, params={"q": " ?! "})


def test_motif_de_recherche_reste_du_texte(client):
    client.importer("a.txt", "Coût (estimé) : 100% + 1 a.b\nCout estime axb")
    assert s(client, "a.b", exact=True)["total"] == 1
    assert s(client, "(estimé)", exact=True, accents=True)["total"] == 1
    assert s(client, "'; drop table unites; --")["total"] == 0 and s(client, "estimé")["total"] == 2


@pytest.mark.transversal("Q05", "Q06")
def test_pieces_cachees_absentes_jusque_dans_les_compteurs(client, compte):
    client.importer("a.txt", "Le phare")
    ref = s(client, "phare", flou=True)
    client.importer("r.txt", "Le phare MARQUEUR réservé", reserver=True, titre="phare secret")
    client.importer("q.pdf", b"%PDF-1.4 phare MARQUEUR")
    assert s(client, "phare", flou=True) == ref
    autre = compte()
    client.envoyer("PUT", "/members", {"login": autre.login, "role": "analyste"})
    autre.case = client.case
    client.importer("n.txt", "phare restreint MARQUEUR")
    client.post("/sources/S004/droits", {"restreinte_a": [client.login], "motif": "secret professionnel"})
    assert s(autre, "phare", flou=True) == ref and s(client, "phare")["total"] == 2
    for cache in ("S002", "S003", "S004", "S099"):
        r = autre.get("/search", statut=404, params={"q": "phare", "source": cache})
        assert r["erreur"]["message"] == f"Pièce {cache} introuvable ou non accessible."
        autre.get("/coverage", statut=404, params={"source": cache})
    assert "MARQUEUR" not in str(s(autre, "marqueur", flou=True)["resultats"]) and s(autre, "marqueur", flou=True)["suggestions"] == []
    assert [p["source"] for p in autre.get("/coverage")["pieces"]] == ["S001"]
    etranger = compte()
    etranger.case = client.case
    etranger.get("/search", statut=404, params={"q": "phare"})


@pytest.mark.transversal("Q14")
def test_retrait_masque_la_piece_et_signale_le_reste(client, compte):
    client.importer("a.txt", "Le phare est vu")
    client.importer("b.txt", "Le phare est noté")
    f = client.op("M09.1", {"citation": "S002@1:l1"})["code"]
    lecteur = compte()
    client.envoyer("PUT", "/members", {"login": lecteur.login, "role": "analyste"})
    lecteur.case = client.case
    lecteur.post("/sources/S002/retrait", {"motif": "droits refusés"}, statut=403)
    r = client.post("/sources/S002/retrait", {"motif": "droits refusés"})
    assert r["masques"] == [f] and r["decision"].startswith("J")
    assert s(client, "phare")["total"] == 1 and s(client, "phare")["perimetre"]["pieces"] == 1
    client.get("/citation", statut=404, params={"ref": "S002@1:l1"})
    client.get("/sources/S002/original", statut=404)
    client.get(f"/fiches/{f}", statut=404)
    client.post("/sources/S002/retrait", {"motif": "droits refusés"}, statut=409)
    assert client.get("/hors-circuit")["pieces"][0]["motif"] == "droits refusés"
    lecteur.get("/hors-circuit", statut=403)
    client.post("/sources/S002/retablissement", {"motif": "accord reçu"})
    x = client.get(f"/fiches/{f}")
    assert x["a_reexaminer"] and s(client, "phare")["total"] == 2
    motifs = [d["motif"] for d in client.get("/revisions")["decisions"] if d["objet"] == "S002"]
    assert motifs[:2] == ["accord reçu", "droits refusés"]


def test_changement_de_droits_decision_et_garde_fous(client, compte):
    client.importer("a.txt", "texte")
    client.op("M09.1", {"citation": "S001@1:l1"})
    client.post("/sources/S001/droits", {"transmissible": True, "motif": "essai"}, statut=422)
    r = client.post("/sources/S001/droits", {"droit": "autorise", "transmissible": True, "motif": "accord écrit"})
    assert r["impacts"] == ["M09-01"]
    j = client.get(f"/objects/{r['decision']}")["donnees"]
    assert j["avant"] == {"droit": "indetermine", "transmissible": False} and j["apres"]["droit"] == "autorise"
    b = compte()
    client.envoyer("PUT", "/members", {"login": b.login, "role": "analyste"})
    client.post("/sources/S001/droits", {"restreinte_a": [b.login], "motif": "essai"}, statut=422)
    client.post("/sources/S001/droits", {"restreinte_a": ["inconnu"], "motif": "essai"}, statut=422)
    client.post("/sources/S001/droits", {"motif": "essai"}, statut=422)
    client.post("/sources/S001/droits", {"restreinte_a": [client.login], "motif": "nominatif"})
    b.case = client.case
    assert b.get("/sources")["sources"] == [] and b.get("/modules/M09")["fiches"] == []
    client.post("/sources/S001/droits", {"restreinte_a": None, "motif": "ouvert à tous"})
    assert len(b.get("/sources")["sources"]) == 1
