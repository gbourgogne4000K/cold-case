"""Ce qu'une tâche reçoit du registre quand tout ne tient pas. Rien n'est coupé en silence : chaque élément absent est nommé.

Les éléments courts et structurants (hypothèses, tests, écarts, conclusions, journal) passent d'abord et vont à chaque partie. Le reste se répartit,
en commençant par ce dont les premiers dépendent.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import select

from backend.domain.contexte import Ctx
from backend.storage import depot
from backend.storage.models import Lien, Objet

from . import provisoire

OBJETS_MAX, FICHES_MAX, PARTIES_MAX = 150, 40, 4      # éléments par tâche, fiches par tâche, tâches par rôle
STRUCTURANTES = ("H", "T", "D", "CONCL", "J")
NOMBREUSES = ("E", "A")                               # servies en dernier


@dataclass
class Partie:
    lot: list[dict] = field(default_factory=list)
    omis: dict[str, list[str]] = field(default_factory=dict)       # dans aucune tâche
    ailleurs: dict[str, list[str]] = field(default_factory=dict)   # dans une autre partie du même travail


def plages(codes) -> list[str]:
    """« A001 à A004 » pour des numéros qui se suivent. Un code absent de la liste n'est jamais couvert par une plage."""
    res: list[list[str]] = []
    def cle(c):
        m = re.fullmatch(r"(.*?)(\d+)", c)
        return (m[1], int(m[2])) if m else (c, -1)
    for c in sorted(codes, key=cle):
        p, n = cle(c)
        if res and n >= 0 and cle(res[-1][-1]) == (p, n - 1):
            res[-1].append(c)
        else:
            res.append([c])
    return [x[0] if len(x) == 1 else f"{x[0]}, {x[1]}" if len(x) == 2 else f"{x[0]} à {x[-1]}" for x in res]


def codes_de(ps: list[str]) -> list[str]:
    """L'inverse de `plages`."""
    res = []
    for p in ps:
        a, _, b = p.partition(" à ")
        if b:
            m, n = re.fullmatch(r"(.*?)(\d+)", a), re.fullmatch(r"(.*?)(\d+)", b)
            res += [f"{m[1]}{i:0{len(m[2])}d}" for i in range(int(m[2]), int(n[2]) + 1)]
        else:
            res += p.split(", ")
    return res


def _rangs(ctx: Ctx, depart: list) -> dict:
    """Distance à un élément de départ, par les liens des révisions courantes : 1 pour un appui direct, 2 pour l'appui d'un appui."""
    rangs, front = {}, set(depart)
    for d in (1, 2):
        if not front:
            break
        cibles = set(ctx.db.scalars(select(Lien.cible_objet).join(Objet, (Objet.id == Lien.objet_id) & (Objet.rev == Lien.objet_rev))
                                    .where(Lien.case_id == ctx.case.id, Lien.objet_id.in_(front), Lien.cible_objet.is_not(None))))
        front = cibles - set(depart) - set(rangs)
        rangs |= dict.fromkeys(front, d)
    return rangs


def _par_categorie(vues) -> dict[str, list[str]]:
    res: dict[str, list[str]] = {}
    for v in vues:
        res.setdefault("fiches" if v.objet.categorie == "MOD" else v.objet.categorie, []).append(v.code)
    return res


def _morceaux(x: list, n: int) -> list[list]:
    return [x[i:i + n] for i in range(0, len(x), n)] or [[]]


def repartir(ctx: Ctx, categories, modules, *, autour: str | None = None, provisoires: list = ()) -> list[Partie]:
    """Une partie au moins. `autour` : une seule partie, choisie pour cet élément (une séquence ne se déroule qu'une fois)."""
    listes = {c: [*depot.lister(ctx, c), *(v for v in provisoires if v.objet.categorie == c)] for c in categories}
    tete = [v for c in STRUCTURANTES if c in listes for v in listes[c]]
    if "J" in listes:   # le journal peut être long : ses entrées récentes d'abord, après tous les autres
        tete = [v for v in tete if v.objet.categorie != "J"] + sorted(listes["J"], key=lambda v: v.code, reverse=True)[:30]
    reserve = OBJETS_MAX * 2 // 3   # il reste toujours de la place pour des appuis
    base, trop = tete[:reserve], tete[reserve:]
    gardes = {v.code for v in tete}
    suite = trop + [v for v in listes.get("J", []) if v.code not in gardes]
    corps = [v for c in (*(x for x in categories if x not in STRUCTURANTES + NOMBREUSES), *(x for x in NOMBREUSES if x in listes)) for v in listes[c]]
    def distances(vues):
        reels = _rangs(ctx, [v.objet.id for v in vues if not hasattr(v, "proposition")])
        appuis = {c for v in vues if hasattr(v, "proposition") for c in v.appuis}   # un élément provisoire n'a pas de lien en base : il porte les siens
        return lambda v: 1 if v.code in appuis else reels.get(v.objet.id, 3)
    rang = distances([v for v in base if autour is None or v.code == autour])
    large = (lambda v: 3) if autour is None else distances(base)
    nombreuses = set(NOMBREUSES)
    corps.sort(key=lambda v: (v.objet.categorie in nombreuses, rang(v), large(v)))   # tri stable : l'ordre des codes départage
    fiches = sorted((v for m in modules for v in [*depot.lister(ctx, "MOD", module=m), *(x for x in provisoires if x.objet.module == m and x.objet.categorie == "MOD")]), key=lambda v: v.revision.cree_le, reverse=True)   # les plus récentes d'abord
    blocs, lots_fiches = _morceaux(trop + corps, OBJETS_MAX - len(base)), _morceaux(fiches, FICHES_MAX)
    reste_j = suite[len(trop):]
    n = 1 if autour else min(PARTIES_MAX, max(len(blocs), len(lots_fiches)))
    parties, servis = [], set()
    for i in range(n):
        vues = [*base, *(blocs[i] if i < len(blocs) else blocs[i % len(blocs)]), *lots_fiches[i % len(lots_fiches)]]
        servis |= {v.code for v in vues}
        parties.append((vues, {v.code for v in vues}))
    toutes = [*tete, *reste_j, *corps, *fiches]
    return [Partie([{"objet": v.code, "rev": v.objet.rev, **({"provisoire": v.proposition} if hasattr(v, "proposition") else {})} for v in vues], _par_categorie(v for v in toutes if v.code not in servis),
                   _par_categorie(v for v in toutes if v.code in servis and v.code not in codes)) for vues, codes in parties]


def visibles(ctx: Ctx, absents: dict[str, list[str]]) -> dict[str, list[str]]:
    """Les mêmes listes, relues avec les droits du moment : un code devenu interdit n'est plus nommé."""
    if not absents:
        return {}
    permis = {v.code for c in absents for v in depot.lister(ctx, "MOD" if c == "fiches" else c)}
    return {c: x for c, codes in absents.items() if (x := [k for k in codes if k in permis or provisoire.est_provisoire(k)])}
