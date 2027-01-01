"""Moteur SQL et sessions. Une transaction par requête ou par étape de travailleur."""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.config import config


class Base(DeclarativeBase):
    pass


@lru_cache(maxsize=8)
def moteur(url: str):
    return create_engine(url, pool_size=10, max_overflow=20, pool_pre_ping=True)


def fabrique() -> sessionmaker[Session]:
    return sessionmaker(moteur(config().url_base), expire_on_commit=False)


@contextmanager
def transaction():
    s = fabrique()()
    try:
        yield s
        s.commit()
    except BaseException:
        s.rollback()
        raise
    finally:
        s.close()
