from itertools import product

import pytest

from tests.modules.outils import hypothese, test_t

REG = ["AX-714", "AX-734", "AX-794", "AX-834"]


@pytest.fixture
def f(client):
    client.importer("photo.txt", "L01 — inscription AX-7?4 sur la caisse"), client.importer("etiquette.txt", "L01 — étiquette AX-?34")
    client.importer("registre.txt", "\n".join(f"L0{i} — {c}" for i, c in enumerate(REG, 1)))
    return client


def _resoudre(c, a="AX-7?4", b="AX-?34", cliche=(None, None), complet="non"):
    f = c.op("X03.1", {"fragments": [{"id": "photo", "citation": "S001@1:L01", "lecture": a, "genre": "lot", "cliche": cliche[0]}, {"id": "etiq", "citation": "S002@1:L01", "lecture": b, "genre": "lot", "cliche": cliche[1]}]})["code"]
    c.op("X03.2", {"nom": "registre des lots", "complet": complet, "candidats": [{"code": x, "citation": f"S003@1:L0{i}"} for i, x in enumerate(REG, 1)]}, f)
    return f, c.op("X03.3", {"meme_identifiant": True}, f)["sections"]["3"]["sortie"]


@pytest.mark.recette("X03")
@pytest.mark.couvre("X03.1", "X03.2", "X03.3", "X03.4")
def test_intersection_puis_caractere_illisible(f):
    k, s = _resoudre(f)
    assert (s["par_fragment"]["photo"], s["par_fragment"]["etiq"], s["retenus"]) == (["AX-714", "AX-734", "AX-794"], ["AX-734", "AX-834"], ["AX-734"])
    assert {x["code"]: x["motifs"][0]["raisons"][0] for x in s["ecartes"]}["AX-834"] == "caractère 4 : « 8 » au lieu de « 7 »" and "n'établit pas l'identité" in s["portee"] and s["volume"] == 4
    f.op("X03.4", {"controle": "relire l'original", "document": "photographie originale"}, k)
    lu = f.get(f"/fiches/{k}")["sections"]
    assert lu["2"]["alertes"] and lu["1"]["sortie"]["origines_distinctes"] == 2 and lu["4"]["sortie"]["fusion"] == "aucune entité fusionnée" and f.get("/entities")["total"] == 0
    assert _resoudre(f, b="AX-??4")[1]["retenus"] == ["AX-714", "AX-734", "AX-794"]
    k2, _ = _resoudre(f, cliche=("cliché 12", "cliché 12"))
    assert f.get(f"/fiches/{k2}")["sections"]["1"]["sortie"]["origines_distinctes"] == 1
    f.op("X03.4", {"controle": "relire l'original", "document": "autre épreuve"}, k2)
    assert any("une seule origine" in (p["decharge"] or "") for p in f.get("/pistes")["pistes"])


@pytest.mark.limite("X03.1", "X03.2", "X03.3", "X03.4")
def test_fragments_refuses(f):
    fr = {"id": "a", "citation": "S001@1:L01", "lecture": "??", "genre": "lot"}
    f.op("X03.1", {"fragments": [fr]}, statut=422), f.op("X03.1", {"fragments": [{**fr, "lecture": "Jeanne Martelin"}]}, statut=422)
    k = f.op("X03.1", {"fragments": [{**fr, "lecture": "ZZ-?"}]})["code"]
    f.op("X03.3", {"meme_identifiant": True}, k, statut=409)
    reg = {"nom": "registre", "complet": "oui", "candidats": [{"code": "AX-714", "citation": "S003@1:L01"}]}
    f.op("X03.2", reg, k, statut=422), f.op("X03.2", {**reg, "complet": "non", "candidats": [{"code": "AX-999", "citation": "S003@1:L01"}]}, k, statut=422)
    f.op("X03.2", {**reg, "complet": "non"}, k)
    assert f.op("X03.3", {"meme_identifiant": True}, k)["sections"]["3"]["sortie"]["retenus"] == []
    f.op("X03.4", {"controle": "relire", "document": "photo"}, k, statut=409)
    assert f.get("/pistes")["total"] == 0


def test_fragments_contre_enumeration():
    from backend.analysis.fragments import raison
    for a, b, c in product("A?", "1?", "2?"):
        for x in ("A12", "A22", "B12", "A1", "A123"):
            attendu = len(x) == 3 and all(p in ("?", q) for p, q in zip(a + b + c, x))
            assert (raison(a + b + c, x) is None) == attendu


def _iss(*l):
    return [{"nom": f"issue {i}", "restent": list(r)} for i, r in enumerate(l, 1)]


@pytest.fixture
def s(client):
    for p in ("par le quai", "par la halle", "par le pont", "aucun passage"):
        hypothese(client, p)
    client.ts = [test_t(client) for _ in range(3)]
    return client


def _tests(c, **k):
    b = lambda t, i, **x: {"test": t, "issues": i, "si_inexploitable": "chercher ailleurs", "risque_inexploitable": "support abîmé", "autorise": True, "document": f"document {t}", **x}  # noqa: E731
    return {"tests": [b(c.ts[0], _iss(["H01"], ["H02", "H03", "H04"]), **k), b(c.ts[1], _iss(["H01", "H02"], ["H03", "H04"])), b(c.ts[2], _iss(["H01", "H02", "H03", "H04"], ["H01", "H02", "H03", "H04"]))]}


SC = {"question": "Par où est passé le témoin ?", "hypotheses": ["H01", "H02", "H03", "H04"], "exclusifs": True, "exhaustifs": True}


@pytest.mark.recette("X05")
@pytest.mark.couvre("X05.1", "X05.2", "X05.3", "X05.4")
def test_pire_cas_et_urgence_separee(s):
    c = s
    f = c.op("X05.1", SC)["code"]
    c.op("X05.2", _tests(c, urgence_conservation="destruction prévue en mars"), f)
    r = c.op("X05.3", {}, f)["sections"]["3"]["sortie"]
    assert [x["pire_cas"] for x in r["tests"]] == [3, 2, 4] and {x["si_inexploitable"] for x in r["tests"]} == {4} and r["separent_le_plus"] == ["T02"] and r["sans_effet"] == ["T03"]
    c.op("X05.4", {"conditions_comparables": True}, f)
    s4 = c.get(f"/fiches/{f}")["sections"]["4"]["sortie"]
    assert s4["recommandes"] == ["T02"] and s4["conserver_d_abord"][0]["test"] == "T01" and (s4["strategie"]["d_abord"], s4["strategie"]["ensuite"], [b["puis"] for b in s4["strategie"]["branches"]]) == ("T02", "T01", ["T01", None])
    assert "4 scénarios restent ouverts" in c.get("/pistes")["pistes"][0]["consequences"]["inexploitable"]
    # Une copie de H02 sous un autre code ne change rien.
    hypothese(c, "Par la halle")
    g = c.op("X05.1", {**SC, "hypotheses": [*SC["hypotheses"], "H05"]})
    assert g["sections"]["1"]["sortie"]["fusions"] == {"H05": "H02"}
    t = _tests(c)
    for i in t["tests"][0]["issues"], t["tests"][1]["issues"], t["tests"][2]["issues"]:
        for x in i:
            x["restent"] += ["H05"] if "H02" in x["restent"] else []
    c.op("X05.2", t, g["code"])
    r2 = c.op("X05.3", {}, g["code"])["sections"]["3"]["sortie"]
    assert [x["pire_cas"] for x in r2["tests"]] == [3, 2, 4] and r2["separent_le_plus"] == ["T02"]


@pytest.mark.limite("X05.1", "X05.2", "X05.3", "X05.4")
def test_pas_de_classement_si_chevauchement(s):
    c = s
    f = c.op("X05.1", {**SC, "exhaustifs": False})["code"]
    c.op("X05.3", {}, f, statut=409)
    t = _tests(c)
    t["tests"][0]["issues"] = _iss(["H01"], ["H02", "H03"])
    c.op("X05.2", t, f, statut=422)
    c.op("X05.2", _tests(c), f)
    r = c.op("X05.3", {}, f)["sections"]["3"]["sortie"]
    assert r["mode"] == "par paires" and "pire_cas" not in str(r["tests"]) and ["H01", "H02"] in r["tests"][0]["paires_separees"]
    assert c.op("X05.4", {"conditions_comparables": True}, f)["sections"]["4"]["sortie"]["aucune_recommandation"] and c.get("/pistes")["total"] == 0
    c.op("X05.1", {**SC, "hypotheses": ["H01", "H02"], "copies": [{"a": "H01", "b": "H02", "motif": "même trajet"}]}, statut=409)
