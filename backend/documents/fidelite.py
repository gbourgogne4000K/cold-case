"""Fidélité d'un extrait tronqué. Une citation exacte mot à mot peut encore trahir son support si elle laisse la négation dehors."""
from __future__ import annotations

import re

from sqlalchemy import select

from backend.domain.contexte import Ctx
from backend.domain.erreurs import CitationInvalide
from backend.storage import depot
from backend.storage.models import Extrait, Unite

_MOT = r"(?<![\w’'])"
_MARQUES = re.compile(
    _MOT + r"(?:n[’'](?=\w)|ne\b|ni\b|sans\b|non\b|jamais\b|aucune?s?\b|nul(?:le)?\b|personne ne\b|rien\b|(?<=\s)pas\b(?!\s+(?:de la porte|à pas))|guère\b"
    r"|not\b|never\b|no\b|nothing\b|\w+n[’']t\b)", re.IGNORECASE)
_RESERVES = re.compile(_MOT + r"(?:peut-être|je crois|je pense|il me semble|sans doute|probablement|environ|à peu près|je ne sais|si\b|maybe|perhaps)", re.IGNORECASE)
_PHRASE = re.compile(r"[.!?;…»\n]+")


def _phrase(t: str, debut: int, fin: int) -> tuple[int, int]:
    """Bornes de la ou des phrases qui contiennent [debut, fin[."""
    a = max((m.end() for m in _PHRASE.finditer(t, 0, debut)), default=0)
    m = _PHRASE.search(t, max(debut, fin - 1))
    return a, m.start() if m else len(t)


def signaler_troncature(support: str, debut: int, fin: int) -> list[str]:
    """Négations et réserves présentes dans la même phrase que l'extrait, mais hors de la sélection.

    Règle proposée : l'extrait reste citable, puisque ses mots sont exacts ; l'alerte l'accompagne et montre la phrase entière.
    """
    a, b = _phrase(support, debut, fin)
    res = []
    for genre, motif in (("une négation", _MARQUES), ("une réserve", _RESERVES)):
        dehors = [m.group().strip() for m in motif.finditer(support, a, b) if m.end() <= debut or m.start() >= fin]
        if dehors:
            res.append(f"L'extrait laisse de côté {genre} de la même phrase (« {' … '.join(dict.fromkeys(dehors))} ») : « {support[a:b].strip()} ».")
    return res


def controler(ctx: Ctx, ref: str, texte: str | None = None) -> dict:
    """Résout la citation, retrouve la place du texte dans l'unité et signale ce que la coupe enlève."""
    ex = depot.citer(ctx, ref, texte)
    return {"ref": ex.ref, "texte": ex.texte, "alertes": alertes(ctx, ex, texte)}


def alertes(ctx: Ctx, ex: Extrait, texte: str | None = None) -> list[str]:
    a = ctx.db.get(Unite, ex.unite_debut)
    support = a.texte if ex.unite_debut == ex.unite_fin else ex.texte
    debut, fin = (ex.debut, ex.fin) if ex.debut is not None else (0, len(support))
    if texte is not None:
        m = re.search(r"(?<!\w)" + r"\s+".join(map(_souple, texte.strip("«» \"\u00a0\u202f").split())) + r"(?!\w)", support[debut:fin])
        if m:
            debut, fin = debut + m.start(), debut + m.end()
    return signaler_troncature(support, debut, fin)


def _souple(mot: str) -> str:
    return re.sub(r"['’]", "['’]", re.escape(mot))


def fragilite(ctx: Ctx, ref: str) -> list[dict]:
    """Mots sensibles lus avec une faible confiance dans le passage cité. Vide si le texte est natif ou corrigé à la main."""
    ex = ctx.db.scalar(select(Extrait).where(Extrait.case_id == ctx.case.id, Extrait.ref == ref))
    if ex is None:
        raise CitationInvalide(f"Passage inconnu : {ref}.", ref=ref)
    a, b = ctx.db.get(Unite, ex.unite_debut), ctx.db.get(Unite, ex.unite_fin)
    res = []
    for u in ctx.db.scalars(select(Unite).where(Unite.source_id == ex.source_id, Unite.transcription_rev == ex.transcription_rev, Unite.type == a.type,
                                                Unite.numero.between(a.numero, b.numero))):
        for r in u.geometrie.get("revue_visuelle") or []:
            if ex.debut is None or (r["debut"] < ex.fin and r["fin"] > ex.debut):
                res.append({"repere": u.repere, **r})
    return res
