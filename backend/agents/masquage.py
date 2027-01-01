"""Substitution des identités et masquage des détails avant toute lecture par un agent.

La concordance se lit ici pour retirer des valeurs, jamais pour les montrer. En cas de doute, l'unité entière est masquée.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import select

from backend.documents.recherche import sans_accent
from backend.domain.contexte import Ctx
from backend.storage.models import CorrespondanceIdentite, Extrait, Objet, Revision

from .reperage import remplacer

MASQUE = "[masqué]"


def motif_passage(extrait: str) -> re.Pattern:
    """Un passage recopié, sans tenir compte des accents, de la casse, des coupures de ligne ni de la ponctuation finale."""
    return re.compile(r"\s+".join(re.escape(m) for m in (sans_accent(extrait).strip(" .,;:!?«»\"") or sans_accent(extrait)).split()), re.IGNORECASE)


@dataclass
class Masques:
    identites: list[tuple[str, str]] = field(default_factory=list)            # (valeur réelle, code), les plus longues d'abord
    zones: dict[str, list[tuple[int, str, int | None, int | None, str]]] = field(default_factory=dict)   # « S001:L02 » → (rev, texte, début, fin, mention)
    appliques: int = 0
    garde: Callable | None = None                                             # dernier regard sur ce qui retourne au modèle pendant une tâche
    principales: dict[str, str] = field(default_factory=dict)                 # code → forme principale
    _lus: list[tuple[str, str, list[tuple[int, int, int, int]]]] = field(default_factory=list)   # passage montré, passage réel, (début, fin) montrés puis réels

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
        montre, coupes = self._coder(texte)
        if coupes:
            self._lus.append((montre, texte, coupes))
        return montre

    def texte(self, t: str) -> str:
        return self._coder(t)[0]

    def _coder(self, t: str) -> tuple[str, list[tuple[int, int, int, int]]]:
        """Remplace les noms par leurs codes, les formes longues d'abord, et garde l'endroit de chacun."""
        res, coupes = remplacer(t, self.identites)
        self.appliques += len(coupes)
        return res, coupes

    def donnees(self, v):
        """Applique la substitution à toute chaîne d'une structure JSON, clés comprises."""
        v = self._donnees(v)
        return self.garde(v) if self.garde else v

    def _donnees(self, v):
        if isinstance(v, str):
            return self.texte(self._zones(v))
        if isinstance(v, list):
            return [self._donnees(x) for x in v]
        if not isinstance(v, dict):
            return v
        res = {}
        for k, x in v.items():
            c = n = self.texte(k) if isinstance(k, str) else k
            i = 2
            while n in res:   # deux écritures d'un même nom en clé : aucune n'est perdue
                n, i = f"{c} ({i})", i + 1
            res[n] = self._donnees(x)
        return res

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
        """Remet les mots du support dans une citation exacte, pour que le serveur puisse la vérifier mot à mot. Un même code peut couvrir plusieurs écritures :
        on reprend celle du passage cité, et à défaut la forme principale."""
        for montre, origine, coupes in self._lus:
            d = montre.find(t)
            if d < 0 or not any(a < d + len(t) and d < b for a, b, _, _ in coupes):
                continue
            f = d + len(t)
            if any(a < d < b or a < f < b for a, b, _, _ in coupes):   # un code coupé en deux n'est pas une citation
                continue
            avant = [c for c in coupes if c[1] <= d]
            jusque = [c for c in coupes if c[1] <= f]
            return origine[d + (avant[-1][3] - avant[-1][1] if avant else 0):f + (jusque[-1][3] - jusque[-1][1] if jusque else 0)]
        faits = set()
        for valeur, code in self.identites:
            if code not in faits:
                faits.add(code)
                reel = self.principales.get(code, valeur)
                t = re.sub(rf"(?<!\w){re.escape(code)}(?!\w)", lambda _, v=reel: v, t)
        return t


SUITE = "~"   # « P-01~2 » : deuxième écriture du même nom, montrée sous le même code P-01


def charger(ctx: Ctx) -> Masques:
    lignes = [(c.valeur, c.code) for c in ctx.db.scalars(select(CorrespondanceIdentite).where(CorrespondanceIdentite.case_id == ctx.case.id))]
    ids = sorted(((v, c.split(SUITE)[0]) for v, c in lignes), key=lambda x: (-len(x[0]), x))
    zones: dict = {}
    # Lecture directe : une fiche de masquage s'applique même si le lot ne permet pas de la voir.
    for d in ctx.db.scalars(select(Revision.donnees).join(Objet, (Objet.id == Revision.objet_id) & (Objet.rev == Revision.rev))
                            .where(Objet.case_id == ctx.case.id, Objet.categorie == "MOD", Objet.module == "M02")):
        for z in ((d["sections"].get("3") or {}).get("sortie") or {}).get("masques", []):
            ex = ctx.db.scalar(select(Extrait).where(Extrait.case_id == ctx.case.id, Extrait.ref == z["ref"]))
            m = re.match(r"(S\d+)@(\d+):([^\[#]+)", z["ref"])
            zones.setdefault(f"{m[1]}:{m[3]}", []).append((int(m[2]), ex.texte, ex.debut, ex.fin, z["mention"]))
    return Masques(ids, zones, principales={c: v for v, c in lignes if SUITE not in c})
