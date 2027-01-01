"""évaluation à l'aveugle (X06) : tables séparées des dossiers, versions figées non modifiables"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

FIGEES = ("evaluation_protocoles", "evaluation_scelles", "evaluation_propositions", "evaluation_avis", "evaluation_arbitrages")


def upgrade() -> None:
    op.create_table('evaluation_campagnes',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('titre', sa.String(length=200), nullable=False),
    sa.Column('lot', sa.String(length=10), nullable=False),
    sa.Column('graine', sa.BigInteger(), nullable=False),
    sa.Column('etat', sa.String(length=20), nullable=False),
    sa.Column('protocole_version', sa.Integer(), nullable=False),
    sa.Column('versions', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('controle', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('motif_cloture', sa.Text(), nullable=False),
    sa.Column('cree_par', sa.UUID(), nullable=False),
    sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('figee_le', sa.DateTime(timezone=True), nullable=True),
    sa.Column('close_le', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("etat in ('preparation','figee','close')"),
    sa.CheckConstraint("lot in ('pilote','reserve')"),
    sa.ForeignKeyConstraint(['cree_par'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_evaluation_campagnes_cree_par'), 'evaluation_campagnes', ['cree_par'], unique=False)
    op.create_table('evaluation_cas',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('campagne_id', sa.UUID(), nullable=False),
    sa.Column('code', sa.String(length=20), nullable=False),
    sa.Column('dossier_source', sa.UUID(), nullable=True),
    sa.Column('coupure', sa.Date(), nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('fuseau', sa.String(length=60), nullable=True),
    sa.Column('fictif', sa.Boolean(), nullable=False),
    sa.Column('autorisation', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('difficulte', sa.Integer(), nullable=False),
    sa.Column('pieces', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('octets', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('empreinte', sa.String(length=64), nullable=False),
    sa.Column('empreinte_scelle', sa.String(length=64), nullable=False),
    sa.Column('revele_le', sa.DateTime(timezone=True), nullable=True),
    sa.Column('revele_par', sa.UUID(), nullable=True),
    sa.CheckConstraint('difficulte between 1 and 3'),
    sa.ForeignKeyConstraint(['campagne_id'], ['evaluation_campagnes.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['dossier_source'], ['cases.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['revele_par'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('campagne_id', 'code')
    )
    op.create_index(op.f('ix_evaluation_cas_campagne_id'), 'evaluation_cas', ['campagne_id'], unique=False)
    op.create_index(op.f('ix_evaluation_cas_empreinte'), 'evaluation_cas', ['empreinte'], unique=False)
    op.create_table('evaluation_participants',
    sa.Column('campagne_id', sa.UUID(), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('role', sa.String(length=20), nullable=False),
    sa.Column('nature', sa.String(length=10), nullable=False),
    sa.CheckConstraint("nature in ('humain','simule')"),
    sa.CheckConstraint("role in ('responsable','lecteur','evaluateur')"),
    sa.ForeignKeyConstraint(['campagne_id'], ['evaluation_campagnes.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('campagne_id', 'user_id')
    )
    op.create_table('evaluation_protocoles',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('campagne_id', sa.UUID(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('contenu', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('empreinte', sa.String(length=64), nullable=False),
    sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['campagne_id'], ['evaluation_campagnes.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('campagne_id', 'version')
    )
    op.create_index(op.f('ix_evaluation_protocoles_campagne_id'), 'evaluation_protocoles', ['campagne_id'], unique=False)
    op.create_table('evaluation_expositions',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('cas_id', sa.UUID(), nullable=False),
    sa.Column('user_id', sa.UUID(), nullable=False),
    sa.Column('statut', sa.String(length=12), nullable=False),
    sa.Column('detail', sa.Text(), nullable=False),
    sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("statut in ('declaree','constatee')"),
    sa.ForeignKeyConstraint(['cas_id'], ['evaluation_cas.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_evaluation_expositions_cas_id'), 'evaluation_expositions', ['cas_id'], unique=False)
    op.create_index(op.f('ix_evaluation_expositions_user_id'), 'evaluation_expositions', ['user_id'], unique=False)
    op.create_index('uq_evaluation_exposition', 'evaluation_expositions', ['cas_id', 'user_id', 'statut', 'detail'], unique=True)
    op.create_table('evaluation_passages',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('campagne_id', sa.UUID(), nullable=False),
    sa.Column('cas_id', sa.UUID(), nullable=False),
    sa.Column('lecteur_id', sa.UUID(), nullable=False),
    sa.Column('condition', sa.String(length=30), nullable=False),
    sa.Column('ordre', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=16), nullable=False),
    sa.Column('code_aveugle', sa.String(length=16), nullable=False),
    sa.Column('etat', sa.String(length=20), nullable=False),
    sa.Column('version', sa.String(length=64), nullable=True),
    sa.Column('copie_id', sa.UUID(), nullable=True),
    sa.Column('debut_le', sa.DateTime(timezone=True), nullable=True),
    sa.Column('limite_le', sa.DateTime(timezone=True), nullable=True),
    sa.Column('fin_le', sa.DateTime(timezone=True), nullable=True),
    sa.Column('brouillon', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('brouillon_le', sa.DateTime(timezone=True), nullable=True),
    sa.Column('abstention', sa.Text(), nullable=True),
    sa.Column('refus', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('consommation', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('ecarts', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.CheckConstraint("condition in ('recherche_seule','application_initiale','application_augmentee')"),
    sa.CheckConstraint("etat in ('prevu','en_cours','gele','non_rendu','abandonne')"),
    sa.ForeignKeyConstraint(['campagne_id'], ['evaluation_campagnes.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['cas_id'], ['evaluation_cas.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['copie_id'], ['cases.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['lecteur_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('campagne_id', 'lecteur_id', 'ordre'),
    sa.UniqueConstraint('cas_id', 'lecteur_id'),
    sa.UniqueConstraint('code'),
    sa.UniqueConstraint('code_aveugle')
    )
    op.create_index(op.f('ix_evaluation_passages_campagne_id'), 'evaluation_passages', ['campagne_id'], unique=False)
    op.create_index(op.f('ix_evaluation_passages_cas_id'), 'evaluation_passages', ['cas_id'], unique=False)
    op.create_index(op.f('ix_evaluation_passages_lecteur_id'), 'evaluation_passages', ['lecteur_id'], unique=False)
    op.create_table('evaluation_scelles',
    sa.Column('cas_id', sa.UUID(), nullable=False),
    sa.Column('corrige', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('pieces', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.ForeignKeyConstraint(['cas_id'], ['evaluation_cas.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('cas_id')
    )
    op.create_table('evaluation_arbitrages',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('passage_id', sa.UUID(), nullable=False),
    sa.Column('phase', sa.String(length=10), nullable=False),
    sa.Column('arbitre_id', sa.UUID(), nullable=False),
    sa.Column('aveugle', sa.Boolean(), nullable=False),
    sa.Column('contenu', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("phase in ('aveugle','issue')"),
    sa.ForeignKeyConstraint(['arbitre_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['passage_id'], ['evaluation_passages.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('passage_id', 'phase')
    )
    op.create_index(op.f('ix_evaluation_arbitrages_arbitre_id'), 'evaluation_arbitrages', ['arbitre_id'], unique=False)
    op.create_index(op.f('ix_evaluation_arbitrages_passage_id'), 'evaluation_arbitrages', ['passage_id'], unique=False)
    op.create_table('evaluation_avis',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('passage_id', sa.UUID(), nullable=False),
    sa.Column('evaluateur_id', sa.UUID(), nullable=False),
    sa.Column('phase', sa.String(length=10), nullable=False),
    sa.Column('contenu', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("phase in ('aveugle','issue')"),
    sa.ForeignKeyConstraint(['evaluateur_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['passage_id'], ['evaluation_passages.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('passage_id', 'evaluateur_id', 'phase')
    )
    op.create_index(op.f('ix_evaluation_avis_evaluateur_id'), 'evaluation_avis', ['evaluateur_id'], unique=False)
    op.create_index(op.f('ix_evaluation_avis_passage_id'), 'evaluation_avis', ['passage_id'], unique=False)
    op.create_table('evaluation_propositions',
    sa.Column('id', sa.UUID(), nullable=False),
    sa.Column('passage_id', sa.UUID(), nullable=False),
    sa.Column('rang', sa.Integer(), nullable=False),
    sa.Column('contenu', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('cree_le', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('rang between 1 and 3'),
    sa.ForeignKeyConstraint(['passage_id'], ['evaluation_passages.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('passage_id', 'rang')
    )
    op.create_index(op.f('ix_evaluation_propositions_passage_id'), 'evaluation_propositions', ['passage_id'], unique=False)
    for t in FIGEES:
        op.execute(f"CREATE TRIGGER {t}_immuables BEFORE UPDATE ON {t} FOR EACH ROW EXECUTE FUNCTION cc_immuable()")


def downgrade() -> None:
    op.drop_index(op.f('ix_evaluation_propositions_passage_id'), table_name='evaluation_propositions')
    op.drop_table('evaluation_propositions')
    op.drop_index(op.f('ix_evaluation_avis_passage_id'), table_name='evaluation_avis')
    op.drop_index(op.f('ix_evaluation_avis_evaluateur_id'), table_name='evaluation_avis')
    op.drop_table('evaluation_avis')
    op.drop_index(op.f('ix_evaluation_arbitrages_passage_id'), table_name='evaluation_arbitrages')
    op.drop_index(op.f('ix_evaluation_arbitrages_arbitre_id'), table_name='evaluation_arbitrages')
    op.drop_table('evaluation_arbitrages')
    op.drop_table('evaluation_scelles')
    op.drop_index(op.f('ix_evaluation_passages_lecteur_id'), table_name='evaluation_passages')
    op.drop_index(op.f('ix_evaluation_passages_cas_id'), table_name='evaluation_passages')
    op.drop_index(op.f('ix_evaluation_passages_campagne_id'), table_name='evaluation_passages')
    op.drop_table('evaluation_passages')
    op.drop_index('uq_evaluation_exposition', table_name='evaluation_expositions')
    op.drop_index(op.f('ix_evaluation_expositions_user_id'), table_name='evaluation_expositions')
    op.drop_index(op.f('ix_evaluation_expositions_cas_id'), table_name='evaluation_expositions')
    op.drop_table('evaluation_expositions')
    op.drop_index(op.f('ix_evaluation_protocoles_campagne_id'), table_name='evaluation_protocoles')
    op.drop_table('evaluation_protocoles')
    op.drop_table('evaluation_participants')
    op.drop_index(op.f('ix_evaluation_cas_empreinte'), table_name='evaluation_cas')
    op.drop_index(op.f('ix_evaluation_cas_campagne_id'), table_name='evaluation_cas')
    op.drop_table('evaluation_cas')
    op.drop_index(op.f('ix_evaluation_campagnes_cree_par'), table_name='evaluation_campagnes')
    op.drop_table('evaluation_campagnes')
