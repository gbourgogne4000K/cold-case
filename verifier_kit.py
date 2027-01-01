"""Contrôle du kit initial, sans appel réseau ou dépendance tierce."""
from pathlib import Path
from fractions import Fraction
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parent

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def read(name):
    return (ROOT / name).read_text(encoding="utf-8")

def data(name):
    return json.loads(read(name))

def main():
    for path, digest in data("spec/empreintes.json").items():
        target = (ROOT / path).resolve()
        require(ROOT in target.parents, "Référence de fichier hors kit")
        require(hashlib.sha256(target.read_bytes()).hexdigest() == digest,
                "Fichier de conception modifié ou altéré : " + path)
    modules = data("spec/modules.json")["modules"]
    roles = data("spec/agents.json")["roles"]
    ids = ["M%02d" % i for i in range(1, 53)]
    require([m["id"] for m in modules] == ids, "Catalogue des 52 modules")
    require([r["id"] for r in roles] == ["R%02d" % i for i in range(1, 17)], "Rôles analytiques")
    require(sorted(n for r in roles for n in r["modules"]) == ids, "Affectation des rôles")
    tests = data("recette/modules.json")["scenarios"]
    require([(r["module"], r["recette"]) for r in tests] == [(m["id"],m["recette"]) for m in modules], "Scénarios")
    operations = []
    master = read("Cold-Case-Claude-Code.md")
    for i, m in enumerate(modules):
        mid = m["id"]
        require(m["phase"] == i // 4 + 1 and m["page_guide"] == 7 + i // 2, mid + " phase ou page")
        phase = read("spec/phases/%02d.md" % m["phase"])
        require(phase.strip() in master and m["recette"] in phase, mid + " section absente")
        require(m["role_principal"] == next(r["id"] for r in roles if mid in r["modules"]), mid + " responsable")
        require([o["id"] for o in m["operations"]] == [mid + "." + str(j) for j in range(1,6)], mid + " opérations")
        for op in m["operations"]:
            operations.append(op["id"])
            require(op["consigne"] in phase, op["id"] + " consigne absente")
    rows = data("docs/couverture.json")["operations"]
    require(sorted(operations)==sorted(r["operation_id"] for r in rows), "Matrice de suivi des opérations")
    require(len(list((ROOT / ".claude/agents").glob("cc-*.md"))) >= 6, "Profils de développement absents")
    require(len(re.findall(r"^\| Q\d\d \|", master, re.M)) == 20, "Recettes transversales")
    lot = ROOT / "fixtures/brumes"
    require(sorted(p.stem for p in (lot/"lot-01").glob("*.txt")) == ["S%03d"%j for j in range(1,6)],"Lot initial")
    require([p.stem for p in (lot/"lot-02").glob("*.txt")] == ["S006"],"Pièce réservée")
    a = data("recette/brumes-attendus.json")
    tmin = Fraction(a["distance_m"]) / Fraction(str(a["vitesse_max_m_s"]))
    require(tmin == a["duree_minimale"] == 450, "Durée de référence")
    def available(arr):
        return [arr[0] - a["depart"][1], arr[1] - a["depart"][0]]
    raw = available(a["arrivee_brute"])
    corrected = [x+y for x,y in zip(a["arrivee_brute"],a["correction"])]
    after = available(corrected)
    require(a["avant"]["disponible"] == raw == [255,285], "Durée avant révélation")
    require(tmin-raw[1] == a["avant"]["deficit"] == 165, "Déficit initial")
    require(corrected == a["apres"]["arrivee"] and after == a["apres"]["disponible"] == [420,480], "Horloge corrigée")
    require([max(tmin,after[0]),after[1]] == a["apres"]["duree_compatible"] == [450,480], "Intersection")
    print("Kit cohérent. 13 phases, 52 modules, 260 opérations, 16 rôles et 20 contrôles transversaux.")
    print("Exercice vérifié. Avant 255–285 s. Après 420–480 s, dont 450–480 s compatibles.")
    print("Ce contrôle ne teste pas l’application à construire.")

if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, IndexError, StopIteration) as error:
        print("Échec du contrôle du kit.", error, file=sys.stderr)
        sys.exit(1)
