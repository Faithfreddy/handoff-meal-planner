#!/usr/bin/env python3
"""Tiny stdlib web demo. Run: python demo_web.py  -> http://127.0.0.1:8765"""
import html
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs

from handoff_agent.agent import run
from handoff_agent.scenarios import SCENARIOS

PAGE = """<!doctype html><title>Handoff Meal Planner</title>
<style>body{{font-family:system-ui;max-width:760px;margin:2rem auto;padding:0 1rem}}
pre{{background:#f4f4f5;padding:1rem;white-space:pre-wrap;border-radius:8px}}
textarea{{width:100%;height:110px}} .bad{{color:#b91c1c}} .good{{color:#15803d}}</style>
<h1>Handoff Meal Planner</h1>
<p>Two agents: Intake &rarr; handoff &rarr; Planner (with a recipe-search tool).
v1 hands off a one-line ticket with 6-word notes; v2 hands off validated structured JSON.</p>
<form method="post">
<label>Version <select name="version"><option>v1</option><option selected>v2</option></select></label>
<textarea name="message">{message}</textarea>
<button>Plan my meal</button></form>
{result}"""


class Handler(BaseHTTPRequestHandler):
    def _send(self, body):
        data = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._send(PAGE.format(message=html.escape(SCENARIOS[0]["message"]), result=""))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        form = parse_qs(self.rfile.read(length).decode())
        message = form.get("message", [""])[0]
        version = form.get("version", ["v2"])[0]
        res = run(message, version=version)
        result = (
            f"<h2>Handoff brief ({version})</h2><pre>{html.escape(res['brief'])}</pre>"
            f"<h2>Answer</h2><pre>{html.escape(res['answer'])}</pre>"
            f"<h2>Metrics</h2><pre>{html.escape(json.dumps(res['metrics'], indent=1))}</pre>"
            f"<p>conversation_id: {res['conversation_id']}</p>"
        )
        self._send(PAGE.format(message=html.escape(message), result=result))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("http://127.0.0.1:8765")
    HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
