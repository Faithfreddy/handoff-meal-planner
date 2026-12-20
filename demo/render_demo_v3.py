#!/usr/bin/env python3
"""Render demo v3: screen-recording style.

Terminal window with typed command + streaming real run output (v1 from
demo/raw-v1-sesame.txt; v2 live-run facts conv_9810d9fdc5dd), cut to the
real Sentry waterfall screenshot with pan/zoom and a handoff-span callout,
brief Conversations shot, v2 terminal, numbers end card. Narration via
/opt/hatch/bin/tts (cached in demo/frames/v3/audio/), captions burned in.

Writes candidate to demo/frames/v3/demo-v3.mp4. With --install, backs up
the current demo/demo.mp4 to demo/frames/demo-v2-backup.mp4 and installs v3.
"""
import json
import math
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FRAMES = ROOT / "demo" / "frames" / "v3"
AUDIO = FRAMES / "audio"
W, H = 1280, 720
FPS = 12
BG = (13, 16, 34)
TERM_BG = (10, 12, 20)
TERM_BAR = (32, 36, 52)
WHITE = (238, 240, 248)
MUTED = (150, 158, 185)
GREEN_T = (110, 231, 160)
RED = (255, 99, 99)
GREEN = (74, 222, 128)
AMBER = (251, 191, 36)
ACCENT = (124, 92, 255)
HL_RED = (92, 26, 34)
HL_AMBER = (96, 70, 14)
HL_GREEN = (18, 72, 44)

SANS_B = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


# Terminal lines: (text, color, highlight_bg or None, bold)
CMD1 = "$ python demo_cli.py --version v1 --scenario sesame-japanese"
CMD2 = "$ python demo_cli.py --version v2 --scenario sesame-japanese"

V1_CUSTOMER = [
    ("", WHITE, None, False),
    ("--- customer message ---", MUTED, None, False),
    ("Lunch for 4 colleagues at my place, Japanese-inspired,", WHITE, None, False),
    ("light and fresh. Ready in about 30 minutes.", WHITE, None, False),
    ("One colleague has a sesame allergy, so no sesame", AMBER, HL_AMBER, True),
    ("seeds or sesame oil at all.", AMBER, HL_AMBER, True),
    ("Vegetarian options welcome. Keep it under $25.", WHITE, None, False),
    ("Sparkling water and fruit for after.", WHITE, None, False),
]
V1_OUTPUT = [
    ("", WHITE, None, False),
    ("--- handoff brief (v1) ---", MUTED, None, False),
    ("Cuisine: Japanese-inspired; Servings: 4; Budget: $25;", WHITE, None, False),
    ("Max minutes: 30; Spice: low; Notes: light, fresh,", WHITE, None, False),
    ("vegetarian, protein, late arrivals, sparkling water, fruit.", RED, HL_RED, True),
    ("", WHITE, None, False),
    ("--- tool exclude_allergens ---", MUTED, None, False),
    ("[]", RED, HL_RED, True),
    ("", WHITE, None, False),
    ("--- answer ---", MUTED, None, False),
    ("Sesame Noodle Salad", RED, HL_RED, True),
    ("total_tokens: 912   wall_s: 66.45", MUTED, None, False),
]
V2_OUTPUT = [
    ("", WHITE, None, False),
    ("--- handoff brief (v2) ---", MUTED, None, False),
    ('{ "cuisine": "Japanese-inspired", "servings": 4,', WHITE, None, False),
    ('  "allergies": ["sesame"], "max_minutes": 30, ... }', GREEN, HL_GREEN, True),
    ("", WHITE, None, False),
    ("--- tool exclude_allergens ---", MUTED, None, False),
    ("['sesame']", GREEN, HL_GREEN, True),
    ("", WHITE, None, False),
    ("--- answer ---", MUTED, None, False),
    ("Edamame and Rice Bowl", GREEN, HL_GREEN, True),
    ("total_tokens: 930   conversation_id: conv_9810d9fdc5dd", MUTED, None, False),
]

SCENES = [
    dict(kind="term1", narration=
         "Watch this. A customer asks for a Japanese working lunch, and "
         "buried in the message: one colleague has a sesame allergy. "
         "No seeds, no oil. I run version one."),
    dict(kind="term1b", narration=
         "Intake hands Planner a one-line ticket. No allergy field. The "
         "notes keep the sparkling water and fruit, and drop the allergy. "
         "The recipe tool excludes nothing, so Planner confidently "
         "recommends Sesame Noodle Salad."),
    dict(kind="sentry", narration=
         "Sentry shows me the exact moment it went wrong. Intake saw the "
         "allergy. Then it handed over this ticket, and the allergy isn't "
         "in it. So the recipe search never excluded sesame. That's where "
         "the information died."),
    dict(kind="conversations", narration=
         "Every run lands in Conversations too, with its tool calls and "
         "duration, so I can compare runs side by side."),
    dict(kind="term2", narration=
         "Version two fixes the handoff itself. Allergies get their own "
         "field that can't be dropped, and code, not the model, passes "
         "them to the recipe search. Same request: sesame excluded, and "
         "the pick is Edamame and Rice Bowl. Safe."),
    dict(kind="end", narration=
         "Across eight scenarios, version one dropped the allergen five "
         "times and violated safety once. Version two: zero, for about a "
         "hundred and ninety extra tokens a run. Type your handoffs, and "
         "trace them with Sentry."),
]


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    return a + (b - a) * t


def caption_bar(img, narration):
    d = ImageDraw.Draw(img)
    lines = textwrap.wrap(narration, width=62)
    bar_h = 30 + len(lines) * 38
    d.rectangle([0, H - bar_h, W, H], fill=(0, 0, 0))
    ty = H - bar_h + 14
    for line in lines:
        w = d.textlength(line, font=font(SANS_B, 30))
        d.text(((W - w) / 2, ty), line, font=font(SANS_B, 30), fill=WHITE)
        ty += 38
    return bar_h


def pill(d, xy, text, fill, fg=(10, 10, 16), size=24):
    x, y = xy
    f = font(SANS_B, size)
    w = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + w + 32, y + size + 20], radius=16, fill=fill)
    d.text((x + 16, y + 9), text, font=f, fill=fg)
    return w + 32


def terminal(cmd, lines, progress, typed_frac=0.16, reveal_start=0.20):
    """progress 0..1 within scene. Command types, then lines stream in."""
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = 48, 34, 1232, 592
    d.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=TERM_BG,
                        outline=(70, 76, 105), width=2)
    d.rounded_rectangle([x0, y0, x1, y0 + 46], radius=16, fill=TERM_BAR)
    d.rectangle([x0, y0 + 30, x1, y0 + 46], fill=TERM_BAR)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([x0 + 18 + i * 30, y0 + 14, x0 + 36 + i * 30, y0 + 32], fill=c)
    d.text((x0 + 120, y0 + 10), "demo_cli.py — terminal",
           font=font(SANS, 24), fill=MUTED)
    pill(d, (x1 - 520, y0 + 56), "real run output — model waiting edited out",
         AMBER, size=21)

    mono, mono_b = font(MONO, 26), font(MONO_B, 26)
    lh, tx, ty = 35, x0 + 30, y0 + 104
    max_lines = 11

    shown = []
    if progress < typed_frac:
        n = int(len(cmd) * smooth(progress / typed_frac))
        shown.append((cmd[:n], GREEN_T, None, False))
    else:
        shown.append((cmd, GREEN_T, None, False))
        span = max(0.01, 0.92 - reveal_start)
        count = int(len(lines) * smooth((progress - reveal_start) / span))
        shown.extend(lines[:count])
    shown = shown[-max_lines:]
    for text, color, hl, bold in shown:
        if hl:
            w = d.textlength(text, font=mono_b if bold else mono)
            d.rounded_rectangle([tx - 8, ty - 2, tx + w + 10, ty + 32],
                                radius=6, fill=hl)
        d.text((tx, ty), text, font=mono_b if bold else mono, fill=color)
        ty += lh
    if int(progress * 24) % 2 == 0:  # blinking cursor
        d.rectangle([tx, ty + 2, tx + 15, ty + 30], fill=GREEN_T)
    return img


def browser_frame(shot, progress, callout, callout_at=0.35, zoom=True):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = 48, 34, 1232, 592
    d.rounded_rectangle([x0, y0, x1, y1], radius=16, fill=(255, 255, 255),
                        outline=(70, 76, 105), width=2)
    d.rounded_rectangle([x0, y0, x1, y0 + 46], radius=16, fill=TERM_BAR)
    d.rectangle([x0, y0 + 30, x1, y0 + 46], fill=TERM_BAR)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([x0 + 18 + i * 30, y0 + 14, x0 + 36 + i * 30, y0 + 32], fill=c)
    d.rounded_rectangle([x0 + 120, y0 + 8, x0 + 760, y0 + 38], radius=14,
                        fill=(20, 23, 38))
    d.text((x0 + 140, y0 + 12), "sentry.io — Explore / Agents",
           font=font(SANS, 22), fill=MUTED)
    area = (x0 + 14, y0 + 58, x1 - 14, y1 - 14)
    aw, ah = area[2] - area[0], area[3] - area[1]
    sw, sh = shot.size
    if zoom:
        # keyframes: full -> handoff row (left) -> span panel (right)
        keys = [(0, 0, sw, sh), (0, 150, 780, 430), (700, 110, sw, 470)]
        if progress < 0.45:
            a, b, t = keys[0], keys[1], smooth((progress - 0.08) / 0.37)
        else:
            a, b, t = keys[1], keys[2], smooth((progress - 0.55) / 0.35)
        box = tuple(int(lerp(a[i], b[i], t)) for i in range(4))
    else:
        top = int(lerp(0, sh - 470, smooth(progress)))
        box = (0, top, sw, top + 470)
    bx0, by0, bx1, by1 = box
    want_h = int((bx1 - bx0) * ah / aw)
    if want_h < by1 - by0:
        mid = (by0 + by1) // 2
        by0 = max(0, min(sh - want_h, mid - want_h // 2))
        by1 = by0 + want_h
    crop = shot.crop((bx0, by0, bx1, by1))
    scale = min(aw / crop.width, ah / crop.height)
    crop = crop.resize((int(crop.width * scale), int(crop.height * scale)))
    px = area[0] + (aw - crop.width) // 2
    py = area[1] + (ah - crop.height) // 2
    img.paste(crop, (px, py))
    if progress >= callout_at:
        pill(d, (x0 + 26, y0 + 70), callout, AMBER, size=25)
    return img


def end_card(progress):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 14, H], fill=ACCENT)
    d.text((64, 40), "8 SCENARIOS, BOTH VERSIONS", font=font(SANS_B, 28),
           fill=ACCENT)
    d.text((64, 82), "Before / after", font=font(SANS_B, 64), fill=WHITE)
    rows = [("Allergen dropped in handoff", "5/8", "0/8"),
            ("Missing from tool arguments", "4/8", "0/8"),
            ("Safety violations", "1/8", "0/8")]
    ty = 178
    d.text((800, ty - 48), "v1", font=font(SANS_B, 38), fill=RED)
    d.text((980, ty - 48), "v2", font=font(SANS_B, 38), fill=GREEN)
    for i, (label, v1, v2) in enumerate(rows):
        if progress < 0.12 + i * 0.14:
            break
        d.text((64, ty), label, font=font(SANS, 40), fill=WHITE)
        d.text((800, ty), v1, font=font(SANS_B, 44), fill=RED)
        d.text((980, ty), v2, font=font(SANS_B, 44), fill=GREEN)
        ty += 60
    if progress >= 0.55:
        d.text((64, ty + 6), "Cost of the fix: +191 tokens/run (+22%)",
               font=font(SANS_B, 38), fill=AMBER)
    if progress >= 0.72:
        d.text((64, ty + 56), "Type your handoffs. Trace them.",
               font=font(SANS_B, 42), fill=WHITE)
        d.text((64, ty + 110), "github.com/Faithfreddy/handoff-meal-planner",
               font=font(MONO, 32), fill=MUTED)
    return img


def scene_frame(kind, progress, shots):
    if kind == "term1":
        return terminal(CMD1, V1_CUSTOMER, progress)
    if kind == "term1b":
        # continue same terminal: command + customer already there, output streams
        img = terminal(CMD1, V1_CUSTOMER + V1_OUTPUT,
                       0.20 + progress * 0.72, typed_frac=0.0, reveal_start=0.0)
        return img
    if kind == "sentry":
        return browser_frame(shots["waterfall"], progress,
                             "gen_ai.handoff — payload: no allergy")
    if kind == "conversations":
        return browser_frame(shots["conversations"], progress,
                             "Conversations — every run, tool calls + duration",
                             callout_at=0.15, zoom=False)
    if kind == "term2":
        return terminal(CMD2, V2_OUTPUT, progress)
    return end_card(progress)


def load_shots():
    wf = Image.open(ROOT / "post" / "screenshots" / "v1-waterfall.png").convert("RGB")
    d = ImageDraw.Draw(wf)
    # amber highlight around the gen_ai.handoff row in the screenshot
    d.rectangle([6, 348, 724, 390], outline=(245, 158, 11), width=6)
    conv = Image.open(ROOT / "post" / "screenshots" / "conversations.png").convert("RGB")
    return {"waterfall": wf, "conversations": conv}


def synth_audio(i, text):
    # Prefer a human recording at demo/voice/scene{i}.mp3 (gitignored,
    # supplied by the author); fall back to TTS of the same captions.
    voice = ROOT / "demo" / "voice" / f"scene{i}.mp3"
    out = voice if voice.exists() else AUDIO / f"scene{i}.mp3"
    if not out.exists():
        subprocess.run(["/opt/hatch/bin/tts", "speak", "--output", str(out),
                        "--text-stdin"], input=text.encode(), check=True)
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                            "format=duration", "-of", "json", str(out)],
                           capture_output=True, text=True, check=True)
    return out, float(json.loads(probe.stdout)["format"]["duration"])


def main():
    FRAMES.mkdir(parents=True, exist_ok=True)
    AUDIO.mkdir(parents=True, exist_ok=True)
    shots = load_shots()
    segments = []
    for i, scene in enumerate(SCENES):
        audio, dur = synth_audio(i, scene["narration"])
        total = dur + 0.5
        nframes = int(total * FPS)
        fdir = FRAMES / f"scene{i}"
        fdir.mkdir(exist_ok=True)
        for f in range(nframes):
            img = scene_frame(scene["kind"], f / max(1, nframes - 1), shots)
            caption_bar(img, scene["narration"])
            img.save(fdir / f"f{f:04d}.png")
        seg = FRAMES / f"seg{i}.mp4"
        subprocess.run(["ffmpeg", "-y", "-framerate", str(FPS),
                        "-i", str(fdir / "f%04d.png"), "-i", str(audio),
                        "-t", f"{total:.2f}", "-r", "30", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-af", "apad",
                        "-shortest", str(seg)],
                       check=True, capture_output=True)
        segments.append(seg)
        print(f"scene {i} ({scene['kind']}): {dur:.1f}s narration, {nframes} frames")
    listing = FRAMES / "concat.txt"
    listing.write_text("".join(f"file '{s.name}'\n" for s in segments))
    candidate = FRAMES / "demo-v3.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-c", "copy", str(candidate)],
                   check=True, capture_output=True)
    print("candidate", candidate, candidate.stat().st_size, "bytes")
    if "--install" in sys.argv:
        dest = ROOT / "demo" / "demo.mp4"
        backup = ROOT / "demo" / "frames" / "demo-v2-backup.mp4"
        if dest.exists() and not backup.exists():
            shutil.copy2(dest, backup)
            print("backed up previous demo to", backup)
        shutil.copy2(candidate, dest)
        print("installed", dest, dest.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
