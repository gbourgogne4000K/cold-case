"""X07 : aucun sujet oublié, un objet suivi d'une liste à l'autre, et une trace retenue qui arrive jusqu'aux scénarios. Affaire inventée."""
import json

import pytest

from backend.modules.x07_couverture import SUJETS, rapprocher
from tests.agents.outils import Observateur, file_vide, lancer, run, vider  # noqa: F401


PIECES = {
    "recit.txt": "Le passeur parle longuement de la brume.\nIl dit avoir vu un homme.\nIl dit ensuite avoir vu deux hommes.\nIl parle du vent, du bac et de sa fatigue.\n",
    "saisie.txt": "Article 1 : lanterne cabossée.\nArticle 2 : clé rouillée à anneau.\nArticle 3 : corde de chanvre.\n",
    "greffe.txt": "Scellé 4 : corde de chanvre.\nScellé 5 : clef rouillée, anneau tordu.\nScellé 6 : gant de laine.\n"}


@pytest.fixture
def affaire(client):
    for n, t in PIECES.items():
        client.importer(n, t, droit="autorise", transmissible=True)
    return client


def lignes(**autres):
    base = {s: {"sujet": s, "abandon": "aucune pièce du dossier n'en parle"} for s in SUJETS}
    base |= {"actes": {"sujet": "actes", "question": "Qu'a-t-on fait au quai, et dans quel ordre ?", "scenario": True},
             "traces_et_objets": {"sujet": "traces_et_objets", "question": "D'où vient la clé rouillée ?", "scenario": True, "appuis": ["S002@1:l2", "S003@1:l2"]},
             "temoins": {"sujet": "temoins", "question": "Que peut avoir vu le passeur ?", "appuis": ["S001@1:l2"]}}
    return [x for x in ({**base, **autres}).values() if x]


@pytest.mark.recette("X07")
@pytest.mark.couvre("X07.1")
def test_chaque_sujet_a_une_question_ou_un_motif(affaire):
    c = affaire
    r = c.op("X07.1", {"lignes": lignes(apres=None, acces={"sujet": "acces"})})
    assert r["etat_operation"] == "partielle" and r["sections"]["1"]["sortie"]["vides"] == ["acces", "apres"]
    r = c.op("X07.1", {"lignes": lignes()}, r["code"])
    assert r["etat_operation"] == "realisee" and len(r["sections"]["1"]["sortie"]["lignes"]) == 11 and r["alertes"] == []
    assert "S002@1:l2" in json.dumps(r["vues"])


@pytest.mark.limite("X07.1")
def test_abandon_vide_ou_trop_etroit(affaire):
    c = affaire
    c.op("X07.1", {"lignes": [{"sujet": "acces", "abandon": "non"}]}, statut=422)
    c.op("X07.1", {"lignes": [{"sujet": "acces", "question": "Qui avait la clé ?", "abandon": "aucune pièce n'en parle"}]}, statut=422)
    c.op("X07.1", {"lignes": [{"sujet": "acces", "question": "a ?"}, {"sujet": "acces", "question": "b ?"}]}, statut=422)
    r = c.op("X07.1", {"lignes": lignes(actes={"sujet": "actes", "question": "Que s'est-il passé ?"})})
    assert "dont les actes" in r["alertes"][0]


def _listes():
    return [{"nom": "saisie", "articles": [{"citation": f"S002@1:l{i}", "numero": str(i), "description": d} for i, d in enumerate(("lanterne cabossée", "clé rouillée à anneau", "corde de chanvre"), 1)]},
            {"nom": "greffe", "articles": [{"citation": f"S003@1:l{i}", "numero": str(i + 3), "description": d} for i, d in enumerate(("corde de chanvre", "clef rouillée, anneau tordu", "gant de laine"), 1)]}]


@pytest.mark.couvre("X07.2")
def test_objet_suivi_malgre_un_ordre_et_un_nom_differents(affaire):
    s = affaire.op("X07.2", {"listes": _listes()}, affaire.op("X07.1", {"lignes": lignes()})["code"])["sections"]["2"]["sortie"]
    couples = {(c["a"]["description"], c["b"]["description"]): c for c in s["correspondances"]}
    assert set(couples) == {("clé rouillée à anneau", "clef rouillée, anneau tordu"), ("corde de chanvre", "corde de chanvre")}
    assert all(c["statut"] == "a_confirmer" for c in couples.values())
    assert {x["description"] for x in s["sans_correspondance"]} == {"lanterne cabossée", "gant de laine"}


@pytest.mark.limite("X07.2")
def test_un_meme_numero_ne_suffit_pas(affaire):
    a = [{"numero": "1", "description": "lanterne"}, {"numero": "2", "description": "corde"}, {"numero": "3", "description": "gant"}]
    b = [{"numero": "1", "description": "montre"}, {"numero": "2", "description": "corde"}]
    assert [(x["a"], x["b"]) for x in rapprocher(a, b)] == [(1, 1)]   # le premier numéro désigne deux objets différents
    affaire.op("X07.2", {"listes": [_listes()[0], _listes()[0]]}, statut=422)


@pytest.mark.couvre("X07.3")
@pytest.mark.limite("X07.3")
def test_seule_une_personne_decide_et_rien_ne_fusionne(affaire, compte):
    c = affaire
    f = c.op("X07.2", {"listes": _listes()})["code"]
    an = compte()
    c.envoyer("PUT", "/members", {"login": an.login, "role": "analyste"})
    an.case = c.case
    an.op("X07.3", {"decisions": [{"id": "c1", "decision": "meme_objet", "motif": "même anneau"}]}, f, statut=403)
    c.op("X07.3", {"decisions": [{"id": "c9", "decision": "meme_objet", "motif": "même anneau"}]}, f, statut=422)
    r = c.op("X07.3", {"decisions": [{"id": "c1", "decision": "meme_objet", "motif": "même anneau"}]}, f)
    assert r["etat_operation"] == "partielle" and r["sections"]["3"]["sortie"]["restent"] == ["c2"] and r["crees"] == []


def _m37(c, sujet, objet_):
    f = None
    for k, d in ((1, {"question": "D'où vient-elle ?", "proposition": "Elle vient du bac", "contraire": "Elle vient d'ailleurs", "objet": objet_, "lieu": "quai", "periode": "soir", "sujet": sujet}),
                 (2, {"dimensions": [{"nom": "origine", "valeurs": ["bac", "ailleurs"], "change_prediction": "registre du bac"}]})):
        f = c.op(f"M37.{k}", d, f)["code"]
    return f


@pytest.mark.couvre("X07.4")
@pytest.mark.limite("X07.4")
def test_bilan_dit_ce_qui_manque(affaire):
    c = affaire
    f = c.op("X07.1", {"lignes": lignes()})["code"]
    m = c.op("X07.4", {}, f)["sections"]["4"]["sortie"]["manques"]
    assert any("deux sujets" in x for x in m) and any("les traces et les objets" in x for x in m)
    _m37(c, "actes", "barque"), _m37(c, "traces_et_objets", "clé")
    r = c.op("X07.4", {}, f)
    assert r["etat_operation"] == "realisee" and r["sections"]["4"]["sortie"]["manques"] == []


def test_l_etude_deroule_un_arbre_par_sujet_retenu(affaire):
    """La trace matérielle est portée jusqu'aux scénarios, même si le témoin occupe toutes les pages."""
    c = affaire
    c.op("X07.1", {"lignes": lignes()})
    with Observateur() as vu:
        r = lancer(c, "/AUDIT_COMPLET", enchainer=True, modules=["M37", "M51"], concurrence=4)
        vider()
    qs = [q["contrat"] for q in vu.requetes if q["contrat"]["role_id"] == "R11"]
    assert {(q["sujet_de_couverture"], q["question"]) for q in qs} == {("actes", "Qu'a-t-on fait au quai, et dans quel ordre ?"), ("traces_et_objets", "D'où vient la clé rouillée ?")}
    assert [v["nom"] for v in run(c, r["code"])["plan"]["vagues"]][:1] == ["Scénarios"]


def test_la_couverture_precede_les_scenarios(affaire):
    p = affaire.post("/plans", {"commande": "/AUDIT_COMPLET", "enchainer": True, "fournisseur": "simule"})
    noms = [v["nom"] for v in p["vagues"]]
    ops = {v["nom"]: v["operations"] for v in p["vagues"]}
    assert noms.index("Couverture") < noms.index("Scénarios") and ops["Couverture"] == ["X07.1", "X07.2"]
    assert {"X01.1", "X02.1"} <= set(ops["Épreuves"]) and {"X07.3", "X07.4"} <= set(p["decisions_humaines"])
    assert len({o for x in ops.values() for o in x if o[0] == "M"} | {o for o in p["decisions_humaines"] if o[0] == "M"}) == 260


def test_une_demande_sans_reponse_proposee_par_un_agent(affaire):
    """X01 se demande par son nom. L'agent propose, rien ne s'enregistre seul."""
    with Observateur() as vu:
        lancer(affaire, "/PISTES", modules=["X01"])
        vider()
    q = vu.requetes[0]["contrat"]
    assert q["role_id"] == "R02" and q["operation_ids"] == [f"X01.{k}" for k in range(1, 5)] and affaire.get("/modules/X01")["fiches"] == []


def test_aucune_synthese_ne_finit_avec_un_sujet_vide(affaire):
    """Affaire au témoin bavard : tant que la trace matérielle n'est pas passée par les scénarios et la conclusion, la synthèse reste à finir."""
    from tests.modules.outils import hypothese
    c = affaire
    hypothese(c, "La clé vient du bac"), hypothese(c, "La clé vient d'ailleurs")
    c.op("X07.1", {"lignes": lignes(apres=None)})

    def conclure(appui):
        f = None
        for k, d in ((1, {"propositions": [{"texte": "Un objet a été déposé sur le quai.", "marque": "Pièce", "appuis": [appui], "objection": "provenance inconnue"}], "rivale": "H02", "desaccord": "la provenance"}),
                     (2, {"action": "Demander le registre du bac", "document": "registre du bac", "responsable": "greffe", "changerait": "la provenance de la clé", "limite": "registre incomplet"}),
                     (3, {"attributions": [{"acte": "déposer la clé"}]}), (4, {"incertitudes": ["provenance"]}), (5, {"resume": "Un objet a été déposé. L'identité reste indéterminée."})):
            r = c.op(f"M51.{k}", d, f)
            f = r["code"]
        return r["etat_operation"], r["sections"]["5"]["motif"]
    etat, motif = conclure("S001@1:l2")
    assert etat == "partielle" and "ce qui suit" in motif and "deux sujets" in motif and "aucune des traces" in motif
    c.op("X07.1", {"lignes": lignes()})
    _m37(c, "actes", "barque"), _m37(c, "traces_et_objets", "clé")
    assert conclure("S001@1:l2")[0] == "partielle"            # le témoin seul ne suffit pas
    assert conclure("S002@1:l2") == ("realisee", "")           # la clé est dans la conclusion
