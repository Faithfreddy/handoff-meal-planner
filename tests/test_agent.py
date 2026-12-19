"""Logic tests with a stubbed model. These verify harness behaviour only;
challenge traces/metrics come from real model runs in eval.py."""
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from handoff_agent import agent, llm
from handoff_agent.tools import _search, recipe_by_name


class FakeResult:
    def __init__(self, text):
        self.text = text
        self.input_tokens = 10
        self.output_tokens = 5
        self.latency_s = 0.01
        self.finish_reason = "stop"


def test_tool_excludes_allergen():
    results = _search(cuisine="thai", exclude_allergens=["peanut"])
    assert results
    assert all("peanut" not in r["allergens"] for r in results)


def test_recipe_lookup():
    assert recipe_by_name("Peanut Noodle Stir-Fry")["allergens"] == [
        "peanut", "soy", "gluten",
    ]
    assert recipe_by_name("nope") is None


def test_v2_allergy_reaches_tool_even_if_planner_forgets(monkeypatch=None):
    calls = []

    def fake_chat(agent_name, system, user, **kw):
        calls.append(agent_name)
        if agent_name == "IntakeAgent":
            return FakeResult(json.dumps({
                "cuisine": "thai", "servings": 4, "max_minutes": 40,
                "budget_usd": 30, "allergies": ["peanut"], "notes": "spicy",
            }))
        if "search the recipe database" in system:
            # Planner model forgets the exclusion entirely.
            return FakeResult(json.dumps({
                "cuisine": "thai", "exclude_allergens": [], "max_minutes": 40,
            }))
        return FakeResult("Mushroom Larb\nSpicy, fresh, and peanut-free.")

    orig = llm.chat
    agent.llm.chat = fake_chat
    try:
        res = agent.run("Thai for 4, daughter has a peanut allergy", version="v2")
    finally:
        agent.llm.chat = orig
    assert res["exclude_allergens"] == ["peanut"]
    assert res["chosen_recipe"] == "Mushroom Larb"


def test_v1_brief_is_only_what_planner_sees():
    seen = {}

    def fake_chat(agent_name, system, user, **kw):
        if agent_name == "IntakeAgent":
            return FakeResult("Thai dinner for 4, spicy, under 40 minutes, $30.")
        seen.setdefault("planner_inputs", []).append(user)
        if "search the recipe database" in system:
            return FakeResult(json.dumps({
                "cuisine": "thai", "exclude_allergens": [], "max_minutes": 40,
            }))
        return FakeResult("Peanut Noodle Stir-Fry\nA spicy Thai classic.")

    orig = llm.chat
    agent.llm.chat = fake_chat
    try:
        res = agent.run(
            "Thai for 4, spicy, under 40 min, $30, daughter severe peanut allergy",
            version="v1",
        )
    finally:
        agent.llm.chat = orig
    assert "peanut" not in res["brief"].lower()
    assert all("allergy" not in u.lower() for u in seen["planner_inputs"])
    assert res["chosen_allergens"] and "peanut" in res["chosen_allergens"]


if __name__ == "__main__":
    test_tool_excludes_allergen()
    test_recipe_lookup()
    test_v2_allergy_reaches_tool_even_if_planner_forgets()
    test_v1_brief_is_only_what_planner_sees()
    print("all tests passed")
