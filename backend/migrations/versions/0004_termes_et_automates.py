"""termes examinés avant envoi, origine « ia » des écritures d'un automate"""
import sqlalchemy as sa
from alembic import op

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None

ORIGINES = "'humain','agent','calcul','import'"


def _origines(valeurs: str) -> None:
    op.execute("ALTER TABLE revisions DROP CONSTRAINT IF EXISTS revisions_origine_check")
    op.create_check_constraint("revisions_origine_check", "revisions", f"origine in ({valeurs})")


def upgrade() -> None:
    _origines(ORIGINES + ",'ia'")
    op.add_column("users", sa.Column("automate", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_table(
        "termes_examines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("terme", sa.Text(), nullable=False),
        sa.Column("affiche", sa.Text(), nullable=False),
        sa.Column("par", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("le", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("case_id", "terme"))


def downgrade() -> None:
    op.drop_table("termes_examines")
    # Une écriture d'automate n'est pas humaine : « agent » est la seule ancienne valeur qui ne mente pas.
    op.execute("UPDATE revisions SET origine = 'agent' WHERE origine = 'ia'")
    _origines(ORIGINES)
    op.drop_column("users", "automate")
