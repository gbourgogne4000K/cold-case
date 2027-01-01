"""Commandes d'exploitation. « python -m backend.cli <commande> ».

serveur          démarre la base privée, les migrations, les travailleurs et l'application
demo             crée le dossier de démonstration avec le seul lot initial (pièce complémentaire réservée)
sauvegarder      base et fichiers dans une archive horodatée, avec manifeste
verifier <arch>  restaure dans une base et un dossier vides, compare, puis supprime la copie
capacites        ce que cette installation sait faire
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import uuid
from pathlib import Path

from backend.config import RACINE, config

PG = RACINE / "scripts" / "pg.sh"


def _pg_local() -> bool:
    return not os.environ.get("CC_DATABASE_URL")


def _bin(nom: str) -> str:
    ds = sorted(Path("/usr/lib/postgresql").glob("*/bin"), key=lambda p: int(p.parent.name) if p.parent.name.isdigit() else 0)
    return str(ds[-1] / nom) if ds else nom


def _libpq(url: str | None = None) -> str:
    from sqlalchemy.engine import make_url
    return make_url(url or config().url_base).set(drivername="postgresql").render_as_string(hide_password=False)


def preparer_base() -> None:
    if _pg_local():
        subprocess.run([str(PG), "init"], check=True)
        subprocess.run([str(PG), "start"], check=True)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=RACINE, check=True, stdout=subprocess.DEVNULL)


def serveur(_) -> int:
    preparer_base()
    from backend.storage import fichiers
    fichiers.purger_attente()
    procs = [subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.api.app:creer_app", "--factory", "--host", config().hote, "--port", str(config().port), "--no-access-log", "--no-server-header"], cwd=RACINE)]
    import importlib.util
    if importlib.util.find_spec("backend.jobs.travailleur"):
        procs.append(subprocess.Popen([sys.executable, "-m", "backend.jobs.travailleur"], cwd=RACINE))
    print(f"Cold Case : http://{config().hote}:{config().port}", flush=True)

    def fin(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, fin)
    try:
        while all(p.poll() is None for p in procs):
            time.sleep(0.5)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(15)
            except subprocess.TimeoutExpired:
                p.kill()


def demo(a) -> int:
    """Charge le seul lot initial par les mêmes services que l'interface. La pièce du second lot est déposée sous réserve, sans lecture."""
    preparer_base()
    from sqlalchemy import select
    from backend.documents.importer import Depot, importer
    from backend.domain.contexte import Ctx
    from backend.storage.base import transaction
    from backend.storage.models import Case, CaseMember, User
    base = RACINE / "fixtures" / a.jeu
    lots = sorted(p for p in base.iterdir() if p.is_dir())
    with transaction() as db:
        u = db.scalar(select(User).where(User.login == a.compte)) if a.compte else db.scalar(select(User).where(User.admin_technique, User.actif).order_by(User.cree_le))
        if u is None:
            print("Créez d'abord votre compte dans l'interface.", file=sys.stderr)
            return 1
        if u.automate:
            print("Ce compte est utilisé par une IA : il ne peut pas être responsable d'un dossier.", file=sys.stderr)
            return 1
        code = f"DEMO-{a.jeu.upper()}-{uuid.uuid4().hex[:4]}"
        c = Case(code=code, pseudonyme=f"Démonstration fictive : {a.jeu}", question=a.question, fictif=True, langue="fr", fuseau="Europe/Paris", cree_par=u.id, politiques={})
        db.add(c)
        db.flush()
        db.add(CaseMember(case_id=c.id, user_id=u.id, role="responsable"))
        db.flush()
        ctx = Ctx(db, c, u, "responsable")
        for i, lot in enumerate(lots):
            for p in sorted(lot.iterdir()):
                with p.open("rb") as f:
                    r = importer(ctx, f, Depot(nom=p.name if i == 0 else "piece-reservee", titre=p.stem if i == 0 else "Pièce réservée", droit="autorise", reserver=i > 0, non_lue=i > 0, cle=f"demo-{lot.name}-{p.name}"))
                print(f"  {r['source']} {r['etat']}")
    print(f"Dossier {code} créé. Il est fictif et isolé des autres.")
    return 0


def _empreinte(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def sauvegarder(a) -> int:
    d = Path(a.dossier or RACINE / "var" / "sauvegardes")
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    nom = f"coldcase-{dt.datetime.now():%Y%m%d-%H%M%S}"
    t = d / f".{nom}"
    t.mkdir(mode=0o700)
    try:
        # Sessions et secrets d'accès exclus : les comptes devront choisir un nouveau mot de passe si l'archive change de machine.
        subprocess.run([_bin("pg_dump"), "-Fc", "--no-owner", "--exclude-table-data=sessions", "-f", str(t / "base.dump"), _libpq()], check=True)
        donnees = config().donnees
        fs = [p for p in sorted(donnees.rglob("*")) if p.is_file() and "attente" not in p.parts] if donnees.exists() else []
        man = {"format": "coldcase-installation/1", "cree_le": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "base": {"taille": (t / "base.dump").stat().st_size, "sha256": _empreinte(t / "base.dump")},
               "fichiers": [{"nom": str(p.relative_to(donnees)), "taille": p.stat().st_size, "sha256": _empreinte(p)} for p in fs]}
        (t / "manifeste.json").write_text(json.dumps(man, indent=1))
        prov = d / f".{nom}.tar"
        with tarfile.open(prov, "w") as z:
            z.add(t / "manifeste.json", "manifeste.json")
            z.add(t / "base.dump", "base.dump")
            for p in fs:
                z.add(p, f"donnees/{p.relative_to(donnees)}")
        prov.chmod(0o600)
        prov.replace(d / f"{nom}.tar")
    finally:
        shutil.rmtree(t, ignore_errors=True)
    print(d / f"{nom}.tar")
    return 0


def verifier(a) -> int:
    """Restauration à blanc : base neuve, dossier neuf, comparaison, puis nettoyage de cette seule copie."""
    import psycopg
    from sqlalchemy.engine import make_url
    t = RACINE / "var" / f"restauration-{uuid.uuid4().hex[:8]}"
    t.mkdir(parents=True, mode=0o700)
    url, base = make_url(config().url_base), f"cc_restauration_{uuid.uuid4().hex[:8]}"
    admin = _libpq(url.set(database="postgres").render_as_string(hide_password=False))
    pbs: list[str] = []
    try:
        with tarfile.open(a.archive) as z:
            z.extractall(t, filter="data")
        man = json.loads((t / "manifeste.json").read_text())
        if not (t / "base.dump").is_file() or _empreinte(t / "base.dump") != man["base"]["sha256"]:
            print("ÉCHEC : sauvegarde de la base absente ou altérée.")
            return 1
        for f in man["fichiers"]:
            p = t / "donnees" / f["nom"]
            if not p.is_file():
                pbs.append(f"fichier absent : {f['nom']}")
            elif _empreinte(p) != f["sha256"]:
                pbs.append(f"fichier altéré : {f['nom']}")
        with psycopg.connect(admin, autocommit=True) as c:
            c.execute(f'CREATE DATABASE "{base}"')
        cible = url.set(database=base).render_as_string(hide_password=False)
        subprocess.run([_bin("pg_restore"), "--no-owner", "--exit-on-error", "-d", _libpq(cible), str(t / "base.dump")], check=True)
        os.environ.update(CC_DATABASE_URL=cible, CC_DATA_DIR=str(t / "donnees"))
        from sqlalchemy import select
        from backend.domain.contexte import Ctx
        from backend.reports.sauvegarde import verifier_citations, verifier_stockage
        from backend.storage.base import moteur, transaction
        from backend.storage.models import Case
        with transaction() as db:
            for c in db.scalars(select(Case).order_by(Case.code)):
                r = verifier_citations(Ctx(db, c, None, "responsable"), tout=True)
                print(f"  {c.code} : {r['citations_conformes']} citations conformes")
                pbs += [f"{c.code}, citation infidèle : {x}" for x in r["citations_infideles"]]
            n, anomalies = verifier_stockage(db)
            print(f"  {n} fichier(s) désigné(s) par la base, dont {n - len(anomalies)} présents et intacts")
            pbs += anomalies
        moteur(cible).dispose()
    finally:
        shutil.rmtree(t, ignore_errors=True)
        for _ in range(20):
            try:
                with psycopg.connect(admin, autocommit=True) as c:
                    c.execute(f'DROP DATABASE IF EXISTS "{base}" WITH (FORCE)')
                break
            except (psycopg.errors.InsufficientPrivilege, psycopg.errors.ObjectInUse):
                time.sleep(0.5)
    for p in pbs:
        print(" -", p)
    print("Restauration vérifiée." if not pbs else "RESTAURATION INCOMPLÈTE.")
    return 1 if pbs else 0


def capacites(_) -> int:
    import importlib.util
    langues = []
    if t := shutil.which("tesseract"):
        langues = subprocess.run([t, "--list-langs"], capture_output=True, text=True).stdout.split("\n")[1:]
    print(json.dumps({"postgresql": shutil.which(_bin("postgres")) is not None, "ocr": [x for x in langues if x and x != "osd"], "media": importlib.util.find_spec("av") is not None,
                      "interface_construite": (config().dossier_web / "index.html").is_file(), "modeles": "voir l'écran Administration"}, ensure_ascii=False, indent=1))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="backend.cli", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(required=True)
    s.add_parser("serveur").set_defaults(f=serveur)
    d = s.add_parser("demo")
    d.add_argument("--jeu", default="brumes")
    d.add_argument("--compte")
    d.add_argument("--question", default="La silhouette filmée à la passerelle peut-elle être R après son passage au hall ?")
    d.set_defaults(f=demo)
    b = s.add_parser("sauvegarder")
    b.add_argument("--dossier")
    b.set_defaults(f=sauvegarder)
    v = s.add_parser("verifier")
    v.add_argument("archive")
    v.set_defaults(f=verifier)
    s.add_parser("capacites").set_defaults(f=capacites)
    a = p.parse_args()
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
