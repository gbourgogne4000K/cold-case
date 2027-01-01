"""Trajet borné, seuil de bascule et parcours dans un graphe temporel de lieux.

Fenêtre : départ dans [a,b], durée dans [u,v], arrivée observée dans [c,d], grandeurs indépendantes, arrivée = départ + durée.
Trois absences distinctes pour une borne : inconnue (None), durée sans plafond (« libre »), et zéro qui est une valeur.
Compatible signifie réalisable sous ces bornes, jamais réalisé.
"""
from __future__ import annotations

import heapq
from collections.abc import Mapping, Sequence
from dataclasses import replace
from fractions import Fraction

from .exact import LIBRE, Intervalle, exact, rendre

VERSION = "1.0"


def _duree(mini, maxi, mi=True, ma=True) -> Intervalle:
    """Une durée inconnue vers le bas vaut au moins zéro. « libre » et None n'imposent aucun plafond, mais seul None est signalé."""
    return Intervalle.de(0 if mini is None else mini, None if maxi == LIBRE else maxi, mi or mini is None, ma)


def lire(donnees: Mapping) -> tuple[Intervalle, Intervalle, Intervalle, list[str]]:
    """{depart, duree, arrivee} de {min, max, min_inclus, max_inclus} vers trois intervalles et la liste des bornes inconnues."""
    ivs, inconnues = [], []
    for nom in ("depart", "duree", "arrivee"):
        b = donnees[nom]
        mi, ma, a, z = b.get("min"), b.get("max"), b.get("min_inclus", True), b.get("max_inclus", True)
        if ma == LIBRE and nom != "duree":
            raise ValueError("Seule une durée peut avoir un maximum libre.")
        inconnues += [f"{nom}.{c}" for c, v in (("min", mi), ("max", ma)) if v is None]
        iv = _duree(mi, ma, a, z) if nom == "duree" else Intervalle.de(mi, ma, a, z)
        if nom == "duree" and iv.min < 0:
            raise ValueError("Une durée n'est pas négative.")
        if iv.vide:
            raise ValueError(f"Bornes de {nom} inversées ou vides.")
        ivs.append(iv)
    return (*ivs, inconnues)


def fenetre(donnees: Mapping) -> dict:
    """Arrivée, durée et départ possibles, déficit et son sens, couple témoin revérifié sur les bornes reçues.

    `duree_disponible` est l'écart observable entre départ et arrivée, [c−b, d−a], avant de le croiser avec la durée demandée.
    """
    dep, dur, arr, inconnues = lire(donnees)
    calculee = dep.plus(dur)
    arrivee, duree, depart = calculee.inter(arr), dur.inter(arr.moins(dep)), dep.inter(arr.moins(dur))
    res = {"arrivee_calculee": calculee.json(), "arrivee": None, "duree": None, "duree_disponible": arr.moins(dep).json(), "depart": None, "deficit": 0, "sens": None,
           "frontiere": False, "temoin": None, "bornes_inconnues": inconnues, "duree_max_libre": donnees["duree"].get("max") == LIBRE}
    if arrivee.vide:
        if calculee.min is not None and arr.max is not None and calculee.min >= arr.max:
            deficit, sens = calculee.min - arr.max, "arrivee_au_plus_tot_apres_la_fin"
        else:
            deficit, sens = arr.min - calculee.max, "arrivee_au_plus_tard_avant_le_debut"
        return {**res, "verdict": "incompatible", "deficit": rendre(deficit), "sens": sens, "frontiere": deficit == 0}
    x = depart.choisir()
    t = duree.inter(arr.moins(Intervalle(x, x))).choisir()
    temoin = {"depart": x, "duree": t, "arrivee": x + t}
    if not verifier(donnees, temoin):  # ne peut arriver que par un défaut du moteur
        raise AssertionError("Couple témoin refusé par les bornes initiales")
    return {**res, "verdict": "non_tranche" if inconnues else "compatible", "arrivee": arrivee.json(), "duree": duree.json(), "depart": depart.json(),
            "frontiere": arrivee.min is not None and arrivee.min == arrivee.max, "temoin": rendre(temoin)}


def verifier(donnees: Mapping, temoin: Mapping) -> bool:
    """Contrôle indépendant d'un couple sur les bornes reçues."""
    dep, dur, arr, _ = lire(donnees)
    x, t, y = (exact(temoin[k]) for k in ("depart", "duree", "arrivee"))
    return x + t == y and dep.contient(x) and dur.contient(t) and arr.contient(y)


# Une heure rapportée peut dater le début de l'événement, sa fin, ou le moment où on l'a constaté. L'instant utile est alors plus tard, ou plus tôt.
LECTURES = {"debut": "max", "fin_ou_constat": "min"}


def autres_instants(donnees: Mapping, approches: Sequence[str]) -> list[dict]:
    """Refait le calcul en admettant que l'heure approximative de départ ou d'arrivée date un autre instant de l'événement.

    La durée de l'événement n'étant pas connue, la borne s'ouvre du côté visé. `ecart_necessaire` est le décalage à partir duquel le conflit disparaît,
    None si cette lecture ne le lève pas.
    """
    ref, res = fenetre(donnees), []
    for nom in approches:
        for lecture, cote in LECTURES.items():
            f = fenetre({**donnees, nom: {**donnees[nom], cote: None}})
            leve = ref["verdict"] == "incompatible" and f["verdict"] != "incompatible"
            res.append({"sur": nom, "lecture": lecture, "verdict": f["verdict"], "leve_le_conflit": leve, "ecart_necessaire": ref["deficit"] if leve else None,
                        "ecart_strict": leve and ref["frontiere"], "temoin": f["temoin"]})
    return res


PARAMETRES = ("depart.min", "depart.max", "duree.min", "duree.max", "arrivee.min", "arrivee.max")


def seuil(donnees: Mapping, leviers: Mapping[str, object]) -> dict:
    """Ensemble exact des variations t pour lesquelles le trajet reste réalisable, quand chaque borne citée devient borne + coefficient × t.

    Les conditions sont linéaires en t : a+u ≤ d, c ≤ b+v, et chaque intervalle non vide. `bascule_haut` et `bascule_bas`
    sont les premières valeurs de t, de part et d'autre de zéro, où le résultat change.
    """
    inconnu = set(leviers) - set(PARAMETRES)
    if inconnu or not leviers:
        raise ValueError(f"Paramètre inconnu : {sorted(inconnu)}" if inconnu else "Aucun paramètre à faire varier.")
    dep, dur, arr, inconnues = lire(donnees)
    coef = {k: exact(v) for k, v in leviers.items()}
    absentes = [k for k in coef if getattr({"depart": dep, "duree": dur, "arrivee": arr}[k.split(".")[0]], k.split(".")[1]) is None]
    if absentes:
        raise ValueError(f"Borne sans valeur, rien à faire varier : {', '.join(absentes)}")

    def borne(nom: str, cote: str):
        iv = {"depart": dep, "duree": dur, "arrivee": arr}[nom]
        v = getattr(iv, cote)
        return None if v is None else (v, coef.get(f"{nom}.{cote}", Fraction(0)), getattr(iv, f"{cote}_inclus"))

    def plus(p, q):
        return None if p is None or q is None else (p[0] + q[0], p[1] + q[1], p[2] and q[2])
    a, b, u, v, c, d = (borne(*x.split(".")) for x in PARAMETRES)
    conditions = {"au_plus_tot": (plus(a, u), d), "au_plus_tard": (c, plus(b, v)), "depart": (a, b), "duree": (u, v), "arrivee": (c, d),
                  "duree_positive": ((Fraction(0), Fraction(0), True), u)}
    possible, limites = Intervalle(None, None), []
    for nom, (g, h) in conditions.items():  # g(t) <= h(t)
        if g is None or h is None:
            continue
        marge, pente, inclus = h[0] - g[0], h[1] - g[1], g[2] and h[2]
        if pente == 0:
            if marge < 0 or (marge == 0 and not inclus):
                possible = Intervalle(Fraction(1), Fraction(0))
            continue
        t = -marge / pente
        cote = Intervalle(t, None, inclus) if pente > 0 else Intervalle(None, t, True, inclus)
        limites.append((t, nom))
        possible = possible.inter(cote)
    actuel = possible.contient(Fraction(0))
    res = {"verdict_actuel": "compatible" if actuel else "incompatible", "bornes_inconnues": inconnues, "leviers": rendre(dict(coef)),
           "possible": None if possible.vide else possible.json(), "bascule_haut": None, "bascule_bas": None, "condition": None, "temoin_au_seuil": None}
    if possible.vide:
        return res
    if actuel:
        res["bascule_haut"], res["bascule_bas"] = rendre(possible.max), rendre(possible.min)
        cible = possible.max if possible.max is not None and possible.max_inclus else possible.min if possible.min_inclus else None
    elif possible.min is not None and possible.min >= 0:
        res["bascule_haut"] = rendre(possible.min)
        cible = possible.min if possible.min_inclus else None
    else:
        res["bascule_bas"] = rendre(possible.max)
        cible = possible.max if possible.max_inclus else None
    vise = [res["bascule_haut"], res["bascule_bas"]]
    res["condition"] = sorted({n for t, n in limites if rendre(t) in [x for x in vise if x is not None]})
    res["seuil_inclus"] = cible is not None
    if cible is not None:
        f = fenetre(varier(donnees, leviers, cible))
        res["temoin_au_seuil"] = {"variation": rendre(cible), **f["temoin"]}
    return res


def varier(donnees: Mapping, leviers: Mapping[str, object], t) -> dict:
    """Données initiales avec chaque borne citée déplacée de coefficient × t. L'original n'est pas modifié."""
    res = {k: dict(v) for k, v in donnees.items()}
    for cle, k in leviers.items():
        nom, cote = cle.split(".")
        v = res[nom].get(cote)
        if v is None or v == LIBRE:
            raise ValueError(f"Borne sans valeur, rien à faire varier : {cle}")
        res[nom][cote] = rendre(exact(v) + exact(k) * exact(t))
    return res


def sensibilite(donnees: Mapping, leviers: Mapping[str, object], valeurs: Sequence) -> list[dict]:
    """Verdict pour chaque variation demandée. Une variation qui vide une borne est dite impossible, pas incompatible."""
    res = []
    for t in valeurs:
        try:
            f = fenetre(varier(donnees, leviers, t))
            res.append({"variation": rendre(exact(t)), "verdict": f["verdict"], "deficit": f["deficit"], "temoin": f["temoin"]})
        except ValueError as e:
            res.append({"variation": rendre(exact(t)), "verdict": "parametres_impossibles", "deficit": None, "temoin": None, "motif": str(e)})
    return res


# --- Graphe temporel de lieux ----------------------------------------------------------------------
# Passage : {id, de, vers, duree, sens_unique?, acces?: [[debut, fin]] ou None (toujours ouvert), acces_inconnu?: bool}
# La traversée entière doit tenir dans une même période d'ouverture, bornes incluses. Attendre devant un passage est permis si `attente`.

def _voisins(passages: Sequence[Mapping]) -> dict[str, list[tuple[str, Mapping]]]:
    res: dict[str, list] = {}
    for p in passages:
        if exact(p["duree"]) < 0:
            raise ValueError(f"Durée négative sur {p['id']}.")
        res.setdefault(p["de"], []).append((p["vers"], p))
        if not p.get("sens_unique"):
            res.setdefault(p["vers"], []).append((p["de"], p))
    return res


def _franchir(p: Mapping, t: Fraction, attente: bool = True) -> Fraction | None:
    """Premier instant d'entrée possible dans le passage à partir de t, ou None."""
    d = exact(p["duree"])
    if p.get("acces") is None:
        return t
    for a, z in sorted((exact(x), exact(y)) for x, y in p["acces"]):
        e = max(a, t)
        if e + d <= z and (e == t or attente):
            return e
    return None


def _marcher(passages, de: str, vers: str, depart: Fraction, attente: bool, exclu: str | None = None) -> tuple[Fraction, list] | None:
    """Arrivée au plus tôt. L'attente autorisée garantit que partir plus tôt n'arrive jamais plus tard."""
    vois, n = _voisins(passages), 0
    file, vus = [(depart, n, de, [])], set()
    while file:
        t, _, lieu, chemin = heapq.heappop(file)
        if lieu == vers:
            return t, chemin
        if lieu in vus:
            continue
        vus.add(lieu)
        for voisin, p in vois.get(lieu, []):
            if voisin == exclu or voisin in vus:
                continue
            e = _franchir(p, t, attente)
            if e is not None:
                n += 1
                s = e + exact(p["duree"])
                heapq.heappush(file, (s, n, voisin, [*chemin, {"passage": p["id"], "de": lieu, "vers": voisin, "attente": e - t, "debut": e, "fin": s}]))
    return None


def plus_court(passages: Sequence[Mapping], etapes: Sequence[Mapping], depart, attente: bool = True) -> dict:
    """Arrivée au plus tôt en passant par des étapes ordonnées [{lieu, arret}]. L'arrêt compte à chaque étape, dernière comprise."""
    if len(etapes) < 1:
        raise ValueError("Au moins un lieu est nécessaire.")
    t, segments = exact(depart), []
    for i, e in enumerate(etapes):
        if i:
            r = _marcher(passages, etapes[i - 1]["lieu"], e["lieu"], t, attente)
            if r is None:
                return {"atteignable": False, "bloque_entre": [etapes[i - 1]["lieu"], e["lieu"]], "segments": rendre(segments), "arrivee": None}
            t, chemin = r
            segments += [{"type": "passage", **s} for s in chemin]
        if arret := exact(e.get("arret") or 0):
            segments.append({"type": "arret", "lieu": e["lieu"], "debut": t, "fin": t + arret})
            t += arret
    return {"atteignable": True, "arrivee": rendre(t), "duree": rendre(t - exact(depart)), "segments": rendre(segments)}


def evaluer(passages: Sequence[Mapping], itineraire: Sequence[str], de: str, depart, arrets: Mapping[str, object] | None = None,
            arrivee_max=None, attente: bool = True) -> dict:
    """Rejoue un itinéraire imposé, passage par passage, et nomme la première contrainte violée.

    `arrets` : durée par lieu traversé, comptée à la première présence dans ce lieu.
    """
    par_id, t, lieu, seg = {p["id"]: p for p in passages}, exact(depart), de, []
    reste = {k: exact(v) for k, v in (arrets or {}).items()}

    def arreter():
        nonlocal t
        if a := reste.pop(lieu, None):
            seg.append({"type": "arret", "lieu": lieu, "debut": t, "fin": t + a})
            t += a
    violation = None
    arreter()
    for pid in itineraire:
        p = par_id.get(pid)
        if p is None:
            raise ValueError(f"Passage inconnu : {pid}")
        if p["de"] == lieu:
            voisin = p["vers"]
        elif p["vers"] == lieu and not p.get("sens_unique"):
            voisin = p["de"]
        else:
            violation = {"type": "discontinuite", "passage": pid, "lieu": lieu, "texte": f"{pid} ne part pas de {lieu}."}
            break
        e = _franchir(p, t, attente)
        if e is None:
            violation = {"type": "acces", "passage": pid, "lieu": lieu, "instant": t, "texte": f"{pid} n'est pas ouvert pendant toute la traversée."}
            break
        seg.append({"type": "passage", "passage": pid, "de": lieu, "vers": voisin, "attente": e - t, "debut": e, "fin": e + exact(p["duree"])})
        t, lieu = e + exact(p["duree"]), voisin
        arreter()
    if violation is None and reste:
        violation = {"type": "etape_absente", "lieux": sorted(reste), "texte": f"Arrêt prévu hors de l'itinéraire : {', '.join(sorted(reste))}."}
    if violation is None and arrivee_max is not None and t > exact(arrivee_max):
        fermes = [x["passage"] for x in seg if x["type"] == "passage" and x["attente"]]
        violation = {"type": "echeance", "depassement": t - exact(arrivee_max), "attente_devant": fermes,
                     "texte": "L'arrivée dépasse l'échéance" + (f", après attente de l'ouverture de {', '.join(fermes)}." if fermes else ".")}
    return {"compatible": violation is None, "violation": rendre(violation), "segments": rendre(seg), "lieu_final": lieu, "fin": rendre(t),
            "duree": rendre(t - exact(depart))}


def itineraires(passages: Sequence[Mapping], de: str, vers: str, limite: int = 200) -> dict:
    """Chemins sans lieu répété, en ordre stable. Au-delà de `limite`, la liste est partielle et le dit."""
    vois, res, pile, partiel = _voisins(passages), [], [(de, [], [de])], False
    while pile:
        lieu, chemin, vus = pile.pop()
        if lieu == vers:
            if len(res) == limite:
                partiel = True
                break
            res.append({"passages": chemin, "lieux": vus})
            continue
        for voisin, p in sorted(vois.get(lieu, []), key=lambda x: (x[0], x[1]["id"]), reverse=True):
            if voisin not in vus:
                pile.append((voisin, [*chemin, p["id"]], [*vus, voisin]))
    return {"itineraires": res, "partiel": partiel, "limite": limite}


def points_obliges(passages: Sequence[Mapping], de: str, vers: str, depart, arrivee_max=None, attente: bool = True) -> dict:
    """Lieux sans lesquels l'arrivée est impossible dans la fenêtre, lieux qui pouvaient rester hors du parcours, lieux hors d'atteinte.

    Exact : pour chaque lieu, on l'interdit et on recalcule l'arrivée au plus tôt. Aucune énumération.
    """
    t0, fin = exact(depart), None if arrivee_max is None else exact(arrivee_max)

    def tient(r):
        return r is not None and (fin is None or r[0] <= fin)
    lieux = sorted({x for p in passages for x in (p["de"], p["vers"])} | {de, vers})
    if not tient(_marcher(passages, de, vers, t0, attente)):
        return {"possible": False, "obliges": [], "facultatifs": [], "hors_atteinte": []}
    obliges, facultatifs, hors = [], [], []
    for x in lieux:
        if x in (de, vers) or not tient(_marcher(passages, de, vers, t0, attente, exclu=x)):
            obliges.append(x)
        else:
            aller = _marcher(passages, de, x, t0, attente)
            suite = _marcher(passages, x, vers, aller[0], attente) if aller else None
            (facultatifs if tient(suite) else hors).append(x)
    return {"possible": True, "obliges": obliges, "facultatifs": facultatifs, "hors_atteinte": hors}


def duree_taches(taches: Sequence[Mapping]) -> dict:
    """Temps d'une personne : les tâches successives s'additionnent, celles d'un même groupe parallèle se recouvrent (maximum).

    Tâche : {nom, personne, min, max (None inconnu, « libre »), parallele?: groupe}. Personnes différentes : temps séparés.
    """
    personnes: dict[str, dict] = {}
    for i, t in enumerate(taches):
        mi, ma = exact(t["min"]), t.get("max")
        iv = _duree(mi, ma)
        if iv.vide or mi < 0:
            raise ValueError(f"Durée impossible pour {t['nom']}.")
        personnes.setdefault(t["personne"], {}).setdefault((True, t["parallele"]) if t.get("parallele") else (False, i), []).append((t["nom"], iv))
    res = {}
    for qui, groupes in personnes.items():
        total, blocs = Intervalle(Fraction(0), Fraction(0)), []
        for g, ts in groupes.items():
            maxis = [iv.max for _, iv in ts]
            bloc = replace(total, min=max(iv.min for _, iv in ts), max=None if None in maxis else max(maxis))
            blocs.append({"taches": [n for n, _ in ts], "parallele": g[0], "min": bloc.min, "max": bloc.max})
            total = total.plus(bloc)
        res[qui] = {"min": total.min, "max": total.max, "blocs": blocs}
    return rendre(res)
