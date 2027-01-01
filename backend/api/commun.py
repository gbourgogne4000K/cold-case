"""Dépendances HTTP : session, CSRF, origine, contexte de dossier, idempotence."""
from __future__ import annotations

import hashlib
import secrets
from typing import Annotated, Callable, Iterator

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domain import comptes, contexte, droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Interdit
from backend.storage.base import fabrique
from backend.storage.models import Idempotence, Source, User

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
        # En octets : la comparaison de chaînes refuse les caractères non ASCII en levant une erreur.
        if not secrets.compare_digest(request.headers.get("x-csrf-token", "").encode("utf-8", "surrogateescape"), s.csrf.encode()):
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


class CleIdempotence(str):
    """Clé reçue, avec l'empreinte du corps qui l'accompagnait."""
    empreinte: str | None = None


async def _cle(request: Request, cle: Annotated[str | None, Header(alias="Idempotency-Key", max_length=120)] = None) -> str | None:
    if not cle:
        return None
    k = CleIdempotence(cle)
    try:
        k.empreinte = hashlib.sha256(await request.body()).hexdigest()
    except RuntimeError:   # formulaire à fichier, déjà consommé : l'import compare lui-même l'empreinte des octets
        pass
    return k


Cle = Annotated[str | None, Depends(_cle)]


def _acces(ctx: Ctx) -> list[str]:
    from backend.storage.depot import sources_visibles
    ctx.oublier_droits()
    vis = sources_visibles(ctx)
    return [ctx.role or "", *sorted(c for i, c in ctx.db.execute(select(Source.id, Source.code).where(Source.case_id == ctx.case.id)) if i in vis)]


def idempotent(ctx: Ctx, route: str, cle: str | None, action: Callable[[], dict]) -> dict:
    """Une même clé, sur la même route et le même dossier, rend la première réponse sans refaire l'action.

    Un corps différent sous la même clé est un conflit. Une réponse n'est pas rendue si son lecteur a perdu depuis un accès qu'il avait.
    """
    if not cle:
        return action()
    from backend.storage.depot import verrouiller
    verrouiller(ctx.db, ctx.case)
    portee, empreinte = f"{ctx.case.id}:{ctx.user.id}:{route}", getattr(cle, "empreinte", None)
    if (i := ctx.db.get(Idempotence, (portee, str(cle)))) is not None:
        if i.empreinte and empreinte and i.empreinte != empreinte:
            raise Conflit("Cette clé d'idempotence a déjà servi pour une autre demande. Employez une nouvelle clé.")
        a = _acces(ctx)
        if i.acces is not None and (i.acces[0] != a[0] or not set(i.acces[1:]) <= set(a[1:])):
            raise Conflit("Cette demande a déjà été traitée. Vos accès ont changé depuis : relisez le dossier au lieu de reprendre l'ancienne réponse.")
        return i.reponse
    r = action()
    ctx.db.add(Idempotence(portee=portee, cle=str(cle), reponse=r, empreinte=empreinte, acces=_acces(ctx)))
    return r
