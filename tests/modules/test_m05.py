import hashlib

import pytest

from tests.documents import fabrique as fab


@pytest.mark.recette("M05")
@pytest.mark.couvre("M05.1", "M05.5")
def test_trois_acquisitions_deux_contenus_une_famille(client):
    client.importer("constat.txt", "Version initiale du constat", provenance="greffe")
    assert client.importer("copie du constat.txt", "Version initiale du constat", detenteur="cabinet")["nouveau"] is False
    client.importer("constat v2.txt", "Version corrigée du constat", precedente="S001")
    r = client.op("M05.1", {"complements": [{"source": "S001", "producteur": "Service A", "date": "2001-02-03", "acces": "fichier remis"}]})
    f, reg = r["code"], r["sections"]["1"]["sortie"]["registre"]
    assert r["etat_operation"] == "partielle" and [x["source"] for x in reg] == ["S001", "S002"]
    assert [p["nom"] for p in reg[0]["provenances"]] == ["constat.txt", "copie du constat.txt"] and reg[0]["provenances"][1]["detenteur"] == "cabinet"
    assert reg[0]["a_completer"] == [] and reg[1]["version_de"] == "S001" and "producteur" in reg[1]["a_completer"]
    client.op("M05.5", {}, f)
    s = client.get(f"/fiches/{f}")["sections"]["5"]["sortie"]
    assert (s["acquisitions"], s["contenus_distincts"], s["familles"]) == (3, 2, [["S001", "S002"]])
    assert s["doublons"] == [{"source": "S001", "remises": ["constat.txt", "copie du constat.txt"]}]


def test_sans_filiation_les_deux_contenus_restent_separes(client):
    client.importer("a.txt", "un deux trois quatre cinq six")
    client.importer("b.txt", "un deux trois quatre cinq sept")
    f = client.op("M05.1", {})["code"]
    assert client.op("M05.5", {}, f)["sections"]["5"]["sortie"]["origines_au_plus"] == 2
    r = client.op("M05.5", {"paires": [{"a": "S001", "b": "S002", "relation": "observation_distincte", "justification": "deux agents"}]}, f)
    assert any("partagent l'essentiel" in a for a in r["alertes"])


@pytest.mark.limite("M05.1", "M05.5")
def test_inventaire_refus(client):
    assert "Importez" in client.op("M05.1", {}, statut=409)["erreur"]["message"]
    client.importer("a.txt", "a", producteur="Service A")
    client.importer("b.txt", "b", parent="S001")
    client.op("M05.1", {"complements": [{"source": "S001", "producteur": "Service B"}]}, statut=422)
    f = client.op("M05.1", {})["code"]
    client.op("M05.5", {"paires": [{"a": "S001", "b": "S002", "relation": "copie_identique", "justification": "même aspect"}]}, f, statut=422)
    client.op("M05.5", {"paires": [{"a": "S001", "b": "S002", "relation": "observation_distincte", "justification": "deux agents"}]}, f, statut=422)


@pytest.mark.couvre("M05.2")
@pytest.mark.limite("M05.2")
def test_natures_et_parents(client):
    for n in "abc":
        client.importer(f"{n}.txt", n)
    f = client.op("M05.1", {})["code"]

    def q(*xs, statut=200):
        return client.op("M05.2", {"qualifications": [dict(zip(("source", "nature", "parent", "parent_inconnu"), x)) for x in xs]}, f, statut=statut)
    q(("S001", "scan"), statut=422)
    q(("S001", "original", "S002"), statut=422)
    q(("S001", "scan", "S002"), ("S002", "transcription", "S001"), statut=422)
    r = q(("S001", "scan", None, "registre papier de 1987"), ("S002", "transcription", "S001"))
    s = r["sections"]["2"]["sortie"]
    assert r["etat_operation"] == "partielle" and "S003" in r["sections"]["2"]["motif"]
    assert s["originaux_absents"] == [{"derive": "S001", "original": "registre papier de 1987"}] and s["sans_original_disponible"] == ["S001", "S002"]
    x = client.get("/sources/S002")
    assert (x["nature_version"], x["parent"]) == ("transcription", "S001")
    q(("S001", "original"), ("S002", "transcription", "S001"), ("S003", "original"))


@pytest.mark.couvre("M05.3")
@pytest.mark.limite("M05.3")
def test_relecture_des_octets(client):
    import os
    client.importer("a.txt", "octets")
    client.importer("b.txt", "autres")
    f = client.op("M05.1", {})["code"]
    client.op("M05.3", {"attendues": {"S001": "abc"}}, f, statut=422)
    r = client.op("M05.3", {"attendues": {"S001": hashlib.sha256(b"octets").hexdigest(), "S002": "0" * 64}}, f)
    c = r["sections"]["3"]["sortie"]["controles"]
    assert r["etat_operation"] == "realisee" and [x["annoncee"] for x in c] == ["identique", "differente"] and c[0]["taille"] == 6
    assert "ne dit rien de l'authenticité" in r["sections"]["3"]["sortie"]["portee"] and c[0]["transformations"][0]["moteur"] == "natif"
    # Altération réelle sur le disque.
    import pathlib
    for p in pathlib.Path(os.environ["CC_DATA_DIR"]).glob(f"{client.case}/originaux/*"):
        if p.read_bytes() == b"autres":
            p.chmod(0o600)
            p.write_bytes(b"truque")
    r = client.op("M05.3", {}, f)
    assert r["etat_operation"] == "partielle" and "S002" in r["sections"]["3"]["motif"] and "S001" not in r["sections"]["3"]["motif"]


@pytest.mark.couvre("M05.4")
@pytest.mark.limite("M05.4")
def test_pagination_et_annexes(client):
    client.importer("dossier.pdf", fab.pdf(["Voir annexe 1 et annexe 12\n1", "suite\n2", "texte\n5", "encore\n4", None, "Annexe 12 plan\n7"]))
    client.importer("bordereau.txt", "L01 — Joint : inventaire des clés")
    f = client.op("M05.1", {})["code"]
    client.op("M05.4", {"pages_annoncees": [{"source": "S009", "pages": 3}]}, f, statut=422)
    s = client.op("M05.4", {"bordereau": [{"libelle": "Inventaire des clés", "annoncee_par": "S002@1:L01"}],
                            "pages_annoncees": [{"source": "S001", "pages": 8}]}, f)["sections"]["4"]["sortie"]
    p = s["pieces"][0]
    assert p["ecart_volume"] == -2 and p["blanches"] == ["p5"]
    assert [t["imprimees"] for t in p["pagination"]["trous"]] == [[3, 4], [5, 6]] and p["pagination"]["inversions"][0]["imprimees"] == [5, 4]
    assert p["pagination"]["trous"][0]["retrouvees_ailleurs"] == [4] and p["pagination"]["trous"][0]["manquantes"] == 1
    assert [x["libelle"] for x in s["annexes_absentes"]] == ["Inventaire des clés", "annexe 1"]
    assert [(x["libelle"], x["trouvee"]) for x in s["annexes_trouvees"]] == [("annexe 12", "S001:p6")]
