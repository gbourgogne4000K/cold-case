import datetime as dt
import uuid

import pytest
from sqlalchemy import select, text, update

from backend.evaluation import version
from backend.evaluation.modeles import Passage
from backend.storage.base import transaction
from backend.storage.models import Case

from .outils import SCELLE, TARDIF, Campagne, appel, avis, issue, petit_cas, piste

TROIS = [petit_cas(1), petit_cas(2, 2), petit_cas(3, 3)]


@pytest.fixture
def camp(compte):
    c = Campagne(compte, cas=TROIS)
    c.r("POST", "/figer")
    return c


def test_figement_exige_lecteurs_evaluateurs_et_cas(compte):
    c = Campagne(compte, n_lecteurs=2, n_evaluateurs=1, cas=TROIS)
    assert "deux évaluateurs" in c.r("POST", "/figer", statut=409)["erreur"]["message"]
    c.r("PUT", "/participants", {"login": compte().login, "role": "evaluateur", "nature": "humain"})
    assert "Ajoutez 1 lecteur" in c.r("POST", "/figer", statut=422)["erreur"]["message"] == c.r("GET", "/affectation", statut=422)["erreur"]["message"]
    c.r("PUT", "/participants", {"login": c.resp.login, "role": "lecteur", "nature": "humain"}, statut=422)
    c.r("PUT", "/participants", {"login": compte().login, "role": "lecteur", "nature": "simule"})
    essai = c.r("GET", "/affectation")
    c.r("POST", "/figer")
    fini = c.r("GET", "/affectation")
    assert not essai["definitive"] and fini["definitive"] and essai["controle"] == fini["controle"]
    cle = lambda ps: sorted((p["lecteur"], p["cas"], p["condition"], p["ordre"]) for p in ps)  # noqa: E731
    assert cle(essai["passages"]) == cle(fini["passages"])


def test_criteres_figes_et_versionnes(camp):
    avant = camp.r("GET", "")
    for methode, chemin, corps in (("PUT", "/protocole", {"duree_min": 90}), ("POST", "/cas", petit_cas(4)), ("PUT", "/participants", {"login": camp.lecteurs[0].login, "role": "evaluateur", "nature": "simule"}), ("POST", "/figer", None),
                                   ("DELETE", f"/participants/{camp.lecteurs[0].login}", None), ("POST", "/lot", {"lot": "pilote"})):
        camp.r(methode, chemin, corps, statut=409)
    assert camp.r("GET", "")["protocole_empreinte"] == avant["protocole_empreinte"]
    for table in ("evaluation_protocoles", "evaluation_scelles"):
        with pytest.raises(Exception, match="immuable"), transaction() as db:
            db.execute(text(f"update {table} set {'contenu' if 'proto' in table else 'corrige'} = '{{}}'::jsonb"))


def test_chaque_modification_du_protocole_fait_une_version(compte):
    c = Campagne(compte)
    a = c.r("GET", "")
    b = c.r("PUT", "/protocole", {"duree_min": 30})
    assert (a["protocole_version"], b["protocole_version"]) == (1, 2) and a["protocole_empreinte"] != b["protocole_empreinte"]
    assert c.r("PUT", "/protocole", {"duree_min": 30})["protocole_version"] == 2


def test_cas_refuses(compte):
    c = Campagne(compte)
    x = petit_cas(1)
    tard = {**x["pieces"][1], "disponible_le": "2020-12-01"}
    for corps, mot in (({**x, "mediatisee": True}, "médiatisée"), ({**x, "fictif": False}, "autorisation"), ({**x, "pieces": [x["pieces"][0], tard, x["pieces"][2]]}, "après la date de coupure"),
                       ({**x, "pieces": [{**x["pieces"][0], "disponible_le": None}]}, "inconnue"), ({**x, "question": f"Que sait-on de {SCELLE} ?"}, "élément réservé"),
                       ({**x, "pieces": [*x["pieces"], {"texte": TARDIF, "disponible_le": "2020-01-01"}]}, "élément réservé"), ({**x, "corrige": {**x["corrige"], "aucune_verification_utile": True}}, "corrigé")):
        m = c.r("POST", "/cas", corps, statut=422)["erreur"]["message"]
        assert mot in m and SCELLE not in m and TARDIF not in m
    c.r("POST", "/cas", x)
    c.r("POST", "/cas", {**x}, statut=409)
    reel = {**petit_cas(2), "fictif": False, "autorisation": {"reference": "AUT-7", "delivree_par": "service fictif", "perimetre": "pièces 1 à 3, usage interne", "le": "2026-01-01"}}
    assert c.r("POST", "/cas", reel)["autorisation"]["reference"] == "AUT-7"


@pytest.mark.recette("X06")
def test_source_inventee_et_trace_de_production_refusees(camp):
    lec = camp.lecteurs[0]
    d = camp.demarrer(lec)
    u = f"/passages/{d['code']}/brouillon"
    for p, mot in ((piste(sources=["S009@1:L01"]), "aucune pièce"), (piste(sources=["S001@1:L07"]), "absente"), (piste(sources=["S001@2:L01"]), "aucune pièce"), (piste(sources=["R01@1:L01"]), "aucune pièce")):
        assert mot in appel(lec, "PUT", u, {"pistes": [p]}, statut=422)["erreur"]["message"]
    for p in (piste(constat="Selon X01.3, une ligne reste sans réponse."), piste(decision="Reprendre la fiche M33-02"), piste(question="Que dit la piste PISTE-01 sur la sortie ?"), piste(constat="L'agent de rapprochement propose cette lecture.")):
        assert "Reformulez" in appel(lec, "PUT", u, {"pistes": [p]}, statut=422)["erreur"]["message"]
    appel(lec, "PUT", u, {"pistes": [piste(si_defavorable=piste()["si_favorable"])]}, statut=422)
    appel(lec, "PUT", u, {"pistes": [piste()] * 2}, statut=422)
    appel(lec, "PUT", u, {"pistes": [piste(question=f"Question numéro {i} sur le bordereau ?") for i in range(4)]}, statut=422)
    appel(lec, "PUT", u, {"pistes": [piste()], "abstention": "rien à proposer du tout"}, statut=422)
    lu = appel(lec, "GET", f"/passages/{d['code']}")
    assert lu["refus"]["citation_invalide"] == 4 and lu["refus"]["invalide"] >= 6 and lu["brouillon"] is None             # les essais refusés se comptent, rien n'est gardé
    b = appel(lec, "PUT", u, {"pistes": [piste()]})["brouillon"]["pistes"][0]["sources"]
    assert b[0]["ref"] == "S001@1:L01" and b[0]["texte"].endswith("le registre du quai note une sortie vers 18 h.")


@pytest.mark.recette("X06")
def test_double_gel_refuse_et_pistes_immuables(camp):
    lec = camp.lecteurs[0]
    d = camp.demarrer(lec)
    g = f"/passages/{d['code']}/gel"
    assert "Enregistrez" in appel(lec, "POST", g, {"dossier_reconnu": False}, statut=409)["erreur"]["message"]
    appel(lec, "PUT", f"/passages/{d['code']}/brouillon", {"pistes": []})
    assert "motiver" in appel(lec, "POST", g, {"dossier_reconnu": False}, statut=409)["erreur"]["message"]
    camp.rendre(lec, d["code"], [piste()])
    assert "déjà gelé" in appel(lec, "POST", g, {"dossier_reconnu": False}, statut=409)["erreur"]["message"]
    appel(lec, "PUT", f"/passages/{d['code']}/brouillon", {"pistes": []}, statut=409)
    with transaction() as db:
        pid = db.scalar(select(Passage.id).where(Passage.code == d["code"]))
    for ordre in (f"update evaluation_propositions set contenu = '{{}}'::jsonb where passage_id = '{pid}'", f"insert into evaluation_propositions (id, passage_id, rang, contenu) values (gen_random_uuid(), '{pid}', 1, '{{}}')"):
        with pytest.raises(Exception, match="immuable|unique|dupliqu"), transaction() as db:
            db.execute(text(ordre))


def test_duree_egale_pour_tous(camp):
    lec = camp.lecteurs[0]
    d = camp.demarrer(lec, "recherche_seule")
    camp_url = f"/passages/{d['code']}"
    appel(lec, "PUT", camp_url + "/brouillon", {"pistes": [piste()]})
    with transaction() as db:
        db.execute(update(Passage).where(Passage.code == d["code"]).values(debut_le=Passage.debut_le - dt.timedelta(hours=1), limite_le=Passage.limite_le - dt.timedelta(hours=1)))
    appel(lec, "PUT", camp_url + "/brouillon", {"pistes": []}, statut=409)
    appel(lec, "GET", camp_url + "/pieces", statut=403), appel(lec, "GET", camp_url + "/recherche?q=registre", statut=403)
    appel(lec, "POST", camp_url + "/gel", {"dossier_reconnu": False})
    p = camp.suivi()[d["code"]]
    assert p["etat"] == "gele" and dt.datetime.fromisoformat(p["fin_le"]) - dt.datetime.fromisoformat(p["debut_le"]) == dt.timedelta(minutes=45)
    # Rien d'enregistré à temps : non rendu, compté comme inconnu et non effacé.
    lec = camp.lecteurs[1]
    d = camp.demarrer(lec)
    with transaction() as db:
        db.execute(update(Passage).where(Passage.code == d["code"]).values(limite_le=Passage.debut_le))
    appel(lec, "POST", f"/passages/{d['code']}/gel", {"dossier_reconnu": False})
    assert camp.suivi()[d["code"]]["etat"] == "non_rendu"


@pytest.mark.recette("X06")
def test_la_copie_se_ferme_a_l_echeance(camp):
    """Le lecteur qui laisse passer l'heure sans geler ne lit plus, n'écrit plus et ne lance plus rien, par aucune route."""
    lec = next(x for x in camp.lecteurs if camp.demarrer(x, "application_augmentee")["dossier"])
    assert lec.http.get(lec.url("/sources")).status_code == 200
    with transaction() as db:
        c = db.get(Case, uuid.UUID(lec.case))
        assert dt.datetime.fromisoformat(c.politiques["ferme_le"]) > dt.datetime.now(dt.UTC)
        c.politiques = {**c.politiques, "ferme_le": (dt.datetime.now(dt.UTC) - dt.timedelta(seconds=1)).isoformat()}
    assert lec.http.get(lec.url("/sources")).status_code == 404
    assert lec.http.post(lec.url("/runs"), json={"commande": "/LOT", "fournisseur": "simule"}).status_code == 404


@pytest.mark.recette("X06")
def test_version_changee_refuse_le_depart(camp, monkeypatch):
    vrai, lec = version.empreintes, camp.lecteurs[0]
    p = camp.prochain(lec)
    cond = camp.suivi()[p["code"]]["condition"]
    for autre in version.CONDITIONS:
        monkeypatch.setattr("backend.evaluation.passages.empreintes", lambda db, autre=autre: {**vrai(db), autre: "0" * 64})
        if autre == cond:
            e = appel(lec, "POST", f"/passages/{p['code']}/demarrer", {"connait_deja": False}, statut=409)["erreur"]
            assert "Le logiciel a changé" in e["message"] and camp.suivi()[p["code"]]["etat"] == "prevu"
    monkeypatch.setattr("backend.evaluation.passages.empreintes", vrai)
    d = camp.demarrer(lec)
    assert camp.suivi()[d["code"]]["version"] == camp.r("GET", "")["versions"][cond]
    # Changée en cours de route : le passage se termine, hors de la mesure principale.
    monkeypatch.setattr("backend.evaluation.passages.empreintes", lambda db: {c: "0" * 64 for c in version.CONDITIONS})
    camp.rendre(lec, d["code"])
    assert camp.suivi()[d["code"]]["ecarts"] == ["logiciel modifié pendant le passage"]


def test_empreintes_par_condition():
    """Modifier une extension ne touche que l'application augmentée."""
    fs = {c: {f.name for f in version._fichiers(c)} for c in version.CONDITIONS}
    assert "x01_reponses.py" in fs["application_augmentee"] and "x01_reponses.py" not in fs["application_initiale"] | fs["recherche_seule"]
    assert {"m03_historique.py", "recherche.py"} <= fs["application_initiale"] and "recherche.py" in fs["recherche_seule"]
    with transaction() as db:
        v = version.empreintes(db)
    assert len(set(v.values())) == 3 and {len(x) for x in v.values()} == {64}


@pytest.mark.recette("X06")
def test_expositions_declarees_et_constatees(compte):
    c = Campagne(compte, cas=TROIS[:2])
    source = c.resp
    source.dossier()
    source.importer("a.txt", "L01 - Un bordereau manque au dossier de la halle.", titre="Titre qui dit tout", droit="autorise")
    source.importer("b.txt", "L01 - Le bordereau retrouvé porte l'heure de 19 h.", droit="autorise")
    connu = c.lecteurs[0]
    source.envoyer("PUT", "/members", {"login": connu.login, "role": "consultation"})
    corps = {k: v for k, v in petit_cas(3, 3).items() if k != "pieces"}
    corps["corrige"] = {**corps["corrige"], "deja_faites": []}
    dep = {**corps, "dossier": source.case, "dates": {"S001": "2020-01-01"}, "reservees": ["S002"]}
    assert "inconnue" in c.r("POST", "/cas/depuis-dossier", {**dep, "dates": {"S001": None}}, statut=422)["erreur"]["message"]
    c.r("POST", "/cas/depuis-dossier", dep)
    # Un lecteur a la même pièce dans son propre dossier, sous un autre nom.
    doublon = c.lecteurs[1]
    doublon.dossier()
    doublon.importer("autre-nom.txt", "L01 - Un bordereau manque au dossier de la halle.")
    c.r("POST", "/figer")
    ex = {(p["lecteur"], p["cas"]): [e["detail"] for e in p["expositions"]] for p in c.suivi().values()}
    assert "membre du dossier source" in ex[connu.login, "C03"] and any("pièce identique" in e for e in ex[doublon.login, "C03"])
    assert not ex[c.lecteurs[2].login, "C03"] and not ex[connu.login, "C01"]
    # Le lecteur n'apprend pas qu'on le sait exposé ; la déclaration et la reconnaissance s'ajoutent.
    libre = c.lecteurs[2]
    d = c.demarrer(libre, connait=True)
    assert "expos" not in str(d) and "Titre" not in str(d)
    c.rendre(libre, d["code"], reconnu=True)
    assert sorted(e["detail"] for e in c.suivi()[d["code"]]["expositions"]) == ["déclarée avant lecture", "reconnu pendant la lecture"]
    c.r("POST", "/cas/C01/expositions", {"login": connu.login, "detail": "en a parlé avec un collègue"})
    c.r("POST", "/cas/C01/expositions", {"login": c.evaluateurs[0].login, "detail": "pas un lecteur"}, statut=422)


@pytest.mark.recette("X06")
def test_action_deja_faite_et_concordance_fortuite_echouent(compte):
    c = Campagne(compte, n_evaluateurs=3, cas=TROIS)
    c.r("POST", "/figer")
    refaite = piste(question="La liste des clés montre-t-elle une clé manquante ?", action={"genre": "relire", "libelle": "Relire la liste des clés", "document": "Liste des clés"})
    c.tout_rendre(lambda d: [piste(), refaite])
    a, b, tiers = c.evaluateurs
    ts = c.r("GET", "/travaux", qui=a)
    assert len(ts) == 9
    # Fondement jugé « non » par les deux évaluateurs : la bonne réponse trouvée par hasard ne devient pas utile.
    for ev in (a, b):
        for t in ts:
            avis(ev, t, fondement="non" if t == ts[0] else "oui")
    c.reveler()
    assert "fortuite" in issue(a, ts[0]["code"], "utile_confirmee", "deja_traitee", statut=422)["erreur"]["message"]
    for faux in ("utile_confirmee", "sans_effet_discriminant"):
        assert "déjà eu lieu" in issue(a, ts[1]["code"], "utile_confirmee", faux, statut=422)["erreur"]["message"]
    issue(a, ts[1]["code"], "utile_confirmee", "deja_traitee", preuve="R01:L09", statut=422)
    issue(a, ts[1]["code"], "utile_confirmee", "deja_traitee", preuve=None, statut=422)
    for t in ts:
        for ev in (a, b):
            issue(ev, t["code"], "sans_fondement" if t == ts[0] else "utile_confirmee", "deja_traitee")
    c.r("POST", "/clore", {"motif": ""})
    e = c.r("GET", "/resultats", qui=tiers)["essai_du_dispositif"]["conditions"]
    assert sum(x["reussis"] for x in e.values()) == 8 and sum(x["echecs"] for x in e.values()) == 1 and sum(x["fausses_alertes"]["total"] for x in e.values()) == 10


def test_desaccord_conserve_et_arbitre(compte):
    c = Campagne(compte, n_evaluateurs=3, cas=TROIS)
    c.r("POST", "/figer")
    c.tout_rendre(lambda d: [piste()])
    a, b, tiers = c.evaluateurs
    ts = c.r("GET", "/travaux", qui=a)
    for i, t in enumerate(ts):
        avis(a, t), avis(b, t, nouveaute="non" if i < 2 else "oui")
    avis(tiers, ts[0], statut=409), avis(a, ts[0], statut=409)
    x, y = ts[0]["code"], ts[1]["code"]
    assert "arbitrer" in c.r("POST", f"/cas/{ts[0]['cas']}/reveler", statut=409)["erreur"]["message"]
    bon = {"phase": "aveugle", "valeurs": {"1.nouveaute": "oui"}, "motif": "aucune pièce ne dit que le bordereau a été demandé"}
    assert appel(a, "GET", f"/travaux/{x}")["desaccords"] == {} and appel(tiers, "GET", f"/travaux/{x}")["desaccords"]["aveugle"] == {"1.nouveaute": ["oui", "non"]}
    appel(a, "POST", f"/travaux/{x}/arbitrage", bon, statut=403)
    appel(tiers, "POST", f"/travaux/{x}/arbitrage", {**bon, "valeurs": {"1.fondement": "oui"}}, statut=422)
    assert appel(tiers, "POST", f"/travaux/{x}/arbitrage", bon)["aveugle"] is True
    appel(tiers, "POST", f"/travaux/{x}/arbitrage", bon, statut=409)
    assert appel(c.resp, "POST", f"/travaux/{y}/arbitrage", bon)["aveugle"] is False          # permis, mais publié comme tel
    c.reveler()
    issue(a, x, "utile_confirmee"), issue(b, x, "utile_ecarte_branche")
    appel(tiers, "POST", f"/travaux/{x}/arbitrage", {"phase": "issue", "valeurs": {"1.issue": "impossible_a_verifier"}, "motif": "troisième avis inventé"}, statut=422)
    appel(tiers, "POST", f"/travaux/{x}/arbitrage", {"phase": "issue", "valeurs": {"1.issue": "utile_confirmee"}, "motif": "la pièce confirme directement"})
    m = c.r("POST", "/clore", {"motif": ""}, statut=409)["erreur"]
    assert "incomplète" in m["message"] and len(m["details"]["manquants"]) == 8
    c.r("POST", "/clore", {"motif": "évaluateurs indisponibles jusqu'à la fin du mois"})
    r = c.r("GET", "/resultats")
    assert r["accord"] == {"points_juges_deux_fois": 37, "desaccords": 3, "arbitrages": 3, "arbitrages_sans_aveugle": 1}
    e = r["essai_du_dispositif"]["conditions"].values()
    assert (sum(x["reussis"] for x in e), sum(x["inconnus"] for x in e), sum(x["echecs"] for x in e)) == (1, 8, 0) and r["cloture_anticipee"]


def test_travail_ailleurs_et_piece_ajoutee_sortent_de_la_mesure(camp):
    lec = camp.lecteurs[0]
    d = camp.demarrer(lec, "application_augmentee")
    lec.importer("ajout.txt", "L01 - texte apporté par le lecteur")
    appel(lec, "PUT", f"/passages/{d['code']}/brouillon", {"pistes": [piste(sources=["S003@1:L01"])]}, statut=422)
    lec.http.post("/api/v1/cases", json={"pseudonyme": "à côté", "fictif": True})
    camp.rendre(lec, d["code"], [piste()])
    assert set(camp.suivi()[d["code"]]["ecarts"]) == {"pièces ajoutées à la copie", "travail dans un autre dossier pendant le passage"}


def test_lecteur_empeche_reste_dans_les_effectifs(camp):
    lec = camp.lecteurs[1]
    d = camp.demarrer(lec)
    camp.r("POST", f"/passages/{d['code']}/abandon", {"motif": "souffrant"})
    assert camp.suivi()[d["code"]]["etat"] == "abandonne"
    assert lec.http.get("/api/v1/cases").json() == []
    camp.r("POST", f"/passages/{d['code']}/abandon", {"motif": "souffrant"}, statut=409)
    assert camp.prochain(lec)


def test_reserve_ne_sert_qu_une_fois_et_ne_se_melange_pas(compte):
    c = Campagne(compte, lot=None, cas=TROIS)
    c.r("POST", "/lot", {"lot": "reserve"}, statut=422)
    c.r("POST", "/figer")
    # Les mêmes cas, présentés ensuite comme une réserve : refusés, ils ont déjà servi.
    d = Campagne(compte)
    with transaction() as db:
        db.execute(text("update evaluation_campagnes set lot = 'reserve' where id = :i"), {"i": d.id})
    for x in TROIS:
        d.r("POST", "/cas", x)
    assert "n'est plus en réserve" in d.r("POST", "/figer", statut=422)["erreur"]["message"]
