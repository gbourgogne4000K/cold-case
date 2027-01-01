"""M41 • Défendre la meilleure explication rivale : mêmes critères des deux côtés, asymétries calculées."""
from __future__ import annotations

from fractions import Fraction
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

MOTEUR, VERSION = "tolerances", "1.0"


def _f(x: str) -> Fraction:
    try:
        return Fraction(x.replace(",", "."))
    except (ValueError, ZeroDivisionError):
        raise Invalide(f"Valeur numérique illisible : {x}.") from None


class Privilegiee(Entree):
    aucune_preference: bool = Field(default=False, title="Aucune explication n'est privilégiée")
    privilegiee: str = Field(title="Explication actuellement privilégiée, ou première examinée", json_schema_extra={"widget": "ref:H"})
    rivale: str = Field(title="Rivale à défendre", json_schema_extra={"widget": "ref:H"})
    limites: str = Field(min_length=3, title="Limites de la première")
    constat_genant: str = Field(min_length=3, title="Constat le plus gênant pour elle")
    appui_genant: str | None = Field(None, title="Passage ou élément", json_schema_extra={"widget": "citation", "objets": ["A"]})


@operation("M41.1", Privilegiee)
def privilegiee(op: Op, e: Privilegiee) -> Sortie:
    a, b = op.objet(e.privilegiee, "H"), op.objet(e.rivale, "H")
    if a.code == b.code:
        raise Invalide("La rivale doit être une autre hypothèse.")
    rel = next((r["relation"] for r in a.donnees["relations"] if r["avec"] == b.code), None)
    if rel in ("incluse", "contient"):
        raise Invalide(f"{a.code} et {b.code} sont emboîtées, elles ne sont pas rivales.")
    if e.appui_genant:
        op.citer(e.appui_genant) if ":" in e.appui_genant else op.objet(e.appui_genant)
    return Sortie({**e.model_dump(), "relation": rel or "non établie"}, "realisee" if e.appui_genant else "partielle",
                  "" if e.appui_genant else "Le constat gênant n'est rattaché à aucune pièce.", titre=f"{b.code} face à {a.code}")


class Contrainte(Entree):
    critere: str = Field(min_length=2, title="Critère", description="Par exemple : marge horaire, nombre de sources")
    unite: str = Field(min_length=1, title="Unité")
    privilegiee: str = Field(title="Valeur appliquée à la première")
    rivale: str = Field(title="Valeur appliquée à la rivale")
    raison: str | None = Field(None, title="Raison documentée d'un écart", json_schema_extra={"widget": "citation"})


class Rivale(Entree):
    version: str = Field(min_length=20, title="Meilleure version cohérente de la rivale", json_schema_extra={"widget": "texte_long"})
    contraintes: list[Contrainte] = Field(min_length=1, title="Contraintes appliquées aux deux")
    auxiliaires_privilegiee: list[str] = Field(default=[], title="Hypothèses auxiliaires de la première")
    auxiliaires_rivale: list[str] = Field(default=[], title="Hypothèses auxiliaires de la rivale")


@operation("M41.2", Rivale)
def rivale(op: Op, e: Rivale) -> Sortie:
    op.section(1)
    asym = []
    for c in e.contraintes:
        if _f(c.privilegiee) != _f(c.rivale):
            raison = op.citer(c.raison)["ref"] if c.raison else None
            asym.append({"critere": c.critere, "unite": c.unite, "privilegiee": c.privilegiee, "rivale": c.rivale, "raison": raison, "justifiee": raison is not None})
    nues = [a["critere"] for a in asym if not a["justifiee"]]
    return Sortie({**e.model_dump(), "asymetries": asym}, "partielle" if nues else "realisee",
                  "Traitement inégal sans raison documentée : " + ", ".join(nues) if nues else "",
                  [f"La première s'appuie sur {len(e.auxiliaires_privilegiee)} hypothèse(s) auxiliaire(s), la rivale sur {len(e.auxiliaires_rivale)}."])


class Decharge(Entree):
    element: str = Field(title="Élément à décharge", description="Passage ou assertion", json_schema_extra={"widget": "citation", "objets": ["A"]})
    genre: Literal["fait_disculpant", "alibi_partiel", "document_contraire"] = Field(title="Genre")
    portee: str = Field(min_length=5, title="Portée exacte")
    couvre: str = Field(min_length=3, title="Période ou acte couvert")


class Decharges(Entree):
    elements: list[Decharge] = Field(default=[], title="Éléments à décharge")
    recherches: list[str] = Field(default=[], title="Recherches faites, même sans résultat")


@operation("M41.3", Decharges)
def decharges(op: Op, e: Decharges) -> Sortie:
    op.section(1)
    if not e.elements and not e.recherches:
        raise EnAttente("La recherche à décharge doit être faite et consignée, même sans résultat.")
    res = [{**x.model_dump(), "ref": op.citer(x.element)["ref"] if ":" in x.element else op.objet(x.element).code} for x in e.elements]
    if not res:
        op.lister("A")
    return Sortie({"elements": res, "recherches": e.recherches}, alertes=[] if res else ["Aucun élément trouvé dans le corpus accessible : ce n'est pas une preuve d'absence."])


class Mesure(Entree):
    critere: str = Field(title="Critère", description="Repris de M41.2")
    requis: str = Field(title="Valeur nécessaire à la faisabilité")
    disponible_privilegiee: str = Field(title="Valeur disponible pour la première, avant tolérance")
    disponible_rivale: str = Field(title="Valeur disponible pour la rivale, avant tolérance")


class Inverser(Entree):
    mesures: list[Mesure] = Field(default=[], title="Critères à recalculer avec des tolérances communes")
    anomalies: list[str] = Field(default=[], title="Anomalies retenues d'un seul côté")


def tolerances(requis: Fraction, dispo: Fraction, tol: Fraction) -> dict:
    manque = requis - (dispo + tol)
    return {"tolerance": str(tol), "compatible": manque <= 0, "deficit": str(max(manque, Fraction(0)))}


@operation("M41.4", Inverser)
def inverser(op: Op, e: Inverser) -> Sortie:
    s2 = op.section(2)
    contr = {c["critere"]: c for c in s2["contraintes"]}
    a_refaire = [a["critere"] for a in s2["asymetries"] if not a["justifiee"]]
    res = []
    for m in e.mesures:
        if m.critere not in contr:
            raise Invalide(f"Critère inconnu : {m.critere}.")
        c, req = contr[m.critere], _f(m.requis)
        dp, dr, tp, tr = _f(m.disponible_privilegiee), _f(m.disponible_rivale), _f(c["privilegiee"]), _f(c["rivale"])
        initial = {"privilegiee": tolerances(req, dp, tp), "rivale": tolerances(req, dr, tr)}
        communs = [{"privilegiee": tolerances(req, dp, t), "rivale": tolerances(req, dr, t)} for t in dict.fromkeys((tp, tr))]
        r = {"critere": m.critere, "unite": c["unite"], "initial": initial, "communs": communs,
             "change": any(x[k]["compatible"] != initial[k]["compatible"] for x in communs for k in ("privilegiee", "rivale"))}
        r["calcul"] = op.calcul(MOTEUR, VERSION, {**m.model_dump(), "tolerances": [str(tp), str(tr)]}, {"initial": initial, "communs": communs})
        res.append(r)
    restent = [c for c in a_refaire if c not in {m.critere for m in e.mesures}]
    return Sortie({"recalculs": res, "anomalies_a_inverser": e.anomalies, "asymetries_sans_recalcul": restent}, "partielle" if restent else "realisee",
                  "Recalcul à tolérance commune manquant : " + ", ".join(restent) if restent else "",
                  [f"{r['critere']} : le résultat change quand la même tolérance est appliquée aux deux." for r in res if r["change"]])


class Contre(Entree):
    contre_conclusion: str = Field(min_length=20, title="Contre-conclusion la plus solide", json_schema_extra={"widget": "texte_long"})
    test: str = Field(title="Test qui ferait revenir sur l'une ou l'autre lecture", json_schema_extra={"widget": "ref:T"})
    objection_conservee: str | None = Field(None, title="Objection non résolue à garder")


@operation("M41.5", Contre)
def contre(op: Op, e: Contre) -> Sortie:
    s1 = op.section(1)
    op.section(3)
    t = op.objet(e.test, "T")
    if not {s1["privilegiee"], s1["rivale"]} <= set(t.donnees["hypotheses"]):
        raise Invalide(f"{e.test} ne porte pas sur {s1['privilegiee']} et {s1['rivale']}.")
    return Sortie({**e.model_dump(), "desaccord": "conservé" if e.objection_conservee else "aucun signalé"})


@vues("M41")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": "Les deux lectures", "colonnes": ["Première examinée", "Rivale", "Constat gênant"], "lignes": [[{"ref": s1["privilegiee"]}, {"ref": s1["rivale"]}, s1["constat_genant"]]]})
    if s2 := art.sortie(2):
        asym = {a["critere"]: a for a in s2["asymetries"]}
        res.append({"type": "tableau", "titre": "Mêmes critères ?", "colonnes": ["Critère", "Première", "Rivale", "Traitement"],
                    "lignes": [[f"{c['critere']} ({c['unite']})", c["privilegiee"], c["rivale"],
                                "égal" if c["critere"] not in asym else {"ref": asym[c["critere"]]["raison"]} if asym[c["critere"]]["justifiee"] else {"etat": "ecart", "texte": "inégal, sans raison"}] for c in s2["contraintes"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "À décharge", "colonnes": ["Élément", "Genre", "Portée", "Couvre"], "lignes": [[{"ref": x["ref"]}, x["genre"].replace("_", " "), x["portee"], x["couvre"]] for x in s3["elements"]]})
    if s4 := art.sortie(4):
        oui = lambda r: "compatible" if r["compatible"] else f"déficit {r['deficit']}"  # noqa: E731
        res.append({"type": "tableau", "titre": "Recalcul à tolérance commune", "colonnes": ["Critère", "Tolérances", "Première", "Rivale"],
                    "lignes": [x for r in s4["recalculs"] for x in [[r["critere"], "initiales", oui(r["initial"]["privilegiee"]), oui(r["initial"]["rivale"])],
                                                                 *([r["critere"], f"commune, {c['rivale']['tolerance']} {r['unite']}", oui(c["privilegiee"]), oui(c["rivale"])] for c in r["communs"])]]})
    if s5 := art.sortie(5):
        res.append({"type": "texte", "titre": "Contre-conclusion", "paragraphes": [s5["contre_conclusion"], *([f"Objection conservée : {s5['objection_conservee']}"] if s5["objection_conservee"] else [])]})
    return res
