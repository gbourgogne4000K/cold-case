"""Import d'une remise : mise en attente, empreinte, pièce S, unités. Idempotent par clé et par contenu."""
from __future__ import annotations

from dataclasses import dataclass
from typing import BinaryIO

import filetype
from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.storage import depot, fichiers
from backend.storage.models import Acquisition, Contenu, Couverture, Reserve, Source, Unite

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
    cle: str | None = None


def detecter(chemin, nom: str) -> str:
    """Type réel d'après les octets ; l'extension ne départage que les formats texte."""
    k = filetype.guess(str(chemin))
    if k is not None:
        return k.mime
    tete = chemin.open("rb").read(8192)
    if b"\x00" in tete:
        return "application/octet-stream"
    ext = nom.rsplit(".", 1)[-1].lower() if "." in nom else ""
    return {"csv": "text/csv", "tsv": "text/tab-separated-values", "md": "text/markdown"}.get(ext, "text/plain")


def importer(ctx: Ctx, flux: BinaryIO, d: Depot) -> dict:
    ctx.exiger(droits.ECRIRE)
    attente, sha, taille = fichiers.recevoir(ctx.case.id, flux)
    try:
        depot.verrouiller(ctx.db, ctx.case)
        if d.cle:
            a = ctx.db.scalar(select(Acquisition).where(Acquisition.case_id == ctx.case.id, Acquisition.cle == d.cle))
            if a is not None:
                s = ctx.db.get(Source, a.source_id)
                return {"source": s.code, "nouveau": False, "rejoue": True, "etat": s.etat}
        if taille == 0:
            raise Invalide("Fichier vide.")
        c = ctx.db.scalar(select(Contenu).where(Contenu.case_id == ctx.case.id, Contenu.sha256 == sha))
        if c is not None:
            s = ctx.db.scalar(select(Source).where(Source.contenu_id == c.id).order_by(Source.cree_le).limit(1))
            _acquerir(ctx, s, c, d)
            depot.evenement(ctx, "acquisition", {"source": s.code, "doublon": True})
            visible = s.id in depot.sources_visibles(ctx)
            # Un doublon d'une pièce réservée ne révèle rien de plus que sa réserve.
            return {"source": s.code, "nouveau": False, "rejoue": False, "etat": s.etat if visible else "reserve"}
        mime = detecter(attente, d.nom)
        c = Contenu(case_id=ctx.case.id, sha256=sha, taille=taille, mime=mime, chemin=fichiers.finaliser(ctx.case.id, attente))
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
        return {"source": code, "nouveau": True, "rejoue": False, "etat": s.etat, "impacts": touches}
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
    enregistrer(ctx, s, x)


def enregistrer(ctx: Ctx, s: Source, x: Extraction, *, rev: int | None = None) -> None:
    """Écrit les unités d'une transcription. Une nouvelle transcription s'ajoute ; l'ancienne reste citée telle quelle."""
    rev = rev or s.transcription_rev
    for u in x.unites:
        ctx.db.add(Unite(case_id=ctx.case.id, source_id=s.id, transcription_rev=rev, type=u.type, numero=u.numero, repere=u.repere,
                         texte=u.texte, brut=u.brut, moteur=u.moteur, confiance=u.confiance, geometrie=u.geometrie, illisible=u.illisible))
    s.support, s.etat, s.transcription_rev = x.support, x.etat, rev
    s.meta = {**s.meta, **x.meta, "attendu": x.attendu, "avertissements": x.avertissements}
    for type_ in {u.type for u in x.unites}:
        nums = sorted(u.numero for u in x.unites if u.type == type_)
        lisibles = sorted(u.numero for u in x.unites if u.type == type_ and not u.illisible)
        for etat, ns in (("recu", nums), ("indexe", lisibles)):
            for a, b in _plages(ns):
                ctx.db.add(Couverture(case_id=ctx.case.id, source_id=s.id, unite=type_, etat=etat, debut=a, fin=b,
                                      operateur="extraction", automatique=True))
    ctx.db.flush()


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
