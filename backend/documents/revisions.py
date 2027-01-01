"""Révisions de transcription : une lecture automatique ou une correction s'ajoute, l'ancienne transcription reste citable."""
from __future__ import annotations

import re

from sqlalchemy import func, insert, literal, select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.storage import depot
from backend.storage.models import (
    Couverture,
    Extrait,
    Lien,
    Objet,
    OperationMethode,
    Source,
    Unite,
)

from .plages_source import groupes

_CHAMPS = ("type", "numero", "repere", "texte", "brut", "moteur", "confiance", "geometrie", "illisible")


def nouvelle_revision(ctx: Ctx, s: Source, changees: dict[tuple[str, int], dict], *, motif: str, garder_humain: bool = False) -> dict:
    """Recopie la transcription courante en remplaçant les unités `changees` (clé : type et numéro)."""
    depot.verrouiller(ctx.db, ctx.case)
    ctx.db.refresh(s)
    base = s.transcription_rev
    if garder_humain:
        # Une correction saisie pendant la lecture automatique l'emporte sur celle-ci.
        humaines = {tuple(x) for x in ctx.db.execute(select(Unite.type, Unite.numero).where(
            Unite.source_id == s.id, Unite.transcription_rev == base, Unite.moteur == "correction"))}
        changees = {k: v for k, v in changees.items() if k not in humaines}
    if not changees:
        return {"rev": base, "impacts": []}
    rev = (ctx.db.scalar(select(func.max(Unite.transcription_rev)).where(Unite.source_id == s.id)) or base) + 1
    cles = [getattr(Unite, k) for k in _CHAMPS]
    ctx.db.execute(insert(Unite).from_select(
        ["id", "case_id", "source_id", "transcription_rev", *_CHAMPS],
        select(func.gen_random_uuid(), Unite.case_id, Unite.source_id, literal(rev), *cles).where(Unite.source_id == s.id, Unite.transcription_rev == base)))
    for (type_, numero), v in changees.items():
        u = ctx.db.scalar(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == rev, Unite.type == type_, Unite.numero == numero))
        for k, x in v.items():
            setattr(u, k, x.replace("\x00", "\ufffd") if isinstance(x, str) else x)
    s.transcription_rev = rev
    ctx.db.flush()
    for type_ in {t for t, _ in changees}:
        nums = sorted(n for (t, n), v in changees.items() if t == type_ and not v.get("illisible") and v["moteur"] != "aucun")
        for a, b in groupes(nums):
            ctx.db.add(Couverture(case_id=ctx.case.id, source_id=s.id, unite=type_, etat="indexe", debut=a, fin=b,
                                  operateur=motif, automatique=True))
    _etat(ctx, s)
    depot.avancer_revision(ctx)
    depot.journaliser(ctx, objet=s.code, avant=f"transcription {base}", apres=f"transcription {rev}", motif=motif)
    touches = impacter(ctx, s, set(changees), f"{s.code} : transcription {rev} ({motif})")
    return {"rev": rev, "impacts": touches}


def _etat(ctx: Ctx, s: Source) -> None:
    """« Partiel » tant qu'une unité attend une lecture ou reste illisible."""
    geos = list(ctx.db.execute(select(Unite.geometrie, Unite.illisible, Unite.repere).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev)))
    attente = [r for g, i, r in geos if g.get("ocr") == "en_attente" or g.get("transcription") == "a_faire" or i]
    if s.etat in ("pret", "partiel", "illisible"):
        s.etat = "partiel" if attente else "pret"
    s.meta = {**s.meta, "a_lire": len(attente), "revue_visuelle": [r for g, _, r in geos if g.get("revue_visuelle")],
              "avertissements": [a for a in s.meta.get("avertissements", []) if attente or "en attente" not in a and "Aucune transcription" not in a]}
    ctx.db.flush()


def impacter(ctx: Ctx, s: Source, unites: set[tuple[str, int]], motif: str) -> list[str]:
    """Marque ce qui cite une unité modifiée, ce qui dépend de la pièce entière, et leurs descendants. Le reste est épargné."""
    touches: dict = {}
    q = (select(Lien.objet_id, Lien.cible_extrait).join(Objet, (Objet.id == Lien.objet_id) & (Objet.rev == Lien.objet_rev))
         .where(Lien.case_id == ctx.case.id, Lien.cible_source == s.id, Objet.categorie != "J"))
    for oid, ex_id in ctx.db.execute(q):
        if ex_id is not None:
            ex = ctx.db.get(Extrait, ex_id)
            a, b = ctx.db.get(Unite, ex.unite_debut), ctx.db.get(Unite, ex.unite_fin)
            if not any(t == a.type and a.numero <= n <= b.numero for t, n in unites):
                continue
        touches[oid] = ctx.db.get(Objet, oid)
    codes = set()
    for oid, o in touches.items():
        o.a_reexaminer, o.motif_reexamen = True, motif
        codes.add(o.code)
        codes |= set(depot.propager(ctx, objet_id=oid, motif=motif))
    for e in ctx.db.scalars(select(OperationMethode).where(OperationMethode.case_id == ctx.case.id, OperationMethode.etat.in_(("realisee", "partielle")))):
        if any(x.split("#")[0] in codes for x in e.sorties):
            e.etat, e.motif, e.modifie_le = "a_reexaminer", motif, func.now()
    if codes:
        depot.evenement(ctx, "impacts", {"codes": sorted(codes)})
    ctx.db.flush()
    return sorted(codes)


def corriger(ctx: Ctx, source: str, repere: str, texte: str, motif: str, rev_base: int | None = None) -> dict:
    """Correction ou confirmation humaine d'une unité, après contrôle sur l'image ou le son. Crée une révision de transcription."""
    from backend.domain.erreurs import Conflit
    ctx.exiger(droits.ECRIRE)
    if len(re.sub(r"\s", "", motif)) < 3:
        raise Invalide("Une correction exige un motif : ce qui a été contrôlé, et sur quel support.")
    depot.verrouiller(ctx.db, ctx.case)
    s = depot.source(ctx, source)
    ctx.db.refresh(s)
    if rev_base is not None and rev_base != s.transcription_rev:
        raise Conflit("La transcription a changé depuis votre lecture.", rev_base=rev_base, rev_courante=s.transcription_rev)
    u = ctx.db.scalar(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev, Unite.repere == repere))
    if u is None:
        raise Invalide(f"Unité {repere} inconnue dans {s.code}.")
    texte = texte.strip()
    identique = texte == u.texte
    if identique and not u.geometrie.get("revue_visuelle") and not u.geometrie.get("incertains"):
        raise Invalide("Le texte proposé est identique et rien n'était à confirmer.")
    # Les rectangles de mots ne valent que pour le texte lu : ils tombent dès que le texte change.
    geo = {k: v for k, v in u.geometrie.items() if k not in ("revue_visuelle", "incertains", "ocr", "transcription", *(() if identique else ("mots", "cellules")))}
    geo["revue"] = {"par": ctx.user.nom if ctx.user else ctx.origine, "motif": motif, "confirme": identique, "moteur_precedent": u.moteur,
                    "depuis_rev": s.transcription_rev}
    r = nouvelle_revision(ctx, s, {(u.type, u.numero): {"texte": texte, "moteur": "correction", "confiance": None, "geometrie": geo,
                                                       "illisible": not texte, "brut": u.texte}}, motif=f"correction de {repere} : {motif}"[:200])
    return {"source": s.code, "repere": repere, "avant": u.texte, "apres": texte, "confirme": identique, "etat": s.etat, **r}
