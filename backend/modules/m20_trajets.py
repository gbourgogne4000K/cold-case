"""M20 • Tester un trajet et son seuil de bascule. Possible sous les bornes reçues ne veut jamais dire réalisé."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import temps, trajets
from backend.analysis.exact import LIBRE, Exact, Intervalle, exact, lisible, rendre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import (
    Duree,
    Heure,
    Justifie,
    appui,
    calculer,
    heure_interdite,
)
from backend.modules.m18_horloges import decalage_origines, lire_evenement

SENS = {"arrivee_au_plus_tot_apres_la_fin": "même au plus vite, l'arrivée tombe après la fin de la fenêtre observée",
        "arrivee_au_plus_tard_avant_le_debut": "même au plus lent, l'arrivée tombe avant le début de la fenêtre observée"}


class Instant(Justifie):
    evenement: str | None = Field(None, title="Événement", description="Ses bornes courantes sont relues à chaque calcul", json_schema_extra={"widget": "ref:E"})
    min: Heure | None = Field(None, title="Au plus tôt", description="Vide si cette borne est inconnue")
    max: Heure | None = Field(None, title="Au plus tard")
    min_inclus: bool = Field(True, title="Borne basse incluse")
    max_inclus: bool = Field(True, title="Borne haute incluse")


class DureeTrajet(Justifie):
    min: Duree | None = Field(None, title="Durée minimale")
    max: Duree | None = Field(None, title="Durée maximale", description="Vide si elle est inconnue")
    libre: bool = Field(False, title="Sans maximum", description="Aucun plafond ne s'impose, ce n'est pas une borne inconnue")
    min_inclus: bool = Field(True, title="Borne basse incluse")
    max_inclus: bool = Field(True, title="Borne haute incluse")
    distance: Exact | None = Field(None, title="Distance (m)", description="Avec une vitesse maximale, donne la durée minimale")
    vitesse_max: Exact | None = Field(None, title="Vitesse moyenne maximale (m/s)")
    citation_vitesse: str | None = Field(None, title="Passage qui donne la vitesse", json_schema_extra={"widget": "citation"})


class Borner(Entree):
    origine: str | None = Field(None, title="Date des heures saisies", description="ISO avec fuseau, pour l'affichage ; inutile si tout vient d'événements")
    depart: Instant = Field(title="Départ")
    duree: DureeTrajet = Field(title="Durée")
    arrivee: Instant = Field(title="Arrivée observée")
    dependances: list[str] = Field([], title="Dépendances entre ces valeurs", description="Par exemple une durée déduite de la même horloge. Une horloge commune à deux événements est détectée seule")


@operation("M20.1", Borner)
def borner(op: Op, e: Borner) -> Sortie:
    origine, lus, sources = e.origine, {}, {}
    if origine:
        calculer(temps.secondes_entre, origine, origine)
    for nom, x in (("depart", e.depart), ("arrivee", e.arrivee)):
        if x.evenement:
            if x.min is not None or x.max is not None:
                raise Invalide(f"{nom} : donnez un événement ou des heures, pas les deux.")
            lus[nom] = lire_evenement(op, x.evenement)
            origine = origine or lus[nom]["origine"]
    def depuis(v, cote):
        """Heure saisie vers secondes depuis l'origine, changement d'heure compris."""
        if v is None or not origine:
            return v
        x, note = calculer(temps.depuis_mural, origine, v, op.ctx.case.fuseau, cote)
        if note and note not in op.alertes:
            op.alertes.append(note)
        return rendre(x)
    bornes, lectures = {}, {}
    for nom, x in (("depart", e.depart), ("arrivee", e.arrivee)):
        if nom in lus:
            ev, s = lus[nom], decalage_origines(lus[nom]["origine"], origine)
            iv, inclus = ev["reference"], (ev["inclus"], ev["inclus"])
            bornes[nom] = _glisse(iv, s, *inclus)
            lectures[nom] = ev["lecture"] and _glisse(ev["lecture"], s, *inclus)
            sources[nom] = {"ref": ev["code"], "hypothese": False, "horloge": ev["horloge"], "periode": ev["periode"], "statut": ev["statut"]}
        else:
            bornes[nom] = {"min": depuis(x.min, "min"), "max": depuis(x.max, "max"),
                           "min_inclus": x.min_inclus, "max_inclus": x.max_inclus}
            sources[nom] = {**appui(op, x, nom), "horloge": None, "periode": None, "statut": "saisi"}
            if sources[nom]["ref"] and not x.hypothese and (motif := heure_interdite(op, sources[nom]["ref"])):
                raise Invalide(f"{nom} : cette heure ne peut pas servir de borne certaine ({motif}). Déclarez-la hypothèse ou élargissez la marge.")
    bornes["duree"], sources["duree"] = _duree(op, e.duree)
    calculer(trajets.lire, bornes)
    commune = sources["depart"]["periode"] is not None and (sources["depart"]["horloge"], sources["depart"]["periode"]) == (sources["arrivee"]["horloge"], sources["arrivee"]["periode"])
    repere = {"type": "reference"}
    if commune:  # un seul décalage : on calcule dans le temps de l'horloge, où il n'intervient pas
        repere = {"type": "horloge_partagee", "horloge": sources["depart"]["horloge"], "correction": lus["depart"]["correction"].json(), "lectures": lectures}
    inconnues = trajets.lire(bornes)[3]
    return Sortie({"unite": "s", "origine": origine, "fuseau": op.ctx.case.fuseau, "bornes": bornes, "sources": sources, "repere": repere, "dependances": e.dependances, "bornes_inconnues": inconnues,
                   "identite": "non établie par ce calcul"},
                  alertes=(["Départ et arrivée sont lus sur la même horloge : son décalage est compté une seule fois."] if commune else []),
                  titre=f"Trajet de {sources['depart']['ref'] or 'départ'} à {sources['arrivee']['ref'] or 'arrivée'}")


def _glisse(iv: Intervalle, s, mi: bool, ma: bool) -> dict:
    return {"min": None if iv.min is None else rendre(iv.min + s), "max": None if iv.max is None else rendre(iv.max + s), "min_inclus": mi, "max_inclus": ma}


def _duree(op: Op, d: DureeTrajet) -> tuple[dict, dict]:
    if d.libre and d.max is not None:
        raise Invalide("Une durée sans maximum n'a pas de maximum.")
    mini, source = d.min, appui(op, d, "Durée")
    if d.distance is not None or d.vitesse_max is not None:
        if d.distance is None or d.vitesse_max is None:
            raise Invalide("Il faut la distance et la vitesse maximale pour en tirer une durée minimale.")
        if exact(d.vitesse_max) <= 0 or exact(d.distance) < 0:
            raise Invalide("Distance ou vitesse impossible.")
        if mini is not None:
            raise Invalide("Donnez la durée minimale ou la distance et la vitesse, pas les deux.")
        mini = rendre(exact(d.distance) / exact(d.vitesse_max))
        source |= {"distance_m": d.distance, "vitesse_max_m_s": d.vitesse_max, "ref_vitesse": op.citer(d.citation_vitesse)["ref"] if d.citation_vitesse else None}
    return {"min": mini, "max": LIBRE if d.libre else d.max, "min_inclus": d.min_inclus, "max_inclus": d.max_inclus}, source


# --- Calcul commun ---------------------------------------------------------------------------------

def _donnees(s1: dict) -> dict:
    """Bornes dans le repère de calcul : celui de l'horloge commune s'il y en a une, sinon l'heure de référence."""
    b = s1["bornes"]
    lect = s1["repere"].get("lectures")
    return {"depart": lect["depart"], "duree": b["duree"], "arrivee": lect["arrivee"]} if lect else dict(b)


def _vers_reference(s1: dict, res: dict) -> dict:
    """Ramène fenêtres et témoin en heure de référence. Sur une horloge commune, le témoin prend une correction admise."""
    if not s1["repere"].get("lectures"):
        return res
    corr = Intervalle.lu(s1["repere"]["correction"])
    k, r = corr.choisir(), dict(res)
    for nom in ("arrivee_calculee", "arrivee", "depart"):
        if r[nom]:
            r[nom] = Intervalle.lu(r[nom]).plus(corr).json()
    if r["temoin"]:
        r["temoin"] = {**r["temoin"], "depart": rendre(exact(r["temoin"]["depart"]) + k), "arrivee": rendre(exact(r["temoin"]["arrivee"]) + k), "correction": rendre(k)}
    return r


def _phrase(s1: dict, r: dict) -> str:
    if r["verdict"] == "incompatible":
        if r["frontiere"]:
            return "Les fenêtres se touchent sur un instant qu'une borne exclut : incompatible, sans déficit mesurable."
        return f"Incompatible sous ces bornes : il manque {temps.afficher_duree(r['deficit'])}, {SENS[r['sens']]}."
    w = r["temoin"]
    exemple = f"Exemple : départ {_heure(s1, w['depart'])}, durée {temps.afficher_duree(w['duree'])}, arrivée {_heure(s1, w['arrivee'])}."
    if r["verdict"] == "non_tranche":
        return f"Aucun conflit avec les bornes connues, mais {', '.join(r['bornes_inconnues'])} manque. {exemple}"
    return f"Réalisable sous ces bornes, ce qui n'établit pas que le trajet a eu lieu. {exemple}"


def _heure(s1: dict, s) -> str:
    return "non bornée" if s is None else temps.afficher_heure(temps.vers_mural(s1["origine"], s, s1.get("fuseau")) if s1["origine"] else exact(s))


def _renvoi(s1: dict) -> tuple[str, str]:
    """Des dépendances déclarées dépassent l'hypothèse de bornes indépendantes : le résultat reste partiel."""
    return ("partielle", f"Dépendances déclarées ({' ; '.join(s1['dependances'])}) : le contrôle global relève de M19.") if s1["dependances"] else ("realisee", "")


# --- M20.2 -----------------------------------------------------------------------------------------

class Croiser(Entree):
    pass


@operation("M20.2", Croiser)
def croiser(op: Op, e: Croiser) -> Sortie:
    s1 = op.section(1)
    d = _donnees(s1)
    brut = calculer(trajets.fenetre, d)
    code = op.calcul("fenetre", trajets.VERSION, {"bornes": d, "repere": s1["repere"]}, brut, "Fenêtre d'arrivée")
    r = _vers_reference(s1, brut)
    return Sortie({"calcul": code, "arrivee_calculee": r["arrivee_calculee"], "arrivee": r["arrivee"], "vide": r["arrivee"] is None,
                   "hypothese": "horloge commune, décalage compté une fois" if s1["repere"]["type"] != "reference" else "bornes indépendantes",
                   "heures": r["arrivee"] and [_heure(s1, r["arrivee"]["min"]), _heure(s1, r["arrivee"]["max"])]}, *_renvoi(s1))


# --- M20.3 -----------------------------------------------------------------------------------------

@operation("M20.3", Croiser)
def chiffrer(op: Op, e: Croiser) -> Sortie:
    s1 = op.section(1)
    op.section(2)
    r = calculer(trajets.fenetre, _donnees(s1))
    return Sortie({"verdict": r["verdict"], "deficit": r["deficit"], "sens": r["sens"], "duree_disponible": r["duree_disponible"], "instant_frontiere": r["frontiere"], "frontiere_permise": r["frontiere"] and r["verdict"] != "incompatible",
                   "duree_max": "libre, aucune fin imposée" if r["duree_max_libre"] else "inconnue" if "duree.max" in r["bornes_inconnues"] else s1["bornes"]["duree"]["max"],
                   "bornes_inconnues": r["bornes_inconnues"], "phrase": _phrase(s1, _vers_reference(s1, r))},
                  "partielle" if r["verdict"] == "non_tranche" or s1["dependances"] else "realisee",
                  f"Bornes inconnues : {', '.join(r['bornes_inconnues'])}." if r["verdict"] == "non_tranche" else _renvoi(s1)[1])


# --- M20.4 -----------------------------------------------------------------------------------------

class Complement(Justifie):
    libelle: str = Field(min_length=3, title="Attente ou détour")
    min: Duree = Field(title="Au moins")
    max: Duree | None = Field(None, title="Au plus", description="Vide si inconnu")


class Temoigner(Entree):
    complements: list[Complement] = Field([], title="Attentes et détours documentés", description="Ajoutés à la durée avant de refaire le calcul")


@operation("M20.4", Temoigner)
def temoigner(op: Op, e: Temoigner) -> Sortie:
    s1 = op.section(1)
    op.section(3)
    d = _donnees(s1)
    sans, avec = _essai(s1, d), None
    if e.complements:
        dur = Intervalle.lu({**d["duree"], "min": d["duree"]["min"] or 0})
        inconnu = d["duree"]["max"] is None
        lignes = []
        for c in e.complements:
            iv = calculer(Intervalle.de, c.min, c.max)
            if iv.vide:
                raise Invalide(f"« {c.libelle} » : bornes inversées.")
            inconnu |= c.max is None
            dur = dur.plus(iv)
            lignes.append({"libelle": c.libelle, "min": c.min, "max": c.max, **appui(op, c, c.libelle)})
        duree = {**dur.json()}
        if d["duree"]["max"] == LIBRE:
            duree["max"] = LIBRE
        elif inconnu:
            duree["max"] = None
        avec = {**_essai(s1, {**d, "duree": duree}), "complements": lignes, "duree_totale": duree}
    final = avec or sans
    op.calcul("fenetre", trajets.VERSION, {"bornes": {**d, "duree": final.get("duree_totale", d["duree"])}, "repere": s1["repere"]}, final["resultat"], "Durées possibles et couple témoin")
    res = {"sans_complement": _resume(sans), "avec_complement": avec and {**_resume(avec), "complements": avec["complements"]}, "duree": final["resultat"]["duree"],
           "temoin": final["resultat"]["temoin"], "temoin_verifie": final["resultat"]["temoin"] is not None, "phrase": _phrase(s1, final["resultat"])}
    if not e.complements:
        res["couple_impossible"] = _extreme(s1, d)
    return Sortie(res, *_renvoi(s1))


def _essai(s1, d) -> dict:
    return {"resultat": _vers_reference(s1, calculer(trajets.fenetre, d))}


def _resume(x: dict) -> dict:
    return {k: x["resultat"][k] for k in ("verdict", "duree", "deficit", "temoin")}


def _extreme(s1, d) -> dict | None:
    """Le couple départ au plus tard, arrivée au plus tôt : des bornes compatibles ne rendent pas tous les couples possibles."""
    b, c, u = d["depart"]["max"], d["arrivee"]["min"], d["duree"]["min"]
    if None in (b, c, u) or (manque := exact(u) - (exact(c) - exact(b))) <= 0:
        return None
    k = Intervalle.lu(s1["repere"]["correction"]).choisir() if s1["repere"].get("lectures") else 0
    return {"depart": rendre(exact(b) + k), "arrivee": rendre(exact(c) + k), "manque": rendre(manque), "heures": [_heure(s1, exact(b) + k), _heure(s1, exact(c) + k)]}


# --- M20.5 -----------------------------------------------------------------------------------------

LEVIERS = {"decalage_arrivee": {"arrivee.min": 1, "arrivee.max": 1}, "decalage_depart": {"depart.min": 1, "depart.max": 1}, "duree_min": {"duree.min": 1}, "duree_max": {"duree.max": 1},
           "depart_min": {"depart.min": 1}, "depart_max": {"depart.max": 1}, "arrivee_min": {"arrivee.min": 1}, "arrivee_max": {"arrivee.max": 1}}
LIBELLES = {"decalage_arrivee": "retard ajouté à l'heure d'arrivée", "decalage_depart": "retard ajouté à l'heure de départ", "duree_min": "durée minimale", "duree_max": "durée maximale",
            "depart_min": "départ au plus tôt", "depart_max": "départ au plus tard", "arrivee_min": "arrivée au plus tôt", "arrivee_max": "arrivée au plus tard"}


class Basculer(Entree):
    parametre: Literal["decalage_arrivee", "decalage_depart", "duree_min", "duree_max", "depart_min", "depart_max", "arrivee_min", "arrivee_max"] = Field(
        title="Donnée fragile", description="Elle varie seule, les autres restent fixes")
    essais: list[Exact] = Field([], title="Variations à montrer (s)", description="Secondes ajoutées à la valeur actuelle", max_length=200)


@operation("M20.5", Basculer)
def basculer(op: Op, e: Basculer) -> Sortie:
    s1 = op.section(1)
    op.section(2)
    d, leviers = _donnees(s1), LEVIERS[e.parametre]
    if s1["repere"].get("lectures") and e.parametre.startswith("decalage"):
        raise EnAttente("Départ et arrivée partagent la même horloge : un décalage de l'un déplace aussi l'autre et ne change rien. Faites varier une autre donnée.")
    s = calculer(trajets.seuil, d, leviers)
    vises = [x for x in (s["bascule_bas"], s["bascule_haut"]) if x is not None]
    autour = {rendre(exact(x) + k) for x in vises for k in (-1, 0, 1)}
    essais = trajets.sensibilite(d, leviers, sorted({*map(exact, e.essais), *map(exact, autour), exact(0)}))
    op.calcul("seuil", trajets.VERSION, {"bornes": d, "leviers": leviers}, s, f"Seuil : {LIBELLES[e.parametre]}")
    if not vises:
        phrase = f"Aucune variation de ce paramètre seul ({LIBELLES[e.parametre]}) ne change le résultat."
    else:
        vers = "incompatible" if s["verdict_actuel"] == "compatible" else "compatible"
        phrase = (f"Le résultat actuel est {s['verdict_actuel']}. Il devient {vers} " + " ou ".join(
            f"{'à partir de' if s['verdict_actuel'] == 'incompatible' and s['seuil_inclus'] else 'au-delà de'} {lisible(x)} s ajoutées" for x in vises)
            + f" ({LIBELLES[e.parametre]}). Un trajet possible n'est pas un trajet réalisé.")
    return Sortie({"parametre": e.parametre, "libelle": LIBELLES[e.parametre], "unite": "s", "verdict_actuel": s["verdict_actuel"], "bascule_haut": s["bascule_haut"],
                   "bascule_bas": s["bascule_bas"], "seuil_inclus": s.get("seuil_inclus"), "plage_compatible": s["possible"], "temoin_au_seuil": s["temoin_au_seuil"], "essais": essais,
                   "bornes_inconnues": s["bornes_inconnues"], "phrase": phrase},
                  "partielle" if s["bornes_inconnues"] or s1["dependances"] else "realisee",
                  f"Seuil calculé sans {', '.join(s['bornes_inconnues'])}." if s["bornes_inconnues"] else _renvoi(s1)[1])


@vues("M20")
def _vues(art: Artefact) -> list[dict]:
    s1, res = art.sortie(1), []
    if not s1:
        return res
    b, src = s1["bornes"], s1["sources"]
    s2, s3, s4, s5 = (art.sortie(k) for k in (2, 3, 4, 5))
    pistes = [{"nom": "Départ", "elements": [{"libelle": "départ", "min": b["depart"]["min"], "max": b["depart"]["max"], "ref": src["depart"]["ref"], "suppose": src["depart"]["hypothese"]}]},
              {"nom": "Arrivée observée", "elements": [{"libelle": "arrivée", "min": b["arrivee"]["min"], "max": b["arrivee"]["max"], "ref": src["arrivee"]["ref"],
                                                       "suppose": src["arrivee"]["hypothese"]}]}]
    if s2:
        pistes.append({"nom": "Arrivée calculée", "elements": [{"libelle": "départ + durée", "min": s2["arrivee_calculee"]["min"], "max": s2["arrivee_calculee"]["max"], "etat": "calcule"}]})
    res.append({"type": "frise", "titre": "Fenêtres du trajet", "origine": s1["origine"], "unite": "s", "pistes": pistes})
    res.append({"type": "tableau", "titre": "Bornes et sources", "colonnes": ["Donnée", "Au moins", "Au plus", "Source"], "lignes": [
        [NOMS[nom], _affiche(b[nom]["min"], nom, s1), _affiche(b[nom]["max"], nom, s1), {"ref": src[nom]["ref"]} if src[nom]["ref"] else {"etat": "hypothese", "texte": "hypothèse"}]
        for nom in ("depart", "duree", "arrivee")]})
    if s3:
        res.append({"type": "calcul", "titre": "Fenêtre d'arrivée", "code": s2["calcul"],
                    "entrees": {f"{NOMS[n]} {c}": _affiche(b[n][c], n, s1) for n in ("depart", "duree", "arrivee") for c in ("min", "max")},
                    "resultat": {"verdict": s3["verdict"], "durée disponible": _plage(s3["duree_disponible"]), "arrivée possible": " à ".join(s2["heures"]) if s2["heures"] else "aucune", "déficit (s)": s3["deficit"]}, "phrase": (s4 or s3)["phrase"]})
    if s5:
        res.append({"type": "tableau", "titre": f"Sensibilité : {s5['libelle']}", "colonnes": ["Variation (s)", "Résultat", "Déficit (s)"],
                    "lignes": [[x["variation"], {"etat": x["verdict"], "texte": x["verdict"].replace("_", " ")}, x["deficit"]] for x in s5["essais"]]})
    return res


def _plage(d: dict) -> str:
    return " à ".join("borne inconnue" if d[k] is None else temps.afficher_duree(d[k]) for k in ("min", "max"))


NOMS = {"depart": "départ", "duree": "durée", "arrivee": "arrivée"}


def _affiche(v, nom: str, s1: dict) -> str:
    return "inconnu" if v is None else "libre" if v == LIBRE else temps.afficher_duree(v) if nom == "duree" else _heure(s1, v)
