"""État de l'installation, premier compte, connexion, utilisateurs."""
from __future__ import annotations

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text

from backend.api.commun import COOKIE, Db, Utilisateur, verifier_origine
from backend.config import config
from backend.domain import comptes
from backend.domain.erreurs import Interdit, Introuvable, Invalide
from backend.storage.depot import auditer
from backend.storage.models import SessionWeb, User

router = APIRouter(tags=["comptes"])


class Identifiants(BaseModel):
    login: str
    mot_de_passe: str


class NouveauCompte(Identifiants):
    nom: str = ""
    admin_technique: bool = False
    automate: bool = Field(False, title="Ce compte est utilisé par une IA")


def _profil(u: User, csrf: str | None = None) -> dict:
    return {"id": str(u.id), "login": u.login, "nom": u.nom, "admin_technique": u.admin_technique, "automate": u.automate, "csrf": csrf}


def _cookie(r: Response, jeton: str) -> None:
    r.set_cookie(COOKIE, jeton, httponly=True, samesite="strict", secure=config().cookie_securise, path="/", max_age=config().duree_session_h * 3600)


@router.get("/sante")
def sante(db: Db) -> dict:
    db.execute(text("select 1"))
    return {"base": "ok", "initialise": bool(db.scalar(select(func.count()).select_from(User)))}


@router.post("/initialisation", status_code=201)
def initialisation(c: NouveauCompte, request: Request, r: Response, db: Db) -> dict:
    verifier_origine(request)
    if c.automate:
        raise Invalide(comptes.ADMIN_IA)
    comptes.initialiser(db, c.login, c.nom, c.mot_de_passe)
    u, jeton, csrf = comptes.connecter(db, c.login, c.mot_de_passe)
    auditer(db, "initialisation", user=u)
    _cookie(r, jeton)
    return _profil(u, csrf)


@router.post("/session")
def connexion(c: Identifiants, request: Request, r: Response, db: Db) -> dict:
    verifier_origine(request)
    u, jeton, csrf = comptes.connecter(db, c.login, c.mot_de_passe)
    auditer(db, "connexion", user=u)
    _cookie(r, jeton)
    return _profil(u, csrf)


@router.get("/session")
def moi(request: Request, db: Db) -> dict:
    u, s = comptes.session(db, request.cookies.get(COOKIE))
    return _profil(u, s.csrf)


@router.delete("/session")
def deconnexion(request: Request, r: Response, db: Db, _: Utilisateur) -> dict:
    comptes.deconnecter(db, request.cookies[COOKIE])
    r.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/utilisateurs")
def utilisateurs(db: Db, _: Utilisateur) -> list[dict]:
    return [{"id": str(u.id), "login": u.login, "nom": u.nom, "actif": u.actif, "admin_technique": u.admin_technique, "automate": u.automate}
            for u in db.scalars(select(User).order_by(User.login))]


@router.post("/utilisateurs", status_code=201)
def ajouter(c: NouveauCompte, db: Db, user: Utilisateur) -> dict:
    if not user.admin_technique:
        raise Interdit("Réservé à l'administrateur technique.")
    u = comptes.creer_utilisateur(db, c.login, c.nom, c.mot_de_passe, admin=c.admin_technique, automate=c.automate)
    auditer(db, "compte_cree_ia" if u.automate else "compte_cree", user=user, objet=u.login)
    return _profil(u)


class ReglageCompte(BaseModel):
    """Seul ce qui est donné change."""
    model_config = ConfigDict(extra="forbid")
    actif: bool | None = None
    automate: bool | None = Field(None, title="Ce compte est utilisé par une IA")


@router.patch("/utilisateurs/{uid}")
def regler(uid: str, a: ReglageCompte, db: Db, user: Utilisateur) -> dict:
    if not user.admin_technique:
        raise Interdit("Réservé à l'administrateur technique.")
    u = next((x for x in db.scalars(select(User)) if str(x.id) == uid), None)
    if u is None:
        raise Introuvable("Compte introuvable.")
    if a.automate is not None and a.automate != u.automate:
        comptes.regler_automate(db, u, a.automate, user)
        auditer(db, "compte_declare_ia" if a.automate else "compte_declare_personne", user=user, objet=u.login)
    if a.actif is None:
        return _profil(u)
    if not a.actif and u.admin_technique:
        db.execute(text("select pg_advisory_xact_lock(730)"))
        if not db.scalar(select(func.count()).select_from(User).where(User.admin_technique, User.actif, User.id != u.id)):
            raise Invalide("C'est le dernier administrateur actif : nommez-en un autre avant de le désactiver.")
    u.actif = a.actif
    if not a.actif:
        for s in db.scalars(select(SessionWeb).where(SessionWeb.user_id == u.id)):
            db.delete(s)
    auditer(db, "compte_active" if a.actif else "compte_desactive", user=user, objet=u.login)
    return _profil(u)
