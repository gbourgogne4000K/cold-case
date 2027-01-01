import pytest

from tests.modules.outils import hypothese


@pytest.fixture
def m(client):
    client.importer("lettre.txt", "L01 — Payez 300 puis 250, soit 560 au total.\nL02 — Réponse demain à midi.\nL03 — La lettre a été ouverte le 4 juin.")
    client.f = client.op("M29.1", {"passages": ["S001@1:L01", "S001@1:L02"], "ordre_etabli": True, "langue": "fr"})["code"]
    return client


@pytest.mark.recette("M29")
@pytest.mark.couvre("M29.1", "M29.2", "M29.3", "M29.4", "M29.5")
def test_demain_a_midi_deux_echeances(m):
    f = m.f
    n = m.op("M29.2", {"regles": ["minuscules", "accents"]}, f)["sections"]
    assert n["1"]["sortie"]["passages"][1]["ref"] == "S001@1:L02" and n["2"]["sortie"]["normalise"].endswith("reponse demain a midi.") and "Réponse" in n["2"]["sortie"]["original"]
    s = m.op("M29.3", {"segments": [{"texte": "Payez 300 puis 250, soit 560 au total", "fonction": "demande"}, {"texte": "Réponse demain à midi", "fonction": "delai"}]}, f)
    assert s["etat_operation"] == "realisee" and [x["ref"] for x in s["sections"]["3"]["sortie"]["segments"]] == ["S001@1:L01", "S001@1:L02"]
    m.op("M29.4", {"montants": [{"texte": "300 puis 250, soit 560", "parties": ["300", "250"], "total_annonce": "560"}], "echeances": [{"expression": "demain à midi", "redactions": ["2014-06-02", "2014-06-03"]}]}, f)
    t = m.get(f"/fiches/{f}")["sections"]["4"]
    assert [v["echeance"] for v in t["sortie"]["echeances"][0]["variantes"]] == ["2014-06-03T12:00:00", "2014-06-04T12:00:00"] and t["sortie"]["echeances"][0]["privilegiee"] is None
    assert t["sortie"]["montants"][0]["ecart"] == 10 and "aucune n'est privilégiée" in " ".join(t["alertes"])
    c = m.op("M29.5", {"effet": "inquiétude du lecteur", "intention_supposee": "obtenir un paiement", "consequence_observee": "lettre ouverte", "appui_consequence": "S001@1:L03",
                       "redaction_au_plus_tard": "2014-06-03", "faits": [{"libelle": "ouverture", "connu_le": "2014-06-04", "citation": "S001@1:L03"}]}, f)["sections"]["5"]["sortie"]
    assert c["statut_intention"] == "spéculation" and c["faits"][0]["connu_avant_redaction"] is False


@pytest.mark.limite("M29.1", "M29.2", "M29.3", "M29.4", "M29.5")
def test_message_refuse(m):
    f = m.f
    m.op("M29.1", {"passages": ["S001@1:L01", "S001@1:L01"], "ordre_etabli": True, "langue": "fr"}, statut=422)
    m.op("M29.2", {"regles": ["orthographe"]}, f, statut=422)
    m.op("M29.3", {"segments": [{"texte": "Réponse", "fonction": "delai"}, {"texte": "Payez 300", "fonction": "demande"}]}, f, statut=422)
    assert m.op("M29.3", {"segments": [{"texte": "Payez 300", "fonction": "demande"}]}, f)["etat_operation"] == "partielle"
    m.op("M29.4", {}, f, statut=409)
    m.op("M29.4", {"echeances": [{"expression": "après-demain", "redactions": ["2014-06-02"]}]}, f, statut=422)
    m.op("M29.5", {"effet": "peur", "consequence_observee": "départ"}, f, statut=422)


@pytest.fixture
def e(client):
    client.importer("ecrit.txt", "L01 — L'écrit mentionne la serrure changée.\nL02 — Note interne du 12 juin : la serrure a été changée.\nL03 — L'écrit est daté du 10 juin.\nL04 — Le serrurier le savait dès le 1er juin.\nL05 — Encre bleue, deux pages.")
    hypothese(client, "Détail appris par la note"), hypothese(client, "Détail appris autrement")
    client.f = client.op("M30.1", {"ecrit": "lettre", "etapes": [{"etape": "redaction", "au_plus_tard": "2014-06-10", "citation": "S001@1:L03"}, {"etape": "depot", "role": "inconnu"}]})["code"]
    return client


INF = {"informations": [{"detail": "serrure changée", "passage": "S001@1:L01", "coincidence_possible": False, "canaux": [
    {"nom": "note interne", "disponible_le": "2014-06-12", "citation": "S001@1:L02"}, {"nom": "serrurier", "disponible_le": "2014-06-01", "citation": "S001@1:L04"}]}]}
BR = {"branches": [{"nom": "H01 note", "hypothese": "H01", "canaux_retenus": {"serrure changée": ["note interne"]}}, {"nom": "H02 autre canal", "hypothese": "H02", "canaux_retenus": {"serrure changée": ["serrurier"]}, "dissociation": {"porteur": "inconnu"}}]}


@pytest.mark.recette("M30")
@pytest.mark.couvre("M30.1", "M30.2", "M30.3", "M30.4", "M30.5")
def test_detail_disponible_trop_tard(e):
    f = e.f
    assert "decouverte" in e.get(f"/fiches/{f}")["sections"]["1"]["sortie"]["absentes"]
    assert e.op("M30.2", {"elements": [{"genre": "support", "description": "deux pages", "citation": "S001@1:L05"}, {"genre": "instrument", "description": "encre bleue", "citation": "S001@1:L05"}]}, f)["sections"]["2"]["sortie"]["non_examines"] == [1, 2]
    assert len(e.op("M30.3", INF, f)["sections"]["3"]["sortie"]["informations"][0]["canaux"]) == 2
    e.op("M30.4", BR, f)
    b = e.get(f"/fiches/{f}")["sections"]["4"]["sortie"]["branches"]
    assert [x["situation"] for x in b] == ["en conflit sous condition", "réalisable"] and "seul canal" in b[0]["conflits"][0]["condition"]
    assert e.get("/objects/H02")["etat"] == "ouverte"
    g = e.op("M30.5", {"groupes": [{"observations": [1, 2], "dependance": "même feuille"}], "pieces_suffisantes": False}, f)["sections"]["5"]["sortie"]
    assert g["observations_independantes"] == 1 and g["auteur"] == "indéterminé"


@pytest.mark.limite("M30.1", "M30.2", "M30.3", "M30.4", "M30.5")
def test_histoire_refusee(e):
    f = e.f
    e.op("M30.1", {"ecrit": "lettre", "etapes": [{"etape": "redaction", "au_plus_tard": "2014"}]}, statut=422)
    r = e.op("M30.1", {"ecrit": "lettre", "etapes": [{"etape": "redaction", "au_plus_tot": "2014-06-12", "citation": "S001@1:L02"}, {"etape": "depot", "au_plus_tard": "2014-06-10", "citation": "S001@1:L03"}]})
    assert r["etat_operation"] == "partielle" and r["sections"]["1"]["sortie"]["conflits"]
    e.op("M30.4", BR, f, statut=409)
    e.op("M30.2", {"elements": [{"genre": "support", "description": "papier", "citation": "S001@1:L05", "examen": "loupe"}]}, f, statut=422)
    i = INF["informations"][0]
    e.op("M30.3", {"informations": [{**i, "canaux": [{"nom": "note", "disponible_le": "2014"}]}]}, f, statut=422)
    e.op("M30.3", INF, f)
    e.op("M30.4", {"branches": [{"nom": "xx", "canaux_retenus": {"serrure changée": ["radio"]}}]}, f, statut=422)
    e.op("M30.2", {"elements": [{"genre": "support", "description": "papier", "citation": "S001@1:L05"}]}, f)
    e.op("M30.5", {"groupes": [{"observations": [1], "dependance": "abc"}], "pieces_suffisantes": True}, f, statut=409)
    e.op("M30.5", {"groupes": [{"observations": [9], "dependance": "abc"}], "pieces_suffisantes": False}, f, statut=422)
