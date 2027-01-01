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

from .contexte import Contexte, citations_de, erreur_lisible, objets_de, verifier_citation
from .roles import proposable

VERSION = "1.0"
_CITATIONS_EXACTES = frozenset({"texte", "fragment", "expression", "mots", "extrait"})   # champs comparés mot à mot au support


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PropositionAgent(_Strict):
    kind: str = Field("proposition", max_length=60)
    operation_id: str = Field(pattern=r"^M\d\d\.\d$")
    status: Literal["observation", "declaration", "calculation", "deduction", "speculation", "unverified"]
    statement: str = Field(min_length=3, max_length=4000)
    source_spans: list[str] = Field(max_length=60)
    assumptions: list[str] = Field([], max_length=30)
    result_refs: list[str] = Field([], max_length=30)
    counterpoint: str | None = Field(None, max_length=2000)
    next_test: str | None = Field(None, max_length=2000)
    entree: dict | None = Field(None, description="Entrée typée de l'opération, objet ou chaîne JSON")
    artefact: str | None = Field(None, pattern=r"^M\d\d-\d+$", description="Fiche existante à continuer")
    suite_de: int | None = Field(None, ge=1, description="Rang de la proposition dont celle-ci continue la fiche")

    @field_validator("entree", mode="before")
    @classmethod
    def _chaine(cls, v):
        if isinstance(v, str):
            try:
                v = json.loads(v)
            except ValueError:
                raise ValueError("« entree » n'est pas un objet JSON") from None
        return v


class SortieAgent(_Strict):
    schema_version: Literal["1.0"]
    task_id: str
    outcome: Literal["completed", "partial", "blocked"]
    proposals: list[PropositionAgent] = Field([], max_length=200)
    unresolved: list[str] = Field([], max_length=100)
    completed_operations: list[str] = Field([], max_length=30)
    pending_operations: list[str] = Field([], max_length=30)
    simulation: bool = False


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


def _liste(t: dict | list[dict]) -> dict:
    return {"type": "array", "items": t}


def schema_sortie() -> dict:
    """Schéma remis aux fournisseurs : sous-ensemble commun de JSON Schema, tous les champs présents, aucun champ libre.

    « entree » y est une chaîne JSON : les 260 entrées ont des formes trop diverses pour une contrainte unique. Le serveur les valide ensuite.
    """
    texte, nul = {"type": "string"}, {"type": ["string", "null"]}
    p = {"kind": texte, "operation_id": texte, "status": {"type": "string", "enum": ["observation", "declaration", "calculation", "deduction", "speculation", "unverified"]},
         "statement": texte, "source_spans": _liste(texte), "assumptions": _liste(texte), "result_refs": _liste(texte), "counterpoint": nul, "next_test": nul,
         "entree": nul, "artefact": nul, "suite_de": {"type": ["integer", "null"]}}
    s = {"schema_version": {"type": "string", "enum": [VERSION]}, "task_id": texte, "outcome": {"type": "string", "enum": ["completed", "partial", "blocked"]},
         "proposals": _liste({"type": "object", "properties": p, "required": list(p), "additionalProperties": False}), "unresolved": _liste(texte),
         "completed_operations": _liste(texte), "pending_operations": _liste(texte)}
    return {"type": "object", "properties": s, "required": list(s), "additionalProperties": False}


def _champs(e: ValidationError) -> str:
    return " ; ".join(f"{'.'.join(map(str, x['loc']))} : {x['msg']}" for x in e.errors()[:8])


def lire_proposition(d: dict) -> PropositionAgent:
    try:
        return PropositionAgent.model_validate(d)
    except ValidationError as e:
        raise Invalide(f"Proposition hors schéma : {_champs(e)}") from None


def lire(brut: str | None, c: Contexte, operations: list[str], deja: list[dict] = ()) -> SortieAgent:
    """JSON, schéma, appartenance à la tâche, cohérence interne."""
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


def valider(ctx: Ctx, c: Contexte, operations: list[str], sortie: SortieAgent, calculs: dict[str, dict]) -> list[Validee]:
    """Contrôle chaque proposition puis l'essaie à blanc, avec celles dont elle est la suite. À appeler dans une transaction qui sera annulée."""
    depot.verrouiller(ctx.db, ctx.case)
    res: list[Validee] = []
    for rang, p in enumerate(sortie.proposals, 1):
        v = Validee(p)
        res.append(v)
        if p.operation_id not in operations or p.operation_id.split(".")[0] not in c.role.modules:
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
        try:
            p.source_spans = list(dict.fromkeys(verifier_citation(ctx, c, r) for r in p.source_spans))
            for r in citations_de(p.entree):
                verifier_citation(ctx, c, r)
            # Même réponse que l'élément existe ou non : une proposition ne sert pas à sonder le dossier.
            if hors := [x for x in dict.fromkeys([*objets_de(p.entree), *([p.artefact] if p.artefact else [])]) if x not in c.fragments and x not in calculs]:
                v.erreurs.append(f"Élément absent du lot : {', '.join(hors[:5])}.")
        except ErreurMetier as e:
            v.erreurs.append(erreur_lisible(e))
        for r in p.result_refs:
            if r not in calculs and not _calcul_existe(ctx, r):
                v.erreurs.append(f"Référence de calcul inconnue : {r}.")
        if p.status == "calculation" and not p.result_refs and not re.match(r"M(17|18|19|20|23)\.", p.operation_id):
            v.erreurs.append("Un calcul doit citer son résultat enregistré.")
        if p.suite_de is not None and (p.suite_de >= rang or res[p.suite_de - 1].proposition.operation_id.split(".")[0] != p.operation_id.split(".")[0]):
            v.erreurs.append("« suite_de » doit viser une proposition précédente du même module.")
        if p.suite_de is not None and p.artefact:
            v.erreurs.append("Une proposition continue une fiche existante ou une autre proposition, pas les deux.")
        if v.erreurs:
            continue
        p.entree = _retablir(p.entree, c)
        _essayer(ctx, res, rang, v)
    return res


def _calcul_existe(ctx: Ctx, code: str) -> bool:
    try:
        return depot.objet(ctx, code).objet.categorie == "CALC"
    except ErreurMetier:
        return False


def _chaine(res: list[Validee], rang: int) -> list[int]:
    rangs = [rang]
    while (s := res[rangs[0] - 1].proposition.suite_de) is not None:
        rangs.insert(0, s)
    return rangs


def _essayer(ctx: Ctx, res: list[Validee], rang: int, v: Validee) -> None:
    """Rejoue à blanc les propositions dont celle-ci est la suite, puis celle-ci. Tout est annulé."""
    *avant, _ = _chaine(res, rang)
    if casse := [r for r in avant if res[r - 1].erreurs]:
        v.erreurs.append(f"Dépend de la proposition {casse[0]}, invalide.")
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
    except ErreurMetier as e:
        v.erreurs.append(erreur_lisible(e))
    finally:
        if point.is_active:
            point.rollback()
        ctx.db.refresh(ctx.case)
