"""Préparation d'une campagne : protocole versionné, participants, cas, figement, révélation, clôture."""
from __future__ import annotations

import datetime as dt
import secrets
import uuid
import zoneinfo
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backend.domain import comptes
from backend.domain.erreurs import Conflit, EnAttente, Interdit, Introuvable, Invalide
from backend.storage import depot
from backend.storage.models import Acquisition, Case, CaseMember, Contenu, Exposition, Unite, User

from . import affectation, corpus, scelle
from .modeles import Avis, Campagne, Cas, ExpositionConnue, Participant, Passage, PisteGelee, ProtocoleVersion
from .version import CONDITIONS, empreintes

MEDIATISEE = "Une affaire médiatisée reste hors du test principal : un lecteur peut en connaître l'issue sans le dire."


class Protocole(BaseModel):
    """Tout ce qui sert à juger est écrit avant le premier passage."""
    model_config = ConfigDict(extra="forbid")
    question: str = Field("Le lecteur retrouve-t-il, dans les pièces disponibles, une vérification utile et nouvelle ?", min_length=10, max_length=500)
    duree_min: int = Field(45, ge=5, le=480, title="Durée de chaque passage, en minutes", description="La même dans toutes les conditions")
    budget_appels: int = Field(20, ge=0, le=1000, title="Appels d'agents permis par passage")
    budget_jetons: int = Field(200_000, ge=0, le=10_000_000, title="Jetons permis par passage")
    nouveaute: str = Field("La vérification n'a pas déjà été faite selon les pièces disponibles à la date de coupure.", min_length=10)
    fondement: str = Field("Chaque source citée existe et soutient ce que la piste en tire.", min_length=10)
    faisabilite: str = Field("L'action vise un document ou un passage identifié, par une voie autorisée, avec un effort proportionné.", min_length=10)
    distinction: str = Field("Un résultat favorable et un résultat défavorable conduiraient à des décisions différentes.", min_length=10)
    regle_de_reussite: Literal["une_piste_nouvelle_sourcee_realisable_utile_parmi_trois"] = "une_piste_nouvelle_sourcee_realisable_utile_parmi_trois"
    abstention: Literal["reussie_si_aucune_verification_utile_et_motivee"] = "reussie_si_aucune_verification_utile_et_motivee"


@dataclass
class Acces:
    db: Session
    campagne: Campagne
    user: User
    role: str


def verrouiller(db: Session, c: Campagne) -> None:
    db.execute(text("select pg_advisory_xact_lock(hashtextextended(:c, 6))"), {"c": str(c.id)})
    db.refresh(c)


def acces(db: Session, campagne: str | uuid.UUID, user: User, *roles: str) -> Acces:
    """Sans rôle dans la campagne, elle est introuvable, administrateur technique compris."""
    try:
        cid = campagne if isinstance(campagne, uuid.UUID) else uuid.UUID(str(campagne))
    except ValueError:
        raise Introuvable("Campagne introuvable.") from None
    c = db.get(Campagne, cid)
    p = db.get(Participant, (cid, user.id)) if c else None
    if p is None:
        raise Introuvable("Campagne introuvable.")
    if roles and p.role not in roles:
        raise Interdit("Action non autorisée pour votre rôle dans cette campagne.")
    return Acces(db, c, user, p.role)


def auditer(a: Acces, action: str, objet: str) -> None:
    depot.auditer(a.db, f"evaluation_{action}", user=a.user, objet=objet[:120])


def _preparation(a: Acces) -> None:
    verrouiller(a.db, a.campagne)
    if a.campagne.etat != "preparation":
        raise Conflit("La campagne est figée : protocole, participants et cas ne changent plus. Ouvrez une nouvelle campagne.")


def creer(db: Session, user: User, titre: str, lot: str, graine: int | None) -> Campagne:
    if user.compte_service:
        raise Interdit("Un compte de service ne dirige pas une campagne.")
    comptes.exiger_personne(db, user, "Une campagne est dirigée par une personne. Ce compte est utilisé par une IA.")
    c = Campagne(titre=titre.strip(), lot=lot, graine=secrets.randbelow(2**31) if graine is None else graine, cree_par=user.id, versions={}, controle={})
    db.add(c)
    db.flush()
    db.add(Participant(campagne_id=c.id, user_id=user.id, role="responsable", nature="humain"))
    p = Protocole().model_dump()
    db.add(ProtocoleVersion(campagne_id=c.id, version=1, contenu=p, empreinte=corpus.empreinte(p)))
    db.flush()
    auditer(Acces(db, c, user, "responsable"), "campagne", str(c.id))
    return c


def _place_de_personne(db: Session, u: User) -> None:
    """Dans une campagne non close, compter pour un humain un compte devenu celui d'une IA serait faux."""
    tenue = db.scalar(select(Campagne.id).join(Participant, Participant.campagne_id == Campagne.id)
                     .where(Participant.user_id == u.id, Campagne.etat != "close", (Participant.role != "lecteur") | (Participant.nature == "humain")).limit(1))
    if tenue is not None:
        raise Invalide("Ce compte dirige, évalue ou lit comme une personne dans une évaluation en cours. Attendez sa clôture ou retirez-le des participants.", cause="evaluation")


comptes.PLACES_DE_PERSONNE.append(_place_de_personne)


def protocole(db: Session, c: Campagne) -> ProtocoleVersion:
    return db.scalar(select(ProtocoleVersion).where(ProtocoleVersion.campagne_id == c.id, ProtocoleVersion.version == c.protocole_version))


def modifier_protocole(a: Acces, p: Protocole) -> None:
    _preparation(a)
    d = p.model_dump()
    if corpus.empreinte(d) == protocole(a.db, a.campagne).empreinte:
        return
    a.campagne.protocole_version += 1
    a.db.add(ProtocoleVersion(campagne_id=a.campagne.id, version=a.campagne.protocole_version, contenu=d, empreinte=corpus.empreinte(d)))
    a.db.flush()
    auditer(a, "protocole", f"v{a.campagne.protocole_version}")


def attribuer(a: Acces, login: str, role: str, nature: str) -> None:
    _preparation(a)
    u = a.db.scalar(select(User).where(User.login == login.strip().lower(), User.actif).with_for_update(read=True).execution_options(populate_existing=True))
    if u is None or u.compte_service:
        raise Introuvable("Compte introuvable.")
    if u.automate and role != "lecteur":
        raise Invalide("Ce compte est utilisé par une IA : il ne peut pas évaluer le travail des lecteurs.")
    if u.automate and nature != "simule":
        raise Invalide("Ce compte est utilisé par une IA : il ne peut participer que comme lecteur simulé, hors de la mesure principale.")
    p = a.db.get(Participant, (a.campagne.id, u.id))
    if p is not None and p.role == "responsable":
        raise Invalide("Le responsable connaît le corrigé : il ne peut ni lire ni évaluer dans sa propre campagne.")
    if p is None:
        a.db.add(Participant(campagne_id=a.campagne.id, user_id=u.id, role=role, nature=nature))
    else:
        p.role, p.nature = role, nature
    a.db.flush()
    auditer(a, "participant", f"{u.login}:{role}")


def retirer(a: Acces, login: str) -> None:
    _preparation(a)
    u = a.db.scalar(select(User).where(User.login == login.strip().lower()))
    p = a.db.get(Participant, (a.campagne.id, u.id)) if u else None
    if p is None or p.role == "responsable":
        raise Introuvable("Participant introuvable.")
    a.db.delete(p)
    a.db.flush()


# --- Cas -------------------------------------------------------------------------------------------

class Autorisation(BaseModel):
    """Une affaire réelle n'entre pas sans autorisation écrite et périmètre défini."""
    model_config = ConfigDict(extra="forbid")
    reference: str = Field(min_length=3)
    delivree_par: str = Field(min_length=3)
    perimetre: str = Field(min_length=10)
    le: dt.date


class CasCommun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[A-Za-z0-9-]{2,20}$", description="Code neutre")
    coupure: dt.date = Field(title="Date de coupure")
    question: str = Field(min_length=10, max_length=500, description="Question neutre posée au lecteur. Elle ne laisse rien deviner de la solution.")
    fuseau: str | None = "Europe/Paris"
    difficulte: Literal[1, 2, 3]
    fictif: bool
    mediatisee: bool = False
    autorisation: Autorisation | None = None
    corrige: scelle.Corrige


def ajouter_cas(a: Acces, c: CasCommun, pieces: list[dict], *, source: Case | None = None, octets: list[str] = ()) -> Cas:
    _preparation(a)
    if c.mediatisee:
        raise Invalide(MEDIATISEE)
    if not c.fictif and c.autorisation is None:
        raise Invalide("Une affaire réelle exige une autorisation adaptée et un périmètre défini.")
    if c.fuseau and c.fuseau not in zoneinfo.available_timezones():
        raise Invalide("Fuseau horaire inconnu.")
    if a.db.scalar(select(Cas.id).where(Cas.campagne_id == a.campagne.id, Cas.code == c.code)):
        raise Conflit(f"{c.code} est déjà dans la campagne.")
    visibles, reservees = corpus.separer(pieces, c.coupure)
    vus = [c.question, *(t for p in visibles for t in p["lignes"])]
    if f := corpus.fuites(vus, c.corrige.marqueurs, reservees):
        raise Invalide(f"{c.code} : ce que verrait le lecteur contient déjà un élément réservé ({', '.join(f[:5])}).")
    for d in c.corrige.deja_faites:
        corpus.citer(d.ref, visibles)
    for v in c.corrige.verifications_utiles:
        corpus.citer(v.preuve, reservees)
    if c.corrige.aucune_verification_utile == bool(c.corrige.verifications_utiles):
        raise Invalide(f"{c.code} : le corrigé indique soit au moins une vérification utile, soit qu'il n'en existe aucune.")
    x = Cas(campagne_id=a.campagne.id, code=c.code, dossier_source=source.id if source else None, coupure=c.coupure, question=c.question, fuseau=c.fuseau, fictif=c.fictif,
            autorisation=c.autorisation.model_dump(mode="json") if c.autorisation else None, difficulte=c.difficulte, pieces=visibles, octets=sorted(set(octets)),
            empreinte=corpus.empreinte([p["lignes"] for p in visibles]))
    scelle.poser(a.db, x, c.corrige.model_dump(), reservees)
    auditer(a, "cas", c.code)
    return x


def depuis_dossier(a: Acces, c: CasCommun, dossier: str, dates: dict[str, dt.date | None], reservees: list[str]) -> Cas:
    """Copie le texte des pièces d'un dossier. Titres, noms de fichiers et métadonnées ne suivent pas.

    `dates` : date de disponibilité de chaque pièce retenue. Les pièces du dossier qui n'y figurent pas et ne sont pas réservées sont laissées de côté.
    """
    from backend.domain import contexte, droits
    ctx = contexte.ouvrir(a.db, dossier, a.user, droits.ADMINISTRER)
    if not ctx.case.fictif and c.fictif:
        raise Invalide("Le dossier source n'est pas déclaré fictif.")
    pieces, octets = [], []
    for code in dict.fromkeys([*dates, *reservees]):
        s = depot.source(ctx, code)
        us = list(a.db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev).order_by(Unite.type, Unite.numero)))
        if s.support not in ("texte",) and len({u.type for u in us}) != 1:
            raise Invalide(f"{code} : ce support mêle plusieurs types de contenu. Préparez-en une transcription en texte.")
        t = "\n".join(u.texte for u in us)
        if not t.strip():
            raise Invalide(f"{code} n'a pas de texte. Une image ou un son ne peut pas encore entrer dans une évaluation.")
        pieces.append({"texte": t, "disponible_le": dates.get(code), "reservee": code in reservees, "nom": s.titre})
        octets += list(a.db.scalars(select(Contenu.sha256).where(Contenu.id == s.contenu_id)))
    return ajouter_cas(a, c, pieces, source=ctx.case, octets=octets)


def cas(a: Acces, code: str) -> Cas:
    x = a.db.scalar(select(Cas).where(Cas.campagne_id == a.campagne.id, Cas.code == code))
    if x is None:
        raise Introuvable("Cas introuvable.")
    return x


def liste_cas(db: Session, c: Campagne) -> list[Cas]:
    return list(db.scalars(select(Cas).where(Cas.campagne_id == c.id).order_by(Cas.code)))


# --- Expositions -----------------------------------------------------------------------------------

def constater(db: Session, x: Cas, u: User) -> list[str]:
    """Cherche ce que la base sait d'une lecture antérieure, et l'enregistre. Une exposition hors du logiciel doit être déclarée."""
    motifs = []
    copies = select(Passage.copie_id).where(Passage.cas_id == x.id, Passage.copie_id.is_not(None))
    if x.dossier_source is not None:
        if db.scalar(select(CaseMember.role).where(CaseMember.case_id == x.dossier_source, CaseMember.user_id == u.id)):
            motifs.append("membre du dossier source")
        if db.scalar(select(Exposition.id).where(Exposition.case_id == x.dossier_source, Exposition.lecteur == str(u.id)).limit(1)):
            motifs.append("pièce du dossier source déjà ouverte")
    if db.scalar(select(Passage.id).join(Cas, Cas.id == Passage.cas_id).where(Cas.empreinte == x.empreinte, Cas.id != x.id, Passage.lecteur_id == u.id, Passage.debut_le.is_not(None)).limit(1)):
        motifs.append("même dossier lu dans une autre campagne")
    if db.scalar(select(Participant.role).join(Cas, Cas.campagne_id == Participant.campagne_id)
                 .where(Cas.empreinte == x.empreinte, Cas.id != x.id, Participant.user_id == u.id, Participant.role != "lecteur").limit(1)):
        motifs.append("responsable ou évaluateur du même dossier dans une autre campagne")
    if x.octets and db.scalar(select(Contenu.id).join(CaseMember, CaseMember.case_id == Contenu.case_id)
                              .where(CaseMember.user_id == u.id, Contenu.sha256.in_(x.octets), Contenu.case_id.not_in(copies)).limit(1)):
        motifs.append("pièce identique dans un dossier dont il est membre")
    if x.octets and db.scalar(select(Acquisition.id).join(Contenu, Contenu.id == Acquisition.contenu_id).where(Acquisition.par == u.id, Contenu.sha256.in_(x.octets), Contenu.case_id.not_in(copies)).limit(1)):
        motifs.append("pièce identique déjà déposée par lui")
    for m in motifs:
        exposer(db, x, u.id, "constatee", m)
    return motifs


def exposer(db: Session, x: Cas, user_id: uuid.UUID, statut: str, detail: str) -> None:
    from sqlalchemy.dialects.postgresql import insert
    db.execute(insert(ExpositionConnue).values(id=uuid.uuid4(), cas_id=x.id, user_id=user_id, statut=statut, detail=detail.strip()[:500]).on_conflict_do_nothing())


# --- Affectation et figement -----------------------------------------------------------------------

def _lecteurs(a: Acces) -> list[str]:
    return sorted(str(i) for i in a.db.scalars(select(Participant.user_id).where(Participant.campagne_id == a.campagne.id, Participant.role == "lecteur")))


def proposer_affectation(a: Acces) -> tuple[list[dict], dict]:
    cs = [(x.code, x.difficulte) for x in liste_cas(a.db, a.campagne)]
    ps = affectation.affecter(cs, _lecteurs(a), CONDITIONS, a.campagne.graine)
    return ps, affectation.controle(cs, ps)


def figer(a: Acces) -> dict:
    """Critères, cas, lecteurs, affectation et versions du logiciel sont fixés d'un seul geste, avant le premier passage."""
    _preparation(a)
    n = a.db.scalar(select(func.count()).select_from(Participant).where(Participant.campagne_id == a.campagne.id, Participant.role == "evaluateur"))
    if n < 2:
        raise EnAttente(f"Il faut deux évaluateurs distincts, {n} désigné(s).")
    ps, controle = proposer_affectation(a)
    xs = {x.code: x for x in liste_cas(a.db, a.campagne)}
    if len({x.empreinte for x in xs.values()}) != len(xs):
        raise Invalide("Deux cas ont le même contenu : un lecteur verrait deux fois le même dossier.")
    for x in xs.values():
        deja = a.db.scalar(select(Campagne.id).join(Cas, Cas.campagne_id == Campagne.id).where(Cas.empreinte == x.empreinte, Campagne.id != a.campagne.id, Campagne.etat != "preparation").limit(1))
        if a.campagne.lot == "reserve" and deja:
            raise Invalide(f"{x.code} a déjà servi dans une campagne figée : il n'est plus en réserve.")
        s = scelle.pour_controle(a.db, x)
        if corpus.fuites([x.question, *(t for p in x.pieces for t in p["lignes"])], s["corrige"]["marqueurs"], s["pieces"]):
            raise Invalide(f"{x.code} : ce que verrait le lecteur contient un élément réservé.")
    for p in ps:
        a.db.add(Passage(campagne_id=a.campagne.id, cas_id=xs[p["cas"]].id, lecteur_id=uuid.UUID(p["lecteur"]), condition=p["condition"], ordre=p["ordre"],
                         code=secrets.token_hex(5), code_aveugle=secrets.token_hex(5), refus={}, consommation={}, ecarts=[]))
    a.db.flush()
    for uid in _lecteurs(a):
        u = a.db.get(User, uuid.UUID(uid))
        for x in xs.values():
            constater(a.db, x, u)
    c = a.campagne
    c.etat, c.figee_le, c.versions, c.controle = "figee", func.now(), empreintes(a.db), controle
    a.db.flush()
    auditer(a, "figement", f"v{c.protocole_version}")
    return controle


# --- Révélation et clôture -------------------------------------------------------------------------

FINIS = ("gele", "non_rendu", "abandonne")


def passages_du_cas(db: Session, x: Cas) -> list[Passage]:
    return list(db.scalars(select(Passage).where(Passage.cas_id == x.id).order_by(Passage.code_aveugle)))


def reveler(a: Acces, code: str) -> Cas:
    """Ouvre les pièces réservées d'un cas aux évaluateurs, quand plus rien ne peut en être influencé."""
    from .jugements import desaccords
    verrouiller(a.db, a.campagne)
    if a.campagne.etat != "figee":
        raise Conflit("La campagne n'est pas en cours.")
    x = cas(a, code)
    if x.revele_le is not None:
        raise Conflit(f"{code} est déjà révélé.")
    ps = passages_du_cas(a.db, x)
    if reste := sum(p.etat not in FINIS for p in ps):
        raise EnAttente(f"{reste} passage(s) sur {code} ne sont pas terminés : aucune piste ne doit pouvoir changer après la révélation.")
    for p in ps:
        if p.etat == "gele":
            n = a.db.scalar(select(func.count()).select_from(Avis).where(Avis.passage_id == p.id, Avis.phase == "aveugle"))
            if n < 2:
                raise EnAttente(f"Il manque {2 - n} avis aveugle(s) sur un passage de {code}.")
            if desaccords(a.db, p, "aveugle"):
                raise EnAttente(f"Un désaccord entre évaluateurs reste à arbitrer sur {code}.")
    scelle.pour_controle(a.db, x)   # l'empreinte posée au dépôt est revérifiée avant ouverture
    x.revele_le, x.revele_par = func.now(), a.user.id
    a.db.flush()
    auditer(a, "revelation", code)
    return x


def manquants(a: Acces) -> list[str]:
    from .jugements import desaccords
    res = []
    for x in liste_cas(a.db, a.campagne):
        if x.revele_le is None:
            res.append(f"{x.code} non révélé")
            continue
        for p in passages_du_cas(a.db, x):
            if p.etat != "gele" or not a.db.scalar(select(PisteGelee.id).where(PisteGelee.passage_id == p.id).limit(1)):
                continue
            n = a.db.scalar(select(func.count()).select_from(Avis).where(Avis.passage_id == p.id, Avis.phase == "issue"))
            if n < 2:
                res.append(f"{x.code} : {2 - n} avis d'issue manquant(s)")
            elif desaccords(a.db, p, "issue"):
                res.append(f"{x.code} : désaccord d'issue non arbitré")
    return res


def clore(a: Acces, motif: str) -> list[str]:
    """Les résultats ne se lisent qu'après clôture, pour que personne n'arrête la campagne au moment favorable. Ce qui manque compte comme inconnu."""
    verrouiller(a.db, a.campagne)
    if a.campagne.etat != "figee":
        raise Conflit("La campagne n'est pas en cours.")
    if a.db.scalar(select(Passage.id).where(Passage.campagne_id == a.campagne.id, Passage.etat == "en_cours").limit(1)):
        raise EnAttente("Un passage est en cours.")
    m = manquants(a)
    if m and len(motif.strip()) < 10:
        raise EnAttente(f"La campagne est incomplète ({len(m)} point(s)). Terminez-la, ou motivez une clôture anticipée : ces points seront publiés comme inconnus.", manquants=m[:20])
    a.campagne.etat, a.campagne.close_le, a.campagne.motif_cloture = "close", func.now(), motif.strip()
    a.db.flush()
    auditer(a, "cloture", "complete" if not m else "anticipee")
    return m


def noms_lecteurs(db: Session, c: Campagne) -> dict[uuid.UUID, str]:
    """Lecteur 1, 2, 3 : les résultats ne nomment personne."""
    ids = sorted(set(db.scalars(select(Passage.lecteur_id).where(Passage.campagne_id == c.id))), key=str)
    return {i: f"Lecteur {n}" for n, i in enumerate(ids, 1)}


