"""M27 • Interpréter une trace numérique : événement technique, appareil, compte et utilisateur restent quatre choses."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.analysis.exact import rendre
from backend.analysis.temps import secondes_entre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile

C = {"widget": "citation"}
NIVEAUX = ("compte", "appareil", "point_d_acces", "utilisateur", "action_humaine")


class Trace(Entree):
    brut: str = Field(title="Ligne brute du journal", json_schema_extra=C)
    systeme: str = Field(min_length=2, title="Système")
    champ: str = Field(min_length=1, title="Champ précis")
    signification: str | None = Field(None, title="Signification technique à cette date")
    documentation: str | None = Field(None, title="Passage de la documentation", json_schema_extra=C)
    documentation_valable: bool = Field(default=False, title="Documentation valable à la date des faits")


@operation("M27.1", Trace)
def trace(op: Op, e: Trace) -> Sortie:
    b = op.citer(e.brut)
    if e.signification and not e.documentation:
        raise Invalide("La signification doit venir d'une documentation citée. Sinon, laissez-la inconnue.")
    ok = bool(e.signification and e.documentation_valable)
    return Sortie({**e.model_dump(), "brut": b, "documentation": op.citer(e.documentation) if e.documentation else None, "interpretation": e.signification if ok else None},
                  "realisee" if ok else "partielle", "" if ok else "Signification non vérifiée à la date des faits.", titre=f"Trace {e.systeme}, {e.champ}"[:200])


class Temps(Entree):
    etape: Literal["generation", "envoi", "reception", "synchronisation", "consultation", "sauvegarde", "inconnue"] = Field(title="Étape que date ce champ")
    brut: str = Field(min_length=1, title="Temps brut, tel qu'écrit")
    instant: str | None = Field(None, title="Instant ISO", description="Avec fuseau. Vide si le fuseau est inconnu")
    autres_etapes: dict[str, str] = Field(default={}, title="Autres temps bruts connus", description="Étape et valeur")
    version_export: str = Field(min_length=1, title="Version de l'export")
    horloge: str = Field(min_length=2, title="Horloge concernée", description="Serveur, terminal, réseau…")


@operation("M27.2", Temps, rejouable=False)
def temps_(op: Op, e: Temps) -> Sortie:
    s1 = op.section(1)
    if e.brut not in s1["brut"]["texte"]:
        raise Invalide("Le temps brut doit être recopié tel qu'il figure dans la ligne du journal.")
    ev = (op.art.sortie(2) or {}).get("evenement")
    if e.instant:
        try:
            t = rendre(secondes_entre(e.instant, e.instant))
        except (ValueError, TypeError):
            raise Invalide("Instant ISO avec fuseau attendu, par exemple 2014-10-12T03:10:00+02:00.") from None
        d = {"libelle": f"{e.etape.replace('_', ' ').capitalize()} : {s1['systeme']}", "origine": e.instant, "min_s": str(t), "max_s": str(t), "acteurs": [], "reserves": "Événement technique, sans utilisateur attribué."}
        ev = op.reviser(ev, d).code if ev else op.creer("E", d, titre=d["libelle"], etat="technique", deps=[s1["brut"]["ref"]]).code
    return Sortie({**e.model_dump(), "evenement": ev}, "realisee" if e.instant and e.etape != "inconnue" else "partielle",
                  "" if e.instant and e.etape != "inconnue" else "Étape ou fuseau inconnu : l'instant reste brut.")


class Attribution(Entree):
    niveau: Literal["compte", "appareil", "point_d_acces", "utilisateur", "action_humaine"] = Field(title="Niveau")
    valeur: str = Field(min_length=1, title="Code pseudonymisé")
    citation: str = Field(title="Passage qui l'établit à ce niveau", json_schema_extra=C)


class Distinguer(Entree):
    attributions: list[Attribution] = Field(default=[], title="Liens établis")
    appareil_partage: Literal["oui", "non", "inconnu"] = Field(title="Appareil partagé")
    automatisme: Literal["certain", "possible", "exclu", "inconnu"] = Field(title="Automatisme")
    synchronisation_differee: Literal["possible", "exclue", "inconnue"] = Field(title="Synchronisation différée")
    donnee_dupliquee: Literal["possible", "exclue", "inconnue"] = Field(title="Donnée dupliquée")
    exclusions: str | None = Field(None, title="Passage qui fonde les exclusions", json_schema_extra=C)


@operation("M27.3", Distinguer)
def distinguer(op: Op, e: Distinguer) -> Sortie:
    op.section(1)
    par = {}
    for a in e.attributions:
        if a.niveau in par:
            raise Invalide(f"Niveau « {a.niveau} » saisi deux fois.")
        par[a.niveau] = {"valeur": a.valeur, "citation": op.citer(a.citation)["ref"]}
    if ("exclu" in (e.automatisme,) or "exclue" in (e.synchronisation_differee, e.donnee_dupliquee)) and not e.exclusions:
        raise Invalide("Exclure un automatisme, un différé ou un doublon demande un passage.")
    if e.exclusions:
        op.citer(e.exclusions)
    obst = [t for c, t in ((e.appareil_partage != "non", "appareil partagé ou usage inconnu"), (e.automatisme != "exclu", "automatisme non exclu"), (e.synchronisation_differee != "exclue", "synchronisation différée non exclue"),
                           (e.donnee_dupliquee != "exclue", "donnée dupliquée non exclue")) if c]
    for n in ("utilisateur", "action_humaine"):
        if n in par and obst:
            raise Invalide(f"Aucune attribution à un {n.replace('_', ' ')} tant que subsiste : {', '.join(obst)}.")
    niv = {n: {**par[n], "etat": "établi"} if n in par else {"valeur": None, "citation": None, "etat": "indéterminé"} for n in NIVEAUX}
    return Sortie({**e.model_dump(exclude={"attributions"}), "niveaux": niv, "obstacles": obst, "utilisateur_present": "indéterminé" if "utilisateur" not in par else "à confirmer par une trace indépendante"})


class Localiser(Entree):
    sans_objet: bool = Field(default=False, title="La trace ne localise rien")
    zone: str | None = Field(None, title="Zone documentée")
    incertitude: str | None = Field(None, title="Incertitude documentée", description="Par exemple : secteur de 3 km")
    citation: str | None = Field(None, title="Passage", json_schema_extra=C)
    personne_placee_en_un_point: bool = Field(default=False, title="Je place une personne en un point précis")


@operation("M27.4", Localiser)
def localiser(op: Op, e: Localiser) -> Sortie:
    op.section(3)
    precis = e.zone and re.search(r"\b\d{1,4}\s?(bis|ter)?,?\s(rue|avenue|boulevard|impasse|chemin|place|route|allée)\b|-?\d{1,3}[.,]\d{3,}\s*[,;/ ]\s*-?\d{1,3}[.,]\d{3,}|\b(appartement|chambre|domicile de|chez)\b", e.zone, re.I)
    if e.personne_placee_en_un_point or precis:
        raise Invalide("Un accès réseau situe au mieux un terminal dans une zone. Il ne place personne en un point.")
    if e.sans_objet:
        return Sortie({"localisation": "aucune", "zone": None, "incertitude": None})
    if not (e.zone and e.citation):
        raise EnAttente("Indiquez la zone et son passage, ou précisez que la trace ne localise rien.")
    return Sortie({"localisation": "terminal dans une zone", "zone": e.zone, "incertitude": e.incertitude, "citation": op.citer(e.citation)["ref"]}, "realisee" if e.incertitude else "partielle",
                  "" if e.incertitude else "Incertitude non documentée : la zone ne peut pas servir de borne.")


class Relier(Entree):
    trace_independante: str = Field(min_length=5, title="Trace indépendante qui relierait l'activité à une personne")
    moment: DateCivile = Field(title="Moment pertinent")
    dans_le_perimetre: bool = Field(title="Cette donnée est dans le périmètre autorisé")
    demande: str = Field(min_length=5, title="Service à qui la demander")


@operation("M27.5", Relier)
def relier(op: Op, e: Relier) -> Sortie:
    s3 = op.section(3)
    return Sortie({**e.model_dump(), "statut": "à demander par le responsable" if e.dans_le_perimetre else "hors périmètre, non utilisée", "obstacles_restants": s3["obstacles"]},
                  "realisee" if e.dans_le_perimetre else "partielle", "" if e.dans_le_perimetre else "Donnée hors du périmètre autorisé.")


@vues("M27")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "comparaison", "titre": "Journal brut et interprétation", "gauche": {"titre": "Journal", "blocs": [{"type": "citation", "titre": s1["champ"], **s1["brut"]}]},
                    "droite": {"titre": "Interprétation", "blocs": [{"type": "texte", "titre": s1["systeme"], "paragraphes": [s1["interpretation"] or "Signification non vérifiée à la date des faits."]}]}})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "De l'événement à la personne", "colonnes": ["Niveau", "Valeur", "État", "Passage"], "lignes": [[n.replace("_", " "), v["valeur"], v["etat"], {"ref": v["citation"]} if v["citation"] else None] for n, v in s3["niveaux"].items()]})
        res.append({"type": "liste", "titre": "Ce qui empêche d'attribuer", "elements": s3["obstacles"] or ["Rien de relevé"]})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "Temps bruts", "colonnes": ["Étape", "Valeur brute", "Événement"], "lignes": [[s2["etape"], s2["brut"], {"ref": s2["evenement"]} if s2["evenement"] else None], *([k, v, None] for k, v in s2["autres_etapes"].items())]})
    return res
