"""Premier test du mandat : dossier, S001, passage, puis assertion retrouvée après redémarrage sur la bonne ligne."""
import os
import subprocess
import sys

import pytest

from tests.conftest import RACINE


def _assertion(c, ref="S001@1:L02", fiche=None):
    f = c.op("M09.1", {"citation": ref, "locuteur": "constat"})["code"]
    c.op("M09.2", {"propositions": [{"enonce": "Le franchissement est situé entre deux heures du port."}]}, f)
    c.op("M09.3", {"codages": [{"rang": 1, "nature": "mesure"}]}, f)
    c.op("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "ferme"}]}, f)
    return c.op("M09.5", {}, f)["crees"][0]


@pytest.mark.couvre("M09.1", "M09.2", "M09.5")
def test_assertion_retrouvee_apres_redemarrage(brumes):
    code = _assertion(brumes)
    # Un autre processus, sans aucun état partagé, relit la base.
    script = ("import sys,uuid;from backend.storage.base import transaction;from backend.storage.models import *;"
              "from backend.storage import depot;from backend.domain.contexte import Ctx\n"
              "with transaction() as db:\n"
              "  c=db.get(Case,uuid.UUID(sys.argv[1]));v=depot.objet(Ctx(db,c,None,'responsable'),sys.argv[2]);print(v.donnees['citation'],'|',v.donnees['extrait'])")
    r = subprocess.run([sys.executable, "-c", script, brumes.case, code], cwd=RACINE, env=os.environ, capture_output=True, text=True, check=True)
    ref, texte = r.stdout.strip().split(" | ")
    ligne = (RACINE / "fixtures/brumes/lot-01/S001.txt").read_text().splitlines()
    assert ref == "S001@1:L02"
    assert any(texte in x and "L02" in x for x in ligne)
    lu = brumes.get("/citation", params={"ref": ref})
    assert code in lu["usages"] and [x["repere"] for x in lu["contexte"] if x["cite"]] == ["L02"]


@pytest.mark.limite("M09.1")
@pytest.mark.transversal("Q08")
def test_citation_alteree_refusee(brumes):
    for ref, texte in (("S001@1:L09", None), ("S003@1:L01", "« J'ai reconnu la personne »"), ("S099@1:L01", None)):
        r = brumes.op("M09.1", {"citation": ref, "texte": texte}, statut=(404, 422))
        assert r["erreur"]["code"] in ("citation_invalide", "introuvable")
    assert brumes.get("/modules/M09")["fiches"] == []


@pytest.mark.recette("M09")
@pytest.mark.couvre("M09.3", "M09.4")
@pytest.mark.limite("M09.3", "M09.4")
def test_question_et_je_ne_sais_plus(client):
    client.importer("audition.txt", "L01 — Avez-vous vu la porte ouverte ?\nL02 — Je ne sais plus.")
    q = client.op("M09.1", {"citation": "S001@1:L01"})
    client.op("M09.2", {"propositions": [{"enonce": "La porte était ouverte"}]}, q["code"])
    client.op("M09.3", {"codages": [{"rang": 1, "nature": "observation"}]}, q["code"], statut=422)
    r = client.op("M09.1", {"citation": "S001@1:L02", "question": "S001@1:L01"})["code"]
    client.op("M09.2", {"propositions": [{"enonce": "Le répondant ne sait plus si la porte était ouverte"}]}, r)
    client.op("M09.3", {"codages": [{"rang": 1, "nature": "declaration"}]}, r)
    client.op("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "ne_sait_plus"}]}, r, statut=422)
    client.op("M09.4", {"attributs": [{"rang": 1, "polarite": "indeterminee", "certitude": "ne_sait_plus"}]}, r)
    client.op("M09.5", {}, r)
    a = client.get("/assertions")["elements"]
    assert [x["donnees"]["polarite"] for x in a] == ["indeterminee"]


def test_operation_dans_le_desordre_attend_avec_motif(client):
    client.importer("n.txt", "Une ligne")
    f = client.op("M09.1", {"citation": "S001@1:l1"})["code"]
    r = client.op("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "ferme"}]}, f, statut=409)
    assert r["erreur"]["code"] == "en_attente"
    e = {x["operation"]: x for x in client.get("/operations")}
    assert len(e) == 260 and e["M09.4"]["etat"] == "en_attente" and "M09.2" in e["M09.4"]["motif"] and e["M09.1"]["etat"] == "realisee"


@pytest.mark.limite("M09.2", "M09.5")
def test_propositions_hors_passage_et_sans_nature(client):
    client.importer("n.txt", "L01 — La lampe est allumée.")
    f = client.op("M09.1", {"citation": "S001@1:L01"})["code"]
    client.op("M09.2", {"propositions": [{"enonce": "La porte est ouverte", "fragment": "porte ouverte"}]}, f, statut=422)
    client.op("M09.2", {"propositions": [{"enonce": "La lampe est allumée", "fragment": "lampe est allumée"}]}, f)
    client.op("M09.5", {}, f, statut=409)
    client.op("M09.3", {"codages": [{"rang": 1, "nature": "observation"}]}, f)
    # Changer les propositions après coup remet le codage à l'examen.
    client.op("M09.2", {"propositions": [{"enonce": "Une lampe est allumée", "fragment": "lampe est allumée"}]}, f)
    assert {x["operation"]: x["etat"] for x in client.get("/operations")}["M09.3"] == "a_reexaminer"
