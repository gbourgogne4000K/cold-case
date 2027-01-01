"""File durable en base : réservation, bail, budget, dépendances, pause, reprise, annulation, publication.

Ordre des verrous, tenu partout : dossier, puis exécution, puis tâche. La réservation ne fait qu'essayer (SKIP LOCKED), elle n'attend
aucun de ces trois verrous ; un verrou consultatif propre à la file sérialise le compte des capacités.
Tout événement d'une exécution est écrit sous le verrou de celle-ci : ses numéros suivent l'ordre de validation.
"""
from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass, field

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.storage.base import transaction
from backend.storage.models import (
    Evenement,
    Execution,
    Proposition,
    Tache,
    TacheDependance,
    Tentative,
)

from .reglages import Reglages, capacites

DEPOSEE = frozenset({"reussi", "partiel", "a_revoir"})            # le résultat existe, une suite peut démarrer
PERDUE = frozenset({"echoue", "annule", "annule_dependance", "trop_ancien", "filtre"})
FINIE = DEPOSEE | PERDUE
RESERVABLE = ("pret", "nouvelle_tentative")
_VERROU_FILE = 734


@dataclass(frozen=True)
class Possession:
    """Preuve qu'un travailleur détient une tâche. Sans elle, ou après son expiration, rien ne se publie."""
    tache: uuid.UUID
    run: uuid.UUID
    case: uuid.UUID
    code: str
    genre: str
    role: str | None
    jeton: uuid.UUID
    numero: int
    travailleur: str
    fournisseur: str | None
    reglages: Reglages = field(default_factory=Reglages)   # délais du travailleur qui la détient


@dataclass
class Usage:
    appels: int = 0
    jetons_entree: int = 0
    jetons_sortie: int = 0
    inconnu: bool = False   # un appel distant est parti sans réponse : la réservation reste comptée

    @property
    def jetons(self) -> int:
        return self.jetons_entree + self.jetons_sortie


@dataclass
class Depot:
    """Ce qu'une tentative publie."""
    etat: str
    resultat: dict = field(default_factory=dict)
    motif: str = ""
    issue: str = "reussie"
    erreur: str | None = None
    usage: Usage = field(default_factory=Usage)


def horloge(db: Session) -> dt.datetime:
    """Heure réelle de la base, et non celle du début de la transaction : un verrou attendu compte dans le bail."""
    return db.scalar(select(func.clock_timestamp()))


def signaler(db: Session, run: Execution, type_: str, donnees: dict) -> None:
    db.add(Evenement(case_id=run.case_id, run_id=run.id, type=type_, donnees={"run": run.code, **donnees}))
    db.flush()


def verrouiller_run(db: Session, run_id) -> Execution:
    r = db.scalar(select(Execution).where(Execution.id == run_id).with_for_update().execution_options(populate_existing=True))
    if r is None:
        raise Introuvable("Exécution introuvable.")
    return r


def taches(db: Session, run_id) -> list[Tache]:
    return list(db.scalars(select(Tache).where(Tache.run_id == run_id).order_by(Tache.code).execution_options(populate_existing=True)))


def _passer(db: Session, run: Execution, t: Tache, etat: str, motif: str = "") -> None:
    if t.etat == etat and t.motif == motif:
        return
    t.etat, t.motif = etat, motif
    if etat in FINIE:
        t.termine_le = horloge(db)
    db.flush()
    signaler(db, run, "tache", {"tache": t.code, "etat": etat, "role": t.role, "genre": t.genre, "branche": t.branche, "tentative": t.tentative})


# --- Dépendances et état de l'exécution ------------------------------------------------------------

def propager(db: Session, run: Execution) -> None:
    """Ouvre les tâches dont tous les parents sont finis, ferme celles qui ont perdu un parent obligatoire, puis résume l'exécution.

    Une dépendance facultative laisse passer la suite, qui rendra un état incomplet.
    """
    ts = {t.id: t for t in taches(db, run.id)}
    parents: dict[uuid.UUID, list[tuple[uuid.UUID, bool]]] = {}
    for d in db.scalars(select(TacheDependance).where(TacheDependance.tache_id.in_(list(ts)))):
        parents.setdefault(d.tache_id, []).append((d.parent_id, d.obligatoire))
    change = True
    while change:
        change = False
        for t in ts.values():
            if t.etat != "planifie":
                continue
            ps = [(ts[p], o) for p, o in parents.get(t.id, [])]
            perdus = [p.code for p, o in ps if o and p.etat in PERDUE]
            if perdus:
                _passer(db, run, t, "annule_dependance", f"Dépend de {', '.join(perdus)}, sans résultat.")
                change = True
            elif all(p.etat in FINIE for p, _ in ps):
                _passer(db, run, t, "pret")
                change = True
    resumer(db, run, list(ts.values()))


def resumer(db: Session, run: Execution, ts: list[Tache] | None = None) -> None:
    ts = taches(db, run.id) if ts is None else ts
    if run.etat in ("planifie", "pause", "annule"):
        return
    etats = {t.etat for t in ts}
    if etats - FINIE:
        nouvel = "actif"
    elif not etats or etats <= {"reussi", "a_revoir"}:
        nouvel = "termine"
    elif etats <= {"annule", "annule_dependance"}:
        nouvel = "annule"
    elif etats <= PERDUE:
        nouvel = "echoue"
    else:
        nouvel = "partiel"
    if nouvel != run.etat:
        run.etat = nouvel
        run.termine_le = None if nouvel == "actif" else horloge(db)
        db.flush()
        signaler(db, run, "execution", {"etat": nouvel})


# --- Réservation -----------------------------------------------------------------------------------

def reserver(travailleur: str, reglages: Reglages | None = None) -> Possession | None:
    """Prend au plus une tâche prête, dans une transaction courte. Réserve ensemble la capacité et le budget."""
    r = reglages or Reglages()
    with transaction() as db:
        db.execute(text("select pg_advisory_xact_lock(:n)"), {"n": _VERROU_FILE})
        cap = capacites(db)
        fourn = Tache.parametres["fournisseur"].astext
        actives = list(db.execute(select(Tache.categorie, fourn, Tache.case_id, Tache.run_id, Execution.lance_par)
                                  .join(Execution, Execution.id == Tache.run_id).where(Tache.etat == "actif")))
        if len(actives) >= cap["serveur"]:
            return None

        def nb(i, v):
            return sum(a[i] == v for a in actives)
        rang = func.row_number().over(partition_by=Tache.case_id, order_by=(Tache.priorite, Tache.cree_le, Tache.code)).label("rang")
        sq = (select(Tache.id, Tache.case_id, Tache.run_id, Tache.categorie, fourn.label("fournisseur"), Tache.priorite, Tache.cree_le, Tache.code,
                     Execution.lance_par, Execution.concurrence, rang)
              .join(Execution, Execution.id == Tache.run_id)
              .where(Execution.etat == "actif", Tache.etat.in_(RESERVABLE), (Tache.pas_avant.is_(None)) | (Tache.pas_avant <= func.clock_timestamp()))).subquery()
        candidats = list(db.execute(select(sq).where(sq.c.rang <= 50)))
        # Équité : le dossier qui a le moins de tâches actives passe d'abord, puis celui servi depuis le plus longtemps.
        servi = dict(db.execute(select(Tache.case_id, func.max(Tache.demarre_le)).where(Tache.case_id.in_({c.case_id for c in candidats})).group_by(Tache.case_id)).all())
        zero = dt.datetime.min.replace(tzinfo=dt.UTC)
        candidats.sort(key=lambda c: (nb(2, c.case_id), servi.get(c.case_id) or zero, c.priorite, c.cree_le, c.code))
        for c in candidats:
            if (nb(0, c.categorie) >= cap["categorie"].get(c.categorie, 1) or nb(2, c.case_id) >= cap["dossier"] or nb(3, c.run_id) >= c.concurrence
                    or nb(4, c.lance_par) >= cap["utilisateur"]
                    or (c.fournisseur and nb(1, c.fournisseur) >= cap["fournisseur"].get(c.fournisseur, cap["serveur"]))):
                continue
            run = db.scalar(select(Execution).where(Execution.id == c.run_id, Execution.etat == "actif").with_for_update(skip_locked=True))
            if run is None:
                continue
            t = db.scalar(select(Tache).where(Tache.id == c.id, Tache.etat.in_(RESERVABLE)).with_for_update(skip_locked=True))
            if t is None or not _engager(db, run, t, any(a[3] == run.id for a in actives)):
                continue
            t.tentative += 1
            t.jeton, t.travailleur, t.motif = uuid.uuid4(), travailleur, ""
            maintenant = horloge(db)
            t.bail_jusqu_a, t.demarre_le, t.pas_avant = maintenant + dt.timedelta(seconds=r.bail_s), maintenant, None
            db.add(Tentative(tache_id=t.id, numero=t.tentative, jeton=t.jeton, travailleur=travailleur, fournisseur=c.fournisseur))
            _passer(db, run, t, "actif")
            return Possession(t.id, run.id, run.case_id, t.code, t.genre, t.role, t.jeton, t.tentative, travailleur, c.fournisseur, r)
    return None


def _engager(db: Session, run: Execution, t: Tache, autres_actives: bool) -> bool:
    """Réserve le budget de la tentative. Faute de budget, la tâche attend, et sans appel."""
    if t.genre != "agent":
        return True
    manque = [nom for nom, plafond, pris, voulu in (("appels", run.budget_appels, run.appels_reserves, t.appels_max), ("jetons", run.budget_jetons, run.jetons_reserves, t.jetons_max))
              if plafond is not None and pris + voulu > plafond]
    if manque:
        # Une tâche en cours peut encore rendre du budget. Sinon, il faut une décision.
        if not autres_actives:
            _passer(db, run, t, "attente_entree", f"Budget épuisé ({', '.join(manque)}).")
            resumer(db, run)
        return False
    run.appels_reserves += t.appels_max
    run.jetons_reserves += t.jetons_max
    db.flush()
    return True


def _rendre_budget(run: Execution, t: Tache, u: Usage) -> None:
    """Remplace la réservation par la consommation constatée. Sans réponse d'un appel distant, la réservation reste due."""
    if t.genre == "agent" and not u.inconnu:
        run.appels_reserves += u.appels - t.appels_max
        run.jetons_reserves += u.jetons - t.jetons_max


# --- Bail ------------------------------------------------------------------------------------------

def renouveler(p: Possession) -> bool:
    """Prolonge le bail. Faux si la tâche a été annulée, reprise ou si le bail est déjà passé."""
    with transaction() as db:
        res = db.execute(text("update taches set bail_jusqu_a = clock_timestamp() + make_interval(secs => :s) "
                              "where id = :t and jeton = :j and etat = 'actif' and bail_jusqu_a > clock_timestamp()"), {"s": p.reglages.bail_s, "t": p.tache, "j": p.jeton})
        return res.rowcount == 1


def appel_parti(p: Possession) -> None:
    """Consigne qu'un appel distant part : après une interruption, son issue serait inconnue."""
    with transaction() as db:
        db.execute(text("update tentatives set issue = 'appel_distant' where tache_id = :t and numero = :n and fin is null"), {"t": p.tache, "n": p.numero})


def recuperer(reglages: Reglages | None = None) -> list[str]:
    """Reprend les tâches dont le travailleur a disparu. Un appel distant d'issue inconnue attend un rapprochement."""
    r, codes = reglages or Reglages(), []
    with transaction() as db:
        ids = list(db.execute(select(Tache.id, Tache.run_id).where(Tache.etat == "actif", Tache.bail_jusqu_a <= func.clock_timestamp()).limit(50)))
    for tid, rid in ids:
        with transaction() as db:
            run = verrouiller_run(db, rid)
            t = db.scalar(select(Tache).where(Tache.id == tid).with_for_update())
            if t.etat != "actif" or t.bail_jusqu_a > horloge(db):
                continue
            tent = db.scalar(select(Tentative).where(Tentative.tache_id == t.id, Tentative.numero == t.tentative))
            incertain = tent.issue == "appel_distant"
            u = Usage(inconnu=incertain)
            _clore_tentative(db, tent, Depot("", issue="issue_inconnue" if incertain else "bail_expire", erreur="Travailleur interrompu.", usage=u))
            _rendre_budget(run, t, u)
            if incertain:
                _passer(db, run, t, "rapprochement", "Un appel distant est parti et sa réponse est inconnue. Vérifiez chez le fournisseur avant toute reprise.")
            else:
                _reculer(db, run, t, "Travailleur interrompu.", r)
            propager(db, run)
            codes.append(t.code)
    return codes


def _reculer(db: Session, run: Execution, t: Tache, motif: str, r: Reglages) -> None:
    if t.tentative >= t.tentatives_max:
        _passer(db, run, t, "echoue", f"{motif} {t.tentative} tentative(s), limite atteinte.")
        return
    t.pas_avant = horloge(db) + dt.timedelta(seconds=min(r.recul_max_s, r.recul_s * 2 ** (t.tentative - 1)))
    _passer(db, run, t, "nouvelle_tentative", motif)


def _clore_tentative(db: Session, tent: Tentative, d: Depot) -> None:
    tent.issue, tent.erreur, tent.fin = d.issue, d.erreur, horloge(db)
    if d.usage.appels or d.usage.jetons:
        tent.jetons_entree, tent.jetons_sortie = d.usage.jetons_entree, d.usage.jetons_sortie
    db.flush()


# --- Publication -----------------------------------------------------------------------------------

def publier(db: Session, p: Possession, d: Depot, avant=None) -> str:
    """Dépose le résultat et clôt la tentative dans la transaction de l'appelant. Rend « publie », « deja_publie » ou « refuse ».

    `avant(run, tache)` écrit les propositions sous les mêmes verrous ; il n'est appelé que si la possession tient encore.
    """
    run = verrouiller_run(db, p.run)
    t = db.scalar(select(Tache).where(Tache.id == p.tache).with_for_update().execution_options(populate_existing=True))
    tent = db.scalar(select(Tentative).where(Tentative.tache_id == p.tache, Tentative.numero == p.numero).execution_options(populate_existing=True))
    if t.jeton != p.jeton or t.etat != "actif" or t.bail_jusqu_a <= horloge(db):
        if t.jeton == p.jeton and t.etat in DEPOSEE and tent.fin is not None:
            return "deja_publie"   # même livraison reçue deux fois
        annulee = t.etat == "annule"
        if tent.fin is None:
            _rendre_budget(run, t, d.usage)
            _clore_tentative(db, tent, Depot("", issue="annulee" if annulee else "bail_perdu", usage=d.usage,
                                             erreur="Réponse arrivée après l'annulation." if annulee else "Réponse arrivée après l'expiration du bail."))
            if t.jeton == p.jeton and t.etat == "actif":   # bail passé, personne n'a encore repris la tâche
                _reculer(db, run, t, "Bail expiré avant la publication.", p.reglages)
                propager(db, run)
        return "refuse"
    if avant is not None:
        avant(run, t)
    _rendre_budget(run, t, d.usage)
    _clore_tentative(db, tent, d)
    t.resultat = {**d.resultat, "consommation": {"appels": d.usage.appels, "jetons_entree": d.usage.jetons_entree, "jetons_sortie": d.usage.jetons_sortie}}
    _passer(db, run, t, d.etat, d.motif)
    propager(db, run)
    return "publie"


def reculer(p: Possession, motif: str, issue: str, usage: Usage) -> None:
    """Erreur passagère : nouvelle tentative plus tard, en nombre borné."""
    with transaction() as db:
        run = verrouiller_run(db, p.run)
        t = db.scalar(select(Tache).where(Tache.id == p.tache).with_for_update())
        tent = db.scalar(select(Tentative).where(Tentative.tache_id == p.tache, Tentative.numero == p.numero))
        if tent.fin is None:
            _rendre_budget(run, t, usage)
            _clore_tentative(db, tent, Depot("", issue=issue, erreur=motif, usage=usage))
        if t.jeton == p.jeton and t.etat == "actif":
            _reculer(db, run, t, motif, p.reglages)
            propager(db, run)


def suspendre_sur_limite(p: Possession, motif: str, usage: Usage) -> None:
    """Quota du fournisseur épuisé : la tâche redevient prête, sans compter cet essai, et l'exécution attend une reprise."""
    with transaction() as db:
        run = verrouiller_run(db, p.run)
        t = db.scalar(select(Tache).where(Tache.id == p.tache).with_for_update())
        tent = db.scalar(select(Tentative).where(Tentative.tache_id == p.tache, Tentative.numero == p.numero))
        if tent.fin is None:
            _rendre_budget(run, t, usage)
            _clore_tentative(db, tent, Depot("", issue="limite", erreur=motif, usage=usage))
        if t.jeton == p.jeton and t.etat == "actif":
            t.tentatives_max += 1
            _passer(db, run, t, "pret", "Attend la reprise : limite du fournisseur atteinte.")
        if run.etat == "actif":
            run.etat, run.motif = "pause", motif
            db.flush()
            signaler(db, run, "execution", {"etat": "pause", "motif": motif})


def rapprocher(p: Possession, motif: str, usage: Usage) -> None:
    usage.inconnu = True
    with transaction() as db:
        publier(db, p, Depot("rapprochement", motif=motif, issue="issue_inconnue", erreur=motif, usage=usage))


# --- Gestes humains --------------------------------------------------------------------------------

def _viser(db: Session, run: Execution, branche: str | None, tache: str | None) -> list[Tache]:
    ts = [t for t in taches(db, run.id) if (branche is None or t.branche == branche) and (tache is None or t.code == tache)]
    if not ts:
        raise Introuvable("Aucune tâche ne correspond.")
    return ts


def demarrer(db: Session, run: Execution) -> None:
    if run.etat != "planifie":
        raise Conflit("Cette exécution est déjà lancée.", etat=run.etat)
    run.etat = "actif"
    db.flush()
    signaler(db, run, "execution", {"etat": "actif"})
    propager(db, run)


def annuler(db: Session, run: Execution, *, branche: str | None = None, tache: str | None = None, motif: str = "Annulée à la demande.") -> list[str]:
    """Une tâche active perd aussitôt le droit de publier ; son travailleur l'apprend au prochain battement."""
    touchees = [t for t in _viser(db, run, branche, tache) if t.etat not in FINIE]
    for t in touchees:
        _passer(db, run, t, "annule", motif)
    if branche is None and tache is None:
        if run.etat in ("termine", "partiel", "echoue", "annule"):
            raise Conflit("Cette exécution est déjà terminée.", etat=run.etat)
        run.etat, run.termine_le = "annule", horloge(db)
        db.flush()
        signaler(db, run, "execution", {"etat": "annule"})
    else:
        propager(db, run)
    return [t.code for t in touchees]


def suspendre(db: Session, run: Execution, *, branche: str | None = None, tache: str | None = None) -> list[str]:
    """Aucun nouveau départ. Une tâche déjà partie finit et dépose son résultat."""
    if branche is None and tache is None:
        if run.etat not in ("actif", "planifie"):
            raise Conflit("Seule une exécution en cours se met en pause.", etat=run.etat)
        run.etat, run.motif = "pause", "Suspendue à la demande."
        db.flush()
        signaler(db, run, "execution", {"etat": "pause"})
        return []
    touchees = [t for t in _viser(db, run, branche, tache) if t.etat in ("planifie", *RESERVABLE, "attente_entree")]
    if not touchees:
        raise Conflit("Aucune tâche en attente à suspendre. Une tâche active va à son terme, ou s'annule.")
    for t in touchees:
        _passer(db, run, t, "pause", "Suspendue à la demande.")
    return [t.code for t in touchees]


def reprendre(db: Session, run: Execution, *, branche: str | None = None, tache: str | None = None) -> list[str]:
    """Relance ce qui est suspendu, en attente d'entrée, échoué ou trop ancien. Un résultat déjà déposé n'est jamais refait."""
    entier = branche is None and tache is None
    if run.etat == "annule":
        raise Conflit("Une exécution annulée ne reprend pas. Lancez-en une nouvelle.")
    relancables = {"pause", "attente_entree"} if entier else {"pause", "attente_entree", "echoue", "trop_ancien", "annule_dependance"}
    if tache is not None:   # après un arrêt par un filtre, seule une décision qui vise cette tâche la relance
        relancables.add("filtre")
    touchees = [t for t in _viser(db, run, branche, tache) if t.etat in relancables]
    if entier and run.etat == "pause":
        run.etat, run.motif = "actif", ""
        db.flush()
        signaler(db, run, "execution", {"etat": "actif"})
    elif not touchees:
        raise Conflit("Rien à reprendre ici.", etat=run.etat)
    for t in touchees:
        if t.etat in ("echoue", "trop_ancien", "filtre"):
            t.tentatives_max = t.tentative + 3
        t.pas_avant = t.termine_le = None
        _passer(db, run, t, "planifie")
    if run.etat in ("termine", "partiel", "echoue"):
        run.etat, run.termine_le = "actif", None
    propager(db, run)
    return [t.code for t in touchees]


def regler_rapprochement(db: Session, run: Execution, tache: str, decision: str, usage: Usage | None = None) -> None:
    """Décision humaine après vérification chez le fournisseur : relancer (nouvel appel facturable) ou abandonner."""
    t = _viser(db, run, None, tache)[0]
    if t.etat != "rapprochement":
        raise Conflit(f"{tache} n'attend pas de rapprochement.", etat=t.etat)
    if usage is not None:   # consommation réelle relevée chez le fournisseur
        tent = db.scalar(select(Tentative).where(Tentative.tache_id == t.id, Tentative.numero == t.tentative))
        _rendre_budget(run, t, usage)
        tent.jetons_entree, tent.jetons_sortie = usage.jetons_entree, usage.jetons_sortie
    if decision == "relancer":
        t.tentatives_max = max(t.tentatives_max, t.tentative + 1)
        _passer(db, run, t, "nouvelle_tentative", "Relancée après rapprochement.")
    elif decision == "abandonner":
        _passer(db, run, t, "echoue", "Appel distant sans réponse, abandonné après rapprochement.")
    else:
        raise Invalide("Décision inconnue.", admis=["relancer", "abandonner"])
    propager(db, run)


def clore_a_la_main(db: Session, run: Execution, tache: str, motif: str) -> None:
    """Le travail a été fait sans modèle, dans les modules. La suite peut partir."""
    t = _viser(db, run, None, tache)[0]
    if t.etat not in ("attente_entree", "pause", "echoue", "filtre", "planifie", "pret"):
        raise Conflit(f"{tache} ne peut pas être close à la main.", etat=t.etat)
    t.resultat = {"manuel": True}
    _passer(db, run, t, "reussi", motif)
    propager(db, run)


def apres_revue(db: Session, run: Execution, t: Tache) -> None:
    """La dernière proposition examinée fait passer la tâche de « à revoir » à « réussi »."""
    restent = db.scalar(select(func.count()).select_from(Proposition).where(Proposition.tache_id == t.id, Proposition.etat == "a_examiner"))
    if t.etat == "a_revoir" and not restent:
        _passer(db, run, t, "partiel" if (t.resultat or {}).get("outcome") == "partial" else "reussi", t.motif)
        resumer(db, run)
