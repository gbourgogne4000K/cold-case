"""M44 : sélection, critères préalables, extraits prêtés, origine commune, absence de lien."""
import json

import pytest

from tests.agents.outils import file_vide, Observateur, lancer, vider  # noqa: F401
from tests.analysis.vues import verifier_vues
from tests.modules.outils import hypothese

DEPECHE = "la barque sans nom glissait vers le large"


def _code(c):
    return c.get("")["code"]


@pytest.fixture
def trois(compte):
    """Trois dossiers, trois responsables. Le troisième n'autorise rien."""
    a, b, x = compte(), compte(), compte()
    for c in (a, b, x):
        c.dossier()
    a.importer("a1.txt", f"Dépêche : {DEPECHE}.\nLe départ a lieu à l'aube.\n", producteur="Agence")
    a.importer("a2.txt", "Registre du port, vérifié.\n", producteur="Agence")
    b.importer("b1.txt", f"Un témoin répète que {DEPECHE}.\nLe départ a lieu de nuit.\nDétail privé OCELOT.\n")
    x.importer("x1.txt", f"Troisième dossier CASOAR, {DEPECHE}.\n")
    a.aut = a.post("/autorisations-comparaison", {"destinataire": _code(a), "refs": ["S001@1:l1", "S001@1:l2"], "motif": "comparaison"})["code"]
    b.aut = b.post("/autorisations-comparaison", {"destinataire": _code(a), "refs": ["S001@1:l1", "S001@1:l2"], "motif": "comparaison"})["code"]
    return a, b, x


def _cadre(a, b, fiche=None, **kw):
    return a.op("M44.2", {"affaires": [_code(b)], "criteres": [{"id": "formule", "libelle": "Formule employée"}, {"id": "moment", "libelle": "Moment du départ"}], "periode": "une année", "corpus": "départs signalés",
                          "selection": "cité dans la presse", **kw}, fiche)["code"]


def _extraits(a, b):
    return [{"cle": "a1", "dossier": _code(a), "autorisation": a.aut, "ref": "S001@1:l1"}, {"cle": "b1", "dossier": _code(b), "autorisation": b.aut, "ref": "S001@1:l1"}]


FORMULE = {"critere": "formule", "a": "a1", "b": "b1", "verdict": "semblable", "description": "même phrase", "expression": "barque sans nom"}


@pytest.mark.recette("M44")
@pytest.mark.couvre("M44.2", "M44.3", "M44.4", "M44.5")
def test_expression_de_depeche_dependante(trois):
    a, b, x = trois
    f = _cadre(a, b)
    r = a.op("M44.3", {"extraits": _extraits(a, b), "constats": [FORMULE, {"critere": "moment", "a": "a1", "b": "b1", "verdict": "different", "description": "aube, puis nuit"}]}, f)
    s = r["sections"]["3"]["sortie"]
    assert r["etat_operation"] == "realisee" and s["constats"][0]["comptage"]["par_extrait"] == {"a1": 1, "b1": 1} and s["bilan"] == {"semblable": 1, "different": 1, "non_comparable": 0}
    assert any("mot pour mot" in t and DEPECHE in t for t in r["alertes"])
    r = a.op("M44.4", {"origines": [{"extrait": "a1", "expression": DEPECHE, "reprises": ["b1"]}], "rapprochements_tentes": 4}, f)
    s = r["sections"]["4"]["sortie"]
    assert s["constats"][0]["statut"] == "dependant" and s["ressemblances_hors_reprise"] == 0 and s["rapprochements_tentes"] == 4
    e = a.op("M44.5", {"hypothese_de_lien": "Même auteur", "verification": "S002@1:l1", "test_specifique": "comparer les registres"}, f, statut=422)
    assert "même origine" in e["erreur"]["message"]
    r = a.op("M44.5", {}, f)
    assert r["sections"]["5"]["sortie"]["statut"] == "comparaison_consignee_sans_lien" and r["crees"] == []
    relue = a.get(f"/fiches/{f}")
    texte = json.dumps(relue, ensure_ascii=False) + json.dumps(a.get(f"/fiches/{f}/extraits-compares"), ensure_ascii=False)
    assert "CASOAR" not in texte and "OCELOT" not in texte and _code(x) not in texte and "témoin répète" in texte and "témoin répète" not in json.dumps(relue, ensure_ascii=False)
    verifier_vues(relue["vues"], "tableau", "texte")
    # Rien n'a été écrit ni montré dans les deux autres dossiers, et aucun agent ne reçoit les extraits prêtés.
    assert all(c.get("/modules/M44")["fiches"] == [] for c in (b, x)) and x.get("/autorisations-comparaison") == {"accordees": [], "recues": []}
    with Observateur() as vu:
        lancer(a, "/CONTRE", modules=["M44", "M41"])
        vider()
    assert vu.requetes and all(m not in vu.texte() for m in ("CASOAR", "OCELOT", "témoin répète"))


@pytest.mark.couvre("M44.1")
def test_audit_de_selection(trois):
    a = trois[0]
    h = hypothese(a, "Branche jamais documentée")
    r = a.op("M44.1", {"choix": [{"source": "S001", "motif": "reçue en premier"}], "cadrage": ["Qui a vu la barque ?"], "premier_recit": "S001@1:l1"})
    s = r["sections"]["1"]["sortie"]
    assert r["etat_operation"] == "partielle" and s["non_choisies"] == ["S002"] and s["hypotheses_sans_piece"] == [h] and s["compte"] == {"choisies": 1, "accessibles": 2}
    r = a.op("M44.1", {"choix": [{"source": "S001", "motif": "reçue en premier"}, {"source": "S002", "motif": "registre"}], "cadrage": ["Qui a vu la barque ?"], "premier_recit": "S001@1:l1",
                       "negligees": [{"libelle": "Départ volontaire", "hypothese": h}]})
    assert r["etat_operation"] == "realisee" and "Agence" in r["alertes"][0]


@pytest.mark.limite("M44.1", "M44.2", "M44.3", "M44.4", "M44.5")
def test_refus_des_rapprochements(trois):
    a, b, x = trois
    a.op("M44.1", {"choix": [{"source": "S009", "motif": "absente"}], "cadrage": ["Quoi ?"], "premier_recit": "S001@1:l1"}, statut=404)
    f = _cadre(a, b)
    ex = _extraits(a, b)
    intrus = {"cle": "x1", "dossier": _code(x), "autorisation": "AUT01", "ref": "S001@1:l1"}
    assert "affaires retenues" in a.op("M44.3", {"extraits": [*ex, intrus], "constats": [FORMULE]}, f, statut=422)["erreur"]["message"]
    f2 = a.op("M44.2", {"affaires": [_code(b), _code(x), "DOS-9999"], "criteres": [{"id": "formule", "libelle": "Formule"}], "periode": "une année", "corpus": "presse", "selection": "au hasard"})["code"]
    reponses = [a.op("M44.3", {"extraits": [*ex, {**intrus, "dossier": d}], "constats": [FORMULE]}, f2, statut=404)["erreur"] for d in (_code(x), "DOS-9999")]
    assert reponses[0]["message"] == reponses[1]["message"] and "CASOAR" not in json.dumps(reponses)
    non_prete = [ex[0], {**ex[1], "ref": "S001@1:l3"}]
    assert "non autorisé" in a.op("M44.3", {"extraits": non_prete, "constats": [FORMULE]}, f, statut=404)["erreur"]["message"]
    assert "rareté est inconnue" in a.op("M44.3", {"extraits": ex, "constats": [{**FORMULE, "frequence": "rare_documente"}]}, f, statut=422)["erreur"]["message"]
    r = a.op("M44.3", {"extraits": ex, "constats": [FORMULE]}, f)
    assert r["etat_operation"] == "partielle" and "moment" in r["sections"]["3"]["motif"]
    assert "ne changent plus" in a.op("M44.2", {"affaires": [_code(b)], "criteres": [{"id": "autre", "libelle": "Autre critère"}], "periode": "une année", "corpus": "départs", "selection": "après coup"}, f, statut=422)["erreur"]["message"]
    assert "ne figure pas" in a.op("M44.4", {"origines": [{"extrait": "a1", "expression": "mots absents", "reprises": ["b1"]}], "rapprochements_tentes": 1}, f, statut=422)["erreur"]["message"]
    a.op("M44.4", {"rapprochements_tentes": 1}, f)
    assert a.op("M44.5", {"hypothese_de_lien": "Même barque"}, f, statut=409)["erreur"]["code"] == "en_attente"
    assert a.op("M44.5", {"hypothese_de_lien": "Même barque", "verification": "S002@1:l1"}, f)["sections"]["5"]["sortie"]["statut"] == "consignee_sans_priorite"
    r = a.op("M44.5", {"hypothese_de_lien": "Même barque", "verification": "S002@1:l1", "test_specifique": "immatriculation"}, f)
    assert r["sections"]["5"]["sortie"]["proposes"] == ["Même barque"] and r["sections"]["5"]["sortie"]["valides"] == []
    # Le responsable de l'autre dossier se reprend : les textes ne se lisent plus.
    b.post(f"/autorisations-comparaison/{b.aut}/retrait", {"motif": "accord retiré"})
    lus = {e["cle"]: e for e in a.get(f"/fiches/{f}/extraits-compares")["extraits"]}
    assert lus["a1"]["disponible"] and not lus["b1"]["disponible"] and lus["b1"]["texte"] is None
    a.op("M44.3", {"extraits": ex, "constats": [FORMULE]}, f, statut=404)
