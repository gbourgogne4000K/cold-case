"""Contrat de sortie versionné et sa validation. Rien n'est réparé en silence : une sortie douteuse donne une erreur nommée."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from backend.domain.contexte import Ctx
from backend.domain.erreurs import ErreurMetier, Invalide
from backend.modules import cadre
from backend.storage import depot

from . import besoins, provisoire
from .contexte import Contexte, citations_de, erreur_lisible, objets_de, verifier_citation
from .roles import proposable

VERSION = "1.0"
LECTURE_IMAGE = "lecture_image"   # posé par le serveur dès qu'une proposition cite une zone d'image
_CITATIONS_EXACTES = frozenset({"texte", "fragment", "expression", "mots", "extrait"})   # champs comparés mot à mot au support


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PropositionAgent(_Strict):
    kind: str = Field("proposition", max_length=60)
    operation_id: str = Field(pattern=r"^[MX]\d\d\.\d$")
    status: Literal["observation", "declaration", "calculation", "deduction", "speculation", "unverified"]
    statement: str = Field(min_length=3, max_length=4000)
    source_spans: list[str] = Field(max_length=60)
    assumptions: list[str] = Field([], max_length=30)
    result_refs: list[str] = Field([], max_length=30)
    counterpoint: str | None = Field(None, max_length=2000)
    next_test: str | None = Field(None, max_length=2000)
    entree: dict | None = Field(None, description="Entrée typée de l'opération, objet ou chaîne JSON")
    artefact: str | None = Field(None, pattern=r"^[MX]\d\d-\d+$", description="Fiche existante à continuer")
    suite_de: int | None = Field(None, ge=1, description="Rang de la proposition dont celle-ci continue la fiche")
    remplace: int | None = Field(None, ge=1, description="Dans une correction : rang de la proposition refusée que celle-ci remplace")

    @field_validator("entree", mode="before")
    @classmethod
    def _chaine(cls, v):
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except ValueError:
                raise ValueError("« entree » n'est pas un objet JSON") from None
        return v


class Reconnaissance(_Strict):
    passages: list[str] = Field(max_length=30, description="Repères qui font penser à une affaire réelle. Aucun nom")


class SortieAgent(_Strict):
    schema_version: Literal["1.0"]
    task_id: str
    outcome: Literal["completed", "partial", "blocked"]
    proposals: list[PropositionAgent] = Field([], max_length=200)
    unresolved: list[str] = Field([], max_length=100)
    completed_operations: list[str] = Field([], max_length=30)
    pending_operations: list[str] = Field([], max_length=30)
    simulation: bool = False
    reconnaissance: Reconnaissance | None = None


class SortieInvalide(Exception):
    """Sortie inutilisable en entier. `code` nomme la cause, `message` sert à la correction unique."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


@dataclass
class Validee:
    proposition: PropositionAgent
    erreurs: list[str] = field(default_factory=list)
    fiche_rev: int | None = None
    essayee: bool = False


def _liste(t: dict | list[dict]) -> dict:
    return {"type": "array", "items": t}


def schema_sortie() -> dict:
    """Schéma remis aux fournisseurs : sous-ensemble commun de JSON Schema, tous les champs présents, aucun champ libre.

    « entree » y est une chaîne JSON : les 260 entrées ont des formes trop diverses pour une contrainte unique. Le serveur les valide ensuite.
    """
    texte, nul = {"type": "string"}, {"type": ["string", "null"]}
    p = {"kind": texte, "operation_id": texte, "status": {"type": "string", "enum": ["observation", "declaration", "calculation", "deduction", "speculation", "unverified"]},
         "statement": texte, "source_spans": _liste(texte), "assumptions": _liste(texte), "result_refs": _liste(texte), "counterpoint": nul, "next_test": nul,
         "entree": nul, "artefact": nul, "suite_de": {"type": ["integer", "null"]}, "remplace": {"type": ["integer", "null"]}}
    s = {"schema_version": {"type": "string", "enum": [VERSION]}, "task_id": texte, "outcome": {"type": "string", "enum": ["completed", "partial", "blocked"]},
         "proposals": _liste({"type": "object", "properties": p, "required": list(p), "additionalProperties": False}), "unresolved": _liste(texte),
         "completed_operations": _liste(texte), "pending_operations": _liste(texte),
         "reconnaissance": {"anyOf": [{"type": "object", "properties": {"passages": _liste(texte)}, "required": ["passages"], "additionalProperties": False}, {"type": "null"}]}}
    return {"type": "object", "properties": s, "required": list(s), "additionalProperties": False}


def _champs(e: ValidationError) -> str:
    return " ; ".join(f"{'.'.join(map(str, x['loc']))} : {x['msg']}" for x in e.errors()[:8])


def lire_proposition(d: dict) -> PropositionAgent:
    try:
        return PropositionAgent.model_validate(d)
    except ValidationError as e:
        raise Invalide(f"Proposition hors schéma : {_champs(e)}") from None


def lire(brut: str | None, c: Contexte, operations: list[str], deja: list[dict] = (), *, correction: bool = False) -> SortieAgent:
    """JSON, schéma, appartenance à la tâche, cohérence interne. Une correction ne rend que des remplaçantes : sa liste n'est pas un bilan."""
    if not brut or not brut.strip():
        raise SortieInvalide("vide", "Aucune sortie.")
    try:
        d = json.loads(brut)
    except ValueError:
        raise SortieInvalide("illisible", "La sortie n'est pas un objet JSON complet.") from None
    try:
        s = SortieAgent.model_validate(c.reel(d))
    except ValidationError as e:
        raise SortieInvalide("hors_schema", f"Sortie hors schéma : {_champs(e)}") from None
    if s.task_id != c.contrat["task_id"]:
        raise SortieInvalide("autre_tache", "La sortie porte l'identifiant d'une autre tâche.")
    s.proposals = [PropositionAgent.model_validate(x) for x in deja] + s.proposals
    faites, attente = set(s.completed_operations), set(s.pending_operations)
    if hors := (faites | attente) - set(operations):
        raise SortieInvalide("operation_hors_tache", f"Opérations non demandées : {', '.join(sorted(hors))}.")
    if faites & attente:
        raise SortieInvalide("contradictoire", f"Opérations à la fois faites et en attente : {', '.join(sorted(faites & attente))}.")
    if correction:
        return s
    if sans := faites - {p.operation_id for p in s.proposals}:
        raise SortieInvalide("contradictoire", f"Opérations déclarées faites sans proposition : {', '.join(sorted(sans))}.")
    if s.outcome == "completed" and (attente or not s.proposals):
        raise SortieInvalide("contradictoire", "Sortie dite complète avec du travail en attente ou sans proposition.")
    if s.outcome == "blocked" and not s.unresolved:
        raise SortieInvalide("contradictoire", "Sortie bloquée sans motif.")
    return s


def _retablir(v, c: Contexte, cle: str | None = None):
    """Les citations exactes reprennent les mots du support, que la substitution avait remplacés par des codes."""
    if isinstance(v, str):
        return c.masques.retablir(v) if cle in _CITATIONS_EXACTES else v
    if isinstance(v, list):
        return [_retablir(x, c, cle) for x in v]
    return {k: _retablir(x, c, k) for k, x in v.items()} if isinstance(v, dict) else v


def fusionner(avant: SortieAgent, validees: list[Validee], neuve: SortieAgent) -> SortieAgent:
    """Garde les propositions déjà valides à leur rang et met les corrigées à la place des fautives. Le bilan de la tâche reste le premier."""
    ps = [v.proposition for v in validees]
    fautives = [i for i, v in enumerate(validees) if v.erreurs]
    neuves = list(neuve.proposals)
    if len(neuves) == len(ps) and not any(p.remplace for p in neuves):   # tout a été rendu de nouveau : seules les fautives sont reprises
        neuves = [p.model_copy(update={"remplace": i + 1}) for i, p in enumerate(neuves) if i in fautives]
    libres = list(fautives)
    for p in neuves:
        i = p.remplace - 1 if p.remplace else next((x for x in libres if ps[x].operation_id == p.operation_id), None)
        if i is None or i not in libres:
            continue   # une proposition valide ne se réécrit pas, et une correction n'en ajoute pas
        libres.remove(i)
        ps[i] = p.model_copy(update={"remplace": None})
    return avant.model_copy(update={"proposals": ps, "reconnaissance": avant.reconnaissance or neuve.reconnaissance, "unresolved": list(dict.fromkeys([*avant.unresolved, *neuve.unresolved]))[:100]})


def demande_de_correction(validees: list[Validee]) -> str:
    """Nomme les seules propositions fautives, avec ce qui ne va pas. Les autres sont acquises."""
    fautives = [(i, v) for i, v in enumerate(validees, 1) if v.erreurs]
    lignes = [f"Proposition {i} ({v.proposition.operation_id}) : {' '.join(v.erreurs)}" for i, v in fautives]
    return (f"{len(validees) - len(fautives)} proposition(s) valide(s) sont gardées, ne les renvoyez pas. Renvoyez seulement la version corrigée de {len(fautives)} proposition(s), "
            f"chacune avec « remplace » égal à son rang, par exemple \"remplace\": {fautives[0][0]}. « suite_de » garde les rangs de votre première réponse. "
            "Si les passages ne permettent pas de corriger, ne la renvoyez pas et dites pourquoi dans « unresolved ».\n" + "\n".join(lignes))


_PIECE = re.compile(r"(S\d+)@(\d+)")


def _pieces(v, revs: dict[str, int], erreurs: list[str]):
    """« S001@1 » seul désigne la pièce à la révision du lot, en valeur comme en clé. Une autre révision est refusée, sans deviner."""
    if isinstance(v, str):
        if not (m := _PIECE.fullmatch(v.strip())):
            return v
        if m[1] in revs and revs[m[1]] != int(m[2]):
            erreurs.append(f"{v} : cette tâche porte sur la révision {revs[m[1]]} de {m[1]}. Écrivez {m[1]}.")
        return m[1]
    if isinstance(v, list):
        return [_pieces(x, revs, erreurs) for x in v]
    return {_pieces(k, revs, erreurs): _pieces(x, revs, erreurs) for k, x in v.items()} if isinstance(v, dict) else v


def _pour_conclure(sortie: SortieAgent, c: Contexte) -> set[str]:
    """La synthèse vérifie la couverture de l'affaire : le tableau et les scénarios de l'étude doivent être là, même si l'agent ne les nomme pas."""
    if not any(p.operation_id.startswith("M51.") for p in sortie.proposals):
        return set()
    return {x for x in c.fragments if x[:3] in ("X07", "M37") and provisoire.est_provisoire(x)}


def valider(ctx: Ctx, c: Contexte, operations: list[str], sortie: SortieAgent, calculs: dict[str, dict]) -> list[Validee]:
    """Contrôle chaque proposition puis l'essaie à blanc, avec celles dont elle est la suite. À appeler dans une transaction qui sera annulée."""
    depot.verrouiller(ctx.db, ctx.case)
    if codes := provisoire.codes_dans([[p.entree, p.artefact or "", p.result_refs] for p in sortie.proposals]) & set(c.fragments) | _pour_conclure(sortie, c):
        provisoire.monter(ctx, codes)   # présents le temps de l'essai
    res: list[Validee] = []
    revs = {x.source: int(x.ref.split("@")[1].split(":")[0]) for x in (*c.passages, *c.images)}
    for p in sortie.proposals:
        v = Validee(p)
        res.append(v)
        if p.operation_id not in operations or p.operation_id[0] == "M" and p.operation_id.split(".")[0] not in c.role.modules:
            v.erreurs.append(f"{p.operation_id} n'est pas demandée à cette tâche ou n'est pas permise au rôle {c.role.id}.")
            continue
        if p.operation_id not in cadre.OPERATIONS:
            v.erreurs.append(f"{p.operation_id} n'est pas encore disponible dans cette installation.")
            continue
        if not proposable(p.operation_id):
            v.erreurs.append(f"{p.operation_id} est une décision humaine, elle ne se propose pas.")
            continue
        if p.entree is None:
            v.erreurs.append("Entrée de l'opération absente.")
            continue
        p.entree = _pieces(p.entree, revs, v.erreurs)
        v.erreurs += besoins.phrases(p.operation_id, p.entree)
        try:
            p.source_spans = list(dict.fromkeys(verifier_citation(ctx, c, r) for r in p.source_spans))
            if any("#" in r for r in p.source_spans):
                p.kind = LECTURE_IMAGE
            for r in citations_de(p.entree):
                verifier_citation(ctx, c, r)
            # Même réponse que l'élément existe ou non : une proposition ne sert pas à sonder le dossier.
            if hors := [x for x in dict.fromkeys([*objets_de(p.entree), *([p.artefact] if p.artefact else [])]) if x not in c.fragments and x not in calculs]:
                if coupes := [x for x in hors if x in c.absents]:   # la personne a le droit de les voir : seule la place a manqué
                    v.erreurs.append(f"Élément laissé de côté faute de place, voir le contrat : {', '.join(coupes[:5])}. Passez-vous-en, ou laissez l'opération en attente.")
                if hors := [x for x in hors if x not in c.absents]:
                    v.erreurs.append(f"Élément absent du lot : {', '.join(hors[:5])}.")
        except ErreurMetier as e:
            v.erreurs.append(erreur_lisible(e))
        for r in p.result_refs:
            if r not in calculs and not _calcul_existe(ctx, r):
                v.erreurs.append(f"Référence de calcul inconnue : {r}.")
        if p.status == "calculation" and not p.result_refs and not re.match(r"M(17|18|19|20|23)\.", p.operation_id):
            v.erreurs.append("Un calcul doit citer son résultat enregistré.")
        if p.suite_de is not None and p.artefact:
            v.erreurs.append("Une proposition continue une fiche existante ou une autre proposition, pas les deux.")
        if not v.erreurs:
            p.entree = _retablir(p.entree, c)
    for rang, v in enumerate(res, 1):
        if v.proposition.suite_de is not None and _avant(res, rang) is None:
            v.erreurs.append("« suite_de » doit viser une proposition précédente du même module, pour une opération antérieure.")
    # Une fiche se remplit dans l'ordre de ses opérations, quel que soit l'ordre où l'agent les a écrites.
    for rang in sorted((i for i, v in enumerate(res, 1) if not v.erreurs), key=lambda i: (_numero(res[i - 1].proposition), i)):
        _essayer(ctx, res, rang, res[rang - 1])
    return res


def _calcul_existe(ctx: Ctx, code: str) -> bool:
    try:
        return depot.objet(ctx, code).objet.categorie == "CALC"
    except ErreurMetier:
        return False


def _numero(p: PropositionAgent) -> int:
    return int(p.operation_id.split(".")[1])


def _avant(res: list[Validee], rang: int) -> int | None:
    """Rang désigné par « suite_de », s'il existe : même module, opération antérieure. Une chaîne ne peut donc pas boucler."""
    p = res[rang - 1].proposition
    if p.suite_de is None or p.suite_de > len(res):
        return None
    q = res[p.suite_de - 1].proposition
    return p.suite_de if q.operation_id[:3] == p.operation_id[:3] and _numero(q) < _numero(p) else None


def _racine(res: list[Validee], rang: int) -> int:
    while (s := _avant(res, rang)) is not None:
        rang = s
    return rang


def _chaine(res: list[Validee], rang: int) -> list[int]:
    """Rangs à rejouer avant celui-ci : les propositions valides de la même fiche, dans l'ordre des opérations, une par opération.

    L'agent désigne souvent la première pour toutes : .2 et .3 disent « suite de .1 », alors que .3 lit aussi .2."""
    numero = lambda r: _numero(res[r - 1].proposition)  # noqa: E731
    p, racine = res[rang - 1].proposition, _racine(res, rang)
    lignee, r = [], _avant(res, rang)
    while r is not None:
        lignee.append(r)
        r = _avant(res, r)
    meme = lambda r: _racine(res, r) == racine or (p.artefact and res[r - 1].proposition.artefact == p.artefact)  # noqa: E731
    par_op: dict[int, int] = {numero(r): r for r in reversed(lignee) if not res[r - 1].erreurs}
    for r in range(1, len(res) + 1):
        if r != rang and not res[r - 1].erreurs and res[r - 1].essayee and numero(r) < numero(rang) and meme(r):
            par_op.setdefault(numero(r), r)
    return [par_op[k] for k in sorted(par_op)]


def _essayer(ctx: Ctx, res: list[Validee], rang: int, v: Validee) -> None:
    """Rejoue à blanc les propositions dont celle-ci est la suite, puis celle-ci. Tout est annulé."""
    v.essayee = True
    avant, racine = _chaine(res, rang), _racine(res, rang)
    if racine != rang and res[racine - 1].erreurs:
        v.erreurs.append(f"Dépend de la proposition {racine}, invalide.")
        return
    fiche = res[avant[0] - 1].proposition.artefact if avant else v.proposition.artefact
    point = ctx.db.begin_nested()
    try:
        if fiche:
            v.fiche_rev = cadre.lire(ctx, fiche).vue.objet.rev
        for r in avant:
            q = res[r - 1].proposition
            fiche = cadre.executer(ctx, q.operation_id, q.entree, artefact=fiche)["code"]
        essai = cadre.verifier_entree(ctx, v.proposition.operation_id, v.proposition.entree, artefact=fiche)
        if not essai["valide"]:
            champs = essai["details"].get("champs") or []
            v.erreurs.append(essai["message"] + "".join(f" {x['champ']} : {x['message']}." for x in champs[:6]))
            if casse := [i for i, x in enumerate(res, 1) if x.erreurs and x is not v and _racine(res, i) == racine and x.proposition.operation_id < v.proposition.operation_id]:
                v.erreurs[-1] += f" La proposition {casse[0]} ({res[casse[0] - 1].proposition.operation_id}), dont elle peut dépendre, est refusée."
        elif avant and v.proposition.artefact is None:
            v.proposition.suite_de = avant[-1]   # la vraie précédente : c'est elle qu'il faudra décider d'abord
    except ErreurMetier as e:
        v.erreurs.append(erreur_lisible(e))
    finally:
        if point.is_active:
            point.rollback()
        ctx.db.refresh(ctx.case)
