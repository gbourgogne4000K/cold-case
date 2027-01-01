"""Espace provisoire : ce que les propositions non relues d'une étude produiraient, pour que la vague suivante puisse s'y appuyer.

Rien n'y est validé. Un élément provisoire est obtenu en exécutant la proposition dans une transaction toujours annulée, puis en gardant sa seule description dans la
table `provisoires`, sous un code réservé (H5001). Le registre ne le connaît pas. Quand une personne approuve la proposition, elle s'exécute pour de vrai ;
`reel` retient l'élément né ce jour-là, et les propositions suivantes sont traduites vers lui.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, ErreurMetier
from backend.modules import cadre
from backend.storage import depot
from backend.storage.models import Objet, Proposition, Provisoire, Revision, Tache

PLANCHER = 5000   # bien au-delà de ce qu'un registre contient : un code provisoire se reconnaît à son numéro
OUVERTES = ("a_examiner", "approuvee")
CATEGORIES = ("A", "E", "H", "T", "D", "G", "ENT", "ENTR", "HOR", "SCENE", "MEDIA", "OBJ", "CORPUS", "CONCL", "CALC", "VAR", "CONF", "PISTE", "LOT", "EXP")
_CODE = re.compile(rf"(?<!\w)([MX]\d\d-|{'|'.join(CATEGORIES)})(\d+)(?!\w)")


def est_provisoire(code: str) -> bool:
    m = _CODE.fullmatch(code)
    return bool(m) and int(m[2]) > PLANCHER


def codes_dans(v) -> set[str]:
    """Codes provisoires nommés n'importe où, clés comprises."""
    if isinstance(v, str):
        return {m[0] for m in _CODE.finditer(v) if est_provisoire(m[0])}
    if isinstance(v, dict):
        return set().union(*(codes_dans(x) for kv in v.items() for x in kv)) if v else set()
    return set().union(*(codes_dans(x) for x in v)) if isinstance(v, (list, tuple)) and v else set()


def _remplacer(v, table: dict[str, str]):
    if isinstance(v, str):
        return _CODE.sub(lambda m: table.get(m[0], m[0]), v)
    if isinstance(v, dict):
        return {_remplacer(k, table): _remplacer(x, table) for k, x in v.items()}
    return [_remplacer(x, table) for x in v] if isinstance(v, list) else v


# --- Lecture ---------------------------------------------------------------------------------------

def lignes(db: Session, case_id, codes) -> dict[str, tuple[Provisoire, Proposition]]:
    """Dernière description de chaque code, parmi les propositions encore ouvertes ou approuvées."""
    res = {}
    for x, p in db.execute(select(Provisoire, Proposition).join(Proposition, Proposition.id == Provisoire.proposition_id)
                           .where(Provisoire.case_id == case_id, Provisoire.code.in_(list(codes)), Proposition.etat.in_(OUVERTES)).order_by(Proposition.cree_le, Proposition.rang)):
        if x.code in res and res[x.code][0].reel and not x.reel:
            continue   # l'élément est déjà né : une retouche encore à relire ne le rend pas provisoire
        res[x.code] = (x, p)
    return res


def pieces(contenu: dict) -> set[str]:
    return {r.split("@")[0].split(":")[0] for r in contenu["sources"]}


@dataclass
class Vue:
    """Même forme qu'une vue du dépôt, pour le partage du registre entre les tâches."""
    code: str
    objet: SimpleNamespace
    revision: SimpleNamespace
    donnees: dict
    proposition: str
    appuis: set[str] = field(default_factory=set)


def vues(ctx: Ctx, run_id) -> list[Vue]:
    """Éléments provisoires de cette étude que les pièces du lot permettent de lire, et qu'aucune approbation n'a encore remplacés."""
    vis = depot.sources_visibles(ctx)
    from backend.storage.models import Source
    permises = set(ctx.db.scalars(select(Source.code).where(Source.case_id == ctx.case.id, Source.id.in_(vis))))
    codes = set(ctx.db.scalars(select(Provisoire.code).where(Provisoire.run_id == run_id, Provisoire.code.is_not(None))))
    res = []
    for code, (x, p) in sorted(lignes(ctx.db, ctx.case.id, {c for c in codes if est_provisoire(c)}).items()):
        if x.reel or not pieces(x.contenu) <= permises:
            continue
        res.append(Vue(code, SimpleNamespace(id=code, categorie=x.categorie, module=x.module, etat=x.contenu["etat"], rev=x.contenu["rev"]), SimpleNamespace(cree_le=p.cree_le),
                       x.contenu["donnees"], p.code, set(x.contenu["appuis"])))
    return res


def ecartes(db: Session, case_id, codes) -> list[str]:
    """Codes dont la proposition a été rejetée, remplacée ou périmée depuis : ce qui s'y appuyait ne tient plus."""
    return sorted(set(codes) - set(lignes(db, case_id, codes)))


# --- Exécution à blanc -----------------------------------------------------------------------------

def _libre(ctx: Ctx) -> Ctx:
    """Mêmes droits que la personne, sans la limite d'un lot : une proposition d'une autre tâche peut reposer sur une autre pièce."""
    return replace(ctx, lot=None, _visibles=None, origine="agent")


def _prefixe(code: str) -> tuple[str, int]:
    m = _CODE.fullmatch(code)
    return m[1], int(m[2])


def _caler(ctx: Ctx, suivants: dict[str, int]) -> None:
    """Pose un repère sans contenu juste avant le numéro voulu. Le prochain élément de cette catégorie prendra donc ce numéro, et le repère reste invisible."""
    for prefixe, n in suivants.items():
        code, module = f"{prefixe}{n - 1}", prefixe[:3] if prefixe.endswith("-") else None
        if ctx.db.scalar(select(Objet.id).where(Objet.case_id == ctx.case.id, Objet.code == code)) is None:
            ctx.db.add(Objet(case_id=ctx.case.id, categorie="MOD" if module else prefixe, code=code, module=module, titre="", etat="brouillon", rev=0))
    ctx.db.flush()


def _etat(ctx: Ctx) -> dict:
    return dict(ctx.db.execute(select(Objet.code, Objet.rev).where(Objet.case_id == ctx.case.id, Objet.rev > 0, Objet.categorie != "J")).all())


def _propres(ctx: Ctx, p: Proposition) -> list[Provisoire]:
    return list(ctx.db.scalars(select(Provisoire).where(Provisoire.proposition_id == p.id).order_by(Provisoire.code)))


def _predecesseur(ctx: Ctx, p: Proposition) -> Proposition | None:
    from .revue import _precedente
    return _precedente(ctx, p)


def _reels(ctx: Ctx, codes) -> dict[str, str]:
    return {c: x.reel for c, (x, _) in lignes(ctx.db, ctx.case.id, codes).items() if x.reel}


def _fiche(ctx: Ctx, p: Proposition, jouees: dict) -> str | None:
    q = _predecesseur(ctx, p)
    if q is None:
        a = p.contenu.get("artefact")
        return _reels(ctx, {a}).get(a, a) if a else None
    if q.etat == "approuvee":
        return q.contenu["resultat"]["fiche"]
    return jouees.get(q.id)


def _ferme(ctx: Ctx, codes: set[str], connues: dict) -> None:
    """Propositions à rejouer pour que ces codes existent, avec toute leur lignée et ce dont elles dépendent."""
    def ajouter(q: Proposition) -> None:
        if q.id in connues:
            return
        connues[q.id] = q
        prec = _predecesseur(ctx, q)
        if prec is not None and prec.etat == "a_examiner":
            ajouter(prec)
        _ferme(ctx, codes_dans([q.entree, q.contenu.get("artefact") or ""]), connues)
    for x, _ in lignes(ctx.db, ctx.case.id, codes).values():
        if x.reel:
            continue
        # Toutes les propositions ouvertes qui ont touché ce code : une fiche se construit en plusieurs fois.
        for q in ctx.db.scalars(select(Proposition).join(Provisoire, Provisoire.proposition_id == Proposition.id)
                                .where(Provisoire.case_id == ctx.case.id, Provisoire.code == x.code, Proposition.etat == "a_examiner")):
            ajouter(q)


def _jouer(ctx: Ctx, p: Proposition, jouees: dict, suivants: dict | None = None) -> None:
    """Exécute une proposition dans la transaction courante, avec les numéros qui lui sont réservés."""
    if suivants is None:
        suivants = {}
        for x in _propres(ctx, p):
            if x.cree:
                pre, n = _prefixe(x.code)
                suivants[pre] = min(n, suivants.get(pre, n))
    _caler(ctx, suivants)
    entree = _remplacer(p.entree, _reels(ctx, codes_dans(p.entree)))
    jouees[p.id] = cadre.executer(ctx, p.operation, entree, artefact=_fiche(ctx, p, jouees))["code"]


def monter(ctx: Ctx, codes: set[str]) -> dict:
    """Rend ces éléments provisoires présents dans la transaction courante, que l'appelant annulera."""
    connues: dict = {}
    _ferme(ctx, codes, connues)
    jouees: dict = {}
    libre = _libre(ctx)
    for p in sorted(connues.values(), key=lambda p: (p.cree_le, p.rang)):
        try:
            _jouer(libre, p, jouees)
        except ErreurMetier:
            continue   # elle ne s'exécute plus : ses codes manqueront, et le contrôle le dira
    ctx.oublier_droits()
    return jouees


def _suivants(ctx: Ctx, module: str) -> dict:
    """Premiers numéros libres de chaque catégorie, pour une proposition nouvelle."""
    maxi: dict[str, int] = {}
    for code in ctx.db.scalars(select(Provisoire.code).where(Provisoire.case_id == ctx.case.id, Provisoire.cree)):
        pre, n = _prefixe(code)
        maxi[pre] = max(n, maxi.get(pre, PLANCHER))
    return {k: maxi.get(k, PLANCHER) + 1 for k in (*CATEGORIES, f"{module}-")}


def _fond(ctx: Ctx, code: str, connus: dict[str, set[str]]) -> set[str]:
    """Toutes les pièces sur lesquelles repose un élément, à travers ceux dont il dépend. Qui n'a pas l'une d'elles ne doit pas le lire."""
    if code in connus:
        return connus[code]
    connus[code] = res = set()
    for d in depot.dependances(ctx, code):
        if re.match(r"S\d+", d["ref"]):
            res.add(d["ref"].split("@")[0].split(":")[0])
        elif d["nature"] not in ("perimetre", "mention"):
            res |= _fond(ctx, d["ref"], connus)
    return res


def deposer(ctx: Ctx, run_id, ps: list[Proposition]) -> list[str]:
    """Décrit ce que ces propositions acceptées par le contrôle produiraient. Le registre n'est pas touché. À appeler sous le verrou du dossier."""
    libre, faits = _libre(ctx), []
    codes = set().union(*(codes_dans([p.entree, p.contenu.get("artefact") or ""]) for p in ps)) if ps else set()
    point = ctx.db.begin_nested()
    neuves: list[dict] = []
    pieces_de: dict[str, set[str]] = {}
    revision = ctx.case.revision
    try:
        jouees = monter(ctx, codes)
        for p in sorted(ps, key=lambda p: (int(p.operation.split(".")[1]), p.rang)):   # l'ordre d'une fiche, puis celui du dépôt
            suivants = _suivants(ctx, p.operation[:3])
            for n in neuves:   # réservés par les précédentes de ce même dépôt
                if n["cree"]:
                    pre, k = _prefixe(n["code"])
                    suivants[pre] = max(suivants.get(pre, 0), k + 1)
            avant = _etat(ctx)
            essai = ctx.db.begin_nested()
            try:
                _jouer(libre, p, jouees, suivants)
                essai.commit()
            except ErreurMetier:
                if essai.is_active:
                    essai.rollback()
                continue
            for code, rev in _etat(ctx).items():
                if avant.get(code) == rev:
                    continue
                o = ctx.db.scalar(select(Objet).where(Objet.case_id == ctx.case.id, Objet.code == code))
                r = ctx.db.scalar(select(Revision).where(Revision.objet_id == o.id, Revision.rev == rev))
                deps = depot.dependances(libre, code)
                libre.oublier_droits()
                fond = _fond(libre, code, pieces_de)
                neuves.append({"proposition_id": p.id, "code": code, "categorie": o.categorie, "module": o.module, "cree": code not in avant,
                               "contenu": {"donnees": r.donnees, "etat": o.etat, "titre": o.titre, "rev": rev, "appuis": sorted({d["ref"] for d in deps if ":" not in d["ref"]}),
                                           "sources": sorted({d["ref"] for d in deps if re.match(r"S\d+", d["ref"])} | set(p.contenu["source_spans"]) | fond)}})
            faits.append(p.code)
    finally:
        if point.is_active:
            point.rollback()
        ctx.db.refresh(ctx.case)
        assert ctx.case.revision == revision
        ctx.oublier_droits()
    for n in neuves:
        if est_provisoire(n["code"]) or not n["cree"]:
            ctx.db.add(Provisoire(case_id=ctx.case.id, run_id=run_id, **n))
    ctx.db.flush()
    return faits


# --- Approbation -----------------------------------------------------------------------------------

def traduire(ctx: Ctx, p: Proposition, entree: dict) -> dict:
    """Remplace les codes provisoires par les éléments validés qui en sont nés. Un code encore provisoire demande d'abord sa propre décision."""
    codes = codes_dans(entree)
    if not codes:
        return entree
    ls = lignes(ctx.db, ctx.case.id, codes)
    for c in sorted(codes):
        if c not in ls:
            raise Conflit(f"{p.code} s'appuie sur {c}, qui a été écarté. Demandez une nouvelle lecture.", ref=c)
        x, _ = ls[c]
        if not x.reel:
            q = ctx.db.scalar(select(Proposition).join(Provisoire, Provisoire.proposition_id == Proposition.id).where(
                Provisoire.case_id == ctx.case.id, Provisoire.code == c, Provisoire.cree, Proposition.etat == "a_examiner").limit(1))
            raise Conflit(f"Approuvez d'abord {q.code if q else 'la proposition'} : {p.code} s'appuie sur ce qu'elle crée.", ref=q.code if q else c)
    return _remplacer(entree, {c: ls[c][0].reel for c in codes})


def lier(ctx: Ctx, p: Proposition, resultat: dict) -> None:
    """Après une approbation : chaque élément provisoire de la proposition désigne l'élément validé. Une version corrigée par une personne hérite de celle d'origine."""
    origine = p
    while origine.remplace and not _propres(ctx, origine):
        origine = ctx.db.get(Proposition, origine.remplace)
    xs = [x for x in _propres(ctx, origine) if x.cree]
    if not xs:
        return
    nes: dict[str, list[str]] = {}
    for c in [*resultat["crees"], *resultat["calculs"]]:
        nes.setdefault(_prefixe(c)[0], []).append(c)
    for x in xs:
        if x.categorie == "MOD":
            reel = resultat["code"]
        else:
            pre, _ = _prefixe(x.code)
            rang = [y.code for y in xs if _prefixe(y.code)[0] == pre].index(x.code)
            liste = list(dict.fromkeys(nes.get(pre, [])))
            reel = liste[rang] if rang < len(liste) else None
        for y in ctx.db.scalars(select(Provisoire).where(Provisoire.case_id == ctx.case.id, Provisoire.code == x.code)):
            y.reel = reel
    if origine.id != p.id:   # la proposition corrigée porte désormais ces éléments
        for x in _propres(ctx, origine):
            x.proposition_id = p.id
    ctx.db.flush()


__all__ = ["Vue", "codes_dans", "deposer", "ecartes", "est_provisoire", "lier", "lignes", "monter", "traduire", "vues"]
