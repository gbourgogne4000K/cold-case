"""Doubles réseau locaux, sur 127.0.0.1. Ils imitent la forme des protocoles et gardent chaque requête reçue. Aucun ne joue une analyse réelle."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Double:
    """`repondre(corps, n)` rend (code, corps JSON), une chaîne SSE, ou None pour couper la connexion après réception."""

    def __init__(self, repondre, modeles=("modele-essai",)):
        self.recues, self.entetes, self.repondre, self.modeles = [], [], repondre, modeles
        double = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, code, corps, **entetes):
                b = corps.encode() if isinstance(corps, str) else json.dumps(corps).encode()
                self.send_response(code)
                self.send_header("content-type", "text/event-stream" if isinstance(corps, str) else "application/json")
                self.send_header("content-length", str(len(b)))
                for k, v in entetes.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                if self.path.endswith("/models"):
                    self._json(200, {"data": [{"id": m} for m in double.modeles]})
                else:
                    m = self.path.rsplit("/", 1)[-1]
                    ok = m in double.modeles
                    self._json(200 if ok else 404, {"id": m, "type": "model", "display_name": m, "created_at": "2027-01-01T00:00:00Z", "max_input_tokens": 1000, "max_tokens": 100}
                               if ok else {"type": "error", "error": {"type": "not_found_error", "message": "absent"}})

            def do_POST(self):
                corps = json.loads(self.rfile.read(int(self.headers["content-length"])))
                double.recues.append(corps)
                double.entetes.append(dict(self.headers))
                r = double.repondre(corps, len(double.recues))
                if r is None:
                    self.close_connection = True
                    self.connection.close()
                    return
                code, c = r
                self._json(code, c)
        self.serveur = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.serveur.daemon_threads = True
        self.adresse = f"http://127.0.0.1:{self.serveur.server_port}"

    def __enter__(self):
        threading.Thread(target=self.serveur.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.serveur.shutdown()
        self.serveur.server_close()

    def texte(self) -> str:
        return json.dumps(self.recues, ensure_ascii=False)


def flux_anthropic(blocs: list[dict], arret: str = "end_turn", entree=100, sortie=50, **delta) -> str:
    """Flux SSE de l'API Messages pour une réponse entière."""
    ev = [("message_start", {"type": "message_start", "message": {"id": "msg_essai", "type": "message", "role": "assistant", "model": "modele-essai", "content": [], "stop_reason": None,
                                                                 "stop_sequence": None, "usage": {"input_tokens": entree, "output_tokens": 1}}})]
    for i, b in enumerate(blocs):
        if b["type"] == "text":
            debut, d = {"type": "text", "text": ""}, {"type": "text_delta", "text": b["text"]}
        else:
            debut, d = {**b, "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(b["input"], ensure_ascii=False)}
        ev += [("content_block_start", {"type": "content_block_start", "index": i, "content_block": debut}), ("content_block_delta", {"type": "content_block_delta", "index": i, "delta": d}),
               ("content_block_stop", {"type": "content_block_stop", "index": i})]
    ev += [("message_delta", {"type": "message_delta", "delta": {"stop_reason": arret, "stop_sequence": None, **delta}, "usage": {"output_tokens": sortie}}), ("message_stop", {"type": "message_stop"})]
    return "".join(f"event: {n}\ndata: {json.dumps(d, ensure_ascii=False)}\n\n" for n, d in ev)


def contrat_de(corps: dict) -> dict:
    """Contrat reçu par un modèle, quel que soit le protocole."""
    m = next(m for m in corps["messages"] if m["role"] == "user")
    return json.loads(m["content"] if isinstance(m["content"], str) else m["content"][0]["text"])["contrat"]


def donnees_de(corps: dict) -> dict:
    us = [m for m in corps["messages"] if m["role"] == "user"]
    return json.loads(us[1]["content"] if isinstance(us[0]["content"], str) else us[0]["content"][1]["text"])["donnees"]


def sortie_m09(corps: dict, **kw) -> dict:
    """Sortie conforme bâtie sur le premier passage rédigé reçu : une réponse de protocole, pas une analyse."""
    c, p = contrat_de(corps), next(p for p in donnees_de(corps)["passages"] if p["texte"].endswith((".", "»")))
    prop = {"kind": "double", "operation_id": "M09.1", "status": "observation", "statement": "Relevé du double de test.", "source_spans": [p["ref"]], "assumptions": [], "result_refs": [],
            "counterpoint": None, "next_test": None, "entree": json.dumps({"citation": p["ref"]}), "artefact": None, "suite_de": None, **kw}
    reste = [o for o in c["operation_ids"] if o != "M09.1"]
    return {"schema_version": "1.0", "task_id": c["task_id"], "outcome": "partial", "proposals": [prop], "unresolved": ["Reste à faire."], "completed_operations": ["M09.1"], "pending_operations": reste}


def reponse_openai(texte: str | None, fin="stop", **message) -> dict:
    return {"id": "x", "object": "chat.completion", "model": "modele-essai", "choices": [{"index": 0, "finish_reason": fin, "message": {"role": "assistant", "content": texte, **message}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}}
