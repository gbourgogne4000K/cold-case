"""Réseau temporel simple : contraintes min ≤ vers − de ≤ max entre instants.

Cohérence par Bellman-Ford : un cycle de poids négatif est une impossibilité. Les bornes exclues sont portées par un second
terme infinitésimal, donc une égalité sur une borne exclue est bien un conflit.

Une horloge est une variable du réseau : chaque lecture x s'écrit « x − horloge dans [brut] ». Deux lectures de la même
horloge partagent ainsi la même erreur, qui disparaît de leur différence.

Contrainte : {id, de, vers, min?, max?, min_inclus?, max_inclus?}. Une borne None n'impose rien.
Statuts : « coherent » (séquence témoin revérifiée), « conflit » (contraintes en cause), « calcul_partiel » (limite atteinte, rien n'est établi).
"""
from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from fractions import Fraction
from math import lcm

from .exact import Intervalle, exact_ou_rien, rendre

VERSION = "1.0"
ORIGINE = "@origine"
LIMITE = 20_000_000  # relaxations d'arcs


class LimiteAtteinte(Exception):
    """Le budget de calcul est épuisé. Cela n'établit aucune impossibilité."""


class _Budget:
    def __init__(self, limite: int):
        self.reste = limite

    def payer(self, n: int) -> None:
        self.reste -= n
        if self.reste < 0:
            raise LimiteAtteinte


def _iv(c: Mapping) -> Intervalle:
    return Intervalle(exact_ou_rien(c.get("min")), exact_ou_rien(c.get("max")), c.get("min_inclus", True), c.get("max_inclus", True))


def horloge(nom: str, mini, maxi) -> dict:
    """Décalage commun d'une horloge, comme une seule inconnue bornée."""
    return {"id": f"horloge:{nom}", "de": ORIGINE, "vers": f"@horloge:{nom}", "min": mini, "max": maxi}


def lecture(id_: str, evenement: str, nom_horloge: str, mini, maxi) -> dict:
    """Heure brute de l'événement sur cette horloge."""
    return {"id": id_, "de": f"@horloge:{nom_horloge}", "vers": evenement, "min": mini, "max": maxi}


def borne(id_: str, evenement: str, mini, maxi, min_inclus: bool = True, max_inclus: bool = True) -> dict:
    """Bornes sur l'heure de référence."""
    return {"id": id_, "de": ORIGINE, "vers": evenement, "min": mini, "max": maxi, "min_inclus": min_inclus, "max_inclus": max_inclus}


def _arcs(contraintes: Sequence[Mapping]):
    """(u, v, (poids entier, strict), id) pour v − u ≤ poids. Les poids sont ramenés à un dénominateur commun."""
    ivs, vus = [], set()
    for c in contraintes:
        if c["id"] in vus:
            raise ValueError(f"Identifiant de contrainte en double : {c['id']}")
        vus.add(c["id"])
        ivs.append((c, _iv(c)))
    den = lcm(1, *(x.denominator for _, iv in ivs for x in (iv.min, iv.max) if x is not None))
    noeuds = {ORIGINE: 0}
    arcs = []
    for c, iv in ivs:
        u, v = (noeuds.setdefault(c[k], len(noeuds)) for k in ("de", "vers"))
        if iv.max is not None:
            arcs.append((u, v, int(iv.max * den), 0 if iv.max_inclus else -1, c["id"]))
        if iv.min is not None:
            arcs.append((v, u, int(-iv.min * den), 0 if iv.min_inclus else -1, c["id"]))
    return noeuds, arcs, den


def _relaxer(n: int, arcs, departs: Collection[int] | None, budget: _Budget):
    """Distances lexicographiques (poids, −nombre de bornes exclues). Renvoie (distances, cycle négatif d'arcs ou None)."""
    dist: list = [(0, 0) if departs is None or i in departs else None for i in range(n)]
    pred: list = [None] * n
    dernier = None
    for _ in range(n + 1):
        budget.payer(len(arcs) + 1)
        dernier = None
        for a in arcs:
            u, v, w, s, _id = a
            du = dist[u]
            if du is None:
                continue
            d = (du[0] + w, du[1] + s)
            if dist[v] is None or d < dist[v]:
                dist[v], pred[v], dernier = d, a, v
        if dernier is None:
            return dist, None
    x = dernier
    for _ in range(n):
        x = pred[x][0]
    cycle, y = [], x
    while True:
        a = pred[y]
        cycle.append(a)
        y = a[0]
        if y == x:
            return dist, cycle[::-1]


def _temoin(noeuds, arcs, den, dist) -> dict[str, Fraction]:
    """Valeurs exactes : les bornes exclues sont respectées par un petit pas rationnel calculé sur les marges réelles."""
    ecart = max((abs(d[1]) for d in dist), default=0)
    pas = Fraction(1)
    if ecart:
        marges = [w - (dist[v][0] - dist[u][0]) for u, v, w, _s, _ in arcs]
        pas = min([Fraction(m, 2 * ecart + 1) for m in marges if m > 0], default=Fraction(1))
    val = [Fraction(d[0]) + pas * d[1] for d in dist]
    o = val[0]
    return {nom: (val[i] - o) / den for nom, i in noeuds.items()}


def verifier(contraintes: Sequence[Mapping], temoin: Mapping[str, object]) -> list[str]:
    """Contraintes violées par une séquence. Relit les contraintes d'origine, sans passer par le graphe."""
    t = {k: exact_ou_rien(v) for k, v in temoin.items()}
    t.setdefault(ORIGINE, Fraction(0))
    return [c["id"] for c in contraintes if not _iv(c).contient(t[c["vers"]] - t[c["de"]])]


def _actives(contraintes, desactivees) -> list[Mapping]:
    inconnues = set(desactivees) - {c["id"] for c in contraintes}
    if inconnues:
        raise ValueError(f"Contrainte inconnue : {', '.join(sorted(inconnues))}")
    return [c for c in contraintes if c["id"] not in set(desactivees)]


def resoudre(contraintes: Sequence[Mapping], *, desactivees: Collection[str] = (), limite: int = LIMITE) -> dict:
    """Cohérence globale, bornes propagées et séquence témoin, ou conflit réduit et chiffré."""
    actives, budget = _actives(contraintes, desactivees), _Budget(limite)
    base = {"desactivees": sorted(desactivees), "contraintes": len(actives)}
    try:
        noeuds, arcs, den = _arcs(actives)
        dist, cycle = _relaxer(len(noeuds), arcs, None, budget)
        if cycle:
            return {**base, "statut": "conflit", **_reduire(actives, cycle, den, budget)}
        temoin = _temoin(noeuds, arcs, den, dist)
        if violees := verifier(actives, temoin):
            raise AssertionError(f"Séquence témoin refusée par {violees}")
        return {**base, "statut": "coherent", "temoin": _publier(temoin), "bornes": _bornes(noeuds, arcs, den, budget)}
    except LimiteAtteinte:
        return {**base, "statut": "calcul_partiel", "motif": f"Limite de {limite} relaxations atteinte : ni cohérence ni conflit ne sont établis."}


def _publier(temoin: Mapping) -> dict:
    return {k: rendre(v) for k, v in temoin.items() if k != ORIGINE}


def _bornes(noeuds, arcs, den, budget) -> dict:
    """Fenêtre propagée de chaque instant depuis l'origine : aval vers amont et amont vers aval."""
    hauts, _ = _relaxer(len(noeuds), arcs, {0}, budget)
    bas, _ = _relaxer(len(noeuds), [(v, u, w, s, i) for u, v, w, s, i in arcs], {0}, budget)
    res = {}
    for nom, i in noeuds.items():
        if nom == ORIGINE:
            continue
        h, b = hauts[i], bas[i]
        res[nom] = Intervalle(None if b is None else Fraction(-b[0], den), None if h is None else Fraction(h[0], den),
                              b is None or b[1] == 0, h is None or h[1] == 0).json()
    return res


def _reduire(actives, cycle, den, budget) -> dict:
    """Suppression successive depuis le cycle trouvé. « minimal » n'est vrai que si chaque retrait a été essayé et rétablit la cohérence."""
    ids = {a[4] for a in cycle}
    garde, minimal = [c for c in actives if c["id"] in ids], False
    try:
        for c in list(garde):
            essai = [x for x in garde if x is not c]
            if _cycle(essai, budget):
                garde = essai
        minimal = bool(garde) and _cycle(garde, budget) is not None and all(_cycle([x for x in garde if x is not c], budget) is None for c in garde)
        noeuds, arcs, den = _arcs(garde)
        cycle = _relaxer(len(noeuds), arcs, None, budget)[1]
    except LimiteAtteinte:
        minimal = False
    poids = sum(a[2] for a in cycle)
    return {"conflit": [c["id"] for c in garde], "minimal": minimal, "deficit": rendre(Fraction(-poids, den)),
            "bornes_exclues": poids == 0, "chaine": [a[4] for a in cycle]}


def _cycle(contraintes, budget):
    noeuds, arcs, _ = _arcs(contraintes)
    return _relaxer(len(noeuds), arcs, None, budget)[1]


def comparer(contraintes: Sequence[Mapping], variantes: Mapping[str, Collection[str]], limite: int = LIMITE) -> list[dict]:
    """Résout chaque variante (contraintes désactivées) sans toucher à la référence."""
    res = []
    for nom, off in variantes.items():
        r = resoudre(contraintes, desactivees=off, limite=limite)
        res.append({"variante": nom, **{k: r[k] for k in ("desactivees", "statut", "conflit", "deficit", "minimal", "temoin", "bornes", "motif") if k in r}})
    return res


def relation(contraintes: Sequence[Mapping], x: str, y: str, limite: int = LIMITE) -> str:
    """Ordre imposé entre deux instants.

    « avant » et « apres » : jamais ensemble. « avant_ou_ensemble » et « apres_ou_ensemble » : l'égalité reste possible.
    « simultane », « libre » (les deux sens sont possibles), « conflit » ou « calcul_partiel ».
    """
    budget = _Budget(limite)

    def tient(p, q, **kw):
        return _cycle([*contraintes, {"id": "?", "de": p, "vers": q, "min": 0, **kw}], budget) is None
    try:
        xy, yx, ensemble = tient(x, y, min_inclus=False), tient(y, x, min_inclus=False), tient(x, y, max=0)
    except LimiteAtteinte:
        return "calcul_partiel"
    if xy and yx:
        return "libre"
    if not (xy or yx):
        return "simultane" if ensemble else "conflit"
    return ("avant" if xy else "apres") + ("_ou_ensemble" if ensemble else "")


def ordres(contraintes: Sequence[Mapping], evenements: Sequence[str], maximum: int = 20, limite: int = LIMITE) -> dict:
    """Ordres de passage compatibles, énumérés par retour arrière. La liste est partielle si `maximum` ou `limite` est atteint.

    Deux événements simultanés peuvent apparaître dans les deux sens. Le nombre d'ordres n'est pas une probabilité.
    """
    budget, res, partiel = _Budget(limite), [], False

    def etendre(ordre, reste, cs):
        nonlocal partiel
        if not reste:
            if len(res) == maximum:
                partiel = True
                return
            r = resoudre(cs, limite=max(budget.reste, 0))
            if r["statut"] != "coherent":
                raise LimiteAtteinte
            res.append({"ordre": ordre, "temoin": {e: r["temoin"][e] for e in ordre}})
            return
        for e in reste:
            if partiel:
                return
            # e passe avant tous les événements restants
            plus = [*cs, *({"id": f"?{e}<{f}", "de": e, "vers": f, "min": 0} for f in reste if f != e)]
            if _cycle(plus, budget) is None:
                etendre([*ordre, e], [f for f in reste if f != e], plus)
    try:
        if _cycle(contraintes, budget) is None:
            # un événement sans contrainte reste libre : il est rattaché à l'origine sans borne
            etendre([], list(evenements), [*contraintes, *({"id": f"?{e}", "de": ORIGINE, "vers": e} for e in evenements)])
    except LimiteAtteinte:
        partiel = True
    return {"ordres": res, "partiel": partiel, "maximum": maximum}


def paires_compatibles(contraintes: Sequence[Mapping]) -> bool:
    """Vrai si les contraintes prises deux à deux sont toutes compatibles. Ne dit rien de l'ensemble."""
    b = _Budget(LIMITE)
    return all(_cycle([c, d], b) is None for i, c in enumerate(contraintes) for d in contraintes[i + 1:])
