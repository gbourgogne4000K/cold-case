"""Un énoncé et le passage qu'il cite : renvoi à un autre endroit, mots et nombres communs.

Le renvoi différent se constate, il peut donc être refusé. L'absence de mot commun n'est qu'un indice : elle alerte, et préfère se taire
que se tromper (traduction, réponse courte, nombre en lettres, mot fléchi).
"""
from __future__ import annotations

import re

from .textes import normaliser

# --- Renvoi à une ligne ou à une page --------------------------------------------------------------

_SUITE = r"(?:\s*(?:-|–|,|;|et|à|a)\s*(?:[lLp]\.?\s?)?\d+)*"
_REPERE = re.compile(rf"(?<![\w'’])(?P<g>[lLp])(?P<n>\d+{_SUITE})(?!\w)")
_MOTS = re.compile(rf"(?<![\w'’])(?P<g>lignes?|pages?|pp?\.|ll?\.)\s*(?:n°\s*)?(?P<n>\d+{_SUITE})(?!\w)", re.IGNORECASE)
_PORTEE = 2000


def _numeros(t: str) -> list[int]:
    """« 2-5 » et « 2 à 5 » sont des plages, « 2, 5 » deux numéros."""
    res: list[int] = []
    for sep, n in re.findall(r"(-|–|,|;|et|à|a)?\s*(?:[lLp]\.?\s?)?(\d+)", t):
        v = int(n)
        res += range(res[-1] + 1, v + 1) if res and sep in ("-", "–", "à", "a") and res[-1] < v <= res[-1] + _PORTEE else [v]
    return res


def renvoi_different(enonce: str, debut: str, fin: str, passage: str) -> str | None:
    """Ligne ou page nommée par l'énoncé et absente de la citation [debut, fin], telle qu'elle est écrite. Sinon None.

    Une ligne nommée ne se compare pas à une page citée. « la ligne 4 du métro » n'est pas un renvoi quand le passage porte ce nombre.
    Un « L2 » majuscule n'est un repère que si la pièce écrit ainsi les siens : ailleurs, c'est une vertèbre ou un niveau.
    """
    a, b = (re.fullmatch(r"([lLp])(\d+)", x) for x in (debut, fin))
    if not a or not b:
        return None
    genre, cites = a[1].lower(), range(int(a[2]), int(b[2]) + 1)
    presents = None
    for motif in (_REPERE, _MOTS):
        for m in motif.finditer(enonce):
            g = m["g"]
            if g[0].lower() != genre or (g == "L" and a[1] != "L"):
                continue
            if all(n in cites for n in _numeros(m["n"])):
                continue
            if motif is _REPERE:
                if re.search(rf"(?<!\w){re.escape(m[0])}(?!\w)", passage):
                    continue
            else:
                presents = nombres(passage) if presents is None else presents
                if set(_numeros(m["n"])) <= presents:
                    continue
            return m[0].strip()
    return None


# --- Nombres ---------------------------------------------------------------------------------------

_UNITES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13,
           "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60, "septante": 70, "huitante": 80, "nonante": 90}
_SEULS = {"premier": 1, "premiere": 1, "seconde": 2, "second": 2, "deuxieme": 2, "troisieme": 3, "quatrieme": 4, "cinquieme": 5, "sixieme": 6, "septieme": 7, "huitieme": 8, "neuvieme": 9,
          "dixieme": 10, "demi": 30, "demie": 30, "quart": 15, "midi": 12, "minuit": 0, "dizaine": 10, "douzaine": 12, "quinzaine": 15, "vingtaine": 20, "centaine": 100}
_FORME = ("minuscules", "accents", "ligatures", "traits")


def _jetons(t: str) -> list[str]:
    return re.findall(r"[^\W_]+", normaliser(t, _FORME))


def _en_lettres(mots: list[str]) -> set[int]:
    res: set[int] = set()
    total = courant = dernier = 0
    vu = ""

    def poser():
        nonlocal total, courant, dernier, vu
        if vu and vu not in ("un", "une"):   # « une » seul est un article
            res.add(total + courant)
        total = courant = dernier = 0
        vu = ""
    for i, m in enumerate(mots):
        if m in _SEULS:
            poser()
            res.add(_SEULS[m])
        elif m in ("cent", "cents"):
            if courant >= 100:
                poser()
            courant, dernier, vu = (courant or 1) * 100, 100, f"{vu} {m}"
        elif m == "mille":
            total, courant, dernier, vu = (courant or 1) * 1000, 0, 1000, f"{vu} {m}"
        elif m in _UNITES:
            v = _UNITES[m]
            if v == 20 and courant % 100 == 4 and dernier == 4:
                courant, dernier = courant + 76, 20
            elif vu and not (dernier >= 100 or (dernier >= 20 and v < 20) or (dernier == 10 and 7 <= v <= 9)):
                poser()
                courant, dernier = v, v
            else:
                courant, dernier = courant + v, v
            vu = f"{vu} {m}".strip()
        elif not (m == "et" and dernier >= 20 and i + 1 < len(mots) and mots[i + 1] in ("un", "une", "onze")):
            poser()
    poser()
    return res


def nombres(t: str) -> set[int]:
    """Nombres entiers écrits en chiffres ou en lettres. « huit heures du soir » vaut aussi 20."""
    res = {int(re.sub(r"\D", "", m)) for m in re.findall(r"(?<!\d)\d{1,3}(?:[ \u00a0\u202f.]\d{3})+(?!\d)", t)}
    res |= {int(n) for n in re.findall(r"\d+", t)[:5000] if len(n) < 19}
    res |= _en_lettres(_jetons(t))
    if re.search(r"(?<!\w)(soir|après-midi|p\.?m)(?!\w)", t, re.IGNORECASE):
        res |= {n + 12 for n in res if 0 < n < 12}
    return res


# --- Mots communs ----------------------------------------------------------------------------------

_VIDES = frozenset("""
les des une aux ces ses mes nos vos leur leurs son mon ton notre votre cet cette que qui quoi dont donc mais pour par avec sans sous sur dans vers chez entre depuis pendant apres avant lors puis
elle elles ils lui eux nous vous moi toi soi est sont etait etaient ete etre sera serait seraient fut ont avait avaient avoir aura aurait eut ayant etant fait font faire faisait
pas plus moins tres peu bien aussi alors ainsi comme quand tout tous toute toutes autre autres meme memes rien jamais aucun aucune non oui ceci cela celui celle ceux celles
selon dit disait dire declare declarait indique precise affirme explique raconte rapporte temoin personne quelqu chose moment heure heures passage piece ligne page
""".split())
# Formes dont le début ne suffit pas à rapprocher les mots.
_FAMILLES = {f: fam[0] for fam in (x.split() for x in (
    "voir vu vue vus vues voit vois voient voyait voyais voyant vit virent verra", "aller va vais vont alle allee allait allaient ira", "venir vient viens viennent venu venue venait vint",
    "tenir tient tenu tenait tint", "prendre pris prise prend prenait prit", "mettre mis mise met mettait mit", "savoir sait sais su savait", "lire lu lue lit lisait", "recevoir recu recue recoit recevait",
    "pouvoir peut peux pu pouvait", "ouvrir ouvre ouvert ouverte ouverts ouvertes ouvrait ouvrit", "mourir mort morte meurt mourut deces decede", "partir part parti partie partait partit depart",
    "oeil yeux", "sortir sort sorti sortie sortait sortit", "dormir dort dormait", "boire bu boit buvait", "courir court courait couru", "fermer clos close closes")) for f in fam}
_LANGUES = {"fr": "le les des du et est dans pas au aux il elle je nous vous était étaient avec pour sur ce cette ont été à qu une l d j n s c".split(),
            "en": "the of and was were is in to that with he she it they at from by not had has his her when on".split(),
            "es": "el los las del y es en por con se una que no al era fue su lo".split(), "de": "der die das und ist war ein eine nicht mit von zu den dem im er sie es ich auf".split(),
            "it": "il lo gli di e è che non per con una era del della nel si al ha sono".split()}
_REPONSE = re.compile(r"^\W*(?:oui|non|si|exact\w*|effectivement|absolument|tout à fait|jamais|peut[- ]être|je ne (?:sais|me (?:rappelle|souviens)) (?:plus|pas)|aucun souvenir)(?!\w)", re.IGNORECASE)


def _importants(t: str) -> set[str]:
    return {_FAMILLES.get(m, m) for m in _jetons(t) if not m.isdigit() and (m in _FAMILLES or (len(m) >= 3 and m not in _VIDES and m not in _UNITES))}


def _proches(a: str, b: str) -> bool:
    if a == b:
        return True
    n = next((i for i, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))
    return n >= 4 and n * 5 >= min(len(a), len(b)) * 3


def _etranger(t: str) -> bool:
    """Le passage n'est manifestement pas en français : un énoncé français n'en reprend pas les mots."""
    mots = re.findall(r"[^\W\d_]+", t.lower())
    if mots and sum(bool(re.match(r"[a-zà-ÿœ]", m)) for m in mots) * 2 < len(mots):
        return True
    scores = {k: sum(m in v for m in mots) for k, v in _LANGUES.items()}
    return max(v for k, v in scores.items() if k != "fr") > scores["fr"]


def sans_appui(enonce: str, passage: str, *autour: str | None) -> bool:
    """Vrai si ni un nombre ni un mot important de l'énoncé ne se retrouve dans le passage, sa traduction ou la question posée (`autour`)."""
    mots, chiffres = _importants(enonce), nombres(enonce)
    if not mots and not chiffres or _REPONSE.match(passage):
        return False
    support = "\n".join([passage, *(x for x in autour if x)])
    if chiffres & nombres(support):
        return False
    la = _importants(support)
    if any(_proches(m, x) for m in mots for x in la):
        return False
    if set(re.findall(r"(?<![\w'’])[A-Z]\d*(?![\w'’])", enonce)) & set(re.findall(r"(?<![\w'’])[A-Z]\d*(?![\w'’])", support)):   # « R », « P1 » : une personne désignée par une lettre
        return False
    return not _etranger(passage)
