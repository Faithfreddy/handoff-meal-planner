# Demo script (~90 seconds)

1. **The setup (10s)** — Show the customer message on screen: a normal,
   chatty dinner request with a severe peanut allergy buried in the middle.
   "Two agents handle this: Intake reads it, Planner picks the dish. They
   only talk through a handoff brief."

2. **v1 fails (25s)** — Run `python demo_cli.py --version v1 --scenario peanut-thai`
   (or the failing scenario from the eval). Point at the ticket brief:
   cuisine, servings, budget, time, spice, six words of notes — and where
   the allergy went. Then the answer: the dish it confidently picked.

3. **The trace (25s)** — Switch to Sentry, Explore → Agents → the v1
   conversation. Walk the waterfall: Intake chat span (input contains the
   allergy) → handoff span (payload doesn't) → Planner chat span →
   `search_recipes` tool span (no exclusion in the arguments) → final
   answer. "Every agent did its job. The information died in the handoff,
   and the trace is the only place you can see that."

4. **v2 fix (20s)** — Same message, `--version v2`. Structured JSON
   handoff with an `allergies` field; tool arguments now exclude the
   allergen because code fills them from the schema, not the model.
   Show the safe pick and the before/after numbers table.

5. **Close (10s)** — "Free-text handoffs are lossy compression of exactly
   the facts you can't afford to lose. Type your handoffs, and trace them
   so you can prove what crossed the boundary."
