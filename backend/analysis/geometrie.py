"""Visée exacte entre un point d'observation et une cible, avec obstacles opaques.

Trois états pour un segment : « bloque » (il traverse l'intérieur d'un volume), « rasant » (il ne fait que toucher un bord,
la limite n'est pas tranchée), « libre ». Un résultat libre est un dégagement géométrique, jamais une perception.

Volumes : {nom, type: "boite", min: [x,y,z], max: [x,y,z]}
          {nom, type: "prisme", base: [[x,y], …], bas, haut}
          {nom, type: "mur", de: [x,y], a: [x,y], bas, haut, ouvertures: [{debut, fin, bas, haut}]}  (épaisseur nulle, debut et fin
          en part de la longueur, de 0 à 1)
Une boîte d'épaisseur nulle sur un axe est un écran mince et bloque quand on la traverse.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction

from .exact import exact, racine_affichee, rendre

VERSION = "1.0"
Point = tuple[Fraction, ...]


def point(p: Sequence) -> Point:
    return tuple(exact(x) for x in p)


def _sur(a: Point, d: Point, t: Fraction) -> Point:
    return tuple(x + t * v for x, v in zip(a, d, strict=True))


# --- Noyau 3D --------------------------------------------------------------------------------------

def _boite(o: Point, c: Point, v: Mapping) -> str:
    mi, ma = point(v["min"]), point(v["max"])
    if any(a > b for a, b in zip(mi, ma, strict=True)):
        raise ValueError(f"Boîte à l'envers : {v.get('nom')}")
    f0, f1, o0, o1 = Fraction(0), Fraction(1), Fraction(0), Fraction(1)  # fermé, puis ouvert
    ouvert, plan = True, None
    for x, y, a, b in zip(o, c, mi, ma, strict=True):
        d = y - x
        if d == 0:
            if not a <= x <= b:
                return "libre"
            if x in (a, b):  # longe une face, ou glisse dans le plan d'un écran mince
                ouvert = False
            continue
        t0, t1 = sorted(((a - x) / d, (b - x) / d))
        f0, f1 = max(f0, t0), min(f1, t1)
        if a == b:
            plan = t0 if plan in (None, t0) else -1
        else:
            o0, o1 = max(o0, t0), min(o1, t1)
    if f0 > f1:
        return "libre"
    if ouvert and (o0 < plan < o1 if plan is not None else o0 < o1):
        return "bloque"
    return "rasant"


def _dans_polygone(p: Point, base: list[Point]) -> str:
    """« dedans », « bord » ou « dehors », par comptage exact des croisements."""
    x, y = p
    dedans = False
    for (x1, y1), (x2, y2) in zip(base, base[1:] + base[:1], strict=True):
        if (x - x1) * (y2 - y1) == (y - y1) * (x2 - x1) and min(x1, x2) <= x <= max(x1, x2) and min(y1, y2) <= y <= max(y1, y2):
            return "bord"
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            dedans = not dedans
    return "dedans" if dedans else "dehors"


def _croisements(a: Point, d: Point, p: Point, q: Point) -> list[Fraction]:
    """Paramètres t où la droite a + t d (en plan) rencontre le segment pq. Les deux extrémités s'ils sont alignés."""
    e = (q[0] - p[0], q[1] - p[1])
    det = d[0] * e[1] - d[1] * e[0]
    w = (p[0] - a[0], p[1] - a[1])
    if det == 0:
        if w[0] * d[1] != w[1] * d[0] or d == (0, 0):
            return []
        k = 0 if d[0] else 1
        return [(s[k] - a[k]) / d[k] for s in (p, q)]
    u = (w[0] * d[1] - w[1] * d[0]) / det
    return [(w[0] * e[1] - w[1] * e[0]) / det] if 0 <= u <= 1 else []


def aire(base: Sequence[Sequence]) -> Fraction:
    b = [point(p) for p in base]
    return abs(sum((p[0] * q[1] - q[0] * p[1] for p, q in zip(b, b[1:] + b[:1], strict=True)), Fraction(0))) / 2


def _prisme(o: Point, c: Point, v: Mapping) -> str:
    base, bas, haut = [point(p) for p in v["base"]], exact(v["bas"]), exact(v["haut"])
    if len(base) < 3 or aire(base) == 0 or bas > haut:
        raise ValueError(f"Prisme sans volume : {v.get('nom')}")
    d = _sur(c, o, Fraction(-1))
    ts = {Fraction(0), Fraction(1)}
    for p, q in zip(base, base[1:] + base[:1], strict=True):
        ts |= {t for t in _croisements(o[:2], d[:2], p, q) if 0 <= t <= 1}
    if d[2]:
        ts |= {t for z in (bas, haut) if 0 <= (t := (z - o[2]) / d[2]) <= 1}
    ts = sorted(ts)
    plat = bas == haut  # dalle mince : elle bloque au croisement
    for t in ts if plat and d[2] else [(x + y) / 2 for x, y in zip(ts, ts[1:], strict=False)]:
        p = _sur(o, d, t)
        if _dans_polygone(p[:2], base) == "dedans" and (p[2] == bas and d[2] != 0 if plat else bas < p[2] < haut) and 0 < t < 1:
            return "bloque"
    for t in [*ts, *((x + y) / 2 for x, y in zip(ts, ts[1:], strict=False))]:
        p = _sur(o, d, t)
        if bas <= p[2] <= haut and _dans_polygone(p[:2], base) != "dehors":
            return "rasant"
    return "libre"


def _mur(o: Point, c: Point, v: Mapping) -> str:
    p, q, bas, haut = point(v["de"]), point(v["a"]), exact(v["bas"]), exact(v["haut"])
    if p == q or bas >= haut:
        raise ValueError(f"Mur sans surface : {v.get('nom')}")
    d = _sur(c, o, Fraction(-1))
    ts = [t for t in _croisements(o[:2], d[:2], p, q) if 0 <= t <= 1]
    if not ts:
        return "libre"
    e, pire = (q[0] - p[0], q[1] - p[1]), "libre"
    aligne = d[0] * e[1] == d[1] * e[0]
    for t in ts:
        x = _sur(o, d, t)
        k = 0 if e[0] else 1
        u, z = (x[k] - p[k]) / e[k], x[2]
        if not bas <= z <= haut:
            continue
        etat = "rasant" if aligne or u in (0, 1) or z in (bas, haut) or t in (0, 1) else "bloque"
        for b in v.get("ouvertures") or []:
            u0, u1, z0, z1 = (exact(b[n]) for n in ("debut", "fin", "bas", "haut"))
            if u0 < u < u1 and z0 < z < z1:
                etat = "libre"
            elif u0 <= u <= u1 and z0 <= z <= z1 and etat == "bloque":
                etat = "rasant"
        if etat == "bloque":
            return "bloque"
        pire = "rasant" if etat == "rasant" else pire
    return pire


_TESTS = {"boite": _boite, "prisme": _prisme, "mur": _mur}


def croiser(oeil: Sequence, cible: Sequence, volume: Mapping) -> str:
    """« bloque », « rasant » ou « libre » pour un segment et un volume."""
    o, c = point(oeil), point(cible)
    if o == c:
        raise ValueError("L'œil et la cible sont au même point.")
    return _TESTS[volume.get("type", "boite")](o, c, volume)


def visee(oeil: Sequence, cible: Sequence, volumes: Sequence[Mapping]) -> dict:
    """Ligne de vue géométrique. `degage` n'est vrai que si aucun volume n'est traversé ni touché."""
    if point(oeil) == point(cible):
        raise ValueError("L'œil et la cible sont au même point.")
    etats = [{"nom": v["nom"], "etat": croiser(oeil, cible, v)} for v in volumes]
    bloquants, rasants = ([e["nom"] for e in etats if e["etat"] == s] for s in ("bloque", "rasant"))
    return {"etat": "bloque" if bloquants else "rasant" if rasants else "libre", "degage": not bloquants and not rasants,
            "bloquants": bloquants, "rasants": rasants}


# --- Coupe 2D --------------------------------------------------------------------------------------

def _empreinte(o: Point, c: Point, v: Mapping) -> list[tuple[Fraction, Fraction, Fraction, Fraction]]:
    """Tranches (t0, t1, bas, haut) du volume dans le plan vertical de visée. t0 = t1 pour un écran mince."""
    d = (c[0] - o[0], c[1] - o[1])
    type_ = v.get("type", "boite")
    if type_ == "mur":
        p, q, bas, haut = point(v["de"]), point(v["a"]), exact(v["bas"]), exact(v["haut"])
        e, res = (q[0] - p[0], q[1] - p[1]), []
        if d[0] * e[1] == d[1] * e[0]:
            return []  # mur vu par la tranche
        for t in _croisements(o[:2], d, p, q):
            k = 0 if e[0] else 1
            u, pleins = (o[k] + t * d[k] - p[k]) / e[k], [(bas, haut)]
            if not 0 < t < 1 or u in (0, 1):
                continue
            for b in v.get("ouvertures") or []:
                u0, u1, z0, z1 = (exact(b[n]) for n in ("debut", "fin", "bas", "haut"))
                if u0 <= u <= u1:
                    pleins = [m for x, y in pleins for m in ((x, min(y, z0)), (max(x, z1), y)) if m[0] < m[1]]
            res += [(t, t, x, y) for x, y in pleins]
        return res
    if type_ == "boite":
        mi, ma = point(v["min"]), point(v["max"])
        t0, t1, plan = Fraction(0), Fraction(1), None
        for k in (0, 1):
            if d[k] == 0:
                if not mi[k] < o[k] < ma[k]:
                    return []
                continue
            a, b = sorted(((mi[k] - o[k]) / d[k], (ma[k] - o[k]) / d[k]))
            if a == b:
                plan = a if plan in (None, a) else Fraction(-1)
            else:
                t0, t1 = max(t0, a), min(t1, b)
        if plan is not None:
            return [(plan, plan, mi[2], ma[2])] if t0 < plan < t1 else []
        if t0 >= t1:
            return []
        return [(t0, t1, mi[2], ma[2])]
    base = [point(p) for p in v["base"]]
    ts = {Fraction(0), Fraction(1)}
    for p, q in zip(base, base[1:] + base[:1], strict=True):
        ts |= {t for t in _croisements(o[:2], d, p, q) if 0 <= t <= 1}
    ts, res = sorted(ts), []
    for a, b in zip(ts, ts[1:], strict=False):
        m = (a + b) / 2
        if _dans_polygone((o[0] + m * d[0], o[1] + m * d[1]), base) == "dedans":
            res.append((a, b, exact(v["bas"]), exact(v["haut"])))
    return res


def coupe(oeil: Sequence, cible: Sequence, volumes: Sequence[Mapping]) -> dict:
    """Coupe dans le plan vertical de visée. L'abscisse exacte `t` va de 0 (œil) à 1 (cible) ; `x` n'est qu'un affichage en distance."""
    o, c = point(oeil), point(cible)
    carre = (c[0] - o[0]) ** 2 + (c[1] - o[1]) ** 2
    if carre == 0:
        raise ValueError("Visée verticale : aucune coupe horizontale ne la représente.")
    dist, pente, obs, touches = racine_affichee(carre, 4), c[2] - o[2], [], []
    for v in volumes:
        for t0, t1, bas, haut in _empreinte(o, c, v):
            z0, z1 = o[2] + t0 * pente, o[2] + t1 * pente
            bloque = bas < z0 < haut if t0 == t1 and bas < haut else max(z0, z1) > bas and min(z0, z1) < haut if bas < haut else min(z0, z1) < bas < max(z0, z1)
            if bloque and v["nom"] not in touches:
                touches.append(v["nom"])
            obs.append({"nom": v["nom"], "t_debut": t0, "t_fin": t1, "x": t0 * dist, "x_fin": t1 * dist, "bas": bas, "haut": haut, "bloque": bloque,
                        "hauteur_visee": [z0, z1]})
    return rendre({"distance": dist, "oeil": [0, o[2]], "cible": [dist, c[2]], "obstacles": obs, "bloquants": touches})


def seuil_hauteur(oeil: Sequence, cible: Sequence, volume: Mapping) -> Fraction | None:
    """Hauteur du sommet, au-dessus de laquelle ce volume bloque la visée. À cette hauteur exacte la visée est rasante.

    None si le volume n'est pas sur le plan de visée, ou si sa base est déjà au-dessus de la ligne.
    """
    o, c = point(oeil), point(cible)
    bas = [(min(z0, z1), b, max(z0, z1)) for t0, t1, b, _h in _empreinte(o, c, volume)
           for z0, z1 in [(o[2] + t0 * (c[2] - o[2]), o[2] + t1 * (c[2] - o[2]))]]
    utiles = [max(z, b) for z, b, zmax in bas if b < zmax]
    return min(utiles) if utiles else None


# --- Surface visible, champ et variations ----------------------------------------------------------

def part_visible(oeil: Sequence, surface: Mapping, volumes: Sequence[Mapping]) -> dict:
    """Part d'un rectangle {coin, cote_u, cote_v, colonnes, lignes} visible depuis l'œil.

    Échantillonnage : le centre de chaque case d'une grille colonnes × lignes. Dénominateur : nombre total de cases.
    """
    coin, u, v = point(surface["coin"]), point(surface["cote_u"]), point(surface["cote_v"])
    nu, nv = int(surface["colonnes"]), int(surface["lignes"])
    if nu < 1 or nv < 1 or nu * nv > 10_000:
        raise ValueError("Grille entre 1 et 10 000 points.")
    if all(u[i] * v[j] == u[j] * v[i] for i in range(3) for j in range(3)):
        raise ValueError("La surface cible est plate sur une ligne : aucun dénominateur.")
    points = []
    for j in range(nv):
        for i in range(nu):
            a, b = Fraction(2 * i + 1, 2 * nu), Fraction(2 * j + 1, 2 * nv)
            p = tuple(coin[k] + a * u[k] + b * v[k] for k in range(3))
            points.append({"point": rendre(list(p)), "etat": visee(oeil, p, volumes)["etat"]})
    n = {e: sum(p["etat"] == e for p in points) for e in ("libre", "rasant", "bloque")}
    return {"visibles": n["libre"], "rasants": n["rasant"], "masques": n["bloque"], "denominateur": len(points), "part": rendre(Fraction(n["libre"], len(points))),
            "echantillonnage": f"centres de {nu} × {nv} cases égales", "points": points}


def dans_champ(oeil: Sequence, direction: Sequence, demi_ouverture: object, cible: Sequence) -> bool:
    """Cible dans le cône d'observation. `demi_ouverture` est la demi-largeur couverte à une unité de distance (tangente du demi-angle)."""
    o, d, c, k = point(oeil), point(direction), point(cible), exact(demi_ouverture)
    w = tuple(x - y for x, y in zip(c, o, strict=True))
    dd, dw, ww = (sum((a * b for a, b in zip(p, q, strict=True)), Fraction(0)) for p, q in ((d, d), (d, w), (w, w)))
    if dd == 0:
        raise ValueError("Direction d'observation nulle.")
    return dw > 0 and ww * dd - dw * dw <= k * k * dw * dw


def modifier(scene: Mapping, parametre: str, valeur) -> dict:
    """Copie de la scène avec une seule cote changée : « oeil.z », « cible.x », « <nom>.haut », « <nom>.bas », « <nom>.absent »."""
    nom, _, cote = parametre.rpartition(".")
    s = {"oeil": list(scene["oeil"]), "cible": list(scene["cible"]), "volumes": [dict(v) for v in scene["volumes"]]}
    if nom in ("oeil", "cible"):
        if cote not in ("x", "y", "z"):
            raise ValueError(f"Cote inconnue : {parametre}")
        s[nom]["xyz".index(cote)] = rendre(exact(valeur))
        return s
    v = next((v for v in s["volumes"] if v["nom"] == nom), None)
    if v is None:
        raise ValueError(f"Aucun élément nommé « {nom} ».")
    if cote == "absent":
        s["volumes"].remove(v)
    elif cote in ("bas", "haut"):
        if v.get("type", "boite") == "boite":
            cle = "min" if cote == "bas" else "max"
            v[cle] = [*v[cle][:2], rendre(exact(valeur))]
        else:
            v[cote] = rendre(exact(valeur))
    else:
        raise ValueError(f"Cote inconnue : {parametre}")
    return s


def faire_varier(scene: Mapping, parametre: str, valeurs: Sequence) -> dict:
    """Essais à caméra identique, une cote à la fois. Le seuil est exact pour un sommet d'obstacle, sinon encadré par les essais."""
    essais, seuil = [], None
    for x in valeurs:
        s = modifier(scene, parametre, x)
        essais.append({"valeur": rendre(exact(x)), **visee(s["oeil"], s["cible"], s["volumes"])})
    nom, _, cote = parametre.rpartition(".")
    v = next((v for v in scene["volumes"] if v["nom"] == nom), None)
    if cote == "haut" and v:
        h = seuil_hauteur(scene["oeil"], scene["cible"], v)
        seuil = None if h is None else {"valeur": rendre(h), "exact": True, "sens": "bloque au-dessus"}
    ordre = sorted(essais, key=lambda e: exact(e["valeur"]))
    bascules = [[a["valeur"], b["valeur"]] for a, b in zip(ordre, ordre[1:], strict=False) if a["etat"] != b["etat"]]
    return {"parametre": parametre, "essais": essais, "seuil": seuil, "bascules_entre": bascules}


def cotes_extremes(scene: Mapping, incertitudes: Mapping[str, object], maximum: int = 10) -> dict:
    """Rejoue la visée aux extrémités de chaque cote incertaine, toutes combinaisons. Au-delà de `maximum` cotes, calcul partiel.

    Les extrémités ne couvrent pas les valeurs intermédiaires : un résultat identique partout est « stable sur les essais ».
    """
    cles, etats, n = list(incertitudes)[:maximum], {}, 0
    for masque in range(2 ** len(cles)):
        s = {**scene}
        for i, k in enumerate(cles):
            nom, _, cote = k.rpartition(".")
            s = modifier(s, k, _cote(scene, nom, cote) + exact(incertitudes[k]) * (1 if masque >> i & 1 else -1))
        e = visee(s["oeil"], s["cible"], s["volumes"])["etat"]
        n += 1
        etats.setdefault(e, {k: rendre(_cote(s, *k.rpartition(".")[::2])) for k in cles})
    return {"essais": n, "etats": sorted(etats), "exemples": etats, "stable_sur_les_essais": len(etats) == 1, "partiel": len(cles) < len(incertitudes)}


def _cote(scene: Mapping, nom: str, cote: str) -> Fraction:
    if nom in ("oeil", "cible"):
        return exact(scene[nom]["xyz".index(cote)])
    v = next((v for v in scene["volumes"] if v["nom"] == nom), None)
    if v is None or cote not in ("bas", "haut"):
        raise ValueError(f"Cote inconnue : {nom}.{cote}")
    return exact(v["min" if cote == "bas" else "max"][2] if v.get("type", "boite") == "boite" else v[cote])
