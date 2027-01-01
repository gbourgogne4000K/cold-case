"""File de relecture : des centaines de propositions, lues par fiche, avec le passage cité à côté.

Ce qui porte une conclusion vient d'abord, puis les écarts, puis le reste. Seuls des relevés simples s'acceptent à plusieurs, d'un seul geste, et chacun
garde sa propre décision. Tout le reste se décide un par un.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from sqlalchemy import func, or_, select, tuple_

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import ErreurMetier, Introuvable, Invalide
from backend.jobs import file
from backend.modules import cadre
from backend.storage import depot
from backend.storage.models import Proposition, Provisoire, Source, Tache, Unite

from . import provisoire, revue

# Relevés simples : ce qui recopie, compte ou découpe, et que l'on juge en comparant au passage. Restent hors de la liste, dans les mêmes modules :
# M05.2 et M05.5, qui rattachent des pièces entre elles ; M07.2 à M07.4, qui déclarent ou supposent un contrôle fait par une personne ;
# M09.5, qui inscrit les assertions au registre et les rattache à une famille d'origine.
RELEVES = frozenset({"M05.1", "M05.3", "M05.4", "M07.1", "M07.5", "M09.1", "M09.2", "M09.3", "M09.4"})
NATURES_SIMPLES = frozenset({"observation", "declaration", "calculation"})   # ce que l'agent dit lui-même déduire ou supposer se lit un par un
GROUPE_MAX = 200

_ORDRES = {"conclusions": ("M50", "M51", "M52", "M37", "M38", "M39", "M40", "M41", "M42"), "ecarts": ("M16", "M14", "M15", "M43"), "analyses": (), "releves": ("M05", "M07", "M09")}
RUBRIQUES = tuple(_ORDRES)   # l'ordre de lecture
_RANGS = {m: (RUBRIQUES.index(r), i) for r, ms in _ORDRES.items() for i, m in enumerate(ms)}
_PASSAGE = re.compile(r"^(S\d+)(?:@(\d+))?:([^\[\]#]+?)(?:\[(\d+):(\d+)\])?$")
TEXTE_MAX = 3000


def est_releve(p: Proposition) -> bool:
    # Une lecture où l'agent croyait reconnaître l'affaire se relit une par une : elle a pu être complétée de mémoire.
    return p.operation in RELEVES and p.contenu["status"] in NATURES_SIMPLES and not p.contenu.get("reconnaissance")


# --- Groupes ----------------------------------------------------------------------------------------

@dataclass
class Groupe:
    cle: object
    module: str
    codes: list[str]
    piece: str | None
    fiche: str | None = None
    simple: bool = False   # il y reste des relevés simples à accepter

    @property
    def rubrique(self) -> str:
        return RUBRIQUES[_RANGS.get(self.module, (2, 0))[0]]


def _nombres(t: str) -> tuple:
    """Ordre naturel : l2 avant l10."""
    return tuple(int(x) if x.isdigit() else 0 for x in re.findall(r"\d+", t))


def _lignes(ctx: Ctx) -> list:
    """Le squelette des propositions du dossier, sans leur contenu : de quoi reconnaître les fiches et les ordonner."""
    c = Proposition.contenu
    return list(ctx.db.execute(select(
        Proposition.id, Proposition.code, Proposition.tache_id, Proposition.rang, Proposition.operation, Proposition.etat, Proposition.role, Proposition.remplace,
        c["suite_de"].astext.label("suite"), c["artefact"].astext.label("artefact"), c["source_spans"][0].astext.label("passage"), c["resultat"]["fiche"].astext.label("fiche"), c["status"].astext.label("nature"), Tache.run_id)
        .outerjoin(Tache, Tache.id == Proposition.tache_id).where(Proposition.case_id == ctx.case.id).order_by(func.length(Proposition.code), Proposition.code)))


def grouper(ctx: Ctx, *, etat: str | None = None, run_id=None, role: str | None = None) -> list[Groupe]:
    """Une fiche par groupe, dans l'ordre de lecture. Une fiche continuée dans une autre tâche, même encore provisoire, reste une seule fiche."""
    lignes, caches = _lignes(ctx), revue.caches(ctx)
    par_id, par_rang = {x.id: x for x in lignes}, {(x.tache_id, x.rang): x for x in lignes if x.tache_id}
    nees = {x.fiche: x for x in reversed(lignes) if x.fiche}   # la première qui a écrit la fiche
    for code, pid in ctx.db.execute(select(Provisoire.code, Provisoire.proposition_id).where(Provisoire.case_id == ctx.case.id, Provisoire.categorie == "MOD", Provisoire.cree)):
        nees.setdefault(code, par_id[pid])
    racines: dict = {}

    def racine(x):
        chemin, vus = [], set()
        while x.id not in racines and x.id not in vus:
            vus.add(x.id)
            chemin.append(x.id)
            prec = par_id.get(x.remplace) if x.remplace else par_rang.get((x.tache_id, int(x.suite))) if x.suite else nees.get(x.artefact) if x.artefact else None
            if prec is None:
                racines[x.id] = x.artefact or x.id
                break
            x = prec
        r = racines.setdefault(x.id, x.id)
        racines.update(dict.fromkeys(chemin, r))
        return r
    groupes: dict = {}
    for x in lignes:
        if x.code in caches or (etat and x.etat != etat) or (role and x.role != role) or (run_id and x.run_id != run_id):
            continue
        groupes.setdefault((racine(x), x.operation[:3]), []).append(x)
    res = []
    for (cle, module), xs in groupes.items():
        xs.sort(key=lambda x: (x.operation, len(x.code), x.code))
        passage = next((m for x in xs if (m := _PASSAGE.match(x.passage or ""))), None)
        res.append((Groupe(cle, module, [x.code for x in xs], passage[1] if passage else None, next((x.fiche or x.artefact for x in xs if x.fiche or x.artefact), None),
                           any(x.etat == "a_examiner" and x.operation in RELEVES and x.nature in NATURES_SIMPLES for x in xs)),
                    _nombres(passage[3]) if passage else (), xs[0].code))

    def ordre(t):
        g, passage, code = t
        rubrique, rang = _RANGS.get(g.module, (2, 0))
        piece = (g.piece is None, _nombres(g.piece or ""))
        # Une fois ses relevés acceptés, une fiche passe en fin de liste : la première page reste celle du travail à faire.
        return (rubrique, not g.simple, piece, passage, rang, _nombres(code)) if rubrique == 3 else (rubrique, rang, g.module, piece, passage, _nombres(code))
    return [g for g, _, _ in sorted(res, key=ordre)]


def page(ctx: Ctx, *, etat: str | None, run_id=None, role: str | None = None, rubrique: str | None = None, autour: str | None = None, depuis: int = 0, limite: int = 20) -> dict:
    """Une page de fiches d'une rubrique. Sans rubrique, ou si elle s'est vidée : celle de `autour`, sinon la première qui a quelque chose à lire."""
    tous = grouper(ctx, etat=etat, run_id=run_id, role=role)
    compte = {r: sum(len(g.codes) for g in tous if g.rubrique == r) for r in RUBRIQUES}
    vise = next((g for g in tous if autour in g.codes), None) if autour else None
    r = vise.rubrique if vise else rubrique if rubrique and compte[rubrique] else next((k for k, n in compte.items() if n), RUBRIQUES[0])
    gs = [g for g in tous if g.rubrique == r]
    if vise:
        depuis = gs.index(vise) // limite * limite
    elif gs and depuis >= len(gs):   # la page demandée s'est vidée au fil des décisions
        depuis = (len(gs) - 1) // limite * limite
    vus = gs[depuis:depuis + limite]
    codes = [c for g in vus for c in g.codes]
    ps = {p.code: p for p in ctx.db.scalars(select(Proposition).where(Proposition.case_id == ctx.case.id, Proposition.code.in_(codes)))} if codes else {}
    presentees = {x["code"]: x for x in revue.presenter_lot(ctx, [ps[c] for c in codes])}
    # Un relevé s'accepte d'après ce qui sera enregistré, pas d'après la phrase qui le présente : son contenu l'accompagne.
    textes = passages(ctx, [s for p in ps.values() for s in p.contenu["source_spans"]])
    titres = dict(ctx.db.execute(select(Source.code, Source.titre).where(Source.case_id == ctx.case.id, Source.code.in_({g.piece for g in vus if g.piece})).where(Source.id.in_(depot.sources_visibles(ctx)))).all())
    return {"rubrique": r, "rubriques": compte, "total": len(gs), "depuis": depuis, "groupes": [
        {"module": g.module, "titre": cadre.definition(g.module)["titre"], "fiche": g.fiche, "piece": {"code": g.piece, "titre": titres[g.piece]} if g.piece in titres else None,
         "passages": [textes[s] for s in dict.fromkeys(s for c in g.codes for s in ps[c].contenu["source_spans"]) if s in textes],
         "propositions": [presentees[c] | ({"entree": ps[c].entree} if est_releve(ps[c]) else {}) for c in g.codes], "acceptables": _acceptables(g.codes, ps, presentees)} for g in vus]}


def _acceptables(codes: list[str], ps: dict[str, Proposition], vues: dict[str, dict]) -> list[str]:
    """Ce que le geste groupé peut prendre dans cette fiche : des relevés simples dont tous les appuis sont décidés, ou pris avec eux."""
    res: list[str] = []
    for c in codes:
        if ps[c].etat == "a_examiner" and est_releve(ps[c]) and not vues[c]["perime"] and set(vues[c]["attend"]) <= set(res):
            res.append(c)
    return res


# --- Passages ---------------------------------------------------------------------------------------

def passages(ctx: Ctx, refs) -> dict[str, dict]:
    """Textes des passages cités, lus en une fois et sous les droits du lecteur. Un repère introuvable n'y figure pas. Montrer un texte, c'est l'avoir ouvert."""
    vus = {r: m for r in dict.fromkeys(refs) if (m := _PASSAGE.match(r.strip()))}
    if not vus:
        return {}
    ss = {s.code: s for s in ctx.db.execute(select(Source.id, Source.code, Source.transcription_rev).where(
        Source.case_id == ctx.case.id, Source.code.in_({m[1] for m in vus.values()}), Source.id.in_(depot.sources_visibles(ctx))))}
    demandes = {r: (ss[m[1]].id, int(m[2] or ss[m[1]].transcription_rev), m[3].strip()) for r, m in vus.items() if m[1] in ss}
    cles = {(s, rev, a) for s, rev, rep in demandes.values() for a in (rep, *(rep.split("-", 1) if "-" in rep else ()))}
    unites = {}
    if cles:
        for u in ctx.db.execute(select(Unite.source_id, Unite.transcription_rev, Unite.repere, Unite.type, Unite.numero, Unite.texte)
                                .where(tuple_(Unite.source_id, Unite.transcription_rev, Unite.repere).in_(cles)).order_by(Unite.numero.desc())):
            unites[(u.source_id, u.transcription_rev, u.repere)] = u   # la première du support l'emporte, comme pour une citation
    textes, plages = {}, {}
    for r, (s, rev, rep) in demandes.items():
        if u := unites.get((s, rev, rep)):
            m = vus[r]
            textes[r] = u.texte[int(m[4]):int(m[5])] if m[4] else u.texte
        elif "-" in rep:
            a, b = (unites.get((s, rev, x)) for x in rep.split("-", 1))
            if a and b and a.type == b.type and a.numero <= b.numero:
                plages[r] = (s, rev, a.type, a.numero, b.numero)
    if plages:
        conds = [(Unite.source_id == s) & (Unite.transcription_rev == rev) & (Unite.type == t) & Unite.numero.between(a, b) for s, rev, t, a, b in set(plages.values())]
        us = list(ctx.db.execute(select(Unite.source_id, Unite.transcription_rev, Unite.type, Unite.numero, Unite.texte).where(or_(*conds)).order_by(Unite.numero)))
        for r, (s, rev, t, a, b) in plages.items():
            textes[r] = "\n".join(u.texte for u in us if (u.source_id, u.transcription_rev, u.type) == (s, rev, t) and a <= u.numero <= b)
    for s in {demandes[r][0] for r in textes}:
        depot.constater_ouverture(ctx, s)
    return {r: {"ref": r, "texte": t[:TEXTE_MAX], "coupe": len(t) > TEXTE_MAX} for r, t in textes.items()}


# --- Élément provisoire -----------------------------------------------------------------------------

def origine(ctx: Ctx, code: str) -> dict:
    """La proposition qui créerait cet élément encore non relu, et l'élément validé s'il est né depuis."""
    x = ctx.db.execute(select(Provisoire.reel, Provisoire.contenu["titre"].astext.label("titre"), Proposition.code).join(Proposition, Proposition.id == Provisoire.proposition_id)
                       .where(Provisoire.case_id == ctx.case.id, Provisoire.code == code, Provisoire.cree).order_by(Proposition.cree_le.desc(), Proposition.rang.desc()).limit(1)).first()
    introuvable = Introuvable(f"Élément {code} introuvable ou non accessible.", ref=code)
    if x is None:
        raise introuvable
    try:
        p = revue.lire(ctx, x.code)
    except Introuvable:
        raise introuvable from None
    masque = x.reel is not None and x.reel in depot.codes_masques(ctx)
    textes = passages(ctx, p.contenu["source_spans"])
    return {"code": code, "titre": x.titre or "", "reel": None if masque else x.reel, "proposition": revue.presenter(ctx, p), "passages": list(textes.values())}


# --- Accepter plusieurs relevés ---------------------------------------------------------------------

def accepter(ctx: Ctx, codes: list[str]) -> dict:
    """Un geste, une décision par proposition. Le groupe entier est refusé s'il contient autre chose que des relevés simples.

    Chaque proposition passe après ce sur quoi elle s'appuie. Si l'une ne passe pas, celles qui en dépendent restent à décider, et la réponse dit pourquoi.
    """
    ctx.exiger(droits.REVOIR)
    codes = list(dict.fromkeys(codes))
    depot.verrouiller(ctx.db, ctx.case)
    caches = revue.caches(ctx)
    ps = [p for p in ctx.db.scalars(select(Proposition).where(Proposition.case_id == ctx.case.id, Proposition.code.in_(codes))) if p.code not in caches]
    if absents := [c for c in codes if c not in {p.code for p in ps}]:
        raise Introuvable(f"Introuvable ou non accessible : {', '.join(absents)}. Rien n'a été accepté.", propositions=absents)
    if autres := sorted((p.code for p in ps if not est_releve(p)), key=_nombres):
        raise Invalide(f"Seuls des relevés simples s'acceptent ensemble. À décider un par un : {', '.join(autres)}. Rien n'a été accepté.", propositions=autres)
    for run_id in sorted({t for t in ctx.db.scalars(select(Tache.run_id).where(Tache.id.in_({p.tache_id for p in ps if p.tache_id})))}):
        file.verrouiller_run(ctx.db, run_id)
    for p in ps:
        ctx.db.refresh(p)
    motif = f"Accepté avec un groupe de {len(ps)} relevés." if len(ps) > 1 else "Accepté comme relevé simple."
    appuis = {x["code"]: set(x["attend"]) for x in revue.presenter_lot(ctx, ps)}
    restent, faites, non = sorted(ps, key=lambda p: (p.cree_le, p.rang)), [], {}
    while restent:
        attendus = {p.code for p in restent}
        p = next((p for p in restent if not appuis[p.code] & attendus), restent[0])
        restent.remove(p)
        if p.etat != "a_examiner":
            non[p.code] = "Elle était déjà décidée."
        elif manque := sorted(appuis[p.code] - {x["proposition"] for x in faites}, key=_nombres):
            non[p.code] = f"Elle s'appuie sur {', '.join(manque)}, qui n'est pas acceptée."
        elif c := revue._changements(ctx, p):
            revue._perimer(ctx, p, c)
            non[p.code] = "Ses entrées ont changé depuis la lecture : " + " ; ".join(c) + "."
        else:
            try:
                with ctx.db.begin_nested():
                    r = revue._approuver(replace(ctx, _visibles=None), p, motif)
                    depot.auditer(ctx.db, "revue_approuver", user=ctx.user, case=ctx.case, objet=p.code, politique="releves-groupes", correlation=ctx.correlation)
                faites.append({"proposition": p.code, "fiche": r["code"], "alertes": r["alertes"]})
            except ErreurMetier as e:
                ctx.db.refresh(ctx.case)
                ctx.db.refresh(p)
                non[p.code] = e.message
    return {"acceptees": faites, "non_acceptees": [{"proposition": c, "motif": m} for c, m in sorted(non.items(), key=lambda x: _nombres(x[0]))]}


__all__ = ["RELEVES", "RUBRIQUES", "accepter", "grouper", "origine", "page", "passages"]
