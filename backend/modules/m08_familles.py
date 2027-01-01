"""M08 • Remonter aux sources communes."""
from __future__ import annotations

from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.documents import filiation
from backend.documents.partage import citer, enrichir, lignes, piece
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.depot import Dep
from backend.storage.models import Source, Unite

C = {"widget": "citation"}


class Maillon(Entree):
    passage: str = Field(title="Passage", json_schema_extra=C)
    texte: str | None = Field(None, title="Mots exacts qui portent l'information")
    reprend: list[str] = Field(default=[], title="Reprend", description="Passages dont celui-ci tire l'information", json_schema_extra=C)
    lien: Literal["certain", "possible", "inconnu"] = Field("possible", title="Certitude du lien")
    justification: str | None = Field(None, title="Passage qui établit le lien", description="Exigé pour un lien certain", json_schema_extra=C)
    premiere_observation: bool = Field(False, title="Première observation", description="La personne ou l'appareil a constaté le fait")


class Remonter(Entree):
    information: str = Field(min_length=3, title="Information suivie")
    maillons: list[Maillon] = Field(min_length=1, title="Passages qui la portent")


@operation("M08.1", Remonter)
def remonter(op: Op, e: Remonter) -> Sortie:
    passages, liens, premieres, alertes = {}, [], [], []
    for m in e.maillons:
        c, a = citer(op, m.passage, m.texte)
        if c["ref"] in passages:
            raise Invalide(f"{c['ref']} figure deux fois dans la chaîne.")
        alertes += a
        passages[c["ref"]] = {"texte": c["texte"], "piece": piece(c["ref"]), "premiere_observation": m.premiere_observation}
        if m.premiere_observation:
            if m.reprend:
                raise Invalide(f"{c['ref']} ne peut pas être une première observation et une reprise.")
            premieres.append(c["ref"])
    dates = {}
    for m in e.maillons:
        de = op.citer(m.passage)["ref"]
        preuve = None
        if m.justification:
            preuve = citer(op, m.justification)[0]
        if m.reprend and m.lien == "certain" and not preuve:
            raise Invalide(f"{de} : un lien certain exige le passage qui l'établit. Sans lui, le lien reste possible.")
        for r in m.reprend:
            vers = op.citer(r)
            if vers["ref"] not in passages:
                passages[vers["ref"]] = {"texte": vers["texte"], "piece": piece(vers["ref"]), "premiere_observation": False}
                alertes.append(f"{vers['ref']} est repris mais pas décrit : son origine reste à établir.")
            liens.append({"de": de, "vers": vers["ref"], "certitude": m.lien, "justification": preuve})
            for x in (de, vers["ref"]):
                dates.setdefault(x, op.source(piece(x)).date_document)
            if dates[de] and dates[vers["ref"]] and dates[de][:4].isdigit() and dates[vers["ref"]][:4].isdigit() and dates[de] < dates[vers["ref"]]:
                alertes.append(f"{de} ({dates[de]}) est daté avant ce qu'il reprend ({vers['ref']}, {dates[vers['ref']]}) : vérifiez le sens du lien.")
    r = filiation.remonter(liens, list(passages), premieres)
    op.calcul("filiation", filiation.VERSION, {"passages": sorted(passages), "liens": [[x["de"], x["vers"], x["certitude"]] for x in liens], "premieres": sorted(premieres)}, r)
    for c in r["cycles_sans_racine"]:
        alertes.append(f"Cycle sans origine : {' et '.join(c)} se citent mutuellement. Ce cercle n'établit rien.")
    motifs = []
    if r["ruptures"]:
        motifs.append(f"Chaîne rompue avant une première observation : {', '.join(r['ruptures'])}")
    if r["cycles_sans_racine"]:
        motifs.append("Cycle de citations dépourvu d'origine")
    return Sortie({"information": e.information, "passages": passages, "liens": liens, **r}, "partielle" if motifs else "realisee", ". ".join(motifs) + "." if motifs else "",
                  alertes, titre=f"Origines : {e.information[:150]}")


class Famille(Entree):
    racine: str = Field(title="Première occurrence", json_schema_extra=C)
    description: str = Field(min_length=3, title="Origine informationnelle", description="Qui ou quoi a produit l'information")


class Grouper(Entree):
    familles: list[Famille] = Field(default=[], title="Descriptions des origines", description="Vide : une famille par origine trouvée en M08.1")


@operation("M08.2", Grouper, rejouable=False)
def grouper(op: Op, e: Grouper) -> Sortie:
    s1 = op.section(1)
    if not s1["racines"]:
        raise EnAttente("Aucune origine : tous les passages se citent en cercle. Cherchez la pièce qui a introduit l'information.")
    noms = {}
    for f in e.familles:
        r = op.citer(f.racine)["ref"]
        if r not in s1["racines"]:
            raise Invalide(f"{r} n'est pas une origine de la chaîne. Une reprise ne fonde pas une famille.", origines=sorted(s1["racines"]))
        noms[r] = f.description
    existantes = {v.donnees["origine"]: v for v in op.lister("G", nature="famille")}
    assertions = op.lister("A", nature="famille")
    res, alertes = [], []
    for r, x in s1["racines"].items():
        reprises = [m for m in x["membres"] if m != r]
        preuves = [l["justification"]["ref"] for l in s1["liens"] if l["de"] in reprises and l["justification"]]
        certitude = "certaine" if x["premiere_observation"] else "possible"
        contenu = {"description": noms.get(r) or s1["passages"][r]["texte"][:200], "origine": r, "certitude": certitude,
                   "justification": f"Reprises établies par {', '.join(dict.fromkeys(preuves))}." if preuves else "Origine sans reprise certaine connue."}
        if r in existantes:   # la même origine ne crée jamais une deuxième famille
            g = existantes[r]
            membres = sorted({*g.donnees["membres"], *x["membres"]})
            g = enrichir(op, g, {**g.donnees, "membres": membres, **({"description": noms[r]} if r in noms else {})},
                         [Dep(m, "famille") for m in membres if m not in g.donnees["membres"]])
        else:
            g = op.creer("G", {**contenu, "membres": x["membres"]}, titre=contenu["description"], etat="a_examiner", deps=[Dep(m, "famille") for m in x["membres"]])
        rattachees = []
        for a in assertions:
            if not _porte(a.donnees["citation"], x["membres"]):
                continue
            if a.donnees["famille"] == g.code:
                rattachees.append(a.code)
            elif a.donnees["famille"]:
                alertes.append(f"{a.code} relève déjà de {a.donnees['famille']} : elle n'a pas été déplacée vers {g.code}.")
            else:
                enrichir(op, depot.objet(op.ctx, a.code), {**a.donnees, "famille": g.code}, [Dep(g.code, "famille")])
                rattachees.append(a.code)
        res.append({"famille": g.code, "origine": r, "description": g.donnees["description"], "certitude": g.donnees["certitude"], "membres": x["membres"],
                    "membres_possibles": x["possibles"], "assertions": rattachees})
    hors = s1["cycles_sans_racine"]
    return Sortie({"familles": res, "origines": len(res), "sans_famille": [x for c in hors for x in c]}, "partielle" if hors else "realisee",
                  "Des passages en cercle n'ont aucune origine et restent hors famille." if hors else "", alertes)


def _porte(citation: str, membres: list[str]) -> bool:
    """Le rattachement se fait au passage : même unité, sélection comprise."""
    base = citation.split("[")[0].split("#")[0]
    return any(base == m.split("[")[0] and ("[" not in m or m == citation) for m in membres)


class PaireSupport(Entree):
    a: str = Field(title="Premier passage ou image", json_schema_extra=C)
    b: str = Field(title="Second passage ou image", json_schema_extra=C)
    relation: Literal["deux_prises", "recadrage", "extrait_entretien", "indetermine"] = Field(title="Relation")
    indice: str = Field(min_length=3, title="Ce qui l'établit", description="Angle, instant, grain, cadre, mention d'origine")


class Separer(Entree):
    paires: list[PaireSupport] = Field(min_length=1, title="Supports rapprochés")


@operation("M08.3", Separer)
def separer(op: Op, e: Separer) -> Sortie:
    familles = {m: g["famille"] for g in op.section(2)["familles"] for m in g["membres"]}
    res, alertes, regrouper = [], [], []
    for p in e.paires:
        a, b = op.citer(p.a), op.citer(p.b)
        sa, sb = op.source(piece(a["ref"])), op.source(piece(b["ref"]))
        if a["ref"] == b["ref"]:
            raise Invalide("Les deux références désignent le même passage.")
        filiation_connue = sa.parent_id == sb.id or sb.parent_id == sa.id or (sa.parent_id is not None and sa.parent_id == sb.parent_id) or sa.id == sb.id
        if p.relation == "deux_prises" and filiation_connue:
            raise Invalide(f"{sa.code} et {sb.code} sont liées par filiation : ce n'est pas une seconde observation.")
        if p.relation == "recadrage":
            ta, tb = _taille(op, a["ref"]), _taille(op, b["ref"])
            if ta and tb and not (ta[0] >= tb[0] and ta[1] >= tb[1] or ta[0] <= tb[0] and ta[1] <= tb[1]):
                alertes.append(f"{sa.code} et {sb.code} : aucune des deux images ne contient les dimensions de l'autre, le recadrage simple n'explique pas tout.")
        meme = p.relation in ("recadrage", "extrait_entretien")
        fa, fb = familles.get(a["ref"]), familles.get(b["ref"])
        if meme and fa and fb and fa != fb:
            regrouper.append(f"{fa} et {fb}")
        if p.relation == "deux_prises" and fa and fa == fb:
            regrouper.append(f"{a['ref']} et {b['ref']} (à séparer de {fa})")
        res.append({"a": a["ref"], "b": b["ref"], "relation": p.relation, "indice": p.indice, "origine": "commune" if meme else "distincte" if p.relation == "deux_prises" else "inconnue",
                    "filiation_enregistree": filiation_connue, "familles": [fa, fb]})
    indet = [f"{x['a']} et {x['b']}" for x in res if x["relation"] == "indetermine"]
    motif = [*([f"Familles à revoir : {' ; '.join(regrouper)}"] if regrouper else []), *([f"Relation indéterminée : {' ; '.join(indet)}"] if indet else [])]
    return Sortie({"paires": res, "familles_a_revoir": regrouper}, "partielle" if motif else "realisee", ". ".join(motif) + "." if motif else "", alertes)


def _taille(op: Op, ref: str) -> tuple | None:
    u = op.ctx.db.scalar(select(Unite).join(Source, Source.id == Unite.source_id).where(Source.case_id == op.ctx.case.id, Source.code == piece(ref), Unite.type == "image").limit(1))
    return (u.geometrie["largeur"], u.geometrie["hauteur"]) if u else None


class Dependance(Entree):
    g1: str = Field(title="Première famille", json_schema_extra={"widget": "ref:G"})
    g2: str = Field(title="Seconde famille", json_schema_extra={"widget": "ref:G"})
    statut: Literal["independante", "dependante", "possible", "inconnue"] = Field(title="Indépendance")
    nature: Literal["echange", "publication", "question_suggestive", "resume_commun", "aucune_trace"] = Field("aucune_trace", title="Voie de contamination cherchée")
    preuve: str | None = Field(None, title="Passage qui l'établit", json_schema_extra=C)
    explication: str | None = Field(None, title="Explication")


class Croiser(Entree):
    dependances: list[Dependance] = Field(default=[], title="Liens entre origines", description="Une paire non renseignée reste d'indépendance inconnue")


@operation("M08.4", Croiser)
def croiser(op: Op, e: Croiser) -> Sortie:
    gs = {v.code: v for v in op.lister("G", nature="famille")}
    op.section(2)
    donnees = {}
    for d in e.dependances:
        op.objet(d.g1, "G", nature="famille"), op.objet(d.g2, "G", nature="famille")
        cle = tuple(sorted((d.g1, d.g2)))
        if d.g1 == d.g2 or cle in donnees:
            raise Invalide("Chaque paire de familles différentes se renseigne une seule fois.", paire=list(cle))
        if d.statut in ("independante", "dependante") and not d.preuve:
            raise Invalide(f"{d.g1} et {d.g2} : dépendance ou indépendance, il faut le passage qui l'établit. Sinon elle reste possible ou inconnue.")
        donnees[cle] = {"statut": d.statut, "nature": d.nature, "preuve": op.citer(d.preuve) if d.preuve else None, "explication": d.explication}
    # Les expositions consignées dans les entretiens (M13.3) disent par où une origine a pu en toucher une autre.
    pistes = []
    for ent in op.lister("ENTR"):
        touchees = [c for c, g in gs.items() if any(piece(m) == ent.donnees["source"] for m in g.donnees["membres"])]
        for x in ent.donnees.get("expositions", []):
            for c, g in gs.items():
                if x.get("ref") and any(piece(m) == piece(x["ref"]) for m in g.donnees["membres"]):
                    pistes += [{"paire": sorted((c, t)), "entretien": ent.code, "nature": x["nature"], "statut": x["statut"], "ref": x["ref"]} for t in touchees if t != c]
    paires, alertes, codes = [], [], sorted(gs)
    for i, a in enumerate(codes):
        for b in codes[i + 1:]:
            d = donnees.get((a, b), {"statut": "inconnue", "nature": "aucune_trace", "preuve": None, "explication": None})
            ps = [p for p in pistes if p["paire"] == [a, b]]
            if ps and d["statut"] == "independante":
                raise Invalide(f"{a} et {b} : l'entretien {ps[0]['entretien']} consigne une exposition entre ces origines. L'indépendance ne peut pas être affirmée.")
            if ps and d["statut"] == "inconnue":
                d = {**d, "statut": "possible", "nature": ps[0]["nature"]}
                alertes.append(f"{a} et {b} : exposition relevée en {ps[0]['entretien']}, dépendance possible.")
            paires.append({"g1": a, "g2": b, **d, "expositions": ps})
    inconnues = [f"{p['g1']} et {p['g2']}" for p in paires if p["statut"] == "inconnue"]
    return Sortie({"paires": paires, "familles": codes}, "partielle" if inconnues else "realisee", f"Indépendance inconnue : {' ; '.join(inconnues[:10])}." if inconnues else "", alertes)


class Point(Entree):
    point: str = Field(min_length=3, title="Point à établir")
    assertions: list[str] = Field(min_length=1, title="Assertions qui le soutiennent", json_schema_extra={"widget": "ref:A"})


class Retirer(Entree):
    points: list[Point] = Field(min_length=1, title="Points")
    retirer: list[str] = Field(default=[], title="Familles à retirer", description="Vide : la famille dominante de chaque point", json_schema_extra={"widget": "ref:G"})


@operation("M08.5", Retirer)
def retirer(op: Op, e: Retirer) -> Sortie:
    gs = {v.code: v for v in op.lister("G", nature="famille")}
    for g in e.retirer:
        op.objet(g, "G", nature="famille")
    liees = [(p["g1"], p["g2"]) for p in (op.art.sortie(4) or {"paires": []})["paires"] if p["statut"] == "dependante"]
    points, textes = {}, {}
    for p in e.points:
        if p.point in points:
            raise Invalide(f"Le point « {p.point} » est donné deux fois.")
        points[p.point] = {}
        for c in p.assertions:
            a = op.objet(c, "A")
            if a.donnees["nature"] == "question":
                raise Invalide(f"{c} est le contenu d'une question : elle n'atteste rien.")
            fs = {a.donnees["famille"]} if a.donnees["famille"] else set()
            fs |= {g for g, v in gs.items() if _porte(a.donnees["citation"], v.donnees["membres"])}
            points[p.point][c] = sorted(fs)
            textes[c] = a.donnees["enonce"]
    r = filiation.retirer(points, liees, e.retirer or None)
    op.calcul("retrait_de_famille", filiation.VERSION, {"points": points, "dependances": sorted(map(list, liees)), "retirees": sorted(e.retirer)}, r)
    alertes, sans = [], sorted({a for x in r.values() for a in x["avant"]["sans_famille"]})
    for p, x in r.items():
        if x["avant"]["origines"] <= 1 and len(x["avant"]["assertions"]) > 1:
            alertes.append(f"« {p} » : {len(x['avant']['assertions'])} assertions pour une seule origine connue au plus.")
        if all(t["apres"]["origines"] == 0 for t in x["retraits"]) and x["retraits"]:
            alertes.append(f"« {p} » : plus aucune origine connue après retrait.")
    return Sortie({"points": r, "enonces": textes, "mention": "Décompte d'origines, sans pondération : trois reprises d'une même origine en font une seule."},
                  "partielle" if sans else "realisee", f"Assertions sans famille, d'origine inconnue : {', '.join(sans)}." if sans else "", alertes)


@vues("M08")
def _vues(art: Artefact) -> list[dict]:
    res = []
    fam = {m: g["famille"] for g in (art.sortie(2) or {}).get("familles", []) for m in g["membres"]}
    if s := art.sortie(1):
        rompus, cercle = set(s["ruptures"]), {x for c in s["cycles_sans_racine"] for x in c}
        res.append({"type": "graphe", "titre": f"Filiation : {s['information']}",
                    "noeuds": [{"id": r, "libelle": f"{r} {('(' + fam[r] + ')') if r in fam else ''}".strip(), "ref": r,
                                "type": "premiere_observation" if p["premiere_observation"] else "rupture" if r in rompus else "cycle" if r in cercle else "reprise"} for r, p in s["passages"].items()],
                    "aretes": [{"de": x["de"], "vers": x["vers"], "libelle": "reprend", "type": x["certitude"], "incertain": x["certitude"] != "certain"} for x in s["liens"]]})
        res.append(lignes("Chaînes, du dernier récit au premier", ["Passage", "Chaîne", "Origine"],
                          [[{"ref": r}, " ← ".join(c), {"etat": "contestee", "texte": "aucune"} if r in cercle else ", ".join(s["origines"][r]["certaines"] + [f"{o} (possible)" for o in s["origines"][r]["possibles"]])]
                           for r, c in s["chaines"].items()]))
    if s := art.sortie(2):
        res.append(lignes("Familles d'origine", ["Famille", "Première occurrence", "Description", "Passages", "Assertions"],
                          [[{"ref": g["famille"]}, {"ref": g["origine"]}, g["description"], len(g["membres"]), ", ".join(g["assertions"])] for g in s["familles"]]))
    if s := art.sortie(3):
        res.append(lignes("Prises de vue, recadrages, extraits", ["A", "B", "Relation", "Origine", "Indice"], [[{"ref": x["a"]}, {"ref": x["b"]}, x["relation"].replace("_", " "), x["origine"], x["indice"]] for x in s["paires"]]))
    if (s := art.sortie(4)) and s["familles"]:
        etat = {(p["g1"], p["g2"]): p for p in s["paires"]}

        def case(a, b):
            p = etat.get((a, b)) or etat.get((b, a))
            return {"etat": "identique", "texte": ""} if a == b else {"etat": p["statut"], "texte": p["statut"], "refs": [p["preuve"]["ref"]] if p["preuve"] else []}
        res.append({"type": "matrice", "titre": "Indépendance entre origines", "lignes": s["familles"], "colonnes": s["familles"], "cellules": [[case(a, b) for b in s["familles"]] for a in s["familles"]]})
    if s := art.sortie(5):
        for p, x in s["points"].items():
            def bloc(b):
                return [{"type": "liste", "titre": f"{b['origines']} origine(s) connue(s)", "elements": [{"ref": a} for a in b["assertions"]]}]
            for t in x["retraits"]:
                res.append({"type": "comparaison", "titre": p, "gauche": {"titre": "Avant", "blocs": bloc(x["avant"])},
                            "droite": {"titre": f"Sans {', '.join(t['retirees'])}", "blocs": bloc(t["apres"])}})
    return res
