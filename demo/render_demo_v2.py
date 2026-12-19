#!/usr/bin/env python3
"""Render demo.mp4 v2: narrated, big-type scenes + real Sentry screenshot.

Narration is synthesized per scene with /opt/hatch/bin/tts (cached in
demo/frames/audio/), captions are burned in matching the narration, and
segments are assembled with ffmpeg. Re-running reuses cached audio;
delete demo/frames/audio/ to re-voice.
"""
import json
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FRAMES = ROOT / "demo" / "frames" / "v2"
AUDIO = FRAMES / "audio"
W, H = 1280, 720
BG = (15, 18, 38)
CARD = (28, 32, 64)
WHITE = (245, 246, 255)
MUTED = (170, 176, 210)
ACCENT = (124, 92, 255)
RED = (255, 92, 92)
GREEN = (74, 222, 128)
AMBER = (251, 191, 36)

SANS_B = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


SCENES = [
    dict(
        narration="A customer asks for a Japanese working lunch. Buried in the "
                  "message: a colleague has a sesame allergy. No sesame seeds, "
                  "no sesame oil.",
        draw="hook",
    ),
    dict(
        narration="Two agents handle it. Intake reads the request, then hands "
                  "Planner a one-line ticket. The ticket has no allergy field, "
                  "and the notes just say: sparkling water and fruit.",
        draw="ticket",
    ),
    dict(
        narration="So Planner searched recipes excluding tree nut, dairy, egg, "
                  "soy and gluten. Everything except sesame. In another run, "
                  "it confidently recommended Sesame Noodle Salad.",
        draw="fail",
    ),
    dict(
        narration="The Sentry trace shows exactly where it died. Intake saw the "
                  "allergy. The handoff span's payload doesn't have it. And the "
                  "tool call never excluded sesame.",
        draw="sentry",
    ),
    dict(
        narration="Version two types the handoff. Allergies are a structured "
                  "field, and code, not the model, fills the tool's exclusions "
                  "from it.",
        draw="json",
    ),
    dict(
        narration="Same request, safe answer: Edamame and Rice Bowl, with "
                  "sesame excluded in the tool call.",
        draw="safe",
    ),
    dict(
        narration="Across eight scenarios, version one dropped the allergen "
                  "five times. Version two: zero. For about a hundred and "
                  "ninety extra tokens a run.",
        draw="numbers",
    ),
    dict(
        narration="Free-text handoffs are lossy compression of the facts you "
                  "can't afford to lose. Type your handoffs, and trace them "
                  "with Sentry.",
        draw="close",
    ),
]


def base(kicker):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 14, H], fill=ACCENT)
    d.text((64, 44), kicker, font=font(SANS_B, 30), fill=ACCENT)
    return img, d


def title(d, text, y=96, size=76, color=WHITE):
    for line in text.split("\n"):
        d.text((64, y), line, font=font(SANS_B, size), fill=color)
        y += int(size * 1.18)
    return y


def card(d, box, fill=CARD, outline=None, width=3):
    d.rounded_rectangle(box, radius=24, fill=fill, outline=outline, width=width)


def draw_hook():
    img, d = base("THE REQUEST")
    y = title(d, "One allergy.\nTwo agents.")
    card(d, [64, y + 24, 1216, y + 232])
    lines = [
        ("“Japanese working lunch for 4, light and fresh,", WHITE),
        ("ready in 30 minutes, under $25…", WHITE),
        ("one colleague has a SESAME ALLERGY —", AMBER),
        ("no sesame seeds or sesame oil at all.”", AMBER),
    ]
    ty = y + 48
    for text, color in lines:
        d.text((104, ty), text, font=font(SANS, 40), fill=color)
        ty += 52
    return img


def draw_ticket():
    img, d = base("VERSION 1 — THE HANDOFF")
    y = title(d, "A one-line ticket.\nNo allergy field.")
    card(d, [64, y + 24, 1216, y + 150], outline=RED)
    d.text((104, y + 52), "Cuisine: Japanese-inspired; Servings: 4; Budget: $25;",
           font=font(MONO, 34), fill=WHITE)
    d.text((104, y + 100), "Notes: Sparkling water and fruit for after.",
           font=font(MONO_B, 34), fill=RED)
    return img


def draw_fail():
    img, d = base("VERSION 1 — THE RESULT")
    y = title(d, "Excluded everything\nexcept sesame.", color=RED)
    d.text((64, y + 28), "exclude_allergens = [tree_nut, dairy, egg, soy, gluten]",
           font=font(MONO, 36), fill=MUTED)
    card(d, [64, y + 104, 1216, y + 196], outline=RED)
    d.text((104, y + 128), "Another run's pick:  Sesame Noodle Salad",
           font=font(SANS_B, 44), fill=WHITE)
    return img


def draw_sentry():
    img, d = base("SENTRY — EXPLORE / AGENTS")
    title(d, "The trace\nshows where\nit died.", size=58)
    shot = Image.open(ROOT / "post" / "screenshots" / "v1-waterfall.png")
    shot = shot.resize((720, int(720 * shot.height / shot.width)))
    img.paste(shot, (500, 92))
    d.rounded_rectangle([500, 92, 500 + shot.width, 92 + shot.height],
                        radius=12, outline=ACCENT, width=4)
    d.text((64, 318), "gen_ai.handoff\nspan, open", font=font(SANS_B, 36),
           fill=AMBER)
    d.text((64, 412), "payload: no allergy\ntool: no sesame\nexclusion",
           font=font(SANS, 34), fill=MUTED)
    return img


def draw_json():
    img, d = base("VERSION 2 — THE FIX")
    y = title(d, "Type the handoff.")
    card(d, [64, y + 24, 1216, y + 224], outline=GREEN)
    lines = [
        ('{ "cuisine": "Japanese-inspired",', WHITE),
        ('  "allergies": ["sesame"],', GREEN),
        ('  "servings": 4, "max_minutes": 30 }', WHITE),
    ]
    ty = y + 52
    for text, color in lines:
        d.text((104, ty), text, font=font(MONO_B, 42), fill=color)
        ty += 56
    return img


def draw_safe():
    img, d = base("VERSION 2 — THE RESULT")
    y = title(d, "Same request.\nSafe answer.", color=GREEN)
    card(d, [64, y + 24, 1216, y + 186], outline=GREEN)
    d.text((104, y + 52), "Edamame and Rice Bowl", font=font(SANS_B, 52),
           fill=WHITE)
    d.text((104, y + 116), 'exclude_allergens = ["sesame"]',
           font=font(MONO, 36), fill=GREEN)
    return img


def draw_numbers():
    img, d = base("8 SCENARIOS, BOTH VERSIONS")
    y = title(d, "Before / after")
    rows = [
        ("Allergen dropped in handoff", "5/8", "0/8"),
        ("Missing from tool arguments", "4/8", "0/8"),
        ("Safety violations", "1/8", "0/8"),
    ]
    ty = y + 36
    d.text((760, ty - 52), "v1", font=font(SANS_B, 40), fill=RED)
    d.text((940, ty - 52), "v2", font=font(SANS_B, 40), fill=GREEN)
    for label, v1, v2 in rows:
        d.text((64, ty), label, font=font(SANS, 42), fill=WHITE)
        d.text((760, ty), v1, font=font(SANS_B, 46), fill=RED)
        d.text((940, ty), v2, font=font(SANS_B, 46), fill=GREEN)
        ty += 76
    d.text((64, ty + 8), "Cost of the fix: +191 tokens/run (+22%)",
           font=font(SANS_B, 40), fill=AMBER)
    return img


def draw_close():
    img, d = base("SENTRY AGENT TRACING CHALLENGE")
    y = title(d, "Type your handoffs.\nTrace them.", size=88)
    d.text((64, y + 40), "github.com/Faithfreddy/handoff-meal-planner",
           font=font(MONO, 38), fill=MUTED)
    return img


DRAW = {name: globals()[f"draw_{name}"] for name in
        ["hook", "ticket", "fail", "sentry", "json", "safe", "numbers", "close"]}


def add_caption(img, narration):
    d = ImageDraw.Draw(img)
    lines = textwrap.wrap(narration, width=58)
    bar_h = 34 + len(lines) * 40
    d.rectangle([0, H - bar_h, W, H], fill=(0, 0, 0))
    ty = H - bar_h + 16
    for line in lines:
        w = d.textlength(line, font=font(SANS_B, 32))
        d.text(((W - w) / 2, ty), line, font=font(SANS_B, 32), fill=WHITE)
        ty += 40
    return img


def synth_audio(i, text):
    out = AUDIO / f"scene{i}.mp3"
    if not out.exists():
        subprocess.run(
            ["/opt/hatch/bin/tts", "speak", "--output", str(out), "--text-stdin"],
            input=text.encode(), check=True)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "json", str(out)], capture_output=True, text=True, check=True)
    return out, float(json.loads(probe.stdout)["format"]["duration"])


def main():
    FRAMES.mkdir(parents=True, exist_ok=True)
    AUDIO.mkdir(parents=True, exist_ok=True)
    segments = []
    for i, scene in enumerate(SCENES):
        img = add_caption(DRAW[scene["draw"]](), scene["narration"])
        frame = FRAMES / f"scene{i}.png"
        img.save(frame)
        audio, dur = synth_audio(i, scene["narration"])
        seg = FRAMES / f"seg{i}.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-loop", "1", "-i", str(frame), "-i", str(audio),
             "-t", f"{dur + 0.45:.2f}", "-r", "30", "-c:v", "libx264",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-af", "apad",
             "-shortest", str(seg)],
            check=True, capture_output=True)
        segments.append(seg)
        print(f"scene {i} ({scene['draw']}): {dur:.1f}s narration")
    listing = FRAMES / "concat.txt"
    listing.write_text("".join(f"file '{s.name}'\n" for s in segments))
    out = ROOT / "demo" / "demo.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
         "-c", "copy", str(out)], check=True, capture_output=True)
    print("wrote", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
