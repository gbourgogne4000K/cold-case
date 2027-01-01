"""M39 • Fixer les prédictions avant de vérifier : trois issues écrites, gel humain, révélation séparée."""
from __future__ import annotations

from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.agents.roles import registre
from backend.domain import droits, tests_geles
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.models import CaseMember, Exposition, Reserve, User


class Attente(Entree):
    hypothese: str = Field(title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    attendu: str = Field(min_length=3, title="Ce qu'on s'attend à trouver")


class Choisir(Entree):
    question: str = Field(min_length=5, title="Question résoluble")
    attentes: list[Attente] = Field(min_length=2, max_length=2, title="Deux hypothèses à conditions communes")
    conditions_communes: str = Field(min_length=3, title="Conditions communes")


@operation("M39.1", Choisir)
def choisir(op: Op, e: Choisir) -> Sortie:
    hs = [op.objet(a.hypothese, "H") for a in e.attentes]
    if hs[0].code == hs[1].code:
        raise Invalide("Il faut deux hypothèses différentes.")
    if e.attentes[0].attendu.casefold() == e.attentes[1].attendu.casefold():
        raise Invalide("Les deux hypothèses prévoient la même observation : ce test ne les distingue pas.")
    return Sortie(e.model_dump(), titre=e.question[:200])


class Lecture(Entree):
    support: str = Field(min_length=3, title="Support visé")
    zone: str = Field(min_length=1, title="Zone ou passage")
    periode: str = Field(min_length=1, title="Période")
    critere: str = Field(min_length=5, title="Critère de lecture", description="Avec sa valeur seuil et son unité")
    facteurs_inutilisables: list[str] = Field(min_length=1, title="Ce qui rendrait le document inutilisable")
    reserve: str | None = Field(None, title="Pièce réservée visée", description="Code R, par exemple R01")


@operation("M39.2", Lecture)
def lecture(op: Op, e: Lecture) -> Sortie:
    op.section(1)
    if e.reserve and op.ctx.db.scalar(select(Reserve.id).where(Reserve.case_id == op.ctx.case.id, Reserve.code == e.reserve)) is None:
        raise Invalide(f"Réserve {e.reserve} inconnue.")
    return Sortie(e.model_dump())


class Issues(Entree):
    si_favorable: str = Field(min_length=5, title="Décision si le résultat est favorable")
    si_defavorable: str = Field(min_length=5, title="Décision si le résultat est défavorable")
    si_inexploitable: str = Field(min_length=5, title="Décision si le document est inexploitable")
    cas_mixte: str | None = Field(None, title="Cas mixte")


@operation("M39.3", Issues)
def issues(op: Op, e: Issues) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    txt = [e.si_favorable, e.si_defavorable, e.si_inexploitable]
    if len({t.casefold() for t in txt}) < 3:
        raise Invalide("Les trois issues doivent conduire à des décisions distinctes.")
    d = {"hypotheses": [a["hypothese"] for a in s1["attentes"]], "question": s1["question"], "critere_lecture": s2["critere"],
         "support_vise": f"{s2['support']}, {s2['zone']}, {s2['periode']}", "reserve": s2["reserve"], **e.model_dump()}
    deja = op.art.sortie(3)
    if deja:
        v = op.objet(deja["test"])
        d = {**v.donnees, **d}
        if v.objet.etat in depot.RESULTATS:
            raise Invalide(f"{v.code} a déjà reçu son résultat. Ce qui avait été prévu ne se réécrit pas : ouvrez une nouvelle prédiction.", ref=v.code)
        gele = v.objet.etat == "gele"
        if gele and depot.contenu_prevu(d) == depot.contenu_prevu(v.donnees):
            # Un simple recalcul ne touche pas à la version gelée.
            return Sortie({**e.model_dump(), "test": v.code, "rev": v.objet.rev, "qualification": v.donnees["qualification"]})
        if gele:
            # Le gel n'empêche pas de réfléchir : il empêche de réécrire ce qui avait été prévu.
            d["qualification"] = "retrospective"
        n = op.reviser(deja["test"], d, deps=d["hypotheses"], motif="issues modifiées après gel" if gele else "issues modifiées")
        return Sortie({**e.model_dump(), "test": n.code, "rev": n.objet.rev, "qualification": n.donnees["qualification"]},
                      alertes=["Modification postérieure au gel : elle est rétrospective. La version gelée reste lisible."] if gele else [])
    n = op.creer("T", d, titre=s1["question"][:200], etat="brouillon", deps=d["hypotheses"])
    return Sortie({**e.model_dump(), "test": n.code, "rev": 1, "qualification": "prospective"})


class Geler(Entree):
    resultat_deja_connu: bool = Field(title="J'ai déjà connaissance du résultat ou de la pièce")
    lecteurs_exposes: list[str] = Field(default=[], title="Autres lecteurs déjà exposés", description="Identifiants de compte ou rôles d'agent")


@operation("M39.4", Geler, permission=droits.DECIDER, rejouable=False)
def geler(op: Op, e: Geler) -> Sortie:
    s3, s2 = op.section(3), op.section(2)
    db, ctx = op.ctx.db, op.ctx
    r = db.scalar(select(Reserve).where(Reserve.case_id == ctx.case.id, Reserve.code == s2["reserve"])) if s2["reserve"] else None
    if r is not None:
        for lecteur in ([str(ctx.user.id)] if e.resultat_deja_connu else []) + e.lecteurs_exposes:
            db.add(Exposition(case_id=ctx.case.id, lecteur=lecteur, source_id=r.source_id, statut="declaree"))
        db.flush()
    elif e.resultat_deja_connu:
        v = op.objet(s3["test"])
        op.reviser(v.code, {**v.donnees, "qualification": "retrospective"}, motif="résultat déjà connu")
    g = tests_geles.geler(ctx, s3["test"])
    op.dependre(s3["test"])
    motif = g["motif_qualification"] or ("Résultat déjà connu, selon votre déclaration." if g["qualification"] == "retrospective" else None)
    exposes = [x.lecteur for x in db.scalars(select(Exposition).where(Exposition.case_id == ctx.case.id, Exposition.source_id == r.source_id,
                                                                     Exposition.statut.in_(("constatee", "declaree", "informee"))))] if r else []
    return Sortie({"test": g["code"], "rev_gelee": g["rev"], "qualification": g["qualification"], "motif_qualification": motif, "reserve": s2["reserve"],
                   "nombre_de_lecteurs_exposes": len(set(exposes)) + len(e.lecteurs_exposes) * (r is None)},
                  alertes=[f"Raisonnement rétrospectif : {motif} Cherchez un contrôle indépendant."] if g["qualification"] == "retrospective" else [])


class Rivale(Entree):
    lecteur: str = Field(min_length=2, title="Autre lecteur", description="Compte ou rôle d'agent ayant fait cette prévision")
    prevision_rivale: str = Field(min_length=5, title="Ce que produirait l'explication concurrente")
    difference: Literal["distincte", "confondue"] = Field(title="Comparée à la première prévision")


@operation("M39.5", Rivale, rejouable=False)
def rivale(op: Op, e: Rivale) -> Sortie:
    s1 = op.section(1)
    nom = e.lecteur.strip().casefold()
    if op.ctx.user and nom in (op.ctx.user.login.casefold(), op.ctx.user.nom.casefold()):
        raise EnAttente("La prévision rivale doit venir d'un autre lecteur que vous.")
    meme = e.prevision_rivale.casefold() in {a["attendu"].casefold() for a in s1["attentes"][:1]}
    confondue = e.difference == "confondue" or meme
    membres = {x.casefold() for u in op.ctx.db.scalars(select(User).join(CaseMember, CaseMember.user_id == User.id).where(CaseMember.case_id == op.ctx.case.id)) for x in (u.login, u.nom)}
    reconnu = "membre" if nom in membres else "role" if e.lecteur.strip().upper() in registre() else None
    return Sortie({**e.model_dump(), "lecteur_reconnu": reconnu, "difference": "confondue" if confondue else "distincte"}, "partielle" if confondue else "realisee",
                  "Les prédictions se confondent : changez de test ou précisez la question." if confondue else "",
                  alertes=[] if reconnu else [f"« {e.lecteur} » n'est ni un membre du dossier, ni un rôle d'agent : que cette prévision vienne d'un autre lecteur est déclaré, pas vérifié."])


@vues("M39")
def _vues(art: Artefact) -> list[dict]:
    res, s1, s2, s3, s4 = [], *(art.sortie(k) for k in (1, 2, 3, 4))
    if s1:
        res.append({"type": "tableau", "titre": "Prévisions à conditions communes", "colonnes": ["Hypothèse", "Attendu"],
                    "lignes": [[{"ref": a["hypothese"]}, a["attendu"]] for a in s1["attentes"]]})
    if s2:
        res.append({"type": "texte", "titre": "Critère de lecture", "paragraphes": [f"{s2['support']}, {s2['zone']}, {s2['periode']}", s2["critere"],
                                                                                   "Inutilisable si : " + " ; ".join(s2["facteurs_inutilisables"])]})
    if s3:
        res.append({"type": "tableau", "titre": "Issues écrites d'avance", "colonnes": ["Issue", "Décision"],
                    "lignes": [["Favorable", s3["si_favorable"]], ["Défavorable", s3["si_defavorable"]], ["Inexploitable", s3["si_inexploitable"]]]
                    + ([["Mixte", s3["cas_mixte"]]] if s3["cas_mixte"] else [])})
    if s4:
        res.append({"type": "liste", "titre": "Gel", "elements": [{"ref": s4["test"]}, f"Révision gelée : {s4['rev_gelee']}", f"Qualification : {s4['qualification']}"]})
    return res


