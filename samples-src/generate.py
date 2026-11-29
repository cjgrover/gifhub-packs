#!/usr/bin/env python3
"""Draws the two sample packs from scratch (shapes and text only), so they are original and CC0."""
import math, os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
BLUE = (45, 107, 240)


def save(frames, path, duration):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pal = [f.convert("P", palette=Image.ADAPTIVE, colors=32) for f in frames]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=duration, loop=0, optimize=True, disposal=2)


def text_gif(word, bg, path, size=200):
    frames = []
    scales = [0.3, 0.6, 0.9, 1.12, 1.0, 0.96, 1.0, 1.0, 1.0, 1.0, 1.04, 1.0]
    for i, s in enumerate(scales):
        img = Image.new("RGB", (size, size), bg)
        d = ImageDraw.Draw(img)
        fs = max(8, int((size * 0.30 if len(word) <= 4 else size * 0.22) * s))
        font = ImageFont.truetype(FONT, fs)
        box = d.textbbox((0, 0), word, font=font)
        w, h = box[2] - box[0], box[3] - box[1]
        x, y = (size - w) / 2 - box[0], (size - h) / 2 - box[1]
        d.text((x + 3, y + 4), word, font=font, fill=(0, 0, 0))
        d.text((x, y), word, font=font, fill=(255, 255, 255))
        frames.append(img)
    save(frames, path, 90)


def spinner(path, size=160):
    frames = []
    for i in range(12):
        img = Image.new("RGB", (size, size), (245, 248, 255))
        d = ImageDraw.Draw(img)
        for k in range(12):
            a = (k / 12) * 2 * math.pi
            fade = ((k - i) % 12) / 11
            c = tuple(int(BLUE[j] + (230 - BLUE[j]) * fade) for j in range(3))
            cx, cy = size / 2 + math.cos(a) * 45, size / 2 + math.sin(a) * 45
            d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=c)
        frames.append(img)
    save(frames, path, 70)


def bounce(path, size=160):
    frames = []
    for i in range(16):
        t = i / 16
        h = abs(math.sin(t * math.pi))
        img = Image.new("RGB", (size, size), (255, 255, 255))
        d = ImageDraw.Draw(img)
        y = size - 30 - h * 90
        squash = 1.25 if h < 0.08 else 1.0
        rx, ry = 18 * squash, 18 / squash
        sw = 22 - h * 10
        d.ellipse([size / 2 - sw, size - 18, size / 2 + sw, size - 10], fill=(220, 225, 235))
        d.ellipse([size / 2 - rx, y - ry, size / 2 + rx, y + ry], fill=(240, 90, 60))
        frames.append(img)
    save(frames, path, 50)


def heart(path, size=160):
    frames = []
    for i in range(12):
        s = 1 + 0.15 * max(0, math.sin(i / 12 * 2 * math.pi))
        img = Image.new("RGB", (size, size), (255, 240, 244))
        d = ImageDraw.Draw(img)
        pts = []
        for k in range(100):
            t = k / 100 * 2 * math.pi
            x = 16 * math.sin(t) ** 3
            y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            pts.append((size / 2 + x * 3.4 * s, size / 2 - y * 3.4 * s + 6))
        d.polygon(pts, fill=(230, 40, 80))
        frames.append(img)
    save(frames, path, 80)


def typing(path, size=160):
    frames = []
    for i in range(12):
        img = Image.new("RGB", (size, size), (255, 255, 255))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([25, 55, 135, 105], radius=25, fill=(229, 229, 234))
        for k in range(3):
            lift = max(0, math.sin((i / 12 - k * 0.15) * 2 * math.pi)) * 8
            cx, cy = 55 + k * 25, 80 - lift
            d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(142, 142, 147))
        frames.append(img)
    save(frames, path, 80)


def check(path, size=160):
    frames = []
    pts = [(48, 84), (72, 108), (116, 58)]
    for i in range(14):
        img = Image.new("RGB", (size, size), (255, 255, 255))
        d = ImageDraw.Draw(img)
        p = min(1, i / 9)
        r = 60 * min(1, i / 4)
        d.ellipse([80 - r, 82 - r, 80 + r, 82 + r], fill=(52, 199, 89))
        if p > 0.3:
            q = (p - 0.3) / 0.7
            seg1 = min(1, q * 2)
            a, b = pts[0], pts[1]
            line = [a, (a[0] + (b[0] - a[0]) * seg1, a[1] + (b[1] - a[1]) * seg1)]
            if q > 0.5:
                seg2 = (q - 0.5) * 2
                c = pts[2]
                line.append((b[0] + (c[0] - b[0]) * seg2, b[1] + (c[1] - b[1]) * seg2))
            d.line(line, fill=(255, 255, 255), width=12, joint="curve")
        frames.append(img)
    save(frames, path, 60)


def progress(path, size=160):
    frames = []
    for i in range(16):
        img = Image.new("RGB", (size, size), (245, 248, 255))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([20, 70, 140, 90], radius=10, fill=(220, 228, 245))
        w = 120 * (i / 15)
        if w > 4:
            d.rounded_rectangle([20, 70, 20 + w, 90], radius=10, fill=BLUE)
        font = ImageFont.truetype(FONT, 18)
        label = f"{int(i / 15 * 100)}%"
        box = d.textbbox((0, 0), label, font=font)
        d.text(((size - (box[2] - box[0])) / 2, 104), label, font=font, fill=(60, 70, 90))
        frames.append(img)
    save(frames, path, 90)


if __name__ == "__main__":
    r = os.path.join(ROOT, "packs", "basic-reactions", "source")
    for word, bg in [("YES!", (52, 168, 83)), ("NOPE", (220, 53, 69)), ("LOL", (45, 107, 240)),
                     ("OK", (90, 100, 120)), ("WOW", (142, 68, 173)), ("BRB", (255, 149, 0)),
                     ("THANKS", (0, 150, 136)), ("SAME", (233, 30, 99))]:
        text_gif(word, bg, os.path.join(r, word.strip("!").lower() + ".gif"))
    s = os.path.join(ROOT, "packs", "simple-shapes", "source")
    spinner(os.path.join(s, "loading-spinner.gif"))
    bounce(os.path.join(s, "bouncing-ball.gif"))
    heart(os.path.join(s, "beating-heart.gif"))
    typing(os.path.join(s, "typing-dots.gif"))
    check(os.path.join(s, "done-check.gif"))
    progress(os.path.join(s, "progress-bar.gif"))


def cover(folder, names, path, size=320):
    """A still 2×2 mosaic of frames from the pack, used as the catalog cover."""
    img = Image.new("RGB", (size, size), (255, 255, 255))
    half = size // 2
    for k, name in enumerate(names[:4]):
        g = Image.open(os.path.join(folder, name))
        g.seek(g.n_frames - 1)
        tile = g.convert("RGB").resize((half - 4, half - 4), Image.LANCZOS)
        img.paste(tile, ((k % 2) * half + 2, (k // 2) * half + 2))
    img.save(path, optimize=True)


if __name__ == "__main__":
    cover(r, ["yes.gif", "nope.gif", "lol.gif", "wow.gif"], os.path.join(ROOT, "packs", "basic-reactions", "cover.png"))
    cover(s, ["loading-spinner.gif", "beating-heart.gif", "done-check.gif", "typing-dots.gif"], os.path.join(ROOT, "packs", "simple-shapes", "cover.png"))
