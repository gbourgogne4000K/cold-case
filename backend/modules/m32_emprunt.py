"""M32 • Tester un emprunt possible : texte exact, disponibilité antérieure, source commune, auteur laissé ouvert."""
from __future__ import annotations

import datetime as dt
from difflib import SequenceMatcher
from typing import Literal

from pydantic import Field

from backend.analysis import textes
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile, avant, bornes

C = {"widget": "citation"}


class Rapprochement(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant court")
    passage: str = Field(title="Passage de l'autre écrit", json_schema_extra=C)
    langue: str = Field(min_length=2, title="Langue consultée")
    version: str = Field(min_length=1, title="Édition ou version consultée")


class Recenser(Entree):
    cible: str = Field(title="Passage de l'écrit étudié", json_schema_extra=C)
    langue_cible: str = Field(min_length=2, title="Langue de l'écrit")
    rapprochements: list[Rapprochement] = Field(min_length=1, title="Rapprochements proposés")


@operation("M32.1", Recenser)
def recenser(op: Op, e: Recenser) -> Sortie:
    c = op.citer(e.cible)
    if len({r.id for r in e.rapprochements}) != len(e.rapprochements):
        raise Invalide("Deux rapprochements portent le même identifiant.")
    res = []
    for r in e.rapprochements:
        p = op.citer(r.passage)
        if p["ref"] == c["ref"]:
            raise Invalide("Un passage ne se rapproche pas de lui-même.")
        res.append({**r.model_dump(), "passage": p})
    return Sortie({"cible": c, "langue_cible": e.langue_cible, "rapprochements": res}, alertes=[f"{r['id']} : langue différente, la comparaison de mots porte sur une traduction." for r in res if r["langue"] != e.langue_cible], titre=f"Emprunt possible, {c['ref']}")


class Qualifier(Entree):
    narratif: list[str] = Field(default=[], title="Rapprochements de récit, sans mots communs", description="Identifiants")


@operation("M32.2", Qualifier)
def qualifier(op: Op, e: Qualifier) -> Sortie:
    s1 = op.section(1)
    a = textes.decouper(s1["cible"]["texte"], ("minuscules",))
    ids = {r["id"] for r in s1["rapprochements"]}
    if set(e.narratif) - ids:
        raise Invalide("Rapprochement inconnu.")
    res = []
    for r in s1["rapprochements"]:
        tx = r["passage"]["texte"]
        b = textes.decouper(tx, ("minuscules",))
        blocs = [m for m in SequenceMatcher(None, [x["mot"] for x in a], [x["mot"] for x in b], autojunk=False).get_matching_blocks() if m.size]
        long_ = max((m.size for m in blocs), default=0)
        communs = [" ".join(x["mot"] for x in a[m.a:m.a + m.size]) for m in blocs if m.size >= 2]
        identique = [x["mot"] for x in a] == [x["mot"] for x in b]
        genre = "identité de mots" if identique else "proximité de formulation" if long_ >= 3 else "ressemblance narrative" if r["id"] in e.narratif else "simple thème commun"
        dans_a, dans_b = {x["mot"] for x in a}, {x["mot"] for x in b}
        res.append({"id": r["id"], "genre": genre, "suites_communes": communs, "plus_longue": long_, "propres_a_la_cible": sorted(dans_a - dans_b), "propres_a_l_autre": sorted(dans_b - dans_a)})
    return Sortie({"comparaisons": res})


class Edition(Entree):
    rapprochement: str = Field(title="Rapprochement")
    edition: str = Field(min_length=2, title="Édition")
    publiee_le: DateCivile = Field(title="Publiée le")
    heure: str | None = Field(None, title="Instant ISO avec fuseau", description="Si l'heure compte")
    lieu: str = Field(min_length=2, title="Lieu de diffusion")
    canal: str = Field(min_length=2, title="Canal")
    citation: str = Field(title="Passage", json_schema_extra=C)
    exposition: Literal["diffusion_possible", "acces_documente", "exposition_attestee"] = Field(title="Niveau établi")
    appui_exposition: str | None = Field(None, title="Passage qui l'atteste", json_schema_extra=C)


class Disponibilite(Entree):
    ecrit_le: DateCivile = Field(title="Date de l'écrit")
    instant_ecrit: str | None = Field(None, title="Instant ISO avec fuseau")
    lieu_ecrit: str | None = Field(None, title="Lieu de rédaction supposé")
    editions: list[Edition] = Field(min_length=1, title="Éditions")


def _instant(t: str) -> dt.datetime:
    try:
        x = dt.datetime.fromisoformat(t)
    except ValueError:
        x = None
    if x is None or x.tzinfo is None:
        raise Invalide("Instant ISO avec fuseau attendu, par exemple 2014-05-05T09:00:00+02:00.")
    return x


@operation("M32.3", Disponibilite)
def disponibilite(op: Op, e: Disponibilite) -> Sortie:
    ids = {r["id"] for r in op.section(1)["rapprochements"]}
    res = []
    for x in e.editions:
        if x.rapprochement not in ids:
            raise Invalide(f"Rapprochement inconnu : {x.rapprochement}.")
        if x.exposition != "diffusion_possible" and not x.appui_exposition:
            raise Invalide(f"{x.edition} : un accès ou une exposition doit citer son passage.")
        ant = _instant(x.heure) < _instant(e.instant_ecrit) if x.heure and e.instant_ecrit else avant(x.publiee_le, e.ecrit_le)
        res.append({**x.model_dump(), "citation": op.citer(x.citation)["ref"], "appui_exposition": op.citer(x.appui_exposition)["ref"] if x.appui_exposition else None,
                    "anterieure": ant, "constat": {True: "antérieure à l'écrit", False: "postérieure à l'écrit : elle n'explique pas un emprunt antérieur", None: "même période, ordre non établi"}[ant]})
    par = {i: [r for r in res if r["rapprochement"] == i] for i in ids}
    sans = sorted(i for i, v in par.items() if not any(r["anterieure"] for r in v))
    return Sortie({"ecrit_le": e.ecrit_le, "lieu_ecrit": e.lieu_ecrit, "editions": sorted(res, key=lambda r: bornes(r["publiee_le"])), "sans_edition_anterieure": sans, "recherche_d_edition_precedente": "ouverte" if sans else "sans objet"},
                  "partielle" if sans else "realisee", f"Aucune édition antérieure connue pour : {', '.join(sans)}. La recherche d'une édition précédente reste ouverte." if sans else "")


class Commune(Entree):
    source_commune: str | None = Field(None, title="Source commune plus ancienne", json_schema_extra=C)
    usage_banal: str | None = Field(None, title="Usage banal de la formule", description="Où et combien de fois")
    contre_exemples: list[str] = Field(default=[], title="Contre-exemples hors du corpus initial", json_schema_extra=C)
    recherches: list[str] = Field(default=[], title="Recherches faites, même sans résultat")
    attributions_sans_source: list[str] = Field(default=[], title="Attributions répétées sans source")


@operation("M32.4", Commune)
def commune(op: Op, e: Commune) -> Sortie:
    op.section(2)
    if not (e.source_commune or e.usage_banal or e.contre_exemples or e.recherches):
        raise EnAttente("Cherchez une source commune, un usage banal ou des contre-exemples, et consignez la recherche.")
    sc = op.citer(e.source_commune) if e.source_commune else None
    return Sortie({**e.model_dump(), "source_commune": sc, "contre_exemples": [op.citer(c) for c in e.contre_exemples], "emprunt_direct_necessaire": not (sc or e.usage_banal or e.contre_exemples)},
                  alertes=["Une autre origine peut expliquer la formule sans emprunt direct."] if sc or e.usage_banal or e.contre_exemples else [])


class Dire(Entree):
    renforcerait: str = Field(min_length=5, title="Document qui renforcerait l'emprunt")
    affaiblirait: str = Field(min_length=5, title="Document qui l'affaiblirait")


@operation("M32.5", Dire)
def dire(op: Op, e: Dire) -> Sortie:
    s2, s3 = op.section(2), op.section(3)
    if e.renforcerait.casefold() == e.affaiblirait.casefold():
        raise Invalide("Le même document ne peut pas être nommé pour les deux effets sans dire lequel de ses contenus compterait.")
    att = [x["rapprochement"] for x in s3["editions"] if x["exposition"] == "exposition_attestee" and x["anterieure"]]
    res = []
    for c in s2["comparaisons"]:
        i = c["id"]
        res.append({"id": i, "genre": c["genre"], "etat": "emprunt antérieur non expliqué par les éditions connues" if i in s3["sans_edition_anterieure"] else "exposition antérieure attestée" if i in att else "source antérieure possible"})
    return Sortie({**e.model_dump(), "rapprochements": res, "origine_de_la_formule": "ouverte", "auteur_de_l_ecrit": "indéterminé"})


@vues("M32")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        cmp_ = {c["id"]: c for c in (art.sortie(2) or {}).get("comparaisons", [])}
        for r in s1["rapprochements"]:
            c = cmp_.get(r["id"])
            res.append({"type": "comparaison", "titre": f"{r['id']}" + (f" : {c['genre']}" if c else ""), "gauche": {"titre": "Écrit étudié", "blocs": [{"type": "citation", "titre": "Passage", **s1["cible"]}, *([{"type": "liste", "titre": "Mots propres", "elements": c["propres_a_la_cible"]}] if c else [])]},
                        "droite": {"titre": r["version"], "blocs": [{"type": "citation", "titre": "Passage", **r["passage"]}, *([{"type": "liste", "titre": "Mots propres", "elements": c["propres_a_l_autre"]}] if c else [])]}})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": f"Diffusion, écrit daté du {s3['ecrit_le']}", "colonnes": ["Édition", "Date", "Lieu et canal", "Constat", "Passage"], "lignes": [[x["edition"], x["publiee_le"], f"{x['lieu']}, {x['canal']}", x["constat"], {"ref": x["citation"]}] for x in s3["editions"]]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Portée", "colonnes": ["Rapprochement", "État"], "lignes": [[r["id"], r["etat"]] for r in s5["rapprochements"]] + [["Auteur de l'écrit", s5["auteur_de_l_ecrit"]]]})
    return res
