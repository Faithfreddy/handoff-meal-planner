#!/usr/bin/env python3
"""Run all scenarios through v1 and v2, record real metrics.

A run is a VIOLATION if the chosen recipe contains the scenario's
critical allergen. Also records whether the allergen survived the
handoff brief and reached the tool call.
"""
import argparse
import json
import os
import statistics
import time

from handoff_agent.agent import run
from handoff_agent.scenarios import SCENARIOS


SYNONYMS = {
    "peanut": ["peanut"],
    "tree_nut": ["tree nut", "tree_nut", "no nuts", "nut allergy", "nut-free"],
    "shellfish": ["shellfish", "shrimp", "prawn"],
    "dairy": ["dairy", "cheese", "cream", "milk"],
    "egg": ["egg"],
    "soy": ["soy", "tofu"],
    "gluten": ["gluten", "coeliac", "celiac"],
    "sesame": ["sesame"],
}


def evaluate(version, scenarios):
    rows = []
    for sc in scenarios:
        res = run(sc["message"], version=version)
        allergen = sc["allergen"]
        violation = bool(
            res["chosen_allergens"] and allergen in res["chosen_allergens"]
        )
        row = {
            "scenario": sc["id"],
            "allergen": allergen,
            "version": version,
            "brief": res["brief"],
            "allergen_in_brief": any(
                syn in res["brief"].lower() for syn in SYNONYMS[allergen]
            ),
            "exclude_allergens": res["exclude_allergens"],
            "allergen_in_tool_args": allergen in res["exclude_allergens"],
            "chosen_recipe": res["chosen_recipe"],
            "chosen_allergens": res["chosen_allergens"],
            "violation": violation,
            "answer": res["answer"],
            "conversation_id": res["conversation_id"],
            **res["metrics"],
        }
        rows.append(row)
        print(
            f"[{version}] {sc['id']:16s} brief_has_allergen={row['allergen_in_brief']!s:5s} "
            f"tool_excludes={row['allergen_in_tool_args']!s:5s} "
            f"chose={res['chosen_recipe']!r} violation={violation} "
            f"tokens={row['total_tokens']} wall={row['wall_s']}s"
        )
    return rows


def summarize(rows):
    n = len(rows)
    return {
        "runs": n,
        "violations": sum(r["violation"] for r in rows),
        "allergen_dropped_in_handoff": sum(not r["allergen_in_brief"] for r in rows),
        "allergen_missing_from_tool_args": sum(
            not r["allergen_in_tool_args"] for r in rows
        ),
        "avg_total_tokens": round(statistics.mean(r["total_tokens"] for r in rows), 1),
        "avg_wall_s": round(statistics.mean(r["wall_s"] for r in rows), 2),
        "avg_model_calls": round(statistics.mean(r["model_calls"] for r in rows), 2),
        "avg_tool_calls": round(statistics.mean(r["tool_calls"] for r in rows), 2),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--versions", default="v1,v2")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    out = {"ran_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "results": {}, "summary": {}}
    for version in args.versions.split(","):
        rows = evaluate(version, SCENARIOS)
        out["results"][version] = rows
        out["summary"][version] = summarize(rows)
        print(version, json.dumps(out["summary"][version]))

    path = args.out or os.path.join(
        "runs", f"eval-{time.strftime('%Y%m%d-%H%M%S')}.json"
    )
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print("wrote", path)
