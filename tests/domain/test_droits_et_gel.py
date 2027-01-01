"""Masquage par révision, mentions, gel, exposition, révision directe, effacement et conservation. Non-régression de l'audit du noyau."""
import pytest

from tests.conftest import MDP
from tests.modules.outils import assertion, hypothese, objet, oublier
from tests.modules.outils import test_t as test_vise

ATTENTES = [{"hypothese": "H01", "attendu": "grand"}, {"hypothese": "H02", "attendu": "petit"}]


def membre(c, compte, role):
    u = compte()
    u.case = c.case
    c.envoyer("PUT", "/members", {"login": u.login, "role": role})
    return u


def restreindre(c, code):
    c.post(f"/sources/{code}/droits", {"restreinte_a": [c.login], "motif": "accès nominatif"})


def prediction(c, reserve=None, support="registre", question="Quel retard ?"):
    if c.get("/hypotheses")["total"] == 0:
        hypothese(c, "R a marché"), hypothese(c, "une autre personne")
    f = c.op("M39.1", {"question": question, "attentes": ATTENTES, "conditions_communes": "mêmes conditions"})["code"]
    c.op("M39.2", {"support": support, "zone": "L1", "periode": "soir", "critere": "seuil 165 s", "facteurs_inutilisables": ["illisible"], "reserve": reserve}, f)
    return f, c.op("M39.3", {"si_favorable": "ouvrir la marche", "si_defavorable": "fermer la marche", "si_inexploitable": "garder ouvert"}, f)["sections"]["3"]["sortie"]["test"]


def geler(c, f):
    return c.op("M39.4", {"resultat_deja_connu": False}, f)["sections"]["4"]["sortie"]


def test_revision_ancienne_masquee_partout(client, compte):
    import json
    c = client
    c.importer("a.txt", "L01 — ANCIENMARQ secret"), c.importer("b.txt", "L01 — public")
    f = c.op("M09.1", {"citation": "S001@1:L01"})["code"]
    suite = objet(c, "ENT", {"libelle": "repris ANCIENMARQ"}, deps=[f])           # dépend de la révision 1 de la fiche
    c.op("M09.1", {"citation": "S002@1:L01"}, f)
    a = membre(c, compte, "consultation")
    assert a.get(f"/fiches/{f}", params={"rev": 1})["rev"] == 1                 # lisible tant que la pièce l'est
    c.post("/sources/S001/retrait", {"motif": "droit retiré"})
    for u in (a, c):
        u.get(f"/objects/{f}", statut=404, params={"rev": 1}), u.get(f"/fiches/{f}", statut=404, params={"rev": 1})
        assert [x["rev"] for x in u.get(f"/objects/{f}/revisions")] == [2] and u.get(f"/fiches/{f}")["rev"] == 2
        u.get(f"/objects/{suite}", statut=404)
    e = c.post("/exports", {"genre": "json"})["code"]
    o = c.http.get(c.url(f"/exports/{e}/fichier")).text
    assert "ANCIENMARQ" not in o and [x["rev"] for x in next(y for y in json.loads(o)["objets"] if y["code"] == f)["revisions"]] == [2]


def test_conflit_ne_rend_pas_une_base_masquee(client):
    c = client
    c.importer("a.txt", "L01 — BASEMARQ"), c.importer("b.txt", "L01 — public")
    a = assertion(c, "S001@1:L01", "BASEMARQ")
    d = c.get(f"/objects/{a}")["donnees"]
    c.post(f"/objects/{a}/revisions", {"donnees": {**d, "citation": "S002@1:L01", "enonce": "public"}, "rev_base": 1, "motif": "autre pièce"})
    c.post("/sources/S001/retrait", {"motif": "droit retiré"})
    r = c.post(f"/objects/{a}/revisions", {"donnees": {**d, "citation": "S002@1:L01", "enonce": "x"}, "rev_base": 1, "motif": "en retard"}, statut=409)
    assert "BASEMARQ" not in str(r["erreur"]["details"]["base"]) and "BASEMARQ" not in str(r["erreur"]["details"]["courant"])


def test_recopie_depuis_un_perimetre_suit_les_droits(client, compte):
    c = client
    c.importer("a.txt", "L01 — une chose")
    c.importer("b.txt", "L01 — le témoin dit MARQUETEXTE bleu", titre="TITRESECRET du dossier", provenance="PROVSECRET")
    assertion(c, "S002@1:L01", "il dit bleu")
    fiches = [c.op("M48.1", {"point": "couleur du manteau", "mots_cles": ["bleu"], "audition_complete_consultee": True})["code"], c.op("M05.1", {})["code"], c.op("M07.1", {})["code"],
              c.op("M44.1", {"choix": [{"source": "S001", "motif": "abc"}], "cadrage": ["x"], "premier_recit": "S001@1:L01"})["code"], c.op("M52.1", {"limites": ["x"]})["code"]]
    a = membre(c, compte, "consultation")
    restreindre(c, "S002")
    for f in fiches:
        assert c.get(f"/fiches/{f}")["code"] == f
        a.get(f"/fiches/{f}", statut=404)
        assert f not in str(a.get("/operations")) and f not in str(a.get("/resume")) and f not in str(a.get("/events"))
    for m in ("M48", "M05", "M07", "M44", "M52"):
        assert a.get(f"/modules/{m}")["fiches"] == []
    c.post("/sources/S002/retrait", {"motif": "retirée"})
    for f in fiches[:3]:                       # contenu recopié : plus personne
        c.get(f"/fiches/{f}", statut=404)
    assert c.get(f"/fiches/{fiches[4]}")["code"] == fiches[4]     # un simple code n'est pas un contenu


def test_integration_d_une_version_suit_l_ancienne(client):
    c = client
    c.importer("a.txt", "L01 — ANCIENTEXTE confidentiel\nL02 — b"), c.importer("a2.txt", "L01 — nouveau\nL02 — b", precedente="S001")
    f = c.op("M49.1", {"source": "S002"})["code"]
    c.op("M49.2", {}, f)
    c.post("/sources/S001/retrait", {"motif": "retirée"})
    c.get(f"/fiches/{f}", statut=404)


def test_garde_automatique_sur_un_module_negligent(client, compte):
    """Une opération qui déclare « perimetre » puis recopie un titre ou un énoncé ne peut plus le laisser fuir."""
    import uuid

    from backend.domain.contexte import ouvrir
    from backend.modules import cadre
    from backend.storage.base import transaction
    from backend.storage.models import User
    c = client
    c.importer("a.txt", "L01 — une chose"), c.importer("b.txt", "L01 — autre", titre="Titre tout à fait privé")
    assertion(c, "S002@1:L01", "Énoncé tout à fait privé")

    def negligente(op, e):
        ss = [op.source("S002", "perimetre")]
        return cadre.Sortie({"titres": [s.titre for s in ss], "phrase": "Vu : " + op.lister("A")[0].donnees["enonce"]})
    ancienne, vue = cadre.OPERATIONS["M41.4"], cadre.VUES["M41"]
    cadre.VUES["M41"] = lambda art: []
    cadre.OPERATIONS["M41.4"] = cadre.DefOperation("M41.4", cadre.Entree, negligente, ancienne.permission, True)
    try:
        with transaction() as db:
            ctx = ouvrir(db, uuid.UUID(c.case), db.query(User).filter_by(login=c.login).one())
            f = cadre.executer(ctx, "M41.4", {})["code"]
    finally:
        cadre.OPERATIONS["M41.4"] = ancienne
    cadre.VUES["M41"] = lambda art: []
    try:
        _verifier_garde(c, compte, f)
    finally:
        cadre.VUES["M41"] = vue


def _verifier_garde(c, compte, f):
    deps = {(d["ref"], d["nature"]) for d in c.get(f"/fiches/{f}")["dependances"]}
    assert ("S002", "derivation") in deps and ("A001", "derivation") in deps
    a = membre(c, compte, "consultation")
    restreindre(c, "S002")
    a.get(f"/fiches/{f}", statut=404)


def test_impact_partiel_sans_code(client, compte):
    c = client
    c.importer("a.txt", "L01 — aaa chose"), c.importer("p.txt", "L01 — ppp privé")
    x = objet(c, "ENT", {"libelle": "TITRE PRIVE"}, titre="TITRE PRIVE", deps=["S001", "S002"])
    restreindre(c, "S002")
    a = membre(c, compte, "analyste")
    a.importer("a2.txt", "L01 — nouveau texte", precedente="S001")
    f = a.op("M49.1", {"source": "S003"})["code"]
    a.op("M49.2", {}, f)
    r = a.op("M49.3", {}, f)
    assert r["etat_operation"] == "partielle" and r["sections"]["3"]["sortie"]["impact_partiel"] and "Impact partiel" in r["sections"]["3"]["motif"]
    assert x not in str(r) and "PRIVE" not in str(r) and c.get(f"/objects/{x}")["a_reexaminer"] is True


def test_entites_reunies_avec_un_dependant_masque(client, compte):
    c = client
    c.importer("a.txt", "L01 — Paul et P. sont là"), c.importer("p.txt", "L01 — privé")
    m = lambda g: {"citation": "S001@1:L01", "graphie": g}  # noqa: E731
    f = c.op("M10.1", {"entites": [{"libelle": "Paul", "type": "personne", "mentions": [m("Paul")]}, {"libelle": "P.", "type": "personne", "mentions": [m("P.")]}]})
    a_, b_ = f["sections"]["1"]["sortie"]["entites"]
    x = objet(c, "XX", {"v": 1}, deps=[a_, "S002"])
    restreindre(c, "S002")
    u = membre(c, compte, "analyste")
    u.op("M10.3", {"a": a_, "b": b_, "concordances": [{"genre": "nom", "citation": "S001@1:L01", "portee": "même nom"}, {"genre": "lieu", "citation": "S001@1:L01", "portee": "même lieu"}],
                   "recherche_contre_indices": True, "trancherait": "un acte civil"}, f["code"])
    r = u.op("M10.4", {"sens": "reunir"}, f["code"])
    assert r["sections"]["4"]["sortie"]["apres"]["impact_partiel"] and x not in str(r)


def test_aucune_sortie_du_gel(client, compte):
    c = client
    c.importer("sec.txt", "L01 — retard 180 s", reserver=True, non_lue=True)
    f, t = prediction(c, "R01")
    assert geler(c, f)["qualification"] == "prospective"
    a = membre(c, compte, "analyste")
    c.post("/holds/R01/release")
    o = a.get(f"/objects/{t}")
    for u in (a, c):
        for etat in ("brouillon", "en_attente", "realise", "n_importe_quoi"):
            u.post(f"/objects/{t}/revisions", {"donnees": {**o["donnees"], "critere_lecture": "réécrit"}, "rev_base": o["rev"], "etat": etat, "motif": "réécrit"}, statut=422 if u is c else 403)
    a.post(f"/objects/{t}/revisions", {"donnees": {**o["donnees"], "qualification": "retrospective", "critere_lecture": "réécrit"}, "rev_base": o["rev"], "motif": "réécrit"}, statut=403)
    assert a.get(f"/objects/{t}")["rev"] == o["rev"]
    a.post(f"/tests/{t}/resultat", {"issue": "favorable", "retour": "S001@1:L01"}, statut=403)
    r = c.post(f"/tests/{t}/resultat", {"issue": "favorable", "retour": "S001@1:L01, retard de 180 s"})
    n = c.get(f"/objects/{t}")
    assert (r["etat"], n["etat"], n["donnees"]["critere_lecture"]) == ("realise", "realise", o["donnees"]["critere_lecture"]) and "180" in n["donnees"]["retour"]
    c.post(f"/tests/{t}/resultat", {"issue": "favorable", "retour": "encore"}, statut=409)


def test_prediction_apres_revelation_ou_lecture(client):
    c = client
    c.importer("sec.txt", "L01 — retard 180 s", reserver=True, non_lue=True, titre="Registre de la capitainerie")
    c.importer("vu.txt", "L01 — retard 200 s", reserver=True)                     # déposée sans déclaration : réputée lue
    f, _ = prediction(c, "R02")
    g = geler(c, f)
    assert g["qualification"] == "retrospective" and "R02" in g["motif_qualification"]
    f, _ = prediction(c, "R01", question="Quel écart d'horloge ?")
    assert geler(c, f)["qualification"] == "prospective"
    c.post("/holds/R01/release")
    for i, (support, question) in enumerate((("S001", "Première autre question ?"), ("extrait du Registre de la capitainerie", "Deuxième autre question ?"), ("sans le nommer", "Quel écart d'horloge ?"))):
        f, _ = prediction(c, None, support=support, question=question)
        assert geler(c, f)["qualification"] == "retrospective", i
    f, _ = prediction(c, None, support="acte à demander", question="Question vraiment neuve ?")
    assert geler(c, f)["qualification"] == "prospective"


def test_ouverture_constatee_une_fois_par_lecteur(client, compte):
    import uuid

    from backend.storage.base import transaction
    from backend.storage.models import Exposition
    c = client
    c.importer("a.txt", "L01 — un")
    a = membre(c, compte, "consultation")
    a.get("/sources"), a.get("/sources/S001")                                     # une fiche de catalogue n'est pas une lecture

    def lecteurs():
        with transaction() as db:
            return [x.lecteur for x in db.query(Exposition).filter_by(case_id=uuid.UUID(c.case), statut="constatee")]
    assert lecteurs() == []
    for _ in range(3):
        a.get("/sources/S001/units"), a.http.get(a.url("/sources/S001/original")), a.get("/citation", params={"ref": "S001@1:L01"})
    moi = next(m["id"] for m in c.get("/members") if m["login"] == a.login)
    assert lecteurs() == [moi]
    c.importer("r.txt", "L01 — réservée", reserver=True)
    assert len(lecteurs()) == 2
    c.importer("r2.txt", "L01 — autre réservée", reserver=True, non_lue=True)
    assert len(lecteurs()) == 2
    c.importer("x.txt", "abc", statut=422, non_lue=True)


def test_reserve_consignee_sans_titre(client):
    c = client
    avant = c.get("")["revision"]
    c.importer("nom-SECRETNOM.txt", "L01 — x", reserver=True, non_lue=True, titre="SECRETTITRE", motif_reserve="SECRETMOTIF")
    r = c.get("/revisions")
    j = r["decisions"][0]
    assert r["revision"] > avant and j["objet"] == "R01" and "sans lecture" in j["decision"]
    assert not any(x in str(r) for x in ("SECRETNOM", "SECRETTITRE", "SECRETMOTIF", "S001"))


def test_etats_et_extrait_d_une_revision_directe(client, compte):
    c = client
    c.importer("a.txt", "L01 — un")
    hypothese(c, "p")
    a_ = assertion(c, "S001@1:L01", "une chose")
    u = membre(c, compte, "analyste")
    rev = lambda x, code, statut=201, **kw: x.post(f"/objects/{code}/revisions", {"donnees": x.get(f"/objects/{code}")["donnees"] | kw.pop("d", {}), "rev_base": x.get(f"/objects/{code}")["rev"], "motif": "essai direct", **kw}, statut=statut)  # noqa: E731
    rev(u, "H01", 403, etat="ecartee_sous_condition"), rev(u, a_, 403, etat="approuvee")
    rev(c, "H01", 422, etat="nimporte_quoi"), rev(u, "H01", 422, etat="nimporte_quoi")
    assert rev(u, "H01", etat="fragilisee")["etat"] == "fragilisee" and rev(c, a_, etat="approuvee")["etat"] == "approuvee"
    r = rev(u, a_, d={"extrait": "TEXTE INVENTÉ", "enonce": "autre énoncé"})
    assert r["donnees"]["extrait"] == "un" and r["etat"] == "a_examiner"          # retouchée par qui ne décide pas : à revoir
    rev(u, a_, 422, d={"citation": "S001@1:L09"})
    lot = objet(c, "LOT", {"lignes": [], "nombres": {}})
    for code in (lot, objet(c, "AUT", {"destinataire": "DOS-0001", "refs": []})):
        rev(u, code, 422)


def test_extrait_falsifie_detecte_au_controle(client):
    c = client
    c.importer("a.txt", "L01 — un")
    objet(c, "A", {"enonce": "x", "citation": "S001@1:L01", "extrait": "TEXTE INVENTÉ", "nature": "declaration"}, deps=["S001@1:L01"])
    f = c.op("M52.1", {"limites": ["x"]})["code"]
    s = c.op("M52.2", {"unites_et_signes_relus": True, "conclusions_negatives_relues": True}, f)["sections"]["2"]["sortie"]
    assert s["conforme"] is False and s["citations_infideles"] == ["A001 (S001@1:L01)"]
    oublier(c.case)


def test_dependances_suivent_une_revision_directe(client):
    c = client
    c.importer("a.txt", "L01 — un"), c.importer("b.txt", "L01 — deux")
    x, y, z = assertion(c, "S001@1:L01", "énoncé un"), assertion(c, "S001@1:L01", "encore"), assertion(c, "S002@1:L01", "énoncé deux")
    d = objet(c, "D", {"a1": x, "a2": y, "categorie": "divergence", "motif": "abc", "autre_explication": "abc"}, etat="ouvert", deps=[x, y])
    o = c.get(f"/objects/{d}")
    c.post(f"/objects/{d}/revisions", {"donnees": {**o["donnees"], "a2": z}, "rev_base": 1, "motif": "autre énoncé"})
    assert {q["ref"] for q in c.get(f"/objects/{d}")["dependances"] if q["nature"] != "mention"} == {x, z}
    c.post("/sources/S002/retrait", {"motif": "retirée"})
    c.get(f"/objects/{d}", statut=404)


def test_doublon_d_une_piece_cachee(client, compte):
    c = client
    c.importer("sec.txt", "L01 — x", reserver=True)
    a = membre(c, compte, "analyste")
    r = a.importer("autre.txt", "L01 — x")
    assert r["source"] == "S002" and r["nouveau"] and "S001" not in str(r) and a.get("/sources/S002/units")["unites"]
    c.importer("b.txt", "L01 — y")
    restreindre(c, "S003")
    r = a.importer("autre.txt", "L01 — y")
    assert r["nouveau"] and r["source"] == "S004" and "S003" not in str(a.get("/events"))
    # Le contenu réservé est désormais lisible : plus de prédiction prospective.
    f, _ = prediction(c, "R01")
    assert geler(c, f)["qualification"] == "retrospective"


def test_operations_et_reprise_sans_code_masque(client, compte):
    c = client
    c.importer("a.txt", "L01 — un"), c.importer("b.txt", "L01 — deux")
    f = c.op("M09.1", {"citation": "S002@1:L01"})["code"]
    a = membre(c, compte, "consultation")
    restreindre(c, "S002")
    assert f not in str(a.get("/operations")) + str(a.get("/modules/M09")) + str(a.get("/resume")) and f in str(c.get("/operations"))


def test_idempotence_liee_au_corps_et_aux_droits(client):
    c = client
    c.importer("a.txt", "L01 — un\nL02 — deux")
    url, d = "/modules/M09/operations/1", lambda ref: {"donnees": {"citation": ref}}
    x = c.post(url, d("S001@1:L01"), cle="k1")
    assert c.post(url, d("S001@1:L01"), cle="k1") == x
    c.post(url, d("S001@1:L02"), cle="k1", statut=409)
    c.importer("z.txt", "L01 — octets", cle="imp")
    c.importer("z.txt", "L01 — autres octets", cle="imp", statut=409)
    c.post("/sources/S001/retrait", {"motif": "droits"}, cle="r1")
    assert c.post("/sources/S001/retrait", {"motif": "droits"}, cle="r1")["etat"] == "retire"
    assert "deux" not in str(c.post(url, d("S001@1:L01"), cle="k1", statut=409))


def test_csrf_non_ascii_et_connexion_ralentie(client, compte):
    from backend.domain import comptes
    c = client
    r = c.http.post(c.url("/operations/M01.1/sans-objet"), json={"motif": "essai"}, headers={"x-csrf-token": "é".encode("latin-1")})
    assert r.status_code == 403
    essai = lambda mdp, login=c.login: c.http.post("/api/v1/session", json={"login": login, "mot_de_passe": mdp})  # noqa: E731
    assert [essai("faux").status_code for _ in range(comptes.LIBRES)] == [401] * comptes.LIBRES
    r = essai(MDP)
    assert r.status_code == 429 and r.json()["erreur"]["details"]["attente_s"] >= 1
    assert essai(MDP, compte().login).status_code == 200                           # les autres comptes ne sont pas freinés
    with comptes._verrou:
        n, le = comptes._echecs[c.login]
        comptes._echecs[c.login] = (n, le - 120)
    assert essai(MDP).status_code == 200 and essai("faux").status_code == 401 and essai(MDP).status_code == 200


def test_dernier_administrateur(compte):
    from backend.storage.base import transaction
    from backend.storage.models import User
    adm = compte(admin=True)
    with transaction() as db:
        autres = [u.login for u in db.query(User).filter(User.admin_technique, User.actif, User.login != adm.login)]
        db.query(User).filter(User.login.in_(autres)).update({"actif": False})
    try:
        ids = {x["login"]: x["id"] for x in adm.http.get("/api/v1/utilisateurs").json()}
        assert adm.http.patch(f"/api/v1/utilisateurs/{ids[adm.login]}", json={"actif": False}).status_code == 422
        second = compte(admin=True)
        ids = {x["login"]: x["id"] for x in adm.http.get("/api/v1/utilisateurs").json()}
        assert adm.http.patch(f"/api/v1/utilisateurs/{ids[adm.login]}", json={"actif": False}).status_code == 200
        assert second.http.get("/api/v1/utilisateurs").status_code == 200
    finally:
        with transaction() as db:
            db.query(User).filter(User.login.in_(autres)).update({"actif": True})


def test_effacement_d_une_piece_retiree(client, compte):
    from sqlalchemy import text

    from backend.config import config
    from backend.storage.base import transaction
    c = client
    c.importer("nom-EFFMARQ.txt", "L01 — EFFMARQ bleu\nL02 — suite", titre="Titre EFFMARQ", provenance="prov EFFMARQ")
    c.importer("b.txt", "L01 — reste")
    a1, a2 = assertion(c, "S001@1:L01", "EFFMARQ est bleu"), assertion(c, "S002@1:L01", "reste")
    d = c.get(f"/objects/{a2}")["donnees"]
    c.post(f"/objects/{a2}/revisions", {"donnees": {**d, "citation": "S001@1:L02", "enonce": "EFFMARQ passager"}, "rev_base": 1, "motif": "erreur EFFMARQ"})
    c.post(f"/objects/{a2}/revisions", {"donnees": d, "rev_base": 2, "motif": "retour"})
    c.op("M05.1", {}, statut=200)
    e = c.post("/exports", {"genre": "json"}, cle="exp")["code"]
    adj = membre(c, compte, "analyste")
    c.get("/sources/S001/effacement", statut=409), c.post("/sources/S001/effacement", {"confirmation": "S001", "motif": "sans retrait"}, statut=409)
    c.post("/sources/S001/retrait", {"motif": "demande EFFMARQ"})
    adj.post("/sources/S001/effacement", {"confirmation": "S001", "motif": "non permis"}, statut=403)
    c.post("/sources/S001/effacement", {"confirmation": "S002", "motif": "mauvais code"}, statut=422)
    p = c.get("/sources/S001/effacement")
    assert p["elements_supprimes"]["A"] == 1 and p["anciennes_revisions_supprimees"] == 1
    fichiers = {f.name for f in (config().donnees / c.case / "originaux").iterdir()}
    r = c.post("/sources/S001/effacement", {"confirmation": "S001", "motif": "fin de conservation"})
    assert r["etat"] == "efface" and r["elements_supprimes"]["A"] == 1 and "exports déjà produits" in r["portee"]
    assert len(fichiers - {f.name for f in (config().donnees / c.case / "originaux").iterdir()}) == 1
    c.get(f"/objects/{a1}", statut=404)
    assert [x["rev"] for x in c.get(f"/objects/{a2}/revisions")] == [1, 3]
    # Plus aucune trace du contenu dans la base de ce dossier, hors des exports conservés.
    with transaction() as db:
        for t, col in (("sources", "titre || meta::text"), ("acquisitions", "nom_fichier || coalesce(provenance, '')"), ("unites", "texte"), ("extraits", "texte"), ("objets", "titre"), ("evenements", "donnees::text"),
                       ("operations_methode", "motif || sorties::text")):
            assert not db.scalar(text(f"select count(*) from {t} where case_id = :c and {col} like '%EFFMARQ%'"), {"c": c.case}), t
        assert not db.scalar(text("select count(*) from revisions r join objets o on o.id = r.objet_id where o.case_id = :c and (r.donnees::text like '%EFFMARQ%' or r.motif like '%EFFMARQ%')"), {"c": c.case})
        assert not db.scalar(text("select count(*) from idempotences where portee like :c and reponse::text like '%EFFMARQ%'"), {"c": f"{c.case}%"})
    j = c.get("/revisions")["decisions"][0]
    assert j["objet"] == "S001" and j["apres"] == "efface" and j["motif"] == "fin de conservation" and "EFFMARQ" not in str(c.get("/revisions"))
    h = next(x for x in c.get("/hors-circuit")["pieces"] if x["code"] == "S001")
    assert h["etat"] == "efface" and h["sha256"] is None
    c.post("/sources/S001/retablissement", {"motif": "trop tard"}, statut=404)
    assert c.http.get(c.url(f"/exports/{e}/fichier")).status_code == 404
    assert c.importer("neuf.txt", "L01 — EFFMARQ bleu\nL02 — suite")["source"] == "S003"


def test_conservation_signale_sans_effacer(client, compte):
    import uuid

    from backend.storage.base import transaction
    from backend.storage.models import Source
    c = client
    c.importer("a.txt", "L01 — un"), c.importer("b.txt", "L01 — deux")
    assert c.get("/conservation")["depassees"] == []
    membre(c, compte, "analyste").envoyer("PUT", "/conservation", {"jours": 30, "motif": "abc"}, statut=403)
    c.envoyer("PATCH", "", {"politiques": {"fournisseurs_autorises": []}, "revision_base": c.get("")["revision"]})
    c.envoyer("PUT", "/conservation", {"jours": 0, "motif": "abc"}, statut=422)
    c.envoyer("PUT", "/conservation", {"jours": 30, "motif": "règle interne"})
    with transaction() as db:
        s = db.query(Source).filter_by(case_id=uuid.UUID(c.case), code="S001").one()
        s.cree_le = s.cree_le.replace(year=2020)
    r = c.get("/conservation")
    assert [x["source"] for x in r["depassees"]] == ["S001"] and len(c.get("/sources")["sources"]) == 2
    assert c.get("")["politiques"] == {"fournisseurs_autorises": [], "conservation_jours": 30}


def test_jugement_du_test_par_le_depot(client):
    """Même sans passer par M39, un test gelé garde ses règles."""
    t = test_vise(client)
    assert client.post(f"/tests/{t}/freeze")["qualification"] == "prospective"
    client.post(f"/tests/{t}/freeze", statut=409)


@pytest.mark.parametrize(("chemin", "module"), [("time-solves", "M20"), ("media", "M24"), ("corpora", "M29"), ("comparisons", "M16"), ("reports", "M52")])
def test_lectures_par_famille(client, compte, chemin, module):
    c = client
    c.importer("a.txt", "L01 — un")
    c.op("M20.1", {"depart": {"min": "8 h", "max": "8 h", "hypothese": True}, "arrivee": {"min": "9 h", "max": "9 h", "hypothese": True}, "duree": {"min": "1", "libre": True, "hypothese": True}})
    c.op("M52.1", {"limites": ["x"]})
    r = c.get(f"/{chemin}")
    assert module in {m["id"] for m in r["modules"]} and r["total_fiches"] == len(r["fiches"]) == len([m for m in r["modules"] for f in c.get(f"/modules/{m['id']}")["fiches"]])
    assert c.get(f"/{chemin}", params={"module": module})["modules"][0]["id"] == module
    if chemin == "reports":
        c.post("/exports", {"genre": "json"})
        a = membre(c, compte, "analyste")
        assert c.get("/reports")["total_objets"] == 1 and a.get("/reports")["total_objets"] == 0
    compte_ = compte()
    compte_.case = c.case
    compte_.get(f"/{chemin}", statut=404)
