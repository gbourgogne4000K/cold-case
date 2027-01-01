import pytest

from tests.modules.outils import assertion, objet

J = "2024-05-03T{}:00+02:00"


def _m(i, ref, reprend=(), **k):
    return {"id": i, "citation": ref, "reprend": list(reprend), "mode": "direct", **k}


CH = {"decisive": "synthese", "maillons": [_m("journal", "S001@1:L01", sujet="le badge B", verbe="a ouvert", debut=J.format("20:12")), _m("attribution", "S002@1:L01"),
      _m("synthese", "S003@1:L01", ["journal", "attribution"], sujet="P", localisation="dans le bâtiment", debut=J.format("20:00"), fin=J.format("22:00"), duree_affirmee=True),
      _m("note", "S004@1:L01", ["synthese"], sujet="P", localisation="dans le bâtiment", debut=J.format("20:00"), fin=J.format("22:00"), duree_affirmee=True)]}


@pytest.fixture
def b(client):
    c = client
    for n, t in (("journal", "À 20 h 12, le badge B a ouvert la porte."), ("attr", "B est attribué au rôle P."), ("synth", "P se trouvait dans le bâtiment de 20 h à 22 h."), ("note", "Selon la synthèse, P se trouvait dans le bâtiment de 20 h à 22 h."), ("photo", "Photographie de 20 h 12 : P est sur le seuil.")):
        c.importer(f"{n}.txt", f"L01 — {t}")
    c.a = assertion(c, "S003@1:L01", "P était dans le bâtiment de 20 h à 22 h")
    c.h = objet(c, "CONCL", {"texte": "P présent pendant deux heures"}, titre="Présence de P", deps=[c.a])
    ch = {**CH, "maillons": [{**m, "assertion": c.a} if m["id"] == "synthese" else m for m in CH["maillons"]]}
    c.f = c.op("X02.1", ch)["code"]
    return c


@pytest.mark.recette("X02")
@pytest.mark.couvre("X02.1", "X02.2", "X02.3", "X02.4")
def test_badge_presence_et_duree(b):
    c = b
    s = c.op("X02.2", {}, c.f)["sections"]
    assert sorted(s["1"]["sortie"]["premiers"]) == ["attribution", "journal"]
    p = {x["champ"]: x for x in s["2"]["sortie"]["precisions"]}
    assert {"sujet", "intervalle"} <= set(p) and p["sujet"]["introduit_par"] == p["intervalle"]["introduit_par"] == "synthese" and p["sujet"]["question"] == "Qui a utilisé l'objet ou le compte ?"
    assert s["2"]["sortie"]["repetitions"] == ["note"]
    # La note dérivée n'est pas une corroboration.
    ap = {"champ": "intervalle", "citation": "S004@1:L01", "documente": "présence de P", "ne_documente_pas": "rien d'autre", "repond": True}
    assert "reprise ne corrobore pas" in c.op("X02.3", {"appuis": [ap]}, c.f, statut=422)["erreur"]["message"]
    photo = {"champ": "intervalle", "citation": "S005@1:L01", "documente": "présence de P sur le seuil à 20 h 12", "ne_documente_pas": "les deux heures entières, ni qui a manipulé le badge", "debut": J.format("20:12"), "repond": False}
    c.op("X02.3", {"appuis": [{**photo, "repond": True}]}, c.f, statut=422)
    r = c.op("X02.3", {"appuis": [photo], "recherche": ["registre de sortie"]}, c.f)["sections"]["3"]["sortie"]
    assert r["appuis"][0]["couverture"] == {"etat": "ponctuel", "reste_s": 7200} and {"sujet", "intervalle"} <= {x["champ"] for x in r["sans_support"]}
    c.op("X02.4", {"decision": c.h}, c.f)
    s4 = c.get(f"/fiches/{c.f}")["sections"]["4"]["sortie"]
    assert c.h in {t["code"] for t in s4["decisions_dependantes"]}
    ps = {x["action"]["point"].split(" : ")[0]: x for x in c.get("/pistes")["pistes"]}
    assert {"sujet", "intervalle"} <= set(ps) and ps["sujet"]["code"] != ps["intervalle"]["code"]
    assert any("ni qui a manipulé le badge" in i for i in ps["intervalle"]["inconnu"]) and "contre personne" in ps["sujet"]["decharge"]
    assert "suspect" not in str(c.get("/pistes")).lower() and len(c.get("/pistes")["prioritaires"]) <= 3
    n = c.get("/pistes")["total"]
    c.post(f"/fiches/{c.f}/recalcul", {"motif": "rejeu"})
    assert c.get("/pistes")["total"] == n


@pytest.mark.parametrize("avant, apres, champ, sens", [
    ("Un véhicule est observé au carrefour.", "Le conducteur a été identifié au carrefour.", "sujet", "ajout"),
    ("Le témoin est arrivé vers 21 h.", "Le témoin est arrivé à 21 h exactement.", "heure", "ajout"),
    ("Aucun sac : objet non observé.", "Le sac était absent.", "polarite", "ajout"),
    ("La fibre est compatible avec le pull.", "La fibre provient de ce pull.", "certitude", "ajout"),
    ("Il est possible que la lampe ait été allumée.", "La lampe était allumée.", "certitude", "attenuation"),
])
def test_transformations_signalees(avant, apres, champ, sens):
    from backend.analysis.precisions import comparer
    assert (champ, sens) in {(d["champ"], d["sens"]) for d in comparer({"texte": avant}, {"texte": apres})}


def test_reprise_fidele_et_resume_court_sans_anomalie():
    from backend.analysis.precisions import comparer
    m = {"texte": "Le badge B a ouvert la porte à 20 h 12.", "sujet": "le badge B", "min_s": 0, "max_s": 0}
    assert comparer(m, m) == [] and comparer(m, {"texte": "Le badge B a ouvert la porte."}) == []


@pytest.mark.limite("X02.1", "X02.2", "X02.3", "X02.4")
def test_chaine_refusee(b):
    c = b
    m = CH["maillons"]
    c.op("X02.1", {**CH, "maillons": [{**m[0], "reprend": ["synthese"]}, m[1], m[2]]}, statut=422)
    c.op("X02.1", {**CH, "maillons": [{**m[0], "sujet": "P"}, m[1], m[2]]}, statut=422)
    c.op("X02.3", {}, c.f, statut=409), c.op("X02.4", {}, c.f, statut=409)
    g = c.op("M09.1", {"citation": "S001@1:L01"})["code"]
    c.op("X02.2", {}, g, statut=422)
    c.op("X02.2", {}, c.f)
    c.op("X02.3", {}, c.f, statut=409)
    c.op("X02.3", {"appuis": [{"champ": "mode", "citation": "S005@1:L01", "documente": "abcdef", "ne_documente_pas": "abcdef", "repond": False}]}, c.f, statut=422)
