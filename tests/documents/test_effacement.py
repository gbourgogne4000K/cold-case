"""Effacement définitif : ce qui doit partir, et ce qui doit rester protégé."""
import json

from tests.agents.test_agents import _contexte
from tests.domain.test_droits_et_gel import membre, restreindre
from tests.modules.outils import assertion


def requete(c, *sources) -> str:
    """La requête exacte qui partirait vers un fournisseur."""
    db, _, x = _contexte(c, sources=sources)
    try:
        return json.dumps(x.requete(), ensure_ascii=False)
    finally:
        db.rollback()
        db.close()


def effacer(c, code):
    c.post(f"/sources/{code}/retrait", {"motif": "demande de retrait"})
    apercu = c.get(f"/sources/{code}/effacement")
    return apercu, c.post(f"/sources/{code}/effacement", {"confirmation": code, "motif": "demande d'effacement"})


def test_effacer_une_piece_garde_les_masquages_des_autres(client):
    c = client
    c.importer("a.txt", "L01 — Détail intime OPALE", droit="autorise"), c.importer("b.txt", "L01 — Il ne dit pas TOPAZE ici", droit="autorise")
    f = c.op("M02.3", {"masques": [{"ref": "S001@1:L01", "nature": "detail_intime"}]})["code"]
    c.op("M02.3", {"masques": [{"ref": "S001@1:L01", "nature": "detail_intime"}, {"ref": "S002@1:L01[14:20]", "nature": "autre"}]}, f)
    c.op("M02.4", {"sources": ["S002"], "destination": "simule", "finalite": "relecture"}, f)
    assert "OPALE" not in requete(c, "S001")
    apercu, r = effacer(c, "S002")
    assert apercu["masquages_conserves"] == r["masquages_conserves"] == 1 and "MOD" not in apercu["elements_supprimes"] and "MOD" not in r["elements_supprimes"]
    assert "OPALE" not in requete(c, "S001")
    fiche = c.get(f"/fiches/{f}")
    assert list(fiche["sections"]) == ["3"] and [m["ref"] for m in fiche["sections"]["3"]["sortie"]["masques"]] == ["S001@1:L01"]
    tout = json.dumps([fiche, c.get(f"/objects/{f}/revisions")], ensure_ascii=False)
    assert "S002@" not in tout and "ne dit pas" not in tout                       # ni repère ni phrase de la pièce effacée
    ops = {o["operation"]: o for o in c.get("/operations")}
    assert ops["M02.3"]["sorties"] == [f"{f}#3"] and ops["M02.4"]["sorties"] == [] and ops["M02.4"]["etat"] == "a_traiter"
    assert c.post(f"/fiches/{f}/recalcul", {"motif": "relecture"})["erreurs"] == {} and "OPALE" not in requete(c, "S001")


def test_effacer_la_seule_piece_masquee_supprime_la_fiche(client):
    c = client
    c.importer("a.txt", "L01 — un", droit="autorise"), c.importer("b.txt", "L01 — deux", droit="autorise")
    f = c.op("M02.3", {"masques": [{"ref": "S002@1:L01", "nature": "autre"}]})["code"]
    apercu, r = effacer(c, "S002")
    assert apercu["elements_supprimes"] == r["elements_supprimes"] == {"MOD": 1} and r["masquages_conserves"] == 0
    c.get(f"/fiches/{f}", statut=404)


def test_fiche_de_masquage_reste_cachee_a_qui_ne_voit_pas_la_piece_restante(client, compte):
    c = client
    for n in "abc":
        c.importer(f"{n}.txt", f"L01 — pièce {n}", droit="autorise")
    b = membre(c, compte, "responsable")
    f = c.op("M02.3", {"masques": [{"ref": "S001@1:L01", "nature": "autre"}, {"ref": "S002@1:L01", "nature": "autre"}]})["code"]
    restreindre(c, "S001")
    b.post("/sources/S002/retrait", {"motif": "demande"})
    r = b.post("/sources/S002/effacement", {"confirmation": "S002", "motif": "demande"})   # il ne voit ni S001 ni la fiche
    b.get(f"/fiches/{f}", statut=404)
    assert f not in json.dumps(r) and "pièce a" not in requete(c, "S001")
