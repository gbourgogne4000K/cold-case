"""M29 • Décomposer un message : support, versions, unités de sens, montants et échéances relatives sans date privilégiée."""
from __future__ import annotations

import datetime as dt
from fractions import Fraction
from typing import Literal

from pydantic import Field

from backend.analysis import textes
from backend.analysis.exact import Exact, exact, rendre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile, avant
from backend.modules.m17_heures import calculer

C = {"widget": "citation"}


class Support(Entree):
    passages: list[str] = Field(min_length=1, title="Passages du message, dans l'ordre", json_schema_extra=C)
    pages: int | None = Field(None, ge=1, title="Nombre de pages ou faces")
    ordre_etabli: bool = Field(title="Ordre des pages établi")
    langue: str = Field(min_length=2, title="Langue")
    illisibles: list[str] = Field(default=[], title="Passages illisibles", description="Décrits par leur emplacement")
    versions: list[str] = Field(default=[], title="Versions concurrentes", json_schema_extra={"widget": "source"})


@operation("M29.1", Support)
def support(op: Op, e: Support) -> Sortie:
    ps = [op.citer(p) for p in e.passages]
    if len({p["ref"] for p in ps}) != len(ps):
        raise Invalide("Un passage est cité deux fois.")
    for v in e.versions:
        op.source(v)
    return Sortie({**e.model_dump(), "passages": ps, "texte": "\n".join(p["texte"] for p in ps)}, "realisee" if e.ordre_etabli else "partielle",
                  "" if e.ordre_etabli else "Ordre des pages non établi.", [f"{len(e.illisibles)} passage(s) illisible(s) laissés vides."] if e.illisibles else [], titre="Message")


class Normaliser(Entree):
    regles: list[Literal["minuscules", "accents", "ligatures", "traits"]] = Field(default=[], title="Règles de normalisation")
    traduction: str | None = Field(None, title="Traduction", json_schema_extra={"widget": "texte_long"})
    variantes: list[str] = Field(default=[], title="Variantes de lecture qui changent le sens")


@operation("M29.2", Normaliser)
def normaliser(op: Op, e: Normaliser) -> Sortie:
    t = op.section(1)["texte"]
    n = calculer(textes.normaliser, t, e.regles)
    return Sortie({"original": t, "normalise": n, "regles": {r: textes.REGLES[r] for r in e.regles}, "modifie": n != t, "traduction": e.traduction, "variantes": e.variantes},
                  alertes=["La traduction est une lecture : les citations renvoient à l'original."] if e.traduction else [])


class Segment(Entree):
    texte: str = Field(min_length=1, title="Mots exacts du message")
    fonction: Literal["demande", "promesse", "delai", "affirmation", "condition", "menace", "salutation", "changement_de_destinataire", "reference_ambigue", "autre"] = Field(title="Fonction")
    destinataire: str | None = Field(None, title="Destinataire apparent")
    assertion: str | None = Field(None, title="Assertion liée", json_schema_extra={"widget": "ref:A"})


class Segmenter(Entree):
    segments: list[Segment] = Field(min_length=1, title="Unités de sens, dans l'ordre")


@operation("M29.3", Segmenter)
def segmenter(op: Op, e: Segmenter) -> Sortie:
    s1 = op.section(1)
    t, pos, res = s1["texte"], 0, []
    for s in e.segments:
        i = t.find(s.texte, pos)
        if i < 0:
            raise Invalide(f"« {s.texte} » ne se trouve pas à la suite dans le message : recopiez les mots exacts, dans l'ordre.")
        if s.assertion:
            op.objet(s.assertion, "A")
        k, reste = 0, i
        for k, p in enumerate(s1["passages"]):  # passage d'origine du segment
            if reste <= len(p["texte"]):
                break
            reste -= len(p["texte"]) + 1
        res.append({**s.model_dump(), "debut": i, "fin": i + len(s.texte), "ref": s1["passages"][k]["ref"]})
        pos = i + len(s.texte)
    hors, fin = [], 0
    for r in [*res, {"debut": len(t), "fin": len(t)}]:
        if t[fin:r["debut"]].strip(" \n.,;:!?«»\"'"):
            hors.append(t[fin:r["debut"]].strip())
        fin = r["fin"]
    dest = [r["destinataire"] for r in res if r["destinataire"]]
    return Sortie({"segments": res, "non_codes": hors}, "partielle" if hors else "realisee", f"Parties non codées : {' / '.join(hors)}" if hors else "",
                  ["Le destinataire change dans le message."] if len(set(dest)) > 1 else [])


class Montant(Entree):
    texte: str = Field(min_length=1, title="Mots du message")
    parties: list[Exact] = Field(min_length=1, title="Montants additionnés")
    total_annonce: Exact = Field(title="Total annoncé")


class Echeance(Entree):
    expression: str = Field(min_length=3, title="Expression relative, telle qu'écrite")
    redactions: list[dt.date] = Field(min_length=1, title="Dates de rédaction possibles")


class Tester(Entree):
    montants: list[Montant] = Field(default=[], title="Montants à contrôler")
    echeances: list[Echeance] = Field(default=[], title="Échéances relatives")


@operation("M29.4", Tester)
def tester(op: Op, e: Tester) -> Sortie:
    t = op.section(1)["texte"]
    if not e.montants and not e.echeances:
        raise EnAttente("Indiquez au moins un montant ou une échéance à contrôler.")
    ms, es = [], []
    for m in e.montants:
        if m.texte not in t:
            raise Invalide(f"« {m.texte} » ne figure pas dans le message.")
        s = sum((exact(x) for x in m.parties), Fraction(0))
        ms.append({"texte": m.texte, "somme": rendre(s), "annonce": rendre(exact(m.total_annonce)), "ecart": rendre(exact(m.total_annonce) - s)})
    for x in e.echeances:
        if x.expression not in t:
            raise Invalide(f"« {x.expression} » ne figure pas dans le message.")
        r = calculer(textes.echeances, x.expression, [d.isoformat() for d in x.redactions])
        es.append({"expression": x.expression, "calcul": op.calcul("echeances", textes.VERSION, {"expression": x.expression, "redactions": [d.isoformat() for d in x.redactions]}, r, f"Échéances de « {x.expression} »"), **r})
    return Sortie({"montants": ms, "echeances": es}, alertes=[f"« {m['texte']} » : écart de {m['ecart']} entre les parties et le total." for m in ms if m["ecart"] != 0]
                  + [f"« {x['expression']} » : plusieurs échéances possibles, aucune n'est privilégiée." for x in es if x["distinctes"] > 1])


class Fait(Entree):
    libelle: str = Field(min_length=3, title="Fait")
    connu_le: DateCivile = Field(title="Connu le")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Confronter(Entree):
    faits: list[Fait] = Field(default=[], title="Faits connus à différentes dates")
    redaction_au_plus_tard: DateCivile | None = Field(None, title="Rédaction au plus tard")
    effet: str = Field(min_length=3, title="Effet du message", description="Ce qu'il produit chez le lecteur")
    intention_supposee: str | None = Field(None, title="Intention supposée")
    consequence_observee: str | None = Field(None, title="Conséquence observée")
    appui_consequence: str | None = Field(None, title="Passage qui la montre", json_schema_extra=C)


@operation("M29.5", Confronter)
def confronter(op: Op, e: Confronter) -> Sortie:
    op.section(1)
    if e.consequence_observee and not e.appui_consequence:
        raise Invalide("Une conséquence observée doit citer un passage.")
    if e.intention_supposee and e.intention_supposee.casefold() == e.effet.casefold():
        raise Invalide("L'effet du message ne prouve pas l'intention : formulez-les séparément.")
    fs = [{**f.model_dump(), "citation": op.citer(f.citation)["ref"], "connu_avant_redaction": None if e.redaction_au_plus_tard is None else avant(f.connu_le, e.redaction_au_plus_tard)} for f in e.faits]
    return Sortie({**e.model_dump(), "faits": fs, "appui_consequence": op.citer(e.appui_consequence)["ref"] if e.appui_consequence else None, "statut_intention": "spéculation" if e.intention_supposee else "non examinée"})


@vues("M29")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "texte", "titre": "Message, fautes et ponctuation conservées", "paragraphes": [p["texte"] for p in s1["passages"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Unités de sens", "colonnes": ["Segment", "Fonction", "Destinataire", "Passage"], "lignes": [[s["texte"], s["fonction"].replace("_", " "), s["destinataire"], {"ref": s["ref"]}] for s in s3["segments"]]})
    if s4 := art.sortie(4):
        if s4["montants"]:
            res.append({"type": "tableau", "titre": "Montants", "colonnes": ["Passage", "Somme des parties", "Total annoncé", "Écart"], "lignes": [[m["texte"], m["somme"], m["annonce"], m["ecart"]] for m in s4["montants"]]})
        for x in s4["echeances"]:
            res.append({"type": "tableau", "titre": f"Échéances de « {x['expression']} »", "colonnes": ["Rédaction", "Échéance", "Lecture"], "lignes": [[v["redaction"], f"{v['jour']} {v['echeance'].replace('T', ' à ')}", v["lecture"]] for v in x["variantes"]]})
    return res
