"""M45 • Choisir les prochaines vérifications : urgence et pouvoir discriminant restent deux colonnes séparées."""
from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues


class Controle(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{2,30}$", title="Identifiant court")
    question: str = Field(min_length=5, title="Question résoluble")
    piece: str = Field(min_length=3, title="Pièce cible")
    evaluateur: str = Field(min_length=3, title="Personne habilitée à l'évaluer", description="Une fonction, pas un nom")
    changerait: str = Field(min_length=5, title="Ce que le résultat changerait")
    test: str | None = Field(None, title="Test lié", json_schema_extra={"widget": "ref:T"})
    bloque_par: list[str] = Field(default=[], title="Dépend de", description="Identifiant d'un autre contrôle ou pièce manquante")


class Controles(Entree):
    controles: list[Controle] = Field(min_length=1, title="Contrôles")


@operation("M45.1", Controles)
def controles(op: Op, e: Controles) -> Sortie:
    ids = [c.id for c in e.controles]
    if len(set(ids)) != len(ids):
        raise Invalide("Deux contrôles portent le même identifiant.")
    for c in e.controles:
        if not c.question.rstrip().endswith("?"):
            raise Invalide(f"« {c.id} » : formulez une question à laquelle on peut répondre.")
        if c.test:
            op.objet(c.test, "T")
        if c.id in c.bloque_par:
            raise Invalide(f"« {c.id} » dépend de lui-même.")
    return Sortie({"controles": [c.model_dump() for c in e.controles]}, titre="Prochaines vérifications")


class Urgence(Entree):
    id: str = Field(title="Contrôle")
    expire_le: dt.date | None = Field(None, title="Perte possible le")
    appui_expiration: str | None = Field(None, title="Ce qui fonde cette échéance")
    departage: list[str] = Field(default=[], title="Hypothèses qu'il départage", json_schema_extra={"widget": "ref:H"})


class Urgences(Entree):
    date_du_jour: dt.date = Field(title="Date de l'évaluation")
    lignes: list[Urgence] = Field(min_length=1, title="Urgence et pouvoir discriminant")


@operation("M45.2", Urgences)
def urgences(op: Op, e: Urgences) -> Sortie:
    ids = {c["id"] for c in op.section(1)["controles"]}
    res = []
    for x in e.lignes:
        if x.id not in ids:
            raise Invalide(f"Contrôle inconnu : {x.id}.")
        if x.expire_le and not x.appui_expiration:
            raise Invalide(f"« {x.id} » : indiquez ce qui fonde l'échéance.")
        if len(set(x.departage)) == 1:
            raise Invalide(f"« {x.id} » : départager demande au moins deux hypothèses.")
        for h in x.departage:
            op.objet(h, "H")
        j = (x.expire_le - e.date_du_jour).days if x.expire_le else None
        res.append({"id": x.id, "jours_restants": j, "conservation": "perdue" if j is not None and j < 0 else "urgente" if j is not None and j <= 30 else "non_urgente" if j is not None else "inconnue",
                    "appui_expiration": x.appui_expiration, "departage": x.departage, "discriminant": len(set(x.departage)) >= 2})
    man = sorted(ids - {r["id"] for r in res})
    return Sortie({"lignes": res, "date": e.date_du_jour}, "partielle" if man else "realisee", f"Non évalués : {', '.join(man)}" if man else "")


class Faisabilite(Entree):
    id: str = Field(title="Contrôle")
    acces: Literal["autorise", "a_demander", "refuse", "inconnu"] = Field(title="Accès")
    delai: str = Field(min_length=1, title="Délai")
    cout: str = Field(min_length=1, title="Coût")
    estimation: bool = Field(title="Ces valeurs sont des estimations")
    risque_personnes: Literal["aucun_identifie", "faible", "serieux", "inconnu"] = Field(title="Risque pour les personnes")
    independant: bool | None = Field(None, title="Indépendant des sources déjà utilisées")


class Faisabilites(Entree):
    lignes: list[Faisabilite] = Field(min_length=1, title="Faisabilité")


@operation("M45.3", Faisabilites)
def faisabilites(op: Op, e: Faisabilites) -> Sortie:
    cs = {c["id"]: c for c in op.section(1)["controles"]}
    res = []
    for x in e.lignes:
        if x.id not in cs:
            raise Invalide(f"Contrôle inconnu : {x.id}.")
        bloc = list(cs[x.id]["bloque_par"])
        if x.acces in ("refuse", "inconnu"):
            bloc.append("accès " + ("refusé" if x.acces == "refuse" else "inconnu"))
        if x.risque_personnes == "serieux":
            bloc.append("risque sérieux pour les personnes")
        res.append({**x.model_dump(), "blocages": bloc, "realisable": not bloc})
    man = sorted(set(cs) - {r["id"] for r in res})
    return Sortie({"lignes": res}, "partielle" if man else "realisee", f"Non évalués : {', '.join(man)}" if man else "",
                  [f"« {r['id']} » : délai et coût sont des estimations." for r in res if r["estimation"]])


class Ordre(Entree):
    ordre: list[str] | None = Field(None, title="Ordre choisi à la main", description="Laisser vide pour l'ordre proposé")
    justification: str | None = Field(None, title="Justification", description="Requise pour changer l'ordre ou départager un ex æquo")


@operation("M45.4", Ordre)
def ordre(op: Op, e: Ordre) -> Sortie:
    """Ordre par critères successifs nommés, sans note : réalisable, puis décisif, puis déblocage, puis échéance."""
    u = {x["id"]: x for x in op.section(2)["lignes"]}
    f = {x["id"]: x for x in op.section(3)["lignes"]}
    ids = [c["id"] for c in op.section(1)["controles"]]
    if any(i not in u or i not in f for i in ids):
        raise EnAttente("Chaque contrôle doit avoir son urgence et sa faisabilité.")
    debloque = {i: sum(i in f[j]["blocages"] for j in ids) for i in ids}

    def cle(i):
        j = u[i]["jours_restants"]
        return (not f[i]["realisable"], not u[i]["discriminant"], -debloque[i], j if j is not None else 10**6)
    propose = sorted(ids, key=cle)
    egaux = [[a, b] for a, b in zip(propose, propose[1:]) if cle(a) == cle(b)]
    if e.ordre is not None:
        if sorted(e.ordre) != sorted(ids):
            raise Invalide("L'ordre choisi doit contenir chaque contrôle une fois.")
        if e.ordre != propose and not e.justification:
            raise Invalide("Changer l'ordre proposé exige une justification.")
    return Sortie({"propose": propose, "retenu": e.ordre or propose, "modifie": bool(e.ordre and e.ordre != propose), "justification": e.justification,
                   "motifs": {i: [t for c, t in ((f[i]["realisable"], "réalisable"), (not f[i]["realisable"], "bloqué : " + ", ".join(f[i]["blocages"])),
                                                 (u[i]["discriminant"], "départage " + " et ".join(u[i]["departage"])), (debloque[i] > 0, f"débloque {debloque[i]} contrôle(s)")) if c] for i in ids},
                   "ex_aequo": egaux, "conservation_d_abord": [i for i in ids if u[i]["conservation"] == "urgente"]},
                  "partielle" if egaux and not e.justification else "realisee", "Ex æquo à justifier : " + ", ".join(" et ".join(x) for x in egaux) if egaux and not e.justification else "")


class Action(Entree):
    id: str = Field(title="Contrôle")
    responsable: str = Field(min_length=2, title="Responsable")
    echeance: dt.date = Field(title="Échéance")
    arret: str = Field(min_length=5, title="Condition d'arrêt ou de reprise")


class Attente(Entree):
    id: str = Field(title="Contrôle en attente")
    motif: str = Field(min_length=3, title="Motif")
    reprise: str = Field(min_length=3, title="Condition de reprise")


class Retenir(Entree):
    actions: list[Action] = Field(min_length=1, max_length=3, title="Actions retenues, trois au plus")
    en_attente: list[Attente] = Field(default=[], title="Pistes mises en attente")


@operation("M45.5", Retenir)
def retenir(op: Op, e: Retenir) -> Sortie:
    s4 = op.section(4)
    f = {x["id"]: x for x in op.section(3)["lignes"]}
    pris = [a.id for a in e.actions]
    if len(set(pris)) != len(pris) or set(pris) & {a.id for a in e.en_attente}:
        raise Invalide("Un contrôle ne peut être retenu deux fois ou à la fois retenu et en attente.")
    for i in pris + [a.id for a in e.en_attente]:
        if i not in f:
            raise Invalide(f"Contrôle inconnu : {i}.")
    for i in pris:
        if not f[i]["realisable"]:
            raise Invalide(f"« {i} » est bloqué ({', '.join(f[i]['blocages'])}) : mettez-le en attente avec son motif.")
    oublis = [i for i in s4["conservation_d_abord"] if i not in pris]
    sans_motif = [i for i in f if i not in pris and i not in {a.id for a in e.en_attente}]
    rang = {i: n for n, i in enumerate(s4["retenu"])}
    return Sortie({"actions": [a.model_dump(mode="json") for a in sorted(e.actions, key=lambda a: rang[a.id])], "en_attente": [a.model_dump() for a in e.en_attente]},
                  "partielle" if sans_motif else "realisee", f"Sans décision : {', '.join(sans_motif)}" if sans_motif else "",
                  [f"Conservation urgente non retenue : {i}." for i in oublis])


@vues("M45")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        u = {x["id"]: x for x in (art.sortie(2) or {}).get("lignes", [])}
        f = {x["id"]: x for x in (art.sortie(3) or {}).get("lignes", [])}
        res.append({"type": "tableau", "titre": "Contrôles", "colonnes": ["Contrôle", "Question", "Conservation", "Départage", "Blocages"],
                    "lignes": [[c["id"], c["question"], u.get(c["id"], {}).get("conservation"), " et ".join(u.get(c["id"], {}).get("departage", [])) or None,
                                ", ".join(f.get(c["id"], {}).get("blocages", [])) or None] for c in s1["controles"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Ordre retenu", "colonnes": ["Contrôle", "Motifs"], "lignes": [[i, ", ".join(s4["motifs"][i])] for i in s4["retenu"]]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "À faire", "colonnes": ["Contrôle", "Responsable", "Échéance", "Arrêt ou reprise"],
                    "lignes": [[a["id"], a["responsable"], a["echeance"], a["arret"]] for a in s5["actions"]] + [[a["id"], "En attente", a["motif"], a["reprise"]] for a in s5["en_attente"]]})
    return res
