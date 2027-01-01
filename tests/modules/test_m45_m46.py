import pytest

from tests.modules.outils import hypothese


def _ctl(i, **k):
    return {"id": i, "question": f"Que montre {i} ?", "piece": f"pièce {i}", "evaluateur": "archiviste", "changerait": "l'ordre des événements", **k}


def _monte(c):
    hypothese(c, "a"), hypothese(c, "b")
    f = c.op("M45.1", {"controles": [_ctl("archive"), _ctl("registre"), _ctl("comparaison", bloque_par=["pièce manquante"])]})["code"]
    c.op("M45.2", {"date_du_jour": "2026-05-01", "lignes": [{"id": "archive", "expire_le": "2026-05-02", "appui_expiration": "règle de conservation"},
                                                          {"id": "registre", "departage": ["H01", "H02"]}, {"id": "comparaison", "departage": ["H01", "H02"]}]}, f)
    c.op("M45.3", {"lignes": [{"id": i, "acces": "autorise", "delai": "2 jours", "cout": "nul", "estimation": True, "risque_personnes": "aucun_identifie"} for i in ("archive", "registre", "comparaison")]}, f)
    return f


ACT = {"responsable": "responsable du dossier", "echeance": "2026-05-02", "arret": "copie obtenue ou refus écrit"}


@pytest.mark.recette("M45")
@pytest.mark.couvre("M45.1", "M45.2", "M45.3", "M45.4", "M45.5")
def test_urgence_controle_et_attente(client):
    f = _monte(client)
    o = client.op("M45.4", {}, f)["sections"]
    assert o["1"]["sortie"]["controles"][2]["bloque_par"] == ["pièce manquante"]
    assert o["2"]["sortie"]["lignes"][0]["conservation"] == "urgente" and o["2"]["sortie"]["lignes"][0]["jours_restants"] == 1
    assert [x["realisable"] for x in o["3"]["sortie"]["lignes"]] == [True, True, False]
    assert o["4"]["sortie"]["propose"] == ["registre", "archive", "comparaison"] and o["4"]["sortie"]["conservation_d_abord"] == ["archive"]
    client.op("M45.5", {"actions": [{"id": "archive", **ACT}, {"id": "registre", **ACT}],
                        "en_attente": [{"id": "comparaison", "motif": "pièce manquante", "reprise": "réception de la pièce"}]}, f)
    s = client.get(f"/fiches/{f}")["sections"]["5"]
    assert s["etat"] == "realisee" and s["alertes"] == [] and s["sortie"]["en_attente"][0]["motif"] == "pièce manquante"


@pytest.mark.limite("M45.1", "M45.2", "M45.3", "M45.4", "M45.5")
def test_priorites_refusees(client):
    client.op("M45.1", {"controles": [_ctl("aa", question="Chercher tout")]}, statut=422)
    v = client.op("M45.1", {"controles": [_ctl("aa"), _ctl("bb")]})["code"]
    client.op("M45.2", {"date_du_jour": "2026-05-01", "lignes": [{"id": "aa", "expire_le": "2026-05-02"}]}, v, statut=422)
    client.op("M45.4", {}, v, statut=409)
    client.op("M45.3", {"lignes": [{"id": "zz", "acces": "autorise", "delai": "1", "cout": "1", "estimation": False, "risque_personnes": "faible"}]}, v, statut=422)
    f = _monte(client)
    client.op("M45.4", {"ordre": ["archive", "registre", "comparaison"]}, f, statut=422)
    assert client.op("M45.4", {"ordre": ["archive", "registre", "comparaison"], "justification": "l'archive sera détruite demain"}, f)["sections"]["4"]["sortie"]["modifie"]
    client.op("M45.5", {"actions": [{"id": "comparaison", **ACT}]}, f, statut=422)
    r = client.op("M45.5", {"actions": [{"id": "registre", **ACT}]}, f)
    assert r["etat_operation"] == "partielle" and "Conservation urgente non retenue : archive." in r["alertes"]


DEP = {"organisme": "Service des archives", "cote": "W-112", "service_confirme": False}
DOC = {"intitule": "Registre d'horloge", "reference": "W-112/4", "debut": "2014-05-01", "fin": "2014-05-31", "annexe": "caméra B", "partie_suffisante": "la page de la soirée"}


@pytest.mark.recette("M46")
@pytest.mark.couvre("M46.1", "M46.2", "M46.3", "M46.4", "M46.5")
def test_demande_non_envoyee(client, monkeypatch):
    import smtplib
    import socket
    def interdit(*a, **k):
        raise AssertionError("aucun appel de messagerie ne doit partir")
    monkeypatch.setattr(smtplib, "SMTP", interdit)
    monkeypatch.setattr(socket, "create_connection", interdit)
    r = client.op("M46.1", DEP)
    f = r["code"]
    assert r["etat_operation"] == "partielle" and "Destinataire à vérifier." in r["sections"]["1"]["sortie"]["a_verifier"]
    assert client.op("M46.2", DOC, f)["sections"]["2"]["sortie"]["reference"] == "W-112/4"
    assert client.op("M46.3", {"demande_minimale": "la seule page de la soirée", "replis": ["inventaire"]}, f)["sections"]["3"]["sortie"]["replis"] == ["inventaire"]
    t = client.op("M46.4", {"objet_neutre": "Dans le cadre d'une recherche documentaire"}, f)["sections"]["4"]["sortie"]
    assert t["statut"] == "non envoyée" and "[destinataire à vérifier]" in t["texte"] and "l'inventaire" in t["texte"]
    client.op("M46.5", {"etape": "non_envoyee"}, f)
    client.op("M46.5", {"etape": "envoyee_par_le_responsable", "date": "2026-05-02"}, f)
    client.op("M46.5", {"etape": "refus", "date": "2026-06-01", "portee_refus": "pages nominatives seulement"}, f)
    assert [h["etape"] for h in client.get(f"/fiches/{f}")["sections"]["5"]["sortie"]["historique"]] == ["non_envoyee", "envoyee_par_le_responsable", "refus"]


@pytest.mark.limite("M46.1", "M46.2", "M46.3", "M46.4", "M46.5")
def test_demande_refusee(client):
    client.op("M46.1", {"organisme": "Archives", "service_confirme": True}, statut=409)
    f = client.op("M46.1", DEP)["code"]
    client.op("M46.3", {"demande_minimale": "une page", "replis": ["inventaire"]}, f, statut=409)
    client.op("M46.2", {**DOC, "fin": "2014-04-01"}, f, statut=422)
    client.op("M46.2", DOC, f)
    client.op("M46.3", {"demande_minimale": "une page", "replis": ["inventaire", "inventaire"]}, f, statut=422)
    client.op("M46.3", {"demande_minimale": "une page", "replis": ["inventaire"]}, f)
    client.op("M46.4", {"objet_neutre": "Pour prouver que le gardien a menti"}, f, statut=422)
    client.op("M46.5", {"etape": "non_envoyee"}, f, statut=409)
    client.op("M46.4", {"objet_neutre": "Recherche documentaire"}, f)
    client.op("M46.5", {"etape": "refus", "date": "2026-06-01", "portee_refus": "tout"}, f, statut=409)
    client.op("M46.5", {"etape": "envoyee_par_le_responsable", "date": "2026-05-02"}, f)
    client.op("M46.5", {"etape": "refus", "date": "2026-06-01"}, f, statut=422)
