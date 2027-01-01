"""Contenus typés des objets citables partagés entre modules. Le reste vit dans les fiches de module."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Nature = Literal["observation", "declaration", "question", "propos_rapporte", "mesure", "expertise", "calcul", "deduction",
                 "interpretation", "hypothese", "speculation", "autre"]
Polarite = Literal["affirmative", "negative", "indeterminee"]


class Contenu(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Assertion(Contenu):
    """A : une proposition atomique tirée d'un passage."""
    enonce: str = Field(min_length=1)
    citation: str                      # référence canonique de l'extrait
    extrait: str                       # texte calculé par le serveur
    nature: Nature
    polarite: Polarite = "affirmative"
    certitude: Literal["ferme", "approximative", "incertaine", "ne_sait_plus", "non_precisee"] = "non_precisee"
    locuteur: str | None = None
    question_adjacente: str | None = None
    sujet: str | None = None
    action: str | None = None
    objet: str | None = None
    lieu: str | None = None
    temps: str | None = None
    famille: str | None = None         # code G
    traduction: str | None = None
    reserve: str | None = None


class Famille(Contenu):
    """G : une origine informationnelle."""
    description: str
    origine: str                       # citation ou pièce de première occurrence
    membres: list[str]                 # citations ou assertions
    certitude: Literal["certaine", "possible"] = "certaine"
    justification: str


class EvenementE(Contenu):
    """E : un événement daté par des bornes en secondes depuis `origine` ; None = borne inconnue."""
    libelle: str
    lieu: str | None = None
    acteurs: list[str] = []
    origine: str                       # date et heure civiles ISO, avec fuseau si connu
    min_s: str | None = None           # rationnel exact « 45 » ou « 91/2 »
    max_s: str | None = None
    bornes_incluses: bool = True
    horloge: str | None = None         # code HOR
    assertions: list[str] = []
    reserves: str | None = None


class Ecart(Contenu):
    """D : deux énoncés confrontés."""
    a1: str
    a2: str
    categorie: Literal["contradiction_stricte", "divergence", "omission", "ambiguite", "apparence_resolue", "non_comparable"]
    motif: str
    autre_explication: str
    test: str | None = None
    statut: Literal["ouvert", "resolu", "indetermine"] = "ouvert"


class Hypothese(Contenu):
    """H : proposition testable, jamais classée ni notée."""
    question: str
    proposition: str
    prerequis: list[str] = []
    observation_attendue: str | None = None
    refutation: str | None = None
    objection: str | None = None
    explication_ordinaire: bool = False
    relations: list[dict] = []         # {"avec": "H02", "relation": "incluse|incompatible|compatible|recouvrement"}


class Test(Contenu):
    """T : question résoluble avec trois issues écrites d'avance."""
    hypotheses: list[str]
    question: str
    critere_lecture: str
    si_favorable: str
    si_defavorable: str
    si_inexploitable: str
    cas_mixte: str | None = None
    support_vise: str | None = None
    reserve: str | None = None         # code R de la pièce réservée visée
    qualification: Literal["prospective", "retrospective"] = "prospective"
    priorite: str | None = None
    retour: str | None = None


MODELES: dict[str, type[Contenu]] = {"A": Assertion, "G": Famille, "E": EvenementE, "D": Ecart, "H": Hypothese, "T": Test}

ETATS = {
    "A": ("brouillon", "a_examiner", "approuvee", "rejetee", "remplacee"),
    "H": ("ouverte", "en_examen", "fragilisee", "ecartee_sous_condition", "a_reexaminer", "indeterminee"),
    "T": ("brouillon", "gele", "en_attente", "realise", "inexploitable"),
}


def valider(categorie: str, donnees: dict) -> dict:
    """Valide puis renvoie un dictionnaire JSON. Une catégorie sans modèle partagé passe telle quelle."""
    m = MODELES.get(categorie)
    return m.model_validate(donnees).model_dump(mode="json") if m else donnees
