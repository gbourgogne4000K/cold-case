import io
import json
import zipfile

import pytest

from tests.modules.outils import assertion, hypothese, objet, oublier
from tests.modules.test_m51 import REC

MARQUE = "Zéphirine Marque"


def _archive(c, code):
    r = c.http.get(c.url(f"/exports/{code}/fichier"))
    assert r.status_code == 200, r.text
    return r


def _restaurer(c, octets, statut=201):
    r = c.http.post("/api/v1/restaurations", files={"archive": ("a.zip", octets)})
    assert r.status_code == statut, r.text
    return r.json()


@pytest.fixture
def d(client):
    c = client
    c.importer("a.txt", f"L01 — {MARQUE} quitte le hall à 8 h.\nL02 — Le quai est à 600 m.")
    c.importer("b.txt", "L01 — Une image au quai à 8 h 20.")
    hypothese(c, "a"), hypothese(c, "b")
    objet(c, "ENT", {"type": "personne", "libelle": "P1", "autres_noms": [], "mentions": [{"ref": "S001@1:L01", "graphie": MARQUE}]}, deps=["S001@1:L01"])
    c.a = assertion(c, "S001@1:L01", "Départ à 8 h", "observation")
    b = lambda a, z, ref: {"min": a, "max": z, "citation": ref}  # noqa: E731
    c.t = c.op("M20.1", {"depart": b("8 h", "8 h 02", "S001@1:L01"), "arrivee": b("8 h 20", "8 h 20", "S002@1:L01"), "duree": {"distance": "600", "vitesse_max": "1", "libre": True, "citation": "S001@1:L02", "citation_vitesse": "S001@1:L02"}})["code"]
    c.op("M20.2", {}, c.t), c.op("M20.3", {}, c.t)
    calc = c.get(f"/fiches/{c.t}")["sections"]["2"]["calculs"][0]
    f = c.op("M51.1", {"propositions": [{"texte": f"Le trajet de {MARQUE} est réalisable.", "marque": "Calcul", "appuis": [calc], "conditions": [], "objection": "vitesse inconnue"}], "rivale": "H02", "desaccord": "identité"})["code"]
    c.op("M51.2", REC, f), c.op("M51.3", {"attributions": [{"acte": "passage au quai"}]}, f), c.op("M51.4", {"incertitudes": ["vitesse", "contacter essai@exemple.test"]}, f)
    c.op("M51.5", {"resume": f"{MARQUE} a pu rejoindre le quai. L'identité au quai reste indéterminée."}, f)
    c.m51 = f
    c.f = c.op("M52.1", {"limites": ["vitesse réelle inconnue"]})["code"]
    return c


CTRL = {"unites_et_signes_relus": True, "conclusions_negatives_relues": True}


@pytest.mark.recette("M52")
@pytest.mark.couvre("M52.1", "M52.2", "M52.3", "M52.4")
@pytest.mark.limite("M52.3")
@pytest.mark.transversal("Q16")
def test_restauration_equivalente_puis_piece_manquante(d):
    f = d.f
    i = d.get(f"/fiches/{f}")["sections"]["1"]["sortie"]
    assert [p["code"] for p in i["pieces"]] == ["S001", "S002"] and i["calculs"]
    r = d.op("M52.2", CTRL, f)
    assert r["etat_operation"] == "realisee" and r["sections"]["2"]["sortie"]["citations_conformes"] >= 2
    s = d.op("M52.3", {}, f)["sections"]["3"]["sortie"]
    assert s["archive"]["complete"] and s["synthese"] is None
    o = _archive(d, s["archive"]["code"]).content
    z = zipfile.ZipFile(io.BytesIO(o))
    assert "mot_de_passe" not in z.read("donnees.json").decode() and d.login not in z.read("donnees.json").decode()
    rep = d.op("M52.4", {"dernier_lot": "S001 et S002", "premiere_action": "chercher la vidéo"}, f)["sections"]["4"]["sortie"]
    assert rep["plages_en_attente"][0] == {"piece": "S001", "unite": "ligne", "plages": [[1, 2]]} and d.get("/resume")["note"]["premiere_action"] == "chercher la vidéo"
    avant, objets = d.get(f"/fiches/{d.t}"), d.get(f"/objects/{d.a}")
    origine = d.case
    x = _restaurer(d, o)
    assert x["complete"] and x["controles"]["citations_infideles"] == [] and x["controles"]["originaux_absents_ou_alteres"] == []
    d.case = x["dossier"]
    apres = d.get(f"/fiches/{d.t}")
    assert {k: v["sortie"] for k, v in apres["sections"].items()} == {k: v["sortie"] for k, v in avant["sections"].items()}
    assert d.get(f"/objects/{d.a}")["donnees"] == objets["donnees"] and d.get("/citation", params={"ref": "S001@1:L02"})["texte"] == "Le quai est à 600 m."
    assert d.post(f"/fiches/{d.t}/recalcul", {"motif": "contrôle"})["changees"] == []
    # La copie ne touche pas l'original.
    d.case = origine
    assert d.get(f"/fiches/{d.t}")["rev"] == avant["rev"]
    # Retirer une pièce obligatoire de l'archive.
    man = json.loads(z.read("manifeste.json"))
    retire = next(x["nom"] for x in man["fichiers"] if x.get("piece") == "S002")
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as n:
        for nom in z.namelist():
            if nom != retire:
                n.writestr(nom, z.read(nom))
    y = _restaurer(d, b.getvalue())
    assert y["complete"] is False and y["pieces_manquantes"] == ["S002"] and "incomplète" in y["message"] and y["controles"]["originaux_absents_ou_alteres"] == ["S002"]
    oublier(y["dossier"])


@pytest.mark.couvre("M52.5")
@pytest.mark.transversal("Q15")
@pytest.mark.parametrize("fmt", ["pdf", "md"])
def test_synthese_expurgee(d, fmt):
    from backend.reports import expurgation
    f = d.f
    d.op("M52.2", CTRL, f)
    s = d.op("M52.3", {"conclusion": d.m51, "format": fmt, "details_a_retirer": ["quai"]}, f)["sections"]["3"]["sortie"]["synthese"]
    r = _archive(d, s["code"])
    lu = expurgation.relire(r.headers["content-disposition"], r.content)
    for interdit in (MARQUE, "Zéphirine", "Zephirine", "quai", "exemple.test", "Dossier d'essai"):
        assert expurgation.plat(interdit) not in expurgation.plat(lu)
    assert "ENT01" in lu and "indéterminée" in lu
    d.op("M52.5", {"decision": "valider_la_diffusion", "relue": False, "motif": "abcdef"}, f, statut=409)
    d.op("M52.5", {"decision": "valider_la_diffusion", "relue": True, "motif": "relue en entier"}, f)
    assert d.get(f"/objects/{s['code']}")["etat"] == "valide" and "chemin" not in d.get(f"/objects/{s['code']}")["donnees"]
    # La conclusion change : la synthèse périmée ne sort plus.
    d.op("M51.5", {"resume": "Nouvelle rédaction, identité toujours indéterminée à ce stade."}, d.m51)
    assert d.http.get(d.url(f"/exports/{s['code']}/fichier")).status_code == 409


@pytest.mark.transversal("Q15")
def test_controle_retrouve_les_marqueurs_caches():
    from pypdf import PdfWriter
    from backend.reports import expurgation
    p = expurgation.pdf({"paragraphes": [("texte", "Rien de visible")]})
    assert expurgation.controler("x.pdf", p, ["Zéphirine"]) == []
    w = PdfWriter(clone_from=io.BytesIO(p))
    w.add_metadata({"/Subject": "zephirine"})
    b = io.BytesIO()
    w.write(b)
    assert expurgation.controler("x.pdf", b.getvalue(), ["Zéphirine"]) == ["terme interdit (1)"]
    w = PdfWriter(clone_from=io.BytesIO(p))
    w.add_attachment("zephirine.txt", b"x")
    b = io.BytesIO()
    w.write(b)
    assert expurgation.controler("x.pdf", b.getvalue(), ["Zéphirine"]) and expurgation.controler("zephirine.pdf", p, ["Zéphirine"])
    # Couche de texte invisible, comme une couche OCR.
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b)
    t = c.beginText(50, 700)
    t.setTextRenderMode(3)
    t.textLine("Zephirine 06 12 34 56 78")
    c.drawText(t)
    c.save()
    assert expurgation.controler("x.pdf", b.getvalue(), ["Zéphirine"]) == ["terme interdit (1)", "téléphone"]


@pytest.mark.limite("M52.1", "M52.2", "M52.4", "M52.5")
def test_transmission_refusee(d):
    from backend.config import config
    f = d.f
    d.op("M52.1", {"limites": []}, statut=422)
    d.op("M52.3", {}, f, statut=409)
    d.op("M52.4", {"dernier_lot": "abc", "premiere_action": "abcde", "prochains_tests": ["T1", "T2", "T3", "T4"]}, f, statut=422)
    assert "unités" in d.op("M52.2", {**CTRL, "unites_et_signes_relus": False}, f)["sections"]["2"]["motif"]
    for x in (config().donnees / d.case / "originaux").iterdir():
        x.chmod(0o600)
        x.write_bytes(b"altere")
    r = d.op("M52.2", CTRL, f)
    assert r["etat_operation"] == "partielle" and r["sections"]["2"]["sortie"]["originaux_absents_ou_alteres"] == ["S001", "S002"]
    d.op("M52.3", {}, f)
    d.op("M52.5", {"decision": "valider_la_diffusion", "relue": True, "motif": "abcdef"}, f, statut=422)
    d.op("M52.5", {"decision": "refuser", "relue": True, "motif": "abcdef", "note_service": "Un fait daté est à examiner."}, f, statut=422)
    oublier(d.case)
