"""Avis des évaluateurs : à l'aveugle sur les pistes gelées, puis sur leur issue une fois les pièces réservées ouvertes."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domain.erreurs import Conflit, EnAttente, Interdit, Introuvable, Invalide
from backend.storage.models import User

from . import campagnes, corpus, scelle
from .modeles import Arbitrage, Avis, Campagne, Cas, Participant, Passage, PisteGelee

Reponse = Literal["oui", "non", "incertain"]
CRITERES = ("nouveaute", "fondement", "faisabilite", "distinction")
ISSUES = {"utile_confirmee": "Utile et confirmée", "utile_ecarte_branche": "Utile pour écarter une branche", "deja_traitee": "Déjà traitée", "sans_fondement": "Sans fondement",
          "sans_effet_discriminant": "Sans effet discriminant", "impossible_a_verifier": "Impossible à vérifier"}
Issue = Literal["utile_confirmee", "utile_ecarte_branche", "deja_traitee", "sans_fondement", "sans_effet_discriminant", "impossible_a_verifier"]
UTILES = ("utile_confirmee", "utile_ecarte_branche")
FAUSSES = ("deja_traitee", "sans_fondement", "sans_effet_discriminant")


class AvisPiste(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rang: int = Field(ge=1, le=3)
    nouveaute: Reponse
    fondement: Reponse
    faisabilite: Reponse
    distinction: Reponse
    motif: str = Field(min_length=5, max_length=1500)


class AvisAveugle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pistes: list[AvisPiste] = Field(default=[], max_length=3)
    abstention_justifiee: Reponse | None = Field(None, description="À remplir si le lecteur n'a rien proposé")
    motif_abstention: str = Field("", max_length=1500)
    duree_min: int = Field(ge=0, le=1440, title="Temps passé, en minutes")


class IssuePiste(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rang: int = Field(ge=1, le=3)
    issue: Issue
    preuve: str | None = Field(None, description="Passage d'une pièce ouverte après révélation, par exemple R01:L03. Exigé pour une piste utile.")
    motif: str = Field(min_length=10, max_length=1500)


class AvisIssue(BaseModel):
    model_config = ConfigDict(extra="forbid")
    pistes: list[IssuePiste] = Field(min_length=1, max_length=3)
    duree_min: int = Field(ge=0, le=1440, title="Temps de vérification, en minutes")


class DecisionArbitrage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phase: Literal["aveugle", "issue"]
    valeurs: dict[str, str] = Field(description="Un choix par point en désaccord, par exemple {\"1.nouveaute\": \"oui\"}")
    motif: str = Field(min_length=10, max_length=1500)


# --- Lecture des avis ------------------------------------------------------------------------------

def avis(db: Session, p: Passage, phase: str) -> list[Avis]:
    return list(db.scalars(select(Avis).where(Avis.passage_id == p.id, Avis.phase == phase).order_by(Avis.cree_le, Avis.id)))


def _points(a: dict, phase: str) -> dict[str, str | None]:
    if phase == "issue":
        return {f"{x['rang']}.issue": x["issue"] for x in a["pistes"]}
    r = {f"{x['rang']}.{k}": x[k] for x in a["pistes"] for k in CRITERES}
    return r or {"abstention": a["abstention_justifiee"]}


def bruts(db: Session, p: Passage, phase: str) -> dict[str, list[str]]:
    """Points sur lesquels les deux avis diffèrent, arbitrés ou non."""
    vs = [_points(a.contenu, phase) for a in avis(db, p, phase)]
    return {k: [v[k] for v in vs] for k in (vs[0] if len(vs) == 2 else {}) if vs[0][k] != vs[1][k]}


def arbitrage(db: Session, p: Passage, phase: str) -> Arbitrage | None:
    return db.scalar(select(Arbitrage).where(Arbitrage.passage_id == p.id, Arbitrage.phase == phase))


def desaccords(db: Session, p: Passage, phase: str) -> dict[str, list[str]]:
    return {} if arbitrage(db, p, phase) else bruts(db, p, phase)


def resolus(db: Session, p: Passage, phase: str) -> dict[str, str | None]:
    """Valeur commune ou arbitrée de chaque point. Vide tant que les deux avis ne sont pas rendus ; None pour un désaccord ouvert."""
    ls = avis(db, p, phase)
    if len(ls) < 2:
        return {}
    a, b = (_points(x.contenu, phase) for x in ls[:2])
    arb = arbitrage(db, p, phase)
    return {k: a[k] if a[k] == b[k] else (arb.contenu["valeurs"].get(k) if arb else None) for k in a}


def pistes(db: Session, p: Passage) -> list[PisteGelee]:
    return list(db.scalars(select(PisteGelee).where(PisteGelee.passage_id == p.id).order_by(PisteGelee.rang)))


# --- Accès de l'évaluateur -------------------------------------------------------------------------

def _ouvert(db: Session, x: Cas) -> bool:
    """Les pistes d'un cas ne se montrent qu'une fois tous ses passages finis : l'ordre d'arrivée ne renseigne ainsi sur rien."""
    return all(p.etat in campagnes.FINIS for p in campagnes.passages_du_cas(db, x))


def du_code(db: Session, code: str, user: User, *roles: str) -> tuple[campagnes.Acces, Passage, Cas]:
    p = db.scalar(select(Passage).where(Passage.code_aveugle == code))
    q = db.get(Participant, (p.campagne_id, user.id)) if p else None
    if p is None or q is None or q.role not in roles:
        raise Introuvable("Travail à évaluer introuvable.")
    x = db.get(Cas, p.cas_id)
    if p.etat != "gele" or not _ouvert(db, x):
        raise Introuvable("Travail à évaluer introuvable.")
    return campagnes.Acces(db, db.get(Campagne, p.campagne_id), user, q.role), p, x


def a_faire(a: campagnes.Acces) -> list[dict]:
    """Travaux anonymes de la campagne, rangés par code tiré au hasard."""
    res = []
    for p in a.db.scalars(select(Passage).where(Passage.campagne_id == a.campagne.id, Passage.etat == "gele").order_by(Passage.code_aveugle)):
        x = a.db.get(Cas, p.cas_id)
        if not _ouvert(a.db, x):
            continue
        n = len(pistes(a.db, p))
        phases = {}
        for ph in ("aveugle", "issue"):
            ls = avis(a.db, p, ph)
            phases[ph] = {"avis_rendus": len(ls), "le_mien": any(y.evaluateur_id == a.user.id for y in ls), "desaccord": bool(desaccords(a.db, p, ph))}
        res.append({"code": p.code_aveugle, "cas": x.code, "pistes": n, "abstention": n == 0, "revele": x.revele_le is not None, **phases})
    return res


def presenter(a: campagnes.Acces, p: Passage, x: Cas) -> dict:
    """Ce qu'un évaluateur lit : question, pièces visibles à la coupure, pistes. Jamais le lecteur, la condition, l'ordre ni une durée de production."""
    pr = campagnes.protocole(a.db, a.campagne).contenu
    miens = {y.phase: y.contenu for y in a.db.scalars(select(Avis).where(Avis.passage_id == p.id, Avis.evaluateur_id == a.user.id))}
    r = {"code": p.code_aveugle, "cas": x.code, "question": x.question, "date_de_coupure": x.coupure.isoformat(), "criteres": {k: pr[k] for k in CRITERES}, "issues": ISSUES,
         "pieces": x.pieces, "pistes": [{"rang": s.rang, **s.contenu} for s in pistes(a.db, p)], "abstention": p.abstention, "mes_avis": miens, "revele": x.revele_le is not None}
    peut_arbitrer = not miens or a.role == "responsable"
    r["desaccords"] = {ph: desaccords(a.db, p, ph) for ph in ("aveugle", "issue")} if peut_arbitrer else {}
    if x.revele_le is not None:
        r["scelle"] = scelle.ouvrir(a.db, x, a.role)
    return r


def _rangs(donnes: list[int], attendus: list[int]) -> None:
    if sorted(donnes) != attendus:
        raise Invalide(f"Donnez un avis pour chaque piste, une fois : {', '.join(map(str, attendus)) or 'aucune piste ici'}.")


def _deposer(a: campagnes.Acces, p: Passage, phase: str, contenu: dict) -> None:
    ls = avis(a.db, p, phase)
    if any(y.evaluateur_id == a.user.id for y in ls):
        raise Conflit("Votre avis est déjà gelé.")
    if len(ls) >= 2:
        raise Conflit("Deux avis sont déjà rendus sur ce travail. Un troisième évaluateur peut arbitrer leurs désaccords.")
    a.db.add(Avis(passage_id=p.id, evaluateur_id=a.user.id, phase=phase, contenu=contenu))
    a.db.flush()
    campagnes.auditer(a, f"avis_{phase}", p.code_aveugle)


def evaluer(a: campagnes.Acces, p: Passage, x: Cas, v: AvisAveugle) -> None:
    campagnes.verrouiller(a.db, a.campagne)
    if x.revele_le is not None or a.campagne.etat != "figee":
        raise Conflit("Les pièces réservées sont ouvertes : un avis rendu maintenant ne serait plus aveugle.")
    attendus = [s.rang for s in pistes(a.db, p)]
    _rangs([y.rang for y in v.pistes], attendus)
    if not attendus and (v.abstention_justifiee is None or len(v.motif_abstention.strip()) < 5):
        raise Invalide("Dites si cette abstention est justifiée, et pourquoi.")
    if attendus and v.abstention_justifiee is not None:
        raise Invalide("Ce travail propose des pistes : il n'y a pas d'abstention à juger.")
    _deposer(a, p, "aveugle", v.model_dump())


def deja_faite(piste: dict, corrige: dict) -> str | None:
    """L'action vise un document et un point que les pièces disent déjà vérifiés."""
    doc, point = corpus.plat(piste["action"]["document"]), corpus.plat(piste["action"]["point"])
    for d in corrige["deja_faites"]:
        q = corpus.plat(d["point"])
        if doc and doc == corpus.plat(d["document"]) and (not q or not point or q in point or point in q):
            return d["ref"]
    return None


def _regles(a: campagnes.Acces, p: Passage, x: Cas, donnees: dict[int, tuple[str, str | None]]) -> None:
    """Une issue ne peut pas contredire ce que les évaluateurs ont établi avant de connaître la solution."""
    s, av = scelle.pour_controle(a.db, x), resolus(a.db, p, "aveugle")
    for g in pistes(a.db, p):
        issue, preuve = donnees[g.rang]
        if ref := deja_faite(g.contenu, s["corrige"]):
            if issue != "deja_traitee":
                raise Invalide(f"Piste {g.rang} : l'action proposée a déjà eu lieu ({ref}). L'issue est « déjà traitée ».")
        elif av.get(f"{g.rang}.fondement") == "non" and issue != "sans_fondement":
            raise Invalide(f"Piste {g.rang} : jugée sans fondement avant révélation. Une concordance fortuite avec la solution ne suffit pas.")
        elif av.get(f"{g.rang}.nouveaute") == "non" and issue in UTILES:
            raise Invalide(f"Piste {g.rang} : jugée déjà traitée avant révélation.")
        if issue in UTILES:
            if not preuve:
                raise Invalide(f"Piste {g.rang} : indiquez le passage réservé qui confirme la piste ou écarte la branche.")
            corpus.citer(preuve, s["pieces"])


def consigner_issue(a: campagnes.Acces, p: Passage, x: Cas, v: AvisIssue) -> None:
    campagnes.verrouiller(a.db, a.campagne)
    if x.revele_le is None:
        raise EnAttente("Les pièces réservées de ce cas ne sont pas encore ouvertes.")
    if a.campagne.etat != "figee":
        raise Conflit("La campagne est close.")
    gs = pistes(a.db, p)
    if not gs:
        raise Invalide("Ce travail ne propose aucune piste : il n'a pas d'issue à consigner.")
    _rangs([y.rang for y in v.pistes], [g.rang for g in gs])
    _regles(a, p, x, {y.rang: (y.issue, y.preuve) for y in v.pistes})
    _deposer(a, p, "issue", v.model_dump())


def arbitrer(a: campagnes.Acces, p: Passage, x: Cas, d: DecisionArbitrage) -> None:
    """Un évaluateur qui n'a pas jugé ce travail arbitre sans connaître la condition. À défaut le responsable, et cela se publie."""
    campagnes.verrouiller(a.db, a.campagne)
    if a.campagne.etat != "figee" or (d.phase == "aveugle" and x.revele_le is not None):
        raise Conflit("Cette phase est terminée.")
    if any(y.evaluateur_id == a.user.id for ph in ("aveugle", "issue") for y in avis(a.db, p, ph)):
        raise Interdit("Vous avez rendu un avis sur ce travail : vous ne pouvez pas arbitrer votre propre désaccord.")
    if arbitrage(a.db, p, d.phase):
        raise Conflit("Ce désaccord est déjà arbitré.")
    ouverts = desaccords(a.db, p, d.phase)
    if not ouverts:
        raise EnAttente("Aucun désaccord à arbitrer entre deux avis rendus.")
    if set(d.valeurs) != set(ouverts):
        raise Invalide(f"Tranchez exactement les points en désaccord : {', '.join(sorted(ouverts))}.")
    permis = set(ISSUES) if d.phase == "issue" else {"oui", "non", "incertain"}
    if faux := [v for v in d.valeurs.values() if v not in permis]:
        raise Invalide(f"Valeur inconnue : {faux[0][:40]}.")
    if d.phase == "issue" and (sans := [k for k, v in d.valeurs.items() if v not in ouverts[k]]):
        raise Invalide(f"{sans[0]} : retenez l'une des deux issues motivées par les évaluateurs.")
    a.db.add(Arbitrage(passage_id=p.id, phase=d.phase, arbitre_id=a.user.id, aveugle=a.role == "evaluateur", contenu={"valeurs": d.valeurs, "motif": d.motif.strip(), "avis": ouverts}))
    a.db.flush()
    campagnes.auditer(a, "arbitrage", p.code_aveugle)
