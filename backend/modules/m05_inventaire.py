"""M05 • Inventorier et conserver."""
from __future__ import annotations

import hashlib
import re
from difflib import SequenceMatcher
from typing import Literal

from pydantic import Field
from sqlalchemy import func, select

from backend.documents import filiation, pagination
from backend.documents.partage import lignes, toutes
from backend.domain.erreurs import EnAttente, ErreurMetier, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot, fichiers
from backend.storage.models import Acquisition, Contenu, Source, Unite

S = {"widget": "source"}
DERIVES = ("reproduction", "scan", "transcription", "traduction", "extrait", "resume")
Nature = Literal["original", "reproduction", "scan", "transcription", "traduction", "extrait", "resume", "edition"]


class Complement(Entree):
    source: str = Field(title="Pièce", json_schema_extra=S)
    origine: str | None = Field(None, title="Origine déclarée", description="Ce que dit celui qui remet la pièce, sans le tenir pour établi")
    producteur: str | None = Field(None, title="Producteur")
    date: str | None = Field(None, title="Date du document", max_length=60)
    cote: str | None = Field(None, title="Cote")
    acces: str | None = Field(None, title="Moyen d'accès", description="Fichier remis, consultation sur place, service d'archives…")


class Inventorier(Entree):
    sources: list[str] = Field(default=[], title="Pièces", description="Vide : toutes les pièces accessibles", json_schema_extra=S)
    complements: list[Complement] = Field(default=[], title="Renseignements déclarés")


@operation("M05.1", Inventorier)
def inventorier(op: Op, e: Inventorier) -> Sortie:
    ss = toutes(op, e.sources)
    if not ss:
        raise EnAttente("Aucune pièce accessible à inventorier. Importez une pièce.")
    declares = {c.source: c for c in e.complements}
    if hors := sorted(set(declares) - {s.code for s in ss}):
        raise Invalide("Renseignements donnés pour des pièces hors de l'inventaire.", pieces=hors)
    registre, manquent, alertes = [], {}, []
    for s in ss:
        op.dependre(s.code)   # titre, cote et noms de fichier sont recopiés
        c, d = op.ctx.db.get(Contenu, s.contenu_id), declares.get(s.code)
        acq = list(op.ctx.db.scalars(select(Acquisition).where(Acquisition.source_id == s.id).order_by(Acquisition.cree_le)))
        ligne = {"source": s.code, "titre": s.titre, "format": c.mime, "producteur": s.producteur, "date": s.date_document, "cote": s.cote,
                 "provenances": [{"nom": a.nom_fichier, "detenteur": a.detenteur, "provenance": a.provenance, "le": a.cree_le.isoformat()} for a in acq],
                 "origine_declaree": d.origine if d else None, "acces": d.acces if d else None, "version_de": _code(op, s.precedente_id)}
        for champ in ("producteur", "date", "cote"):
            v = getattr(d, champ, None) if d else None
            if v and ligne[champ] and v != ligne[champ]:
                raise Invalide(f"{s.code} : {champ} déjà inscrit (« {ligne[champ]} »). Une correction passe par une nouvelle version de la pièce, pas par l'inventaire.",
                               propose=v)
            ligne[champ] = ligne[champ] or v
        ligne["a_completer"] = [n for n, v in (("origine déclarée", ligne["origine_declaree"] or any(a.provenance or a.detenteur for a in acq)),
                                               ("producteur", ligne["producteur"]), ("date", ligne["date"]), ("moyen d'accès", ligne["acces"])) if not v]
        if ligne["a_completer"]:
            manquent[s.code] = ligne["a_completer"]
        registre.append(ligne)
    titres = {}
    for x in registre:
        titres.setdefault(x["titre"].strip().lower(), []).append(x["source"])
    alertes += [f"Même titre pour {', '.join(v)} : distinguez-les avant de citer." for v in titres.values() if len(v) > 1]
    return Sortie({"registre": registre, "a_completer": manquent}, "partielle" if manquent else "realisee",
                  "Renseignements absents, laissés vides : " + " ; ".join(f"{k} ({', '.join(v)})" for k, v in list(manquent.items())[:10]) if manquent else "",
                  alertes, titre=f"Inventaire de {len(registre)} pièce(s)")


def _code(op: Op, id_) -> str | None:
    """Code d'une pièce liée, seulement si elle est visible."""
    return op.ctx.db.get(Source, id_).code if id_ and id_ in depot.sources_visibles(op.ctx) else None


class Qualification(Entree):
    source: str = Field(title="Pièce", json_schema_extra=S)
    nature: Nature = Field(title="Nature")
    parent: str | None = Field(None, title="Dérivée de", json_schema_extra=S)
    parent_inconnu: str | None = Field(None, title="Parent absent du dossier", description="Décrivez l'original supposé : il sera inscrit comme manquant")


class Qualifier(Entree):
    qualifications: list[Qualification] = Field(min_length=1, title="Nature de chaque pièce")


@operation("M05.2", Qualifier)
def qualifier(op: Op, e: Qualifier) -> Sortie:
    registre = [x["source"] for x in op.section(1)["registre"]]
    res, parents, objets = {}, {}, {}
    for q in e.qualifications:
        if q.source in res:
            raise Invalide(f"{q.source} est qualifiée deux fois.")
        if q.source not in registre:
            raise Invalide(f"{q.source} n'est pas dans cet inventaire.")
        derive = q.nature in DERIVES
        if derive and not (q.parent or q.parent_inconnu):
            raise Invalide(f"{q.source} est un dérivé : indiquez son parent, ou décrivez l'original absent.")
        if q.nature == "original" and (q.parent or q.parent_inconnu):
            raise Invalide(f"{q.source} est dite originale et dérivée à la fois.")
        if q.parent and q.parent_inconnu:
            raise Invalide(f"{q.source} : un parent présent ou un parent absent, pas les deux.")
        objets[q.source] = op.source(q.source)
        if q.parent:
            op.source(q.parent)
            parents[q.source] = q.parent
        res[q.source] = {"source": q.source, "nature": q.nature, "parent": q.parent, "parent_absent": q.parent_inconnu}
    for s in op.ctx.db.scalars(select(Source).where(Source.id.in_(depot.sources_visibles(op.ctx)), Source.parent_id.is_not(None))):
        if s.code not in res and (p := _code(op, s.parent_id)):
            parents[s.code] = p   # filiation déjà enregistrée à l'import
    for x in res:
        vus, y = [x], x
        while (y := parents.get(y)) is not None:
            if y in vus:
                raise Invalide("Filiation circulaire : " + " ← ".join([*vus, y]) + ".")
            vus.append(y)
        res[x]["chaine"] = vus
    for x, q in res.items():   # la filiation est portée par la pièce elle-même, pour tous les modules
        objets[x].nature_version = q["nature"]
        objets[x].parent_id = op.ctx.db.scalar(select(Source.id).where(Source.case_id == op.ctx.case.id, Source.code == q["parent"])) if q["parent"] else None
    op.ctx.db.flush()
    absents = [{"derive": x, "original": q["parent_absent"]} for x, q in res.items() if q["parent_absent"]]
    reste = [x for x in registre if x not in res]
    sans_original = [x for x, q in res.items() if res.get(q["chaine"][-1], {}).get("nature") in DERIVES]
    return Sortie({"versions": list(res.values()), "originaux_absents": absents, "sans_original_disponible": sans_original},
                  "partielle" if reste else "realisee", f"Nature non qualifiée : {', '.join(reste)}." if reste else "",
                  [f"{x} est connue par un dérivé seulement : aucun original au dossier." for x in sans_original])


class Conserver(Entree):
    attendues: dict[str, str] = Field(default={}, title="Empreintes annoncées", description="Code de pièce et SHA-256 annoncé par le détenteur, s'il existe")


@operation("M05.3", Conserver)
def conserver(op: Op, e: Conserver) -> Sortie:
    """Relit réellement les octets conservés et les compare à l'empreinte prise à la réception."""
    registre = [x["source"] for x in op.section(1)["registre"]]
    if hors := sorted(set(e.attendues) - set(registre)):
        raise Invalide("Empreintes données pour des pièces hors de l'inventaire.", pieces=hors)
    for c, h in e.attendues.items():
        if not re.fullmatch(r"[0-9a-fA-F]{64}", h):
            raise Invalide(f"{c} : une empreinte SHA-256 a 64 caractères hexadécimaux.")
    controles, alterees, alertes = [], [], []
    for code in registre:
        s = op.source(code)
        c = op.ctx.db.get(Contenu, s.contenu_id)
        h, n, etat = hashlib.sha256(), 0, "conforme"
        try:
            with open(fichiers.ouvrir(c.chemin), "rb") as f:
                while bloc := f.read(1 << 20):
                    h.update(bloc)
                    n += len(bloc)
            etat = "conforme" if (h.hexdigest(), n) == (c.sha256, c.taille) else "alteree"
        except (ErreurMetier, OSError):
            etat = "absente"
        if etat != "conforme":
            alterees.append(code)
        annoncee = e.attendues.get(code, "").lower() or None
        if annoncee and annoncee != c.sha256:
            alertes.append(f"{code} : les octets reçus ne sont pas ceux que le détenteur annonce.")
        travaux = op.ctx.db.execute(select(Unite.transcription_rev, Unite.moteur, func.count()).where(Unite.source_id == s.id)
                                    .group_by(Unite.transcription_rev, Unite.moteur).order_by(Unite.transcription_rev, Unite.moteur))
        controles.append({"source": code, "sha256": c.sha256, "taille": c.taille, "copie_conservee": etat,
                          "annoncee": None if not annoncee else "identique" if annoncee == c.sha256 else "differente",
                          "transformations": [{"transcription": r, "moteur": m, "unites": k} for r, m, k in travaux]})
    return Sortie({"controles": controles, "portee": "Une empreinte établit que les octets n'ont pas changé depuis leur réception. Elle ne dit rien de l'authenticité du document."},
                  "partielle" if alterees else "realisee", f"Copie conservée altérée ou absente : {', '.join(alterees)}." if alterees else "", alertes)


class Attendue(Entree):
    libelle: str = Field(min_length=2, title="Pièce ou annexe annoncée", description="Telle que le bordereau la nomme")
    cote: str | None = Field(None, title="Cote")
    source: str | None = Field(None, title="Pièce reçue correspondante", json_schema_extra=S)
    annoncee_par: str | None = Field(None, title="Annoncée par", description="Repère du bordereau ou du sommaire", json_schema_extra={"widget": "citation"})


class Annonce(Entree):
    source: str = Field(title="Pièce", json_schema_extra=S)
    pages: int = Field(ge=1, title="Nombre de pages annoncé")


class Comparer(Entree):
    bordereau: list[Attendue] = Field(default=[], title="Bordereau des annexes et cotes attendues")
    pages_annoncees: list[Annonce] = Field(default=[], title="Volumes annoncés")


@operation("M05.4", Comparer)
def comparer(op: Op, e: Comparer) -> Sortie:
    registre = {x["source"]: x for x in op.section(1)["registre"]}
    annonces = {a.source: a.pages for a in e.pages_annoncees}
    if hors := sorted((set(annonces) | {b.source for b in e.bordereau if b.source}) - set(registre)):
        raise Invalide("Ces pièces ne sont pas dans l'inventaire.", pieces=hors)
    pieces, textes, alertes, tetes = [], [], [], {}
    for code in registre:
        s = op.source(code)
        us = list(op.ctx.db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev).order_by(Unite.type, Unite.numero)))
        pages = [u for u in us if u.type == "page"]
        textes += [(f"{code}@{u.transcription_rev}:{u.repere}", u.texte) for u in us]
        tetes[code] = [(u, next((li for li in u.texte.splitlines() if li.strip()), "")) for u in (pages or us[:1])]
        r = {"source": code, "pages_fichier": len(pages) or None, "pages_annoncees": annonces.get(code), "blanches": [u.repere for u in pages if u.geometrie.get("blanche")],
             "illisibles": [u.repere for u in us if u.illisible], "masquees": [u.repere for u in us if u.geometrie.get("masque")], "pagination": None}
        if pages:
            r["pagination"] = pagination.examiner([(u.numero, u.geometrie.get("imprimee")) for u in pages])
            if r["pagination"]["numerotees"] == 0:
                alertes.append(f"{code} : aucune page imprimée repérée, l'absence de trou n'est pas établie.")
        if code in annonces:
            if not pages:
                alertes.append(f"{code} : volume annoncé en pages, mais le support n'a pas de pages.")
            elif annonces[code] != len(pages):
                r["ecart_volume"] = len(pages) - annonces[code]
        pieces.append(r)

    def retrouver(libelle: str, cote: str | None, sauf: set[str] = frozenset()) -> str | None:
        for code, x in registre.items():
            if code in sauf:
                continue
            if cote and x["cote"] and cote.strip().lower() == x["cote"].strip().lower():
                return code
            if pagination.designe(libelle, x["titre"]):
                return code
        for code, ts in tetes.items():
            for u, t in ts:
                if len(t) < 120 and re.match(r"\W*" + re.escape(libelle.split()[0]), t, re.I) and pagination.designe(libelle, t):
                    return f"{code}:{u.repere}"
        return None
    absentes, presentes = [], []
    for b in e.bordereau:
        par = op.citer(b.annoncee_par)["ref"] if b.annoncee_par else None
        lieu = b.source or retrouver(b.libelle, b.cote)
        (presentes if lieu else absentes).append({"libelle": b.libelle, "cote": b.cote, "annoncee_par": [par] if par else [], "origine": "bordereau", "trouvee": lieu})
    connues = {x["libelle"].lower() for x in (*absentes, *presentes)}
    for libelle, refs in pagination.annexes_citees(textes).items():
        if libelle.lower() in connues:
            continue
        lieu = retrouver(libelle, None)
        (presentes if lieu else absentes).append({"libelle": libelle, "cote": None, "annoncee_par": refs[:5], "origine": "citée dans les textes", "trouvee": lieu})
        for r in refs[:5]:
            op.citer(r)
    if not e.bordereau:
        alertes.append("Aucun bordereau fourni : seules les annexes nommées dans les textes ont pu être cherchées.")
    return Sortie({"pieces": pieces, "annexes_absentes": absentes, "annexes_trouvees": presentes}, alertes=alertes)


Relation = Literal["copie_identique", "edition", "derive", "observation_distincte", "inconnue"]


class Paire(Entree):
    a: str = Field(title="Première pièce", json_schema_extra=S)
    b: str = Field(title="Seconde pièce", json_schema_extra=S)
    relation: Relation = Field(title="Relation")
    justification: str = Field(min_length=3, title="Ce qui l'établit")


class Distinguer(Entree):
    paires: list[Paire] = Field(default=[], title="Rapprochements", description="Les copies octet pour octet et les filiations enregistrées sont reconnues sans saisie")


@operation("M05.5", Distinguer)
def distinguer(op: Op, e: Distinguer) -> Sortie:
    registre = [x["source"] for x in op.section(1)["registre"]]
    ss = {c: op.source(c) for c in registre}
    hachage = {c: op.ctx.db.get(Contenu, s.contenu_id).sha256 for c, s in ss.items()}
    remises = {c: [a.nom_fichier for a in op.ctx.db.scalars(select(Acquisition).where(Acquisition.source_id == s.id).order_by(Acquisition.cree_le))] for c, s in ss.items()}
    textes = {c: " ".join(op.ctx.db.scalars(select(Unite.texte).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev)
                                            .order_by(Unite.type, Unite.numero)))[:20_000] for c, s in ss.items()}
    liens, alertes = [], []
    for c, s in ss.items():
        for id_, genre in ((s.parent_id, "derive"), (s.precedente_id, "edition")):
            if (autre := _code(op, id_)) in ss:
                liens.append({"a": autre, "b": c, "relation": genre, "justification": "filiation enregistrée", "etablie": True})
    vus = {frozenset((x["a"], x["b"])): x for x in liens}
    for p in e.paires:
        if p.a == p.b or p.a not in ss or p.b not in ss:
            raise Invalide("Une comparaison porte sur deux pièces différentes de l'inventaire.", a=p.a, b=p.b)
        if p.relation == "copie_identique" and hachage[p.a] != hachage[p.b]:
            raise Invalide(f"{p.a} et {p.b} n'ont pas les mêmes octets : ce sont au mieux deux reproductions ou deux éditions.")
        deja = vus.get(frozenset((p.a, p.b)))
        if deja and p.relation in ("observation_distincte", "inconnue"):
            raise Invalide(f"Une filiation est enregistrée entre {p.a} et {p.b} : elles ne sont pas deux observations distinctes.")
        ressemblance = SequenceMatcher(None, textes[p.a].split(), textes[p.b].split(), autojunk=False).ratio() if textes[p.a] and textes[p.b] else None
        if p.relation == "observation_distincte" and ressemblance is not None and ressemblance > 0.8:
            alertes.append(f"{p.a} et {p.b} partagent l'essentiel de leurs mots : vérifiez qu'aucune ne recopie l'autre.")
        if not deja:
            liens.append({"a": p.a, "b": p.b, "relation": p.relation, "justification": p.justification, "etablie": p.relation != "inconnue"})
    familles = filiation.regrouper(registre, [(x["a"], x["b"]) for x in liens if x["relation"] in ("copie_identique", "edition", "derive")])
    doublons = [{"source": c, "remises": n} for c, n in remises.items() if len(n) > 1]
    res = {"acquisitions": sum(map(len, remises.values())), "contenus_distincts": len(set(hachage.values())), "familles": familles, "origines_au_plus": len(familles),
           "doublons": doublons, "relations": liens}
    op.calcul("familles_de_pieces", filiation.VERSION, {"pieces": registre, "liens": [[x["a"], x["b"], x["relation"]] for x in liens]}, {"familles": familles})
    if len(familles) > 1:
        alertes.append("Deux pièces sans filiation connue ne sont pas pour autant deux observations indépendantes (voir M08).")
    return Sortie(res, alertes=alertes)


@vues("M05")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s := art.sortie(1):
        res.append(lignes("Registre des pièces", ["Pièce", "Titre", "Format", "Producteur", "Date", "Cote", "À compléter"],
                          [[{"ref": x["source"]}, x["titre"], x["format"], x["producteur"], x["date"], x["cote"], ", ".join(x["a_completer"])] for x in s["registre"]]))
    if s := art.sortie(2):
        noeuds, aretes = {}, []
        for v in s["versions"]:
            noeuds[v["source"]] = {"id": v["source"], "libelle": f"{v['source']} ({v['nature']})", "type": v["nature"], "ref": v["source"]}
        for v in s["versions"]:
            but = v["parent"] or (f"absent:{v['source']}" if v["parent_absent"] else None)
            if but:
                noeuds.setdefault(but, {"id": but, "libelle": v["parent_absent"] or but, "type": "absent" if v["parent_absent"] else "piece", **({"ref": but} if v["parent"] else {})})
                aretes.append({"de": v["source"], "vers": but, "libelle": v["nature"], "type": "derivation", "incertain": bool(v["parent_absent"])})
        res.append({"type": "graphe", "titre": "Versions et filiation", "noeuds": list(noeuds.values()), "aretes": aretes})
    if s := art.sortie(3):
        res.append(lignes("Copies conservées", ["Pièce", "Taille", "SHA-256", "Relecture"],
                          [[{"ref": x["source"]}, x["taille"], x["sha256"], {"etat": "verifie" if x["copie_conservee"] == "conforme" else "contestee", "texte": x["copie_conservee"]}]
                           for x in s["controles"]]))
        res.append({"type": "texte", "titre": "Portée de l'empreinte", "paragraphes": [s["portee"]]})
    if s := art.sortie(4):
        res.append(lignes("Pagination", ["Pièce", "Pages du fichier", "Annoncées", "Trous", "Inversions", "Blanches"],
                          [[{"ref": x["source"]}, x["pages_fichier"], x["pages_annoncees"],
                            " ; ".join(f"{t['imprimees'][0]} à {t['imprimees'][1]}" for t in (x["pagination"] or {}).get("trous", [])),
                            " ; ".join(f"{i['imprimees'][0]} puis {i['imprimees'][1]}" for i in (x["pagination"] or {}).get("inversions", [])), ", ".join(x["blanches"])]
                           for x in s["pieces"]]))
        res.append(lignes("Annexes annoncées", ["Annexe", "Cote", "Annoncée par", "État"],
                          [[x["libelle"], x["cote"], {"ref": x["annoncee_par"][0]} if x["annoncee_par"] else x["origine"],
                            {"etat": "verifie", "texte": f"trouvée : {x['trouvee']}"} if x["trouvee"] else {"etat": "manquante", "texte": "absente du dossier"}]
                           for x in (*s["annexes_absentes"], *s["annexes_trouvees"])]))
    if s := art.sortie(5):
        res.append(lignes("Familles de pièces", ["Famille", "Pièces", "Remises"],
                          [[i, ", ".join(f), sum(len(d["remises"]) for d in s["doublons"] if d["source"] in f) or len(f)] for i, f in enumerate(s["familles"], 1)]))
    return res
