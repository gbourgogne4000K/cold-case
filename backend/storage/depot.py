"""Objets citables versionnés, citations, dépendances, impacts et journal.

Règles tenues ici et nulle part ailleurs :
- toute écriture prend le verrou du dossier, crée une révision immuable et une décision J dans la même transaction ;
- une citation est résolue par le serveur ; son texte ne vient jamais du client ;
- ce qui dépend d'une source invisible pour l'utilisateur est invisible aussi.
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Integer, func, select, text
from sqlalchemy.orm import Session

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import CitationInvalide, Conflit, Introuvable, Invalide
from backend.domain.objets import valider

from .models import (
    Audit,
    Case,
    Evenement,
    Extrait,
    Lien,
    Objet,
    OperationMethode,
    Reserve,
    Revision,
    Source,
    Unite,
)

LARGEUR = {"S": 3, "A": 3, "E": 3, "G": 2, "D": 2, "H": 2, "T": 2, "J": 2, "P": 3, "CALC": 3, "EX": 3, "R": 2}


# --- Verrou, codes, journal ------------------------------------------------------------------------

def verrouiller(db: Session, case: Case) -> None:
    """Sérialise les écritures d'un dossier jusqu'à la fin de la transaction."""
    db.execute(text("select pg_advisory_xact_lock(hashtextextended(:c, 0))"), {"c": str(case.id)})
    db.refresh(case)


def prochain_code(db: Session, case_id, prefixe: str, modele, colonne, *filtres) -> str:
    motif = f"^{re.escape(prefixe)}([0-9]+)$"
    n = db.scalar(select(func.max(func.cast(func.substring(colonne, motif), Integer)))
                  .where(modele.case_id == case_id, *filtres)) or 0
    return f"{prefixe}{n + 1:0{LARGEUR.get(prefixe, 2)}d}"


def evenement(ctx: Ctx, type_: str, donnees: dict | None = None, run_id=None) -> None:
    ctx.db.add(Evenement(case_id=ctx.case.id, type=type_, donnees=donnees or {}, run_id=run_id))


def auditer(db: Session, action: str, *, user=None, case=None, objet=None, resultat="ok", politique=None, correlation=None):
    """Jamais de contenu de pièce ici : des codes et des états."""
    db.add(Audit(user_id=user.id if user else None, case_id=case.id if case else None, action=action, objet=objet,
                 resultat=resultat, politique=politique, correlation=correlation))


def avancer_revision(ctx: Ctx) -> int:
    ctx.case.revision += 1
    ctx.db.flush()
    return ctx.case.revision


# --- Visibilité ------------------------------------------------------------------------------------

def sources_visibles(ctx: Ctx) -> frozenset[uuid.UUID]:
    """Hors réserve, hors retrait, hors restriction nominative, et dans le lot de la tâche s'il y en a un."""
    if ctx._visibles is None:
        reservees = set(ctx.db.scalars(select(Reserve.source_id).where(Reserve.case_id == ctx.case.id, Reserve.etat == "reservee")))
        res = set()
        for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id)):
            if s.id in reservees or s.etat in ("reserve", "retire", "quarantaine"):
                continue
            if s.restreinte_a is not None and (ctx.user is None or str(ctx.user.id) not in s.restreinte_a):
                continue
            if ctx.lot is not None and s.code not in ctx.lot:
                continue
            res.add(s.id)
        ctx._visibles = frozenset(res)
    return ctx._visibles


def objets_masques(ctx: Ctx) -> set[uuid.UUID]:
    """Objets dont la révision courante dépend, directement ou non, d'une source non visible."""
    vis = list(sources_visibles(ctx))
    lignes = ctx.db.execute(text("""
        with recursive courant as (
          select l.objet_id, l.cible_objet, l.cible_source from liens l
          join objets o on o.id = l.objet_id and o.rev = l.objet_rev
          where l.case_id = :c and l.nature <> 'perimetre'),
        tache(id) as (
          select objet_id from courant where cible_source is not null and not (cible_source = any(:vis))
          union
          select c.objet_id from courant c join tache t on c.cible_objet = t.id)
        select id from tache"""), {"c": ctx.case.id, "vis": vis})
    return {r[0] for r in lignes}


def codes_masques(ctx: Ctx) -> set[str]:
    """Codes de pièces et d'objets que ce lecteur ne doit pas voir, même dans un fil d'événements."""
    vis, masques = sources_visibles(ctx), objets_masques(ctx)
    res = {c for i, c in ctx.db.execute(select(Source.id, Source.code).where(Source.case_id == ctx.case.id)) if i not in vis}
    if masques:
        res |= set(ctx.db.scalars(select(Objet.code).where(Objet.id.in_(masques))))
    return res


def source(ctx: Ctx, code: str, *, visible: bool = True) -> Source:
    s = ctx.db.scalar(select(Source).where(Source.case_id == ctx.case.id, Source.code == code))
    if s is None or (visible and s.id not in sources_visibles(ctx)):
        raise Introuvable(f"Pièce {code} introuvable ou non accessible.", ref=code)
    return s


# --- Citations -------------------------------------------------------------------------------------

_REF = re.compile(r"^(?P<s>S\d+)(?:@(?P<r>\d+))?:(?P<a>[^\[\]]+?)(?:\[(?P<d>\d+):(?P<f>\d+)\])?$")


def _unite(ctx: Ctx, s: Source, rev: int, repere: str, ref: str) -> Unite:
    u = ctx.db.scalar(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == rev, Unite.repere == repere)
                      .order_by(Unite.numero).limit(1))
    if u is None:
        raise CitationInvalide(f"Repère introuvable : {ref}.", ref=ref)
    return u


def citer(ctx: Ctx, ref: str, texte_attendu: str | None = None, zone: dict | None = None) -> Extrait:
    """Résout « S001@1:L02 », « S001:L01-L02 » ou « S001@1:L02[4:25] ».

    `texte_attendu` est comparé au support (espaces réduits). Une négation retirée ou un mot changé fait échouer la citation.
    """
    m = _REF.match(ref.strip())
    if not m:
        raise CitationInvalide(f"Référence illisible : {ref}.", ref=ref)
    s = source(ctx, m["s"])
    rev = int(m["r"] or s.transcription_rev)
    a = m["a"].strip()
    try:
        ua = ub = _unite(ctx, s, rev, a, ref)
    except CitationInvalide:
        if "-" not in a:
            raise
        g, d = a.split("-", 1)
        ua, ub = _unite(ctx, s, rev, g, ref), _unite(ctx, s, rev, d, ref)
        if ub.numero < ua.numero or ua.type != ub.type:
            raise CitationInvalide(f"Plage inversée : {ref}.", ref=ref) from None
    debut = fin = None
    if ua.id == ub.id:
        contenu = ua.texte
        if m["d"] is not None:
            debut, fin = int(m["d"]), int(m["f"])
            if not 0 <= debut < fin <= len(contenu):
                raise CitationInvalide(f"Sélection hors de l'unité : {ref}.", ref=ref)
            contenu = contenu[debut:fin]
    else:
        contenu = "\n".join(ctx.db.scalars(select(Unite.texte).where(
            Unite.source_id == s.id, Unite.transcription_rev == rev, Unite.type == ua.type,
            Unite.numero.between(ua.numero, ub.numero)).order_by(Unite.numero)))
    if texte_attendu is not None and not _contient(contenu, texte_attendu):
        raise CitationInvalide(f"L'extrait ne correspond pas au support en {ref}.", ref=ref)
    canon = f"{s.code}@{rev}:{ua.repere}" + (f"-{ub.repere}" if ub.id != ua.id else "")
    canon += f"[{debut}:{fin}]" if debut is not None else ""
    if zone:
        import hashlib
        import json
        canon += "#" + hashlib.sha256(json.dumps(zone, sort_keys=True).encode()).hexdigest()[:10]
    ex = ctx.db.scalar(select(Extrait).where(Extrait.case_id == ctx.case.id, Extrait.ref == canon))
    if ex is None:
        ex = Extrait(case_id=ctx.case.id, source_id=s.id, transcription_rev=rev, unite_debut=ua.id, unite_fin=ub.id,
                     debut=debut, fin=fin, zone=zone, ref=canon, texte=contenu)
        ctx.db.add(ex)
        ctx.db.flush()
    return ex


def _reduire(t: str) -> str:
    return " ".join(t.replace("\u00a0", " ").replace("\u202f", " ").replace("'", "’").split()).strip("«» \"")


def _contient(support: str, attendu: str) -> bool:
    """Comparaison mot à mot : l'extrait doit être une suite complète de mots du support."""
    a, b = _reduire(attendu), _reduire(support)
    return bool(a) and re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", b) is not None


def _valider(categorie: str, donnees: dict) -> dict:
    try:
        return valider(categorie, donnees)
    except ValidationError as err:
        raise Invalide(f"Contenu {categorie} invalide.", champs=[{"champ": ".".join(map(str, x["loc"])), "message": x["msg"]}
                                                                 for x in err.errors()]) from None


# --- Objets ----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Dep:
    """Dépendance déclarée : code d'objet (« A001 »), de source (« S001 ») ou citation (« S001@1:L02 »)."""
    ref: str
    nature: str = "derivation"


@dataclass
class Vue:
    objet: Objet
    revision: Revision

    @property
    def donnees(self) -> dict:
        return self.revision.donnees

    @property
    def code(self) -> str:
        return self.objet.code


def objet(ctx: Ctx, code: str, *, rev: int | None = None, visible: bool = True) -> Vue:
    o = ctx.db.scalar(select(Objet).where(Objet.case_id == ctx.case.id, Objet.code == code))
    if o is None or (visible and o.id in objets_masques(ctx)):
        raise Introuvable(f"Élément {code} introuvable ou non accessible.", ref=code)
    r = ctx.db.scalar(select(Revision).where(Revision.objet_id == o.id, Revision.rev == (rev or o.rev)))
    if r is None:
        raise Introuvable(f"Révision {rev} de {code} introuvable.", ref=code)
    return Vue(o, r)


def lister(ctx: Ctx, categorie: str | None = None, *, module: str | None = None, etat: str | None = None) -> list[Vue]:
    q = select(Objet, Revision).join(Revision, (Revision.objet_id == Objet.id) & (Revision.rev == Objet.rev)).where(Objet.case_id == ctx.case.id)
    if categorie:
        q = q.where(Objet.categorie == categorie)
    if module:
        q = q.where(Objet.module == module)
    if etat:
        q = q.where(Objet.etat == etat)
    masques = objets_masques(ctx)
    return [Vue(o, r) for o, r in ctx.db.execute(q.order_by(Objet.categorie, Objet.code)) if o.id not in masques]


def _lier(ctx: Ctx, o: Objet, deps: Iterable[Dep | str]) -> None:
    vus = set()
    for d in deps:
        d = Dep(d) if isinstance(d, str) else d
        if (d.ref, d.nature) in vus:
            continue
        vus.add((d.ref, d.nature))
        lien = Lien(case_id=ctx.case.id, objet_id=o.id, objet_rev=o.rev, nature=d.nature)
        if ":" in d.ref:
            ex = citer(ctx, d.ref) if "#" not in d.ref else ctx.db.scalar(select(Extrait).where(Extrait.case_id == ctx.case.id, Extrait.ref == d.ref))
            if ex is None:
                raise CitationInvalide(f"Zone inconnue : {d.ref}.", ref=d.ref)
            lien.cible_source, lien.cible_extrait, lien.cible_rev = ex.source_id, ex.id, ex.transcription_rev
        elif re.fullmatch(r"S\d+", d.ref):
            s = source(ctx, d.ref)
            lien.cible_source, lien.cible_rev = s.id, s.transcription_rev
        else:
            v = objet(ctx, d.ref)
            if v.objet.id == o.id:
                continue
            if d.nature == "calcul" and o.id in _ascendants(ctx, v.objet.id, "calcul"):
                raise Invalide(f"Dépendance de calcul circulaire entre {o.code} et {d.ref}.")
            lien.cible_objet, lien.cible_rev = v.objet.id, v.objet.rev
        ctx.db.add(lien)
    ctx.db.flush()


def _ascendants(ctx: Ctx, objet_id, nature: str) -> set:
    return {r[0] for r in ctx.db.execute(text("""
        with recursive c as (select l.objet_id, l.cible_objet from liens l join objets o on o.id=l.objet_id and o.rev=l.objet_rev
                             where l.case_id=:c and l.nature=:n and l.cible_objet is not null),
        t(id) as (select cast(:o as uuid) union select c.cible_objet from c join t on c.objet_id=t.id)
        select id from t"""), {"c": ctx.case.id, "n": nature, "o": objet_id})}


def creer(ctx: Ctx, categorie: str, donnees: dict, *, titre: str = "", etat: str = "brouillon", code: str | None = None,
          module: str | None = None, deps: Iterable[Dep | str] = (), motif: str = "", journal: bool = True) -> Vue:
    ctx.exiger(droits.ECRIRE)
    donnees = _valider(categorie, donnees)
    verrouiller(ctx.db, ctx.case)
    code = code or prochain_code(ctx.db, ctx.case.id, categorie, Objet, Objet.code, Objet.categorie == categorie)
    if ctx.db.scalar(select(Objet.id).where(Objet.case_id == ctx.case.id, Objet.code == code)):
        raise Conflit(f"Le code {code} existe déjà dans ce dossier.", ref=code)
    o = Objet(case_id=ctx.case.id, categorie=categorie, code=code, module=module, titre=titre, etat=etat, rev=1)
    ctx.db.add(o)
    ctx.db.flush()
    r = Revision(objet_id=o.id, rev=1, donnees=donnees, etat=etat, auteur_id=ctx.user.id if ctx.user else None,
                 origine=ctx.origine, motif=motif or "création", case_revision=avancer_revision(ctx))
    ctx.db.add(r)
    ctx.db.flush()
    _lier(ctx, o, deps)
    if journal and categorie != "J":
        journaliser(ctx, objet=code, avant=None, apres=etat, motif=motif or "création")
    return Vue(o, r)


def reviser(ctx: Ctx, code: str, donnees: dict, *, rev_base: int | None = None, etat: str | None = None, titre: str | None = None,
            deps: Iterable[Dep | str] | None = None, motif: str, journal: bool = True, propager_impacts: bool = True) -> Vue:
    """Nouvelle révision liée à la précédente. `rev_base` différent de la révision courante = conflit avec comparaison."""
    ctx.exiger(droits.ECRIRE)
    verrouiller(ctx.db, ctx.case)
    v = objet(ctx, code)
    o = v.objet
    ctx.db.refresh(o)
    if o.categorie == "T" and o.etat == "gele" and (etat or "gele") == "gele" and donnees.get("qualification") != "retrospective":
        raise Invalide(f"{code} est gelé. Une modification ultérieure doit être qualifiée de rétrospective.", ref=code)
    donnees = _valider(o.categorie, donnees)
    if rev_base is not None and rev_base != o.rev:
        base = ctx.db.scalar(select(Revision).where(Revision.objet_id == o.id, Revision.rev == rev_base))
        cour = ctx.db.scalar(select(Revision).where(Revision.objet_id == o.id, Revision.rev == o.rev))
        raise Conflit(f"{code} a changé depuis votre lecture (révision {o.rev}).", ref=code, rev_base=rev_base, rev_courante=o.rev,
                      base=base.donnees if base else None, courant=cour.donnees, propose=donnees)
    avant = o.etat
    anciens = None
    if deps is None:
        anciens = list(ctx.db.scalars(select(Lien).where(Lien.objet_id == o.id, Lien.objet_rev == o.rev)))
    o.rev += 1
    o.etat = etat or o.etat
    if titre is not None:
        o.titre = titre
    o.a_reexaminer, o.motif_reexamen, o.modifie_le = False, None, func.now()
    r = Revision(objet_id=o.id, rev=o.rev, donnees=donnees, etat=o.etat, auteur_id=ctx.user.id if ctx.user else None,
                 origine=ctx.origine, motif=motif, case_revision=avancer_revision(ctx))
    ctx.db.add(r)
    ctx.db.flush()
    if anciens is not None:
        for x in anciens:
            ctx.db.add(Lien(case_id=x.case_id, objet_id=o.id, objet_rev=o.rev, nature=x.nature, cible_objet=x.cible_objet,
                            cible_source=x.cible_source, cible_extrait=x.cible_extrait, cible_rev=x.cible_rev))
        ctx.db.flush()
    else:
        _lier(ctx, o, deps)
    if journal:
        journaliser(ctx, objet=code, avant=avant, apres=o.etat, motif=motif)
    if propager_impacts:
        propager(ctx, objet_id=o.id, motif=f"{code} révisé : {motif}")
    return Vue(o, r)


def historique(ctx: Ctx, code: str) -> list[Revision]:
    v = objet(ctx, code)
    return list(ctx.db.scalars(select(Revision).where(Revision.objet_id == v.objet.id).order_by(Revision.rev)))


def dependances(ctx: Ctx, code: str) -> list[dict]:
    """Ce dont l'objet dépend, à sa révision courante."""
    v = objet(ctx, code)
    res = []
    for li in ctx.db.scalars(select(Lien).where(Lien.objet_id == v.objet.id, Lien.objet_rev == v.objet.rev)):
        if li.cible_source:
            ex = ctx.db.get(Extrait, li.cible_extrait) if li.cible_extrait else None
            s = ctx.db.get(Source, li.cible_source)
            res.append({"ref": ex.ref if ex else s.code, "source": s.code, "nature": li.nature, "texte": ex.texte if ex else None})
        else:
            c = ctx.db.get(Objet, li.cible_objet)
            res.append({"ref": c.code, "nature": li.nature, "rev": li.cible_rev, "perime": li.cible_rev != c.rev})
    return res


# --- Impacts ---------------------------------------------------------------------------------------

def descendants(ctx: Ctx, *, objet_id=None, source_id=None) -> list[uuid.UUID]:
    """Objets dépendant (directement ou non) de la cible, y compris par un périmètre de recherche."""
    lignes = ctx.db.execute(text("""
        with recursive courant as (select l.objet_id, l.cible_objet, l.cible_source from liens l
            join objets o on o.id=l.objet_id and o.rev=l.objet_rev where l.case_id=:c),
        t(id) as (select objet_id from courant where cible_objet = cast(:o as uuid) or cible_source = cast(:s as uuid)
                  union select c.objet_id from courant c join t on c.cible_objet = t.id)
        select id from t"""), {"c": ctx.case.id, "o": objet_id, "s": source_id})
    return [r[0] for r in lignes if r[0] != objet_id]


def propager(ctx: Ctx, *, objet_id=None, source_id=None, motif: str) -> list[str]:
    """Marque les descendants « à réexaminer » sans effacer leur état ni leur ancienne décision."""
    codes = []
    for oid in descendants(ctx, objet_id=objet_id, source_id=source_id):
        o = ctx.db.get(Objet, oid)
        if o.categorie == "J" or o.code == ctx.fiche:
            continue
        o.a_reexaminer, o.motif_reexamen = True, motif
        codes.append(o.code)
    if codes:
        for op in ctx.db.scalars(select(OperationMethode).where(OperationMethode.case_id == ctx.case.id,
                                                               OperationMethode.etat.in_(("realisee", "partielle")))):
            if any(s.split("#")[0] in codes for s in op.sorties):
                op.etat, op.motif, op.modifie_le = "a_reexaminer", motif, func.now()
        evenement(ctx, "impacts", {"codes": codes})
    ctx.db.flush()
    return sorted(codes)


# --- Journal J -------------------------------------------------------------------------------------

def journaliser(ctx: Ctx, *, objet: str, avant: Any, apres: Any, motif: str, consequences: str = "", decision: str = "") -> str:
    code = prochain_code(ctx.db, ctx.case.id, "J", Objet, Objet.code, Objet.categorie == "J")
    o = Objet(case_id=ctx.case.id, categorie="J", code=code, titre=f"{objet} : {motif}"[:300], etat="consigne", rev=1)
    ctx.db.add(o)
    ctx.db.flush()
    ctx.db.add(Revision(objet_id=o.id, rev=1, etat="consigne", auteur_id=ctx.user.id if ctx.user else None, origine=ctx.origine,
                        motif=motif, case_revision=ctx.case.revision,
                        donnees={"objet": objet, "avant": avant, "apres": apres, "motif": motif, "consequences": consequences,
                                 "decision": decision, "auteur": ctx.user.nom if ctx.user else ctx.origine}))
    # Un J qui porte sur un objet en hérite la visibilité.
    cible = ctx.db.scalar(select(Objet).where(Objet.case_id == ctx.case.id, Objet.code == objet, Objet.categorie != "J"))
    if cible is not None:
        ctx.db.add(Lien(case_id=ctx.case.id, objet_id=o.id, objet_rev=1, nature="derivation", cible_objet=cible.id, cible_rev=cible.rev))
    else:
        s = ctx.db.scalar(select(Source).where(Source.case_id == ctx.case.id, Source.code == objet))
        if s is not None:
            ctx.db.add(Lien(case_id=ctx.case.id, objet_id=o.id, objet_rev=1, nature="derivation", cible_source=s.id, cible_rev=s.transcription_rev))
    evenement(ctx, "decision", {"code": code, "objet": objet, "apres": apres})
    auditer(ctx.db, "decision", user=ctx.user, case=ctx.case, objet=objet, correlation=ctx.correlation)
    ctx.db.flush()
    return code
