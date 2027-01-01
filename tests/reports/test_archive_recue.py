"""Archive d'un dossier travaillé par des agents : aller-retour, contrôle des textes, décisions marquées, contenu illisible refusé."""
import json
import random
import uuid

import pytest

from tests.agents.outils import file_vide, vider  # noqa: F401
from tests.domain.test_droits_et_gel import geler, prediction
from tests.documents import fabrique as fab
from tests.modules.outils import assertion, objet
from tests.reports.test_reprise import archive, forger, restaurer

PISTE = {"question": "Quel document manque ?", "premisses": [{"ref": "S001@1:L01"}], "documente": ["x"], "inconnu": ["y"], "origines": [], "nouveaute": {"etat": "traitement_anterieur_inconnu"},
         "explication_ordinaire": "classement", "affaiblirait": "un inventaire", "action": {"genre": "demander", "libelle": "Demander le registre"},
         "consequences": {"favorable": "a", "defavorable": "b", "inexploitable": "c", "reste_indetermine": "d"}, "cle": "k", "empreinte": "e"}


@pytest.fixture
def travaille(client):
    """Exécution terminée, proposition approuvée, proposition corrigée, prédiction gelée, piste et assertion approuvée."""
    c = client
    c.importer("a.txt", "L01 — La barque part à 21 h 07.\nL02 — Le quai est vide.", droit="autorise")
    c.a = assertion(c, "S001@1:L02", "le quai est vide")
    o = c.get(f"/objects/{c.a}")
    c.post(f"/objects/{c.a}/revisions", {"donnees": o["donnees"], "rev_base": o["rev"], "etat": "approuvee", "motif": "relue sur la pièce"})
    f, c.t = prediction(c)
    geler(c, f)
    c.p = objet(c, "PISTE", PISTE, etat="a_verifier", deps=["S001@1:L01"])
    for _ in range(2):
        c.post("/runs", {"commande": "/LOT", "modules": ["M09"], "fournisseur": "simule", "sources": ["S001"], "nouvelle_lecture": True})
        vider()
    un, deux = [p for p in c.get("/proposals", params={"operation": "M09.1"})["elements"] if p["etat"] == "a_examiner"][:2]
    c.post(f"/proposals/{un['code']}/review", {"decision": "approuver", "motif": "juste"})
    c.post(f"/proposals/{deux['code']}/review", {"decision": "corriger", "motif": "autre passage", "entree": {"citation": "S001@1:L01"}})
    c.approuvee, c.corrigee = un["code"], deux["code"]
    return c


def dans(c, case):
    """Le même utilisateur, dans le dossier restauré."""
    import copy
    n = copy.copy(c)
    n.case = case
    return n


def test_aller_retour_avec_execution_et_propositions(travaille):
    c = travaille
    _, _, z = archive(c)
    r = restaurer(c, z)
    n = dans(c, r["dossier"])
    assert r["complete"] and r["message"].startswith("Restauration complète.") and r["textes"] == {"relues": 2, "rectifiees": [], "non_verifiables": {}}
    avant, apres = c.get("/proposals")["elements"], n.get("/proposals")["elements"]
    assert len(avant) >= 3 and [(p["code"], p["etat"], p["enonce"]) for p in avant] == [(p["code"], p["etat"], p["enonce"]) for p in apres]
    remplacante = next(p["code"] for p in avant if c.get(f"/proposals/{p['code']}")["remplace"] == c.corrigee)
    assert n.get(f"/proposals/{remplacante}")["remplace"] == c.corrigee                       # lien sans clé étrangère, retraduit
    for run in ("RUN-01", "RUN-02"):
        a, b = c.get(f"/runs/{run}"), n.get(f"/runs/{run}")
        assert [(t["code"], t["etat"], t["propositions"]) for t in a["liste"]] == [(t["code"], t["etat"], t["propositions"]) for t in b["liste"]]
        t = next(t["code"] for t in a["liste"] if t["propositions"])
        assert n.get(f"/runs/{run}/tasks/{t}")["tentatives"][0]["issue"] == c.get(f"/runs/{run}/tasks/{t}")["tentatives"][0]["issue"]
    # Un second aller-retour reste possible.
    _, _, z2 = archive(n)
    assert restaurer(c, z2)["complete"]


def test_decisions_reprises_marquees(travaille):
    c = travaille
    _, _, z = archive(c)
    r = restaurer(c, z)
    n = dans(c, r["dossier"])
    assert {c.a, c.t, c.approuvee} <= set(r["decisions_importees"]) and c.p not in r["decisions_importees"] and "ni leur auteur ni leur date ne sont vérifiables" in r["message"]
    for code in (c.a, c.t):
        assert c.get(f"/objects/{code}")["origine"] != "import" and n.get(f"/objects/{code}")["origine"] == "import"
        assert n.get(f"/objects/{code}")["donnees"] == c.get(f"/objects/{code}")["donnees"]   # rien n'est réécrit en silence
    assert n.get(f"/proposals/{c.approuvee}")["revue"]["motif"] == "Décision reprise d'une archive, non vérifiable ici. juste"
    assert "marquée(s) « import »" in n.get("/revisions")["decisions"][0]["consequences"]
    # Le résultat consigné sur un gel importé garde la réserve dans l'historique.
    x = n.post(f"/tests/{c.t}/resultat", {"issue": "favorable", "retour": "le registre montre 180 s"})
    assert "antériorité non vérifiable" in x["reserve"] and "antériorité non vérifiable" in n.get(f"/objects/{c.t}/revisions")[-1]["motif"]
    assert c.post(f"/tests/{c.t}/resultat", {"issue": "favorable", "retour": "le registre montre 180 s"})["reserve"] is None


def mentir(d):
    for x in [*d["unites"], *d["extraits"]]:
        x["texte"] = x["texte"].replace("Le quai est vide", "Le quai est plein")
    for r in d["revisions"]:
        if "extrait" in r["donnees"]:
            r["donnees"]["extrait"] = r["donnees"]["extrait"].replace("Le quai est vide", "Le quai est plein")


def test_texte_contraire_a_l_original_retabli(travaille):
    c = travaille
    _, _, z = archive(c)
    r = restaurer(c, forger(z, mentir))
    n = dans(c, r["dossier"])
    assert not r["complete"] and "Restauration complète" not in r["message"] and r["textes"]["rectifiees"] == ["S001@1:L02"]
    assert [u["texte"] for u in n.get("/sources/S001/units")["unites"]] == ["La barque part à 21 h 07.", "Le quai est vide."]
    assert any(x.startswith("S001@1:L02") for x in r["controles"]["citations_infideles"]) and n.get("/revisions")["decisions"][0]["apres"] == "incomplet"


def test_autres_mensonges_sur_les_passages(travaille):
    c = travaille
    _, _, z = archive(c)

    def extrait_seul(d):
        for x in d["extraits"]:
            x["texte"] = x["texte"].replace("vide", "plein")

    def reperes_echanges(d):
        for x in d["unites"]:
            x["repere"] = {"L01": "L02", "L02": "L01"}[x["repere"]]

    def unite_inventee(d):
        d["unites"].append({**d["unites"][0], "id": str(uuid.uuid4()), "numero": 9, "repere": "L09", "texte": "R a avoué."})

    def extrait_deplace(d):
        par = {x["repere"]: x["id"] for x in d["unites"]}
        for x in d["extraits"]:
            x.update(unite_debut=par["L01"], unite_fin=par["L01"], texte="La barque part à 21 h 07.")
    for f in (extrait_seul, reperes_echanges, unite_inventee, extrait_deplace):
        r = restaurer(c, forger(z, f))
        assert not r["complete"] and "Restauration complète" not in r["message"], f.__name__
        assert "avoué" not in json.dumps(dans(c, r["dossier"]).get("/sources/S001/units"), ensure_ascii=False)


def test_correction_humaine_annoncee_non_verifiable(client):
    c = client
    c.importer("a.txt", "L01 — le quai est vlde\nL02 — suite")
    c.post("/sources/S001/corrections", {"repere": "L01", "texte": "le quai est vide", "motif": "coquille relue sur l'image"})
    _, _, z = archive(c)
    r = restaurer(c, z)
    assert r["complete"] and r["textes"]["non_verifiables"] == {"S001": 1} and "1 texte(s) non vérifiable(s)" in r["message"]
    # Se dire « correction » ne fait pas passer un mensonge pour un texte relu.
    r = restaurer(c, forger(z, lambda d: [x.update(texte="R a avoué", moteur="correction") for x in d["unites"] if x["repere"] == "L02"]))
    assert r["textes"]["non_verifiables"] == {"S001": 3}


def test_formats_lus_identiques_a_la_restauration(client):
    """Une archive honnête ne doit jamais être accusée : tous les lecteurs rendent deux fois le même texte."""
    c = client
    for nom, o in (("a.pdf", fab.pdf(["Le registre ferme\nà 21 h 07", "Seconde page", None])), ("a.docx", fab.docx()), ("a.xlsx", fab.xlsx()), ("a.csv", "Nom;Valeur\nÉlan;007\n".encode()),
                   ("a.md", b"# titre\ntexte\n"), ("a.tsv", "lieu\theure\ngrève\t7 h\n".encode("cp1252")), ("a.wav", fab.wav()), ("a.png", fab.image("QUAI")), ("n.txt", b"avant\n" + b"m" * 250_000)):
        c.importer(nom, o)
    _, _, z = archive(c)
    r = restaurer(c, z)
    assert r["complete"] and r["textes"]["rectifiees"] == [] and r["textes"]["relues"] >= 12, r["textes"]
    assert set(r["textes"]["non_verifiables"]) == set(), r["textes"]


def test_etats_et_decisions_impossibles_refuses(travaille):
    c = travaille
    _, _, z = archive(c)

    def piste(etat):
        def f(d):
            i = next(o for o in d["objets"] if o["categorie"] == "PISTE")
            i["etat"] = etat
            for r in d["revisions"]:
                if r["objet_id"] == i["id"]:
                    r["etat"] = etat
        return f
    restaurer(c, forger(z, piste("nimporte_quoi")), 422)
    assert c.p in restaurer(c, forger(z, piste("retenue")))["decisions_importees"]
    restaurer(c, forger(z, lambda d: [p.update(etat="approuvee") for p in d["propositions"] if p["etat"] == "a_examiner" or p["etat"] == "remplacee"]), 422)

    def accord(d):
        d["executions"][0]["plan"]["accord"] = {"par": str(uuid.uuid4()), "nom": "X", "empreintes": {}}
    n = dans(c, restaurer(c, forger(z, accord))["dossier"])
    assert "accord" not in n.get("/runs/RUN-01")["plan"]


POISONS = [None, 0, True, 1.5, "x", [], {}, [None], [1], {"x": [1]}]


@pytest.mark.parametrize("chemin", [
    ("propositions", "contenu", "status"), ("propositions", "contenu", "statement"), ("propositions", "contenu", "resultat"), ("propositions", "contenu", "suite_de"), ("propositions", "erreurs"),
    ("taches", "lot", 0, "source"), ("taches", "operations"), ("taches", "parametres", "libelle"), ("taches", "parametres", "source"), ("taches", "resultat", "calculs"), ("taches", "resultat", "consommation"),
    ("executions", "plan", "mode"), ("executions", "plan", "fournisseur"), ("executions", "plan", "deja_faites"), ("executions", "plan", "perimetre"), ("sources", "meta", "avertissements"), ("cases", "politiques"),
    ("evenements", "donnees", "code")], ids=lambda c: ".".join(map(str, c)))
def test_champ_mal_type_refuse_ou_lisible(travaille, chemin):
    """Une archive acceptée s'affiche partout : aucun écran ne rend une erreur interne ensuite."""
    c = travaille
    _, _, z = archive(c)
    table, *reste = chemin
    for poison in random.Random(str(chemin)).sample(POISONS, 5):
        def f(d, poison=poison):
            x = d[table][0]
            for k in reste[:-1]:
                x = x[k]
            x[reste[-1]] = poison
        r = c.http.post("/api/v1/restaurations", files={"archive": ("a.zip", forger(z, f))})
        assert r.status_code in (201, 422), (poison, r.text)
        if r.status_code == 201:
            n = dans(c, r.json()["dossier"])
            for ch in ("/sources", "/sources/S001", "/vues/tableau", "/vues/activite", "/vues/objets", "/events", "/runs", "/runs/RUN-01", "/runs/RUN-01/tasks/TA001", "/proposals", "/proposals/P001", "/operations", "/pistes",
                       "/resume", "/extensions", "/conservation"):
                assert n.http.get(n.url(ch)).status_code != 500, (poison, ch)
