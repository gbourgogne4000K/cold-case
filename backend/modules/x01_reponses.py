"""X01 • Vérifier la réponse exacte à chaque demande. « Terminé » ne dit rien des lignes restées sans réponse."""
from __future__ import annotations

import datetime as dt
import re
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.analysis import cotes, plages
from backend.analysis.exact import rendre
from backend.analysis.temps import secondes_entre
from backend.domain import pistes
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import calculer
from backend.storage.models import Unite

C = {"widget": "citation"}
Id = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant court")
Nature = Literal["resultat", "resultat_negatif", "non_concluant", "non_realisee", "partielle", "renvoi"]
ETATS = {"resultat": "résultat explicite", "resultat_negatif": "résultat négatif documenté", "non_concluant": "résultat non concluant", "non_realisee": "opération non réalisée explicitement",
         "partielle": "réponse partielle", "renvoi": "renvoi à une annexe", "ambigue": "cote ambiguë", "hors_perimetre": "hors périmètre", "non_retrouvee": "réponse non retrouvée"}
COUVRENT = ("resultat", "resultat_negatif", "non_concluant", "non_realisee")
DIMENSIONS = ("objet", "face", "fraction", "examen", "lieu")


def _meme(k: str, a: str, b: str) -> str:
    """« oui », « non » ou « doute ». Une cote, une face et une fraction se comparent au caractère près ; un examen et un lieu, par leurs mots."""
    return cotes.comparer_termes(a, b) if k in ("examen", "lieu") else cotes.comparer(a, b)


class Cible(Entree):
    objet: str | None = Field(None, title="Objet ou cote")
    face: str | None = Field(None, title="Face")
    fraction: str | None = Field(None, title="Fraction")
    examen: str | None = Field(None, title="Examen")
    lieu: str | None = Field(None, title="Lieu")
    debut: str | None = Field(None, title="Période, début", description="Date et heure ISO")
    fin: str | None = Field(None, title="Période, fin")


class Ligne(Cible):
    id: str = Id
    citation: str = Field(title="Passage de la demande", json_schema_extra=C)


class Demande(Entree):
    question: str = Field(min_length=5, title="Question de la demande")
    affaire: str = Field(min_length=1, title="Référence de l'affaire", description="Telle qu'écrite sur la demande")
    lignes: list[Ligne] = Field(min_length=1, title="Éléments attendus, un par ligne")
    decision: str | None = Field(None, title="Décision prise ensuite", description="Code du journal ou d'une fiche, à réexaminer s'il reste une lacune")
    hypotheses: list[str] = Field(default=[], title="Hypothèses concernées", json_schema_extra={"widget": "ref:H"})
    depositaire: str | None = Field(None, title="Service qui détient la réponse")


def _periode(x: dict, quoi: str) -> tuple | None:
    if not x["debut"] and not x["fin"]:
        return None
    if not (x["debut"] and x["fin"]):
        raise Invalide(f"{quoi} : une période a un début et une fin.")
    d = calculer(secondes_entre, x["debut"], x["fin"])
    if d <= 0:
        raise Invalide(f"{quoi} : période vide ou inversée.")
    return x["debut"], x["fin"]


@operation("X01.1", Demande)
def demande(op: Op, e: Demande) -> Sortie:
    if len({x.id for x in e.lignes}) != len(e.lignes):
        raise Invalide("Deux lignes portent le même identifiant.")
    res, vus = [], {}
    for x in e.lignes:
        d = x.model_dump()
        if not any(d[k] for k in DIMENSIONS) and not d["debut"]:
            raise Invalide(f"{x.id} : indiquez au moins un objet, un examen, un lieu ou une période.")
        if d["objet"] and re.search(r"\bet\b|,|;", d["objet"]):
            raise Invalide(f"{x.id} : « {d['objet']} » réunit plusieurs objets. Faites une ligne par objet.")
        _periode(d, x.id)
        if autre := next((i for i, v in vus.items() if (v["debut"], v["fin"]) == (d["debut"], d["fin"]) and all(_meme(c, v[c], d[c]) == "oui" if v[c] and d[c] else not v[c] and not d[c] for c in DIMENSIONS)), None):
            raise Invalide(f"{x.id} répète la ligne {autre}.")
        vus[x.id] = d
        res.append({**d, "citation": op.citer(x.citation)})
    for h in e.hypotheses:
        op.objet(h, "H")
    if e.decision:
        op.objet(e.decision)
    sources = sorted({r["citation"]["ref"].split("@")[0] for r in res})
    return Sortie({**e.model_dump(), "lignes": res, "sources": sources}, titre=f"Réponses attendues : {e.question}"[:200])


class Reponse(Cible):
    id: str = Id
    citation: str = Field(title="Passage de la réponse", json_schema_extra=C)
    affaire: str | None = Field(None, title="Affaire citée par la réponse", description="Vide si la réponse ne la dit pas")
    nature: Nature = Field(title="Ce que dit le passage")
    contenu: str = Field(min_length=2, title="Résultat ou mention, mots du passage")
    objets_couverts: list[str] = Field(default=[], title="Cotes nommées par une réponse groupée", description="Seulement celles que le passage nomme")
    renvoi_vers: str | None = Field(None, title="Document désigné par le renvoi")
    plages_fournies: list[list[str]] = Field(default=[], title="Périodes réellement couvertes", description="Couples début, fin en ISO")


class Reponses(Entree):
    reponses: list[Reponse] = Field(default=[], title="Réponses relevées")
    cloture: str | None = Field(None, title="Passage de clôture administrative", json_schema_extra=C)
    recherche_faite: bool = Field(default=False, title="La réponse a été cherchée dans tout le corpus accessible")


def _non_lus(op: Op, r: Reponse, passage: dict, demande: dict) -> tuple[dict[str, str], list[str]]:
    """Ce que la saisie affirme et que le passage ne dit pas nettement : les écarts qui rendent le rapprochement incertain, puis de simples alertes.

    Un examen ou un lieu peut rester implicite (« 12 kg » pour une pesée) : l'écart ne compte que si le passage parle d'un autre examen demandé.
    """
    res, al, affaire = {}, [], r.affaire or demande["affaire"]
    for k, v in (("objet", r.objet), ("face", r.face), ("fraction", r.fraction)):
        if v and (n := cotes.nomme(passage["texte"], v)) != "oui":
            res[k] = f"le passage ne nomme pas {k} « {v} »" if n == "non" else f"le passage ne nomme pas nettement {k} « {v} »"
    for k, v in (("examen", r.examen), ("lieu", r.lieu)):
        if v and r.nature != "renvoi" and not cotes.evoque(passage["texte"], v):   # un renvoi ne donne aucun résultat d'examen
            if autre := next((x[k] for x in demande["lignes"] if x[k] and cotes.evoque(passage["texte"], x[k])), None):
                res[k] = f"le passage parle de « {autre} », pas de « {v} »"
            else:
                al.append(f"{k} « {v} » non nommé dans le passage, à vérifier")
    s = op.source(passage["ref"].split("@")[0])
    textes = op.ctx.db.scalars(select(Unite.texte).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev))
    if not any(cotes.nomme(t, affaire) != "non" for t in (passage["texte"], s.titre, s.cote or "", *textes)):
        res["affaire"] = f"la pièce ne cite nulle part l'affaire « {affaire} »"
    return res, al


@operation("X01.2", Reponses)
def reponses(op: Op, e: Reponses) -> Sortie:
    """Le relevé ne voit pas les lignes attendues : seule la pièce de la demande est refusée comme réponse."""
    s1 = op.section(1)
    dem = s1["sources"]
    if not e.reponses and not e.recherche_faite:
        raise EnAttente("Relevez les réponses, ou confirmez que la recherche dans le corpus n'a rien donné.")
    if len({r.id for r in e.reponses}) != len(e.reponses):
        raise Invalide("Deux réponses portent le même identifiant.")
    res, alertes = [], []
    for r in e.reponses:
        c = op.citer(r.citation, r.contenu)
        if c["ref"].split("@")[0] in dem:
            raise Invalide(f"{r.id} : ce passage vient de la demande, il ne peut pas lui répondre.")
        incertains = []
        for o in r.objets_couverts:
            n = cotes.nomme(c["texte"], o)
            if n == "non":
                raise Invalide(f"{r.id} : le passage ne nomme pas « {o} ». Une réponse groupée ne couvre que les cotes qu'elle nomme.")
            if n == "doute":
                incertains.append(o)
        if r.nature == "renvoi" and not r.renvoi_vers:
            alertes.append(f"{r.id} : renvoi sans document précis, à clarifier en interne.")
        if r.renvoi_vers and (n := cotes.nomme(c["texte"], r.renvoi_vers)) != "oui":
            if n == "non":
                raise Invalide(f"{r.id} : le passage ne désigne pas « {r.renvoi_vers} ».")
            alertes.append(f"{r.id} : le passage ne désigne pas nettement « {r.renvoi_vers} », à contrôler.")
        d = r.model_dump()
        _periode(d, r.id)
        for p in r.plages_fournies:
            if len(p) != 2:
                raise Invalide(f"{r.id} : une plage a un début et une fin.")
            _periode({"debut": p[0], "fin": p[1]}, r.id)
        non_lus, al = _non_lus(op, r, c, s1)
        alertes += [f"{r.id} : {x}." for x in (*non_lus.values(), *al)]
        res.append({**d, "citation": c, "non_lus": non_lus, "objets_incertains": incertains})
    if e.cloture:
        alertes.append("Une clôture administrative ne dit pas que chaque ligne a reçu sa réponse.")
    if not e.reponses:
        op.lister("A")
    return Sortie({"reponses": res, "cloture": op.citer(e.cloture) if e.cloture else None, "recherche_faite": e.recherche_faite}, alertes=alertes)


class Avis(Entree):
    ligne: str = Field(title="Ligne")
    reponse: str = Field(title="Réponse")
    accepte: bool = Field(title="Le rapprochement est exact")
    motif: str = Field(min_length=5, title="Motif")


class Rapprocher(Entree):
    avis: list[Avis] = Field(default=[], title="Concordances incertaines tranchées par vous")


def comparer(ligne: dict, rep: dict, affaire: str) -> tuple[str, list[str]]:
    """« exacte », « incertaine », « autre » ou « hors_perimetre », avec les raisons. Aucune ressemblance approchée n'est acceptée seule."""
    memes = cotes.comparer(rep["affaire"], affaire) if rep["affaire"] else "oui"
    if memes == "non":
        return "hors_perimetre", [f"la réponse concerne l'affaire {rep['affaire']}"]
    objets = rep["objets_couverts"] or ([rep["objet"]] if rep["objet"] else [])
    doutes, accord, non_lus = [], bool(ligne["objet"] and objets), rep.get("non_lus", {})
    if memes == "doute":
        doutes.append(f"affaire écrite autrement : « {rep['affaire']} » pour « {affaire} »")
    elif "affaire" in non_lus:
        doutes.append(non_lus["affaire"])
    if ligne["objet"] and objets:
        par = {o: cotes.comparer(ligne["objet"], o) for o in objets}
        surs = [o for o, r in par.items() if r == "oui"]
        if not surs:
            if "doute" not in par.values():
                return "autre", []
            doutes.append(f"cote écrite autrement : « {next(o for o, r in par.items() if r == 'doute')} » pour « {ligne['objet']} »")
        elif all(o in rep.get("objets_incertains", []) for o in surs):
            doutes.append(f"le passage ne nomme pas nettement « {surs[0]} »")
        elif not rep["objets_couverts"] and "objet" in non_lus:
            doutes.append(non_lus["objet"])
    if ligne["objet"] and not objets:
        doutes.append("la réponse ne nomme pas l'objet")
    for k in DIMENSIONS[1:]:
        if ligne[k] and rep[k]:
            m = _meme(k, ligne[k], rep[k])
            if m == "non":
                return "autre", []
            accord = True
            if m == "doute":
                doutes.append(f"{k} écrit(e) autrement : « {rep[k]} » pour « {ligne[k]} »")
            elif k in non_lus:
                doutes.append(non_lus[k])
        elif ligne[k]:
            doutes.append(f"{k} non précisé(e) par la réponse : « {ligne[k]} » attendu")
        elif rep[k] and k in ("face", "fraction"):
            doutes.append(f"la réponse ne porte que sur {k} « {rep[k]} »")
    if ligne["debut"]:
        fournies = _plages(rep)
        if not fournies:
            doutes.append("période non précisée par la réponse")
        elif not any(y > x for x, y in _recouvrements(ligne, fournies)):
            return "autre", []
        else:
            accord = True
    if not accord:
        return "autre" if not doutes else "incertaine", doutes
    return ("incertaine" if doutes else "exacte"), doutes


def _plages(rep: dict) -> list[list[str]]:
    return rep["plages_fournies"] or ([[rep["debut"], rep["fin"]]] if rep["debut"] else [])


def _recouvrements(ligne: dict, fournies: list[list[str]]) -> list[tuple]:
    """Chaque plage fournie ramenée à la période demandée, en secondes depuis son début. Fin avant début : rien en commun."""
    o = ligne["debut"]
    fin = calculer(secondes_entre, o, ligne["fin"])
    return [(max(calculer(secondes_entre, o, a), 0), min(calculer(secondes_entre, o, b), fin)) for a, b in fournies]


def periodes(ligne: dict, reps: list[dict]) -> dict | None:
    """Union des périodes fournies, puis ce qui manque. Une absence d'images ne dit rien de ce qui s'est passé."""
    if not ligne["debut"]:
        return None
    o = ligne["debut"]
    fin = secondes_entre(o, ligne["fin"])
    ps = [(x, y) for r in reps for x, y in _recouvrements(ligne, _plages(r)) if y > x]
    if not ps:
        return None
    un = plages.union(ps, True)
    manque = plages.difference([(0 * fin, fin)], un, True)
    iso = lambda s: (dt.datetime.fromisoformat(o) + dt.timedelta(seconds=float(s))).isoformat()  # noqa: E731
    return {"couvert": [[iso(a), iso(b)] for a, b in un], "manquant": [[iso(a), iso(b)] for a, b in manque], "manquant_s": rendre(sum((b - a for a, b in manque), 0 * fin))}


@operation("X01.3", Rapprocher)
def rapprocher(op: Op, e: Rapprocher) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    avis = {(a.ligne, a.reponse): a for a in e.avis}
    ids, rids = {x["id"] for x in s1["lignes"]}, {r["id"] for r in s2["reponses"]}
    if inc := [f"{a}/{b}" for a, b in avis if a not in ids or b not in rids]:
        raise Invalide(f"Rapprochement inconnu : {inc[0]}.")
    res, incertains, hors = [], [], {}
    for x in s1["lignes"]:
        retenus, doutes = [], []
        for r in s2["reponses"]:
            v, raisons = comparer(x, r, s1["affaire"])
            a = avis.get((x["id"], r["id"]))
            if v in ("autre", "hors_perimetre"):
                if v == "hors_perimetre":
                    hors[r["id"]] = raisons
                if a and a.accepte:
                    raise Invalide(f"{x['id']} et {r['id']} se contredisent sur une cote, une face, un examen, une période ou l'affaire : ce rapprochement ne peut pas être accepté.")
                continue
            if v == "incertaine" and a is None:
                doutes.append({"reponse": r["id"], "raisons": raisons})
            elif v == "exacte" and not (a and not a.accepte) or a and a.accepte:
                retenus.append(r)
        per = periodes(x, [r for r in retenus if r["nature"] in (*COUVRENT, "partielle")])
        nets = [r for r in retenus if r["nature"] in COUVRENT]
        if per and per["manquant"]:
            etat = "partielle"
        elif nets:
            etat = nets[-1]["nature"] if len({r["nature"] for r in nets}) == 1 else "resultat" if any(r["nature"] == "resultat" for r in nets) else nets[-1]["nature"]
        elif per:
            etat = "resultat"
        elif retenus:
            etat = retenus[-1]["nature"]
        elif doutes:
            etat = "ambigue"
        else:
            etat = "non_retrouvee"
        contradictoires = {r["nature"] for r in nets} >= {"resultat", "resultat_negatif"}
        incertains += [{"ligne": x["id"], **d} for d in doutes]
        res.append({"ligne": x["id"], "objet": x["objet"], "etat": etat, "libelle": ETATS[etat], "reponses": [r["id"] for r in retenus], "citations": [r["citation"]["ref"] for r in retenus],
                    "renvois": [r["renvoi_vers"] for r in retenus if r["nature"] == "renvoi" and r["renvoi_vers"] and not nets], "periodes": per, "reponses_divergentes": contradictoires})
    explicites = sum(r["etat"] in ("resultat", "resultat_negatif") for r in res)
    couverts = sum(r["etat"] in COUVRENT for r in res)
    motif = ("À trancher : " + ", ".join(f"{d['ligne']} avec {d['reponse']}" for d in incertains)) if incertains else ""
    return Sortie({"lignes": res, "attendues": len(res), "resultats_explicites": explicites, "couvertes": couverts, "incertaines": incertains, "hors_perimetre": [{"reponse": k, "raisons": v} for k, v in hors.items()],
                   "cloture_administrative": s2["cloture"] is not None, "constat": f"{explicites} sur {len(res)} présentent un résultat explicite."}, "partielle" if incertains else "realisee", motif,
                  [f"{r['ligne']} : réponses divergentes, aucune n'est privilégiée." for r in res if r["reponses_divergentes"]]
                  + (["Clôture administrative prononcée alors que des lignes restent sans réponse exploitable."] if s2["cloture"] and couverts < len(res) else []))


class Ouvrir(Entree):
    explication_ordinaire: str = Field(default="Réponse donnée dans un document non versé au dossier, ou demande devenue sans objet.", min_length=5, title="Meilleure explication ordinaire")
    cout: str | None = Field(None, title="Coût connu")
    delai: str | None = Field(None, title="Délai connu")
    urgence_conservation: str | None = Field(None, title="Urgence de conservation", description="Ce qui pourrait être perdu, et quand")


@operation("X01.4", Ouvrir)
def ouvrir(op: Op, e: Ouvrir) -> Sortie:
    s1, s2, s3 = op.section(1), op.section(2), op.section(3)
    lignes, reps = {x["id"]: x for x in s1["lignes"]}, {r["id"]: r for r in s2["reponses"]}
    res = []
    for r in s3["lignes"]:
        x = lignes[r["ligne"]]
        quoi = ", ".join(str(v) for v in (x["objet"] and f"objet {x['objet']}", x["face"] and f"face {x['face']}", x["fraction"], x["examen"], x["lieu"]) if v) or f"période du {x['debut']} au {x['fin']}"
        # Le document demandé change quand la réponse se précise : toutes les pistes ouvertes pour cette ligne restent suivies.
        suivies = [v.code for v in pistes.du_fil(op.ctx, op.art.code, "X01.4", ligne=r["ligne"]) if v.donnees["action"]["point"] == quoi]
        if r["etat"] in COUVRENT:
            for code in suivies:
                pistes.combler(op, code, [reps[i]["citation"]["ref"] for i in r["reponses"] if reps[i]["nature"] in COUVRENT], f"X01 : réponse retrouvée pour {quoi}, à revoir")
                res.append({"ligne": r["ligne"], "piste": code, "situation": "comblée, à revoir"})
            continue
        manque = r["periodes"]["manquant"] if r["periodes"] else []
        if r["renvois"]:
            doc, genre, lib = r["renvois"][0], "demander", f"Obtenir ou retrouver « {r['renvois'][0]} »"
        elif r["etat"] == "renvoi":
            doc, genre, lib = None, "clarifier", "Faire préciser en interne le document désigné par le renvoi"
        elif r["etat"] == "ambigue":
            doc, genre, lib = None, "controler", "Trancher la concordance de cotes sur les pièces présentes"
        else:
            doc, genre, lib = f"réponse à la demande : {s1['question']}", "demander", "Demander la réponse ou la preuve qu'elle n'existe pas"
        documente = [f"Demande : « {x['citation']['texte']} »"] + [f"Réponse : « {reps[i]['citation']['texte']} »" for i in r["reponses"]]
        inconnu = [f"Période sans couverture du {a} au {b}. Cela ne dit pas qu'il ne s'est rien passé." for a, b in manque] or [f"Résultat pour {quoi} non retrouvé dans le corpus accessible. Cela ne dit pas que l'opération n'a pas été faite."]
        p = pistes.proposer(op, question=f"Quel résultat existe pour {quoi} ?", premisses=[x["citation"]["ref"], *r["citations"]], documente=documente, inconnu=inconnu, actes=[s1["question"]],
                            periode=f"{manque[0][0]} à {manque[-1][1]}" if manque else f"{x['debut']} à {x['fin']}" if x["debut"] else None, decision_anterieure=s1["decision"], hypotheses=s1["hypotheses"],
                            action={"genre": genre, "libelle": lib, "document": doc, "depositaire": s1["depositaire"], "point": quoi, "cout": e.cout, "delai": e.delai}, urgence_conservation=e.urgence_conservation,
                            consequences={"favorable": f"Le résultat pour {quoi} est rattaché à la demande et la décision est relue avec lui.", "defavorable": f"Il est établi que {quoi} n'a pas reçu de réponse : l'opération peut être proposée au service habilité.",
                                          "inexploitable": "La lacune reste ouverte et reste signalée.", "reste_indetermine": "Le sens de ce résultat pour les hypothèses."},
                            explication_ordinaire=e.explication_ordinaire, affaiblirait=f"Un document daté donnant le résultat pour {quoi}.", motif=f"{r['libelle']} : {quoi}", parametres={"ligne": r["ligne"]},
                            perimetre=f"affaire {' '.join(m.t for m in cotes.mots(s1['affaire']))}", suite_de=suivies)
        res.append({"ligne": r["ligne"], "piste": p["code"], "situation": r["libelle"]})
    # Une lacune déjà ouverte reste suivie même si sa ligne n'en a plus besoin aujourd'hui.
    return Sortie({"pistes": res, "sans_lacune": not res})


@vues("X01")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        s3 = art.sortie(3)
        par = {r["ligne"]: r for r in (s3 or {}).get("lignes", [])}
        pis = {p["ligne"]: p["piste"] for p in (art.sortie(4) or {}).get("pistes", [])}
        res.append({"type": "tableau", "titre": s3["constat"] if s3 else "Éléments attendus", "colonnes": ["Attendu", "Demande", "État", "Réponse ou piste"],
                    "lignes": [[", ".join(v for v in (x["objet"], x["face"], x["fraction"], x["examen"], x["lieu"], x["debut"] and f"{x['debut']} à {x['fin']}") if v), {"ref": x["citation"]["ref"]},
                                {"etat": par[x["id"]]["etat"], "texte": par[x["id"]]["libelle"]} if x["id"] in par else "à rapprocher", {"ref": pis[x["id"]]} if x["id"] in pis else {"ref": par[x["id"]]["citations"][0]} if par.get(x["id"], {}).get("citations") else "aucune"] for x in s1["lignes"]]})
        for r in (s3 or {}).get("lignes", []):
            if r["periodes"]:
                x = next((y for y in s1["lignes"] if y["id"] == r["ligne"]), None)
                if x is None:
                    continue
                s = lambda t: float(secondes_entre(x["debut"], t))  # noqa: B023, E731 - affichage
                res.append({"type": "bandes", "titre": f"Période demandée, ligne {r['ligne']}", "unite": "s", "total": s(x["fin"]),
                            "pistes": [{"nom": "Demandée", "plages": [[0, s(x["fin"])]]}, {"nom": "Couverte", "plages": [[s(a), s(b)] for a, b in r["periodes"]["couvert"]]}, {"nom": "Non couverte", "plages": [[s(a), s(b)] for a, b in r["periodes"]["manquant"]]}]})
        if s3 and s3["incertaines"]:
            res.append({"type": "tableau", "titre": "Concordances à trancher", "colonnes": ["Ligne", "Réponse", "Raisons"], "lignes": [[d["ligne"], d["reponse"], "; ".join(d["raisons"])] for d in s3["incertaines"]]})
        if s3 and s3["hors_perimetre"]:
            res.append({"type": "tableau", "titre": "Hors périmètre", "colonnes": ["Réponse", "Raison"], "lignes": [[h["reponse"], "; ".join(h["raisons"])] for h in s3["hors_perimetre"]]})
    return res
