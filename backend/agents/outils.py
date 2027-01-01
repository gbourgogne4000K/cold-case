"""Outils d'un agent : arguments bornés, réponses filtrées par le serveur, journal de chaque appel.

Aucun outil n'envoie, ne change un droit ni n'efface : ces capacités n'existent pas ici.
"""
from __future__ import annotations

import difflib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.analysis import geometrie, textes, trajets
from backend.documents.recherche import sans_accent
from backend.domain.contexte import Ctx
from backend.domain.erreurs import ErreurMetier, Interdit, Introuvable, Invalide
from backend.storage import depot

from .contexte import Contexte, derives_masques, erreur_lisible, metadonnees

TAILLE_REPONSE = 20_000


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


@dataclass
class Atelier:
    """État d'une tentative : contexte, calculs faits, propositions déposées, appels consignés."""
    contexte: Contexte
    permis: tuple[str, ...]
    appels_max: int = 20
    calculs: dict[str, dict] = field(default_factory=dict)
    propositions: list[dict] = field(default_factory=list)
    journal: list[dict] = field(default_factory=list)

    def appeler(self, ctx: Ctx, nom: str, arguments: dict) -> dict:
        """Un refus est rendu à l'agent sous forme d'erreur. Il ne révèle pas si l'élément demandé existe hors du lot."""
        try:
            if nom not in OUTILS or nom not in self.permis:
                raise Interdit("Outil non accordé à cette tâche.")
            if len(self.journal) >= self.appels_max:
                raise Interdit("Nombre d'appels d'outils épuisé.")
            o = OUTILS[nom]
            try:
                a = o.arguments.model_validate(self.contexte.reel(arguments))
            except ValidationError as e:
                raise Invalide("Arguments invalides : " + " ; ".join(f"{'.'.join(map(str, x['loc']))} {x['msg']}" for x in e.errors()[:5])) from None
            r = {"ok": True, "resultat": o.fonction(ctx, self, a)}
            if len(json.dumps(r, ensure_ascii=False, default=str)) > TAILLE_REPONSE:
                raise Invalide("Réponse trop longue : précisez la demande.")
        except ErreurMetier as e:
            r = {"ok": False, "erreur": erreur_lisible(e)}
        except ValueError as e:   # refus d'un moteur de calcul
            r = {"ok": False, "erreur": str(e)}
        self.journal.append({"outil": nom, "ok": r["ok"]})
        return self._montrer(r)

    def _montrer(self, r: Any) -> Any:
        """Dernier passage avant l'agent : identités substituées, codes remplacés par leurs alias."""
        r = self.contexte.masques.donnees(json.loads(json.dumps(r, ensure_ascii=False, default=str)))
        return _remplacer(r, {v: k for k, v in self.contexte.alias.items()}) if self.contexte.alias else r

    def calculer(self, moteur: str, version: str, parametres: dict, resultat: dict) -> dict:
        code = f"calcul-{len(self.calculs) + 1}"
        self.calculs[code] = {"moteur": moteur, "version": version, "parametres": parametres, "resultat": resultat}
        return {"result_ref": code, **resultat}


def _remplacer(v, table: dict[str, str]):
    if isinstance(v, str):
        return re.sub(r"(?<!\w)S\d+(?=@\d+:|$)", lambda m: table.get(m[0], m[0]), v)
    if isinstance(v, list):
        return [_remplacer(x, table) for x in v]
    return {k: _remplacer(x, table) for k, x in v.items()} if isinstance(v, dict) else v


@dataclass(frozen=True)
class Outil:
    nom: str
    description: str
    arguments: type[Arguments]
    fonction: Callable[[Ctx, Atelier, Any], Any]

    def decrire(self) -> dict:
        return {"nom": self.nom, "description": self.description, "schema": self.arguments.model_json_schema()}


OUTILS: dict[str, Outil] = {}


def outil(nom: str, description: str, arguments: type[Arguments]):
    def deco(f):
        OUTILS[nom] = Outil(nom, description, arguments, f)
        return f
    return deco


class Repere(Arguments):
    ref: str = Field(max_length=120, description="Repère reçu, par exemple S001@1:L02")
    voisins: int = Field(0, ge=0, le=3)


@outil("lire_passage", "Relit un passage du lot, avec ses voisins s'ils sont dans le lot.", Repere)
def lire_passage(ctx, at, a):
    ps = at.contexte.passages
    i = next((i for i, p in enumerate(ps) if p.ref == a.ref.split("[")[0]), None)
    if i is None:
        raise Introuvable("Passage absent du lot.")
    return [{"ref": p.ref, "texte": p.texte} for p in ps[max(0, i - a.voisins):i + a.voisins + 1] if p.source == ps[i].source]


class Recherche(Arguments):
    texte: str = Field(min_length=1, max_length=200)
    limite: int = Field(10, ge=1, le=20)


@outil("chercher", "Cherche tous les mots donnés dans les seuls passages du lot, sans tenir compte des accents.", Recherche)
def chercher(ctx, at, a):
    mots = re.findall(r"\w+", sans_accent(a.texte))
    if not mots:
        raise Invalide("Saisissez au moins un mot.")
    trouves = [p for p in at.contexte.passages if all(re.search(rf"(?<!\w){re.escape(m)}(?!\w)", sans_accent(p.texte)) for m in mots)]
    return {"total": len(trouves), "passages_cherches": len(at.contexte.passages), "resultats": [{"ref": p.ref, "texte": p.texte[:600]} for p in trouves[:a.limite]]}


class Piece(Arguments):
    source: str = Field(max_length=20)


def _piece(ctx: Ctx, at: Atelier, code: str):
    if code not in {p.source for p in (*at.contexte.passages, *at.contexte.images)}:
        raise Introuvable("Pièce absente du lot.")
    return depot.source(ctx, code)


@outil("metadonnees", "Provenance déclarée d'une pièce du lot : support, producteur, date, cote.", Piece)
def _metadonnees(ctx, at, a):
    return metadonnees(_piece(ctx, at, a.source))


class DeuxPieces(Arguments):
    a: str = Field(max_length=20)
    b: str = Field(max_length=20)


@outil("comparer_versions", "Différences ligne à ligne entre deux pièces du lot.", DeuxPieces)
def comparer_versions(ctx, at, a):
    for c in (a.a, a.b):
        _piece(ctx, at, c)
    xs, ys = ([p for p in at.contexte.passages if p.source == c] for c in (a.a, a.b))
    res = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [p.texte for p in xs], [p.texte for p in ys], autojunk=False).get_opcodes():
        if tag != "equal":
            res.append({"type": {"replace": "modifie", "delete": "retire", "insert": "ajoute"}[tag],
                        "avant": [{"ref": p.ref, "texte": p.texte[:400]} for p in xs[i1:i2]], "apres": [{"ref": p.ref, "texte": p.texte[:400]} for p in ys[j1:j2]]})
    return {"identiques": not res, "differences": res[:40], "total": len(res)}


class Code(Arguments):
    code: str = Field(pattern=r"^[A-Z]+\d+(-\d+)?$", max_length=30)


def _element(ctx: Ctx, at: Atelier, code: str):
    if code not in at.contexte.fragments:
        raise Introuvable("Élément absent du lot.")
    if code in derives_masques(ctx, at.contexte.masques):
        raise Invalide("Cet élément vient d'un passage masqué : son contenu n'est pas fourni.")
    return depot.objet(ctx, code)


@outil("origine_assertion", "Passage d'origine, locuteur et famille d'une assertion A accessible.", Code)
def origine_assertion(ctx, at, a):
    v = _element(ctx, at, a.code)
    if v.objet.categorie != "A":
        raise Invalide("Ce code ne désigne pas une assertion.")
    d = v.donnees
    return {"code": v.code, **{k: d[k] for k in ("enonce", "citation", "extrait", "nature", "locuteur", "famille", "question_adjacente", "reserve")}}


Nombre = int | str | None


class Bornes(Arguments):
    min: Nombre = Field(None, description="Secondes, entier ou « 91/2 ». Vide : borne inconnue")
    max: Nombre = Field(None, description="Pour une durée, « libre » signifie sans plafond")
    min_inclus: bool = True
    max_inclus: bool = True


class Trajet(Arguments):
    depart: Bornes
    duree: Bornes
    arrivee: Bornes


@outil("resoudre_temps", "Calcule si départ, durée et arrivée sont compatibles, et le déficit sinon. Rend un « result_ref » à citer.", Trajet)
def resoudre_temps(ctx, at, a):
    d = a.model_dump()
    return at.calculer("trajet", trajets.VERSION, d, trajets.fenetre(d))


class Variations(Trajet):
    levier: Literal["depart.min", "depart.max", "duree.min", "duree.max", "arrivee.min", "arrivee.max", "arrivee", "depart"]
    valeurs: list[int | str] = Field(min_length=1, max_length=50)


@outil("comparer_scenarios", "Rejoue un même trajet pour plusieurs décalages d'une borne, ou des deux bornes d'un même repère.", Variations)
def comparer_scenarios(ctx, at, a):
    d = {k: getattr(a, k).model_dump() for k in ("depart", "duree", "arrivee")}
    leviers = {a.levier: 1} if "." in a.levier else {f"{a.levier}.min": 1, f"{a.levier}.max": 1}
    return at.calculer("trajet_sensibilite", trajets.VERSION, {**d, "leviers": leviers, "valeurs": a.valeurs}, {"variantes": trajets.sensibilite(d, leviers, a.valeurs)})


Point3 = tuple[int | str, int | str, int | str]


class Boite(Arguments):
    nom: str = Field(max_length=80)
    min: Point3
    max: Point3


class Visee(Arguments):
    oeil: Point3
    cible: Point3
    volumes: list[Boite] = Field(max_length=100)


@outil("tester_geometrie", "Teste si une ligne de vue est dégagée, rasante ou bloquée par des volumes. Ne dit rien de la perception.", Visee)
def tester_geometrie(ctx, at, a):
    d = a.model_dump()
    return at.calculer("visee", geometrie.VERSION, d, geometrie.visee(d["oeil"], d["cible"], d["volumes"]))


class Comptage(Arguments):
    suite: str = Field(min_length=1, max_length=200)
    regles: list[Literal["minuscules", "accents", "ligatures", "traits"]] = ["minuscules"]


@outil("compter_mots", "Compte une suite de mots dans chaque pièce du lot, avec son dénominateur.", Comptage)
def compter_mots(ctx, at, a):
    par: dict[str, list[str]] = {}
    for p in at.contexte.passages:
        par.setdefault(p.source, []).append(p.texte)
    r = textes.rechercher([{"code": k, "texte": "\n".join(v)} for k, v in par.items()], a.suite, a.regles, contexte=0)
    r["par_texte"] = [{"code": x["code"], "exact": x["exact"]["occurrences"], "normalise": x["normalise"]["occurrences"], "fenetres": x["normalise"]["fenetres"]} for x in r["par_texte"]]
    return at.calculer("comptage", textes.VERSION, {"suite": a.suite, "regles": a.regles, "pieces": sorted(par)}, r)


@outil("dependances", "Ce dont dépend un élément accessible du registre.", Code)
def dependances(ctx, at, a):
    _element(ctx, at, a.code)
    fournis = {p.ref for p in at.contexte.passages}
    return [{k: v for k, v in d.items() if k != "texte"} for d in depot.dependances(ctx, a.code)
            if (d["ref"].split("[")[0] in fournis if ":" in d["ref"] else d["ref"] in at.contexte.fragments or d.get("source") in {p.source for p in at.contexte.passages})]


class Proposer(Arguments):
    proposition: dict = Field(description="Une proposition, sous la forme prévue par le schéma de sortie")


@outil("proposer", "Dépose une proposition pour relecture humaine. Elle ne change pas le dossier.", Proposer)
def proposer(ctx, at, a):
    from .contrat import lire_proposition
    if len(at.propositions) >= 50:
        raise Invalide("Trop de propositions pour une tâche.")
    at.propositions.append(lire_proposition(a.proposition).model_dump())
    return {"rang": len(at.propositions), "etat": "à valider puis à examiner"}


def decrire(permis) -> list[dict]:
    return [OUTILS[n].decrire() for n in permis if n in OUTILS]
