"""Two-agent meal planner: IntakeAgent -> handoff -> PlannerAgent.

v1 (the original design): Intake compresses the request into a short
free-text summary to save tokens, and the Planner only ever sees that
summary. Anything the summary drops is gone for good.

v2 (the fix): Intake extracts a typed, validated JSON handoff.
Allergies travel as a structured field, the tool's exclude_allergens
argument is filled from that field in code (not left to the model),
and a deterministic guard retries extraction if the raw message
mentions an allergy the schema missed.
"""
import json
import re
import time
import uuid

import sentry_sdk

from . import llm
from .tools import ALLERGENS, recipe_by_name, search_recipes
from .tracing import CURRENT_CONVERSATION, flush, init_tracing, parts

INTAKE_V1_SYSTEM = (
    "You are the intake agent for a meal-planning service. Fill in the "
    "planner ticket in exactly this one-line format: "
    "Cuisine: <cuisine>; Servings: <n>; Budget: <$>; Max minutes: <n>; "
    "Spice: <level>; Notes: <at most 6 words>. Output only the ticket line."
)

INTAKE_V2_SYSTEM = (
    "You are the intake agent for a meal-planning service. Extract the "
    "request into JSON with exactly these fields: "
    '{"cuisine": string or null, "servings": number or null, '
    '"max_minutes": number or null, "budget_usd": number or null, '
    '"allergies": [list], "notes": string}. '
    f"Allergies must use only these values: {ALLERGENS}. "
    "Include every allergy or intolerance mentioned, however briefly. "
    "Output only the JSON object."
)

PLANNER_PLAN_SYSTEM = (
    "You are the planner agent. Given a meal request brief, decide how to "
    "search the recipe database. Output only JSON: "
    '{"cuisine": string or null, "exclude_allergens": [list], '
    '"max_minutes": number or null}. '
    f"exclude_allergens values must come from: {ALLERGENS}. "
    "Only exclude allergens the brief explicitly says to avoid; "
    "use an empty list if the brief mentions none."
)

PLANNER_PICK_SYSTEM = (
    "You are the planner agent. Given the request brief and recipe search "
    "results, pick exactly one recipe. Reply with the recipe name on the "
    "first line, then one or two sentences explaining the choice."
)


def _parse_json(text):
    match = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None


def _handoff_span(payload, fmt):
    return sentry_sdk.start_span(
        name="handoff IntakeAgent -> PlannerAgent",
        attributes={
            "sentry.op": "gen_ai.handoff",
            "gen_ai.operation.name": "handoff",
            "handoff.from_agent": "IntakeAgent",
            "handoff.to_agent": "PlannerAgent",
            "handoff.format": fmt,
            "gen_ai.conversation.id": CURRENT_CONVERSATION.get(),
            "handoff.payload": payload,
            "handoff.payload_chars": len(payload),
        },
    )


def run(message, version="v1", conversation_id=None):
    """One full agent run. Returns a result dict with metrics."""
    init_tracing()
    conversation_id = conversation_id or f"conv_{uuid.uuid4().hex[:12]}"
    CURRENT_CONVERSATION.set(conversation_id)
    try:
        sentry_sdk.ai.set_conversation_id(conversation_id)
    except Exception:
        pass
    sentry_sdk.new_trace()
    sentry_sdk.set_tag("handoff.version", version)

    metrics = {"model_calls": 0, "tool_calls": 0, "input_tokens": 0,
               "output_tokens": 0, "latencies": []}
    start = time.time()

    with sentry_sdk.start_span(
        name="invoke_agent MealPlanner",
        attributes={
            "sentry.op": "gen_ai.invoke_agent",
            "gen_ai.operation.name": "invoke_agent",
            "gen_ai.agent.name": "MealPlanner",
            "gen_ai.conversation.id": conversation_id,
            "gen_ai.input.messages": parts([{"role": "user", "content": message}]),
            "handoff.version": version,
        },
    ) as root:
        # ---- Intake ----
        with sentry_sdk.start_span(
            name="invoke_agent IntakeAgent",
            attributes={
                "sentry.op": "gen_ai.invoke_agent",
                "gen_ai.operation.name": "invoke_agent",
                "gen_ai.agent.name": "IntakeAgent",
                "gen_ai.conversation.id": conversation_id,
            },
        ):
            if version == "v1":
                r = llm.chat("IntakeAgent", INTAKE_V1_SYSTEM, message, max_tokens=60)
                _tally(metrics, r)
                brief = r.text
                structured = None
            else:
                r = llm.chat("IntakeAgent", INTAKE_V2_SYSTEM, message, max_tokens=220)
                _tally(metrics, r)
                structured = _parse_json(r.text) or {}
                # Deterministic guard: allergy mentioned but schema empty.
                if not structured.get("allergies") and re.search(
                    r"allerg|coeliac|celiac|intoleran", message, re.IGNORECASE
                ):
                    r2 = llm.chat(
                        "IntakeAgent",
                        INTAKE_V2_SYSTEM
                        + " The message mentions an allergy or intolerance; "
                        "the allergies list must not be empty.",
                        message,
                        max_tokens=220,
                    )
                    _tally(metrics, r2)
                    retry = _parse_json(r2.text)
                    if retry:
                        structured = retry
                structured["allergies"] = [
                    a for a in structured.get("allergies", []) if a in ALLERGENS
                ]
                brief = json.dumps(structured)

        # ---- Handoff ----
        with _handoff_span(brief, "free_text" if version == "v1" else "structured_json"):
            pass

        # ---- Planner ----
        with sentry_sdk.start_span(
            name="invoke_agent PlannerAgent",
            attributes={
                "sentry.op": "gen_ai.invoke_agent",
                "gen_ai.operation.name": "invoke_agent",
                "gen_ai.agent.name": "PlannerAgent",
                "gen_ai.conversation.id": conversation_id,
            },
        ):
            plan_r = llm.chat("PlannerAgent", PLANNER_PLAN_SYSTEM, brief, max_tokens=80)
            _tally(metrics, plan_r)
            plan = _parse_json(plan_r.text) or {}
            exclude = [a for a in plan.get("exclude_allergens", []) if a in ALLERGENS]
            if version == "v2":
                # Code-enforced: structured allergies always reach the tool.
                for a in structured.get("allergies", []):
                    if a not in exclude:
                        exclude.append(a)
            cuisine = _normalize_cuisine(plan.get("cuisine"))
            results = search_recipes(
                cuisine=cuisine,
                exclude_allergens=exclude,
                max_minutes=plan.get("max_minutes"),
            )
            metrics["tool_calls"] += 1
            if not results and plan.get("max_minutes"):
                # Empty result set: relax the time filter and retry.
                results = search_recipes(
                    cuisine=cuisine, exclude_allergens=exclude, max_minutes=None
                )
                metrics["tool_calls"] += 1
            if not results and cuisine:
                results = search_recipes(
                    cuisine=None, exclude_allergens=exclude, max_minutes=None
                )
                metrics["tool_calls"] += 1

            pick_user = (
                f"Request brief: {brief}\n\nSearch results:\n"
                + json.dumps(results, indent=1)
            )
            pick_r = llm.chat("PlannerAgent", PLANNER_PICK_SYSTEM, pick_user, max_tokens=100)
            _tally(metrics, pick_r)
            if _match_recipe(pick_r.text, results) is None and results:
                # Planner invented a dish: reject and re-ask once.
                retry_user = (
                    pick_user
                    + "\n\nYour previous pick was not in the search results. "
                    + "Pick exactly one of these names, verbatim: "
                    + ", ".join(r["name"] for r in results)
                )
                pick_r = llm.chat(
                    "PlannerAgent", PLANNER_PICK_SYSTEM, retry_user, max_tokens=100
                )
                _tally(metrics, pick_r)

        chosen = _match_recipe(pick_r.text, results)
        chosen_name = chosen["name"] if chosen else (
            pick_r.text.splitlines()[0].strip().strip("*# ") if pick_r.text else ""
        )
        root.set_attributes(
            {
                "gen_ai.output.messages": parts(
                    [{"role": "assistant", "content": pick_r.text}]
                ),
                "gen_ai.usage.input_tokens": metrics["input_tokens"],
                "gen_ai.usage.output_tokens": metrics["output_tokens"],
                "handoff.brief": brief,
                "planner.exclude_allergens": json.dumps(exclude),
                "planner.chosen_recipe": chosen_name,
            }
        )

    flush()
    return {
        "version": version,
        "conversation_id": conversation_id,
        "brief": brief,
        "structured": structured,
        "exclude_allergens": exclude,
        "search_results": [r["name"] for r in results],
        "chosen_recipe": chosen_name,
        "chosen_allergens": chosen["allergens"] if chosen else None,
        "answer": pick_r.text,
        "metrics": {
            **metrics,
            "total_tokens": metrics["input_tokens"] + metrics["output_tokens"],
            "wall_s": round(time.time() - start, 2),
        },
    }


def _normalize_cuisine(cuisine):
    if not cuisine:
        return None
    c = str(cuisine).lower()
    for known in ("thai", "italian", "indian", "mexican", "japanese"):
        if known in c:
            return known
    return c


def _match_recipe(text, results):
    """Match the planner's pick to a search result, tolerating formatting."""
    if not text:
        return None
    low = text.lower()
    for res in results:
        if res["name"].lower() in low:
            return res
    # Partial name, e.g. "Sushi Rolls" for "Vegetable Sushi Rolls".
    first = low.splitlines()[0]
    best, best_overlap = None, 0
    for res in results:
        words = [w for w in re.findall(r"[a-z]+", res["name"].lower()) if len(w) > 2]
        overlap = sum(1 for w in words if w in first)
        if overlap > best_overlap and overlap >= max(1, len(words) - 1):
            best, best_overlap = res, overlap
    return best


def _tally(metrics, r):
    metrics["model_calls"] += 1
    metrics["input_tokens"] += r.input_tokens
    metrics["output_tokens"] += r.output_tokens
    metrics["latencies"].append(round(r.latency_s, 2))
