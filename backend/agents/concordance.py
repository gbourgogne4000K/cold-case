"""Table des identités réelles, termes à traiter avant un envoi et aperçu exact d'un contexte. Rien de cela ne sort que par les routes du responsable.

Un code peut couvrir plusieurs écritures d'un même nom : « P-01 » pour la forme principale, « P-01~2 » pour la suivante, montrées toutes deux « P-01 ».
"""
from __future__ import annotations

from sqlalchemy import select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.storage import depot
from backend.storage.models import (
    CorrespondanceIdentite,
    Execution,
    Source,
    Tache,
    TermeExamine,
    Unite,
    User,
)

from . import contexte, envoi, masquage, reperage
from .fournisseurs import DISTANTS
from .roles import registre, role

AVERTISSEMENT = "Ce repérage laisse passer des noms. Relisez aussi le texte vous-même."


def lire(ctx: Ctx) -> list[dict]:
    ctx.exiger(droits.DECIDER)
    depot.auditer(ctx.db, "concordance_lue", user=ctx.user, case=ctx.case, correlation=ctx.correlation)
    return [{"code": _base(c.code), "valeur": c.valeur} for c in _lignes(ctx)]


def _base(code: str) -> str:
    return code.split(masquage.SUITE)[0]


def _lignes(ctx: Ctx) -> list[CorrespondanceIdentite]:
    return list(ctx.db.scalars(select(CorrespondanceIdentite).where(CorrespondanceIdentite.case_id == ctx.case.id).order_by(CorrespondanceIdentite.code)))


def _trouver(ctx: Ctx, code: str) -> CorrespondanceIdentite | None:
    return ctx.db.scalar(select(CorrespondanceIdentite).where(CorrespondanceIdentite.case_id == ctx.case.id, CorrespondanceIdentite.code == code))


def ecrire(ctx: Ctx, code: str, valeur: str) -> dict:
    """Le journal ne reçoit que le code."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    c = _trouver(ctx, code)
    if c:
        c.valeur = valeur.strip()
    else:
        ctx.db.add(CorrespondanceIdentite(case_id=ctx.case.id, code=code, valeur=valeur.strip()))
    depot.avancer_revision(ctx)
    depot.auditer(ctx.db, "concordance_ecrite", user=ctx.user, case=ctx.case, objet=code, correlation=ctx.correlation)
    return {"code": code, "enregistre": True}


def retirer(ctx: Ctx, code: str) -> dict:
    ctx.exiger(droits.DECIDER)
    ls = [c for c in _lignes(ctx) if _base(c.code) == code]
    if not ls:
        raise Introuvable("Code absent de la concordance.")
    for c in ls:
        ctx.db.delete(c)
    depot.avancer_revision(ctx)
    depot.auditer(ctx.db, "concordance_retiree", user=ctx.user, case=ctx.case, objet=code, correlation=ctx.correlation)
    return {"code": code, "enregistre": False}


def codes(ctx: Ctx) -> set[str]:
    """Codes seuls, pour contrôler qu'une personne a bien une substitution. Aucune valeur."""
    return {_base(c.code) for c in _lignes(ctx)}


# --- Termes à traiter avant un envoi ----------------------------------------------------------------

def _textes_du_dossier(ctx: Ctx, m: masquage.Masques) -> list[tuple[str, str]]:
    """Ce qu'un agent pourrait recevoir, toutes tâches confondues, une fois les codes et les masques posés."""
    res = [("question", m.donnees(ctx.case.question or ""))]
    for s in ctx.db.scalars(select(Source).where(Source.id.in_(depot.sources_visibles(ctx))).order_by(Source.code)):
        res += [(s.code, t) for t in depot.textes_de(m.donnees(contexte.metadonnees(s)))]
        for u in ctx.db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev).order_by(Unite.type, Unite.numero)):
            if u.texte:
                res.append((f"{s.code}@{s.transcription_rev}:{u.repere}", m.unite(s.code, s.transcription_rev, u.repere, u.texte)))
    for c in sorted({x for r in registre().values() for x in r.categories} | {"MOD"}):
        for v in depot.lister(ctx, c):
            d = [x["sortie"] for x in v.donnees["sections"].values()] if c == "MOD" else v.donnees
            res += [(v.code, t) for t in depot.textes_de(m.donnees(d))]
    return res


def termes(ctx: Ctx) -> dict:
    """Tous les termes du dossier et leur état. Ce qui reste à traiter est cherché dans les textes du moment, rien n'est mis de côté."""
    ctx.exiger(droits.DECIDER)
    m = masquage.charger(ctx)
    ts = reperage.reperer(_textes_du_dossier(ctx, m), envoi.examines(ctx.db, ctx.case.id), [v for v, _ in m.identites])
    a_traiter = envoi.montrables(ctx, ts)
    declares = ctx.db.execute(select(TermeExamine, User.nom).outerjoin(User, User.id == TermeExamine.par).where(TermeExamine.case_id == ctx.case.id).order_by(TermeExamine.terme)).all()
    depot.auditer(ctx.db, "termes_lus", user=ctx.user, case=ctx.case, correlation=ctx.correlation)
    return {"fictif": ctx.case.fictif, "avertissement": AVERTISSEMENT, "a_traiter": a_traiter, "codes": [{"terme": c.valeur, "code": _base(c.code)} for c in _lignes(ctx)],
            "pas_personnels": [{"terme": t.affiche, "par": nom, "le": t.le.isoformat()} for t, nom in declares]}


def _reduits(ts: list[str]) -> dict[str, str]:
    res = {reperage.reduire(t): " ".join(t.split()) for t in ts}
    if "" in res:
        raise Invalide("Un des termes est vide.")
    return res


def _consigner(ctx: Ctx, action: str, objet: str) -> None:
    """Le journal reçoit un nombre ou des codes, jamais un terme."""
    depot.avancer_revision(ctx)
    depot.auditer(ctx.db, action, user=ctx.user, case=ctx.case, objet=objet, correlation=ctx.correlation)


def declarer(ctx: Ctx, ts: list[str]) -> dict:
    """« Ce n'est pas une donnée personnelle » : vaut pour ce terme exact, ni pour une de ses parties ni pour une expression qui le contient."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    deja, r = envoi.examines(ctx.db, ctx.case.id), _reduits(ts)
    for reduit, affiche in r.items():
        if reduit not in deja:
            ctx.db.add(TermeExamine(case_id=ctx.case.id, terme=reduit, affiche=affiche, par=ctx.user.id))
    _consigner(ctx, "termes_declares", f"{len(r)} terme(s)")
    return {"declares": len(r)}


def _genre(t: str) -> str:
    return next((g for g, motif in reperage.FORMES if (m := motif.search(t)) and len(m[0]) > len(t) / 2), "nom")


def coder(ctx: Ctx, groupes: list[tuple[list[str], str | None]]) -> dict:
    """Chaque groupe reçoit un code. Sans code donné, le premier libre, ou celui d'une personne déjà codée quand un seul rapprochement est possible."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    employes = []
    for ts, code in groupes:
        r = _reduits(ts)
        lignes = _lignes(ctx)
        existants = [(c.valeur, _base(c.code)) for c in lignes]
        if code is None:
            principal = max(r.values(), key=lambda t: (len(reperage.reduire(t).split()), len(t)))
            code = next((c for v, c in existants if reperage.reduire(v) in r), None) or reperage.proposer([(principal, _genre(principal))], existants)[principal]
        elif (memes := [v for v, c in existants if c == code]) and not any(reperage.parents(v, t) for v in memes for t in r.values()):
            raise Conflit(f"Le code {code} désigne déjà quelqu'un d'autre. Relisez la liste.")
        connus, pris = {reperage.reduire(v) for v, _ in existants}, {c.code for c in lignes}
        for reduit, affiche in sorted(r.items(), key=lambda x: (-len(x[0].split()), x[0])):   # la forme la plus complète d'abord
            if reduit in connus:
                continue
            n, libre = 2, code
            while libre in pris:
                libre, n = f"{code}{masquage.SUITE}{n}", n + 1
            pris.add(libre)
            ctx.db.add(CorrespondanceIdentite(case_id=ctx.case.id, code=libre, valeur=affiche))
        for t in ctx.db.scalars(select(TermeExamine).where(TermeExamine.case_id == ctx.case.id, TermeExamine.terme.in_(list(r)))):
            ctx.db.delete(t)
        ctx.db.flush()
        employes.append(code)
    _consigner(ctx, "termes_codes", ", ".join(dict.fromkeys(employes))[:200])
    return {"codes": employes}


def remettre(ctx: Ctx, ts: list[str]) -> dict:
    """Revient en arrière, que le terme ait été codé ou déclaré sans donnée personnelle : il est de nouveau à traiter."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    r, n = _reduits(ts), 0
    for t in ctx.db.scalars(select(TermeExamine).where(TermeExamine.case_id == ctx.case.id, TermeExamine.terme.in_(list(r)))):
        ctx.db.delete(t)
        n += 1
    retires = [c for c in _lignes(ctx) if reperage.reduire(c.valeur) in r]
    for c in retires:
        ctx.db.delete(c)
        n += 1
    ctx.db.flush()
    for code in {_base(c.code) for c in retires}:   # il reste toujours une forme principale
        autres = [c for c in _lignes(ctx) if _base(c.code) == code]
        if autres and not any(c.code == code for c in autres):
            autres[0].code = code
    if not n:
        raise Introuvable("Aucun de ces termes n'a été traité.")
    _consigner(ctx, "termes_remis", f"{n} terme(s)")
    return {"remis": n}


def preparer(ctx: Ctx, sources: list[str], reperes: dict, role_id: str, operations: list[str], question: str | None) -> tuple[contexte.Contexte, list[dict]]:
    """Contexte qu'aurait une tâche sur ce lot, sans l'écrire."""
    r = role(role_id)
    lot = [{"source": s.code, "rev": s.transcription_rev, "reperes": reperes.get(s.code)} for s in (depot.source(ctx, c) for c in dict.fromkeys(sources))]
    t = Tache(case_id=ctx.case.id, code="APERCU", role=r.id, branche="base", operations=operations, lot=lot, parametres={"question": question} if question else {},
              case_revision=ctx.case.revision, cle_logique=contexte.empreinte(lot), appels_max=1, delai_s=120)
    c = Ctx(ctx.db, ctx.case, ctx.user, ctx.role, origine="agent", lot=contexte.sources_du_lot(lot))
    return contexte.construire(c, t, Execution(code="APERCU")), lot


def apercu(ctx: Ctx, sources: list[str], reperes: dict, role_id: str, operations: list[str], destination: str, question: str | None) -> dict:
    x, lot = preparer(ctx, sources, reperes, role_id, operations, question)
    distant = destination in DISTANTS
    refus = [{"source": None, "motif": m} for m in envoi.refus_dossier(ctx, destination)] + envoi.refus_pieces(ctx, [e["source"] for e in lot]) if distant else []
    ts = envoi.restes(ctx, envoi.textes(x), x.masques) if distant else []
    if ts:
        refus.append({"source": None, "motif": envoi.phrase(len(ts))})
    if destination == "simule" and not ctx.case.fictif:
        refus.append({"source": None, "motif": "Le fournisseur simulé est réservé aux dossiers fictifs."})
    return {"role": role_id, "destination": destination, "distant": distant, "permis": not refus, "refus": refus,
            "a_traiter": {"nombre": len(ts), "termes": envoi.montrables(ctx, ts)}, "requete": x.requete(), "empreinte": x.empreinte(),
            "fragments": [{"ref": p.ref, "montre": p.alias, "texte": p.texte} for p in x.passages], "substitutions": x.masques.appliques, "revision": ctx.case.revision}
