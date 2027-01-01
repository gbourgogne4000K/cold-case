import pytest

from tests.modules.outils import objet


@pytest.fixture
def d(client):
    client.importer("t.txt", "L01 — Paul Morel tient le kiosque.\nL02 — Anne Morel habite le quai.\nL03 — Morel a signé le registre à 8 h.\nL04 — Elle est partie.\nL05 — La signature est celle du kiosquier.")
    client.f = client.op("M10.1", {"entites": [{"type": "personne", "libelle": "P1", "mentions": [{"citation": "S001@1:L01", "graphie": "Paul Morel"}]},
                                               {"type": "personne", "libelle": "P2", "mentions": [{"citation": "S001@1:L03", "graphie": "Morel"}]},
                                               {"type": "lieu", "libelle": "Quai", "mentions": [{"citation": "S001@1:L02", "graphie": "le quai"}]}]})["code"]
    client.e = objet(client, "E", {"libelle": "Signature", "lieu": "registre", "acteurs": ["ENT02"], "origine": "2014-10-11T00:00:00", "min_s": "28800", "max_s": "28800"}, deps=["ENT02"])
    client.e2 = objet(client, "E", {"libelle": "Vente", "lieu": "kiosque", "acteurs": ["ENT01"], "origine": "2014-10-11T00:00:00", "min_s": "28800", "max_s": "28800"}, deps=["ENT01"])
    return client


RAP = {"a": "ENT01", "b": "ENT02", "concordances": [{"genre": "role", "citation": "S001@1:L05", "portee": "même fonction"}], "recherche_contre_indices": True, "trancherait": "registre des signatures"}


@pytest.mark.recette("M10")
@pytest.mark.couvre("M10.1", "M10.2", "M10.3", "M10.4", "M10.5")
def test_fusion_puis_annulation(d):
    f = d.f
    avant = {c: d.get(f"/objects/{c}")["donnees"] for c in ("ENT01", "ENT02")}
    assert d.get("/entities")["total"] == 3
    h = d.op("M10.2", {"mentions": [{"citation": "S001@1:L04", "graphie": "Elle"}]}, f)["sections"]["2"]["sortie"]
    assert [(p["a"], p["b"], p["decision"]) for p in h["homonymes"]] == [("ENT01", "ENT02", "distinctes sans validation")] and h["references_ambigues"][0]["graphie"] == "Elle"
    r = d.op("M10.3", RAP, f)
    assert r["etat_operation"] == "realisee" and r["sections"]["3"]["sortie"]["nom_seul"] is False and [(c["genre"], c["citation"]) for c in r["sections"]["3"]["sortie"]["concordances"]] == [("role", "S001@1:L05")]
    x = d.op("M10.4", {"sens": "reunir"}, f)["sections"]["4"]["sortie"]
    assert x["contradictions_creees"][0]["evenements"] == [d.e, d.e2]
    d.op("M10.5", {"decision": "fusionner", "justification": "même fonction au registre"}, f)
    un = d.get("/objects/ENT01")
    assert len(un["donnees"]["mentions"]) == 2 and d.get("/objects/ENT02")["etat"] == "fusionnee"
    assert d.get(f"/objects/{d.e}")["a_reexaminer"]
    r = d.op("M10.5", {"decision": "annuler_la_fusion", "justification": "deux lieux au même instant"}, f)["sections"]["5"]["sortie"]["historique"]
    assert r[0]["annulee"] and d.e in r[1]["a_revoir"]
    assert {c: d.get(f"/objects/{c}")["donnees"] for c in avant} == avant and d.get("/objects/ENT02")["etat"] == "distincte"
    assert "Morel a signé" in d.get("/sources/S001/units")["unites"][2]["texte"]


@pytest.mark.limite("M10.1", "M10.2", "M10.3", "M10.4", "M10.5")
def test_identites_refusees(d):
    f = d.f
    d.op("M10.1", {"entites": [{"type": "personne", "libelle": "P9", "mentions": [{"citation": "S001@1:L01", "graphie": "Jean"}]}]}, statut=422)
    d.op("M10.2", {"mentions": [{"citation": "S001@1:L04", "graphie": "Il"}]}, f, statut=422)
    d.op("M10.3", {**RAP, "b": "ENT03"}, f, statut=422)
    d.op("M10.4", {"sens": "reunir"}, f, statut=409)
    nom = {**RAP, "concordances": [{"genre": "nom", "citation": "S001@1:L03", "portee": "même nom"}]}
    assert d.op("M10.3", nom, f)["etat_operation"] == "partielle"
    d.op("M10.4", {"sens": "reunir"}, f)
    d.op("M10.5", {"decision": "fusionner", "justification": "ils ont le même nom"}, f, statut=422)
    d.op("M10.5", {"decision": "annuler_la_fusion", "justification": "rien à annuler ici"}, f, statut=422)
    d.op("M10.4", {"sens": "scinder", "entite": "ENT01", "mentions_a_detacher": ["S001@1:L01[0:10]"]}, f, statut=422)
