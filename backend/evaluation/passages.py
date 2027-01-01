"""Un passage : copie isolée du dossier, durée et outils de la condition, pistes vérifiées puis gelées."""
from __future__ import annotations

import datetime as dt
import io
import secrets
import uuid
from collections import Counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.documents import recherche
from backend.documents.importer import Depot, importer
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, EnAttente, ErreurMetier, Interdit, Introuvable, Invalide
from backend.storage import depot
from backend.storage.models import Case, CaseMember, Execution, Objet, Revision, Source, Tache, Tentative, Unite, User

from . import campagnes, corpus
from .modeles import Campagne, Cas, ExpositionConnue, Participant, Passage, PisteGelee
from .version import empreintes

EXTENSIONS = ["X01", "X02", "X03", "X04", "X05", "X07"]
OUTILS = {"recherche_seule": "Lecture des pièces et recherche dans leur texte, par les seules routes de ce passage.",
          "application_initiale": "Application complète sur la copie du dossier, extensions X01 à X05 désactivées.",
          "application_augmentee": "Application complète sur la copie du dossier, extensions X01 à X05 actives."}


class ActionProposee(BaseModel):
    model_config = ConfigDict(extra="forbid")
    genre: Literal["relire", "demander", "clarifier", "preserver", "controler"]
    libelle: str = Field(min_length=5, max_length=500, title="Action autorisée la plus limitée")
    document: str | None = Field(None, max_length=200, title="Document visé")
    depositaire: str | None = Field(None, max_length=200, title="Détenteur, s'il est connu")
    point: str | None = Field(None, max_length=300, title="Point à vérifier dans ce document")


class PisteProposee(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=10, max_length=500, title="Question précise")
    constat: str = Field(min_length=10, max_length=1500, title="Ce que les pièces documentent, et ce qui reste inconnu")
    sources: list[str] = Field(min_length=1, max_length=10, title="Passages", description="Par exemple S002@1:L04")
    action: ActionProposee
    si_favorable: str = Field(min_length=5, max_length=500, title="Prédiction si le résultat est favorable")
    si_defavorable: str = Field(min_length=5, max_length=500, title="Prédiction si le résultat est défavorable")
    decision: str = Field(min_length=5, max_length=500, title="Décision susceptible de changer")


class Brouillon(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pistes: list[PisteProposee] = Field(default=[], max_length=3, title="Zéro à trois pistes, la plus utile d'abord")
    abstention: str | None = Field(None, max_length=1500, title="Motif, si vous ne proposez rien")


class Declaration(BaseModel):
    """Le lecteur ne voit encore rien. Il dit s'il a pu connaître l'un des dossiers de la campagne."""
    model_config = ConfigDict(extra="forbid")
    connait_deja: bool = Field(title="J'ai déjà eu connaissance de ce dossier ou de sa solution")
    detail: str = Field("", max_length=400)


def maintenant(db: Session) -> dt.datetime:
    return db.scalar(select(func.clock_timestamp()))


def du_lecteur(db: Session, code: str, user: User, *, ecrire: bool = False) -> tuple[Passage, Cas, Campagne]:
    """Le passage de cette personne, et d'elle seule. Tout autre code est introuvable."""
    p = db.scalar(select(Passage).where(Passage.code == code, Passage.lecteur_id == user.id))
    q = db.get(Participant, (p.campagne_id, user.id)) if p else None
    if p is None or q is None or q.role != "lecteur":
        raise Introuvable("Passage introuvable.")
    c = db.get(Campagne, p.campagne_id)
    if ecrire:
        campagnes.verrouiller(db, c)
        db.refresh(p)
    return p, db.get(Cas, p.cas_id), c


def _copier(db: Session, p: Passage, x: Cas, c: Campagne) -> Case:
    """Dossier neuf : mêmes lignes, codes et titres neutres. Ni nom de fichier, ni métadonnée, ni date, ni réserve, ni lien vers la campagne."""
    resp = db.get(User, c.cree_par)
    n = Case(code=f"DOS-{secrets.token_hex(4)}", pseudonyme=f"Dossier {p.code}", question=x.question, fictif=x.fictif, fuseau=x.fuseau, date_arret=x.coupure, cree_par=resp.id,
             politiques={"extensions_inactives": [] if p.condition == "application_augmentee" else EXTENSIONS})
    db.add(n)
    db.flush()
    db.add(CaseMember(case_id=n.id, user_id=resp.id, role="responsable"))
    db.flush()
    ctx = Ctx(db, n, resp, "responsable", origine="import")
    for i, piece in enumerate(x.pieces, 1):
        r = importer(ctx, io.BytesIO(corpus.rendre(piece["lignes"]).encode()), Depot(nom=f"piece-{i:02d}.txt", titre=f"Pièce {i}", droit="autorise"))
        if r["source"] != piece["code"] or not r["nouveau"]:
            raise Conflit("La copie du dossier ne correspond pas à l'original. Aucun passage n'a commencé.")
    if p.condition != "recherche_seule":
        # Analyste : il lit, écrit et lance, mais ne peut ni réactiver une extension ni changer les membres.
        db.add(CaseMember(case_id=n.id, user_id=p.lecteur_id, role="analyste"))
        db.flush()
    return n


def demarrer(db: Session, code: str, user: User, d: Declaration) -> Passage:
    p, x, c = du_lecteur(db, code, user, ecrire=True)
    if c.etat != "figee" or p.etat != "prevu":
        raise Conflit("Ce passage ne peut plus démarrer.")
    if db.scalar(select(Passage.id).where(Passage.campagne_id == c.id, Passage.lecteur_id == user.id, Passage.etat == "en_cours").limit(1)):
        raise Conflit("Terminez d'abord le passage en cours.")
    if db.scalar(select(Passage.id).where(Passage.campagne_id == c.id, Passage.lecteur_id == user.id, Passage.ordre < p.ordre, Passage.etat == "prevu").limit(1)):
        raise Conflit("Les passages se font dans l'ordre affecté.")
    v = empreintes(db)[p.condition]
    if v != c.versions[p.condition]:
        raise Conflit("Le logiciel a changé depuis le figement de la campagne. Ce passage ne serait plus comparable aux autres : rétablissez la version figée ou ouvrez une nouvelle campagne.",
                      condition=p.condition, figee=c.versions[p.condition][:16], actuelle=v[:16])
    if d.connait_deja:
        campagnes.exposer(db, x, user.id, "declaree", d.detail or "déclarée avant lecture")
    campagnes.constater(db, x, user)
    n = _copier(db, p, x, c)
    pr = campagnes.protocole(db, c).contenu
    p.copie_id, p.version, p.etat, p.debut_le = n.id, v, "en_cours", maintenant(db)
    p.limite_le = p.debut_le + dt.timedelta(minutes=pr["duree_min"])
    n.politiques = {**n.politiques, "ferme_le": p.limite_le.astimezone(dt.UTC).isoformat()}   # la copie se ferme à l'échéance, même si le lecteur ne gèle rien
    db.flush()
    campagnes.auditer(campagnes.Acces(db, c, user, "lecteur"), "depart", p.code)
    return p


# --- Ce que le lecteur lit par les routes du passage, seule voie dans la condition « recherche seule » ---------------------------

def contexte_lecture(db: Session, p: Passage, user: User) -> Ctx:
    if p.etat != "en_cours" or p.copie_id is None:
        raise Interdit("Le dossier n'est lisible que pendant le passage.")
    if maintenant(db) > p.limite_le:
        raise Interdit("Le temps du passage est écoulé. Gelez ce que vous aviez enregistré.")
    return Ctx(db, db.get(Case, p.copie_id), user, "consultation")


def pieces(db: Session, p: Passage, user: User) -> list[dict]:
    ctx = contexte_lecture(db, p, user)
    ss = db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code))
    return [{"code": s.code, "titre": s.titre, "lignes": db.scalar(select(func.count()).select_from(Unite).where(Unite.source_id == s.id))} for s in ss]


def lire(db: Session, p: Passage, user: User, code: str) -> dict:
    ctx = contexte_lecture(db, p, user)
    s = depot.source(ctx, code)
    depot.constater_ouverture(ctx, s.id)
    us = db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == 1).order_by(Unite.numero))
    return {"code": s.code, "titre": s.titre, "lignes": [{"ref": f"{s.code}@1:{u.repere}", "texte": u.texte} for u in us]}


def chercher(db: Session, p: Passage, user: User, q: str, exact: bool, flou: bool, depuis: int) -> dict:
    return recherche.chercher(contexte_lecture(db, p, user), q, exact=exact, flou=flou, depuis=depuis)


# --- Pistes ----------------------------------------------------------------------------------------

def _valider(b: Brouillon, x: Cas) -> dict:
    """Une source inventée, une prédiction qui ne distingue rien ou une trace de l'outil employé font refuser le dépôt."""
    vus = [x.question, *(t for p in x.pieces for t in p["lignes"])]
    if b.pistes and b.abstention:
        raise Invalide("Proposez des pistes ou abstenez-vous, pas les deux.")
    res = []
    for i, s in enumerate(b.pistes, 1):
        d = s.model_dump()
        d["sources"] = [corpus.citer(r, x.pieces) for r in dict.fromkeys(s.sources)]
        if corpus.plat(s.si_favorable) == corpus.plat(s.si_defavorable):
            raise Invalide(f"Piste {i} : les deux prédictions sont identiques, la vérification ne distinguerait rien.")
        res.append(d)
    if len({corpus.plat(p["question"]) for p in res}) != len(res):
        raise Invalide("Deux pistes posent la même question.")
    textes = [b.abstention or "", *(t for p in res for t in depot.textes_de({k: v for k, v in p.items() if k != "sources"}))]
    if t := corpus.traces(textes, vus):
        raise Invalide(f"Les évaluateurs ignorent avec quels moyens vous avez travaillé. Reformulez sans : {', '.join(t[:8])}.", termes=t[:8])
    return {"pistes": res, "abstention": (b.abstention or "").strip() or None}


def enregistrer(db: Session, code: str, user: User, b: Brouillon) -> Passage:
    p, x, _ = du_lecteur(db, code, user, ecrire=True)
    if p.etat != "en_cours":
        raise Conflit("Les pistes de ce passage ne changent plus.")
    if maintenant(db) > p.limite_le:
        raise Conflit("Le temps du passage est écoulé. Gelez ce que vous aviez enregistré.")
    try:
        d = _valider(b, x)
    except ErreurMetier as e:
        p.refus = {**p.refus, e.code: p.refus.get(e.code, 0) + 1}   # publié avec les résultats : une source inventée se compte
        db.commit()
        raise
    p.brouillon, p.brouillon_le = d, maintenant(db)
    db.flush()
    return p


class Gel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dossier_reconnu: bool = Field(title="Pendant la lecture, j'ai reconnu ce dossier ou sa solution")
    detail: str = Field("", max_length=400)


def _consommation(db: Session, copie: uuid.UUID) -> dict:
    n, entree, sortie, cout, inconnus, duree = db.execute(
        select(func.count(), func.coalesce(func.sum(Tentative.jetons_entree), 0), func.coalesce(func.sum(Tentative.jetons_sortie), 0), func.sum(Tentative.cout),
               func.count().filter(Tentative.cout.is_(None)), func.coalesce(func.sum(func.extract("epoch", Tentative.fin - Tentative.debut)), 0))
        .select_from(Tentative).join(Tache, Tache.id == Tentative.tache_id).where(Tache.case_id == copie, Tentative.fournisseur.is_not(None))).one()
    modeles = sorted({f"{f}:{m or '?'}" for f, m in db.execute(select(Tentative.fournisseur, Tentative.modele).join(Tache, Tache.id == Tentative.tache_id)
                                                               .where(Tache.case_id == copie, Tentative.fournisseur.is_not(None)).distinct())})
    return {"appels": n, "jetons": int(entree) + int(sortie), "cout": None if inconnus else float(cout or 0), "appels_sans_tarif": inconnus, "calcul_s": round(float(duree), 1), "modeles": modeles,
            "executions": db.scalar(select(func.count()).select_from(Execution).where(Execution.case_id == copie))}


def _ecarts(db: Session, p: Passage, x: Cas, c: Campagne, conso: dict) -> list[str]:
    """Manquements constatés au protocole. Ils n'effacent rien : le passage sort de la mesure principale et se compte à part."""
    pr, res = campagnes.protocole(db, c).contenu, []
    if conso["appels"] > pr["budget_appels"] or conso["jetons"] > pr["budget_jetons"]:
        res.append("budget d'appels ou de jetons dépassé")
    if empreintes(db)[p.condition] != p.version:
        res.append("logiciel modifié pendant le passage")
    if db.scalar(select(func.count()).select_from(Source).where(Source.case_id == p.copie_id)) != len(x.pieces):
        res.append("pièces ajoutées à la copie")
    actives = (db.get(Case, p.copie_id).politiques or {}).get("extensions_inactives", [])
    if sorted(actives) != ([] if p.condition == "application_augmentee" else EXTENSIONS):
        res.append("réglage des extensions modifié")
    ailleurs = select(Revision.id).join(Objet, Objet.id == Revision.objet_id).where(Revision.auteur_id == p.lecteur_id, Revision.cree_le >= p.debut_le, Objet.case_id != p.copie_id).limit(1)
    if db.scalar(ailleurs) or db.scalar(select(Case.id).where(Case.cree_par == p.lecteur_id, Case.cree_le >= p.debut_le).limit(1)):
        res.append("travail dans un autre dossier pendant le passage")
    return res


def _fermer(db: Session, p: Passage) -> None:
    """La copie n'est plus accessible au lecteur ; les tâches qu'il avait lancées perdent leurs droits avec lui."""
    m = db.get(CaseMember, (p.copie_id, p.lecteur_id)) if p.copie_id else None
    if m is not None:
        db.delete(m)
    db.flush()


def geler(db: Session, code: str, user: User, g: Gel) -> Passage:
    """Gèle le dernier état enregistré dans les temps. Après l'échéance, rien ne s'ajoute."""
    p, x, c = du_lecteur(db, code, user, ecrire=True)
    if p.etat != "en_cours":
        raise Conflit("Ce passage est déjà gelé." if p.etat == "gele" else "Ce passage n'est pas en cours.")
    fin = maintenant(db)
    b = p.brouillon
    if b is None and fin <= p.limite_le:
        raise EnAttente("Enregistrez d'abord vos pistes, ou le motif de votre abstention.")
    if b is not None and not b["pistes"] and len(b["abstention"] or "") < 15:
        if fin <= p.limite_le:
            raise EnAttente("Ne rien proposer est une réponse, à condition de la motiver.")
        b = None
    if g.dossier_reconnu:
        campagnes.exposer(db, x, user.id, "declaree", g.detail or "reconnu pendant la lecture")
    campagnes.constater(db, x, user)
    p.consommation = _consommation(db, p.copie_id)
    p.ecarts = _ecarts(db, p, x, c, p.consommation)
    p.fin_le = min(fin, p.limite_le)
    if b is None:
        p.etat = "non_rendu"
    else:
        for i, s in enumerate(b["pistes"], 1):
            db.add(PisteGelee(passage_id=p.id, rang=i, contenu=s))
        p.etat, p.abstention = "gele", b["abstention"]
    _fermer(db, p)
    campagnes.auditer(campagnes.Acces(db, c, user, "lecteur"), "gel", p.code)
    return p


def abandonner(a: campagnes.Acces, code: str, motif: str) -> Passage:
    """Lecteur empêché. Le passage est publié comme non rendu, jamais retiré des effectifs."""
    campagnes.verrouiller(a.db, a.campagne)
    p = a.db.scalar(select(Passage).where(Passage.campagne_id == a.campagne.id, Passage.code == code))
    if p is None:
        raise Introuvable("Passage introuvable.")
    if p.etat not in ("prevu", "en_cours"):
        raise Conflit("Ce passage est terminé.")
    p.etat, p.fin_le, p.ecarts = "abandonne", maintenant(a.db), [*p.ecarts, f"abandon : {motif.strip()}"]
    _fermer(a.db, p)
    campagnes.auditer(a, "abandon", p.code)
    return p


def presenter(db: Session, p: Passage, x: Cas, c: Campagne) -> dict:
    """Vue du lecteur. Avant le départ, il ne connaît que le rang ; ni difficulté, ni code du cas, ni exposition constatée, à aucun moment."""
    commun = {"code": p.code, "ordre": p.ordre, "etat": p.etat, "duree_min": campagnes.protocole(db, c).contenu["duree_min"]}
    if p.etat == "prevu":
        return commun
    lisible = p.etat == "en_cours"
    return {**commun, "condition": p.condition, "outils": OUTILS[p.condition], "question": x.question, "date_de_coupure": x.coupure.isoformat(), "debut_le": p.debut_le.isoformat() if p.debut_le else None,
            "limite_le": p.limite_le.isoformat() if p.limite_le else None, "dossier": str(p.copie_id) if lisible and p.condition != "recherche_seule" else None,
            "brouillon": p.brouillon, "refus": Counter(p.refus), "fin_le": p.fin_le.isoformat() if p.fin_le else None}


def expose(db: Session, p: Passage) -> bool:
    return db.scalar(select(ExpositionConnue.id).where(ExpositionConnue.cas_id == p.cas_id, ExpositionConnue.user_id == p.lecteur_id).limit(1)) is not None
