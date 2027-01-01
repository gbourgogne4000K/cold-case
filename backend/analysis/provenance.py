"""Propagation d'une heure entre pièces : première occurrence retrouvée, transformations et usage permis."""
from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from .exact import rendre
from .temps import heures_du_texte

VERSION = "1.0"
APPROXIMATION = re.compile(r"(?<!\w)(vers|environ|à peu près|peu (?:après|avant)|autour de|aux alentours|approximativement|presque|sur les|dans les|au plus (?:tôt|tard))(?!\w)", re.I)
RELATIF = re.compile(r"(?<!\w)(demain|hier|après-demain|avant-hier|aujourd['’]hui|le lendemain|la veille|le jour même|(?:\w+ )?(?:minutes?|heures?|jours?) (?:plus tard|après|avant)|"
                     r"juste (?:après|avant)|ce soir|ce matin|cette nuit|à la tombée de la nuit|au lever du jour)(?!\w)", re.I)


def lire_expression(texte: str) -> dict:
    """Valeur portée par une expression, avec ses marqueurs dans leur langue. Deux heures forment une fourchette."""
    hs = heures_du_texte(texte)
    valeurs = [h["secondes"] for h in hs]
    relatifs = [m[0] for m in RELATIF.finditer(texte)]
    if not hs and not relatifs:
        raise ValueError(f"Aucune heure ni repère relatif dans « {texte} ».")
    if len(hs) > 2:
        raise ValueError("Plus de deux heures : séparez les occurrences.")
    if None in valeurs:
        valeurs, relatifs = [], [*relatifs, "minuit (jour à préciser)"]
    if len(valeurs) == 2 and valeurs[1] < valeurs[0]:
        valeurs[1] += 86400  # fourchette qui passe minuit
    return {"min": rendre(valeurs[0]) if valeurs else None, "max": rendre(valeurs[-1]) if valeurs else None,
            "approximations": [m[0] for m in APPROXIMATION.finditer(texte)], "relatifs": relatifs}


def racines(liens: Mapping[str, str | None]) -> dict[str, list[str]]:
    """Chemin de chaque occurrence jusqu'à sa première source déclarée. Une reprise circulaire est refusée."""
    res = {}
    for cle in liens:
        chemin, x = [cle], liens[cle]
        while x is not None:
            if x not in liens:
                raise ValueError(f"Occurrence inconnue : {x}")
            if x in chemin:
                raise ValueError(f"Reprise circulaire : {' > '.join([*chemin, x])}")
            chemin.append(x)
            x = liens[x]
        res[cle] = chemin
    return res


def comparer(occurrences: Sequence[Mapping]) -> list[dict]:
    """Ce que chaque occurrence a changé, et si elle peut servir de borne certaine.

    Occurrence : {cle, reprend, min, max, approximations, relatifs, type, qualite, locuteur, attribue_a}.
    Une borne certaine exige une première occurrence mesurée ou lue, sans approximation, et aucune altération sur le chemin.
    """
    par, chemins = {o["cle"]: o for o in occurrences}, racines({o["cle"]: o["reprend"] for o in occurrences})
    res = []
    for o in occurrences:
        chemin, alterations = [par[k] for k in chemins[o["cle"]]], []
        for fils, pere in zip(chemin, chemin[1:], strict=False):
            lien = f"{pere['cle']} > {fils['cle']}"
            if pere["approximations"] and not fils["approximations"] and fils["min"] == fils["max"]:
                alterations.append({"lien": lien, "type": "approximation_devenue_exacte", "avant": pere["approximations"], "apres": []})
            if (pere["min"], pere["max"]) != (fils["min"], fils["max"]):
                plus_etroit = pere["min"] is not None and fils["min"] is not None and pere["min"] <= fils["min"] and fils["max"] <= pere["max"]
                alterations.append({"lien": lien, "type": "fourchette_reduite" if plus_etroit else "valeur_modifiee", "avant": [pere["min"], pere["max"]],
                                    "apres": [fils["min"], fils["max"]]})
            if pere["type"] and fils["type"] and pere["type"] != fils["type"]:
                alterations.append({"lien": lien, "type": "evenement_change", "avant": pere["type"], "apres": fils["type"]})
            if fils.get("attribue_a") and pere.get("locuteur") and fils["attribue_a"] != pere["locuteur"]:
                alterations.append({"lien": lien, "type": "temoin_change", "avant": pere["locuteur"], "apres": fils["attribue_a"]})
        origine, motifs = chemin[-1], []
        if origine["qualite"] not in ("mesuree", "lue"):
            motifs.append(f"première occurrence {origine['qualite'] or 'non qualifiée'}")
        if any(x["approximations"] for x in chemin):
            motifs.append("heure approchée dans la chaîne")
        if o["min"] is None:
            motifs.append("aucune valeur d'heure écrite")
        motifs += sorted({a["type"].replace("_", " ") for a in alterations})
        res.append({"cle": o["cle"], "premiere": origine["cle"], "alterations": alterations, "borne_certaine": not motifs, "motifs": motifs})
    return res
