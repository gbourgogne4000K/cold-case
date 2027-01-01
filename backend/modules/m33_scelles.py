"""M33 • Raccorder les scellés aux rapports. Un résultat ne vaut que pour la fraction examinée, jamais pour sa voisine."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile, avant

C = {"widget": "citation"}
Id = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant court")
NIVEAUX = ("objet", "zone", "prelevement", "fraction")


class Noeud(Entree):
    id: str = Id
    niveau: Literal["objet", "zone", "prelevement", "fraction"] = Field(title="Niveau")
    parent: str | None = Field(None, title="Contenu dans")
    libelle: str = Field(min_length=2, title="Libellé")
    face: str | None = Field(None, title="Face", description="Interne, externe…")
    conditionnement: str | None = Field(None, title="Conditionnement")
    cotes: dict[str, str] = Field(default={}, title="Cotes", description="Une par organisme, sans les fusionner")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Raccorder(Entree):
    noeuds: list[Noeud] = Field(min_length=1, title="Objets, zones, prélèvements et fractions")


@operation("M33.1", Raccorder)
def raccorder(op: Op, e: Raccorder) -> Sortie:
    ns = {n.id: n for n in e.noeuds}
    if len(ns) != len(e.noeuds):
        raise Invalide("Deux éléments portent le même identifiant.")
    res, cotes = [], {}
    for n in e.noeuds:
        if (n.niveau == "objet") != (n.parent is None):
            raise Invalide(f"« {n.libelle} » : seul un objet n'a pas de parent.")
        if n.parent:
            if n.parent not in ns:
                raise Invalide(f"Parent inconnu : {n.parent}.")
            if NIVEAUX.index(ns[n.parent].niveau) >= NIVEAUX.index(n.niveau):
                raise Invalide(f"« {n.libelle} » ({n.niveau}) ne peut pas être contenu dans un élément de niveau {ns[n.parent].niveau}.")
        for org, cote in n.cotes.items():
            cotes.setdefault((org, cote), []).append(n.id)
        res.append({**n.model_dump(), "citation": op.citer(n.citation)["ref"]})
    doubles = [{"organisme": o, "cote": c, "elements": v} for (o, c), v in cotes.items() if len(v) > 1]
    racine = next(n.libelle for n in e.noeuds if n.niveau == "objet")
    return Sortie({"noeuds": res, "cotes_partagees": doubles}, alertes=[f"La cote {d['cote']} ({d['organisme']}) désigne plusieurs éléments : correspondance à départager." for d in doubles], titre=f"Scellé : {racine}")


def _noeuds(op: Op) -> dict[str, dict]:
    return {n["id"]: n for n in op.section(1)["noeuds"]}


class Transfert(Entree):
    element: str = Field(title="Élément")
    date: DateCivile | None = Field(None, title="Date")
    de: str | None = Field(None, title="Remis par", description="Fonction ou service. Vide si non documenté")
    a: str | None = Field(None, title="Reçu par")
    etat: str | None = Field(None, title="État déclaré")
    lieu: str | None = Field(None, title="Lieu")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Transferts(Entree):
    transferts: list[Transfert] = Field(default=[], title="Transferts documentés")
    aucun: bool = Field(default=False, title="Aucun transfert documenté")


@operation("M33.2", Transferts)
def transferts(op: Op, e: Transferts) -> Sortie:
    ns = _noeuds(op)
    if not e.transferts and not e.aucun:
        raise EnAttente("Relevez les transferts, ou indiquez qu'aucun n'est documenté.")
    res, lacunes = [], [] if e.transferts else ["Aucun transfert documenté."]
    for t in e.transferts:
        if t.element not in ns:
            raise Invalide(f"Élément inconnu : {t.element}.")
        d = {**t.model_dump(), "citation": op.citer(t.citation)["ref"]}
        if man := [x for x, v in (("date", t.date), ("remettant", t.de), ("destinataire", t.a), ("état", t.etat), ("lieu", t.lieu)) if not v]:
            lacunes.append(f"{ns[t.element]['libelle']} : {', '.join(man)} non documenté(s).")
        res.append(d)
    for i in {t["element"] for t in res}:
        suite = [t for t in res if t["element"] == i]
        for x, y in zip(suite, suite[1:]):
            if x["date"] and y["date"] and avant(y["date"], x["date"]):
                raise Invalide(f"{ns[i]['libelle']} : les transferts ne sont pas dans l'ordre des dates.")
            if x["a"] and y["de"] and x["a"].casefold() != y["de"].casefold():
                lacunes.append(f"{ns[i]['libelle']} : rupture entre « {x['a']} » et « {y['de']} », cause inconnue.")
    return Sortie({"transferts": res, "lacunes": lacunes}, "partielle" if lacunes else "realisee", " ".join(lacunes))


class Reference(Entree):
    id: str = Id
    rapport: str = Field(title="Passage du rapport qui cite l'élément", json_schema_extra=C)
    cote_citee: str = Field(min_length=1, title="Cote telle qu'écrite")
    organisme: str = Field(min_length=1, title="Organisme de cette cote")
    affectations: list[str] = Field(min_length=1, title="Éléments auxquels elle peut correspondre")
    appui: str | None = Field(None, title="Plan, photo ou tableau qui tranche", json_schema_extra=C)


class References(Entree):
    references: list[Reference] = Field(min_length=1, title="Références des rapports")


@operation("M33.3", References)
def references(op: Op, e: References) -> Sortie:
    ns = _noeuds(op)
    res = []
    for r in e.references:
        for a in r.affectations:
            if a not in ns:
                raise Invalide(f"Élément inconnu : {a}.")
        connues = [n["id"] for n in ns.values() if n["cotes"].get(r.organisme) == r.cote_citee]
        if len(r.affectations) == 1 and not r.appui and connues != r.affectations:
            raise Invalide(f"La cote {r.cote_citee} ne désigne pas clairement « {ns[r.affectations[0]]['libelle']} » : citez la pièce qui tranche, ou gardez toutes les affectations possibles.")
        niveau = ns[r.affectations[0]]["niveau"]
        res.append({**r.model_dump(), "rapport": op.citer(r.rapport)["ref"], "appui": op.citer(r.appui)["ref"] if r.appui else None, "ambigue": len(set(r.affectations)) > 1,
                    "porte_sur": "objet entier" if niveau == "objet" else f"partie ({niveau})"})
    return Sortie({"references": res}, alertes=[f"{r['cote_citee']} : plusieurs affectations maintenues." for r in res if r["ambigue"]])


class Examen(Entree):
    id: str = Id
    reference: str = Field(title="Référence", description="Identifiant de M33.3")
    demande_le: DateCivile | None = Field(None, title="Demandé le")
    execute_le: DateCivile | None = Field(None, title="Exécuté le")
    signe_le: DateCivile | None = Field(None, title="Résultat signé le")
    resultat: str | None = Field(None, title="Résultat signé, tel qu'écrit")
    citation: str | None = Field(None, title="Passage du résultat", json_schema_extra=C)
    consommation: Literal["totale", "partielle", "nulle", "non_precisee"] = Field("non_precisee", title="Consommation du prélèvement")
    corrige: str | None = Field(None, title="Corrige l'examen")


class Examens(Entree):
    examens: list[Examen] = Field(min_length=1, title="Examens successifs")


def _descend(ns: dict, i: str, j: str) -> bool:
    while j:
        if i == j:
            return True
        j = ns[j]["parent"]
    return False


@operation("M33.4", Examens)
def examens(op: Op, e: Examens) -> Sortie:
    ns, refs = _noeuds(op), {r["id"]: r for r in op.section(3)["references"]}
    ids = {x.id for x in e.examens}
    res, epuises, alertes = [], {}, []
    dates = [x for x in e.examens if x.execute_le]
    for x in e.examens:
        if x.reference not in refs:
            raise Invalide(f"Référence inconnue : {x.reference}.")
        if x.resultat and not (x.citation and x.signe_le):
            raise Invalide(f"{x.id} : un résultat doit être signé, daté et cité. Sinon, l'examen est seulement demandé ou exécuté.")
        if x.corrige and x.corrige not in ids:
            raise Invalide(f"{x.id} corrige un examen inconnu.")
        r = refs[x.reference]
        cible = r["affectations"]
        if x.consommation == "totale" and not x.execute_le:
            raise Invalide(f"{x.id} : une consommation totale suppose un examen exécuté et daté.")
        if x.consommation == "totale" and not r["ambigue"]:
            epuises.setdefault(cible[0], []).append(x)
        if x.consommation == "non_precisee" and x.execute_le:
            alertes.append(f"{x.id} : quantité restante non précisée, à confirmer par le dépositaire.")
        res.append({**x.model_dump(), "citation": op.citer(x.citation)["ref"] if x.citation else None, "etat": "résultat signé" if x.resultat else "exécuté" if x.execute_le else "demandé", "affectations": cible})
    # L'ordre des faits compte, pas celui de la saisie. Consommer un prélèvement consomme aussi ses fractions non encore séparées.
    for x in dates:
        r = refs[x.reference]
        if r["ambigue"]:
            continue
        for c, y in ((c, y) for c, ys in epuises.items() for y in ys):
            if y.id != x.id and _descend(ns, c, r["affectations"][0]):
                ordre = avant(y.execute_le, x.execute_le)
                if ordre:
                    raise Invalide(f"{ns[c]['libelle']} a été entièrement consommé par l'examen {y.id} ({y.execute_le}) : l'examen {x.id} ({x.execute_le}) porte sur une matière qui n'existait plus. Une fraction mise à part avant se déclare comme un prélèvement distinct.")
                if ordre is None:
                    alertes.append(f"{x.id} et {y.id} : à cette précision de date, on ne sait pas lequel a précédé la consommation totale.")
    remplaces = {x["corrige"] for x in res if x["corrige"]}
    couverture = []
    for n in ns.values():
        directs = [x for x in res if x["resultat"] and x["id"] not in remplaces and n["id"] in x["affectations"]]
        couverture.append({"element": n["id"], "libelle": n["libelle"], "niveau": n["niveau"], "resultats": [{"examen": x["id"], "resultat": x["resultat"], "citation": x["citation"], "ambigu": len(x["affectations"]) > 1} for x in directs],
                           "constat": "résultat documenté" if directs else "sans résultat documenté"})
    return Sortie({"examens": res, "couverture": couverture, "remplaces": sorted(remplaces)}, alertes=alertes)


class Exigence(Entree):
    conclusion: str = Field(min_length=5, title="Conclusion envisagée")
    reference: str = Field(title="Référence dont elle dépend")
    suppose: str | None = Field(None, title="Élément supposé")


class Suspendre(Entree):
    conclusions: list[Exigence] = Field(default=[], title="Conclusions qui dépendent d'une affectation")


@operation("M33.5", Suspendre)
def suspendre(op: Op, e: Suspendre) -> Sortie:
    refs = {r["id"]: r for r in op.section(3)["references"]}
    res = []
    for c in e.conclusions:
        if c.reference not in refs:
            raise Invalide(f"Référence inconnue : {c.reference}.")
        r = refs[c.reference]
        if c.suppose and c.suppose not in r["affectations"]:
            raise Invalide(f"{c.reference} n'est jamais affectée à « {c.suppose} » : ce résultat ne se transpose pas à un autre élément.")
        res.append({**c.model_dump(), "statut": "suspendue" if r["ambigue"] else "peut être examinée", "affectations": r["affectations"]})
    return Sortie({"ambigues": [r["id"] for r in refs.values() if r["ambigue"]], "conclusions": res},
                  alertes=[f"« {c['conclusion']} » est suspendue : l'équivalence n'est pas établie." for c in res if c["statut"] == "suspendue"])


@vues("M33")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "graphe", "titre": "De l'objet à la fraction", "noeuds": [{"id": n["id"], "libelle": n["libelle"] + (f", face {n['face']}" if n["face"] else ""), "type": n["niveau"], "ref": n["citation"]} for n in s1["noeuds"]],
                    "aretes": [{"de": n["parent"], "vers": n["id"], "libelle": "", "type": "contient"} for n in s1["noeuds"] if n["parent"]]})
        orgs = sorted({o for n in s1["noeuds"] for o in n["cotes"]})
        if orgs:
            res.append({"type": "tableau", "titre": "Cotes par organisme", "colonnes": ["Élément", *orgs], "lignes": [[n["libelle"], *(n["cotes"].get(o) for o in orgs)] for n in s1["noeuds"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Résultats par élément", "colonnes": ["Élément", "Constat", "Résultat", "Passage"],
                    "lignes": [[c["libelle"], c["constat"], x["resultat"] + (" (affectation incertaine)" if x["ambigu"] else ""), {"ref": x["citation"]}] if x else [c["libelle"], c["constat"], None, None] for c in s4["couverture"] for x in (c["resultats"] or [None])]})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "Transferts", "colonnes": ["Élément", "Date", "De", "À", "Passage"], "lignes": [[t["element"], t["date"], t["de"], t["a"], {"ref": t["citation"]}] for t in s2["transferts"]]})
        res.append({"type": "liste", "titre": "Ruptures et lacunes", "elements": s2["lacunes"] or ["Aucune relevée"]})
    return res
