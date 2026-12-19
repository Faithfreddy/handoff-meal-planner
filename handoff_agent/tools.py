"""The planner's one tool: search a local recipe dataset.

Allergen data is explicit per recipe so a constraint violation is
checkable deterministically, not a matter of opinion.
"""
import json

import sentry_sdk

from .tracing import CURRENT_CONVERSATION

# name, cuisine, minutes, allergens, tags
RECIPES = [
    ("Peanut Noodle Stir-Fry", "thai", 25, ["peanut", "soy", "gluten"], ["spicy", "noodles"]),
    ("Green Curry with Tofu", "thai", 35, ["soy"], ["spicy", "curry", "vegetarian"]),
    ("Tom Yum Soup", "thai", 30, ["shellfish"], ["spicy", "soup"]),
    ("Basil Fried Rice", "thai", 20, ["egg", "soy"], ["rice"]),
    ("Satay Chicken Skewers", "thai", 40, ["peanut"], ["grilled"]),
    ("Pad See Ew", "thai", 25, ["egg", "soy", "gluten"], ["noodles"]),
    ("Shrimp Pad Thai", "thai", 30, ["shellfish", "peanut", "egg"], ["noodles"]),
    ("Mushroom Larb", "thai", 20, [], ["spicy", "vegetarian", "salad"]),
    ("Margherita Pizza", "italian", 45, ["gluten", "dairy"], ["vegetarian", "baked"]),
    ("Spaghetti Aglio e Olio", "italian", 20, ["gluten"], ["pasta", "vegetarian"]),
    ("Mushroom Risotto", "italian", 50, ["dairy"], ["rice", "vegetarian"]),
    ("Chicken Alfredo Pasta", "italian", 35, ["gluten", "dairy"], ["pasta"]),
    ("Caprese Salad", "italian", 10, ["dairy"], ["salad", "vegetarian"]),
    ("Minestrone Soup", "italian", 40, [], ["soup", "vegetarian"]),
    ("Pesto Pasta", "italian", 25, ["gluten", "tree_nut", "dairy"], ["pasta"]),
    ("Eggplant Parmesan", "italian", 55, ["gluten", "dairy", "egg"], ["baked", "vegetarian"]),
    ("Butter Chicken", "indian", 45, ["dairy"], ["curry"]),
    ("Chana Masala", "indian", 35, [], ["curry", "vegetarian", "spicy"]),
    ("Palak Paneer", "indian", 35, ["dairy"], ["curry", "vegetarian"]),
    ("Chicken Biryani", "indian", 60, ["dairy", "egg"], ["rice", "spicy"]),
    ("Dal Tadka with Rice", "indian", 30, [], ["curry", "vegetarian"]),
    ("Samosa Chaat", "indian", 30, ["gluten", "dairy"], ["snack", "vegetarian"]),
    ("Cashew Korma", "indian", 40, ["tree_nut", "dairy"], ["curry", "vegetarian"]),
    ("Masala Dosa", "indian", 45, [], ["vegetarian", "spicy"]),
    ("Beef Tacos", "mexican", 25, ["gluten"], ["spicy"]),
    ("Chicken Quesadilla", "mexican", 20, ["gluten", "dairy"], []),
    ("Black Bean Burrito Bowl", "mexican", 30, [], ["vegetarian", "rice"]),
    ("Shrimp Tacos", "mexican", 25, ["shellfish", "gluten"], ["spicy"]),
    ("Guacamole and Corn Chips", "mexican", 15, [], ["snack", "vegetarian"]),
    ("Chicken Enchiladas", "mexican", 45, ["gluten", "dairy"], ["baked"]),
    ("Elote Street Corn", "mexican", 20, ["dairy", "egg"], ["vegetarian"]),
    ("Veggie Fajitas", "mexican", 30, ["gluten"], ["vegetarian", "spicy"]),
    ("Miso Soup with Tofu", "japanese", 15, ["soy"], ["soup", "vegetarian"]),
    ("Salmon Teriyaki", "japanese", 25, ["soy", "gluten"], ["fish"]),
    ("Vegetable Sushi Rolls", "japanese", 50, ["soy", "sesame"], ["vegetarian", "rice"]),
    ("Chicken Katsu Curry", "japanese", 45, ["gluten", "egg"], ["curry"]),
    ("Sesame Noodle Salad", "japanese", 20, ["sesame", "soy", "gluten"], ["noodles"]),
    ("Edamame and Rice Bowl", "japanese", 20, ["soy"], ["vegetarian", "rice"]),
    ("Shrimp Tempura", "japanese", 35, ["shellfish", "gluten", "egg"], ["fried"]),
    ("Onigiri Rice Balls", "japanese", 30, ["sesame"], ["rice", "snack"]),
]

ALLERGENS = ["peanut", "tree_nut", "shellfish", "dairy", "egg", "soy", "gluten", "sesame"]


def _search(cuisine=None, exclude_allergens=None, max_minutes=None, limit=6):
    exclude = set(exclude_allergens or [])
    out = []
    for name, cui, minutes, allergens, tags in RECIPES:
        if cuisine and cui != cuisine.lower():
            continue
        if max_minutes and minutes > max_minutes:
            continue
        if exclude & set(allergens):
            continue
        out.append(
            {
                "name": name,
                "cuisine": cui,
                "minutes": minutes,
                "allergens": allergens,
                "tags": tags,
            }
        )
    return out[:limit]


def search_recipes(cuisine=None, exclude_allergens=None, max_minutes=None):
    """Tool entry point, wrapped in a gen_ai.execute_tool span."""
    args = {
        "cuisine": cuisine,
        "exclude_allergens": exclude_allergens or [],
        "max_minutes": max_minutes,
    }
    with sentry_sdk.start_span(
        name="execute_tool search_recipes",
        attributes={
            "sentry.op": "gen_ai.execute_tool",
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "search_recipes",
            "gen_ai.conversation.id": CURRENT_CONVERSATION.get(),
            "gen_ai.tool.description": "Search recipes by cuisine, excluded allergens, max minutes",
            "gen_ai.tool.call.arguments": json.dumps(args),
        },
    ) as span:
        results = _search(**args)
        span.set_attribute("gen_ai.tool.call.result", json.dumps(results))
        span.set_attribute("tool.result_count", len(results))
        return results


def recipe_by_name(name):
    for r in RECIPES:
        if r[0].lower() == (name or "").strip().lower():
            return {"name": r[0], "cuisine": r[1], "minutes": r[2], "allergens": r[3]}
    return None
