"""Fournisseurs interchangeables. Chacun est choisi explicitement ; aucun ne prend la place d'un autre."""
from .base import (
    Definitive,
    Fournisseur,
    IssueInconnue,
    OutilsDemandes,
    Passagere,
    Reponse,
    Requete,
    creer,
    lister,
    reglage,
    regler,
)

__all__ = ["Definitive", "Fournisseur", "IssueInconnue", "OutilsDemandes", "Passagere", "Reponse", "Requete", "creer", "lister", "reglage", "regler"]
