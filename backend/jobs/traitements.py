"""Ce que fait un travailleur pour chaque genre de tâche."""
from __future__ import annotations

import threading

from backend.agents import contexte, execution, planificateur, rapprochement
from backend.domain.contexte import Ctx
from backend.domain.erreurs import ErreurMetier, Invalide
from backend.modules import cadre
from backend.storage import depot, fichiers
from backend.storage.base import transaction
from backend.storage.models import Case, Contenu, Execution, Tache, TacheDependance

from . import file
from .file import Depot, Possession


class _Refuse(Exception):
    """Possession perdue : tout ce que la transaction a écrit est annulé."""


def _ouvrir(db, p: Possession) -> tuple[Execution, Tache, Ctx]:
    run, t = db.get(Execution, p.run), db.get(Tache, p.tache)
    ctx = contexte.ouvrir(db, t, run)
    ctx.lot, ctx.origine = None, "calcul"
    return run, t, ctx


def _publier(db, p: Possession, d: Depot) -> None:
    if file.publier(db, p, d) != "publie":
        raise _Refuse


def jonction(p: Possession, annule: threading.Event) -> None:
    with transaction() as db:
        _, t, ctx = _ouvrir(db, p)
        etat, resultat, motif = rapprochement.rapprocher(ctx, t)
        file.publier(db, p, Depot(etat, resultat, motif))


def calcul(p: Possession, annule: threading.Event) -> None:
    """Recalcul d'une fiche touchée. L'écriture et la clôture sont une seule transaction : une double livraison ne refait rien."""
    with transaction() as db:
        depot.verrouiller(db, db.get(Case, p.case))
        _, t, ctx = _ouvrir(db, p)
        r = cadre.rejouer(ctx, t.parametres["fiche"], t.parametres.get("motif", "recalcul demandé"))
        resultat = {k: r[k] for k in ("code", "rev_avant", "rev_apres", "changees", "a_revoir", "erreurs")}
        incomplet = r["a_revoir"] or r["erreurs"]
        _publier(db, p, Depot("partiel" if incomplet else "reussi", resultat,
                              f"À revoir à la main : {', '.join([*r['a_revoir'], *r['erreurs']])}." if incomplet else ""))


def extraction(p: Possession, annule: threading.Event) -> None:
    """Lecture automatique, une unité à la fois, hors de toute transaction. Chaque unité lue est écrite aussitôt : une panne n'en perd qu'une."""
    from backend.documents import ocr
    from backend.documents.isolement import OCR, Douteux, isoler
    from backend.documents.revisions import nouvelle_revision
    lues, echecs = [], {}
    while True:
        with transaction() as db:
            _, t, ctx = _ouvrir(db, p)
            s = depot.source(ctx, t.parametres["source"])
            c = db.get(Contenu, s.contenu_id)
            if c.mime not in ("application/pdf", "image/png", "image/jpeg"):
                raise Invalide("La lecture automatique ne concerne que les pages PDF et les images.")
            us = ocr.en_attente(ctx, s)
            if not us:
                _clore_extraction(db, p, s.code, s.transcription_rev, lues, echecs)
                return
            u = us[0]
            langues = t.parametres.get("langues") or {"en": "eng", "fr": "fra"}.get((s.langue or ctx.case.langue or "fr")[:2], "fra+eng")
            cle, repere, texte, geometrie = (u.type, u.numero), u.repere, u.texte, u.geometrie
            demande = {"chemin": str(fichiers.ouvrir(c.chemin)), "mime": c.mime, "page": u.numero if u.type == "page" else None, "langues": langues}
        if annule.is_set():
            return
        garde = {k: v for k, v in geometrie.items() if k in ("rotation", "orientation_exif", "imprimee", "imprimee_par", "texte_sur_image")}
        try:
            r = isoler("ocr", demande, OCR)
            conf = r["confiance_min"]
            n = {"texte": r["texte"], "moteur": "tesseract", "illisible": False, "confiance": None if conf is None else conf / 100, "brut": texte or None,
                 "geometrie": {**garde, "largeur": r["largeur"], "hauteur": r["hauteur"], "unite": r["unite"], "ocr": "fait", "mots": r["mots"], "incertains": r["incertains"],
                               "revue_visuelle": r["revue"], "langues": langues, "ppp": r["ppp"]}}
            lues.append(repere)
        except Douteux as e:
            echecs[repere] = str(e)
            n = {"texte": texte, "moteur": "aucun", "confiance": None, "illisible": not texte.strip(), "geometrie": {**geometrie, "ocr": "echec", "motif": str(e)}}
        if not file.renouveler(p):
            return
        with transaction() as db:
            _, t, ctx = _ouvrir(db, p)
            nouvelle_revision(ctx, depot.source(ctx, t.parametres["source"]), {cle: n}, motif="lecture automatique", garder_humain=True)


def _clore_extraction(db, p: Possession, source: str, rev: int, lues: list[str], echecs: dict) -> None:
    """Les lectures de la même exécution qui attendaient ce texte prennent la transcription produite."""
    from sqlalchemy import select
    file.verrouiller_run(db, p.run)
    for e in db.scalars(select(Tache).join(TacheDependance, TacheDependance.tache_id == Tache.id).where(TacheDependance.parent_id == p.tache, Tache.etat == "planifie")):
        e.lot = [{**x, "rev": rev} if x.get("source") == source else x for x in e.lot]
    file.publier(db, p, Depot("partiel" if echecs else "reussi", {"source": source, "rev": rev, "lues": lues, "echecs": echecs},
                              f"{len(echecs)} unité(s) non lue(s)." if echecs else ""))


def vague(p: Possession, annule: threading.Event) -> None:
    """Prépare l'étape suivante d'une étude. Les tâches et la clôture sont une seule transaction : une double livraison n'en crée pas deux fois."""
    with transaction() as db:
        depot.verrouiller(db, db.get(Case, p.case))
        run, t, ctx = _ouvrir(db, p)
        ctx = contexte.ouvrir(db, t, run)
        ctx.lot = None
        r = planificateur.poursuivre(ctx, run, t.parametres["vague"])
        _publier(db, p, Depot("reussi", r, "" if r["etape"] else "Aucune autre étape n'avait de travail."))


TRAITEMENTS = {"agent": execution.traiter, "vague": vague, "jonction": jonction, "calcul": calcul, "extraction": extraction}


def traiter(p: Possession, annule: threading.Event) -> None:
    """Toute issue laisse une trace : refus métier expliqué, ou panne interne nommée par son seul type."""
    try:
        TRAITEMENTS[p.genre](p, annule)
    except _Refuse:
        with transaction() as db:
            file.publier(db, p, Depot("echoue"))   # consigne la réponse tardive, sans effet sur la tâche
    except ErreurMetier as e:
        with transaction() as db:
            file.publier(db, p, Depot("echoue", motif=contexte.erreur_lisible(e), issue="refus_metier", erreur=e.code))
    except Exception as e:
        file.reculer(p, f"Panne interne ({type(e).__name__}).", "panne_interne", file.Usage())
        raise
