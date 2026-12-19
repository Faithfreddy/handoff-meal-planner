#!/usr/bin/env python3
"""Minimal OpenAI-compatible server for a local GGUF model (llama.cpp).

POST /v1/chat/completions  -> chat completion with real usage counts
GET  /health               -> {"status": "ok", "model": ...}
"""
import argparse
import json
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

from llama_cpp import Llama

MODEL_NAME = "qwen2.5-1.5b-instruct"
llm = None


class Handler(BaseHTTPRequestHandler):
    def _json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/health", "/v1/models"):
            self._json(200, {"status": "ok", "model": MODEL_NAME})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self.path.startswith("/v1/chat/completions"):
            self._json(404, {"error": "not found"})
            return
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        out = llm.create_chat_completion(
            messages=body["messages"],
            max_tokens=body.get("max_tokens", 300),
            temperature=body.get("temperature", 0.2),
        )
        out.setdefault("id", f"chatcmpl-{uuid.uuid4().hex[:12]}")
        out.setdefault("created", int(time.time()))
        out["model"] = MODEL_NAME
        self._json(200, out)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="models/qwen2.5-1.5b-instruct-q4_k_m.gguf")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args()
    llm = Llama(model_path=args.model, n_ctx=4096, n_threads=args.threads, verbose=False)
    print(f"serving {MODEL_NAME} on http://127.0.0.1:{args.port}/v1", flush=True)
    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
