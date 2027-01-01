"""X06 : évaluation à l'aveugle. Droits propres à chaque campagne (responsable, lecteur, évaluateur), sans passe-droit d'administrateur."""
from __future__ import annotations

import datetime as dt
import re
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from backend.api.commun import Db, Utilisateur
from backend.domain.erreurs import EnAttente, Invalide
from backend.evaluation import campagnes, corpus, jugements, lots, mesures, passages, scelle
from backend.evaluation.modeles import Campagne, Cas, ExpositionConnue, Participant, Passage
from backend.storage.models import User

router = APIRouter(prefix="/evaluations", tags=["evaluation"])


class Corps(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NouvelleCampagne(Corps):
    titre: str = Field(min_length=3, max_length=200)
    lot: Literal["pilote", "reserve"] = Field(description="Le lot pilote sert à la mise au point. La réserve ne sert qu'une fois.")
    graine: int | None = Field(None, ge=0, lt=2**31, description="Graine de l'affectation. Tirée au sort si elle manque, et publiée avec les résultats")


def _resume(c: Campagne, role: str) -> dict:
    return {"id": str(c.id), "titre": c.titre, "lot": c.lot, "etat": c.etat, "role": role, "protocole_version": c.protocole_version, "cree_le": c.cree_le.isoformat(),
            "figee_le": c.figee_le.isoformat() if c.figee_le else None, "close_le": c.close_le.isoformat() if c.close_le else None}


@router.get("/campagnes")
def lister(db: Db, user: Utilisateur) -> list[dict]:
    q = select(Campagne, Participant.role).join(Participant, Participant.campagne_id == Campagne.id).where(Participant.user_id == user.id).order_by(Campagne.cree_le.desc())
    return [_resume(c, r) for c, r in db.execute(q)]


@router.post("/campagnes", status_code=201)
def creer(n: NouvelleCampagne, db: Db, user: Utilisateur) -> dict:
    """Son auteur en devient le seul responsable. Il connaîtra le corrigé, donc il ne pourra ni lire ni évaluer."""
    return _resume(campagnes.creer(db, user, n.titre, n.lot, n.graine), "responsable")


@router.get("/lots")
def lots_disponibles(_: Utilisateur) -> list[dict]:
    return lots.disponibles()


@router.get("/campagnes/{campagne}")
def lire(campagne: str, db: Db, user: Utilisateur) -> dict:
    """Le responsable voit la préparation et l'avancement ; les autres, le protocole et leur rôle seulement."""
    a = campagnes.acces(db, campagne, user)
    c, pr = a.campagne, campagnes.protocole(db, a.campagne)
    r = {**_resume(c, a.role), "protocole": pr.contenu, "protocole_empreinte": pr.empreinte}
    if a.role != "responsable":
        return r
    parts = db.execute(select(User, Participant.role, Participant.nature).join(Participant, Participant.user_id == User.id).where(Participant.campagne_id == c.id).order_by(Participant.role, User.login))
    return {**r, "graine": c.graine, "versions": c.versions, "affectation": c.controle, "participants": [{"login": u.login, "nom": u.nom, "role": x, "nature": n} for u, x, n in parts],
            "cas": [_cas(x) for x in campagnes.liste_cas(db, c)], "manquants": campagnes.manquants(a) if c.etat == "figee" else []}


def _cas(x: Cas) -> dict:
    return {"code": x.code, "coupure": x.coupure.isoformat(), "question": x.question, "difficulte": x.difficulte, "fictif": x.fictif, "autorisation": x.autorisation, "pieces": len(x.pieces),
            "empreinte": x.empreinte, "empreinte_scelle": x.empreinte_scelle, "revele_le": x.revele_le.isoformat() if x.revele_le else None}


@router.put("/campagnes/{campagne}/protocole")
def modifier_protocole(campagne: str, p: campagnes.Protocole, db: Db, user: Utilisateur) -> dict:
    """Chaque changement crée une version. Impossible après le figement."""
    a = campagnes.acces(db, campagne, user, "responsable")
    campagnes.modifier_protocole(a, p)
    return lire(campagne, db, user)


class NouveauParticipant(Corps):
    login: str
    role: Literal["lecteur", "evaluateur"]
    nature: Literal["humain", "simule"] = Field(description="Un lecteur simulé ne compte jamais dans la mesure principale")


@router.put("/campagnes/{campagne}/participants")
def attribuer(campagne: str, p: NouveauParticipant, db: Db, user: Utilisateur) -> dict:
    campagnes.attribuer(campagnes.acces(db, campagne, user, "responsable"), p.login, p.role, p.nature)
    return lire(campagne, db, user)


@router.delete("/campagnes/{campagne}/participants/{login}")
def retirer(campagne: str, login: str, db: Db, user: Utilisateur) -> dict:
    campagnes.retirer(campagnes.acces(db, campagne, user, "responsable"), login)
    return lire(campagne, db, user)


class ChoixLot(Corps):
    lot: Literal["pilote", "reserve"]


@router.post("/campagnes/{campagne}/lot", status_code=201)
def deposer_lot(campagne: str, lot: ChoixLot, db: Db, user: Utilisateur) -> dict:
    return {"cas": lots.deposer(campagnes.acces(db, campagne, user, "responsable"), lot.lot)}


class PieceDuCas(Corps):
    texte: str = Field(min_length=1, max_length=200_000)
    disponible_le: dt.date | None = Field(None, description="Date à laquelle la pièce était disponible. Exigée pour une pièce visible")
    reservee: bool = False
    nom: str | None = Field(None, max_length=200, description="Conservé seulement avec les pièces réservées")


class CasSaisi(campagnes.CasCommun):
    pieces: list[PieceDuCas] = Field(min_length=1, max_length=200)


@router.post("/campagnes/{campagne}/cas", status_code=201)
def ajouter_cas(campagne: str, c: CasSaisi, db: Db, user: Utilisateur) -> dict:
    a = campagnes.acces(db, campagne, user, "responsable")
    return _cas(campagnes.ajouter_cas(a, campagnes.CasCommun(**c.model_dump(exclude={"pieces"})), [p.model_dump() for p in c.pieces]))


class CasDepuisDossier(campagnes.CasCommun):
    dossier: str = Field(description="Dossier dont vous êtes responsable")
    dates: dict[str, dt.date | None] = Field(description="Pièces retenues et leur date de disponibilité")
    reservees: list[str] = Field(default=[], description="Pièces à sceller")


@router.post("/campagnes/{campagne}/cas/depuis-dossier", status_code=201)
def ajouter_depuis_dossier(campagne: str, c: CasDepuisDossier, db: Db, user: Utilisateur) -> dict:
    a = campagnes.acces(db, campagne, user, "responsable")
    return _cas(campagnes.depuis_dossier(a, campagnes.CasCommun(**c.model_dump(exclude={"dossier", "dates", "reservees"})), c.dossier, c.dates, c.reservees))


@router.get("/campagnes/{campagne}/cas/{code}/scelle")
def ouvrir_scelle(campagne: str, code: str, db: Db, user: Utilisateur) -> dict:
    """Corrigé et pièces réservées : responsable, puis évaluateurs après révélation. Jamais un lecteur."""
    a = campagnes.acces(db, campagne, user, "responsable", "evaluateur")
    x = campagnes.cas(a, code)
    r = scelle.ouvrir(db, x, a.role)
    campagnes.auditer(a, "lecture_scelle", code)
    return r


@router.get("/campagnes/{campagne}/affectation")
def affectation(campagne: str, db: Db, user: Utilisateur) -> dict:
    """Avant figement : essai à blanc, ou refus qui dit quel effectif manque. Après : l'affectation enregistrée."""
    a = campagnes.acces(db, campagne, user, "responsable")
    noms = {str(i): n for i, n in db.execute(select(User.id, User.login))}
    if a.campagne.etat == "preparation":
        ps, controle = campagnes.proposer_affectation(a)
        return {"definitive": False, "controle": controle, "passages": [{**p, "lecteur": noms[p["lecteur"]]} for p in ps]}
    return {"definitive": True, "controle": a.campagne.controle, "passages": _suivi(a, noms)}


def _suivi(a: campagnes.Acces, noms: dict[str, str]) -> list[dict]:
    res = []
    for p, x in a.db.execute(select(Passage, Cas).join(Cas, Cas.id == Passage.cas_id).where(Passage.campagne_id == a.campagne.id).order_by(Passage.lecteur_id, Passage.ordre)):
        exp = a.db.execute(select(ExpositionConnue.statut, ExpositionConnue.detail).where(ExpositionConnue.cas_id == x.id, ExpositionConnue.user_id == p.lecteur_id))
        res.append({"code": p.code, "lecteur": noms[str(p.lecteur_id)], "cas": x.code, "condition": p.condition, "ordre": p.ordre, "etat": p.etat, "version": p.version, "debut_le": p.debut_le.isoformat() if p.debut_le else None,
                    "fin_le": p.fin_le.isoformat() if p.fin_le else None, "consommation": p.consommation, "ecarts": p.ecarts, "expositions": [{"statut": s, "detail": d} for s, d in exp]})
    return res


@router.post("/campagnes/{campagne}/figer")
def figer(campagne: str, db: Db, user: Utilisateur) -> dict:
    return {"etat": "figee", "affectation": campagnes.figer(campagnes.acces(db, campagne, user, "responsable"))}


class Exposition(Corps):
    login: str
    detail: str = Field(min_length=5, max_length=400)


@router.post("/campagnes/{campagne}/cas/{code}/expositions", status_code=201)
def exposer(campagne: str, code: str, e: Exposition, db: Db, user: Utilisateur) -> dict:
    """Exposition apprise hors du logiciel. Le passage reste compté, à part de la mesure principale."""
    a = campagnes.acces(db, campagne, user, "responsable")
    if a.campagne.etat == "close":
        raise Invalide("La campagne est close.")
    u = db.scalar(select(User).where(User.login == e.login.strip().lower()))
    p = db.get(Participant, (a.campagne.id, u.id)) if u else None
    if p is None or p.role != "lecteur":
        raise Invalide("Cette personne n'est pas lecteur de la campagne.")
    campagnes.exposer(db, campagnes.cas(a, code), u.id, "declaree", e.detail)
    campagnes.auditer(a, "exposition", f"{code}:{u.login}")
    return {"cas": code, "lecteur": u.login, "statut": "declaree"}


@router.post("/campagnes/{campagne}/cas/{code}/reveler")
def reveler(campagne: str, code: str, db: Db, user: Utilisateur) -> dict:
    campagnes.reveler(campagnes.acces(db, campagne, user, "responsable"), code)
    return {"cas": code, "revele": True}


class Motif(Corps):
    motif: str = Field("", max_length=1000)


@router.post("/campagnes/{campagne}/clore")
def clore(campagne: str, m: Motif, db: Db, user: Utilisateur) -> dict:
    return {"etat": "close", "inconnus": campagnes.clore(campagnes.acces(db, campagne, user, "responsable"), m.motif)}


@router.get("/campagnes/{campagne}/resultats")
def resultats(campagne: str, db: Db, user: Utilisateur) -> dict:
    """Effectifs, inconnus, désaccords, temps, coûts et limites. Lisibles par tous les participants, après clôture seulement."""
    a = campagnes.acces(db, campagne, user)
    if a.campagne.etat != "close":
        raise EnAttente("Les résultats se lisent après la clôture, pour que personne n'arrête la campagne au moment qui l'arrange.")
    return mesures.resultats(a)


# --- Lecteur ---------------------------------------------------------------------------------------

@router.get("/campagnes/{campagne}/passages")
def mes_passages(campagne: str, db: Db, user: Utilisateur) -> list[dict]:
    a = campagnes.acces(db, campagne, user, "lecteur")
    ps = db.scalars(select(Passage).where(Passage.campagne_id == a.campagne.id, Passage.lecteur_id == user.id).order_by(Passage.ordre))
    return [passages.presenter(db, p, db.get(Cas, p.cas_id), a.campagne) for p in ps]


@router.get("/passages/{code}")
def passage(code: str, db: Db, user: Utilisateur) -> dict:
    return passages.presenter(db, *passages.du_lecteur(db, code, user))


def _rendre(db, p: Passage) -> dict:
    return passages.presenter(db, p, db.get(Cas, p.cas_id), db.get(Campagne, p.campagne_id))


@router.post("/passages/{code}/demarrer")
def demarrer(code: str, d: passages.Declaration, db: Db, user: Utilisateur) -> dict:
    """Crée la copie du dossier et lance le temps. Refusé si le logiciel a changé depuis le figement."""
    return _rendre(db, passages.demarrer(db, code, user, d))


@router.get("/passages/{code}/pieces")
def pieces(code: str, db: Db, user: Utilisateur) -> list[dict]:
    return passages.pieces(db, passages.du_lecteur(db, code, user)[0], user)


@router.get("/passages/{code}/pieces/{piece}")
def piece(code: str, piece: str, db: Db, user: Utilisateur) -> dict:
    return passages.lire(db, passages.du_lecteur(db, code, user)[0], user, piece)


@router.get("/passages/{code}/recherche")
def rechercher(code: str, db: Db, user: Utilisateur, q: Annotated[str, Query(max_length=300)], exact: bool = False, flou: bool = False, depuis: Annotated[int, Query(ge=0)] = 0) -> dict:
    return passages.chercher(db, passages.du_lecteur(db, code, user)[0], user, q, exact, flou, depuis)


@router.put("/passages/{code}/brouillon")
def enregistrer(code: str, b: passages.Brouillon, db: Db, user: Utilisateur) -> dict:
    """Zéro à trois pistes, sources vérifiées. Le dernier état enregistré avant l'échéance sera gelé."""
    return _rendre(db, passages.enregistrer(db, code, user, b))


@router.post("/passages/{code}/gel")
def geler(code: str, g: passages.Gel, db: Db, user: Utilisateur) -> dict:
    return _rendre(db, passages.geler(db, code, user, g))


class Abandon(Corps):
    motif: str = Field(min_length=5, max_length=300)


@router.post("/campagnes/{campagne}/passages/{code}/abandon")
def abandonner(campagne: str, code: str, m: Abandon, db: Db, user: Utilisateur) -> dict:
    p = passages.abandonner(campagnes.acces(db, campagne, user, "responsable"), code, m.motif)
    return {"code": p.code, "etat": p.etat}


# --- Évaluateur ------------------------------------------------------------------------------------

@router.get("/campagnes/{campagne}/travaux")
def travaux(campagne: str, db: Db, user: Utilisateur) -> list[dict]:
    return jugements.a_faire(campagnes.acces(db, campagne, user, "evaluateur", "responsable"))


@router.get("/travaux/{code}")
def travail(code: str, db: Db, user: Utilisateur) -> dict:
    r = jugements.presenter(*jugements.du_code(db, code, user, "evaluateur", "responsable"))
    return {**r, "pistes": [{**p, "sources": _lignes_entieres(p["sources"], r["pieces"])} for p in r["pistes"]]}


def _lignes_entieres(sources: list[dict], pieces: list[dict]) -> list[dict]:
    """Des mots choisis dans une ligne, ou une plage, ne se citent que depuis l'application : leur forme trahirait la condition à l'évaluateur."""
    refs = {}
    for s in sources:
        m = re.match(r"(S\d+)@1:L(\d+)(?:-L(\d+))?", s["ref"])
        refs |= {f"{m[1]}@1:L{n:02d}": None for n in range(int(m[2]), int(m[3] or m[2]) + 1)}
    return [corpus.citer(r, pieces) for r in refs]


@router.post("/travaux/{code}/avis", status_code=201)
def evaluer(code: str, v: jugements.AvisAveugle, db: Db, user: Utilisateur) -> dict:
    a, p, x = jugements.du_code(db, code, user, "evaluateur")
    jugements.evaluer(a, p, x, v)
    return {"code": code, "phase": "aveugle", "gele": True}


@router.post("/travaux/{code}/issues", status_code=201)
def consigner(code: str, v: jugements.AvisIssue, db: Db, user: Utilisateur) -> dict:
    a, p, x = jugements.du_code(db, code, user, "evaluateur")
    jugements.consigner_issue(a, p, x, v)
    return {"code": code, "phase": "issue", "gele": True}


@router.post("/travaux/{code}/arbitrage", status_code=201)
def arbitrer(code: str, d: jugements.DecisionArbitrage, db: Db, user: Utilisateur) -> dict:
    a, p, x = jugements.du_code(db, code, user, "evaluateur", "responsable")
    jugements.arbitrer(a, p, x, d)
    return {"code": code, "phase": d.phase, "arbitre": True, "aveugle": a.role == "evaluateur"}
