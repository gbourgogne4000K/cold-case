"""Comparaison champ par champ de deux formulations : ce que la seconde ajoute, et ce qu'elle fait disparaître.

Les règles signalent des transformations à vérifier. Elles ne disent ni qui a raison, ni qu'une synthèse est fautive.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from fractions import Fraction

from .exact import exact_ou_rien
from .temps import heures_du_texte

VERSION = "1.0"
CHAMPS = ("sujet", "objet", "verbe", "heure", "intervalle", "polarite", "mode", "localisation", "certitude")
CERTITUDES = ("inconnue", "possible", "probable", "certain")
MODES = ("rapporte", "direct")

# (motif de départ, motif d'arrivée, champ, question restée ouverte)
TRANSFORMATIONS = (
    (r"v[ée]hicule|voiture|moto|camion|plaque", r"conduct(eur|rice)|au volant|conduisait", "sujet", "Qui conduisait le véhicule ?"),
    (r"badge|carte|compte|t[ée]l[ée]phone|terminal|code", r"titulaire|pr[ée]sente?\b|se trouvait|[ée]tait (l[àa]|dans|sur)", "sujet", "Qui a utilisé l'objet ou le compte ?"),
    (r"compatible avec|ressemble|semblable|ne peut [êe]tre exclu", r"provient de|appartient [àa]|issue? de|identifi[ée]", "certitude", "Qu'est-ce qui établit l'origine plutôt qu'une compatibilité ?"),
    (r"non observ[ée]|pas (vu|observ[ée]|remarqu[ée]|relev[ée])", r"\babsente?s?\b|n['’]y avait (pas|aucun)|aucun[e]? .* pr[ée]sent", "polarite", "L'absence a-t-elle été constatée, ou seulement pas observée ?"),
)
RESERVES = re.compile(r"peut[- ]?[êe]tre|possible|probable|environ|vers\b|semble|il me semble|je crois|sous r[ée]serve|non v[ée]rifi[ée]|incertain|approximati", re.I)
VERS = re.compile(r"\b(vers|environ|aux alentours de|[àa] peu pr[èe]s|autour de)\b", re.I)


def _plat(t) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFD", str(t or "").casefold()) if not unicodedata.combining(c)).split())


def duree(m: Mapping) -> Fraction | None:
    a, b = exact_ou_rien(m.get("min_s")), exact_ou_rien(m.get("max_s"))
    return None if a is None or b is None else b - a


def comparer(avant: Mapping, apres: Mapping) -> list[dict]:
    """Différences entre deux maillons {texte, sujet…, certitude, mode, polarite, min_s, max_s, marge}.

    Chaque différence : champ, avant, après, sens (« ajout », « attenuation », « changement ») et question à poser.
    Un champ vide d'un côté n'est comparé que s'il apparaît ensuite : une synthèse plus courte n'est pas une erreur.
    """
    res, vus = [], set()

    def noter(champ, a, b, sens, question):
        if (champ, sens) not in vus:
            vus.add((champ, sens))
            res.append({"champ": champ, "avant": a, "apres": b, "sens": sens, "question": question})
    ta, tb = avant.get("texte") or "", apres.get("texte") or ""
    for ma, mb, champ, q in TRANSFORMATIONS:
        if re.search(ma, ta, re.I) and not re.search(mb, ta, re.I) and re.search(mb, tb, re.I):
            noter(champ, re.search(ma, ta, re.I)[0], re.search(mb, tb, re.I)[0], "ajout", q)
    for champ, q in (("sujet", "Qu'est-ce qui établit l'identité du sujet ?"), ("objet", "Qu'est-ce qui établit qu'il s'agit de cet objet ?"), ("verbe", "Qu'est-ce qui établit cette action ?"), ("localisation", "Qu'est-ce qui établit ce lieu ?")):
        a, b = avant.get(champ), apres.get(champ)
        if any(c == champ for c, _ in vus):
            continue  # une transformation reconnue pose déjà la question précise
        if b and _plat(a) != _plat(b) and not (a and _plat(b) in _plat(a)):
            noter(champ, a, b, "ajout" if not a or _plat(a) in _plat(b) else "changement", q)
    ca, cb = avant.get("certitude") or "inconnue", apres.get("certitude") or "inconnue"
    if cb != "inconnue" and CERTITUDES.index(cb) > CERTITUDES.index(ca):
        noter("certitude", ca, cb, "ajout", "Qu'est-ce qui rend l'affirmation plus certaine ?")
    if RESERVES.search(ta) and not RESERVES.search(tb):
        noter("certitude", RESERVES.search(ta)[0], None, "attenuation", "Pourquoi la réserve a-t-elle disparu ?")
    if (avant.get("mode"), apres.get("mode")) == ("rapporte", "direct"):
        noter("mode", "rapporté", "direct", "ajout", "Qui a observé directement ?")
    pa, pb = avant.get("polarite"), apres.get("polarite")
    if pa and pb and pa != pb:
        noter("polarite", pa, pb, "changement" if pa != "indeterminee" else "ajout", "Qu'est-ce qui permet d'affirmer ou de nier ?")
    # Temps : un instant devenu période, une marge disparue, une heure apparue ou changée.
    da, db = duree(avant), duree(apres)
    a0, a1, b0, b1 = (exact_ou_rien(x) for x in (avant.get("min_s"), avant.get("max_s"), apres.get("min_s"), apres.get("max_s")))
    ma, mb = bool(avant.get("marge")) or bool(VERS.search(ta) and heures_du_texte(ta)), bool(apres.get("marge")) or bool(VERS.search(tb) and heures_du_texte(tb))
    if db is not None:
        if da is None:
            noter("heure" if db == 0 else "intervalle", None, [str(b0), str(b1)], "ajout", "Quelle pièce donne cette heure ?" if db == 0 else "Qu'est-ce qui établit toute cette durée ?")
        elif apres.get("duree_affirmee") and (b0 < a0 or b1 > a1):
            noter("intervalle", [str(a0), str(a1)], [str(b0), str(b1)], "ajout", "Qu'est-ce qui établit toute cette durée ?")
        elif not apres.get("duree_affirmee") and db < da:
            noter("heure", [str(a0), str(a1)], [str(b0), str(b1)], "ajout", "Qu'est-ce qui a permis de resserrer l'heure ?")
        elif b1 < a0 or b0 > a1:
            noter("heure", [str(a0), str(a1)], [str(b0), str(b1)], "changement", "Pourquoi l'heure a-t-elle changé ?")
    if ma and not mb and (db is not None or heures_du_texte(tb)):
        noter("heure", "approximative", "exacte", "ajout", "Qu'est-ce qui rend l'heure exacte ?")
    return res


def couvre(appui: Mapping, maillon: Mapping) -> dict:
    """Part de l'intervalle affirmé qu'un appui documente. Un instant documente cet instant, pas ce qui l'entoure."""
    a, b, c, d = (exact_ou_rien(x) for x in (appui.get("min_s"), appui.get("max_s"), maillon.get("min_s"), maillon.get("max_s")))
    if None in (a, b, c, d):
        return {"etat": "inconnu", "reste_s": None}
    if b < c or a > d:
        return {"etat": "hors_intervalle", "reste_s": d - c}
    x, y = max(a, c), min(b, d)
    reste = (d - c) - (y - x)
    return {"etat": "entier" if reste == 0 else "ponctuel" if x == y else "partiel", "reste_s": reste}
