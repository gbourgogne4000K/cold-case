"""M31 • Comparer à des textes de référence : recherche figée d'avance, dénominateurs, contrôles, aucune attribution."""
from __future__ import annotations

import datetime as dt
import hashlib
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.analysis import textes
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile, avant
from backend.modules.m17_heures import calculer
from backend.storage.models import Unite

Regle = Literal["minuscules", "accents", "ligatures", "traits"]
PETIT = 2000  # fenêtres : en deçà, le résultat reste descriptif


class Definir(Entree):
    cible: str = Field(title="Passage cible", json_schema_extra={"widget": "citation"})
    date_cible: DateCivile | None = Field(None, title="Date de l'écrit étudié", description="Année, mois ou jour. Vide si inconnue")
    langue_cible: str = Field("fr", min_length=2, title="Langue de l'écrit étudié")
    suites: list[str] = Field(min_length=1, title="Suites de mots à chercher")
    variantes: list[str] = Field(default=[], title="Variantes")
    regles: list[Regle] = Field(default=["minuscules"], title="Normalisation")
    exploratoire: bool = Field(title="Recherche exploratoire", description="Cochez si les suites ont été choisies après lecture du corpus")


@operation("M31.1", Definir, rejouable=False)
def definir(op: Op, e: Definir) -> Sortie:
    c = op.citer(e.cible)
    toutes = list(dict.fromkeys([*e.suites, *e.variantes]))
    for s in e.suites:
        if calculer(textes.compter, c["texte"], s, e.regles)["occurrences"] == 0:
            raise Invalide(f"« {s} » ne figure pas dans le passage cible. Placez-la parmi les variantes.")
    if op.art.sortie(4) and op.art.sortie(1)["toutes"] != toutes:
        e = e.model_copy(update={"exploratoire": True})
    return Sortie({**e.model_dump(), "cible": c, "toutes": toutes, "fixee_le": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "decoupage": "mots, trait d'union interne conservé, apostrophe séparatrice"},
                  alertes=["Recherche exploratoire : un résultat devra être confirmé sur un autre corpus."] if e.exploratoire else [], titre=f"Recherche sur {c['ref']}")


class Texte(Entree):
    source: str = Field(title="Pièce", json_schema_extra={"widget": "source"})
    groupe: Literal["reference", "temoin_exterieur"] = Field(title="Groupe")
    origine: Literal["verifiee", "texte_revise", "attribution_incertaine"] = Field(title="Origine")
    date: DateCivile | None = Field(None, title="Date", description="Année, mois ou jour")
    genre: str = Field(min_length=2, title="Genre")
    langue: str = Field(min_length=2, title="Langue")


class Corpus(Entree):
    textes: list[Texte] = Field(min_length=1, title="Textes")


def _texte(op: Op, code: str) -> str:
    s = op.source(code)
    return "\n".join(op.ctx.db.scalars(select(Unite.texte).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev, Unite.type.notin_(("commentaire", "note"))).order_by(Unite.numero)))


@operation("M31.2", Corpus)
def corpus(op: Op, e: Corpus) -> Sortie:
    cible = op.section(1)["cible"]["ref"].split("@")[0]
    res, vus, ecartes = [], {}, []
    for t in e.textes:
        if t.source == cible:
            raise Invalide("La pièce cible ne peut pas figurer dans son propre corpus.")
        tx = _texte(op, t.source)
        emp = hashlib.sha256(" ".join(textes.normaliser(tx, ("minuscules",)).split()).encode()).hexdigest()
        if emp in vus:
            ecartes.append({"source": t.source, "copie_de": vus[emp]})
            continue
        vus[emp] = t.source
        res.append({**t.model_dump(), "mots": len(textes.decouper(tx)), "empreinte": emp[:16]})
    tard, inconnues = [], []
    for r in res:
        r["anterieur"] = avant(r["date"], op.section(1)["date_cible"]) if r["date"] and op.section(1)["date_cible"] else None
        if r["anterieur"] is False:
            tard.append(r["source"])
        elif r["anterieur"] is None:
            inconnues.append(r["source"])
    if reference_tardive := [r["source"] for r in res if r["source"] in tard and r["groupe"] == "reference"]:
        raise Invalide(f"Texte de référence postérieur à l'écrit étudié : {', '.join(reference_tardive)}. Classez-le parmi les témoins extérieurs ou retirez-le.")
    langues = {r["langue"].casefold() for r in res} | {op.section(1)["langue_cible"].casefold()}
    genres = {r["genre"].casefold() for r in res if r["groupe"] == "reference"}
    mots_cible = len(textes.decouper(op.section(1)["cible"]["texte"]))
    manque = [] if op.section(1)["date_cible"] else ["date de l'écrit inconnue"]
    manque += [f"antériorité non établie pour {', '.join(inconnues)}"] if inconnues and op.section(1)["date_cible"] else []
    return Sortie({"textes": res, "copies_ecartees": ecartes, "volumes": {g: sum(r["mots"] for r in res if r["groupe"] == g) for g in ("reference", "temoin_exterieur")}},
                  "partielle" if manque else "realisee", ("Corpus antérieur à démontrer : " + " ; ".join(manque) + ".") if manque else "",
                  alertes=[f"{c['source']} est une copie de {c['copie_de']} : écartée du compte." for c in ecartes] 
                  + (["Le corpus et l'écrit ne sont pas tous dans la même langue : la comparaison de mots n'est pas homogène."] if len(langues) > 1 else [])
                  + ([f"Genres différents dans les références : {', '.join(sorted(genres))}."] if len(genres) > 1 else [])
                  + [f"{r['source']} compte {r['mots']} mots, contre {mots_cible} pour le passage : longueurs peu comparables." for r in res if r["mots"] < mots_cible or r["mots"] > 200 * max(1, mots_cible)])


class Controles(Entree):
    controle_positif: str = Field(min_length=2, title="Suite dont la présence est connue")
    source_controle: str = Field(title="Pièce qui la contient", json_schema_extra={"widget": "source"})


@operation("M31.3", Controles)
def controles(op: Op, e: Controles) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    r = calculer(textes.compter, _texte(op, e.source_controle), e.controle_positif, s1["regles"])
    if r["occurrences"] == 0:
        raise Invalide("Le contrôle positif échoue : la méthode ne retrouve pas une suite censée être présente.")
    ext = [t["source"] for t in s2["textes"] if t["groupe"] == "temoin_exterieur"]
    return Sortie({**e.model_dump(), "occurrences_controle": r["occurrences"], "temoins_exterieurs": ext}, "realisee" if ext else "partielle", "" if ext else "Aucun ensemble de comparaison extérieur.")


class Rapporter(Entree):
    pass


@operation("M31.4", Rapporter)
def rapporter(op: Op, e: Rapporter) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    op.section(3)
    res = []
    for g in ("reference", "temoin_exterieur"):
        ts = [{"code": t["source"], "texte": _texte(op, t["source"])} for t in s2["textes"] if t["groupe"] == g]
        for s in s1["toutes"]:
            if ts:
                r = calculer(textes.rechercher, ts, s, s1["regles"])
                res.append({"groupe": g, "suite": s, "textes": r["textes"], "exact": r["exact"], "normalise": r["normalise"],
                            "contextes": [{"source": x["code"], "extrait": f"{p['avant']}{p['extrait']}{p['apres']}".strip()} for x in r["par_texte"] for p in x["normalise"]["positions"]][:50]})
    code = op.calcul("corpus", textes.VERSION, {"suites": s1["toutes"], "regles": s1["regles"], "corpus": [[t["source"], t["empreinte"]] for t in s2["textes"]]}, {"lignes": [{k: r[k] for k in ("groupe", "suite", "textes", "exact", "normalise")} for r in res]}, "Correspondances")
    petit = any(r["normalise"]["fenetres"] < PETIT for r in res)
    return Sortie({"calcul": code, "lignes": res, "comparaisons_essayees": len(s1["toutes"]), "descriptif": petit, "attribution": "aucune"}, alertes=["Corpus trop petit pour une comparaison de fréquence : résultat descriptif."] if petit else [])


class Repeter(Entree):
    formules_courantes: list[str] = Field(default=[], title="Formules courantes à retirer")
    conclusion: str = Field(min_length=10, title="Ce que ce résultat permet de dire")


@operation("M31.5", Repeter)
def repeter(op: Op, e: Repeter) -> Sortie:
    s1, s4 = op.section(1), op.section(4)
    if any(m in e.conclusion.casefold() for m in ("est l'auteur", "est l’auteur", "a écrit ce", "prouve que")):
        raise Invalide("Une correspondance ne tranche pas l'auteur.")
    cour = {textes.normaliser(f, s1["regles"]) for f in e.formules_courantes}
    garde = [r for r in s4["lignes"] if textes.normaliser(r["suite"], s1["regles"]) not in cour]
    if not garde:
        raise EnAttente("Toutes les suites sont des formules courantes : il ne reste rien à comparer.")
    sens = [r["suite"] for r in garde if r["exact"]["occurrences"] != r["normalise"]["occurrences"]]
    return Sortie({**e.model_dump(), "lignes_restantes": [{k: r[k] for k in ("groupe", "suite", "exact", "normalise")} for r in garde], "sensibles_a_la_normalisation": sorted(set(sens)), "auteur": "indéterminé"})


@vues("M31")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "citation", "titre": "Passage cible", **s1["cible"]})
    if s4 := art.sortie(4):
        f = lambda x: f"{x['occurrences']} sur {x['fenetres']} fenêtres, {x['textes_avec']} texte(s)"  # noqa: E731
        res.append({"type": "tableau", "titre": f"Correspondances, {s4['comparaisons_essayees']} suite(s) essayée(s)", "colonnes": ["Groupe", "Suite", "Sans normalisation", "Avec normalisation"],
                    "lignes": [[r["groupe"].replace("_", " "), r["suite"], f(r["exact"]), f(r["normalise"])] for r in s4["lignes"]]})
        res.append({"type": "tableau", "titre": "Contextes", "colonnes": ["Pièce", "Extrait"], "lignes": [[{"ref": c["source"]}, c["extrait"]] for r in s4["lignes"] for c in r["contextes"]]})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "Corpus", "colonnes": ["Pièce", "Groupe", "Origine", "Date", "Mots"], "lignes": [[{"ref": t["source"]}, t["groupe"].replace("_", " "), t["origine"].replace("_", " "), t["date"], t["mots"]] for t in s2["textes"]]})
    return res


