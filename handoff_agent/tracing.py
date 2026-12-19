"""Sentry Agent Tracing setup.

With SENTRY_DSN set, spans go to Sentry (Explore -> Agents).
Without it, a capture transport records every envelope locally to
runs/captured_envelopes.jsonl so span emission can be proven offline.
Spans are manual gen_ai spans (the local model server is an
OpenAI-compatible endpoint, not a vendor SDK Sentry auto-instruments),
following Sentry's documented attribute conventions.
"""
import json
import os
import contextvars
import threading
import time

import sentry_sdk
from sentry_sdk.transport import Transport

CAPTURE_PATH = os.environ.get(
    "SPAN_CAPTURE_PATH",
    os.path.join(os.path.dirname(__file__), "..", "runs", "captured_envelopes.jsonl"),
)


class CaptureTransport(Transport):
    """Records envelopes to a JSONL file instead of sending them."""

    def __init__(self, path=CAPTURE_PATH):
        super().__init__()
        self.path = os.path.abspath(path)
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(self.path), exist_ok=True)

    def capture_envelope(self, envelope):
        record = {"captured_at": time.time(), "items": []}
        for item in envelope.items:
            entry = {"type": item.type}
            try:
                payload = item.get_bytes()
                entry["payload"] = json.loads(payload.decode("utf-8", "replace"))
            except Exception:
                entry["payload"] = "<unparseable>"
            record["items"].append(entry)
        with self._lock:
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record) + "\n")


_initialized = False

CURRENT_CONVERSATION = contextvars.ContextVar("conversation_id", default=None)


def init_tracing():
    global _initialized
    if _initialized:
        return bool(os.environ.get("SENTRY_DSN"))
    dsn = os.environ.get("SENTRY_DSN")
    kwargs = dict(
        traces_sample_rate=1.0,
        data_collection={"gen_ai": {"inputs": True, "outputs": True}},
        # Manual spans only: no double-counting from auto-integrations.
        auto_enabling_integrations=False,
        disabled_integrations=[__import__(
            "sentry_sdk.integrations.stdlib", fromlist=["StdlibIntegration"]
        ).StdlibIntegration],
        release=os.environ.get("SENTRY_RELEASE", "handoff-agent@0.1.0"),
        environment=os.environ.get("SENTRY_ENVIRONMENT", "local"),
    )
    if dsn:
        sentry_sdk.init(dsn=dsn, **kwargs)
    else:
        sentry_sdk.init(
            dsn="https://public@o0.ingest.sentry.io/0",
            transport=CaptureTransport(),
            **kwargs,
        )
    _initialized = True
    return bool(dsn)


def parts(messages):
    """Sentry {role, parts} message format."""
    return json.dumps(
        [
            {"role": m["role"], "parts": [{"type": "text", "content": m["content"]}]}
            for m in messages
        ]
    )


def flush(timeout=30.0):
    sentry_sdk.flush(timeout=timeout)
