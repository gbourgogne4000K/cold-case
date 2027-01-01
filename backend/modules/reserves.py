"""Réserves d'un calcul : d'où elles viennent, et ce qu'une conclusion doit en faire.

Une heure est dite « non établie » quand la pièce l'écrit avec « vers », quand son assertion est approximative, quand elle est adoptée par hypothèse
ou quand son horloge n'est pas contrôlée. Un calcul qui s'y appuie n'annonce pas d'incompatibilité : il signale une tension sous ces hypothèses.
"""
from __future__ import annotations

import re

from pydantic import Field

from backend.analysis import temps
from backend.analysis.textes import normaliser
from backend.domain.erreurs import Invalide
from backend.modules.cadre import Entree, Op
from backend.storage import depot

TENSION = "tension_sous_hypotheses"
VERDICTS = {TENSION: "tension sous ces hypothèses", "non_tranche": "non tranché", "parametres_impossibles": "paramètres impossibles"}
SANS_PIECE, PAR_HYPOTHESE = "Hypothèse sans pièce", "adoptée par hypothèse"


def lisible(verdict: str) -> str:
    return VERDICTS.get(verdict, verdict.replace("_", " "))


def nuancer(verdict: str, approche) -> str:
    """Une incompatibilité tirée d'une heure non établie n'en est pas une."""
    return TENSION if approche and verdict == "incompatible" else verdict


def raisons_du_passage(texte: str, valeurs) -> list[str]:
    e = temps.heure_approchee(texte, valeurs)
    return [f"« {e} » dans la pièce"] if e else []


def raisons_de_l_evenement(op: Op, ev: dict, *, horloge_commune: bool = False) -> tuple[list[str], list[str]]:
    """(pourquoi l'heure de cet événement n'est pas établie, autres réserves écrites sur lui). `ev` vient de `lire_evenement`.

    `horloge_commune` : le décalage de l'horloge ne joue pas entre deux de ses propres lectures.
    """
    v = op.objet(ev["code"], "E")
    d, raisons, autres = v.donnees, [], []
    ecrites = d.get("reserves") or ""
    if v.objet.etat == "suppose" or SANS_PIECE in ecrites or PAR_HYPOTHESE in ecrites:
        raisons.append(PAR_HYPOTHESE)
    reste = re.sub(rf"{SANS_PIECE}|Heure {PAR_HYPOTHESE}", "", ecrites).strip(" .;")
    if reste:
        autres.append(f"{ev['libelle']} : {reste}")
    brut, periodes = {"min": d["min_s"], "max": d["max_s"]}, []
    if d["horloge"]:
        hor = op.objet(d["horloge"], "HOR").donnees
        brut = hor["corrections"].get(ev["code"], {}).get("brut", brut)
        periodes = [] if hor["deja_corrige"] else hor["periodes"]
    valeurs = [temps.vers_mural(d["origine"], x, op.ctx.case.fuseau) for x in brut.values() if x is not None]
    for a in d["assertions"]:
        x = op.objet(a, "A").donnees
        if x["certitude"] in ("approximative", "incertaine", "ne_sait_plus"):
            raisons.append(f"{a} de certitude {x['certitude'].replace('_', ' ')}")
        raisons += raisons_du_passage(x["extrait"], valeurs) or raisons_du_passage(x.get("temps") or "", valeurs)
        if x.get("reserve"):
            autres.append(f"{a} : {x['reserve']}")
    for lien in depot.dependances(op.ctx, ev["code"]):
        if lien.get("texte") and lien["nature"] == "derivation":
            raisons += raisons_du_passage(lien["texte"], valeurs)
    if not horloge_commune and any("hypothese" in p["appuis"] or p.get("signe") == "desaccord" for p in periodes):
        raisons.append(f"horloge {d['horloge']} non contrôlée")
    if not horloge_commune and any(p.get("signe") == "non_verifie" for p in periodes):
        autres.append(f"signe du décalage de {d['horloge']} non vérifié")
    return list(dict.fromkeys(raisons)), list(dict.fromkeys(autres))


# --- Conclure sur un calcul ------------------------------------------------------------------------

class Levee(Entree):
    reserve: str = Field(min_length=3, title="Réserve levée", description="Recopiée du calcul")
    motif: str = Field(min_length=10, title="Pourquoi elle ne tient plus")
    citation: str | None = Field(None, title="Passage qui la lève", json_schema_extra={"widget": "citation"})


def _forme(t: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", normaliser(t, ("minuscules", "accents", "ligatures"))))


def contient(texte: str, cherche: str) -> bool:
    """Mêmes mots dans le même ordre ; casse, accents et ponctuation ne comptent pas."""
    return f" {_forme(cherche)} " in f" {_forme(texte)} "


def des_calculs(op: Op, codes: list[str]) -> list[tuple[str, str]]:
    """(calcul, réserve) pour chaque calcul cité, directement ou par la fiche qui l'a produit."""
    res, vus = [], []
    for c in codes:
        if ":" in c:
            continue
        v = op.objet(c)
        if v.objet.categorie == "MOD":
            vus += [x for k in sorted(v.donnees["sections"]) for x in v.donnees["sections"][k].get("calculs", [])]
        elif v.objet.categorie == "CALC":
            vus.append(c)
    for c in dict.fromkeys(vus):
        res += [(c, r) for r in op.objet(c, "CALC").donnees.get("reserves", [])]
    return res


def exiger(op: Op, quoi: str, codes: list[str], ecrits: list[str], levees: list[Levee]) -> list[dict]:
    """Chaque réserve d'un calcul cité est reprise dans la conclusion, ou levée avec un motif. Sinon la conclusion est refusée."""
    portees, lignes, manquent = des_calculs(op, codes), [], []
    for x in levees:
        if not any(_forme(x.reserve) == _forme(r) for _, r in portees):
            raise Invalide(f"{quoi} : « {x.reserve} » n'est la réserve d'aucun calcul cité. Recopiez-la telle que le calcul la porte.")
    for calcul, r in portees:
        levee = next((x for x in levees if _forme(x.reserve) == _forme(r)), None)
        if levee:
            lignes.append({"calcul": calcul, "reserve": r, "etat": "levee", "motif": levee.motif, "ref": op.citer(levee.citation)["ref"] if levee.citation else None})
        elif any(contient(t, r) for t in ecrits):
            lignes.append({"calcul": calcul, "reserve": r, "etat": "reprise", "motif": None, "ref": None})
        else:
            manquent.append((calcul, r))
    if manquent:
        raise Invalide(f"{quoi} s'appuie sur un calcul sans reprendre sa réserve. " + " ; ".join(f"{c} : « {r} »" for c, r in dict.fromkeys(manquent))
                       + ". Recopiez chaque réserve telle quelle dans les conditions, ou dites dans les réserves levées pourquoi elle ne tient plus.")
    return lignes

