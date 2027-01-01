"""M42 • Mesurer la fragilité des conclusions : variantes isolées, retrait d'une famille, seuil et exemple à la frontière."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import sensibilite, trajets
from backend.analysis.exact import Exact, exact, rendre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules import cadre
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import calculer
from backend.modules.reserves import Levee, exiger, lisible, nuancer

Bornes = dict


class Param(Entree):
    nom: str = Field(pattern=r"^[a-z0-9_]{1,40}$", title="Nom court")
    chemin: Literal["depart.min", "depart.max", "duree.min", "duree.max", "arrivee.min", "arrivee.max", "decalage_arrivee", "decalage_depart"] = Field(title="Paramètre")
    statut: Literal["documente", "adopte"] = Field(title="Documenté ou adopté pour calculer")
    variation_min: Exact = Field(title="Variation minimale (s)")
    variation_max: Exact = Field(title="Variation maximale (s)")


class Conclusion(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{1,40}$", title="Identifiant court")
    texte: str = Field(min_length=5, title="Conclusion")
    suffisants: list[list[str]] = Field(min_length=1, title="Ensembles d'appuis suffisants", description="Codes A, G, E, CALC ou identifiant d'une autre conclusion", json_schema_extra={"objets": ["A", "G", "E", "CALC"]})
    conditions: list[str] = Field(default=[], title="Conditions dont elle dépend", description="Recopiez ici, telle quelle, chaque réserve portée par un calcul cité")
    reserves_levees: list[Levee] = Field(default=[], title="Réserves de calcul levées", description="Celles qui ne tiennent plus, avec le motif")


class Reference(Entree):
    trajet: str | None = Field(None, title="Fiche de trajet", description="M20-01, lue à sa révision courante", json_schema_extra={"fiches": ["M20"]})
    parametres: list[Param] = Field(default=[], title="Paramètres et bornes")
    conclusions: list[Conclusion] = Field(default=[], title="Conclusions et appuis")


def _bornes(op: Op, code: str) -> tuple[dict, list[dict]]:
    """Bornes du trajet à sa révision courante, avec les réserves qui les suivent."""
    art = cadre.lire(op.ctx, code)
    if art.module != "M20" or not art.sortie(1):
        raise Invalide(f"{code} n'est pas une fiche de trajet renseignée.")
    op.dependre(code, "calcul")
    b = art.sortie(1)["bornes"]
    return {k: dict(b[k]) for k in ("depart", "duree", "arrivee")}, art.sortie(1).get("reserves", [])


def _verdict(d: dict, reserves: list[dict]) -> str:
    v = trajets.fenetre(d)["verdict"]
    return "indetermine" if v == "non_tranche" else nuancer(v, any(r["approche"] for r in reserves))


def _decaler(d: dict, chemin: str, v) -> dict:
    ch = {"decalage_arrivee": ("arrivee.min", "arrivee.max"), "decalage_depart": ("depart.min", "depart.max")}.get(chemin, (chemin,))
    modifs = {}
    for c in ch:
        a, b = c.split(".")
        if d[a].get(b) in (None, "libre"):
            raise ValueError(f"{c} n'a pas de valeur à faire varier")
        modifs[c] = rendre(exact(d[a][b]) + exact(v))
    return sensibilite.variante(d, modifs)


@operation("M42.1", Reference)
def reference(op: Op, e: Reference) -> Sortie:
    if not e.trajet and not e.conclusions:
        raise EnAttente("Choisissez une fiche de trajet ou des conclusions à éprouver.")
    if len({p.nom for p in e.parametres}) != len(e.parametres) or len({c.id for c in e.conclusions}) != len(e.conclusions):
        raise Invalide("Un nom de paramètre ou de conclusion est répété.")
    for p in e.parametres:
        if not e.trajet:
            raise Invalide("Un paramètre à faire varier suppose une fiche de trajet.")
        if exact(p.variation_max) < exact(p.variation_min):
            raise Invalide(f"{p.nom} : bornes de variation inversées.")
    ids = {c.id for c in e.conclusions}
    for c in e.conclusions:
        for a in {x for ens in c.suffisants for x in ens} - ids:
            op.objet(a)
    suivies = {c.id: exiger(op, f"« {c.texte} »", sorted({x for ens in c.suffisants for x in ens} - ids), [c.texte, *c.conditions], c.reserves_levees) for c in e.conclusions}
    b, res = _bornes(op, e.trajet) if e.trajet else (None, [])
    return Sortie({**e.model_dump(mode="json"), "bornes": b, "reserves": [r["texte"] for r in res], "reserves_des_conclusions": suivies, "verdict": calculer(_verdict, b, res) if b else None, "documentes": [p.nom for p in e.parametres if p.statut == "documente"], "adoptes": [p.nom for p in e.parametres if p.statut == "adopte"]}, titre="Fragilité des conclusions")


class Retirer(Entree):
    retraits: list[list[str]] = Field(min_length=1, title="Groupes à retirer, un essai par groupe", description="Une famille G retire aussi ses reprises", json_schema_extra={"objets": ["A", "G", "E", "CALC"]})


@operation("M42.2", Retirer)
def retirer(op: Op, e: Retirer) -> Sortie:
    s1 = op.section(1)
    if not s1["conclusions"]:
        raise EnAttente("Décrivez les conclusions et leurs appuis en M42.1.")
    concl = {c["id"]: c["suffisants"] for c in s1["conclusions"]}
    codes = {a for ens in concl.values() for x in ens for a in x} - set(concl)
    fam = {a: op.objet(a).donnees.get("famille") for a in codes if a[0] == "A"}
    res = []
    for g in e.retraits:
        for x in g:
            op.objet(x)
        tous = set(g) | {a for a, f in fam.items() if f in g}
        res.append({"retire": g, "avec_les_reprises": sorted(tous - set(g)), **calculer(sensibilite.retirer_groupe, concl, tous)})
    return Sortie({"essais": res}, alertes=[f"Sans {', '.join(r['retire'])} : {', '.join(r['perdues'])} ne tient plus." for r in res if r["perdues"]])


class Varier(Entree):
    ordre_ou_etat: list[str] = Field(default=[], title="Autres points ouverts à varier à la main", description="Ordre, état des lieux, mode de dépôt, identité d'objet")


@operation("M42.3", Varier)
def varier(op: Op, e: Varier) -> Sortie:
    s1 = op.section(1)
    if not s1["parametres"]:
        raise EnAttente("Aucun paramètre borné en M42.1.")
    (b, reserves), res = _bornes(op, s1["trajet"]), []
    ref = calculer(_verdict, b, reserves)
    for p in s1["parametres"]:
        vs = []
        for v in dict.fromkeys((p["variation_min"], "0", p["variation_max"])):
            try:
                vs.append({"variation": v, "verdict": _verdict(_decaler(b, p["chemin"], v), reserves)})
            except ValueError as err:
                vs.append({"variation": v, "verdict": "indetermine", "motif": str(err)})
        res.append({"parametre": p["nom"], "essais": vs, "classement": sensibilite.classer(ref, [x["verdict"] for x in vs])})
    return Sortie({"reference": ref, "parametres": res, "reserves": [r["texte"] for r in reserves], "points_a_varier_a_la_main": e.ordre_ou_etat}, "partielle" if e.ordre_ou_etat else "realisee",
                  "Points ouverts à éprouver dans M19, M21, M30 ou M34 : " + ", ".join(e.ordre_ou_etat) if e.ordre_ou_etat else "")


class Combiner(Entree):
    parametre: str = Field(title="Paramètre dont on cherche le seuil")
    combinaisons: list[dict[str, Exact]] = Field(default=[], title="Changements combinés plausibles", description="Variation par paramètre")


@operation("M42.4", Combiner)
def combiner(op: Op, e: Combiner) -> Sortie:
    s1 = op.section(1)
    ps = {p["nom"]: p for p in s1["parametres"]}
    if e.parametre not in ps:
        raise Invalide(f"Paramètre inconnu : {e.parametre}.")
    (b, reserves), p = _bornes(op, s1["trajet"]), ps[e.parametre]
    lev = {"decalage_arrivee": {"arrivee.min": 1, "arrivee.max": 1}, "decalage_depart": {"depart.min": 1, "depart.max": 1}}.get(p["chemin"], {p["chemin"]: 1})
    s = calculer(trajets.seuil, b, lev)
    s["verdict_actuel"] = nuancer(s["verdict_actuel"], any(r["approche"] for r in reserves))
    lo, hi = exact(p["variation_min"]), exact(p["variation_max"])
    dans = [x for x in (s["bascule_haut"], s["bascule_bas"]) if x is not None and lo <= exact(x) <= hi]
    temoin = avant_ = None
    if dans:
        t = min(dans, key=lambda x: abs(exact(x)))
        temoin = {"variation": t, **{k: v for k, v in trajets.fenetre(_decaler(b, p["chemin"], t)).items() if k in ("verdict", "temoin", "deficit")}}
        temoin["verdict"] = nuancer(temoin["verdict"], any(r["approche"] for r in reserves))
        pas = 1 if exact(t) > 0 else -1
        avant_ = {"variation": rendre(exact(t) - pas), "verdict": _verdict(_decaler(b, p["chemin"], exact(t) - pas), reserves), "deficit": trajets.fenetre(_decaler(b, p["chemin"], exact(t) - pas))["deficit"]}
    cs = []
    for c in e.combinaisons:
        d = b
        for n, v in c.items():
            if n not in ps:
                raise Invalide(f"Paramètre inconnu : {n}.")
            if not exact(ps[n]["variation_min"]) <= exact(v) <= exact(ps[n]["variation_max"]):
                raise Invalide(f"{n} : variation hors des bornes déclarées.")
            d = calculer(_decaler, d, ps[n]["chemin"], v)
        cs.append({"changements": {n: str(v) for n, v in c.items()}, "verdict": calculer(_verdict, d, reserves)})
    code = op.calcul("sensibilite", sensibilite.VERSION, {"bornes": b, "parametre": p, "combinaisons": [x["changements"] for x in cs]}, {"seuil": s, "temoin": temoin, "combinaisons": cs}, f"Seuil de {e.parametre}", reserves=[r["texte"] for r in reserves])
    return Sortie({"calcul": code, "parametre": e.parametre, "seuil": temoin and temoin["variation"], "a_la_frontiere": temoin, "juste_avant": avant_, "combinaisons": cs},
                  alertes=[] if temoin else ["Aucune bascule dans les bornes déclarées."])


class Classer(Entree):
    pass


@operation("M42.5", Classer)
def classer(op: Op, e: Classer) -> Sortie:
    s1, s2, s3, s4 = op.section(1), op.art.sortie(2), op.art.sortie(3), op.art.sortie(4)
    if not (s2 or s3):
        raise EnAttente("Faites au moins un essai : retrait d'une famille (M42.2) ou variation d'un paramètre (M42.3).")
    res = []
    if s3:
        ver = [x["verdict"] for p in s3["parametres"] for x in p["essais"]] + [c["verdict"] for c in (s4 or {}).get("combinaisons", [])]
        res.append({"conclusion": f"trajet {s1['trajet']} : {lisible(s3['reference'])}", "reserves": s3.get("reserves", []), "classement": sensibilite.classer(s3["reference"], ver), "essais": len(ver)})
    for c in s1["conclusions"]:
        if s2:
            perdue = [", ".join(x["retire"]) for x in s2["essais"] if c["id"] in x["perdues"]]
            deja = any(c["id"] in x["deja_sans_appui"] for x in s2["essais"])
            res.append({"conclusion": c["texte"], "reserves": [r["reserve"] for r in s1.get("reserves_des_conclusions", {}).get(c["id"], []) if r["etat"] == "reprise"], "classement": "indetermine" if deja else "sensible" if perdue else "stable_sur_les_essais", "essais": len(s2["essais"]), "depend_de": perdue})
    return Sortie({"classement": res, "avertissement": "La part de variantes compatibles n'est pas une probabilité."})


@vues("M42")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Solidité sur les essais décrits", "colonnes": ["Conclusion", "Classement", "Essais", "Dépend de", "Sous réserve"], "lignes": [[c["conclusion"], c["classement"].replace("_", " "), c["essais"], " ; ".join(c.get("depend_de", [])), " ; ".join(c.get("reserves", []))] for c in s5["classement"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": f"Variations, référence : {lisible(s3['reference'])}", "colonnes": ["Paramètre", "Variation (s)", "Résultat"], "lignes": [[p["parametre"], x["variation"], {"etat": x["verdict"], "texte": lisible(x["verdict"])}] for p in s3["parametres"] for x in p["essais"]]})
    if (s4 := art.sortie(4)) and s4["seuil"] is not None:
        f = s4["a_la_frontiere"]
        res.append({"type": "calcul", "titre": "Seuil de bascule", "code": s4["calcul"], "entrees": {"paramètre": s4["parametre"]}, "resultat": {"seuil (s)": s4["seuil"], "à la frontière": f["verdict"], "juste avant": s4["juste_avant"]["verdict"]},
                    "phrase": f"À {s4['juste_avant']['variation']} s le résultat est « {lisible(s4['juste_avant']['verdict'])} », à {s4['seuil']} s il devient « {lisible(f['verdict'])} »."})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "Retrait d'un groupe", "colonnes": ["Retiré", "Reprises retirées", "Ne tient plus", "Tient encore"], "lignes": [[", ".join(x["retire"]), ", ".join(x["avec_les_reprises"]), ", ".join(x["perdues"]) or "rien", ", ".join(x["maintenues"])] for x in s2["essais"]]})
    return res
