---
title: "My two-agent meal planner lost the allergy in the handoff. Sentry traces showed me exactly where."
published: false
tags: devchallenge, sentrychallenge
cover_image: https://raw.githubusercontent.com/Faithfreddy/handoff-meal-planner/main/post/cover.png
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*

## What I Built

A two-agent meal planner. **IntakeAgent** reads the customer's message —
the kind of chatty, detail-filled request real people write — and hands
off to **PlannerAgent**, which searches a recipe database with a tool
call and picks a dish.

The model is **Qwen2.5-1.5B-Instruct** (open-weight, Q4_K_M GGUF)
running locally via llama.cpp behind an OpenAI-compatible endpoint, so
the whole thing runs with zero API keys. The harness is plain Python, no
framework. The recipe tool searches a local dataset where every recipe
carries explicit allergen data, so a safety violation is checkable
exactly, not a matter of opinion.

The interesting part is the handoff. Version 1, the design I started
with, had Intake fill in a one-line ticket for the Planner:

```
Cuisine: Thai; Servings: 4; Budget: $30; Max minutes: 40; Spice: medium; Notes: <6 words>
```

Tidy, cheap, and — as the traces showed — quietly dangerous. The ticket
has no field for allergies. Whether a customer's severe peanut allergy
reached the Planner depended on whether it won one of the six words in
Notes against the wok, the wine and the leftovers.

## Demo

{% youtube UxtxggOtgI4 %}

84 seconds, split-screen: the real-world story on top (a sesame allergy
lost between the order and the kitchen), the actual system underneath —
the v1 sesame failure in the terminal, the Sentry trace waterfall
showing where the allergy died, then the v2 fix. Model waiting time is
edited out and labelled on screen.
([MP4 on GitHub](https://github.com/Faithfreddy/handoff-meal-planner/blob/main/demo/demo.mp4) if the embed doesn't load.)

Try it yourself: `python demo_cli.py --version v1` then `--version v2`,
or `python demo_web.py` for a small web UI.

## Code

[github.com/Faithfreddy/handoff-meal-planner](https://github.com/Faithfreddy/handoff-meal-planner)

## How I Traced My Agent with Sentry

The local model server isn't a vendor SDK Sentry auto-instruments, so I
used manual instrumentation with `sentry-sdk` 3.1.0, following Sentry's
documented `gen_ai` attribute conventions. Every run is one trace:

```
invoke_agent MealPlanner            gen_ai.invoke_agent
├── invoke_agent IntakeAgent        gen_ai.invoke_agent
│   └── chat qwen2.5-1.5b-instruct  gen_ai.chat (real token usage)
├── handoff IntakeAgent -> PlannerAgent   gen_ai.handoff (payload attached)
└── invoke_agent PlannerAgent       gen_ai.invoke_agent
    ├── chat qwen2.5-1.5b-instruct  gen_ai.chat
    ├── execute_tool search_recipes gen_ai.execute_tool (args + result)
    └── chat qwen2.5-1.5b-instruct  gen_ai.chat
```

Model spans carry `gen_ai.usage.input_tokens` / `output_tokens` straight
from the model server, plus input/output messages in Sentry's
`{role, parts}` format. The handoff gets its own span with the exact
payload that crossed the boundary — that span is the whole story of this
post. I call `sentry_sdk.ai.set_conversation_id()` per run and stamp
`gen_ai.conversation.id` on every span, so runs group in **Conversations**
and I can diff a v1 run against a v2 run side by side. Runs are tagged
`handoff.version=v1|v2`.

One setup note: with no `SENTRY_DSN` set, the app captures envelopes
locally so I could verify span emission offline before wiring up Sentry.
Setting the DSN switches the same code live — no other changes.

![Sentry Explore → Agents, Conversations list with v1/v2 runs](https://raw.githubusercontent.com/Faithfreddy/handoff-meal-planner/main/post/screenshots/conversations.png)

## What the Traces Showed

I ran 8 scenarios through both versions. Each buries one critical
allergen constraint (peanut, shellfish, dairy, gluten, egg, sesame, tree
nut, soy) inside an otherwise ordinary, detail-filled request.

### 1. How the agent performs

| Metric (avg per run, 8 scenarios) | v1 ticket | v2 structured |
|---|---|---|
| Total tokens | 872 | 1,063 |
| Wall time | 73s | 82s |
| Model calls | 3.0 | 3.0 |
| Tool calls | 1.38 | 1.0 |

Latency is CPU-bound local inference on a small VM, so treat wall time
as indicative; token counts are the portable number. Cost is $0 local —
Sentry's estimated-cost view has no price for a local model, which is
itself a useful thing to see in the dashboard.

### 2. What went wrong

In v1, the allergen was **dropped in the handoff in 5 of 8 runs** and
**missing from the tool arguments in 4 of 8**. Most of those runs still
ended safely by luck. One didn't:

> Customer: "…One colleague has a sesame allergy, so no sesame seeds or
> sesame oil at all…"
>
> Handoff ticket: `Cuisine: Japanese-inspired; Servings: 4; Budget: $25;
> Max minutes: 30; Spice: mild; Notes: Sparkling water and fruit for after.`
>
> Tool call: `search_recipes(exclude_allergens=["tree_nut"])` — the
> Planner guessed an exclusion; it guessed the wrong one.
>
> Answer: **Sesame Noodle Salad**, recommended confidently, with a
> paragraph explaining how well it fit the brief.

The trace made the failure mode unmistakable: no agent crashed, no tool
errored, every span is green. Intake read the allergy. The Planner
planned sensibly *from what it was given*. The information died in the
handoff — a lossy, free-text compression of exactly the fact that
couldn't afford to be lost. Without the handoff span carrying its
payload, I'd have been guessing which agent to blame.

![v1 trace waterfall in Sentry, gen_ai.handoff span open](https://raw.githubusercontent.com/Faithfreddy/handoff-meal-planner/main/post/screenshots/v1-waterfall.png)

### 3. How I fixed it

Version 2 replaces the ticket with a typed JSON handoff:

```json
{"cuisine": "Thai", "servings": 4, "max_minutes": 40, "budget_usd": 30,
 "allergies": ["peanut"], "notes": "rice dishes, wok, chopsticks"}
```

Three layers, because one wasn't enough:

1. **Schema**: allergies are a structured field with a fixed vocabulary,
   not six spare words in Notes.
2. **Code enforcement**: the tool's `exclude_allergens` argument is
   filled from the schema in code. The Planner model can add exclusions,
   never remove the structured ones.
3. **Deterministic guard**: if the raw message mentions an allergy but
   the extracted list is empty, extraction retries once with a reminder.

Same 8 scenarios on v2: allergen dropped **0/8**, missing from tool
arguments **0/8**, violations **0/8** — including the sesame lunch,
which now correctly lands on Edamame and Rice Bowl. The fix costs
about **+191 tokens per run** (+22%). The traces let me price the
safety fix exactly; it's cheap insurance.

![v2 trace in Sentry, handoff span open](https://raw.githubusercontent.com/Faithfreddy/handoff-meal-planner/main/post/screenshots/v2-trace.png)

## Traces and Screenshots

The screenshots above are from live runs sent to Sentry (project
`handoff-meal-planner`, Explore → Agents → Conversations). The v1 sesame
run is conversation `conv_07c610dcdb87` (663 tokens; handoff Notes only
"Sparkling water and fruit for after"; tool excluded tree_nut, dairy, egg,
soy and gluten — not sesame). The v2 run of the same request is
`conv_9810d9fdc5dd` (930 tokens; `"allergies": ["sesame"]` in the handoff
and the tool arguments; safe pick, Edamame and Rice Bowl).

## Bonus

- **Conversations**: every run is a conversation; v1 and v2 runs of the
  same scenario sit side by side, so the diff between "allergy present
  in intake input, absent in handoff" and the fixed run is one click.
- **Broken tool calls**: the traces also caught `search_recipes`
  returning empty — Intake sometimes wrote `Max minutes: 1` for "about
  an hour", and one cuisine came through as "Japanese-inspired", which
  matched nothing. The Planner then invented dishes that weren't in
  the results. That led to a second fix: retry the tool with relaxed
  filters on empty results, and reject any pick that isn't verbatim in
  the results. v1 averaged 1.38 tool calls per run because of those
  retries; v2's cleaner briefs needed exactly 1.0.
- **Wasted tokens**: the fix isn't free — structured extraction costs
  ~191 extra tokens per run. The traces priced the safety fix; it's
  cheap insurance.
