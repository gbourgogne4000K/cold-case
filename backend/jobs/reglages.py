"""Délais, baux et plafonds de la file. Les délais viennent de l'environnement, les plafonds de la table des paramètres."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from backend.config import config
from backend.domain.erreurs import Invalide
from backend.storage.models import Parametre

CATEGORIES = ("inference", "cpu", "extraction")


def _n(nom: str, defaut: float):
    return field(default_factory=lambda: float(os.environ.get(nom, defaut)))


@dataclass(frozen=True)
class Reglages:
    bail_s: float = _n("CC_BAIL_S", 60)              # durée d'un bail, renouvelé au tiers
    pause_s: float = _n("CC_FILE_PAUSE_S", 0.5)      # attente entre deux lectures de la file vide
    recul_s: float = _n("CC_RECUL_S", 2)             # attente avant la première reprise, doublée ensuite
    recul_max_s: float = _n("CC_RECUL_MAX_S", 300)
    flux_pause_s: float = _n("CC_FLUX_PAUSE_S", 0.5)
    flux_duree_s: float = _n("CC_FLUX_DUREE_S", 300)  # le navigateur se reconnecte ensuite avec son curseur


def capacites(db: Session) -> dict:
    """Plafonds de tâches simultanées. Un fournisseur sans ligne propre prend le plafond de sa catégorie."""
    n = config().travailleurs
    p = db.get(Parametre, "capacites")
    v = p.valeur if p else {}
    return {"serveur": v.get("serveur", n), "categorie": {"inference": n, "cpu": n, "extraction": 1, **v.get("categorie", {})},
            "fournisseur": v.get("fournisseur", {}), "dossier": v.get("dossier", n), "utilisateur": v.get("utilisateur", n)}


def regler_capacites(db: Session, v: dict) -> dict:
    nombres = [v.get(k) for k in ("serveur", "dossier", "utilisateur")] + list(v.get("categorie", {}).values()) + list(v.get("fournisseur", {}).values())
    if any(x is not None and not 1 <= x <= 64 for x in nombres) or set(v.get("categorie", {})) - set(CATEGORIES):
        raise Invalide("Chaque plafond va de 1 à 64, par catégorie connue.", categories=list(CATEGORIES))
    p = db.get(Parametre, "capacites")
    v = {k: x for k, x in v.items() if x is not None}
    if p:
        p.valeur = v
    else:
        db.add(Parametre(nom="capacites", valeur=v))
    db.flush()
    return capacites(db)
