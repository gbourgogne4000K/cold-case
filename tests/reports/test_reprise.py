"""Archive de reprise, restauration, expurgation, registre et recherche. Non-régression de l'audit."""
import hashlib
import io
import json
import uuid
import zipfile

import openpyxl
import pytest

from tests.domain.test_droits_et_gel import membre, restreindre
from tests.modules.outils import assertion, hypothese

CTRL = {"unites_et_signes_relus": True, "conclusions_negatives_relues": True}


def archive(c):
    f = c.op("M52.1", {"limites": ["x"]})["code"]
    c.op("M52.2", CTRL, f)
    r = c.op("M52.3", {}, f)
    a = r["sections"]["3"]["sortie"]["archive"]
    o = c.http.get(c.url(f"/exports/{a['code']}/fichier"))
    assert o.status_code == 200, o.text
    return f, a, o.content


def forger(z, donnees=lambda d: None, manifeste=lambda m: None):
    zf = zipfile.ZipFile(io.BytesIO(z))
    d, m = json.loads(zf.read("donnees.json")), json.loads(zf.read("manifeste.json"))
    donnees(d)
    b = json.dumps(d).encode()
    m["fichiers"][0].update(taille=len(b), sha256=hashlib.sha256(b).hexdigest())
    n = manifeste(m)
    m = m if n is None else n
    o = io.BytesIO()
    with zipfile.ZipFile(o, "w") as w:
        w.writestr("donnees.json", b), w.writestr("manifeste.json", json.dumps(m))
        for n in zf.namelist():
            if n.startswith("orig"):
                w.writestr(n, zf.read(n))
    return o.getvalue()


def restaurer(c, z, statut=201):
    r = c.http.post("/api/v1/restaurations", files={"archive": ("a.zip", z)})
    assert r.status_code == statut, r.text
    return r.json()


def test_archive_forgee_ne_touche_aucun_autre_dossier(client, compte):
    v = client
    v.importer("a.txt", "L01 — un")
    att = compte()
    att.dossier()
    att.importer("b.txt", "L01 — faux contenu FORGE")
    hypothese(att, "Hypothèse FORGÉE"), assertion(att, "S001@1:L01", "faux contenu")
    _, _, z = archive(att)
    avant = (v.get("/sources"), v.get("/revisions"), v.get("/hypotheses"))
    nb = len(att.http.get("/api/v1/cases").json())

    def tout(d):
        for t in ("sources", "unites", "objets"):
            for x in d[t]:
                x["case_id"] = v.case

    def cible(nom, **kw):
        return lambda d: d[nom][0].update(kw)
    fiche = lambda d: next(r for r in d["revisions"] if "sections" in r["donnees"])  # noqa: E731
    essais = [tout, cible("objets", case_id=v.case), cible("sources", contenu_id="../../etc"), cible("sources", contenu_id=str(uuid.uuid4())), cible("sources", id="pas-un-uuid"),
              cible("liens", cible_source=str(uuid.uuid4())), cible("objets", categorie="ZZ"), cible("objets", code="S001"), cible("objets", etat="DROP TABLE"), cible("sources", etat="inventee"),
              cible("sources", titre=["liste"]), cible("sources", titre="x\x00y"), cible("sources", code="S1' or 1"), cible("sources", meta=[]), cible("cases", politiques=[]), cible("cases", fuseau="Mars/Olympus"),
              cible("cases", revision="sept"), cible("sources", colonne_inventee=1), cible("unites", source_id=None), cible("objets", rev=9), cible("evenements", run_id=str(uuid.uuid4())),
              lambda d: d["cases"].append({**d["cases"][0], "id": str(uuid.uuid4())}), lambda d: d["cases"].clear(), lambda d: d["sources"].append("texte"), lambda d: d.update(sources={}), lambda d: d.pop("liens"),
              lambda d: d["objets"].append(dict(d["objets"][0])), lambda d: d["sources"].append({**d["sources"][0], "id": str(uuid.uuid4())}),
              lambda d: fiche(d)["donnees"].update(sections=[]), lambda d: fiche(d)["donnees"].update(sections={"9": {}}), lambda d: [r["donnees"].update(nature="inventee") for r in d["revisions"] if "extrait" in r["donnees"]],
              lambda d: d["sources"][0].update(parent_id=d["sources"][0]["id"])]
    for i, e in enumerate(essais):
        r = restaurer(att, forger(z, e), 422)
        assert "interne" not in str(r), i
    for m in (lambda m: [], lambda m: {"format": "coldcase-dossier/1"}, lambda m: {**m, "fichiers": "x"}, lambda m: {**m, "code": "X" * 80}, lambda m: {**m, "schema": "9999"}, lambda m: {**m, "auteurs": []}, lambda m: {**m, "nombres": 3}):
        restaurer(att, forger(z, manifeste=m), 422)
        assert att.http.post("/api/v1/restaurations/controle", files={"archive": ("a.zip", forger(z, manifeste=m))}).status_code in (200, 422)
    b = bytearray(z)
    b[len(b) // 3] ^= 0xFF
    assert att.http.post("/api/v1/restaurations", files={"archive": ("a.zip", bytes(b))}).status_code in (201, 422)
    restaurer(att, b"PK\x03\x04 rien", 422), restaurer(att, b"", 422)
    assert (v.get("/sources"), v.get("/revisions"), v.get("/hypotheses")) == avant
    assert len(att.http.get("/api/v1/cases").json()) - nb <= 1                       # seul l'octet retourné a pu laisser une copie incomplète
    restaurer(att, z)


def test_archive_sans_ce_que_l_auteur_ne_voit_pas(client, compte):
    c = client
    autre = membre(c, compte, "responsable")
    c.importer("a.txt", "L01 — un")
    c.importer("nom-RESERVMARQ.txt", "L01 — RESERVMARQ retard", reserver=True, non_lue=True, titre="Titre RESERVMARQ")
    c.importer("nom-PRIVMARQ.txt", "L01 — PRIVMARQ", titre="Titre PRIVMARQ")
    privee = assertion(autre, "S003@1:L01", "énoncé PRIVMARQ")
    garde = assertion(c, "S001@1:L01", "énoncé public")
    f9 = c.op("M09.1", {"citation": "S003@1:L01"})["code"]
    c.op("M09.1", {"citation": "S001@1:L01"}, f9)                                # la révision 1 cite la pièce privée
    octets = {n: hashlib.sha256(t.encode()).hexdigest() for n, t in (("r", "L01 — RESERVMARQ retard"), ("p", "L01 — PRIVMARQ"))}
    autre.post("/sources/S003/droits", {"restreinte_a": [autre.login], "motif": "privé"})
    f, a, z = archive(c)
    zf = zipfile.ZipFile(io.BytesIO(z))
    tout = b"".join(zf.read(n) for n in zf.namelist()).decode("utf-8", "replace") + " ".join(zf.namelist())
    for x in ("RESERVMARQ", "PRIVMARQ", privee, "S003", *octets.values()):
        assert x not in tout, x
    m = json.loads(zf.read("manifeste.json"))
    assert m["exclusions"]["pieces"] == 2 and m["exclusions"]["elements"] >= 1 and a["exclusions"] == m["exclusions"]
    # Rien du manifeste par les routes ordinaires.
    for ch in (f"/objects/{a['code']}", "/vues/objets", "/exports", f"/objects/{a['code']}/revisions"):
        t = json.dumps(c.get(ch))
        assert "manifeste" not in t and "originaux/" not in t and '"piece"' not in t, ch
    x = restaurer(c, z)
    origine, c.case = c.case, x["dossier"]
    assert x["complete"] and x["controles"]["citations_infideles"] == [] and [s["code"] for s in c.get("/sources")["sources"]] == ["S001"]
    assert c.get(f"/objects/{garde}")["donnees"]["extrait"] == "un" and [r["rev"] for r in c.get(f"/objects/{f9}/revisions")] == [2]
    c.get(f"/exports/{a['code']}/fichier", statut=404)
    c.case = origine
    c.post("/sources/S001/retrait", {"motif": "droit retiré"})
    assert c.http.get(c.url(f"/exports/{a['code']}/fichier")).status_code in (404, 409)


def test_chemin_d_export_forge(client, compte):
    """Un EXP restauré ne peut pas désigner un fichier d'un autre dossier, même dont l'empreinte est connue."""
    from backend.storage.base import transaction
    from backend.storage.models import Contenu
    v = client
    v.importer("a.txt", "L01 — VICTIME")
    with transaction() as db:
        k = db.query(Contenu).filter_by(case_id=uuid.UUID(v.case)).one()
        chemin, sha = k.chemin, k.sha256
    att = compte()
    att.dossier()
    att.importer("b.txt", "L01 — x")
    e = att.post("/exports", {"genre": "json"})["code"]
    _, _, z = archive(att)
    x = restaurer(att, forger(z, lambda d: [r["donnees"].update(chemin=chemin, sha256=sha) for r in d["revisions"] if "ext" in r["donnees"]]))
    att.case = x["dossier"]
    assert "VICTIME" not in str(att.get(f"/exports/{e}/fichier", statut=404))


def test_auteurs_d_origine_conserves_sans_attribution(client, compte):
    c = client
    c.importer("a.txt", "L01 — un")
    a = membre(c, compte, "analyste")
    code = assertion(a, "S001@1:L01", "une chose")
    nom = next(m["nom"] for m in c.get("/members") if m["login"] == a.login)
    assert c.get(f"/objects/{code}/revisions")[0]["auteur"] == nom
    _, _, z = archive(c)
    tiers = compte()
    x = restaurer(tiers, z)
    tiers.case = x["dossier"]
    r = tiers.get(f"/objects/{code}/revisions")[0]
    assert r["auteur"] is None and r["auteur_origine"] == nom and nom in x["auteurs_origine"]
    j = tiers.get("/revisions")["decisions"][0]
    assert j["motif"] == "restauration de contrôle" and nom in j["consequences"]
    # Une seconde génération garde encore le nom.
    _, _, z2 = archive(tiers)
    y = compte()
    y.case = restaurer(y, z2)["dossier"]
    assert y.get(f"/objects/{code}/revisions")[0]["auteur_origine"] == nom


@pytest.mark.parametrize("schema", ["0001", "0002"])
def test_ancienne_archive_restaurable(client, schema):
    import backend.evaluation.modeles  # noqa: F401 - ses tables ne sont pas celles d'un dossier
    c = client
    c.importer("a.txt", "L01 — un")
    c.op("M07.2", {"plages": [{"source": "S001", "unite": "ligne", "etat": "examine", "debut": 1, "fin": 1}]}, c.op("M07.1", {})["code"])
    _, _, z = archive(c)

    def vieillir(d):
        d["liens"] = [x for x in d["liens"] if x["nature"] != "mention"]
        for r in d["revisions"]:
            r.pop("auteur_origine")
    x = restaurer(c, forger(z, vieillir, lambda m: {k: v for k, v in m.items() if k not in ("auteurs", "exclusions")} | {"schema": schema}))
    c.case = x["dossier"]
    assert "mention" in {d["nature"] for d in c.get("/fiches/M52-01")["dependances"]}


def test_pistes_et_extensions_restaurees(client):
    """Le complément V1.1 suit le même chemin : objets PISTE et fiches Xnn."""
    from tests.modules.outils import objet
    c = client
    c.importer("a.txt", "L01 — un")
    p = objet(c, "PISTE", {"question": "Quel document manque ?", "premisses": [{"ref": "S001@1:L01"}], "documente": ["x"], "inconnu": ["y"], "origines": [], "nouveaute": {"etat": "traitement_anterieur_inconnu"}, "explication_ordinaire": "classement",
                           "affaiblirait": "un inventaire", "action": {"genre": "demander", "libelle": "Demander le registre"}, "consequences": {"favorable": "a", "defavorable": "b", "inexploitable": "c", "reste_indetermine": "d"},
                           "cle": "k", "empreinte": "e"}, etat="a_verifier", deps=["S001@1:L01"])
    d = c.get(f"/objects/{p}")
    c.post(f"/objects/{p}/revisions", {"donnees": d["donnees"], "rev_base": 1, "motif": "détour"}, statut=422)
    _, _, z = archive(c)
    restaurer(c, forger(z, lambda t: [r["donnees"].pop("question") for r in t["revisions"] if "explication_ordinaire" in r["donnees"] and "premisses" in r["donnees"]]), 422)
    c.case = restaurer(c, z)["dossier"]
    assert c.get(f"/objects/{p}")["donnees"] == d["donnees"]


def test_expurgation_emploie_la_concordance_et_les_motifs(client):
    from backend.reports import expurgation
    from tests.modules.test_m51 import REC
    c = client
    c.importer("a.txt", "L01 — La maison jaune au bout du chemin.")
    hypothese(c, "a"), hypothese(c, "b")
    c.envoyer("PUT", "/correspondances", {"code": "P-01", "valeur": "Hélène Quervaz"})
    c.op("M02.3", {"masques": [{"ref": "S001@1:L01[3:15]", "nature": "detail_intime"}]})
    f = c.op("M51.1", {"propositions": [{"texte": "HELENE  QUERVAZ a pu passer par la maison jaune.", "marque": "Spéculation", "appuis": [], "conditions": [], "objection": "né le 12 mars 1961, 1 61 03 70 285 012 44"}], "rivale": "H02", "desaccord": "identité"})["code"]
    c.op("M51.2", REC, f), c.op("M51.3", {"attributions": [{"acte": "passage"}]}, f), c.op("M51.4", {"incertitudes": ["véhicule AB-123-CD", "compte FR76 3000 6000 0112 3456 7890 189"]}, f)
    c.op("M51.5", {"resume": "Helene Quervaz reste une hypothèse. L'identité est indéterminée."}, f)
    g = c.op("M52.1", {"limites": ["x"]})["code"]
    c.op("M52.2", CTRL, g)
    for fmt in ("md", "pdf"):
        r = c.op("M52.3", {"conclusion": f, "format": fmt}, g)
        s = r["sections"]["3"]["sortie"]["synthese"]["code"]
        lu = expurgation.plat(expurgation.relire("x", c.http.get(c.url(f"/exports/{s}/fichier")).content))
        for x in ("quervaz", "helene", "maison jaune", "1961", "285 012", "ab-123", "fr76"):
            assert x not in lu, (fmt, x)
        assert "p-01" in lu and "[detail intime masque]" in lu and "quervaz" not in str(r).lower()


@pytest.mark.parametrize("texte", ["1 61 03 70 285 012 44", "161037028501244", "AB-123-CD", "1234 AB 70", "née le 03/05/1970", "nee le 12/03/1970", "Naissance : 1970-05-03", "né le 1er mars 1961", "FR76 3000 6000 0112 3456 7890 189"])
def test_motifs_personnels(texte):
    from backend.reports import expurgation
    assert expurgation.controler("x.md", f"Vu {texte} ce jour".encode(), [])


def test_motifs_sans_faux_positif():
    from backend.reports import expurgation
    assert expurgation.controler("x.md", "M51-01 : départ à 21 h 04 min 30 s, 810 m, S001@1:L02, CALC001, révision 12 du 01/01/2027, naissance du doute.".encode(), []) == []


def test_bombe_de_classeur_lue_hors_du_serveur(client):
    import resource
    b = io.BytesIO()
    w = openpyxl.Workbook(write_only=True)
    s = w.create_sheet("Assertions")
    s.append(["x"])
    w.save(b)
    src, o = zipfile.ZipFile(b), io.BytesIO()
    with zipfile.ZipFile(o, "w", zipfile.ZIP_DEFLATED) as z:
        for n in src.namelist():
            if n.startswith("xl/worksheets/"):
                lignes = "".join(f'<row r="{i}">' + "".join(f'<c r="A{i}" t="n"><v>1</v></c>' for _ in range(40)) + "</row>" for i in range(1, 50_001))
                z.writestr(n, f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{lignes}</sheetData></worksheet>')
            else:
                z.writestr(n, src.read(n))
    assert len(o.getvalue()) < 2_000_000
    avant = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    r = client.http.post(client.url("/registre/apercu"), files={"fichier": ("r.xlsx", o.getvalue())}, data={"correspondance": "{}"})
    assert r.status_code == 422 and resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - avant < 100_000   # Ko
    assert client.http.post(client.url("/registre/apercu"), files={"fichier": ("r.xlsx", b"PK\x03\x04 faux")}, data={"correspondance": "{}"}).status_code == 422
    from backend.config import config
    assert list((config().donnees / client.case / "attente").iterdir()) == []


CSV = "Source;Famille;Référence et provenance;Version;Unité;Attendu;Indexé;Examiné;Vérifié;Lacunes et repères;Périmètre\n"


def _apercu(c, t, nom="Sources.csv"):
    r = c.http.post(c.url("/registre/apercu"), files={"fichier": (nom, t.encode())}, data={"correspondance": "{}"})
    assert r.status_code == 201, r.text
    return r.json()


def test_registre_numero_pris_par_une_piece_cachee(client, compte):
    c = client
    c.importer("a.txt", "L01 — un", titre="visible")
    c.importer("sec.txt", "L01 — x", reserver=True)
    li = {x["code"]: x for x in _apercu(c, CSV + "S001;;Autre;;Page;1;1;;;;\nS002;;Autre;;Page;1;1;;;;\nS009;;Autre;;Page;1;1;;;;\n")["lignes"]}
    assert li["S001"]["etat"] == li["S002"]["etat"] == "conflit" and li["S009"]["etat"] == "valide"
    assert li["S001"]["motifs"][0].replace("S001", "S002") == li["S002"]["motifs"][0]    # même phrase, visible ou non
    lot = _apercu(c, CSV + "S003;;Autre;;Page;1;1;;;;\n")["lot"]
    c.importer("sec2.txt", "L01 — y", reserver=True)
    e = c.post(f"/registre/{lot}/integrer", statut=409)["erreur"]
    assert "S003" in e["message"] and "S003" not in [s["code"] for s in c.get("/sources")["sources"]]


def test_registre_d_un_analyste_n_approuve_rien(client, compte):
    c = client
    c.importer("a.txt", "L01 — un")
    a = membre(c, compte, "analyste")
    ent = "Code A;Source;Repère exact;Locuteur;Extrait exact;Énoncé isolé;Nature;Statut;Famille\n"
    lot = _apercu(a, ent + "A001;S001;L01;;un;énoncé;Observation;Conforme à la pièce;\n", "Assertions.csv")["lot"]
    a.post(f"/registre/{lot}/integrer")
    assert c.get("/objects/A001")["etat"] == "a_examiner"
    h = "Hypothèse;Question ciblée;Scénario;Prérequis;Observation attendue;Condition de réfutation;État\n"
    a.post(f"/registre/{_apercu(a, h + 'H01;Qui ?;à pied;;;;Écartée sous condition' + chr(10), 'Hypothèses.csv')['lot']}/integrer")
    assert c.get("/objects/H01")["etat"] == "a_reexaminer"
    lot = _apercu(c, ent + "A002;S001;L01;;un;énoncé;Observation;Conforme à la pièce;\n", "Assertions.csv")["lot"]
    c.post(f"/registre/{lot}/integrer")
    assert c.get("/objects/A002")["etat"] == "approuvee"
    # Le lot garde les extraits reçus : il disparaît avec la pièce.
    b = membre(c, compte, "consultation")
    restreindre(c, "S001")
    b.get(f"/objects/{lot}", statut=404)


def test_registre_exporte_le_total_declare(client):
    c = client
    c.importer("a.txt", "L01 — un\nL02 — deux"), c.importer("b.txt", "L01 — un seul")
    c.post("/coverage", {"source": "S001", "unite": "ligne", "etat": "attendu", "debut": 1, "fin": 5, "note": "bordereau"})
    code = c.post("/exports", {"genre": "registre"})["code"]
    w = openpyxl.load_workbook(io.BytesIO(c.http.get(c.url(f"/exports/{code}/fichier")).content))
    assert [w["Sources"].cell(8 + i, 7).value for i in range(2)] == [5, None] and w["Sources"].cell(8, 8).value == 2


def test_recherche_par_personne_phase_et_statut(client, compte):
    c = client
    c.importer("a.txt", "L01 — la barque est au quai\nL02 — la barque est partie\nL03 — la barque revient"), c.importer("b.txt", "L01 — une barque privée")
    c.op("M10.1", {"entites": [{"libelle": "Paul", "type": "personne", "mentions": [{"citation": "S001@1:L01", "graphie": "la barque"}]}]})
    assertion(c, "S001@1:L02", "la barque part", locuteur="Paul") if False else c.op("M09.1", {"citation": "S001@1:L02"})
    c.post("/coverage", {"source": "S001", "unite": "ligne", "etat": "examine", "debut": 1, "fin": 2})
    q = lambda u=c, **k: [x["ref"] for x in u.get("/search", params={"q": "barque", **k})["resultats"]]  # noqa: E731
    assert len(q()) == 4 and q(personne="ENT01") == q(personne="paul") == ["S001@1:L01"] and q(personne="inconnu") == []
    assert q(phase=3) == ["S001@1:L01", "S001@1:L02"] and q(phase=9) == []
    assert q(statut="cite") == ["S001@1:L01", "S001@1:L02"] and q(statut="non_cite") == ["S001@1:L03", "S002@1:L01"]
    assert q(statut="examine") == ["S001@1:L01", "S001@1:L02"] and q(statut="non_examine") == ["S001@1:L03", "S002@1:L01"] and q(statut=["verifie", "cite"]) == q(statut="cite")
    assert c.get("/search", params={"q": "barque", "phase": 3})["perimetre"]["filtre"] is True
    c.get("/search", statut=422, params={"q": "barque", "statut": "autre"})
    c.op("M09.1", {"citation": "S002@1:L01"})
    a = membre(c, compte, "consultation")
    restreindre(c, "S002")
    assert q(a, statut="cite") == ["S001@1:L01", "S001@1:L02"]
