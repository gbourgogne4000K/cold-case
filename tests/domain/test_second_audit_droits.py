"""Second audit : plan d'exécution, réglages du dossier, lecture par la recherche et reprise des mentions."""
import json

import pytest

from tests.domain.test_droits_et_gel import membre, restreindre
from tests.modules.outils import assertion, hypothese, objet
from tests.modules.outils import test_t as test_vise


def test_plan_sans_motif_masque(client, compte):
    c = client
    c.importer("a.txt", "L01 — un"), c.importer("b.txt", "L01 — SECRET deux")
    b = membre(c, compte, "analyste")
    c.post("/operations/M10.1/sans-objet", {"motif": "S002 montre que GAMMA est mort"})
    c.post("/operations/M10.2/sans-objet", {"motif": "rien à faire ici"})
    f = c.op("M10.1", {"entites": [{"libelle": "Paul", "type": "personne", "mentions": [{"citation": "S002@1:L01", "graphie": "SECRET"}]}]})["code"]
    c.post("/operations/M10.1/sans-objet", {"motif": "DELTA suffit"})                 # sans code, mais l'opération a une fiche tirée de S002
    r1 = c.post("/runs", {"commande": "/LOT", "modules": ["M10"], "fournisseur": "simule", "demarrer": False})["code"]
    c.post("/operations/M10.1/sans-objet", {"motif": "S002 montre que GAMMA est mort"})
    r2 = c.post("/runs", {"commande": "/LOT", "modules": ["M10"], "fournisseur": "simule", "demarrer": False})["code"]
    assert "GAMMA" in json.dumps(b.get(f"/runs/{r2}")["plan"])
    restreindre(c, "S002")
    for r, mot in ((r1, "DELTA"), (r2, "GAMMA")):
        vu = b.get(f"/runs/{r}")["plan"]
        assert mot not in json.dumps(vu) and "S002" not in json.dumps(vu) and f not in json.dumps(vu)
        motifs = {x["operation"]: x["motif"] for x in vu["deja_faites"]}
        assert motifs["M10.1"].startswith("Motif non accessible") and motifs["M10.2"] == "rien à faire ici"
        assert mot in json.dumps(c.get(f"/runs/{r}")["plan"])


@pytest.mark.parametrize("faux", [{"extensions_inactives": 5}, {"extensions_inactives": ["M01"]}, {"fournisseurs_autorises": 3}, {"fournisseurs_autorises": ["inconnu"]}, {"plafond_monetaire": "cher"},
                                  {"plafond_monetaire": 5}, {"conservation_jours": True}, {"conservation_jours": "10"}, {"inconnue": 1}])
def test_reglage_mal_type_refuse(client, faux):
    avant = client.get("")
    client.envoyer("PATCH", "", {"politiques": faux, "revision_base": avant["revision"]}, statut=422)
    assert client.get("") == avant


def test_reglages_partiels_fusionnes(client):
    c = client
    def regler(**p):
        c.envoyer("PATCH", "", {"politiques": p, "revision_base": c.get("")["revision"]})
    c.envoyer("PUT", "/conservation", {"jours": 10, "motif": "règle interne"})
    c.envoyer("PUT", "/extensions", {"inactives": ["X01"]})
    regler(fournisseurs_autorises=["local"])
    assert c.get("")["politiques"] == {"conservation_jours": 10, "extensions_inactives": ["X01"], "fournisseurs_autorises": ["local"]}
    regler(conservation_jours=None)
    assert c.get("")["politiques"] == {"extensions_inactives": ["X01"], "fournisseurs_autorises": ["local"]}


def test_piece_lue_par_la_recherche_compte_comme_ouverte(client):
    c = client
    c.importer("a.txt", "L01 — un"), c.importer("b.txt", "L01 — Le retard est de 180 secondes", titre="Registre"), c.importer("d.txt", "L01 — la marée")
    assert "180" in c.get("/search", params={"q": "retard"})["resultats"][0]["texte"]
    for s in ("S002", "S003"):
        c.post(f"/sources/{s}/retrait", {"motif": "mise de côté"})
    hypothese(c, "a"), hypothese(c, "b")
    for s, attendu in (("S002", "retrospective"), ("S003", "prospective")):       # S003 n'est jamais sortie dans un résultat
        t = objet(c, "T", {"hypotheses": ["H01", "H02"], "question": f"Que dit {s} ?", "critere_lecture": "180", "si_favorable": "a", "si_defavorable": "b", "si_inexploitable": "c", "support_vise": s})
        assert c.post(f"/tests/{t}/freeze")["qualification"] == attendu, s


def test_suggestion_lue_compte_comme_ouverte(client):
    c = client
    c.importer("b.txt", "L01 — le retardataire est là")
    assert c.get("/search", params={"q": "retardatère"})["suggestions"]
    c.post("/sources/S001/retrait", {"motif": "mise de côté"})
    hypothese(c, "a"), hypothese(c, "b")
    t = test_vise(c)
    d = c.get(f"/objects/{t}")
    c.post(f"/objects/{t}/revisions", {"donnees": {**d["donnees"], "support_vise": "S001"}, "rev_base": 1, "motif": "support précisé"})
    assert c.post(f"/tests/{t}/freeze")["qualification"] == "retrospective"


def test_reprise_des_mentions_lit_titres_et_motifs(client, compte):
    from sqlalchemy import text

    from backend.storage.base import transaction
    from backend.storage.models import MENTIONS
    c = client
    c.importer("a.txt", "L01 — un"), c.importer("b.txt", "L01 — deux")
    b = membre(c, compte, "analyste")
    o, h, x = objet(c, "CONCL", {"texte": "rien"}, titre="S002 prouve GAMMA"), hypothese(c, "rien"), assertion(c, "S001@1:L01", "un seul")
    d = c.get(f"/objects/{h}")["donnees"]
    c.post(f"/objects/{h}/revisions", {"donnees": d, "rev_base": 1, "motif": "d'après S002, GAMMA"}), c.post(f"/objects/{h}/revisions", {"donnees": d, "rev_base": 2, "motif": "retour"})
    with transaction() as db:
        def compter():
            return db.scalar(text("select count(*) from liens where nature = 'mention' and case_id = :c"), {"c": c.case})
        db.execute(text("delete from liens where nature = 'mention' and case_id = :c"), {"c": c.case})
        db.execute(text(MENTIONS), {"c": c.case})
        n = compter()
        db.execute(text(MENTIONS), {"c": c.case})
        assert n == compter() > 0                                                  # rejouée, la reprise n'ajoute rien
    restreindre(c, "S002")
    b.get(f"/objects/{o}", statut=404)
    assert [r["rev"] for r in b.get(f"/objects/{h}/revisions")] == [1, 3] and "GAMMA" not in json.dumps(b.get("/revisions"))
    assert b.get(f"/objects/{x}")["code"] == x
