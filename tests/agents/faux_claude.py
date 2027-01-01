#!/usr/bin/env python3
"""Double de la commande `claude`, pour les tests seulement. Il joue le scénario du fichier voisin `scenario.json` et note ce qu'il a reçu."""
import json
import os
import sys
import time
from pathlib import Path

ici = Path(__file__).resolve().parent
f = ici / "scenario.json"   # absent : il propose un relevé quand sa tâche le permet, et se dit bloqué sinon
s, a = json.loads(f.read_text()) if f.exists() else [{"proposer": None}], sys.argv[1:]
entree = [json.loads(x) for x in sys.stdin.read().split("\n\n")]
n = len(list(ici.glob("recu-*.json")))
(ici / f"recu-{n}-{os.getpid()}.json").write_text(json.dumps({
    "args": a, "env": sorted(os.environ), "entree": entree, "consignes": Path(a[a.index("--system-prompt-file") + 1]).read_text(), "dossier": os.listdir(".")}))
r = s[min(n, len(s) - 1)]
if "pause" in r:
    time.sleep(r["pause"])
if "brut" in r:
    print(r["brut"])
    raise SystemExit(1)
if "proposer" in r and "M09.1" not in entree[0]["contrat"]["operation_ids"]:
    r = {"structured_output": {"outils": [], "sortie": {"schema_version": "1.0", "task_id": entree[0]["contrat"]["task_id"], "outcome": "blocked", "unresolved": ["Hors de ce double de test."],
                                                       "completed_operations": [], "pending_operations": [], "proposals": []}}}
if "proposer" in r:
    d = entree[1]["donnees"]
    ref = r["proposer"] or next(p["ref"] for p in d["passages"] if p["texte"].endswith("."))
    r = {"structured_output": {"outils": [], "sortie": {
        "schema_version": "1.0", "task_id": entree[0]["contrat"]["task_id"], "outcome": "partial", "unresolved": ["Reste à faire."], "completed_operations": ["M09.1"], "pending_operations": [],
        "proposals": [{"kind": "double", "operation_id": "M09.1", "status": "observation", "statement": "Relevé du double de test.", "source_spans": [ref], "assumptions": [], "result_refs": [],
                       "counterpoint": None, "next_test": None, "entree": json.dumps({"citation": ref}), "artefact": None, "suite_de": None}]}}}
if ((r.get("structured_output") or {}).get("sortie") or {}).get("task_id") == "AUTO":   # un scénario écrit pour plusieurs tâches
    r["structured_output"]["sortie"]["task_id"] = entree[0]["contrat"]["task_id"]
print(json.dumps({"is_error": False, "stop_reason": "tool_use", "usage": {"input_tokens": 100, "output_tokens": 50}, **r}))
