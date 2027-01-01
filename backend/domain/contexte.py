"""Contexte d'une action : base, dossier, utilisateur, rôle. Toute lecture métier passe par lui."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.storage.models import Case, CaseMember, User

from . import droits, politiques
from .erreurs import Introuvable


@dataclass
class Ctx:
    db: Session
    case: Case
    user: User | None
    role: str | None
    correlation: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    origine: str = "humain"  # humain, agent, calcul, import
    # Liste positive de sources pour une tâche ; None = droits de l'utilisateur.
    lot: frozenset[str] | None = None
    # Fiche en cours d'écriture : elle ne se marque pas elle-même « à réexaminer ».
    fiche: str | None = None
    _visibles: frozenset | None = None
    _secretes: frozenset = frozenset()
    _ouvertes: set = field(default_factory=set)

    def exiger(self, action: str) -> None:
        droits.exiger(self.role, action)

    def oublier_droits(self) -> None:
        self._visibles = None


def ouvrir(db: Session, case_id, user: User | None, action: str = droits.LIRE, **kw) -> Ctx:
    """Un dossier inaccessible est « introuvable » : on ne révèle pas son existence."""
    try:
        cid = case_id if isinstance(case_id, uuid.UUID) else uuid.UUID(str(case_id))
    except ValueError:
        raise Introuvable("Dossier introuvable.") from None
    case = db.get(Case, cid)
    role = None
    if case and user and user.actif:
        role = db.scalar(select(CaseMember.role).where(CaseMember.case_id == cid, CaseMember.user_id == user.id))
    if case is None or role is None or (role != "responsable" and politiques.ferme(case.politiques)):
        raise Introuvable("Dossier introuvable.")
    ctx = Ctx(db=db, case=case, user=user, role=role, **kw)
    ctx.exiger(action)
    return ctx
