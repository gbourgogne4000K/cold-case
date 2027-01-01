"""Mesures sur un dossier fictif de 1 245 pages. Base et fichiers temporaires, supprimés à la fin.

python -m scripts.performance [--pages 1245] [--repetitions 15]
Écrit docs/mesures.json et compare à la mesure précédente. La vérité de test reste ici : elle n'est jamais indexée.
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import platform
import random
import resource
import shutil
import statistics
import subprocess
import sys
import time
import uuid
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MOTS = "quai hall lampe porte registre gardien bateau sirène escalier couloir fenêtre valise carnet horloge pluie brouillard passage silhouette manteau wagon".split()


def pages(n: int, graine: int) -> tuple[bytes, list[dict]]:
    """PDF natif : récits, reprises signalées et horaires. Renvoie aussi la vérité (page, heure, reprise)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    g, b, vrai = random.Random(graine), io.BytesIO(), []
    c = canvas.Canvas(b, pagesize=A4, pageCompression=1)
    for p in range(1, n + 1):
        h, m = g.randrange(24), g.randrange(60)
        rep = g.randrange(1, p) if p > 20 and g.random() < 0.2 else None
        t = c.beginText(50, 800)
        t.textLine(f"Feuillet {p}. Le témoin W{g.randrange(40)} situe le passage à {h} h {m:02d}.")
        if rep:
            t.textLine(f"Selon le feuillet {rep}, dont ce texte reprend le récit.")
        for _ in range(38):
            t.textLine(" ".join(g.choices(MOTS, k=13)) + ".")
        t.textLine(f"Cote unique Z{p:05d}X.")
        c.drawText(t)
        c.showPage()
        vrai.append({"page": p, "heure": f"{h} h {m:02d}", "reprise": rep})
    c.save()
    return b.getvalue(), vrai


def resume(xs: list[float]) -> dict:
    ys = sorted(xs)
    return {"n": len(ys), "mediane_ms": round(statistics.median(ys) * 1000, 1), "p95_ms": round(ys[min(len(ys) - 1, int(len(ys) * 0.95))] * 1000, 1) if len(ys) >= 10 else None, "max_ms": round(ys[-1] * 1000, 1)}


def chrono(f, n: int) -> tuple[dict, object]:
    xs, r = [], None
    for i in range(n):
        t = time.perf_counter()
        r = f(i)
        xs.append(time.perf_counter() - t)
    return resume(xs), r


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--pages", type=int, default=1245)
    a.add_argument("--repetitions", type=int, default=15)
    a = a.parse_args()
    import psycopg
    sock, base = str(RACINE / "var" / "pgsock"), f"cc_perf_{uuid.uuid4().hex[:8]}"
    don = RACINE / "var" / "perf" / base
    os.environ.update(CC_DATABASE_URL=f"postgresql+psycopg://coldcase@/{base}?host={sock}", CC_DATA_DIR=str(don))
    subprocess.run([str(RACINE / "scripts" / "pg.sh"), "start"], check=True)
    with psycopg.connect(host=sock, user="coldcase", dbname="postgres", autocommit=True) as c:
        c.execute(f'CREATE DATABASE "{base}"')
    try:
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=RACINE, check=True, capture_output=True)
        m = mesurer(a.pages, a.repetitions, don)
    finally:
        from backend.storage.base import moteur
        moteur(os.environ["CC_DATABASE_URL"]).dispose()
        for _ in range(20):
            try:
                with psycopg.connect(host=sock, user="coldcase", dbname="postgres", autocommit=True) as c:
                    c.execute(f'DROP DATABASE IF EXISTS "{base}" WITH (FORCE)')
                break
            except psycopg.Error:
                time.sleep(0.5)
        shutil.rmtree(don, ignore_errors=True)
    f = RACINE / "docs" / "mesures.json"
    hist = json.loads(f.read_text()) if f.exists() else []
    if hist:
        av = hist[-1]["mesures"]
        for k, v in m["mesures"].items():
            x, y = av.get(k, {}).get("mediane_ms"), v.get("mediane_ms")
            if x and y and y > 1.5 * x and y - x > 20:
                print(f"À justifier : {k} passe de {x} à {y} ms.")
    f.write_text(json.dumps([*hist[-9:], m], ensure_ascii=False, indent=1) + "\n")
    print(json.dumps(m, ensure_ascii=False, indent=1))
    return 0


def mesurer(n: int, rep: int, don: Path) -> dict:
    from sqlalchemy import text
    from backend.analysis import contraintes, trajets
    from backend.documents.importer import Depot, importer
    from backend.documents.recherche import chercher
    from backend.domain.contexte import Ctx
    from backend.modules import cadre
    from backend.storage import depot
    from backend.storage.base import transaction
    from backend.storage.models import Case
    cadre.charger()
    r: dict = {}
    octets, vrai = pages(n, 7)
    with transaction() as db:
        cas = Case(code="PERF", pseudonyme="Mesure fictive", fictif=True, politiques={})
        db.add(cas)
        db.flush()
        cid = cas.id
    def ctx(db):
        return Ctx(db, db.get(Case, cid), None, "responsable")
    t = time.perf_counter()
    with transaction() as db:
        e = importer(ctx(db), io.BytesIO(octets), Depot(nom="dossier.pdf", droit="autorise"))
    d = time.perf_counter() - t
    r["import_pdf_natif"] = {"pages": n, "secondes": round(d, 2), "pages_par_seconde": round(n / d, 1), "octets": len(octets), "etat": e["etat"]}
    g = random.Random(11)
    cibles = [g.randrange(1, n + 1) for _ in range(rep)]
    bons = 0
    with transaction() as db:
        c = ctx(db)
        r["recherche_mot_rare"], _ = chrono(lambda i: chercher(c, f"Z{cibles[i]:05d}X"), rep)
        r["recherche_mot_frequent"], _ = chrono(lambda i: chercher(c, MOTS[i % len(MOTS)]), rep)
        r["retour_au_passage"], _ = chrono(lambda i: depot.citer(c, f"S001@1:p{cibles[i]}", f"Cote unique Z{cibles[i]:05d}X"), rep)
        for p in cibles:
            bons += vrai[p - 1]["heure"].replace(" ", "") in depot.citer(c, f"S001@1:p{p}").texte.replace(" ", "").replace("\u00a0", "")
    r["localisateurs_justes"] = {"numerateur": bons, "denominateur": len(cibles)}
    # Plusieurs milliers d'assertions, liées à leur page et à 20 familles.
    na = min(3000, 3 * n)
    t = time.perf_counter()
    with transaction() as db:
        c = ctx(db)
        for i in range(20):
            depot.creer(c, "G", {"description": f"Origine {i}", "origine": "S001", "membres": [], "justification": "fictive"}, deps=["S001"], journal=False)
        for i in range(na):
            p = i % n + 1
            depot.creer(c, "A", {"enonce": f"Énoncé {i}", "citation": f"S001@1:p{p}", "extrait": "x", "nature": "declaration", "famille": f"G{i % 20 + 1:02d}"}, deps=[f"S001@1:p{p}", f"G{i % 20 + 1:02d}"], journal=False)
    d = time.perf_counter() - t
    r["creation_assertions"] = {"nombre": na, "secondes": round(d, 2), "par_seconde": round(na / d, 1)}
    with transaction() as db:
        c = ctx(db)
        r["liste_assertions"], _ = chrono(lambda i: depot.lister(c, "A"), rep)
        r["objets_masques"], _ = chrono(lambda i: depot.objets_masques(c), rep)
    with transaction() as db:
        c = ctx(db)
        r["retrait_impacts_d_une_famille"], x = chrono(lambda i: depot.propager(c, objet_id=depot.objet(c, f"G{i + 1:02d}").objet.id, motif="mesure"), min(rep, 20))
        r["retrait_impacts_d_une_famille"]["elements_touches"] = len(x)
    f = {"depart": {"min": 0, "max": 60}, "duree": {"min": 300, "max": "libre"}, "arrivee": {"min": 400, "max": 500}}
    r["calcul_fenetre"], _ = chrono(lambda i: trajets.fenetre(f), 200)
    cs = [{"id": f"c{i}", "de": f"e{i}", "vers": f"e{i + 1}", "min": 60, "max": 600} for i in range(100)] + [contraintes.borne("o", "e0", 0, 0), contraintes.borne("f", "e100", 9000, 30000)]
    r["reseau_100_evenements"], x = chrono(lambda i: contraintes.resoudre(cs), 5)
    r["reseau_100_evenements"]["statut"] = x["statut"]
    with transaction() as db:
        taille = db.scalar(text("select pg_database_size(current_database())"))
    disque = sum(p.stat().st_size for p in don.rglob("*") if p.is_file())
    try:
        from scripts.mesure_travailleurs import comparer
        r["travailleurs"] = comparer()
    except ImportError:
        r["travailleurs"] = {"statut": "non mesuré"}
    mem = [x for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemTotal")][0].split()[1]
    return {"le": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "machine": {"processeur": platform.processor() or platform.machine(), "coeurs": os.cpu_count(), "memoire_go": round(int(mem) / 1048576, 1), "charge": os.getloadavg()[0], "python": platform.python_version()},
            "configuration": {"pages": n, "repetitions": rep, "fournisseur": "aucun"}, "mesures": r,
            "pic_memoire_mo": {"principal": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024), "lecture_isolee": round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024)},
            "disque_mo": {"base": round(taille / 1048576, 1), "originaux": round(disque / 1048576, 1)}, "non_mesure": ["inférence d'un modèle réel", "OCR à grande échelle"]}


if __name__ == "__main__":
    sys.exit(main())
