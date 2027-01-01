"""Comptes locaux et sessions. Argon2id, jeton de session haché en base, jeton CSRF séparé."""
from __future__ import annotations

import datetime as dt
import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.config import config
from backend.domain.erreurs import Conflit, Invalide, NonAuthentifie
from backend.storage.models import SessionWeb, User

_H = PasswordHasher()
_LEURRE = _H.hash(secrets.token_hex(16))


def creer_utilisateur(db: Session, login: str, nom: str, mot_de_passe: str, *, admin: bool = False) -> User:
    login = login.strip().lower()
    if not login or len(mot_de_passe) < 12:
        raise Invalide("Identifiant requis et mot de passe d'au moins 12 caractères.")
    if db.scalar(select(User.id).where(User.login == login)):
        raise Conflit("Cet identifiant existe déjà.")
    u = User(login=login, nom=nom.strip() or login, mot_de_passe=_H.hash(mot_de_passe), admin_technique=admin)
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


def _h(jeton: str) -> str:
    return hashlib.sha256(jeton.encode()).hexdigest()


def connecter(db: Session, login: str, mot_de_passe: str) -> tuple[User, str, str]:
    u = db.scalar(select(User).where(User.login == login.strip().lower()))
    try:
        _H.verify(u.mot_de_passe if u else _LEURRE, mot_de_passe)
    except (VerifyMismatchError, InvalidHashError):
        u = None
    if u is None or not u.actif or u.compte_service:
        raise NonAuthentifie("Identifiant ou mot de passe incorrect.")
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
