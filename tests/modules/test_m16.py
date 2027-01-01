import pytest

from tests.documents.outils_recits import assertion, section

TOUS = ("entite", "objet", "etat", "instant", "unites", "sens")


def oui(**kw):
    return [{"critere": k, "verdict": kw.get(k, "oui"), "motif": "confirmé sur pièces"} for k in TOUS]


def paire(c, un, deux, enonces=("La porte est ouverte", "La porte est fermée"), polarites=("affirmative", "negative"), attrs=({}, {})):
    c.importer("a.txt", f"L01 — {un}")
    c.importer("b.txt", f"L01 — {deux}")
    return [assertion(c, f"S00{i + 1}@1:L01", enonces[i], polarite=polarites[i], locuteur=f"T{i + 1}", **attrs[i]) for i in (0, 1)]


def classer(c, f, categorie, statut=200):
    return c.op("M16.2", {"categorie": categorie, "motif": "Les deux états ne coexistent pas au même instant", "autre_explication": "deux portes différentes"}, f, statut=statut)


@pytest.mark.recette("M16")
@pytest.mark.couvre("M16.1", "M16.2", "M16.3")
@pytest.mark.limite("M16.2", "M16.3")
def test_ne_pas_avoir_vu_n_est_pas_nier(client):
    a, b = paire(client, "Je n'ai pas vu la porte ouverte.", "Elle était ouverte.", ("Le témoin n'a pas vu la porte ouverte", "La porte était ouverte"), ("negative", "affirmative"))
    r = client.op("M16.1", {"a1": a, "a2": b, "criteres": oui()})
    f = r["code"]
    assert section(r, 1)["cotes"][0]["perception_negative"] and r["etat_operation"] == "realisee"
    err = classer(client, f, "contradiction_stricte", 422)["erreur"]
    assert "ne pas percevoir un fait ne le nie pas" in err["message"] and err["details"]["proposee"] == "divergence"
    r = classer(client, f, "divergence")
    assert section(r, 2)["ecart"] == "D01" and client.get("/discrepancies")["elements"][0]["donnees"]["categorie"] == "divergence"
    p = {"proposition_1": "La porte du hangar est ouverte", "proposition_2": "La porte du hangar est fermée", "objet": "porte du hangar", "instant": "21 h 07"}
    client.op("M16.3", p, f, statut=422)
    # Deux états opposés du même objet au même instant documenté.
    client.importer("c.txt", "L01 — À 21 h 07, la porte du hangar était ouverte.")
    client.importer("d.txt", "L01 — À 21 h 07, la porte du hangar n'était pas ouverte.")
    t = {"temps": "21 h 07", "objet": "porte du hangar"}
    c, d = assertion(client, "S003@1:L01", "La porte du hangar est ouverte", **t), assertion(client, "S004@1:L01", "La porte du hangar n'est pas ouverte", polarite="negative", **t)
    f = client.op("M16.1", {"a1": c, "a2": d, "criteres": oui()})["code"]
    s = section(classer(client, f, "contradiction_stricte"), 2)
    assert s["proposee"] == "contradiction_stricte" and s["ecart"] == "D02"
    client.op("M16.3", {**p, "proposition_2": "La porte du hangar est fermée, T1 se trompe"}, f, statut=422)
    client.op("M16.3", p, f)
    s = section(client.get(f"/fiches/{f}"), 3)
    assert "Rien ici ne dit laquelle est fausse" in s["constat"] and [x["appui"] for x in s["propositions"]] == [c, d] and s["perimetre"]["instant"] == "21 h 07"


@pytest.mark.limite("M16.1", "M16.2")
def test_criteres_a_confirmer(client):
    a, b = paire(client, "À 21 h 07 la porte est ouverte.", "À 21 h 30 la porte n'est pas ouverte.", attrs=({"temps": "21h07"}, {"temps": "21 h 30"}))
    client.op("M16.1", {"a1": a, "a2": a}, statut=422)
    r = client.op("M16.1", {"a1": a, "a2": b, "criteres": [{"critere": "instant", "verdict": "oui"}]}, statut=422)
    assert "21h07" in r["erreur"]["message"]
    r = client.op("M16.1", {"a1": a, "a2": b})
    f = r["code"]
    assert r["etat_operation"] == "partielle" and {c["verdict"] for c in section(r, 1)["criteres"]} == {"inconnu"} and section(r, 1)["criteres"][3]["indice"] == "different"
    assert "critères inconnus" in classer(client, f, "contradiction_stricte", 422)["erreur"]["message"]
    client.op("M16.2", {"categorie": "divergence", "motif": "T2 est un menteur notoire", "autre_explication": "autre porte"}, f, statut=422)
    client.op("M16.1", {"a1": a, "a2": b, "criteres": oui(instant="non")}, f)
    assert classer(client, f, "contradiction_stricte", 422)["erreur"]["details"]["proposee"] == "non_comparable"
    classer(client, f, "non_comparable")
    # Le reclassement garde la classification initiale et la révision de D.
    s = section(classer(client, f, "apparence_resolue"), 2)
    assert s["initiale"] == "non_comparable" and [h["categorie"] for h in s["historique"]] == ["non_comparable", "apparence_resolue"]
    assert [x["donnees"]["categorie"] for x in client.get("/objects/D01/revisions")] == ["non_comparable", "apparence_resolue"] and client.get("/discrepancies")["total"] == 1
    g = client.op("M16.1", {"a1": b, "a2": a, "criteres": oui(instant="non")})["code"]
    classer(client, g, "non_comparable", 422)


@pytest.mark.couvre("M16.4", "M16.5")
@pytest.mark.limite("M16.4", "M16.5")
def test_explications_et_resolution(client):
    a, b = paire(client, "Vers 21 h 07, la porte était ouverte.", "À 21 h 07, la porte n'était pas ouverte.")
    f = client.op("M16.1", {"a1": a, "a2": b, "criteres": oui()})["code"]
    client.op("M16.4", {}, f, statut=409)
    classer(client, f, "contradiction_stricte")
    r = client.op("M16.4", {}, f)
    s = {x["explication"]: x for x in section(r, 4)["explications"]}
    assert r["etat_operation"] == "partielle" and len(s) == 6 and s["approximation"]["indices"] == [f"{a} : formulation approximative ou réservée"] and len(s["variation_d_horloge"]["indices"]) == 2
    x = {"resultat": "possible", "constat": "contrôle fait sur les pièces"}
    client.op("M16.4", {"essais": [{**x, "explication": "deformation_intentionnelle"}]}, f, statut=422)
    client.op("M16.4", {"essais": [{**x, "explication": "approximation", "resultat": "ecartee"}]}, f, statut=422)
    essais = [{**x, "explication": "approximation"}, *({**x, "explication": k, "resultat": "ecartee"} for k in ("erreur_de_compte_rendu", "meprise", "information_ulterieure", "deformation_intentionnelle")),
              {**x, "explication": "variation_d_horloge", "resultat": "possible"}]
    assert client.op("M16.4", {"essais": essais}, f)["etat_operation"] == "realisee"
    p = {"piece_attendue": "journal de l'alarme"}
    client.op("M16.5", p, f, statut=409)
    client.op("M16.5", {**p, "meilleure_concurrente": "meprise"}, f, statut=422)
    p["meilleure_concurrente"] = "approximation"
    r = client.op("M16.5", p, f)
    assert r["etat_operation"] == "partielle" and "Aucun test" in r["sections"]["5"]["motif"]
    client.op("M16.5", {**p, "impacts": [{"hypothese": "H01", "effet": "inconnu", "motif": "à étudier"}]}, f, statut=422)
    t = {"question": "À quelle heure l'alarme note-t-elle l'ouverture ?", "critere_lecture": "horodatage", "si_favorable": "instants distincts", "si_defavorable": "écart confirmé", "si_inexploitable": "écart ouvert"}
    r = client.op("M16.5", {**p, "nouveau_test": t}, f)
    assert r["etat_operation"] == "realisee" and section(r, 5)["test"] == "T01" and client.get("/tests")["elements"][0]["donnees"]["support_vise"] == "journal de l'alarme"
    d = client.get("/objects/D01")
    assert (d["donnees"]["test"], d["donnees"]["statut"], d["a_reexaminer"]) == ("T01", "ouvert", False)
    client.importer("c.txt", "L01 — L'alarme note l'ouverture à 21 h 09.")
    r = client.op("M16.5", {**p, "resolution": "S003@1:L01"}, f)
    assert section(r, 5)["statut"] == "resolu" and client.get("/discrepancies")["elements"][0]["donnees"]["statut"] == "resolu" and client.get("/tests")["total"] == 1
