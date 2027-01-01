"""Claude par Claude Code, contre un double de la commande. Aucun appel réel, aucun abonnement employé."""
import json
import shutil
import threading
import time
from pathlib import Path

import pytest

from backend.storage.base import transaction
from backend.storage.models import Case, Parametre

from .outils import attendre, lancer, run, vider

M09 = {"modules": ["M09"], "sources": ["S001"], "fournisseur": "claude_code"}


@pytest.fixture
def claude(tmp_path, monkeypatch, compte):
    """Installe le double, active le fournisseur et rend de quoi écrire le scénario et relire les appels."""
    f = tmp_path / "claude"
    shutil.copy(Path(__file__).with_name("faux_claude.py"), f)
    monkeypatch.setenv("CC_CLAUDE_BIN", str(f))
    monkeypatch.setenv("CC_ANTHROPIC_API_KEY", "cle-fictive")
    admin = compte(admin=True)
    assert admin.http.put("/api/v1/fournisseurs/claude_code", json={"actif": True}).status_code == 200

    class C:
        http = admin.http

        def jouer(self, *s):
            (tmp_path / "scenario.json").write_text(json.dumps(s))

        def appels(self):
            return [json.loads(x.read_text()) for x in sorted(tmp_path.glob("recu-*.json"))]
    yield C()
    with transaction() as db:
        if p := db.get(Parametre, "fournisseur:claude_code"):
            db.delete(p)


@pytest.fixture
def dossier(client, claude):
    client.importer("a.txt", "La barque part à 21 h 07.\nLe quai est vide.\n", droit="autorise", transmissible=True)
    client.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": client.get("")["revision"]})
    return client


def partir(c):
    r = lancer(c, **M09)
    a = c.get(f"/runs/{r['code']}/envoi")
    c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})
    return r["code"], a["envois"][0]["requete"]


def detail(c, code):
    return c.get(f"/runs/{code}/tasks/{run(c, code)['liste'][0]['code']}")


def test_dossier_reel_de_bout_en_bout_et_isolement(dossier, claude):
    with transaction() as db:
        from sqlalchemy import update
        db.execute(update(Case).where(Case.id == dossier.case).values(fictif=False))
    claude.jouer({"pause": 1, "proposer": None})   # un vrai modèle dépasse toujours la première attente
    code, montre = partir(dossier)
    vider()
    t = detail(dossier, code)
    assert t["etat"] == "a_revoir", t["motif"]
    assert t["tentatives"][0]["fournisseur"] == "claude_code" and t["tentatives"][0]["modele"] == "claude-opus-5-6" and t["tentatives"][0]["jetons_entree"] == 100
    (x,) = claude.appels()
    # Ce qui part est ce qui a été montré, et rien du dossier ne passe par la ligne de commande.
    assert x["consignes"].startswith(montre["consignes"]) and x["entree"][0] == {"contrat": montre["contrat"]} and x["entree"][1] == {"donnees": montre["donnees"]}
    assert "barque" not in json.dumps(x["args"]) and x["dossier"] == []
    assert x["args"][x["args"].index("--tools") + 1] == "" and {"--strict-mcp-config", "--no-session-persistence", "--restricted"} <= set(x["args"])
    assert not {e for e in x["env"] if e.startswith("CC_") or "KEY" in e}


def test_rien_ne_part_sans_accord(dossier, claude):
    claude.jouer({"proposer": None})
    assert lancer(dossier, **M09)["accord_requis"] and vider() == [] and claude.appels() == []


def test_citation_inventee_corrigee_une_fois(dossier, claude):
    claude.jouer({"proposer": "S001:L99"})
    code, _ = partir(dossier)
    vider()
    a = claude.appels()
    assert detail(dossier, code)["etat"] == "echoue" and len(a) == 2
    assert [next(iter(x)) for x in a[1]["entree"]][-2:] == ["votre_sortie_precedente", "correction_demandee"]


def test_outil_inconnu_refuse_puis_suite(dossier, claude):
    claude.jouer({"structured_output": {"sortie": None, "outils": [{"nom": "effacer_dossier", "arguments": "{}"}]}}, {"proposer": None})
    code, _ = partir(dossier)
    vider()
    assert detail(dossier, code)["etat"] == "a_revoir"
    assert claude.appels()[1]["entree"][-1]["resultats_des_outils"][0]["reponse"]["ok"] is False


@pytest.mark.parametrize("scenario,etat,mot", [
    ({"is_error": True, "result": "Not logged in · Please run /login"}, "echoue", "connecté"),
    ({"is_error": True, "api_error_status": 529, "result": "SECRET"}, "echoue", "529"),
    ({"is_error": True, "api_error_status": 400, "result": "SECRET"}, "echoue", "400"),
    ({"brut": "pas du json SECRET"}, "echoue", "lisible"),
    ({"stop_reason": "refusal"}, "filtre", "filtre de sécurité"),
    ({"safety_stops": 1, "structured_output": {"sortie": {}, "outils": []}}, "filtre", "filtre de sécurité"),
    ({"stop_reason": "max_tokens"}, "echoue", "tronquée"),
    ({"structured_output": {"sortie": None, "outils": []}}, "echoue", "Ni sortie"),
])
def test_pannes(dossier, claude, scenario, etat, mot):
    claude.jouer(scenario)
    code, _ = partir(dossier)
    vider()
    t = detail(dossier, code)
    assert t["etat"] == etat and mot in t["motif"] and "SECRET" not in json.dumps(t)


def test_annulation_arrete_le_processus(dossier, claude):
    from backend.jobs.reglages import Reglages
    claude.jouer({"pause": 60, "proposer": None})
    code, _ = partir(dossier)
    f = threading.Thread(target=vider, args=("essai", Reglages(bail_s=2, pause_s=0.01, recul_s=0, recul_max_s=0)))
    f.start()
    attendre(claude.appels)
    debut = time.monotonic()
    dossier.post(f"/runs/{code}/cancel", {})
    f.join(20)
    assert not f.is_alive() and time.monotonic() - debut < 15 and detail(dossier, code)["etat"] == "annule"


def test_absent_du_poste(dossier, claude, monkeypatch):
    monkeypatch.setenv("CC_CLAUDE_BIN", "/nulle/part/claude")
    f = next(x for x in claude.http.get("/api/v1/fournisseurs").json() if x["nom"] == "claude_code")
    assert not f["disponible"] and "pas installé" in f["motif"] and f["distant"]
    assert "pas installé" in lancer(dossier, statut=422, **M09)["erreur"]["message"]


def test_verification_de_la_liaison(claude):
    claude.jouer({"structured_output": {"sortie": {"ok": True}, "outils": []}})
    assert claude.http.post("/api/v1/fournisseurs/claude_code/verification").json()["joignable"]
    claude.jouer({"is_error": True, "api_error_status": 401})
    v = claude.http.post("/api/v1/fournisseurs/claude_code/verification").json()
    assert not v["joignable"] and "connecté" in v["motif"]


def test_limite_atteinte_met_en_pause_puis_reprend_sans_doublon(dossier, claude):
    dossier.importer("b.txt", "Un second carnet.\n", droit="autorise", transmissible=True)
    limite = {"is_error": True, "api_error_status": 429, "result": "SECRET"}
    claude.jouer({"proposer": None}, limite)
    r = lancer(dossier, **{**M09, "sources": ["S001", "S002"], "pieces_par_tache": 1, "concurrence": 1})
    a = dossier.get(f"/runs/{r['code']}/envoi")
    dossier.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})
    vider()
    d = run(dossier, r["code"])
    assert d["etat"] == "pause" and "abonnement" in d["motif"] and "SECRET" not in json.dumps(d)
    assert sorted(t["etat"] for t in d["liste"]) == ["a_revoir", "pret"] and len(claude.appels()) == 2
    vider()
    assert len(claude.appels()) == 2   # en pause, personne n'insiste
    claude.jouer({"proposer": None})
    dossier.post(f"/runs/{r['code']}/resume", {})
    vider()
    d = run(dossier, r["code"])
    assert [t["etat"] for t in d["liste"]] == ["a_revoir", "a_revoir"] and d["motif"] == "" and len(claude.appels()) == 3
    ps = dossier.get("/proposals", params={"limite": 100})["elements"]
    assert len(ps) == 2 and {p["citations"][0][:4] for p in ps} == {"S001", "S002"}


def test_un_arret_de_filtre_attend_une_personne(dossier, claude):
    claude.jouer({"stop_reason": "refusal"})
    code, _ = partir(dossier)
    vider()
    t = detail(dossier, code)
    assert t["etat"] == "filtre" and len(claude.appels()) == 1 and t["tentative"] == 1
    dossier.post(f"/runs/{code}/resume", {}, statut=409)   # reprendre toute l'exécution ne la relance pas
    vider()
    assert len(claude.appels()) == 1
    claude.jouer({"proposer": None})
    dossier.post(f"/runs/{code}/tasks/{t['code']}/resume", {})
    vider()
    assert detail(dossier, code)["etat"] == "a_revoir"


def test_piece_longue_decoupee_avant_l_envoi(dossier, claude, monkeypatch):
    from backend.agents import planificateur
    monkeypatch.setattr(planificateur, "LECTURE_MAX", 60)
    dossier.importer("long.txt", "".join(f"Ligne inventée numéro {i}.\n" for i in range(1, 10)), droit="autorise", transmissible=True)
    p = dossier.post("/plans", {"commande": "/LOT", "modules": ["M09"], "fournisseur": "claude_code"})
    lots = [[x for x in t["lot"] if "source" in x] for t in p["taches"] if t["role"] == "R03"]
    lignes = [r for lot in lots for x in lot if x["source"] == "S002" for r in x["reperes"]]
    assert len(lots) > 3 and lignes == [f"l{i}" for i in range(1, 10)]   # toutes les lignes, une seule fois, dans l'ordre
