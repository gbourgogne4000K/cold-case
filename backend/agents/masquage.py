"""Substitution des identités et masquage des détails avant toute lecture par un agent.

La concordance se lit ici pour retirer des valeurs, jamais pour les montrer. En cas de doute, l'unité entière est masquée.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import select

from backend.documents.recherche import sans_accent
from backend.domain.contexte import Ctx
from backend.storage.models import CorrespondanceIdentite, Extrait, Objet, Revision

MASQUE = "[masqué]"


_JOINT = r"[\s\-\u2010-\u2015_.,]+"   # espaces de toute sorte, traits d'union, point d'initiale, virgule de « Martelin, Jean »


def motif_nom(valeur: str) -> re.Pattern:
    """Toutes les écritures d'un même nom : accents, casse, espacement, trait d'union, et nom de famille placé devant ou derrière."""
    mots = [re.escape(m) for m in re.split(_JOINT, sans_accent(valeur).strip()) if m] or [re.escape(sans_accent(valeur))]
    ordres = {_JOINT.join(x) for x in (mots, [mots[-1], *mots[:-1]], [*mots[1:], mots[0]])}
    return re.compile(rf"(?<!\w)(?:{'|'.join(sorted(ordres))})(?!\w)", re.IGNORECASE)


def motif_passage(extrait: str) -> re.Pattern:
    """Un passage recopié, sans tenir compte des accents, de la casse, des coupures de ligne ni de la ponctuation finale."""
    return re.compile(r"\s+".join(re.escape(m) for m in (sans_accent(extrait).strip(" .,;:!?«»\"") or sans_accent(extrait)).split()), re.IGNORECASE)


@dataclass
class Masques:
    identites: list[tuple[str, str]] = field(default_factory=list)            # (valeur réelle, code), les plus longues d'abord
    zones: dict[str, list[tuple[int, str, int | None, int | None, str]]] = field(default_factory=dict)   # « S001:L02 » → (rev, texte, début, fin, mention)
    appliques: int = 0

    def unite(self, source: str, rev: int, repere: str, texte: str) -> str:
        zones = self.zones.get(f"{source}:{repere}", [])
        coupes = []
        for zrev, extrait, d, f, mention in zones:
            if d is None:
                self.appliques += 1
                return mention
            if zrev != rev:   # le texte a changé depuis la décision : on retrouve le passage, sinon on masque tout
                d = texte.find(extrait)
                if d < 0:
                    self.appliques += 1
                    return MASQUE
                f = d + len(extrait)
            coupes.append((d, f, mention))
        for d, f, mention in sorted(coupes, reverse=True):
            texte = texte[:d] + mention + texte[f:]
            self.appliques += 1
        return self.texte(texte)

    def texte(self, t: str) -> str:
        for valeur, code in self.identites:
            for m in reversed(list(motif_nom(valeur).finditer(sans_accent(t)))):
                t = t[:m.start()] + code + t[m.end():]
                self.appliques += 1
        return t

    def donnees(self, v):
        """Applique la substitution à toute chaîne d'une structure JSON."""
        if isinstance(v, str):
            return self.texte(self._zones(v))
        if isinstance(v, list):
            return [self.donnees(x) for x in v]
        return {k: self.donnees(x) for k, x in v.items()} if isinstance(v, dict) else v

    def _zones(self, t: str) -> str:
        """Un passage masqué recopié dans un objet, une fiche ou un résultat d'outil y est masqué aussi."""
        for zs in self.zones.values():
            for _, extrait, debut, _, mention in zs:
                trouves = list(motif_passage(extrait).finditer(sans_accent(t))) if len(extrait.strip()) > 1 else []
                if trouves:
                    for m in reversed(trouves):   # longueur conservée : mêmes positions dans le texte d'origine
                        t = t[:m.start()] + mention + t[m.end():]
                    self.appliques += 1
                elif debut is None and len(t.strip()) > 3 and t.strip(" .«»") in extrait:   # fragment d'une unité entièrement masquée
                    self.appliques += 1
                    return mention
        return t

    def touche(self, ref: str) -> bool:
        m = re.match(r"(S\d+)(?:@\d+)?:([^\[#]+)", ref)
        return bool(m) and f"{m[1]}:{m[2]}" in self.zones

    def retablir(self, t: str) -> str:
        """Remet la valeur du support dans une citation exacte, pour que le serveur puisse la vérifier mot à mot."""
        for valeur, code in self.identites:
            t = re.sub(rf"(?<!\w){re.escape(code)}(?!\w)", lambda _, v=valeur: v, t)
        return t


def charger(ctx: Ctx) -> Masques:
    ids = sorted(((c.valeur, c.code) for c in ctx.db.scalars(select(CorrespondanceIdentite).where(CorrespondanceIdentite.case_id == ctx.case.id))),
                 key=lambda x: -len(x[0]))
    zones: dict = {}
    # Lecture directe : une fiche de masquage s'applique même si le lot ne permet pas de la voir.
    for d in ctx.db.scalars(select(Revision.donnees).join(Objet, (Objet.id == Revision.objet_id) & (Objet.rev == Revision.rev))
                            .where(Objet.case_id == ctx.case.id, Objet.categorie == "MOD", Objet.module == "M02")):
        for z in ((d["sections"].get("3") or {}).get("sortie") or {}).get("masques", []):
            ex = ctx.db.scalar(select(Extrait).where(Extrait.case_id == ctx.case.id, Extrait.ref == z["ref"]))
            m = re.match(r"(S\d+)@(\d+):([^\[#]+)", z["ref"])
            zones.setdefault(f"{m[1]}:{m[3]}", []).append((int(m[2]), ex.texte, ex.debut, ex.fin, z["mention"]))
    return Masques(ids, zones)
