import io
import json
import zipfile

import openpyxl
import pytest

from backend.reports.registre import MODELE, ONGLETS

DDE = "=HYPERLINK(\"http://ailleurs.test\",\"x\")"
L = {
    "Sources": [["S001", "G01", "Procès-verbal nº 007, été", "1", "Page", 12, 12, 5, 0, "p. 3 illisible", "Actif"], ["S002", "G01", "Dépêche", "1", "Ligne", None, 4, 4, 4, None, "Actif"], ["S003", "?", "Trop vérifié", "1", "Page", 3, 9, 1, 1, None, "Actif"]],
    "Assertions": [["A001", "S001", "0012", "W", "« Je l’ai vu »", "W a vu quelqu’un", "Déclaration", "À vérifier", "G01"], ["A002", "S009", "p1", None, "x", "pièce absente", "Autre", "À vérifier", None], ["A003", "S002", "p1", None, DDE, "+33 n'est pas une formule", "Autre", "À vérifier", None],
                   ["A001", "S001", "p2", None, "x", "doublon", "Autre", "À vérifier", None]],
    "Chronologie": [["E001", "Passage", "quai", "2014-10-11T20:59:45", "2014-10-11T21:00:15", None, "A001", "heure brute 20 h 57"], ["E002", "Sans fin", None, "11/10/2014 21:00", None, None, None, None], ["E003", "Impossible", None, "31/02/2014", None, None, None, None]],
    "Hypothèses": [["H01", "Qui ?", "à pied", None, None, None, "Ouverte"], ["H02", "Qui ?", "autrement", None, None, None, "Ouverte"]],
    "Écarts": [["D01", "A001", "A002", "Divergence", "renvoie à une ligne refusée", None, None, "Ouvert"]],
    "Confrontation": [["H01", "H02", "A001", "Compatible", "les deux l'expliquent", None, None]],
    "Tests": [["T01", "H01, H02", "Registre", "a", "b", "c", "Haute", "À préparer", None]],
    "Fenêtres": [["E001", "Origine 20 h 59, corrigée", 0.75, 1.25, 7.5, "libre", 8.25, 8.75], ["E001", "Origine 20 h 59, brute", 0.75, 1.25, 7.5, "libre", 5.5, 5.5], ["E001", "borne inconnue", 0, 1, 2, None, 3, 4], ["E001", "fausse", 0, 1, "sept", "libre", 3, 4]],
    "Journal": [["J01", "2014-10-12", "S001", None, "ajout", "réception", None, "responsable"]],
}


def _classeur() -> bytes:
    w = openpyxl.load_workbook(MODELE)
    for o, ls in L.items():
        for i, r in enumerate(ls):
            for j, v in enumerate(r):
                c = w[o].cell(8 + i, 2 + j)
                c.value = v
                if isinstance(v, str) and o != "Assertions":
                    c.data_type = "s"
    b = io.BytesIO()
    w.save(b)
    return b.getvalue()


def _apercu(c, nom, o, statut=201, **data):
    r = c.http.post(c.url("/registre/apercu"), files={"fichier": (nom, o)}, data=data)
    assert r.status_code == statut, r.text
    return r.json()


def _fichier(c, genre, **k):
    code = c.post("/exports", {"genre": genre, **k})["code"]
    return c.http.get(c.url(f"/exports/{code}/fichier")).content


@pytest.mark.transversal("Q18")
def test_aller_retour_du_registre(client, compte):
    a = _apercu(client, "registre.xlsx", _classeur())
    etats = {(x["onglet"], x["ligne"]): x["etat"] for x in a["lignes"]}
    assert etats["Sources", 10] == "invalide" and "dépasse" in next(x for x in a["lignes"] if x["onglet"] == "Sources" and x["ligne"] == 10)["motifs"][0]
    assert etats["Assertions", 9] == "reference_absente" and etats["Assertions", 11] == "doublon" and etats["Écarts", 8] == "reference_absente"
    assert etats["Chronologie", 10] == "invalide" and etats["Fenêtres", 11] == "invalide"
    assert "Formule non évaluée" in " ".join(next(x for x in a["lignes"] if x["onglet"] == "Assertions" and x["ligne"] == 10)["motifs"])
    assert client.get("/sources")["sources"] == [] and client.get("/assertions")["total"] == 0          # aperçu seulement
    b = client.post(f"/registre/{a['lot']}/integrer")
    assert client.post(f"/registre/{a['lot']}/integrer") == b and client.get("/assertions")["total"] == 2 and client.get("/discrepancies")["total"] == 0
    assert client.get("/objects/A001")["donnees"]["reserve"].startswith("Extrait repris d'un registre") and client.get("/objects/E002")["donnees"]["max_s"] is None
    w = openpyxl.load_workbook(io.BytesIO(_fichier(client, "registre")))
    li = {o: [[c.value for c in r[1:1 + len(cols)]] for r in w[o].iter_rows(min_row=8) if r[1].value] for o, cols in ONGLETS.items()}
    assert w.sheetnames[0] == "Accueil" and li["Sources"][0] == L["Sources"][0] and li["Sources"][1][5] is None                  # inconnu n'est pas zéro
    assert li["Sources"][0][8] == 0 and li["Assertions"][0][2] == "0012" and li["Assertions"][0][4] == "« Je l’ai vu »"
    c = next(r for r in w["Assertions"].iter_rows(min_row=8) if r[1].value == "A003")
    assert c[5].value == DDE and c[5].data_type == "s" and c[6].data_type == "s"
    assert li["Chronologie"][0][3:5] == ["2014-10-11T20:59:45", "2014-10-11T21:00:15"]
    assert [r[2:] for r in li["Fenêtres"]] == [[0.75, 1.25, 7.5, "libre", 8.25, 8.75], [0.75, 1.25, 7.5, "libre", 5.5, 5.5], [0, 1, 2, None, 3, 4]]
    assert w["Fenêtres"]["M8"].value.startswith("=IF(")
    # Tables ouvertes : formules inertes, puis retour dans un dossier neuf.
    z = zipfile.ZipFile(io.BytesIO(_fichier(client, "tables")))
    t = z.read("Assertions.csv").decode("utf-8-sig")
    assert "'" + "=HYPERLINK" in t and "0012" in t
    n = compte()
    n.dossier()
    s = _apercu(n, "Sources.csv", z.read("Sources.csv"))
    assert s["nombres"]["valide"] == 2
    n.post(f"/registre/{s['lot']}/integrer")
    r = _apercu(n, "Assertions.csv", z.read("Assertions.csv"))
    n.post(f"/registre/{r['lot']}/integrer")
    assert n.get("/objects/A003")["donnees"]["extrait"] == DDE and n.get("/objects/A001")["donnees"]["enonce"] == "W a vu quelqu’un"
    # Un second import du même lot ne multiplie rien.
    r = _apercu(n, "Assertions.csv", z.read("Assertions.csv"))
    assert r["nombres"]["valide"] == 0 and n.post(f"/registre/{r['lot']}/integrer")["integres"] == 0 and n.get("/assertions")["total"] == 2


def test_fenetres_calculees_depuis_les_minutes(client):
    a = _apercu(client, "r.xlsx", _classeur())
    f = [x["contenu"]["resultat"] for x in a["lignes"] if x["onglet"] == "Fenêtres" and x["contenu"]]
    assert f[0]["verdict"] == "compatible" and [f[0]["duree"]["min"], f[0]["duree"]["max"]] == [450, 480]
    assert f[1]["verdict"] == "incompatible" and f[1]["deficit"] == 165 and f[2]["verdict"] == "non_tranche"


def test_colonnes_renommees_et_fichier_etranger(client):
    _apercu(client, "x.csv", b"a;b;c\n1;2;3\n", statut=422)
    o = "Code;Question;Récit;Prérequis;Observation attendue;Condition de réfutation;État\nH01;Qui ?;à pied;;;;Ouverte\n".encode()
    corr = json.dumps({"Hypothèses": {"Hypothèse": "Code", "Question ciblée": "Question", "Scénario": "Récit"}})
    r = _apercu(client, "x.csv", o, correspondance=corr)
    assert r["nombres"]["valide"] == 1 and r["lignes"][0]["contenu"]["proposition"] == "à pied"


@pytest.mark.transversal("Q14")
def test_exports_suivent_les_droits_et_periment(client):
    from tests.modules.outils import assertion
    client.importer("a.txt", "L01 — secret QZXWK"), client.importer("b.txt", "L01 — fait bêta")
    assertion(client, "S001@1:L01", "secret QZXWK", "observation"), assertion(client, "S002@1:L01", "fait bêta", "observation")
    code = client.post("/exports", {"genre": "json"})["code"]
    d = json.loads(client.http.get(client.url(f"/exports/{code}/fichier")).content)
    assert [p["code"] for p in d["pieces"]] == ["S001", "S002"] and any(o["code"] == "A001" for o in d["objets"])
    client.post("/sources/S001/retrait", {"motif": "droit retiré"})
    assert client.http.get(client.url(f"/exports/{code}/fichier")).status_code in (404, 409)
    for g in ("json", "tables", "rapport", "registre"):
        o = _fichier(client, g, format="md")
        if o[:2] == b"PK":
            z = zipfile.ZipFile(io.BytesIO(o))
            o = b"".join(z.read(n) for n in z.namelist())
        assert b"QZXWK" not in o, g
        if g != "registre":  # le modèle officiel cite S001 dans son mode d'emploi
            assert b"S001" not in o, g
    assert client.http.get(client.url("/exports/EXP99/fichier")).status_code == 404


def test_rapport_interne_pdf(client):
    from backend.reports.expurgation import relire
    from tests.modules.outils import hypothese
    hypothese(client, "Le passage a eu lieu à pied")
    t = relire("r.pdf", _fichier(client, "rapport"))
    assert "Le passage a eu lieu à pied" in " ".join(t.split()) and "Accès restreint" in t


def test_identites_reelles_absentes_de_tout_export(client):
    """La concordance entre codes et identités ne quitte jamais la base du dossier."""
    client.importer("a.txt", "L01 — P1 est au quai.")
    client.envoyer("PUT", "/correspondances", {"code": "P-1", "valeur": "Identité QZXWK"})
    assert "QZXWK" in str(client.get("/correspondances"))
    from backend.reports import sauvegarde
    f = client.op("M52.1", {"limites": ["aucune"]})["code"]
    client.op("M52.2", {"unites_et_signes_relus": True, "conclusions_negatives_relues": True}, f)
    code = client.op("M52.3", {}, f)["sections"]["3"]["sortie"]["archive"]["code"]
    sorties = [client.http.get(client.url(f"/exports/{code}/fichier")).content] + [_fichier(client, g) for g in ("json", "tables", "registre", "rapport")]
    for o in sorties:
        lu = b"".join(zipfile.ZipFile(io.BytesIO(o)).read(n) for n in zipfile.ZipFile(io.BytesIO(o)).namelist()) if o[:2] == b"PK" else o
        assert b"QZXWK" not in lu
    for ch in ("/events", "/revisions", "/exports"):
        assert "QZXWK" not in str(client.get(ch))
    assert "correspondances_identites" in sauvegarde.EXCLUES
