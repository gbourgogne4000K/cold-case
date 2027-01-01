"""Gel d'une prédiction : décision humaine, version non modifiable, rattachement à la pièce réservée, résultat consigné ensuite."""
from __future__ import annotations

import re
import unicodedata

from sqlalchemy import false, select

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.storage import depot
from backend.storage.models import Exposition, Objet, Reserve, Revision, Source

IMPORTE = "gel repris d'une archive, antériorité non vérifiable ici"
VU = ("constatee", "declaree", "informee")


def _plat(t: str | None) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFD", (t or "").casefold()) if not unicodedata.combining(c)).replace("’", "'").split())


def _nomme(texte: str, nom: str | None) -> bool:
    """Le support reprend un titre ou une cote en entier. Un nom trop court désignerait n'importe quoi."""
    n = _plat(nom)
    return len(n) >= 8 and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", texte) is not None


def motif_retrospectif(ctx: Ctx, d: dict) -> str | None:
    """Ce qui empêche de tenir la prédiction pour antérieure au résultat, ou None. Ne nomme jamais une pièce non visible."""
    vise = _plat(d.get("support_vise"))
    codes = set(re.findall(r"\b[SR]\d+\b", d.get("support_vise") or "")) | ({d["reserve"]} if d.get("reserve") else set())
    reserves = {r.source_id: r for r in ctx.db.scalars(select(Reserve).where(Reserve.case_id == ctx.case.id))}
    vus = set(ctx.db.scalars(select(Exposition.source_id).where(Exposition.case_id == ctx.case.id, Exposition.lecteur == str(ctx.user.id) if ctx.user else false(),
                                                                Exposition.statut.in_(VU), Exposition.source_id.is_not(None))))
    visibles = depot.sources_visibles(ctx)
    pieces = list(ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)))
    lisibles = {s.contenu_id: s for s in pieces if s.id in visibles and s.contenu_id}
    for s in pieces:
        r = reserves.get(s.id)
        if r is not None and r.code in codes:
            if r.etat == "revelee":
                return f"{r.code} est déjà révélée."
            if s.id in vus:
                return f"Vous avez déjà eu {r.code} entre les mains."
            if s.contenu_id in lisibles:
                return f"Le contenu de {r.code} se lit déjà dans une autre pièce du dossier."
        elif s.id in visibles and (s.code in codes or _nomme(vise, s.titre) or _nomme(vise, s.cote)):
            return f"Le support visé, {s.code}, est déjà lisible dans le dossier."
        elif s.id not in visibles and s.id in vus and s.code in codes:
            return f"Vous avez déjà ouvert {s.code}."
    # La même question, reposée après la révélation de la pièce qui devait y répondre.
    revelees = {r.test_code: r.code for r in reserves.values() if r.etat == "revelee" and r.test_code}
    for code, passe in ctx.db.execute(select(Objet.code, Revision.donnees).join(Revision, (Revision.objet_id == Objet.id) & (Revision.rev == Objet.rev))
                                      .where(Objet.case_id == ctx.case.id, Objet.code.in_(revelees))):
        if _plat(passe["question"]) == _plat(d["question"]) or (vise and _plat(passe.get("support_vise")) == vise):
            return f"{code} posait déjà cette question, et {revelees[code]} est révélée depuis."
    for v in depot.lister(ctx, "T", etat="realise"):
        if _plat(v.donnees["question"]) == _plat(d["question"]) or (vise and _plat(v.donnees.get("support_vise")) == vise):
            return f"{v.code} posait déjà cette question, et son résultat est connu."
    return None


def geler(ctx: Ctx, code: str, rev_base: int | None = None) -> dict:
    ctx.exiger(droits.DECIDER)
    v = depot.objet(ctx, code)
    if v.objet.categorie != "T":
        raise Invalide(f"{code} n'est pas un test.")
    if v.objet.etat == "gele":
        raise Conflit(f"{code} est déjà gelé (révision {v.objet.rev}).", ref=code)
    d = dict(v.donnees)
    r = None
    if d.get("reserve"):
        r = ctx.db.scalar(select(Reserve).where(Reserve.case_id == ctx.case.id, Reserve.code == d["reserve"]))
        if r is None:
            raise Introuvable(f"Réserve {d['reserve']} introuvable.")
    motif = depot.passe_prediction(ctx, v.objet)[1] or motif_retrospectif(ctx, d)
    if motif:
        d["qualification"] = "retrospective"
    n = depot.reviser(ctx, code, d, rev_base=rev_base, etat="gele", motif="gel de la prédiction", propager_impacts=False)
    if r is not None and r.etat == "reservee":
        r.test_code = code
    depot.evenement(ctx, "gel", {"test": code, "rev": n.objet.rev})
    return {"code": code, "rev": n.objet.rev, "etat": "gele", "qualification": d.get("qualification"), "motif_qualification": motif, "reserve": d.get("reserve")}


def consigner_resultat(ctx: Ctx, code: str, issue: str, retour: str, rev_base: int | None = None) -> dict:
    """Seule sortie de l'état gelé. Ce qui avait été prévu n'est pas touché : seul le retour s'ajoute."""
    ctx.exiger(droits.DECIDER)
    v = depot.objet(ctx, code)
    if v.objet.categorie != "T" or v.objet.etat != "gele":
        raise Conflit(f"{code} n'est pas une prédiction gelée.", ref=code)
    importe = v.revision.origine == "import" or v.revision.auteur_id is None   # une archive garde « ia », jamais le compte
    n = depot.reviser(ctx, code, {**v.donnees, "retour": retour}, rev_base=rev_base, etat="inexploitable" if issue == "inexploitable" else "realise",
                      motif=f"résultat {issue}{' (' + IMPORTE + ')' if importe else ''} : {retour}"[:300], sortir_du_gel=True)
    return {"reserve": f"{code} : {IMPORTE}." if importe else None, "code": code, "rev": n.objet.rev, "etat": n.objet.etat, "issue": issue, "qualification": n.donnees["qualification"]}
