"""Rapport interne et représentation JSON exhaustive, limités à ce que l'utilisateur peut voir."""
from __future__ import annotations

import datetime as dt
import json

from sqlalchemy import select

from backend.domain.contexte import Ctx
from backend.modules import cadre
from backend.storage import depot
from backend.storage.models import Couverture, Lien, Objet, Revision, Source, Unite

from . import expurgation, exports


def sources_citees(ctx: Ctx) -> list[str]:
    """L'export dépend de chaque pièce visible : en retirer une le périme."""
    vis = depot.sources_visibles(ctx)
    return [s.code for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)) if s.id in vis]


def exhaustif(ctx: Ctx) -> bytes:
    vis, masques, masquees = depot.sources_visibles(ctx), depot.objets_masques(ctx), depot.revisions_masquees(ctx)
    codes = {}
    d: dict = {"format": "coldcase-export/1", "dossier": {"code": ctx.case.code, "question": ctx.case.question, "fuseau": ctx.case.fuseau, "langue": ctx.case.langue, "revision": ctx.case.revision, "fictif": ctx.case.fictif},
               "cree_le": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "pieces": [], "objets": [], "liens": [], "operations": []}
    for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)):
        if s.id not in vis:
            continue
        codes[s.id] = s.code
        d["pieces"].append({"code": s.code, "titre": s.titre, "cote": s.cote, "etat": s.etat, "droit": s.droit, "transcription_rev": s.transcription_rev, "nature_version": s.nature_version,
                            "unites": [{"rev": u.transcription_rev, "type": u.type, "numero": u.numero, "repere": u.repere, "texte": u.texte, "moteur": u.moteur, "illisible": u.illisible}
                                       for u in ctx.db.scalars(select(Unite).where(Unite.source_id == s.id).order_by(Unite.transcription_rev, Unite.type, Unite.numero))],
                            "couverture": [{"unite": c.unite, "etat": c.etat, "plage": [str(c.debut), str(c.fin)], "automatique": c.automatique} for c in ctx.db.scalars(select(Couverture).where(Couverture.source_id == s.id))]})
    os = [o for o in ctx.db.scalars(select(Objet).where(Objet.case_id == ctx.case.id).order_by(Objet.categorie, Objet.code)) if o.id not in masques]
    codes |= {o.id: o.code for o in os}
    ia = depot.EtiquettesIA(ctx)
    for o in os:
        d["objets"].append({"code": o.code, "categorie": o.categorie, "module": o.module, "titre": o.titre, "etat": o.etat, "a_reexaminer": o.a_reexaminer, "ia": ia.de(o),
                            "revisions": [{"rev": r.rev, "etat": r.etat, "origine": r.origine, "motif": r.motif, "le": r.cree_le.isoformat(), "donnees": {k: v for k, v in r.donnees.items() if k not in exports.INTERNES}}
                                          for r in ctx.db.scalars(select(Revision).where(Revision.objet_id == o.id).order_by(Revision.rev)) if (o.id, r.rev) not in masquees]})
    for li in ctx.db.scalars(select(Lien).where(Lien.case_id == ctx.case.id)):
        cible = li.cible_objet or li.cible_source
        if li.objet_id in codes and cible in codes and (li.objet_id, li.objet_rev) not in masquees:
            d["liens"].append({"de": codes[li.objet_id], "rev": li.objet_rev, "vers": codes[cible], "vers_rev": li.cible_rev, "nature": li.nature})
    d["operations"] = [{k: e[k] for k in ("operation", "etat", "motif", "sorties", "ia")} for e in [*cadre.etats(ctx).values(), *cadre.etats(ctx, annexe=True).values()] if e["etat"] != "a_traiter"]
    from backend.agents import reconnaissance
    d["reconnaissance"] = reconnaissance.marques(ctx)
    return json.dumps(d, ensure_ascii=False, indent=1).encode()


def _ia(v: depot.Vue) -> str:
    return f" [{depot.IA[v.ia]}]" if v.ia else ""


def composer(ctx: Ctx) -> list[tuple[str, str]]:
    """Chaque conclusion avec son état, ses repères, ses réserves, sa meilleure objection, la prochaine vérification et sa date."""
    p: list[tuple[str, str]] = [("titre", f"Rapport interne {ctx.case.code}"), ("texte", f"Révision {ctx.case.revision}, établi le {dt.date.today():%d/%m/%Y}. Accès restreint. Question : {ctx.case.question or 'non renseignée'}")]
    from backend.agents import reconnaissance
    if (signal := reconnaissance.marques(ctx))["signal"]:
        p.append(("texte", f"ATTENTION. {signal['phrase']} Passages : {', '.join(signal['passages']) or 'non précisés'}. Éléments touchés : {', '.join(signal['elements']) or 'aucun n’est encore validé'}."))
    for art in cadre.artefacts(ctx, "M51"):
        o = art.vue.objet
        p.append(("titre", f"{art.code}, révision {o.rev}, {art.vue.revision.cree_le:%d/%m/%Y}" + (" : À RÉEXAMINER" if o.a_reexaminer else "") + _ia(art.vue)))
        s1, s2, s3, s4, s5 = (art.sortie(k) for k in range(1, 6))
        if s5:
            p.append(("texte", s5["resume"]))
        for x in (s1 or {}).get("propositions", []):
            p.append(("puce", f"[{x['marque']}] {x['texte']} Repères : {', '.join(x['appuis']) or 'aucun'}. Conditions : {', '.join(x['conditions']) or 'aucune'}. Objection : {x['objection']}."))
        if s2:
            p.append(("texte", f"Prochaine vérification : {s2['action']} ({s2['document']}), par {s2['responsable']}. Limite : {s2['limite']}."))
        for a in (s3 or {}).get("attributions", []):
            p.append(("puce", f"{a['acte']} : " + ("identité indéterminée" if a["statut"] == "indeterminee" else f"{a['personne']}, proposition à contrôler") + (f". Manque : {', '.join(a['manque'])}" if a["manque"] else "") + "."))
        for i in (s4 or {}).get("incertitudes", []):
            p.append(("puce", f"Incertitude : {i}"))
    p.append(("titre", "Hypothèses"))
    for h in depot.lister(ctx, "H"):
        d = h.donnees
        p.append(("puce", f"{h.code}{_ia(h)} ({h.objet.etat.replace('_', ' ')}{', à réexaminer' if h.objet.a_reexaminer else ''}) : {d['proposition']}. Objection : {d['objection'] or 'non renseignée'}. Réviserait : {d['refutation'] or 'non renseigné'}."))
    p.append(("titre", "Tests"))
    for t in depot.lister(ctx, "T"):
        d = t.donnees
        p.append(("puce", f"{t.code}{_ia(t)} ({t.objet.etat}, {d['qualification']}) : {d['question']}"))
    ouverts = [x for x in depot.lister(ctx, "D") if x.donnees["statut"] != "resolu"]
    p.append(("titre", "Écarts ouverts"))
    p += [("puce", f"{x.code}{_ia(x)} : {x.donnees['a1']} et {x.donnees['a2']}, {x.donnees['motif']}") for x in ouverts] or [("texte", "Aucun écart ouvert.")]
    return p


def interne(ctx: Ctx, fmt: str) -> bytes:
    c = {"paragraphes": composer(ctx)}
    return expurgation.pdf(c, "Rapport interne") if fmt == "pdf" else expurgation.markdown(c)
