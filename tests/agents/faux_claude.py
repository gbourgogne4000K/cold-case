#!/usr/bin/env python3
"""Double de la commande `claude`, pour les tests seulement. Il joue le scénario du fichier voisin `scenario.json` et note ce qu'il a reçu."""
import base64
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ici = Path(__file__).resolve().parent
f = ici / "scenario.json"   # absent : il propose un relevé quand sa tâche le permet, et se dit bloqué sinon
s, a = json.loads(f.read_text()) if f.exists() else [{"proposer": None}], sys.argv[1:]
brut, images = sys.stdin.read(), []
if "--input-format" in a:   # avec des images, comme le vrai : une ligne JSON en entrée, un évènement par ligne en sortie, le résultat en dernier
    assert a[a.index("--input-format") + 1] == a[a.index("--output-format") + 1] == "stream-json" and "--verbose" in a
    texte, *blocs = json.loads(brut)["message"]["content"]
    brut = texte["text"]
    images = [{"repere": x["text"], "sha256": hashlib.sha256(base64.b64decode(y["source"]["data"])).hexdigest(), "media_type": y["source"]["media_type"], "data": y["source"]["data"]}
              for x, y in zip(blocs[::2], blocs[1::2], strict=True)]
    print(json.dumps({"type": "system", "subtype": "init"}))
entree = [json.loads(x) for x in brut.split("\n\n")]
n = len(list(ici.glob("recu-*.json")))
(ici / f"recu-{n}-{os.getpid()}.json").write_text(json.dumps({
    "args": a, "env": sorted(os.environ), "entree": entree, "images": images, "consignes": Path(a[a.index("--system-prompt-file") + 1]).read_text(), "dossier": os.listdir(".")}))
r = s[min(n, len(s) - 1)]
if "pause" in r:
    time.sleep(r["pause"])
if "brut" in r:
    print(r["brut"])
    raise SystemExit(1)
if "proposer" in r and images and "M25.1" in entree[0]["contrat"]["operation_ids"]:
    r = {"regarder": "#zone=60/50/20/10"}
if "regarder" in r:   # une vue, puis un objet situé sur elle
    ref = entree[0]["contrat"]["images"]["reperes"][0]
    commun = {"kind": "double", "status": "observation", "assumptions": [], "result_refs": [], "counterpoint": None, "next_test": None, "artefact": None}
    ops = entree[0]["contrat"]["operation_ids"]
    props = [{**commun, "operation_id": "M25.1", "statement": "Croquis : une barque bleue près d'une zone masquée.", "source_spans": [ref + r["regarder"]], "suite_de": None,
              "entree": json.dumps({"vues": [{"id": "v1", "libelle": "Croquis d'une barque", "support": ref + "#zone=0/0/100/100"}]})},
             {**commun, "operation_id": "M25.3", "statement": "La barque se voit à droite.", "source_spans": [ref + r["regarder"]], "suite_de": 1,
              "entree": json.dumps({"cadrages": [{"vue": "v1", "objet": "barque", "visibilite": "visible", "passage": ref + r["regarder"]}]})}]
    faites = [o for o in ("M25.1", "M25.3") if o in ops]
    r = {"structured_output": {"outils": [], "sortie": {"schema_version": "1.0", "task_id": entree[0]["contrat"]["task_id"], "outcome": "partial", "unresolved": ["Reste à faire."],
                                                       "completed_operations": faites, "pending_operations": [], "proposals": [p for p in props if p["operation_id"] in ops]}}}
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
print(json.dumps({"type": "result", "is_error": False, "stop_reason": "tool_use", "usage": {"input_tokens": 100, "output_tokens": 50}, **r}))
