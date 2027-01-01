"""Politique d'accès : refus par défaut, rôle par dossier, contrôle par action."""
from __future__ import annotations

from .erreurs import Interdit

LIRE, ECRIRE, REVOIR, DECIDER, ADMINISTRER, EXPORTER, LANCER = (
    "lire", "ecrire", "revoir", "decider", "administrer", "exporter", "lancer")

PERMISSIONS: dict[str, frozenset[str]] = {
    "responsable": frozenset({LIRE, ECRIRE, REVOIR, DECIDER, ADMINISTRER, EXPORTER, LANCER}),
    "analyste": frozenset({LIRE, ECRIRE, LANCER}),
    "relecteur": frozenset({LIRE, REVOIR}),
    "consultation": frozenset({LIRE}),
    "service": frozenset({LIRE}),
}


def exiger(role: str | None, action: str) -> None:
    if role is None or action not in PERMISSIONS.get(role, frozenset()):
        raise Interdit("Action non autorisée pour votre rôle dans ce dossier.", action=action)
