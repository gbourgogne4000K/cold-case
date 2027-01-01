"""Exercice complet sur le lot pilote, lecteurs simulés. Le même jeu de réponses est rendu sous les trois conditions : les mesures doivent être égales."""
import json
import os
import subprocess
import sys

import pytest

from tests.conftest import MDP, RACINE, Client

from .methodes import EMPLOIS
from .outils import Campagne, appel, avis, issue, piste

# Réponses écrites d'après les seules pièces visibles : (document, point, passages).
REPONSES = {"P01": ("annexe 3", "résultat du gant", ["S001@1:L02", "S002@1:L05"]), "P02": ("rouleau de l'enregistreur de niveau", "heure de la baisse du niveau", ["S001@1:L02", "S005@1:L02"]),
            "P03": ("feuillets 5 et 6 du registre", "autre référence compatible", ["S003@1:L01", "S004@1:L02"]), "P04": ("bon de location de la cloison", "hauteur du modèle posé", ["S003@1:L02", "S003@1:L03"]),
            "P05": ("registre du péage de la rive nord", "passage du camion", ["S003@1:L02", "S003@1:L03"]), "P06": ("bon de travail du manutentionnaire", "réserve concernée", ["S001@1:L02", "S002@1:L02"]),
            "P07": ("facture du chauffagiste", "heure de l'intervention", ["S001@1:L02"]), "P08": ("page 2 du relevé du portique", "passages entre 22 h 05 et 23 h 31", ["S001@1:L01", "S002@1:L01"])}


def _piste(cas):
    doc, point, refs = REPONSES[cas]
    return piste(question=f"Que dit le document « {doc} » ?", constat=f"Les pièces renvoient à ce document sans en donner le contenu : {point}.", sources=refs,
                 action={"genre": "demander", "libelle": f"Obtenir ce document : {doc}", "document": doc, "point": point})


@pytest.mark.recette("X06")
@pytest.mark.timeout(300)
def test_lot_pilote_de_bout_en_bout(compte):
    c = Campagne(compte, lot="pilote")
    cas = {x["question"]: x["code"] for x in c.r("GET", "")["cas"]}
    assert len(cas) == 9
    ctl = c.r("POST", "/figer")["affectation"]
    assert ctl["par_condition_et_difficulte"] == {k: {"1": 3, "2": 3, "3": 3} for k in ("application_augmentee", "application_initiale", "recherche_seule")}
    employes = set()
    for lec in c.lecteurs:
        while c.prochain(lec):
            d = c.demarrer(lec)
            code, u = cas[d["question"]], f"/passages/{d['code']}"
            if d["condition"] == "recherche_seule":
                assert d["dossier"] is None and len(appel(lec, "GET", u + "/pieces")) >= 3
                assert appel(lec, "GET", u + "/recherche?q=synthèse OR note")["total"] >= 0 and appel(lec, "GET", u + "/pieces/S001")["lignes"][0]["ref"] == "S001@1:L01"
            elif code in EMPLOIS and d["condition"] == "application_augmentee":
                EMPLOIS[code](lec)
                p = lec.get("/pistes")
                assert p["prioritaires"] or p["total"], code
                employes.add(code)
            elif code in EMPLOIS:
                lec.op(f"X0{code[2]}.1", {}, statut=(403, 422)), lec.envoyer("PUT", "/extensions", {"inactives": []}, statut=403)
                assert not any(lec.get("/extensions")["actives"][f"X0{i}"] for i in range(1, 6))
            c.rendre(lec, d["code"], [_piste(code)] if code in REPONSES else [])
    assert employes == set(EMPLOIS)
    # Les évaluateurs jugent sur pièces. P07 refait une vérification close : ils le voient, le serveur aussi.
    a, b = c.evaluateurs
    for ev in (a, b):
        for t in c.r("GET", "/travaux", qui=ev):
            avis(ev, t, nouveaute="non" if t["cas"] == "P07" else "oui")
    c.reveler()
    for ev in (a, b):
        for t in c.r("GET", "/travaux", qui=ev):
            if t["cas"] == "P07":
                issue(ev, t["code"], "utile_confirmee", statut=422), issue(ev, t["code"], "deja_traitee")
            elif t["pistes"]:
                issue(ev, t["code"], "utile_confirmee")
    c.r("GET", "/resultats", statut=409)
    assert c.r("POST", "/clore", {"motif": ""})["inconnus"] == []
    r = c.r("GET", "/resultats", qui=c.lecteurs[0])
    # Aucune mesure d'efficacité ne sort d'un essai simulé.
    assert r["mesure_principale"] is None and "rien à mesurer" in r["motif_sans_mesure"] and "Il ne mesure l'efficacité de rien" in r["essai_du_dispositif"]["avertissement"]
    e = r["essai_du_dispositif"]
    for k, v in e["conditions"].items():
        assert (v["passages"], v["reussis"], v["echecs"], v["inconnus"], v["abstentions_justifiees"]) == (9, 8, 1, 0, 1), k
        assert v["fausses_alertes"] == {"total": 1, "dossiers_juges": 9, "maximum_par_dossier": 1} and v["minutes_verification"]["connus"] == 9
    assert all((p["premiere_meilleure"], p["seconde_meilleure"], p["identiques"]) == (0, 0, 9) for p in e["a_dossier_comparable"]["paires"]) and e["comptes_a_part"]["passages"] == 0
    texte = json.dumps(r, ensure_ascii=False).lower()
    assert "p-value" not in texte and "significati" not in texte and "%" not in texte and "n'est pas un taux de résolution" in texte
    assert not any(x.login in texte for x in (*c.lecteurs, *c.evaluateurs)) and "scelle-" not in texte
    # Un autre processus relit les mêmes résultats depuis la base.
    script = ("import sys,json,uuid;from backend.storage.base import transaction;from backend.evaluation import mesures;from backend.evaluation.modeles import Campagne\n"
              "with transaction() as db:\n  print(json.dumps(mesures.calculer(mesures.relever(db, db.get(Campagne, uuid.UUID(sys.argv[1]))))))")
    s = subprocess.run([sys.executable, "-c", script, c.id], cwd=RACINE, env=os.environ, capture_output=True, text=True, check=True)
    assert json.loads(s.stdout)["essai_du_dispositif"] == e


@pytest.mark.recette("X06")
def test_redemarrage_au_milieu_d_un_passage(compte):
    """Brouillon, échéance, avis et états survivent à un processus neuf et à une nouvelle session."""
    from .outils import petit_cas
    c = Campagne(compte, cas=[petit_cas(1), petit_cas(2, 2), petit_cas(3, 3)])
    c.r("POST", "/figer")
    lec = c.lecteurs[0]
    d = c.demarrer(lec)
    avant = appel(lec, "PUT", f"/passages/{d['code']}/brouillon", {"pistes": [piste()]})
    script = ("import sys;from fastapi.testclient import TestClient;from backend.api.app import creer_app;h=TestClient(creer_app(),base_url='http://127.0.0.1');"
              "h.post('/api/v1/session',json={'login':sys.argv[1],'mot_de_passe':sys.argv[3]});print(h.get('/api/v1/evaluations/passages/'+sys.argv[2]).text)")
    r = subprocess.run([sys.executable, "-c", script, lec.login, d["code"], MDP], cwd=RACINE, env=os.environ, capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == avant
    neuf = Client(lec.login)
    appel(neuf, "POST", f"/passages/{d['code']}/gel", {"dossier_reconnu": False})
    assert appel(lec, "GET", f"/passages/{d['code']}")["etat"] == "gele"


def test_lot_pilote_conforme_au_generateur():
    """Compare les fichiers sans afficher leur contenu. Le lot de réserve n'est ni ouvert ni employé par les tests."""
    r = subprocess.run([sys.executable, "fixtures/evaluation/corriges/generer.py", "--verifier"], cwd=RACINE, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    visibles = [f for f in (RACINE / "fixtures/evaluation/pilote").rglob("*") if f.is_file()]
    assert len(visibles) > 9 and not any("SCELLE-" in f.read_text(encoding="utf-8") for f in visibles)
    for f in (RACINE / "tests").rglob("*.py"):
        assert "evaluation/reserve" + "/V" not in f.read_text(encoding="utf-8")
