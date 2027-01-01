from alembic import context

from backend.config import config as cc
from backend.storage import models  # noqa: F401
from backend.storage.base import Base, moteur

with moteur(cc().url_base).connect() as c:
    context.configure(connection=c, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
