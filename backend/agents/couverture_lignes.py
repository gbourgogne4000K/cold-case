"""Ce que les agents ont vraiment fait de chaque ligne : remise, citée, contrôlée.

« Remise » vient du manifeste, donc de ce qui est parti. « Citée » vient des propositions encore debout et des éléments du registre. « Contrôlée » demande un geste humain :
une proposition approuvée, une assertion approuvée ou une plage marquée vérifiée par une personne. Une ligne remise et jamais citée n'est pas vide : elle est à relire.
"""
from __future__ import annotations

import re

from sqlalchemy import select

from backend.domain.contexte import Ctx
from backend.storage import depot
from backend.storage.models import (
    Couverture,
    Extrait,
    Lien,
    Manifeste,
    Objet,
    Proposition,
    Revision,
    Source,
    Unite,
    User,
)

ETATS = ("remise", "citee", "controlee")
_REF = re.compile(r"(S\d+)@(\d+):([^\[#]+)")


def _etendre(reperes: dict[str, int], repere: str) -> list[str]:
    """Une plage « l5-l9 » compte pour chacune de ses lignes."""
    a, _, b = repere.partition("-")
    if not b or a not in reperes or b not in reperes:
        return [repere] if repere in reperes else []
    return [r for r, n in reperes.items() if reperes[a] <= n <= reperes[b] and r[:1] == a[:1]]


def relever(ctx: Ctx, sources: list[str] | None = None) -> list[dict]:
    """Une entrée par pièce visible, avec l'état de chaque ligne de sa transcription courante."""
    from backend.agents import revue
    db, cid = ctx.db, ctx.case.id
    vis = depot.sources_visibles(ctx)
    ss = {s.code: s for s in db.scalars(select(Source).where(Source.case_id == cid, Source.id.in_(vis)).order_by(Source.code)) if sources is None or s.code in sources}
    lignes: dict[str, dict[str, int]] = {c: {} for c in ss}
    textes: dict[str, dict[str, str]] = {c: {} for c in ss}
    for c, s in ss.items():
        for u in db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev).order_by(Unite.type, Unite.numero)):
            if u.texte.strip():
                lignes[c][u.repere], textes[c][u.repere] = u.numero, u.texte
    etats: dict[str, dict[str, set[str]]] = {c: {r: set() for r in rs} for c, rs in lignes.items()}

    def marquer(ref: str, etat: str) -> None:
        m = _REF.match(ref or "")
        if m and m[1] in ss and int(m[2]) == ss[m[1]].transcription_rev:
            for r in _etendre(lignes[m[1]], m[3]):
                etats[m[1]][r].add(etat)
    for fragments in db.scalars(select(Manifeste.fragments).where(Manifeste.case_id == cid)):
        for f in fragments:
            if "ref" in f:
                marquer(f["ref"], "remise")
    caches = revue.caches(ctx)
    from .contexte import citations_de
    for p in db.scalars(select(Proposition).where(Proposition.case_id == cid, Proposition.etat.in_(("a_examiner", "approuvee", "remplacee")))):
        if p.code not in caches:
            for r in {*p.contenu.get("source_spans", []), *citations_de(p.entree or {})}:
                marquer(_entiere(r, ss), "citee")
                if p.etat == "approuvee":
                    marquer(_entiere(r, ss), "controlee")
    humains = {n for (n,) in db.execute(select(User.nom).where(User.automate.is_(False)))} | set(db.scalars(select(User.login).where(User.automate.is_(False))))
    masques = depot.objets_masques(ctx)
    for ref, etat, origine, categorie, oid in db.execute(select(Extrait.ref, Objet.etat, Revision.origine, Objet.categorie, Objet.id).join(Lien, Lien.cible_extrait == Extrait.id).join(Objet, (Objet.id == Lien.objet_id) & (Objet.rev == Lien.objet_rev))
                                                         .join(Revision, (Revision.objet_id == Objet.id) & (Revision.rev == Objet.rev)).where(Lien.case_id == cid, Lien.nature.not_in(("perimetre", "mention")))):
        if oid in masques or categorie == "J":
            continue
        marquer(ref, "citee")
        if origine == "humain" or (categorie == "A" and etat == "approuvee"):
            marquer(ref, "controlee")
    for c, s in ss.items():
        for x in db.scalars(select(Couverture).where(Couverture.source_id == s.id, Couverture.etat == "verifie", Couverture.automatique.is_(False))):
            if x.operateur in humains:
                for r, n in lignes[c].items():
                    if float(x.debut) <= n <= float(x.fin) and {"ligne": "l", "page": "p"}.get(x.unite.lower(), "") == r[:1].lower():
                        etats[c][r].add("controlee")
    res = []
    for c in ss:
        ls = [{"repere": r, "etat": next((e for e in reversed(ETATS) if e in etats[c][r]), "jamais_remise"), "texte": textes[c][r]} for r in lignes[c]]
        res.append({"source": c, "titre": ss[c].titre, "lignes": len(ls), "remises": sum(bool(etats[c][r]) for r in lignes[c]), "citees": sum("citee" in etats[c][r] for r in lignes[c]),
                    "controlees": sum("controlee" in etats[c][r] for r in lignes[c]), "jamais_citees": [r for r in lignes[c] if "citee" not in etats[c][r] and "controlee" not in etats[c][r]], "detail": ls})
    return res


def _entiere(ref: str, ss: dict) -> str:
    """« S001:l2 » désigne la transcription courante."""
    if "@" in ref or ":" not in ref:
        return ref
    c, r = ref.split(":", 1)
    return f"{c}@{ss[c].transcription_rev}:{r}" if c in ss else ref
