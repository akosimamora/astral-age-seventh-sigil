#!/usr/bin/env python3
"""Build ASTRAL AGE: The Seventh Sigil of Lyra (60 s, 1080x1920, 30 fps).

Pipeline (all original, made by this program):
  1. shots/shot-1..8.png  - AI-generated stills (media pipeline), one per shot
  2. score.wav             - original synth score (synth_audio.py)
  3. title.png             - chrome title card rendered here with PIL
  4. video.mp4             - ffmpeg: slow zoom/pan per shot, crossfades,
                             film grain + vignette, title card in shot 8,
                             synth score muxed in

Timing: 8 shots x 8 s with 0.5 s crossfades = 60.5 s, trimmed to 60.0 s.
The keyframes sheet samples at (i+0.5)*60/8 = 3.75 + 7.5*i seconds, i.e.
the middle of every shot, away from the fades.
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(ROOT, "shots")
OUT = os.path.join(ROOT, "video.mp4")

W, H = 1080, 1920
FPS = 30
SHOT_S = 8.0
FADE = 0.5


def run(cmd, **kw):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, **kw)


# --- 1. chrome title card ---------------------------------------------------
def make_title():
    canvas_w, canvas_h = W, 520
    img = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font_big = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 148)
    font_small = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", 42)

    # chrome gradient: white -> silver-blue -> gold
    grad = np.zeros((canvas_h, canvas_w, 4), dtype=np.uint8)
    for y in range(canvas_h):
        f = y / canvas_h
        if f < 0.35:
            c = (255, 255, 255)
        elif f < 0.62:
            c = (223, 232, 242)
        elif f < 0.78:
            c = (143, 168, 192)
        else:
            c = (242, 201, 76)
        grad[y, :, 0:3] = c
        grad[y, :, 3] = 255
    grad_img = Image.fromarray(grad, "RGBA")

    mask = Image.new("L", (canvas_w, canvas_h), 0)
    md = ImageDraw.Draw(mask)
    text = "ASTRAL AGE"
    bbox = md.textbbox((0, 0), text, font=font_big)
    tw = bbox[2] - bbox[0]
    md.text(((canvas_w - tw) / 2, 10), text, font=font_big, fill=255)

    # glow behind the title
    glow = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    glow_mask = mask.filter(ImageFilter.GaussianBlur(14))
    glow.putalpha(glow_mask)
    glow_color = Image.new("RGBA", (canvas_w, canvas_h), (150, 200, 255, 90))
    img = Image.composite(glow_color, img, glow_mask)

    # chrome text clipped to the mask
    img.paste(grad_img, (0, 0), mask)

    # subtitle, letterspaced, gold
    sub = "T H E   S E V E N T H   S I G I L   O F   L Y R A"
    bbox = d.textbbox((0, 0), sub, font=font_small)
    sw = bbox[2] - bbox[0]
    d.text(((canvas_w - sw) / 2, 300), sub, font=font_small,
           fill=(242, 201, 76, 255))
    img.save(os.path.join(ROOT, "title.png"))
    print("title.png written")


# --- 2. one animated segment per shot ---------------------------------------
def segment(i):
    src = os.path.join(SHOTS, f"shot-{i}.png")
    seg = os.path.join(ROOT, f"seg-{i}.mp4")
    push_in = (i % 2 == 1)
    if push_in:
        z = "min(1+0.00042*on,1.10)"
    else:
        z = "max(1.10-0.00042*on,1.00)"
    vf = (
        f"scale={W}:{H},"
        f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d=240:s={W}x{H}:fps={FPS},"
        "noise=alls=5:allf=t,"
        "vignette=PI/5,"
        "format=yuv420p"
    )
    cmd = ["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", src]
    if i == 8:
        cmd += ["-loop", "1", "-t", str(SHOT_S), "-i",
                os.path.join(ROOT, "title.png")]
        vf += (
            ";[1]format=rgba,fade=t=in:st=2.5:d=1:alpha=1[title];"
            "[0][title]overlay=0:280"
        )
        # rebuild filter graph with named streams
        vf = (
            f"[0]scale={W}:{H},"
            f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d=240:s={W}x{H}:fps={FPS},"
            "noise=alls=5:allf=t,"
            "vignette=PI/5,"
            "format=yuv420p[base];"
            "[1]format=rgba,fade=t=in:st=2.5:d=1:alpha=1[title];"
            "[base][title]overlay=0:280,format=yuv420p"
        )
        cmd += ["-filter_complex", vf]
    else:
        cmd += ["-vf", vf]
    cmd += ["-frames:v", "240", "-c:v", "libx264", "-crf", "20",
            "-preset", "medium", seg]
    run(cmd)
    return seg


def main():
    make_title()
    segs = [segment(i) for i in range(1, 9)]

    # --- 3. crossfade assembly + score --------------------------------------
    inputs = []
    for s in segs:
        inputs += ["-i", s]
    inputs += ["-i", os.path.join(ROOT, "score.wav")]
    fc = []
    prev = "0"
    for i in range(1, 8):
        out = f"x{i}"
        fc.append(f"[{prev}][{i}]xfade=transition=fade:duration={FADE}"
                  f":offset={i * SHOT_S - i * FADE}[{out}]")
        prev = out
    fc.append(f"[{prev}]format=yuv420p[v]")
    cmd = (["ffmpeg", "-y"] + inputs +
           ["-filter_complex", ";".join(fc),
            "-map", "[v]", "-map", "8:a",
            "-t", "60", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", OUT])
    run(cmd)

    # --- 4. verification ------------------------------------------------------
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height",
         "-show_entries", "format=duration,size",
         "-of", "json", OUT],
        capture_output=True, text=True, check=True)
    print(probe.stdout)
    size = os.path.getsize(OUT)
    print(f"video.mp4: {size / 1e6:.1f} MB")
    assert size <= 100 * 1024 * 1024, "video over 100 MiB!"

    # no black frames at the sampled still times
    for tt in (3.75, 11.25, 56.25):
        frame = subprocess.run(
            ["ffmpeg", "-v", "error", "-ss", str(tt), "-i", OUT,
             "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
            capture_output=True, check=True).stdout
        mean = float(np.frombuffer(frame, dtype=np.uint8).mean())
        print(f"frame at {tt}s: mean brightness {mean:.1f}")
        assert mean > 12, f"frame at {tt}s looks black!"
    print("BUILD OK:", OUT)


if __name__ == "__main__":
    main()
