"""espace provisoire entre deux vagues, tâche arrêtée par un filtre de sécurité, motif d'une pause"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None

ETATS = ("'planifie','pret','actif','attente_entree','a_revoir','nouvelle_tentative','reussi','partiel',"
         "'echoue','trop_ancien','annule','annule_dependance','pause','rapprochement'")


def _etats(valeurs: str) -> None:
    op.execute("ALTER TABLE taches DROP CONSTRAINT IF EXISTS taches_etat_check")
    op.create_check_constraint("taches_etat_check", "taches", f"etat in ({valeurs})")


def upgrade() -> None:
    _etats(ETATS + ",'filtre'")
    op.add_column("executions", sa.Column("motif", sa.Text(), server_default="", nullable=False))
    op.create_table(
        "provisoires",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("case_id", sa.Uuid(), sa.ForeignKey("cases.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("executions.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("proposition_id", sa.Uuid(), sa.ForeignKey("propositions.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("code", sa.String(30), nullable=False),
        sa.Column("categorie", sa.String(10), nullable=False),
        sa.Column("module", sa.String(3), nullable=True),
        sa.Column("cree", sa.Boolean(), nullable=False),
        sa.Column("reel", sa.String(30), nullable=True),
        sa.Column("contenu", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.UniqueConstraint("proposition_id", "code"))


def downgrade() -> None:
    op.drop_table("provisoires")
    op.drop_column("executions", "motif")
    op.execute("UPDATE taches SET etat = 'echoue' WHERE etat = 'filtre'")
    _etats(ETATS)
