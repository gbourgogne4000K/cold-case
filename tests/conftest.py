"""Chaque processus de test a sa base PostgreSQL réelle, créée par les migrations, et son dossier de données."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

import psycopg
import pytest

RACINE = Path(__file__).resolve().parent.parent
SOCK = os.environ.get("CC_PG_SOCKET", str(RACINE / "var" / "pgsock"))
UID = f"{os.environ.get('PYTEST_XDIST_WORKER', 'seul')}_{os.getpid()}"
BASE = f"cc_test_{UID}"
DONNEES = RACINE / "var" / "tests" / UID
os.environ["CC_DATABASE_URL"] = f"postgresql+psycopg://coldcase@/{BASE}?host={SOCK}"
os.environ["CC_DATA_DIR"] = str(DONNEES)
MDP = "essai-fictif-12"


def _sql(requete: str) -> None:
    with psycopg.connect(host=SOCK, user="coldcase", dbname="postgres", autocommit=True) as c:
        c.execute(requete)


@pytest.fixture(scope="session", autouse=True)
def base_de_test():
    subprocess.run([str(RACINE / "scripts" / "pg.sh"), "start"], check=True)
    _sql(f'CREATE DATABASE "{BASE}"')
    DONNEES.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=RACINE, check=True, capture_output=True)
    yield
    _relire_apres_redemarrage()
    from backend.storage.base import moteur
    moteur(os.environ["CC_DATABASE_URL"]).dispose()
    for essai in range(20):  # la maintenance automatique de PostgreSQL peut occuper la base un instant
        try:
            _sql(f'DROP DATABASE IF EXISTS "{BASE}" WITH (FORCE)')
            break
        except (psycopg.errors.InsufficientPrivilege, psycopg.errors.ObjectInUse):
            if essai == 19:
                raise
            time.sleep(0.5)
    shutil.rmtree(DONNEES, ignore_errors=True)


def _relire_apres_redemarrage() -> None:
    """Un processus neuf relit toutes les fiches produites par cette série : c'est la preuve de persistance par module."""
    import json

    from scripts.conformite import empreinte_code
    r = subprocess.run([sys.executable, "-m", "scripts.relire_fiches"], cwd=RACINE, env=os.environ, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"Relecture après redémarrage impossible : {r.stderr[-800:]}")
    d = RACINE / "var" / "preuves" / "redemarrage"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{UID}.json").write_text(json.dumps({"code": empreinte_code(), "modules": json.loads(r.stdout)}))


class Client:
    """Client HTTP d'un utilisateur, avec jeton CSRF. Les appels passent par la vraie application."""

    def __init__(self, login: str):
        from fastapi.testclient import TestClient
        from backend.api.app import creer_app
        self.http = TestClient(creer_app(), base_url="http://127.0.0.1")
        r = self.http.post("/api/v1/session", json={"login": login, "mot_de_passe": MDP})
        assert r.status_code == 200, r.text
        self.login = login
        self.http.headers["x-csrf-token"] = r.json()["csrf"]
        self.case = None

    def url(self, chemin: str) -> str:
        return f"/api/v1/cases/{self.case}{chemin}"

    def get(self, chemin: str, statut: int = 200, **kw):
        r = self.http.get(self.url(chemin), **kw)
        assert r.status_code == statut, r.text
        return r.json()

    def envoyer(self, methode: str, chemin: str, corps=None, statut=(200, 201), cle: str | None = None, **kw):
        r = self.http.request(methode, self.url(chemin), json=corps, headers={"Idempotency-Key": cle} if cle else {}, **kw)
        assert r.status_code in ((statut,) if isinstance(statut, int) else statut), r.text
        return r.json()

    def post(self, chemin: str, corps=None, **kw):
        return self.envoyer("POST", chemin, corps if corps is not None else {}, **kw)

    def dossier(self, **kw) -> str:
        r = self.http.post("/api/v1/cases", json={"pseudonyme": "Dossier d'essai", "fictif": True, "fuseau": "Europe/Paris", **kw})
        assert r.status_code == 201, r.text
        self.case = r.json()["id"]
        return self.case

    def importer(self, nom: str, contenu: bytes | str, statut: int = 201, cle: str | None = None, **infos):
        import json
        if isinstance(contenu, str):
            contenu = contenu.encode()
        r = self.http.post(self.url("/imports"), files={"fichier": (nom, contenu)}, data={"infos": json.dumps(infos)},
                           headers={"Idempotency-Key": cle} if cle else {})
        assert r.status_code == statut, r.text
        return r.json()

    def op(self, op_id: str, donnees: dict, fiche: str | None = None, statut=200, **kw):
        """Exécute Mnn.k par sa route HTTP. `fiche` continue une fiche existante."""
        m, k = op_id.split(".")
        return self.post(f"/modules/{m}/operations/{k}", {"donnees": donnees, "artefact": fiche, **kw}, statut=statut)


def nouveau_compte(admin: bool = False) -> str:
    from backend.domain.comptes import creer_utilisateur
    from backend.storage.base import transaction
    login = f"u{uuid.uuid4().hex[:10]}"
    with transaction() as db:
        creer_utilisateur(db, login, f"Essai {login[:5]}", MDP, admin=admin)
    return login


@pytest.fixture
def compte():
    """Fabrique de clients : compte() crée un utilisateur et le connecte."""
    return lambda admin=False: Client(nouveau_compte(admin))


@pytest.fixture
def client(compte):
    """Responsable d'un dossier fictif vide."""
    c = compte()
    c.dossier()
    return c


@pytest.fixture
def brumes(client):
    """Dossier des Brumes avec le seul lot initial. S006 reste hors du dossier."""
    for p in sorted((RACINE / "fixtures" / "brumes" / "lot-01").glob("*.txt")):
        client.importer(p.name, p.read_bytes(), titre=p.stem, droit="autorise")
    return client


# --- Enregistreur de preuves : relie chaque test aux exigences qu'il déclare couvrir ----------------

PREUVES = RACINE / "var" / "preuves"
MARQUES = ("couvre", "limite", "recette", "transversal")
_resultats: dict = {}


def pytest_runtest_setup(item):
    for m in MARQUES:
        for marque in item.iter_markers(m):
            for a in marque.args:
                item.user_properties.append((m, a))


def pytest_runtest_logreport(report):
    if report.when == "call" or report.outcome != "passed":
        r = _resultats.setdefault(report.nodeid, {"issue": "passed", "duree": 0, "marques": {}})
        if report.outcome != "passed":
            r["issue"] = report.outcome
        r["duree"] += report.duration
        for k, v in report.user_properties:
            if k in MARQUES and v not in r["marques"].setdefault(k, []):
                r["marques"][k].append(v)


def pytest_sessionfinish(session):
    if hasattr(session.config, "workerinput") or not _resultats:
        return
    import datetime as dt
    import json
    from scripts.conformite import empreinte_code
    PREUVES.mkdir(parents=True, exist_ok=True)
    import fcntl
    f = PREUVES / "tests.json"
    verrou = open(PREUVES / ".verrou", "w")
    fcntl.flock(verrou, fcntl.LOCK_EX)  # plusieurs séries de tests peuvent finir ensemble
    anciens = json.loads(f.read_text()) if f.exists() else {}
    le, code = dt.datetime.now().astimezone().isoformat(timespec="seconds"), empreinte_code()
    anciens.update({k: {**v, "le": le, "code": code} for k, v in _resultats.items()})
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(anciens, ensure_ascii=False, indent=1))
    tmp.replace(f)
    verrou.close()
