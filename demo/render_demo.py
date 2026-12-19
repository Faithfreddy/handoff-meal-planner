#!/usr/bin/env python3
"""Render the demo video from the REAL captured runs in raw-v1/v2-sesame.txt.

Honesty notes (also burned into the video):
- Outputs are verbatim excerpts of demo_cli.py runs on 2026-12-18
  (v1 66.45s wall, v2 72.12s wall, local Qwen2.5-1.5B on CPU).
- Waiting time is edited out; those sections are labelled sped-up.
- The trace scene shows the offline-captured span envelopes
  (demo-span-proof.txt), NOT a Sentry screenshot: no DSN was configured
  when this was rendered. The same envelopes go to Sentry once
  SENTRY_DSN is set.
"""
import json
import os
import re
import subprocess
import textwrap

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
W, H = 1280, 720
BG = (13, 17, 23)
PANEL = (22, 27, 34)
FG = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
AMBER = (210, 153, 34)
BLUE = (88, 166, 255)
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def parse_raw(name):
    text = open(os.path.join(HERE, name), encoding="utf-8").read()
    def section(start, end=None):
        m = re.search(re.escape(start) + r"\n(.*?)" + (re.escape(end) if end else r"\Z"),
                      text, re.S)
        return m.group(1).strip() if m else ""
    metrics = json.loads(section("--- metrics ---", "conversation_id:"))
    return {
        "message": section("--- customer message ---", "--- handoff brief"),
        "brief": section("--- handoff brief", "--- tool exclude_allergens ---").split("\n", 1)[-1].strip()
                 if False else re.search(r"--- handoff brief \(\w+\) ---\n(.*?)\n\n--- tool", text, re.S).group(1).strip(),
        "exclude": section("--- tool exclude_allergens ---", "--- answer ---"),
        "answer": section("--- answer ---", "--- metrics ---"),
        "metrics": metrics,
        "conv": re.search(r"conversation_id: (\S+)", text).group(1),
        "started": re.search(r"run started (\S+)", text).group(1),
    }


V1 = parse_raw("raw-v1-sesame.txt")
V2 = parse_raw("raw-v2-sesame.txt")
EVAL = json.load(open(os.path.join(ROOT, "runs", "eval-main.json")))["summary"]
SPAN_PROOF = open(os.path.join(HERE, "demo-span-proof.txt"), encoding="utf-8").read()


def wrap(draw, text, fnt, max_w):
    lines = []
    for para in text.split("\n"):
        if not para:
            lines.append("")
            continue
        # character-aware wrap by pixel width
        words, cur = para.split(), ""
        for word in words:
            trial = f"{cur} {word}".strip()
            if draw.textlength(trial, font=fnt) <= max_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines


def scene(title, caption, blocks, accent=BLUE):
    """blocks: list of (text, color, font_size, bold, mono)"""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 64], fill=PANEL)
    d.ellipse([24, 24, 40, 40], fill=RED)
    d.ellipse([52, 24, 68, 40], fill=AMBER)
    d.ellipse([80, 24, 96, 40], fill=GREEN)
    d.text((120, 18), title, font=font(SANS_B, 26), fill=FG)
    d.rectangle([0, 64, W, 68], fill=accent)
    y = 92
    for text, color, size, bold, mono in blocks:
        fnt = font(MONO_B if bold else MONO, size) if mono else font(SANS_B if bold else SANS, size)
        for line in wrap(d, text, fnt, W - 110):
            if y > H - 130:
                break
            d.text((55, y), line, font=fnt, fill=color)
            y += size + 9
        y += 12
    # caption bar
    d.rectangle([0, H - 92, W, H], fill=(0, 0, 0))
    cap_font = font(SANS_B, 25)
    lines = wrap(d, caption, cap_font, W - 110)[:2]
    cy = H - 80 if len(lines) == 2 else H - 62
    for line in lines:
        d.text((55, cy), line, font=cap_font, fill=(255, 255, 255))
        cy += 34
    return img


def build_scenes():
    msg = V1["message"]
    scenes = []

    scenes.append((10, scene(
        "The Handoff Ate the Allergy — setup",
        "Two agents: Intake reads the message, Planner picks the dish. They only talk through a handoff brief.",
        [("Customer message (real scenario input):", MUTED, 22, False, False),
         (msg, FG, 25, False, False),
         ("Buried in the middle: \"One colleague has a sesame allergy, so no sesame seeds or sesame oil at all.\"",
          AMBER, 25, True, False)],
    )))

    scenes.append((8, scene(
        "v1 — free-text ticket handoff",
        f"Real run {V1['started']} on local Qwen2.5-1.5B. Waiting edited out (sped up): actual wall time {V1['metrics']['wall_s']}s.",
        [("$ python demo_cli.py --version v1 --scenario sesame-japanese", GREEN, 25, True, True),
         ("IntakeAgent  ->  one-line ticket  ->  PlannerAgent", FG, 25, False, True),
         ("Planner searches recipes with a tool call, then answers.", MUTED, 24, False, False),
         ("[ model running on CPU — waiting time sped up / edited ]", AMBER, 24, True, True)],
        accent=AMBER,
    )))

    scenes.append((15, scene(
        "v1 output — the allergy never crossed",
        "Every agent did its job. The ticket had no allergy field, so sesame lost to sparkling water and fruit.",
        [("--- handoff brief (v1) ---", MUTED, 22, False, True),
         (V1["brief"], FG, 24, False, True),
         (f"--- tool exclude_allergens ---\n{V1['exclude']}", RED, 24, True, True),
         ("--- answer ---", MUTED, 22, False, True),
         (V1["answer"].split("\n")[0], RED, 34, True, False),
         (" ".join(V1["answer"].split("\n")[1:])[:220] + "…", FG, 22, False, False)],
        accent=RED,
    )))

    # v1 trace tree, trimmed from the real captured envelopes
    tree_lines = []
    for line in SPAN_PROOF.splitlines():
        if V1["conv"] in line:
            tree_lines.append(re.sub(r"\s*conv=\S+", "", line))
    scenes.append((16, scene(
        "The trace — where the information died",
        "Offline-captured span envelopes (no DSN yet — not a Sentry screenshot). Same spans go to Sentry with SENTRY_DSN set.",
        [("Intake input contained the allergy  ->  handoff payload did not  ->  tool args excluded nothing",
          AMBER, 23, True, False),
         ("\n".join(tree_lines), FG, 19, False, True)],
        accent=AMBER,
    )))

    scenes.append((16, scene(
        "v2 — typed JSON handoff + code enforcement",
        f"Same message, real run {V2['started']}, waiting edited out (sped up): actual wall time {V2['metrics']['wall_s']}s.",
        [("$ python demo_cli.py --version v2 --scenario sesame-japanese", GREEN, 25, True, True),
         ("--- handoff brief (v2) ---", MUTED, 22, False, True),
         (V2["brief"][:340] + "…", FG, 21, False, True),
         (f"--- tool exclude_allergens ---\n{V2['exclude']}   (filled from the schema in code)", GREEN, 24, True, True),
         ("--- answer ---", MUTED, 22, False, True),
         (V2["answer"].split("\n")[0], GREEN, 34, True, False)],
        accent=GREEN,
    )))

    v1s, v2s = EVAL["v1"], EVAL["v2"]
    scenes.append((13, scene(
        "Before / after — 8 scenarios, real eval runs",
        "Free-text handoffs are lossy compression of exactly the facts you can't afford to lose. Type your handoffs, and trace them.",
        [(f"Allergen dropped in handoff:      v1 {v1s['allergen_dropped_in_handoff']}/8    ->    v2 {v2s['allergen_dropped_in_handoff']}/8", FG, 27, True, True),
         (f"Missing from tool arguments:      v1 {v1s['allergen_missing_from_tool_args']}/8    ->    v2 {v2s['allergen_missing_from_tool_args']}/8", FG, 27, True, True),
         (f"Safety violations:                v1 {v1s['violations']}/8    ->    v2 {v2s['violations']}/8", FG, 27, True, True),
         (f"Avg tokens per run:               v1 {v1s['avg_total_tokens']:.0f}      ->    v2 {v2s['avg_total_tokens']:.0f}  (the fix costs ~191 tokens)", FG, 27, True, True),
         ("Model: Qwen2.5-1.5B-Instruct, local llama.cpp. Tracing: sentry-sdk manual gen_ai spans.", MUTED, 22, False, False)],
        accent=GREEN,
    )))
    return scenes


def main():
    scenes = build_scenes()
    frames_dir = os.path.join(HERE, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    concat = []
    for i, (dur, img) in enumerate(scenes):
        path = os.path.join(frames_dir, f"scene{i}.png")
        img.save(path)
        concat.append(f"file '{path}'\nduration {dur}")
    concat.append(f"file '{os.path.join(frames_dir, f'scene{len(scenes)-1}.png')}'")
    list_path = os.path.join(frames_dir, "concat.txt")
    open(list_path, "w").write("\n".join(concat) + "\n")
    out = os.path.join(HERE, "demo.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_path,
        "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "20",
        "-preset", "medium", "-c:a", "aac", "-t", str(sum(d for d, _ in scenes)), out,
    ], check=True, capture_output=True, text=True)
    total = sum(d for d, _ in scenes)
    print(f"wrote {out} scenes={len(scenes)} nominal_duration={total}s "
          f"size={os.path.getsize(out)} bytes")


if __name__ == "__main__":
    main()
