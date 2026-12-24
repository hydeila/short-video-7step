# -*- coding: utf-8 -*-
"""Build a contact-sheet regression image from the final MP4.

usage:
  python make_sheet.py <in.mp4> <out.jpg> [--cols 4] [--rows 6] [--tile-w 300]
                       [--times "0.5,1.6,2.6"] [--no-label]

Default: cols*rows frames sampled evenly across the clip (skip 0.4s head / 0.15s tail),
each labeled with its timestamp. Use --times to pin specific moments (one per tile, row-major).
Requires: ffmpeg + Pillow.
"""
import argparse, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont


def grab(mp4, t, out_png):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", mp4,
                    "-frames:v", "1", out_png], check=True)


def load_font(size):
    for p in ("C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/System/Library/Fonts/Supplemental/Arial Bold.ttf"):
        try:
            return ImageFont.truetype(p, size)
        except Exception:
            continue
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mp4")
    ap.add_argument("out")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--rows", type=int, default=6)
    ap.add_argument("--tile-w", type=int, default=300)
    ap.add_argument("--times", default="")
    ap.add_argument("--no-label", action="store_true")
    a = ap.parse_args()

    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                "-of", "csv=p=0", a.mp4], capture_output=True, text=True).stdout.strip())
    n = a.cols * a.rows
    if a.times:
        times = [float(x) for x in a.times.split(",") if x.strip()]
    else:
        lo, hi = min(0.4, dur * 0.05), dur - min(0.15, dur * 0.02)
        times = [lo + (hi - lo) * (i + 0.5) / n for i in range(n)]
        times = times[:n]

    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "csv=p=0", a.mp4], capture_output=True, text=True).stdout.strip()
    sw, sh = [int(x) for x in probe.split(",")[:2]]
    W = a.tile_w
    H = int(round(W * sh / sw))
    rows = (len(times) + a.cols - 1) // a.cols

    sheet = Image.new("RGB", (a.cols * W, rows * H), (8, 8, 10))
    font = load_font(max(12, int(W * 0.06)))
    with tempfile.TemporaryDirectory() as td:
        for i, t in enumerate(times):
            png = os.path.join(td, f"r_{i:03d}.png")
            grab(a.mp4, t, png)
            im = Image.open(png).convert("RGB").resize((W, H), Image.LANCZOS)
            if not a.no_label:
                d = ImageDraw.Draw(im)
                label = f"{t:.1f}s"
                tw = int(d.textlength(label, font=font)) + 12
                d.rectangle([0, 0, tw, int(W * 0.088)], fill=(0, 0, 0))
                d.text((6, 2), label, fill=(255, 255, 255), font=font)
            sheet.paste(im, ((i % a.cols) * W, (i // a.cols) * H))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    sheet.save(a.out, quality=90)
    print("sheet", sheet.size, "tiles", len(times), "->", a.out)


if __name__ == "__main__":
    main()
