"""Matrice de conformité calculée : catalogue, routes, code, artefacts et résultats réels du dernier lancement.

python -m scripts.conformite          écrit docs/couverture.json et affiche le bilan
python -m scripts.conformite --strict échoue s'il manque quoi que ce soit
"""
from __future__ import annotations

import ast
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def empreinte_code() -> str:
    h = hashlib.sha256()
    fs = [*RACINE.glob("backend/**/*.py"), *RACINE.glob("frontend/src/**/*.ts*"), *RACINE.glob("tests/**/*.py"), *RACINE.glob("scripts/*.py"), RACINE / "spec" / "modules.json", RACINE / "pytest.ini"]
    for f in sorted(fs):
        h.update(str(f.relative_to(RACINE)).encode() + f.read_bytes())
    return h.hexdigest()[:16]


def _definitions_tests() -> set[str]:
    """Fonctions de test réellement présentes dans les fichiers (une preuve orpheline est périmée)."""
    res = set()
    for f in RACINE.glob("tests/**/test_*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
                res.add(f"{f.relative_to(RACINE)}::{n.name}")
    return res


def sorties_constantes(operations) -> list[str]:
    """Opérations dont la fonction ne lit jamais son entrée ni ce qui existe déjà : leur sortie ne peut pas dépendre du dossier."""
    import inspect
    import textwrap
    res = []
    for oid, d in operations.items():
        arbre = ast.parse(textwrap.dedent(inspect.getsource(d.fonction))).body[0]
        params = [a.arg for a in arbre.args.args]
        lus = {n.id for c in arbre.body for n in ast.walk(c) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
        if not set(params) & lus:
            res.append(oid)
    return res


def bilan() -> tuple[dict, list[str]]:
    sys.path.insert(0, str(RACINE))
    from backend.api.app import creer_app
    from backend.modules import cadre
    chemins = creer_app().openapi()["paths"]
    f = RACINE / "var" / "preuves" / "tests.json"
    preuves = json.loads(f.read_text()) if f.exists() else {}
    presents, code = _definitions_tests(), empreinte_code()
    par = {m: defaultdict(list) for m in ("couvre", "limite", "recette", "transversal")}
    for nid, r in preuves.items():
        if nid.split("[")[0] in presents:
            for m, vs in r["marques"].items():
                for v in vs:
                    par[m][v].append((nid, r))
    problemes, lignes = [], []
    relus: set[str] = set()
    for g in (RACINE / "var" / "preuves" / "redemarrage").glob("*.json"):
        x = json.loads(g.read_text())
        if x["code"] == code:
            relus |= set(x["modules"])
        else:
            g.unlink()  # preuve d'un code antérieur
    for mod in cadre.catalogue().values():
        mid = mod["id"]
        rec_ok = any(r["issue"] == "passed" and r["code"] == code for _, r in par["recette"][mid])
        if not rec_ok:
            problemes.append(f"{mid} : recette absente, en échec ou périmée")
        if mid not in relus:
            problemes.append(f"{mid} : fiche non relue après redémarrage")
        for o in mod["operations"]:
            oid, d = o["id"], cadre.OPERATIONS.get(o["id"])
            route = f"/api/v1/cases/{{case}}/modules/{mid}/operations/{oid[4:]}"
            pos, lim = par["couvre"][oid], par["limite"][oid]
            manques = []
            if d is None:
                manques.append("opération non implémentée")
            if route not in chemins:
                manques.append("route absente")
            if mid not in cadre.VUES:
                manques.append("module sans vue")
            for nom, ts in (("positif", pos), ("limite", lim)):
                if not ts:
                    manques.append(f"test {nom} absent")
                elif any(r["issue"] != "passed" for _, r in ts):
                    manques.append(f"test {nom} en échec ou ignoré")
                elif any(r["code"] != code for _, r in ts):
                    manques.append(f"preuve {nom} périmée")
            statut = "a_faire" if d is None else "verifie" if not manques and rec_ok and mid in relus else "implemente"
            problemes += [f"{oid} : {m}" for m in manques]
            dates = [r["le"] for _, r in pos + lim]
            lignes.append({
                "module_id": mid, "operation_id": oid, "statut": statut,
                "entree_utilisateur": {"ecran": f"/methode/{mid}", "route": f"POST {route}"} if d else None,
                "implementation": [f"{d.fonction.__module__.replace('.', '/')}.py:{d.fonction.__code__.co_firstlineno}"] if d else [],
                "artefact": {"type": f"fiche {mid}", "section": oid[4:], "table": "revisions"} if d else None,
                "tests_positifs": sorted(n for n, _ in pos), "tests_limites": sorted(n for n, _ in lim),
                "preuve": {"le": min(dates), "code": code if all(r["code"] == code for _, r in pos + lim) else "perimee"} if dates else None,
                "limites": manques})
    problemes += [f"{o} : sortie constante, ne lit ni son entrée ni le dossier" for o in sorties_constantes(cadre.OPERATIONS)]
    transv = {}
    # Q20 porte sur l'ensemble : il se déduit des 260 lignes et des 52 relectures, pas d'un test isolé.
    complet = all(x["statut"] == "verifie" for x in lignes)
    transv["Q20"] = {"statut": "verifie" if complet else "a_faire", "tests": ["scripts/conformite.py"]}
    if not complet:
        problemes.append("Q20 : toutes les opérations ne sont pas vérifiées")
    for i in range(1, 20):
        q = f"Q{i:02d}"
        ts = par["transversal"][q]
        ok = bool(ts) and all(r["issue"] == "passed" and r["code"] == code for _, r in ts)
        transv[q] = {"statut": "verifie" if ok else "a_faire" if not ts else "a_rejouer", "tests": sorted(n for n, _ in ts)}
        if not ok:
            problemes.append(f"{q} : contrôle absent, en échec ou périmé")
    if len({x["operation_id"] for x in lignes}) != 260:
        problemes.append("Le catalogue ne compte pas 260 opérations distinctes")
    return {"version": "1.0", "code": code, "operations": lignes, "transversaux": transv}, problemes


def annexe() -> dict:
    """Couverture des extensions X01 à X06, comptée à part des 260 opérations historiques."""
    from backend.modules import cadre
    f = RACINE / "var" / "preuves" / "tests.json"
    preuves = json.loads(f.read_text()) if f.exists() else {}
    presents, code, par = _definitions_tests(), empreinte_code(), defaultdict(list)
    for nid, r in preuves.items():
        if nid.split("[")[0] in presents:
            for m, vs in r["marques"].items():
                for v in vs:
                    par[m, v].append((nid, r))
    bon = lambda m, v: bool(par[m, v]) and all(r["issue"] == "passed" and r["code"] == code for _, r in par[m, v])  # noqa: E731
    res = []
    for x in cadre.extensions().values():
        ops = [{"id": o["id"], "implementee": o["id"] in cadre.OPERATIONS, "positif": bon("couvre", o["id"]), "limite": bon("limite", o["id"])} for o in x["operations"]]
        rec = bon("recette", x["id"])
        faite = bool(ops) and all(o["implementee"] for o in ops) or bool(x.get("hors_dossier")) and bool(par["recette", x["id"]])
        res.append({"id": x["id"], "titre": x["titre"], "rattachement": x["rattachement"], "roles": x["roles"], "statut": "verifie" if faite and rec and all(o["positif"] and o["limite"] for o in ops) else "implemente" if faite else "a_faire",
                    "recette": sorted(n for n, _ in par["recette", x["id"]]), "operations": ops})
    return {"version": "1.1", "code": code, "extensions": res, "non_verifie": ["efficacité sur des enquêtes réelles", "qualité d'un modèle d'IA réel"]}


def main() -> int:
    d, problemes = bilan()
    (RACINE / "docs" / "couverture.json").write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    x = annexe()
    (RACINE / "docs" / "extensions-v1-1.json").write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Extensions V1.1 :", ", ".join(f"{e['id']} {e['statut']}" for e in x["extensions"]))
    problemes += [f"{e['id']} : extension {e['statut']}" for e in x["extensions"] if e["statut"] != "verifie"]
    n = defaultdict(int)
    for x in d["operations"]:
        n[x["statut"]] += 1
    print("Opérations :", dict(n), "| transversaux vérifiés :", sum(t["statut"] == "verifie" for t in d["transversaux"].values()), "/ 20")
    if "--strict" in sys.argv:
        for p in problemes[:60]:
            print(" -", p)
        print(f"{len(problemes)} problème(s).")
        return 1 if problemes else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
