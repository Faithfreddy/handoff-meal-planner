#!/usr/bin/env python3
"""Render demo v4: split-screen.

Top half (1280x720): photorealistic real-world story stills (demo/story/)
with slow Ken Burns moves and a plain-language story label.
Bottom half (1280x720): the v3 technical cut (terminal / Sentry traces /
end card) with burned-in captions. Narration from demo/voice/scene{i}.mp3
(cloned voice) via v3's synth_audio preference.

Writes candidate to demo/frames/v4/demo-v4.mp4.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "v3", ROOT / "demo" / "render_demo_v3.py")
v3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v3)

FRAMES = ROOT / "demo" / "frames" / "v4"
W, H = 1280, 720
FPS = v3.FPS

LABELS = [
    ('"Sesame allergy — no seeds, no oil"', (251, 191, 36)),
    ("The ticket loses the allergy", (255, 99, 99)),
    ("Sesame salad… wrong person", (255, 99, 99)),
    ("Every order, side by side", (150, 158, 185)),
    ("ALLERGY on the ticket — safe dish", (74, 222, 128)),
    ("Everyone eats safely", (74, 222, 128)),
]


def top_frame(i, progress):
    img = Image.open(ROOT / "demo" / "story-food" / f"scene{i}.jpg").convert("RGB")
    # Ken Burns: gentle zoom, alternating pan direction
    zoom = 1.0 + 0.12 * v3.smooth(progress)
    cw, ch = int(img.width / zoom), int(img.height / zoom)
    max_x, max_y = img.width - cw, img.height - ch
    if i % 2 == 0:
        x = int(max_x * v3.smooth(progress))
    else:
        x = int(max_x * (1 - v3.smooth(progress)))
    y = int(max_y * 0.5)
    frame = img.crop((x, y, x + cw, y + ch)).resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(frame, "RGBA")
    # story label pill, top-left
    text, color = LABELS[i]
    f = v3.font(v3.SANS_B, 34)
    tw = d.textlength(text, font=f)
    d.rounded_rectangle([28, 28, 28 + tw + 44, 28 + 62], radius=31,
                        fill=(8, 10, 18, 205))
    d.ellipse([48, 48, 70, 70], fill=color)
    d.text((84, 42), text, font=f, fill=(238, 240, 248))
    # divider
    d.rectangle([0, H - 4, W, H], fill=(124, 92, 255))
    return frame


def main():
    FRAMES.mkdir(parents=True, exist_ok=True)
    shots = v3.load_shots()
    segments = []
    for i, scene in enumerate(v3.SCENES):
        audio, dur = v3.synth_audio(i, scene["narration"])
        total = dur + 0.5
        nframes = int(total * FPS)
        fdir = FRAMES / f"scene{i}"
        fdir.mkdir(exist_ok=True)
        for f in range(nframes):
            p = f / max(1, nframes - 1)
            canvas = Image.new("RGB", (W, H * 2))
            canvas.paste(top_frame(i, p), (0, 0))
            bottom = v3.scene_frame(scene["kind"], p, shots)
            v3.caption_bar(bottom, scene["narration"])
            canvas.paste(bottom, (0, H))
            canvas.save(fdir / f"f{f:04d}.png")
        seg = FRAMES / f"seg{i}.mp4"
        subprocess.run(["ffmpeg", "-y", "-framerate", str(FPS),
                        "-i", str(fdir / "f%04d.png"), "-i", str(audio),
                        "-t", f"{total:.2f}", "-r", "30", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-af", "apad",
                        "-shortest", str(seg)],
                       check=True, capture_output=True)
        segments.append(seg)
        print(f"scene {i} ({scene['kind']}): {dur:.1f}s, {nframes} frames",
              flush=True)
    listing = FRAMES / "concat.txt"
    listing.write_text("".join(f"file '{s.name}'\n" for s in segments))
    candidate = FRAMES / "demo-v4.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-c", "copy", str(candidate)],
                   check=True, capture_output=True)
    print("candidate", candidate, candidate.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
