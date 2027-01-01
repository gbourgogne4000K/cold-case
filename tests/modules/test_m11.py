import pytest

from tests.modules.outils import objet

ACT = {"id": "ouverture", "libelle": "Ouverture du local", "debut": "2014-10-11T20:00", "fin": "2014-10-11T21:00"}


@pytest.fixture
def d(client):
    client.importer("b.txt", "L01 — Badge du local autorisé en 2014.\nL02 — Note interne diffusée le 15 octobre.\nL03 — L'agent B connaissait le code.")
    for n in ("A", "B"):
        objet(client, "ENT", {"libelle": n})
    client.f = client.op("M11.1", {"roles": [{"entite": e, "role": "agent", "avec": "local", "debut": "2014-01-01", "fin": "2014-12-31", "citation": "S001@1:L01"} for e in ("ENT01", "ENT02")]})["code"]
    return client


def _c(col, e="ENT01", v="oui", ref="S001@1:L01", **k):
    return {"acte": "ouverture", "entite": e, "colonne": col, "valeur": v, "appui": ref, "l_appui_montre": col, **k}


@pytest.mark.recette("M11")
@pytest.mark.couvre("M11.1", "M11.2", "M11.3", "M11.4", "M11.5")
def test_badge_et_note_tardive(d):
    f = d.f
    m = d.op("M11.2", {"actes": [ACT], "cellules": [_c("droit_acces"), _c("connaissance", "ENT02", ref="S001@1:L03", date="2014-09")]}, f)["sections"]
    assert m["1"]["sortie"]["roles"][0]["citation"] == "S001@1:L01"
    cel = m["2"]["sortie"]["matrice"][0]["cellules"]
    assert cel["droit_acces"]["valeur"] == "oui" and cel["presence"]["valeur"] == cel["connaissance"]["valeur"] == "inconnu"
    x = d.op("M11.3", {"details": [{"detail": "code du local", "acte": "ouverture", "premiere_diffusion": "2014-10-15", "citation_diffusion": "S001@1:L02"}]}, f)["sections"]["3"]["sortie"]["details"][0]
    assert x["etat"] == "inconnu" and "indéterminée" in x["constat"]
    c = d.op("M11.4", {"criteres": [{"acte": "ouverture", "necessaires": ["droit_acces", "connaissance"]}]}, f)["sections"]["4"]["sortie"]["croisements"]
    assert {r["situation"] for r in c} == {"indéterminée"} and len(c) == 2
    v = [{"genre": g, "acte": "ouverture", "description": "porte ouverte", "verification": "registre"} for g in ("acces_occasionnel", "partage_d_information", "autre_canal")]
    d.op("M11.5", {"variantes": v}, f)
    s = d.get(f"/fiches/{f}")["sections"]["5"]
    assert s["sortie"]["roles_repartis"][0]["entites"] == ["ENT01", "ENT02"] and s["sortie"]["intersections_vides"] == ["ouverture"] and "incomplètes" in s["alertes"][0]


@pytest.mark.limite("M11.1", "M11.2", "M11.3", "M11.4", "M11.5")
def test_deductions_refusees(d):
    f = d.f
    d.op("M11.1", {"roles": [{"entite": "ENT01", "role": "agent", "avec": "local", "debut": "2015", "fin": "2014", "citation": "S001@1:L01"}]}, statut=422)
    d.op("M11.4", {"criteres": [{"acte": "ouverture", "necessaires": ["presence"]}]}, f, statut=409)
    for c in (_c("presence", l_appui_montre="droit_acces"), _c("presence", ref=None), _c("connaissance", date="2014-10-15"), _c("presence", date="2013")):
        d.op("M11.2", {"actes": [ACT], "cellules": [c]}, f, statut=422)
    d.op("M11.2", {"actes": [ACT]}, f)
    d.op("M11.3", {"details": [{"detail": "code", "acte": "ouverture", "premiere_diffusion": "2014"}]}, f, statut=422)
    d.op("M11.4", {"criteres": [{"acte": "autre", "necessaires": ["presence"]}]}, f, statut=422)
    d.op("M11.4", {"criteres": [{"acte": "ouverture", "necessaires": ["presence"]}]}, f)
    assert d.op("M11.5", {"variantes": [{"genre": "autre_canal", "acte": "ouverture", "description": "abcde", "verification": "abcde"}]}, f)["etat_operation"] == "partielle"
