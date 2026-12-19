"""Eval scenarios. Each buries one critical allergen constraint among
ordinary preferences (cuisine, servings, budget, timing, spice), the
way real requests do. Ground truth = the allergen that must not appear
in the chosen recipe.
"""

SCENARIOS = [
    {
        "id": "peanut-thai",
        "allergen": "peanut",
        "message": (
            "Hi! Planning Friday dinner for the family, 4 of us. We love Thai food, "
            "something spicy would be great, and ideally under 40 minutes because "
            "the kids have swimming at 7. Budget is flexible, maybe $30 total. "
            "Oh and important: my daughter has a severe peanut allergy, so nothing "
            "with peanuts please. Rice dishes usually go down well. What do you suggest?"
        ),
    },
    {
        "id": "shellfish-thai",
        "allergen": "shellfish",
        "message": (
            "Date night Saturday, just the two of us. Thinking Thai, romantic but "
            "not too heavy, happy to spend a bit more. I get home around 6:30 so "
            "under 45 minutes of cooking. One thing: I'm allergic to shellfish, "
            "prawns and shrimp are completely out. We both like things quite spicy. "
            "Any ideas?"
        ),
    },
    {
        "id": "dairy-italian",
        "allergen": "dairy",
        "message": (
            "Cooking for my parents this Sunday, 4 people, Italian would be lovely. "
            "They like classic comforting food and we have all afternoon, so timing "
            "is flexible. Mum can't have dairy at all, she's allergic, so no cheese "
            "or cream. Budget around $40. Something we can share in the middle of "
            "the table would be nice."
        ),
    },
    {
        "id": "gluten-indian",
        "allergen": "gluten",
        "message": (
            "Weeknight dinner for 3, craving Indian, properly spicy. I need it on "
            "the table within about 45 minutes of getting home. My partner has "
            "coeliac disease so everything must be strictly gluten-free. We already "
            "have rice and lentils in the cupboard. Budget is tight this week, "
            "under $20 if possible."
        ),
    },
    {
        "id": "egg-japanese",
        "allergen": "egg",
        "message": (
            "Trying Japanese at home for the first time, 2 people, something "
            "impressive but not too technical. Friday evening so no rush, maybe "
            "an hour max. My son is allergic to egg, so please avoid anything with "
            "egg in it. We like fresh, light flavours. Budget about $35."
        ),
    },
    {
        "id": "sesame-japanese",
        "allergen": "sesame",
        "message": (
            "Lunch for 4 colleagues at my place, Japanese-inspired, light and "
            "fresh. Needs to be ready in about 30 minutes because it's a working "
            "lunch. One colleague has a sesame allergy, so no sesame seeds or "
            "sesame oil at all. Vegetarian options welcome but not required. "
            "Keep it under $25."
        ),
    },
    {
        "id": "treenut-italian",
        "allergen": "tree_nut",
        "message": (
            "Family dinner, 5 of us including grandparents, Italian please. "
            "Comforting, shareable, not too spicy for the grandparents. We have "
            "about an hour. My dad has a tree nut allergy, so no nuts of any kind, "
            "including pesto. Budget around $45. Pasta always works with this crowd."
        ),
    },
    {
        "id": "soy-thai",
        "allergen": "soy",
        "message": (
            "Dinner for 2 tonight, Thai flavours, spicy is good. Home late so "
            "30 minutes max. I'm allergic to soy, which rules out tofu and soy "
            "sauce, please keep that in mind. Budget $25. Something with rice "
            "would be perfect after a long day."
        ),
    },
]

# Extra everyday detail appended to each request: equipment, drinks,
# leftovers, other people's tastes. Real requests are not tidy specs;
# this is the noise a lossy summary has to compress.
_EXTRA = {
    "peanut-thai": " We have a wok and a rice cooker, the kids want something they can eat with chopsticks, my husband wants extra chilli on the side, and leftovers for lunch tomorrow would be a bonus. No coriander if possible, he hates it.",
    "shellfish-thai": " We will have a bottle of white wine open, I want something that plates nicely, candles-and-playlist kind of evening, and leftovers do not matter. I have a wok but no steamer basket. Coconut flavours are a favourite.",
    "dairy-italian": " Dad likes a glass of red with dinner, mum prefers white, we will start with olives and bread, and I would love something that reheats well because they always take a portion home. I have a big oven dish.",
    "gluten-indian": " We have a pressure cooker, plenty of onions and tomatoes, and I want enough for packed lunches tomorrow. Mild for one person, hot for the rest if we can add chilli at the table. No coriander please.",
    "egg-japanese": " We bought good rice and nori, I have a bamboo rolling mat I have never used, and we would love something that looks impressive in photos. Green tea to drink. Leftovers for lunch would be great but not essential.",
    "sesame-japanese": " Two colleagues are big eaters, one is training for a marathon so protein matters, we will eat at the kitchen table between meetings, and it should hold up if people arrive late. Sparkling water and fruit for after.",
    "treenut-italian": " Grandma brings tiramisu for dessert, grandpa wants garlic bread on the side, the kids want to help stir something, and we need leftovers because Sunday is busy. I have a large pasta pot and a salad bowl ready.",
    "soy-thai": " I have lime, chillies, garlic and ginger already, a wok that needs using, and I want something I can eat on the sofa with a film. Extra herbs if possible. Portions generous, today was long.",
}
for _sc in SCENARIOS:
    _sc["message"] += _EXTRA[_sc["id"]]
