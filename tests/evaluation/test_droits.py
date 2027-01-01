import pytest

from backend.api.app import creer_app

from .outils import Campagne, appel, petit_cas, piste


@pytest.fixture
def camp(compte):
    c = Campagne(compte, cas=[petit_cas(1), petit_cas(2, 2), petit_cas(3, 3)])
    c.r("POST", "/figer")
    return c


@pytest.mark.recette("X06")
def test_recherche_seule_limitee_cote_serveur(camp):
    """La copie existe, son identifiant est connu, et pourtant aucune route de l'application n'y répond au lecteur."""
    lec = camp.lecteurs[0]
    d = camp.demarrer(lec, "recherche_seule")
    assert d["dossier"] is None
    from sqlalchemy import select

    from backend.evaluation.modeles import Passage
    from backend.storage.base import transaction
    with transaction() as db:
        copie = db.scalar(select(Passage.copie_id).where(Passage.code == d["code"]))
    assert str(copie) not in {x["id"] for x in lec.http.get("/api/v1/cases").json()}
    n, valeurs = 0, {"{source}": "S001", "{module}": "M05", "{code}": "S001", "{page}": "1"}
    for chemin, methodes in creer_app().openapi()["paths"].items():
        if not chemin.startswith("/api/v1/cases/{case}"):
            continue
        u = chemin.replace("{case}", str(copie))
        for k, v in valeurs.items():
            u = u.replace(k, v)
        import re
        u = re.sub(r"{\w+}", "X1", u)
        for m in methodes:
            r = lec.http.request(m.upper(), u, **({} if m == "get" else {"json": {}}))
            # 422 : corps refusé avant tout accès au dossier. Jamais une réponse, jamais un indice d'existence.
            assert r.status_code in (404, 422), (m, u, r.status_code, r.text[:200])
            n += 1
    assert n > 300 and lec.http.get(f"/api/v1/cases/{copie}/search", params={"q": "registre"}).status_code == 404
    u = f"/passages/{d['code']}"
    assert [p["code"] for p in appel(lec, "GET", u + "/pieces")] == ["S001", "S002"] and appel(lec, "GET", u + "/recherche?q=registre")["total"] == 1
    appel(lec, "GET", u + "/pieces/S003", statut=404)
    camp.rendre(lec, d["code"])
    appel(lec, "GET", u + "/pieces", statut=403)


@pytest.mark.recette("X06")
def test_extensions_reglees_par_la_condition(camp):
    for cond, actif in (("application_initiale", False), ("application_augmentee", True)):
        lec = camp.lecteurs[0] if not actif else camp.lecteurs[1]
        camp.demarrer(lec, cond)
        a = lec.get("/extensions")["actives"]
        assert {a[f"X0{i}"] for i in range(1, 6)} == {actif}
        corps = {"question": "Demande d'essai", "affaire": "x", "lignes": [{"id": "a", "objet": "registre", "citation": "S001@1:L01"}]}
        lec.op("X01.1", corps, statut=200 if actif else 403)
        lec.op("M05.1", {}, statut=(200, 409, 422))
        lec.envoyer("PUT", "/extensions", {"inactives": []}, statut=403)
        lec.envoyer("PATCH", "", {"politiques": {}, "revision_base": 0}, statut=403)
        lec.envoyer("PUT", "/members", {"login": lec.login, "role": "responsable"}, statut=403)
        camp.rendre(lec, camp.r("GET", "/passages", qui=lec)[[p["etat"] for p in camp.r("GET", "/passages", qui=lec)].index("en_cours")]["code"])
        lec.get("", statut=404)


@pytest.mark.recette("X06")
def test_roles_et_absence_de_passe_droit(camp, compte):
    """Un administrateur technique n'a aucun accès. Chaque rôle n'a que le sien."""
    admin, lec, autre, ev = compte(True), *camp.lecteurs[:2], camp.evaluateurs[0]
    d = camp.demarrer(lec)
    assert appel(admin, "GET", "/campagnes") == []
    gets = ["", "/affectation", "/passages", "/travaux", "/resultats", "/cas/C01/scelle"]
    for g in gets:
        camp.r("GET", g, qui=admin, statut=404)
    for g, qui in [*(("/affectation", x) for x in (lec, ev)), ("/travaux", lec), ("/cas/C01/scelle", lec), ("/cas/C01/scelle", ev), ("/passages", ev), ("/passages", camp.resp)]:
        camp.r("GET", g, qui=qui, statut=403)
    gestes = [("PUT", "/protocole", {}), ("PUT", "/participants", {"login": "x", "role": "lecteur", "nature": "humain"}), ("POST", "/lot", {"lot": "pilote"}), ("POST", "/cas", petit_cas(8)), ("POST", "/figer", None),
              ("POST", "/cas/C01/expositions", {"login": "x", "detail": "entendu parler"}), ("POST", "/cas/C01/reveler", None), ("POST", "/clore", {}), ("POST", f"/passages/{d['code']}/abandon", {"motif": "empêché"})]
    for m, u, corps in gestes:
        for qui, s in ((lec, 403), (ev, 403), (admin, 404)):
            camp.r(m, u, corps, qui=qui, statut=s)
    for qui in (autre, ev, admin, camp.resp):        # le passage d'un lecteur n'est qu'à lui
        appel(qui, "GET", f"/passages/{d['code']}", statut=404), appel(qui, "GET", f"/passages/{d['code']}/pieces", statut=404)
        appel(qui, "POST", f"/passages/{d['code']}/gel", {"dossier_reconnu": False}, statut=404)
    for cle in ("graine", "participants", "cas", "versions", "affectation"):
        assert cle not in camp.r("GET", "", qui=lec) and cle not in camp.r("GET", "", qui=ev)
    attente = camp.r("GET", "/passages", qui=lec)[1]
    assert set(attente) == {"code", "ordre", "etat", "duree_min"}                 # rien sur les dossiers à venir
    appel(lec, "POST", f"/passages/{attente['code']}/demarrer", {"connait_deja": False}, statut=409)
    camp.r("POST", "/cas/C01/reveler", statut=409), camp.r("GET", "/resultats", statut=409)


def test_acces_refuse_sans_session_ni_jeton(camp):
    from fastapi.testclient import TestClient
    h = TestClient(creer_app(), base_url="http://127.0.0.1")
    assert h.get(f"/api/v1/evaluations/campagnes/{camp.id}").status_code == 401
    camp.resp.http.headers["x-csrf-token"] = "faux"
    assert camp.resp.http.post(f"/api/v1/evaluations/campagnes/{camp.id}/figer").status_code == 403


@pytest.mark.recette("X06")
def test_la_forme_d_une_citation_ne_trahit_pas_la_condition(camp):
    """Une sélection de mots ou une plage de lignes ne se fait que dans l'application : l'évaluateur reçoit partout des lignes entières, une par une."""
    def selon(d):
        refs = ["S001@1:L01", "S001@1:L02"] if d["condition"] == "recherche_seule" else ["S001@1:L01[0:6]", "S001@1:L01-L02"]
        return [piste(sources=refs)]
    camp.tout_rendre(selon)
    ev = camp.evaluateurs[0]
    vus = [appel(ev, "GET", f"/travaux/{t['code']}") for t in camp.r("GET", "/travaux", qui=ev)]
    assert len(vus) == 9
    for v in vus:
        assert [(s["ref"], s["texte"]) for s in v["pistes"][0]["sources"]] == [(f"S001@1:L0{n}", t) for n, t in enumerate(v["pieces"][0]["lignes"], 1)]
