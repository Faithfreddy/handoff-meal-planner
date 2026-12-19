# The Handoff Ate the Allergy

A two-agent meal planner traced with Sentry Agent Tracing, built for the
Sentry Agent Tracing Challenge (Dec 9–27, 2026).

**IntakeAgent** reads the customer's message and hands off to
**PlannerAgent**, which searches a recipe database (tool call) and picks
a dish. Two handoff designs ship side by side:

- **v1** — Intake fills a one-line ticket (cuisine/servings/budget/time/spice + 6-word notes)
  to save tokens. The Planner only ever sees that summary.
- **v2** — Intake extracts a typed, validated JSON handoff. Allergies are
  a structured field, the tool's `exclude_allergens` argument is filled
  from it in code, and a deterministic guard retries extraction if the
  raw message mentions an allergy the schema missed.

## Stack

- Model: Qwen2.5-1.5B-Instruct (open-weight, Q4_K_M GGUF) served locally
  by llama.cpp behind an OpenAI-compatible endpoint. No API key needed.
  Any OpenAI-compatible provider works via env vars (below).
- Tracing: `sentry-sdk` 3.1.0, manual `gen_ai` spans
  (`gen_ai.invoke_agent`, `gen_ai.chat`, `gen_ai.execute_tool`,
  `gen_ai.handoff`) with real token usage from the model server,
  plus `set_conversation_id` so runs group in Conversations.
- Harness: plain Python, no framework. Recipe tool over a local dataset
  with explicit allergen data, so violations are checkable exactly.

## Run it

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
pip install llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu

# download the model (~1.1 GB)
mkdir -p models && curl -L -o models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf

python model_server.py &          # http://127.0.0.1:8080/v1
python demo_cli.py --version v1   # watch the handoff
python demo_cli.py --version v2
python demo_web.py                # http://127.0.0.1:8765
python eval.py                    # 8 scenarios x v1/v2, real metrics
python tests/test_agent.py
```

## Sentry

```bash
export SENTRY_DSN="https://<key>@<org>.ingest.sentry.io/<project>"
python eval.py
```

Traces land in **Explore → Agents** (Conversations / Traces / LLM Calls).
Without `SENTRY_DSN`, envelopes are captured locally to
`runs/captured_envelopes.jsonl` so span emission can be inspected offline.

## Swap the model

```bash
export LLM_BASE_URL="https://api.example.com/v1"
export LLM_API_KEY="..."
export LLM_MODEL="model-name"
```

## Demo video

`demo/demo.mp4` (78s, 1280×720) shows the sesame scenario end to end:
v1 drops the allergy in the handoff and recommends Sesame Noodle Salad;
v2 keeps `allergies: ["sesame"]`, excludes it in the tool call, and picks
a safe dish. Outputs are verbatim excerpts of real runs
(`demo/raw-v1-sesame.txt`, `demo/raw-v2-sesame.txt`, 2026-12-18, local
Qwen2.5-1.5B); waiting time is edited out and labelled sped-up in the
video. The trace scene shows offline-captured span envelopes
(`demo/demo-span-proof.txt`), not a Sentry screenshot — no DSN was
configured when it was rendered. Re-render with
`python3 demo/render_demo.py` (needs Pillow + ffmpeg).

## Layout

- `handoff_agent/agent.py` — intake, handoff, planner (v1/v2)
- `handoff_agent/llm.py` — model calls wrapped in `gen_ai.chat` spans
- `handoff_agent/tools.py` — recipe dataset + `search_recipes` tool span
- `handoff_agent/tracing.py` — Sentry init + offline capture transport
- `handoff_agent/scenarios.py` — 8 eval scenarios, one buried allergen each
- `eval.py` — before/after metrics from real runs
- `runs/` — eval results (summary JSON/logs; large `.jsonl` captures gitignored)
- `demo/` — demo video, raw run outputs, span proof, render script
- `post/DEV_POST_DRAFT.md` — DEV submission draft
