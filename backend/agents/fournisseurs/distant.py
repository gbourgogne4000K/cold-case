"""Adaptateur Anthropic par le SDK officiel. Désactivé par défaut. La clé vient de CC_ANTHROPIC_API_KEY, dans l'environnement du serveur.

Une variable propre au produit évite d'employer par mégarde les identifiants d'un autre outil installé sur le poste.
Les reprises du SDK sont coupées : c'est la file qui décide, pour ne jamais facturer deux fois un appel d'issue inconnue.
Le repli automatique vers un autre modèle n'est pas demandé : un refus reste un refus, visible.
"""
from __future__ import annotations

import json
import os
import threading
import time

from .base import (
    Definitive,
    IssueInconnue,
    OutilsDemandes,
    Passagere,
    Reponse,
    Requete,
)
from .local import consigne_correction

VARIABLE = "CC_ANTHROPIC_API_KEY"
ADRESSE = "https://api.anthropic.com"


def cle_presente() -> bool:
    return bool(os.environ.get(VARIABLE))


class Anthropic:
    nom, distant, simulation = "anthropic", True, False

    def __init__(self, reglages: dict):
        if not cle_presente():
            raise Definitive("Aucune clé dans l'environnement du serveur.")
        if not reglages.get("modele"):
            raise Definitive("Aucun modèle configuré.")
        self.modele, self.effort = reglages["modele"], reglages.get("effort")

    def client(self, delai: float):
        import anthropic
        return anthropic.Anthropic(api_key=os.environ[VARIABLE], base_url=os.environ.get("CC_ANTHROPIC_BASE_URL", ADRESSE), max_retries=0, timeout=delai)

    def capacites(self) -> dict:
        """Interroge l'API des modèles, sans génération ni donnée de dossier."""
        import anthropic
        try:
            with self.client(20) as c:
                m = c.models.retrieve(self.modele)
            return {"joignable": True, "modele_present": True, "modele": m.id, "entree_max": m.max_input_tokens, "sortie_max": m.max_tokens}
        except anthropic.NotFoundError:
            return {"joignable": True, "modele_present": False}
        except anthropic.AnthropicError as e:
            return {"joignable": False, "modele_present": False, "motif": type(e).__name__}

    def ouvrir(self, requete: Requete) -> ConversationAnthropic:
        return ConversationAnthropic(self, requete)


class ConversationAnthropic:
    def __init__(self, f: Anthropic, r: Requete):
        self.f, self.r, self.client = f, r, f.client(r.delai_s)
        self.messages: list[dict] = [{"role": "user", "content": [
            {"type": "text", "text": json.dumps({"contrat": r.contrat}, ensure_ascii=False)},
            {"type": "text", "text": json.dumps({"donnees": r.donnees}, ensure_ascii=False)}, *(b for x in r.images for b in x.blocs())]}]

    def _parametres(self) -> dict:
        sortie: dict = {"format": {"type": "json_schema", "schema": self.r.schema}}
        if self.f.effort:
            sortie["effort"] = self.f.effort
        p = {"model": self.f.modele, "max_tokens": self.r.sortie_max, "system": self.r.consignes, "messages": self.messages, "output_config": sortie}
        if self.r.outils:
            p["tools"] = [{"name": o["nom"], "description": o["description"], "input_schema": o["schema"], "eager_input_streaming": True} for o in self.r.outils]
        return p

    def generer(self, annule: threading.Event) -> Reponse:
        import anthropic
        import httpx2
        limite = time.monotonic() + self.r.delai_s
        try:
            with self.client.messages.stream(**self._parametres()) as flux:
                for _ in flux:
                    if annule.is_set():
                        raise IssueInconnue("Appel interrompu après annulation.")
                    if time.monotonic() > limite:
                        raise IssueInconnue("Délai de la tâche dépassé pendant la réponse.")
                m = flux.get_final_message()
        except anthropic.APITimeoutError as e:
            if isinstance(e.__cause__, httpx2.ConnectTimeout):
                raise Passagere("Le fournisseur distant est injoignable.") from None
            raise IssueInconnue("Délai dépassé après l'envoi.") from None
        except anthropic.APIConnectionError as e:
            if isinstance(e.__cause__, httpx2.ConnectError):
                raise Passagere("Le fournisseur distant est injoignable.") from None
            raise IssueInconnue("Connexion perdue après l'envoi.") from None
        except anthropic.RateLimitError:
            raise Passagere("Limite de débit du fournisseur atteinte.") from None
        except anthropic.APIStatusError as e:   # le corps de l'erreur peut répéter la requête : seul le code est gardé
            if e.status_code >= 500 or e.status_code in (408, 409):
                raise Passagere(f"Erreur passagère du fournisseur ({e.status_code}).") from None
            raise Definitive(f"Le fournisseur refuse la requête ({e.status_code}).") from None
        except httpx2.HTTPError:
            raise IssueInconnue("Flux interrompu pendant la réponse.") from None
        except ValueError:   # arguments d'outil illisibles dans le flux
            return Reponse("hors_schema", detail="Arguments d'outil illisibles.")
        u = m.usage
        base = {"jetons_entree": u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0), "jetons_sortie": u.output_tokens, "modele": m.model}
        if m.stop_reason == "refusal":
            return Reponse("refus", detail=str(getattr(m.stop_details, "category", None) or "refus du modèle"), **base)
        if m.stop_reason == "max_tokens":
            return Reponse("tronquee", **base)
        # Les blocs reviennent tels quels au tour suivant, raisonnement compris ; ils ne sont ni lus ni conservés.
        self.messages.append({"role": "assistant", "content": m.content})
        if m.stop_reason == "tool_use":
            return Reponse("outils", outils=[OutilsDemandes(b.id, b.name, b.input if isinstance(b.input, dict) else {}) for b in m.content if b.type == "tool_use"], **base)
        if m.stop_reason != "end_turn":
            return Reponse("hors_schema", detail=f"Arrêt : {m.stop_reason}", **base)
        return Reponse("fin", next((b.text for b in reversed(m.content) if b.type == "text"), None), **base)

    def repondre(self, resultats) -> None:
        self.messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": i, "content": json.dumps(r, ensure_ascii=False), "is_error": not r["ok"]}
                                                          for i, r in resultats]})

    def corriger(self, motif: str) -> None:
        self.messages.append({"role": "user", "content": consigne_correction(motif)})

    def fermer(self) -> None:
        self.client.close()
        self.messages = []
