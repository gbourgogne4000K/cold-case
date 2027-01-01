"""M28 • Tester la valeur d'une absence : production, conservation, couverture, détection et compte rendu, maillon par maillon."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import plages
from backend.analysis.exact import exact, rendre
from backend.domain.erreurs import Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import Heure, calculer

C = {"widget": "citation"}


class Attendue(Entree):
    hypothese: str = Field(title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    attendue: bool = Field(title="La trace devrait exister")
    mecanisme: str = Field(min_length=5, title="Mécanisme qui la produirait")
    sans_trace_si: str = Field(min_length=3, title="Circonstances où elle ne se formerait pas")


class Definir(Entree):
    trace: str = Field(min_length=3, title="Trace recherchée")
    sous_hypotheses: list[Attendue] = Field(min_length=2, title="Sous chaque hypothèse")


@operation("M28.1", Definir)
def definir(op: Op, e: Definir) -> Sortie:
    hs = [x.hypothese for x in e.sous_hypotheses]
    if len(set(hs)) != len(hs):
        raise Invalide("Une hypothèse est citée deux fois.")
    for h in hs:
        op.objet(h, "H")
    return Sortie(e.model_dump(), titre=f"Absence : {e.trace}"[:200])


class Persister(Entree):
    delai: str = Field(min_length=1, title="Délai avant la recherche")
    conservation: Literal["documentee", "insuffisante", "inconnue"] = Field(title="Conservation jusqu'à la recherche")
    citation: str | None = Field(None, title="Passage", json_schema_extra=C)
    manipulations: list[str] = Field(default=[], title="Manipulations connues")


@operation("M28.2", Persister)
def persister(op: Op, e: Persister) -> Sortie:
    op.section(1)
    if e.conservation == "documentee" and not e.citation:
        raise Invalide("Une conservation documentée doit citer son passage.")
    return Sortie({**e.model_dump(), "citation": op.citer(e.citation)["ref"] if e.citation else None, "maillon": "établi" if e.conservation == "documentee" else "rompu" if e.conservation == "insuffisante" else "inconnu"})


class PlageObs(Entree):
    debut: Heure = Field(title="Début")
    fin: Heure = Field(title="Fin")


class Couvrir(Entree):
    zone_visee: str = Field(min_length=2, title="Zone visée")
    zone_couverte: Literal["oui", "non", "inconnue"] = Field(title="Zone couverte")
    vise_de: Heure = Field(title="Période visée, début")
    vise_a: Heure = Field(title="Période visée, fin")
    observees: list[PlageObs] = Field(default=[], title="Plages réellement observées")
    fonctionnement: Literal["verifie", "defaillant", "inconnu"] = Field(title="État de fonctionnement")
    detection: Literal["possible", "impossible", "inconnue"] = Field(title="Détection possible par la méthode")
    citation: str = Field(title="Passage sur la couverture", json_schema_extra=C)


@operation("M28.3", Couvrir)
def couvrir(op: Op, e: Couvrir) -> Sortie:
    op.section(1)
    a, b = exact(e.vise_de), exact(e.vise_a)
    if b < a:
        raise Invalide("La période visée est inversée.")
    obs = [(exact(p.debut), exact(p.fin)) for p in e.observees]
    un = calculer(plages.union, obs, True)
    # Un instant isolé est couvert s'il tombe dans une plage observée ; une période, si rien n'en dépasse.
    lacunes = ([] if any(x <= a < y for x, y in un) else [(a, b)]) if a == b else calculer(plages.difference, [(a, b)], un, True)
    statut = "couverte" if not lacunes else "hors_couverture" if a == b or calculer(plages.difference, [(a, b)], un, True) == [(a, b)] else "partiellement_couverte"
    code = op.calcul("plages", plages.VERSION, {"vise": [rendre(a), rendre(b)], "observe": rendre([list(p) for p in obs])}, {"lacunes": rendre([list(x) for x in lacunes]), "statut": statut}, "Couverture de la période visée")
    ok = statut == "couverte" and e.zone_couverte == "oui" and e.fonctionnement == "verifie" and e.detection == "possible"
    motifs = [t for c, t in ((statut != "couverte", statut.replace("_", " ")), (e.zone_couverte != "oui", f"zone couverte : {e.zone_couverte}"), (e.fonctionnement != "verifie", f"fonctionnement {e.fonctionnement}"), (e.detection != "possible", f"détection {e.detection}")) if c]
    return Sortie({**e.model_dump(exclude={"observees"}), "citation": op.citer(e.citation)["ref"], "observees": rendre([list(x) for x in un]), "lacunes": rendre([list(x) for x in lacunes]), "statut": statut, "calcul": code,
                   "maillon": "établi" if ok else "rompu", "motifs": motifs})


class Resultat(Entree):
    genre: Literal["negatif_explicite", "non_concluant", "recherche_inconnue", "document_absent", "publication_partielle"] = Field(title="Nature du résultat")
    citation: str | None = Field(None, title="Passage", json_schema_extra=C)


@operation("M28.4", Resultat)
def resultat(op: Op, e: Resultat) -> Sortie:
    op.section(1)
    if e.genre in ("negatif_explicite", "non_concluant") and not e.citation:
        raise Invalide("Un résultat négatif ou non concluant doit citer le compte rendu. Sinon, la recherche est inconnue ou le document absent.")
    return Sortie({"genre": e.genre, "citation": op.citer(e.citation)["ref"] if e.citation else None, "maillon": "établi" if e.genre == "negatif_explicite" else "inconnu"})


class Conclure(Entree):
    controle_manquant: str = Field(min_length=5, title="Contrôle qui manque ou qui confirmerait")


@operation("M28.5", Conclure, rejouable=True)
def conclure(op: Op, e: Conclure) -> Sortie:
    s1, s2, s3, s4 = (op.section(k) for k in (1, 2, 3, 4))
    att = {x["hypothese"]: x["attendue"] for x in s1["sous_hypotheses"]}
    maillons = {"production": "établi" if any(att.values()) else "rompu", "conservation": s2["maillon"], "couverture et détection": s3["maillon"], "compte rendu": s4["maillon"]}
    rompus = [k for k, v in maillons.items() if v != "établi"]
    diff = len(set(att.values())) > 1
    utile = diff and not rompus
    cle = "; ".join(s3["motifs"])
    res = {"maillons": maillons, "distingue_les_hypotheses": diff, "utilisable_comme_exclusion": utile, "hypotheses_ouvertes": list(att) if not utile else [h for h, a in att.items() if not a],
           "fragilisees_sous_condition": [h for h, a in att.items() if a] if utile else [], "statut": "non-détection étayée" if utile else s3["statut"].replace("_", " ") if s3["statut"] != "couverte" else "absence sans valeur d'exclusion",
           "controle_manquant": e.controle_manquant}
    al = [] if utile else ["L'absence ne distingue pas les hypothèses."] if not diff else [f"Maillons non établis : {', '.join(rompus)}" + (f" ({cle})" if cle else "") + ". L'absence n'exclut rien."]
    return Sortie(res, alertes=al)


@vues("M28")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s3 := art.sortie(3):
        n = lambda x: float(exact(x))  # noqa: E731 - affichage seulement
        res.append({"type": "bandes", "titre": "Période visée et plages observées", "unite": "s", "total": None,
                    "pistes": [{"nom": "Visée", "plages": [[n(s3["vise_de"]), n(s3["vise_a"])]]}, {"nom": "Observée", "plages": [[n(a), n(b)] for a, b in s3["observees"]]}, {"nom": "Lacunes", "plages": [[n(a), n(b)] for a, b in s3["lacunes"]]}]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Maillons", "colonnes": ["Maillon", "État"], "lignes": [[k, v] for k, v in s5["maillons"].items()]})
        res.append({"type": "texte", "titre": "Portée de l'absence", "paragraphes": [s5["statut"].capitalize(), "Hypothèses ouvertes : " + ", ".join(s5["hypotheses_ouvertes"]), f"Contrôle : {s5['controle_manquant']}"]})
    return res


