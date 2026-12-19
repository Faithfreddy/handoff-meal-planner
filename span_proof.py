#!/usr/bin/env python3
"""Print captured span envelopes as a readable tree (offline proof that
real gen_ai spans are emitted; with SENTRY_DSN these go to Sentry)."""
import json
import sys
from collections import defaultdict

path = sys.argv[1] if len(sys.argv) > 1 else "runs/captured_envelopes.jsonl"
spans = []
for line in open(path, encoding="utf-8"):
    for item in json.loads(line)["items"]:
        spans.extend(item["payload"].get("items", []))


def val(span, key):
    x = span.get("attributes", {}).get(key, {})
    return x.get("value") if isinstance(x, dict) else x


by_trace = defaultdict(list)
for s in spans:
    by_trace[s.get("trace_id")].append(s)

print(f"{len(spans)} spans across {len(by_trace)} traces")
for trace_id, group in list(by_trace.items())[:3]:
    print(f"\ntrace {trace_id}")
    children = defaultdict(list)
    roots = []
    ids = {s["span_id"] for s in group}
    for s in group:
        if s.get("parent_span_id") in ids:
            children[s["parent_span_id"]].append(s)
        else:
            roots.append(s)

    def show(span, depth=0):
        extra = ""
        if val(span, "gen_ai.usage.input_tokens") is not None:
            extra = (
                f" in={val(span,'gen_ai.usage.input_tokens')}"
                f" out={val(span,'gen_ai.usage.output_tokens')}"
            )
        if val(span, "handoff.payload"):
            extra += f" payload={val(span,'handoff.payload')!r}"
        if val(span, "gen_ai.tool.call.arguments"):
            extra += f" args={val(span,'gen_ai.tool.call.arguments')}"
        print(
            "  " * depth
            + f"{span['name']} [{val(span,'sentry.op')}] "
            + f"conv={val(span,'gen_ai.conversation.id')}{extra}"
        )
        for c in sorted(children[span["span_id"]], key=lambda x: x["start_timestamp"]):
            show(c, depth + 1)

    for r in sorted(roots, key=lambda x: x["start_timestamp"]):
        show(r)
