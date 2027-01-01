import pytest

from tests.modules.outils import objet


def _e(c, lib, h, **k):
    return objet(c, "E", {"libelle": lib, "origine": "2014-10-11T00:00:00+02:00", "min_s": str(h * 3600), "max_s": str(h * 3600), **k}, deps=["S001"])


@pytest.fixture
def d(client):
    client.importer("t.txt", "L01 — Conversation avec la personne à 18 h, identité vérifiée.\nL02 — Synchronisation automatique du téléphone à 20 h.\nL03 — Elle prévoyait de dîner au port.\nL04 — Le samedi elle ferme le kiosque à 17 h.")
    client.e1, client.e2 = _e(client, "Conversation", 18), _e(client, "Synchronisation", 20)
    client.f = client.op("M12.1", {"habitudes": [{"activite": "Ferme le kiosque", "frequence": "samedi 17 h", "citation": "S001@1:L04", "utilite": "situe la fin de journée"}]})["code"]
    return client


def _pts(d):
    return {"points": [{"genre": "contact_direct", "evenement": d.e1, "citation": "S001@1:L01"}, {"genre": "activite_appareil", "evenement": d.e2, "citation": "S001@1:L02", "appareil": "téléphone"}]}


def _ver(d, **k):
    return {"verifications": [{"evenement": d.e1, "identite": "etablie", "appui_identite": "S001@1:L01", "horloge_controlee": True, "automatisme": "sans_objet", **k},
                              {"evenement": d.e2, "identite": "inconnue", "horloge_controlee": False, "automatisme": "possible"}]}


FIN = {"premier_point_a_verifier": "trajet après 18 h", "piece_qui_preciserait": "vidéo du quai"}


@pytest.mark.recette("M12")
@pytest.mark.couvre("M12.1", "M12.2", "M12.3", "M12.4", "M12.5")
def test_dernier_contact_reste_18_h(d):
    f = d.f
    r = d.op("M12.2", _pts(d), f)["sections"]
    assert r["1"]["sortie"]["habitudes"][0]["citation"] == "S001@1:L04"
    assert r["2"]["sortie"]["reperes"]["dernier_contact_direct"] == [d.e1] and r["2"]["sortie"]["reperes"]["derniere_activite_appareil"] == [d.e2]
    assert [v["solide"] for v in d.op("M12.3", _ver(d), f)["sections"]["3"]["sortie"]["verifications"]] == [True, False]
    p = d.op("M12.4", {"projets": [{"annonce": "dîner au port", "citation": "S001@1:L03", "explication_ordinaire": "fermeture tardive"}]}, f)["sections"]["4"]["sortie"]
    assert p["periodes_sans_couverture"][0]["duree_s"] == "7200" and p["projets"][0]["situation"] == "non observé dans le corpus"
    d.op("M12.5", FIN, f)
    lu = d.get(f"/fiches/{f}")
    s = lu["sections"]["5"]["sortie"]
    assert s["derniere_borne_solide"][0]["min"] == str(18 * 3600) and s["plus_tardifs_contestes"][0]["evenement"] == d.e2
    pistes = {x["nom"]: [e["ref"] for e in x["elements"]] for x in next(v for v in lu["vues"] if v["type"] == "frise")["pistes"]}
    assert pistes["Personne, contacts directs"] == [d.e1] and pistes["Appareil : téléphone"] == [d.e2]


@pytest.mark.limite("M12.1", "M12.2", "M12.3", "M12.4", "M12.5")
def test_dernier_contact_refuse(d):
    f = d.f
    d.op("M12.1", {"habitudes": [{"activite": "Personne instable", "frequence": "toujours", "citation": "S001@1:L04", "utilite": "abcdef"}]}, statut=422)
    d.op("M12.5", FIN, f, statut=409)
    p = _pts(d)
    p["points"][1]["appareil"] = None
    d.op("M12.2", p, f, statut=422)
    d.op("M12.2", _pts(d), f)
    v = _ver(d)
    v["verifications"][1].update(identite="etablie", appui_identite="S001@1:L02")
    d.op("M12.3", v, f, statut=422)
    d.op("M12.3", _ver(d, identite="supposee"), f)
    d.op("M12.5", FIN, f, statut=409)
    d.op("M12.4", {"projets": [{"annonce": "dîner", "citation": "S001@1:L03"}]}, f, statut=409)
