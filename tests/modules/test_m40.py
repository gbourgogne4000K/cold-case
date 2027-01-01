import pytest

from tests.modules.outils import assertion, hypothese, objet


@pytest.fixture
def mat(client):
    client.importer("depeche.txt", "L01 — Une lumière a été vue au quai.\nL02 — Une porte était ouverte.")
    for i in range(3):
        client.importer(f"article{i}.txt", f"L01 — Reprise {i} : une lumière a été vue au quai.")
    hypothese(client, "Première"), hypothese(client, "Seconde")
    objet(client, "G", {"description": "Dépêche", "origine": "S001@1:L01", "membres": ["S001@1:L01"], "justification": "citée par les articles"}, deps=["S001@1:L01"])
    client.arts = [assertion(client, f"S00{i}@1:L01", "Une lumière a été vue au quai", famille="G01") for i in (2, 3, 4)]
    return client


def _paire(h="H01", r="H02", ligne="G01", **k):
    return {"ligne": ligne, "h": h, "rivale": r, "comparable": True, "motif": "même lieu, même heure", **k}


def _cell(app, h="H01", r="H02", ligne="G01", **k):
    return {"ligne": ligne, "h": h, "rivale": r, "appreciation": app, "explication": f"Comparé à {r}, l'observation est attendue de la même façon.", **k}


@pytest.mark.recette("M40")
@pytest.mark.couvre("M40.1", "M40.2", "M40.3", "M40.5")
def test_trois_articles_une_origine(mat):
    f = mat.op("M40.1", {"hypotheses": ["H01", "H02"], "observations": mat.arts})["code"]
    mat.op("M40.2", {"paires": [_paire(), _paire("H02", "H01")]}, f)
    mat.op("M40.3", {"cellules": [_cell("compatible"), _cell("compatible", "H02", "H01")]}, f)
    r = mat.op("M40.5", {}, f)["sections"]
    assert (r["1"]["sortie"]["origines"], r["1"]["sortie"]["pieces"]) == (1, 3)
    assert r["2"]["sortie"]["paires"][0]["comparable"] is True
    avant = r["3"]["sortie"]
    assert r["5"]["sortie"]["expliquees_par_toutes"] == ["G01"] and r["5"]["sortie"]["non_departagees"] == ["H01", "H02"]
    mat.importer("article9.txt", "L01 — Encore une reprise : une lumière a été vue au quai.")
    a4 = assertion(mat, "S005@1:L01", "Une lumière a été vue au quai", famille="G01")
    n = mat.op("M40.1", {"hypotheses": ["H01", "H02"], "observations": [*mat.arts, a4]}, f)["sections"]
    assert n["1"]["sortie"]["origines"] == 1 and n["3"]["sortie"] == avant
    assert mat.get(f"/fiches/{f}")["vues"][0]["cellules"][0][0]["etat"] == "compatible"


@pytest.mark.limite("M40.1", "M40.2", "M40.3", "M40.4", "M40.5")
@pytest.mark.couvre("M40.4")
def test_matrice_refuse_les_raccourcis(mat):
    mat.op("M40.1", {"hypotheses": ["H01", "H01"], "observations": mat.arts}, statut=422)
    a = assertion(mat, "S001@1:L02", "Une porte était ouverte")
    f = mat.op("M40.1", {"hypotheses": ["H01", "H02"], "observations": [*mat.arts, a]})["code"]
    mat.op("M40.2", {"paires": [_paire("H01", "H01")]}, f, statut=422)
    mat.op("M40.3", {"cellules": [_cell("compatible")]}, f, statut=409)
    mat.op("M40.2", {"paires": [_paire(), _paire("H02", "H01"), _paire(ligne=a, comparable=False)]}, f)
    mat.op("M40.3", {"cellules": [_cell("tension", ligne=a)]}, f, statut=422)
    mat.op("M40.3", {"cellules": [_cell("refutation_conditionnelle")]}, f, statut=422)
    mat.op("M40.3", {"cellules": [_cell("appui_relatif", explication="Observation bien expliquée ici.")]}, f, statut=422)
    mat.op("M40.3", {"cellules": [_cell("appui_relatif"), _cell("appui_relatif", "H02", "H01")]}, f, statut=422)
    assert mat.op("M40.3", {"cellules": [_cell("appui_relatif")]}, f)["etat_operation"] == "partielle"
    mat.op("M40.3", {"cellules": [_cell("appui_relatif"), _cell("indetermine", "H02", "H01"), _cell("indetermine", ligne=a)]}, f)
    mat.op("M40.4", {"motifs": [{"ligne": "G09", "mecanisme": "abcde", "limite": "abc", "contre_argument": "abc"}]}, f, statut=422)
    m = [{"ligne": x, "mecanisme": "éclairage attendu", "limite": "heure floue", "contre_argument": "reflet", "hypotheses_communes": ["Quai éclairé"]} for x in ("G01", a)]
    assert mat.op("M40.4", {"motifs": m}, f)["sections"]["4"]["sortie"]["dependances_partagees"][0]["lignes"] == ["G01", a]
    mat.op("M40.5", {"inexpliquees": ["G01"]}, f, statut=422)
    assert mat.op("M40.5", {}, f)["sections"]["5"]["sortie"]["pivots"] == ["G01"]
