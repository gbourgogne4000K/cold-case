"""Essai avec le vrai Claude Code du poste, hors de la suite ordinaire : `CC_ESSAI_CLAUDE=1 pytest tests/agents/test_claude_reel.py -s`.

Il consomme l'abonnement. Il vérifie que le circuit tient avec un vrai modèle, sur une affaire inventée. Il ne mesure pas la qualité des analyses.
"""
import json
import os
import threading
from collections import Counter

import pytest

from backend.config import RACINE
from backend.storage.base import transaction
from backend.storage.models import Parametre

from .outils import lancer, run, vider

pytestmark = [pytest.mark.skipif(os.environ.get("CC_ESSAI_CLAUDE") != "1", reason="essai volontaire, sur l'abonnement du poste"), pytest.mark.timeout(3000)]


def test_lot_des_brumes(client, compte):
    c, admin = client, compte(admin=True)
    for f in sorted((RACINE / "fixtures/brumes/lot-01").glob("*.txt")) or sorted((RACINE / "fixtures/brumes/lot-01").glob("*.md")):
        c.importer(f.name, f.read_text(), droit="autorise", transmissible=True)
    c.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": c.get("")["revision"]})
    assert admin.http.put("/api/v1/fournisseurs/claude_code", json={"actif": True, "modele": os.environ.get("CC_ESSAI_MODELE")}).status_code == 200
    try:
        commande = os.environ.get("CC_ESSAI_COMMANDE", "/LOT")
        r = lancer(c, commande, fournisseur="claude_code", concurrence=3)
        a = c.get(f"/runs/{r['code']}/envoi")
        c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})
        fils = [threading.Thread(target=vider, args=(f"reel{i}",)) for i in range(3)]
        for f in fils:
            f.start()
        for f in fils:
            f.join()
        vider()
        bilan = []
        for t in run(c, r["code"])["liste"]:
            d = c.get(f"/runs/{r['code']}/tasks/{t['code']}")
            bilan.append({"tache": t["code"], "role": t["role"], "genre": t["genre"], "etat": t["etat"], "motif": t["motif"][:400], "operations": t.get("operations"),
                          "tentatives": [{k: x.get(k) for k in ("issue", "jetons_entree", "jetons_sortie")} for x in d["tentatives"]]})
        props = c.get("/proposals?limite=500")
        (RACINE / "var" / "essai-claude.json").write_text(json.dumps({"bilan": bilan, "propositions": props}, ensure_ascii=False, indent=1))
        for b in bilan:
            print(b["tache"], b["role"] or b["genre"], b["etat"], b["motif"][:300], b["tentatives"])
        agents = [b for b in bilan if b["genre"] == "agent"]
        print(Counter(b["etat"] for b in agents))
        assert agents and not [b for b in agents if b["etat"] not in ("a_revoir", "partiel")]
    finally:
        with transaction() as db:
            if p := db.get(Parametre, "fournisseur:claude_code"):
                db.delete(p)


def test_croquis_masque(client, compte):
    """Un croquis inventé, un visage masqué, une barque bleue à 60-80 % et 50-60 %. Un seul rôle, une seule image."""
    from tests.documents.test_image_preparee import croquis, preparer
    c, admin = client, compte(admin=True)
    c.importer("croquis.png", croquis(), droit="restreint")
    c.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": c.get("")["revision"]})
    image = preparer(c, "S001")["source"]
    assert admin.http.put("/api/v1/fournisseurs/claude_code", json={"actif": True, "modele": os.environ.get("CC_ESSAI_MODELE")}).status_code == 200
    try:
        r = lancer(c, "/TRACES", fournisseur="claude_code", modules=["M25"], images=[image])
        a = c.get(f"/runs/{r['code']}/envoi")
        assert [e["images"][0]["ref"] for e in a["envois"]] == [f"{image}@1:img1"]
        c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})
        vider()
        t = c.get(f"/runs/{r['code']}/tasks/{run(c, r['code'])['liste'][0]['code']}")
        print(t["etat"], t["motif"], [{k: x.get(k) for k in ("issue", "jetons_entree", "jetons_sortie")} for x in t["tentatives"]])
        ps = [c.get(f"/proposals/{p['code']}") for p in c.get("/proposals")["elements"]]
        for p in ps:
            print(p["operation"], p["enonce"], p["citations"], json.dumps(p["entree"], ensure_ascii=False), p["erreurs"])
        zones = [c.get("/citation", params={"ref": x})["zone"] for p in ps for x in [*p["citations"], *(y.get("passage") for y in (p["entree"] or {}).get("cadrages", []))] if x and "#" in x]
        print("zones en pixels, barque attendue vers x 480, y 300, 160 sur 60 :", zones)
        assert t["etat"] == "a_revoir" and zones
        # Au moins une zone serrée a son centre sur la barque.
        assert any(z["largeur"] < 400 and 480 <= z["x"] + z["largeur"] / 2 <= 640 and 300 <= z["y"] + z["hauteur"] / 2 <= 360 for z in zones)
    finally:
        with transaction() as db:
            if p := db.get(Parametre, "fournisseur:claude_code"):
                db.delete(p)
