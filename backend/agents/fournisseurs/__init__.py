"""Fournisseurs interchangeables. Chacun est choisi explicitement ; aucun ne prend la place d'un autre."""
from .base import (
    DISTANTS,
    Definitive,
    Fournisseur,
    IssueInconnue,
    LimiteAtteinte,
    OutilsDemandes,
    Passagere,
    Reponse,
    Requete,
    creer,
    lister,
    reglage,
    regler,
)

__all__ = ["DISTANTS", "Definitive", "Fournisseur", "IssueInconnue", "LimiteAtteinte", "OutilsDemandes", "Passagere", "Reponse", "Requete", "creer", "lister", "reglage", "regler"]
