"""Union des plages, zones illisibles, total attendu, et contrôle d'un extrait tronqué."""
import pytest

from . import fabrique as fab


def declarer(c, etat, a, b, statut=201, **kw):
    return c.post("/coverage", {"source": "S001", "unite": "page", "etat": etat, "debut": a, "fin": b, **kw}, statut=statut)


def bilan(c):
    return c.get("/coverage", params={"source": "S001"})["pieces"][0]["bilans"][0]


@pytest.mark.transversal("Q13")
def test_cent_pages_trois_plages_et_pages_illisibles(client):
    gris = fab.image("z", taille=(40, 30), corps=10)
    client.importer("cent.pdf", fab.pdf([gris if n in (12, 57, 58) else f"Page de texte {n}" for n in range(1, 101)]))
    b = bilan(client)
    assert b["comptes"]["recu"] == 100 and b["comptes"]["indexe"] == 97 and b["illisibles"] == [[12, 12], [57, 58]] and b["pourcentage_examine"] is None
    declarer(client, "attendu", 1, 100, statut=422)
    declarer(client, "attendu", 1, 100, note="bordereau de transmission")
    r = declarer(client, "examine", 1, 40)
    assert r["exclues"] == [[12, 12]] and r["retenues"] == [[1, 11], [13, 40]]
    assert declarer(client, "examine", 30, 60)["nouvelles"] == 18
    b = declarer(client, "examine", 50, 90)["bilan"]
    assert b["examine_lisible"] == 87 and b["restants"] == [[12, 12], [57, 58], [91, 100]] and b["pourcentage_examine"] == "87"
    assert b["relues"] == [[30, 40], [50, 56], [59, 60]] and b["reprise"]["repere"] == "p12"
    b = declarer(client, "examine", 91, 100)["bilan"]
    assert b["pourcentage_examine"] == "97"   # jamais 100 % par plage large
    declarer(client, "examine", 57, 58, statut=422)
    b = declarer(client, "examine", 57, 58, note="photo floue, contrôlée sur l'original papier")["bilan"]
    assert b["pourcentage_examine"] == "97" and b["illisibles_controles"] == [[57, 58]] and b["restants"] == [[12, 12]]


def test_declarations_refusees_et_incoherences(client):
    client.importer("dix.pdf", fab.pdf([f"p {n} texte" for n in range(10)]))
    for a, b in ((5, 2), (1, 11), (11, 12)):
        declarer(client, "examine", a, b, statut=422)
    declarer(client, "recu", 1, 2, statut=422)
    client.post("/coverage", {"source": "S001", "unite": "ligne", "etat": "examine", "debut": 1, "fin": 1}, statut=422)
    declarer(client, "attendu", 1, 12, note="sommaire")
    b = declarer(client, "verifie", 3, 4)["bilan"]
    assert {"etat": "verifie", "hors_de": "examine", "plages": [[3, 4]]} in b["incoherences"] and b["manquants"] == [[11, 12]]
    cle = "meme-cle"
    un = client.post("/coverage", {"source": "S001", "unite": "page", "etat": "examine", "debut": 1, "fin": 2}, cle=cle)
    assert client.post("/coverage", {"source": "S001", "unite": "page", "etat": "examine", "debut": 1, "fin": 2}, cle=cle) == un
    assert len([x for x in bilan(client)["controles"] if x["etat"] == "examine"]) == 1


@pytest.mark.transversal("Q08")
def test_citation_absente_negation_retiree_ou_tronquee(client):
    client.importer("t.txt", "L01 — Je n’ai pas reconnu la personne. Il pleuvait.\nL02 — La porte était fermée.")
    client.post("/sources/S001/spans", {"ref": "S001@1:L09"}, statut=422)
    client.post("/sources/S001/spans", {"ref": "S001@1:L01", "texte": "J’ai reconnu la personne"}, statut=422)
    c = client.post("/citation/controle", {"ref": "S001@1:L01", "texte": "reconnu la personne"})
    assert len(c["alertes"]) == 1 and "négation" in c["alertes"][0] and "Je n’ai pas reconnu la personne" in c["alertes"][0]
    a = len("Je n’ai pas ")
    assert client.post("/citation/controle", {"ref": f"S001@1:L01[{a}:{a + 19}]"})["alertes"]
    for bon in ({"ref": "S001@1:L01"}, {"ref": "S001@1:L01", "texte": "Il pleuvait"}, {"ref": "S001@1:L02", "texte": "porte était fermée"}):
        assert client.post("/citation/controle", bon)["alertes"] == []
