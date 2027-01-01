"""Ce que chaque opération exige, lu dans son schéma d'entrée : catégories d'objets à nommer, fiches à connaître.

Un champ qui attend un code le déclare par `widget: "ref:H"`, ou par `objets: [...]` quand plusieurs catégories conviennent. `fiches: [...]` nomme les modules
dont l'opération reprend les fiches. Aucune table n'est tenue à la main : une opération nouvelle est servie dès qu'elle décrit ses champs.
"""
from __future__ import annotations

import copy
import re
from functools import lru_cache

from backend.modules import cadre

from .roles import Role, proposable

EXEMPLES = {"A": "A012", "E": "E003", "H": "H04", "T": "T02", "D": "D01", "G": "G02", "ENT": "ENT03", "ENTR": "ENTR01", "HOR": "HOR01", "SCENE": "SCENE01", "MEDIA": "MEDIA01",
            "OBJ": "OBJ01", "CORPUS": "CORPUS01", "CONCL": "CONCL01", "CALC": "CALC05", "J": "J12", "EXP": "EXP01"}


def _champs(noeud, defs: dict, chemin: tuple = (), requis: bool = True):
    """(chemin, annotations, obligatoire) de chaque champ d'un schéma, listes et sous-objets compris. « * » marque un élément de liste."""
    if "$ref" in noeud:
        yield from _champs(defs[noeud["$ref"].split("/")[-1]], defs, chemin, requis)
        return
    if isinstance(noeud.get("widget"), str) or _codes(noeud, "objets") or _codes(noeud, "fiches"):
        yield chemin, noeud, requis
    for nom, x in noeud.get("properties", {}).items():
        yield from _champs(x, defs, (*chemin, nom), requis and nom in noeud.get("required", ()))
    for k in ("items", "additionalProperties"):
        if isinstance(noeud.get(k), dict):
            yield from _champs(noeud[k], defs, (*chemin, "*"), requis)
    for k in ("anyOf", "oneOf", "allOf"):
        for x in noeud.get(k, []):
            yield from _champs(x, defs, chemin, requis)


def _codes(noeud: dict, cle: str) -> list[str]:
    """Annotation, et non une propriété de l'entrée qui porterait ce nom."""
    return noeud[cle] if isinstance(noeud.get(cle), list) else []


def _categories(annotations: dict) -> tuple[str, ...]:
    w = annotations.get("widget", "")
    w = w if isinstance(w, str) else ""
    return tuple(dict.fromkeys([*(w[4:].split(",") if w.startswith("ref:") else ()), *_codes(annotations, "objets")]))


@lru_cache(maxsize=None)
def champs(op_id: str) -> tuple[tuple[tuple[str, ...], dict, bool], ...]:
    s = cadre.OPERATIONS[op_id].entree.model_json_schema()
    return tuple(_champs(s, s.get("$defs", {})))


def _propres(op_id: str) -> tuple[set[str], set[str]]:
    cats, modules = set(), set()
    for _, a, _ in champs(op_id):
        cats |= set(_categories(a))
        modules |= set(_codes(a, "fiches"))
    return cats, modules


def exigences(op_id: str) -> tuple[set[str], set[str]]:
    """(catégories, modules). Une opération poursuit la fiche des précédentes : leurs besoins sont aussi les siens."""
    module, k = op_id.split(".")
    cats, modules = set(), set()
    for i in range(1, int(k) + 1):
        if f"{module}.{i}" in cadre.OPERATIONS:
            c, m = _propres(f"{module}.{i}")
            cats, modules = cats | c, modules | m
    return cats, modules


def recus(r: Role, operations) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Catégories et modules remis à une tâche de ce rôle : ce qu'il lit d'habitude, et ce que ses opérations exigent."""
    cats, modules = set(), set()
    for op in operations:
        if op in cadre.OPERATIONS:
            c, m = exigences(op)
            cats, modules = cats | c, modules | m
    return tuple(dict.fromkeys([*r.categories, *sorted(cats)])), tuple(dict.fromkeys([*(m for m in r.modules if any(o.startswith(f"{m}.") for o in operations)), *sorted({o[:3] for o in operations if o[0] == "X"}), *sorted(modules)]))


def croisements(r: Role, operations) -> list[str]:
    """Pour un rôle cloisonné : les opérations qui nomment un élément du registre, et celles qui continuent leur fiche. Elles passent après la lecture, à part."""
    seuils: dict[str, int] = {}
    for m in r.modules:
        for i in range(1, 6):
            if f"{m}.{i}" in cadre.OPERATIONS and proposable(f"{m}.{i}") and _propres(f"{m}.{i}")[0]:
                seuils[m] = i
                break
    return [o for o in operations if int(o.split(".")[1]) >= seuils.get(o.split(".")[0], 9)]


def facultative(op_id: str) -> bool:
    """Aucun élément du registre n'est obligatoire : l'opération garde un sens sur les passages seuls."""
    return not any(requis for _, a, requis in champs(op_id) if _categories(a))


def forme(cats) -> str:
    return " ou ".join(dict.fromkeys(EXEMPLES.get(c, f"{c}01") for c in cats))


@lru_cache(maxsize=None)
def _schema(op_id: str) -> dict:
    s = copy.deepcopy(cadre.OPERATIONS[op_id].entree.model_json_schema())

    def annoter(n):
        if isinstance(n, dict):
            dire = []
            if cats := _categories(n):
                libre = n.get("widget") == "citation"
                dire.append(f"Repère de passage, ou code, par exemple {forme(cats)}." if libre else f"Code attendu, par exemple {forme(cats)}. Jamais une phrase.")
            elif n.get("widget") == "citation":
                dire.append("Repère de passage attendu, recopié d'une « ref » reçue. Une plage de lignes s'écrit en ajoutant « - » et le dernier repère, par exemple :l5-l9.")
            elif n.get("widget") == "source":
                dire.append("Code de pièce attendu, tel que reçu, sans révision ni repère.")
            if f := _codes(n, "fiches"):
                dire.append(f"Fiches utiles : {', '.join(f)}, par exemple {f[0]}-01.")
            if dire:
                n["description"] = " ".join([*([n["description"].rstrip(". ") + "."] if n.get("description") else []), *dire])
            for v in n.values():
                annoter(v)
        elif isinstance(n, list):
            for v in n:
                annoter(v)
    annoter(s)
    return s


def schema(op_id: str) -> dict:
    """Schéma d'entrée remis à l'agent : chaque champ de référence dit la forme de son code."""
    return _schema(op_id)


def _valeurs(v, chemin: tuple, ou: tuple = ()):
    if not chemin:
        yield ou, v
    elif chemin[0] == "*":
        for i, x in (enumerate(v, 1) if isinstance(v, list) else v.items() if isinstance(v, dict) else ()):
            yield from _valeurs(x, chemin[1:], (*ou, str(i)))
    elif isinstance(v, dict) and chemin[0] in v:
        yield from _valeurs(v[chemin[0]], chemin[1:], (*ou, chemin[0]))


def phrases(op_id: str, entree: dict) -> list[str]:
    """Champs de référence remplis par autre chose qu'un code. Le message donne la forme attendue."""
    res = []
    for chemin, a, _ in champs(op_id):
        cats, w = _categories(a), a.get("widget", "")
        if not cats:
            continue
        motif = re.compile(rf"(?:{'|'.join(cats)})\d+")
        for ou, v in _valeurs(entree, chemin):
            for x in v if isinstance(v, list) else [v]:
                if not isinstance(x, str) or not x.strip() or motif.fullmatch(x.strip()):
                    continue
                if ":" in x and (w == "citation" or re.fullmatch(r"S\d+(@\d+)?:\S.*", x.strip())):   # un passage : la citation a son propre contrôle
                    continue
                if w != "citation" and not w.startswith("ref:"):   # champ mixte : un identifiant local peut convenir
                    if not re.search(r"\s", x.strip()):
                        continue
                res.append(f"{'.'.join(ou)} : code attendu, par exemple {forme(cats)}{', ou repère de passage' if w == 'citation' else ''}, et non « {x.strip()[:60]} ».")
    return res
