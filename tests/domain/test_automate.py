"""Compte utilisé par une IA : ce qu'il écrit est étiqueté partout, et ce qui engage une personne lui est refusé par le serveur."""
import io
import json
import re
import zipfile

import openpyxl
import pytest

from tests.conftest import MDP, Client, nouveau_compte
from tests.modules.outils import assertion, hypothese
from tests.modules.outils import test_t as test_vise
from tests.reports.test_reprise import archive, forger, restaurer

COMPTES = "/api/v1/utilisateurs"


def regler(adm: Client, login: str, statut=200, **champs):
    uid = next(u["id"] for u in adm.http.get(COMPTES).json() if u["login"] == login)
    r = adm.http.patch(f"{COMPTES}/{uid}", json=champs)
    assert r.status_code == statut, r.text
    return r.json().get("erreur") or r.json()


def creer_ia(adm: Client) -> Client:
    login = nouveau_compte()
    assert regler(adm, login, automate=True)["automate"] is True
    return Client(login)


@pytest.fixture
def ia(client, compte):
    """Compte d'IA, analyste du dossier de `client`."""
    c = creer_ia(compte(admin=True))
    client.envoyer("PUT", "/members", {"login": c.login, "role": "analyste"})
    c.case = client.case
    return c


def origines(c, code):
    return [r["origine"] for r in c.get(f"/objects/{code}/revisions")]


def etiquette(c, code):
    return c.get(f"/objects/{code}")["ia"]


def forcer_role(case: str, login: str, role: str) -> None:
    """Rôle écrit droit en base, comme le ferait une erreur ou une ancienne version."""
    from sqlalchemy import text

    from backend.storage.base import transaction
    with transaction() as db:
        db.execute(text("update case_members set role = :r where case_id = :c and user_id = (select id from users where login = :l)"), {"r": role, "c": case, "l": login})


# --- Réglage du compte -----------------------------------------------------------------------------

def test_reglage_par_l_administrateur(client, compte):
    adm = compte(admin=True)
    corps = {"login": "robot-essai", "mot_de_passe": MDP, "automate": True}
    assert compte().http.post(COMPTES, json={**corps, "login": "robot-refuse"}).status_code == 403
    r = adm.http.post(COMPTES, json=corps)
    assert r.status_code == 201 and r.json()["automate"] is True
    assert adm.http.post(COMPTES, json={**corps, "login": "robot-admin", "admin_technique": True}).status_code == 422
    liste = {u["login"]: u for u in adm.http.get(COMPTES).json()}
    assert liste["robot-essai"]["automate"] is True and liste[client.login]["automate"] is False and "robot-admin" not in liste
    regler(adm, adm.login, automate=True, statut=422)
    regler(compte(), "robot-essai", automate=False, statut=403)
    assert regler(adm, "robot-essai", automate=False)["automate"] is False
    assert regler(adm, "robot-essai", actif=False)["automate"] is False                      # un réglage ne touche pas l'autre


def test_role_de_personne_refuse(client, compte, ia):
    adm = compte(admin=True)
    for role in ("responsable", "relecteur"):
        r = client.envoyer("PUT", "/members", {"login": ia.login, "role": role}, statut=422)
        assert "IA" in r["erreur"]["message"] and role in r["erreur"]["message"]
    assert next(m for m in client.get("/members") if m["login"] == ia.login)["automate"] is True
    # Le refus nomme sa cause, et le dossier seulement à qui en est membre.
    code = client.get("")["code"]
    r = regler(adm, client.login, automate=True, statut=422)
    assert "responsable ou relecteur" in r["message"] and code not in json.dumps(r)
    client.envoyer("PUT", "/members", {"login": adm.login, "role": "consultation"})
    assert f"{code} (responsable)" in regler(adm, client.login, automate=True, statut=422)["message"]


def test_ne_devient_responsable_par_aucune_voie(client, ia, compte):
    client.importer("a.txt", "L01 : un")
    _, _, z = archive(client)
    avant = len(ia.http.get("/api/v1/cases").json())
    assert ia.http.post("/api/v1/cases", json={"pseudonyme": "x", "fictif": True}).status_code == 403
    assert ia.http.post("/api/v1/demonstration").status_code == 403
    restaurer(ia, z, 403)
    assert len(ia.http.get("/api/v1/cases").json()) == avant
    r = ia.http.post("/api/v1/evaluations/campagnes", json={"titre": "Essai", "lot": "pilote"})
    assert r.status_code == 403


def test_evaluation_jamais_comptee_comme_humaine(compte):
    from tests.evaluation.outils import Campagne
    adm = compte(admin=True)
    robot, humain = creer_ia(adm), compte()
    c = Campagne(compte, n_lecteurs=0, n_evaluateurs=0)
    for role, nature in (("evaluateur", "humain"), ("evaluateur", "simule"), ("lecteur", "humain")):
        c.r("PUT", "/participants", {"login": robot.login, "role": role, "nature": nature}, statut=422)
    c.r("PUT", "/participants", {"login": robot.login, "role": "lecteur", "nature": "simule"})
    c.r("PUT", "/participants", {"login": humain.login, "role": "evaluateur", "nature": "humain"})
    assert regler(adm, humain.login, automate=True, statut=422)["details"]["cause"] == "evaluation"
    assert regler(adm, c.resp.login, automate=True, statut=422)["details"]["cause"] == "evaluation"


# --- Droits réservés aux personnes -----------------------------------------------------------------

def routes_reservees():
    """Toutes les routes qui exigent un droit réservé, lues dans l'application : une route ajoutée plus tard entre seule dans ce test."""
    from backend.api import commun
    from backend.api.app import creer_app
    from backend.domain import droits
    from backend.modules import cadre
    gardes = {getattr(commun, n).__metadata__[0].dependency: n for n in ("Revue", "Decision", "Administration", "Export")}

    def appels(d):
        yield d.call
        for x in d.dependencies:
            yield from appels(x)
    res = []
    for r in _routes(creer_app()):
        if (nom := next((gardes[a] for a in appels(r.dependant) if a in gardes), None)):
            res += [(m, f"/api/v1{r.path}", nom) for m in r.methods]
    for d in cadre.OPERATIONS.values():
        if d.permission in droits.RESERVES_AUX_PERSONNES:
            m, k = d.id.split(".")
            res.append(("POST", f"/api/v1/cases/{{case}}/modules/{m}/operations/{k}", d.permission))
    return sorted(set(res))


def _routes(app):
    """Routes de tous les fichiers routes_*.py, tels que l'application les a pris."""
    from fastapi.routing import APIRoute
    for x in app.routes:
        for r in getattr(getattr(x, "original_router", None), "routes", ()):
            assert isinstance(r, APIRoute)
            yield r


@pytest.mark.parametrize("role", ["analyste", "responsable", "relecteur"])
def test_chaque_route_reservee_refuse_l_ia(client, ia, role):
    """Le corps est vide ou faux exprès : le droit se contrôle avant le contenu. Le rôle est aussi forcé en base."""
    client.importer("a.txt", "L01 : un")
    forcer_role(client.case, ia.login, role)
    rs = routes_reservees()
    chemins = {(m, p.split("{case}")[-1]) for m, p, _ in rs}
    for attendu in (("POST", "/objects/{code}/relecture"), ("POST", "/proposals/{proposal}/review"), ("POST", "/runs/{run}/accord"), ("POST", "/tests/{test}/freeze"), ("POST", "/tests/{test}/resultat"),
                    ("POST", "/holds/{hold}/release"), ("POST", "/sources/{source}/effacement"), ("POST", "/exports"), ("PUT", "/members"), ("PATCH", ""), ("POST", "/pistes/{code}/decision"),
                    ("POST", "/modules/M39/operations/4"), ("POST", "/modules/M50/operations/5"), ("POST", "/modules/M52/operations/3"), ("POST", "/modules/M52/operations/5"), ("POST", "/modules/M10/operations/5")):
        assert attendu in chemins, attendu
    assert len(rs) >= 30
    from backend.modules import cadre
    avant = client.get("/revisions")["total"]
    for m, p, droit in rs:
        corps = {}
        if (o := re.search(r"/modules/([MX]\d\d)/operations/(\d)$", p)):
            corps = {"donnees": MINIMAL[f"{o[1]}.{o[2]}"]}
            assert cadre.OPERATIONS[f"{o[1]}.{o[2]}"].entree.model_validate(corps["donnees"])
        url = re.sub(r"\{\w+\}", "S001", p.replace("{case}", client.case))
        r = ia.http.request(m, url, json=corps)
        # FastAPI réunit les erreurs de forme avec les dépendances : un refus de droit l'emporte toujours.
        assert r.status_code == 403, (m, p, droit, r.status_code, r.text[:200])
        assert "IA" in r.json()["erreur"]["message"], (m, p)
    assert client.get("/revisions")["total"] == avant


MINIMAL = {
    "M10.5": {"decision": "garder_ambigu", "justification": "essai de refus"}, "M39.4": {"resultat_deja_connu": False}, "M50.5": {"decision": "suspendre", "motif": "essai de refus"}, "M52.3": {}, "X07.3": {"decisions": [{"id": "c1", "decision": "indetermine", "motif": "essai de refus"}]}, "M52.5": {"decision": "refuser", "relue": True, "motif": "essai"},
}


def test_gestes_de_decision_reels_refuses(client, ia):
    """Sur de vrais éléments, et par les voies ordinaires de l'analyste."""
    c = client
    c.importer("a.txt", "L01 : La porte était fermée."), c.importer("b.txt", "L01 : réservé", reserver=True, non_lue=True)
    a = assertion(ia, "S001@1:L01", "La porte était fermée.")
    hypothese(c, "a"), hypothese(c, "b")
    t = test_vise(c)
    d = c.get(f"/objects/{a}")
    ia.post(f"/objects/{a}/revisions", {"donnees": d["donnees"], "rev_base": d["rev"], "etat": "approuvee", "motif": "je valide"}, statut=403)
    ia.post(f"/tests/{t}/freeze", {}, statut=403)
    c.post(f"/tests/{t}/freeze", {})
    ia.post(f"/tests/{t}/resultat", {"issue": "favorable", "retour": "vu au passage"}, statut=403)
    ia.post("/holds/R01/release", statut=403)
    ia.post(f"/objects/{a}/relecture", {"rev": d["rev"]}, statut=403)
    assert c.get(f"/objects/{a}")["etat"] == d["etat"] and c.get(f"/objects/{t}")["etat"] == "gele"


def test_taches_d_agent_lancees_par_l_ia(client, ia):
    """Elle peut lancer une lecture. Elle ne peut ni approuver ce qui en sort, ni accorder un envoi."""
    client.importer("a.txt", "L01 : un")
    p = ia.post("/plans", {"commande": "/LOT", "modules": ["M09"], "fournisseur": "simule"})
    assert p["droits"]["approuver_envoi"] is False and p["droits"]["revoir"] is False
    run = ia.post("/runs", {"commande": "/LOT", "modules": ["M09"], "fournisseur": "simule", "demarrer": False})["code"]
    ia.post(f"/runs/{run}/accord", {"empreinte": "0" * 64}, statut=403)
    ia.post("/proposals/P001/review", {"decision": "approuver"}, statut=403)


def test_recalcul_du_moteur_lance_par_l_ia(client, ia):
    """Le moteur écrit d'ordinaire « calcul ». Lancé par une IA, il ne masque pas qu'elle a agi."""
    from backend.domain.contexte import Ctx, ouvrir
    from backend.modules import cadre
    from backend.storage.base import transaction
    from backend.storage.models import User
    client.importer("a.txt", "L01 : Passage vu à 21 h 04.")
    f = client.op("M09.1", {"citation": "S001@1:L01"})["code"]
    with transaction() as db:
        u = db.query(User).filter(User.login == ia.login).one()
        ctx = ouvrir(db, client.case, u, "lancer", origine="agent")
        ctx.origine = "calcul"
        cadre.rejouer(ctx, f, "essai")
        for role, effectif in (("responsable", "analyste"), ("relecteur", "consultation"), ("service", "service")):
            assert Ctx(db, ctx.case, u, role).role == effectif
    assert origines(client, f) == ["humain", "ia"] and etiquette(client, f) == "non_relu"


# --- Étiquette -------------------------------------------------------------------------------------

def test_tout_ce_qu_ecrit_l_ia_est_etiquete(client, ia):
    """Le serveur décide d'après le compte : aucun champ de la requête ne change l'origine."""
    from sqlalchemy import select

    from backend.storage.base import transaction
    from backend.storage.models import Case, CaseMember, Objet, Revision, User
    c = client
    ia.importer("a.txt", "L01 : La porte était fermée.", titre="Note")
    a = assertion(ia, "S001@1:L01", "La porte était fermée.")
    f = ia.op("M09.1", {"citation": "S001@1:L01"})["code"]
    ia.op("M09.1", {"citation": "S001@1:L01"}, f)
    ia.post(f"/fiches/{f}/recalcul", {"motif": "essai"})
    ia.post("/operations/M34.1/sans-objet", {"motif": "pas de biologie"})
    d = ia.get(f"/objects/{a}")
    r = ia.post(f"/objects/{a}/revisions", {"donnees": d["donnees"], "rev_base": d["rev"], "motif": "précision", "origine": "humain"})
    assert r["origine"] == "ia" and r["ia"] == "non_relu"
    with transaction() as db:
        u = db.scalar(select(User.id).where(User.login == ia.login))
        rs = db.execute(select(Objet.categorie, Revision.origine).join(Objet, Objet.id == Revision.objet_id).where(Objet.case_id == c.case, Revision.auteur_id == u)).all()
        assert db.scalar(select(CaseMember.role).join(Case).where(Case.id == c.case, CaseMember.user_id == u)) == "analyste"
    assert {"MOD", "A", "J"} <= {x for x, _ in rs} and {o for _, o in rs} == {"ia"}
    # Partout où l'objet ou son auteur paraît.
    assert all(x["ia"] == "non_relu" for x in c.get(f"/objects/{a}/revisions"))
    assert c.get("/assertions")["elements"][0]["ia"] == "non_relu"
    assert {x["code"] for x in c.get("/vues/objets", params={"ia": "non_relu"})["elements"]} >= {a, f} and c.get("/vues/objets", params={"ia": "relu"})["total"] == 0
    assert all(x["ia"] == "non_relu" for x in c.get("/modules/M09")["fiches"]) and c.get(f"/fiches/{f}")["ia"] == "non_relu"
    js = c.get("/revisions")["decisions"]
    de = [j for j in js if j["auteur"].endswith("(IA)")]
    assert de and all(j["ia"] == "non_relu" and j["origine"] == "ia" for j in de) and all(j["ia"] is None for j in js if j not in de)
    assert next(o for o in c.get("/operations") if o["operation"] == "M34.1")["ia"] == "non_relu"
    assert c.get("/vues/tableau")["ia_non_relus"] == c.get("/vues/objets", params={"ia": "non_relu"})["total"]
    assert {n["id"]: n.get("ia") for n in c.get("/graph")["noeuds"]}[a] == "non_relu"
    assert c.get("/vues/pieces/S001/usages")["passages"][0]["usages"][0]["ia"] == "non_relu"
    assert all(x["ia"] == "non_relu" for x in c.get("/impacts", params={"ref": "S001"})["elements"])
    assert c.get("/sources/S001")["depot_ia"] is True
    c.importer("b.txt", "L01 : autre")
    assert c.get("/sources/S002")["depot_ia"] is False


def test_chronologie_hypotheses_et_couverture(client, ia):
    from backend.domain.contexte import Ctx
    from backend.storage import depot
    from backend.storage.base import transaction
    from backend.storage.models import Case, User
    client.importer("a.txt", "L01 : un")
    with transaction() as db:
        ctx = Ctx(db, db.get(Case, client.case), db.query(User).filter(User.login == ia.login).one(), "analyste")
        depot.creer(ctx, "E", {"libelle": "Porte", "origine": "2024-05-02T21:04:00+02:00", "min_s": "0", "max_s": "60"}, titre="Porte")
        depot.creer(ctx, "H", {"question": "Qui ?", "proposition": "personne"}, titre="H", etat="fragilisee")
    assert client.get("/timeline")["evenements"][0]["ia"] == "non_relu"
    assert client.get("/vues/tableau")["hypotheses"]["fragiles"][0]["ia"] == "non_relu" and client.get("/hypotheses")["elements"][0]["ia"] == "non_relu"
    ia.post("/coverage", {"source": "S001", "unite": "ligne", "etat": "examine", "debut": 1, "fin": 1})
    b = client.get("/coverage")["pieces"][0]["bilans"][0]
    assert next(x for x in b["controles"] if x["etat"] == "examine")["operateur"].endswith("(IA)")


def test_non_relu_ne_tombe_qu_avec_une_relecture(client, ia, compte):
    c = client
    c.importer("a.txt", "L01 : La porte était fermée.")
    a = assertion(ia, "S001@1:L01", "La porte était fermée.")
    f = ia.op("M09.1", {"citation": "S001@1:L01"})["code"]
    n = c.get(f"/fiches/{f}")["rev"]
    # Ni un recalcul, ni la suite du travail sur la fiche ne valent relecture.
    c.post(f"/fiches/{f}/recalcul", {"motif": "essai"})
    c.op("M09.2", {"propositions": [{"enonce": "La porte était fermée."}]}, f)
    assert origines(c, f) == ["ia", "humain", "humain"] and etiquette(c, f) == "non_relu"
    c.post(f"/objects/{f}/relecture", {"rev": n}, statut=409)                       # lu avant le dernier changement
    analyste = compte()
    c.envoyer("PUT", "/members", {"login": analyste.login, "role": "analyste"})
    analyste.case = c.case
    analyste.post(f"/objects/{f}/relecture", {"rev": n + 2}, statut=403)
    assert c.post(f"/objects/{f}/relecture", {"rev": n + 2})["ia"] == "relu"
    c.post(f"/objects/{f}/relecture", {"rev": n + 2}, statut=422)                   # rien à relire deux fois
    c.post(f"/objects/{c.get('/revisions')['decisions'][-1]['code']}/relecture", {"rev": 1}, statut=422)
    # L'IA y revient : tout est à relire de nouveau.
    ia.op("M09.3", {"codages": [{"rang": 1, "nature": "observation"}]}, f)
    assert etiquette(c, f) == "non_relu" and c.get(f"/objects/{f}", params={"rev": n + 2})["ia"] == "relu"
    # Une révision directe faite par une personne, sur la version courante, vaut relecture.
    d = c.get(f"/objects/{a}")
    assert d["ia"] == "non_relu"
    r = analyste.post(f"/objects/{a}/revisions", {"donnees": {**d["donnees"], "reserve": "de nuit"}, "rev_base": d["rev"], "motif": "nuance"})
    assert r["ia"] == "relu" and r["origine"] == "humain"
    # Un élément écrit par une personne n'a jamais d'étiquette.
    h = hypothese(c, "Ouverte par une personne")
    assert etiquette(c, h) is None
    c.post(f"/objects/{h}/relecture", {"rev": 1}, statut=422)


def test_sans_objet_repris_par_une_personne(client, ia):
    def lu():
        return next(o for o in client.get("/operations") if o["operation"] == "M34.1")
    assert lu()["ia"] is None
    ia.post("/operations/M34.1/sans-objet", {"motif": "pas de biologie"})
    assert lu()["ia"] == "non_relu"
    client.post("/operations/M34.1/sans-objet", {"motif": "confirmé, aucune analyse"})
    assert lu()["ia"] is None


def test_l_etiquette_reste_si_le_compte_change_de_main(client, ia, compte):
    client.importer("a.txt", "L01 : porte close")
    a = assertion(ia, "S001@1:L01", "porte close")
    regler(compte(admin=True), ia.login, automate=False)
    assert etiquette(client, a) == "non_relu" and any(j["auteur"].endswith("(IA)") for j in client.get("/revisions")["decisions"])
    b = assertion(ia, "S001@1:L01", "porte close")
    assert etiquette(client, b) is None


def test_l_ia_ne_declare_pas_une_relecture_humaine(client, ia):
    ia.importer("a.txt", "L01 : un")
    f = ia.op("M49.1", {"source": "S001"})["code"]
    ia.op("M49.2", {}, f), ia.op("M49.3", {}, f)
    corps = {"nature": "decouverte", "conclusion": "Première pièce reçue", "valide_par_humain": True}
    r = ia.op("M49.5", corps, f, statut=403)
    assert "relecture" in r["erreur"]["message"]
    assert ia.op("M49.5", {**corps, "valide_par_humain": False}, f)["etat_operation"] == "partielle"
    assert client.op("M49.5", corps, f)["etat_operation"] == "realisee"


# --- Exports et reprise ----------------------------------------------------------------------------

def _fichier(c, genre, **k):
    code = c.post("/exports", {"genre": genre, **k})["code"]
    return c.http.get(c.url(f"/exports/{code}/fichier")).content


def test_exports_et_restauration(client, ia, compte):
    c = client
    ia.importer("a.txt", "L01 : La porte était fermée.")
    a, humaine = assertion(ia, "S001@1:L01", "La porte était fermée."), assertion(c, "S001@1:L01", "porte fermée")
    relue = assertion(ia, "S001@1:L01", "La porte")
    c.post(f"/objects/{relue}/relecture", {"rev": c.get(f"/objects/{relue}")["rev"]})
    ia.post("/operations/M34.1/sans-objet", {"motif": "pas de biologie"})
    j = json.loads(_fichier(c, "json"))
    assert {o["code"]: o["ia"] for o in j["objets"] if o["categorie"] == "A"} == {a: "non_relu", humaine: None, relue: "relu"}
    assert next(o for o in j["operations"] if o["operation"] == "M34.1")["ia"] == "non_relu"
    z = zipfile.ZipFile(io.BytesIO(_fichier(c, "tables")))
    lignes = z.read("Assertions.csv").decode("utf-8-sig").splitlines()
    assert lignes[0].endswith(";Origine") and [x.rsplit(";", 1)[1] for x in lignes[1:]] == ["IA, non relu", "", "IA, relu"]
    assert "(IA)" in z.read("Journal.csv").decode("utf-8-sig")
    w = openpyxl.load_workbook(io.BytesIO(_fichier(c, "registre")))["Assertions"]
    assert w["K7"].value == "Origine" and [w[f"K{i}"].value for i in (8, 9, 10)] == ["IA, non relu", None, "IA, relu"]
    # Le registre repris ailleurs garde la mention. La relecture, elle, ne s'y vérifie pas.
    n = compte()
    n.dossier()
    n.importer("a.txt", "L01 : La porte était fermée.")
    r = n.http.post(n.url("/registre/apercu"), files={"fichier": ("Assertions.csv", z.read("Assertions.csv"))})
    assert r.status_code == 201 and r.json()["nombres"]["valide"] == 3, r.text
    n.post(f"/registre/{r.json()['lot']}/integrer")
    assert [etiquette(n, x) for x in (a, humaine, relue)] == ["non_relu", None, "non_relu"]
    # Archive.
    _, _, arc = archive(c)
    c.case, origine = restaurer(c, arc)["dossier"], c.case
    assert [etiquette(c, x) for x in (a, humaine, relue)] == ["non_relu", None, "non_relu"]
    assert c.get(f"/objects/{a}/revisions")[0]["ia"] == "non_relu"
    assert any(x["ia"] == "non_relu" for x in c.get("/revisions")["decisions"]) and next(o for o in c.get("/operations") if o["operation"] == "M34.1")["ia"] == "non_relu"
    assert c.get("/sources/S001")["depot_ia"] is True
    c.case = origine


def test_archive_ancienne_n_invente_pas_l_etiquette(client):
    client.importer("a.txt", "L01 : porte close")
    a = assertion(client, "S001@1:L01", "porte close")
    _, _, z = archive(client)
    client.case = restaurer(client, forger(z, manifeste=lambda m: {**m, "schema": "0003"}))["dossier"]
    assert etiquette(client, a) is None and client.get("/vues/tableau")["ia_non_relus"] == 0 and client.get("/sources/S001")["depot_ia"] is False


def test_rapport_et_synthese(client, ia):
    from backend.domain.contexte import Ctx
    from backend.storage import depot
    from backend.storage.base import transaction
    from backend.storage.models import Case, User
    with transaction() as db:
        ctx = Ctx(db, db.get(Case, client.case), db.query(User).filter(User.login == ia.login).one(), "analyste")
        depot.creer(ctx, "H", {"question": "Qui ?", "proposition": "personne"}, titre="H", etat="ouverte")
    hypothese(client, "une personne")
    t = _fichier(client, "rapport", format="md").decode()
    assert "H01 [IA, non relu] (" in t and "H02 (" in t


def test_effacement_ne_retire_pas_l_etiquette(client, ia):
    """Effacer une pièce peut supprimer la révision de l'IA. Ce qui en reste garde la mention."""
    client.importer("a.txt", "L01 : un"), client.importer("b.txt", "L01 : deux")
    f = ia.op("M09.1", {"citation": "S001@1:L01"})["code"]
    client.op("M09.1", {"citation": "S002@1:L01"}, f)
    assert origines(client, f) == ["ia", "humain"]
    client.post("/sources/S001/retrait", {"motif": "droit retiré"})
    client.post("/sources/S001/effacement", {"confirmation": "S001", "motif": "droit retiré"})
    assert etiquette(client, f) == "non_relu"

