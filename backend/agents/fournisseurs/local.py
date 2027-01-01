"""Serveur d'inférence local, protocole compatible OpenAI /v1/chat/completions. Boucle locale seulement, sans mandataire ni redirection."""
from __future__ import annotations

import ipaddress
import json
import socket
import threading
import time
from urllib.parse import urlsplit

import httpx

from backend.domain.erreurs import Invalide

from .base import (
    SANS_IMAGE,
    Definitive,
    OutilsDemandes,
    Passagere,
    Reponse,
    Requete,
)


def verifier_adresse(adresse: str) -> str:
    """Accepte une adresse qui se résout uniquement en boucle locale. Revérifié à chaque appel."""
    u = urlsplit(adresse.strip())
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.query or u.fragment:
        raise Invalide("Adresse locale invalide. Exemple : http://127.0.0.1:8080/v1")
    try:
        ips = {x[4][0] for x in socket.getaddrinfo(u.hostname, u.port or 80, type=socket.SOCK_STREAM)}
    except (OSError, ValueError):
        raise Invalide("Adresse locale introuvable.") from None
    if not ips or not all(ipaddress.ip_address(i).is_loopback for i in ips):
        raise Invalide("Seule une adresse de boucle locale est admise. Une destination distante suit un autre circuit.")
    return adresse.strip().rstrip("/")


class Local:
    nom, distant, simulation = "local", False, False

    def __init__(self, reglages: dict):
        try:
            self.adresse = verifier_adresse(reglages.get("adresse") or "")
        except Invalide as e:
            raise Definitive(e.message) from None
        self.modele, self.sortie_json, self.outils = reglages["modele"], reglages.get("sortie_json", "schema"), bool(reglages.get("outils"))

    def client(self, delai: float) -> httpx.Client:
        return httpx.Client(timeout=httpx.Timeout(delai, connect=min(delai, 5)), follow_redirects=False, trust_env=False)

    def capacites(self) -> dict:
        """Interroge le serveur : modèles présents, puis un essai de sortie JSON contrainte, sans donnée de dossier."""
        try:
            with self.client(30) as c:
                r = c.get(f"{self.adresse}/models")
                r.raise_for_status()
                modeles = [m["id"] for m in r.json()["data"]]
                if self.modele not in modeles:
                    return {"joignable": True, "modele_present": False, "modeles": modeles, "sortie_json": False}
                s = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"], "additionalProperties": False}
                e = c.post(f"{self.adresse}/chat/completions", json={"model": self.modele, "max_tokens": 50, "messages": [{"role": "user", "content": "Réponds {\"ok\": true}."}],
                                                                     "response_format": {"type": "json_schema", "json_schema": {"name": "essai", "strict": True, "schema": s}}})
                try:
                    json_ok = e.status_code == 200 and isinstance(json.loads(e.json()["choices"][0]["message"]["content"]).get("ok"), bool)
                except (ValueError, KeyError, TypeError, AttributeError, IndexError):
                    json_ok = False
                return {"joignable": True, "modele_present": True, "modeles": modeles, "sortie_json": json_ok}
        except (httpx.HTTPError, KeyError, ValueError, TypeError) as e:
            return {"joignable": False, "modele_present": False, "modeles": [], "sortie_json": False, "motif": type(e).__name__}

    def ouvrir(self, requete: Requete) -> ConversationLocale:
        if requete.images:   # le protocole ne dit pas si le modèle voit : une image ignorée en silence donnerait une lecture inventée
            raise Definitive(SANS_IMAGE)
        return ConversationLocale(self, requete)


class ConversationLocale:
    def __init__(self, f: Local, r: Requete):
        self.f, self.r = f, r
        self.messages = [{"role": "system", "content": r.consignes},
                         {"role": "user", "content": json.dumps({"contrat": r.contrat}, ensure_ascii=False)},
                         {"role": "user", "content": json.dumps({"donnees": r.donnees}, ensure_ascii=False)}]

    def _corps(self) -> dict:
        corps = {"model": self.f.modele, "messages": self.messages, "max_tokens": self.r.sortie_max, "stream": False}
        if self.f.sortie_json == "schema":
            corps["response_format"] = {"type": "json_schema", "json_schema": {"name": "sortie", "strict": True, "schema": self.r.schema}}
        elif self.f.sortie_json == "objet":
            corps["response_format"] = {"type": "json_object"}
        if self.f.outils and self.r.outils:
            corps["tools"] = [{"type": "function", "function": {"name": o["nom"], "description": o["description"], "parameters": o["schema"]}} for o in self.r.outils]
        return corps

    def generer(self, annule: threading.Event) -> Reponse:
        res: list = []

        def appel():
            try:
                with self.f.client(self.r.delai_s) as c:
                    res.append(c.post(f"{self.f.adresse}/chat/completions", json=self._corps()))
            except Exception as e:  # noqa: BLE001 - reclassée ci-dessous
                res.append(e)
        # L'appel bloque dans son fil ; une annulation rend la main sans l'attendre, et sa réponse est ignorée.
        fil = threading.Thread(target=appel, daemon=True)
        fil.start()
        limite = time.monotonic() + self.r.delai_s + 1
        while fil.is_alive() and not annule.is_set() and time.monotonic() < limite:
            fil.join(0.05)
        if not res:
            raise Passagere("Appel abandonné après annulation." if annule.is_set() else "Le modèle local n'a pas répondu dans le délai.")
        r = res[0]
        if isinstance(r, httpx.TimeoutException):
            raise Passagere("Le modèle local n'a pas répondu dans le délai.")
        if isinstance(r, httpx.HTTPError):
            raise Passagere("Le modèle local est injoignable.")
        if isinstance(r, Exception):
            raise r
        if r.status_code in (408, 409, 429) or r.status_code >= 500:
            raise Passagere(f"Le modèle local répond {r.status_code}.")
        if r.status_code != 200:
            raise Definitive(f"Le modèle local refuse la requête ({r.status_code}).")
        try:
            d = r.json()
            ch, u = d["choices"][0], d.get("usage") or {}
            m = ch["message"]
            base = {"jetons_entree": int(u.get("prompt_tokens") or 0), "jetons_sortie": int(u.get("completion_tokens") or 0), "modele": d.get("model")}
            if m.get("refusal") or ch["finish_reason"] == "content_filter":
                return Reponse("refus", detail=str(m.get("refusal") or "filtre du modèle")[:300], **base)
            if ch["finish_reason"] == "length":
                return Reponse("tronquee", **base)
            if ch["finish_reason"] == "tool_calls" and m.get("tool_calls"):
                self.messages.append(m)
                return Reponse("outils", outils=[OutilsDemandes(t["id"], t["function"]["name"], _arguments(t["function"]["arguments"])) for t in m["tool_calls"]], **base)
            if m.get("content"):
                self.messages.append({"role": "assistant", "content": m["content"]})
            return Reponse("fin", m.get("content"), **base)
        except (ValueError, KeyError, IndexError, TypeError):
            raise Definitive("Réponse du modèle local hors protocole.") from None

    def repondre(self, resultats) -> None:
        self.messages += [{"role": "tool", "tool_call_id": i, "content": json.dumps(r, ensure_ascii=False)} for i, r in resultats]

    def corriger(self, motif: str) -> None:
        self.messages.append({"role": "user", "content": consigne_correction(motif)})

    def fermer(self) -> None:
        self.messages = []


def _arguments(t) -> dict:
    """Des arguments illisibles deviennent un objet que la validation de l'outil refusera."""
    try:
        v = json.loads(t) if isinstance(t, str) else t
    except ValueError:
        v = None
    return v if isinstance(v, dict) else {"arguments_illisibles": True}


def consigne_correction(motif: str) -> str:
    return json.dumps({"correction_demandee_par_le_serveur": {"motif": motif[:12000], "consigne": "Rends un objet conforme au contrat, avec ce que le motif demande. "
                       "Retire ce que les passages reçus ne permettent pas d'établir."}}, ensure_ascii=False)
