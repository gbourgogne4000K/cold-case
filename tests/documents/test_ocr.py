"""Lecture automatique hors import, révisions de transcription, mots fragiles et revue visuelle."""
import pytest

from backend.documents.ocr import sensible

from . import fabrique as fab
from .test_extraction import unites


def test_pdf_scanne_lu_apres_import(client):
    r = client.importer("scan.pdf", fab.pdf([fab.image("Le portail est fermé\nà 21 h 07"), "Page native", fab.image("Aucune voiture")]))
    assert r["etat"] == "partiel"
    avant = unites(client)
    assert [u["geometrie"].get("ocr") for u in avant] == ["en_attente", None, "en_attente"] and avant[0]["texte"] == ""
    assert client.get("/search", params={"q": "portail"})["perimetre"]["unites_non_lues"] == 2
    natif = client.post("/sources/S001/spans", {"ref": "S001@1:p2"})
    r = client.post("/sources/S001/ocr", {"limite": 1})
    assert r["lues"] == ["p1"] and r["restantes"] == 1 and r["rev"] == 2 and r["etat"] == "partiel"
    r = client.post("/sources/S001/ocr", {})
    assert r["lues"] == ["p3"] and r["restantes"] == 0 and r["rev"] == 3 and r["etat"] == "pret"
    p1 = unites(client)[0]
    assert "portail est fermé" in p1["texte"] and p1["moteur"] == "tesseract"
    m = next(m for m in p1["geometrie"]["mots"] if p1["texte"][m[0]:m[1]] == "portail")
    assert 0 < m[2] < m[4] < 400 and 0 < m[3] < m[5] < 300 and 0 <= m[6] <= 100
    # L'ancienne transcription et sa citation sont intactes.
    assert unites(client, rev=1)[0]["texte"] == ""
    c = client.get("/citation", params={"ref": natif["ref"]})
    assert c["texte"] == natif["texte"] and c["rev"] == 1 and c["transcription_courante"] == 3
    assert client.get("/search", params={"q": "portail"})["resultats"][0]["ref"] == "S001@3:p1"
    assert client.post("/sources/S001/ocr", {})["lues"] == []


def test_ocr_refuse_hors_perimetre(client):
    client.importer("t.txt", "abc")
    client.post("/sources/S001/ocr", {}, statut=422)
    client.importer("i.png", fab.image("mot"))
    client.post("/sources/S002/ocr", {"unites": ["img9"]}, statut=422)
    client.post("/sources/S009/ocr", {}, statut=404)


@pytest.mark.parametrize("mot,nature", [("21h07", "heure"), ("pas", "négation"), ("n'a", "négation"), ("1,80", "quantité"), ("2l", "quantité"), ("portail", None)])
def test_mots_sensibles(mot, nature):
    assert sensible(mot) == nature


def _fragile(client):
    """Page lue puis rendue fragile : une confiance faible posée sur l'heure, comme la rend Tesseract sur un scan pauvre."""
    import uuid

    from sqlalchemy import select

    from backend.storage.base import transaction
    from backend.storage.models import Source, Unite
    client.importer("i.png", fab.image("Fermeture à 21h07"))
    client.post("/sources/S001/ocr", {})
    with transaction() as db:
        u = db.scalar(select(Unite).join(Source, Source.id == Unite.source_id).where(Source.case_id == uuid.UUID(client.case), Unite.transcription_rev == 2))
        a = u.texte.index("21")
        u.geometrie = {**u.geometrie, "revue_visuelle": [{"debut": a, "fin": a + 5, "texte": u.texte[a:a + 5], "nature": "heure", "confiance": 41}]}
        return u.texte


def test_revue_visuelle_exigee_puis_levee(client):
    texte = _fragile(client)
    r = client.post("/coverage", {"source": "S001", "unite": "image", "etat": "verifie", "debut": 1, "fin": 1}, statut=422)
    assert r["erreur"]["details"]["a_revoir"] == [[1, 1]]
    assert client.get("/coverage")["pieces"][0]["bilans"][0]["a_revoir_a_l_oeil"] == [[1, 1]]
    assert client.post("/citation/controle", {"ref": "S001@2:img1"})["fragilites"][0]["nature"] == "heure"
    client.post("/sources/S001/corrections", {"repere": "img1", "texte": texte, "motif": "  "}, statut=422)
    r = client.post("/sources/S001/corrections", {"repere": "img1", "texte": texte, "motif": "heure relue sur l'image"})
    assert r["confirme"] and r["rev"] == 3
    client.post("/coverage", {"source": "S001", "unite": "image", "etat": "examine", "debut": 1, "fin": 1})
    client.post("/coverage", {"source": "S001", "unite": "image", "etat": "verifie", "debut": 1, "fin": 1})


def test_correction_touche_seulement_ce_qui_cite_l_unite(client):
    client.importer("t.txt", "La grille était ouverte\nLe phare tourne\nIl pleut")
    for ref in ("l1", "l2"):
        f = client.op("M09.1", {"citation": f"S001@1:{ref}"})["code"]
        client.op("M09.2", {"propositions": [{"enonce": f"Constat {ref}"}]}, f)
        client.op("M09.3", {"codages": [{"rang": 1, "nature": "observation"}]}, f)
        client.op("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "ferme"}]}, f)
        client.op("M09.5", {}, f)
    r = client.post("/sources/S001/corrections", {"repere": "l1", "texte": "La grille était couverte", "motif": "relu sur l'original", "rev_base": 1})
    assert r["avant"] == "La grille était ouverte" and set(r["impacts"]) >= {"A001", "M09-01"} and not {"A002", "M09-02"} & set(r["impacts"])
    a = {x["code"]: x for x in client.get("/assertions")["elements"]}
    assert a["A001"]["a_reexaminer"] and a["A001"]["donnees"]["extrait"] == "La grille était ouverte" and not a["A002"]["a_reexaminer"]
    client.post("/sources/S001/corrections", {"repere": "l1", "texte": "autre", "motif": "encore", "rev_base": 1}, statut=409)
    client.post("/sources/S001/corrections", {"repere": "l2", "texte": "Le phare tourne", "motif": "rien à dire"}, statut=422)


def test_ocr_ne_remplace_pas_une_correction(client):
    client.importer("i.png", fab.image("mot"))
    client.post("/sources/S001/corrections", {"repere": "img1", "texte": "saisi à la main", "motif": "lecture sur l'image"})
    client.post("/sources/S001/ocr", {"unites": ["img1"]}, statut=422)
    assert unites(client)[0]["texte"] == "saisi à la main"
