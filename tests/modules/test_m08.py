import pytest

from tests.documents.outils_recits import assertion, section


def chaine(c, maillons, info="Un manteau bleu sur la passerelle", fiche=None):
    return c.op("M08.1", {"information": info, "maillons": maillons}, fiche)


@pytest.mark.recette("M08")
@pytest.mark.couvre("M08.1", "M08.2", "M08.5")
def test_reprise_exclusive_une_seule_origine(brumes):
    a3 = assertion(brumes, "S003@1:L01", "Un manteau bleu traverse la passerelle")
    a4 = assertion(brumes, "S004@1:L01", "Un manteau bleu a été aperçu sur la passerelle", nature="propos_rapporte")
    a2 = assertion(brumes, "S002@1:L01", "Une silhouette en manteau gris à l'image franchit B", nature="observation")
    r = chaine(brumes, [{"passage": "S004@1:L01", "reprend": ["S003@1:L01"], "lien": "certain", "justification": "S004@1:L02"}, {"passage": "S003@1:L01", "premiere_observation": True}])
    f, s = r["code"], section(r, 1)
    assert s["chaines"]["S004@1:L01"] == ["S004@1:L01", "S003@1:L01"] and list(s["racines"]) == ["S003@1:L01"] and r["etat_operation"] == "realisee"
    g = section(brumes.op("M08.2", {"familles": [{"racine": "S003@1:L01", "description": "Déclaration de W"}]}, f), 2)
    assert g["origines"] == 1 and g["familles"][0]["famille"] == "G01" and g["familles"][0]["assertions"] == [a3, a4]
    autre = chaine(brumes, [{"passage": "S002@1:L01", "premiere_observation": True}], info="Silhouette à l'image")["code"]
    brumes.op("M08.2", {}, autre)
    brumes.op("M08.5", {"points": [{"point": "Couleur du manteau", "assertions": [a3, a4]}, {"point": "Passage en B", "assertions": [a2, a3]}], "retirer": ["G01"]}, f)
    p = section(brumes.get(f"/fiches/{f}"), 5)["points"]
    assert p["Couleur du manteau"]["avant"]["origines"] == 1 and p["Couleur du manteau"]["retraits"][0]["tombees"] == [a3, a4]
    assert p["Passage en B"]["avant"]["origines"] == 2 and p["Passage en B"]["retraits"][0]["apres"]["assertions"] == [a2]


@pytest.mark.limite("M08.1", "M08.2")
def test_cycle_sans_racine_ne_fonde_aucune_famille(client):
    for n in range(1, 4):
        client.importer(f"{n}.txt", f"L01 — On raconte la même chose, récit {n}")
    cercle = [{"passage": "S001@1:L01", "reprend": ["S002@1:L01"]}, {"passage": "S002@1:L01", "reprend": ["S001@1:L01"]}]
    r = chaine(client, cercle)
    assert r["etat_operation"] == "partielle" and section(r, 1)["cycles_sans_racine"] == [["S001@1:L01", "S002@1:L01"]] and section(r, 1)["racines"] == {}
    client.op("M08.2", {}, r["code"], statut=409)
    client.op("M08.1", {"information": "abc", "maillons": [{"passage": "S001@1:L01", "reprend": ["S002@1:L01"], "lien": "certain"}]}, statut=422)
    client.op("M08.1", {"information": "abc", "maillons": [{"passage": "S001@1:L01", "reprend": ["S002@1:L01"], "premiere_observation": True}]}, statut=422)
    # Le même cercle avec une issue a une origine ; sans première observation, la chaîne reste rompue.
    r = chaine(client, [cercle[0], {"passage": "S002@1:L01", "reprend": ["S001@1:L01", "S003@1:L01"]}])
    assert section(r, 1)["cycles_sans_racine"] == [] and section(r, 1)["ruptures"] == ["S003@1:L01"] and r["etat_operation"] == "partielle"
    g = section(client.op("M08.2", {}, r["code"]), 2)["familles"]
    assert len(g) == 1 and g[0]["certitude"] == "possible" and g[0]["membres_possibles"] == ["S001@1:L01", "S002@1:L01"]
    client.op("M08.2", {"familles": [{"racine": "S001@1:L01", "description": "abc"}]}, r["code"], statut=422)
    # Recommencer ne duplique pas la famille.
    client.op("M08.2", {}, r["code"])
    assert client.get("/families")["total"] == 1


@pytest.mark.transversal("Q09")
@pytest.mark.limite("M08.5")
def test_une_audition_dix_reprises_et_retrait_de_l_origine(client):
    client.importer("audition.txt", "L01 — J'ai vu une barque quitter le quai.")
    client.importer("camera.txt", "L01 — La caméra montre une barque au large.")
    for n in range(10):
        client.importer(f"reprise{n}.txt", f"L01 — Selon l'audition, une barque a quitté le quai. Journal {n}.")
    origine = assertion(client, "S001@1:L01", "Une barque quitte le quai")
    camera = assertion(client, "S002@1:L01", "Une barque est au large", nature="observation")
    reprises = [assertion(client, f"S{n:03d}@1:L01", f"Une barque a quitté le quai, reprise {n}", nature="propos_rapporte") for n in range(3, 13)]
    m = [{"passage": f"S{n:03d}@1:L01", "reprend": ["S001@1:L01"], "lien": "certain", "justification": f"S{n:03d}@1:L01"} for n in range(3, 13)]
    f = chaine(client, [{"passage": "S001@1:L01", "premiere_observation": True}, *m], info="Départ d'une barque")["code"]
    client.op("M08.2", {}, f)
    r = client.op("M08.5", {"points": [{"point": "Une barque en mer", "assertions": [origine, camera, *reprises]}]}, f)
    x = section(r, 5)["points"]["Une barque en mer"]
    assert x["avant"]["origines"] == 1 and len(x["avant"]["assertions"]) == 12 and x["dominantes"] == [["G01"]]
    assert x["retraits"][0]["apres"]["assertions"] == [camera] and sorted(x["retraits"][0]["tombees"]) == sorted([origine, *reprises])
    # La caméra n'a pas de famille : elle reste, mais son origine est dite inconnue.
    assert r["etat_operation"] == "partielle" and x["avant"]["sans_famille"] == [camera] and x["retraits"][0]["apres"]["origines"] == 0
    client.op("M08.5", {"points": [{"point": "abc", "assertions": ["A099"]}]}, f, statut=404)
    # Retrait réel de la pièce d'origine : ses reprises rattachées à la même famille sont touchées, la caméra reste intacte.
    client.post("/sources/S001/retrait", {"motif": "droits retirés"})
    visibles = {a["code"]: a for a in client.get("/assertions")["elements"]}
    assert camera in visibles and not visibles[camera]["a_reexaminer"] and origine not in visibles
    assert all(a not in visibles or visibles[a]["a_reexaminer"] for a in reprises)


@pytest.mark.couvre("M08.3")
@pytest.mark.limite("M08.3")
def test_deux_prises_ou_deux_recadrages(client):
    from tests.documents import fabrique as fab
    client.importer("a.png", fab.image("cliché", taille=(800, 600)))
    client.importer("b.png", fab.image("cli", taille=(300, 200)), parent="S001")
    client.importer("c.png", fab.image("autre angle", taille=(800, 500)))
    f = chaine(client, [{"passage": f"S00{n}@1:img1", "premiere_observation": True} for n in (1, 2, 3)], info="La scène")["code"]
    client.op("M08.3", {"paires": [{"a": "S001@1:img1", "b": "S003@1:img1", "relation": "deux_prises", "indice": "angles"}]}, f, statut=409)
    client.op("M08.2", {}, f)
    p = {"a": "S001@1:img1", "b": "S002@1:img1", "indice": "même grain"}
    client.op("M08.3", {"paires": [{**p, "relation": "deux_prises"}]}, f, statut=422)
    r = client.op("M08.3", {"paires": [{**p, "relation": "recadrage"}, {"a": "S001@1:img1", "b": "S003@1:img1", "relation": "deux_prises", "indice": "angle et instant différents"}]}, f)
    s = section(r, 3)
    assert [x["origine"] for x in s["paires"]] == ["commune", "distincte"] and s["familles_a_revoir"] == ["G01 et G02"] and r["etat_operation"] == "partielle"


@pytest.mark.couvre("M08.4")
@pytest.mark.limite("M08.4")
def test_independance_inconnue_par_defaut(client):
    client.importer("a.txt", "L01 — La grille était ouverte.\nL02 — Je n'avais lu aucun journal.")
    client.importer("b.txt", "L01 — La grille était ouverte, dit la caméra.")
    f = chaine(client, [{"passage": "S001@1:L01", "premiere_observation": True}, {"passage": "S002@1:L01", "premiere_observation": True}], info="La grille")["code"]
    client.op("M08.4", {}, f, statut=409)
    client.op("M08.2", {}, f)
    r = client.op("M08.4", {}, f)
    assert r["etat_operation"] == "partielle" and section(r, 4)["paires"][0]["statut"] == "inconnue"
    d = {"g1": "G01", "g2": "G02", "statut": "independante"}
    client.op("M08.4", {"dependances": [d]}, f, statut=422)
    r = client.op("M08.4", {"dependances": [{**d, "preuve": "S001@1:L02"}]}, f)
    assert r["etat_operation"] == "realisee" and section(r, 4)["paires"][0]["preuve"]["ref"] == "S001@1:L02"
