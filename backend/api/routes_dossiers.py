"""Dossiers, membres, pièces, passages, objets citables, réserves, révisions et impacts."""
from __future__ import annotations

import datetime as dt
import json
import zoneinfo
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from backend.api.commun import Administration, Cle, Db, Decision, Ecriture, Lecture, Utilisateur, idempotent
from backend.documents import importer as imp
from backend.domain import tests_geles
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Introuvable, Invalide
from backend.storage import depot, fichiers
from backend.storage.models import Acquisition, Case, CaseMember, Contenu, Evenement, Reserve, Source, Unite, User

router = APIRouter(tags=["dossiers"])

CATEGORIES = {"assertions": "A", "families": "G", "events-list": "E", "discrepancies": "D", "hypotheses": "H", "tests": "T",
              "decisions": "J", "calculations": "CALC", "entities": "ENT", "scenes": "SCENE", "exhibits": "OBJ", "interviews": "ENTR"}


class DossierNouveau(BaseModel):
    pseudonyme: str = Field(min_length=1, max_length=200)
    question: str = ""
    fictif: bool = False
    langue: str = "fr"
    juridiction: str | None = None
    fuseau: str | None = None
    date_arret: dt.date | None = None
    mode_traitement: Literal["local", "distant"] = "local"


class DossierModif(BaseModel):
    question: str | None = None
    juridiction: str | None = None
    fuseau: str | None = None
    date_arret: dt.date | None = None
    mode_traitement: Literal["local", "distant"] | None = None
    politiques: dict | None = None
    revision_base: int


def _dossier(c: Case, role: str) -> dict:
    return {"id": str(c.id), "code": c.code, "pseudonyme": c.pseudonyme, "question": c.question, "fictif": c.fictif, "langue": c.langue,
            "juridiction": c.juridiction, "fuseau": c.fuseau, "date_arret": c.date_arret.isoformat() if c.date_arret else None,
            "mode_traitement": c.mode_traitement, "politiques": c.politiques, "revision": c.revision, "role": role, "cree_le": c.cree_le.isoformat()}


def _fuseau(f: str | None) -> None:
    if f and f not in zoneinfo.available_timezones():
        raise Invalide("Fuseau horaire inconnu.", champ="fuseau")


@router.get("/cases")
def dossiers(db: Db, user: Utilisateur) -> list[dict]:
    q = select(Case, CaseMember.role).join(CaseMember, CaseMember.case_id == Case.id).where(CaseMember.user_id == user.id).order_by(Case.cree_le.desc())
    return [_dossier(c, r) for c, r in db.execute(q)]


@router.post("/cases", status_code=201)
def creer(d: DossierNouveau, db: Db, user: Utilisateur) -> dict:
    _fuseau(d.fuseau)
    from sqlalchemy import text
    db.execute(text("select pg_advisory_xact_lock(731)"))
    n = (db.scalar(select(func.count()).select_from(Case)) or 0) + 1
    while db.scalar(select(Case.id).where(Case.code == f"DOS-{n:04d}")):
        n += 1
    c = Case(code=f"DOS-{n:04d}", cree_par=user.id, politiques={}, **d.model_dump())
    db.add(c)
    db.flush()
    db.add(CaseMember(case_id=c.id, user_id=user.id, role="responsable"))
    db.flush()
    ctx = Ctx(db, c, user, "responsable")
    depot.journaliser(ctx, objet=c.code, avant=None, apres="ouvert", motif="ouverture du dossier")
    return _dossier(c, "responsable")


@router.get("/cases/{case}")
def dossier(ctx: Lecture) -> dict:
    return _dossier(ctx.case, ctx.role)


@router.patch("/cases/{case}")
def modifier(d: DossierModif, ctx: Administration) -> dict:
    depot.verrouiller(ctx.db, ctx.case)
    if d.revision_base != ctx.case.revision:
        raise Conflit("Le dossier a changé depuis votre lecture.", courant=_dossier(ctx.case, ctx.role))
    _fuseau(d.fuseau)
    ch = d.model_dump(exclude_none=True, exclude={"revision_base"})
    avant = {k: getattr(ctx.case, k) for k in ch}
    for k, v in ch.items():
        setattr(ctx.case, k, v)
    depot.avancer_revision(ctx)
    depot.journaliser(ctx, objet=ctx.case.code, avant=json.loads(json.dumps(avant, default=str)), apres=json.loads(json.dumps(ch, default=str)),
                      motif="cadre du dossier modifié")
    return _dossier(ctx.case, ctx.role)


class Membre(BaseModel):
    login: str
    role: Literal["responsable", "analyste", "relecteur", "consultation", "service"]


@router.get("/cases/{case}/members")
def membres(ctx: Lecture) -> list[dict]:
    q = select(User, CaseMember.role).join(CaseMember, CaseMember.user_id == User.id).where(CaseMember.case_id == ctx.case.id).order_by(User.login)
    return [{"id": str(u.id), "login": u.login, "nom": u.nom, "role": r} for u, r in ctx.db.execute(q)]


@router.put("/cases/{case}/members")
def attribuer(m: Membre, ctx: Administration) -> list[dict]:
    u = ctx.db.scalar(select(User).where(User.login == m.login.strip().lower()))
    if u is None:
        raise Introuvable("Compte introuvable.")
    x = ctx.db.get(CaseMember, (ctx.case.id, u.id))
    _garder_un_responsable(ctx, u, m.role)
    if x:
        x.role = m.role
    else:
        ctx.db.add(CaseMember(case_id=ctx.case.id, user_id=u.id, role=m.role))
    ctx.db.flush()
    depot.auditer(ctx.db, "membre_attribue", user=ctx.user, case=ctx.case, objet=f"{u.login}:{m.role}")
    return membres(ctx)


@router.delete("/cases/{case}/members/{login}")
def retirer(login: str, ctx: Administration) -> list[dict]:
    u = ctx.db.scalar(select(User).where(User.login == login.lower()))
    x = ctx.db.get(CaseMember, (ctx.case.id, u.id)) if u else None
    if x is None:
        raise Introuvable("Ce compte n'est pas membre.")
    _garder_un_responsable(ctx, u, None)
    ctx.db.delete(x)
    ctx.db.flush()
    depot.auditer(ctx.db, "membre_retire", user=ctx.user, case=ctx.case, objet=u.login)
    return membres(ctx)


def _garder_un_responsable(ctx: Ctx, u: User, role: str | None) -> None:
    autres = ctx.db.scalar(select(func.count()).select_from(CaseMember).where(
        CaseMember.case_id == ctx.case.id, CaseMember.role == "responsable", CaseMember.user_id != u.id))
    if role != "responsable" and not autres:
        raise Invalide("Le dossier doit garder au moins un responsable.")


# --- Pièces ----------------------------------------------------------------------------------------

def presenter_source(ctx: Ctx, s: Source) -> dict:
    codes = {x.id: x.code for x in ctx.db.scalars(select(Source).where(Source.id.in_([i for i in (s.parent_id, s.precedente_id) if i])))}
    c = ctx.db.get(Contenu, s.contenu_id) if s.contenu_id else None
    return {"code": s.code, "titre": s.titre, "support": s.support, "etat": s.etat, "cote": s.cote, "producteur": s.producteur,
            "date_document": s.date_document, "langue": s.langue, "droit": s.droit, "transmissible": s.transmissible,
            "nature_version": s.nature_version, "parent": codes.get(s.parent_id), "precedente": codes.get(s.precedente_id),
            "transcription_rev": s.transcription_rev, "meta": s.meta, "restreinte": s.restreinte_a is not None,
            "sha256": c.sha256 if c else None, "taille": c.taille if c else None, "mime": c.mime if c else None,
            "acquisitions": ctx.db.scalar(select(func.count()).select_from(Acquisition).where(Acquisition.source_id == s.id))}


@router.get("/cases/{case}/sources")
def sources(ctx: Lecture) -> dict:
    vis = depot.sources_visibles(ctx)
    ss = ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code))
    # Une pièce réservée n'apparaît que par son code R, sans titre ni nom de fichier.
    res = ctx.db.scalars(select(Reserve).where(Reserve.case_id == ctx.case.id).order_by(Reserve.code))
    return {"sources": [presenter_source(ctx, s) for s in ss if s.id in vis],
            "reserves": [{"code": r.code, "etat": r.etat, "test": r.test_code,
                          "source": ctx.db.get(Source, r.source_id).code if r.etat == "revelee" else None} for r in res]}


@router.post("/cases/{case}/imports", status_code=201)
def importer(ctx: Ecriture, cle: Cle, fichier: Annotated[UploadFile, File()], infos: Annotated[str, Form()] = "{}") -> dict:
    """`infos` : JSON des métadonnées (titre, droit, parent, precedente, reserver…)."""
    try:
        d = json.loads(infos)
        permis = set(imp.Depot.__dataclass_fields__) - {"nom", "cle"}
        if not isinstance(d, dict) or set(d) - permis:
            raise ValueError
    except ValueError:
        raise Invalide("Métadonnées d'import invalides.") from None
    return imp.importer(ctx, fichier.file, imp.Depot(nom=fichier.filename or "sans nom", cle=cle, **d))


@router.get("/cases/{case}/sources/{source}")
def piece(source: str, ctx: Lecture) -> dict:
    s = depot.source(ctx, source)
    acq = ctx.db.scalars(select(Acquisition).where(Acquisition.source_id == s.id).order_by(Acquisition.cree_le))
    return {**presenter_source(ctx, s), "remises": [{"nom": a.nom_fichier, "detenteur": a.detenteur, "provenance": a.provenance,
                                                    "le": a.cree_le.isoformat()} for a in acq]}


@router.get("/cases/{case}/sources/{source}/original")
def original(source: str, ctx: Lecture) -> FileResponse:
    s = depot.source(ctx, source)
    c = ctx.db.get(Contenu, s.contenu_id)
    # Affichage direct pour les seuls types passifs ; tout le reste se télécharge.
    passif = c.mime in ("application/pdf", "image/png", "image/jpeg", "audio/x-wav", "audio/wav", "video/mp4")
    return FileResponse(fichiers.ouvrir(c.chemin), media_type=c.mime if passif else "application/octet-stream",
                        filename=s.code, content_disposition_type="inline" if passif else "attachment")


@router.get("/cases/{case}/sources/{source}/units")
def unites(source: str, ctx: Lecture, rev: int | None = None, depuis: Annotated[int, Query(ge=0)] = 0,
           limite: Annotated[int, Query(ge=1, le=500)] = 200, type: str | None = None) -> dict:
    s = depot.source(ctx, source)
    q = select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == (rev or s.transcription_rev), Unite.numero > depuis)
    if type:
        q = q.where(Unite.type == type)
    us = list(ctx.db.scalars(q.order_by(Unite.numero, Unite.type).limit(limite)))
    return {"source": s.code, "rev": rev or s.transcription_rev, "suite": us[-1].numero if len(us) == limite else None,
            "unites": [{"type": u.type, "numero": u.numero, "repere": u.repere, "texte": u.texte, "moteur": u.moteur, "confiance": u.confiance,
                        "illisible": u.illisible, "geometrie": u.geometrie} for u in us]}


class Selection(BaseModel):
    ref: str
    texte: str | None = None
    zone: dict | None = None


@router.post("/cases/{case}/sources/{source}/spans", status_code=201)
def extrait(source: str, sel: Selection, ctx: Ecriture) -> dict:
    if not sel.ref.startswith(source):
        raise Invalide("La référence ne vise pas cette pièce.")
    ex = depot.citer(ctx, sel.ref, sel.texte, sel.zone)
    return {"ref": ex.ref, "texte": ex.texte}


@router.get("/cases/{case}/citation")
def citation(ref: str, ctx: Lecture) -> dict:
    """Rouvre le passage avec son contexte immédiat et les éléments qui s'en servent."""
    from backend.storage.models import Extrait, Lien, Objet
    ex = ctx.db.scalar(select(Extrait).where(Extrait.case_id == ctx.case.id, Extrait.ref == ref))
    if ex is None:
        ex = depot.citer(ctx, ref)
    if ex.source_id not in depot.sources_visibles(ctx):
        raise Introuvable("Passage introuvable ou non accessible.")
    a, b = ctx.db.get(Unite, ex.unite_debut), ctx.db.get(Unite, ex.unite_fin)
    voisins = ctx.db.scalars(select(Unite).where(Unite.source_id == ex.source_id, Unite.transcription_rev == ex.transcription_rev, Unite.type == a.type,
                                                 Unite.numero.between(a.numero - 3, b.numero + 3)).order_by(Unite.numero))
    masques = depot.objets_masques(ctx)
    usages = [o.code for o in ctx.db.scalars(select(Objet).join(Lien, (Lien.objet_id == Objet.id) & (Lien.objet_rev == Objet.rev))
                                             .where(Lien.cible_extrait == ex.id).distinct()) if o.id not in masques]
    s = ctx.db.get(Source, ex.source_id)
    return {"ref": ex.ref, "source": s.code, "titre": s.titre, "rev": ex.transcription_rev, "transcription_courante": s.transcription_rev,
            "texte": ex.texte, "debut": ex.debut, "fin": ex.fin, "zone": ex.zone, "usages": sorted(usages),
            "contexte": [{"repere": u.repere, "numero": u.numero, "texte": u.texte, "cite": a.numero <= u.numero <= b.numero} for u in voisins]}


# --- Objets citables -------------------------------------------------------------------------------

def presenter_objet(v: depot.Vue) -> dict:
    o = v.objet
    return {"code": o.code, "categorie": o.categorie, "module": o.module, "titre": o.titre, "etat": o.etat, "rev": v.revision.rev,
            "rev_courante": o.rev, "a_reexaminer": o.a_reexaminer, "motif_reexamen": o.motif_reexamen, "origine": v.revision.origine,
            "donnees": {k: x for k, x in v.donnees.items() if k != "chemin"}, "modifie_le": v.revision.cree_le.isoformat()}


def _liste(cat: str):
    def f(ctx: Lecture, depuis: Annotated[int, Query(ge=0)] = 0, limite: Annotated[int, Query(ge=1, le=500)] = 200, etat: str | None = None) -> dict:
        vs = depot.lister(ctx, cat, etat=etat)
        return {"total": len(vs), "elements": [presenter_objet(v) for v in vs[depuis:depuis + limite]]}
    return f


for _chemin, _cat in CATEGORIES.items():
    router.add_api_route(f"/cases/{{case}}/{_chemin}", _liste(_cat), methods=["GET"], name=f"liste_{_cat}", operation_id=f"liste_{_cat}")


@router.get("/cases/{case}/objects/{code}")
def objet(code: str, ctx: Lecture, rev: int | None = None) -> dict:
    return {**presenter_objet(depot.objet(ctx, code, rev=rev)), "dependances": depot.dependances(ctx, code)}


@router.get("/cases/{case}/objects/{code}/revisions")
def revisions_objet(code: str, ctx: Lecture) -> list[dict]:
    noms = {u.id: u.nom for u in ctx.db.scalars(select(User))}
    return [{"rev": r.rev, "etat": r.etat, "motif": r.motif, "origine": r.origine, "auteur": noms.get(r.auteur_id), "le": r.cree_le.isoformat(),
             "donnees": {k: x for k, x in r.donnees.items() if k != "chemin"}} for r in depot.historique(ctx, code)]


class RevisionObjet(BaseModel):
    donnees: dict
    rev_base: int
    etat: str | None = None
    motif: str = Field(min_length=3)


@router.post("/cases/{case}/objects/{code}/revisions", status_code=201)
def reviser(code: str, r: RevisionObjet, ctx: Ecriture) -> dict:
    v = depot.objet(ctx, code)
    if v.objet.categorie in ("J", "CALC", "MOD", "EXP"):
        raise Invalide("Cet élément ne se modifie pas directement.")
    if v.objet.categorie == "T" and r.etat == "gele":
        raise Invalide("Le gel passe par son action dédiée.")
    return presenter_objet(depot.reviser(ctx, code, r.donnees, rev_base=r.rev_base, etat=r.etat, motif=r.motif))


class Gel(BaseModel):
    rev_base: int | None = None


@router.post("/cases/{case}/tests/{test}/freeze")
def geler(test: str, g: Gel, ctx: Decision, cle: Cle) -> dict:
    return idempotent(ctx, f"gel:{test}", cle, lambda: tests_geles.geler(ctx, test, g.rev_base))


@router.post("/cases/{case}/holds/{hold}/release")
def reveler(hold: str, ctx: Decision, cle: Cle) -> dict:
    return idempotent(ctx, f"revelation:{hold}", cle, lambda: imp.reveler(ctx, hold))


@router.get("/cases/{case}/impacts")
def impacts(ctx: Lecture, ref: str | None = None) -> dict:
    """Sans `ref` : éléments à réexaminer. Avec `ref` (S001, A003…) : ce qui dépend de cet élément."""
    from backend.storage.models import Objet
    masques = depot.objets_masques(ctx)
    if ref is None:
        os = ctx.db.scalars(select(Objet).where(Objet.case_id == ctx.case.id, Objet.a_reexaminer).order_by(Objet.code))
    else:
        kw = {"source_id": depot.source(ctx, ref).id} if ref[:1] == "S" and ref[1:].isdigit() else {"objet_id": depot.objet(ctx, ref).objet.id}
        os = [ctx.db.get(Objet, i) for i in depot.descendants(ctx, **kw)]
    return {"elements": [{"code": o.code, "categorie": o.categorie, "titre": o.titre, "etat": o.etat, "a_reexaminer": o.a_reexaminer,
                          "motif": o.motif_reexamen} for o in os if o.id not in masques and o.categorie != "J"]}


@router.get("/cases/{case}/revisions")
def revisions(ctx: Lecture, depuis: int = 0, limite: Annotated[int, Query(ge=1, le=500)] = 100) -> dict:
    """Journal des décisions J, du plus récent au plus ancien."""
    js = sorted(depot.lister(ctx, "J"), key=lambda v: -int(v.code[1:]))
    return {"revision": ctx.case.revision, "total": len(js),
            "decisions": [{"code": v.code, "le": v.revision.cree_le.isoformat(), "case_revision": v.revision.case_revision, **v.donnees}
                          for v in js[depuis:depuis + limite]]}


@router.get("/cases/{case}/events")
def evenements(ctx: Lecture, apres: int = 0) -> list[dict]:
    caches = depot.codes_masques(ctx)
    q = select(Evenement).where(Evenement.case_id == ctx.case.id, Evenement.id > apres).order_by(Evenement.id).limit(500)
    return [x for e in ctx.db.scalars(q) if (x := presenter_evenement(e, caches)) is not None]


def presenter_evenement(e: Evenement, caches: set[str]) -> dict | None:
    """Un événement qui vise un élément masqué n'est pas montré ; une liste de codes est filtrée."""
    d = dict(e.donnees)
    if any(isinstance(v, str) and v.split("#")[0] in caches for v in d.values()):
        return None
    for k, v in d.items():
        if isinstance(v, list):
            d[k] = [x for x in v if x not in caches]
    return {"id": e.id, "type": e.type, "donnees": d, "le": e.cree_le.isoformat()}
