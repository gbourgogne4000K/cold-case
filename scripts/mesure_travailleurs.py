"""Gain entre un et deux travailleurs, avec le fournisseur simulé et un retard fixe qui imite l'attente d'un modèle.

Appelé par scripts/performance.py sur sa base temporaire. Mesure l'ordonnanceur, pas la qualité ni la vitesse d'une IA.
"""
from __future__ import annotations

import threading
import time

RETARD = 1.0
DOSSIERS = 3


def comparer() -> dict:
    from fastapi.testclient import TestClient

    from backend.agents.fournisseurs import simule
    from backend.api.app import creer_app
    from backend.domain.comptes import creer_utilisateur
    from backend.jobs.reglages import Reglages
    from backend.jobs.travailleur import Travailleur
    from backend.storage.base import transaction
    with transaction() as db:
        creer_utilisateur(db, "mesure", "Mesure", "mesure-fictive-12")
    c = TestClient(creer_app(), base_url="http://127.0.0.1")
    c.headers["x-csrf-token"] = c.post("/api/v1/session", json={"login": "mesure", "mot_de_passe": "mesure-fictive-12"}).json()["csrf"]
    regl, res = Reglages(bail_s=60, pause_s=0.01, recul_s=0, recul_max_s=0), {}
    attente = lambda _: time.sleep(RETARD)  # noqa: E731
    simule.OBSERVATEURS.append(attente)
    try:
        for n in (1, 2):
            suivis = []
            for k in range(DOSSIERS):
                cid = c.post("/api/v1/cases", json={"pseudonyme": "Mesure", "fictif": True}).json()["id"]
                u = f"/api/v1/cases/{cid}"
                for i in range(4):
                    c.post(f"{u}/imports", files={"fichier": (f"p{i}.txt", f"L01 — Récit {k}{i} : la lampe est allumée à {i + 8} h.".encode())}, data={"infos": '{"droit": "autorise"}'})
                r = c.post(f"{u}/runs", json={"commande": "/LOT", "fournisseur": "simule"})
                r.raise_for_status()
                suivis.append(f"{u}/runs/{r.json()['code']}")
            t, arret = time.perf_counter(), time.time() + 60
            while time.time() < arret:
                ts = [threading.Thread(target=Travailleur(f"m{n}{i}", regl).vider) for i in range(n)]
                [x.start() for x in ts]
                [x.join() for x in ts]
                ds = [c.get(x).json() for x in suivis]
                if all(d["etat"] not in ("planifie", "actif") for d in ds):
                    break
            dt = time.perf_counter() - t
            res[n] = {"secondes": round(dt, 2), "taches": sum(len(d["liste"]) for d in ds), "etats": sorted({d["etat"] for d in ds})}
    finally:
        simule.OBSERVATEURS.remove(attente)
    return {"fournisseur": "simulé", "retard_impose_s": RETARD, "un": res[1], "deux": res[2], "gain": round(res[1]["secondes"] / res[2]["secondes"], 2)}
