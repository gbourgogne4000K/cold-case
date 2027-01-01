"""Vie d'une tentative d'agent : départ vérifié, appels hors transaction, réception contrôlée, promotion revérifiée."""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domain.contexte import Ctx
from backend.domain.erreurs import ErreurMetier, Interdit
from backend.jobs import file
from backend.jobs.file import Depot, Possession, Usage
from backend.storage import depot
from backend.storage.base import transaction
from backend.storage.models import (
    Case,
    Execution,
    Exposition,
    Manifeste,
    Proposition,
    Source,
    Tache,
    Tentative,
)

from . import contexte, contrat, envoi, outils, provisoire, reconnaissance
from .fournisseurs import (
    Definitive,
    ImageJointe,
    IssueInconnue,
    LimiteAtteinte,
    Passagere,
    Requete,
    creer,
    reglage,
)


class _Arret(Exception):
    """Fin nommée d'une tentative, avant ou après l'appel."""

    def __init__(self, etat: str, motif: str, issue: str):
        super().__init__(motif)
        self.etat, self.motif, self.issue = etat, motif, issue


@dataclass
class _Depart:
    atelier: outils.Atelier
    fournisseur: object
    requete: Requete
    operations: list[str]
    appels_max: int
    jetons_max: int
    distant: bool
    rejouable: bool
    perime: _Arret | None = None   # entrées changées pendant l'appel : la réponse sera gardée, sans être proposée


def traiter(p: Possession, annule: threading.Event) -> None:
    usage = Usage()
    try:
        d = _depart(p)
        sortie, validees = _dialoguer(p, d, annule, usage)
    except _Arret as a:
        _deposer(p, Depot(a.etat, motif=a.motif, issue=a.issue, erreur=a.motif, usage=usage))
    except LimiteAtteinte as e:
        file.suspendre_sur_limite(p, str(e), usage)
    except Passagere as e:
        file.reculer(p, str(e), "erreur_passagere", usage)
    except Definitive as e:
        _deposer(p, Depot("echoue", motif=str(e), issue="erreur_definitive", erreur=str(e), usage=usage))
    except IssueInconnue as e:
        file.rapprocher(p, str(e), usage)
    else:
        promouvoir(p, d, sortie, validees, usage)


def _deposer(p: Possession, d: Depot) -> None:
    with transaction() as db:
        file.publier(db, p, d)


def _charger(db: Session, p: Possession) -> tuple[Execution, Tache, Ctx]:
    run, t = db.get(Execution, p.run), db.get(Tache, p.tache)
    try:
        ctx = contexte.ouvrir(db, t, run)
    except ErreurMetier:
        raise _Arret("trop_ancien", "L'accès au dossier a été retiré à la personne qui a lancé cette tâche.", "acces_retire") from None
    if m := contexte.perimes(ctx, t.lot):
        raise _Arret("trop_ancien", "Entrées changées : " + " ; ".join(m) + ".", "entrees_changees")
    return run, t, ctx


def _depart(p: Possession) -> _Depart:
    with transaction() as db:
        run, t, ctx = _charger(db, p)
        nom = t.parametres.get("fournisseur")
        if not nom:
            raise _Arret("attente_entree", "Aucun fournisseur : travail manuel.", "sans_fournisseur")
        r = reglage(db, nom)
        if t.parametres.get("modele") and r.get("modele") != t.parametres["modele"]:
            raise _Arret("attente_entree", "Le modèle configuré a changé depuis le plan. Relancez avec un nouveau plan.", "configuration_changee")
        parametres = dict(t.parametres)
        if "simulation" in parametres:
            parametres["simulation"] = {**parametres["simulation"], "tentative": p.numero}
        f = creer(nom, r, parametres, fictif=ctx.case.fictif)
        try:
            c = contexte.construire(ctx, t, run)
            if f.distant:
                envoi.controler_depart(ctx, run, t, c)
                if not ctx.case.fictif:
                    c.masques.garde = envoi.garder(ctx.case.id, c.masques)
        except Interdit as e:
            raise _Arret("attente_entree", e.message, "envoi_refuse") from None
        except ErreurMetier as e:
            raise _Arret("echoue", contexte.erreur_lisible(e), "contexte_refuse") from None
        permis = tuple(o for o in t.parametres.get("outils", c.role.outils) if o in c.role.outils)
        b = c.contrat["budget"]
        q = c.requete()
        db.add(Manifeste(case_id=ctx.case.id, tache_id=t.id, tentative=p.numero, empreinte=c.empreinte(),
                         fragments=[{"ref": x, **({"montre": a} if a != x else {})} for x, a in [*((y.ref, y.alias) for y in c.passages), *((z, z) for z in c.fragments if ":" not in z)]]
                         + [{"ref": x.ref, **({"montre": x.alias} if x.alias != x.ref else {}), "image": x.empreinte} for x in c.images],
                         requete=q if ctx.case.fictif else None))
        lecteur = f"{t.role}:{run.code}:{t.code}"
        connues = set(db.scalars(select(Exposition.source_id).where(Exposition.case_id == ctx.case.id, Exposition.lecteur == lecteur)))
        for s in db.scalars(select(Source).where(Source.case_id == ctx.case.id, Source.code.in_(contexte.sources_du_lot(t.lot)))):
            if s.id not in connues:
                db.add(Exposition(case_id=ctx.case.id, lecteur=lecteur, source_id=s.id, objet=t.code, statut="constatee"))
        tent = db.scalar(select(Tentative).where(Tentative.tache_id == t.id, Tentative.numero == p.numero))
        tent.modele, tent.version_role = f.modele, c.role.version
        return _Depart(outils.Atelier(c, permis), f, Requete(q["consignes"], q["contrat"], q["donnees"], contrat.schema_sortie(), outils.decrire(permis),
                                                            b["max_output_tokens"], b["deadline_seconds"], tuple(ImageJointe(x.alias, x.octets) for x in c.images)), list(t.operations), t.appels_max, t.jetons_max, f.distant, getattr(f, "rejouable", not f.distant))


def _dialoguer(p: Possession, d: _Depart, annule: threading.Event, usage: Usage):
    """Boucle bornée par les appels et les jetons réservés. Aucune transaction n'est ouverte pendant un appel."""
    conv, corrigee, acquis = d.fournisseur.ouvrir(d.requete), False, None   # acquis : premier dépôt, dont les propositions valides sont gardées
    try:
        while True:
            _avant_appel(p, d)
            usage.appels += 1
            try:
                r = conv.generer(annule)
            except (Passagere, LimiteAtteinte, Definitive):
                if acquis:
                    return acquis
                raise
            usage.jetons_entree += r.jetons_entree
            usage.jetons_sortie += r.jetons_sortie
            reste = d.appels_max - usage.appels > 0 and usage.jetons + r.jetons_entree + d.requete.sortie_max <= d.jetons_max
            if acquis and r.arret in ("refus", "tronquee"):
                return acquis   # la correction échoue, ce qui était valide reste
            if r.arret == "refus":
                raise _Arret("filtre", f"Arrêtée par un filtre de sécurité du modèle ({r.detail}). Elle n'est ni relancée ni reformulée d'office : lisez la tâche, puis décidez.", "filtre")
            if r.arret == "tronquee":
                raise _Arret("echoue", "Réponse tronquée : elle n'est pas exploitée. Relancez avec moins de pièces par tâche.", "tronquee")
            if r.arret == "outils":
                if not reste:
                    raise _Arret("echoue", "Budget de la tâche épuisé pendant l'usage des outils.", "budget")
                conv.repondre(_outils(p, d, r.outils))
                continue
            try:
                if r.arret == "hors_schema":
                    raise contrat.SortieInvalide("hors_schema", r.detail)
                sortie = contrat.lire(r.texte, d.atelier.contexte, d.operations, d.atelier.propositions, correction=acquis is not None)
                if acquis:
                    sortie = contrat.fusionner(*acquis, sortie)
                validees = _essayer(p, d, sortie)
                if corrigee or not reste or not any(v.erreurs for v in validees):
                    return sortie, validees
                if any(not v.erreurs for v in validees):
                    acquis = sortie, validees
                motif = contrat.demande_de_correction(validees)
            except contrat.SortieInvalide as e:
                if acquis:
                    return acquis
                if corrigee or not reste:
                    raise _Arret("echoue", e.message, e.code) from None
                motif = f"{e.message} Rendez la sortie entière, corrigée."
            corrigee = True
            d.atelier.propositions.clear()
            motif = d.atelier.contexte.montrer(motif)   # le contrôle relit les vrais noms : son message ne doit pas les renvoyer au modèle
            _consigner_correction(p, motif)
            conv.corriger(motif)
    finally:
        conv.fermer()


def _avant_appel(p: Possession, d: _Depart) -> None:
    """Droits, versions et possession relus juste avant chaque départ."""
    if not file.renouveler(p):
        raise _Arret("annule", "Tâche annulée ou bail perdu.", "possession_perdue")
    with transaction() as db:
        run, t, ctx = _charger(db, p)
        if d.distant:
            try:
                envoi.controler_depart(ctx, run, t, contexte.construire(ctx, t, run))
            except Interdit as e:
                raise _Arret("attente_entree", e.message, "envoi_refuse") from None
    if not d.rejouable:
        file.appel_parti(p)


def _outils(p: Possession, d: _Depart, demandes) -> list[tuple[str, dict]]:
    """Exécute les outils sous les droits du moment et ajoute leurs réponses au manifeste avant qu'elles partent."""
    with transaction() as db:
        _, t, ctx = _charger(db, p)
        try:
            res = [(o.id, d.atelier.appeler(ctx, o.nom, o.arguments)) for o in demandes]
        except Interdit as e:   # un outil rend ses propres refus à l'agent : celui-ci vient du dernier contrôle, rien ne part
            raise _Arret("attente_entree", e.message, "envoi_refuse") from None
        m = db.scalar(select(Manifeste).where(Manifeste.tache_id == t.id, Manifeste.tentative == p.numero))
        m.fragments = [*m.fragments, *({"outil": o.nom, "ok": r["ok"]} for o, (_, r) in zip(demandes, res, strict=True))]
        if m.requete is not None:
            m.requete = {**m.requete, "echanges": [*m.requete.get("echanges", []), *({"outil": o.nom, "arguments": o.arguments, "reponse": r} for o, (_, r) in zip(demandes, res, strict=True))]}
    return res


def _consigner_correction(p: Possession, motif: str) -> None:
    """Le manifeste dit tout ce qui est parti, demande de correction comprise."""
    with transaction() as db:
        m = db.scalar(select(Manifeste).where(Manifeste.tache_id == p.tache, Manifeste.tentative == p.numero))
        m.fragments = [*m.fragments, {"correction": True}]
        if m.requete is not None:
            m.requete = {**m.requete, "echanges": [*m.requete.get("echanges", []), {"correction": motif}]}


def _essayer(p: Possession, d: _Depart, sortie) -> list[contrat.Validee]:
    """Essai à blanc dans une transaction toujours annulée."""
    from backend.storage.base import fabrique
    db = fabrique()()
    try:
        try:
            _, _, ctx = _charger(db, p)
        except _Arret as a:
            d.perime = a
            return [contrat.Validee(x) for x in sortie.proposals]
        return contrat.valider(ctx, d.atelier.contexte, d.operations, sortie, d.atelier.calculs)
    finally:
        db.rollback()
        db.close()


def promouvoir(p: Possession, d: _Depart, sortie: contrat.SortieAgent, validees: list[contrat.Validee], usage: Usage) -> str:
    """Dépôt des propositions. Droits, versions et possession sont relus sous verrou ; un résultat dépassé est gardé comme périmé."""
    with transaction() as db:
        case = db.get(Case, p.case)
        depot.verrouiller(db, case)
        ctx = None
        try:
            ctx = _charger(db, p)[2]
            perime = d.perime
        except _Arret as a:
            perime = a
        bonnes = [v for v in validees if not v.erreurs]
        c = d.atelier.contexte
        if perime:
            fin = Depot("trop_ancien", motif=perime.motif, issue="perimee")
        elif bonnes:
            fin = Depot("a_revoir", motif="" if len(bonnes) == len(validees) else f"{len(validees) - len(bonnes)} proposition(s) écartée(s) par le contrôle.")
        elif validees:
            fin = Depot("echoue", motif="Aucune proposition valide : " + validees[0].erreurs[0], issue="propositions_invalides")
        else:
            fin = Depot("partiel", motif=" ".join(sortie.unresolved)[:1500], issue="sans_proposition")
        fin.usage = usage
        partielle = sortie.outcome != "completed" or len(bonnes) != len(validees)
        fin.resultat = {"outcome": "partial" if partielle else "completed", "unresolved": sortie.unresolved, "completed_operations": sortie.completed_operations,
                        "pending_operations": sortie.pending_operations, "calculs": d.atelier.calculs, "outils": d.atelier.journal, "simulation": d.fournisseur.simulation,
                        "reconnaissance": sortie.reconnaissance is not None}

        def ecrire(run: Execution, t: Tache) -> None:
            deposees = []
            exploratoire = bool(c.donnees.get("propositions_non_revues"))
            for rang, v in enumerate(validees, 1):
                x = v.proposition.model_dump(exclude={"entree", "remplace"})
                code = depot.prochain_code(db, case.id, "P", Proposition, Proposition.code)
                if sortie.reconnaissance is not None:   # le repère seul : l'agent n'a pas à dire de quelle affaire il s'agit
                    x["reconnaissance"] = {"passages": [r for r in sortie.reconnaissance.passages if re.fullmatch(r"S\d+(@\d+)?:\S+", r)], "directe": True}
                elif ps := reconnaissance.herite(db, case.id, provisoire.codes_dans([v.proposition.entree or {}, v.proposition.artefact or ""])):
                    x["reconnaissance"] = {"passages": ps, "directe": False}
                etat = "invalide" if v.erreurs else "perimee" if perime else "a_examiner"
                db.add(Proposition(case_id=case.id, code=code, tache_id=t.id, rang=rang, role=t.role, operation=v.proposition.operation_id, branche=t.branche,
                                   case_revision=t.case_revision, etat=etat, simulation=d.fournisseur.simulation, entree=v.proposition.entree,
                                   erreurs=v.erreurs or ([perime.motif] if perime else []), contenu={**x, "fiche_rev": v.fiche_rev, "exploratoire": exploratoire}))
                db.flush()
                if etat == "a_examiner":
                    deposees.append(code)
                file.signaler(db, run, "proposition", {"proposition": code, "tache": t.code, "operation": v.proposition.operation_id, "etat": etat})
            if t.parametres.get("etude") and deposees and ctx:   # lisible par la vague suivante, sans entrer au registre
                provisoire.deposer(ctx, run.id, list(db.scalars(select(Proposition).where(Proposition.case_id == case.id, Proposition.code.in_(deposees)))))
        return file.publier(db, p, fin, ecrire)
