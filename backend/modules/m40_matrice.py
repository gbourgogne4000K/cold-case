"""M40 • Matrice de confrontation : paires orientées, origines communes regroupées, aucune somme de signes."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

Appreciation = Literal["appui_relatif", "compatible", "tension", "refutation_conditionnelle", "indetermine"]


class Lignes(Entree):
    hypotheses: list[str] = Field(min_length=2, title="Hypothèses en colonnes", json_schema_extra={"widget": "ref:H"})
    observations: list[str] = Field(min_length=1, title="Assertions", json_schema_extra={"widget": "ref:A"})


@operation("M40.1", Lignes)
def lignes(op: Op, e: Lignes) -> Sortie:
    """Une ligne par origine : toutes les reprises d'une famille tiennent dans la même ligne."""
    if len(set(e.hypotheses)) != len(e.hypotheses):
        raise Invalide("Une hypothèse est citée deux fois.")
    for h in e.hypotheses:
        op.objet(h, "H")
    rangs: dict[str, dict] = {}
    for a in dict.fromkeys(e.observations):
        v = op.objet(a, "A")
        g = v.donnees.get("famille")
        if g:
            op.objet(g, "G", nature="famille")
        r = rangs.setdefault(g or a, {"ligne": g or a, "famille": g, "assertions": [], "enonce": v.donnees["enonce"], "citations": [], "etats": []})
        r["assertions"].append(a)
        r["citations"].append(v.donnees["citation"])
        r["etats"].append(v.objet.etat)
    sans = [a["ligne"] for a in rangs.values() if not a["famille"]]
    return Sortie({"hypotheses": e.hypotheses, "lignes": list(rangs.values()), "origines": len(rangs), "pieces": len(set(e.observations))},
                  alertes=[f"Origine inconnue pour {', '.join(sans)} : leur indépendance n'est pas établie."] if sans else [],
                  titre="Matrice " + " / ".join(e.hypotheses))


class Comparable(Entree):
    ligne: str = Field(title="Ligne")
    h: str = Field(title="Hypothèse", json_schema_extra={"objets": ["H"]})
    rivale: str = Field(title="Rivale")
    comparable: bool = Field(title="Comparables sur ce point")
    motif: str = Field(min_length=3, title="Motif")


class Comparabilite(Entree):
    paires: list[Comparable] = Field(min_length=1, title="Paires orientées")


def _ligne(op: Op, code: str) -> dict:
    for x in op.section(1)["lignes"]:
        if x["ligne"] == code:
            return x
    raise Invalide(f"Ligne inconnue : {code}.")


@operation("M40.2", Comparabilite)
def comparabilite(op: Op, e: Comparabilite) -> Sortie:
    hs, vus, res = op.section(1)["hypotheses"], set(), []
    for p in e.paires:
        li = _ligne(op, p.ligne)
        if p.h == p.rivale or p.h not in hs or p.rivale not in hs:
            raise Invalide(f"Paire invalide : {p.h} face à {p.rivale}.")
        if (p.ligne, p.h, p.rivale) in vus:
            raise Invalide(f"Paire saisie deux fois : {p.ligne}, {p.h} face à {p.rivale}.")
        vus.add((p.ligne, p.h, p.rivale))
        mal_etablie = all(x in ("rejetee", "remplacee") for x in li["etats"])
        res.append({**p.model_dump(), "comparable": p.comparable and not mal_etablie,
                    "motif": "Observation rejetée ou remplacée." if mal_etablie else p.motif})
    return Sortie({"paires": res}, alertes=["Observation mal établie : cellule indéterminée." for r in res if r["motif"].startswith("Observation rejetée")][:1])


class Cellule(Entree):
    ligne: str = Field(title="Ligne")
    h: str = Field(title="Hypothèse", json_schema_extra={"objets": ["H"]})
    rivale: str = Field(title="Rivale")
    appreciation: Appreciation = Field(title="Appréciation")
    explication: str = Field(min_length=10, title="Explication comparative", json_schema_extra={"widget": "texte_long"})
    condition: str | None = Field(None, title="Condition indispensable", description="Requise pour une réfutation conditionnelle")


class Cellules(Entree):
    cellules: list[Cellule] = Field(min_length=1, title="Cellules")


@operation("M40.3", Cellules)
def cellules(op: Op, e: Cellules) -> Sortie:
    paires = {(p["ligne"], p["h"], p["rivale"]): p for p in op.section(2)["paires"]}
    res: dict[tuple, dict] = {}
    for c in e.cellules:
        k = (c.ligne, c.h, c.rivale)
        if k not in paires:
            raise EnAttente(f"Vérifiez d'abord que {c.h} et {c.rivale} sont comparables sur {c.ligne}.")
        if k in res:
            raise Invalide("Cellule saisie deux fois.")
        if not paires[k]["comparable"] and c.appreciation != "indetermine":
            raise Invalide(f"{c.ligne} : comparaison sans fondement, seule l'appréciation « indéterminé » est possible.")
        if c.appreciation == "refutation_conditionnelle" and not c.condition:
            raise Invalide("Une réfutation conditionnelle exige sa condition.")
        if c.appreciation == "appui_relatif" and c.rivale not in c.explication:
            raise Invalide(f"Un appui n'existe que face à une rivale : l'explication doit nommer {c.rivale}.")
        inv = res.get((c.ligne, c.rivale, c.h))
        if inv and inv["appreciation"] == "appui_relatif" == c.appreciation:
            raise Invalide(f"{c.ligne} ne peut pas appuyer à la fois {c.h} face à {c.rivale} et l'inverse.")
        res[k] = c.model_dump()
    restent = [f"{k[0]} ({k[1]} face à {k[2]})" for k in paires if k not in res]
    return Sortie({"cellules": list(res.values())}, "partielle" if restent else "realisee", "Cellules à remplir : " + ", ".join(restent) if restent else "")


class Appui(Entree):
    ligne: str = Field(title="Ligne")
    mecanisme: str = Field(min_length=5, title="Mécanisme de la différence")
    limite: str = Field(min_length=3, title="Limite")
    contre_argument: str = Field(min_length=3, title="Meilleur contre-argument")
    test: str | None = Field(None, title="Test suivant", json_schema_extra={"widget": "ref:T"})
    hypotheses_communes: list[str] = Field(default=[], title="Hypothèses auxiliaires dont dépend la ligne")


class Motifs(Entree):
    motifs: list[Appui] = Field(min_length=1, title="Motifs par ligne")


@operation("M40.4", Motifs)
def motifs(op: Op, e: Motifs) -> Sortie:
    ls = {c["ligne"] for c in op.section(3)["cellules"]}
    com: dict[str, list[str]] = {}
    for m in e.motifs:
        if m.ligne not in ls:
            raise Invalide(f"Ligne sans appréciation : {m.ligne}.")
        if m.test:
            op.objet(m.test, "T")
        for h in m.hypotheses_communes:
            com.setdefault(h.casefold(), []).append(m.ligne)
    partagees = [{"hypothese": h, "lignes": v} for h, v in com.items() if len(v) > 1]
    manquent = sorted(ls - {m.ligne for m in e.motifs})
    return Sortie({"motifs": [m.model_dump() for m in e.motifs], "dependances_partagees": partagees}, "partielle" if manquent else "realisee",
                  f"Lignes sans motif : {', '.join(manquent)}" if manquent else "",
                  [f"{', '.join(p['lignes'])} reposent sur la même hypothèse : elles ne sont pas indépendantes." for p in partagees])


class Resume(Entree):
    inexpliquees: list[str] = Field(default=[], title="Ce qu'aucune branche n'explique", description="Lignes de la matrice")


@operation("M40.5", Resume)
def resume(op: Op, e: Resume) -> Sortie:
    s1, cs = op.section(1), op.section(3)["cellules"]
    par: dict[str, set] = {}
    for c in cs:
        par.setdefault(c["ligne"], set()).add(c["appreciation"])
    for i in e.inexpliquees:
        if i not in par:
            raise Invalide(f"Ligne sans appréciation : {i}.")
        if "appui_relatif" in par[i]:
            raise Invalide(f"{i} est un appui relatif : au moins une branche l'explique.")
    pivots = sorted(k for k, v in par.items() if v & {"appui_relatif", "refutation_conditionnelle", "tension"})
    communes = sorted(k for k, v in par.items() if v == {"compatible"} and k not in e.inexpliquees)
    depart = {h: any(c["h"] == h and c["appreciation"] in ("appui_relatif", "refutation_conditionnelle") for c in cs)
              or any(c["rivale"] == h and c["appreciation"] in ("appui_relatif", "refutation_conditionnelle") for c in cs) for h in s1["hypotheses"]}
    return Sortie({"pivots": pivots, "expliquees_par_toutes": communes, "inexpliquees": e.inexpliquees,
                   "non_departagees": [h for h, v in depart.items() if not v], "avertissement": "Aucun total : les signes ne s'additionnent pas."})


@vues("M40")
def _vues(art: Artefact) -> list[dict]:
    s1, s3, s5, res = art.sortie(1), art.sortie(3), art.sortie(5), []
    if not s1:
        return res
    cs = {(c["ligne"], c["h"], c["rivale"]): c for c in (s3 or {}).get("cellules", [])}
    cols = [(a, b) for a in s1["hypotheses"] for b in s1["hypotheses"] if a != b and (not cs or any(k[1:] == (a, b) for k in cs))]
    res.append({"type": "matrice", "titre": "Confrontation", "lignes": [f"{x['ligne']} • {x['enonce']}" for x in s1["lignes"]], "colonnes": [f"{a} face à {b}" for a, b in cols],
                "cellules": [[({"etat": c["appreciation"], "texte": c["explication"], "refs": x["assertions"]} if (c := cs.get((x["ligne"], a, b)))
                               else {"etat": "a_remplir", "texte": ""}) for a, b in cols] for x in s1["lignes"]]})
    if s5:
        res.append({"type": "tableau", "titre": "Lecture de la matrice", "colonnes": ["Constat", "Éléments"],
                    "lignes": [["Pivots discriminants", ", ".join(s5["pivots"]) or "aucun"], ["Expliqué par toutes", ", ".join(s5["expliquees_par_toutes"]) or "aucun"],
                               ["Expliqué par aucune", ", ".join(s5["inexpliquees"]) or "aucun"], ["Hypothèses non départagées", ", ".join(s5["non_departagees"]) or "aucune"]]})
    return res
