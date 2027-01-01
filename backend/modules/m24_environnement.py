"""M24 • Contrôler son, météo et environnement. Aucune valeur sonore sans mesure, aucune exclusion tirée d'un silence."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.analysis import temps
from backend.analysis.exact import Exact, exact, racine_affichee, rendre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import CITATION, Duree, Heure, Justifie, appui

_CHIFFRE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:dB\s?\(?A?\)?|décibels?|lux|lumens?)(?!\w)", re.I)


def _sans_niveau(texte: str | None, quoi: str) -> None:
    """Un niveau sonore ou lumineux écrit dans un commentaire serait une mesure sans source."""
    if texte and (m := _CHIFFRE.search(texte)):
        raise Invalide(f"{quoi} : « {m[0]} » est un niveau chiffré. Il se saisit en M24.2 comme mesure, avec le passage qui la porte.")


def _distance(a: list | None, b: list | None):
    """Distance à vol d'oiseau, arrondie au décimètre pour l'affichage."""
    return None if not a or not b else rendre(racine_affichee(sum((exact(x) - exact(y)) ** 2 for x, y in zip(a, b, strict=True)), 1))


# --- M24.1 -----------------------------------------------------------------------------------------

class Lieu(Justifie):
    libelle: str = Field(min_length=2, title="Lieu")
    x: Exact | None = Field(None, title="x (m)")
    y: Exact | None = Field(None, title="y (m)")

    def point(self) -> list | None:
        return None if self.x is None or self.y is None else [self.x, self.y]


class Activite(Entree):
    libelle: str = Field(min_length=3, title="Autre activité au même moment")
    citation: str = Field(title="Passage", json_schema_extra=CITATION)


class Identifier(Entree):
    nature: Literal["son", "lumiere", "odeur", "vibration", "fumee", "autre"] = Field(title="Phénomène")
    affirmation: str = Field(title="Perception affirmée", description="Passage où un témoin la rapporte", json_schema_extra=CITATION)
    mots: str = Field(min_length=3, title="Mots exacts du témoin")
    temoin: str = Field(min_length=1, title="Témoin")
    source: Lieu = Field(title="Position supposée de la source")
    recepteur: Lieu = Field(title="Position du témoin")
    debut: Heure = Field(title="Fenêtre étudiée, de")
    fin: Heure = Field(title="à")
    duree: Duree | None = Field(None, title="Durée du phénomène", description="Vide si le témoin ne la donne pas")
    activites: list[Activite] = Field([], title="Autres activités")


@operation("M24.1", Identifier)
def identifier(op: Op, e: Identifier) -> Sortie:
    dit = op.citer(e.affirmation, e.mots)
    if exact(e.fin) < exact(e.debut):
        raise Invalide("La fenêtre étudiée finit avant de commencer.")
    lieux = {n: {"libelle": x.libelle, "point": x.point(), **appui(op, x, n)} for n, x in (("source", e.source), ("recepteur", e.recepteur))}
    d = _distance(lieux["source"]["point"], lieux["recepteur"]["point"])
    acts = [{"libelle": a.libelle, "ref": op.citer(a.citation)["ref"]} for a in e.activites]
    manque = [t for t, x in (("durée du phénomène", e.duree), ("distance entre source et témoin", d)) if x is None]
    return Sortie({"nature": e.nature, "affirmation": dit["ref"], "mots": e.mots, "temoin": e.temoin, **lieux, "distance_m": d, "debut": e.debut, "fin": e.fin, "duree": e.duree, "activites": acts},
                  "partielle" if manque else "realisee", f"Inconnu : {', '.join(manque)}" if manque else "",
                  [] if acts else ["Aucune autre activité relevée au même moment : à rechercher, ce n'est pas un silence établi."], titre=f"Perception rapportée par {e.temoin}")


# --- M24.2 -----------------------------------------------------------------------------------------

class Element(Entree):
    nom: str = Field(min_length=1, title="Élément")
    type: Literal["ouverture", "cloison", "bruit_de_fond", "trafic", "relief", "meteo", "eclairage"] = Field(title="Type")
    etat_epoque: str | None = Field(None, title="État à l'époque", description="Vide s'il n'est pas documenté")
    citation: str | None = Field(None, title="Passage qui le documente", json_schema_extra=CITATION)
    etat_actuel: str | None = Field(None, title="État actuel", description="Il ne remplace jamais l'état de l'époque")


class Releve(Entree):
    station: str = Field(min_length=1, title="Station ou appareil")
    grandeur: str = Field(min_length=2, title="Grandeur", description="Par exemple niveau de bruit de fond, atténuation fenêtre fermée, vent")
    role: Literal["bruit_de_fond", "attenuation", "niveau_source", "autre"] = Field("autre", title="Sert à")
    valeur: Exact = Field(title="Valeur relevée")
    unite: str = Field(min_length=1, title="Unité")
    instant: Heure = Field(title="Heure du relevé")
    x: Exact | None = Field(None, title="x (m)")
    y: Exact | None = Field(None, title="y (m)")
    citation: str = Field(title="Passage de la mesure", json_schema_extra=CITATION)


class Reconstituer(Entree):
    elements: list[Element] = Field([], title="Conditions des lieux")
    releves: list[Releve] = Field([], title="Relevés disponibles")


@operation("M24.2", Reconstituer)
def reconstituer(op: Op, e: Reconstituer) -> Sortie:
    s1 = op.section(1)
    if not e.elements and not e.releves:
        raise EnAttente("Décrivez au moins une condition de l'époque ou un relevé.")
    if len({x.nom for x in e.elements}) != len(e.elements):
        raise Invalide("Deux éléments portent le même nom.")
    els, releves, alertes = [], [], []
    for x in e.elements:
        for t in (x.etat_epoque, x.etat_actuel):
            _sans_niveau(t, f"« {x.nom} »")
        if x.etat_epoque and not x.citation:
            raise Invalide(f"« {x.nom} » : un état de l'époque se prouve par un passage. Sinon, laissez-le vide.")
        ecart = None if not x.etat_epoque or not x.etat_actuel else x.etat_epoque.strip().casefold() != x.etat_actuel.strip().casefold()
        els.append({**x.model_dump(), "citation": op.citer(x.citation)["ref"] if x.citation else None, "ecart_actuel": ecart})
        if ecart:
            alertes.append(f"« {x.nom} » a changé depuis l'époque : un essai actuel ne reproduit pas les conditions.")
        if not x.etat_epoque and x.etat_actuel:
            alertes.append(f"« {x.nom} » : seul l'état actuel est connu, il ne vaut pas pour l'époque.")
    a, b = exact(s1["debut"]), exact(s1["fin"])
    for r in e.releves:
        t, d = exact(r.instant), _distance(None if r.x is None or r.y is None else [r.x, r.y], s1["recepteur"]["point"])
        ecart = a - t if t < a else t - b if t > b else exact(0)
        releves.append({**r.model_dump(), "citation": op.citer(r.citation)["ref"], "ecart_temporel_s": rendre(ecart), "sens": "avant" if t < a else "apres" if t > b else "pendant", "distance_recepteur_m": d})
        if ecart or d is None:
            alertes.append(f"Relevé « {r.grandeur} » : {temps.afficher_duree(ecart)} hors de la fenêtre, {'distance au témoin inconnue' if d is None else 'à distance connue du témoin'}.")
    op.calcul("ecarts_environnement", temps.VERSION, {"fenetre": [s1["debut"], s1["fin"]], "releves": [[r["station"], r["instant"], r["x"], r["y"]] for r in releves]},
              {"ecarts": [[r["station"], r["ecart_temporel_s"], r["distance_recepteur_m"]] for r in releves]}, "Écarts des relevés")
    inconnus = [x["nom"] for x in els if not x["etat_epoque"]]
    return Sortie({"elements": els, "releves": releves, "inconnus_a_l_epoque": inconnus}, "partielle" if inconnus else "realisee", f"État de l'époque inconnu pour : {', '.join(inconnus)}" if inconnus else "", alertes)


# --- M24.3 -----------------------------------------------------------------------------------------

ETAPES = ("transmission", "audibilite", "reconnaissance", "localisation", "datation")
DEPEND = {"audibilite": "transmission", "reconnaissance": "audibilite", "localisation": "audibilite", "datation": "audibilite"}


class Etape(Entree):
    etape: Literal["transmission", "audibilite", "reconnaissance", "localisation", "datation"] = Field(title="Étape", description="Audibilité vaut pour toute perception, sonore ou non")
    statut: Literal["etablie", "contredite", "ouverte"] = Field(title="Statut")
    citation: str | None = Field(None, title="Passage qui l'établit ou la contredit", json_schema_extra=CITATION)


class AutreOrigine(Justifie):
    libelle: str = Field(min_length=3, title="Autre origine compatible")


class Distinguer(Entree):
    etapes: list[Etape] = Field(title="Étapes de la perception")
    autres_origines: list[AutreOrigine] = Field([], title="Autres origines possibles")
    recherche: str | None = Field(None, title="Recherche faite", description="Si aucune autre origine n'est trouvée : ce qui a été cherché, et où")


@operation("M24.3", Distinguer)
def distinguer(op: Op, e: Distinguer) -> Sortie:
    op.section(1)
    op.section(2)
    donnees: dict[str, dict] = {}
    for x in e.etapes:
        if x.etape in donnees:
            raise Invalide(f"L'étape « {x.etape} » a deux statuts.")
        if x.statut != "ouverte" and not x.citation:
            raise Invalide(f"L'étape « {x.etape} » ne peut être {x.statut} sans passage.")
        donnees[x.etape] = {"statut": x.statut, "ref": op.citer(x.citation)["ref"] if x.citation else None}
    for x, d in donnees.items():
        avant = DEPEND.get(x)
        if d["statut"] == "etablie" and avant and donnees.get(avant, {}).get("statut") != "etablie":
            raise Invalide(f"« {x} » suppose « {avant} », qui n'est pas établie. Entendre ne dit pas reconnaître, et transmettre ne dit pas entendre.")
    etapes = [{"etape": x, **donnees.get(x, {"statut": "ouverte", "ref": None})} for x in ETAPES]
    autres = [{"libelle": a.libelle, **appui(op, a, a.libelle)} for a in e.autres_origines]
    sans = not autres and not e.recherche
    return Sortie({"etapes": etapes, "autres_origines": autres, "recherche": e.recherche}, "partielle" if sans else "realisee",
                  "Aucune autre origine du phénomène n'a été recherchée." if sans else "", [f"Une autre origine reste compatible : {a['libelle']}." for a in autres])


# --- M24.4 -----------------------------------------------------------------------------------------

class Situation(Justifie):
    nom: str = Field(min_length=1, title="Situation")
    etats: dict[str, str] = Field(title="État de chaque élément", description="Nom de l'élément M24.2 et état supposé, par exemple fenêtre : fermée")
    sens: Literal["favorable", "defavorable"] = Field(title="Pour la perception")


class ComparerSituations(Entree):
    situations: list[Situation] = Field(min_length=2, title="Situations comparées")
    commentaire: str | None = Field(None, title="Commentaire")


@operation("M24.4", ComparerSituations)
def comparer_situations(op: Op, e: ComparerSituations) -> Sortie:
    s2 = op.section(2)
    op.section(3)
    _sans_niveau(e.commentaire, "Commentaire")
    if {x.sens for x in e.situations} != {"favorable", "defavorable"}:
        raise Invalide("Il faut au moins une situation favorable et une défavorable.")
    if len({x.nom for x in e.situations}) != len(e.situations):
        raise Invalide("Deux situations portent le même nom.")
    elements, roles = {x["nom"]: x for x in s2["elements"]}, {r["role"] for r in s2["releves"] if r["sens"] == "pendant" and r["distance_recepteur_m"] is not None}
    utiles = {r["role"] for r in s2["releves"]}
    manque = [{"mesure": m, "pour": p, "deja_releve_ailleurs": r in utiles} for r, m, p in (
        ("niveau_source", "niveau du phénomène à la source", "connaître ce qui était émis"), ("attenuation", "atténuation entre la source et le témoin, pour chaque état des ouvertures", "connaître ce qui arrivait"),
        ("bruit_de_fond", "bruit de fond au poste du témoin, à la même heure", "savoir ce qui le couvrait")) if r not in roles]
    lignes = []
    for x in e.situations:
        contredit = []
        for n, etat in x.etats.items():
            _sans_niveau(etat, f"« {x.nom} »")
            if n not in elements:
                raise Invalide(f"« {n} » n'est pas une condition relevée en M24.2.")
            connu = elements[n]["etat_epoque"]
            if connu and connu.strip().casefold() != etat.strip().casefold():
                contredit.append({"element": n, "documente": connu, "ref": elements[n]["citation"]})
        lignes.append({"nom": x.nom, "sens": x.sens, "etats": x.etats, **appui(op, x, f"Situation « {x.nom} »"), "contredite_par": contredit,
                       "issue": "contredite_par_une_piece" if contredit else "reste_possible", "niveau": None,
                       "quantifiable": "non" if manque else "par un spécialiste, mesures réunies"})
    ouvertes = [x["nom"] for x in lignes if x["issue"] == "reste_possible"]
    return Sortie({"situations": lignes, "restent_possibles": ouvertes, "mesures_manquantes": manque, "niveau_sonore": None, "exclusion": None}, "partielle" if manque else "realisee",
                  f"Non quantifiable : il manque {' ; '.join(m['mesure'] for m in manque)}." if manque else "")


# --- M24.5 -----------------------------------------------------------------------------------------

class Observateur(Entree):
    nom: str = Field(min_length=1, title="Personne")
    x: Exact | None = Field(None, title="x (m)")
    y: Exact | None = Field(None, title="y (m)")
    present: Literal["oui", "non", "inconnu"] = Field(title="Sur place pendant la fenêtre")
    en_mesure: Literal["oui", "non", "inconnu"] = Field(title="En mesure de percevoir", description="Éveillé, disponible, sans obstacle connu")
    interroge: Literal["oui", "non", "inconnu"] = Field(title="Interrogé sur ce point précis")
    reponse: Literal["percu", "non_percu", "ne_sait_plus", "sans_reponse"] = Field(title="Réponse")
    citation: str | None = Field(None, title="Passage de la question et de la réponse", json_schema_extra=CITATION)


class Verifier(Entree):
    observateurs: list[Observateur] = Field(min_length=1, title="Témoins possibles")
    usage: Literal["descriptif", "exclure_le_phenomene"] = Field("descriptif", title="Usage envisagé")


def _non_detection(o: Observateur) -> tuple[str, str]:
    if o.reponse == "percu":
        return "perception_rapportee", "a déclaré avoir perçu le phénomène"
    if o.interroge != "oui":
        return "silence_non_interprete", "aucune question connue sur ce point : son silence ne dit rien"
    if o.reponse in ("ne_sait_plus", "sans_reponse"):
        return "non_concluant", "interrogé, sans réponse exploitable"
    if o.present == "non" or o.en_mesure == "non":
        return "detection_impossible", "n'était pas en situation de percevoir"
    if o.present == "inconnu" or o.en_mesure == "inconnu":
        return "non_detection_non_qualifiee", "dit ne rien avoir perçu, sa situation n'est pas établie"
    return "non_detection_explicite", "interrogé, sur place, en mesure de percevoir, dit ne rien avoir perçu"


@operation("M24.5", Verifier)
def verifier(op: Op, e: Verifier) -> Sortie:
    s1, s4 = op.section(1), op.section(4)
    if len({o.nom for o in e.observateurs}) != len(e.observateurs):
        raise Invalide("Une personne figure deux fois.")
    lignes, ref_d = [], s1["distance_m"]
    for o in e.observateurs:
        if (o.reponse in ("percu", "non_percu", "ne_sait_plus") or o.interroge == "oui") and not o.citation:
            raise Invalide(f"{o.nom} : une question ou une réponse se prouve par un passage.")
        if o.reponse != "sans_reponse" and o.reponse != "percu" and o.interroge != "oui":
            raise Invalide(f"{o.nom} : une réponse suppose une question. Précisez qu'il ou elle a été interrogé, ou notez « sans réponse ».")
        code, motif = _non_detection(o)
        d = _distance(s1["source"]["point"], None if o.x is None or o.y is None else [o.x, o.y])
        chances = "non comparables" if d is None or ref_d is None or o.en_mesure == "inconnu" else "plus éloigné" if exact(d) > exact(ref_d) else "aussi proche ou plus proche"
        lignes.append({"nom": o.nom, "qualification": code, "motif": motif, "distance_source_m": d, "par_rapport_au_temoin": chances, "ref": op.citer(o.citation)["ref"] if o.citation else None})
    if e.usage == "exclure_le_phenomene":
        obstacles = [f"{x['nom']} : {x['motif']}" for x in lignes if x["qualification"] != "non_detection_explicite"]
        obstacles += [f"mesure manquante : {m['mesure']}" for m in s4["mesures_manquantes"]]
        raise Invalide("Une absence de perception rapportée n'exclut pas le phénomène." + (f" {obstacles[0].capitalize()}." if obstacles else " Même explicite, elle se confronte aux mesures d'un spécialiste."), obstacles=obstacles)
    a_interroger = [x["nom"] for x in lignes if x["qualification"] in ("silence_non_interprete", "non_detection_non_qualifiee")]
    return Sortie({"observateurs": lignes, "a_interroger": a_interroger, "exclusion": None, "protocole": [m["mesure"] for m in s4["mesures_manquantes"]]}, "partielle" if a_interroger else "realisee",
                  f"À interroger ou à situer : {', '.join(a_interroger)}" if a_interroger else "")


@vues("M24")
def _vues(art: Artefact) -> list[dict]:
    s1, s2, s3, s4, s5 = (art.sortie(k) for k in range(1, 6))
    if not s1:
        return []
    res = [{"type": "citation", "titre": "Perception affirmée", "ref": s1["affirmation"], "texte": s1["mots"], "locuteur": s1["temoin"]}]
    pts = [{"id": n, "x": s1[n]["point"][0], "y": s1[n]["point"][1], "libelle": s1[n]["libelle"], "suppose": s1[n]["hypothese"]} for n in ("source", "recepteur") if s1[n]["point"]]
    if pts:
        pts += [{"id": r["station"], "x": r["x"], "y": r["y"], "libelle": r["station"]} for r in (s2 or {}).get("releves", []) if r["x"] is not None and r["y"] is not None]
        seg = [{"de": s1["source"]["point"], "a": s1["recepteur"]["point"], "type": "transmission", "suppose": True, "libelle": "trajet direct supposé"}] if s1["source"]["point"] and s1["recepteur"]["point"] else []
        res.append({"type": "plan", "titre": "Source, témoin et stations", "unite": "m", "niveaux": ["0"], "points": pts, "segments": seg, "zones": []})
    if s2:
        res.append({"type": "tableau", "titre": "Conditions de l'époque et d'aujourd'hui", "colonnes": ["Élément", "À l'époque", "Passage", "Aujourd'hui"],
                    "lignes": [[x["nom"], x["etat_epoque"] or {"etat": "inconnu", "texte": "inconnu"}, {"ref": x["citation"]} if x["citation"] else None, x["etat_actuel"]] for x in s2["elements"]]})
        if s2["releves"]:
            res.append({"type": "frise", "titre": "Relevés et fenêtre étudiée", "origine": None, "unite": "s", "pistes": [
                {"nom": "Fenêtre", "elements": [{"libelle": "période étudiée", "min": s1["debut"], "max": s1["fin"], "ref": s1["affirmation"]}]},
                {"nom": "Relevés", "elements": [{"libelle": r["grandeur"], "min": r["instant"], "max": r["instant"], "ref": r["citation"]} for r in s2["releves"]]}]})
    if s3:
        res.append({"type": "tableau", "titre": "Étapes de la perception", "colonnes": ["Étape", "Statut", "Passage"],
                    "lignes": [[x["etape"], {"etat": x["statut"], "texte": x["statut"]}, {"ref": x["ref"]} if x["ref"] else None] for x in s3["etapes"]]})
    if s4:
        noms = [x["nom"] for x in s4["situations"]]
        cles = list(dict.fromkeys(k for x in s4["situations"] for k in x["etats"]))
        res.append({"type": "matrice", "titre": "Situations comparées, sans niveau chiffré", "lignes": noms, "colonnes": [*cles, "Issue"], "cellules": [
            [*({"etat": "suppose", "texte": x["etats"].get(k, "non précisé")} for k in cles), {"etat": x["issue"], "texte": x["issue"].replace("_", " "), "refs": [c["ref"] for c in x["contredite_par"]]}] for x in s4["situations"]]})
        if s4["mesures_manquantes"]:
            res.append({"type": "tableau", "titre": "Mesures à demander à un spécialiste", "colonnes": ["Mesure", "Pour"], "lignes": [[m["mesure"], m["pour"]] for m in s4["mesures_manquantes"]]})
    if s5:
        res.append({"type": "tableau", "titre": "Qui pouvait percevoir ?", "colonnes": ["Personne", "Qualification", "Motif", "Passage"],
                    "lignes": [[x["nom"], {"etat": x["qualification"], "texte": x["qualification"].replace("_", " ")}, x["motif"], {"ref": x["ref"]} if x["ref"] else None] for x in s5["observateurs"]]})
    return res
