"""M30 • Refaire l'histoire matérielle d'un écrit : étapes, rôles et disponibilité de l'information, testés branche par branche."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile, avant, bornes

C = {"widget": "citation"}
ETAPES = ("conception", "redaction", "correction", "copie", "transmission", "depot", "decouverte")
Etape = Literal["conception", "redaction", "correction", "copie", "transmission", "depot", "decouverte"]


class Operation_(Entree):
    etape: Etape = Field(title="Étape")
    au_plus_tot: DateCivile | None = Field(None, title="Au plus tôt")
    au_plus_tard: DateCivile | None = Field(None, title="Au plus tard")
    role: str = Field(default="inconnu", title="Par", description="Rôle ou code ; « inconnu » par défaut")
    citation: str | None = Field(None, title="Passage", json_schema_extra=C)


class Etapes(Entree):
    ecrit: str = Field(min_length=3, title="Écrit")
    etapes: list[Operation_] = Field(min_length=1, title="Étapes de production")


@operation("M30.1", Etapes)
def etapes(op: Op, e: Etapes) -> Sortie:
    vus, res = {}, []
    for x in e.etapes:
        if x.etape in vus:
            raise Invalide(f"Étape « {x.etape} » saisie deux fois. Donnez une seule paire de bornes.")
        if x.au_plus_tot and x.au_plus_tard and avant(x.au_plus_tard, x.au_plus_tot):
            raise Invalide(f"« {x.etape} » : bornes inversées.")
        if (x.au_plus_tot or x.au_plus_tard or x.role != "inconnu") and not x.citation:
            raise Invalide(f"« {x.etape} » : une date ou un rôle doit citer son passage.")
        vus[x.etape] = x
        res.append({**x.model_dump(), "citation": op.citer(x.citation)["ref"] if x.citation else None})
    res.sort(key=lambda r: ETAPES.index(r["etape"]))
    conflits = [f"{b['etape']} au plus tard le {b['au_plus_tard']}, avant {a['etape']} au plus tôt le {a['au_plus_tot']}" for i, a in enumerate(res) for b in res[i + 1:]
                if a["au_plus_tot"] and b["au_plus_tard"] and avant(b["au_plus_tard"], a["au_plus_tot"])]
    return Sortie({"ecrit": e.ecrit, "etapes": res, "absentes": [x for x in ETAPES if x not in vus], "conflits": conflits}, "partielle" if conflits else "realisee", " ; ".join(conflits),
                  titre=f"Histoire matérielle : {e.ecrit}"[:200])


class Materiel(Entree):
    genre: Literal["support", "instrument", "brouillon", "page_manquante", "correction"] = Field(title="Genre")
    description: str = Field(min_length=3, title="Description")
    citation: str = Field(title="Passage", json_schema_extra=C)
    examen: str | None = Field(None, title="Examen réellement réalisé")
    limite: str | None = Field(None, title="Limite de cet examen")


class Materiels(Entree):
    elements: list[Materiel] = Field(min_length=1, title="Éléments matériels")


@operation("M30.2", Materiels)
def materiels(op: Op, e: Materiels) -> Sortie:
    op.section(1)
    for m in e.elements:
        if m.examen and not m.limite:
            raise Invalide(f"« {m.description} » : indiquez la limite de l'examen, même « non précisée par le rapport ».")
    res = [{"n": i, **m.model_dump(), "citation": op.citer(m.citation)["ref"]} for i, m in enumerate(e.elements, 1)]
    return Sortie({"elements": res, "non_examines": [r["n"] for r in res if not r["examen"]]})


class Canal(Entree):
    nom: str = Field(min_length=2, title="Canal")
    disponible_le: DateCivile | None = Field(None, title="Disponible à partir du")
    citation: str | None = Field(None, title="Passage", json_schema_extra=C)


class Information(Entree):
    detail: str = Field(min_length=3, title="Information utilisée dans l'écrit")
    passage: str = Field(title="Où elle figure dans l'écrit", json_schema_extra=C)
    canaux: list[Canal] = Field(min_length=1, title="Canaux possibles", description="Connaissance personnelle, source accessible, acquisition ultérieure")
    coincidence_possible: bool = Field(title="Une coïncidence reste possible")


class Informations(Entree):
    informations: list[Information] = Field(min_length=1, title="Informations")


@operation("M30.3", Informations)
def informations(op: Op, e: Informations) -> Sortie:
    op.section(1)
    res = []
    for i in e.informations:
        noms = [c.nom for c in i.canaux]
        if len(set(noms)) != len(noms):
            raise Invalide(f"« {i.detail} » : un canal est saisi deux fois.")
        if any(c.disponible_le and not c.citation for c in i.canaux):
            raise Invalide(f"« {i.detail} » : une date de disponibilité doit citer son passage.")
        res.append({**i.model_dump(), "passage": op.citer(i.passage)["ref"], "canaux": [{**c.model_dump(), "citation": op.citer(c.citation)["ref"] if c.citation else None} for c in i.canaux]})
    return Sortie({"informations": res})


class Branche(Entree):
    nom: str = Field(min_length=2, title="Branche")
    hypothese: str | None = Field(None, title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    redaction_de: DateCivile | None = Field(None, title="Rédaction supposée, au plus tôt")
    redaction_a: DateCivile | None = Field(None, title="Rédaction supposée, au plus tard")
    lieu: Literal["sur_place", "ailleurs", "inconnu"] = Field("inconnu", title="Lieu de rédaction")
    canaux_retenus: dict[str, list[str]] = Field(default={}, title="Canaux retenus", description="Par information. Une information absente garde tous ses canaux")
    dissociation: dict[Literal["contenu", "scripteur", "porteur"], str] = Field(default={}, title="Rôles distincts", description="Contenu, scripteur et porteur peuvent être trois personnes ou inconnus")


class Branches(Entree):
    branches: list[Branche] = Field(min_length=1, title="Branches")


@operation("M30.4", Branches)
def branches(op: Op, e: Branches) -> Sortie:
    infos = {i["detail"]: i for i in op.section(3)["informations"]}
    etp = {x["etape"]: x for x in op.section(1)["etapes"]}
    res = []
    for b in e.branches:
        if b.hypothese:
            op.objet(b.hypothese, "H")
        if inc := set(b.canaux_retenus) - set(infos):
            raise Invalide(f"{b.nom} : information inconnue « {sorted(inc)[0]} ».")
        fin = b.redaction_a or etp.get("redaction", {}).get("au_plus_tard")
        conflits, ouverts = [], []
        for d, i in infos.items():
            retenus = b.canaux_retenus.get(d) or [c["nom"] for c in i["canaux"]]
            if set(retenus) - {c["nom"] for c in i["canaux"]}:
                raise Invalide(f"{b.nom} : canal inconnu pour « {d} ».")
            cs = [c for c in i["canaux"] if c["nom"] in retenus]
            if fin is None or any(c["disponible_le"] is None for c in cs):
                ouverts.append(f"« {d} » : {'date de rédaction' if fin is None else 'disponibilité'} inconnue")
            elif all(avant(fin, c["disponible_le"]) for c in cs):
                tot = min((c["disponible_le"] for c in cs), key=bornes)
                conflits.append({"detail": d, "motif": f"disponible au plus tôt le {tot} par {', '.join(retenus)}, rédaction au plus tard le {fin}", "condition": f"si {', '.join(retenus)} est le seul canal", "coincidence_possible": i["coincidence_possible"]})
        dep = etp.get("depot", {}).get("au_plus_tard")
        if dep and b.redaction_de and avant(dep, b.redaction_de):
            conflits.append({"detail": "ordre des étapes", "motif": f"rédaction après le dépôt du {dep}", "condition": "si le dépôt est bien daté", "coincidence_possible": False})
        res.append({**b.model_dump(), "conflits": conflits, "ouverts": ouverts, "situation": "en conflit sous condition" if conflits else "indéterminée" if ouverts else "réalisable"})
    return Sortie({"branches": res}, alertes=[f"{b['nom']} : {c['motif']}, {c['condition']}." for b in res for c in b["conflits"]])


class Groupe(Entree):
    observations: list[int] = Field(min_length=1, title="Éléments matériels", description="Numéros de M30.2")
    dependance: str = Field(min_length=3, title="Ce qu'ils partagent")


class Regrouper(Entree):
    groupes: list[Groupe] = Field(min_length=1, title="Groupes dépendants")
    question_specialiste: str | None = Field(None, title="Question au spécialiste")
    pieces_suffisantes: bool = Field(title="Les pièces permettent un avis")


@operation("M30.5", Regrouper)
def regrouper(op: Op, e: Regrouper) -> Sortie:
    ns = {x["n"] for x in op.section(2)["elements"]}
    cites = [n for g in e.groupes for n in g.observations]
    if set(cites) - ns or len(set(cites)) != len(cites):
        raise Invalide("Un groupe cite un élément inconnu ou déjà regroupé.")
    if e.pieces_suffisantes and not e.question_specialiste:
        raise EnAttente("Formulez la question au spécialiste.")
    return Sortie({**e.model_dump(), "observations_independantes": len(e.groupes) + len(ns - set(cites)), "elements": len(ns), "avis": "à demander" if e.pieces_suffisantes else "pièces insuffisantes, aucun avis possible", "auteur": "indéterminé"})


@vues("M30")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        es = s1["etapes"]
        res.append({"type": "graphe", "titre": "Étapes de production", "noeuds": [{"id": x["etape"], "libelle": f"{x['etape']}, par {x['role']} ({x['au_plus_tot'] or '?'} à {x['au_plus_tard'] or '?'})", "type": "etape", **({"ref": x["citation"]} if x["citation"] else {})} for x in es],
                    "aretes": [{"de": a["etape"], "vers": b["etape"], "libelle": "puis", "type": "precede"} for a, b in zip(es, es[1:])]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Branches", "colonnes": ["Branche", "Situation", "Conflit", "Condition"],
                    "lignes": [[b["nom"], b["situation"], c["motif"] if c else "; ".join(b["ouverts"]) or None, c["condition"] if c else None] for b in s4["branches"] for c in (b["conflits"] or [None])]})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "Éléments matériels", "colonnes": ["N°", "Genre", "Description", "Examen", "Limite", "Passage"], "lignes": [[m["n"], m["genre"].replace("_", " "), m["description"], m["examen"] or "non examiné", m["limite"], {"ref": m["citation"]}] for m in s2["elements"]]})
    return res
