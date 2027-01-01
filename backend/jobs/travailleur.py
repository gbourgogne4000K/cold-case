"""Processus travailleur : `python -m backend.jobs.travailleur [--fils N] [--une-fois]`.

Plusieurs processus peuvent tourner ensemble : la base arbitre. Arrêt propre sur SIGTERM ou Ctrl+C : plus aucun départ, les tâches en cours
finissent ; un second signal les abandonne, et leur bail expirera.
"""
from __future__ import annotations

import argparse
import logging
import os
import signal
import socket
import threading

from sqlalchemy.exc import OperationalError

from backend.config import config
from backend.modules import cadre

from . import file, traitements
from .reglages import Reglages

log = logging.getLogger("coldcase.travailleur")


class Travailleur:
    """Un fil d'exécution. `une()` traite au plus une tâche."""

    def __init__(self, nom: str | None = None, reglages: Reglages | None = None):
        self.nom = nom or f"{socket.gethostname()}:{os.getpid()}:{threading.get_ident() % 100000}"
        self.reglages = reglages or Reglages()

    def une(self) -> str | None:
        """Récupère les baux perdus, puis prend et traite une tâche. Rend son code, ou None si rien n'est prêt."""
        file.recuperer(self.reglages)
        p = file.reserver(self.nom, self.reglages)
        if p is None:
            return None
        self.executer(p)
        return p.code

    def executer(self, p: file.Possession) -> None:
        annule, fini = threading.Event(), threading.Event()
        battement = threading.Thread(target=self._battre, args=(p, annule, fini), daemon=True)
        battement.start()
        try:
            traitements.traiter(p, annule)
        except Exception as e:  # noqa: BLE001 - la tâche est déjà consignée, le travailleur continue
            log.error("tâche %s : %s", p.code, type(e).__name__)
        finally:
            fini.set()
            battement.join()

    def _battre(self, p: file.Possession, annule: threading.Event, fini: threading.Event) -> None:
        """Renouvelle le bail. Sa perte (annulation, reprise ailleurs) interrompt le traitement."""
        while not fini.wait(self.reglages.bail_s / 3):
            try:
                if not file.renouveler(p, self.reglages):
                    annule.set()
                    return
            except OperationalError:
                continue

    def boucler(self, arret: threading.Event) -> None:
        while not arret.is_set():
            try:
                fait = self.une()
            except OperationalError:
                log.error("base indisponible, nouvel essai")
                fait = None
            if fait is None:
                arret.wait(self.reglages.pause_s)

    def vider(self, maximum: int = 1000) -> list[str]:
        """Traite tout ce qui est prêt, puis rend la main."""
        faits = []
        while len(faits) < maximum and (c := self.une()):
            faits.append(c)
        return faits


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description="Travailleur de Cold Case")
    a.add_argument("--fils", type=int, default=config().travailleurs, help="tâches simultanées dans ce processus")
    a.add_argument("--une-fois", action="store_true", help="vide la file puis s'arrête")
    o = a.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    cadre.charger()
    base = f"{socket.gethostname()}:{os.getpid()}"
    ts = [Travailleur(f"{base}:{i}") for i in range(1, max(1, o.fils) + 1)]
    if o.une_fois:
        fils = [threading.Thread(target=t.vider) for t in ts]
    else:
        arret = threading.Event()

        def signal_recu(*_):
            if arret.is_set():
                os._exit(1)
            log.info("arrêt demandé, les tâches en cours finissent")
            arret.set()
        signal.signal(signal.SIGTERM, signal_recu)
        signal.signal(signal.SIGINT, signal_recu)
        fils = [threading.Thread(target=t.boucler, args=(arret,)) for t in ts]
    log.info("%d fil(s) en service", len(fils))
    for f in fils:
        f.start()
    for f in fils:
        while f.is_alive():
            f.join(0.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
