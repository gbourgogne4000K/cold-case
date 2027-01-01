import random
from itertools import product

from backend.analysis.separation import evaluer, fusionner, strategies


def test_strategie_contre_enumeration():
    """Le pire cas annoncé est celui qu'on obtient en jouant réellement chaque combinaison d'issues."""
    g = random.Random(3)
    for _ in range(200):
        s = ["a", "b", "c", "d"][: g.randint(2, 4)]
        ts = []
        for t in ("t", "u"):
            part = [g.randrange(2) for _ in s]
            part[0], part[-1] = 0, 1
            ts.append({"id": t, "issues": [{"nom": str(k), "restent": [x for x, p in zip(s, part, strict=True) if p == k]} for k in (0, 1)]})
        for r in strategies(ts, s):
            a, b = (next(t for t in ts if t["id"] == r[k]) for k in ("d_abord", "ensuite"))
            pire = 0
            for i, j in product(a["issues"], b["issues"]):
                br = next(x for x in r["branches"] if x["issue"] == i["nom"])
                pire = max(pire, len(set(i["restent"]) & set(j["restent"])) if br["puis"] else len(i["restent"]))
            assert r["pire_cas"] == pire
        for x in evaluer(ts, s):
            assert x["pire_cas"] == max(len(i["restent"]) for t in ts if t["id"] == x["id"] for i in t["issues"])


def test_copies_transitives():
    assert fusionner(["a", "b", "c", "d"], [("c", "b"), ("b", "a")]) == {"a": "a", "b": "a", "c": "a", "d": "d"}
