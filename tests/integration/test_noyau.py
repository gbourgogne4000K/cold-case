"""Invariants du noyau : isolation, réserve, concurrence, idempotence, impacts, sessions."""
import pytest


def _h(c, code=None, **kw):
    """Crée un objet directement par le dépôt, hors module."""
    import uuid
    from backend.domain.contexte import Ctx
    from backend.storage import depot
    from backend.storage.base import transaction
    from backend.storage.models import Case
    with transaction() as db:
        return depot.creer(Ctx(db, db.get(Case, uuid.UUID(c.case)), None, "responsable"), **kw).code


def _test_vise(c, reserve):
    return _h(c, categorie="T", donnees={"hypotheses": ["H01", "H02"], "question": "Retard ?", "critere_lecture": "borne", "si_favorable": "a",
                                         "si_defavorable": "b", "si_inexploitable": "c", "reserve": reserve})


def test_deux_dossiers_meme_code_sont_isoles(compte):
    a, b = compte(), compte()
    a.dossier(), b.dossier()
    a.importer("x.txt", "secret de A"), b.importer("x.txt", "contenu de B")
    assert b.get("/sources/S001/units")["unites"][0]["texte"] == "contenu de B"
    b.case = a.case
    for ch in ("", "/sources", "/sources/S001", "/sources/S001/original", "/events", "/operations", "/modules/M09"):
        b.get(ch, statut=404)


def test_ecriture_refusee_sans_csrf_ni_origine(client):
    url = client.url("/imports")
    jeton = client.http.headers.pop("x-csrf-token")
    assert client.http.post(url, files={"fichier": ("a", b"x")}).status_code == 403
    client.http.headers["x-csrf-token"] = jeton
    assert client.http.post(url, files={"fichier": ("a", b"x")}, headers={"origin": "http://ailleurs.test"}).status_code == 403


def test_admin_technique_ne_lit_pas_les_dossiers(compte, client):
    admin = compte(admin=True)
    admin.case = client.case
    admin.get("", statut=404)


def test_reserve_invisible_puis_revelee_apres_gel(client):
    r = client.importer("registre-retard.txt", "MARQUEUR retard de 3 min", reserver=True, non_lue=True, titre="MARQUEUR titre")
    assert r["etat"] == "reserve"
    for ch in ("/sources", "/events", "/revisions", "/operations", "/impacts"):
        assert "MARQUEUR" not in str(client.get(ch)) and "registre" not in str(client.get(ch))
    client.get("/sources/S001/units", statut=404)
    client.get("/citation", statut=404, params={"ref": "S001@1:l1"})
    client.post("/holds/R01/release", statut=409)                 # aucun test rattaché
    t = _test_vise(client, "R01")
    client.post("/holds/R01/release", statut=409)                 # test non gelé
    assert client.post(f"/tests/{t}/freeze")["qualification"] == "prospective"
    x = client.post("/holds/R01/release", cle="k1")
    assert x["source"] == "S001" and client.post("/holds/R01/release", cle="k1") == x
    assert "MARQUEUR" in client.get("/sources/S001/units")["unites"][0]["texte"]
    o = client.get(f"/objects/{t}")
    assert o["etat"] == "gele"
    client.post(f"/objects/{t}/revisions", {"donnees": o["donnees"], "rev_base": o["rev"], "motif": "après coup"}, statut=422)
    n = client.post(f"/objects/{t}/revisions", {"donnees": {**o["donnees"], "qualification": "retrospective", "si_favorable": "z"}, "rev_base": o["rev"],
                                                "motif": "après coup"})
    assert n["rev"] == o["rev"] + 1 and client.get(f"/objects/{t}", params={"rev": o["rev"]})["donnees"]["si_favorable"] == "a"


def test_conflit_de_revision_presente_la_comparaison(client):
    h = _h(client, categorie="H", donnees={"question": "q", "proposition": "p"}, etat="ouverte")
    client.post(f"/objects/{h}/revisions", {"donnees": {"question": "q", "proposition": "p2"}, "rev_base": 1, "motif": "précision"})
    r = client.post(f"/objects/{h}/revisions", {"donnees": {"question": "q", "proposition": "p3"}, "rev_base": 1, "motif": "autre"}, statut=409)
    d = r["erreur"]["details"]
    assert (d["base"]["proposition"], d["courant"]["proposition"], d["propose"]["proposition"]) == ("p", "p2", "p3")


def test_import_idempotent_et_doublon(client):
    a = client.importer("a.txt", "contenu", cle="c1")
    assert client.importer("a.txt", "contenu", cle="c1")["rejoue"] is True
    d = client.importer("copie.txt", "contenu", cle="c2")
    assert d["source"] == a["source"] and d["nouveau"] is False
    s = client.get("/sources/S001")
    assert len(s["remises"]) == 2 and len(client.get("/sources")["sources"]) == 1


def test_nouvelle_version_marque_les_descendants_seulement(client):
    client.importer("a.txt", "ligne A"), client.importer("b.txt", "ligne B")
    a = _h(client, categorie="ENT", donnees={"nom": "x"}, deps=["S001@1:l1"])
    b = _h(client, categorie="ENT", donnees={"nom": "y"}, deps=["S002@1:l1"])
    c = _h(client, categorie="ENT", donnees={"nom": "z"}, deps=[a])
    r = client.importer("a2.txt", "ligne A corrigée", precedente="S001")
    assert r["impacts"] == sorted([a, c])
    assert client.get(f"/objects/{b}")["a_reexaminer"] is False and client.get(f"/objects/{c}")["a_reexaminer"] is True
    assert client.get("/sources/S001/units")["unites"][0]["texte"] == "ligne A"


def test_source_restreinte_masque_ses_derives(client):
    import uuid
    from backend.storage.base import transaction
    from backend.storage.models import Source
    client.importer("a.txt", "ligne A")
    a = _h(client, categorie="ENT", donnees={"nom": "x"}, titre="DERIVE", deps=["S001@1:l1"])
    c = _h(client, categorie="ENT", donnees={"nom": "z"}, titre="DERIVE2", deps=[a])
    with transaction() as db:
        db.query(Source).filter(Source.case_id == uuid.UUID(client.case)).update({"restreinte_a": []})
    client.get(f"/objects/{c}", statut=404)
    assert client.get("/entities")["total"] == 0 and "DERIVE" not in str(client.get("/revisions"))


def test_revision_immuable_en_base(client):
    from sqlalchemy.exc import DBAPIError
    from backend.storage.base import transaction
    from backend.storage.models import Revision
    _h(client, categorie="ENT", donnees={"nom": "x"})
    with pytest.raises(DBAPIError), transaction() as db:
        db.query(Revision).update({"motif": "altéré"})


def test_approuver_ne_perime_rien_corriger_si(client):
    from tests.modules.outils import assertion
    client.importer("a.txt", "L01 — La lampe est allumée.")
    a = assertion(client, "S001@1:L01", "La lampe est allumée")
    b = _h(client, categorie="ENT", donnees={"nom": "x"}, deps=[a])
    o = client.get(f"/objects/{a}")
    client.post(f"/objects/{a}/revisions", {"donnees": o["donnees"], "rev_base": 1, "etat": "approuvee", "motif": "conforme au passage"})
    assert client.get("/impacts")["elements"] == []
    r = client.post(f"/objects/{a}/revisions", {"donnees": {**o["donnees"], "enonce": "Une lampe est allumée"}, "rev_base": 2, "motif": "énoncé précisé"})
    assert r["titre"] == "Une lampe est allumée" and [x["code"] for x in client.get("/impacts")["elements"]] == [b]
