"""X07 • Couvrir toute l'affaire avant les scénarios : chaque sujet reçoit une question ou un motif d'abandon, et un objet se suit d'une liste à l'autre.

Un dossier bavard sur un témoin fait oublier une trace. Ce tableau oblige à regarder tous les sujets avant de bâtir des explications, puis vérifie qu'aucun n'a été perdu.
Il ne classe personne et n'attribue aucun acte.
"""
from __future__ import annotations

import re
from typing import Literal, get_args

from pydantic import Field

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.modules import cadre
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

Sujet = Literal["actes", "acces", "deplacements", "traces_et_objets", "avant", "pendant", "apres", "decouverte", "temoins", "recherches_sans_resultat", "auteur_des_actes"]
SUJETS = get_args(Sujet)
LIBELLES = {"actes": "les actes eux-mêmes", "acces": "les accès", "deplacements": "les déplacements", "traces_et_objets": "les traces et les objets", "avant": "ce qui précède",
            "pendant": "le moment des faits", "apres": "ce qui suit", "decouverte": "la découverte", "temoins": "les témoins", "recherches_sans_resultat": "les recherches sans résultat",
            "auteur_des_actes": "l'auteur des actes"}
C = {"widget": "citation", "objets": ["A", "E", "OBJ", "MEDIA"]}


class Ligne(Entree):
    sujet: Sujet = Field(title="Sujet")
    question: str | None = Field(None, title="Question ouverte", description="Une question neutre, qui ne suppose ni acte ni personne")
    abandon: str | None = Field(None, title="Pourquoi ce sujet est laissé", description="Par exemple : aucune pièce du dossier n'en parle")
    appuis: list[str] = Field(default=[], title="Passages ou éléments qui s'y rapportent", json_schema_extra=C)
    scenario: bool = Field(False, title="À développer en scénarios", description="Deux sujets au moins, dont les actes eux-mêmes")


class Tableau(Entree):
    lignes: list[Ligne] = Field(min_length=1, max_length=len(SUJETS), title="Une ligne par sujet")


def _appui(op: Op, a: str) -> str:
    return op.citer(a)["ref"] if ":" in a else op.objet(a, ("A", "E", "OBJ", "MEDIA")).code


@operation("X07.1", Tableau)
def tableau(op: Op, e: Tableau) -> Sortie:
    if len({x.sujet for x in e.lignes}) != len(e.lignes):
        raise Invalide("Un sujet est donné deux fois.")
    res, vides = [], []
    donnees = {x.sujet: x for x in e.lignes}
    for s in SUJETS:
        x = donnees.get(s)
        question, abandon = ((x.question or "").strip(), (x.abandon or "").strip()) if x else ("", "")
        if question and abandon:
            raise Invalide(f"{s} : une question ou un motif d'abandon, pas les deux.")
        if x and x.scenario and not question:
            raise Invalide(f"{s} : un sujet à développer demande une question.")
        if 0 < len(abandon) < 10:
            raise Invalide(f"{s} : dites en quelques mots pourquoi ce sujet est laissé.")
        if not question and not abandon:
            vides.append(s)
        res.append({"sujet": s, "question": question or None, "abandon": abandon or None, "appuis": [_appui(op, a) for a in x.appuis] if x else [], "scenario": bool(x and x.scenario)})
    alertes = []
    choisis = [x["sujet"] for x in res if x["scenario"]]
    if len(choisis) < 2 or "actes" not in choisis:
        alertes.append("Deux sujets au moins doivent être développés en scénarios, dont les actes eux-mêmes.")
    objets = [v.code for c in ("OBJ", "MEDIA") for v in op.lister(c)]
    if objets and next(x for x in res if x["sujet"] == "traces_et_objets")["abandon"]:
        alertes.append(f"Le sujet des traces et des objets est laissé, alors que le registre en contient : {', '.join(objets[:5])}.")
    return Sortie({"lignes": res, "vides": vides}, "partielle" if vides else "realisee", f"Sujets sans question ni motif : {', '.join(LIBELLES[s] for s in vides)}." if vides else "",
                  alertes=alertes, titre="Couverture de l'affaire")


# --- Suivre un objet d'une liste à l'autre ----------------------------------------------------------

class Article(Entree):
    citation: str = Field(title="Ligne de la liste", json_schema_extra={"widget": "citation"})
    numero: str | None = Field(None, title="Numéro porté", description="Tel qu'il est écrit")
    description: str = Field(min_length=2, title="Description, mot pour mot")


class Liste(Entree):
    nom: str = Field(min_length=2, max_length=80, title="Nom de la liste", description="Par exemple : inventaire de saisie")
    articles: list[Article] = Field(min_length=1, max_length=300, title="Articles, dans l'ordre de la pièce")


class Listes(Entree):
    listes: list[Liste] = Field(min_length=2, max_length=6, title="Listes à rapprocher")


_VIDES = {"avec", "dans", "pour", "sans", "une", "des", "les", "sur", "dont", "trouve", "trouvee", "marque", "couleur"}


def _mots(t: str) -> set[str]:
    from backend.documents.recherche import sans_accent
    return {m.rstrip("sx") for m in re.findall(r"[a-z]{3,}|\d+", sans_accent(t))} - _VIDES


def rapprocher(a: list[dict], b: list[dict]) -> list[dict]:
    """Couples d'articles qui peuvent désigner le même objet. Le rang seul ne suffit jamais : deux listes se décalent dès qu'un article manque."""
    res = []
    for i, x in enumerate(a):
        mx = _mots(x["description"])
        for j, y in enumerate(b):
            communs = mx & _mots(y["description"])
            indices = []
            if communs:
                indices.append(f"mots communs : {', '.join(sorted(communs))}")
            if x["numero"] and y["numero"] and x["numero"].strip().casefold() == y["numero"].strip().casefold():
                indices.append(f"même numéro : {x['numero']}")
            voisins = [(a[i + d], b[j + d]) for d in (-1, 1) if 0 <= i + d < len(a) and 0 <= j + d < len(b)]
            if communs and any(len(_mots(u["description"]) & _mots(v["description"])) >= 1 for u, v in voisins):
                indices.append("les articles voisins se correspondent aussi")
            part = len(communs) / max(1, min(len(mx), len(_mots(y["description"]))))
            if communs and (part >= 0.5 or len(indices) > 1) or (not communs and len(indices) == 1 and len(a) == len(b) and i == j):
                res.append({"a": i, "b": j, "indices": indices, "contraire": None if communs else "aucun mot commun : seul le numéro rapproche ces deux lignes"})
    return res


@operation("X07.2", Listes)
def listes(op: Op, e: Listes) -> Sortie:
    """Propose des correspondances, sans en retenir aucune. Un objet n'est jamais fusionné par le calcul."""
    if len({x.nom.casefold() for x in e.listes}) != len(e.listes):
        raise Invalide("Deux listes portent le même nom.")
    ls = [{"nom": x.nom, "articles": [{**a.model_dump(), "citation": op.citer(a.citation)["ref"]} for a in x.articles]} for x in e.listes]
    couples = []
    for i, x in enumerate(ls):
        for y in ls[i + 1:]:
            for c in rapprocher(x["articles"], y["articles"]):
                couples.append({"id": f"c{len(couples) + 1}", "liste_a": x["nom"], "a": x["articles"][c["a"]], "liste_b": y["nom"], "b": y["articles"][c["b"]], "indices": c["indices"],
                                "contraire": c["contraire"], "statut": "a_confirmer"})
    vus = {(x, a["citation"], a["description"]) for c in couples for x, a in ((c["liste_a"], c["a"]), (c["liste_b"], c["b"]))}
    seuls = [{"liste": x["nom"], "numero": a["numero"], "description": a["description"], "citation": a["citation"]} for x in ls for a in x["articles"] if (x["nom"], a["citation"], a["description"]) not in vus]
    return Sortie({"listes": [{"nom": x["nom"], "nombre": len(x["articles"])} for x in ls], "correspondances": couples, "sans_correspondance": seuls},
                  alertes=[f"{len(seuls)} article(s) d'une liste n'ont aucun équivalent dans une autre : disparition, oubli ou autre nom ?"] if seuls else [])


class Choix(Entree):
    id: str = Field(pattern=r"^c\d{1,4}$", title="Correspondance")
    decision: Literal["meme_objet", "objets_differents", "indetermine"] = Field(title="Décision")
    motif: str = Field(min_length=5, title="Motif")


class Choisir(Entree):
    decisions: list[Choix] = Field(min_length=1, title="Décisions")


@operation("X07.3", Choisir, permission=droits.REVOIR, rejouable=False)
def choisir(op: Op, e: Choisir) -> Sortie:
    """Une personne confirme ou écarte. Aucun objet du registre n'est fusionné pour autant."""
    couples = {c["id"]: c for c in op.section(2)["correspondances"]}
    if inc := [d.id for d in e.decisions if d.id not in couples]:
        raise Invalide(f"Correspondance inconnue : {inc[0]}.")
    restent = sorted(set(couples) - {d.id for d in e.decisions})
    return Sortie({"decisions": [{**d.model_dump(), "a": couples[d.id]["a"]["description"], "b": couples[d.id]["b"]["description"]} for d in e.decisions], "restent": restent},
                  "partielle" if restent else "realisee", f"{len(restent)} correspondance(s) à décider." if restent else "")


# --- Bilan : rien ne s'est perdu en route ------------------------------------------------------------

def _dernier(ctx: Ctx, module: str) -> Artefact | None:
    fs = [a for a in cadre.artefacts(ctx, module) if a.sortie(1)]
    return max(fs, key=lambda a: a.vue.revision.cree_le, default=None)


def manques(ctx: Ctx, conclusion: dict | None = None) -> list[str]:
    """Ce qui empêche de finir : sujets vides, scénarios trop étroits, traces ou objets retenus puis oubliés. `conclusion` : propositions de M51 à examiner."""
    art = _dernier(ctx, "X07")
    if art is None:
        return ["le tableau de couverture de l'affaire n'est pas rempli (X07.1)"]
    lignes = {x["sujet"]: x for x in art.sortie(1)["lignes"]}
    res = [f"aucune question ni motif pour {LIBELLES[s]}" for s in SUJETS if not lignes[s]["question"] and not lignes[s]["abandon"]]
    explores = {s["sujet"] for a in cadre.artefacts(ctx, "M37") if (s := a.sortie(1)) and s.get("sujet")}
    if len(explores) < 2 or "actes" not in explores:
        res.append("les scénarios doivent porter sur deux sujets au moins, dont les actes eux-mêmes (sujet à choisir en M37.1)")
    res += [f"aucun scénario sur {LIBELLES[s]}, pourtant retenu" for s, x in lignes.items() if x["scenario"] and s not in explores]
    if conclusion is not None and lignes["traces_et_objets"]["question"]:
        cites = {a for p in conclusion["propositions"] for a in p["appuis"]}
        bases = {a.split("[")[0] for a in cites}
        perdus = [a for a in lignes["traces_et_objets"]["appuis"] if a not in cites and a.split("[")[0] not in bases]
        if perdus and len(perdus) == len(lignes["traces_et_objets"]["appuis"]):
            res.append(f"la conclusion ne reprend aucune des traces retenues ({', '.join(perdus[:4])})")
    return res


class Bilan(Entree):
    pass


@operation("X07.4", Bilan)
def bilan(op: Op, e: Bilan) -> Sortie:
    op.section(1)
    for a in cadre.artefacts(op.ctx, "M37"):
        op.dependre(a.code, "perimetre")
    m51 = _dernier(op.ctx, "M51")
    if m51:
        op.dependre(m51.code, "perimetre")
    ms = manques(op.ctx, m51.sortie(1) if m51 else None)
    return Sortie({"manques": ms, "conclusion_examinee": m51.code if m51 else None}, "partielle" if ms else "realisee", "Reste à faire : " + " ; ".join(ms) + "." if ms else "")


@vues("X07")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": "Couverture de l'affaire", "colonnes": ["Sujet", "Question ou motif", "Appuis", "Scénarios"],
                    "lignes": [[LIBELLES[x["sujet"]][0].upper() + LIBELLES[x["sujet"]][1:], x["question"] or (f"Laissé : {x['abandon']}" if x["abandon"] else {"etat": "a_revoir", "texte": "à remplir"}),
                                {"ref": x["appuis"][0]} if len(x["appuis"]) == 1 else ", ".join(x["appuis"]), "oui" if x["scenario"] else ""] for x in s1["lignes"]]})
    if s2 := art.sortie(2):
        faits = {d["id"]: d["decision"] for d in (art.sortie(3) or {}).get("decisions", [])}
        res.append({"type": "tableau", "titre": "Le même objet, d'une liste à l'autre ?", "colonnes": ["", "Dans la première", "Dans la seconde", "Indices", "Décision"],
                    "lignes": [[c["id"], f"{c['liste_a']} : {c['a']['description']}", f"{c['liste_b']} : {c['b']['description']}", " ; ".join([*c["indices"], *([c["contraire"]] if c["contraire"] else [])]),
                                {"etat": "a_revoir", "texte": "à confirmer par une personne"} if c["id"] not in faits else {"meme_objet": "même objet", "objets_differents": "objets différents", "indetermine": "indéterminé"}[faits[c["id"]]]]
                               for c in s2["correspondances"]]})
        if s2["sans_correspondance"]:
            res.append({"type": "liste", "titre": "Présents dans une seule liste", "elements": [f"{x['liste']} : {x['description']}" for x in s2["sans_correspondance"]]})
    if s4 := art.sortie(4):
        res.append({"type": "liste", "titre": "Ce qui manque encore", "elements": s4["manques"] or ["Rien."]})
    return res


