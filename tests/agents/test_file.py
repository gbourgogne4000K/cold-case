"""File durable : concurrence, jonction, baux, double livraison, annulation, budget, capacités, équité. Vrais travailleurs, vraie base."""
import threading
import uuid

import pytest
from sqlalchemy import func, select, text

from backend.agents import execution
from backend.jobs import file, traitements
from backend.jobs.file import Depot, Usage
from backend.jobs.reglages import Reglages
from backend.jobs.travailleur import Travailleur
from backend.storage.base import transaction
from backend.storage.models import Evenement, Execution, Proposition, Tache, Tentative

from .outils import (
    ATTENTE,
    VITE,
    Equipe,
    Observateur,
    attendre,
    lancer,
    modifier_tache,
    par_role,
    run,
    taches,
    vider,
)


@pytest.fixture
def dossier(client):
    client.importer("a.txt", "La barque part à 21 h 07.\nLe quai est vide.\n", droit="autorise")
    client.importer("b.txt", "Le feu est rouge ce soir.\n", droit="autorise")
    client.importer("c.txt", "Le registre est absent ce jour.\n", droit="autorise")
    return client


def _evenements(c, code):
    """(tâche, état) dans l'ordre durable des événements de l'exécution."""
    with transaction() as db:
        rid = db.scalar(select(Execution.id).where(Execution.case_id == uuid.UUID(c.case), Execution.code == code))
        return [(e.donnees["tache"], e.donnees["etat"]) for e in db.scalars(select(Evenement).where(Evenement.run_id == rid, Evenement.type == "tache").order_by(Evenement.id))]


@pytest.mark.transversal("Q01")
def test_deux_lectures_ensemble_jamais_trois_puis_jonction(dossier):
    """Trois travailleurs, trois tâches prêtes, deux places. La barrière ne s'ouvre que si deux tâches sont dedans ensemble."""
    c = dossier
    barriere, liberer, verrou = threading.Barrier(2, timeout=ATTENTE), threading.Event(), threading.Lock()
    dedans, maximum, entrees = set(), [0], []

    def retenir(r):
        nom = r.contrat["task_id"]
        with verrou:
            dedans.add(nom)
            entrees.append(r.contrat["role_id"])
            maximum[0] = max(maximum[0], len(dedans))
            premiers = len(entrees) <= 2
        if premiers:
            barriere.wait()          # franchie seulement si deux tâches sont en section active au même instant
            assert liberer.wait(ATTENTE)
        with verrou:
            dedans.discard(nom)
    with Observateur(retenir) as vu, Equipe(3):
        r = lancer(c, "/EXPLORER", modules=["M09", "M43", "M17"], concurrence=2)
        attendre(lambda: len(entrees) == 2 and barriere.n_waiting == 0 and not barriere.broken)
        # Les deux sont dedans. Un troisième travailleur est libre et une troisième tâche est prête : elle n'entre pas.
        assert file.reserver("surnuméraire", VITE) is None
        ts = par_role(c, r["code"])
        assert sorted(t["etat"] for k, t in ts.items() if k != "jonction") == ["actif", "actif", "pret"] and ts["jonction"]["etat"] == "planifie"
        assert len(run(c, r["code"])["travailleurs_actifs"]) == 2 and len(entrees) == 2
        liberer.set()
        attendre(lambda: run(c, r["code"])["etat"] in ("termine", "partiel"))
    assert maximum[0] == 2 and len(vu.requetes) == 3 and set(entrees) == {"R03", "R14", "R06"}
    ts, ev = par_role(c, r["code"]), _evenements(c, r["code"])
    depart = ev.index((ts["jonction"]["code"], "actif"))
    assert all(ev.index((ts[x]["code"], "a_revoir")) < depart for x in ("R03", "R14"))
    j = c.get(f"/runs/{r['code']}/tasks/{ts['jonction']['code']}")["resultat"]
    assert j["manquantes"] == [] and len(j["communs"]) == 3 and j["ecarts"] == [] and j["premiere_seule"] == j["seconde_seule"] == []


@pytest.mark.transversal("Q01")
def test_branche_independante_finit_avant_la_plus_lente(dossier):
    c, liberer = dossier, threading.Event()

    def retenir(r):
        if r.contrat["role_id"] == "R03":
            assert liberer.wait(ATTENTE)
    with Observateur(retenir), Equipe(2):
        r = lancer(c, "/EXPLORER", modules=["M09", "M43", "M17"])
        attendre(lambda: {par_role(c, r["code"])[x]["etat"] for x in ("R14", "R06")} == {"a_revoir"})
        ts = par_role(c, r["code"])
        assert ts["R03"]["etat"] == "actif" and ts["jonction"]["etat"] == "planifie"
        liberer.set()
        attendre(lambda: par_role(c, r["code"])["jonction"]["etat"] == "reussi")


@pytest.mark.transversal("Q02")
@pytest.mark.parametrize("ordre", [(0, 1), (1, 0)])
def test_correction_humaine_pendant_deux_lectures(dossier, ordre):
    """Deux travailleurs lisent la même révision, une personne corrige, les réponses arrivent dans les deux ordres."""
    c = dossier
    portes, entres = [threading.Event(), threading.Event()], [threading.Event(), threading.Event()]
    r = lancer(c, "/LOT", modules=["M09"], sources=["S001", "S002"], pieces_par_tache=1)
    codes = [t["code"] for t in run(c, r["code"])["liste"]]

    def retenir(q):
        i = codes.index(q.contrat["task_id"])
        entres[i].set()
        assert portes[i].wait(ATTENTE)
    with Observateur(retenir), Equipe(2):
        assert all(e.wait(ATTENTE) for e in entres)
        avant = c.get("")["revision"]
        c.post("/sources/S001/corrections", {"repere": "l1", "texte": "La barque part à 21 h 17.", "motif": "relu sur le support"})
        assert c.get("")["revision"] > avant
        for i in ordre:
            portes[i].set()
            attendre(lambda i=i: taches(c, r["code"])[codes[i]]["etat"] not in ("actif",))
    ts = taches(c, r["code"])
    assert ts[codes[0]]["etat"] == "trop_ancien" and "S001" in ts[codes[0]]["motif"] and ts[codes[1]]["etat"] == "a_revoir"
    vieilles = [p for p in c.get("/proposals", params={"run": r["code"]})["elements"] if p["tache"] == codes[0]]
    assert vieilles and all(p["etat"] == "perimee" and p["perime"] and p["citations"][0].startswith("S001@1") for p in vieilles)
    assert c.get(f"/proposals/{vieilles[0]['code']}")["entree"]["citation"].startswith("S001@1")
    c.post(f"/proposals/{vieilles[0]['code']}/review", {"decision": "approuver"}, statut=409)
    assert c.get("/citation", params={"ref": "S001@2:l1"})["texte"] == "La barque part à 21 h 17." and c.get("/modules/M09")["fiches"] == []


@pytest.mark.transversal("Q02")
def test_proposition_deposee_puis_source_corrigee(dossier):
    c = dossier
    lancer(c, "/LOT", modules=["M09"], sources=["S001"])
    vider()
    p = c.get("/proposals")["elements"][0]
    assert not p["perime"]
    c.post("/sources/S001/corrections", {"repere": "l1", "texte": "La barque part à 21 h 17.", "motif": "relu sur le support"})
    assert c.get(f"/proposals/{p['code']}")["perime"]
    e = c.post(f"/proposals/{p['code']}/review", {"decision": "approuver"}, statut=409)
    assert "S001" in e["erreur"]["details"]["changements"][0] and c.get(f"/proposals/{p['code']}")["etat"] == "perimee" and c.get("/modules/M09")["fiches"] == []


def _compter(c):
    with transaction() as db:
        cid = uuid.UUID(c.case)
        return {"propositions": db.scalar(select(func.count()).select_from(Proposition).where(Proposition.case_id == cid)),
                "tentatives": db.scalar(select(func.count()).select_from(Tentative).join(Tache, Tache.id == Tentative.tache_id).where(Tache.case_id == cid)),
                "evenements": db.scalar(select(func.count()).select_from(Evenement).where(Evenement.case_id == cid))}


@pytest.mark.transversal("Q03")
def test_double_livraison_apres_depot(dossier, monkeypatch):
    """Le travailleur dépose, s'arrête avant d'avoir su que c'était fait, et livre une seconde fois le même travail."""
    c, recus = dossier, {}
    vrai = execution.promouvoir

    def deposer_puis_tomber(*a):
        recus["args"] = a
        assert vrai(*a) == "publie"
        raise KeyboardInterrupt
    monkeypatch.setattr(execution, "promouvoir", deposer_puis_tomber)
    r = lancer(c, "/EXPLORER", modules=["M09", "M43"], roles=["R03", "R14"], simulation={"retard_s": 0})
    with pytest.raises(KeyboardInterrupt):
        Travailleur("tombe", VITE).une()
    avant, budget = _compter(c), run(c, r["code"])["budget"]
    assert vrai(*recus["args"]) == "deja_publie" and vrai(*recus["args"]) == "deja_publie"
    assert _compter(c) == avant and run(c, r["code"])["budget"] == budget
    monkeypatch.setattr(execution, "promouvoir", vrai)
    vider()
    ts = par_role(c, r["code"])
    assert ts["jonction"]["tentative"] == 1 and ts["R03"]["tentative"] == 1 and ts["R14"]["tentative"] == 1


@pytest.mark.transversal("Q03")
def test_panne_avant_depot_puis_reprise(dossier, monkeypatch):
    """Arrêt brutal pendant l'appel local : le bail expire, un autre travailleur refait la tâche, une seule proposition logique."""
    c = dossier
    vrai = execution.traiter

    def tomber(p, annule):
        raise SystemExit
    r = lancer(c, "/LOT", modules=["M05"])
    monkeypatch.setitem(traitements.TRAITEMENTS, "agent", tomber)
    with pytest.raises(SystemExit):
        Travailleur("tombe", VITE).une()
    monkeypatch.setitem(traitements.TRAITEMENTS, "agent", vrai)
    t = run(c, r["code"])["liste"][0]
    assert t["etat"] == "actif" and vider() == []   # bail encore valide : personne ne la prend
    modifier_tache(c, r["code"], t["code"], bail_jusqu_a=_passe())
    assert vider("relève") == [t["code"]]
    d = c.get(f"/runs/{r['code']}/tasks/{t['code']}")
    assert [x["issue"] for x in d["tentatives"]] == ["bail_expire", "reussie"] and d["etat"] == "a_revoir" and len(d["propositions"]) == 1
    assert run(c, r["code"])["budget"]["appels_engages"] == 1


def _passe():
    import datetime as dt
    return dt.datetime.now(dt.UTC) - dt.timedelta(hours=1)


@pytest.mark.transversal("Q03")
def test_appel_d_issue_inconnue_en_rapprochement(dossier):
    c = dossier
    r = lancer(c, "/LOT", modules=["M05"], simulation={"erreur": "issue_inconnue", "fois": 1})
    vider()
    t = run(c, r["code"])["liste"][0]
    assert t["etat"] == "rapprochement" and run(c, r["code"])["etat"] == "actif" and vider() == []
    engages = run(c, r["code"])["budget"]
    assert engages["appels_engages"] == t["appels_max"]   # consommation possible : la réservation reste comptée
    c.post(f"/runs/{r['code']}/tasks/{t['code']}/reconcile", {"decision": "relancer", "appels": 1, "jetons_entree": 10})
    vider()
    assert run(c, r["code"])["liste"][0]["etat"] == "a_revoir" and run(c, r["code"])["budget"]["appels_engages"] == 2


@pytest.mark.transversal("Q03")
def test_travailleur_perdu_apres_un_appel_distant(dossier):
    c = dossier
    r = lancer(c, "/LOT", modules=["M05"])
    p = file.reserver("perdu", VITE)
    file.appel_parti(p)
    modifier_tache(c, r["code"], p.code, bail_jusqu_a=_passe())
    assert file.recuperer(VITE) == [p.code]
    t = run(c, r["code"])["liste"][0]
    assert t["etat"] == "rapprochement" and "fournisseur" in t["motif"] and vider() == []
    c.post(f"/runs/{r['code']}/tasks/{p.code}/reconcile", {"decision": "abandonner"})
    assert run(c, r["code"])["etat"] == "echoue"


@pytest.mark.transversal("Q04")
def test_annulation_puis_retour_tardif(dossier):
    """Le résultat d'une tâche annulée pendant l'appel n'est ni déposé, ni propagé à la jonction."""
    c, entre, liberer = dossier, threading.Event(), threading.Event()

    def retenir(q):
        if q.contrat["role_id"] == "R03":
            entre.set()
            assert liberer.wait(ATTENTE)
    r = lancer(c, "/EXPLORER", modules=["M09", "M43"])
    with Observateur(retenir), Equipe(1):
        assert entre.wait(ATTENTE)
        code = par_role(c, r["code"])["R03"]["code"]
        c.post(f"/runs/{r['code']}/tasks/{code}/cancel", {"motif": "lecture inutile"})
        liberer.set()
        attendre(lambda: par_role(c, r["code"])["jonction"]["etat"] == "partiel")
    ts = par_role(c, r["code"])
    assert ts["R03"]["etat"] == "annule" and ts["R03"]["propositions"] == [] and ts["R14"]["etat"] == "a_revoir"
    assert c.get(f"/runs/{r['code']}/tasks/{code}")["tentatives"][0]["issue"] == "annulee"
    j = c.get(f"/runs/{r['code']}/tasks/{ts['jonction']['code']}")["resultat"]
    assert j["manquantes"] == ["premiere"] and j["communs"] == [] and j["seconde_seule"]


@pytest.mark.transversal("Q04")
def test_bail_perime_ne_publie_plus(dossier):
    """Deux détenteurs successifs : seul le second peut publier, dans tous les ordres."""
    c = dossier
    r = lancer(c, "/LOT", modules=["M05"])
    vieux = file.reserver("lent", VITE)
    modifier_tache(c, r["code"], vieux.code, bail_jusqu_a=_passe())
    assert not file.renouveler(vieux)
    assert file.recuperer(VITE) == [vieux.code]
    neuf = file.reserver("relève", VITE)
    assert neuf.code == vieux.code and neuf.jeton != vieux.jeton and neuf.numero == 2

    def publier(p):
        with transaction() as db:
            return file.publier(db, p, Depot("reussi", {"par": p.travailleur}, usage=Usage(1)))
    assert publier(vieux) == "refuse" and taches(c, r["code"])[neuf.code]["etat"] == "actif"
    assert publier(neuf) == "publie" and publier(vieux) == "refuse"
    d = c.get(f"/runs/{r['code']}/tasks/{neuf.code}")
    assert d["resultat"]["par"] == "relève" and [x["issue"] for x in d["tentatives"]] == ["bail_expire", "reussie"]


@pytest.mark.transversal("Q04")
def test_bail_expire_avant_reprise_refuse_aussi(dossier):
    c = dossier
    r = lancer(c, "/LOT", modules=["M05"])
    p = file.reserver("lent", VITE)
    modifier_tache(c, r["code"], p.code, bail_jusqu_a=_passe())
    with transaction() as db:
        assert file.publier(db, p, Depot("reussi")) == "refuse"
    assert taches(c, r["code"])[p.code]["etat"] == "nouvelle_tentative" and vider() == [p.code]


def test_battement_renouvelle_le_bail(dossier):
    """Un traitement plus long que son bail garde la tâche, parce que le battement le prolonge."""
    c, entre, liberer = dossier, threading.Event(), threading.Event()

    def retenir(q):
        entre.set()
        assert liberer.wait(ATTENTE)
    court = Reglages(bail_s=0.6, pause_s=0.01, recul_s=0)
    r = lancer(c, "/LOT", modules=["M05"])
    with Observateur(retenir), Equipe(1, court):
        assert entre.wait(ATTENTE)
        premier = _bail(c, r["code"])
        attendre(lambda: _bail(c, r["code"]) > premier + _secondes(0.6))   # au-delà de la première échéance
        assert file.recuperer(court) == []
        liberer.set()
        attendre(lambda: run(c, r["code"])["liste"][0]["etat"] == "a_revoir")
    assert run(c, r["code"])["liste"][0]["tentative"] == 1


def _secondes(n):
    import datetime as dt
    return dt.timedelta(seconds=n)


def _bail(c, code):
    with transaction() as db:
        return db.scalar(select(Tache.bail_jusqu_a).join(Execution, Execution.id == Tache.run_id).where(Execution.case_id == uuid.UUID(c.case), Execution.code == code))


@pytest.mark.transversal("Q11")
def test_dernier_budget_dispute(dossier):
    """Trois tâches et quatre travailleurs se disputent un budget d'une seule tâche."""
    c = dossier
    depart = threading.Barrier(4, timeout=ATTENTE)
    r = lancer(c, "/LOT", modules=["M09"], pieces_par_tache=1, budget_appels=2, concurrence=4)
    assert {t["appels_max"] for t in r["liste"]} == {2} and any("budget" in a for a in r["plan"]["avertissements"]) is False
    prises = []

    def reclamer(i):
        depart.wait()
        prises.append(file.reserver(f"t{i}", VITE))
    fils = [threading.Thread(target=reclamer, args=(i,)) for i in range(4)]
    for f in fils:
        f.start()
    for f in fils:
        f.join(ATTENTE)
    gagnes = [p for p in prises if p]
    b = run(c, r["code"])["budget"]
    assert len(gagnes) == 1 and b["appels_engages"] == 2 <= b["appels"]
    with Observateur() as vu:
        execution.traiter(gagnes[0], threading.Event())   # un appel sur deux réservés : un seul est rendu, insuffisant pour une autre tâche
        vider()
    etats = sorted(t["etat"] for t in run(c, r["code"])["liste"])
    assert etats == ["a_revoir", "attente_entree", "attente_entree"] and len(vu.requetes) == 1
    assert all("Budget épuisé" in t["motif"] for t in run(c, r["code"])["liste"] if t["etat"] == "attente_entree")
    c.post(f"/runs/{r['code']}/budget", {"appels": 10})
    vider()
    assert {t["etat"] for t in run(c, r["code"])["liste"]} == {"a_revoir"} and run(c, r["code"])["budget"]["appels_engages"] == 3


@pytest.mark.transversal("Q11")
def test_budget_de_jetons(dossier):
    r = lancer(dossier, "/LOT", modules=["M05"], budget_jetons=10)
    with Observateur() as vu:
        vider()
    t = run(dossier, r["code"])["liste"][0]
    assert t["etat"] == "attente_entree" and "jetons" in t["motif"] and vu.requetes == [] and t["tentative"] == 0


def test_capacite_par_categorie_et_par_dossier(dossier, compte):
    admin = compte(admin=True)
    d2 = compte()
    d2.dossier()
    d2.importer("a.txt", "Le feu est vert ce soir.\n")
    try:
        assert admin.http.put("/api/v1/capacites", json={"serveur": 4, "dossier": 1, "utilisateur": 4, "categorie": {"inference": 2}}).status_code == 200
        lancer(dossier, "/LOT", modules=["M09"], pieces_par_tache=1, concurrence=4)
        lancer(d2, "/LOT", modules=["M09"])
        ps = [file.reserver(f"t{i}", VITE) for i in range(4)]
        # Une place par dossier : le second est servi avant toute deuxième tâche du premier, qui en avait pourtant trois d'avance.
        assert [p and str(p.case) for p in ps] == [dossier.case, d2.case, None, None]
        assert dossier.http.put("/api/v1/capacites", json={"serveur": 9}).status_code == 403
        assert admin.http.put("/api/v1/capacites", json={"serveur": 0}).status_code == 422
    finally:
        with transaction() as db:
            db.execute(text("delete from parametres where nom = 'capacites'"))
            db.execute(text("update taches set etat = 'annule' where etat = 'actif'"))


def test_equite_entre_dossiers(dossier, compte):
    """Le dossier servi depuis le plus longtemps passe d'abord, même si l'autre a déposé ses tâches avant."""
    d2 = compte()
    d2.dossier()
    d2.importer("a.txt", "Le feu est vert ce soir.\n")
    d2.importer("b.txt", "Le pont est fermé ce soir.\n")
    for c in (dossier, d2):
        lancer(c, "/LOT", modules=["M09"], pieces_par_tache=1, concurrence=4)
    ordre = []
    for i in range(5):
        p = file.reserver(f"t{i}", VITE)
        ordre.append(str(p.case))
        with transaction() as db:
            file.publier(db, p, Depot("reussi"))
    assert ordre == [dossier.case, d2.case, dossier.case, d2.case, dossier.case]


def test_pause_reprise_annulation_par_branche(dossier):
    c = dossier
    r = lancer(c, "/LOT", modules=["M09"], pieces_par_tache=1, branche="essai")
    c.post(f"/runs/{r['code']}/pause", {})
    assert vider() == [] and run(c, r["code"])["etat"] == "pause"
    c.post(f"/runs/{r['code']}/resume", {})
    un, deux, trois = [t["code"] for t in run(c, r["code"])["liste"]]
    c.post(f"/runs/{r['code']}/tasks/{un}/pause", {})
    c.post(f"/runs/{r['code']}/tasks/{deux}/cancel", {})
    assert vider() == [trois] and run(c, r["code"])["etat"] == "actif"
    c.post(f"/runs/{r['code']}/tasks/{un}/resume", {})
    vider()
    assert {k: t["etat"] for k, t in taches(c, r["code"]).items()} == {un: "a_revoir", deux: "annule", trois: "a_revoir"} and run(c, r["code"])["etat"] == "partiel"
    r2 = lancer(c, "/LOT", modules=["M05"], branche="autre")
    c.post(f"/runs/{r2['code']}/cancel", {"branche": "essai"}, statut=404)
    c.post(f"/runs/{r2['code']}/cancel", {"branche": "autre"})
    assert vider() == [] and run(c, r2["code"])["etat"] == "annule"
    c.post(f"/runs/{r2['code']}/resume", {}, statut=409)


def test_dependance_obligatoire_perdue_puis_reprise(dossier):
    """Une suite qui exige son parent est annulée avec lui, et repart quand il est relancé."""
    from backend.storage.models import TacheDependance
    c = dossier
    r = lancer(c, "/EXPLORER", modules=["M09", "M43"], simulation={"erreur": "definitive", "roles": ["R03"]})
    ts = par_role(c, r["code"])
    with transaction() as db:
        rid = db.scalar(select(Execution.id).where(Execution.case_id == uuid.UUID(c.case), Execution.code == r["code"]))
        ids = dict(db.execute(select(Tache.code, Tache.id).where(Tache.run_id == rid)).all())
        db.get(TacheDependance, (ids[ts["jonction"]["code"]], ids[ts["R03"]["code"]])).obligatoire = True
    vider()
    ts = par_role(c, r["code"])
    assert ts["R03"]["etat"] == "echoue" and ts["jonction"]["etat"] == "annule_dependance" and ts["R03"]["code"] in ts["jonction"]["motif"] and ts["R14"]["etat"] == "a_revoir"
    modifier_tache(c, r["code"], ts["R03"]["code"], parametres={"fournisseur": "simule", "outils": []})
    c.post(f"/runs/{r['code']}/tasks/{ts['R03']['code']}/resume", {})
    c.post(f"/runs/{r['code']}/tasks/{ts['jonction']['code']}/resume", {})
    vider()
    assert {k: t["etat"] for k, t in par_role(c, r["code"]).items()} == {"R03": "a_revoir", "R14": "a_revoir", "jonction": "reussi"}


def test_travail_manuel_sans_fournisseur(dossier):
    c = dossier
    r = lancer(c, "/EXPLORER", modules=["M09", "M43"], fournisseur=None)
    assert r["mode"] == "manuel" and vider() == [] and {t["etat"] for t in r["liste"]} == {"attente_entree", "planifie"}
    for role in ("R03", "R14"):
        c.post(f"/runs/{r['code']}/tasks/{par_role(c, r['code'])[role]['code']}/close", {"motif": "lecture faite à la main"})
    assert vider() == [par_role(c, r["code"])["jonction"]["code"]]
    assert par_role(c, r["code"])["jonction"]["etat"] == "partiel" and run(c, r["code"])["etat"] == "partiel"


def test_processus_travailleur_reel(dossier):
    """Le vrai programme, dans deux processus, vide la file puis s'arrête proprement sur signal."""
    import os
    import signal
    import subprocess
    import sys

    from tests.conftest import RACINE
    c = dossier
    env = {**os.environ, "CC_FILE_PAUSE_S": "0.02"}
    ps = [subprocess.Popen([sys.executable, "-m", "backend.jobs.travailleur", "--fils", "1"], cwd=RACINE, env=env, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    try:
        r = lancer(c, "/EXPLORER", modules=["M09", "M43"])
        attendre(lambda: run(c, r["code"])["etat"] == "termine")
        ps[0].send_signal(signal.SIGTERM)
        ps[1].send_signal(signal.SIGINT)
        sorties = [p.communicate(timeout=ATTENTE)[1] for p in ps]
        assert [p.returncode for p in ps] == [0, 0] and all("arrêt demandé" in s and "barque" not in s for s in sorties)
    finally:
        for p in ps:
            p.kill()
    with transaction() as db:
        noms = set(db.scalars(select(Tentative.travailleur).join(Tache, Tache.id == Tentative.tache_id).where(Tache.case_id == uuid.UUID(c.case))))
    assert noms and all(any(str(p.pid) in n for p in ps) for n in noms)
