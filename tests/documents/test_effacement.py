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


def test_registre_recu_suit_la_piece_des_l_apercu(client):
    c = client
    c.importer("a.txt", "L01 — la phrase TOPAZE du témoin"), c.importer("b.txt", "L01 — autre")
    entete = "Code A;Source;Repère exact;Locuteur;Extrait exact;Énoncé isolé;Nature;Statut;Famille\n"

    def apercu(ligne):
        r = c.http.post(c.url("/registre/apercu"), files={"fichier": ("Assertions.csv", (entete + ligne + "\n").encode())}, data={"correspondance": "{}"})
        assert r.status_code == 201, r.text
        return r.json()["lot"]
    jamais, integre, autre = (apercu(x) for x in ("A050;S001;L01;;la phrase TOPAZE du témoin;TOPAZE parle;Déclaration;À vérifier;", "A051;S001;L01;;la phrase TOPAZE du témoin;TOPAZE se tait;Déclaration;À vérifier;",
                                                 "A052;S002;L01;;autre;une autre chose;Déclaration;À vérifier;"))
    c.post(f"/registre/{integre}/integrer")
    c.post("/sources/S001/retrait", {"motif": "demande de retrait"})
    c.get(f"/objects/{jamais}", statut=404)
    c.post("/sources/S001/retablissement", {"motif": "erreur de pièce"})
    apercu_, r = effacer(c, "S001")
    assert apercu_["elements_supprimes"]["LOT"] == r["elements_supprimes"]["LOT"] == 2
    assert "TOPAZE" not in base(c)
    assert c.get(f"/objects/{autre}")["code"] == autre


def test_lot_ancien_sans_dependance_efface_aussi(client):
    """Un lot enregistré avant cette règle ne déclare pas ses pièces : ses lignes les nomment."""
    from tests.modules.outils import objet
    c = client
    c.importer("a.txt", "L01 — un")
    objet(c, "LOT", {"lignes": [{"contenu": {"source": "S001", "extrait": "TOPAZE"}}], "nombres": {}}, etat="a_confirmer")
    effacer(c, "S001")
    assert "TOPAZE" not in base(c)


def test_questions_des_lectures_effacees(client):
    from tests.agents.outils import vider
    c = client
    c.importer("a.txt", "L01 — un", droit="autorise"), c.importer("b.txt", "L01 — MARQUE du témoin", droit="autorise")
    lot = {"commande": "/LOT", "modules": ["M09"], "fournisseur": "simule"}
    c.post("/runs", {**lot, "sources": ["S002"], "question": "Que vaut MARQUE ?", "question_lecture": "MARQUE lue ?", "reperes": {"S002": ["L01"]}})
    garde = c.post("/runs", {**lot, "sources": ["S001"], "question": "Question gardée ?"})["code"]
    vider()
    c.post("/operations/M12.1/sans-objet", {"motif": "S002 : MARQUE le rend inutile"})
    c.post("/runs", {**lot, "modules": ["M09", "M12"], "sources": ["S001"], "demarrer": False})
    effacer(c, "S002")
    reste = base(c, sauf=("objets", "revisions"))                                # le journal garde le motif saisi à la main : la portée le dit
    assert "MARQUE" not in reste and "Question gardée" in reste
    assert next(o for o in c.get("/operations") if o["operation"] == "M12.1")["etat"] == "a_traiter" and c.get(f"/runs/{garde}")["code"] == garde


def test_portee_nomme_ce_qui_reste(client):
    client.importer("a.txt", "L01 — un")
    apercu, r = effacer(client, "S001")
    assert apercu["portee"] == r["portee"] and "recopié à la main" in r["portee"] and "sans objet" in r["portee"]


def test_motif_de_reserve_efface(client):
    from tests.domain.test_droits_et_gel import geler, prediction
    c = client
    c.importer("r.txt", "L01 — un", reserver=True, non_lue=True, motif_reserve="contient MARQUE")
    f, _ = prediction(c, "R01")
    geler(c, f), c.post("/holds/R01/release")
    effacer(c, "S001")
    assert "MARQUE" not in base(c)


def base(c, sauf=()) -> str:
    """Tout ce que la base garde de ce dossier."""
    from sqlalchemy import text

    from backend.storage.base import transaction
    res = []
    with transaction() as db:
        for t in db.scalars(text("select table_name from information_schema.columns where table_schema = 'public' and column_name = 'case_id'")).all():
            if t not in sauf:
                res += db.scalars(text(f"select t::text from {t} t where case_id = :c"), {"c": c.case}).all()
        if "revisions" not in sauf:
            res += db.scalars(text("select r::text from revisions r join objets o on o.id = r.objet_id where o.case_id = :c"), {"c": c.case}).all()
        res += db.scalars(text("select x::text from tentatives x join taches t on t.id = x.tache_id where t.case_id = :c"), {"c": c.case}).all()
        res += db.scalars(text("select reponse::text from idempotences where portee like :c"), {"c": f"{c.case}%"}).all()
    return "\n".join(res)
