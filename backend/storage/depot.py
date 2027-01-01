"""Objets citables versionnés, citations, dépendances, impacts et journal.

Règles tenues ici et nulle part ailleurs :
- toute écriture prend le verrou du dossier, crée une révision immuable et une décision J dans la même transaction ;
- une citation est résolue par le serveur ; son texte ne vient jamais du client ;
- ce qui dépend d'une source invisible pour l'utilisateur est invisible aussi, révision par révision ;
- un élément qui écrit le code d'un autre porte un lien « mention », posé ici et non par l'appelant ;
- ce qu'écrit un compte utilisé par une IA porte l'origine « ia », et reste « non relu » tant qu'une personne n'a pas relu cette version ;
- une prédiction gelée ne se dégèle que par une action dédiée ; une fois gelée ou suivie d'un résultat, elle garde cette marque quoi qu'on en fasse.
"""
from __future__ import annotations

import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Integer, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import CitationInvalide, Conflit, Interdit, Introuvable, Invalide
from backend.domain.objets import valider

from .models import (
    Audit,
    Case,
    Evenement,
    Exposition,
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

HORS_CIRCUIT = ("retire", "quarantaine", "efface")


def sources_visibles(ctx: Ctx) -> frozenset[uuid.UUID]:
    """Hors réserve, hors retrait, hors restriction nominative, et dans le lot de la tâche s'il y en a un."""
    if ctx._visibles is None:
        reservees = set(ctx.db.scalars(select(Reserve.source_id).where(Reserve.case_id == ctx.case.id, Reserve.etat == "reservee")))
        vues, secretes = set(), set()
        for s in ctx.db.execute(select(Source.id, Source.code, Source.etat, Source.restreinte_a).where(Source.case_id == ctx.case.id)):
            if s.id in reservees or s.etat == "reserve" or (ctx.lot is not None and s.code not in ctx.lot) \
                    or (s.restreinte_a is not None and (ctx.user is None or str(ctx.user.id) not in s.restreinte_a)):
                secretes.add(s.id)
            elif s.etat not in HORS_CIRCUIT:
                vues.add(s.id)
        ctx._visibles, ctx._secretes = frozenset(vues), frozenset(secretes)
    return ctx._visibles


def revisions_masquees(ctx: Ctx) -> set[tuple[uuid.UUID, int]]:
    """Révisions (objet, numéro) que ce lecteur ne doit pas lire, chacune jugée sur ses propres liens.

    Une révision est masquée si elle dépend d'une source non visible, ou d'un objet masqué à la révision employée ou à sa révision courante.
    Une simple mention de code masque aussi, mais seulement si la cible est confidentielle pour ce lecteur (réserve, restriction, hors lot) :
    le code d'une pièce retirée n'est pas un secret, son contenu si.
    """
    vis = sources_visibles(ctx)
    if not ctx.db.scalar(select(Source.id).where(Source.case_id == ctx.case.id, Source.id.not_in(vis)).limit(1)):
        return set()
    lignes = ctx.db.execute(text("""
        with recursive l as (
          select objet_id, objet_rev, nature, cible_objet, cible_rev, cible_source from liens where case_id = :c and nature <> 'perimetre'),
        t(id, rev, secret) as (
          select objet_id, objet_rev, cible_source = any(:sec) from l
          where cible_source is not null and not (cible_source = any(:vis)) and (nature <> 'mention' or cible_source = any(:sec))
          union
          select l.objet_id, l.objet_rev, t.secret from t join objets o on o.id = t.id join l on l.cible_objet = t.id
          where (l.nature <> 'mention' and t.rev in (l.cible_rev, o.rev)) or (l.nature = 'mention' and t.secret and t.rev = o.rev))
        select distinct id, rev from t"""), {"c": ctx.case.id, "vis": list(vis), "sec": list(ctx._secretes)})
    return {(r[0], r[1]) for r in lignes}


def objets_masques(ctx: Ctx) -> set[uuid.UUID]:
    """Objets dont la révision courante est masquée."""
    m = revisions_masquees(ctx)
    if not m:
        return set()
    return {i for i, rev in ctx.db.execute(select(Objet.id, Objet.rev).where(Objet.id.in_({i for i, _ in m}))) if (i, rev) in m}


def codes_masques(ctx: Ctx) -> set[str]:
    """Codes de pièces et d'objets que ce lecteur ne doit pas voir, même dans un fil d'événements."""
    vis, masques = sources_visibles(ctx), objets_masques(ctx)
    res = {c for i, c in ctx.db.execute(select(Source.id, Source.code).where(Source.case_id == ctx.case.id)) if i not in vis}
    if masques:
        res |= set(ctx.db.scalars(select(Objet.code).where(Objet.id.in_(masques))))
    return res


_CODE = re.compile(r"(?<![A-Za-z0-9_])[A-Z]+\d+(?:-\d+)?(?![A-Za-z0-9_])")


def textes_de(v: Any) -> Iterable[str]:
    """Toutes les chaînes d'une structure, clés comprises."""
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield str(k)
            yield from textes_de(x)
    elif isinstance(v, (list, tuple, set, frozenset)):
        for x in v:
            yield from textes_de(x)


def codes_dans(contenu: Any) -> set[str]:
    """Codes écrits dans une structure JSON : « S001 », « A003 », « M20-01 »."""
    return {c for t in textes_de(contenu) for c in _CODE.findall(t)}


def nomme_masque(contenu: Any, caches: set[str]) -> bool:
    return bool(caches) and not caches.isdisjoint(codes_dans(contenu))


def constater_ouverture(ctx: Ctx, source_id: uuid.UUID) -> None:
    """Une personne a ouvert la pièce. Une seule ligne par lecteur et par pièce ; les lectures suivantes n'écrivent rien."""
    if ctx.user is None or ctx.lot is not None or source_id in ctx._ouvertes:
        return
    ctx._ouvertes.add(source_id)
    qui = str(ctx.user.id)
    if ctx.db.scalar(select(Exposition.id).where(Exposition.case_id == ctx.case.id, Exposition.source_id == source_id, Exposition.lecteur == qui,
                                                 Exposition.statut == "constatee").limit(1)) is None:
        ctx.db.execute(insert(Exposition).values(id=uuid.uuid4(), case_id=ctx.case.id, lecteur=qui, source_id=source_id, statut="constatee").on_conflict_do_nothing())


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


_ZONE = re.compile(r"zone=" + r"[,/]".join([r"(\d{1,3}(?:\.\d+)?)"] * 4))


def _zone_en_pixels(u: Unite, pourcent: list[float], ref: str) -> dict:
    """Zone donnée en pourcentage du support (gauche, haut, largeur, hauteur), dans l'unité de ce support, sous la forme qu'écrit le lecteur."""
    x, y, l, h = pourcent
    g = u.geometrie or {}
    if not g.get("largeur") or not g.get("hauteur"):
        raise CitationInvalide(f"Ce support n'a pas de surface où situer une zone : {ref}.", ref=ref)
    if l <= 0 or h <= 0 or x + l > 100.01 or y + h > 100.01:
        raise CitationInvalide(f"Zone hors du support : {ref}. Donnez gauche, haut, largeur et hauteur en pourcentage, sans dépasser 100.", ref=ref)
    en = lambda v, total: round(v * float(total) / 100, 1)  # noqa: E731
    return {"type": "rectangle", "x": en(x, g["largeur"]), "y": en(y, g["hauteur"]), "largeur": en(l, g["largeur"]), "hauteur": en(h, g["hauteur"]), "unite": g.get("unite", "px")}


def citer(ctx: Ctx, ref: str, texte_attendu: str | None = None, zone: dict | None = None) -> Extrait:
    """Résout « S001@1:L02 », « S001:L01-L02 » ou « S001@1:L02[4:25] ».

    `texte_attendu` est comparé au support (espaces réduits). Une négation retirée ou un mot changé fait échouer la citation.
    Une zone s'écrit « S004@1:img1#zone=10/20/30/15 », en pourcentage, ou par la référence déjà rendue pour elle.
    """
    entier, (ref, _, ancre) = ref.strip(), ref.strip().partition("#")
    pourcent = _ZONE.fullmatch(ancre) if ancre else None
    if ancre and (zone or "[" in ref):
        raise CitationInvalide(f"Référence illisible : {entier}.", ref=entier)
    if ancre and not pourcent:
        s = source(ctx, ref.split("@")[0].split(":")[0])
        ex = ctx.db.scalar(select(Extrait).where(Extrait.case_id == ctx.case.id, Extrait.source_id == s.id, Extrait.ref == entier))
        if ex is None or texte_attendu is not None and not _contient(ex.texte, texte_attendu):
            raise CitationInvalide(f"Zone inconnue : {entier}. Écrivez-la en pourcentage, par exemple {ref}#zone=10/20/30/15.", ref=entier)
        constater_ouverture(ctx, s.id)
        return ex
    m = _REF.match(ref)
    if not m:
        raise CitationInvalide(f"Référence illisible : {ref}.", ref=ref)
    s = source(ctx, m["s"])
    constater_ouverture(ctx, s.id)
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
    if pourcent:
        if ua.id != ub.id:
            raise CitationInvalide(f"Une zone se situe sur une seule page ou image : {entier}.", ref=entier)
        zone = _zone_en_pixels(ua, [float(x) for x in pourcent.groups()], entier)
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


class EtiquettesIA:
    """« non_relu », « relu » ou rien, pour les objets d'un dossier. Lu en une fois, et seulement si quelqu'un le demande.

    Une version écrite par une IA est relue quand une personne a relu cette révision ou une suivante. La trace est une décision J
    d'origine humaine qui porte `relecture`. Un recalcul, une approbation en lot ou une décision reprise d'une archive n'en sont pas une.
    """

    def __init__(self, ctx: Ctx):
        self.db, self.case_id = ctx.db, ctx.case.id

    @cached_property
    def ecrites(self) -> dict[uuid.UUID, list[int]]:
        res: dict[uuid.UUID, list[int]] = {}
        for i, rev in self.db.execute(select(Revision.objet_id, Revision.rev).join(Objet, Objet.id == Revision.objet_id).where(Objet.case_id == self.case_id, Revision.origine == "ia")):
            res.setdefault(i, []).append(rev)
        return res

    @cached_property
    def relues(self) -> dict[str, int]:
        if not self.ecrites:
            return {}
        res: dict[str, int] = {}
        for code, rev in self.db.execute(select(Revision.donnees["objet"].astext, Revision.donnees["relecture"].astext.cast(Integer)).join(Objet, Objet.id == Revision.objet_id).where(
                Objet.case_id == self.case_id, Objet.categorie == "J", Revision.origine == "humain", Revision.donnees.has_key("relecture"))):
            res[code] = max(rev, res.get(code, 0))
        return res

    def de(self, o: Objet, rev: int | None = None) -> str | None:
        """État de l'objet à sa révision `rev`, courante par défaut."""
        ecrites = [r for r in self.ecrites.get(o.id, ()) if r <= (rev or o.rev)]
        return None if not ecrites else "relu" if max(ecrites) <= self.relues.get(o.code, 0) else "non_relu"


IA = {"non_relu": "IA, non relu", "relu": "IA, relu"}   # mêmes mots dans les exports et à l'écran


@dataclass
class Vue:
    objet: Objet
    revision: Revision
    etiquettes: EtiquettesIA | None = None

    @property
    def ia(self) -> str | None:
        return self.etiquettes.de(self.objet, self.revision.rev) if self.etiquettes else None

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
    if r is None or (visible and r.rev != o.rev and (o.id, r.rev) in revisions_masquees(ctx)):
        raise Introuvable(f"Révision {rev} de {code} introuvable.", ref=code)
    return Vue(o, r, EtiquettesIA(ctx))


def lister(ctx: Ctx, categorie: str | None = None, *, module: str | None = None, etat: str | None = None) -> list[Vue]:
    q = select(Objet, Revision).join(Revision, (Revision.objet_id == Objet.id) & (Revision.rev == Objet.rev)).where(Objet.case_id == ctx.case.id)
    if categorie:
        q = q.where(Objet.categorie == categorie)
    if module:
        q = q.where(Objet.module == module)
    if etat:
        q = q.where(Objet.etat == etat)
    masques, ia = objets_masques(ctx), EtiquettesIA(ctx)
    return [Vue(o, r, ia) for o, r in ctx.db.execute(q.order_by(Objet.categorie, Objet.code)) if o.id not in masques]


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


def _mentionner(ctx: Ctx, o: Objet, *contenus: Any) -> None:
    """Inscrit les codes écrits dans l'objet sans dépendance déclarée. Un code inaccessible à l'auteur n'est ni lié ni signalé."""
    codes = codes_dans(contenus) - {o.code}
    if not codes:
        return
    lies = set()
    for co, cs in ctx.db.execute(select(Lien.cible_objet, Lien.cible_source).where(Lien.objet_id == o.id, Lien.objet_rev == o.rev, Lien.nature != "perimetre")):
        lies |= {co, cs}
    masques, vis = objets_masques(ctx), sources_visibles(ctx)
    for i, rev in ctx.db.execute(select(Objet.id, Objet.rev).where(Objet.case_id == ctx.case.id, Objet.code.in_(codes))):
        if i not in lies and i not in masques:
            ctx.db.add(Lien(case_id=ctx.case.id, objet_id=o.id, objet_rev=o.rev, nature="mention", cible_objet=i, cible_rev=rev))
    for i, rev in ctx.db.execute(select(Source.id, Source.transcription_rev).where(Source.case_id == ctx.case.id, Source.code.in_(codes))):
        if i not in lies and i in vis:
            ctx.db.add(Lien(case_id=ctx.case.id, objet_id=o.id, objet_rev=o.rev, nature="mention", cible_source=i, cible_rev=rev))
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
                 origine=ctx.origine_ecrite, motif=motif or "création", case_revision=avancer_revision(ctx))
    ctx.db.add(r)
    ctx.db.flush()
    _lier(ctx, o, deps)
    _mentionner(ctx, o, titre, donnees, motif)
    if journal and categorie != "J":
        journaliser(ctx, objet=code, avant=None, apres=etat, motif=motif or "création")
    return Vue(o, r, EtiquettesIA(ctx))


RESULTATS = ("realise", "inexploitable")


def passe_prediction(ctx: Ctx, o: Objet) -> tuple[bool, str | None]:
    """(déjà qualifiée de rétrospective, pourquoi elle ne peut plus être dite antérieure au résultat), d'après toutes ses révisions."""
    retro, motif = False, None
    for rev, etat, qualif, retour in ctx.db.execute(select(Revision.rev, Revision.etat, Revision.donnees["qualification"].astext, Revision.donnees["retour"].astext)
                                                    .where(Revision.objet_id == o.id).order_by(Revision.rev)):
        retro = retro or qualif == "retrospective"
        if etat in RESULTATS or retour:
            motif = f"{o.code} a déjà reçu un résultat (révision {rev})."
        elif etat == "gele" and motif is None:
            motif = f"{o.code} a déjà été gelé (révision {rev})."
    return retro, motif


def contenu_prevu(d: dict) -> dict:
    """Ce qu'une prédiction annonce, sans ce qui s'y ajoute après coup."""
    return {k: x for k, x in d.items() if k not in ("qualification", "retour", "priorite")}


def _garder_prediction(ctx: Ctx, v: Vue, donnees: dict, consigne: bool) -> dict:
    """Seuls les états sont libres une fois la prédiction gelée ou son résultat connu : le reste est une décision, marquée rétrospective."""
    retro, motif = passe_prediction(ctx, v.objet)
    d = {**donnees, "qualification": "retrospective"} if retro else dict(donnees)
    if motif is None or consigne:
        return d
    d["retour"] = d["retour"] or v.donnees["retour"]
    if d["retour"] != v.donnees["retour"]:
        raise Invalide(f"Le résultat de {v.code} ne s'écrit que par l'action qui le consigne.", ref=v.code)
    if contenu_prevu(d) != contenu_prevu(v.donnees):
        if not ctx.peut(droits.DECIDER):
            raise Interdit(f"{motif} Seul le responsable peut la retoucher, et la retouche est rétrospective.", ref=v.code)
        d["qualification"] = "retrospective"
    return d


def reviser(ctx: Ctx, code: str, donnees: dict, *, rev_base: int | None = None, etat: str | None = None, titre: str | None = None,
            deps: Iterable[Dep | str] | None = None, motif: str, journal: bool = True, propager_impacts: bool = True, sortir_du_gel: bool = False,
            relue: bool = False) -> Vue:
    """Nouvelle révision liée à la précédente. `rev_base` différent de la révision courante = conflit avec comparaison.

    `sortir_du_gel` : réservé aux actions qui consignent le résultat d'un test gelé.
    `relue` : révision directe d'une personne qui avait tout le contenu sous les yeux. Elle vaut relecture de ce qu'une IA avait écrit."""
    ctx.exiger(droits.ECRIRE)
    verrouiller(ctx.db, ctx.case)
    v = objet(ctx, code)
    o = v.objet
    ctx.db.refresh(o)
    if o.categorie == "T" and o.etat == "gele" and (etat or "gele") != "gele" and not sortir_du_gel:
        raise Invalide(f"{code} est gelé. Il ne change d'état que par l'action qui consigne son résultat.", ref=code)
    if o.categorie == "T" and o.etat == "gele" and (etat or "gele") == "gele" and donnees.get("qualification") != "retrospective":
        raise Invalide(f"{code} est gelé. Une modification ultérieure doit être qualifiée de rétrospective.", ref=code)
    donnees = _valider(o.categorie, donnees)
    if o.categorie == "T":
        donnees = _garder_prediction(ctx, v, donnees, sortir_du_gel)
    if rev_base is not None and rev_base != o.rev:
        base = ctx.db.scalar(select(Revision).where(Revision.objet_id == o.id, Revision.rev == rev_base))
        cour = ctx.db.scalar(select(Revision).where(Revision.objet_id == o.id, Revision.rev == o.rev))
        raise Conflit(f"{code} a changé depuis votre lecture (révision {o.rev}).", ref=code, rev_base=rev_base, rev_courante=o.rev,
                      base=base.donnees if base and (o.id, base.rev) not in revisions_masquees(ctx) else None, courant=cour.donnees, propose=donnees)
    avant = o.etat
    anciens = None
    if deps is None:
        anciens = list(ctx.db.scalars(select(Lien).where(Lien.objet_id == o.id, Lien.objet_rev == o.rev, Lien.nature != "mention")))
    o.rev += 1
    o.etat = etat or o.etat
    if titre is not None:
        o.titre = titre
    o.a_reexaminer, o.motif_reexamen, o.modifie_le = False, None, func.now()
    r = Revision(objet_id=o.id, rev=o.rev, donnees=donnees, etat=o.etat, auteur_id=ctx.user.id if ctx.user else None,
                 origine=ctx.origine_ecrite, motif=motif, case_revision=avancer_revision(ctx))
    ctx.db.add(r)
    ctx.db.flush()
    if anciens is not None:
        for x in anciens:
            ctx.db.add(Lien(case_id=x.case_id, objet_id=o.id, objet_rev=o.rev, nature=x.nature, cible_objet=x.cible_objet,
                            cible_source=x.cible_source, cible_extrait=x.cible_extrait, cible_rev=x.cible_rev))
        ctx.db.flush()
    else:
        _lier(ctx, o, deps)
    _mentionner(ctx, o, o.titre, donnees, motif)
    if journal:
        lue = relue and rev_base is not None and _a_relire(ctx, Vue(o, r, EtiquettesIA(ctx)))
        journaliser(ctx, objet=code, avant=avant, apres=o.etat, motif=motif, relecture=o.rev if lue else None)
    if propager_impacts:
        propager(ctx, objet_id=o.id, motif=f"{code} révisé : {motif}")
    return Vue(o, r, EtiquettesIA(ctx))


def _a_relire(ctx: Ctx, v: Vue) -> bool:
    """Seule une personne qui agit elle-même relit : ni une IA, ni un calcul, ni un import."""
    return ctx.user is not None and ctx.origine_ecrite == "humain" and v.ia == "non_relu"


def relire(ctx: Ctx, code: str, rev: int, motif: str) -> Vue:
    """Une personne déclare avoir relu cette révision, écrite par une IA. L'objet ne change pas : le journal en garde la trace."""
    ctx.exiger(droits.REVOIR)
    verrouiller(ctx.db, ctx.case)
    v = objet(ctx, code)
    if v.objet.categorie == "J":
        raise Invalide("Une ligne du journal ne se relit pas : relisez l'élément dont elle parle.", ref=code)
    if rev != v.objet.rev:
        raise Conflit(f"{code} a changé depuis votre lecture (révision {v.objet.rev}).", ref=code, rev_base=rev, rev_courante=v.objet.rev)
    if not _a_relire(ctx, v):
        raise Invalide(f"{code} n'attend pas de relecture.", ref=code)
    journaliser(ctx, objet=code, avant="ia_non_relu", apres="ia_relu", motif=motif, relecture=rev)
    return objet(ctx, code)


def deposees_par_ia(ctx: Ctx) -> frozenset[str]:
    """Pièces entrées au dossier par un compte utilisé par une IA : leurs métadonnées n'ont pas été saisies par une personne."""
    if ctx._deposees_ia is None:
        d = Revision.donnees
        ctx._deposees_ia = frozenset(ctx.db.scalars(select(d["objet"].astext).join(Objet, Objet.id == Revision.objet_id).where(
            Objet.case_id == ctx.case.id, Objet.categorie == "J", Revision.origine == "ia", d["avant"].astext.is_(None),
            (d["motif"].astext == "import") | d["motif"].astext.like("registre %"), d["objet"].astext.regexp_match(r"^S\d+$"))))
    return ctx._deposees_ia


def historique(ctx: Ctx, code: str) -> list[Revision]:
    """Révisions lisibles. Une révision fondée sur une pièce non visible est omise, même si l'objet a été corrigé depuis."""
    v = objet(ctx, code)
    masquees = revisions_masquees(ctx)
    return [r for r in ctx.db.scalars(select(Revision).where(Revision.objet_id == v.objet.id).order_by(Revision.rev)) if (r.objet_id, r.rev) not in masquees]


def dependances(ctx: Ctx, code: str, rev: int | None = None) -> list[dict]:
    """Ce dont l'objet dépend, à sa révision courante ou à `rev`. Une cible non visible, même de simple périmètre, n'est pas nommée."""
    v = objet(ctx, code, rev=rev)
    vis, masques, res = sources_visibles(ctx), objets_masques(ctx), []
    for li in ctx.db.scalars(select(Lien).where(Lien.objet_id == v.objet.id, Lien.objet_rev == v.revision.rev)):
        if li.cible_source:
            if li.cible_source not in vis:
                continue
            ex = ctx.db.get(Extrait, li.cible_extrait) if li.cible_extrait else None
            s = ctx.db.get(Source, li.cible_source)
            res.append({"ref": ex.ref if ex else s.code, "source": s.code, "nature": li.nature, "texte": ex.texte if ex else None})
        elif li.cible_objet not in masques:
            c = ctx.db.get(Objet, li.cible_objet)
            res.append({"ref": c.code, "nature": li.nature, "rev": li.cible_rev, "perime": li.nature != "mention" and li.cible_rev != c.rev})
    return res


# --- Impacts ---------------------------------------------------------------------------------------

def descendants(ctx: Ctx, *, objet_id=None, source_id=None) -> list[uuid.UUID]:
    """Objets dépendant (directement ou non) de la cible, y compris par un périmètre de recherche. Une mention n'est pas un appui."""
    lignes = ctx.db.execute(text("""
        with recursive courant as (select l.objet_id, l.cible_objet, l.cible_source from liens l
            join objets o on o.id=l.objet_id and o.rev=l.objet_rev where l.case_id=:c and l.nature <> 'mention'),
        t(id) as (select objet_id from courant where cible_objet = cast(:o as uuid) or cible_source = cast(:s as uuid)
                  union select c.objet_id from courant c join t on c.cible_objet = t.id)
        select id from t"""), {"c": ctx.case.id, "o": objet_id, "s": source_id})
    return [r[0] for r in lignes if r[0] != objet_id]


def _crees(ctx: Ctx, o: Objet) -> set[str]:
    d = ctx.db.scalar(select(Revision.donnees).where(Revision.objet_id == o.id, Revision.rev == o.rev)) or {}
    return {c for s in d.get("sections", {}).values() for c in s.get("crees", [])}


def propager(ctx: Ctx, *, objet_id=None, source_id=None, motif: str) -> list[str]:
    """Marque les descendants « à réexaminer » sans effacer leur état ni leur ancienne décision."""
    codes, parti = [], ctx.db.get(Objet, objet_id) if objet_id else None
    for oid in descendants(ctx, objet_id=objet_id, source_id=source_id):
        o = ctx.db.get(Objet, oid)
        if o.categorie == "J" or o.code == ctx.fiche:
            continue
        # La fiche qui a fait naître l'objet décrit sa naissance : la suite de sa vie ne la remet pas en cause.
        # Sauf le résultat d'une prédiction : c'est le moment de relire ce qu'on en attendait.
        recu = parti is not None and parti.categorie == "T" and parti.etat in ("realise", "inexploitable")
        if parti is not None and not recu and o.categorie == "MOD" and o.module == parti.module and parti.code in _crees(ctx, o):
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

def journaliser(ctx: Ctx, *, objet: str, avant: Any, apres: Any, motif: str, consequences: str = "", decision: str = "", relecture: int | None = None) -> str:
    """`relecture` : révision de l'objet qu'une personne vient de relire. Posée par `relire` et la révision directe, nulle part ailleurs."""
    code = prochain_code(ctx.db, ctx.case.id, "J", Objet, Objet.code, Objet.categorie == "J")
    o = Objet(case_id=ctx.case.id, categorie="J", code=code, titre=f"{objet} : {motif}"[:300], etat="consigne", rev=1)
    ctx.db.add(o)
    ctx.db.flush()
    ctx.db.add(Revision(objet_id=o.id, rev=1, etat="consigne", auteur_id=ctx.user.id if ctx.user else None, origine=ctx.origine_ecrite,
                        motif=motif, case_revision=ctx.case.revision,
                        donnees={"objet": objet, "avant": avant, "apres": apres, "motif": motif, "consequences": consequences,
                                 "decision": decision, "auteur": ctx.signature, **({"relecture": relecture} if relecture else {})}))
    # Un J qui porte sur un objet en hérite la visibilité.
    cible = ctx.db.scalar(select(Objet).where(Objet.case_id == ctx.case.id, Objet.code == objet, Objet.categorie != "J"))
    if cible is not None:
        ctx.db.add(Lien(case_id=ctx.case.id, objet_id=o.id, objet_rev=1, nature="derivation", cible_objet=cible.id, cible_rev=cible.rev))
    else:
        s = ctx.db.scalar(select(Source).where(Source.case_id == ctx.case.id, Source.code == objet))
        if s is not None:
            ctx.db.add(Lien(case_id=ctx.case.id, objet_id=o.id, objet_rev=1, nature="derivation", cible_source=s.id, cible_rev=s.transcription_rev))
    _mentionner(ctx, o, motif, avant, apres, consequences, decision)
    ctx._deposees_ia = None
    evenement(ctx, "decision", {"code": code, "objet": objet, "apres": apres})
    auditer(ctx.db, "decision", user=ctx.user, case=ctx.case, objet=objet, correlation=ctx.correlation)
    ctx.db.flush()
    return code
