import pytest

from tests.modules.outils import assertion, hypothese, objet


def _e(action, **k):
    return {"action": action, "acteur": "R", **k}


SC = {"initial": {"lieu": "hall", "possede": ["badge"]}, "scenarios": [
    {"hypothese": "H01", "etapes": [_e("sort du hall", de="hall", vers="quai", observable="image au quai"), _e("marche vers la passerelle", de="quai", vers="passerelle", duree_min="6 min", disponible="4 min", observable="image continue")]},
    {"hypothese": "H02", "etapes": [_e("sort du hall", de="hall", vers="quai", observable="image au quai"), _e("rejoint la passerelle autrement", de="quai", vers="passerelle", disponible="4 min", observable="véhicule au quai")]}]}


@pytest.fixture
def s(client):
    client.importer("t.txt", "L01 — R sort du hall vers le quai.")
    hypothese(client, "à pied"), hypothese(client, "autrement")
    client.a = assertion(client, "S001@1:L01", "R sort du hall", "observation")
    client.f = client.op("M38.1", SC)["code"]
    return client


@pytest.mark.recette("M38")
@pytest.mark.couvre("M38.1", "M38.2", "M38.3", "M38.4", "M38.5")
def test_deficit_de_deux_minutes(s):
    f = s.f
    m = [{"hypothese": h, "etape": i, "statut": "documentee" if i == 1 else "supposee", "appuis": [s.a] if i == 1 else []} for h in ("H01", "H02") for i in (1, 2)]
    r = s.op("M38.2", {"marques": m}, f)
    assert r["etat_operation"] == "realisee" and r["sections"]["1"]["sortie"]["initial"]["lieu"] == "hall"
    assert {(x["hypothese"], x["etape"]): (x["statut"], x["appuis"]) for x in r["sections"]["2"]["sortie"]["marques"]} == {(h, i): (("documentee", [s.a]) if i == 1 else ("supposee", [])) for h in ("H01", "H02") for i in (1, 2)}
    c = s.op("M38.3", {}, f)["sections"]["3"]["sortie"]["controles"]
    assert c["H01"]["pas"][1]["deficit"] == 120 and c["H01"]["situation"] == "impossible telle que décrite" and c["H02"]["situation"] == "indéterminée"
    x = s.op("M38.4", {"essais": [{"hypothese": "H01", "favorable": {"2": "230"}, "defavorable": {"2": "400"}, "justification": "marche rapide", "auxiliaires": ["raccourci ouvert"]}]}, f)["sections"]["4"]["sortie"]["essais"][0]
    assert x["sensible"] and x["favorable"]["situation"] == "cohérente" and x["defavorable"]["deficits"] == {"2": 160} and x["cout_explicatif"] == 1
    s.op("M38.5", {"test": "images du quai", "meme_observations": [s.a]}, f)
    d = s.get(f"/fiches/{f}")["sections"]["5"]["sortie"]
    assert (d["divergence_interne"], d["divergence_observable"]) == (2, 2) and d["observables"]["H02"] == "véhicule au quai"


@pytest.mark.limite("M38.1", "M38.2", "M38.3", "M38.4", "M38.5")
def test_scenarios_refuses(s):
    f = s.f
    a, b = SC["scenarios"]
    s.op("M38.1", {**SC, "scenarios": [a, a]}, statut=422)
    s.op("M38.2", {"marques": [{"hypothese": "H01", "etape": 1, "statut": "documentee"}]}, f, statut=422)
    s.op("M38.4", {"essais": [{"hypothese": "H01", "justification": "abcde"}]}, f, statut=409)
    g = s.op("M38.1", {**SC, "scenarios": [{**a, "etapes": [_e("ouvre le local", de="port", requiert=["clé"])]}, {**b, "etapes": [_e("ouvre la porte")]}]})["code"]
    p = s.op("M38.3", {}, g)["sections"]["3"]["sortie"]["controles"]["H01"]["pas"][0]
    assert p["ajouts_implicites"] == ["clé"] and len(p["impossible"]) == 2
    s.op("M38.4", {"essais": [{"hypothese": "H01", "favorable": {"9": "1"}, "justification": "abcde"}]}, g, statut=422)
    s.op("M38.5", {"test": "aucune idée"}, g, statut=409)


@pytest.fixture
def t(client):
    client.importer("t.txt", "L01 — Une lumière au quai.\nL02 — Une lumière au quai, dit la presse.\nL03 — La porte est ouverte.")
    b = lambda a, c: {"min": a, "max": c, "citation": "S001@1:L03"}  # noqa: E731
    client.m20 = client.op("M20.1", {"depart": b("0 h 00 min 45 s", "0 h 01 min 15 s"), "arrivee": b("0 h 05 min 30 s", "0 h 05 min 30 s"), "duree": {"min": "450", "libre": True, "hypothese": True}})["code"]
    objet(client, "G", {"description": "témoin", "origine": "S001@1:L01", "membres": ["S001@1:L01"], "justification": "reprise"}, deps=["S001@1:L01"])
    client.a = [assertion(client, "S001@1:L01", "Lumière au quai", famille="G01"), assertion(client, "S001@1:L02", "Lumière au quai", famille="G01"), assertion(client, "S001@1:L03", "Porte ouverte")]
    return client


def _ref(t):
    return {"trajet": t.m20, "parametres": [{"nom": "retard", "chemin": "decalage_arrivee", "statut": "adopte", "variation_min": "0", "variation_max": "195"}],
            "conclusions": [{"id": "lumiere", "texte": "Lumière au quai", "suffisants": [[t.a[0]], [t.a[1]]]}, {"id": "porte", "texte": "Porte ouverte", "suffisants": [[t.a[2]]]}]}


@pytest.mark.recette("M42")
@pytest.mark.couvre("M42.1", "M42.2", "M42.3", "M42.4", "M42.5")
def test_seuil_a_165_secondes(t):
    r = t.op("M42.1", _ref(t))
    f = r["code"]
    assert r["sections"]["1"]["sortie"]["verdict"] == "incompatible"
    x = t.op("M42.2", {"retraits": [["G01"]]}, f)["sections"]["2"]["sortie"]["essais"][0]
    assert x["perdues"] == ["lumiere"] and x["maintenues"] == ["porte"] and x["avec_les_reprises"] == t.a[:2]
    assert t.op("M42.3", {}, f)["sections"]["3"]["sortie"]["parametres"][0]["classement"] == "sensible"
    t.op("M42.4", {"parametre": "retard", "combinaisons": [{"retard": "164"}, {"retard": "165"}]}, f)
    s = t.get(f"/fiches/{f}")["sections"]["4"]["sortie"]
    assert s["seuil"] == 165 and s["a_la_frontiere"]["verdict"] == "compatible" and s["a_la_frontiere"]["temoin"]["duree"] == 450
    assert (s["juste_avant"]["variation"], s["juste_avant"]["verdict"], s["juste_avant"]["deficit"]) == (164, "incompatible", 1)
    assert [c["verdict"] for c in s["combinaisons"]] == ["incompatible", "compatible"]
    assert [c["classement"] for c in t.op("M42.5", {}, f)["sections"]["5"]["sortie"]["classement"]] == ["sensible", "sensible", "stable_sur_les_essais"]
    assert t.get(f"/fiches/{t.m20}")["rev"] == 1


@pytest.mark.limite("M42.1", "M42.2", "M42.3", "M42.4", "M42.5")
def test_fragilite_refusee(t):
    t.op("M42.1", {}, statut=409)
    d = _ref(t)
    t.op("M42.1", {**d, "parametres": [{**d["parametres"][0], "variation_max": "-1"}]}, statut=422)
    f = t.op("M42.1", {**d, "conclusions": []})["code"]
    t.op("M42.2", {"retraits": [["G01"]]}, f, statut=409)
    t.op("M42.5", {}, f, statut=409)
    t.op("M42.4", {"parametre": "retard", "combinaisons": [{"retard": "500"}]}, f, statut=422)
    g = t.op("M42.1", {**d, "trajet": None, "parametres": []})["code"]
    t.op("M42.3", {}, g, statut=409)
