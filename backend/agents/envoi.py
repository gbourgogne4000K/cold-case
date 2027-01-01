"""Conditions d'une destination distante : politique du dossier, droits, pièces transmissibles, aperçu exact, accord explicite.

Tout est revérifié au moment de l'envoi. Une seule condition manquante arrête la tâche ; aucune pièce n'est retirée en silence.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, Interdit, Invalide
from backend.storage import depot
from backend.storage.base import transaction
from backend.storage.models import (
    CaseMember,
    CorrespondanceIdentite,
    Execution,
    Source,
    Tache,
    TermeExamine,
    User,
)

from . import contexte, images, masquage, reperage
from .fournisseurs import reglage

PASSAGES_MAX = 5   # passages montrés par terme
TRANSMISSIBLES = frozenset({"public", "autorise", "extrait"})


def refus_dossier(ctx: Ctx, fournisseur: str) -> list[str]:
    res = []
    if ctx.case.mode_traitement != "distant":
        res.append("Le dossier est en traitement local : aucun envoi n'est permis.")
    admis = ctx.case.politiques.get("fournisseurs_autorises")
    if admis is not None and fournisseur not in admis:
        res.append(f"La politique du dossier n'autorise pas {fournisseur}.")
    if ctx.case.politiques.get("plafond_monetaire") is not None and not reglage(ctx.db, fournisseur).get("tarif"):
        res.append("Le dossier impose un plafond monétaire et le tarif est inconnu : le plafond ne peut pas être vérifié.")
    return res


def refus_pieces(ctx: Ctx, codes) -> list[dict]:
    """Une pièce invisible ou inconnue donne la même réponse. Un droit indéterminé bloque."""
    res, vis = [], depot.sources_visibles(ctx)
    for c in sorted(set(codes)):
        s = ctx.db.scalar(select(Source).where(Source.case_id == ctx.case.id, Source.code == c).execution_options(populate_existing=True))
        if s is None or s.id not in vis:
            res.append({"source": c, "motif": "non accessible"})
        elif s.droit not in TRANSMISSIBLES:
            res.append({"source": c, "motif": f"droit d'usage « {s.droit} »"})
        elif not s.transmissible:
            res.append({"source": c, "motif": "transmission non autorisée"})
    return res


# --- Noms et identifiants restés en clair ------------------------------------------------------------

def textes(c: contexte.Contexte) -> list[tuple[str, str]]:
    """Tout ce que la requête contient du dossier, avec l'endroit d'où cela vient. Le reste est écrit par le serveur."""
    res = [(p.ref, p.texte) for p in c.passages] + [("question", c.contrat["question"]), ("branche", c.contrat["branch"])]
    for k, v in c.donnees.items():
        if k != "passages":
            res += [(x.get("source") or x.get("code") or k if isinstance(x, dict) else k, t) for x in (v if isinstance(v, list) else [v]) for t in depot.textes_de(x)]
    return res


def examines(db: Session, case_id) -> set[str]:
    return set(db.scalars(select(TermeExamine.terme).where(TermeExamine.case_id == case_id)))


def restes(ctx: Ctx, ts: list[tuple[str, str]], masques: masquage.Masques) -> list[reperage.Terme]:
    """Termes probables ni codés ni déclarés sans donnée personnelle. Vide pour un dossier fictif."""
    return [] if ctx.case.fictif else reperage.reperer(ts, examines(ctx.db, ctx.case.id), [v for v, _ in masques.identites])


def phrase(n: int) -> str:
    return f"{n} nom ou identifiant reste à traiter avant l'envoi." if n == 1 else f"{n} noms ou identifiants restent à traiter avant l'envoi."


def source_de(ref: str) -> str | None:
    """Pièce dont vient un repère, ou None pour un objet du registre ou la question."""
    c = ref.split("@")[0]
    return c if c[:1] == "S" and c[1:].isdigit() else None


def montrables(ctx: Ctx, termes: list[reperage.Terme]) -> list[dict]:
    """Les termes pour qui les lit : le responsable seul, et seulement là où il peut lire. Un objet du registre suit les mêmes droits."""
    if droits.DECIDER not in droits.PERMISSIONS.get(ctx.role, ()):
        return []
    vis = depot.sources_visibles(ctx)
    codes = set(ctx.db.scalars(select(Source.code).where(Source.case_id == ctx.case.id, Source.id.in_(vis))))
    caches = depot.codes_masques(ctx)
    res = []
    for t in termes:
        lus = [p for p in t.passages if not p.get("cache") and (source_de(p["ref"]) in codes if source_de(p["ref"]) else p["ref"] not in caches)]
        if lus:
            res.append({"terme": t.affiche, "genre": t.genre, "nombre": len(lus), "passages": lus[:PASSAGES_MAX]})
    connus = [(v, c.split(masquage.SUITE)[0]) for v, c in ctx.db.execute(select(CorrespondanceIdentite.valeur, CorrespondanceIdentite.code)
                                                                        .where(CorrespondanceIdentite.case_id == ctx.case.id).order_by(CorrespondanceIdentite.code))]
    codes = reperage.proposer([(x["terme"], x["genre"]) for x in res], connus)
    return [x | {"code_propose": codes[x["terme"]]} for x in res]


def garder(case_id, masques: masquage.Masques):
    """Ce qui retourne au modèle en cours de tâche passe le même contrôle que la requête. Un nom nouveau dans une réponse d'outil arrête la tâche ;
    dans un message d'erreur ou de correction, écrit par le serveur, il est retiré et la phrase suffit."""
    def retirer(v, ts):
        if isinstance(v, str):
            for t in ts:
                for m in reversed(list(reperage.motif_nom(t.affiche).finditer(reperage.sans_accent(v)))):
                    v = v[:m.start()] + masquage.MASQUE + v[m.end():]
            return v
        return {k: retirer(x, ts) for k, x in v.items()} if isinstance(v, dict) else v

    def regarder(v):
        with transaction() as db:
            vus = examines(db, case_id)
        ts = reperage.reperer([("outil", t) for t in depot.textes_de(v)], vus, [x for x, _ in masques.identites])
        if not ts:
            return v
        if isinstance(v, str) or v.get("ok") is False:
            return retirer(v, sorted(ts, key=lambda x: -len(x.affiche)))
        raise Interdit(f"Une réponse d'outil n'est pas partie : {phrase(len(ts))} Un responsable les trouve dans « Noms à protéger ».")
    return regarder


def _taches(ctx: Ctx, run: Execution) -> list[Tache]:
    ts = [t for t in ctx.db.scalars(select(Tache).where(Tache.run_id == run.id, Tache.genre == "agent").order_by(Tache.code)) if t.parametres.get("distant")]
    # Une fois l'exécution lancée, seul ce qui attend encore un accord se relit : ce qui est déjà parti ne repart pas.
    return ts if run.etat == "planifie" else [t for t in ts if t.etat == "attente_entree"] or ts


def accord_etude(run: Execution, lot: list[dict]) -> bool:
    """L'accord couvre toute l'étude : mêmes pièces, aux mêmes versions, et ce que les agents en ont tiré. Une image n'est couverte que si elle a été montrée."""
    e = (run.plan.get("accord") or {}).get("etude")
    return bool(e) and {x["image"] for x in images.du_lot(lot)} <= set(e.get("images", ())) and {f"{x['source']}@{x['rev']}" for x in lot if "source" in x} <= set(e["pieces"])


def _lisible(ctx: Ctx, t: Tache) -> bool:
    """La requête est construite avec les droits de qui a lancé. Un autre lecteur ne la voit que s'il a accès à tout le lot."""
    vis = depot.sources_visibles(ctx)
    codes = set(ctx.db.scalars(select(Source.code).where(Source.case_id == ctx.case.id, Source.id.in_(vis))))
    return contexte.sources_du_lot(t.lot) <= codes and not ({x["objet"] for x in t.lot if "objet" in x} & depot.codes_masques(ctx))


def apercu(ctx: Ctx, run: Execution) -> dict:
    """Requête complète de chaque tâche distante, telle qu'elle partirait maintenant."""
    lignes, tous = [], {}
    for t in _taches(ctx, run):
        c = contexte.ouvrir(ctx.db, t, run)
        refus = [{"source": None, "motif": m} for m in [*refus_dossier(c, t.parametres["fournisseur"]), *contexte.perimes(c, t.lot)]] + refus_pieces(c, contexte.sources_du_lot(t.lot))
        refus += images.refus(c, t.lot) if not refus else []
        x = None if refus else contexte.construire(c, t, run)
        lisible = _lisible(ctx, t)
        if x and (ts := restes(c, textes(x), x.masques)):
            refus.append({"source": None, "motif": phrase(len(ts))})
            for r in ts:   # le même terme, lu dans plusieurs tâches, ne se traite qu'une fois
                y = tous.setdefault(r.reduit, reperage.Terme(r.affiche, r.reduit, r.genre))
                y.passages += [q for p in r.passages if (q := p if lisible or source_de(p["ref"]) else p | {"cache": True}) not in y.passages]
        if x and not lisible:
            refus.append({"source": None, "motif": "Une partie de ce contenu ne vous est pas accessible : vous ne pouvez ni le lire ni en autoriser l'envoi."})
            vu = None
        else:
            vu = x
        lignes.append({"tache": t.code, "role": t.role, "destination": t.parametres["fournisseur"], "modele": t.parametres.get("modele"), "refus": refus,
                       "empreinte": x.empreinte() if x and not refus else None, "fragments": [{"ref": p.ref, "montre": p.alias, "texte": p.texte} for p in vu.passages] if vu else [],
                       "images": images.montrer(vu.images) if vu else [], "substitutions": x.masques.appliques if x else 0, "requete": vu.requete() if vu else None})
    return {"run": run.code, "envois": lignes, "mention_images": images.MENTION if any(x["images"] for x in lignes) else None, "envoyable": bool(lignes) and not any(x["refus"] for x in lignes),
            "a_traiter": {"nombre": len(tous), "termes": montrables(ctx, sorted(tous.values(), key=lambda x: (-len(x.passages), x.reduit)))},
            "empreinte": contexte.empreinte([[x["tache"], x["empreinte"]] for x in lignes]), "accord": run.plan.get("accord")}


def accorder(ctx: Ctx, run: Execution, empreinte: str, *, etude: bool = False) -> dict:
    """L'accord porte sur l'empreinte de ce qui a été montré. Un contenu différent en demandera un autre."""
    ctx.exiger(droits.EXPORTER)
    a = apercu(ctx, run)
    if not a["envois"]:
        raise Invalide("Cette exécution n'envoie rien à l'extérieur.")
    if not a["envoyable"]:
        raise Interdit("L'envoi n'est pas permis.", refus=[{"tache": x["tache"], **r} for x in a["envois"] for r in x["refus"]])
    if empreinte != a["empreinte"]:
        raise Conflit("Le contenu a changé depuis l'aperçu. Relisez-le avant d'accorder l'envoi.", empreinte=a["empreinte"])
    run.plan = {**run.plan, "accord": {"par": str(ctx.user.id), "nom": ctx.user.nom, "le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
                                       "empreintes": {**(run.plan.get("accord") or {}).get("empreintes", {}), **{x["tache"]: x["empreinte"] for x in a["envois"]}},
                                       **({"etude": {"pieces": sorted({f"{y['source']}@{y['rev']}" for t in _taches(ctx, run) for y in t.lot if "source" in y}),
                                                     "images": sorted({y["image"] for t in _taches(ctx, run) for y in images.du_lot(t.lot)})}} if etude
                                          else {k: v for k, v in (run.plan.get("accord") or {}).items() if k == "etude"})}}
    depot.auditer(ctx.db, "envoi_accorde", user=ctx.user, case=ctx.case, objet=run.code, politique="distant-v1", correlation=ctx.correlation)
    ctx.db.flush()
    return a | {"accord": run.plan["accord"]}


def controler_depart(ctx: Ctx, run: Execution, t: Tache, c: contexte.Contexte) -> None:
    """Dernier contrôle avant chaque appel distant."""
    if r := refus_dossier(ctx, t.parametres["fournisseur"]):
        raise Interdit(r[0])
    if p := refus_pieces(ctx, contexte.sources_du_lot(t.lot)):
        raise Interdit("Envoi refusé : " + " ; ".join(f"{x['source']}, {x['motif']}" for x in p) + ".")
    if r := images.refus(ctx, t.lot, c.masques):
        raise Interdit("Envoi refusé : " + " ; ".join(f"{x['source']}, {x['motif']}" for x in r) + ".")
    if ts := restes(ctx, textes(c), c.masques):   # le nombre seul : ce motif est lu par tous les membres
        raise Interdit(f"Envoi refusé : {phrase(len(ts))} Un responsable les trouve dans « Noms à protéger ».")
    accord = run.plan.get("accord")
    if not accord:
        raise Interdit("Aucun accord d'envoi n'a été donné pour cette exécution.")
    u = ctx.db.get(User, accord["par"], populate_existing=True)
    role = ctx.db.scalar(select(CaseMember.role).where(CaseMember.case_id == ctx.case.id, CaseMember.user_id == u.id)) if u and u.actif else None
    if droits.EXPORTER not in droits.PERMISSIONS.get(role, ()):
        raise Interdit("La personne qui a accordé l'envoi n'a plus ce droit.")
    if t.parametres.get("etude") and accord_etude(run, t.lot):
        return   # accord donné pour toute l'étude, sur ces pièces
    if accord["empreintes"].get(t.code) != c.empreinte():
        raise Interdit("Le contenu à envoyer diffère de celui qui a été accordé.")
