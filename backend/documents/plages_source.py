"""Couverture d'une pièce : attendu, reçu, indexé, examiné, vérifié, par unité, sans double compte."""
from __future__ import annotations

from sqlalchemy import select

from backend.analysis import plages
from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.storage import depot
from backend.storage.models import Couverture, Source, Unite

ETATS = ("attendu", "recu", "indexe", "examine", "verifie")


def groupes(nums) -> list[tuple[int, int]]:
    return plages.union([(n, n) for n in nums])


def _unites(ctx: Ctx, s: Source) -> dict[str, dict[int, Unite]]:
    res: dict[str, dict[int, Unite]] = {}
    for u in ctx.db.execute(select(Unite.type, Unite.numero, Unite.repere, Unite.illisible, Unite.moteur, Unite.geometrie["ocr"].astext.label("ocr"),
                                   Unite.geometrie["transcription"].astext.label("transcription"),
                                   Unite.geometrie["revue_visuelle"].astext.label("revue"), Unite.geometrie["blanche"].astext.label("blanche"))
                            .where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev)):
        res.setdefault(u.type, {})[u.numero] = u
    return res


def non_lue(u) -> bool:
    return bool(u.illisible or u.ocr == "en_attente" or u.transcription == "a_faire")


def bilan(ctx: Ctx, s: Source) -> list[dict]:
    """Un bilan par type d'unité. Le pourcentage n'existe que si un total attendu a été déclaré."""
    declarees: dict[str, dict[str, list]] = {}
    for c in ctx.db.scalars(select(Couverture).where(Couverture.source_id == s.id).order_by(Couverture.cree_le, Couverture.id)):
        declarees.setdefault(c.unite, {}).setdefault(c.etat, []).append(c)
    unites, res = _unites(ctx, s), []
    for type_ in sorted(set(unites) | set(declarees)):
        us, dec = unites.get(type_, {}), declarees.get(type_, {})
        p = {e: plages.union([(int(c.debut), int(c.fin)) for c in dec.get(e, [])]) for e in ETATS}
        p["recu"] = groupes(us)
        p["indexe"] = groupes(n for n, u in us.items() if not non_lue(u))
        illisibles = groupes(n for n, u in us.items() if non_lue(u))
        # Une unité illisible ne compte comme examinée que par un contrôle dédié et documenté.
        documentes = plages.union([(int(c.debut), int(c.fin)) for e in ("examine", "verifie") for c in dec.get(e, []) if c.note.strip()
                                   and not plages.difference([(int(c.debut), int(c.fin))], illisibles)])
        lus = plages.intersection(plages.difference(plages.union(p["examine"]), illisibles), p["recu"])
        attendu = plages.compter(p["attendu"]) if p["attendu"] else None
        reference = p["attendu"] or p["recu"]
        restent = plages.difference(plages.difference(reference, lus), documentes)
        incoherences = []
        for petit, grand in (("recu", "attendu"), ("indexe", "recu"), ("examine", "recu"), ("verifie", "examine")):
            if grand == "attendu" and not p["attendu"]:
                continue
            if hors := plages.difference(p[petit], p[grand]):
                incoherences.append({"etat": petit, "hors_de": grand, "plages": hors})
        manquants = plages.difference(p["attendu"], p["recu"])
        res.append({
            "unite": type_, "total_fichier": (s.meta.get("attendu") or {}).get(type_, len(us)), "attendu": attendu, "plages": p,
            "comptes": {e: plages.compter(p[e]) for e in ETATS if e != "attendu"}, "examine_lisible": plages.compter(lus),
            "illisibles": illisibles, "illisibles_controles": plages.intersection(documentes, illisibles), "manquants": manquants,
            "restants": restent, "compte_restants": plages.compter(restent), "relues": plages.chevauchements([(int(c.debut), int(c.fin)) for c in dec.get("examine", [])]),
            "a_revoir_a_l_oeil": groupes(n for n, u in us.items() if u.revue not in (None, "[]")),
            "pourcentage_examine": _pourcent(plages.compter(plages.intersection(lus, p["attendu"])), attendu),
            "reprise": _reprise(us, restent), "incoherences": incoherences,
            "controles": [{"etat": c.etat, "debut": int(c.debut), "fin": int(c.fin), "operateur": c.operateur, "note": c.note, "le": c.cree_le.isoformat()}
                          for e in ("attendu", "examine", "verifie") for c in dec.get(e, [])]})
    return res


def _pourcent(n: int, total: int | None) -> str | None:
    """Arrondi vers le bas au centième : 99,999 % ne s'affiche jamais 100."""
    if not total:
        return None
    c = 10000 * n // total
    return f"{c // 100}.{c % 100:02d}".rstrip("0").rstrip(".") if c % 100 else str(c // 100)


def _reprise(us: dict, restent: list) -> dict | None:
    if not restent:
        return None
    a, b = restent[0]
    return {"debut": a, "fin": b, "repere": us[a].repere if a in us else None}


def declarer(ctx: Ctx, source: str, unite: str, etat: str, debut: int, fin: int, note: str = "") -> dict:
    """Un humain déclare ce qu'il a examiné ou vérifié, ou le volume qu'un bordereau annonce."""
    ctx.exiger(droits.ECRIRE)
    depot.verrouiller(ctx.db, ctx.case)
    s, note = depot.source(ctx, source), note.strip()
    if etat not in ("attendu", "examine", "verifie"):
        raise Invalide("Seuls « attendu », « examine » et « verifie » se déclarent. Reçu et indexé sont constatés.")
    if fin < debut or debut < 1:
        raise Invalide("Plage renversée ou hors du support.", debut=debut, fin=fin)
    exclues: list = []
    if etat == "attendu":
        if not note:
            raise Invalide("Le volume attendu exige sa provenance : bordereau, sommaire, cote.")
        retenues = [(debut, fin)]
    else:
        us = _unites(ctx, s).get(unite)
        if not us:
            raise Invalide(f"{s.code} n'a pas d'unité de type « {unite} ».")
        presentes = plages.intersection([(debut, fin)], groupes(us))
        if not presentes or debut < min(us) or fin > max(us):
            raise Invalide(f"Plage hors du support : les unités vont de {min(us)} à {max(us)}.")
        non_lues = plages.intersection(presentes, groupes(n for n, u in us.items() if non_lue(u)))
        if non_lues and not plages.difference(presentes, non_lues):
            if not note:
                raise Invalide("Zone illisible ou pas encore lue : indiquez comment elle a été contrôlée.", illisibles=non_lues)
            retenues = presentes
        else:
            # Une plage large ne valide pas au passage les unités illisibles qu'elle traverse.
            retenues, exclues = plages.difference(presentes, non_lues), non_lues
        if etat == "verifie":
            a_revoir = plages.intersection(retenues, groupes(n for n, u in us.items() if u.revue not in (None, "[]")))
            if a_revoir:
                raise Invalide("Des heures, négations ou quantités lues avec une faible confiance attendent une revue sur l'image.", a_revoir=a_revoir)
    deja = plages.union([(int(c.debut), int(c.fin)) for c in ctx.db.scalars(select(Couverture).where(
        Couverture.source_id == s.id, Couverture.unite == unite, Couverture.etat == etat))])
    for a, b in retenues:
        ctx.db.add(Couverture(case_id=ctx.case.id, source_id=s.id, unite=unite, etat=etat, debut=a, fin=b, note=note,
                              operateur=ctx.user.nom if ctx.user else ctx.origine))
    ctx.db.flush()
    depot.avancer_revision(ctx)
    depot.evenement(ctx, "couverture", {"source": s.code, "etat": etat})
    return {"source": s.code, "unite": unite, "etat": etat, "retenues": retenues, "exclues": exclues,
            "nouvelles": plages.compter(plages.difference(retenues, deja)),
            "bilan": next(b for b in bilan(ctx, s) if b["unite"] == unite)}
