"""M37 • Construire des branches concurrentes. Les relations se déduisent des conditions, jamais d'une note."""
from __future__ import annotations

from itertools import combinations
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.x07_couverture import Sujet


class Cadre(Entree):
    question: str = Field(min_length=5, title="Question")
    proposition: str = Field(min_length=3, title="Proposition à tester")
    contraire: str = Field(min_length=3, title="Contraire, au même niveau de précision")
    objet: str = Field(min_length=1, title="Objet")
    lieu: str = Field(min_length=1, title="Lieu")
    periode: str = Field(min_length=1, title="Période")
    sujet: Sujet | None = Field(None, title="Sujet de la couverture", description="Celui du tableau X07.1 auquel ces scénarios répondent")


@operation("M37.1", Cadre)
def cadre_(op: Op, e: Cadre) -> Sortie:
    if e.proposition.casefold() == e.contraire.casefold():
        raise Invalide("La proposition et son contraire sont identiques.")
    return Sortie(e.model_dump(), titre=f"Branches : {e.question}"[:200])


class Dimension(Entree):
    nom: str = Field(pattern=r"^[a-z0-9_]{2,30}$", title="Dimension", description="Par exemple : passage, modalite")
    valeurs: list[str] = Field(min_length=2, title="Valeurs qui s'excluent")
    change_prediction: str = Field(min_length=3, title="Prédiction qu'elle change")


class Dimensions(Entree):
    dimensions: list[Dimension] = Field(min_length=1, title="Dimensions utiles")


@operation("M37.2", Dimensions)
def dimensions(op: Op, e: Dimensions) -> Sortie:
    op.section(1)
    if len({d.nom for d in e.dimensions}) != len(e.dimensions) or any(len(set(d.valeurs)) != len(d.valeurs) for d in e.dimensions):
        raise Invalide("Dimensions ou valeurs en double.")
    return Sortie({"dimensions": [d.model_dump() for d in e.dimensions]})


class Branche(Entree):
    nom: str = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Nom court")
    proposition: str = Field(min_length=3, title="Proposition")
    conditions: dict[str, list[str]] = Field(title="Conditions", description="Valeurs admises par dimension ; une dimension absente reste ouverte")


class Combiner(Entree):
    branches: list[Branche] = Field(min_length=2, title="Branches")


def relation(a: dict[str, list[str]], b: dict[str, list[str]], dims: dict[str, list[str]]) -> str:
    """Compare deux ensembles de conditions : identique, incluse, contient, incompatible ou recouvrement."""
    ea = {d: set(a.get(d, v)) for d, v in dims.items()}
    eb = {d: set(b.get(d, v)) for d, v in dims.items()}
    if any(not ea[d] & eb[d] for d in dims):
        return "incompatible"
    ab, ba = all(ea[d] <= eb[d] for d in dims), all(eb[d] <= ea[d] for d in dims)
    return "identique" if ab and ba else "incluse" if ab else "contient" if ba else "recouvrement"


@operation("M37.3", Combiner)
def combiner(op: Op, e: Combiner) -> Sortie:
    dims = {d["nom"]: d["valeurs"] for d in op.section(2)["dimensions"]}
    if len({b.nom for b in e.branches}) != len(e.branches):
        raise Invalide("Deux branches portent le même nom.")
    for b in e.branches:
        for d, vs in b.conditions.items():
            if d not in dims or not vs or set(vs) - set(dims[d]):
                raise Invalide(f"Branche « {b.nom} » : condition inconnue sur « {d} ».", branche=b.nom)
    rel = []
    for a, b in combinations(e.branches, 2):
        r = relation(a.conditions, b.conditions, dims)
        if r == "identique":
            raise Invalide(f"« {a.nom} » et « {b.nom} » ne se distinguent sur aucune dimension. Ajoutez un critère ou fusionnez-les.")
        rel.append({"a": a.nom, "b": b.nom, "relation": r})
    return Sortie({"branches": [b.model_dump() for b in e.branches], "relations": rel})


class Ordinaire(Entree):
    branche: str = Field(title="Branche")
    genre: Literal["explication_ordinaire", "erreur_de_source", "autre_cause"] = Field(title="Genre")
    motif: str = Field(min_length=3, title="Pourquoi elle est pertinente")


class Residu(Entree):
    incluses: list[Ordinaire] = Field(default=[], title="Explications ordinaires, erreurs de source, autres causes")
    motif_absence: str | None = Field(None, title="Si aucune n'est pertinente, pourquoi")
    possibilites_restantes: list[str] = Field(min_length=1, title="Possibilités non couvertes", description="Nommées, sans servir d'explication")


@operation("M37.4", Residu)
def residu(op: Op, e: Residu) -> Sortie:
    s3 = op.section(3)
    noms = {b["nom"] for b in s3["branches"]}
    if not e.incluses and not e.motif_absence:
        raise EnAttente("Indiquez une explication ordinaire, une erreur de source ou une autre cause, ou pourquoi aucune n'est pertinente.")
    for o in e.incluses:
        if o.branche not in noms:
            raise Invalide(f"Branche inconnue : {o.branche}.")
    dims = {d["nom"]: d["valeurs"] for d in op.section(2)["dimensions"]}
    non_couvertes = []
    for d, vs in dims.items():
        vues_ = {v for b in s3["branches"] for v in b["conditions"].get(d, vs)}
        non_couvertes += [f"{d} = {v}" for v in vs if v not in vues_]
    return Sortie({**e.model_dump(), "valeurs_sans_branche": non_couvertes},
                  alertes=[f"Aucune branche n'envisage {x}." for x in non_couvertes])


class Fiche(Entree):
    branche: str = Field(title="Branche")
    prerequis: list[str] = Field(default=[], title="Conditions nécessaires")
    auxiliaires: list[str] = Field(default=[], title="Hypothèses auxiliaires")
    argument: str = Field(min_length=3, title="Meilleur argument")
    appuis: list[str] = Field(default=[], title="Éléments cités", json_schema_extra={"widget": "ref:A"})
    objection: str = Field(min_length=3, title="Principale objection")
    observation_attendue: str | None = Field(None, title="Observation attendue")
    refutation: str = Field(min_length=3, title="Constat qui obligerait à la réviser")


class Fiches(Entree):
    fiches: list[Fiche] = Field(min_length=1, title="Fiches des branches")


@operation("M37.5", Fiches, rejouable=False)
def fiches(op: Op, e: Fiches) -> Sortie:
    s1, s3 = op.section(1), op.section(3)
    s4 = op.art.sortie(4) or {"incluses": []}
    br = {b["nom"]: b for b in s3["branches"]}
    fs = {f.branche: f for f in e.fiches}
    if inc := set(fs) - set(br):
        raise Invalide(f"Branche inconnue : {sorted(inc)[0]}.")
    if man := [n for n in br if n not in fs]:
        raise EnAttente(f"Chaque branche doit avoir argument, objection et réfutation. Manquent : {', '.join(man)}.")
    anciens = {b["nom"]: b["code"] for b in (op.art.sortie(5) or {}).get("branches", [])}
    ordinaires = {o["branche"] for o in s4["incluses"]}
    codes = {}

    def donnees(n: str, relations: list[dict]) -> dict:
        f = fs[n]
        return {"question": s1["question"], "proposition": br[n]["proposition"], "prerequis": f.prerequis + f.auxiliaires, "objection": f.objection,
                "observation_attendue": f.observation_attendue, "refutation": f.refutation, "explication_ordinaire": n in ordinaires, "relations": relations}

    for n in br:
        for a in fs[n].appuis:
            op.objet(a)
        codes[n] = anciens.get(n) or op.creer("H", donnees(n, []), titre=br[n]["proposition"][:200], etat="ouverte", deps=fs[n].appuis).code
    inverse = {"incluse": "contient", "contient": "incluse"}
    rel: dict[str, list] = {n: [] for n in br}
    for r in s3["relations"]:
        rel[r["a"]].append({"avec": codes[r["b"]], "relation": r["relation"]})
        rel[r["b"]].append({"avec": codes[r["a"]], "relation": inverse.get(r["relation"], r["relation"])})
    for n in br:
        op.reviser(codes[n], donnees(n, rel[n]), titre=br[n]["proposition"][:200], deps=fs[n].appuis, motif="M37.5 : relations entre branches")
    return Sortie({"branches": [{"nom": n, "code": codes[n], "proposition": br[n]["proposition"], "relations": rel[n], "argument": fs[n].argument,
                                 "appuis": fs[n].appuis, "objection": fs[n].objection, "refutation": fs[n].refutation} for n in br]})


@vues("M37")
def _vues(art: Artefact) -> list[dict]:
    s3, s5, res = art.sortie(3), art.sortie(5), []
    if s1 := art.sortie(1):
        res.append({"type": "texte", "titre": "Question commune", "paragraphes": [s1["question"], f"Proposition : {s1['proposition']}", f"Contraire : {s1['contraire']}",
                                                                                  f"Objet : {s1['objet']}. Lieu : {s1['lieu']}. Période : {s1['periode']}."]})
    if s3:
        codes = {b["nom"]: b["code"] for b in (s5 or {}).get("branches", [])}
        res.append({"type": "graphe", "titre": "Relations entre branches",
                    "noeuds": [{"id": b["nom"], "libelle": b["proposition"], "type": "hypothese", **({"ref": codes[b["nom"]]} if b["nom"] in codes else {})} for b in s3["branches"]],
                    "aretes": [{"de": r["b"], "vers": r["a"], "libelle": "incluse dans", "type": "inclusion"} if r["relation"] == "contient" else
                               {"de": r["a"], "vers": r["b"], "libelle": "incluse dans" if r["relation"] == "incluse" else r["relation"],
                                "type": "inclusion" if r["relation"] == "incluse" else r["relation"]} for r in s3["relations"]]})
    if s5:
        res.append({"type": "tableau", "titre": "Branches", "colonnes": ["Hypothèse", "Proposition", "Meilleur argument", "Objection", "Ferait réviser"],
                    "lignes": [[{"ref": b["code"]}, b["proposition"], b["argument"], b["objection"], b["refutation"]] for b in s5["branches"]]})
    if s4 := art.sortie(4):
        res.append({"type": "liste", "titre": "Possibilités non couvertes", "elements": s4["possibilites_restantes"] + s4["valeurs_sans_branche"]})
    return res
