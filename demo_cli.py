#!/usr/bin/env python3
"""CLI demo: run one scenario (or your own message) through v1 or v2."""
import argparse
import json

from handoff_agent.agent import run
from handoff_agent.scenarios import SCENARIOS

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", choices=["v1", "v2"], default="v2")
    ap.add_argument("--scenario", default="peanut-thai",
                    choices=[s["id"] for s in SCENARIOS])
    ap.add_argument("--message", default=None, help="custom request instead of a scenario")
    args = ap.parse_args()

    message = args.message or next(
        s["message"] for s in SCENARIOS if s["id"] == args.scenario
    )
    print(f"--- customer message ---\n{message}\n")
    res = run(message, version=args.version)
    print(f"--- handoff brief ({args.version}) ---\n{res['brief']}\n")
    print(f"--- tool exclude_allergens ---\n{res['exclude_allergens']}\n")
    print(f"--- answer ---\n{res['answer']}\n")
    print("--- metrics ---")
    print(json.dumps(res["metrics"], indent=1))
    print("conversation_id:", res["conversation_id"])
