import pytest

from tests.modules.outils import assertion, hypothese, test_t

REL = [{"question": "Comment était l'endroit à ce moment ?", "theme": "contexte", "lacune": "éclairage non décrit"}]


def _point(c):
    c.importer("audition.txt", "L01 — J'ai vu quelqu'un traverser la passerelle.")
    assertion(c, "S001@1:L01", "Le témoin a vu quelqu'un traverser la passerelle")
    return c.op("M48.1", {"point": "Conditions du passage", "mots_cles": ["passerelle"], "audition_complete_consultee": True})["code"]


@pytest.mark.recette("M48")
@pytest.mark.couvre("M48.1", "M48.2", "M48.3", "M48.4", "M48.5")
def test_question_suggestive_reformulee(client):
    f = _point(client)
    g = client.op("M48.2", {"deja_evoque": True, "invitation": "Que vous rappelez-vous de ce passage ?", "relances": REL}, f)
    assert g["sections"]["1"]["sortie"]["reponses_existantes"][0]["citation"] == "S001@1:L01"
    assert g["sections"]["2"]["sortie"]["relances"][0]["theme"] == "contexte"
    o = client.op("M48.3", {"comment_su": "Comment avez-vous eu connaissance de ce point ?".replace("avez-vous eu", "est venue la"), "reperes_date": "Quels repères aident à dater ce moment ?",
                            "vecu_ou_appris": "Qu'est-ce qui a été vécu, et qu'est-ce qui a été appris ensuite ?"}, f)
    assert "appris" in o["sections"]["3"]["sortie"]["vecu_ou_appris"]
    a = client.op("M48.4", {"questions": ["Avez-vous vu le manteau bleu à 21 h ?"]}, f)
    x = a["sections"]["4"]["sortie"]["analyse"][-1]
    assert {(s["terme"], s["genre"]) for s in x["suggere"]} >= {("bleu", "couleur"), ("21 h", "heure")}
    assert x["proposition"] == "Que vous rappelez-vous de ce passage ?" and a["etat_operation"] == "realisee"
    client.op("M48.5", {"exposition": "presse", "repetition": "trois auditions", "vulnerabilite": "inconnue", "professionnel": "enquêteur habilité"}, f)
    assert client.get(f"/fiches/{f}")["sections"]["5"]["sortie"]["contact"] == "aucun contact initié"


@pytest.mark.limite("M48.1", "M48.2", "M48.3", "M48.4", "M48.5")
def test_guide_refuse(client):
    r = client.op("M48.1", {"point": "Un point ouvert", "mots_cles": ["x"], "audition_complete_consultee": False})
    f = r["code"]
    assert r["etat_operation"] == "partielle"
    client.op("M48.2", {"deja_evoque": True, "invitation": "Avez-vous vu quelqu'un ?", "relances": REL}, f, statut=422)
    client.op("M48.2", {"deja_evoque": False, "invitation": "Que vous rappelez-vous de ce passage ?", "relances": REL}, f, statut=422)
    client.op("M48.3", {"comment_su": "a" * 12, "reperes_date": "b" * 12, "vecu_ou_appris": "c" * 12}, f, statut=409)
    client.op("M48.2", {"deja_evoque": True, "invitation": "Parlez-moi du manteau rouge de ce soir-là.", "relances": REL}, f)
    client.op("M48.3", {"comment_su": "a" * 12, "reperes_date": "b" * 12, "vecu_ou_appris": "c" * 12}, f, statut=422)
    assert client.op("M48.4", {}, f)["etat_operation"] == "partielle"
    client.op("M48.5", {"exposition": "abc", "repetition": "abc", "vulnerabilite": "abc", "professionnel": "enquêteur"}, f, statut=409)


BLOC = {"conclusion": "blocage_documentaire", "issue": "aucune", "resultat": "L'annexe n'est pas au dossier"}


@pytest.mark.recette("M50")
@pytest.mark.couvre("M50.1", "M50.2", "M50.3", "M50.4", "M50.5")
def test_suspension_puis_reexamen_propose(client):
    hypothese(client, "a"), hypothese(client, "b")
    t = test_t(client)
    r = client.op("M50.1", {"cible": t, **BLOC})
    f, s = r["code"], r["sections"]["1"]["sortie"]
    assert (s["cible"], s["conclusion"], s["etat_au_moment"], s["rev_cible"]) == (t, "blocage_documentaire", "brouillon", 1)
    assert client.op("M50.2", {}, f)["sections"]["2"]["sortie"]["constat"] == "Aucune branche écartée."
    client.op("M50.3", {"manques": [{"element": "annexe 4", "raison": "defaut_d_acces", "detail": "non communiquée"}]}, f)
    d = {"declencheurs": [{"genre": "piece", "description": "Annexe 4 retrouvée", "motif_titre": "annexe 4"}]}
    client.op("M50.4", d, f)
    client.op("M50.5", {"decision": "suspendre", "motif": "Annexe manquante, rien ne départage", "indetermination": "annexe 4"}, f)
    assert client.get("/objects/H01")["etat"] == "ouverte" and client.get(f"/objects/{t}")["etat"] == "en_attente"
    client.importer("x.txt", "contenu", titre="Annexe 4 du registre")
    client.post(f"/fiches/{f}/recalcul", {"motif": "pièce importée"})
    s = client.get(f"/fiches/{f}")["sections"]
    assert s["4"]["sortie"]["reexamen_propose"] and s["4"]["sortie"]["survenus"][0]["piece"] == "S001"
    assert s["5"]["sortie"]["decision"] == "suspendre" and s["3"]["sortie"]["manques"][0]["element"] == "annexe 4"
    assert client.get("/objects/H01")["etat"] == "ouverte"


@pytest.mark.limite("M50.1", "M50.2", "M50.3", "M50.4", "M50.5")
def test_fermeture_refusee(client):
    hypothese(client, "a")
    client.op("M50.1", {"cible": "H01", "conclusion": "refutation_sous_conditions", "issue": "aucune", "resultat": "rien trouvé"}, statut=422)
    f = client.op("M50.1", {"cible": "H01", **BLOC})["code"]
    client.importer("a.txt", "L01 — fait")
    b = {"branche": "H01", "fait_contraire": "S001@1:L01", "condition": "horloge exacte", "bornes": "0 à 5 s", "rouvrirait": "autre horloge"}
    client.op("M50.2", {"branches": [b]}, f, statut=422)
    client.op("M50.3", {}, f, statut=409)
    client.op("M50.3", {"rien_d_autre": True}, f, statut=422)
    client.op("M50.4", {"declencheurs": [{"genre": "piece", "description": "une annexe"}]}, f, statut=422)
    client.op("M50.5", {"decision": "suspendre", "motif": "pas de pièce utile"}, f, statut=409)
