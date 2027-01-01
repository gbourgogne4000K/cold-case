"""Heures, durées, horloges et calendrier, en secondes exactes.

Convention unique : correction = heure de référence moins heure affichée. Elle s'ajoute à l'heure brute.
Un appareil qui retarde a donc une correction positive.
"""
from __future__ import annotations

import datetime as dt
import re
from collections.abc import Sequence
from fractions import Fraction
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .exact import Intervalle, exact, lisible

VERSION = "1.0"
JOUR = 86400
CONVENTION = "correction = référence moins affichage, ajoutée à l'heure brute ; retard positif"


class DoubleCorrection(ValueError):
    """La valeur porte déjà cette correction."""


# --- Lecture et affichage --------------------------------------------------------------------------

_ESP = r"[\s\u00a0\u202f]*"
_JOURS = rf"(?:{_ESP}\(?\+{_ESP}(?P<j>\d+){_ESP}j(?:ours?)?\)?)?"
_H_MOTS = re.compile(rf"^(?P<h>\d{{1,2}}){_ESP}(?:h|heures?)(?:{_ESP}(?P<m>\d{{1,2}})(?:{_ESP}(?:min|mn|minutes?)?(?:{_ESP}(?P<s>\d{{1,2}}(?:[.,]\d+)?){_ESP}(?:s|secondes?)?)?)?)?{_JOURS}$", re.I)
_H_POINTS = re.compile(rf"^(?P<h>\d{{1,2}}):(?P<m>\d{{2}})(?::(?P<s>\d{{2}}(?:[.,]\d+)?))?{_JOURS}$")
_DANS_TEXTE = re.compile(rf"(?<!\w)\d{{1,2}}{_ESP}(?:h(?![^\W\d])|heures?)(?:{_ESP}\d{{2}}(?!\d)(?:{_ESP}(?:min|mn|minutes?)(?!\w))?(?:{_ESP}\d{{1,2}}(?:[.,]\d+)?{_ESP}(?:s|secondes?)(?!\w))?)?"
                         r"|(?<![\d:])\d{1,2}:\d{2}(?::\d{2}(?:[.,]\d+)?)?(?![\d:])|(?<!\w)(?:midi|minuit)(?!\w)", re.I)


def lire_heure(texte: str) -> Fraction:
    """« 21 h 04 min 30 s », « 21:04:30 », « 21 h 04 », « 0 h 10 (+1 j) », « midi » vers des secondes depuis 0 h du jour d'origine."""
    t = texte.strip().rstrip(".").strip()
    if t.lower() == "midi":
        return Fraction(JOUR // 2)
    if t.lower() == "minuit":
        raise ValueError("« Minuit » est ambigu : écrivez 0 h ou 24 h.")
    m = _H_MOTS.match(t) or _H_POINTS.match(t)
    if not m:
        raise ValueError(f"Heure illisible : {texte!r}")
    h, mn, s = int(m["h"]), int(m["m"] or 0), exact(m["s"] or "0")
    if mn > 59 or s >= 60 or h > 24 or (h == 24 and (mn or s)):
        raise ValueError(f"Heure impossible : {texte!r}")
    return h * 3600 + mn * 60 + s + int(m["j"] or 0) * JOUR


def heures_du_texte(texte: str) -> list[dict]:
    """Heures écrites dans un passage, dans l'ordre, avec leur position. « minuit » est rendu sans valeur."""
    res = []
    for m in _DANS_TEXTE.finditer(texte):
        try:
            v = lire_heure(m[0])
        except ValueError:
            v = None
        res.append({"texte": m[0], "secondes": v, "debut": m.start(), "fin": m.end()})
    return res


_ENVIRON = r"(?:vers|environ|à peu près|aux (?:alentours|environs)|autour|approximativement|presque|près|sur les|dans les|peu (?:après|avant)|about|around|approximately|circa|towards?)"
_LETTRES = r"(?:une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|vingt)"
_AVANT = re.compile(rf"(?<!\w){_ENVIRON}{_ESP}(?:de|d['’]|les|l['’]|à|at)?{_ESP}$", re.I)
_APRES = re.compile(rf"^{_ESP},?{_ESP}\(?(?:environ|à peu près|ou à peu près|approximativement|or so)(?!\w)", re.I)
_MOTS_APPROCHES = re.compile(rf"(?<!\w){_ENVIRON}\s+(?:(?:de|d['’]|les|l['’]|à|at)\s*)?(?:{_LETTRES}(?:[\s-](?:et[\s-])?{_LETTRES})*\s+(?:heures?|o['’]clock)|midi|minuit|noon|midnight|\d{{1,2}}(?:[:.]\d{{2}})?\s*(?:[ap]\.?m|o['’]clock))(?!\w)", re.I)


def heure_approchee(texte: str, valeurs: Sequence) -> str | None:
    """Expression du passage qui rend ces bornes approximatives (« vers 20 h »), ou None.

    Une borne écrite telle quelle dans le passage suit ce qui entoure cette heure-là. Une borne que le passage n'écrit pas est une marge
    choisie par le lecteur : elle reste approximative si le passage l'est.
    """
    hs, approches, exactes = heures_du_texte(texte), {}, set()
    for i, h in enumerate(hs):
        avant, lie = _AVANT.search(texte[:h["debut"]]), i and re.fullmatch(r"\s*(?:et|ou|à|-|–)\s*", texte[hs[i - 1]["fin"]:h["debut"]]) and hs[i - 1]["debut"] in approches
        apres = _APRES.search(texte[h["fin"]:])
        if avant or apres or lie:
            approches[h["debut"]] = (h["secondes"], texte[avant.start() if avant else h["debut"]:h["fin"] + (apres.end() if apres else 0)].strip())
        elif h["secondes"] is not None:
            exactes.add(h["secondes"] % JOUR)
    bornes = [exact(v) % JOUR for v in valeurs if v is not None]
    if not bornes:
        return None
    if vus := [t for s, t in approches.values() if s is not None and s % JOUR in bornes]:
        return vus[0]
    if all(b in exactes for b in bornes):
        return None
    lettres = _MOTS_APPROCHES.search(texte)
    return next((t for _, t in approches.values()), lettres and lettres[0])


def afficher_heure(s, jour: bool = True) -> str:
    """Secondes depuis 0 h vers « 21 h 07 min 15 s », avec « (+1 j) » après minuit."""
    s = exact(s)
    j, r = divmod(s, JOUR)
    h, r = divmod(r, 3600)
    m, r = divmod(r, 60)
    t = f"{int(h)} h {int(m):02d}"
    if r:
        sec = lisible(r)
        t += f" min {sec.zfill(2) if r.denominator == 1 else sec} s"
    return t + (f" ({'+' if j > 0 else '-'}{abs(int(j))} j)" if jour and j else "")


_DUREE = re.compile(rf"^(?:(?P<h>\d+){_ESP}(?:h|heures?))?{_ESP}(?:(?P<m>\d+(?:[.,]\d+)?){_ESP}(?:min|mn|minutes?))?{_ESP}(?:(?P<s>\d+(?:[.,]\d+)?){_ESP}(?:s|secondes?))?$", re.I)
_DUREE_H = re.compile(rf"^(?P<h>\d+){_ESP}h{_ESP}(?P<m>\d{{1,2}})$", re.I)


def lire_duree(texte) -> Fraction:
    """« 2 min 45 s », « 1 h 30 », « 7,5 min » ou un nombre de secondes."""
    try:
        v = exact(texte)
    except ValueError:
        t = str(texte).strip()
        m = _DUREE_H.match(t) or _DUREE.match(t)
        if not t or not m or not any(m.groupdict().values()):
            raise ValueError(f"Durée illisible : {texte!r}") from None
        g = m.groupdict()
        v = exact(g.get("h") or "0") * 3600 + exact(g.get("m") or "0") * 60 + exact(g.get("s") or "0")
    if v < 0:
        raise ValueError("Une durée n'est pas négative.")
    return v


def afficher_duree(s) -> str:
    s = exact(s)
    signe, s = ("-" if s < 0 else ""), abs(s)
    h, r = divmod(s, 3600)
    m, r = divmod(r, 60)
    parts = [f"{int(h)} h"] if h else []
    if m:
        parts.append(f"{int(m)} min")
    if r or not parts:
        parts.append(f"{lisible(r)} s")
    return signe + " ".join(parts)


# --- Horloges --------------------------------------------------------------------------------------

def correction(reference: Intervalle, affichage: Intervalle) -> Intervalle:
    """Référence moins affichage."""
    return reference.moins(affichage)


def corriger(brut: Intervalle, corr: Intervalle, *, deja_corrige: bool = False) -> Intervalle:
    """Ajoute la correction à la valeur brute. Refuse une valeur déjà corrigée."""
    if deja_corrige:
        raise DoubleCorrection("Cette valeur est déjà corrigée : la correction ne s'applique pas deux fois.")
    return brut.plus(corr)


def difference_meme_horloge(b1: Intervalle, b2: Intervalle, corr: Intervalle) -> dict:
    """Durée entre deux lectures (b2 moins b1) d'une même horloge à décalage constant.

    Le décalage est une seule inconnue, il disparaît. `independants` montre la marge fictive qu'on obtiendrait
    en traitant les deux corrections comme deux erreurs distinctes.
    """
    return {"difference": b2.moins(b1), "independants": b2.plus(corr).moins(b1.plus(corr))}


def verifier_signe(corr: Intervalle, affichage: Intervalle, reference: Intervalle) -> str:
    """Contrôle sur un événement connu : « confirme », « inverse » (le signe opposé conviendrait) ou « desaccord »."""
    if not affichage.plus(corr).inter(reference).vide:
        return "confirme"
    return "inverse" if not affichage.plus(corr.oppose()).inter(reference).vide else "desaccord"


def calibrer(points: Sequence[dict]) -> list[dict]:
    """Périodes de calibration depuis des points de contrôle {nom, affichage: Intervalle, reference: Intervalle}.

    Les points sont pris dans l'ordre de l'affichage. Tant qu'un même décalage convient à tous, la période continue.
    Entre deux périodes, le changement a eu lieu à un moment inconnu : la transition garde l'enveloppe des deux corrections.
    """
    pts = sorted(points, key=lambda p: (p["affichage"].min, p["affichage"].max))
    res: list[dict] = []
    for p in pts:
        c = correction(p["reference"], p["affichage"])
        if c.vide:
            raise ValueError(f"Point {p['nom']} : bornes inversées")
        if res and not (commun := res[-1]["correction"].inter(c)).vide:
            res[-1].update(correction=commun, fin=p["affichage"].max, points=[*res[-1]["points"], p["nom"]])
        else:
            if res:
                a = res[-1]["correction"]
                env = Intervalle(min(a.min, c.min), max(a.max, c.max))
                res.append({"type": "transition", "debut": res[-1]["fin"], "fin": p["affichage"].min, "correction": env, "points": []})
            res.append({"type": "stable", "debut": p["affichage"].min, "fin": p["affichage"].max, "correction": c, "points": [p["nom"]]})
    return res


# --- Calendrier ------------------------------------------------------------------------------------

def derouler(heures: Sequence) -> list[dict]:
    """Heures écrites sans date, dans l'ordre de la pièce : un retour en arrière est lu comme un passage à minuit, et signalé."""
    res, jour, prec = [], 0, None
    for h in heures:
        s = exact(h)
        suppose = prec is not None and s < prec
        jour += suppose
        res.append({"secondes": s + jour * JOUR, "jour": jour, "minuit_suppose": suppose})
        prec = s
    return res


def fuseau(nom: str) -> ZoneInfo:
    try:
        return ZoneInfo(nom)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise ValueError(f"Fuseau inconnu : {nom!r}") from None


def _utc(d: dt.datetime) -> Fraction:
    delta = d - dt.datetime(1970, 1, 1, tzinfo=dt.UTC)
    return Fraction(delta.days * JOUR + delta.seconds) + Fraction(delta.microseconds, 10 ** 6)


def instants_locaux(date: str, secondes, nom_fuseau: str) -> dict:
    """Instants possibles d'une heure murale. Ambiguë : deux. Inexistante : les deux lectures, à revoir.

    `utc_s` est exact (secondes depuis 1970 UTC). Le décalage vient de la base historique des fuseaux.
    """
    tz, s = fuseau(nom_fuseau), exact(secondes)
    j, reste = divmod(s, JOUR)
    entier = int(reste)
    mur = dt.datetime.combine(dt.date.fromisoformat(date) + dt.timedelta(days=int(j)), dt.time()) + dt.timedelta(seconds=entier)
    variantes = []
    for pli in (0, 1):
        d = mur.replace(tzinfo=tz, fold=pli)
        u = d.astimezone(dt.UTC)
        variantes.append({"pli": pli, "iso": d.isoformat(), "utc_s": _utc(u) + (reste - entier), "decalage_utc_s": int(d.utcoffset().total_seconds()),
                          "existe": u.astimezone(tz).replace(tzinfo=None) == mur})
    if variantes[0]["utc_s"] == variantes[1]["utc_s"]:
        return {"statut": "unique", "variantes": variantes[:1]}
    return {"statut": "ambigue" if all(v["existe"] for v in variantes) else "inexistante", "variantes": variantes}


def secondes_entre(origine: str, autre: str) -> Fraction:
    """Secondes exactes de `origine` à `autre`, deux dates ISO. Mélanger une date avec fuseau et une sans fuseau est refusé."""
    a, b = dt.datetime.fromisoformat(origine), dt.datetime.fromisoformat(autre)
    if (a.tzinfo is None) != (b.tzinfo is None):
        raise ValueError("Une origine a un fuseau et l'autre non : elles ne se comparent pas.")
    if a.tzinfo is None:
        a, b = a.replace(tzinfo=dt.UTC), b.replace(tzinfo=dt.UTC)
    return _utc(b.astimezone(dt.UTC)) - _utc(a.astimezone(dt.UTC))


def iso_depuis(origine: str, secondes) -> str:
    """Date ISO à `secondes` de l'origine, tronquée à la microseconde pour l'affichage."""
    s = exact(secondes)
    a = dt.datetime.fromisoformat(origine)
    r = (a.astimezone(dt.UTC) if a.tzinfo else a) + dt.timedelta(microseconds=int(s * 10 ** 6))
    return (r.astimezone(a.tzinfo) if a.tzinfo else r).isoformat()


def secondes_du_jour(origine: str) -> Fraction:
    """Heure murale de l'origine, en secondes depuis son 0 h."""
    a = dt.datetime.fromisoformat(origine)
    return Fraction(a.hour * 3600 + a.minute * 60 + a.second) + Fraction(a.microsecond, 10 ** 6)


def _zone_de(origine: str, nom_fuseau: str | None):
    """Fuseau du dossier, seulement si l'origine porte bien son décalage de ce jour-là. Sinon None : l'heure reste à décalage fixe."""
    a = dt.datetime.fromisoformat(origine)
    if a.tzinfo is None or not nom_fuseau:
        return None
    tz = fuseau(nom_fuseau)
    return tz if a.astimezone(tz).utcoffset() == a.utcoffset() else None


def depuis_mural(origine: str, s, nom_fuseau: str | None, cote: str) -> tuple[Fraction, str | None]:
    """Secondes écoulées depuis `origine` pour une heure murale comptée depuis 0 h de son jour.

    La nuit d'un changement d'heure, l'écart réel n'est pas la différence des heures lues. Une heure qui existe deux fois garde sa lecture
    la plus tôt pour une borne basse (`cote` = « min »), la plus tard pour une borne haute. Une heure inexistante est refusée.
    """
    if _zone_de(origine, nom_fuseau) is None:
        return exact(s) - secondes_du_jour(origine), None
    a = dt.datetime.fromisoformat(origine)
    loc = instants_locaux(a.date().isoformat(), s, nom_fuseau)
    if loc["statut"] == "inexistante":
        raise ValueError(f"{afficher_heure(s)} n'existe pas ce jour-là : l'heure légale avance.")
    zero = _utc(a.astimezone(dt.UTC))
    vs = [v["utc_s"] - zero for v in loc["variantes"]]
    note = f"{afficher_heure(s)} existe deux fois cette nuit-là : les deux lectures restent possibles." if loc["statut"] == "ambigue" else None
    return (min(vs) if cote == "min" else max(vs)), note


def vers_mural(origine: str, s, nom_fuseau: str | None) -> Fraction:
    """Heure murale, comptée depuis 0 h du jour de l'origine, pour l'affichage seulement."""
    tz = _zone_de(origine, nom_fuseau)
    if tz is None:
        return exact(s) + secondes_du_jour(origine)
    a, x = dt.datetime.fromisoformat(origine), exact(s)
    d = (a.astimezone(dt.UTC) + dt.timedelta(seconds=x.numerator // x.denominator)).astimezone(tz)
    micro = Fraction(d.microsecond, 10 ** 6)
    return Fraction((d.date() - a.date()).days * JOUR + d.hour * 3600 + d.minute * 60 + d.second) + micro + (x - x.numerator // x.denominator)
