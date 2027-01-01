"""Préparer une image pour les agents : masquer, montrer le résultat exact, faire confirmer par une personne, garder une pièce dérivée.

La pièce dérivée est la seule forme sous laquelle une image peut partir. Sa fiche garde l'original, la page, les rectangles, la personne et l'empreinte des octets
vérifiés. L'original n'est jamais modifié. S'il est retiré, effacé, restreint ou remplacé, l'image préparée suit.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import io

from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Interdit, Invalide
from backend.storage import depot, fichiers
from backend.storage.models import Contenu, Source

from .extraction import Extraction, UniteExtraite
from .isolement import Douteux, isoler

CONFIRMATION = "J'ai vérifié qu'aucun visage, nom ni plaque ne reste visible."
MIMES = ("image/png", "image/jpeg", "application/pdf")
TRANSMISSIBLES = frozenset({"public", "autorise", "extrait"})
REPERE = "img1"
PERSONNE = "Seule une personne peut confirmer qu'aucun visage, nom ni plaque ne reste visible. Ce compte est utilisé par une IA."


def _rendre(ctx: Ctx, code: str, page: int | None, masques: list[dict]) -> tuple[Source, bytes, dict]:
    ctx.exiger(droits.ECRIRE)
    s = depot.source(ctx, code)
    c = ctx.db.get(Contenu, s.contenu_id)
    if c is None or c.mime not in MIMES:
        raise Invalide("Seules une image et une page de PDF se préparent pour les agents.")
    if (c.mime == "application/pdf") != (page is not None):
        raise Invalide("Indiquez la page du PDF à préparer." if page is None else "Cette image n'a pas de page.", champ="page")
    depot.constater_ouverture(ctx, s.id)
    try:
        r = isoler("preparer", {"chemin": str(fichiers.ouvrir(c.chemin)), "mime": c.mime, "page": page, "masques": masques})
    except Douteux as e:
        raise Invalide(str(e)) from None
    return s, base64.b64decode(r["png"]), r


def apercevoir(ctx: Ctx, code: str, page: int | None, masques: list[dict]) -> dict:
    """L'image exacte qui serait gardée avec ces rectangles. Rien n'est écrit."""
    _, png, r = _rendre(ctx, code, page, masques)
    return {"image": r["png"], "largeur": r["largeur"], "hauteur": r["hauteur"], "empreinte": hashlib.sha256(png).hexdigest()}


def enregistrer(ctx: Ctx, code: str, page: int | None, masques: list[dict], empreinte: str, droit: str, transmissible: bool) -> dict:
    """Garde l'image vue par la personne qui confirme. Les choix de droit viennent d'elle, jamais de l'original."""
    from .importer import Depot, _acquerir
    from .importer import enregistrer as ecrire
    ctx.exiger(droits.ECRIRE)
    if ctx.automate:
        raise Interdit(PERSONNE)
    if transmissible:
        ctx.exiger(droits.DECIDER)
        if droit not in TRANSMISSIBLES:
            raise Invalide(f"Une pièce au droit « {droit} » ne peut pas être transmissible.", champ="droit")
    source, png, r = _rendre(ctx, code, page, masques)
    attente, sha, taille = fichiers.recevoir(ctx.case.id, io.BytesIO(png))
    try:
        if sha != empreinte:
            raise Conflit("L'image a changé depuis que vous l'avez vérifiée. Regardez-la de nouveau avant de confirmer.")
        depot.verrouiller(ctx.db, ctx.case)
        c = ctx.db.scalar(select(Contenu).where(Contenu.case_id == ctx.case.id, Contenu.sha256 == sha))
        if c is None:
            c = Contenu(case_id=ctx.case.id, sha256=sha, taille=taille, mime="image/png", chemin=fichiers.finaliser(ctx.case.id, attente))
            ctx.db.add(c)
            ctx.db.flush()
        titre = f"Image préparée de {source.code}" + (f", page {page}" if page else "")
        # Toujours une pièce neuve : chaque confirmation garde sa trace, même si deux images sont identiques.
        s = Source(case_id=ctx.case.id, code=depot.prochain_code(ctx.db, ctx.case.id, "S", Source, Source.code), titre=titre, contenu_id=c.id, droit=droit, transmissible=transmissible,
                   nature_version="reproduction", etat="recu", parent_id=source.id, restreinte_a=source.restreinte_a,
                   meta={"preparation": {"original": source.code, "page": page, "masques": masques, "par": ctx.signature, "le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                                         "confirmation": CONFIRMATION, "sha256": sha, "dossier": str(ctx.case.id)}})
        ctx.db.add(s)
        ctx.db.flush()
        _acquerir(ctx, s, c, Depot(nom=f"{source.code}-preparee.png"))
        geo = {"largeur": r["largeur"], "hauteur": r["hauteur"], "unite": "px", "ocr": "sans_objet"}
        ecrire(ctx, s, Extraction("image", [UniteExtraite("image", 1, REPERE, moteur="aucun", geometrie=geo)], "pret", {"image": 1}))
        ctx.oublier_droits()
        depot.avancer_revision(ctx)
        depot.journaliser(ctx, objet=s.code, avant=None, apres=s.etat, motif=f"{titre}, {len(masques)} rectangle(s) noir(s). {CONFIRMATION}", decision="image préparée pour les agents")
        return {"source": s.code, "original": source.code, "droit": s.droit, "transmissible": s.transmissible, "empreinte": sha}
    finally:
        attente.unlink(missing_ok=True)


def derivees(ctx: Ctx, s: Source) -> list[Source]:
    """Images préparées à partir de cette pièce, et celles préparées à partir de ces images. La fiche de préparation fait foi, pas la parenté, qui se corrige."""
    res, pile = [], [s.code]
    while pile:
        for x in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id, Source.meta["preparation"]["original"].astext == pile.pop()).order_by(Source.code)):
            res.append(x)
            pile.append(x.code)
    return sorted(res, key=lambda x: (len(x.code), x.code))


def original(ctx: Ctx, s: Source) -> Source | None:
    """Sans égard aux droits : sert à refuser, jamais à montrer."""
    p = s.meta.get("preparation")
    return ctx.db.scalar(select(Source).where(Source.case_id == ctx.case.id, Source.code == p["original"]).execution_options(populate_existing=True)) if p else None


def refus(ctx: Ctx, s: Source) -> str | None:
    """Pourquoi cette image ne peut pas partir, ou rien. Une image que personne n'a vérifiée ici, dans cet état, ne part pas."""
    p = s.meta.get("preparation")
    if not isinstance(p, dict):
        return "image non préparée. Ouvrez-la et choisissez « Préparer pour les agents »"
    if p.get("dossier") != str(ctx.case.id):
        return "image vérifiée dans un autre dossier. Préparez-la de nouveau ici"
    c = ctx.db.get(Contenu, s.contenu_id) if s.contenu_id else None
    if c is None or c.sha256 != p.get("sha256"):
        return "l'image n'est plus celle qui a été vérifiée"
    o = original(ctx, s)
    if o is None:
        return "l'original n'est plus dans le dossier"
    while o is not None:
        if o.etat in (*depot.HORS_CIRCUIT, "reserve"):
            return "l'original n'est plus dans le dossier"
        if ctx.db.scalar(select(Source.id).where(Source.precedente_id == o.id, Source.etat.not_in((*depot.HORS_CIRCUIT, "reserve"))).limit(1)):
            return "l'original a une version plus récente. Préparez de nouveau l'image à partir d'elle"
        o = original(ctx, o)
    return None
