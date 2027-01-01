"""Images jointes à une tâche : nommées une par une, vérifiées par une personne, montrées telles qu'elles partent, citées par leur zone. Aucun appel réel."""
import base64
import io
import json

import pytest
from PIL import Image
from sqlalchemy import select, update

from backend.storage.base import transaction
from backend.storage.models import Case, Contenu, Manifeste, Source, Tache
from tests.documents.test_image_preparee import (
    croquis,
    morceaux,
    octets,
    preparer,
    verifier_masque,
)

from .doubles import Double, contrat_de, flux_anthropic
from .outils import lancer, run, vider
from .test_claude_code import claude, detail  # noqa: F401

M25 = {"commande": "/TRACES", "modules": ["M25"], "fournisseur": "claude_code"}


@pytest.fixture
def dossier(client, claude):  # noqa: F811
    """S001 texte, S002 croquis d'origine jamais transmissible, S003 son image préparée."""
    client.importer("a.txt", "La barque part à 21 h 07.\nLe quai est vide.\n", droit="autorise", transmissible=True)
    client.importer("croquis.png", croquis(), droit="restreint")
    assert preparer(client, "S002")["source"] == "S003"
    client.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": client.get("")["revision"]})
    return client


def partir(c, **o):
    r = lancer(c, **{**M25, "sources": ["S001"], "images": ["S003"], **o})
    a = c.get(f"/runs/{r['code']}/envoi")
    return r["code"], a


def accorder(c, code, a, statut=200, **kw):
    return c.post(f"/runs/{code}/accord", {"empreinte": a["empreinte"], **kw}, statut=statut)


def test_croquis_lu_decrit_et_situe(dossier, claude):  # noqa: F811
    with transaction() as db:
        db.execute(update(Case).where(Case.id == dossier.case).values(fictif=False))
    claude.jouer({"regarder": "#zone=60/50/20/10"})
    code, a = partir(dossier)
    (e,) = a["envois"]
    (i,) = e["images"]
    assert i["ref"] == "S003@1:img1" and i["verification"]["rectangles"] == 1 and i["verification"]["original"] == "S002" and "ne lit pas les images" in a["mention_images"]
    accorder(dossier, code, a)
    vider()
    assert detail(dossier, code)["etat"] == "a_revoir", detail(dossier, code)["motif"]
    (x,) = claude.appels()
    (envoyee,) = x["images"]
    png = base64.b64decode(envoyee["data"])
    # Les octets partis sont ceux que l'aperçu montrait : noirs sous le masque, sans métadonnée.
    assert envoyee["sha256"] == i["empreinte"] and png == octets(dossier, "S003") and envoyee["repere"] == "Image S003@1:img1"
    verifier_masque(png)
    assert morceaux(png) == {"IHDR", "IDAT", "IEND"}
    assert x["entree"][0] == {"contrat": e["requete"]["contrat"]} and x["entree"][1] == {"donnees": e["requete"]["donnees"]}
    assert "S002" not in json.dumps(x["entree"]) and "base64" not in json.dumps(x["args"]) and x["dossier"] == []
    with transaction() as db:
        m = db.scalar(select(Manifeste).where(Manifeste.case_id == dossier.case))
        assert {"ref": "S003@1:img1", "image": i["empreinte"]} in m.fragments and m.requete is None
    vue, objet = dossier.get("/proposals")["elements"]
    assert vue["citations"] == ["S003@1:img1#zone=60/50/20/10"]
    for p in (vue, objet):
        dossier.post(f"/proposals/{p['code']}/review", {"decision": "approuver"})
    # La zone tombe sur la barque bleue, et se relit depuis la pièce comme depuis la fiche.
    zones = [p for p in dossier.get("/vues/pieces/S003/usages")["passages"] if p["zone"]["largeur"] < 800]
    (z,) = [p["zone"] for p in zones]
    im = Image.open(io.BytesIO(png))
    morceau = im.crop((int(z["x"]), int(z["y"]), int(z["x"] + z["largeur"]), int(z["y"] + z["hauteur"])))
    assert morceau.getcolors() == [(morceau.width * morceau.height, (20, 60, 200))]
    fiche = dossier.get("/objects/M25-01")
    assert fiche["donnees"]["sections"]["3"]["sortie"]["cadrages"][0]["passage"] == zones[0]["ref"]
    assert dossier.get("/coverage")


def test_aucune_image_ne_part_sans_etre_nommee(dossier, claude):  # noqa: F811
    plan = dossier.post("/plans", {"commande": "/TRACES", "modules": ["M25"]})
    assert plan["perimetre"]["sources"] == ["S001", "S002"] and any("ne sont pas jointes" in x for x in plan["avertissements"])
    plan = dossier.post("/plans", {**M25, "images": ["S003"]})   # sans pièce nommée, l'image préparée tient la place de la photo interdite d'envoi
    assert plan["perimetre"]["sources"] == ["S001", "S003"] and not plan["refus_envoi"] and any("S002 par S003" in x for x in plan["avertissements"])
    claude.jouer({"proposer": None})
    code, a = partir(dossier, images=[], sources=["S001", "S003"])   # dans le lot, sans être choisie comme image
    assert a["envois"][0]["images"] == [] and a["mention_images"] is None
    accorder(dossier, code, a)
    vider()
    assert all(x["images"] == [] for x in claude.appels())


def test_une_image_non_preparee_ne_se_nomme_pas(dossier):
    r = dossier.post("/plans", {**M25, "images": ["S002"]}, statut=403)
    assert "Préparer pour les agents" in r["erreur"]["message"]
    dossier.post("/plans", {**M25, "images": ["S001"]}, statut=403)
    dossier.post("/plans", {**M25, "images": ["S099"]}, statut=404)
    r = dossier.post("/plans", {**M25, "images": ["S003"], "sources": ["S001"], "fournisseur": "simule"}, statut=422)
    assert "ne lit pas les images" in r["erreur"]["message"]


def test_rien_ne_part_sans_accord_ni_avec_un_autre(dossier, claude):  # noqa: F811
    claude.jouer({"regarder": "#zone=0/0/50/50"})
    code, a = partir(dossier)
    assert vider() == [] and claude.appels() == []
    _, b = partir(dossier, images=[])
    assert a["empreinte"] != b["empreinte"]
    accorder(dossier, code, b, statut=409)
    assert vider() == [] and claude.appels() == []


def _sans_droit(c):
    c.post("/sources/S003/droits", {"transmissible": False, "motif": "essai"})


def _original_retire(c):
    c.post("/sources/S002/retrait", {"motif": "essai"})


def _original_remplace(c):
    c.importer("v2.png", croquis(taille=(900, 600)), precedente="S002")


def _octets_changes(c):
    """Un fichier remplacé sur le disque, sans que la base n'en sache rien."""
    from backend.storage import fichiers
    with transaction() as db:
        k = db.scalar(select(Contenu).join(Source, Source.contenu_id == Contenu.id).where(Source.case_id == c.case, Source.code == "S003"))
        p = fichiers.ouvrir(k.chemin)
        p.chmod(0o600)
        p.write_bytes(croquis())


def _confirmation_perdue(c):
    with transaction() as db:
        s = db.scalar(select(Source).where(Source.case_id == c.case, Source.code == "S003"))
        s.meta = {k: v for k, v in s.meta.items() if k != "preparation"}


@pytest.mark.parametrize("geste", [_sans_droit, _original_retire, _original_remplace, _octets_changes, _confirmation_perdue])
def test_tout_changement_apres_l_accord_arrete_l_envoi(dossier, claude, geste):  # noqa: F811
    claude.jouer({"regarder": "#zone=0/0/50/50"})
    r = lancer(dossier, **M25, sources=["S001"], images=["S003"])
    a = dossier.get(f"/runs/{r['code']}/envoi")
    accorder(dossier, r["code"], a)
    geste(dossier)
    vider()
    t = detail(dossier, r["code"])
    assert claude.appels() == [] and t["etat"] in ("attente_entree", "trop_ancien") and t["motif"]
    if geste is _octets_changes:
        from tests.modules.outils import oublier
        oublier(dossier.case)   # son fichier est abîmé exprès : le contrôle global des sauvegardes le verrait


def test_passage_masque_sur_la_page_arrete_l_image(dossier):
    from backend.agents import images, masquage
    from backend.domain import contexte as domaine
    from backend.storage.models import User
    with transaction() as db:
        ctx = domaine.ouvrir(db, dossier.case, db.scalar(select(User).where(User.login == dossier.login)))
        lot = [{"source": "S003", "rev": 1, "image": images.nommer(ctx, "S003")}]
        assert images.refus(ctx, lot) == []
        m = masquage.Masques(zones={"S002:img1": [(1, "", None, None, "[masqué]")]})
        assert "masqué" in images.refus(ctx, lot, m)[0]["motif"]


@pytest.mark.parametrize("zone,mot", [("", "zone"), ("#zone=90/0/50/50", "Zone hors"), ("#abc", "Zone inconnue")])
def test_zone_absente_ou_fausse_refusee(dossier, claude, zone, mot):  # noqa: F811
    claude.jouer({"regarder": zone})
    code, a = partir(dossier)
    accorder(dossier, code, a)
    vider()
    t = detail(dossier, code)
    assert t["etat"] == "echoue" and mot in t["motif"] and len(claude.appels()) == 2
    assert len(claude.appels()[1]["images"]) == 1   # la correction revoit la même image


def test_zone_sur_un_passage_de_texte_refusee(dossier, claude):  # noqa: F811
    from backend.agents import contexte
    from backend.storage.models import Execution
    code, _ = partir(dossier)
    with transaction() as db:
        r = db.scalar(select(Execution).where(Execution.case_id == dossier.case, Execution.code == code))
        t = db.scalar(select(Tache).where(Tache.run_id == r.id, Tache.genre == "agent"))
        ctx = contexte.ouvrir(db, t, r)
        c = contexte.construire(ctx, t, r)
        assert contexte.verifier_citation(ctx, c, "S003:img1#zone=1,2,3,4") == "S003@1:img1#zone=1/2/3/4"
        with pytest.raises(contexte.CitationInvalide):
            contexte.verifier_citation(ctx, c, "S001@1:l1#zone=1/2/3/4")


def test_lecteurs_cloisonnes_gardent_leurs_alias(dossier, claude):  # noqa: F811
    r = lancer(dossier, "/EXPLORER", modules=["M09", "M43"], sources=["S001"], images=["S003"], fournisseur="claude_code")
    a = dossier.get(f"/runs/{r['code']}/envoi")
    par = {e["role"]: e for e in a["envois"]}
    assert par["R03"]["images"][0]["montre"] == "S003@1:img1"
    i = par["R14"]["images"][0]
    assert i["montre"].startswith("K00") and i["ref"] == "S003@1:img1"
    assert i["montre"] in par["R14"]["requete"]["contrat"]["images"]["reperes"] and "S003" not in json.dumps(par["R14"]["requete"])
    accorder(dossier, r["code"], a)
    claude.jouer({"proposer": None})
    vider()
    vues = {x["entree"][0]["contrat"]["role_id"]: x["images"][0]["repere"] for x in claude.appels()}
    assert vues["R14"] == f"Image {i['montre']}" and vues["R03"] == "Image S003@1:img1"


def test_alias_et_assertion_tiree_d_une_zone(dossier):
    """La seconde lecture cite son alias, le serveur retrouve la pièce. Une zone peut porter une assertion, sans texte et sans fausse alerte de concordance."""
    from backend.agents.contexte import Contexte
    from backend.agents.roles import role
    c = Contexte(role("R14"), {}, {}, [], {"K001": "S003"})
    assert c.reel({"citation": "K001@1:img1#zone=60/50/20/10"}) == {"citation": "S003@1:img1#zone=60/50/20/10"}
    f = dossier.op("M09.1", {"citation": "S003@1:img1#zone=60/50/20/10"})["code"]
    r = dossier.op("M09.2", {"propositions": [{"enonce": "Une barque bleue est dessinée à droite"}]}, f)
    assert r["sections"]["2"]["alertes"] == []
    dossier.op("M09.3", {"codages": [{"rang": 1, "nature": "observation"}]}, f)
    dossier.op("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "ferme"}]}, f)
    dossier.op("M09.5", {}, f)
    a = dossier.get("/objects/A001")["donnees"]
    assert a["extrait"] == "" and dossier.get("/citation", params={"ref": a["citation"]})["zone"]["x"] == 480.0


def test_accord_d_etude_ne_couvre_que_les_images_montrees(dossier, claude):  # noqa: F811
    """La photographie se regarde à une étape suivante : si l'étape accordée ne la montrait pas, elle demande son propre accord."""
    claude.jouer({"proposer": None})
    r = lancer(dossier, "/AUDIT_COMPLET", modules=["M05", "M25"], sources=["S001"], images=["S003"], fournisseur="claude_code", enchainer=True)
    a = dossier.get(f"/runs/{r['code']}/envoi")
    assert all(e["images"] == [] for e in a["envois"])
    accorder(dossier, r["code"], a, etude=True)
    vider()
    assert all(x["images"] == [] for x in claude.appels())
    b = dossier.get(f"/runs/{r['code']}/envoi")
    assert [len(e["images"]) for e in b["envois"]] == [1] and run(dossier, r["code"])["accord_requis"]
    accorder(dossier, r["code"], b, etude=True)
    vider()
    assert [x for x in claude.appels() if x["images"]]


def test_anthropic_recoit_les_memes_octets(dossier, compte, monkeypatch):
    sortie = {}

    def repondre(corps, n):
        sortie.update(corps)
        c = contrat_de(corps)
        return 200, flux_anthropic([{"type": "text", "text": json.dumps({"schema_version": "1.0", "task_id": c["task_id"], "outcome": "blocked", "proposals": [], "unresolved": ["double"],
                                                                         "completed_operations": [], "pending_operations": [], "reconnaissance": None})}])
    with Double(repondre) as d:
        monkeypatch.setenv("CC_ANTHROPIC_API_KEY", "cle-fictive")
        monkeypatch.setenv("CC_ANTHROPIC_BASE_URL", d.adresse)
        admin = compte(admin=True)
        assert admin.http.put("/api/v1/fournisseurs/anthropic", json={"actif": True, "modele": "modele-essai"}).status_code == 200
        try:
            code, a = partir(dossier, fournisseur="anthropic")
            accorder(dossier, code, a)
            vider()
        finally:
            admin.http.put("/api/v1/fournisseurs/anthropic", json={"actif": False})
    blocs = sortie["messages"][0]["content"]
    assert blocs[2] == {"type": "text", "text": "Image S003@1:img1"} and blocs[3]["source"]["media_type"] == "image/png"
    assert base64.b64decode(blocs[3]["source"]["data"]) == octets(dossier, "S003")


def test_local_et_simule_refusent_une_image(monkeypatch):
    from backend.agents.fournisseurs import Definitive, ImageJointe, Requete
    from backend.agents.fournisseurs.local import Local
    from backend.agents.fournisseurs.simule import Simule
    q = Requete("", {}, {}, {}, [], 100, 1, (ImageJointe("S001@1:img1", b"x"),))
    for f in (Local({"adresse": "http://127.0.0.1:9/v1", "modele": "m"}), Simule({})):
        with pytest.raises(Definitive, match="ne lit pas les images"):
            f.ouvrir(q)
