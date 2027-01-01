"""M04 • Organiser des lectures distinctes : connaissances préalables, lots, accès, contrôles humains, points de reprise."""
from __future__ import annotations

from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.agents import contexte
from backend.agents.roles import registre
from backend.domain.erreurs import EnAttente, Introuvable, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m02_perimetre import membre
from backend.storage.models import Execution, Exposition, Objet, Reserve, Tache

Lecteur = Field(title="Lecteur", description="Identifiant d'un membre, ou rôle d'analyse R01 à R16")


def identifier(op: Op, lecteur: str) -> str:
    """Identité stable d'un lecteur dans la table des expositions."""
    return lecteur if lecteur in registre() else str(membre(op.ctx, lecteur)[0].id)


# --- M04.1 -----------------------------------------------------------------------------------------

class Prealable(Entree):
    lecteur: str = Lecteur
    connaissances: list[str] = Field(default=[], title="Ce qu'il sait déjà de l'affaire")
    recits_mediatiques: list[str] = Field(default=[], title="Récits médiatiques connus")
    preferences: list[str] = Field(default=[], title="Explication préférée au départ")
    deja_vus: list[str] = Field(default=[], title="Éléments déjà vus", description="Pièces S ou éléments du registre")
    rien_a_declarer: bool = Field(False, title="Rien à déclarer")


class Prealables(Entree):
    lecteurs: list[Prealable] = Field(min_length=1, title="Lecteurs")


@operation("M04.1", Prealables, rejouable=False)
def prealables(op: Op, e: Prealables) -> Sortie:
    """Conservé à part : aucun contexte d'agent ne contient cette section. L'exposition déclarée, elle, est enregistrée."""
    res, db = [], op.ctx.db
    if len({x.lecteur for x in e.lecteurs}) != len(e.lecteurs):
        raise Invalide("Un lecteur est décrit deux fois.")
    for x in e.lecteurs:
        ident = identifier(op, x.lecteur)
        dit = [*x.connaissances, *x.recits_mediatiques, *x.preferences, *x.deja_vus]
        if x.rien_a_declarer == bool(dit):
            raise Invalide(f"{x.lecteur} : déclarez ce qui est déjà connu, ou « rien à déclarer », pas les deux.")
        for ref in x.deja_vus:
            s = op.source(ref) if ref[:1] == "S" and ref[1:].isdigit() else None
            if s is None:
                op.objet(ref)
            deja = select(Exposition.id).where(Exposition.case_id == op.ctx.case.id, Exposition.lecteur == ident, Exposition.statut == "declaree",
                                               Exposition.source_id == s.id if s is not None else Exposition.objet == ref)
            if db.scalar(deja) is None:
                db.add(Exposition(case_id=op.ctx.case.id, lecteur=ident, source_id=s.id if s is not None else None, objet=None if s is not None else ref, statut="declaree"))
        res.append({**x.model_dump(), "statut": "informe" if dit else "rien_declare"})
    db.flush()
    return Sortie({"lecteurs": res, "conservation": "à part, jamais transmis à un agent"}, titre="Organisation des lectures",
                  alertes=[f"{x['lecteur']} a déjà une explication préférée : confiez-lui plutôt la première lecture." for x in res if x["preferences"]])


# --- M04.2 -----------------------------------------------------------------------------------------

PRIORITES = {"conservation_urgente": 1, "original_decisif": 2, "ordinaire": 3}


class Lot(Entree):
    nom: str = Field(pattern=r"^[a-zA-Z0-9_-]{2,40}$", title="Nom du lot")
    sources: list[str] = Field(min_length=1, title="Pièces", json_schema_extra={"widget": "source"})
    reperes: dict[str, list[str]] = Field(default={}, title="Passages retenus par pièce", description="Vide : la pièce entière")
    priorite: Literal["conservation_urgente", "original_decisif", "ordinaire"] = Field("ordinaire", title="Priorité")
    motif: str | None = Field(None, title="Motif de la priorité", description="Exigé hors priorité ordinaire")
    limite: str = Field(min_length=3, title="Limite du lot", description="Ce qu'il ne permet pas de dire")


class Lots(Entree):
    lots: list[Lot] = Field(min_length=1, title="Lots, dans l'ordre de lecture voulu")


@operation("M04.2", Lots)
def lots(op: Op, e: Lots) -> Sortie:
    if len({x.nom for x in e.lots}) != len(e.lots):
        raise Invalide("Deux lots portent le même nom.")
    res = []
    for rang, x in enumerate(e.lots):
        if x.priorite != "ordinaire" and not x.motif:
            raise Invalide(f"Le lot {x.nom} est prioritaire : dites pourquoi.")
        if hors := set(x.reperes) - set(x.sources):
            raise Invalide(f"Le lot {x.nom} retient des passages de pièces qu'il ne contient pas.", pieces=sorted(hors))
        contenu = []
        for c in dict.fromkeys(x.sources):
            s = op.source(c)   # une pièce réservée est introuvable, pour tout le monde
            for r in x.reperes.get(c, []):
                op.citer(f"{c}@{s.transcription_rev}:{r}")
            contenu.append({"source": c, "rev": s.transcription_rev, "reperes": x.reperes.get(c)})
        res.append({"nom": x.nom, "priorite": x.priorite, "motif": x.motif, "limite": x.limite, "contenu": contenu, "empreinte": contexte.empreinte(contenu), "_rang": rang})
    voulu = [x["nom"] for x in res]
    res.sort(key=lambda x: (PRIORITES[x["priorite"]], x.pop("_rang")))
    communs = [f"{a['nom']} et {b['nom']} partagent {', '.join(sorted(k))} : les lectures ne seront pas séparées sur ces pièces."
               for i, a in enumerate(res) for b in res[i + 1:] if (k := {c["source"] for c in a["contenu"]} & {c["source"] for c in b["contenu"]})]
    change = [x["nom"] for x in res] != voulu
    return Sortie({"lots": res}, alertes=communs + (["L'ordre a été revu : la conservation urgente et les originaux décisifs passent d'abord."] if change else []))


# --- M04.3 -----------------------------------------------------------------------------------------

class Acces(Entree):
    lecteur: str = Lecteur
    lots: list[str] = Field(min_length=1, title="Lots visibles")


class Plan(Entree):
    acces: list[Acces] = Field(min_length=1, title="Ce que voit chaque lecteur")
    reserves: list[str] = Field(default=[], title="Pièces réservées", description="Codes R des pièces gardées pour tester des prédictions")
    sans_reserve: str | None = Field(None, title="Pourquoi aucune pièce n'est réservée")


@operation("M04.3", Plan)
def plan(op: Op, e: Plan) -> Sortie:
    connus, db, ctx = {x["nom"]: x for x in op.section(2)["lots"]}, op.ctx.db, op.ctx
    prealables_ = {x["lecteur"]: x for x in (op.art.sortie(1) or {}).get("lecteurs", [])}
    lecteurs = []
    if len({a.lecteur for a in e.acces}) != len(e.acces):
        raise Invalide("Un lecteur figure deux fois.")
    for a in e.acces:
        identifier(op, a.lecteur)
        if inconnus := [x for x in a.lots if x not in connus]:
            raise Invalide(f"Lot inconnu : {inconnus[0]}.")
        contenu = [c for x in a.lots for c in connus[x]["contenu"]]
        lecteurs.append({"lecteur": a.lecteur, "lots": a.lots, "pieces": sorted({c["source"] for c in contenu}), "empreinte": contexte.empreinte(contenu),
                         "informe": bool(prealables_.get(a.lecteur, {}).get("statut") == "informe"), "declaration": a.lecteur in prealables_})
    reserves = []
    for code in e.reserves:
        r = db.scalar(select(Reserve).where(Reserve.case_id == ctx.case.id, Reserve.code == code))
        if r is None:
            raise Introuvable(f"Réserve {code} introuvable.")
        t = db.scalar(select(Objet).where(Objet.case_id == ctx.case.id, Objet.code == r.test_code)) if r.test_code else None
        gele = t is not None and t.etat == "gele"
        reserves.append({"reserve": code, "etat": r.etat, "test": r.test_code, "prediction_figee": gele, "revelable": r.etat == "reservee" and gele})
    if not reserves and not e.sans_reserve:
        raise EnAttente("Réservez une pièce non encore lue, ou dites pourquoi c'est impossible.")
    motifs = ["Un seul lecteur : aucune lecture distincte n'est possible."] if len(lecteurs) < 2 else []
    if sans := [x["lecteur"] for x in lecteurs if not x["declaration"]]:
        motifs.append(f"Connaissances préalables non déclarées : {', '.join(sans)}.")
    alertes = [f"{r['reserve']} reste fermée tant que la prédiction n'est pas figée." for r in reserves if r["etat"] == "reservee" and not r["prediction_figee"]]
    alertes += [f"{r['reserve']} est déjà révélée : elle ne peut plus tester une prédiction." for r in reserves if r["etat"] == "revelee"]
    return Sortie({"lecteurs": lecteurs, "reserves": reserves, "sans_reserve": e.sans_reserve, "cloisonnement": "aucun lecteur ne voit la sortie de l'autre avant les deux dépôts"},
                  "partielle" if motifs else "realisee", " ".join(motifs), alertes)


# --- M04.4 -----------------------------------------------------------------------------------------

CONTROLES = {"citations_decisives": "Relecture des citations décisives", "conversions": "Vérification des conversions", "elements_a_decharge": "Examen des éléments à décharge", "desaccords": "Arbitrage des désaccords"}


class Controle(Entree):
    controle: Literal["citations_decisives", "conversions", "elements_a_decharge", "desaccords"] = Field(title="Contrôle")
    par: str = Field(title="Fait par", description="Identifiant d'un membre. Un rôle d'analyse ne contrôle pas à la place d'une personne")
    moment: str = Field(min_length=3, title="Quand", description="Par exemple : avant toute conclusion")


class Controles(Entree):
    controles: list[Controle] = Field(min_length=1, title="Contrôles humains")


@operation("M04.4", Controles)
def controles(op: Op, e: Controles) -> Sortie:
    lecteurs = {x["lecteur"] for x in op.section(3)["lecteurs"]}
    res, alertes = {}, []
    for c in e.controles:
        if c.par in registre():
            raise Invalide(f"{c.par} est un rôle d'analyse. Ce contrôle revient à une personne.")
        u, role = membre(op.ctx, c.par)
        if c.controle == "desaccords" and role not in ("responsable", "relecteur"):
            raise Invalide(f"{u.login} ne peut pas arbitrer : il faut un responsable ou un relecteur.")
        if u.login in lecteurs and c.controle == "desaccords":
            alertes.append(f"{u.login} est aussi lecteur : il arbitrerait sa propre lecture.")
        res[c.controle] = {"controle": c.controle, "par": u.login, "moment": c.moment}
    manque = [v for k, v in CONTROLES.items() if k not in res]
    return Sortie({"controles": list(res.values())}, "partielle" if manque else "realisee", f"Contrôles sans personne : {' ; '.join(manque)}." if manque else "", alertes)


# --- M04.5 -----------------------------------------------------------------------------------------

class Point(Entree):
    lot: str = Field(title="Lot")
    reprise: str = Field(min_length=2, title="Point de reprise", description="Dernier repère lu ou prochain geste")
    blocage: str | None = Field(None, title="Accès manquant")
    questions_independantes: list[str] = Field(default=[], title="Questions qui n'en dépendent pas")


class Reprises(Entree):
    points: list[Point] = Field(min_length=1, title="Points de reprise")


@operation("M04.5", Reprises)
def reprises(op: Op, e: Reprises) -> Sortie:
    """Ajoute l'état réel de chaque lecture lancée sur le lot : la panne de l'une n'efface pas l'autre."""
    connus = {x["nom"]: x for x in op.section(2)["lots"]}
    donnes = {p.lot: p for p in e.points}
    if inconnus := set(donnes) - set(connus):
        raise Invalide(f"Lot inconnu : {min(inconnus)}.")
    lances = list(op.ctx.db.execute(select(Tache, Execution.code).join(Execution, Execution.id == Tache.run_id)
                                    .where(Tache.case_id == op.ctx.case.id, Tache.role.in_(("R03", "R14"))).order_by(Execution.code, Tache.code)))
    res = []
    for nom, lot in connus.items():
        p, pieces = donnes.get(nom), {c["source"] for c in lot["contenu"]}
        if p and p.blocage and not p.questions_independantes:
            raise Invalide(f"Lot {nom} bloqué : nommez au moins une question qui peut avancer sans lui.")
        lectures = [{"run": r, "tache": t.code, "role": t.role, "etat": t.etat} for t, r in lances if contexte.sources_du_lot(t.lot) == pieces]
        res.append({"lot": nom, "reprise": p.reprise if p else None, "blocage": p.blocage if p else None, "questions_independantes": p.questions_independantes if p else [], "lectures": lectures})
    manque = [x["lot"] for x in res if x["reprise"] is None]
    libre = next((x for x in res if x["reprise"] and not x["blocage"]), None)
    question = next((q for x in res for q in x["questions_independantes"]), None)
    return Sortie({"points": res, "premier_lot_exploitable": libre["lot"] if libre else None, "premiere_question": question}, "partielle" if manque else "realisee",
                  f"Lots sans point de reprise : {', '.join(manque)}." if manque else "")


@vues("M04")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s := art.sortie(1):
        res.append({"type": "tableau", "titre": "Connaissances préalables, conservées à part", "colonnes": ["Lecteur", "Connaît déjà", "Récits connus", "Préférence"],
                    "lignes": [[x["lecteur"], " ; ".join(x["connaissances"]) or None, " ; ".join(x["recits_mediatiques"]) or None, " ; ".join(x["preferences"]) or None] for x in s["lecteurs"]]})
    if s := art.sortie(2):
        res.append({"type": "tableau", "titre": "Lots", "colonnes": ["Lot", "Pièces", "Priorité", "Limite", "Empreinte"],
                    "lignes": [[x["nom"], ", ".join(c["source"] for c in x["contenu"]), x["priorite"].replace("_", " "), x["limite"], x["empreinte"][:12]] for x in s["lots"]]})
    if s := art.sortie(3):
        pieces = sorted({p for x in s["lecteurs"] for p in x["pieces"]})
        res.append({"type": "matrice", "titre": "Accès par lecteur", "lignes": [x["lecteur"] for x in s["lecteurs"]], "colonnes": pieces,
                    "cellules": [[{"etat": "accessible" if p in x["pieces"] else "ferme", "texte": "Oui" if p in x["pieces"] else "Non"} for p in pieces] for x in s["lecteurs"]]})
        if s["reserves"]:
            res.append({"type": "tableau", "titre": "Pièces réservées", "colonnes": ["Réserve", "État", "Test", "Prédiction figée"],
                        "lignes": [[r["reserve"], r["etat"], {"ref": r["test"]} if r["test"] else None, "Oui" if r["prediction_figee"] else {"etat": "en_attente", "texte": "Non"}] for r in s["reserves"]]})
    if s := art.sortie(4):
        res.append({"type": "tableau", "titre": "Contrôles humains", "colonnes": ["Contrôle", "Par", "Quand"], "lignes": [[CONTROLES[c["controle"]], c["par"], c["moment"]] for c in s["controles"]]})
    if s := art.sortie(5):
        res.append({"type": "tableau", "titre": "Reprise et état des lectures", "colonnes": ["Lot", "Reprise", "Blocage", "Lectures"],
                    "lignes": [[x["lot"], x["reprise"], x["blocage"], " ; ".join(f"{y['role']} {y['etat']} ({y['run']})" for y in x["lectures"]) or "Aucune"] for x in s["points"]]})
    return res


