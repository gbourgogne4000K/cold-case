"""Comptes locaux et sessions. Argon2id, jeton de session haché en base, jeton CSRF séparé."""
from __future__ import annotations

import datetime as dt
import hashlib
import math
import secrets
import threading
import time
from collections.abc import Callable

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.config import config
from backend.domain import droits
from backend.domain.erreurs import Conflit, Interdit, Invalide, NonAuthentifie, TropDeTentatives
from backend.storage.models import Case, CaseMember, SessionWeb, User

_H = PasswordHasher()
_LEURRE = _H.hash(secrets.token_hex(16))


ADMIN_IA = "Un compte utilisé par une IA ne peut pas administrer ce poste."


def creer_utilisateur(db: Session, login: str, nom: str, mot_de_passe: str, *, admin: bool = False, automate: bool = False) -> User:
    login = login.strip().lower()
    if not login or len(mot_de_passe) < 12:
        raise Invalide("Identifiant requis et mot de passe d'au moins 12 caractères.")
    if admin and automate:
        raise Invalide(ADMIN_IA)
    if db.scalar(select(User.id).where(User.login == login)):
        raise Conflit("Cet identifiant existe déjà.")
    u = User(login=login, nom=nom.strip() or login, mot_de_passe=_H.hash(mot_de_passe), admin_technique=admin, automate=automate)
    db.add(u)
    db.flush()
    return u


def initialiser(db: Session, login: str, nom: str, mot_de_passe: str) -> User:
    """Premier compte, possible une seule fois."""
    from sqlalchemy import text
    db.execute(text("select pg_advisory_xact_lock(730)"))
    if db.scalar(select(func.count()).select_from(User)):
        raise Conflit("L'installation a déjà un compte.")
    return creer_utilisateur(db, login, nom, mot_de_passe, admin=True)


# --- Comptes utilisés par une IA -------------------------------------------------------------------

# Contrôles ajoutés par les paquets qui tiennent leurs propres places de personne : chacun lève `Invalide` si ce compte en occupe une.
PLACES_DE_PERSONNE: list[Callable[[Session, User], None]] = []


def exiger_personne(db: Session, user: User, refus: str) -> None:
    """Refuse un compte utilisé par une IA. Son réglage ne peut plus changer jusqu'à la fin de la transaction."""
    if db.scalar(select(User.automate).where(User.id == user.id).with_for_update(read=True)):
        raise Interdit(refus)


def regler_automate(db: Session, u: User, automate: bool, demandeur: User) -> None:
    """Déclare qu'une IA utilise ce compte, ou qu'une personne le reprend. Ce qui est déjà écrit garde son origine.

    La cause d'un refus est nommée. Un dossier ne l'est que si le demandeur en est membre."""
    db.refresh(u, with_for_update={"key_share": True})
    if automate and not u.automate:
        if u.admin_technique:
            raise Invalide(ADMIN_IA)
        siens = select(CaseMember.case_id).where(CaseMember.user_id == demandeur.id)
        tenus = db.execute(select(Case.code, CaseMember.role, Case.id.in_(siens)).join(CaseMember, CaseMember.case_id == Case.id)
                           .where(CaseMember.user_id == u.id, CaseMember.role.in_(droits.ROLES_DE_PERSONNE)).order_by(Case.code)).all()
        if tenus:
            connus = [f"{code} ({role})" for code, role, connu in tenus if connu]
            ou = f"Dossiers que vous voyez : {', '.join(connus)}. " if connus else ""
            raise Invalide(f"Ce compte est responsable ou relecteur dans au moins un dossier, ce qu'une IA ne peut pas être. {ou}Un responsable doit d'abord changer son rôle.",
                           cause="role_reserve", dossiers=connus)
        for refus in PLACES_DE_PERSONNE:
            refus(db, u)
    u.automate = automate
    db.flush()


def _h(jeton: str) -> str:
    return hashlib.sha256(jeton.encode()).hexdigest()


# --- Ralentissement des essais. En mémoire : une seule application, et un redémarrage ne rend rien d'autre qu'un essai.
LIBRES, PLAFOND_S = 5, 60
_echecs: dict[str, tuple[int, float]] = {}
_verrou = threading.Lock()


def _attente(login: str) -> int:
    with _verrou:
        n, le = _echecs.get(login, (0, 0.0))
    if n < LIBRES:
        return 0
    return max(0, math.ceil(le + min(2 ** (n - LIBRES), PLAFOND_S) - time.monotonic()))


def _noter(login: str, echec: bool) -> None:
    with _verrou:
        if not echec:
            _echecs.pop(login, None)
            return
        if len(_echecs) > 10_000:   # des identifiants inventés ne remplissent pas la mémoire
            seuil = time.monotonic() - 15 * 60
            for k in [k for k, (_, le) in _echecs.items() if le < seuil] or list(_echecs)[:5_000]:
                del _echecs[k]
        _echecs[login] = (_echecs.get(login, (0, 0.0))[0] + 1, time.monotonic())


def connecter(db: Session, login: str, mot_de_passe: str) -> tuple[User, str, str]:
    login = login.strip().lower()[:200]
    if s := _attente(login):   # même réponse pour un compte qui n'existe pas
        raise TropDeTentatives(f"Trop d'essais. Réessayez dans {s} seconde(s).", attente_s=s)
    u = db.scalar(select(User).where(User.login == login))
    try:
        _H.verify(u.mot_de_passe if u else _LEURRE, mot_de_passe)
    except (VerifyMismatchError, InvalidHashError):
        u = None
    if u is None or not u.actif or u.compte_service:
        _noter(login, True)
        raise NonAuthentifie("Identifiant ou mot de passe incorrect.")
    _noter(login, False)
    jeton, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    db.add(SessionWeb(empreinte=_h(jeton), user_id=u.id, csrf=csrf,
                      expire_le=dt.datetime.now(dt.UTC) + dt.timedelta(hours=config().duree_session_h)))
    db.flush()
    return u, jeton, csrf


def session(db: Session, jeton: str | None) -> tuple[User, SessionWeb]:
    s = db.get(SessionWeb, _h(jeton)) if jeton else None
    if s is None or s.expire_le < dt.datetime.now(dt.UTC):
        raise NonAuthentifie("Connexion requise.")
    u = db.get(User, s.user_id)
    if u is None or not u.actif:
        raise NonAuthentifie("Connexion requise.")
    return u, s


def deconnecter(db: Session, jeton: str) -> None:
    if s := db.get(SessionWeb, _h(jeton)):
        db.delete(s)
