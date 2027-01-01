"""M07 • Mesurer la couverture réelle."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.analysis import plages
from backend.documents import plages_source, recits
from backend.documents.ocr import sensible
from backend.documents.partage import lignes, toutes
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage.models import Unite

S = {"widget": "source"}


class Decouper(Entree):
    sources: list[str] = Field(default=[], title="Supports", description="Vide : toutes les pièces accessibles", json_schema_extra=S)


@operation("M07.1", Decouper)
def decouper(op: Op, e: Decouper) -> Sortie:
    ss = toutes(op, e.sources)
    if not ss:
        raise EnAttente("Aucun support accessible à mesurer.")
    supports, sans, totaux = [], [], {}
    for s in ss:
        op.dependre(s.code)   # repères et volumes sont recopiés
        bs = plages_source.bilan(op.ctx, s)
        compte = {b["unite"]: b["comptes"]["recu"] for b in bs if b["comptes"]["recu"]}
        if not compte:
            sans.append(s.code)
        for u, n in compte.items():
            totaux[u] = totaux.get(u, 0) + n
        bornes = {}
        for u in compte:
            r = op.ctx.db.execute(select(Unite.repere).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev, Unite.type == u).order_by(Unite.numero)).scalars().all()
            bornes[u] = [r[0], r[-1]]
        supports.append({"source": s.code, "support": s.support, "etat": s.etat, "transcription": s.transcription_rev, "unites": compte, "bornes": bornes})
    return Sortie({"supports": supports, "totaux_par_type": totaux, "sans_unite": sans,
                   "mention": "Les types d'unités ne s'additionnent pas entre eux : une page et une cellule ne mesurent pas la même chose."},
                  "partielle" if sans else "realisee", f"Supports sans aucune unité lisible : {', '.join(sans)}." if sans else "",
                  titre=f"Couverture de {len(ss)} support(s)")


class Plage(Entree):
    source: str = Field(title="Support", json_schema_extra=S)
    unite: str = Field(title="Unité", description="page, ligne, image, cellule, segment…")
    etat: Literal["attendu", "examine", "verifie"] = Field(title="Contrôle fait")
    debut: int = Field(ge=1, title="De")
    fin: int = Field(ge=1, title="À")
    note: str = Field("", title="Note", description="Obligatoire pour un volume attendu ou une zone illisible")


class Declarer(Entree):
    plages: list[Plage] = Field(min_length=1, title="Plages contrôlées")


@operation("M07.2", Declarer, rejouable=False)
def declarer(op: Op, e: Declarer) -> Sortie:
    """Geste humain : il inscrit la couverture au registre commun de la pièce, sous le nom de son auteur."""
    connus = {x["source"] for x in op.section(1)["supports"]}
    res, exclues = [], []
    for p in e.plages:
        if p.source not in connus:
            raise Invalide(f"{p.source} n'est pas dans le découpage de cette fiche.")
        op.source(p.source)
        r = plages_source.declarer(op.ctx, p.source, p.unite, p.etat, p.debut, p.fin, p.note)
        res.append({"source": p.source, "unite": p.unite, "etat": p.etat, "demande": [p.debut, p.fin], "retenues": r["retenues"], "exclues": r["exclues"],
                    "nouvelles": r["nouvelles"], "operateur": op.ctx.user.nom if op.ctx.user else op.ctx.origine})
        exclues += [f"{p.source} : {a} à {b}" if a != b else f"{p.source} : {a}" for a, b in r["exclues"]]
    return Sortie({"declarations": res, "bilans": _bilans(op, sorted({p.source for p in e.plages}))},
                  "partielle" if exclues else "realisee", f"Unités illisibles non validées par une plage large : {' ; '.join(exclues)}." if exclues else "")


def _bilans(op: Op, codes: list[str]) -> list[dict]:
    res = []
    for c in codes:
        s = op.source(c)
        for b in plages_source.bilan(op.ctx, s):
            b.pop("controles")
            res.append({"source": c, **b})
    return res


class Verdict(Entree):
    repere: str = Field(title="Unité", description="p3, img1, L02…")
    element: str = Field(min_length=1, title="Élément contrôlé", description="Tel qu'il est transcrit")
    lecture: str = Field(min_length=1, title="Ce que montre l'image ou l'original")


class Verifier(Entree):
    source: str = Field(title="Support", json_schema_extra=S)
    reperes: list[str] = Field(default=[], title="Unités", description="Vide : toutes les unités lues automatiquement")
    verdicts: list[Verdict] = Field(default=[], title="Contrôles faits sur l'image")


_LOCUTEUR = re.compile(r"^\s*(?:(?:Q|R|[A-ZÉÈ][\wÉÈéè.-]{0,20})\s*[:.]\s|[-–]\s)", re.M)
_NOM = re.compile(r"(?<=[a-zéèàùç,;] )[A-ZÉÈÀ][\wéèàùçêîôûâ-]+")
_DECIMALE = re.compile(r"\d+[.,]\d+")
_LETTRE_CHIFFRE = re.compile(r"(?<!\w)(?=\w*\d)(?=\w*[OolISB])[\dOolISB]{2,}(?!\w)")


def _releve(u: Unite) -> list[dict]:
    """Éléments d'une unité dont une erreur de lecture changerait le sens, avec la confiance du moteur si elle existe."""
    t, mots = u.texte, u.geometrie.get("mots") or []
    def conf(a, b):
        vs = [m[6] for m in mots if len(m) > 6 and m[0] < b and m[1] > a]
        return min(vs) if vs else None
    res = [("heure", h["debut"], h["fin"]) for h in recits.heures(t)]
    pris = [(a, b) for _, a, b in res]
    res += [("decimale", m.start(), m.end()) for m in _DECIMALE.finditer(t) if not any(a < m.end() and m.start() < b for a, b in pris)]
    res += [("negation", m.start(), m.end()) for m in re.finditer(r"\S+", t) if sensible(m.group()) == "négation"]
    res += [("chiffre ou lettre", m.start(), m.end()) for m in _LETTRE_CHIFFRE.finditer(t)]
    res += [("nom", m.start(), m.end()) for m in _NOM.finditer(t)]
    res += [("locuteur", m.start(), m.end()) for m in _LOCUTEUR.finditer(t)]
    sortie = [{"repere": u.repere, "categorie": c, "element": t[a:b].strip(), "debut": a, "fin": b, "confiance": conf(a, b)} for c, a, b in sorted(res, key=lambda x: x[1])]
    if len(mots) > 20 and (x := _colonnes(mots)):
        sortie.append({"repere": u.repere, "categorie": "colonnes", "element": f"vide vertical vers {x}", "debut": 0, "fin": 0, "confiance": None})
    return sortie


def _colonnes(mots: list) -> int | None:
    """Abscisse d'une bande verticale vide au milieu de la page : le texte y est sans doute en colonnes."""
    g, d = min(m[2] for m in mots), max(m[4] for m in mots)
    pas = (d - g) / 60
    occupe = {k for m in mots for k in range(int((m[2] - g) / pas), int((m[4] - g) / pas) + 1)} if pas > 0 else set()
    for k in range(18, 42):
        if k not in occupe and k + 1 not in occupe:
            return round(g + (k + 1) * pas)
    return None


@operation("M07.3", Verifier)
def verifier(op: Op, e: Verifier) -> Sortie:
    s = op.source(e.source)
    q = select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev)
    q = q.where(Unite.repere.in_(e.reperes)) if e.reperes else q.where(Unite.moteur == "tesseract")
    us = {u.repere: u for u in op.ctx.db.scalars(q.order_by(Unite.type, Unite.numero))}
    if inconnus := sorted(set(e.reperes) - set(us)):
        raise Invalide("Unités inconnues dans ce support.", unites=inconnus)
    attente = [b for b in plages_source.bilan(op.ctx, s) if b["illisibles"]]
    if not us:
        raise EnAttente(f"{s.code} n'a aucune unité lue automatiquement." + (" La lecture automatique est encore en attente." if attente else " Désignez les unités à contrôler."))
    releve, verdicts, ecarts = [x for u in us.values() for x in _releve(u)], {}, []
    for v in e.verdicts:
        if v.repere not in us or v.element not in us[v.repere].texte:
            raise Invalide(f"« {v.element} » n'est pas dans le texte de {v.repere}. L'image et le texte se contrôlent séparément.")
        if v.repere not in [x["repere"] for x in releve if v.element in x["element"] or x["element"] in v.element]:
            raise Invalide(f"« {v.element} » n'est pas un élément sensible relevé en {v.repere}.")
        verdicts[(v.repere, v.element)] = v.lecture
        if v.lecture.split() != v.element.split():
            ecarts.append({"repere": v.repere, "texte": v.element, "image": v.lecture})
    for x in releve:
        lu = next((i for (r, t), i in verdicts.items() if r == x["repere"] and (t in x["element"] or x["element"] in t)), None)
        x["image"] = lu
        x["etat"] = "controle" if lu else "a_controler" if x["confiance"] is None or x["confiance"] < 90 or x["categorie"] in ("colonnes", "chiffre ou lettre") else "lu_sans_controle"
    reste = [x for x in releve if x["etat"] == "a_controler"]
    motif = []
    if reste:
        motif.append(f"{len(reste)} élément(s) sensibles à contrôler sur l'image")
    if ecarts:
        motif.append(f"{len(ecarts)} écart(s) entre le texte et l'image : corrigez la transcription, l'ancienne restera lisible")
    return Sortie({"source": s.code, "transcription": s.transcription_rev, "elements": releve, "ecarts": ecarts, "unites_controlees": sorted(us),
                   "image_separee": True}, "partielle" if motif else "realisee", ". ".join(motif) + "." if motif else "")


class Lot(Entree):
    debut: int = Field(ge=1, title="De")
    fin: int = Field(ge=1, title="À")


class Lots(Entree):
    source: str = Field(title="Support", json_schema_extra=S)
    unite: str = Field("page", title="Unité")
    lots: list[Lot] = Field(min_length=1, title="Lots examinés")


_FIN = re.compile(r"[.!?…»\"”:;)]\W*$")
_NUMERO = re.compile(r"\n\W*\d{1,5}\W*$")


@operation("M07.4", Lots)
def lots(op: Op, e: Lots) -> Sortie:
    s = op.source(e.source)
    us = {u.numero: u for u in op.ctx.db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev, Unite.type == e.unite))}
    if not us:
        raise Invalide(f"{s.code} n'a pas d'unité de type « {e.unite} ».")
    demande = [(x.debut, x.fin) for x in e.lots]
    if any(b < a or a < min(us) or b > max(us) for a, b in demande):
        raise Invalide(f"Lot renversé ou hors du support ({min(us)} à {max(us)}).")
    union, doubles = plages.union(demande), plages.chevauchements(demande)
    nonlues = plages.intersection(union, plages_source.groupes(n for n, u in us.items() if u.illisible or u.moteur == "aucun"))
    coupures = []
    for n in sorted(us):
        if n + 1 not in us or not (a := _NUMERO.sub("", us[n].texte).strip()) or not (b := us[n + 1].texte.strip()):
            continue
        genre = None
        if a.endswith("?"):
            genre = "question et réponse séparées"
        elif not _FIN.search(a) and re.match(r"[a-zéèàùç0-9(]", b):
            genre = "phrase coupée"
        if genre:
            # La coupure gêne si un lot s'arrête ou commence entre les deux unités sans qu'aucun lot ne les lise ensemble.
            ensemble = any(x <= n and n + 1 <= y for x, y in demande)
            touche = any(x <= n <= y or x <= n + 1 <= y for x, y in demande)
            coupures.append({"entre": [us[n].repere, us[n + 1].repere], "genre": genre, "texte": f"{re.split(r'(?<=[.!?])\s', a)[-1]} {re.split(r'(?<=[.!?])\s', b)[0]}"[:500],
                             "lue_ensemble": ensemble, "a_reprendre": touche and not ensemble})
    reprises = [c for c in coupures if c["a_reprendre"]]
    for c in reprises:
        op.citer(f"{s.code}:{c['entre'][0]}-{c['entre'][1]}")
    res = {"source": s.code, "unite": e.unite, "lots": demande, "union": union, "compte": plages.compter(union), "somme_des_lots": sum(b - a + 1 for a, b in demande),
           "lus_deux_fois": doubles, "trous": plages.trous(union, min(us), max(us)), "illisibles": nonlues, "coupures": coupures, "a_reprendre": [c["entre"] for c in reprises]}
    op.calcul("union_de_lots", plages.VERSION, {"source": s.code, "unite": e.unite, "lots": demande}, {k: res[k] for k in ("union", "compte", "lus_deux_fois", "trous")})
    return Sortie(res, "partielle" if reprises else "realisee", f"À relire d'un seul tenant : {' ; '.join(' et '.join(c['entre']) for c in reprises)}." if reprises else "",
                  [f"Portions illisibles dans les lots : {nonlues}."] if nonlues else [])


class Rapprocher(Entree):
    pass


@operation("M07.5", Rapprocher)
def rapprocher(op: Op, e: Rapprocher) -> Sortie:
    bs = _bilans(op, [x["source"] for x in op.section(1)["supports"]])
    sans_total = [f"{b['source']} ({b['unite']})" for b in bs if b["attendu"] is None]
    par_type = {}
    for b in bs:
        t = par_type.setdefault(b["unite"], {"recu": 0, "indexe": 0, "examine": 0, "verifie": 0, "attendu": 0, "restants": 0, "total_connu": True})
        for k in ("recu", "indexe", "verifie"):
            t[k] += b["comptes"][k]
        t["examine"] += b["examine_lisible"]
        t["restants"] += b["compte_restants"]
        t["attendu"] += b["attendu"] or 0
        t["total_connu"] &= b["attendu"] is not None
    for t in par_type.values():
        # Un seul dénominateur inconnu suffit à rendre le pourcentage global trompeur.
        if not t.pop("total_connu"):
            t["attendu"] = None
        t["pourcentage_examine"] = plages_source._pourcent(t["examine"], t["attendu"])
    op.calcul("couverture", plages.VERSION, {"supports": [[b["source"], b["unite"], b["plages"], b["illisibles"]] for b in bs]}, par_type)
    alertes = [f"{b['source']} ({b['unite']}) : {i['etat']} hors de {i['hors_de']} pour {i['plages']}." for b in bs for i in b["incoherences"]]
    alertes += [f"{b['source']} : {plages.compter(b['manquants'])} {b['unite']}(s) attendue(s) et non reçue(s), {b['manquants']}." for b in bs if b["manquants"]]
    alertes += [f"{b['source']} ({b['unite']}) : heures, négations ou quantités fragiles à revoir en {b['a_revoir_a_l_oeil']}." for b in bs if b["a_revoir_a_l_oeil"]]
    reprise = next(({"source": b["source"], "unite": b["unite"], **b["reprise"]} for b in bs if b["reprise"]), None)
    return Sortie({"supports": bs, "par_type": par_type, "sans_total_attendu": sans_total, "reprise": reprise},
                  "partielle" if sans_total else "realisee", f"Total attendu inconnu, pourcentage masqué : {', '.join(sans_total[:10])}." if sans_total else "", alertes)


@vues("M07")
def _vues(art: Artefact) -> list[dict]:
    res = []
    s5, s2 = art.sortie(5), art.sortie(2)
    for b in (s5 or {}).get("supports") or (s2 or {}).get("bilans") or []:
        res.append({"type": "bandes", "titre": f"{b['source']} ({b['unite']})", "unite": b["unite"], "total": b["attendu"],
                    "pistes": [*({"nom": n, "plages": b["plages"][k]} for k, n in (("attendu", "attendu"), ("recu", "reçu"), ("indexe", "indexé"), ("examine", "examiné"), ("verifie", "vérifié"))),
                               {"nom": "illisible", "plages": b["illisibles"]}, {"nom": "reste à lire", "plages": b["restants"]}]})
    if s5:
        res.append(lignes("Bilan par type d'unité", ["Unité", "Attendu", "Reçu", "Indexé", "Examiné", "Restant", "Part examinée"],
                          [[u, t["attendu"] if t["attendu"] is not None else "inconnu", t["recu"], t["indexe"], t["examine"], t["restants"], f"{t['pourcentage_examine'].replace('.', ',')} %" if t["pourcentage_examine"] else "non calculable"] for u, t in s5["par_type"].items()]))
        if r := s5["reprise"]:
            res.append({"type": "liste", "titre": "Reprendre ici", "elements": [{"ref": f"{r['source']}:{r['repere']}"} if r["repere"] else f"{r['source']}, {r['unite']} {r['debut']}"]})
    elif s := art.sortie(1):
        res.append(lignes("Unités par support", ["Support", "Type", "Unités"], [[{"ref": x["source"]}, x["support"], ", ".join(f"{n} {u}" for u, n in x["unites"].items())] for x in s["supports"]]))
    if s := art.sortie(3):
        res.append(lignes(f"Éléments sensibles de {s['source']}", ["Repère", "Catégorie", "Texte lu", "Confiance", "Image"],
                          [[{"ref": f"{s['source']}@{s['transcription']}:{x['repere']}"}, x["categorie"], x["element"], x["confiance"], x["image"] or {"etat": x["etat"], "texte": x["etat"].replace("_", " ")}] for x in s["elements"][:300]]))
    if s := art.sortie(4):
        res.append({"type": "bandes", "titre": f"Lots lus dans {s['source']}", "unite": s["unite"], "total": None,
                    "pistes": [*({"nom": f"lot {i}", "plages": [x]} for i, x in enumerate(s["lots"], 1)), {"nom": "union", "plages": s["union"]}]})
        res.append(lignes("Passages à cheval", ["Entre", "Genre", "Texte réuni", "À reprendre"], [[" et ".join(c["entre"]), c["genre"], c["texte"], "oui" if c["a_reprendre"] else "non"] for c in s["coupures"]]))
    return res
