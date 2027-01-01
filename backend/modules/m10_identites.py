"""M10 • Résoudre les identités et références. Une fusion est une décision réversible ; les textes ne sont jamais réécrits."""
from __future__ import annotations

import re
import unicodedata
from itertools import combinations
from typing import Literal

from pydantic import Field

from backend.domain import droits
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile, avant
from backend.storage import depot
from backend.storage.models import Objet

GENERIQUE = re.compile(r"^(il|elle|lui|eux|on|celui-ci|celle-ci|l['’]homme|la femme|l['’]individu|la personne|quelqu['’]un|le témoin|une silhouette|un homme|une femme)$", re.I)


def _cle(t: str) -> str:
    return " ".join(sorted("".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn").replace("-", " ").split()))


class Mention(Entree):
    citation: str = Field(title="Passage", json_schema_extra={"widget": "citation"})
    graphie: str = Field(min_length=1, title="Graphie exacte dans le passage")


class Entite(Entree):
    type: Literal["personne", "lieu", "objet", "support"] = Field(title="Type")
    libelle: str = Field(min_length=1, title="Libellé codé", description="Un pseudonyme ou un rôle")
    autres_noms: list[str] = Field(default=[], title="Anciens noms, traductions, surnoms")
    valide_de: DateCivile | None = Field(None, title="Valide depuis")
    valide_jusqu_a: DateCivile | None = Field(None, title="Valide jusqu'à")
    mentions: list[Mention] = Field(min_length=1, title="Mentions")


class Entites(Entree):
    entites: list[Entite] = Field(min_length=1, title="Entités")


@operation("M10.1", Entites, rejouable=False)
def entites(op: Op, e: Entites) -> Sortie:
    codes = list((op.art.sortie(1) or {}).get("entites", []))
    for x in e.entites:
        if x.valide_de and x.valide_jusqu_a and avant(x.valide_jusqu_a, x.valide_de):
            raise Invalide(f"« {x.libelle} » : la validité finit avant de commencer.")
        ms = [{"ref": op.citer(m.citation, m.graphie)["ref"], "graphie": m.graphie, "attribuee_a": None} for m in x.mentions]
        v = op.creer("ENT", {**x.model_dump(exclude={"mentions"}), "mentions": ms, "fusionnee_dans": None}, titre=x.libelle, etat="distincte", deps=[m["ref"] for m in ms])
        codes.append(v.code)
    return Sortie({"entites": codes}, titre="Répertoire des entités")


class Ambigues(Entree):
    mentions: list[Mention] = Field(default=[], title="Pronoms et désignations à lever")


def _noms(d: dict) -> set[str]:
    return {_cle(n) for n in [d["libelle"], *d["autres_noms"], *(m["graphie"] for m in d["mentions"])] if not GENERIQUE.match(n.strip())}


@operation("M10.2", Ambigues)
def ambigues(op: Op, e: Ambigues) -> Sortie:
    """Le rapprochement par nom ne sert qu'à signaler. Il ne fusionne rien."""
    es = [v for v in op.lister("ENT") if v.objet.etat != "fusionnee"]
    paires = []
    for a, b in combinations(es, 2):
        communs = _noms(a.donnees) & _noms(b.donnees)
        mots = {m for n in _noms(a.donnees) for m in n.split() if len(m) > 2} & {m for n in _noms(b.donnees) for m in n.split() if len(m) > 2}
        if a.donnees["type"] == b.donnees["type"] and (communs or mots):
            da, db = a.donnees, b.donnees
            disjoint = bool(da["valide_jusqu_a"] and db["valide_de"] and avant(da["valide_jusqu_a"], db["valide_de"]) or db["valide_jusqu_a"] and da["valide_de"] and avant(db["valide_jusqu_a"], da["valide_de"]))
            paires.append({"a": a.code, "b": b.code, "commun": sorted(communs or mots), "genre": "identifiant réutilisé" if disjoint else "même graphie" if communs else "élément commun",
                           "decision": "distinctes sans validation"})
    gen = [{"entite": v.code, "ref": m["ref"], "graphie": m["graphie"]} for v in es for m in v.donnees["mentions"] if GENERIQUE.match(m["graphie"].strip())]
    gen += [{"entite": None, "ref": op.citer(m.citation, m.graphie)["ref"], "graphie": m.graphie} for m in e.mentions]
    return Sortie({"homonymes": paires, "references_ambigues": gen}, alertes=[f"{p['a']} et {p['b']} restent distinctes : {p['genre']}." for p in paires])


class Indice(Entree):
    genre: Literal["nom", "date", "lieu", "role", "identifiant", "relation", "declaration"] = Field(title="Genre")
    citation: str = Field(title="Passage", json_schema_extra={"widget": "citation"})
    portee: str = Field(min_length=3, title="Ce qu'il montre")


class Rapprochement(Entree):
    a: str = Field(title="Première entité", json_schema_extra={"widget": "ref:ENT"})
    b: str = Field(title="Seconde entité", json_schema_extra={"widget": "ref:ENT"})
    concordances: list[Indice] = Field(min_length=1, title="Indices de concordance")
    separations: list[str] = Field(default=[], title="Motifs de séparation")
    recherche_contre_indices: bool = Field(title="Les contre-indices ont été recherchés")
    trancherait: str = Field(min_length=5, title="Référence qui permettrait de trancher")


@operation("M10.3", Rapprochement)
def rapprochement(op: Op, e: Rapprochement) -> Sortie:
    a, b = op.objet(e.a, "ENT"), op.objet(e.b, "ENT")
    if a.code == b.code:
        raise Invalide("Choisissez deux entités différentes.")
    if a.donnees["type"] != b.donnees["type"]:
        raise Invalide("Deux entités de types différents ne se fusionnent pas.")
    if not e.separations and not e.recherche_contre_indices:
        raise EnAttente("Recherchez d'abord ce qui séparerait ces deux entités.")
    cs = [{**c.model_dump(), "citation": op.citer(c.citation)["ref"]} for c in e.concordances]
    seul_nom = {c["genre"] for c in cs} == {"nom"}
    return Sortie({**e.model_dump(), "concordances": cs, "nom_seul": seul_nom}, "partielle" if seul_nom else "realisee",
                  "La seule proximité de nom ne permet pas de fusionner." if seul_nom else "")


class Essai(Entree):
    sens: Literal["reunir", "scinder"] = Field(title="Essai")
    mentions_a_detacher: list[str] = Field(default=[], title="Mentions à détacher pour une scission", description="Repères, par exemple S001@1:L02")
    entite: str | None = Field(None, title="Entité à scinder", json_schema_extra={"widget": "ref:ENT"})


def _descendants(op: Op, codes) -> tuple[set[str], bool]:
    """Codes visibles de ce qui dépend de ces entités, et s'il existe d'autres dépendants que ce lecteur ne peut pas voir."""
    ids = {i for c in codes for i in depot.descendants(op.ctx, objet_id=depot.objet(op.ctx, c).objet.id)}
    masques = depot.objets_masques(op.ctx)
    return {op.ctx.db.get(Objet, i).code for i in ids - masques}, bool(ids & masques)


PARTIEL = "Impact partiel : d'autres éléments, qui ne vous sont pas accessibles, dépendent aussi de ces entités."


def _lies(op: Op, codes: set[str]) -> dict:
    """Événements et éléments qui citent ces entités, avec les présences simultanées en des lieux différents."""
    evs = [v for v in op.lister("E") if codes & set(v.donnees["acteurs"])]
    conflits = []
    for x, y in combinations(evs, 2):
        dx, dy = x.donnees, y.donnees
        if dx["origine"] == dy["origine"] and dx["lieu"] and dy["lieu"] and dx["lieu"] != dy["lieu"] and None not in (dx["min_s"], dx["max_s"], dy["min_s"], dy["max_s"]) \
                and dx["min_s"] == dx["max_s"] == dy["min_s"] == dy["max_s"]:
            conflits.append({"evenements": [x.code, y.code], "motif": f"deux lieux au même instant : {dx['lieu']} et {dy['lieu']}"})
    autres, caches = _descendants(op, codes)
    return {"evenements": [v.code for v in evs], "contradictions": conflits, "elements_lies": sorted(c for c in autres if c[0] not in "J" and not c.startswith("M10")),
            "impact_partiel": caches}


@operation("M10.4", Essai)
def essai(op: Op, e: Essai) -> Sortie:
    if e.sens == "reunir":
        s3 = op.section(3)
        codes = {s3["a"], s3["b"]}
        seuls = {c: _lies(op, {c}) for c in sorted(codes)}
        uni = _lies(op, codes)
        nouveaux = [x for x in uni["contradictions"] if all(x not in s["contradictions"] for s in seuls.values())]
        return Sortie({"sens": e.sens, "avant": seuls, "apres": uni, "contradictions_creees": nouveaux},
                      alertes=[f"La réunion placerait la même entité en {x['motif']}." for x in nouveaux] + ([PARTIEL] if uni["impact_partiel"] else []))
    if not e.entite or not e.mentions_a_detacher:
        raise EnAttente("Indiquez l'entité et les mentions à détacher.")
    v = op.objet(e.entite, "ENT")
    refs = [m["ref"] for m in v.donnees["mentions"]]
    if inc := [m for m in e.mentions_a_detacher if m not in refs]:
        raise Invalide(f"{inc[0]} n'est pas une mention de {e.entite}.")
    if set(refs) <= set(e.mentions_a_detacher):
        raise Invalide("Une scission doit laisser au moins une mention à l'entité d'origine.")
    liens = _lies(op, {e.entite})
    return Sortie({"sens": e.sens, "entite": e.entite, "reste": [r for r in refs if r not in e.mentions_a_detacher], "detachees": e.mentions_a_detacher, "liens": liens},
                  alertes=[PARTIEL] if liens["impact_partiel"] else [])


class Decider(Entree):
    decision: Literal["fusionner", "annuler_la_fusion", "scinder", "garder_ambigu"] = Field(title="Décision")
    justification: str = Field(min_length=10, title="Justification", json_schema_extra={"widget": "texte_long"})
    libelle_scinde: str | None = Field(None, title="Libellé de la nouvelle entité, pour une scission")


@operation("M10.5", Decider, permission=droits.DECIDER, rejouable=False)
def decider(op: Op, e: Decider) -> Sortie:
    hist = (op.art.sortie(5) or {}).get("historique", [])
    ctx = op.ctx
    ligne: dict = {"decision": e.decision, "justification": e.justification}
    if e.decision in ("fusionner", "garder_ambigu"):
        s3 = op.section(3)
        a, b = op.objet(s3["a"], "ENT"), op.objet(s3["b"], "ENT")
        ligne.update(a=a.code, b=b.code)
        if e.decision == "fusionner":
            if s3["nom_seul"]:
                raise Invalide("La seule proximité de nom ne permet pas de fusionner.")
            if (op.section(4)).get("sens") != "reunir":
                raise EnAttente("Faites d'abord l'essai de réunion (M10.4).")
            if "fusionnee" in (a.objet.etat, b.objet.etat):
                raise Invalide("Une de ces entités est déjà fusionnée.")
            ligne["rev_avant"] = {a.code: a.revision.rev, b.code: b.revision.rev}
            ms = a.donnees["mentions"] + [{**m, "attribuee_a": b.code} for m in b.donnees["mentions"]]
            depot.reviser(ctx, a.code, {**a.donnees, "mentions": ms, "autres_noms": sorted({*a.donnees["autres_noms"], b.donnees["libelle"], *b.donnees["autres_noms"]})},
                          etat="reunie", deps=[m["ref"] for m in ms], motif=f"fusion de {b.code} : {e.justification}")
            depot.reviser(ctx, b.code, {**b.donnees, "fusionnee_dans": a.code}, etat="fusionnee", motif=f"fusionnée dans {a.code} : {e.justification}")
    elif e.decision == "annuler_la_fusion":
        f = next((h for h in reversed(hist) if h["decision"] == "fusionner" and not h.get("annulee")), None)
        if f is None:
            raise Invalide("Aucune fusion à annuler dans cette fiche.")
        for c, rev in f["rev_avant"].items():
            v = depot.objet(ctx, c, rev=rev)
            depot.reviser(ctx, c, v.donnees, etat=v.revision.etat, deps=[m["ref"] for m in v.donnees["mentions"]], motif=f"fusion annulée : {e.justification}")
            op.dependre(c)
        hist = [{**h, "annulee": True} if h is f else h for h in hist]
        ligne.update(a=f["a"], b=f["b"])
    else:
        s4 = op.section(4)
        if s4["sens"] != "scinder" or not e.libelle_scinde:
            raise EnAttente("Faites d'abord l'essai de scission et donnez un libellé.")
        v = op.objet(s4["entite"], "ENT")
        part = lambda oui: [m for m in v.donnees["mentions"] if (m["ref"] in s4["detachees"]) == oui]  # noqa: E731
        n = op.creer("ENT", {**v.donnees, "libelle": e.libelle_scinde, "autres_noms": [], "mentions": part(True)}, titre=e.libelle_scinde, etat="distincte", deps=s4["detachees"])
        depot.reviser(ctx, v.code, {**v.donnees, "mentions": part(False)}, deps=s4["reste"], motif=f"scission vers {n.code} : {e.justification}")
        ligne.update(a=v.code, b=n.code)
    touches, caches = _descendants(op, (ligne["a"], ligne["b"]))
    ligne["a_revoir"] = sorted(c for c in touches - {op.art.code} if c[0] != "J")
    return Sortie({"historique": [*hist, ligne]}, alertes=[PARTIEL] if caches else [])


@vues("M10")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "liste", "titre": "Entités", "elements": [{"ref": c} for c in s1["entites"]]})
    if s2 := art.sortie(2):
        res.append({"type": "tableau", "titre": "Homonymes et réemplois", "colonnes": ["Entité", "Entité", "Commun", "Genre", "Décision"],
                    "lignes": [[{"ref": p["a"]}, {"ref": p["b"]}, ", ".join(p["commun"]), p["genre"], p["decision"]] for p in s2["homonymes"]]})
    if s3 := art.sortie(3):
        res.append({"type": "comparaison", "titre": f"{s3['a']} et {s3['b']}", "gauche": {"titre": "Concordances", "blocs": [{"type": "tableau", "titre": "Indices", "colonnes": ["Genre", "Passage", "Montre"], "lignes": [[c["genre"], {"ref": c["citation"]}, c["portee"]] for c in s3["concordances"]]}]},
                    "droite": {"titre": "Séparations", "blocs": [{"type": "liste", "titre": "Motifs", "elements": s3["separations"] or ["Aucun trouvé"]}, {"type": "texte", "titre": "Trancherait", "paragraphes": [s3["trancherait"]]}]}})
    if (s4 := art.sortie(4)) and s4["sens"] == "reunir":
        res.append({"type": "liste", "titre": "Contradictions créées par la réunion", "elements": [x["motif"] for x in s4["contradictions_creees"]] or ["Aucune"]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Décisions", "colonnes": ["Décision", "Entités", "Justification", "À revoir"],
                    "lignes": [[h["decision"].replace("_", " "), f"{h['a']}, {h['b']}", h["justification"], ", ".join(h["a_revoir"])] for h in s5["historique"]]})
    return res
