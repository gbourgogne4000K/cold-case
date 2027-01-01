"""Ce qu'une archive reçue doit respecter pour s'afficher, et ce qui peut y être contrôlé : les textes, relus sur les originaux.

Une décision, un calcul ou une correction humaine repris d'une archive ne se vérifient pas. Ils sont repris et marqués, jamais certifiés.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.documents import importer
from backend.documents.extraction import EXTRACTEURS, Extraction

DELAI_RELECTURE_S = 600     # au-delà, les pièces restantes sont déclarées non relues
TEXTES = {"text/plain", "text/markdown", "text/csv", "text/tab-separated-values"}


# --- Formes lues par les écrans --------------------------------------------------------------------

class _Recu(BaseModel):
    """Les champs inconnus passent ; ceux que l'application lit ont le type qu'elle attend."""
    model_config = ConfigDict(extra="allow", strict=True)


class ElementDeLot(_Recu):
    source: str | None = None
    objet: str | None = None
    rev: int = Field(ge=0)
    reperes: list[str] | None = None

    @model_validator(mode="after")
    def _un_seul(self):
        if (self.source is None) == (self.objet is None):
            raise ValueError("une pièce ou un élément")
        return self


class Parametres(_Recu):
    source: str | None = None
    fiche: str | None = None
    libelle: str = ""
    motif: str = ""
    question: str | None = None
    fournisseur: str | None = None
    modele: str | None = None
    distant: bool = False
    outils: list[str] = []
    sortie_max: int = 0
    simulation: dict | None = None


class Resultat(_Recu):
    calculs: dict[str, Any] = {}
    consommation: dict[str, int] | None = None
    reprise_de: str | None = None
    outcome: str | None = None
    unresolved: list[str] = []


class TacheRecue(_Recu):
    operations: list[str]
    lot: list[ElementDeLot]
    parametres: Parametres
    resultat: Resultat | None


class DejaFaite(_Recu):
    operation: str
    etat: str
    motif: str


class FournisseurPrevu(_Recu):
    nom: str
    distant: bool = False
    simulation: bool = False


class Perimetre(_Recu):
    sources: list[str]


class Plan(_Recu):
    perimetre: Perimetre
    mode: Literal["manuel", "local", "distant"] = "manuel"
    fournisseur: FournisseurPrevu | None = None
    deja_faites: list[DejaFaite] = []
    suivant: dict | None = None
    refus_envoi: list[dict] = []


class Approbation(_Recu):
    fiche: str
    rev: int


class ContenuProposition(_Recu):
    statement: str
    status: str
    source_spans: list[str]
    assumptions: list[str]
    result_refs: list[str]
    counterpoint: str | None
    next_test: str | None
    artefact: str | None = None
    fiche_rev: int | None = None
    suite_de: int | None = None
    desaccord_avec: str | None = None
    resultat: Approbation | None = None
    releves: list | None = None


class PropositionRecue(_Recu):
    contenu: ContenuProposition
    entree: dict | None
    erreurs: list[str]
    etat: str
    revu_le: str | None

    @model_validator(mode="after")
    def _decidee(self):
        if self.etat in ("approuvee", "rejetee") and self.revu_le is None or self.etat == "approuvee" and self.contenu.resultat is None:
            raise ValueError("état décidé sans trace de décision")
        return self


class MetaPiece(_Recu):
    avertissements: list[str] = []
    attendu: dict[str, Annotated[int, Field(ge=0)]] = {}
    a_lire: int = 0
    revue_visuelle: list[str] = []


class UniteRecue(_Recu):
    source_id: str
    transcription_rev: int
    type: str
    numero: int
    repere: str
    texte: str
    moteur: str
    geometrie: dict


class DescriptionProvisoire(_Recu):
    donnees: dict
    etat: str
    titre: str
    rev: int = Field(ge=1)
    appuis: list[str]
    sources: list[str]


class ProvisoireRecu(_Recu):
    code: str = Field(pattern=r"^(M\d\d-|[A-Z]+)\d+$")
    categorie: str
    contenu: DescriptionProvisoire


FORMES = {"provisoires": ProvisoireRecu, "taches": TacheRecue, "propositions": PropositionRecue, "unites": UniteRecue}


# --- Textes relus sur les originaux ----------------------------------------------------------------

def _extraire(chemin: Path, mime: str, nom: str) -> Extraction:
    reel = importer.detecter(chemin, nom)
    f = EXTRACTEURS.get(mime if {mime, reel} <= TEXTES else reel)
    return f(chemin) if f else Extraction("inconnu", [], "non_reconnu")


def relire_textes(tables: dict, chemins: dict[str, Path]) -> dict:
    """Compare chaque unité à une lecture neuve de l'original et rétablit ce que l'original dit. `chemins` : contenu vers ses octets vérifiés.

    Ce qui vient d'un humain ou d'une lecture optique n'est pas dans les octets : ces unités sont comptées à part, comme non vérifiables.
    """
    par_piece: dict[str, list[dict]] = {}
    for u in tables["unites"]:
        par_piece.setdefault(u["source_id"], []).append(u)
    noms: dict[str, str] = {}
    for a in sorted(tables["acquisitions"], key=lambda a: str(a.get("cree_le"))):
        noms.setdefault(a["source_id"], str(a["nom_fichier"]))
    mimes, lues, fin = {c["id"]: c["mime"] for c in tables["contenus"]}, {}, time.monotonic() + DELAI_RELECTURE_S
    relus, rectifiees, sans = 0, [], {}
    for s in tables["sources"]:
        us, c = par_piece.get(s["id"], []), s["contenu_id"]
        if not us:
            continue
        if c in chemins and (c, noms.get(s["id"])) not in lues and time.monotonic() < fin:
            lues[c, noms.get(s["id"])] = _extraire(chemins[c], mimes[c], noms.get(s["id"], ""))
        x = lues.get((c, noms.get(s["id"])))
        originales = {(u.type, u.numero): u for u in x.unites} if x and x.etat not in ("quarantaine", "non_reconnu") else None
        for u in us:
            o = originales.get((u["type"], u["numero"])) if originales is not None else None
            if originales is None or u["moteur"] != (o.moteur if o else "natif") or (o is None and x.etat == "partiel"):
                sans[s["code"]] = sans.get(s["code"], 0) + 1
                if o is not None:
                    u["repere"] = o.repere
                continue
            relus += 1
            vrai = (o.repere, importer._propre(o.texte)) if o else (u["repere"], "")
            if (u["repere"], u["texte"]) != vrai:
                rectifiees.append(f"{s['code']}@{u['transcription_rev']}:{u['repere']}"[:120])
                u["repere"], u["texte"] = vrai
                u["geometrie"], u["illisible"] = (o.geometrie, o.illisible) if o else ({}, True)
            u["brut"] = importer._propre(o.brut) if o else None
    return {"relues": relus, "rectifiees": rectifiees, "non_verifiables": dict(sorted(sans.items()))}


# --- Décisions reprises ----------------------------------------------------------------------------

# « en_attente » d'une piste se décide, celui d'un test se donne librement.
DECIDES = {"A": ("approuvee", "rejetee"), "H": ("ecartee_sous_condition",), "T": ("gele", "realise", "inexploitable"), "PISTE": ("retenue", "rejetee", "close", "en_attente")}


def est_decision(categorie: str, etat: str) -> bool:
    return categorie == "J" or etat in DECIDES.get(categorie, ())
