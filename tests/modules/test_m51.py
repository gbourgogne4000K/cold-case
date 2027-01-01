import pytest

from tests.modules.outils import assertion, couvrir, hypothese, objet


@pytest.fixture
def d(client):
    client.importer("a.txt", "L01 — Le passage est filmé à 8 h.\nL02 — La personne n'est pas reconnaissable.")
    hypothese(client, "a"), hypothese(client, "b")
    client.a = assertion(client, "S001@1:L01", "Le passage est filmé à 8 h", "observation")
    client.calc = objet(client, "CALC", {"moteur": "x", "version": "1", "parametres": {}, "resultat": {"compatible": True}, "empreinte": "e"})
    return client


def _p(d, **k):
    return {"texte": "Le trajet est réalisable après correction.", "marque": "Calcul", "appuis": [d.calc], "conditions": ["horloge corrigée"], "objection": "vitesse inconnue", **k}


REC = {"action": "Rechercher une séquence vidéo continue", "document": "vidéo entre les deux repères", "responsable": "responsable du dossier", "changerait": "la continuité du passage", "limite": "images lacunaires"}


@pytest.mark.recette("M51")
@pytest.mark.couvre("M51.1", "M51.2", "M51.3", "M51.4", "M51.5")
def test_trois_blocs_distincts(d):
    couvrir(d)
    f = d.op("M51.1", {"propositions": [_p(d)], "rivale": "H02", "desaccord": "identité de la silhouette"})["code"]
    d.op("M51.2", REC, f)
    d.op("M51.3", {"attributions": [{"acte": "passage filmé"}]}, f)
    d.op("M51.4", {"decharge": [d.a], "incertitudes": ["vitesse réelle"]}, f)
    r = d.op("M51.5", {"resume": "Le trajet est réalisable, horloge corrigée. Une vidéo continue est à rechercher. L'identité reste indéterminée."}, f)
    assert r["etat_operation"] == "realisee"
    s = {k: v["sortie"] for k, v in d.get(f"/fiches/{f}")["sections"].items()}
    assert s["1"]["propositions"][0]["appuis"] == [d.calc] and "vidéo" in s["2"]["document"]
    assert s["3"]["attributions"][0]["statut"] == "indeterminee"
    assert s["4"]["couverture"][0] == {"source": "S001", "unite": "ligne", "recu": 2, "indexe": 2, "examine": 0, "verifie": 0}
    assert s["5"]["conditions_absentes_du_resume"] == []


@pytest.mark.limite("M51.1", "M51.2", "M51.3", "M51.4", "M51.5")
def test_conclusions_refusees(d):
    base = {"rivale": "H02", "desaccord": "identité"}
    d.op("M51.1", {"propositions": [_p(d, marque="Pièce")], **base}, statut=422)
    d.op("M51.1", {"propositions": [_p(d, appuis=[d.a])], **base}, statut=422)
    d.op("M51.1", {"propositions": [_p(d, texte="X est le principal suspect de l'affaire")], **base}, statut=422)
    assert d.op("M51.1", {"propositions": [_p(d, marque="Déduction", appuis=[])], **base})["etat_operation"] == "partielle"
    f = d.op("M51.1", {"propositions": [_p(d)], **base})["code"]
    d.op("M51.4", {"incertitudes": []}, f, statut=422)
    d.op("M51.2", {**REC, "test": "T09"}, f, statut=404)
    d.op("M51.2", REC, f)
    e = objet(d, "ENT", {"nom": "P1"})
    r = d.op("M51.3", {"attributions": [{"acte": "passage", "personne": e, "periode": "8 h", "lien": d.a, "confirmation": d.a}]}, f)
    assert r["sections"]["3"]["sortie"]["attributions"][0]["statut"] == "indeterminee"
    d.op("M51.5", {"resume": "Le trajet est réalisable et tout est clair pour tout le monde."}, f, statut=409)
    d.op("M51.4", {"incertitudes": ["vitesse"]}, f)
    r = d.op("M51.5", {"resume": "Le trajet est réalisable et tout est clair pour tout le monde."}, f)
    assert r["sections"]["5"]["sortie"]["conditions_absentes_du_resume"] == ["horloge corrigée", "identité indéterminée"]


@pytest.fixture
def reserve(d):
    d.reserve = "heure de départ non établie (« vers 20 h » dans la pièce)"
    d.calc = objet(d, "CALC", {"moteur": "x", "version": "1", "parametres": {}, "resultat": {}, "empreinte": "r", "reserves": [d.reserve]})
    return d


@pytest.mark.limite("M51.1", "M51.5")
def test_reserve_d_un_calcul_reprise_ou_levee(reserve):
    couvrir(reserve)
    d, base = reserve, {"rivale": "H02", "desaccord": "identité"}
    for marque in ("Calcul", "Déduction"):
        m = d.op("M51.1", {"propositions": [_p(d, marque=marque)], **base}, statut=422)["erreur"]["message"]
        assert d.reserve in m and d.calc in m and "conditions" in m
    f = d.op("M51.1", {"propositions": [_p(d, conditions=["Heure de départ non établie, « vers 20 h » dans la pièce"])], **base})
    assert f["sections"]["1"]["sortie"]["propositions"][0]["reserves"][0]["etat"] == "reprise"
    f = f["code"]
    d.op("M51.2", REC, f), d.op("M51.3", {"attributions": [{"acte": "passage filmé"}]}, f), d.op("M51.4", {"incertitudes": ["vitesse"]}, f)
    r = d.op("M51.5", {"resume": "Le trajet ne tient pas dans la fenêtre. L'identité reste indéterminée."}, f)
    assert r["etat_operation"] == "partielle" and "vers 20 h" in r["sections"]["5"]["motif"]
    r = d.op("M51.5", {"resume": f"Le trajet ne tient pas dans la fenêtre, {d.reserve}. L'identité reste indéterminée."}, f)
    assert r["etat_operation"] == "realisee"


def test_reserve_levee_avec_motif(reserve):
    couvrir(reserve)
    d, base = reserve, {"rivale": "H02", "desaccord": "identité"}
    lev = {"reserve": d.reserve, "motif": "le registre du port donne 20 h 02", "citation": "S001@1:L01"}
    d.op("M51.1", {"propositions": [_p(d, reserves_levees=[{**lev, "motif": "non"}])], **base}, statut=422)
    assert "aucun calcul" in d.op("M51.1", {"propositions": [_p(d, reserves_levees=[{**lev, "reserve": "autre chose"}])], **base}, statut=422)["erreur"]["message"]
    r = d.op("M51.1", {"propositions": [_p(d, reserves_levees=[lev])], **base})
    assert r["sections"]["1"]["sortie"]["propositions"][0]["reserves"] == [{"calcul": d.calc, "reserve": d.reserve, "etat": "levee", "motif": lev["motif"], "ref": "S001@1:L01"}]
    assert "réserve levée" in str(d.get(f"/fiches/{r['code']}")["vues"])


def test_la_fiche_de_trajet_citee_porte_ses_reserves(d):
    d.importer("v.txt", "L01 - Il est sorti vers 20 h.\nL02 - Arrivée à 20 h 10.")
    b = lambda h, ref: {"min": h, "max": h, "citation": ref}  # noqa: E731
    t = d.op("M20.1", {"depart": b("20 h", "S002@1:L01"), "arrivee": b("20 h 10", "S002@1:L02"), "duree": {"min": "25 min", "libre": True, "citation": "S002@1:L02"}})["code"]
    d.op("M20.2", {}, t)
    base = {"rivale": "H02", "desaccord": "identité"}
    assert "vers 20 h" in d.op("M51.1", {"propositions": [_p(d, marque="Déduction", appuis=[t])], **base}, statut=422)["erreur"]["message"]
    # M42 conclut aussi sur un calcul : même exigence.
    calc = d.get(f"/fiches/{t}")["sections"]["2"]["calculs"][0]
    c = {"id": "trajet", "texte": "Le trajet ne tient pas", "suffisants": [[calc]]}
    m = d.op("M42.1", {"conclusions": [c]}, statut=422)["erreur"]["message"]
    f = d.op("M42.1", {"trajet": t, "conclusions": [{**c, "conditions": [m.split("« ", 2)[2].split(" ». Recopiez")[0]]}],
                       "parametres": [{"nom": "duree", "chemin": "duree.min", "statut": "adopte", "variation_min": "-900", "variation_max": "0"}]})
    assert f["sections"]["1"]["sortie"]["verdict"] == "tension_sous_hypotheses"
    d.op("M42.3", {}, f["code"])
    x = d.op("M42.5", {}, f["code"])["sections"]["5"]["sortie"]["classement"][0]
    assert "tension sous ces hypothèses" in x["conclusion"] and x["classement"] == "sensible" and x["reserves"]
