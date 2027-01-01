"""Montage des tests d'agents : vrais travailleurs sur la vraie base, lancés en fils, observés par barrière."""
from __future__ import annotations

import json
import threading
import uuid

import pytest
from sqlalchemy import text

from backend.agents.fournisseurs import simule
from backend.jobs.reglages import Reglages
from backend.jobs.travailleur import Travailleur
from backend.storage.base import transaction
from backend.storage.models import Tache

VITE = Reglages(bail_s=30, pause_s=0.01, recul_s=0, recul_max_s=0)
ATTENTE = 20   # garde-fou : une barrière jamais franchie fait échouer le test, elle ne le rend pas lent


@pytest.fixture(autouse=True)
def file_vide(base_de_test):
    """La base sert à tous les tests d'un processus : aucune tâche d'un test précédent ne doit rester à prendre."""
    with transaction() as db:
        db.execute(text("update taches set etat = 'annule' where etat in ('planifie','pret','actif','nouvelle_tentative','pause')"))


def lancer(c, commande="/LOT", statut=201, **o):
    return c.post("/runs", {"commande": commande, "fournisseur": "simule", **o}, statut=statut)


def vider(nom="essai", reglages=VITE) -> list[str]:
    return Travailleur(nom, reglages).vider()


def run(c, code):
    return c.get(f"/runs/{code}")


def taches(c, code) -> dict:
    return {t["code"]: t for t in run(c, code)["liste"]}


def par_role(c, code) -> dict:
    return {t["role"] or t["genre"]: t for t in run(c, code)["liste"]}


def modifier_tache(c, code_run, code_tache, **champs):
    """Réglage direct d'une ligne, pour les montages que l'API n'a pas à permettre."""
    from sqlalchemy import select

    from backend.storage.models import Execution
    with transaction() as db:
        t = db.scalar(select(Tache).join(Execution, Execution.id == Tache.run_id).where(Tache.case_id == uuid.UUID(c.case), Execution.code == code_run, Tache.code == code_tache))
        for k, v in champs.items():
            setattr(t, k, v)


class Observateur:
    """Branché sur le fournisseur simulé : garde les requêtes finales et peut retenir les appels."""

    def __init__(self, avant=None):
        self.requetes, self.avant, self._v = [], avant, threading.Lock()

    def __call__(self, r):
        with self._v:
            self.requetes.append({"consignes": r.consignes, "contrat": r.contrat, "donnees": r.donnees})
        if self.avant:
            self.avant(r)

    def texte(self, role=None) -> str:
        return json.dumps([q for q in self.requetes if role is None or q["contrat"]["role_id"] == role], ensure_ascii=False)

    def __enter__(self):
        simule.OBSERVATEURS.append(self)
        return self

    def __exit__(self, *_):
        simule.OBSERVATEURS.remove(self)


class Equipe:
    """Des travailleurs en fils qui bouclent jusqu'à l'arrêt. Une erreur d'un fil fait échouer le test."""

    def __init__(self, n: int, reglages=VITE):
        self.arret, self.ts = threading.Event(), [Travailleur(f"t{i}", reglages) for i in range(n)]
        self.fils = [threading.Thread(target=t.boucler, args=(self.arret,), daemon=True) for t in self.ts]

    def __enter__(self):
        for f in self.fils:
            f.start()
        return self

    def __exit__(self, *_):
        self.arret.set()
        for f in self.fils:
            f.join(ATTENTE)
            assert not f.is_alive()


def attendre(condition, motif="condition jamais remplie"):
    """Scrute un état durable, avec une limite franche."""
    import time
    fin = time.monotonic() + ATTENTE
    while time.monotonic() < fin:
        if v := condition():
            return v
        time.sleep(0.02)
    raise AssertionError(motif)
