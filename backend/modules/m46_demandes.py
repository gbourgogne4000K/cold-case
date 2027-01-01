"""M46 • Préparer une demande d'archives. Un brouillon, jamais un envoi : aucun code de transmission n'existe ici."""
from __future__ import annotations

import datetime as dt
import re
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

ACCUSATOIRE = ("coupable", "meurtrier", "assassin", "dissimul", "menti", "complice", "étouff", "négligence")


class Depositaire(Entree):
    organisme: str = Field(min_length=3, title="Organisme dépositaire probable")
    cote: str | None = Field(None, title="Cote ou inventaire qui le désigne")
    appui: str | None = Field(None, title="Passage qui l'indique", json_schema_extra={"widget": "citation"})
    service_confirme: bool = Field(title="Service confirmé")
    canal_public: str | None = Field(None, title="Canal public vérifié")
    procedure: str | None = Field(None, title="Procédure applicable")


@operation("M46.1", Depositaire)
def depositaire(op: Op, e: Depositaire) -> Sortie:
    if not e.cote and not e.appui:
        raise EnAttente("Une cote ou un passage doit désigner l'organisme.")
    d = e.model_dump()
    if e.appui:
        d["appui"] = op.citer(e.appui)["ref"]
    av = [t for c, t in ((not e.service_confirme, "Destinataire à vérifier."), (not e.canal_public, "Canal public non vérifié."), (not e.procedure, "Procédure applicable non vérifiée.")) if c]
    return Sortie({**d, "a_verifier": av}, "partielle" if av else "realisee", " ".join(av), titre=f"Demande à {e.organisme}"[:200])


class Document(Entree):
    intitule: str = Field(min_length=3, title="Document existant visé")
    reference: str = Field(min_length=1, title="Référence")
    debut: dt.date = Field(title="Période, début")
    fin: dt.date = Field(title="Période, fin")
    annexe: str | None = Field(None, title="Annexe précise")
    partie_suffisante: str = Field(min_length=3, title="Partie qui suffit")
    test: str | None = Field(None, title="Test servi", json_schema_extra={"widget": "ref:T"})


@operation("M46.2", Document)
def document(op: Op, e: Document) -> Sortie:
    if e.fin < e.debut:
        raise Invalide("La période se termine avant de commencer.")
    if e.test:
        op.objet(e.test, "T")
    larges = re.search(r"\b(tou(t|s|tes)|intégral|ensemble du dossier|dossier complet)\b", e.partie_suffisante, re.I)
    return Sortie(e.model_dump(mode="json"), alertes=["Demande large : une annexe ou un inventaire suffirait peut-être."] if larges else [])


class Minimum(Entree):
    demande_minimale: str = Field(min_length=5, title="Minimum utile")
    replis: list[Literal["version_expurgee", "consultation_sur_place", "inventaire", "attestation_absence"]] = Field(min_length=1, title="Solutions de repli")


@operation("M46.3", Minimum)
def minimum(op: Op, e: Minimum) -> Sortie:
    op.section(2)
    if len(set(e.replis)) != len(e.replis):
        raise Invalide("Une solution de repli est citée deux fois.")
    return Sortie(e.model_dump())


REPLIS = {"version_expurgee": "une version expurgée", "consultation_sur_place": "une consultation sur place", "inventaire": "l'inventaire correspondant",
          "attestation_absence": "une réponse indiquant que la pièce n'est pas conservée"}


class Brouillon(Entree):
    objet_neutre: str = Field(min_length=5, title="Motif neutre de la demande")
    termes_personnels: list[str] = Field(default=[], title="Termes à ne jamais faire figurer")


@operation("M46.4", Brouillon)
def brouillon(op: Op, e: Brouillon) -> Sortie:
    s1, s2, s3 = op.section(1), op.section(2), op.section(3)
    texte = "\n\n".join([
        f"À l'attention de : {s1['organisme']}" + ("" if s1["service_confirme"] else " [destinataire à vérifier]"),
        f"Objet : demande de communication, référence {s2['reference']}" + ("" if s1["cote"] else " [référence non vérifiée]"),
        "Madame, Monsieur,",
        f"{e.objet_neutre.rstrip('.')}. Je souhaite obtenir la communication du document suivant : {s2['intitule']}, pour la période du {s2['debut']} au {s2['fin']}"
        + (f", annexe « {s2['annexe']} »" if s2["annexe"] else "") + f". La partie suivante suffirait : {s2['partie_suffisante'].rstrip('.')}.",
        f"Demande minimale : {s3['demande_minimale'].rstrip('.')}. À défaut, je vous remercie de m'indiquer si vous pouvez proposer " + ", ou ".join(REPLIS[r] for r in s3["replis"]) + ".",
        "Merci de m'indiquer une estimation des frais éventuels avant tout engagement.", "Je vous prie d'agréer, Madame, Monsieur, mes salutations distinguées."])
    if acc := [t for t in ACCUSATOIRE if t in texte.lower()]:
        raise Invalide("Le brouillon contient un terme accusatoire : " + ", ".join(acc))
    if any(t.lower() in texte.lower() for t in e.termes_personnels):
        raise Invalide("Le brouillon contient une donnée personnelle à retirer.")
    return Sortie({"texte": texte, "statut": "non envoyée", "non_verifies": s1["a_verifier"]}, alertes=s1["a_verifier"])


class Suivi(Entree):
    etape: Literal["non_envoyee", "envoyee_par_le_responsable", "reponse_recue", "refus", "relance"] = Field(title="Étape, renseignée à la main")
    date: dt.date | None = Field(None, title="Date")
    interlocuteur: str | None = Field(None, title="Interlocuteur institutionnel")
    reponse: str | None = Field(None, title="Réponse ou restrictions")
    portee_refus: str | None = Field(None, title="Portée exacte du refus")
    justification_relance: str | None = Field(None, title="Ce qui justifie la relance")


@operation("M46.5", Suivi, rejouable=False)
def suivi(op: Op, e: Suivi) -> Sortie:
    op.section(4)
    hist = (op.art.sortie(5) or {}).get("historique", [])
    if e.etape != "non_envoyee" and not e.date:
        raise Invalide("Une étape réalisée doit être datée.")
    if e.date and e.date > dt.date.today():
        raise Invalide("Une étape réalisée ne peut pas être datée dans le futur.")
    if e.etape in ("reponse_recue", "refus", "relance") and not any(h["etape"] == "envoyee_par_le_responsable" for h in hist):
        raise EnAttente("Aucun envoi par le responsable n'est consigné : notez-le d'abord.")
    if e.date and (d := [h["date"] for h in hist if h["date"]]) and e.date.isoformat() < max(d):
        raise Invalide(f"Cette étape précède la dernière étape consignée ({max(d)}).")
    if e.etape == "refus" and not e.portee_refus:
        raise Invalide("Précisez la portée exacte du refus : il ne démontre pas l'absence de la pièce.")
    if e.etape == "relance" and not e.justification_relance:
        raise Invalide("Une relance doit apporter une justification.")
    return Sortie({"historique": [*hist, e.model_dump(mode="json")], "etape": e.etape})


@vues("M46")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s4 := art.sortie(4):
        res.append({"type": "texte", "titre": "Brouillon, non envoyé", "paragraphes": s4["texte"].split("\n\n")})
        res.append({"type": "liste", "titre": "À vérifier avant tout envoi", "elements": s4["non_verifies"] or ["Relecture humaine"]})
    elif s1 := art.sortie(1):
        res.append({"type": "liste", "titre": f"{s1['organisme']}", "elements": s1["a_verifier"] or ["Service, canal et procédure vérifiés"]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Suivi", "colonnes": ["Étape", "Date", "Interlocuteur", "Réponse"],
                    "lignes": [[h["etape"].replace("_", " "), h["date"], h["interlocuteur"], h["reponse"] or h["portee_refus"]] for h in s5["historique"]]})
    return res
