"""Routes de lecture de l'interface : mêmes droits que le reste, filtres exacts, aucune fuite d'une pièce réservée."""
from tests.conftest import RACINE
from tests.modules.outils import assertion, hypothese, objet

ORIGINE = "2026-03-02T00:00:00+01:00"


def _evenement(c, libelle, a, b, ref, **kw):
    return c.op("M19.1", {"origine": ORIGINE, "actions": [{"libelle": libelle, "debut_min": a, "debut_max": b, "citation": ref, **kw}]})["crees"][0]


def test_capacites_constatees(client):
    r = client.http.get("/api/v1/installation").json()
    assert r["modules"]["total"] == 52 and r["operations"]["total"] == 260
    assert r["modules"]["disponibles"] + len(r["modules"]["absents"]) == 52
    client.http.cookies.clear()
    assert client.http.get("/api/v1/installation").status_code == 401


def test_demonstration_isolee_et_rouverte(compte):
    c = compte()
    a = c.http.post("/api/v1/demonstration").json()
    b = c.http.post("/api/v1/demonstration").json()
    assert a["nouveau"] and not b["nouveau"] and a["id"] == b["id"]
    c.case = a["id"]
    d, s = c.get(""), c.get("/sources")
    assert d["fictif"] and d["question"].endswith("?") and len(s["sources"]) == 5 and not s["reserves"]
    # Une autre personne n'obtient pas l'accès au dossier de la première.
    autre = compte()
    assert autre.http.post("/api/v1/demonstration").json()["id"] != a["id"]


def test_tableau_compte_exactement_ce_que_le_filtre_montre(client):
    c = client
    assert c.get("/vues/tableau")["prochaine"]["ecran"] == "pieces"
    c.importer("a.txt", "L01 — La lampe est allumée.\nL02 — La porte est fermée.\nL03 — Il pleut.")
    a, b = assertion(c, "S001@1:L01", "La lampe est allumée"), assertion(c, "S001@1:L02", "La porte est fermée")
    c.post("/coverage", {"source": "S001", "unite": "ligne", "etat": "examine", "debut": 1, "fin": 2})
    t = c.get("/vues/tableau")
    assert t["supports"] == [{"support": "texte", "unite": "ligne", "pieces": 1, "attendu": None, "recu": 3, "indexe": 3, "examine": 2, "verifie": 0, "restants": 1}]
    assert t["reprise_lecture"] == {"source": "S001", "repere": "L03", "unite": "ligne"}
    filtre = c.get("/vues/objets", params={"categorie": "A", "etat": "a_examiner"})
    assert t["assertions"]["a_examiner"] == filtre["total"] == 2 and {x["code"] for x in filtre["elements"]} == {a, b}
    assert t["operations"]["realisee"] == 5 and sum(t["operations"][k] for k in ("realisee", "partielle", "en_attente", "a_reexaminer", "sans_objet", "en_cours", "a_traiter")) == 260
    # Une opération lancée trop tôt apparaît dans les contrôles en attente avec son motif.
    c.op("M20.2", {}, statut=409)
    assert [x for x in c.get("/vues/tableau")["attente"] if x["operation"] == "M20.2" and "M20.1" in x["motif"]]
    # Une nouvelle version rend les assertions à réexaminer : c'est alors la prochaine action.
    c.importer("b.txt", "L01 — La lampe est éteinte.", precedente="S001")
    t = c.get("/vues/tableau")
    assert {a, b} <= {x["code"] for x in t["a_reexaminer"]} and t["prochaine"]["ecran"] == "ref"
    assert {x["code"] for x in c.get("/vues/objets", params={"a_reexaminer": True})["elements"]} == {x["code"] for x in t["a_reexaminer"]}


def test_graphe_sous_graphe_et_provenance(client):
    c = client
    c.importer("a.txt", "L01 — La lampe est allumée.")
    c.importer("b.txt", "L01 — Rien à voir.")
    a, b = assertion(c, "S001@1:L01", "La lampe est allumée"), assertion(c, "S002@1:L01", "Autre sujet")
    d = objet(c, "D", {"a1": a, "a2": b, "categorie": "divergence", "motif": "essai", "autre_explication": "autre"}, deps=[a])
    g = c.get("/graph", params={"centre": a, "profondeur": 1, "type": ["A", "D", "S"]})
    assert {n["id"] for n in g["noeuds"]} == {a, d, "S001"}
    lien = next(x for x in g["aretes"] if x["de"] == a)
    assert lien["vers"] == "S001" and lien["refs"] == ["S001@1:L01"] and all("degre" not in n for n in g["noeuds"])
    assert "S002" not in str(g)
    loin = c.get("/graph", params={"centre": "S001", "profondeur": 2, "type": ["A", "D", "S"]})
    assert d in {n["id"] for n in loin["noeuds"]}
    assert c.get("/graph", params={"limite": 10})["tronque"] is (c.get("/graph")["total"] > 10)
    c.get("/graph", params={"centre": "A999"}, statut=404)


def test_usages_dans_une_piece(client):
    c = client
    c.importer("a.txt", "L01 — La lampe est allumée.\nL02 — La porte est fermée.")
    a = assertion(c, "S001@1:L02[3:8]", "La porte est fermée")
    u = c.get("/vues/pieces/S001/usages")["passages"]
    assert [(x["repere"], x["debut"], x["fin"]) for x in u] == [("L02", 3, 8)] and a in {y["code"] for y in u[0]["usages"]}
    c.get("/vues/pieces/S009/usages", statut=404)


def test_chronologie_garde_le_brut(client):
    c = client
    c.importer("a.txt", "L01 — Départ à 20 h 00.\nL02 — Appareil : 21 h 00.\nL03 — L'appareil retarde de 60 s.")
    assert c.get("/timeline") == {"origine": None, "evenements": []}
    e1 = _evenement(c, "Départ", "20 h 00", "20 h 01", "S001@1:L01")
    h = c.op("M18.1", {"nom": "Appareil", "date": "2026-03-02", "fuseau": "Europe/Paris",
                       "lectures": [{"cle": "x", "affichage": "21 h 00", "libelle": "arrivée", "citation": "S001@1:L02"}]})
    hor = h["crees"][0]
    e2 = _evenement(c, "Arrivée", "21 h 00", "21 h 00", "S001@1:L02", horloge=hor)
    x = {y["code"]: y for y in c.get("/timeline")["evenements"]}
    assert x[e1]["corrige"] == {"min": 72000, "max": 72060} and x[e1]["brut"] is None and x[e1]["statut"] == "reference"
    assert x[e2]["corrige"] is None and x[e2]["brut"] == {"min": 75600, "max": 75600} and "M18.2" in x[e2]["motif"]
    c.op("M18.2", {"sens": "retarde", "ecart_min": "60", "ecart_max": "60", "citation": "S001@1:L03"}, h["code"])
    c.op("M18.5", {"evenements": [{"evenement": e2}]}, h["code"])
    y = next(z for z in c.get("/timeline")["evenements"] if z["code"] == e2)
    assert y["corrige"] == {"min": 75660, "max": 75660} and y["brut"] == {"min": 75600, "max": 75600} and y["statut"] == "corrige"


def test_aucune_vue_ne_revele_une_reserve(client, compte):
    c = client
    secret = (RACINE / "fixtures" / "brumes" / "lot-02" / "S006.txt").read_bytes()
    c.importer("a.txt", "L01 — La lampe est allumée.")
    c.importer("nom-revelateur.txt", secret, titre="Titre révélateur", reserver=True)
    hypothese(c, "Une proposition")
    t = c.get("/vues/tableau")
    assert t["reservees"] == 1 and t["pieces"] == 1
    for ch in ("/vues/tableau", "/vues/objets", "/graph", "/timeline", "/vues/activite"):
        r = str(c.get(ch))
        assert "S002" not in r and "révélateur" not in r.lower() and "retard" not in r, ch
    c.get("/vues/pieces/S002/usages", statut=404)
    autre = compte()
    for ch in ("/vues/tableau", "/vues/objets", "/graph", "/timeline", "/vues/activite"):
        assert autre.http.get(c.url(ch)).status_code == 404


def test_activite_reprend_apres_un_repere(client):
    c = client
    c.importer("a.txt", "L01 — Une ligne.")
    r = c.get("/vues/activite")
    assert r["dernier"] == r["evenements"][-1]["id"]
    vide = c.get("/vues/activite", params={"apres": r["dernier"]})
    assert vide["evenements"] == [] and vide["dernier"] == r["dernier"]
    assertion(c, "S001@1:L01", "Une ligne existe")
    suite = c.get("/vues/activite", params={"apres": r["dernier"]})
    assert suite["dernier"] > r["dernier"] and all(e["id"] > r["dernier"] for e in suite["evenements"])
