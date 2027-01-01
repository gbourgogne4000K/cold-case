"""Schéma relationnel. Les références, droits et critères de recherche sont des colonnes ;
JSONB est réservé aux contenus spécialisés validés par un modèle Pydantic."""
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


def _id():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _case():
    return mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), index=True)


def _maintenant():
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = _id()
    login: Mapped[str] = mapped_column(String(80), unique=True)
    nom: Mapped[str] = mapped_column(String(120))
    mot_de_passe: Mapped[str] = mapped_column(Text)
    admin_technique: Mapped[bool] = mapped_column(Boolean, default=False)
    compte_service: Mapped[bool] = mapped_column(Boolean, default=False)
    automate: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))   # tenu par une IA : ses écritures portent l'origine « ia »
    actif: Mapped[bool] = mapped_column(Boolean, default=True)
    cree_le: Mapped[dt.datetime] = _maintenant()


class SessionWeb(Base):
    __tablename__ = "sessions"
    empreinte: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    csrf: Mapped[str] = mapped_column(String(64))
    expire_le: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[uuid.UUID] = _id()
    code: Mapped[str] = mapped_column(String(60), unique=True)
    pseudonyme: Mapped[str] = mapped_column(String(200))
    question: Mapped[str] = mapped_column(Text, default="")
    fictif: Mapped[bool] = mapped_column(Boolean, default=False)
    langue: Mapped[str] = mapped_column(String(20), default="fr")
    juridiction: Mapped[str | None] = mapped_column(String(120))
    fuseau: Mapped[str | None] = mapped_column(String(60))
    date_arret: Mapped[dt.date | None]
    # « local » est le mode le plus restrictif et la valeur par défaut.
    mode_traitement: Mapped[str] = mapped_column(String(20), default="local")
    politiques: Mapped[dict] = mapped_column(JSONB, default=dict)
    revision: Mapped[int] = mapped_column(Integer, default=0)
    cree_par: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    cree_le: Mapped[dt.datetime] = _maintenant()
    archive: Mapped[bool] = mapped_column(Boolean, default=False)
    __table_args__ = (CheckConstraint("mode_traitement in ('local','distant')"),)


class CaseMember(Base):
    __tablename__ = "case_members"
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    role: Mapped[str] = mapped_column(String(20))
    __table_args__ = (CheckConstraint("role in ('responsable','analyste','relecteur','consultation','service')"),)


class Contenu(Base):
    """Octets reçus. Un contenu par empreinte et par dossier."""
    __tablename__ = "contenus"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    sha256: Mapped[str] = mapped_column(String(64))
    taille: Mapped[int] = mapped_column(BigInteger)
    mime: Mapped[str] = mapped_column(String(120))
    chemin: Mapped[str] = mapped_column(Text)  # relatif au dossier de données, jamais exposé
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("case_id", "sha256"),)


class Source(Base):
    """Version citable S. Toute modification de fichier crée une nouvelle ligne liée à la précédente."""
    __tablename__ = "sources"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    code: Mapped[str] = mapped_column(String(20))
    titre: Mapped[str] = mapped_column(Text)
    contenu_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contenus.id"))
    support: Mapped[str] = mapped_column(String(30), default="texte")
    nature_version: Mapped[str] = mapped_column(String(30), default="original_recu")
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id"))
    precedente_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id"))
    producteur: Mapped[str | None] = mapped_column(Text)
    cote: Mapped[str | None] = mapped_column(Text)
    date_document: Mapped[str | None] = mapped_column(String(60))
    langue: Mapped[str | None] = mapped_column(String(20))
    # Droit d'usage : indetermine bloque tout transfert.
    droit: Mapped[str] = mapped_column(String(20), default="indetermine")
    transmissible: Mapped[bool] = mapped_column(Boolean, default=False)
    restreinte_a: Mapped[list | None] = mapped_column(JSONB)  # identifiants d'utilisateurs, null = tous les membres
    etat: Mapped[str] = mapped_column(String(20), default="recu")
    transcription_rev: Mapped[int] = mapped_column(Integer, default=1)
    meta: Mapped[dict] = mapped_column(JSONB, default=dict)
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (
        UniqueConstraint("case_id", "code"),
        CheckConstraint("etat in ('recu','extraction','pret','partiel','illisible','non_reconnu','reserve','retire','quarantaine','efface')"),
        CheckConstraint("droit in ('public','autorise','restreint','extrait','mention','indetermine')"),
    )


class Acquisition(Base):
    """Une remise. Deux remises des mêmes octets ne créent pas deux origines."""
    __tablename__ = "acquisitions"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    contenu_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contenus.id"))
    nom_fichier: Mapped[str] = mapped_column(Text)
    detenteur: Mapped[str | None] = mapped_column(Text)
    provenance: Mapped[str | None] = mapped_column(Text)
    cle: Mapped[str | None] = mapped_column(String(120))
    par: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("case_id", "cle"),)


class Reserve(Base):
    """Embargo sur une pièce avant révélation."""
    __tablename__ = "reserves"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    code: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    etat: Mapped[str] = mapped_column(String(20), default="reservee")
    test_code: Mapped[str | None] = mapped_column(String(20))
    motif: Mapped[str] = mapped_column(Text, default="")
    revelee_le: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    revelee_par: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (UniqueConstraint("case_id", "code"), CheckConstraint("etat in ('reservee','revelee')"))


class Exposition(Base):
    """Qui a vu quoi : utilisateur ou tâche, avec statut déclaré ou constaté."""
    __tablename__ = "expositions"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    lecteur: Mapped[str] = mapped_column(String(120))
    source_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"))
    objet: Mapped[str | None] = mapped_column(String(60))
    statut: Mapped[str] = mapped_column(String(20))
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (CheckConstraint("statut in ('possible','constatee','declaree','inconnue','informee')"),
                      # Une ouverture constatée par lecteur et par pièce, quel que soit le nombre de lectures.
                      Index("uq_exposition_constatee", "case_id", "source_id", "lecteur", unique=True,
                            postgresql_where=text("statut = 'constatee' and objet is null and source_id is not null")))


class Unite(Base):
    """Unité stable d'un support : ligne, page, paragraphe, cellule, image ou segment de média."""
    __tablename__ = "unites"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    transcription_rev: Mapped[int] = mapped_column(Integer, default=1)
    type: Mapped[str] = mapped_column(String(20))
    numero: Mapped[int] = mapped_column(Integer)
    repere: Mapped[str] = mapped_column(String(80))  # L02, p3, Feuil1!B8, t12.5-14
    texte: Mapped[str] = mapped_column(Text, default="")
    brut: Mapped[str | None] = mapped_column(Text)
    moteur: Mapped[str] = mapped_column(String(40), default="natif")
    confiance: Mapped[float | None] = mapped_column(Float)
    geometrie: Mapped[dict] = mapped_column(JSONB, default=dict)
    illisible: Mapped[bool] = mapped_column(Boolean, default=False)
    tsv: Mapped[str] = mapped_column(TSVECTOR, Computed("to_tsvector('simple'::regconfig, cc_sans_accent(texte))", persisted=True))
    __table_args__ = (UniqueConstraint("source_id", "transcription_rev", "type", "numero"),
                      Index("ix_unites_tsv", "tsv", postgresql_using="gin"),
                      Index("ix_unites_repere", "source_id", "transcription_rev", "repere"))


class Extrait(Base):
    """Sélection localisée. Le texte est calculé par le serveur depuis l'unité, jamais fourni par le client."""
    __tablename__ = "extraits"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    transcription_rev: Mapped[int] = mapped_column(Integer)
    unite_debut: Mapped[uuid.UUID] = mapped_column(ForeignKey("unites.id", ondelete="CASCADE"))
    unite_fin: Mapped[uuid.UUID] = mapped_column(ForeignKey("unites.id", ondelete="CASCADE"))
    debut: Mapped[int | None] = mapped_column(Integer)  # [debut, fin[ en points de code dans l'unité
    fin: Mapped[int | None] = mapped_column(Integer)
    zone: Mapped[dict | None] = mapped_column(JSONB)
    ref: Mapped[str] = mapped_column(String(200))
    texte: Mapped[str] = mapped_column(Text)
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("case_id", "ref"),)


class Couverture(Base):
    __tablename__ = "couvertures"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    unite: Mapped[str] = mapped_column(String(20))
    etat: Mapped[str] = mapped_column(String(20))
    debut: Mapped[float] = mapped_column(Numeric)
    fin: Mapped[float] = mapped_column(Numeric)  # bornes incluses pour les unités discrètes
    operateur: Mapped[str] = mapped_column(String(120))
    automatique: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(Text, default="")
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (CheckConstraint("etat in ('attendu','recu','indexe','examine','verifie')"), CheckConstraint("fin >= debut"))


class Objet(Base):
    """Objet citable du dossier : A, G, E, D, H, T, J, artefact de module, calcul, etc."""
    __tablename__ = "objets"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    categorie: Mapped[str] = mapped_column(String(20))
    code: Mapped[str] = mapped_column(String(30))
    module: Mapped[str | None] = mapped_column(String(3), index=True)
    titre: Mapped[str] = mapped_column(Text, default="")
    etat: Mapped[str] = mapped_column(String(30), default="brouillon")
    rev: Mapped[int] = mapped_column(Integer, default=1)
    a_reexaminer: Mapped[bool] = mapped_column(Boolean, default=False)
    motif_reexamen: Mapped[str | None] = mapped_column(Text)
    cree_le: Mapped[dt.datetime] = _maintenant()
    modifie_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("case_id", "categorie", "code"),)


class Revision(Base):
    """Révision immuable (un déclencheur SQL refuse UPDATE)."""
    __tablename__ = "revisions"
    id: Mapped[uuid.UUID] = _id()
    objet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objets.id", ondelete="CASCADE"), index=True)
    rev: Mapped[int] = mapped_column(Integer)
    donnees: Mapped[dict] = mapped_column(JSONB)
    etat: Mapped[str] = mapped_column(String(30))
    auteur_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    auteur_origine: Mapped[str | None] = mapped_column(String(120))  # nom porté par une archive restaurée, sans compte ici
    origine: Mapped[str] = mapped_column(String(20), default="humain")
    motif: Mapped[str] = mapped_column(Text, default="")
    case_revision: Mapped[int] = mapped_column(Integer)
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("objet_id", "rev"), CheckConstraint("origine in ('humain','agent','calcul','import','ia')"))


class Lien(Base):
    """« objet (à sa révision) dépend de cible ». La cible est un objet ou une source.

    « perimetre » : la cible a été parcourue, sans que rien n'en soit repris. « mention » : l'objet écrit le code de la cible ;
    il devient invisible pour qui ne doit pas connaître ce code, mais une révision de la cible ne le périme pas."""
    __tablename__ = "liens"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    objet_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("objets.id", ondelete="CASCADE"), index=True)
    objet_rev: Mapped[int] = mapped_column(Integer)
    nature: Mapped[str] = mapped_column(String(20))
    cible_objet: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("objets.id", ondelete="CASCADE"), index=True)
    cible_source: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    cible_extrait: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("extraits.id", ondelete="CASCADE"))
    cible_rev: Mapped[int | None] = mapped_column(Integer)
    __table_args__ = (
        CheckConstraint("nature in ('soutien','contradiction','derivation','calcul','famille','perimetre','mention')"),
        CheckConstraint("num_nonnulls(cible_objet, cible_source) = 1"),
    )


class OperationMethode(Base):
    """Avancement de méthode dans un dossier. Distinct de l'état de construction du logiciel."""
    __tablename__ = "operations_methode"
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id", ondelete="CASCADE"), primary_key=True)
    operation: Mapped[str] = mapped_column(String(6), primary_key=True)
    etat: Mapped[str] = mapped_column(String(20), default="a_traiter")
    motif: Mapped[str] = mapped_column(Text, default="")
    sorties: Mapped[list] = mapped_column(JSONB, default=list)
    responsable: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    case_revision: Mapped[int] = mapped_column(Integer, default=0)
    modifie_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (
        CheckConstraint("etat in ('a_traiter','en_cours','partielle','en_attente','realisee','sans_objet','a_reexaminer')"),
        CheckConstraint("etat <> 'realisee' or jsonb_array_length(sorties) > 0", name="ck_realisee_exige_sortie"),
        CheckConstraint("etat <> 'sans_objet' or motif <> ''", name="ck_sans_objet_exige_motif"),
    )


class Evenement(Base):
    """Boîte d'envoi durable, écrite dans la transaction de l'action."""
    __tablename__ = "evenements"
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    case_id: Mapped[uuid.UUID] = _case()
    run_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    type: Mapped[str] = mapped_column(String(60))
    donnees: Mapped[dict] = mapped_column(JSONB, default=dict)  # codes et états, jamais de contenu de pièce
    cree_le: Mapped[dt.datetime] = _maintenant()


class Audit(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[uuid.UUID | None]
    case_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    action: Mapped[str] = mapped_column(String(80))
    objet: Mapped[str | None] = mapped_column(String(120))
    resultat: Mapped[str] = mapped_column(String(20))
    politique: Mapped[str | None] = mapped_column(String(80))
    correlation: Mapped[str | None] = mapped_column(String(40))
    cree_le: Mapped[dt.datetime] = _maintenant()


class Idempotence(Base):
    __tablename__ = "idempotences"
    portee: Mapped[str] = mapped_column(String(200), primary_key=True)
    cle: Mapped[str] = mapped_column(String(120), primary_key=True)
    reponse: Mapped[dict] = mapped_column(JSONB)
    empreinte: Mapped[str | None] = mapped_column(String(64))  # corps de la requête d'origine
    acces: Mapped[list | None] = mapped_column(JSONB)          # pièces visibles et rôle quand la réponse a été rendue
    cree_le: Mapped[dt.datetime] = _maintenant()


# --- Exécution des agents -------------------------------------------------------------------------

class Execution(Base):
    __tablename__ = "executions"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    code: Mapped[str] = mapped_column(String(20))
    commande: Mapped[str] = mapped_column(String(40))
    etat: Mapped[str] = mapped_column(String(20), default="planifie")
    plan: Mapped[dict] = mapped_column(JSONB, default=dict)
    motif: Mapped[str] = mapped_column(Text, default="", server_default="")   # pourquoi elle est en pause
    branche: Mapped[str] = mapped_column(String(60), default="base")
    case_revision: Mapped[int] = mapped_column(Integer)
    concurrence: Mapped[int] = mapped_column(Integer, default=2)
    budget_appels: Mapped[int | None] = mapped_column(Integer)
    budget_jetons: Mapped[int | None] = mapped_column(Integer)
    appels_reserves: Mapped[int] = mapped_column(Integer, default=0)
    jetons_reserves: Mapped[int] = mapped_column(Integer, default=0)
    lance_par: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    cree_le: Mapped[dt.datetime] = _maintenant()
    termine_le: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("case_id", "code"),
                      CheckConstraint("etat in ('planifie','actif','pause','termine','partiel','echoue','annule')"))


class Tache(Base):
    __tablename__ = "taches"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(40))
    genre: Mapped[str] = mapped_column(String(20), default="agent")  # agent, calcul, extraction, jonction
    role: Mapped[str | None] = mapped_column(String(3))
    categorie: Mapped[str] = mapped_column(String(20), default="inference")
    branche: Mapped[str] = mapped_column(String(60), default="base")
    operations: Mapped[list] = mapped_column(JSONB, default=list)
    parametres: Mapped[dict] = mapped_column(JSONB, default=dict)
    lot: Mapped[list] = mapped_column(JSONB, default=list)  # liste positive : [{"source": "S001", "rev": 1, "reperes": null}]
    etat: Mapped[str] = mapped_column(String(20), default="planifie")
    priorite: Mapped[int] = mapped_column(Integer, default=100)
    case_revision: Mapped[int] = mapped_column(Integer)
    cle_logique: Mapped[str] = mapped_column(String(64))
    tentative: Mapped[int] = mapped_column(Integer, default=0)
    tentatives_max: Mapped[int] = mapped_column(Integer, default=3)
    jeton: Mapped[uuid.UUID | None]
    travailleur: Mapped[str | None] = mapped_column(String(80))
    bail_jusqu_a: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    pas_avant: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    appels_max: Mapped[int] = mapped_column(Integer, default=1)
    jetons_max: Mapped[int] = mapped_column(Integer, default=2000)
    delai_s: Mapped[int] = mapped_column(Integer, default=120)
    motif: Mapped[str] = mapped_column(Text, default="")
    resultat: Mapped[dict | None] = mapped_column(JSONB)
    cree_le: Mapped[dt.datetime] = _maintenant()
    demarre_le: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    termine_le: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("run_id", "code"),
        CheckConstraint("etat in ('planifie','pret','actif','attente_entree','a_revoir','nouvelle_tentative','reussi','partiel',"
                        "'echoue','trop_ancien','annule','annule_dependance','pause','rapprochement','filtre')"),
        Index("ix_taches_file", "etat", "priorite", "cree_le"),
    )


class TacheDependance(Base):
    __tablename__ = "taches_dependances"
    tache_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("taches.id", ondelete="CASCADE"), primary_key=True)
    parent_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("taches.id", ondelete="CASCADE"), primary_key=True)
    obligatoire: Mapped[bool] = mapped_column(Boolean, default=True)


class Tentative(Base):
    """Un essai d'exécution, avec l'issue de l'appel fournisseur et sa consommation."""
    __tablename__ = "tentatives"
    id: Mapped[uuid.UUID] = _id()
    tache_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("taches.id", ondelete="CASCADE"), index=True)
    numero: Mapped[int] = mapped_column(Integer)
    jeton: Mapped[uuid.UUID]
    travailleur: Mapped[str] = mapped_column(String(80))
    fournisseur: Mapped[str | None] = mapped_column(String(40))
    modele: Mapped[str | None] = mapped_column(String(120))
    version_role: Mapped[str | None] = mapped_column(String(40))
    issue: Mapped[str] = mapped_column(String(30), default="en_cours")
    erreur: Mapped[str | None] = mapped_column(Text)
    jetons_entree: Mapped[int | None] = mapped_column(Integer)
    jetons_sortie: Mapped[int | None] = mapped_column(Integer)
    cout: Mapped[float | None] = mapped_column(Numeric(12, 6))  # null = tarif inconnu
    debut: Mapped[dt.datetime] = _maintenant()
    fin: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("tache_id", "numero"),)


class Manifeste(Base):
    """Ce qui a réellement été fourni à un lecteur. Accès protégé, hors des journaux ordinaires."""
    __tablename__ = "manifestes"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    tache_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("taches.id", ondelete="CASCADE"), index=True)
    tentative: Mapped[int] = mapped_column(Integer)
    empreinte: Mapped[str] = mapped_column(String(64))
    fragments: Mapped[list] = mapped_column(JSONB)  # références fournies
    requete: Mapped[dict | None] = mapped_column(JSONB)  # requête finale, conservée pour les dossiers fictifs
    cree_le: Mapped[dt.datetime] = _maintenant()


class Proposition(Base):
    __tablename__ = "propositions"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    code: Mapped[str] = mapped_column(String(20))
    tache_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("taches.id", ondelete="CASCADE"), index=True)
    rang: Mapped[int] = mapped_column(Integer, default=0)
    role: Mapped[str | None] = mapped_column(String(3))
    operation: Mapped[str] = mapped_column(String(6))
    branche: Mapped[str] = mapped_column(String(60), default="base")
    case_revision: Mapped[int] = mapped_column(Integer)
    etat: Mapped[str] = mapped_column(String(30), default="brouillon")
    simulation: Mapped[bool] = mapped_column(Boolean, default=False)
    contenu: Mapped[dict] = mapped_column(JSONB)  # contrat : enonce, citations, hypotheses, contrepoint, test…
    entree: Mapped[dict | None] = mapped_column(JSONB)  # entrée typée de l'opération, exécutée après approbation
    erreurs: Mapped[list] = mapped_column(JSONB, default=list)
    remplace: Mapped[uuid.UUID | None]
    revu_par: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    revu_le: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    motif_revue: Mapped[str] = mapped_column(Text, default="")
    cree_le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (
        UniqueConstraint("case_id", "code"), UniqueConstraint("tache_id", "rang"),
        CheckConstraint("etat in ('brouillon','validation','invalide','a_examiner','approuvee','rejetee','remplacee','perimee')"),
    )


class Parametre(Base):
    """Réglages d'installation : fournisseurs (sans clé), plafonds, conservation."""
    __tablename__ = "parametres"
    nom: Mapped[str] = mapped_column(String(80), primary_key=True)
    valeur: Mapped[dict] = mapped_column(JSONB)
    modifie_le: Mapped[dt.datetime] = _maintenant()


class Provisoire(Base):
    """Élément qu'une proposition non relue créerait ou changerait, pour que la vague suivante puisse le lire. Il n'est jamais dans le registre.

    Le code est réservé dans une plage haute, sans rapport avec ceux du registre. À l'approbation, `reel` dit quel élément validé en est né."""
    __tablename__ = "provisoires"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    run_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("executions.id", ondelete="CASCADE"), index=True)
    proposition_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("propositions.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(30))
    categorie: Mapped[str] = mapped_column(String(10))
    module: Mapped[str | None] = mapped_column(String(3))
    cree: Mapped[bool] = mapped_column(Boolean)
    reel: Mapped[str | None] = mapped_column(String(30))
    contenu: Mapped[dict] = mapped_column(JSONB)
    __table_args__ = (UniqueConstraint("proposition_id", "code"),)


class CorrespondanceIdentite(Base):
    """Table de concordance réelle, isolée et jamais exportée. Lecture réservée au responsable."""
    __tablename__ = "correspondances_identites"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    code: Mapped[str] = mapped_column(String(30))
    valeur: Mapped[str] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("case_id", "code"),)


class TermeExamine(Base):
    """Terme repéré dans une pièce et déclaré « pas une donnée personnelle » par un responsable. Isolé et jamais exporté, comme la concordance."""
    __tablename__ = "termes_examines"
    id: Mapped[uuid.UUID] = _id()
    case_id: Mapped[uuid.UUID] = _case()
    terme: Mapped[str] = mapped_column(Text)      # forme réduite, sans casse ni accents, pour la comparaison
    affiche: Mapped[str] = mapped_column(Text)
    par: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    le: Mapped[dt.datetime] = _maintenant()
    __table_args__ = (UniqueConstraint("case_id", "terme"),)


AVANT_TABLES = [
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
    # IMMUTABLE pour pouvoir indexer ; translitération explicite, sans dépendance à unaccent.
    """CREATE OR REPLACE FUNCTION cc_sans_accent(t text) RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE AS
    $$ SELECT lower(translate(replace(replace(replace(replace(t,'œ','oe'),'Œ','OE'),'æ','ae'),'Æ','AE'),
      'àâäáãåçéèêëíìîïñóòôöõúùûüýÿÀÂÄÁÃÅÇÉÈÊËÍÌÎÏÑÓÒÔÖÕÚÙÛÜÝŸ’',
      'aaaaaaceeeeiiiinooooouuuuyyAAAAAACEEEEIIIINOOOOOUUUUYY''')) $$""",
]
# Liens « mention » des révisions qui n'en ont pas : bases et archives antérieures à la migration 0002.
# Comme à l'écriture, le motif de chaque révision compte, et le titre pour la révision courante, la seule dont il soit connu.
MENTIONS = """
    with vises as (
      select distinct o.case_id, o.id, r.rev, m[1] as code
      from objets o join revisions r on r.objet_id = o.id,
           regexp_matches(replace(r.donnees::text, '\\n', ' ') || ' ' || r.motif || ' ' || case when r.rev = o.rev then o.titre else '' end, '(?<![A-Za-z0-9_])([A-Z]+[0-9]+(?:-[0-9]+)?)(?![A-Za-z0-9_])', 'g') m
      where (cast(:c as uuid) is null or o.case_id = cast(:c as uuid)) and m[1] <> o.code)
    insert into liens (id, case_id, objet_id, objet_rev, nature, cible_objet, cible_source, cible_rev)
    select gen_random_uuid(), v.case_id, v.id, v.rev, 'mention', x.id, s.id, coalesce(x.rev, s.transcription_rev)
    from vises v left join objets x on x.case_id = v.case_id and x.code = v.code
                 left join sources s on s.case_id = v.case_id and s.code = v.code and x.id is null
    where (x.id is not null or s.id is not null)
      and not exists (select 1 from liens l where l.objet_id = v.id and l.objet_rev = v.rev and l.nature <> 'perimetre'
                      and (l.cible_objet = x.id or l.cible_source = s.id))"""
APRES_TABLES = [
    """CREATE OR REPLACE FUNCTION cc_immuable() RETURNS trigger LANGUAGE plpgsql AS
    $$ BEGIN RAISE EXCEPTION 'révision immuable'; END $$""",
    "CREATE TRIGGER revisions_immuables BEFORE UPDATE ON revisions FOR EACH ROW EXECUTE FUNCTION cc_immuable()",
    "CREATE TRIGGER extraits_immuables BEFORE UPDATE ON extraits FOR EACH ROW EXECUTE FUNCTION cc_immuable()",
    "CREATE TRIGGER contenus_immuables BEFORE UPDATE ON contenus FOR EACH ROW EXECUTE FUNCTION cc_immuable()",
]
