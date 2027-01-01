"""M02 : statuts, cadre, codes et masques, transmission réévaluée, démarches réservées."""
import json
import uuid

import pytest
from sqlalchemy import select

from backend.storage.base import transaction
from backend.storage.models import Audit, Evenement, Manifeste, Parametre, User
from tests.agents.doubles import Double, flux_anthropic, sortie_m09
from tests.agents.outils import file_vide, vider  # noqa: F401
from tests.analysis.vues import verifier_vues


@pytest.fixture
def dossier(client):
    client.importer("a.txt", "Alice Martin a vu la barque à 21 h 07.\nSon numéro est le 06 11 22 33 44.\n", droit="autorise", transmissible=True, titre="Audition")
    client.importer("b.txt", "Le marqueur ZEPHYR figure ici.\n", droit="autorise", transmissible=True)
    client.importer("c.txt", "Pièce sans droit établi.\n")
    return client


@pytest.mark.couvre("M02.1", "M02.2", "M02.3", "M02.5")
def test_perimetre_complet_et_relu(dossier):
    c = dossier
    r = c.op("M02.1", {"qualifications": [
        {"source": "S001", "statut": "communiquee_avec_autorisation", "droits_connus": "Accord écrit du service"},
        {"source": "S002", "statut": "communiquee_avec_autorisation", "droits_connus": "Accord écrit du service"},
        {"source": "S003", "statut": "sous_restriction", "droits_connus": "inconnus"},
        {"libelle": "Rapport cité en page 4", "statut": "simple_mention", "droits_connus": "inconnus"}]})
    f = r["code"]
    docs = r["sections"]["1"]["sortie"]["documents"]
    assert [d["concorde"] for d in docs] == [True, True, False, True] and r["etat_operation"] == "partielle" and "S003" in r["sections"]["1"]["motif"]
    r = c.op("M02.2", {"date_arret": "2026-12-31", "langue": "fr", "fuseau": "UTC", "precision": "à la minute"}, f)
    s = r["sections"]["2"]["sortie"]
    assert s["inconnus"] == ["juridiction"] and s["ecarts"] == ["fuseau"] and not s["champs"]["juridiction"]["connu"]
    c.envoyer("PUT", "/correspondances", {"code": "P-01", "valeur": "Alice Martin"})
    r = c.op("M02.3", {"personnes": [{"code": "P-01", "qualite": "témoin"}], "masques": [{"ref": "S001@1:l2[18:32]", "nature": "coordonnees"}]}, f)
    s = r["sections"]["3"]["sortie"]
    assert r["etat_operation"] == "realisee" and s["personnes"][0]["concordance"] and s["a_examiner"] == []
    assert "Alice" not in json.dumps(r, ensure_ascii=False) and "06 11" not in json.dumps(r, ensure_ascii=False)
    r = c.op("M02.5", {"demarches": [{"libelle": "Lire le registre", "categorie": "consultation_documentaire"},
                                     {"libelle": "Interroger le gardien", "categorie": "acte_reserve_a_une_autorite", "responsable": c.login}]}, f)
    assert r["sections"]["5"]["sortie"]["reservees"] == ["Interroger le gardien"] and r["etat_operation"] == "realisee"
    relue = c.get(f"/fiches/{f}")
    assert set(relue["sections"]) == {"1", "2", "3", "5"}
    verifier_vues(relue["vues"], "tableau")


@pytest.mark.couvre("M02.4")
def test_apercu_exact_et_masque(dossier):
    c = dossier
    c.envoyer("PUT", "/correspondances", {"code": "P-01", "valeur": "Alice Martin"})
    c.op("M02.3", {"masques": [{"ref": "S001@1:l2[18:32]", "nature": "coordonnees"}]})
    r = c.op("M02.4", {"sources": ["S001"], "destination": "local", "finalite": "première lecture"})
    s = r["sections"]["4"]["sortie"]
    a = c.post("/apercu-contexte", {"sources": ["S001"], "role": "R03"})
    assert a["empreinte"] and [x["ref"] for x in a["fragments"]] == s["fragments"] == ["S001@1:l1", "S001@1:l2"] and s["substitutions"] == 2
    assert [x["texte"] for x in a["fragments"]] == ["P-01 a vu la barque à 21 h 07.", "Son numéro est le [coordonnées masquées]."]
    assert "Alice" not in json.dumps(a["requete"], ensure_ascii=False) and "Audition" not in json.dumps(a["requete"], ensure_ascii=False)
    assert "barque" not in json.dumps(r["sections"], ensure_ascii=False)


@pytest.mark.limite("M02.1", "M02.2", "M02.3", "M02.4", "M02.5")
def test_refus_du_perimetre(dossier):
    c = dossier
    e = c.op("M02.1", {"qualifications": [{"libelle": "Rapport cité", "statut": "archive_publique", "droits_connus": "public"}]}, statut=422)
    assert "simple mention" in e["erreur"]["message"]
    assert "Fuseau" in c.op("M02.2", {"fuseau": "Lune/Mer"}, statut=422)["erreur"]["message"]
    r = c.op("M02.3", {"personnes": [{"code": "P-09"}]})
    assert r["etat_operation"] == "partielle" and "P-09" in r["sections"]["3"]["motif"] and r["sections"]["3"]["sortie"]["a_examiner"][0]["ref"] == "S001@1:l2"
    c.op("M02.3", {"masques": [{"ref": "S001@1:l1-l2", "nature": "autre"}]}, statut=422)
    e = c.op("M02.4", {"sources": ["S003"], "destination": "relecteur", "finalite": "transmission"}, statut=422)
    assert "indéterminé" in e["erreur"]["message"] and e["erreur"]["details"]["refus"][0]["source"] == "S003"
    assert "traitement local" in c.op("M02.4", {"sources": ["S001"], "destination": "anthropic", "finalite": "analyse"}, statut=422)["erreur"]["message"]
    assert "Interroger" in c.op("M02.5", {"demarches": [{"libelle": "Interroger le voisin", "categorie": "consultation_documentaire"}]}, statut=422)["erreur"]["message"]
    assert c.op("M02.5", {"demarches": [{"libelle": "Prélever un échantillon", "categorie": "analyse_d_expert"}]})["etat_operation"] == "partielle"


@pytest.mark.limite("M02.3")
def test_concordance_reservee_au_responsable(dossier, compte):
    c, a = dossier, compte()
    c.envoyer("PUT", "/correspondances", {"code": "P-01", "valeur": "Alice Martin"})
    assert c.get("/correspondances") == [{"code": "P-01", "valeur": "Alice Martin"}]
    c.envoyer("PUT", "/members", {"login": a.login, "role": "analyste"})
    a.case = c.case
    a.get("/correspondances", statut=403)
    a.envoyer("PUT", "/correspondances", {"code": "P-01", "valeur": "x y"}, statut=403)
    with transaction() as db:
        traces = json.dumps([[e.donnees for e in db.scalars(select(Evenement).where(Evenement.case_id == uuid.UUID(c.case)))],
                             [x.objet for x in db.scalars(select(Audit).where(Audit.case_id == uuid.UUID(c.case)))]], ensure_ascii=False)
    assert "P-01" in traces and "Alice" not in traces


@pytest.mark.recette("M02")
@pytest.mark.couvre("M02.4")
@pytest.mark.transversal("Q05", "Q14")
def test_autorisation_retiree_apres_preparation(dossier, monkeypatch):
    """L'accord est donné, puis S002 perd son autorisation : la vraie requête sortante et les journaux ne portent rien d'elle."""
    c = dossier
    with Double(lambda corps, n: (200, flux_anthropic([{"type": "text", "text": json.dumps(sortie_m09(corps))}]))) as d:
        monkeypatch.setenv("CC_ANTHROPIC_API_KEY", "cle-fictive-de-test")
        monkeypatch.setenv("CC_ANTHROPIC_BASE_URL", d.adresse)
        with transaction() as db:
            db.merge(Parametre(nom="fournisseur:anthropic", valeur={"actif": True, "modele": "modele-essai"}))
        try:
            c.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": c.get("")["revision"]})
            f = c.op("M02.4", {"sources": ["S001", "S002"], "destination": "anthropic", "finalite": "première lecture"})
            assert "S002@1:l1" in f["sections"]["4"]["sortie"]["fragments"]
            r = c.post("/runs", {"commande": "/LOT", "modules": ["M09"], "sources": ["S001", "S002"], "pieces_par_tache": 1, "fournisseur": "anthropic"})
            assert r["accord_requis"] and vider() == [] and d.recues == []
            a = c.get(f"/runs/{r['code']}/envoi")
            assert "ZEPHYR" in json.dumps(a) and a["envoyable"]
            c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})
            c.post("/sources/S002/droits", {"transmissible": False, "motif": "autorisation retirée"})
            vider()
        finally:
            with transaction() as db:
                db.delete(db.get(Parametre, "fournisseur:anthropic"))
        assert len(d.recues) == 1 and "barque" in d.texte() and "ZEPHYR" not in d.texte() and "S002" not in d.texte()
        ts = {t["lot"][0]["source"]: t for t in c.get(f"/runs/{r['code']}")["liste"]}
        assert ts["S001"]["etat"] == "a_revoir" and ts["S002"]["etat"] == "attente_entree" and "S002" in ts["S002"]["motif"]
    c.post(f"/fiches/{f['code']}/recalcul", {"motif": "droits changés"})
    assert "transmission non autorisée" in c.op("M02.4", {"sources": ["S002"], "destination": "anthropic", "finalite": "essai"}, statut=422)["erreur"]["message"]
    with transaction() as db:
        cid = uuid.UUID(c.case)
        journaux = json.dumps([[e.donnees for e in db.scalars(select(Evenement).where(Evenement.case_id == cid))], [[x.action, x.objet] for x in db.scalars(select(Audit).where(Audit.case_id == cid))],
                               [m.fragments for m in db.scalars(select(Manifeste).where(Manifeste.case_id == cid))]], ensure_ascii=False)
        assert db.scalar(select(User.id).limit(1))
    assert "ZEPHYR" not in journaux and "cle-fictive" not in journaux
