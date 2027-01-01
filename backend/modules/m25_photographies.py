"""M25 • Ordonner les photographies : ordre partiel justifié, recadrages rattachés à leur vue, lacunes visibles."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import ordres
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import calculer

C = {"widget": "citation"}
Id = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant court")


class Vue(Entree):
    id: str = Id
    libelle: str = Field(min_length=2, title="Ce que montre la vue")
    support: str = Field(title="Support réellement consulté", description="Passage ou pièce", json_schema_extra=C)
    auteur: str | None = Field(None, title="Auteur")
    serie: str | None = Field(None, title="Pellicule, album ou fichier")
    numero: str | None = Field(None, title="Numéro de vue")
    cote: str | None = Field(None, title="Cote")
    date_declaree: str | None = Field(None, title="Date déclarée, telle qu'écrite")
    lieu: str | None = Field(None, title="Lieu")


class Registre(Entree):
    vues: list[Vue] = Field(min_length=1, title="Vues")


@operation("M25.1", Registre)
def registre(op: Op, e: Registre) -> Sortie:
    if len({v.id for v in e.vues}) != len(e.vues):
        raise Invalide("Deux vues portent le même identifiant.")
    res = []
    for v in e.vues:
        s = op.citer(v.support)["ref"] if ":" in v.support else op.source(v.support).code
        res.append({**v.model_dump(), "support": s, "inconnus": [n for n, x in (("auteur", v.auteur), ("série", v.serie), ("numéro", v.numero), ("date", v.date_declaree), ("lieu", v.lieu)) if not x]})
    return Sortie({"vues": res}, titre="Registre photographique")


def _ids(op: Op) -> dict[str, dict]:
    return {v["id"]: v for v in op.section(1)["vues"]}


class Numerotation(Entree):
    nature: Literal["prise_de_vue", "archive", "developpement", "numerisation", "publication"] = Field(title="Ce que cet ordre décrit")
    suite: list[str] = Field(min_length=2, title="Vues dans cet ordre")
    justification: str = Field(min_length=5, title="Ce qui l'établit")
    citation: str | None = Field(None, title="Planche-contact ou registre", json_schema_extra=C)


class Numerotations(Entree):
    ordres: list[Numerotation] = Field(min_length=1, title="Ordres connus")
    registres_cherches: list[str] = Field(default=[], title="Planches et registres recherchés")


@operation("M25.2", Numerotations)
def numerotations(op: Op, e: Numerotations) -> Sortie:
    ids, res = _ids(op), []
    for o in e.ordres:
        if set(o.suite) - set(ids) or len(set(o.suite)) != len(o.suite):
            raise Invalide("Un ordre cite une vue inconnue ou deux fois la même.")
        if o.nature == "prise_de_vue" and not o.citation:
            raise Invalide("L'ordre de prise de vue doit citer la planche-contact ou le registre. Une numérotation d'archive ne suffit pas.")
        res.append({**o.model_dump(), "citation": op.citer(o.citation)["ref"] if o.citation else None, "vaut_anteriorite": o.nature == "prise_de_vue"})
    sans = not any(r["vaut_anteriorite"] for r in res)
    return Sortie({"ordres": res, "registres_cherches": e.registres_cherches}, alertes=["Aucun de ces ordres ne décrit la prise de vue : ils ne donnent aucune antériorité."] if sans else [])


class Parente(Entree):
    vue: str = Field(title="Vue")
    parente: str = Field(title="Vue d'origine")
    genre: Literal["doublon", "recadrage", "inversion"] = Field(title="Relation")
    indice: str = Field(min_length=3, title="Indice")


class Cadrage(Entree):
    vue: str = Field(title="Vue")
    objet: str = Field(min_length=2, title="Objet")
    visibilite: Literal["visible", "zone_non_visible", "masque"] = Field(title="Dans cette vue")
    passage: str | None = Field(None, title="Où, sur l'image", description="Zone de l'image où l'objet se voit", json_schema_extra=C)


class Parentes(Entree):
    parentes: list[Parente] = Field(default=[], title="Doublons, recadrages, inversions")
    cadrages: list[Cadrage] = Field(default=[], title="Ce que le cadrage couvre")


@operation("M25.3", Parentes)
def parentes(op: Op, e: Parentes) -> Sortie:
    ids = _ids(op)
    if not e.parentes and not e.cadrages:
        raise EnAttente("Comparez les vues entre elles ou indiquez ce que chaque cadrage couvre.")
    mere = {}
    for p in e.parentes:
        if p.vue not in ids or p.parente not in ids or p.vue == p.parente:
            raise Invalide(f"Parenté invalide : {p.vue}.")
        mere[p.vue] = p.parente
    for v in mere:
        x, vus = v, set()
        while x in mere:
            if x in vus:
                raise Invalide(f"Parenté circulaire autour de {v}.")
            vus.add(x)
            x = mere[x]
    if inc := [c.vue for c in e.cadrages if c.vue not in ids]:
        raise Invalide(f"Vue inconnue : {inc[0]}.")
    return Sortie({"parentes": [p.model_dump() for p in e.parentes], "cadrages": [{**c.model_dump(), "passage": op.citer(c.passage)["ref"] if c.passage else None} for c in e.cadrages], "vues": len(ids), "prises_distinctes": len(ids) - len(mere)},
                  alertes=[f"{c.vue} : « {c.objet} » est hors champ, la vue n'en dit rien." for c in e.cadrages if c.visibilite == "zone_non_visible"])


class Etat(Entree):
    vue: str = Field(title="Vue")
    etat: str = Field(min_length=1, title="État observé")


class Mobile(Entree):
    objet: str = Field(min_length=2, title="Objet mobile")
    etats: list[Etat] = Field(min_length=2, title="États observés")


class Reperes(Entree):
    fixes: list[str] = Field(min_length=1, title="Repères fixes communs")
    mobiles: list[Mobile] = Field(min_length=1, title="Objets mobiles")


def _ordre(op: Op, ids: dict, ajouts: list[dict] = ()) -> dict:
    s2, s3 = op.art.sortie(2) or {"ordres": []}, op.art.sortie(3) or {"parentes": []}
    ant = [{"avant": a, "apres": b, "justification": o["citation"]} for o in s2["ordres"] if o["vaut_anteriorite"] for a, b in zip(o["suite"], o["suite"][1:])]
    return calculer(ordres.ordonner, list(ids), [*ant, *ajouts], [[p["parente"], p["vue"]] for p in s3["parentes"]])


@operation("M25.4", Reperes)
def reperes(op: Op, e: Reperes) -> Sortie:
    ids = _ids(op)
    o = _ordre(op, ids)
    if o["cycles"]:
        raise EnAttente("L'ordre des vues est contradictoire : corrigez M25.2 avant d'encadrer un changement.")
    res = []
    for m in e.mobiles:
        if inc := [x.vue for x in m.etats if x.vue not in ids]:
            raise Invalide(f"Vue inconnue : {inc[0]}.")
        ch = []
        for x in m.etats:
            for y in m.etats:
                if x.etat.casefold() != y.etat.casefold() and ordres.relation(o, x.vue, y.vue) == "avant" and not any(
                        ordres.relation(o, x.vue, z.vue) == "avant" and ordres.relation(o, z.vue, y.vue) == "avant" for z in m.etats):
                    ch.append({"dernier_avant": x.vue, "etat_avant": x.etat, "premier_apres": y.vue, "etat_apres": y.etat})
        libres = [[x.vue, y.vue] for i, x in enumerate(m.etats) for y in m.etats[i + 1:] if x.etat.casefold() != y.etat.casefold() and ordres.relation(o, x.vue, y.vue) == "non_etabli"]
        res.append({"objet": m.objet, "changements": ch, "sens_inconnu": libres})
    return Sortie({"fixes": e.fixes, "mobiles": res}, alertes=[f"{r['objet']} : état différent entre {a} et {b}, sans ordre établi entre ces vues." for r in res for a, b in r["sens_inconnu"]])


class Raccord(Entree):
    avant: str = Field(title="Vue antérieure")
    apres: str = Field(title="Vue postérieure")
    justification: str = Field(min_length=5, title="Ce qui l'établit")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Ordonner(Entree):
    raccords: list[Raccord] = Field(default=[], title="Raccords entre séries")
    resoudrait: str = Field(min_length=3, title="Vue intermédiaire ou registre qui résoudrait l'ordre")


@operation("M25.5", Ordonner)
def ordonner(op: Op, e: Ordonner) -> Sortie:
    ids = _ids(op)
    o = _ordre(op, ids, [{"avant": r.avant, "apres": r.apres, "justification": f"{r.justification} ({op.citer(r.citation)['ref']})"} for r in e.raccords])
    code = op.calcul("ordres", ordres.VERSION, {"vues": list(ids), "raccords": [r.model_dump() for r in e.raccords]}, o, "Ordre des vues")
    cyc = o["cycles"]
    return Sortie({"calcul": code, **{k: o[k] for k in ("statut", "classes", "chaines", "sans_ordre", "relations", "cycles", "instants")}, "resoudrait": e.resoudrait},
                  "partielle" if cyc else "realisee", "Ordre contradictoire : " + " ; ".join(" puis ".join(c) for c in cyc) if cyc else "",
                  [f"{len(o['chaines'])} séries sans raccord entre elles."] if len(o["chaines"]) > 1 else [])


@vues("M25")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": "Registre", "colonnes": ["Vue", "Série", "Numéro", "Cote", "Date déclarée", "Support"], "lignes": [[f"{v['id']} : {v['libelle']}", v["serie"], v["numero"], v["cote"], v["date_declaree"], {"ref": v["support"]}] for v in s1["vues"]]})
    if cadrages := (art.sortie(3) or {}).get("cadrages"):
        dire = {"visible": "visible", "zone_non_visible": "hors champ", "masque": "masqué"}
        res.append({"type": "tableau", "titre": "Ce que chaque vue montre", "colonnes": ["Vue", "Objet", "Dans cette vue", "Où"],
                    "lignes": [[c["vue"], c["objet"], dire[c["visibilite"]], {"ref": c["passage"]} if c.get("passage") else None] for c in cadrages]})
    if s5 := art.sortie(5):
        lib = {v["id"]: v["libelle"] for v in s1["vues"]}
        par = (art.sortie(3) or {"parentes": []})["parentes"]
        res.append({"type": "graphe", "titre": "Ordre établi", "noeuds": [{"id": i, "libelle": f"{i} : {t}", "type": "vue"} for i, t in lib.items()],
                    "aretes": [{"de": r["avant"], "vers": r["apres"], "libelle": "avant", "type": "anteriorite"} for r in s5["relations"]] + [{"de": p["parente"], "vers": p["vue"], "libelle": p["genre"], "type": "derive"} for p in par]})
        res.append({"type": "liste", "titre": "Sans ordre relatif établi", "elements": [" et ".join(p) for p in s5["sans_ordre"]] or ["Aucune paire"]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Changements encadrés", "colonnes": ["Objet", "Dernier état antérieur", "Premier état postérieur"],
                    "lignes": [[m["objet"], f"{c['etat_avant']} ({c['dernier_avant']})", f"{c['etat_apres']} ({c['premier_apres']})"] for m in s4["mobiles"] for c in m["changements"]]})
    return res
