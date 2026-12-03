#!/usr/bin/env python3
"""Render the profile's ASCII centerpiece.

Three sources:
  * the built-in procedural scene (default): a ringed planet, rendered with numpy as a grayscale height field;
  * any image you pass with --image (a photo of yourself, your own artwork);
  * a text wordmark with --text, set in any TrueType font.

Three styles:
  classic     10-step ramp, readable at any zoom
  dense       70-step ramp, terminal-style detail
  silhouette  2-level mask with edge-aware glyphs

Output is plain text sized for a GitHub fenced code block.

    # the profile centerpiece: an original dark-fantasy vista
    python3 scripts/ascii_art.py --scene ruins --style classic --width 64 \\
        --gamma 1.4 --invert --out assets/archive-scenery.txt \\
        --preview assets/archive-scenery-preview.png --readme README.md

    # the wordmark variant
    python3 scripts/ascii_art.py --text 'ASMO\\nDEUS' --style silhouette --width 46 \\
        --font /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf --frame \\
        --out assets/archive-ascii.txt --preview assets/archive-ascii-preview.png
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

RAMPS = {
    "classic": " .:-=+*#%@",
    "dense": " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
}
CHAR_ASPECT = 0.5  # monospace cell is ~2x taller than wide

# ---------------------------------------------------------------- sources --
def procedural_scene(w: int = 1200, h: int = 760, seed: int = 14, stars: int = 0) -> np.ndarray:
    """Ringed planet: shaded sphere, limb glow, tilted ring, sparse starfield."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy, r = w * 0.5, h * 0.5, min(w, h) * 0.27
    nx, ny = (x - cx) / r, (y - cy) / r
    d2 = nx**2 + ny**2
    inside = d2 <= 1.0
    nz = np.sqrt(np.clip(1.0 - d2, 0, 1))

    # key light from the upper-left front -> lit sphere with a soft terminator
    L = np.array([-0.62, -0.42, 0.66])
    L /= np.linalg.norm(L)
    lam = np.clip(nx * L[0] + ny * L[1] + nz * L[2], 0, 1)
    sphere = np.where(inside, 0.20 + 0.55 * lam**1.25, 0.0)
    # subtle latitude bands so the dark side isn't flat
    bands = 0.035 * (np.sin(ny * 14.0 + nx * 2.0) * 0.5 + 0.5) * inside
    sphere = sphere + bands * (nz > 0.0)

    # corona: glow just outside the limb, strongest toward the light
    dist = np.sqrt(d2)
    rim = np.exp(-((dist - 1.0) ** 2) / 0.006) * (dist > 0.98)
    bias = np.clip(-(nx * 0.8 + ny * 0.6) / np.maximum(dist, 1e-6), 0, 1)
    corona = rim * (0.10 + 0.30 * bias)
    halo = np.exp(-np.clip(dist - 1.0, 0, None) * 7.0) * (dist > 1.0) * 0.05

    # tilted ring: two elliptical bands with a Cassini-style gap; the far
    # half is hidden by the sphere, the near half is drawn over it
    tilt = np.deg2rad(-16)

    def ring_at(ox: float, oy: float) -> tuple[np.ndarray, np.ndarray]:
        qx, qy = nx - ox, ny - oy
        rx = qx * np.cos(tilt) - qy * np.sin(tilt)
        ry = (qx * np.sin(tilt) + qy * np.cos(tilt)) / 0.30
        rr = np.sqrt(rx**2 + ry**2)
        band = (np.exp(-((rr - 1.80) ** 2) / 0.050)
                + 0.8 * np.exp(-((rr - 1.40) ** 2) / 0.020))
        return band, ry

    ring, ry = ring_at(0.0, 0.0)
    ring = np.where(inside & (ry < 0), 0.0, ring)
    ring *= 0.55 + 0.45 * np.clip((-nx + 2.2) / 4.4, 0, 1)  # brighter toward the light

    # a thin dark gap where the near ring crosses the sphere keeps the two
    # surfaces apart once everything is quantised to a handful of glyphs
    gap = np.clip(ring * 3.0, 0, 1) * (ring <= 0.18) * inside * (ry >= 0)
    sphere = sphere * (1.0 - 0.8 * gap)

    dist = np.sqrt(d2)
    base = np.maximum.reduce([sphere, corona, halo])
    front = ring > 0.18
    img = np.where(front, np.clip(ring * 1.1, 0, 1), base)

    # sparse stars, kept clear of the planet
    sx, sy = rng.integers(0, w, stars), rng.integers(0, h, stars)
    for px, py in zip(sx, sy):
        if ((px - cx) / r) ** 2 + ((py - cy) / r) ** 2 > 1.6:
            s = rng.uniform(0.4, 1.0)
            img[max(py - 6, 0):py + 6, max(px - 6, 0):px + 6] = np.maximum(
                img[max(py - 6, 0):py + 6, max(px - 6, 0):px + 6], s)
    return np.clip(img, 0, 1)


def ruins_scene(w: int = 1400, h: int = 760, seed: int = 7) -> np.ndarray:
    """Original dark-fantasy vista: gold horizon light, layered ridges, mist,
    and a ruined keep with broken spires on a cliff."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, y / h

    def ridge(base: float, amp: float, octaves: int, s: int) -> np.ndarray:
        r = np.random.default_rng(s)
        line = np.zeros(w, np.float32)
        for o in range(octaves):
            f = 2 ** o * 1.5
            ph = r.uniform(0, 2 * np.pi)
            line += np.sin(np.linspace(0, f * np.pi * 2, w) + ph) * amp / (o + 1) ** 1.3
        return (base + line) * h

    # sky: dark above, a band of gold light low on the horizon, sun glow at right
    sky = 0.70 + 0.10 * v + 0.20 * np.exp(-((v - 0.50) ** 2) / 0.010)
    sky += 0.70 * np.exp(-(((u - 0.70) * 1.4) ** 2 + ((v - 0.47) * 2.2) ** 2) / 0.02)
    img = np.clip(sky, 0, 1)

    # three mountain ridges, each nearer one darker; mist pools in front of each
    for base, amp, oct_, s, tone in [(0.55, 0.06, 3, 1, 0.62), (0.65, 0.07, 3, 2, 0.50), (0.75, 0.06, 3, 3, 0.38)]:
        top = ridge(base, amp, oct_, s)[None, :]
        img = np.where(y > top, tone, img)
        mist = 0.14 * np.exp(-((y - top - 0.035 * h) ** 2) / (0.0006 * h * h))
        img = np.maximum(img, np.where(y > top, tone + mist, 0))

    # foreground cliff, left side, rising toward the keep
    cliff_top = (0.80 - 0.22 * np.clip(1 - u / 0.60, 0, 1) ** 0.6
                 + 0.01 * np.sin(u * 60)) * h
    img = np.where(y > cliff_top, 0.0, img)

    # the keep: towers and broken spires standing on the cliff
    ground = lambda px: float((0.80 - 0.22 * max(0.0, 1 - px / 0.60) ** 0.6) * h)
    def block(x0, x1, top):
        g = ground((x0 + x1) / 2 / w)
        m = (x >= x0) & (x <= x1) & (y >= top) & (y <= g + 4)
        return m
    keep = np.zeros_like(img, bool)
    for cx, wd, ht, spire in [(190, 90, 0.34, 0.12), (330, 120, 0.24, 0.0), (460, 76, 0.44, 0.15),
                              (580, 110, 0.22, 0.0), (690, 62, 0.30, 0.10)]:
        g = ground(cx / w)
        top = g - ht * h
        keep |= block(cx - wd / 2, cx + wd / 2, top)
        if spire:  # tapered spire, snapped off near the tip on every other tower
            sh = spire * h * (0.6 if cx in (190, 690) else 1.0)
            t = np.clip((top - y) / sh, 0, 1)
            keep |= (y < top) & (y > top - sh) & (np.abs(x - cx) < (1 - t) * wd / 2.2)
    # a broken arch bridging two towers
    ax, ay, ar = 395.0, ground(395 / w) - 0.22 * h, 80.0
    d = np.sqrt((x - ax) ** 2 + ((y - ay) * 1.1) ** 2)
    keep |= (d > ar - 18) & (d < ar + 18) & (y < ay) & (x < ax + 50)
    # lit windows
    img = np.where(keep, 0.0, img)
    for _ in range(9):
        wx = rng.uniform(170, 700); wy = ground(wx / w) - rng.uniform(0.07, 0.2) * h
        win = (np.abs(x - wx) < 9) & (np.abs(y - wy) < 18) & keep
        img = np.where(win, 0.95, img)

    # a lone blade driven into the ground in the foreground, right
    bx, by = 0.86 * w, 0.90 * h
    blade = (np.abs(x - bx) < 10) & (y > by - 0.30 * h) & (y < by)
    guard = (np.abs(x - bx) < 52) & (np.abs(y - (by - 0.24 * h)) < 10)
    pommel = (np.abs(x - bx) < 14) & (y > by - 0.32 * h) & (y < by - 0.29 * h)
    mound = y > by + 0.02 * h - 0.06 * h * np.exp(-(((x - bx) / (0.08 * w)) ** 2))
    img = np.where(mound | blade | guard | pommel, 0.0, img)
    # birds
    for bxx, byy in [(0.62, 0.22), (0.68, 0.18), (0.72, 0.25)]:
        bm = (np.abs(np.abs(x - bxx * w) * 0.5 + (y - byy * h)) < 6) & (np.abs(x - bxx * w) < 34)
        img = np.where(bm, 0.0, img)
    return np.clip(img[: int(h * 0.90)], 0, 1)  # drop most of the solid ground


def text_image(text: str, font_path: str, size: int = 220) -> np.ndarray:
    """Render text (use \\n for lines) as a white-on-black grayscale image."""
    font = ImageFont.truetype(font_path, size)
    lines = text.split("\\n")
    boxes = [font.getbbox(l) for l in lines]
    w = max(b[2] - b[0] for b in boxes) + size // 2
    lh = int(size * 1.15)
    im = Image.new("L", (w, lh * len(lines) + size // 3), 0)
    d = ImageDraw.Draw(im)
    for i, (l, b) in enumerate(zip(lines, boxes)):
        x = (w - (b[2] - b[0])) // 2 - b[0]
        d.text((x, size // 6 + i * lh), l, font=font, fill=255)
    return np.asarray(im, dtype=np.float32) / 255.0


def load_image(path: Path) -> np.ndarray:
    im = ImageOps.exif_transpose(Image.open(path)).convert("L")
    im = ImageOps.autocontrast(im, cutoff=1)
    return np.asarray(im, dtype=np.float32) / 255.0


# --------------------------------------------------------------- mapping --
def resample(img: np.ndarray, cols: int) -> np.ndarray:
    h, w = img.shape
    rows = max(1, round(h / w * cols * CHAR_ASPECT))
    im = Image.fromarray((img * 255).astype(np.uint8)).resize((cols, rows), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0


def to_ramp(g: np.ndarray, ramp: str, gamma: float) -> list[str]:
    g = np.clip(g, 0, 1) ** gamma
    idx = np.minimum((g * len(ramp)).astype(int), len(ramp) - 1)
    return ["".join(ramp[i] for i in row).rstrip() for row in idx]


def to_silhouette(g: np.ndarray, thresh: float = 0.22) -> list[str]:
    m = g > thresh
    gy, gx = np.gradient(g)
    out = []
    for y in range(m.shape[0]):
        row = []
        for x in range(m.shape[1]):
            if not m[y, x]:
                row.append(" ")
                continue
            edge = (x == 0 or not m[y, x - 1] or x == m.shape[1] - 1 or not m[y, x + 1]
                    or y == 0 or not m[y - 1, x] or y == m.shape[0] - 1 or not m[y + 1, x])
            if not edge:
                row.append("#")
                continue
            ang = np.degrees(np.arctan2(gy[y, x], gx[y, x])) % 180
            row.append("|" if ang < 22.5 or ang >= 157.5 else
                       "/" if ang < 67.5 else "-" if ang < 112.5 else "\\")
        out.append("".join(row).rstrip())
    return out


def trim(lines: list[str]) -> list[str]:
    """Drop empty rows at the ends and the common left margin."""
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    indent = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    out: list[str] = []
    for l in lines:  # collapse runs of blank rows to one
        if l.strip() or (out and out[-1].strip()):
            out.append(l[indent:])
    return out


# --------------------------------------------------------------- preview --
def preview(lines: list[str], path: Path, fg=(201, 209, 217), bg=(13, 17, 23)) -> None:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 15)
    cw = font.getbbox("M")[2]
    lh = 19
    pad = 28
    width = max(len(l) for l in lines) * cw + pad * 2
    height = len(lines) * lh + pad * 2
    im = Image.new("RGB", (width, height), bg)
    d = ImageDraw.Draw(im)
    for i, line in enumerate(lines):
        d.text((pad, pad + i * lh), line, font=font, fill=fg)
    im.save(path, optimize=True)


def framed(lines: list[str]) -> list[str]:
    w = max(len(l) for l in lines)
    side = max(4, (w - 5) // 2)
    rule = ("-" * side + "<o>" + "-" * side).center(w).rstrip()
    return [rule, ""] + lines + ["", rule]


def inline_readme(path: Path, text: str) -> None:
    start, end = "<!-- ascii:start -->", "<!-- ascii:end -->"
    doc = path.read_text(encoding="utf-8")
    head, rest = doc.split(start, 1)
    _, tail = rest.split(end, 1)
    block = f"{start}\n```text\n{text}```\n{end}"
    path.write_text(head + block + tail, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", type=Path, help="source image (default: procedural scene)")
    ap.add_argument("--scene", choices=["planet", "ruins"], default="planet")
    ap.add_argument("--text", help="render text instead of an image; \\n separates lines")
    ap.add_argument("--font", default="/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf")
    ap.add_argument("--style", choices=["classic", "dense", "silhouette"], default="classic")
    ap.add_argument("--width", type=int, default=66, help="art width before margins are trimmed")
    ap.add_argument("--gamma", type=float, default=0.9)
    ap.add_argument("--stars", type=int, default=0, help="stars in the procedural scene")
    ap.add_argument("--invert", action="store_true", help="for dark-on-light sources")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--preview", type=Path)
    ap.add_argument("--frame", action="store_true", help="add ornamental rules above and below")
    ap.add_argument("--readme", type=Path, help="inline the art between <!-- ascii:start/end --> markers")
    a = ap.parse_args()

    if a.text:
        src = text_image(a.text, a.font)
    elif a.image:
        src = load_image(a.image)
    else:
        src = ruins_scene() if a.scene == "ruins" else procedural_scene(stars=a.stars)
    if a.invert:
        src = 1.0 - src
    g = resample(src, a.width)
    lines = to_silhouette(g) if a.style == "silhouette" else to_ramp(g, RAMPS[a.style], a.gamma)
    lines = trim(lines)
    if a.frame:
        lines = framed(lines)
    text = "\n".join(lines) + "\n"
    if a.out:
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    if a.preview:
        preview(lines, a.preview)
    if a.readme:
        inline_readme(a.readme, text)


if __name__ == "__main__":
    main()
