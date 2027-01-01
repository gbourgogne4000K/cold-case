"""Jonction des deux lectures, calculée par le serveur après les deux dépôts. Elle compare, elle ne tranche pas."""
from __future__ import annotations

from sqlalchemy import select

from backend.analysis import relectures
from backend.domain.contexte import Ctx
from backend.storage.models import Proposition, Tache, TacheDependance


def releves(ps: list[Proposition]) -> list[dict]:
    """Phrases retenues par une lecture, avec leur repère et la proposition qui les porte."""
    res, citation, seuls = [], {}, {}
    for p in ps:
        e = p.entree or {}
        if p.operation == "M09.1":
            citation[p.rang] = e.get("citation", "")
            seuls[p.rang] = {"ref": e.get("citation", "").split("[")[0], "texte": e.get("texte") or p.contenu["statement"], "proposition": p.code}
        elif p.operation == "M09.2":
            ref = citation.get(p.contenu.get("suite_de")) or next(iter(p.contenu["source_spans"]), "")
            seuls.pop(p.contenu.get("suite_de"), None)   # ses propositions disent mieux ce que le lecteur a retenu
            res += [{"ref": (x.get("citation") or ref).split("[")[0], "texte": x.get("fragment") or x["enonce"], "proposition": p.code} for x in e.get("propositions", [])]
        elif p.operation == "M43.2":
            res += [{"ref": x["citation"].split("[")[0], "texte": x["lecture"], "proposition": p.code, **{k: x.get(k) for k in ("valeur", "heure", "negation", "borne_min", "borne_max")}} for x in e.get("releves", [])]
    return [x for x in [*res, *seuls.values()] if x["ref"]]


def comparer(premiere: list[dict], seconde: list[dict]) -> dict:
    """Compte par passage. Une reformulation est un accord ; une valeur ou une négation qui change est un écart."""
    groupes = relectures.regrouper(x["ref"] for x in [*premiere, *seconde])
    a, b = {}, {}
    for d, xs in ((a, premiere), (b, seconde)):
        for x in xs:
            d.setdefault(groupes[x["ref"]], []).append({**x, "lecture": x["texte"]})
    res: dict[str, list] = {"communs": [], "ecarts": [], "premiere_seule": [], "seconde_seule": []}
    for ref in sorted({*a, *b}):
        x, y = a.get(ref, []), b.get(ref, [])
        genre, precision = relectures.comparer(x, y)
        ligne = {"ref": ref, "premiere": [r["proposition"] for r in x], "seconde": [r["proposition"] for r in y], "genre": genre, "precision": precision}
        res["communs" if genre in relectures.ACCORDS else "premiere_seule" if not y else "seconde_seule" if not x else "ecarts"].append(ligne)
    return {**res, "compte": {k: len(v) for k, v in res.items()}, "passages_lus_par_une_seule": [x["ref"] for k in ("premiere_seule", "seconde_seule") for x in res[k]]}


def rapprocher(ctx: Ctx, t: Tache) -> tuple[str, dict, str]:
    """(état, résultat, motif). Une lecture manquante donne un état incomplet et garde l'autre."""
    parents = list(ctx.db.scalars(select(Tache).join(TacheDependance, TacheDependance.parent_id == Tache.id).where(TacheDependance.tache_id == t.id).order_by(Tache.code)))
    lectures = {}
    for cote, blind in (("premiere", False), ("seconde", True)):
        ts = [x for x in parents if (x.role == "R14") == blind]
        ps = list(ctx.db.scalars(select(Proposition).where(Proposition.tache_id.in_([x.id for x in ts]), Proposition.etat.in_(("a_examiner", "approuvee"))).order_by(Proposition.tache_id, Proposition.rang)))
        lectures[cote] = {"taches": [{"tache": x.code, "role": x.role, "etat": x.etat} for x in ts], "releves": releves(ps)}
    manque = [c for c, x in lectures.items() if not x["releves"]]
    res = {"lectures": {c: {"taches": x["taches"], "releves": len(x["releves"])} for c, x in lectures.items()}, "manquantes": manque,
           **comparer(lectures["premiere"]["releves"], lectures["seconde"]["releves"]), "portee": "Deux lectures des mêmes passages ne sont pas deux témoins."}
    if manque:
        return "partiel", res, "Lecture manquante : " + ", ".join({"premiere": "première", "seconde": "seconde"}[m] for m in manque) + ". Rapprochement incomplet."
    return "reussi", res, ""
