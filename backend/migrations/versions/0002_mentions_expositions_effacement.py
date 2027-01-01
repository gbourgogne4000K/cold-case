"""liens de mention, ouverture constatée unique, pièce effacée, auteur d'origine, clé d'idempotence liée au corps"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from backend.storage.models import MENTIONS

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

NATURES = "'soutien','contradiction','derivation','calcul','famille','perimetre'"
ETATS = "'recu','extraction','pret','partiel','illisible','non_reconnu','reserve','retire','quarantaine'"


def _controle(table: str, colonne: str, valeurs: str) -> None:
    nom = f"{table}_{colonne}_check"
    op.execute(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {nom}")
    op.create_check_constraint(nom, table, f"{colonne} in ({valeurs})")


def upgrade() -> None:
    _controle("liens", "nature", NATURES + ",'mention'")
    _controle("sources", "etat", ETATS + ",'efface'")
    op.add_column("revisions", sa.Column("auteur_origine", sa.String(120), nullable=True))
    op.add_column("idempotences", sa.Column("empreinte", sa.String(64), nullable=True))
    op.add_column("idempotences", sa.Column("acces", postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.create_index("uq_exposition_constatee", "expositions", ["case_id", "source_id", "lecteur"], unique=True,
                    postgresql_where=sa.text("statut = 'constatee' and objet is null and source_id is not null"))
    op.execute(sa.text(MENTIONS).bindparams(c=None))


def downgrade() -> None:
    op.execute("DELETE FROM liens WHERE nature = 'mention'")
    op.execute("UPDATE sources SET etat = 'retire' WHERE etat = 'efface'")
    op.drop_index("uq_exposition_constatee", "expositions")
    op.drop_column("idempotences", "acces")
    op.drop_column("idempotences", "empreinte")
    op.drop_column("revisions", "auteur_origine")
    _controle("liens", "nature", NATURES)
    _controle("sources", "etat", ETATS)
