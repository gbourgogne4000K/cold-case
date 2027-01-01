"""Recherche dans le texte indexé des seules pièces visibles.

Une concordance plein texte est un résultat ; un rapprochement flou est une suggestion, rendue à part et nommée comme telle.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import aliased

from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.storage import depot
from backend.storage.models import Couverture, Extrait, Lien, Objet, Source, Unite

from .pieces import nombre_indexe

SEUIL_FLOU = 0.5
_MOTS = re.compile(r"\w+")


def sans_accent(t: str) -> str:
    """Même réduction que cc_sans_accent, mais longueur conservée : les positions restent valables dans le texte d'origine."""
    res = []
    for c in t:
        d = unicodedata.normalize("NFD", c)[0]
        res.append("'" if c == "’" else d.lower() if len(d.lower()) == 1 else d)
    return "".join(res)


def _motif(q: str, accents: bool, exact: bool) -> re.Pattern:
    f = (lambda t: t.replace("’", "'")) if accents else sans_accent
    mots = f(q).split() if exact else _MOTS.findall(f(q))
    if not mots:
        raise Invalide("Saisissez au moins un mot.")
    def souple(m):   # « coeur » et « cœur » se valent, comme dans l'index
        return re.sub("oe|œ", "(?:oe|œ)", re.sub("ae|æ", "(?:ae|æ)", re.escape(m)))
    corps = r"\s+".join(map(souple, mots)) if exact else "|".join(map(souple, sorted(mots, key=len, reverse=True)))
    return re.compile(rf"(?<!\w)(?:{corps})(?!\w)", re.IGNORECASE)


def _concordances(t: str, motif: re.Pattern, accents: bool) -> list[tuple[int, int]]:
    return [m.span() for m in motif.finditer(t.replace("’", "'") if accents else sans_accent(t))]


def _condition(q: str, accents: bool, exact: bool):
    """Filtre SQL. L'index plein texte présélectionne ; les mots accentués ou l'expression sont ensuite vérifiés sur le texte."""
    requete = func.cc_sans_accent(q)
    c = [Unite.tsv.bool_op("@@")((func.phraseto_tsquery if exact else func.plainto_tsquery)("simple", requete))]
    f = (lambda t: t.lower().replace("’", "'")) if accents else None
    colonne = func.lower(func.replace(Unite.texte, "’", "'")) if accents else func.cc_sans_accent(Unite.texte)
    if exact or accents:
        reduit = f(q) if f else sans_accent(q).replace("œ", "oe").replace("æ", "ae")
        morceaux = [r"[\s\u00a0\u202f]+".join(map(re.escape, reduit.split()))] if exact else [re.escape(m) for m in _MOTS.findall(reduit)]
        c += [colonne.bool_op("~")(rf"(^|[^[:alnum:]_]){m}($|[^[:alnum:]_])") for m in morceaux]
    return and_(*c)


def _unites_citees(ids):
    """Unités que citent les objets donnés, à leur révision courante."""
    a, b = aliased(Unite), aliased(Unite)
    extraits = select(Lien.cible_extrait).join(Objet, (Objet.id == Lien.objet_id) & (Objet.rev == Lien.objet_rev)).where(Objet.id.in_(ids), Lien.cible_extrait.is_not(None))
    return (select(Unite.id).join(Extrait, (Extrait.source_id == Unite.source_id) & (Extrait.transcription_rev == Unite.transcription_rev))
            .join(a, a.id == Extrait.unite_debut).join(b, b.id == Extrait.unite_fin)
            .where(Extrait.id.in_(extraits), Unite.type == a.type, Unite.numero.between(a.numero, b.numero)))


def _filtres(ctx: Ctx, personne: str | None, phase: int | None, statuts: list[str]) -> list:
    """Filtres tirés du travail déjà fait : mentions d'une personne, passages employés par une phase de méthode, état de lecture ou d'usage."""
    res = []
    if not (personne or phase or statuts):
        return res
    vues = [v for v in depot.lister(ctx) if v.objet.categorie != "J"]
    if personne:
        vise, noms, ids, entretiens = _reduit(personne), {_reduit(personne)}, [], set()
        for v in vues:
            d = v.donnees
            if v.objet.categorie == "ENT" and d.get("type", "personne") == "personne":
                siens = {_reduit(x) for x in (v.code, d.get("libelle") or d.get("nom") or "", *(d.get("autres_noms") or []), *(m.get("graphie", "") for m in d.get("mentions") or [])) if x}
                if vise in siens:
                    noms |= siens
                    ids.append(v.objet.id)
        for v in vues:
            if v.objet.categorie == "A" and _reduit(v.donnees["locuteur"] or "") in noms:
                ids.append(v.objet.id)
            elif v.objet.categorie == "ENTR" and _reduit(str(v.donnees.get("personne") or "")) in noms:
                entretiens.add(v.donnees.get("source"))
        res.append(or_(Unite.id.in_(_unites_citees(ids)), Source.code.in_(entretiens)))
    if phase:
        res.append(Unite.id.in_(_unites_citees([v.objet.id for v in vues if re.fullmatch(r"M\d\d", v.objet.module or "") and (int(v.objet.module[1:]) - 1) // 4 + 1 == phase])))
    par = []
    for s in statuts:
        if s in ("cite", "non_cite"):
            c = Unite.id.in_(_unites_citees([v.objet.id for v in vues]))
        elif s in ("examine", "non_examine", "verifie"):
            c = exists().where(Couverture.source_id == Unite.source_id, Couverture.unite == Unite.type, Couverture.etat == s.removeprefix("non_"), Unite.numero.between(Couverture.debut, Couverture.fin))
        else:
            c = Source.etat == s
        par.append(~c if s.startswith("non_") else c)
    return [*res, or_(*par)] if par else res


def _reduit(t: str) -> str:
    return " ".join(sans_accent(t).split())


def _extrait(t: str, places: list[tuple[int, int]], marge: int = 160) -> dict:
    """Fenêtre de texte autour de la première concordance, positions des concordances rapportées à cette fenêtre."""
    a, b = places[0] if places else (0, 0)
    d, f = max(0, a - marge), min(len(t), b + marge)
    while d > 0 and not t[d - 1].isspace():
        d -= 1
    while f < len(t) and not t[f].isspace():
        f += 1
    return {"texte": t[d:f], "coupe_avant": d > 0, "coupe_apres": f < len(t), "concordances": [[x - d, y - d] for x, y in places if d <= x and y <= f][:50]}


def chercher(ctx: Ctx, q: str, *, exact: bool = False, accents: bool = False, flou: bool = False, variantes: list[str] = (), sources: list[str] = (),
             types: list[str] = (), supports: list[str] = (), droits: list[str] = (), producteur: str | None = None, date: str | None = None,
             depuis: int = 0, limite: int = 50, voisins: int = 1,
             personne: str | None = None, phase: int | None = None, statuts: list[str] = ()) -> dict:
    formes = [x.strip() for x in (q, *variantes) if x.strip()]
    if not formes or not any(_MOTS.search(x) for x in formes):
        raise Invalide("Saisissez au moins un mot.")
    if any(len(x) > 300 for x in formes) or len(formes) > 20:
        raise Invalide("Recherche trop longue.")
    visibles = depot.sources_visibles(ctx)
    for code in sources:
        depot.source(ctx, code)   # même réponse pour une pièce inconnue et une pièce cachée
    qs = select(Source).where(Source.id.in_(visibles))
    if sources:
        qs = qs.where(Source.code.in_(sources))
    if supports:
        qs = qs.where(Source.support.in_(supports))
    if droits:
        qs = qs.where(Source.droit.in_(droits))
    if producteur:
        qs = qs.where(func.cc_sans_accent(func.coalesce(Source.producteur, "")).contains(sans_accent(producteur), autoescape=True))
    if date:
        qs = qs.where(func.coalesce(Source.date_document, "").startswith(date, autoescape=True))
    retenues = {s.id: s for s in ctx.db.scalars(qs)}
    conditions = [*([Unite.type.in_(types)] if types else []), *_filtres(ctx, personne, phase, statuts)]
    courant = and_(Unite.source_id == Source.id, Unite.transcription_rev == Source.transcription_rev)
    base = select(Unite).join(Source, courant).where(Source.id.in_(list(retenues)), *conditions)
    formes_ok = [x for x in formes if _MOTS.search(x)]
    cond = or_(*(_condition(x, accents, exact) for x in formes_ok))
    total = ctx.db.scalar(select(func.count()).select_from(base.where(cond).subquery())) or 0
    par_source = {retenues[i].code: n for i, n in ctx.db.execute(
        select(Unite.source_id, func.count()).join(Source, courant).where(Source.id.in_(list(retenues)), cond, *conditions)
        .group_by(Unite.source_id))}
    us = list(ctx.db.scalars(base.where(cond).order_by(Source.code, Unite.type, Unite.numero).offset(depuis).limit(limite)))
    motifs = [_motif(x, accents, exact) for x in formes_ok]
    resultats = []
    for u in us:
        places = sorted({p for m in motifs for p in _concordances(u.texte, m, accents)})
        resultats.append({**_localiser(retenues[u.source_id], u), "statut": "concordance", **_extrait(u.texte, places), "voisins": _voisins(ctx, u, voisins)})
    suggestions = _suggerer(ctx, formes_ok[0], base.where(~cond), retenues) if flou or total == 0 else []
    # Le texte est montré, parfois en entier : c'est une lecture de la pièce, que le gel d'une prédiction doit connaître.
    lues = {r["source"] for r in [*resultats, *suggestions]}
    for s in retenues.values():
        if s.code in lues:
            depot.constater_ouverture(ctx, s.id)
    indexees, non_lues = nombre_indexe(ctx, list(retenues)) if retenues else (0, 0)
    filtre = bool(sources or supports or droits or producteur or date or types or personne or phase or statuts)
    return {"q": q, "mode": "expression exacte" if exact else "tous les mots", "accents": accents, "total": total, "depuis": depuis,
            "suite": depuis + limite if depuis + limite < total else None, "par_source": par_source, "resultats": resultats, "suggestions": suggestions,
            "perimetre": {"pieces": len(retenues), "unites_indexees": indexees, "unites_non_lues": non_lues, "filtre": filtre,
                          "phrase": _phrase(len(retenues), indexees, non_lues, filtre, total)}}


def _phrase(pieces: int, indexees: int, non_lues: int, filtre: bool, total: int) -> str:
    t = f"Recherche dans {indexees} unité(s) indexée(s) de {pieces} pièce(s) accessible(s)" + (", après filtres." if filtre else ".")
    if non_lues:
        t += f" {non_lues} unité(s) n'ont pas encore de texte et ne sont pas couvertes."
    if total == 0:
        t += " Aucune concordance dans ce périmètre : cela ne dit rien des documents absents, non lus ou non accessibles."
    return t


def _localiser(s: Source, u: Unite) -> dict:
    return {"ref": f"{s.code}@{u.transcription_rev}:{u.repere}", "source": s.code, "titre": s.titre, "support": s.support, "droit": s.droit, "type": u.type,
            "numero": u.numero, "repere": u.repere, "imprimee": u.geometrie.get("imprimee"), "moteur": u.moteur, "confiance": u.confiance,
            "a_revoir": bool(u.geometrie.get("revue_visuelle"))}


def _voisins(ctx: Ctx, u: Unite, n: int) -> list[dict]:
    if not n:
        return []
    vs = ctx.db.scalars(select(Unite).where(Unite.source_id == u.source_id, Unite.transcription_rev == u.transcription_rev, Unite.type == u.type,
                                            Unite.numero.between(u.numero - n, u.numero + n), Unite.id != u.id).order_by(Unite.numero))
    return [{"repere": v.repere, "numero": v.numero, "debut": v.texte[:200]} for v in vs]


def _suggerer(ctx: Ctx, q: str, base, retenues: dict, limite: int = 10) -> list[dict]:
    """Rapprochement par trigrammes (pg_trgm). Le mot voisin réellement trouvé est montré, pour que le lecteur juge."""
    proximite = func.word_similarity(func.cc_sans_accent(q), func.cc_sans_accent(Unite.texte))
    lignes = ctx.db.execute(base.add_columns(proximite.label("p")).where(Unite.texte != "", proximite >= SEUIL_FLOU)
                            .order_by(proximite.desc(), Source.code, Unite.numero).limit(limite)).all()
    res = []
    for u, p in lignes:
        vise, reduit = [m.lower() for m in _MOTS.findall(sans_accent(q))], sans_accent(u.texte)
        places = []
        for v in vise:
            mots = {m.group(): m.span() for m in _MOTS.finditer(reduit)}
            proche = difflib.get_close_matches(v, mots, 1, 0.5)
            if proche:
                places.append(mots[proche[0]])
        res.append({**_localiser(retenues[u.source_id], u), "statut": "suggestion", "termes_proches": [u.texte[a:b] for a, b in places],
                    **_extrait(u.texte, sorted(places))})
    return res
