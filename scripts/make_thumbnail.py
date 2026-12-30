#!/usr/bin/env python3
"""Grab a frame and overlay a title to make a simple thumbnail."""
import argparse, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def grab_frame(video, out_png):
    # grab frame at 1s (or first frame)
    cmd = ["ffmpeg", "-y", "-ss", "00:00:01", "-i", video, "-frames:v", "1", "-q:v", "2", out_png]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0 or not Path(out_png).exists():
        cmd = ["ffmpeg", "-y", "-i", video, "-frames:v", "1", "-q:v", "2", out_png]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

def overlay_title(image_path, title, out_path):
    img = Image.open(image_path).convert("RGBA").resize((1280, 720))
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    # dark gradient band
    for y in range(420, 720):
        alpha = int(160 * ((y - 420) / 300))
        draw.line([(0, y), (1280, y)], fill=(0, 0, 0, alpha))

    title = (title or "FlowForge").strip()
    lines = textwrap.wrap(title, width=28)[:3]
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 64)
    except Exception:
        font = ImageFont.load_default()

    y = 500
    for line in lines:
        bbox = draw.textbbox((0,0), line, font=font)
        w = bbox[2]-bbox[0]
        x = (1280 - w) // 2
        # stroke
        for dx,dy in [(-2,0),(2,0),(0,-2),(0,2)]:
            draw.text((x+dx, y+dy), line, font=font, fill=(0,0,0,255))
        draw.text((x, y), line, font=font, fill=(255, 230, 120, 255))
        y += 74

    out = Image.alpha_composite(img, overlay).convert("RGB")
    out.save(out_path, quality=92)
    print(out_path)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--video", required=True)
    p.add_argument("--title", default="")
    p.add_argument("--out", required=True)
    args = p.parse_args()
    tmp = str(Path(args.out).with_suffix(".frame.png"))
    grab_frame(args.video, tmp)
    overlay_title(tmp, args.title, args.out)

if __name__ == "__main__":
    main()
