"""Jonction des deux lectures, calculée par le serveur après les deux dépôts. Elle compare, elle ne tranche pas."""
from __future__ import annotations

from sqlalchemy import select

from backend.analysis.textes import normaliser
from backend.domain.contexte import Ctx
from backend.storage.models import Proposition, Tache, TacheDependance


def releves(ps: list[Proposition]) -> list[dict]:
    """Phrases retenues par une lecture, avec leur repère et la proposition qui les porte."""
    res, citation = [], {}
    for p in ps:
        e = p.entree or {}
        if p.operation == "M09.1":
            citation[p.rang] = e.get("citation", "")
        elif p.operation == "M09.2":
            ref = citation.get(p.contenu.get("suite_de")) or next(iter(p.contenu["source_spans"]), "")
            res += [{"ref": ref.split("[")[0], "texte": x.get("fragment") or x["enonce"], "proposition": p.code} for x in e.get("propositions", [])]
        elif p.operation == "M43.2":
            res += [{"ref": x["citation"].split("[")[0], "texte": x["texte"] or x["lecture"], "proposition": p.code} for x in e.get("releves", [])]
    return res


def _cle(x: dict) -> tuple[str, str]:
    return x["ref"], " ".join(normaliser(x["texte"]).split())


def comparer(premiere: list[dict], seconde: list[dict]) -> dict:
    a, b = ({_cle(x): x for x in xs} for xs in (premiere, seconde))

    def montrer(xs):
        return [{"ref": x["ref"], "proposition": x["proposition"]} for x in xs]
    lus = [{r for r, _ in x} for x in (a, b)]
    return {"communs": [{"ref": a[k]["ref"], "premiere": a[k]["proposition"], "seconde": b[k]["proposition"]} for k in a if k in b],
            "premiere_seule": montrer(v for k, v in a.items() if k not in b), "seconde_seule": montrer(v for k, v in b.items() if k not in a),
            "passages_lus_par_une_seule": sorted(lus[0] ^ lus[1])}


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
