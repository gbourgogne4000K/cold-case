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


# Ce qui engage une personne. Un compte utilisé par une IA n'y a jamais droit, quel que soit son rôle.
RESERVES_AUX_PERSONNES = frozenset({REVOIR, DECIDER, ADMINISTRER, EXPORTER})
ROLES_DE_PERSONNE = tuple(r for r, p in PERMISSIONS.items() if p & RESERVES_AUX_PERSONNES)   # responsable, relecteur
REFUS_IA = "Ce compte est utilisé par une IA : relire, décider, administrer et exporter reviennent à une personne."


def role_effectif(role: str | None, automate: bool) -> str | None:
    """Rôle réellement exercé. Pour une IA, le plus large des rôles sans droit réservé : un rôle mal attribué ne lui donne rien de plus."""
    if not automate or role not in ROLES_DE_PERSONNE:
        return role
    return "analyste" if ECRIRE in PERMISSIONS[role] else "consultation"


def exiger(role: str | None, action: str, automate: bool = False) -> None:
    if automate and action in RESERVES_AUX_PERSONNES:
        raise Interdit(REFUS_IA, action=action)
    if role is None or action not in PERMISSIONS.get(role, frozenset()):
        raise Interdit("Action non autorisée pour votre rôle dans ce dossier.", action=action)
