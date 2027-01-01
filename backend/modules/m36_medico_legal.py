"""M36 • Respecter la portée médico-légale : une piste par avis, aucune heure de décès créée, le diagnostic reste au spécialiste."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import contraintes
from backend.analysis.exact import rendre
from backend.analysis.temps import lire_duree, secondes_entre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

C = {"widget": "citation"}
REPERES = {"dernier_signe_de_vie": "Dernier signe de vie", "evenement_suppose": "Événement supposé", "decouverte": "Découverte", "constat_officiel": "Constat officiel", "heure_administrative": "Heure administrative"}


class Element(Entree):
    nature: Literal["constat", "description", "interpretation", "mecanisme_propose", "cause_retenue", "reserve"] = Field(title="Nature")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Avis(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant de l'avis")
    version: str = Field(min_length=1, title="Version ou date")
    elements: list[Element] = Field(min_length=1, title="Éléments cités")


class AvisListe(Entree):
    avis: list[Avis] = Field(min_length=1, title="Avis")


@operation("M36.1", AvisListe)
def avis(op: Op, e: AvisListe) -> Sortie:
    if len({(a.id, a.version) for a in e.avis}) != len(e.avis):
        raise Invalide("La même version d'un avis est saisie deux fois.")
    res, alertes = [], []
    for a in e.avis:
        els = [{"nature": x.nature, **op.citer(x.citation)} for x in a.elements]
        refs = [x["ref"] for x in els]
        if len(set(refs)) != len(refs):
            raise Invalide(f"{a.id} : un même passage ne peut pas être à la fois constat et interprétation. Sélectionnez les mots exacts.")
        if not any(x["nature"] == "reserve" for x in els):
            alertes.append(f"{a.id} : aucune réserve relevée.")
        res.append({"id": a.id, "version": a.version, "elements": els})
    return Sortie({"avis": res}, alertes=alertes, titre="Avis médico-légaux")


class Repere(Entree):
    genre: Literal["dernier_signe_de_vie", "evenement_suppose", "decouverte", "constat_officiel", "heure_administrative"] = Field(title="Nature du repère")
    debut: str | None = Field(None, title="Au plus tôt", description="Date et heure ISO")
    fin: str | None = Field(None, title="Au plus tard")
    citation: str = Field(title="Passage", json_schema_extra=C)
    sert_de_borne: bool = Field(default=False, title="Sert de borne à l'événement")
    justification_borne: str | None = Field(None, title="Pourquoi elle peut servir de borne")


class Reperes(Entree):
    origine: str = Field(title="Origine des temps", description="Date et heure ISO avec fuseau")
    reperes: list[Repere] = Field(min_length=1, title="Repères")


@operation("M36.2", Reperes)
def reperes(op: Op, e: Reperes) -> Sortie:
    vus, res = set(), []
    for r in e.reperes:
        if r.genre in vus:
            raise Invalide(f"« {REPERES[r.genre]} » est saisi deux fois. Regroupez ses bornes.")
        vus.add(r.genre)
        try:
            a, b = (secondes_entre(e.origine, x) if x else None for x in (r.debut, r.fin))
        except (ValueError, TypeError):
            raise Invalide(f"{REPERES[r.genre]} : date et heure ISO avec fuseau attendues, comme l'origine.") from None
        if a is not None and b is not None and b < a:
            raise Invalide(f"{REPERES[r.genre]} : bornes inversées.")
        if r.sert_de_borne and r.genre == "heure_administrative":
            raise Invalide("Une heure administrative date un document, elle ne borne pas l'événement.")
        if r.sert_de_borne and not r.justification_borne:
            raise Invalide(f"{REPERES[r.genre]} : justifiez son usage comme borne.")
        res.append({**r.model_dump(), "min": None if a is None else rendre(a), "max": None if b is None else rendre(b), "citation": op.citer(r.citation)["ref"]})
    ev = next((r for r in res if r["genre"] == "evenement_suppose"), None)
    return Sortie({"origine": e.origine, "reperes": res, "heure_de_l_evenement": "bornes citées" if ev and (ev["min"] is not None or ev["max"] is not None) else "inconnue, aucune estimation au dossier"})


class Delai(Entree):
    avis: str = Field(title="Avis")
    depuis: Literal["evenement_suppose"] = Field("evenement_suppose", title="Délai écoulé depuis")
    jusqu_a: Literal["decouverte", "constat_officiel"] = Field(title="Jusqu'à")
    min: str | None = Field(None, title="Au moins", description="Par exemple 2 h")
    max: str | None = Field(None, title="Au plus")
    methode: str | None = Field(None, title="Méthode")
    conditions: str | None = Field(None, title="Conditions")
    population: str | None = Field(None, title="Population de référence")
    incertitude: str | None = Field(None, title="Incertitude mentionnée")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Delais(Entree):
    delais: list[Delai] = Field(default=[], title="Délais proposés")
    aucun: bool = Field(default=False, title="Aucune estimation clinique au dossier")


@operation("M36.3", Delais)
def delais(op: Op, e: Delais) -> Sortie:
    ids = {a["id"] for a in op.section(1)["avis"]}
    if not e.delais and not e.aucun:
        raise EnAttente("Relevez les délais proposés, ou indiquez qu'aucune estimation n'existe.")
    res = []
    for d in e.delais:
        if d.avis not in ids:
            raise Invalide(f"Avis inconnu : {d.avis}.")
        man = [n for n, v in (("méthode", d.methode), ("conditions", d.conditions), ("population", d.population), ("incertitude", d.incertitude)) if not v]
        try:
            a, b = (lire_duree(x) if x else None for x in (d.min, d.max))
        except ValueError as err:
            raise Invalide(f"{d.avis} : {err}") from None
        if a is not None and b is not None and b < a:
            raise Invalide(f"{d.avis} : délai inversé.")
        res.append({**d.model_dump(), "citation": op.citer(d.citation)["ref"], "manque": man, "min_s": None if man or a is None else rendre(a), "max_s": None if man or b is None else rendre(b)})
    ouverts = [d["avis"] for d in res if d["manque"]]
    return Sortie({"delais": res}, "partielle" if ouverts else "realisee", "Bornes laissées ouvertes, informations manquantes pour : " + ", ".join(ouverts) if ouverts else "")


class Ordres(Entree):
    pass


@operation("M36.4", Ordres)
def ordres(op: Op, e: Ordres) -> Sortie:
    """Un calcul par avis, puis tous ensemble. Seules les bornes justifiées entrent dans le réseau."""
    s2, s3 = op.section(2), op.section(3)
    base = []
    for r in s2["reperes"]:
        if r["genre"] in ("decouverte", "constat_officiel") or (r["genre"] == "evenement_suppose" and (r["min"] is not None or r["max"] is not None)) or r["sert_de_borne"]:
            base.append(contraintes.borne(f"repere:{r['genre']}", r["genre"], r["min"], r["max"]))
    genres = {r["genre"] for r in s2["reperes"]}
    for a, b, k in (("dernier_signe_de_vie", "evenement_suppose", "vie_avant"), ("evenement_suppose", "decouverte", "avant_decouverte")):
        if {a, b} <= genres | {"evenement_suppose"} and any(r["genre"] in (a, b) and r["sert_de_borne"] for r in s2["reperes"]):
            base.append({"id": k, "de": a, "vers": b, "min": 0, "max": None})
    groupes: dict[str, list] = {}
    for i, d in enumerate(s3["delais"]):
        if d["min_s"] is not None or d["max_s"] is not None:
            groupes.setdefault(d["avis"], []).append({"id": f"{d['avis']}:{i}", "de": d["depuis"], "vers": d["jusqu_a"], "min": d["min_s"] or 0, "max": d["max_s"]})
    res = []
    for nom, extra in [*groupes.items(), *([("ensemble des avis", [x for g in groupes.values() for x in g])] if len(groupes) > 1 else []), *([("repères seuls", [])] if not groupes else [])]:
        cs = base + extra
        r = contraintes.resoudre(cs) if cs else {"statut": "sans_contrainte"}
        code = op.calcul("contraintes", contraintes.VERSION, {"contraintes": cs}, r, f"Ordre selon {nom}")
        res.append({"selon": nom, "calcul": code, "resultat": r})
    mauvais = [x["selon"] for x in res if x["resultat"].get("statut") == "conflit"]
    return Sortie({"ordres": res, "incompatibles": mauvais, "exclus_du_calcul": [r["genre"] for r in s2["reperes"] if r["genre"] == "heure_administrative"]},
                  alertes=[f"Incompatibilité : {m}. Elle est à soumettre au spécialiste, pas à trancher ici." for m in mauvais])


class Questions(Entree):
    questions: list[str] = Field(min_length=1, title="Questions neutres")
    donnees_manquantes: list[str] = Field(default=[], title="Données manquantes")
    service: str = Field(min_length=5, title="Spécialiste ou service destinataire")


@operation("M36.5", Questions)
def questions(op: Op, e: Questions) -> Sortie:
    s3 = op.section(3)
    for q in e.questions:
        if not q.rstrip().endswith("?"):
            raise Invalide(f"Formulez une question : « {q} ».")
        if any(m in q.lower() for m in ("confirmez", "n'est-ce pas", "n’est-ce pas", "bien que", "assassin", "meurtre")):
            raise Invalide(f"Question orientée : « {q} ».")
    auto = [f"{d['avis']} : {', '.join(d['manque'])}" for d in s3["delais"] if d["manque"]]
    return Sortie({**e.model_dump(), "donnees_manquantes": [*e.donnees_manquantes, *auto], "reserve_au_specialiste": ["diagnostic", "datation clinique", "nouvel examen"], "statut": "brouillon non envoyé"})


@vues("M36")
def _vues(art: Artefact) -> list[dict]:
    res = []
    n = lambda x: None if x is None else float(contraintes.Fraction(x))  # noqa: E731 - affichage seulement
    if s2 := art.sortie(2):
        pistes = [{"nom": "Repères documentés", "elements": [{"libelle": REPERES[r["genre"]], "min": n(r["min"]), "max": n(r["max"]), "ref": r["citation"]} for r in s2["reperes"]]}]
        fin = {r["genre"]: r for r in s2["reperes"]}
        for d in (art.sortie(3) or {}).get("delais", []):
            r = fin.get(d["jusqu_a"])
            if r and r["min"] is not None and r["max"] is not None:
                pistes.append({"nom": f"Avis {d['avis']}", "elements": [{"libelle": "Intervalle proposé", "min": None if d["max_s"] is None else n(r["min"]) - n(d["max_s"]), "max": None if d["min_s"] is None else n(r["max"]) - n(d["min_s"]), "ref": d["citation"], "suppose": True}]})
        res.append({"type": "frise", "titre": "Chronologies parallèles", "origine": s2["origine"], "unite": "s", "pistes": pistes})
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": "Avis", "colonnes": ["Avis", "Nature", "Passage", "Texte"], "lignes": [[f"{a['id']}, {a['version']}", x["nature"].replace("_", " "), {"ref": x["ref"]}, x["texte"]] for a in s1["avis"] for x in a["elements"]]})
    if s5 := art.sortie(5):
        res.append({"type": "liste", "titre": "Questions au spécialiste", "elements": s5["questions"]})
    return res
