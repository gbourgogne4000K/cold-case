"""Import d'une remise : mise en attente, empreinte, pièce S, unités. Idempotent par clé et par contenu."""
from __future__ import annotations

from dataclasses import dataclass
from typing import BinaryIO

import filetype
from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Invalide
from backend.storage import depot, fichiers
from backend.storage.models import (
    Acquisition,
    Contenu,
    Couverture,
    Reserve,
    Source,
    Unite,
)

from .extraction import EXTRACTEURS, Extraction


@dataclass
class Depot:
    nom: str
    titre: str | None = None
    detenteur: str | None = None
    provenance: str | None = None
    cote: str | None = None
    producteur: str | None = None
    date_document: str | None = None
    langue: str | None = None
    droit: str = "indetermine"
    transmissible: bool = False
    parent: str | None = None            # code S du parent
    precedente: str | None = None        # code S de la version remplacée
    nature_version: str = "original_recu"
    reserver: bool = False
    motif_reserve: str = ""
    non_lue: bool = False                # le déposant déclare ne pas avoir pris connaissance de la pièce réservée
    cle: str | None = None


_OOXML = "application/vnd.openxmlformats-officedocument."
_BUREAUTIQUE = {
    b"word/document.xml": (_OOXML + "wordprocessingml.document", "application/vnd.ms-word.document.macroenabled.12"),
    b"xl/workbook.xml": (_OOXML + "spreadsheetml.sheet", "application/vnd.ms-excel.sheet.macroenabled.12"),
}
_EXTENSIONS = {"pdf": ("application/pdf",), "png": ("image/png",), "jpg": ("image/jpeg",), "jpeg": ("image/jpeg",),
               "docx": (_BUREAUTIQUE[b"word/document.xml"][0],), "xlsx": (_BUREAUTIQUE[b"xl/workbook.xml"][0],), "wav": ("audio/x-wav", "audio/wav"),
               "mp4": ("video/mp4", "audio/mp4", "video/x-m4v", "video/quicktime")}
_DROITS = ("public", "autorise", "restreint", "extrait", "mention", "indetermine")
NATURES = ("original_recu", "original", "reproduction", "scan", "transcription", "traduction", "extrait", "resume", "edition")


def _controler(d: Depot) -> None:
    for champ, type_ in (("droit", str), ("nature_version", str), ("transmissible", bool), ("reserver", bool), ("motif_reserve", str), ("non_lue", bool)):
        if not isinstance(getattr(d, champ), type_):
            raise Invalide("Métadonnées d'import invalides.", champ=champ)
    for champ in ("titre", "detenteur", "provenance", "cote", "producteur", "date_document", "langue", "parent", "precedente"):
        if not isinstance(getattr(d, champ), (str, type(None))):
            raise Invalide("Métadonnées d'import invalides.", champ=champ)
    if d.non_lue and not d.reserver:
        raise Invalide("La déclaration « non lue » ne concerne qu'une pièce déposée sous réserve.", champ="non_lue")
    if d.droit not in _DROITS:
        raise Invalide("Droit d'usage inconnu.", champ="droit", admis=list(_DROITS))
    if d.nature_version not in NATURES:
        raise Invalide("Nature de version inconnue.", champ="nature_version", admis=list(NATURES))
    for champ, n in (("date_document", 60), ("langue", 20)):
        if len(getattr(d, champ) or "") > n:
            raise Invalide(f"Champ trop long : {n} caractères au plus.", champ=champ)
    # Le nom d'origine n'est qu'une information : il ne sert jamais de chemin.
    d.nom = d.nom.replace("\\", "/").rsplit("/", 1)[-1].replace("\x00", "")[:300] or "sans nom"


def detecter(chemin, nom: str) -> str:
    """Type réel d'après les octets ; l'extension ne départage que les formats texte."""
    with chemin.open("rb") as f:
        tete = f.read(8192)
        f.seek(max(0, chemin.stat().st_size - (1 << 20)))
        queue = f.read()
    if tete.startswith(b"PK\x03\x04"):
        # Le sommaire du zip est en fin de fichier : on y lit le genre du document sans rien décompresser.
        for cle, mime in _BUREAUTIQUE.items():
            if cle in queue:
                macros = b"vbaProject.bin" in queue
                return mime[1] if macros else mime[0]
        return "application/zip"
    if b"%PDF-" in tete[:1024]:
        return "application/pdf"
    k = filetype.guess(tete)
    if k is not None:
        return k.mime
    if b"\x00" in tete:
        return "application/octet-stream"
    ext = nom.rsplit(".", 1)[-1].lower() if "." in nom else ""
    return {"csv": "text/csv", "tsv": "text/tab-separated-values", "md": "text/markdown"}.get(ext, "text/plain")


def importer(ctx: Ctx, flux: BinaryIO, d: Depot) -> dict:
    ctx.exiger(droits.ECRIRE)
    _controler(d)
    attente, sha, taille = fichiers.recevoir(ctx.case.id, flux)
    try:
        depot.verrouiller(ctx.db, ctx.case)
        if d.cle:
            a = ctx.db.scalar(select(Acquisition).where(Acquisition.case_id == ctx.case.id, Acquisition.cle == d.cle))
            if a is not None:
                s, deja = ctx.db.get(Source, a.source_id), ctx.db.get(Contenu, a.contenu_id)
                if a.par != (ctx.user.id if ctx.user else None) or deja is None or deja.sha256 != sha:
                    raise Conflit("Cette clé d'idempotence a déjà servi pour un autre dépôt. Employez une nouvelle clé.")
                return {"source": s.code, "nouveau": False, "rejoue": True, "etat": s.etat}
        if taille == 0:
            raise Invalide("Fichier vide.")
        c = ctx.db.scalar(select(Contenu).where(Contenu.case_id == ctx.case.id, Contenu.sha256 == sha))
        jumelles = list(ctx.db.scalars(select(Source).where(Source.contenu_id == c.id).order_by(Source.cree_le))) if c is not None else []
        s = next((x for x in jumelles if x.id in depot.sources_visibles(ctx) or (x.etat in ("quarantaine", "retire") and x.id not in ctx._secretes)), None)
        if s is not None:
            _acquerir(ctx, s, c, d)
            depot.evenement(ctx, "acquisition", {"source": s.code, "doublon": True})
            r = {"source": s.code, "nouveau": False, "rejoue": False, "etat": s.etat}
            if s.etat == "retire":
                r["avertissements"] = [f"{s.code} a été retirée du dossier. Seul un responsable peut la rétablir."]
            elif d.reserver and s.etat != "quarantaine":
                r["avertissements"] = [f"Ces octets sont déjà lisibles dans {s.code} : la réserve demandée n'a pas d'effet."]
            return r
        # Les mêmes octets sont dans une pièce confidentielle pour ce déposant : le dépôt suit son cours, sans le lui dire.
        # Il connaît donc ce contenu, ce que le gel d'une prédiction doit savoir.
        for x in jumelles:
            if not d.non_lue:
                depot.constater_ouverture(ctx, x.id)
        if c is None:
            c = Contenu(case_id=ctx.case.id, sha256=sha, taille=taille, mime=detecter(attente, d.nom), chemin=fichiers.finaliser(ctx.case.id, attente))
            ctx.db.add(c)
            ctx.db.flush()
        code = depot.prochain_code(ctx.db, ctx.case.id, "S", Source, Source.code)
        s = Source(case_id=ctx.case.id, code=code, titre=d.titre or d.nom, contenu_id=c.id, cote=d.cote, producteur=d.producteur,
                   date_document=d.date_document, langue=d.langue, droit=d.droit, transmissible=d.transmissible,
                   nature_version=d.nature_version, etat="reserve" if d.reserver else "recu", meta={},
                   parent_id=depot.source(ctx, d.parent).id if d.parent else None,
                   precedente_id=depot.source(ctx, d.precedente).id if d.precedente else None)
        ctx.db.add(s)
        ctx.db.flush()
        _acquerir(ctx, s, c, d)
        if d.reserver:
            # Aucune extraction, aucun index, aucun titre révélateur avant la révélation.
            r = Reserve(case_id=ctx.case.id, source_id=s.id, motif=d.motif_reserve,
                        code=depot.prochain_code(ctx.db, ctx.case.id, "R", Reserve, Reserve.code))
            ctx.db.add(r)
            ctx.db.flush()
            if not d.non_lue:
                depot.constater_ouverture(ctx, s.id)
            depot.avancer_revision(ctx)
            # La décision nomme la réserve, jamais la pièce, son titre ni le motif saisi.
            depot.journaliser(ctx, objet=r.code, avant=None, apres="reservee", motif="mise en réserve d'une pièce",
                              decision="dépôt déclaré sans lecture du contenu" if d.non_lue else "contenu réputé connu du déposant")
            depot.evenement(ctx, "reserve", {"reserve": r.code})
            ctx.oublier_droits()
            return {"source": code, "nouveau": True, "rejoue": False, "etat": "reserve", "reserve": r.code}
        ctx.oublier_droits()
        indexer(ctx, s)
        depot.avancer_revision(ctx)
        depot.journaliser(ctx, objet=code, avant=None, apres=s.etat, motif="import")
        touches = []
        if s.precedente_id:
            touches = depot.propager(ctx, source_id=s.precedente_id, motif=f"{d.precedente} remplacée par {code}")
        return {"source": code, "nouveau": True, "rejoue": False, "etat": s.etat, "impacts": touches,
                "avertissements": s.meta.get("avertissements", [])}
    finally:
        attente.unlink(missing_ok=True)


def _acquerir(ctx: Ctx, s: Source, c: Contenu, d: Depot) -> None:
    ctx.db.add(Acquisition(case_id=ctx.case.id, source_id=s.id, contenu_id=c.id, nom_fichier=d.nom, detenteur=d.detenteur,
                           provenance=d.provenance, cle=d.cle, par=ctx.user.id if ctx.user else None))
    ctx.db.flush()


def indexer(ctx: Ctx, s: Source) -> None:
    c = ctx.db.get(Contenu, s.contenu_id)
    f = EXTRACTEURS.get(c.mime)
    x = f(fichiers.ouvrir(c.chemin)) if f else Extraction("inconnu", [], "non_reconnu", avertissements=[f"Format non pris en charge : {c.mime}."])
    nom = ctx.db.scalar(select(Acquisition.nom_fichier).where(Acquisition.source_id == s.id).order_by(Acquisition.cree_le).limit(1)) or ""
    ext = nom.rsplit(".", 1)[-1].lower() if "." in nom else ""
    if c.mime not in _EXTENSIONS.get(ext, (c.mime,)):
        x.avertissements.append(f"Le nom annonce « .{ext} », les octets sont de type {c.mime}. Le type réel a été retenu.")
    enregistrer(ctx, s, x)


def enregistrer(ctx: Ctx, s: Source, x: Extraction, *, rev: int | None = None) -> None:
    """Écrit les unités d'une transcription. Une nouvelle transcription s'ajoute ; l'ancienne reste citée telle quelle."""
    rev = rev or s.transcription_rev
    for u in x.unites:
        ctx.db.add(Unite(case_id=ctx.case.id, source_id=s.id, transcription_rev=rev, type=u.type, numero=u.numero, repere=u.repere,
                         texte=_propre(u.texte), brut=_propre(u.brut), moteur=u.moteur, confiance=u.confiance, geometrie=u.geometrie, illisible=u.illisible))
    s.support, s.etat, s.transcription_rev = x.support, x.etat, rev
    if x.etat == "quarantaine":
        ctx.oublier_droits()
    s.meta = {**s.meta, **x.meta, "attendu": x.attendu, "avertissements": x.avertissements}
    for type_ in {u.type for u in x.unites}:
        nums = sorted(u.numero for u in x.unites if u.type == type_)
        lisibles = sorted(u.numero for u in x.unites if u.type == type_ and not u.illisible and u.moteur != "aucun")
        for etat, ns in (("recu", nums), ("indexe", lisibles)):
            for a, b in _plages(ns):
                ctx.db.add(Couverture(case_id=ctx.case.id, source_id=s.id, unite=type_, etat=etat, debut=a, fin=b,
                                      operateur="extraction", automatique=True))
    ctx.db.flush()


def _propre(t: str | None) -> str | None:
    """PostgreSQL refuse le caractère nul et les demi-codets isolés. Ils deviennent visibles au lieu de faire échouer l'import."""
    return t if t is None else t.replace("\x00", "\ufffd").encode("utf-8", "replace").decode()


def _plages(ns: list[int]) -> list[tuple[int, int]]:
    res: list[list[int]] = []
    for n in ns:
        if res and n == res[-1][1] + 1:
            res[-1][1] = n
        else:
            res.append([n, n])
    return [(a, b) for a, b in res]


def reveler(ctx: Ctx, code_reserve: str) -> dict:
    """Ouverture explicite d'une pièce réservée. Exige que le test lié, s'il existe, soit gelé."""
    from sqlalchemy import func

    from backend.domain.erreurs import EnAttente, Introuvable
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    r = ctx.db.scalar(select(Reserve).where(Reserve.case_id == ctx.case.id, Reserve.code == code_reserve))
    if r is None:
        raise Introuvable("Réserve introuvable.")
    if r.etat == "revelee":
        return {"reserve": r.code, "source": ctx.db.get(Source, r.source_id).code, "deja": True, "impacts": []}
    if r.test_code is None:
        raise EnAttente("Aucune prédiction n'est rattachée à cette pièce. Gelez un test qui la vise avant de l'ouvrir.")
    if depot.objet(ctx, r.test_code).objet.etat != "gele":
        raise EnAttente(f"La prédiction {r.test_code} n'est pas gelée.")
    s = ctx.db.get(Source, r.source_id)
    r.etat, r.revelee_le, r.revelee_par = "revelee", func.now(), ctx.user.id
    s.etat = "recu"
    ctx.db.flush()
    ctx.oublier_droits()
    indexer(ctx, s)
    depot.avancer_revision(ctx)
    depot.journaliser(ctx, objet=s.code, avant="reserve", apres=s.etat, motif=f"révélation de {r.code} après gel de {r.test_code}")
    t = depot.objet(ctx, r.test_code)
    touches = depot.propager(ctx, objet_id=t.objet.id, motif=f"{s.code} révélée")
    depot.evenement(ctx, "revelation", {"reserve": r.code, "source": s.code})
    return {"reserve": r.code, "source": s.code, "deja": False, "impacts": touches}
