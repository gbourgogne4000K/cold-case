"""X04 • Résoudre une reconstitution à l'envers : des détails observés vers les positions compatibles."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import inverse
from backend.analysis.exact import Exact, exact
from backend.domain import pistes
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import Justifie, appui, calculer


REFERENCE = "cotes de référence"


class Position(Entree):
    nom: str = Field(pattern=r"^[A-Za-z0-9_]{1,20}$", title="Nom")
    x: Exact = Field(title="x (m)")
    y: Exact = Field(title="y (m)")
    z: Exact = Field(title="Hauteur des yeux (m)")


class Grille(Entree):
    x_min: Exact = Field(title="x min (m)")
    x_max: Exact = Field(title="x max (m)")
    y_min: Exact = Field(title="y min (m)")
    y_max: Exact = Field(title="y max (m)")
    pas: Exact = Field(title="Pas (m)")
    hauteur: Exact = Field(title="Hauteur des yeux (m)")


class Obstacle(Justifie):
    nom: str = Field(pattern=r"^[A-Za-z0-9_]{1,30}$", title="Nom")
    x1: Exact = Field(title="x1 (m)")
    y1: Exact = Field(title="y1 (m)")
    x2: Exact = Field(title="x2 (m)")
    y2: Exact = Field(title="y2 (m)")
    forme: Literal["mur", "boite"] | None = Field(None, title="Forme", description="Mur : du premier point au second. Boîte : les deux points sont des coins opposés. Nécessaire si l'obstacle n'est pas aligné sur un axe")
    bas: Exact = Field("0", title="Bas (m)")
    haut: Exact = Field(title="Haut (m)")
    depuis: Exact | None = Field(None, title="Présent depuis (s)", description="Secondes depuis l'origine de la scène")
    jusqu_a: Exact | None = Field(None, title="Présent jusqu'à (s)")


class Variante(Entree):
    nom: str = Field(min_length=1, max_length=60, title="Variante")
    changements: dict[str, Exact] = Field(title="Cotes changées", description="Par exemple ecran.haut = 1,40")
    raison: str = Field(min_length=3, title="Pourquoi cette valeur est soutenable")


class Espace(Entree):
    zone: str = Field(min_length=3, title="Espace étudié")
    positions: list[Position] = Field(default=[], title="Positions candidates")
    grille: Grille | None = Field(None, title="Ou maillage régulier")
    obstacles: list[Obstacle] = Field(default=[], title="Obstacles opaques")
    variantes: list[Variante] = Field(default=[], title="Variantes de cotes incertaines")


@operation("X04.1", Espace)
def espace(op: Op, e: Espace) -> Sortie:
    if bool(e.positions) == bool(e.grille):
        raise Invalide("Donnez des positions candidates ou un maillage, pas les deux.")
    if e.grille:
        g = e.grille
        pts = calculer(inverse.maillage, g.x_min, g.x_max, g.y_min, g.y_max, g.pas, g.hauteur)
    else:
        pts = [{"nom": p.nom, "position": [p.x, p.y, p.z]} for p in e.positions]
        if len({p["nom"] for p in pts}) != len(pts):
            raise Invalide("Deux positions portent le même nom.")
    vs = []
    for o in e.obstacles:
        if exact(o.haut) <= exact(o.bas):
            raise Invalide(f"{o.nom} : hauteur nulle ou négative.")
        mince = exact(o.x1) == exact(o.x2) or exact(o.y1) == exact(o.y2)
        if not mince and o.forme is None:
            raise Invalide(f"{o.nom} : ses deux points ne sont pas alignés sur un axe. Précisez la forme, mur oblique ou boîte pleine.")
        mince = mince or o.forme == "mur"
        d = {"nom": o.nom, "depuis": o.depuis, "jusqu_a": o.jusqu_a, **appui(op, o, o.nom)}
        vs.append({**d, "type": "mur", "de": [o.x1, o.y1, 0], "a": [o.x2, o.y2, 0], "bas": o.bas, "haut": o.haut} if mince else
                  {**d, "type": "boite", "min": [min(o.x1, o.x2, key=exact), min(o.y1, o.y2, key=exact), o.bas], "max": [max(o.x1, o.x2, key=exact), max(o.y1, o.y2, key=exact), o.haut]})
    if len({v["nom"] for v in vs}) != len(vs):
        raise Invalide("Deux obstacles portent le même nom.")
    var = {REFERENCE: {}, **{v.nom: v.changements for v in e.variantes}}
    if len(var) != len(e.variantes) + 1:
        raise Invalide("Deux variantes portent le même nom.")
    for n, ch in var.items():
        for k in ch:
            if k.rpartition(".")[0] not in {v["nom"] for v in vs}:
                raise Invalide(f"Variante « {n} » : obstacle inconnu dans « {k} ».")
    return Sortie({"zone": e.zone, "points": pts, "maillage": e.grille.model_dump(mode="json") if e.grille else None, "obstacles": vs, "variantes": var, "raisons": {v.nom: v.raison for v in e.variantes}},
                  alertes=[f"{v['nom']} : cote supposée, non mesurée." for v in vs if v["hypothese"]] + ([] if e.variantes else ["Aucune variante : la sensibilité aux cotes ne sera pas connue."]), titre=f"Positions compatibles, {e.zone}"[:200])


class Detail(Justifie):
    nom: str = Field(min_length=1, max_length=40, title="Détail observé")
    x: Exact = Field(title="x (m)")
    y: Exact = Field(title="y (m)")
    z: Exact = Field(title="Hauteur (m)")


class Regard(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant court")
    details: list[Detail] = Field(min_length=1, title="Détails vus ensemble")
    meme_regard: Literal["oui", "non", "inconnu"] = Field("inconnu", title="Vus d'un seul regard", description="Oui limite l'angle couvert ; sinon seul le point de vue est commun")
    demi_ouverture: Exact | None = Field(None, title="Demi-ouverture", description="Largeur couverte d'un côté à un mètre. Nécessaire pour « un seul regard »")
    instant: Exact | None = Field(None, title="Instant (s)", description="Secondes depuis l'origine de la scène")


class Observations(Entree):
    regards: list[Regard] = Field(min_length=1, title="Observations, une par point de vue et par instant")


@operation("X04.2", Observations)
def observations(op: Op, e: Observations) -> Sortie:
    if op.art.sortie(1) is None:     # les observations ne dépendent pas de l'espace étudié
        op.section(1)
    if len({r.id for r in e.regards}) != len(e.regards):
        raise Invalide("Deux observations portent le même identifiant.")
    res, al = [], []
    for r in e.regards:
        if r.meme_regard == "oui" and r.demi_ouverture is None:
            raise EnAttente(f"{r.id} : un seul regard demande l'ouverture du champ. Sans elle, choisissez « inconnu ».")
        if r.meme_regard == "inconnu" and len(r.details) > 1:
            al.append(f"{r.id} : on ignore si ces détails ont été vus d'un seul regard. Seule la position est supposée commune.")
        res.append({"id": r.id, "meme_regard": r.meme_regard, "demi_ouverture": r.demi_ouverture if r.meme_regard == "oui" else None, "instant": r.instant,
                    "cibles": [{"nom": d.nom, "position": [d.x, d.y, d.z], **appui(op, d, d.nom)} for d in r.details]})
    if len(res) > 1 and any(r["instant"] is None for r in res):
        al.append("Observations sans instant : leur enchaînement ne pourra pas être vérifié.")
    return Sortie({"regards": res}, alertes=al)


class Chercher(Entree):
    pass


def _groupes(s2: dict) -> list[dict]:
    return [{"id": r["id"], "instant": r["instant"], "demi_ouverture": r["demi_ouverture"], "cibles": [{"nom": c["nom"], "position": c["position"]} for c in r["cibles"]]} for r in s2["regards"]]


@operation("X04.3", Chercher)
def chercher(op: Op, e: Chercher) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    d = {"points": s1["points"], "groupes": _groupes(s2), "volumes": [{k: v for k, v in o.items() if k not in ("ref", "hypothese")} for o in s1["obstacles"]], "variantes": s1["variantes"]}
    r = calculer(inverse.chercher, **d)
    code = op.calcul("inverse", inverse.VERSION, d, {"groupes": [{k: g[k] for k in ("id", "toutes_variantes", "certaines_variantes", "temoin", "constat")} for g in r["groupes"]]}, "Positions compatibles")
    return Sortie({"calcul": code, **r, "portee": "Une position compatible n'établit ni présence, ni perception."}, alertes=[f"{g['id']} : {g['constat']}. Ce n'est pas une impossibilité." for g in r["groupes"] if g["temoin"] is None])


class Enchainer(Entree):
    vitesse_max: Exact | None = Field(None, title="Vitesse maximale (m/s)", description="Nécessaire s'il y a plusieurs instants")
    explication_ordinaire: str = Field(default="Souvenir recomposé de plusieurs regards, ou cote relevée après un changement.", min_length=5, title="Meilleure explication ordinaire")
    document_cotes: str | None = Field(None, title="Document qui préciserait les cotes sensibles")
    hypotheses: list[str] = Field(default=[], title="Hypothèses concernées", json_schema_extra={"widget": "ref:H"})


def _cotes_sensibles(s1: dict, s2: dict, s3: dict) -> list[str]:
    """Cotes dont la variante change les positions compatibles. Une variante sans effet, ou une cote sans effet dans sa variante, n'en fait pas partie."""
    effet = lambda groupes, v: any(set(g["par_variante"][v]) != set(g["par_variante"][REFERENCE]) for g in groupes)  # noqa: E731
    res: set[str] = set()
    for v, ch in s1["variantes"].items():
        if not ch or not effet(s3["groupes"], v):
            continue
        seules = list(ch)
        if len(ch) > 1:
            volumes = [{k: x for k, x in o.items() if k not in ("ref", "hypothese")} for o in s1["obstacles"]]
            essai = calculer(inverse.chercher, s1["points"], _groupes(s2), volumes, {REFERENCE: {}, **{k: {k: x} for k, x in ch.items()}})
            # Aucune ne suffit seule : c'est leur réunion qui change le résultat.
            seules = [k for k in ch if effet(essai["groupes"], k)] or list(ch)
        res |= set(seules)
    return sorted(res)


@operation("X04.4", Enchainer)
def enchainer(op: Op, e: Enchainer) -> Sortie:
    s1, s2, s3 = op.section(1), op.section(2), op.section(3)
    dep = {}
    dates = [r for r in s2["regards"] if r["instant"] is not None]
    if len(dates) > 1:
        if e.vitesse_max is None:
            raise EnAttente("Plusieurs instants : donnez la vitesse maximale retenue pour contrôler les déplacements.")
        pos = {p["nom"]: p["position"] for p in s1["points"]}
        ordre = sorted(dates, key=lambda r: exact(r["instant"]))
        par = {g["id"]: g for g in s3["groupes"]}
        for v in s1["variantes"]:
            et = [{"id": r["id"], "instant": r["instant"], "points": par[r["id"]]["par_variante"][v]} for r in ordre]
            dep[v] = calculer(inverse.deplacements, pos, et, e.vitesse_max)
        op.calcul("inverse", inverse.VERSION, {"etapes": [[r["id"], r["instant"]] for r in ordre], "vitesse_max": e.vitesse_max, "trajet": "deplacements", "source": s3["calcul"]}, dep, "Enchaînement des positions")
    sensibles = _cotes_sensibles(s1, s2, s3)
    p = None
    if sensibles and e.document_cotes:
        refs = [c["ref"] for r in s2["regards"] for c in r["cibles"] if c["ref"]] + [o["ref"] for o in s1["obstacles"] if o["ref"]]
        if refs:
            p = pistes.proposer(op, question=f"Quelle était la valeur réelle de {', '.join(sensibles)} au moment de l'observation ?", premisses=refs, documente=["Détails observés et cotes citées dans la fiche."],
                                deduit=[f"{g['id']} : {g['constat']}." for g in s3["groupes"]], inconnu=["La position réelle du témoin."], actes=[f"point de vue, {s1['zone']}"], hypotheses=e.hypotheses,
                                action={"genre": "demander", "libelle": "Obtenir un plan ou un relevé daté", "document": e.document_cotes, "depositaire": None, "point": ", ".join(sensibles), "cout": None, "delai": None},
                                consequences={"favorable": "Les positions compatibles seulement dans cette variante sont conservées.", "defavorable": "Elles sont écartées sous cette condition.", "inexploitable": "Seules les positions compatibles dans toutes les variantes sont retenues.", "reste_indetermine": "La présence et la perception effective."},
                                explication_ordinaire=e.explication_ordinaire, affaiblirait="Un relevé montrant une autre hauteur ou un autre emplacement.", motif=f"résultat sensible à {', '.join(sensibles)}", parametres={"variantes": s1["variantes"]}, perimetre=s1["zone"])["code"]
    casse = [v for v, d in dep.items() if d["statut"] != "enchainement_possible"]
    return Sortie({"deplacements": dep, "cotes_sensibles": sensibles, "piste": p, "n_etablit_pas": ["la présence d'une personne", "ce qu'elle a réellement perçu", "sa position réelle"]},
                  alertes=[f"{v} : aucun enchaînement trouvé entre ces positions avec cette vitesse." for v in casse if dep[v]["statut"] == "aucun_enchainement"] + [f"{v} : {dep[v]['motif']}" for v in casse if dep[v]["statut"] == "calcul_partiel"])


@vues("X04")
def _vues(art: Artefact) -> list[dict]:
    res = []
    f = lambda v: float(exact(v))  # noqa: E731 - affichage seulement
    if s1 := art.sortie(1):
        s2, s3 = art.sortie(2), art.sortie(3)
        for g in (s3 or {"groupes": [None]})["groupes"]:
            tt, ct = set(g["toutes_variantes"]) if g else set(), g["certaines_variantes"] if g else {}
            cib = next((r["cibles"] for r in s2["regards"] if g and r["id"] == g["id"]), []) if s2 else []
            res.append({"type": "plan", "titre": f"Positions, {g['id']} : {g['constat']}" if g else "Espace étudié", "unite": "m", "niveaux": ["0"],
                        "points": [{"id": p["nom"], "x": f(p["position"][0]), "y": f(p["position"][1]), "z": f(p["position"][2]), "libelle": p["nom"] + (" : compatible partout" if p["nom"] in tt else " : sous condition" if p["nom"] in ct else " : non compatible" if g else ""), "suppose": p["nom"] not in tt} for p in s1["points"][:600]]
                        + [{"id": f"cible {c['nom']}", "x": f(c["position"][0]), "y": f(c["position"][1]), "z": f(c["position"][2]), "libelle": c["nom"]} for c in cib],
                        "segments": [{"de": [f(o["de"][0]), f(o["de"][1])], "a": [f(o["a"][0]), f(o["a"][1])], "type": "obstacle", "libelle": o["nom"], "hauteur": f(o["haut"]), "suppose": o["hypothese"]} for o in s1["obstacles"] if o["type"] == "mur"]
                        + [{"de": [f(x["de"][0]), f(x["de"][1])], "a": [f(x["a"][0]), f(x["a"][1])], "type": "visee", "libelle": f"vers {x['cible']}"} for x in ((g or {}).get("temoin") or {"segments": []})["segments"]],
                        "zones": [{"points": [[f(o["min"][0]), f(o["min"][1])], [f(o["max"][0]), f(o["min"][1])], [f(o["max"][0]), f(o["max"][1])], [f(o["min"][0]), f(o["max"][1])]], "libelle": o["nom"], "etat": "obstacle"} for o in s1["obstacles"] if o["type"] == "boite"]})
        if s3 and len(s1["points"]) <= 60:
            for g in s3["groupes"]:
                res.append({"type": "matrice", "titre": f"{g['id']}, par variante", "lignes": [p["nom"] for p in s1["points"]], "colonnes": list(g["par_variante"]),
                            "cellules": [[{"etat": "compatible", "texte": "vues dégagées"} if p["nom"] in g["par_variante"][v] else {"etat": "ecarte", "texte": "; ".join(f"{c['cible']} : {c['etat'].replace('_', ' ')}" for c in g["refus"].get(v, {}).get(p["nom"], []))} for v in g["par_variante"]] for p in s1["points"]]})
    if s4 := art.sortie(4):
        res.append({"type": "liste", "titre": "Ce que ce résultat n'établit pas", "elements": s4["n_etablit_pas"]})
    return res
