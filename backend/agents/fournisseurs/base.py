"""Contrat commun des fournisseurs, erreurs typées et réglages. Aucune clé ne passe par la base ni par les journaux."""
from __future__ import annotations

import base64
import threading
from dataclasses import dataclass, field
from typing import Literal, Protocol

from sqlalchemy.orm import Session

from backend.domain.erreurs import Introuvable, Invalide
from backend.storage.models import Parametre


class Passagere(Exception):
    """Erreur temporaire : rien n'a été traité, une nouvelle tentative est possible."""


class Definitive(Exception):
    """Refus net : configuration, droits ou requête. Une reprise donnerait le même refus."""


class LimiteAtteinte(Exception):
    """Quota épuisé chez le fournisseur : rien n'a été traité, et insister ne sert à rien. L'exécution entière se met en pause."""


class IssueInconnue(Exception):
    """La requête est partie et la réponse n'est pas revenue : elle a pu être traitée et facturée."""


@dataclass(frozen=True)
class ImageJointe:
    """PNG préparé et vérifié par une personne, avec le repère que l'agent citera."""
    repere: str
    octets: bytes = field(repr=False)
    media_type: str = "image/png"

    def blocs(self) -> list[dict]:
        """Forme commune à l'API d'Anthropic et à l'entrée de Claude Code : le repère, puis l'image."""
        return [{"type": "text", "text": f"Image {self.repere}"},
                {"type": "image", "source": {"type": "base64", "media_type": self.media_type, "data": base64.b64encode(self.octets).decode()}}]


@dataclass(frozen=True)
class Requete:
    consignes: str                 # directives de confiance
    contrat: dict                  # tâche fixée par le serveur
    donnees: dict                  # matériel cité, non fiable
    schema: dict
    outils: list[dict]
    sortie_max: int
    delai_s: float
    images: tuple[ImageJointe, ...] = ()


@dataclass(frozen=True)
class OutilsDemandes:
    id: str
    nom: str
    arguments: dict


@dataclass
class Reponse:
    arret: Literal["fin", "outils", "tronquee", "refus", "hors_schema"]
    texte: str | None = None
    outils: list[OutilsDemandes] = field(default_factory=list)
    jetons_entree: int = 0
    jetons_sortie: int = 0
    modele: str | None = None
    detail: str = ""


class Conversation(Protocol):
    """Échange isolé d'une seule tentative. Rien n'en survit."""

    def generer(self, annule: threading.Event) -> Reponse: ...
    def repondre(self, resultats: list[tuple[str, dict]]) -> None: ...
    def corriger(self, motif: str) -> None: ...
    def fermer(self) -> None: ...


class Fournisseur(Protocol):
    nom: str
    distant: bool
    simulation: bool
    modele: str | None

    def capacites(self) -> dict: ...
    def ouvrir(self, requete: Requete) -> Conversation: ...


# --- Réglages : modèle, adresse, tarif éventuel. Jamais de clé. -------------------------------------

NOMS = ("simule", "local", "anthropic", "claude_code")
DISTANTS = frozenset({"anthropic", "claude_code"})     # le contenu quitte ce poste
LISENT_LES_IMAGES = frozenset({"anthropic", "claude_code"})
SANS_IMAGE = "Ce fournisseur ne lit pas les images. Choisissez Claude, ou retirez les images du plan."
_DEFAUT = {"simule": {"actif": True}, "local": {"actif": False, "adresse": None, "modele": None, "sortie_json": "schema", "outils": False, "tarif": None, "verifie": None},
           "anthropic": {"actif": False, "modele": None, "effort": None, "tarif": None, "verifie": None},
           "claude_code": {"actif": False, "modele": None, "effort": None, "tarif": None, "verifie": None}}


def reglage(db: Session, nom: str) -> dict:
    if nom not in NOMS:
        raise Introuvable(f"Fournisseur {nom} inconnu.")
    p = db.get(Parametre, f"fournisseur:{nom}")
    return {**_DEFAUT[nom], **(p.valeur if p else {})}


def regler(db: Session, nom: str, v: dict) -> dict:
    courant = reglage(db, nom)
    if inconnus := set(v) - set(_DEFAUT[nom]):
        raise Invalide(f"Réglages inconnus pour {nom}.", champs=sorted(inconnus))
    n = {**courant, **v}
    if nom == "local" and n.get("adresse"):
        from .local import verifier_adresse
        n["adresse"] = verifier_adresse(n["adresse"])
    if n["actif"] and nom not in ("simule", "claude_code") and not n.get("modele"):
        raise Invalide("Indiquez le modèle avant d'activer ce fournisseur.")
    if nom == "local" and n["actif"] and not n.get("adresse"):
        raise Invalide("Indiquez l'adresse locale du serveur d'inférence.")
    if "verifie" not in v and any(n.get(k) != courant.get(k) for k in ("adresse", "modele")):
        n["verifie"] = None
    p = db.get(Parametre, f"fournisseur:{nom}")
    if p:
        p.valeur = n
    else:
        db.add(Parametre(nom=f"fournisseur:{nom}", valeur=n))
    db.flush()
    return n


def creer(nom: str, reglages: dict, parametres: dict, *, fictif: bool) -> Fournisseur:
    """Instancie le fournisseur nommé, ou échoue. Il n'y a pas de repli."""
    if not reglages.get("actif"):
        raise Definitive(f"Le fournisseur {nom} n'est pas activé.")
    if nom == "simule":
        if not fictif:
            raise Definitive("Le fournisseur simulé est réservé aux dossiers déclarés fictifs.")
        from .simule import Simule
        return Simule(parametres.get("simulation") or {})
    if nom == "local":
        from .local import Local
        return Local(reglages)
    if nom == "anthropic":
        from .distant import Anthropic
        return Anthropic(reglages)
    if nom == "claude_code":
        from .claude_code import ClaudeCode
        return ClaudeCode(reglages)
    raise Definitive(f"Fournisseur {nom} inconnu.")


def lister(db: Session) -> list[dict]:
    from .claude_code import commande
    from .distant import cle_presente
    res = []
    for nom in NOMS:
        r = reglage(db, nom)
        pret = r["actif"] and (nom != "anthropic" or cle_presente())
        motif = ("" if pret else "Aucune clé dans l'environnement du serveur." if r["actif"] else "Désactivé.")
        if nom == "claude_code" and pret and not commande():
            pret, motif = False, "Claude Code n'est pas installé sur ce poste."
        res.append({"nom": nom, "distant": nom in DISTANTS, "simulation": nom == "simule", "disponible": bool(pret), "motif": motif,
                    "tarif_connu": nom == "simule" or bool(r.get("tarif")), "reglages": r})
    return res
