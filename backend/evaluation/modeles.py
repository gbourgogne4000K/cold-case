"""Tables de l'évaluation.

Elles appartiennent au registre de `Base`, mais à un jeu de métadonnées distinct : la sauvegarde d'un dossier parcourt `Base.metadata`
et ne peut donc ni les emporter ni les restaurer. Le corrigé et les pièces réservées tiennent dans une table à part, `evaluation_scelles`,
lue par le seul fichier `scelle.py`.
"""
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, MetaData, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.storage.base import Base
from backend.storage.models import Case, User


class BaseEvaluation(Base):
    __abstract__ = True
    metadata = MetaData()


def _id():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _maintenant():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _date():
    return mapped_column(DateTime(timezone=True))


def _user():
    return mapped_column(ForeignKey(User.__table__.c.id), index=True)


def _campagne():
    return mapped_column(ForeignKey("evaluation_campagnes.id", ondelete="CASCADE"), index=True)


def _passage():
    return mapped_column(ForeignKey("evaluation_passages.id", ondelete="CASCADE"), index=True)


class Campagne(BaseEvaluation):
    __tablename__ = "evaluation_campagnes"
    id: Mapped[uuid.UUID] = _id()
    titre: Mapped[str] = mapped_column(String(200))
    lot: Mapped[str] = mapped_column(String(10))
    graine: Mapped[int] = mapped_column(BigInteger)
    etat: Mapped[str] = mapped_column(String(20), default="preparation")
    protocole_version: Mapped[int] = mapped_column(Integer, default=1)
    versions: Mapped[dict] = mapped_column(JSONB, default=dict)      # empreinte du logiciel par condition, au figement
    controle: Mapped[dict] = mapped_column(JSONB, default=dict)      # équilibre constaté de l'affectation
    motif_cloture: Mapped[str] = mapped_column(Text, default="")
    cree_par: Mapped[uuid.UUID] = _user()
    cree_le: Mapped[dt.datetime] = _maintenant()
    figee_le: Mapped[dt.datetime | None] = _date()
    close_le: Mapped[dt.datetime | None] = _date()
    __table_args__ = (CheckConstraint("lot in ('pilote','reserve')"), CheckConstraint("etat in ('preparation','figee','close')"))


class ProtocoleVersion(BaseEvaluation):
    """Chaque version enregistrée reste lisible. La dernière avant le figement fait foi."""
    __tablename__ = "evaluation_protocoles"
    id: Mapped[uuid.UUID] = _id()
    campagne_id: Mapped[uuid.UUID] = _campagne()
    version: Mapped[int] = mapped_column(Integer)
    contenu: Mapped[dict] = mapped_column(JSONB)
    empreinte: Mapped[str] = mapped_column(String(64))
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("campagne_id", "version"),)


class Participant(BaseEvaluation):
    """Un seul rôle par personne et par campagne : qui connaît le corrigé ne lit pas, qui lit n'évalue pas."""
    __tablename__ = "evaluation_participants"
    campagne_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluation_campagnes.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(User.__table__.c.id), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))
    nature: Mapped[str] = mapped_column(String(10))
    __table_args__ = (CheckConstraint("role in ('responsable','lecteur','evaluateur')"), CheckConstraint("nature in ('humain','simule')"))


class Cas(BaseEvaluation):
    """Ce qu'un lecteur peut voir à la date de coupure. Le reste est dans `Scelle`."""
    __tablename__ = "evaluation_cas"
    id: Mapped[uuid.UUID] = _id()
    campagne_id: Mapped[uuid.UUID] = _campagne()
    code: Mapped[str] = mapped_column(String(20))
    dossier_source: Mapped[uuid.UUID | None] = mapped_column(ForeignKey(Case.__table__.c.id, ondelete="SET NULL"))
    coupure: Mapped[dt.date] = mapped_column(Date)
    question: Mapped[str] = mapped_column(Text)
    fuseau: Mapped[str | None] = mapped_column(String(60))
    fictif: Mapped[bool] = mapped_column(Boolean)
    autorisation: Mapped[dict | None] = mapped_column(JSONB)
    difficulte: Mapped[int] = mapped_column(Integer)
    pieces: Mapped[list] = mapped_column(JSONB)                      # [{code, lignes}] seulement
    octets: Mapped[list] = mapped_column(JSONB, default=list)        # empreintes des fichiers d'origine, pour constater une exposition
    empreinte: Mapped[str] = mapped_column(String(64), index=True)
    empreinte_scelle: Mapped[str] = mapped_column(String(64))
    revele_le: Mapped[dt.datetime | None] = _date()
    revele_par: Mapped[uuid.UUID | None] = mapped_column(ForeignKey(User.__table__.c.id))
    __table_args__ = (UniqueConstraint("campagne_id", "code"), CheckConstraint("difficulte between 1 and 3"))


class Scelle(BaseEvaluation):
    """Corrigé et pièces réservées. Jamais modifiable ; lecture par `scelle.py` uniquement."""
    __tablename__ = "evaluation_scelles"
    cas_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluation_cas.id", ondelete="CASCADE"), primary_key=True)
    corrige: Mapped[dict] = mapped_column(JSONB)
    pieces: Mapped[list] = mapped_column(JSONB)


class Passage(BaseEvaluation):
    """Un lecteur, un cas, une condition. `code` sert au lecteur, `code_aveugle` aux évaluateurs : rien ne les relie pour eux."""
    __tablename__ = "evaluation_passages"
    id: Mapped[uuid.UUID] = _id()
    campagne_id: Mapped[uuid.UUID] = _campagne()
    cas_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluation_cas.id", ondelete="CASCADE"), index=True)
    lecteur_id: Mapped[uuid.UUID] = _user()
    condition: Mapped[str] = mapped_column(String(30))
    ordre: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    code_aveugle: Mapped[str] = mapped_column(String(16), unique=True)
    etat: Mapped[str] = mapped_column(String(20), default="prevu")
    version: Mapped[str | None] = mapped_column(String(64))
    copie_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey(Case.__table__.c.id, ondelete="SET NULL"))
    debut_le: Mapped[dt.datetime | None] = _date()
    limite_le: Mapped[dt.datetime | None] = _date()
    fin_le: Mapped[dt.datetime | None] = _date()
    brouillon: Mapped[dict | None] = mapped_column(JSONB)
    brouillon_le: Mapped[dt.datetime | None] = _date()
    abstention: Mapped[str | None] = mapped_column(Text)
    refus: Mapped[dict] = mapped_column(JSONB, default=dict)         # nombre de dépôts refusés, par raison
    consommation: Mapped[dict] = mapped_column(JSONB, default=dict)
    ecarts: Mapped[list] = mapped_column(JSONB, default=list)        # manquements au protocole : hors de la mesure principale
    __table_args__ = (UniqueConstraint("cas_id", "lecteur_id"), UniqueConstraint("campagne_id", "lecteur_id", "ordre"),
                      CheckConstraint("condition in ('recherche_seule','application_initiale','application_augmentee')"),
                      CheckConstraint("etat in ('prevu','en_cours','gele','non_rendu','abandonne')"))


class PisteGelee(BaseEvaluation):
    __tablename__ = "evaluation_propositions"
    id: Mapped[uuid.UUID] = _id()
    passage_id: Mapped[uuid.UUID] = _passage()
    rang: Mapped[int] = mapped_column(Integer)
    contenu: Mapped[dict] = mapped_column(JSONB)
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("passage_id", "rang"), CheckConstraint("rang between 1 and 3"))


class Avis(BaseEvaluation):
    """Phase « aveugle » avant révélation, phase « issue » après. Deux avis par phase, chacun définitif."""
    __tablename__ = "evaluation_avis"
    id: Mapped[uuid.UUID] = _id()
    passage_id: Mapped[uuid.UUID] = _passage()
    evaluateur_id: Mapped[uuid.UUID] = _user()
    phase: Mapped[str] = mapped_column(String(10))
    contenu: Mapped[dict] = mapped_column(JSONB)
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("passage_id", "evaluateur_id", "phase"), CheckConstraint("phase in ('aveugle','issue')"))


class Arbitrage(BaseEvaluation):
    """Les avis d'origine restent. `aveugle` dit si l'arbitre ignorait la condition de production."""
    __tablename__ = "evaluation_arbitrages"
    id: Mapped[uuid.UUID] = _id()
    passage_id: Mapped[uuid.UUID] = _passage()
    phase: Mapped[str] = mapped_column(String(10))
    arbitre_id: Mapped[uuid.UUID] = _user()
    aveugle: Mapped[bool] = mapped_column(Boolean)
    contenu: Mapped[dict] = mapped_column(JSONB)
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("passage_id", "phase"), CheckConstraint("phase in ('aveugle','issue')"))


class ExpositionConnue(BaseEvaluation):
    __tablename__ = "evaluation_expositions"
    id: Mapped[uuid.UUID] = _id()
    cas_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("evaluation_cas.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[uuid.UUID] = _user()
    statut: Mapped[str] = mapped_column(String(12))
    detail: Mapped[str] = mapped_column(Text)
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (CheckConstraint("statut in ('declaree','constatee')"),
                      Index("uq_evaluation_exposition", "cas_id", "user_id", "statut", "detail", unique=True))


