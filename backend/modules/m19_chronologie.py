"""M19 • Construire la chronologie par contraintes : un réseau unique, une séquence témoin ou un conflit localisé."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.analysis import contraintes as ct
from backend.analysis import plages, temps
from backend.analysis.exact import LIBRE, Intervalle, exact, rendre
from backend.domain.erreurs import Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import (
    CITATION,
    Duree,
    Heure,
    Justifie,
    appui,
    calculer,
    heure_interdite,
)
from backend.modules.m18_horloges import decalage_origines, lire_evenement
from backend.modules.reserves import (
    PAR_HYPOTHESE,
    SANS_PIECE,
    raisons_de_l_evenement,
)

REF_E = {"widget": "ref:E"}
MAX_EVENEMENTS = 30


# --- M19.1 -----------------------------------------------------------------------------------------

class Action(Entree):
    cle: str | None = Field(None, title="Nom court", description="Sert aux relations. Par défaut, le code de l'événement")
    evenement: str | None = Field(None, title="Événement existant", json_schema_extra=REF_E)
    libelle: str | None = Field(None, title="Nouvelle action", description="Une seule action par événement")
    lieu: str | None = Field(None, title="Lieu")
    acteurs: list[str] = Field([], title="Acteurs")
    debut_min: Heure | None = Field(None, title="Début au plus tôt", description="Vide si aucune borne n'est connue")
    debut_max: Heure | None = Field(None, title="Début au plus tard")
    horloge: str | None = Field(None, title="Horloge qui donne cette heure", description="L'heure reste brute jusqu'à la correction M18", json_schema_extra={"widget": "ref:HOR"})
    assertions: list[str] = Field([], title="Assertions", json_schema_extra={"widget": "ref:A"})
    citation: str | None = Field(None, title="Passage source", json_schema_extra=CITATION)
    hypothese: bool = Field(False, title="Hypothèse")


class Relation(Justifie):
    de: str = Field(title="Événement")
    type: Literal["avant", "pendant", "apres", "simultane", "ordre_inconnu"] = Field(title="Relation")
    vers: str = Field(title="Par rapport à")


class Creer(Entree):
    origine: str | None = Field(None, title="Origine des nouvelles heures", description="Date et heure ISO avec fuseau, par exemple 2026-03-02T00:00:00+01:00")
    actions: list[Action] = Field(min_length=1, max_length=MAX_EVENEMENTS, title="Actions")
    relations: list[Relation] = Field([], title="Relations d'ordre")


@operation("M19.1", Creer)
def creer(op: Op, e: Creer) -> Sortie:
    lignes, alertes, codes = [], [], {}
    for a in e.actions:
        if (a.evenement is None) == (a.libelle is None):
            raise Invalide("Chaque action est soit un événement existant, soit un nouveau libellé.")
        if a.evenement:
            d = op.objet(a.evenement, "E").donnees
            code, libelle, suppose = a.evenement, d["libelle"], not d["assertions"]
        else:
            code, libelle, suppose = _nouvel_evenement(op, e.origine, a), a.libelle, not (a.assertions or a.citation)
        if re.search(r"\b(et|puis)\b", libelle):
            alertes.append(f"{code} : « {libelle} » semble réunir deux actions.")
        cle = a.cle or code
        if cle in codes or code in codes.values():
            raise Invalide(f"« {cle} » ({code}) figure deux fois.")
        codes[cle] = code
        lignes.append({"cle": cle, "evenement": code, "libelle": libelle, "suppose": suppose})
    rel = []
    for i, r in enumerate(e.relations, 1):
        de, vers = (codes.get(x) or (x if x in codes.values() else None) for x in (r.de, r.vers))
        if not de or not vers or de == vers:
            raise Invalide(f"Relation {i} : événements inconnus ou identiques ({r.de}, {r.vers}).")
        source = {"ref": None, "hypothese": False} if r.type == "ordre_inconnu" and not r.citation else appui(op, r, f"Relation {i}")
        rel.append({"id": f"R{i}", "de": de, "type": r.type, "vers": vers, **source})
    return Sortie({"evenements": lignes, "relations": rel}, alertes=alertes, titre=f"Chronologie de {len(lignes)} événements")


def _nouvel_evenement(op: Op, origine: str | None, a: Action) -> str:
    if origine is None:
        raise Invalide("De nouveaux événements demandent une origine des heures.")
    calculer(temps.secondes_entre, origine, origine)
    if not (a.assertions or a.citation or a.hypothese):
        raise Invalide(f"« {a.libelle} » : reliez une assertion, un passage, ou déclarez une hypothèse.")
    iv = Intervalle.de(a.debut_min, a.debut_max)
    if iv.vide:
        raise Invalide(f"« {a.libelle} » : début au plus tôt après le début au plus tard.")
    deps = []
    for x in a.assertions:
        deps.append(op.objet(x, "A").code)
    if a.citation:
        deps.append(ref := op.citer(a.citation)["ref"])
        if (a.debut_min is not None or a.debut_max is not None) and not a.hypothese and (motif := heure_interdite(op, ref)):
            raise Invalide(f"Cette heure ne peut pas servir de borne certaine ({motif}). Déclarez-la hypothèse ou élargissez la marge.")
    if a.horloge:
        deps.append(op.objet(a.horloge, "HOR").code)
    # Les heures murales sont saisies depuis 0 h ; l'écart réel tient compte d'un changement d'heure.
    bornes, notes = {}, []
    for cote, v in (("min", iv.min), ("max", iv.max)):
        x, note = (None, None) if v is None else calculer(temps.depuis_mural, origine, v, op.ctx.case.fuseau, cote)
        bornes[cote] = None if x is None else str(rendre(x))
        if note and note not in notes:
            notes.append(note)
    op.alertes += [f"{a.libelle} : {n}" for n in notes]
    d = {"libelle": a.libelle, "lieu": a.lieu, "acteurs": a.acteurs, "origine": origine, "horloge": a.horloge, "assertions": a.assertions,
         "min_s": bornes["min"], "max_s": bornes["max"],
         "reserves": " ".join([*([f"{SANS_PIECE}."] if not (a.assertions or a.citation) else [f"Heure {PAR_HYPOTHESE}."] if a.hypothese and (iv.min, iv.max) != (None, None) else []), *notes]) or None}
    return op.creer("E", d, titre=a.libelle[:200], etat="a_examiner" if a.assertions or a.citation else "suppose", deps=deps).code


# --- M19.2 -----------------------------------------------------------------------------------------

class DureeAction(Justifie):
    evenement: str = Field(title="Événement")
    instant: bool = Field(False, title="Instant de passage", description="Aucune durée : un franchissement, une lecture")
    min: Duree | None = Field(None, title="Durée minimale")
    max: Duree | None = Field(None, title="Durée maximale", description="Vide si elle est inconnue")
    libre: bool = Field(False, title="Sans maximum", description="On sait qu'aucun plafond ne s'impose, ce n'est pas une borne inconnue")


class Ecart(Justifie):
    de: str = Field(title="De")
    vers: str = Field(title="À")
    min: Duree | None = Field(None, title="Écart minimal")
    max: Duree | None = Field(None, title="Écart maximal")
    depuis_fin: bool = Field(False, title="Compté depuis la fin de la première action")


class Durer(Entree):
    durees: list[DureeAction] = Field([], title="Durées des actions")
    ecarts: list[Ecart] = Field([], title="Écarts entre débuts d'actions")


def _code(s1: dict, x: str) -> str:
    c = next((e["evenement"] for e in s1["evenements"] if x in (e["cle"], e["evenement"])), None)
    if c is None:
        raise Invalide(f"Événement hors de cette chronologie : {x}.")
    return c


@operation("M19.2", Durer)
def durer(op: Op, e: Durer) -> Sortie:
    s1, durees, ecarts = op.section(1), {}, []
    if not e.durees and not e.ecarts:
        raise Invalide("Donnez au moins une durée d'action, un instant ou un écart.")
    for d in e.durees:
        c = _code(s1, d.evenement)
        if c in durees:
            raise Invalide(f"{c} a deux durées.")
        if d.instant and (d.min is not None or d.max is not None or d.libre):
            raise Invalide(f"{c} : un instant de passage n'a pas de durée.")
        if d.libre and d.max is not None:
            raise Invalide(f"{c} : une durée sans maximum n'a pas de maximum.")
        maxi = 0 if d.instant else LIBRE if d.libre else d.max
        mini = 0 if d.instant else d.min
        if mini is not None and maxi not in (None, LIBRE) and exact(mini) > exact(maxi):
            raise Invalide(f"{c} : durée minimale supérieure à la durée maximale.")
        durees[c] = {"id": f"D:{c}", "evenement": c, "instant": d.instant, "min": mini, "max": maxi, **appui(op, d, f"Durée de {c}")}
    for i, x in enumerate(e.ecarts, 1):
        if x.min is None and x.max is None:
            raise Invalide(f"Écart {i} : aucune borne.")
        if x.min is not None and x.max is not None and exact(x.min) > exact(x.max):
            raise Invalide(f"Écart {i} : bornes inversées.")
        de, vers = _code(s1, x.de), _code(s1, x.vers)
        if de == vers:
            raise Invalide(f"Écart {i} : un événement ne se compare pas à lui-même.")
        ecarts.append({"id": f"I{i}", "de": de, "vers": vers, "min": x.min, "max": x.max, "depuis_fin": x.depuis_fin, **appui(op, x, f"Écart {i}")})
    ouvertes = []
    for x in s1["evenements"]:
        d = op.objet(x["evenement"], "E").donnees
        ouvertes += [f"{x['evenement']} : début au plus {m} inconnu" for m, k in (("tôt", "min_s"), ("tard", "max_s")) if d[k] is None]
    sans = [x["evenement"] for x in s1["evenements"] if x["evenement"] not in durees]
    ouvertes += [f"{c} : durée non renseignée, prise nulle ou plus" for c in sans] + [f"{c} : durée maximale inconnue" for c, d in durees.items() if d["max"] is None]
    return Sortie({"durees": list(durees.values()), "ecarts": ecarts, "bornes_ouvertes": ouvertes})


# --- Réseau ----------------------------------------------------------------------------------------

def _reseau(op: Op) -> dict:
    """Réseau complet depuis les E à leur révision courante. Les lectures d'une même horloge partagent une seule inconnue."""
    s1, s2 = op.section(1), op.section(2)
    evs = [lire_evenement(op, x["evenement"]) for x in s1["evenements"]]
    origine, cs, sources, horloges = evs[0]["origine"], [], {}, {}
    durees = {d["evenement"]: d for d in s2["durees"]}

    def fin(c):
        return c if durees.get(c, {}).get("instant") else f"{c}#fin"

    def poser(c, ref, hypothese, texte):
        cs.append(c)
        sources[c["id"]] = {"ref": ref, "hypothese": hypothese, "texte": texte}
    for ev, x in zip(evs, s1["evenements"], strict=True):
        c, glisse = ev["code"], decalage_origines(ev["origine"], origine)

        def g(iv):
            return {"min": iv.min if iv.min is None else iv.min + glisse, "max": iv.max if iv.max is None else iv.max + glisse}
        iv = ev["reference"]
        if ev["periode"] is not None and (iv.min is not None or iv.max is not None):
            h = f"{ev['horloge']}/{ev['periode']}"
            horloges.setdefault(h, ev["correction"])
            poser(ct.lecture(f"B:{c}", c, h, **_mm(g(ev["lecture"]))), c, x["suppose"], f"{ev['libelle']} : heure lue sur {ev['horloge']}")
        elif iv.min is not None or iv.max is not None:
            poser(ct.borne(f"B:{c}", c, **_mm(g(iv)), min_inclus=ev["inclus"], max_inclus=ev["inclus"]), c, x["suppose"], f"{ev['libelle']} : bornes de début")
        if fin(c) != c:
            d = durees.get(c)
            poser({"id": f"D:{c}", "de": c, "vers": fin(c), "min": (d and d["min"]) or 0, "max": None if d is None or d["max"] in (None, LIBRE) else d["max"]},
                  d and d["ref"], bool(d and d["hypothese"]), f"{ev['libelle']} : durée")
    for h, corr in horloges.items():
        k = ct.horloge(h, corr.min, corr.max)
        poser(k, h.split("/")[0], False, f"Décalage commun de {h.split('/')[0]}")
    for r in s1["relations"]:
        de, vers = (r["de"], r["vers"]) if r["type"] != "apres" else (r["vers"], r["de"])
        arcs = {"avant": [(fin(de), vers, 0, None)], "apres": [(fin(de), vers, 0, None)], "simultane": [(de, vers, 0, 0)],
                "pendant": [(vers, de, 0, None), (fin(de), fin(vers), 0, None)], "ordre_inconnu": []}[r["type"]]
        for i, (a, b, mi, ma) in enumerate(arcs):
            poser({"id": r["id"] + "ab"[i] * (len(arcs) > 1), "de": a, "vers": b, "min": mi, "max": ma}, r["ref"], r["hypothese"], f"{r['de']} {r['type'].replace('_', ' ')} {r['vers']}")
    for x in s2["ecarts"]:
        poser({"id": x["id"], "de": fin(x["de"]) if x["depuis_fin"] else x["de"], "vers": x["vers"], "min": x["min"], "max": x["max"]}, x["ref"], x["hypothese"],
              f"Écart de {x['de']} à {x['vers']}")
    suites = {ev["code"]: raisons_de_l_evenement(op, ev) for ev in evs}
    return {"contraintes": rendre(cs), "sources": sources, "raisons": suites, "origine": origine, "codes": [ev["code"] for ev in evs], "evenements": evs, "fin": {c: fin(c) for c in (ev["code"] for ev in evs)}}


def _reserves(r: dict, seules: list[str] | None = None) -> list[str]:
    """Réserves du réseau, ou des seules contraintes en cause dans un conflit. Une par nature, pour rester reprenables dans une conclusion."""
    ids = [c["id"] for c in r["contraintes"] if seules is None or c["id"] in seules]
    evs = [ev for ev in r["evenements"] if f"B:{ev['code']}" in ids]
    heures = [ev["libelle"] for ev in evs if r["raisons"][ev["code"]][0]]
    supposees = [i for i in ids if r["sources"][i]["hypothese"] and not i.startswith("B:")]
    return [*([f"heures non établies : {', '.join(heures)}"] if heures else []), *([f"contraintes {PAR_HYPOTHESE} : {', '.join(supposees)}"] if supposees else []),
            *dict.fromkeys(t for ev in evs for t in r["raisons"][ev["code"]][1])]


def _mm(d: dict) -> dict:
    return {"mini": d["min"], "maxi": d["max"]}


# --- M19.3 -----------------------------------------------------------------------------------------

class Sequencer(Entree):
    maximum: int = Field(12, ge=1, le=200, title="Nombre d'ordres à montrer")


@operation("M19.3", Sequencer)
def sequencer(op: Op, e: Sequencer) -> Sortie:
    r = _reseau(op)
    cs, codes = r["contraintes"], r["codes"]
    # Sans les hypothèses, il reste qu'une action ne finit pas avant d'avoir commencé.
    documentees = [c if not r["sources"][c["id"]]["hypothese"] else {**c, "min": 0, "max": None} for c in cs
                   if not r["sources"][c["id"]]["hypothese"] or c["id"].startswith("D:")]
    res = ct.resoudre(cs)
    if res["statut"] != "coherent":
        return Sortie({"statut": res["statut"], "paires": [], "ordres": [], "partiel": True}, "partielle",
                      "Aucun ordre compatible avec toutes les contraintes : voir M19.5." if res["statut"] == "conflit" else res["motif"])
    paires = []
    for i, x in enumerate(codes):
        for y in codes[i + 1:]:
            paires.append({"de": x, "vers": y, "relation": ct.relation(cs, x, y), "par_les_pieces": ct.relation(documentees, x, y)})
    o = ct.ordres(cs, codes, e.maximum)
    op.calcul("ordres", ct.VERSION, {"contraintes": cs, "evenements": codes, "maximum": e.maximum}, {"paires": paires, **o}, "Ordres compatibles", reserves=_reserves(r))
    return Sortie({"statut": "coherent", "paires": paires, "imposees": [p for p in paires if p["par_les_pieces"] not in ("libre", "conflit", "calcul_partiel")],
                   "libres": [[p["de"], p["vers"]] for p in paires if p["relation"] == "libre"], "ordres": o["ordres"], "partiel": o["partiel"]},
                  "partielle" if o["partiel"] else "realisee", f"Plus de {e.maximum} ordres compatibles : liste partielle." if o["partiel"] else "")


# --- M19.4 -----------------------------------------------------------------------------------------

class Propager(Entree):
    pass


@operation("M19.4", Propager)
def propager(op: Op, e: Propager) -> Sortie:
    r = _reseau(op)
    res = ct.resoudre(r["contraintes"])
    op.calcul("reseau_temporel", ct.VERSION, {"contraintes": r["contraintes"]}, res, "Propagation des contraintes", reserves=_reserves(r, res.get("conflit")))
    if res["statut"] != "coherent":
        return Sortie({"statut": res["statut"], "origine": r["origine"], "evenements": [], "vides": []}, "partielle",
                      f"Conflit entre {', '.join(res['conflit'])} : aucune fenêtre ne tient, voir M19.5." if res["statut"] == "conflit" else res["motif"])
    lignes, fenetres = [], {}
    for ev in r["evenements"]:
        c, s = ev["code"], decalage_origines(ev["origine"], r["origine"])
        b, f = res["bornes"][c], res["bornes"][r["fin"][c]]
        avant = {k: None if v is None else rendre(v + s) for k, v in (("min", ev["reference"].min), ("max", ev["reference"].max))}
        lignes.append({"evenement": c, "libelle": ev["libelle"], "acteurs": ev["donnees"]["acteurs"], "avant": avant, "apres": b, "fin": f, "horloge": ev["horloge"],
                       "resserre": {"debut": b["min"] != avant["min"], "fin": b["max"] != avant["max"]}})
        for a in ev["donnees"]["acteurs"] or ["sans acteur"]:
            fenetres.setdefault(a, []).append((b["min"], f["max"]))
    bornes = [x for fs in fenetres.values() for p in fs for x in p if x is not None]
    vides = []
    for a, fs in fenetres.items():
        if bornes and all(None not in p for p in fs):  # sans borne, on ne peut pas dire qu'une période est vide
            vides += [{"acteur": a, "min": rendre(x), "max": rendre(y)} for x, y in
                      plages.trous([(exact(p), exact(q)) for p, q in fs], min(map(exact, bornes)), max(map(exact, bornes)), continu=True)]
    return Sortie({"statut": "coherent", "origine": r["origine"], "evenements": lignes, "vides": vides})


# --- M19.5 -----------------------------------------------------------------------------------------

class Essai(Entree):
    nom: str = Field(min_length=1, title="Variante")
    desactiver: list[str] = Field(min_length=1, title="Contraintes retirées", description="Identifiants, par exemple R1, I2, D:E003")


class Isoler(Entree):
    essais: list[Essai] = Field([], title="Variantes à comparer", description="Les pièces et la chronologie de référence ne changent pas")
    limite: int = Field(ct.LIMITE, ge=1, le=ct.LIMITE, title="Limite de calcul")


@operation("M19.5", Isoler)
def isoler(op: Op, e: Isoler) -> Sortie:
    r = _reseau(op)
    cs, src = r["contraintes"], r["sources"]
    res = calculer(ct.resoudre, cs, limite=e.limite)
    variantes = {x.nom: x.desactiver for x in e.essais}
    if len(variantes) != len(e.essais):
        raise Invalide("Deux variantes portent le même nom.")
    for c in res.get("conflit", []):
        variantes.setdefault(f"sans {c}", [c])
    comparees = calculer(ct.comparer, cs, variantes, e.limite)
    op.calcul("reseau_temporel", ct.VERSION, {"contraintes": cs, "variantes": variantes, "limite": e.limite}, {"reference": res, "variantes": comparees}, "Cohérence de la chronologie", reserves=_reserves(r, res.get("conflit")))
    sortie = {"statut": res["statut"], "origine": r["origine"], "contraintes": [{**c, **src[c["id"]]} for c in cs], "variantes": comparees, "deficit": res.get("deficit"),
              "conflit": [{"id": c, **src[c]} for c in res.get("conflit", [])], "minimal": res.get("minimal"), "reserves": _reserves(r, res.get("conflit")), "temoin": _sequence(r, res), "compatibles_deux_a_deux": None}
    if res["statut"] == "calcul_partiel":
        return Sortie(sortie, "partielle", res["motif"])
    alertes = []
    if res["statut"] == "conflit":
        en_cause = [c for c in cs if c["id"] in res["conflit"]]
        sortie["compatibles_deux_a_deux"] = ct.paires_compatibles(en_cause)
        alertes.append(f"Il manque {temps.afficher_duree(res['deficit'])}." + ("" if res["minimal"] else " L'ensemble affiché suffit au conflit, sa minimalité n'est pas vérifiée."))
        if sortie["reserves"]:
            alertes.append(f"Conflit sous ces hypothèses, à ne pas lire comme une impossibilité : {' ; '.join(sortie['reserves'])}.")
        if sortie["compatibles_deux_a_deux"]:
            alertes.append("Ces contraintes sont compatibles deux à deux, pas ensemble.")
    return Sortie(sortie, alertes=alertes)


def _sequence(r: dict, res: dict) -> list[dict] | None:
    if "temoin" not in res:
        return None
    t = res["temoin"]
    return sorted(({"evenement": ev["code"], "libelle": ev["libelle"], "debut": t[ev["code"]], "fin": t[r["fin"][ev["code"]]],
                    "heure": temps.iso_depuis(r["origine"], t[ev["code"]])} for ev in r["evenements"]), key=lambda x: (exact(x["debut"]), x["evenement"]))


@vues("M19")
def _vues(art: Artefact) -> list[dict]:
    s1, s4, s5, res = art.sortie(1), art.sortie(4), art.sortie(5), []
    if not s1:
        return res
    supposes = {x["evenement"]: x["suppose"] for x in s1["evenements"]}
    if s4 and s4["evenements"]:
        pistes: dict[str, list] = {}
        for x in s4["evenements"]:
            for a in x["acteurs"] or ["Sans acteur"]:
                pistes.setdefault(a, []).append({"libelle": x["libelle"], "min": x["apres"]["min"], "max": x["apres"]["max"], "ref": x["evenement"], "suppose": supposes[x["evenement"]],
                                                 "brut": x["avant"]})
        for v in s4["vides"]:
            pistes.setdefault(v["acteur"], []).append({"libelle": "période sans événement documenté", "min": v["min"], "max": v["max"], "etat": "vide"})
        res.append({"type": "frise", "titre": "Fenêtres propagées par acteur", "origine": s4["origine"], "unite": "s", "pistes": [{"nom": a, "elements": x} for a, x in pistes.items()]})
    if s5:
        conflit = {c["id"] for c in s5["conflit"]}
        noeuds = [{"id": x["evenement"], "libelle": x["libelle"], "type": "evenement", "ref": x["evenement"]} for x in s1["evenements"]]
        aretes = [{"de": c["de"].split("#")[0], "vers": c["vers"].split("#")[0], "libelle": c["id"] + (f", au moins {temps.afficher_duree(c['min'])}" if c["min"] else ""),
                   "type": "conflit" if c["id"] in conflit else "contrainte", "incertain": c["hypothese"]} for c in s5["contraintes"]
                  if not c["de"].startswith("@") and c["de"].split("#")[0] != c["vers"].split("#")[0]]
        res.append({"type": "graphe", "titre": "Réseau de contraintes", "noeuds": noeuds, "aretes": aretes})
        if s5["temoin"]:
            res.append({"type": "tableau", "titre": "Un déroulement possible, pas un déroulement établi", "colonnes": ["Événement", "Libellé", "Début"],
                        "lignes": [[{"ref": x["evenement"]}, x["libelle"], x["heure"]] for x in s5["temoin"]]})
        if s5["conflit"]:
            res.append({"type": "tableau", "titre": f"Conflit{' sous ces hypothèses' if s5.get('reserves') else ''}, déficit de {temps.afficher_duree(s5['deficit'])}" + (", ensemble minimal vérifié" if s5["minimal"] else ""),
                        "colonnes": ["Contrainte", "Contenu", "Source"], "lignes": [[c["id"], c["texte"], {"ref": c["ref"]} if c["ref"] else "hypothèse"] for c in s5["conflit"]]})
        if s5.get("reserves"):
            res.append({"type": "liste", "titre": "Réserves de ce calcul", "elements": s5["reserves"]})
        if s5["variantes"]:
            res.append({"type": "tableau", "titre": "Variantes sans modifier les sources", "colonnes": ["Variante", "Contraintes retirées", "Résultat", "Déficit (s)"],
                        "lignes": [[v["variante"], ", ".join(v["desactivees"]), {"etat": v["statut"], "texte": v["statut"].replace("_", " ")}, v.get("deficit")] for v in s5["variantes"]]})
    elif (s3 := art.sortie(3)) and s3["ordres"]:
        res.append({"type": "liste", "titre": "Ordres compatibles", "elements": [" > ".join(o["ordre"]) for o in s3["ordres"]]})
    return res
