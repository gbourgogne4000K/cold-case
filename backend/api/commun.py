"""Dépendances HTTP : session, CSRF, origine, contexte de dossier, idempotence."""
from __future__ import annotations

import secrets
from typing import Annotated, Callable, Iterator

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from backend.domain import comptes, contexte, droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Interdit
from backend.storage.base import fabrique
from backend.storage.models import Idempotence, User

COOKIE = "cc_session"


def base() -> Iterator[Session]:
    """Transaction par requête : validée si la route réussit, annulée sinon."""
    db = fabrique()()
    try:
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()


Db = Annotated[Session, Depends(base, scope="function")]


def utilisateur(request: Request, db: Db) -> User:
    u, s = comptes.session(db, request.cookies.get(COOKIE))
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        verifier_origine(request)
        if not secrets.compare_digest(request.headers.get("x-csrf-token", ""), s.csrf):
            raise Interdit("Jeton de formulaire absent ou périmé. Rechargez la page.")
    return u


def verifier_origine(request: Request) -> None:
    o = request.headers.get("origin")
    if o is not None and o.split("://", 1)[-1] != request.headers.get("host"):
        raise Interdit("Origine refusée.")


Utilisateur = Annotated[User, Depends(utilisateur)]


def dossier(action: str = droits.LIRE) -> Callable[..., Ctx]:
    def dep(case: str, request: Request, db: Db, user: Utilisateur) -> Ctx:
        return contexte.ouvrir(db, case, user, action, correlation=request.state.correlation)
    return dep


Lecture = Annotated[Ctx, Depends(dossier(droits.LIRE))]
Ecriture = Annotated[Ctx, Depends(dossier(droits.ECRIRE))]
Revue = Annotated[Ctx, Depends(dossier(droits.REVOIR))]
Decision = Annotated[Ctx, Depends(dossier(droits.DECIDER))]
Administration = Annotated[Ctx, Depends(dossier(droits.ADMINISTRER))]
Export = Annotated[Ctx, Depends(dossier(droits.EXPORTER))]
Lancement = Annotated[Ctx, Depends(dossier(droits.LANCER))]
def _cle(cle: Annotated[str | None, Header(alias="Idempotency-Key", max_length=120)] = None) -> str | None:
    return cle


Cle = Annotated[str | None, Depends(_cle)]


def idempotent(ctx: Ctx, route: str, cle: str | None, action: Callable[[], dict]) -> dict:
    """Une même clé, sur la même route et le même dossier, rend la première réponse sans refaire l'action."""
    if not cle:
        return action()
    from backend.storage.depot import verrouiller
    verrouiller(ctx.db, ctx.case)
    portee = f"{ctx.case.id}:{ctx.user.id}:{route}"
    if (i := ctx.db.get(Idempotence, (portee, cle))) is not None:
        return i.reponse
    r = action()
    ctx.db.add(Idempotence(portee=portee, cle=cle, reponse=r))
    return r
