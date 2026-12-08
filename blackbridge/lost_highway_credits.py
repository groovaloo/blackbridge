#!/usr/bin/env python3
"""Generate Lost Highway (1997, Jay Johnson)-style opening credit cards:
warm "toasted" yellow bold italic text, dark outline to define the
letters, perspective-warped as if lying on the ground receding toward a
vanishing point, growing slowly as if the camera is driving toward it,
over a transparent background.

Built as a pre-rendered overlay (ProRes 4444, alpha channel) per card
instead of a live Fusion node graph -- a perspective corner-pin
animation built blind through the Lua API has no way to be visually
checked step by step, and the text styling itself (stroke, fill, shear)
is fully controlled and reproducible in the script -- no need to fight
a Fusion node graph or the Reactor catalog for something this
straightforward. See CLAUDE.md: build a tool before reaching for
anything harder to verify.

Usage:
    python3 lost_highway_credits.py cards.json --out-dir ~/Downloads/credits \
        --fps 24 --width 1920 --height 1080

cards.json: list of {"name": "01_produtora", "lines": ["GROOVALOO PRODUCTIONS"], "duration": 4.0}
(duration in seconds; "lines" rendered stacked; "name" used as the
output filename -- one .mov per card, so each can be placed
independently on the timeline).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_PATH = "/System/Library/Fonts/Supplemental/Arial Narrow Bold Italic.ttf"
TEXT_COLOR = (240, 240, 240, 255)  # white -- our road has white lines, not Lynch's yellow
STROKE_COLOR = (15, 15, 15, 255)   # dark outline so the white letters stand out off any background
STROKE_WIDTH_RATIO = 0.05          # fraction of font size
EXTRA_SHEAR = -0.06                # small extra slant on top of the font's own italic (negative: leans to match a descending road)
ROAD_TILT_DEGREES = 4.5            # whole-word rotation: left edge lower, right edge higher (Nuno: confirmed direction 16/08/2026)
MARGIN_RATIO = 0.65                # max line width as fraction of canvas width (side breathing room) at scale 1.0
RAMP_FRACTION = 0.18               # fraction of a card's duration spent zooming in from zero -- reference: Lost Highway
                                    # itself goes from a speck at the vanishing point to full-frame in under 1s, then
                                    # holds static for several seconds, then hard-cuts (no fade). Confirmed by sampling
                                    # a real screen recording frame-by-frame (frame_sampler.py + contact_sheet.py).
OVERSCAN = 1.6                     # render on a bigger canvas so shear never clips


def fit_font_size(lines: list[str], width: int, height: int) -> int:
    """Largest font size such that every line (post-shear-safe estimate)
    fits within MARGIN_RATIO * width, and stacked lines fit the height."""
    size = int(height * 0.20)
    while size > 10:
        font = ImageFont.truetype(FONT_PATH, size)
        tmp_img = Image.new("RGBA", (10, 10))
        draw = ImageDraw.Draw(tmp_img)
        stroke_w = max(1, int(size * STROKE_WIDTH_RATIO))
        max_w = 0
        total_h = 0
        for line in lines:
            bbox = draw.textbbox((0, 0), line, font=font, stroke_width=stroke_w)
            max_w = max(max_w, bbox[2] - bbox[0])
            total_h += (bbox[3] - bbox[1]) + int(size * 0.3)
        if max_w <= width * MARGIN_RATIO and total_h <= height * 0.7:
            return size
        size -= 4
    return size


def _line_width_with_tracking(draw: ImageDraw.ImageDraw, line: str, font: ImageFont.FreeTypeFont, tracking: float) -> float:
    return sum(font.getlength(ch) for ch in line) + tracking * (len(line) - 1)


def render_text_layer(
    lines: list[str], width: int, height: int, font_size: int, tracking: float = 0.0
) -> Image.Image:
    """tracking: extra pixels inserted between consecutive characters,
    growing over a card's duration until each letter has drifted off the
    edges of the frame -- that spreading-apart *is* the disappearance,
    not a fade and not just a uniform zoom."""
    ow, oh = int(width * OVERSCAN), int(height * OVERSCAN)
    ox, oy = (ow - width) // 2, (oh - height) // 2

    layer = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    font = ImageFont.truetype(FONT_PATH, font_size)
    draw = ImageDraw.Draw(layer)
    stroke_w = max(1, int(font_size * STROKE_WIDTH_RATIO))

    line_widths = [_line_width_with_tracking(draw, line, font, tracking) for line in lines]
    line_heights = []
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font, stroke_width=stroke_w)
        line_heights.append(bbox[3] - bbox[1])
    total_h = sum(line_heights) + (len(lines) - 1) * int(font_size * 0.3)

    y = oy + (height - total_h) // 2
    for line, lw, lh in zip(lines, line_widths, line_heights):
        x = ox + (width - lw) / 2
        for ch in line:
            draw.text(
                (x, y), ch, font=font,
                fill=TEXT_COLOR, stroke_width=stroke_w, stroke_fill=STROKE_COLOR,
            )
            x += font.getlength(ch) + tracking
        y += lh + int(font_size * 0.3)

    shear = EXTRA_SHEAR
    sheared = layer.transform(
        (ow, oh),
        Image.AFFINE,
        (1, shear, -shear * oh / 2, 0, 1, 0),
        resample=Image.BICUBIC,
    )
    tilted = sheared.rotate(ROAD_TILT_DEGREES, resample=Image.BICUBIC, center=(ow / 2, oh / 2))
    return tilted.crop((ox, oy, ox + width, oy + height))


def perspective_warp(layer: Image.Image, width: int, height: int, depth: float) -> Image.Image:
    """depth in [0,1]: 0 = flat/no warp (close, filling screen), 1 = far
    (narrow, near the vanishing point). Simulates text lying on a road
    receding away from camera, top edge (far) narrower than bottom (near)."""
    top_inset = width * 0.5 * depth
    quad = (
        top_inset, 0,           # top-left
        0, height,              # bottom-left
        width, height,          # bottom-right
        width - top_inset, 0,   # top-right
    )
    return layer.transform((width, height), Image.QUAD, quad, resample=Image.BICUBIC)


GLITCH_FRAMES = 4  # brief RGB-split/jitter glitch on exit, instead of a fade or an abrupt cut


def _glitch(img: Image.Image, strength: float, seed: int = 0) -> Image.Image:
    """strength in (0,1]: channel-split jitter + horizontal tear. seed varies the
    tear pattern between frames -- exit mode ramps strength toward the last frame;
    constant mode (see render_card_frames) uses a fixed low strength but still needs
    a per-frame seed or the tear freezes into a static artifact instead of flickering."""
    import random
    r, g, b, a = img.split()
    dx = max(1, int(strength * 18))
    r = Image.merge("RGBA", (r, g, b, a)).transform(img.size, Image.AFFINE, (1, 0, -dx, 0, 1, 0))
    b_img = Image.merge("RGBA", (r.split()[0], g, b, a)).transform(img.size, Image.AFFINE, (1, 0, dx, 0, 1, 0))
    out = Image.merge("RGBA", (r.split()[0], g, b_img.split()[2], a))
    if strength > 0.15:
        px = out.load()
        w, h = out.size
        rng = random.Random(int(strength * 1000) + seed * 7919)
        for _ in range(max(1, int(strength * 6))):
            y = rng.randint(0, h - 1)
            tear = rng.randint(-dx * 2, dx * 2)
            row = [px[min(max(x + tear, 0), w - 1), y] for x in range(w)]
            for x in range(w):
                px[x, y] = row[x]
    return out


def render_card_frames(
    lines: list[str], n_frames: int, width: int, height: int,
    scale_mult: float = 1.0, glitch_mode: str = "exit",
) -> list[Image.Image]:
    base_font_size = int(fit_font_size(lines, width, height) * scale_mult)
    frames = []
    for i in range(n_frames):
        t = i / max(n_frames - 1, 1)
        # fast zoom-in from zero over RAMP_FRACTION of the duration, then hold at
        # full size -- no fade in on top of it (the zoom itself is the entrance)
        ramp_t = min(1.0, t / RAMP_FRACTION)
        eased = 1.0 - (1.0 - ramp_t) ** 3  # ease-out: fast start, settles into place
        depth = 1.0 - 0.85 * eased   # starts far (narrow), flattens once it arrives, then holds
        scale = 0.02 + 0.98 * eased  # from zero to full size, then holds at full size
        layer = render_text_layer(lines, width, height, max(4, int(base_font_size * scale)))
        warped = perspective_warp(layer, width, height, depth)

        if glitch_mode == "constant":
            # glitch present the whole time the card is fully in (post-ramp), at a low
            # steady strength -- Nuno: the film's own title should read as visually
            # distinct/unstable next to the plain cast cards, not just glitch on exit
            if ramp_t >= 1.0:
                warped = _glitch(warped, 0.22, seed=i)
        else:
            frames_from_end = n_frames - 1 - i
            if frames_from_end < GLITCH_FRAMES:
                glitch_strength = 1.0 - frames_from_end / GLITCH_FRAMES
                warped = _glitch(warped, glitch_strength)

        frames.append(warped)
    return frames


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def render_card_to_file(card: dict, index: int, fps: float, width: int, height: int, out_dir: Path) -> Path:
    n_frames = max(int(round(card["duration"] * fps)), 1)
    name = card.get("name") or slugify("_".join(card["lines"]))
    out_path = out_dir / f"{index:02d}_{name}.mov"

    scale_mult = card.get("scale_mult", 1.0)
    glitch_mode = card.get("glitch_mode", "exit")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        frames = render_card_frames(card["lines"], n_frames, width, height, scale_mult, glitch_mode)
        for i, frame in enumerate(frames):
            frame.save(tmp_path / f"f{i:06d}.png")

        subprocess.run(
            [
                "ffmpeg", "-y", "-framerate", str(fps),
                "-i", str(tmp_path / "f%06d.png"),
                "-c:v", "prores_ks", "-profile:v", "4444",
                "-pix_fmt", "yuva444p10le",
                str(out_path),
            ],
            check=True,
        )
    return out_path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cards_json", type=Path)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    args = ap.parse_args()

    cards = json.loads(args.cards_json.read_text())
    args.out_dir.mkdir(parents=True, exist_ok=True)

    written = []
    for i, card in enumerate(cards, start=1):
        path = render_card_to_file(card, i, args.fps, args.width, args.height, args.out_dir)
        written.append(path)
        print(f"wrote {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
