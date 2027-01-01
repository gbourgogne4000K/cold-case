"""M17 • Retrouver l'origine d'une heure : première occurrence, événement daté, qualité, reprises et branches."""
from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import BeforeValidator, Field, WithJsonSchema
from sqlalchemy import select

from backend.analysis import provenance, temps
from backend.analysis.exact import exact, rendre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules import cadre
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.models import Source, Unite

# --- Pièces communes aux modules de temps et de lieux ----------------------------------------------


def _heure(v):
    """Heure écrite, ou secondes déjà canoniques (entier ou « 91/2 »). « 21 » seul est refusé : 21 h ou 21 s ?"""
    if v is None or v == "":
        return None
    if isinstance(v, str) and "/" not in v:
        return rendre(temps.lire_heure(v))
    return rendre(exact(v))


Heure = Annotated[int | str, BeforeValidator(_heure), WithJsonSchema({"type": "string", "examples": ["21 h 04 min 30 s", "0 h 10 (+1 j)"]})]
Duree = Annotated[int | str, BeforeValidator(lambda v: None if v is None or v == "" else rendre(temps.lire_duree(v))),
                  WithJsonSchema({"type": "string", "examples": ["1 min 20 s", "1 h 30", "90"]})]
CITATION = {"widget": "citation"}


class Justifie(Entree):
    """Une donnée factuelle vient d'une pièce ou se déclare hypothèse."""
    citation: str | None = Field(None, title="Passage source", description="Repère de la pièce qui porte cette valeur", json_schema_extra=CITATION)
    hypothese: bool = Field(False, title="Hypothèse", description="Valeur adoptée pour calculer, sans pièce")


def appui(op: Op, x: Justifie, quoi: str) -> dict:
    """Résout la source d'une valeur. Ni pièce ni hypothèse déclarée : la valeur est refusée."""
    if x.citation:
        return {"ref": op.citer(x.citation)["ref"], "hypothese": x.hypothese}
    if not x.hypothese:
        raise Invalide(f"{quoi} : indiquez le passage source ou déclarez une hypothèse.")
    return {"ref": None, "hypothese": True}


def calculer(f, *a, **kw):
    """Une entrée refusée par un moteur devient un refus expliqué."""
    try:
        return f(*a, **kw)
    except ValueError as err:
        raise Invalide(str(err)) from None


def heure_interdite(op: Op, ref: str) -> str | None:
    """Motif si une fiche M17 a établi que cette citation ne peut pas servir de borne certaine."""
    motif = None
    for art in cadre.artefacts(op.ctx, "M17"):
        for x in (art.sortie(4) or {}).get("reprises", []):
            if x["citation"].split("[")[0] == ref.split("[")[0] and not x["borne_certaine"]:
                op.dependre(art.code)
                motif = f"{art.code} : {', '.join(x['motifs'])}"
    return motif


# --- M17.1 -----------------------------------------------------------------------------------------

class Occurrence(Entree):
    cle: str = Field(min_length=1, title="Nom court", description="Par exemple « audition » ou « rapport »")
    citation: str = Field(title="Passage", json_schema_extra=CITATION)
    expression: str = Field(min_length=2, title="Expression horaire exacte", description="Mots du passage, avec « vers » ou « environ »")
    locuteur: str | None = Field(None, title="Locuteur ou auteur")
    evenement: str = Field(min_length=3, title="Événement que cette heure date")
    reprend: str | None = Field(None, title="Reprend l'occurrence", description="Nom court de la source citée ; vide si aucune source antérieure n'est retrouvée")
    attribue_a: str | None = Field(None, title="Attribuée à", description="Personne à qui la pièce attribue cette heure")


class Remonter(Entree):
    occurrences: list[Occurrence] = Field(min_length=1, title="Occurrences de l'heure")


def _meme_heure_ailleurs(op: Op, valeurs: set, connues: set[str]) -> list[dict]:
    """Passages accessibles qui portent une des heures suivies sans figurer dans la fiche. Le périmètre est enregistré."""
    vis, res = depot.sources_visibles(op.ctx), []
    sources = {s.id: s for s in op.ctx.db.scalars(select(Source).where(Source.id.in_(vis)).order_by(Source.code))}
    for s in sources.values():
        op.dependre(s.code, "perimetre")
    for u in op.ctx.db.scalars(select(Unite).where(Unite.source_id.in_(vis), Unite.texte.op("~")(r"\d")).order_by(Unite.source_id, Unite.numero)):
        s = sources[u.source_id]
        ref = f"{s.code}@{u.transcription_rev}:{u.repere}"
        if u.transcription_rev == s.transcription_rev and ref not in connues:
            lues = [{"ref": ref, "texte": h["texte"]} for h in temps.heures_du_texte(u.texte) if h["secondes"] is not None and rendre(h["secondes"]) in valeurs]
            if lues:
                op.dependre(s.code)   # l'heure lue est recopiée
            res += lues
    return sorted(res, key=lambda x: x["ref"])


@operation("M17.1", Remonter)
def remonter(op: Op, e: Remonter) -> Sortie:
    if len({o.cle for o in e.occurrences}) != len(e.occurrences):
        raise Invalide("Deux occurrences portent le même nom court.")
    chemins = calculer(provenance.racines, {o.cle: o.reprend for o in e.occurrences})
    lignes, dates = [], {}
    for o in e.occurrences:
        c = op.citer(o.citation, o.expression)
        dates[o.cle] = depot.source(op.ctx, c["ref"].split("@")[0]).date_document
        lignes.append({**o.model_dump(), "citation": c["ref"], "passage": c["texte"], **calculer(provenance.lire_expression, o.expression), "premiere": chemins[o.cle][-1]})
    for o in e.occurrences:
        a, b = dates[o.cle], dates.get(o.reprend)
        if a and b and re.fullmatch(r"\d{4}-\d\d-\d\d", a) and re.fullmatch(r"\d{4}-\d\d-\d\d", b) and a < b:
            raise Invalide(f"« {o.cle} » est datée du {a}, avant la pièce qu'elle reprendrait ({b}).")
    ailleurs = _meme_heure_ailleurs(op, {x for o in lignes for x in (o["min"], o["max"]) if x is not None}, {o["citation"] for o in lignes})
    alertes = [f"{x['ref']} porte aussi « {x['texte']} » : reprise, ou simple coïncidence ?" for x in ailleurs[:10]]
    premieres = list(dict.fromkeys(o["premiere"] for o in lignes))
    return Sortie({"occurrences": lignes, "premieres_retrouvees": premieres, "meme_heure_ailleurs": ailleurs, "perimetre": "pièces accessibles à la date du calcul"},
                  alertes=alertes, titre=f"Origine de « {lignes[0]['expression']} »")


# --- M17.2 -----------------------------------------------------------------------------------------

Type = Literal["depart", "arrivee", "observation", "enregistrement", "appel", "intervention", "constat", "redaction", "publication"]
_INDICES = {"depart": r"\b(départs?|part(?:i|ie|is|it|ait|ir)|quitt\w+|sort(?:i|ie|ait|ant)?)\b", "arrivee": r"\b(arriv\w+|parven\w+|rejoin\w+|rentr\w+)\b",
            "appel": r"\b(appel\w*|téléphon\w+)\b", "redaction": r"\b(rédig\w+|rédaction|écrit le)\b", "publication": r"\b(publi\w+|parution|paru)\b"}


class TypeHeure(Entree):
    cle: str = Field(title="Occurrence")
    type: Type = Field(title="Ce que l'heure date")


class SeparerTypes(Entree):
    types: list[TypeHeure] = Field(min_length=1, title="Type de chaque heure")


def _par_cle(elements, occurrences: dict, champ: str) -> dict:
    res = {}
    for x in elements:
        if x.cle not in occurrences:
            raise Invalide(f"Occurrence inconnue : {x.cle}.")
        if x.cle in res:
            raise Invalide(f"Deux réponses pour « {x.cle} ».")
        res[x.cle] = getattr(x, champ)
    return res


@operation("M17.2", SeparerTypes)
def separer_types(op: Op, e: SeparerTypes) -> Sortie:
    occ = {o["cle"]: o for o in op.section(1)["occurrences"]}
    types, alertes, migrations = _par_cle(e.types, occ, "type"), [], []
    for cle, t in types.items():
        lus = [k for k, motif in _INDICES.items() if re.search(motif, occ[cle]["passage"], re.I)]
        if lus and t not in lus and t in _INDICES:
            alertes.append(f"« {cle} » : le passage évoque {' et '.join(lus)}, pas {t}.")
        pere = occ[cle]["reprend"]
        if pere in types and types[pere] != t:
            migrations.append({"de": pere, "vers": cle, "avant": types[pere], "apres": t})
    manquent = [c for c in occ if c not in types]
    return Sortie({"types": [{"cle": c, "type": types.get(c)} for c in occ], "migrations": migrations}, "partielle" if manquent else "realisee",
                  f"Type à préciser pour : {', '.join(manquent)}" if manquent else "",
                  alertes + [f"L'heure a migré de {m['avant']} ({m['de']}) à {m['apres']} ({m['vers']})." for m in migrations])


# --- M17.3 -----------------------------------------------------------------------------------------

Qualite = Literal["mesuree", "lue", "estimee", "calculee", "rapportee", "conventionnelle"]


class QualiteHeure(Entree):
    cle: str = Field(title="Occurrence")
    qualite: Qualite = Field(title="Qualité de l'heure")


class Qualifier(Entree):
    qualites: list[QualiteHeure] = Field(min_length=1, title="Qualité de chaque heure")


@operation("M17.3", Qualifier)
def qualifier(op: Op, e: Qualifier) -> Sortie:
    occ = {o["cle"]: o for o in op.section(1)["occurrences"]}
    qual = _par_cle(e.qualites, occ, "qualite")
    lignes = []
    for c, o in occ.items():
        q = qual.get(c)
        if o["approximations"] and q == "mesuree":
            raise Invalide(f"« {c} » porte « {o['approximations'][0]} » : une heure approchée n'est pas une mesure.", cle=c)
        if o["reprend"] and q in ("mesuree", "lue"):
            raise Invalide(f"« {c} » reprend une autre pièce : l'heure y est rapportée, pas {'mesurée' if q == 'mesuree' else 'lue'} à nouveau.", cle=c)
        lignes.append({"cle": c, "qualite": q, "expression": o["expression"], "approximations": o["approximations"], "relatifs": o["relatifs"],
                       "bornes": "ouvertes" if o["approximations"] or o["min"] is None else "écrites"})
    manquent = [x["cle"] for x in lignes if x["qualite"] is None]
    alertes = [f"« {x['cle']} » dépend d'un repère relatif ({', '.join(x['relatifs'])}) : il faut la date du repère." for x in lignes if x["relatifs"]]
    return Sortie({"qualites": lignes}, "partielle" if manquent else "realisee", f"Qualité à préciser pour : {', '.join(manquent)}" if manquent else "", alertes)


# --- M17.4 -----------------------------------------------------------------------------------------

class Comparer(Entree):
    pass


@operation("M17.4", Comparer)
def comparer(op: Op, e: Comparer) -> Sortie:
    occ = op.section(1)["occurrences"]
    types, quals = ({x["cle"]: x[c] for x in op.section(k)[s]} for k, s, c in ((2, "types", "type"), (3, "qualites", "qualite")))
    entrees = [{k: o[k] for k in ("cle", "reprend", "min", "max", "approximations", "relatifs", "locuteur", "attribue_a")} | {"type": types[o["cle"]], "qualite": quals[o["cle"]]}
               for o in occ]
    res = calculer(provenance.comparer, entrees)
    cit = {o["cle"]: o for o in occ}
    op.calcul("provenance", provenance.VERSION, {"occurrences": entrees}, {"reprises": res}, "Transformations d'une heure")
    lignes = [{**r, "citation": cit[r["cle"]]["citation"], "expression": cit[r["cle"]]["expression"]} for r in res]
    alertes = [f"« {r['cle']} » ne peut pas servir de borne certaine : {', '.join(r['motifs'])}." for r in lignes if not r["borne_certaine"]]
    return Sortie({"reprises": lignes}, alertes=alertes)


# --- M17.5 -----------------------------------------------------------------------------------------

class Branche(Entree):
    cle: str = Field(title="Occurrence retenue dans cette branche")
    motif: str = Field(min_length=3, title="Pourquoi elle reste défendable")
    document: str | None = Field(None, title="Document qui départagerait", description="Pièce à rechercher, précise")


class Brancher(Entree):
    branches: list[Branche] = Field(min_length=2, title="Branches concurrentes", description="Une par heure défendable, sans moyenne")


@operation("M17.5", Brancher)
def brancher(op: Op, e: Brancher) -> Sortie:
    occ = {o["cle"]: o for o in op.section(1)["occurrences"]}
    analyse = {r["cle"]: r for r in op.section(4)["reprises"]}
    types = {x["cle"]: x["type"] for x in op.section(2)["types"]}
    vues_, lignes = {}, []
    for b in e.branches:
        o = occ.get(b.cle)
        if o is None:
            raise Invalide(f"« {b.cle} » n'est pas une occurrence relevée : une branche part d'une heure écrite dans une pièce, jamais d'une moyenne.")
        valeur = (o["min"], o["max"], types[b.cle])
        if valeur in vues_:
            raise Invalide(f"« {b.cle} » et « {vues_[valeur]} » donnent la même heure au même événement : une seule branche suffit.")
        vues_[valeur] = b.cle
        lignes.append({"cle": b.cle, "min": o["min"], "max": o["max"], "expression": o["expression"], "type": types[b.cle], "citation": o["citation"], "motif": b.motif,
                       "document": b.document, "borne_certaine": analyse[b.cle]["borne_certaine"], "premiere": analyse[b.cle]["premiere"]})
    if not any(x["document"] for x in lignes):
        raise EnAttente("Précisez au moins un document qui départagerait les branches.")
    commune = len({x["premiere"] for x in lignes}) == 1
    sans = [x["cle"] for x in lignes if not x["document"]]
    return Sortie({"branches": lignes, "origine_commune": commune, "valeur_retenue": None}, "partielle" if sans else "realisee",
                  f"Document à préciser pour : {', '.join(sans)}" if sans else "",
                  ["Ces branches remontent à la même première occurrence : ce ne sont pas deux informations indépendantes."] if commune else [])


@vues("M17")
def _vues(art: Artefact) -> list[dict]:
    s1 = art.sortie(1)
    if not s1:
        return []
    types = {x["cle"]: x["type"] for x in (art.sortie(2) or {}).get("types", [])}
    quals = {x["cle"]: x["qualite"] for x in (art.sortie(3) or {}).get("qualites", [])}
    rep = {x["cle"]: x for x in (art.sortie(4) or {}).get("reprises", [])}

    def usage(c):
        return None if c not in rep else {"etat": "utilisable", "texte": "borne utilisable"} if rep[c]["borne_certaine"] else {"etat": "interdite", "texte": "; ".join(rep[c]["motifs"])}
    res = [{"type": "tableau", "titre": "Occurrences", "colonnes": ["Nom", "Expression exacte", "Passage", "Locuteur", "Événement", "Type", "Qualité", "Usage comme borne"],
            "lignes": [[o["cle"], o["expression"], {"ref": o["citation"]}, o["locuteur"], o["evenement"], types.get(o["cle"]), quals.get(o["cle"]), usage(o["cle"])]
                       for o in s1["occurrences"]]},
           {"type": "graphe", "titre": "Propagation de l'heure",
            "noeuds": [{"id": o["cle"], "libelle": f"{o['cle']} : {o['expression']}", "type": "premiere" if o["reprend"] is None else "reprise", "ref": o["citation"]} for o in s1["occurrences"]],
            "aretes": [{"de": o["reprend"], "vers": o["cle"], "type": "reprise",
                        "libelle": ", ".join(a["type"].replace("_", " ") for a in rep.get(o["cle"], {}).get("alterations", []) if a["lien"] == f"{o['reprend']} > {o['cle']}") or "repris"}
                       for o in s1["occurrences"] if o["reprend"]]}]
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Branches concurrentes", "colonnes": ["Heure écrite", "Date", "Passage", "Motif", "Document qui départagerait"],
                    "lignes": [[b["expression"], b["type"], {"ref": b["citation"]}, b["motif"], b["document"]] for b in s5["branches"]]})
    return res
