import pytest

from tests.modules.outils import assertion, hypothese, objet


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
