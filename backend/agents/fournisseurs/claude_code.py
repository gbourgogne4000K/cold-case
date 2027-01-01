"""Claude par Claude Code, avec l'abonnement de la personne qui a installé l'application. Facultatif, désactivé par défaut.

Le produit lance la commande `claude` de ce poste en mode automatique, une fois par échange. Il ne lit ni ne copie aucun identifiant : Claude Code
se connecte lui-même. Chaque appel est un Claude neuf, sans outil, sans mémoire, sans réglage personnel, dans un dossier vide : deux lecteurs
cloisonnés ne partagent rien. Le contenu passe par l'entrée standard, jamais par la ligne de commande, et aucune session n'est conservée sur le disque.
Il part chez Anthropic : la destination est distante, avec l'aperçu et l'accord d'envoi habituels.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from .base import Definitive, LimiteAtteinte, OutilsDemandes, Passagere, Reponse, Requete
from .local import consigne_correction

VARIABLE = "CC_CLAUDE_BIN"
MODELE = "claude-opus-5-6"
# Le reste de l'environnement du serveur (base, clés) n'est pas transmis.
_ENV = ("HOME", "PATH", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "XDG_CONFIG_HOME", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS", "CLAUDE_CONFIG_DIR",
        "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy")
_ISOLE = ("-p", "--restricted", "--tools", "", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence", "--no-chrome",
          "--permission-mode", "dontAsk", "--setting-sources", "")
_TEXTE = ("--output-format", "json")
_IMAGES = ("--input-format", "stream-json", "--output-format", "stream-json", "--verbose")   # seule forme qui accepte une image sans lui ouvrir un dossier
_FORME = ("\n\nForme de la réponse : « sortie » porte le résultat final et « outils » reste vide. Pour consulter d'abord un outil listé dans « outils_disponibles », "
          "laissez « sortie » à null et remplissez « outils » (« arguments » est un objet JSON écrit en chaîne).")


def commande() -> str | None:
    if v := os.environ.get(VARIABLE):
        return v if os.access(v, os.X_OK) else None
    maison = Path.home() / ".local" / "bin" / "claude"
    return shutil.which("claude") or (str(maison) if os.access(maison, os.X_OK) else None)


def _environnement() -> dict:
    return {k: os.environ[k] for k in _ENV if k in os.environ} | {"CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1", "DISABLE_AUTOUPDATER": "1"}


class ClaudeCode:
    nom, distant, simulation, rejouable = "claude_code", True, False, True   # abonnement : un appel interrompu ne laisse aucune facture à rapprocher

    def __init__(self, reglages: dict):
        self.commande = commande()
        if not self.commande:
            raise Definitive("Claude Code n'est pas installé sur ce poste.")
        self.modele, self.effort = reglages.get("modele") or MODELE, reglages.get("effort")

    def capacites(self) -> dict:
        """Une vraie question, sans donnée de dossier : vérifie ensemble l'installation, la connexion et le modèle."""
        r = Requete("Tu réponds à un essai de liaison.", {"essai": "Rendez ok à vrai."}, {},
                    {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"], "additionalProperties": False}, [], 1000, 90)
        try:
            x = self.ouvrir(r).generer(threading.Event())
        except (Passagere, Definitive) as e:
            return {"joignable": False, "modele_present": False, "motif": str(e)}
        return {"joignable": True, "modele_present": True, "modele": x.modele or self.modele, "sortie_json": x.arret == "fin"}

    def ouvrir(self, requete: Requete) -> ConversationClaudeCode:
        return ConversationClaudeCode(self, requete)


class ConversationClaudeCode:
    """Sans état côté Claude : chaque tour renvoie la demande entière et les échanges précédents."""

    def __init__(self, f: ClaudeCode, r: Requete):
        self.f, self.r, self.echanges = f, r, []
        self.schema = {"type": "object", "additionalProperties": False, "required": ["sortie", "outils"], "properties": {
            "sortie": {"anyOf": [r.schema, {"type": "null"}]},
            "outils": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["nom", "arguments"],
                                                  "properties": {"nom": {"type": "string"}, "arguments": {"type": "string"}}}}}}

    def _entree(self) -> str:
        t = self._demande()
        if not self.r.images:
            return t
        contenu = [{"type": "text", "text": t}, *(b for x in self.r.images for b in x.blocs())]
        return json.dumps({"type": "user", "message": {"role": "user", "content": contenu}}, ensure_ascii=False) + "\n"

    def _demande(self) -> str:
        return "\n\n".join(json.dumps(x, ensure_ascii=False) for x in (
            {"contrat": self.r.contrat}, {"donnees": self.r.donnees}, *([{"outils_disponibles": self.r.outils}] if self.r.outils else []), *self.echanges))

    def generer(self, annule: threading.Event) -> Reponse:
        with tempfile.TemporaryDirectory(prefix="cc-claude-") as d:
            consignes, vide = Path(d) / "consignes.txt", Path(d) / "vide"
            consignes.write_text(self.r.consignes + _FORME, encoding="utf-8")
            vide.mkdir()
            args = [self.f.commande, *_ISOLE, *(_IMAGES if self.r.images else _TEXTE), "--model", self.f.modele, *(("--effort", self.f.effort) if self.f.effort else ()),
                    "--system-prompt-file", str(consignes), "--json-schema", json.dumps(self.schema, ensure_ascii=False)]
            try:
                p = subprocess.Popen(args, cwd=vide, env=_environnement(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
            except OSError:
                raise Definitive("Claude Code ne démarre pas sur ce poste.") from None
            return self._lire(self._attendre(p, annule))

    def _attendre(self, p: subprocess.Popen, annule: threading.Event) -> str:
        limite, entree = time.monotonic() + self.r.delai_s, self._entree()
        try:
            while True:
                try:
                    return p.communicate(entree, timeout=0.3)[0]
                except subprocess.TimeoutExpired:
                    entree = None   # déjà remise au premier tour : Python refuse de la recevoir deux fois
                    if annule.is_set():
                        raise Passagere("Appel interrompu après annulation.") from None
                    if time.monotonic() > limite:
                        raise Passagere("Claude n'a pas répondu dans le délai de la tâche.") from None
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.communicate(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.communicate()

    def _resultat(self, brut: str) -> dict:
        """Avec des images, Claude Code rend une ligne par évènement ; le résultat est la dernière, sous la forme habituelle."""
        if not self.r.images:
            return json.loads(brut)
        x = json.loads(brut.strip().rsplit("\n", 1)[-1])
        if x.get("type") != "result":
            raise ValueError("aucun résultat")
        return x

    def _lire(self, brut: str) -> Reponse:
        try:
            x = self._resultat(brut)
            u = x.get("usage") or {}
            entree = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
            base = {"jetons_entree": entree, "jetons_sortie": int(u.get("output_tokens") or 0), "modele": self.f.modele}
        except (ValueError, AttributeError, TypeError):
            raise Definitive("Claude Code n'a pas rendu de réponse lisible. Vérifiez qu'il est installé, à jour et connecté.") from None
        if x.get("stop_reason") == "refusal" or x.get("safety_stops"):   # une sortie rendue malgré un arrêt serait incomplète sans le dire
            return Reponse("refus", detail="Claude s'est arrêté de lui-même", **base)
        if x.get("stop_reason") == "max_tokens":
            return Reponse("tronquee", **base)
        d = x.get("structured_output")
        if x.get("is_error") or not isinstance(d, dict):
            self._echec(x)
            return Reponse("hors_schema", detail="Claude n'a pas rendu une sortie conforme au schéma.", **base)
        if d.get("outils"):
            demandes = []
            for i, o in enumerate(d["outils"], 1):
                try:
                    a = json.loads(o["arguments"])
                except (ValueError, TypeError, KeyError):
                    a = None
                if not isinstance(a, dict):
                    return Reponse("hors_schema", detail="Arguments d'outil illisibles.", **base)
                demandes.append(OutilsDemandes(f"{len(self.echanges) + 1}-{i}", str(o.get("nom")), a))
            self.echanges.append({"votre_demande_d_outils": d["outils"]})
            return Reponse("outils", outils=demandes, **base)
        if d.get("sortie") is None:
            return Reponse("hors_schema", detail="Ni sortie, ni demande d'outil.", **base)
        texte = json.dumps(d["sortie"], ensure_ascii=False)
        self.echanges.append({"votre_sortie_precedente": d["sortie"]})
        return Reponse("fin", texte, **base)

    @staticmethod
    def _echec(x: dict) -> None:
        """Seule la nature de l'erreur est gardée : son texte pourrait répéter la demande."""
        code, texte = x.get("api_error_status"), str(x.get("result") or "").lower()
        if code == 429 or "limit reached" in texte or "hit your" in texte:
            raise LimiteAtteinte("La limite d'usage de votre abonnement Claude est atteinte. Reprenez l'étude quand elle sera renouvelée : rien de ce qui est fini ne sera refait.")
        if code in (401, 403) or "/login" in texte:
            raise Definitive("Claude Code n'est pas connecté. Ouvrez-le une fois et connectez-vous.")
        if code in (408, 409) or isinstance(code, int) and code >= 500:
            raise Passagere(f"Erreur passagère de Claude ({code}).")
        if code:
            raise Definitive(f"Claude refuse la demande ({code}).")

    def repondre(self, resultats) -> None:
        self.echanges.append({"resultats_des_outils": [{"id": i, "reponse": r} for i, r in resultats]})

    def corriger(self, motif: str) -> None:
        self.echanges.append({"correction_demandee": consigne_correction(motif)})

    def fermer(self) -> None:
        self.echanges = []
