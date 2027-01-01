"""Droits d'usage, restriction nominative, retrait et quarantaine d'une pièce. Chaque geste est une décision J."""
from __future__ import annotations

import datetime as dt
import re
from collections import Counter

from sqlalchemy import delete, event, func, select, text, update

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.storage import depot, fichiers
from backend.storage.models import (
    Acquisition,
    CaseMember,
    Contenu,
    Couverture,
    Execution,
    Extrait,
    Idempotence,
    Lien,
    Manifeste,
    Objet,
    OperationMethode,
    Proposition,
    Provisoire,
    Reserve,
    Revision,
    Source,
    Tache,
    Tentative,
    Unite,
    User,
)

from . import preparation

DROITS = ("public", "autorise", "restreint", "extrait", "mention", "indetermine")


def _toute(ctx: Ctx, code: str) -> Source:
    """La pièce si elle est visible, retirée ou en quarantaine. Réservée ou restreinte à d'autres, elle reste introuvable."""
    s = ctx.db.scalar(select(Source).where(Source.case_id == ctx.case.id, Source.code == code))
    if s is None or (s.etat not in ("retire", "quarantaine") and s.id not in depot.sources_visibles(ctx)) or not _nominatif(ctx, s):
        raise Introuvable(f"Pièce {code} introuvable ou non accessible.", ref=code)
    return s


def _nominatif(ctx: Ctx, s: Source) -> bool:
    return s.restreinte_a is None or (ctx.user is not None and str(ctx.user.id) in s.restreinte_a)


def _marquer(ctx: Ctx, s: Source, motif: str) -> list[str]:
    return depot.propager(ctx, source_id=s.id, motif=motif)


def _encore_visibles(ctx: Ctx, codes: list[str]) -> list[str]:
    masques = depot.objets_masques(ctx)
    return sorted(o.code for o in ctx.db.scalars(select(Objet).where(Objet.case_id == ctx.case.id, Objet.code.in_(codes))) if o.id not in masques)


def changer_droits(ctx: Ctx, code: str, changements: dict, motif: str) -> dict:
    """`changements` : droit, transmissible, restreinte_a (liste d'identifiants de connexion, ou null pour tous les membres)."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    s = _toute(ctx, code)
    ctx.db.refresh(s)
    avant, apres = {}, {}
    if (d := changements.get("droit")) is not None:
        if d not in DROITS:
            raise Invalide("Droit d'usage inconnu.", admis=list(DROITS))
        avant["droit"], apres["droit"] = s.droit, d
        s.droit = d
    if (t := changements.get("transmissible")) is not None:
        avant["transmissible"], apres["transmissible"] = s.transmissible, t
        s.transmissible = t
    if s.transmissible and s.droit in ("indetermine", "restreint", "mention"):
        raise Invalide(f"Une pièce au droit « {s.droit} » ne peut pas être transmissible.")
    acces = "restreinte_a" in changements
    if acces:
        ids = None
        if changements["restreinte_a"] is not None:
            membres = {u.login: (str(u.id), r) for u, r in ctx.db.execute(
                select(User, CaseMember.role).join(CaseMember, CaseMember.user_id == User.id).where(CaseMember.case_id == ctx.case.id))}
            logins = [x.strip().lower() for x in changements["restreinte_a"]]
            if inconnus := sorted(set(logins) - set(membres)):
                raise Invalide("Ces comptes ne sont pas membres du dossier.", comptes=inconnus)
            if not any(membres[x][1] == "responsable" for x in logins):
                raise Invalide("Au moins un responsable doit garder l'accès, sinon personne ne pourrait lever la restriction.")
            ids = sorted(membres[x][0] for x in logins)
        avant["acces"], apres["acces"] = "tous" if s.restreinte_a is None else f"{len(s.restreinte_a)} membre(s)", "tous" if ids is None else f"{len(ids)} membre(s)"
        s.restreinte_a = ids
    _suivre_droits(ctx, s, avant, apres, acces)
    if not apres:
        raise Invalide("Aucun changement demandé.")
    if avant == apres and not acces:
        raise Invalide("Ces droits sont déjà en place.")
    ctx.db.flush()
    depot.avancer_revision(ctx)
    touches = _marquer(ctx, s, "Droits d'une pièce utilisée modifiés")
    ctx.oublier_droits()
    j = depot.journaliser(ctx, objet=s.code, avant=avant, apres=apres, motif=motif, consequences=f"{len(touches)} élément(s) à réexaminer", decision="droits")
    return {"source": s.code, "droit": s.droit, "transmissible": s.transmissible, "restreinte": s.restreinte_a is not None, "decision": j,
            "impacts": _encore_visibles(ctx, touches)}


def _suivre_droits(ctx: Ctx, s: Source, avant: dict, apres: dict, acces: bool) -> None:
    """Une image préparée a ses propres droits. Un resserrement de l'original s'impose pourtant à elle ; l'inverse n'arrive jamais tout seul."""
    resserre = avant.get("transmissible") and not apres["transmissible"] or "droit" in apres and apres["droit"] != avant["droit"] and apres["droit"] not in preparation.TRANSMISSIBLES
    for x in preparation.derivees(ctx, s):
        if acces:
            x.restreinte_a = s.restreinte_a
        if resserre and x.transmissible:
            x.transmissible = False
            depot.journaliser(ctx, objet=x.code, avant={"transmissible": True}, apres={"transmissible": False}, motif=f"droits de {s.code} resserrés", decision="droits")


def retirer(ctx: Ctx, code: str, motif: str) -> dict:
    """La pièce et tout ce qui en dépend cessent d'être visibles. Les octets et l'historique restent, sous droits."""
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    s = _toute(ctx, code)
    ctx.db.refresh(s)
    if s.etat == "retire":
        raise Conflit(f"{code} est déjà retirée.", ref=code)
    avant = s.etat
    s.meta = {**s.meta, "retrait": {"etat_avant": avant, "motif": motif, "par": ctx.signature}}
    touches = _marquer(ctx, s, "Une pièce utilisée a été retirée")
    j = depot.journaliser(ctx, objet=s.code, avant=avant, apres="retire", motif=motif, consequences=f"{len(touches)} élément(s) touché(s)", decision="retrait")
    s.etat = "retire"
    for x in preparation.derivees(ctx, s):
        if x.etat not in depot.HORS_CIRCUIT:
            x.meta = {**x.meta, "retrait": {"etat_avant": x.etat, "motif": f"{code}, dont elle vient, a été retirée.", "par": ctx.signature, "avec": code}}
            touches = sorted({*touches, *_marquer(ctx, x, "Une pièce utilisée a été retirée")})
            x.etat = "retire"
    ctx.db.flush()
    depot.avancer_revision(ctx)
    ctx.oublier_droits()
    restent = _encore_visibles(ctx, touches)
    return {"source": s.code, "etat": "retire", "decision": j, "impacts": restent, "masques": sorted(set(touches) - set(restent))}


def retablir(ctx: Ctx, code: str, motif: str) -> dict:
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    s = _toute(ctx, code)
    if s.etat != "retire":
        raise Conflit(f"{code} n'est pas retirée.", ref=code)
    if (p := s.meta.get("preparation")) and (o := preparation.original(ctx, s)) is not None and o.etat in depot.HORS_CIRCUIT:
        raise Conflit(f"Rétablissez d'abord {p['original']}, dont cette image vient.", ref=p["original"])
    avec = [x for x in preparation.derivees(ctx, s) if x.etat == "retire" and (x.meta.get("retrait") or {}).get("avec") == code]
    s.etat = (s.meta.get("retrait") or {}).get("etat_avant", "recu")
    s.meta = {k: v for k, v in s.meta.items() if k != "retrait"}
    for x in avec:
        x.etat = x.meta["retrait"]["etat_avant"]
        x.meta = {k: v for k, v in x.meta.items() if k != "retrait"}
    ctx.db.flush()
    depot.avancer_revision(ctx)
    ctx.oublier_droits()
    touches = sorted({c for x in (s, *avec) for c in _marquer(ctx, x, "Une pièce utilisée a été rétablie")})
    j = depot.journaliser(ctx, objet=s.code, avant="retire", apres=s.etat, motif=motif, decision="rétablissement")
    return {"source": s.code, "etat": s.etat, "decision": j, "impacts": _encore_visibles(ctx, touches)}


def hors_circuit(ctx: Ctx) -> list[dict]:
    """Pièces retirées ou en quarantaine, pour le seul responsable. Les pièces réservées n'y figurent pas."""
    ctx.exiger(droits.DECIDER)
    reservees = select(Reserve.source_id).where(Reserve.case_id == ctx.case.id, Reserve.etat == "reservee")
    res = []
    for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id, Source.etat.in_(depot.HORS_CIRCUIT), Source.id.not_in(reservees))
                            .order_by(Source.code)):
        if _nominatif(ctx, s):
            c = ctx.db.get(Contenu, s.contenu_id) if s.contenu_id else None
            r = s.meta.get("effacement") or s.meta.get("retrait")
            res.append({"code": s.code, "titre": s.titre, "etat": s.etat, "motif": r["motif"] if r else " ".join(s.meta.get("avertissements", [])),
                        "mime": c.mime if c else None, "taille": c.taille if c else None, "sha256": c.sha256 if c else None})
    return res


# --- Effacement autorisé ---------------------------------------------------------------------------

PORTEE = ("Les octets, les unités de texte, l'index, les extraits, ce qui en dérivait, les registres importés qui citent la pièce et les questions des lectures automatiques qui l'employaient "
          "sont supprimés de la base et du stockage de cette installation. "
          "Ce qu'une personne a recopié à la main ailleurs n'est pas détecté : motifs de révision et de décision, motifs « sans objet », journal, énoncés et notes sans citation. Relisez-les. "
          "Les sauvegardes, les archives et les exports déjà produits ou téléchargés ne sont pas touchés : détruisez-les à part.")


def _retiree(ctx: Ctx, code: str) -> Source:
    s = _toute(ctx, code)
    if s.etat != "retire":
        raise Conflit(f"{code} n'est pas retirée. Le retrait précède toujours l'effacement.", ref=code)
    return s


def _derives(ctx: Ctx, s: Source) -> tuple[list[Objet], list[Objet], list[tuple]]:
    """(éléments à supprimer, décisions à vider, anciennes révisions à supprimer). Un lien de périmètre ou de simple mention ne porte pas de contenu."""
    touchees = {(r[0], r[1]) for r in ctx.db.execute(text("""
        with recursive l as (select objet_id, objet_rev, cible_objet, cible_rev, cible_source from liens where case_id = :c and nature not in ('perimetre', 'mention')),
        t(id, rev) as (select objet_id, objet_rev from l where cible_source = :s
                       union select l.objet_id, l.objet_rev from t join objets o on o.id = t.id join l on l.cible_objet = t.id and t.rev in (l.cible_rev, o.rev))
        select id, rev from t"""), {"c": ctx.case.id, "s": s.id})}
    supprimer, vider, revisions = [], [], []
    for o in ctx.db.scalars(select(Objet).where(Objet.id.in_({i for i, _ in touchees})).order_by(Objet.code)):
        if o.categorie == "J":
            vider.append(o)
        elif o.categorie == "EXP":
            continue   # un export déjà produit reste, masqué et inaccessible par l'application
        elif (o.id, o.rev) in touchees or o.categorie == "LOT":
            supprimer.append(o)
        else:
            revisions += [(o.id, r) for i, r in touchees if i == o.id]
    # Un registre importé recopie les extraits reçus, même sans dépendance déclarée, et toutes ses révisions avec eux.
    pris = {o.id for o in supprimer}
    for o in ctx.db.scalars(select(Objet).where(Objet.case_id == ctx.case.id, Objet.categorie == "LOT").order_by(Objet.code)):
        if o.id not in pris and s.code in depot.codes_dans(list(ctx.db.scalars(select(Revision.donnees).where(Revision.objet_id == o.id)))):
            supprimer.append(o)
    return supprimer, vider, revisions


def _masquages(ctx: Ctx, code: str, supprimer: list[Objet]) -> list[tuple[Objet, dict]]:
    """Fiches de masquage touchées par l'effacement mais qui protègent encore d'autres pièces, avec leur contenu réduit.

    Les masquages sont relus dans ces fiches avant chaque envoi : en supprimer une laisserait partir en clair les passages des autres pièces.
    """
    res, perdus = [], {code} | {o.code for o in supprimer}
    for o, d in ctx.db.execute(select(Objet, Revision.donnees).join(Revision, (Revision.objet_id == Objet.id) & (Revision.rev == Objet.rev))
                               .where(Objet.case_id == ctx.case.id, Objet.categorie == "MOD", Objet.module == "M02").order_by(Objet.code)).all():
        masques = ((d["sections"].get("3") or {}).get("sortie") or {}).get("masques", [])
        restent = [m for m in masques if _piece_de(m["ref"]) != code]
        if restent and (o.code in perdus or len(restent) < len(masques)):
            autres = perdus - {o.code}
            sections = {k: s for k, s in d["sections"].items() if k != "3" and not autres & depot.codes_dans(s)}
            res.append((o, {"sections": {**sections, "3": _section_reduite(d["sections"]["3"], restent, code, autres)}}))
    return res


def _piece_de(ref: str) -> str:
    return re.split("[@:]", ref.strip(), maxsplit=1)[0]


def _section_reduite(s: dict, masques: list[dict], code: str, perdus: set[str]) -> dict:
    """M02.3 sans la pièce effacée. Une alerte sans repère peut citer le texte d'une pièce : elle n'est pas reprise."""
    sortie = {**s["sortie"], "masques": masques, "a_examiner": [x for x in s["sortie"].get("a_examiner", []) if _piece_de(x["ref"]) != code]}
    sans = [p["code"] for p in sortie.get("personnes", []) if not p.get("concordance")]
    incomplet = bool(sortie["a_examiner"] or sans)
    return {**s, "entree": {**s["entree"], "masques": [m for m in s["entree"].get("masques", []) if _piece_de(m["ref"]) != code]}, "sortie": sortie,
            "etat": "partielle" if incomplet else "realisee", "motif": "Des coordonnées ou des concordances restent à traiter." if incomplet else "",
            "alertes": [a for a in s["alertes"] if (c := depot.codes_dans(a)) and not c & perdus], "deps": [d for d in s["deps"] if _piece_de(d[0]) not in perdus]}


def _reecrire_masquage(ctx: Ctx, o: Objet, donnees: dict, s: Source, perdus: list[Objet]) -> None:
    """Une révision neuve remplace toutes les anciennes, qui nommaient les passages effacés. Les liens sont recopiés tels quels :
    le responsable qui efface peut ne pas voir toutes les pièces que la fiche protège."""
    db, gardes = ctx.db, {r for sec in donnees["sections"].values() for r, _ in sec["deps"]} | depot.codes_dans(donnees)
    liens, ids = [], {x.id for x in perdus}
    non_relu = depot.EtiquettesIA(ctx).de(o) == "non_relu"   # les révisions de l'IA disparaissent, pas ce qu'elles disaient
    for li in db.scalars(select(Lien).where(Lien.objet_id == o.id, Lien.objet_rev == o.rev)):
        if li.cible_source == s.id or li.cible_objet in ids:
            continue
        ref = (db.get(Extrait, li.cible_extrait).ref if li.cible_extrait else db.get(Source, li.cible_source).code if li.cible_source else db.get(Objet, li.cible_objet).code)
        if ref in gardes:
            liens.append({"case_id": li.case_id, "objet_id": o.id, "objet_rev": o.rev + 1, "nature": li.nature, "cible_objet": li.cible_objet, "cible_source": li.cible_source,
                          "cible_extrait": li.cible_extrait, "cible_rev": li.cible_rev})
    db.execute(delete(Lien).where(Lien.objet_id == o.id))
    db.execute(delete(Revision).where(Revision.objet_id == o.id))
    o.rev += 1
    db.add(Revision(objet_id=o.id, rev=o.rev, donnees=donnees, etat=o.etat, auteur_id=ctx.user.id if ctx.user else None, origine="ia" if non_relu else ctx.origine_ecrite,
                    motif=f"masquages conservés après l'effacement de {s.code}", case_revision=ctx.case.revision))
    db.add_all(Lien(**x) for x in liens)
    db.flush()


def _bilan(ctx: Ctx, s: Source) -> tuple[list[Objet], list[Objet], list[tuple], list[tuple[Objet, dict]]]:
    supprimer, vider, revisions = _derives(ctx, s)
    fiches = _masquages(ctx, s.code, supprimer)
    gardees = {o.id for o, _ in fiches}
    return [o for o in supprimer if o.id not in gardees], vider, [x for x in revisions if x[0] not in gardees], fiches


def apercu_effacement(ctx: Ctx, code: str) -> dict:
    """Ce que l'effacement supprimerait, en nombres. Rien n'est écrit."""
    ctx.exiger(droits.DECIDER)
    s = _retiree(ctx, code)
    images = _images_a_effacer(ctx, s)
    bilans = [_bilan(ctx, x) for x in (s, *images)]   # un élément tiré de l'original et de son image ne compte qu'une fois
    compte = Counter(o.categorie for o in {o.id: o for b in bilans for o in b[0]}.values())
    return {"source": s.code, "elements_supprimes": dict(compte), "decisions_videes": len({o.id for b in bilans for o in b[1]}), "anciennes_revisions_supprimees": len({r for b in bilans for r in b[2]}),
            "masquages_conserves": len({o.id for b in bilans for o, _ in b[3]}), "images_preparees_effacees": [x.code for x in images], "pieces_derivees_conservees": _issues(ctx, s), "confirmation": f"Recopiez le code {s.code} pour confirmer.", "portee": PORTEE}


def _images_a_effacer(ctx: Ctx, s: Source) -> list[Source]:
    """Une image préparée contient des pixels de l'original : elle est effacée avec lui."""
    return [x for x in preparation.derivees(ctx, s) if x.etat != "efface"]


def _issues(ctx: Ctx, s: Source) -> list[str]:
    vis = depot.sources_visibles(ctx)
    return [x.code for x in ctx.db.scalars(select(Source).where((Source.parent_id == s.id) | (Source.precedente_id == s.id)).order_by(Source.code)) if x.id in vis]


def _garder_mention_ia(ctx: Ctx, revisions: list[tuple]) -> None:
    """Quand l'effacement emporte toutes les révisions écrites par une IA, celle qui reste en garde la mention si personne n'a relu.

    Une révision ne se modifie pas : elle est remplacée à l'identique, origine exceptée."""
    db, ia = ctx.db, depot.EtiquettesIA(ctx)
    for oid in {i for i, _ in revisions}:
        o = db.get(Objet, oid)
        if ia.de(o) != "non_relu" or not {r for i, r in revisions if i == oid} >= set(ia.ecrites[oid]):
            continue
        r = db.scalar(select(Revision).where(Revision.objet_id == oid, Revision.rev == o.rev))
        garde = {c.key: getattr(r, c.key) for c in Revision.__table__.columns if c.computed is None}
        db.execute(delete(Revision).where(Revision.id == r.id))
        db.expunge(r)
        db.add(Revision(**{**garde, "origine": "ia"}))
    db.flush()


def effacer(ctx: Ctx, code: str, confirmation: str, motif: str) -> dict:
    """Supprime une pièce RETIRÉE et tout ce qui en dérive, sans retour possible. Reste une trace sans contenu : le code, la date, l'auteur et le motif."""
    ctx.exiger(droits.DECIDER)
    if confirmation.strip() != code:
        raise Invalide(f"Pour confirmer l'effacement, recopiez exactement le code {code}.", champ="confirmation")
    depot.verrouiller(ctx.db, ctx.case)
    s = _retiree(ctx, code)
    images = [(x, x.code) for x in _images_a_effacer(ctx, s)]
    faits = [_effacer(ctx, x, c, motif) for x, c in images]
    r = _effacer(ctx, s, code, motif)
    for k in ("decisions_videes", "anciennes_revisions_supprimees"):
        r[k] += sum(x[k] for x in faits)
    for x in faits:
        r["elements_supprimes"] = dict(Counter(r["elements_supprimes"]) + Counter(x["elements_supprimes"]))
    return {**r, "images_preparees_effacees": [c for _, c in images]}


def _effacer(ctx: Ctx, s: Source, code: str, motif: str) -> dict:
    db = ctx.db
    supprimer, vider, revisions, fiches = _bilan(ctx, s)
    derivees, codes = _issues(ctx, s), {o.code for o in supprimer}
    _effacer_lectures(ctx, {code} | codes)
    for o in vider:
        r = db.scalar(select(Revision).where(Revision.objet_id == o.id, Revision.rev == o.rev))
        garde = {k: getattr(r, k) for k in ("rev", "etat", "auteur_id", "auteur_origine", "origine", "case_revision", "cree_le")}
        auteur = r.donnees.get("auteur")
        db.execute(delete(Lien).where(Lien.objet_id == o.id))
        db.execute(delete(Revision).where(Revision.objet_id == o.id))
        db.expunge(r)
        o.titre, neutre = f"Décision vidée avec {code}", f"contenu effacé avec {code}"
        db.add(Revision(objet_id=o.id, **garde, motif=neutre, donnees={"objet": code, "avant": None, "apres": None, "motif": neutre, "consequences": "", "decision": "", "auteur": auteur}))
    _garder_mention_ia(ctx, revisions)
    for oid, rev in revisions:
        db.execute(delete(Lien).where(Lien.objet_id == oid, Lien.objet_rev == rev))
        db.execute(delete(Revision).where(Revision.objet_id == oid, Revision.rev == rev))
    sections_perdues = set()
    for o, donnees in fiches:
        sections_perdues |= {f"{o.code}#{k}" for k in "12345" if k not in donnees["sections"]}
        _reecrire_masquage(ctx, o, donnees, s, supprimer)
    nombres = dict(Counter(o.categorie for o in supprimer))
    for m in db.scalars(select(OperationMethode).where(OperationMethode.case_id == ctx.case.id)):
        restent = [x for x in m.sorties if x.split("#")[0] not in codes and x not in sections_perdues]
        if len(restent) < len(m.sorties) or codes & depot.codes_dans(m.motif) or code in depot.codes_dans(m.motif):
            etat = m.etat if restent and m.etat not in ("en_attente", "sans_objet") else "a_traiter"   # « sans objet » n'existe pas sans motif
            m.etat, m.motif, m.sorties = etat, "", restent
    db.flush()
    db.execute(delete(Objet).where(Objet.id.in_([o.id for o in supprimer])))
    for t in (Unite, Couverture, Acquisition):   # les extraits suivent les unités
        db.execute(delete(t).where(t.source_id == s.id))
    db.execute(delete(Extrait).where(Extrait.source_id == s.id))
    db.execute(update(Reserve).where(Reserve.source_id == s.id).values(motif=""))
    c = db.get(Contenu, s.contenu_id) if s.contenu_id else None
    s.contenu_id, s.titre, s.etat = None, "Pièce effacée", "efface"
    s.cote = s.producteur = s.date_document = s.langue = s.parent_id = s.precedente_id = None
    s.droit, s.transmissible, s.support = "indetermine", False, "efface"
    s.meta = {"effacement": {"motif": motif, "par": ctx.signature, "le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds")}}
    db.flush()
    partage = c is not None and db.scalar(select(Source.id).where(Source.contenu_id == c.id).limit(1)) is not None
    if c is not None and not partage:
        chemin = c.chemin
        db.delete(c)
        event.listen(db, "after_commit", lambda _: fichiers.effacer([chemin]), once=True)   # jamais avant : une annulation garderait la ligne sans ses octets
    db.execute(delete(Idempotence).where(Idempotence.portee.startswith(f"{ctx.case.id}:")))   # réponses mémorisées
    db.flush()
    ctx.oublier_droits()
    depot.avancer_revision(ctx)
    j = depot.journaliser(ctx, objet=code, avant="retire", apres="efface", motif=motif, consequences=f"{sum(nombres.values())} élément(s) dérivé(s) supprimé(s), {len(vider)} décision(s) vidée(s)", decision="effacement")
    if s.restreinte_a is None:   # la trace, sans contenu, reste lisible par le dossier
        db.execute(delete(Lien).where(Lien.cible_source == s.id, Lien.objet_id == select(Objet.id).where(Objet.case_id == ctx.case.id, Objet.code == j).scalar_subquery()))
    depot.auditer(db, "effacement", user=ctx.user, case=ctx.case, objet=code, correlation=ctx.correlation)
    return {"source": code, "etat": "efface", "decision": j, "elements_supprimes": nombres, "masquages_conserves": len(fiches), "decisions_videes": len(vider), "anciennes_revisions_supprimees": len(revisions),
            "pieces_derivees_conservees": derivees, "octets_partages": partage, "portee": PORTEE}


def _effacer_lectures(ctx: Ctx, codes: set[str]) -> None:
    """Lectures automatiques de la pièce : requêtes conservées, propositions, résultats et messages d'erreur."""
    db = ctx.db
    for t in db.scalars(select(Tache).where(Tache.case_id == ctx.case.id)):
        if codes & depot.codes_dans([t.lot, t.parametres, t.resultat]):
            db.execute(delete(Proposition).where(Proposition.tache_id == t.id))
            db.execute(delete(Manifeste).where(Manifeste.tache_id == t.id))
            db.execute(update(Tentative).where(Tentative.tache_id == t.id).values(erreur=None))
            t.resultat, t.motif, t.parametres = None, "Contenu effacé avec une pièce du lot.", {}
            if t.etat in ("planifie", "pret", "actif", "attente_entree", "a_revoir", "nouvelle_tentative", "pause", "rapprochement"):
                t.etat = "annule"
    for p in db.scalars(select(Proposition).where(Proposition.case_id == ctx.case.id)):
        if codes & depot.codes_dans([p.contenu, p.entree]):
            db.delete(p)
    db.flush()
    for x in db.scalars(select(Provisoire).where(Provisoire.case_id == ctx.case.id)):   # un élément provisoire peut en reprendre le texte sans que sa proposition la nomme
        if codes & depot.codes_dans(x.contenu):
            db.execute(delete(Proposition).where(Proposition.id == x.proposition_id))
    for x in db.scalars(select(Execution).where(Execution.case_id == ctx.case.id)):
        if codes & depot.codes_dans(x.plan):
            # Une question posée sur un lot peut reprendre le texte de chacune de ses pièces.
            options = {k: v for k, v in (x.plan.get("options") or {}).items() if k not in ("question", "question_lecture", "reperes")}
            faites = [{**d, "motif": "Motif effacé avec une pièce."} if codes & depot.codes_dans(d["motif"]) else d for d in x.plan.get("deja_faites") or []]
            suivant = x.plan.get("suivant")
            x.plan = {**x.plan, "options": options, "deja_faites": faites, "suivant": None if codes & depot.codes_dans(suivant) else suivant}
    db.flush()


# --- Durée de conservation -------------------------------------------------------------------------

def conservation(ctx: Ctx) -> dict:
    """Pièces au-delà de la durée fixée pour le dossier. Signalement seulement."""
    jours, res = (ctx.case.politiques or {}).get("conservation_jours"), []
    if jours:
        vis, limite = depot.sources_visibles(ctx), dt.datetime.now(dt.UTC) - dt.timedelta(days=jours)
        voit_tout = ctx.peut(droits.DECIDER)
        for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id, Source.cree_le < limite, Source.etat != "efface").order_by(Source.code)):
            if s.id in vis or (voit_tout and s.id not in ctx._secretes):
                res.append({"source": s.code, "etat": s.etat, "recue_le": s.cree_le.isoformat(), "echeance": (s.cree_le + dt.timedelta(days=jours)).isoformat()})
    return {"jours": jours, "depassees": res, "mention": "Simple signalement : rien n'est effacé sans une décision du responsable."}


def fixer_conservation(ctx: Ctx, jours: int | None, motif: str) -> dict:
    ctx.exiger(droits.ADMINISTRER)
    depot.verrouiller(ctx.db, ctx.case)
    avant = (ctx.case.politiques or {}).get("conservation_jours")
    ctx.case.politiques = {**{k: v for k, v in (ctx.case.politiques or {}).items() if k != "conservation_jours"}, **({"conservation_jours": jours} if jours else {})}
    depot.avancer_revision(ctx)
    depot.journaliser(ctx, objet=ctx.case.code, avant=avant, apres=jours, motif=motif, decision="durée de conservation")
    return conservation(ctx)


def reexaminer(ctx: Ctx, code: str) -> dict:
    """Relance la lecture d'une pièce en quarantaine, par exemple après une panne passagère du lecteur."""
    from .importer import indexer
    ctx.exiger(droits.DECIDER)
    depot.verrouiller(ctx.db, ctx.case)
    s = _toute(ctx, code)
    if s.etat != "quarantaine":
        raise Conflit(f"{code} n'est pas en quarantaine.", ref=code)
    indexer(ctx, s)
    ctx.db.flush()
    ctx.oublier_droits()
    depot.avancer_revision(ctx)
    depot.journaliser(ctx, objet=code, avant="quarantaine", apres=s.etat, motif="nouvelle lecture de la pièce")
    return {"source": code, "etat": s.etat, "avertissements": s.meta.get("avertissements", [])}


def nombre_indexe(ctx: Ctx, ids) -> tuple[int, int]:
    """(unités avec texte, unités encore sans lecture) dans les pièces données, à leur transcription courante."""
    base = (select(func.count()).select_from(Unite).join(Source, (Source.id == Unite.source_id) & (Source.transcription_rev == Unite.transcription_rev))
            .where(Source.id.in_(ids)))
    non_lue = (Unite.moteur == "aucun") | Unite.illisible
    return ctx.db.scalar(base.where(~non_lue)) or 0, ctx.db.scalar(base.where(non_lue)) or 0
