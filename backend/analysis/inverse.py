"""Reconstitution à l'envers : quelles positions rendent compatibles des détails positivement observés ?

Seules les positions essayées sont jugées. Un maillage vide signifie « aucun point trouvé avec ces réglages », pas « impossible ».
Une position compatible n'établit ni présence, ni perception.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from fractions import Fraction

from .exact import exact, rendre
from .geometrie import modifier, point, visee

VERSION = "1.1"   # 1.1 : un seul regard couvre l'arc entier des cibles, et pas seulement chaque paire
MAX_POINTS = 2500
MAX_VISEES = 400_000
MAX_PAIRES = 300_000


def maillage(x0, x1, y0, y1, pas, z) -> list[dict]:
    """Nœuds d'une grille horizontale, bords compris quand le pas y tombe."""
    a, b, c, d, p, h = (exact(v) for v in (x0, x1, y0, y1, pas, z))
    if p <= 0 or b < a or d < c:
        raise ValueError("Maillage vide : bornes inversées ou pas nul.")
    nx, ny = int((b - a) / p) + 1, int((d - c) / p) + 1
    if nx * ny > MAX_POINTS:
        raise ValueError(f"{nx * ny} points, limite {MAX_POINTS}. Agrandissez le pas ou réduisez la zone.")
    return [{"nom": f"g{i}_{j}", "position": [rendre(a + i * p), rendre(c + j * p), rendre(h)]} for j in range(ny) for i in range(nx)]


def meme_regard(oeil: Sequence, cibles: Sequence[Sequence], demi_ouverture) -> bool:
    """Une orientation horizontale couvre-t-elle toutes les cibles ? `demi_ouverture` = tangente du demi-angle. None : sans limite."""
    if demi_ouverture is None or len(cibles) < 2:
        return True
    o, k = point(oeil), exact(demi_ouverture)
    # Une cible à l'aplomb de l'œil n'a pas de direction horizontale : elle ne contraint pas l'orientation.
    vs = [v for c in cibles if any(v := (point(c)[0] - o[0], point(c)[1] - o[1]))]

    def suit(u, v) -> bool:
        """v est dans l'arc qui part de u vers la gauche et mesure 2θ. angle(u, v) ≤ 2θ  ⇔  |u×v|(1 − k²) ≤ 2k (u·v) ; exact, sans trigonométrie."""
        croise, scalaire = u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1]
        return croise >= 0 and croise * (1 - k * k) <= 2 * k * scalaire
    # Un arc couvre tout si et seulement si l'un de ceux qui commencent sur une cible couvre tout.
    return not vs or any(all(suit(u, v) for v in vs) for u in vs)


def _presents(volumes: Sequence[Mapping], instant) -> list[dict]:
    """Obstacles présents à cet instant ; sans date, un obstacle est présent à tout instant."""
    if instant is None:
        return [dict(v) for v in volumes]
    t = exact(instant)
    return [dict(v) for v in volumes if (v.get("depuis") is None or exact(v["depuis"]) <= t) and (v.get("jusqu_a") is None or t <= exact(v["jusqu_a"]))]


def _variante(volumes: list[dict], changements: Mapping) -> list[dict]:
    """Changements d'une variante limités aux obstacles présents. Les noms inconnus sont refusés en amont."""
    noms = {v["nom"] for v in volumes}
    s = {"oeil": [0, 0, 0], "cible": [1, 0, 0], "volumes": volumes}
    for k, v in changements.items():
        if k.rpartition(".")[0] in noms:
            s = modifier(s, k, v)
    return s["volumes"]


def chercher(points: Sequence[Mapping], groupes: Sequence[Mapping], volumes: Sequence[Mapping], variantes: Mapping[str, Mapping]) -> dict:
    """Groupes {id, instant?, demi_ouverture?, cibles: [{nom, position}]} : tout ce qui est vu d'un même regard, depuis un même point."""
    connus = {v["nom"] for v in volumes}
    for n, ch in variantes.items():
        for k in ch:
            if k.rpartition(".")[0] not in connus:
                raise ValueError(f"Variante {n} : obstacle inconnu dans « {k} ».")
    n = len(points) * len(variantes) * sum(len(g["cibles"]) for g in groupes) * max(1, len(volumes))
    if n > MAX_VISEES:
        raise ValueError(f"{n} intersections à tester, limite {MAX_VISEES}. Réduisez le maillage ou les variantes.")
    res = []
    for g in groupes:
        par: dict[str, list[str]] = {}
        refus: dict[str, dict] = {}
        for nom, ch in variantes.items():
            vs, ok = _variante(_presents(volumes, g.get("instant")), ch), []
            for p in points:
                causes = []
                for c in g["cibles"]:
                    if point(p["position"]) == point(c["position"]):
                        causes.append({"cible": c["nom"], "etat": "confondu"})
                        continue
                    v = visee(p["position"], c["position"], vs)
                    if not v["degage"]:
                        causes.append({"cible": c["nom"], "etat": v["etat"], "par": v["bloquants"] or v["rasants"]})
                if not causes and not meme_regard(p["position"], [c["position"] for c in g["cibles"]], g.get("demi_ouverture")):
                    causes.append({"cible": "ensemble", "etat": "hors_champ"})
                if causes:
                    refus.setdefault(nom, {})[p["nom"]] = causes
                else:
                    ok.append(p["nom"])
            par[nom] = ok
        toutes = [p["nom"] for p in points if all(p["nom"] in v for v in par.values())]
        une = [p["nom"] for p in points if any(p["nom"] in v for v in par.values()) and p["nom"] not in toutes]
        pos = {p["nom"]: p["position"] for p in points}
        t = (toutes or une or [None])[0]
        res.append({"id": g["id"], "par_variante": par, "toutes_variantes": toutes, "certaines_variantes": {x: [n for n, v in par.items() if x in v] for x in une}, "refus": refus,
                    "temoin": t and {"point": t, "position": pos[t], "dans": "toutes les variantes" if toutes else ", ".join(n for n, v in par.items() if t in v),
                                     "segments": [{"de": pos[t], "a": c["position"], "cible": c["nom"]} for c in g["cibles"]]},
                    "constat": "aucun point trouvé avec ces réglages" if t is None else f"{len(toutes)} point(s) compatible(s) dans toutes les variantes, {len(une)} dans certaines seulement"})
    return {"groupes": res, "points_essayes": len(points), "variantes": list(variantes)}


def deplacements(positions: Mapping[str, Sequence], etapes: Sequence[Mapping], vitesse_max) -> dict:
    """Étapes {id, points: [noms], instant}. Une position suit la précédente si la ligne droite est franchissable à cette vitesse.

    Condition nécessaire seulement : les obstacles au sol et les détours ne sont pas comptés.
    """
    v, chemins, paires = exact(vitesse_max), None, 0
    if v <= 0:
        raise ValueError("Vitesse maximale positive attendue.")
    for i, e in enumerate(etapes):
        if chemins is None:
            chemins = {p: [p] for p in e["points"]}
            continue
        dt = exact(e["instant"]) - exact(etapes[i - 1]["instant"])
        if dt < 0:
            raise ValueError("Les observations successives doivent être dans l'ordre du temps.")
        paires += len(chemins) * len(e["points"])
        if paires > MAX_PAIRES:
            return {"statut": "calcul_partiel", "motif": f"Plus de {MAX_PAIRES} couples de positions : rien n'est établi.", "temoin": None}
        suite = {}
        for q in e["points"]:
            b = [exact(x) for x in positions[q]]
            for p, ch in chemins.items():
                a = [exact(x) for x in positions[p]]
                if (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 <= (v * dt) ** 2:
                    suite[q] = [*ch, q]
                    break
        if not suite:
            return {"statut": "aucun_enchainement", "entre": [etapes[i - 1]["id"], e["id"]], "disponible_s": rendre(Fraction(dt)), "temoin": None}
        chemins = suite
    t = next(iter(chemins.values()), None) if chemins else None
    return {"statut": "enchainement_possible" if t else "aucun_enchainement", "temoin": t, "fins_possibles": list(chemins or {})}
