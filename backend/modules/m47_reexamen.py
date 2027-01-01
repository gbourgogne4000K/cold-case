"""M47 • Préparer un réexamen spécialisé. Rien n'est supposé disponible ni faisable sans confirmation du dépositaire."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues


class Ancien(Entree):
    rapport: str = Field(title="Passage de l'ancien rapport", json_schema_extra={"widget": "citation"})
    ancienne_question: str = Field(min_length=5, title="Ancienne question")
    methode: str | None = Field(None, title="Méthode rapportée", description="Laisser vide si le rapport ne la dit pas")
    resultat: str = Field(min_length=3, title="Résultat rapporté")
    limites: str | None = Field(None, title="Limites rapportées")
    nouvelle_question: str = Field(min_length=5, title="Nouvelle question technique")


@operation("M47.1", Ancien)
def ancien(op: Op, e: Ancien) -> Sortie:
    c = op.citer(e.rapport)
    if e.ancienne_question.casefold() == e.nouvelle_question.casefold():
        raise Invalide("La nouvelle question est identique à l'ancienne : un réexamen n'apporterait rien de défini.")
    if not e.nouvelle_question.rstrip().endswith("?"):
        raise Invalide("Formulez la nouvelle question sous forme interrogative.")
    return Sortie({**e.model_dump(), "rapport": c}, alertes=[t for v, t in ((e.methode, "Méthode non précisée par le rapport."), (e.limites, "Limites non précisées par le rapport.")) if not v],
                  titre=e.nouvelle_question[:200])


class Support(Entree):
    element: str = Field(title="Élément concerné", min_length=2)
    quantite_restante: str | None = Field(None, title="Quantité restante, si un document la donne")
    appui_quantite: str | None = Field(None, title="Passage qui la donne", json_schema_extra={"widget": "citation"})
    examens_passes: list[str] = Field(default=[], title="Examens passés documentés")
    conservation: str | None = Field(None, title="Conditions de conservation documentées")
    appui_conservation: str | None = Field(None, title="Passage correspondant", json_schema_extra={"widget": "citation"})


@operation("M47.2", Support)
def support(op: Op, e: Support) -> Sortie:
    if e.quantite_restante and not e.appui_quantite or e.conservation and not e.appui_conservation:
        raise Invalide("Une quantité ou une conservation annoncée doit être rattachée au passage qui la donne.")
    q = op.citer(e.appui_quantite)["ref"] if e.appui_quantite else None
    c = op.citer(e.appui_conservation)["ref"] if e.appui_conservation else None
    conf = [t for v, t in ((q, "disponibilité à confirmer"), (c, "conservation à confirmer")) if not v]
    return Sortie({**e.model_dump(), "disponibilite": "documentée, à confirmer par le dépositaire" if q else "disponibilité à confirmer", "a_confirmer": conf},
                  "partielle" if conf else "realisee", ", ".join(conf))


class Gain(Entree):
    hypothese: str = Field(title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    si_confirme: str = Field(min_length=5, title="Si le résultat est confirmé")
    si_different: str = Field(min_length=5, title="Si le résultat diffère")


class Gains(Entree):
    gains: list[Gain] = Field(min_length=1, title="Gain par hypothèse")
    controles: list[str] = Field(min_length=1, title="Contrôles souhaités")
    risque_equivoque: str = Field(min_length=5, title="Risque de résultat équivoque")
    capacite_source: str | None = Field(None, title="Source compétente sur les capacités actuelles")


@operation("M47.3", Gains)
def gains(op: Op, e: Gains) -> Sortie:
    op.section(1)
    for g in e.gains:
        op.objet(g.hypothese, "H")
        if g.si_confirme.casefold() == g.si_different.casefold():
            raise Invalide(f"{g.hypothese} : si les deux résultats conduisent au même point, l'examen n'apporte rien.")
    return Sortie(e.model_dump(), "realisee" if e.capacite_source else "partielle", "" if e.capacite_source else "Capacités actuelles non vérifiées auprès d'une source compétente.")


class Service(Entree):
    service: str = Field(min_length=5, title="Service habilité")
    relecture_suffisante: Literal["oui", "non", "a_evaluer"] = Field(title="Une relecture documentaire suffirait")
    destructif: Literal["a_evaluer_par_le_service", "signale_par_le_service"] = Field(title="Caractère destructif")


@operation("M47.4", Service)
def service(op: Op, e: Service) -> Sortie:
    s2 = op.section(2)
    return Sortie({**e.model_dump(), "faisabilite": "à évaluer par le service", "points_soumis": [*s2["a_confirmer"], "faisabilité", "conservation", "caractère destructif"],
                   "proposition": "relecture documentaire d'abord" if e.relecture_suffisante != "non" else "avis préalable du service sur un nouvel examen"})


class Avis(Entree):
    autre_explication: str = Field(min_length=5, title="Autre explication à faire examiner")
    donnees_a_reproduire: list[str] = Field(min_length=1, title="Données nécessaires pour reproduire ou contester")
    conditions: str = Field(min_length=5, title="Conditions d'application à préciser")


@operation("M47.5", Avis)
def avis(op: Op, e: Avis) -> Sortie:
    s1, s3, s4 = op.section(1), op.section(3), op.section(4)
    if not s3["gains"]:
        raise EnAttente("Décrivez d'abord le gain par hypothèse.")
    note = [f"Question soumise : {s1['nouvelle_question']}", f"Résultat antérieur : {s1['resultat']} ({s1['rapport']['ref']}).",
            f"Méthode antérieure : {s1['methode'] or 'non précisée par le rapport'}.", f"Points à confirmer : {', '.join(s4['points_soumis'])}.",
            f"Merci d'examiner aussi l'explication suivante : {e.autre_explication.rstrip('.')}.", f"Conditions à préciser : {e.conditions.rstrip('.')}.",
            f"Données utiles à la reproduction : {', '.join(e.donnees_a_reproduire)}.", f"Risque de résultat équivoque : {s3['risque_equivoque'].rstrip('.')}."]
    return Sortie({**e.model_dump(), "note": note, "statut": "préparatoire, à valider par un professionnel"})


@vues("M47")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "comparaison", "titre": "Portée", "gauche": {"titre": "Examen passé", "blocs": [{"type": "citation", "titre": "Rapport", **s1["rapport"]}, {"type": "texte", "titre": "Question", "paragraphes": [s1["ancienne_question"]]}]},
                    "droite": {"titre": "Réexamen envisagé", "blocs": [{"type": "texte", "titre": "Question", "paragraphes": [s1["nouvelle_question"]]}]}})
    if s2 := art.sortie(2):
        res.append({"type": "liste", "titre": f"Support : {s2['element']}", "elements": [s2["disponibilite"], *s2["a_confirmer"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Gain attendu", "colonnes": ["Hypothèse", "Si confirmé", "Si différent"], "lignes": [[{"ref": g["hypothese"]}, g["si_confirme"], g["si_different"]] for g in s3["gains"]]})
    if s5 := art.sortie(5):
        res.append({"type": "texte", "titre": "Note technique préparatoire", "paragraphes": s5["note"]})
    return res
