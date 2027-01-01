"""M01 • Décomposer l'affaire : une question neutre, des actes séparés, des rôles dissociés, des réponses possibles."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

Dimension = Literal["fait", "lieu", "temps", "mecanisme", "personne_concernee", "attribution"]
DIMENSIONS: tuple[str, ...] = ("fait", "lieu", "temps", "mecanisme", "personne_concernee", "attribution")
LIBELLES = {"fait": "Que s'est-il passé ?", "lieu": "Où ?", "temps": "Quand ?", "mecanisme": "Comment ?",
            "personne_concernee": "À qui ?", "attribution": "Par qui ?"}
# Mots qui supposent déjà une réponse, avec un libellé neutre à proposer.
PREMISSES = {"meurtre": "décès", "assassinat": "décès", "assassin": "personne en cause", "meurtrier": "personne en cause", "tueur": "personne en cause",
             "coupable": "personne en cause", "suspect": "personne évoquée", "victime": "personne concernée", "enlèvement": "disparition",
             "ravisseur": "personne évoquée", "complice": "personne évoquée", "crime": "événement", "a tué": "est en lien avec le décès de",
             "a menti": "a donné une autre version", "mensonge": "autre version", "fuite": "départ", "s'est enfui": "est parti"}


class Question(Entree):
    question: str = Field(min_length=10, title="Question", description="Une seule phrase, avec l'événement", json_schema_extra={"widget": "texte_long"})
    evenement: str = Field(min_length=3, title="Événement visé")
    periode: str = Field(min_length=2, title="Période")
    precision: str = Field(min_length=2, title="Précision utile", description="Par exemple : à la minute, au jour")
    noms: list[str] = Field(default=[], title="Noms à remplacer", description="Noms réels présents dans la phrase, qui ne seront pas conservés")
    premisses_assumees: list[str] = Field(default=[], title="Termes conservés malgré l'alerte", description="Termes établis par une pièce du dossier")


@operation("M01.1", Question)
def question(op: Op, e: Question) -> Sortie:
    if len([x for x in re.split(r"(?<=[.?!])\s+", e.question) if x]) > 1:
        raise Invalide("Une seule phrase par question. Séparez les autres en actes (M01.2).")
    if presents := [n for n in e.noms if re.search(rf"\b{re.escape(n)}\b", e.question, re.I)]:
        raise Invalide(f"{len(presents)} nom(s) encore présent(s) dans la phrase. Employez un rôle ou un code.")
    gardes = {p.lower() for p in e.premisses_assumees}
    contestees = [{"terme": t, "neutre": n} for t, n in PREMISSES.items()
                  if re.search(rf"(?<!\w){re.escape(t)}s?(?!\w)", e.question, re.I) and t not in gardes]
    neutre = e.question
    for c in contestees:
        neutre = re.sub(rf"(?<!\w){re.escape(c['terme'])}(?=s?(?!\w))", c["neutre"], neutre, flags=re.I)
    return Sortie({"question": e.question, "evenement": e.evenement, "periode": e.periode, "precision": e.precision,
                   "premisses_contestees": contestees, "libelle_neutre": neutre if contestees else None},
                  "partielle" if contestees else "realisee",
                  "La phrase suppose déjà une réponse : " + ", ".join(c["terme"] for c in contestees) if contestees else "", titre=e.question[:200])


class Acte(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{2,30}$", title="Identifiant court", description="Par exemple : depot, redaction")
    libelle: str = Field(min_length=3, title="Acte")
    parent: str | None = Field(None, title="Dépend de l'acte")
    connus: dict[Dimension, str] = Field(default={}, title="Ce qui est déjà établi", description="Dimension et référence du passage ou de l'élément")


class Actes(Entree):
    actes: list[Acte] = Field(min_length=1, title="Actes")


@operation("M01.2", Actes)
def actes(op: Op, e: Actes) -> Sortie:
    op.section(1)
    ids = [a.id for a in e.actes]
    if len(set(ids)) != len(ids):
        raise Invalide("Deux actes portent le même identifiant.")
    parents = {a.id: a.parent for a in e.actes}
    for a in e.actes:
        vus, p = {a.id}, a.parent
        while p:
            if p not in parents:
                raise Invalide(f"Acte parent inconnu : {p}.")
            if p in vus:
                raise Invalide(f"Les actes dépendent l'un de l'autre en boucle : {p}.")
            vus.add(p)
            p = parents[p]
    res = []
    for a in e.actes:
        qs = []
        for d in DIMENSIONS:
            ref = a.connus.get(d)
            if ref:
                v = op.citer(ref)["texte"] if ":" in ref else op.objet(ref).objet.titre
                qs.append({"dimension": d, "question": LIBELLES[d], "statut": "etabli", "ref": ref, "reponse": v, "motif": None})
            else:
                qs.append({"dimension": d, "question": LIBELLES[d], "statut": "indetermine", "ref": None, "reponse": None,
                           "motif": "Aucune pièce rattachée à cette question."})
        res.append({"id": a.id, "libelle": a.libelle, "parent": a.parent, "questions": qs})
    alertes = [f"« {a.libelle} » réunit peut-être deux actes : à séparer ?" for a in e.actes if re.search(r"\bet\b", a.libelle)]
    return Sortie({"actes": res}, alertes=alertes)


class Alternative(Entree):
    acte: str = Field(title="Acte")
    pas_eu_lieu: str = Field(min_length=3, title="S'il n'avait pas eu lieu", description="Ce qu'on observerait alors")
    mal_date: str = Field(min_length=3, title="S'il était mal daté")
    ordinaire: str = Field(min_length=3, title="Explication ordinaire")


class Alternatives(Entree):
    alternatives: list[Alternative] = Field(min_length=1, title="Autres lectures de chaque acte")


@operation("M01.3", Alternatives)
def alternatives(op: Op, e: Alternatives) -> Sortie:
    ids = [a["id"] for a in op.section(2)["actes"]]
    if inconnus := [a.acte for a in e.alternatives if a.acte not in ids]:
        raise Invalide(f"Acte inconnu : {inconnus[0]}.")
    for a in e.alternatives:
        if len({a.pas_eu_lieu.lower(), a.mal_date.lower(), a.ordinaire.lower()}) < 3:
            raise Invalide(f"Les trois lectures de « {a.acte} » doivent être distinctes.")
    intention = [a.acte for a in e.alternatives if re.search(r"\b(volontaire|exprès|intention|pour nuire|mobile)", a.ordinaire, re.I)]
    manquent = [i for i in ids if i not in {a.acte for a in e.alternatives}]
    return Sortie({"alternatives": [a.model_dump() for a in e.alternatives]}, "partielle" if manquent else "realisee",
                  f"Actes sans autre lecture : {', '.join(manquent)}" if manquent else "",
                  [f"« {i} » : l'explication ordinaire suppose une intention." for i in intention])


Role = Literal["auteur_ecrit", "deposant", "temoin", "auteur_acte", "detenteur", "signalant"]


class RoleActe(Entree):
    acte: str = Field(title="Acte")
    role: Role = Field(title="Rôle")
    titulaire: str | None = Field(None, title="Entité", description="Vide = inconnu", json_schema_extra={"widget": "ref:ENT"})
    appui: str | None = Field(None, title="Passage qui l'établit", json_schema_extra={"widget": "citation"})


class Roles(Entree):
    roles: list[RoleActe] = Field(min_length=1, title="Rôles séparés")


@operation("M01.4", Roles)
def roles(op: Op, e: Roles) -> Sortie:
    ids = {a["id"] for a in op.section(2)["actes"]}
    res, par_entite = [], {}
    for r in e.roles:
        if r.acte not in ids:
            raise Invalide(f"Acte inconnu : {r.acte}.")
        if r.titulaire and not r.appui:
            raise Invalide("Attribuer un rôle exige le passage qui l'établit. Sinon, laissez l'identité inconnue.", acte=r.acte)
        if r.titulaire:
            op.objet(r.titulaire, "ENT")
            par_entite.setdefault(r.titulaire, []).append(r.role)
        res.append({"acte": r.acte, "role": r.role, "titulaire": r.titulaire, "statut": "etabli" if r.titulaire else "inconnu",
                    "appui": op.citer(r.appui)["ref"] if r.appui else None})
    if len({(r["acte"], r["role"], r["titulaire"]) for r in res}) != len(res):
        raise Invalide("Un même rôle est saisi deux fois.")
    return Sortie({"roles": res, "nombre_de_personnes": "indéterminé", "ordre_des_actes": "indéterminé"},
                  alertes=[f"{k} porte plusieurs rôles : vérifiez que chacun a sa propre preuve." for k, v in par_entite.items() if len(v) > 1])


class Reponse(Entree):
    libelle: str = Field(min_length=3, title="Conclusion possible")
    piece_minimale: str = Field(min_length=3, title="Pièce minimale qui ferait changer")


class Conclusions(Entree):
    reponses: list[Reponse] = Field(min_length=2, title="Conclusions possibles")
    si_mal_posee: str = Field(min_length=3, title="Ce qui montrerait que la question est mal posée")
    si_indetermine: str = Field(min_length=3, title="Ce qui laisserait la question indéterminée")


@operation("M01.5", Conclusions)
def conclusions(op: Op, e: Conclusions) -> Sortie:
    op.section(1)
    libs = [r.libelle.lower() for r in e.reponses]
    if len(set(libs)) != len(libs):
        raise Invalide("Deux conclusions portent le même libellé.")
    res = [{**r.model_dump(), "type": "reponse"} for r in e.reponses]
    res += [{"libelle": "Question mal posée", "piece_minimale": e.si_mal_posee, "type": "mal_posee"},
            {"libelle": "Indéterminé", "piece_minimale": e.si_indetermine, "type": "indetermine"}]
    return Sortie({"reponses": res})


@vues("M01")
def _vues(art: Artefact) -> list[dict]:
    res, s1, s2 = [], art.sortie(1), art.sortie(2)
    if s1:
        ps = [s1["question"], f"Événement : {s1['evenement']}. Période : {s1['periode']}. Précision : {s1['precision']}."]
        if s1["libelle_neutre"]:
            ps.append(f"Libellé neutre proposé : {s1['libelle_neutre']}")
        res.append({"type": "texte", "titre": "Question", "paragraphes": ps})
    if s2:
        racine = {"id": "question", "libelle": "Question", "type": "question"}
        res.append({"type": "graphe", "titre": "Carte des questions",
                    "noeuds": [racine, *({"id": a["id"], "libelle": a["libelle"], "type": "acte"} for a in s2["actes"])],
                    "aretes": [{"de": a["parent"] or "question", "vers": a["id"], "libelle": "", "type": "dependance"} for a in s2["actes"]]})
        res.append({"type": "matrice", "titre": "Ce qui est établi, acte par acte", "lignes": [a["libelle"] for a in s2["actes"]],
                    "colonnes": [LIBELLES[d] for d in DIMENSIONS],
                    "cellules": [[{"etat": q["statut"], "texte": q["reponse"] or "Inconnu", "refs": [q["ref"]] if q["ref"] else []} for q in a["questions"]]
                                 for a in s2["actes"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Autres lectures", "colonnes": ["Acte", "N'a pas eu lieu", "Mal daté", "Explication ordinaire"],
                    "lignes": [[a["acte"], a["pas_eu_lieu"], a["mal_date"], a["ordinaire"]] for a in s3["alternatives"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Rôles", "colonnes": ["Acte", "Rôle", "Titulaire", "Appui"],
                    "lignes": [[r["acte"], r["role"], {"ref": r["titulaire"]} if r["titulaire"] else "Inconnu", {"ref": r["appui"]} if r["appui"] else None]
                               for r in s4["roles"]]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Conclusions possibles", "colonnes": ["Conclusion", "Pièce minimale"],
                    "lignes": [[r["libelle"], r["piece_minimale"]] for r in s5["reponses"]]})
    return res
