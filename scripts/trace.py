#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Traces the reference sticker into a half-block character grid.

Hand-drawing this guy never matched — the slanted lids, the smirk that hooks
back into the cheek, the crossed stick arms. So we sample the real artwork.

Each character cell covers two sub-rows, drawn with ▀ ▄ █, which buys 2x
vertical resolution and lands roughly square sub-pixels at our font metrics
(CHAR_W 7.8 vs LINE_H/2 7.7).
"""
import os
import sys
from PIL import Image

# The reference sticker is a third-party product photo, so it isn't committed.
# Supply your own copy to re-trace; the traced output (traced_art.py) is checked
# in, so make_portrait.py runs without it.
HERE       = os.path.dirname(os.path.abspath(__file__))
SRC        = os.environ.get("PORTRAIT_SRC",
                            os.path.join(HERE, os.pardir, "assets", "reference.png"))
COLS       = 74      # character columns
INK_LEVEL  = 110     # 0-255; below this is "black outline"
COVERAGE   = 0.22    # ink fraction needed to fill a sub-cell
ASPECT     = 7.8 / 7.7   # char advance width / half line-height


def load_ink(path):
    """Binary ink mask, cropped to the artwork's bounding box."""
    im = Image.open(path).convert("L")
    w, h = im.size
    px = im.load()
    ink = [[1 if px[x, y] < INK_LEVEL else 0 for x in range(w)] for y in range(h)]

    xs = [x for y in range(h) for x in range(w) if ink[y][x]]
    ys = [y for y in range(h) for x in range(w) if ink[y][x]]
    if not xs:
        sys.exit("no ink found — check INK_LEVEL")
    x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
    cropped = [row[x0:x1] for row in ink[y0:y1]]
    return cropped, x1 - x0, y1 - y0


def to_grid(ink, w, h, cols):
    """Downsample the mask to cols x subrows of booleans."""
    subrows = max(1, round(cols * (h / w) / ASPECT))
    cw, ch = w / cols, h / subrows
    grid = []
    for r in range(subrows):
        y0, y1 = int(r * ch), max(int(r * ch) + 1, int((r + 1) * ch))
        row = []
        for c in range(cols):
            x0, x1 = int(c * cw), max(int(c * cw) + 1, int((c + 1) * cw))
            total = (y1 - y0) * (x1 - x0)
            hit = sum(ink[y][x] for y in range(y0, y1) for x in range(x0, x1))
            row.append(hit / total >= COVERAGE)
        grid.append(row)
    return grid


# Cells to blank after tracing, as (row0, row1, col0, col1) fractions of the grid.
# The mouth's far-left taper drops ~2 rows below the rest of the stroke. At this
# resolution it detaches and reads as a second line running under the mouth, so
# the tail goes and the mouth starts where it's already full thickness.
ERASE = [
    # The stroke that drops from the right of the lip and curves down into the
    # arms. It is in the reference, but reads as a stray vertical line here.
    (0.362, 0.545, 0.593, 0.700),
]


# Regions collapsed to a single glyph row, as grid fractions.
# Glyphs sit 13px tall on a 15.4px line, so a 2.4px seam runs between every row.
# On a 2-3 row thick near-horizontal stroke that seam reads as a second line
# running under the first. Collapsing the mouth to one row per column kills it.
THIN = [
    (0.329, 0.376, 0.203, 0.622),   # the mouth, stopping short of its hook
]


def thin(art, cols):
    rows = len(art)
    grid = [list(l.ljust(cols)) for l in art]
    for r0, r1, c0, c1 in THIN:
        R0, R1 = round(r0 * rows), round(r1 * rows)
        for c in range(round(c0 * cols), round(c1 * cols)):
            filled = [r for r in range(R0, R1) if 0 <= r < rows and grid[r][c] != " "]
            if not filled:
                continue
            keep = filled[len(filled) // 2]       # follow the stroke's centreline
            for r in filled:
                grid[r][c] = " "
            grid[keep][c] = "█"                   # uniform weight along its length
    return ["".join(g).rstrip() for g in grid]


def erase(art, cols):
    rows = len(art)
    grid = [list(l.ljust(cols)) for l in art]
    for r0, r1, c0, c1 in ERASE:
        for r in range(round(r0 * rows), round(r1 * rows)):
            for c in range(round(c0 * cols), round(c1 * cols)):
                if 0 <= r < rows and 0 <= c < cols:
                    grid[r][c] = " "
    return ["".join(g).rstrip() for g in grid]


def to_chars(grid, cols):
    """Pair sub-rows into ▀ ▄ █ glyphs."""
    if len(grid) % 2:
        grid.append([False] * cols)
    out = []
    for i in range(0, len(grid), 2):
        top, bot = grid[i], grid[i + 1]
        line = "".join(
            "█" if top[c] and bot[c] else "▀" if top[c] else "▄" if bot[c] else " "
            for c in range(cols)
        )
        out.append(line.rstrip())
    return out


# The raised finger, as fractions of the grid so it survives a resolution change.
# Bounded above the forearm's diagonal so the arm stays on the base layer.
# Just the raised shaft and its tip — the knuckle, fist and forearm stay on the
# base layer so the finger appears to spring out of a hand that's already there.
FINGER_FRAC = (0.406, 0.492, 0.930, 1.0)   # row0, row1, col0, col1


def finger_box(rows, cols):
    r0, r1, c0, c1 = FINGER_FRAC
    return (round(r0 * rows), round(r1 * rows), round(c0 * cols), cols)


def split(art, cols):
    """Peel the finger box off onto its own layer."""
    r0, r1, c0, c1 = finger_box(len(art), cols)
    base, finger = [], []
    for r, line in enumerate(art):
        padded = line.ljust(c1)
        if r0 <= r < r1:
            base.append((padded[:c0] + " " * (c1 - c0) + padded[c1:]).rstrip())
            finger.append(padded[c0:c1].rstrip())
        else:
            base.append(line)
    while base and not base[-1].strip():
        base.pop()
    return base, finger


if __name__ == "__main__":
    cols = int(sys.argv[1]) if len(sys.argv) > 1 else COLS
    ink, w, h = load_ink(SRC)
    art = erase(to_chars(to_grid(ink, w, h, cols), cols), cols)
    base, finger = split(art, cols)
    box = finger_box(len(art), cols)
    print(f"# source {w}x{h} -> {cols} cols x {len(art)} rows; finger box {box}",
          file=sys.stderr)

    def dump(name, rows):
        body = "".join(f'    "{r}",\n' for r in rows)
        return f"{name} = [\n{body}]\n"

    out = (
        "# -*- coding: utf-8 -*-\n"
        "# GENERATED by trace.py from the reference sticker. Do not hand-edit;\n"
        "# rerun `python3 trace.py <cols>` instead.\n\n"
        + dump("BASE", base)
        + "\n"
        + dump("FINGER", finger)
        + f"\nFINGER_ROW = {box[1] - 1}\n"
        + f"FINGER_COL = {box[2]}\n"
    )
    with open(os.path.join(HERE, "traced_art.py"), "w", encoding="utf-8") as f:
        f.write(out)
    print(f"# wrote scripts/traced_art.py  ({len(base)} base rows, {len(finger)} finger rows)",
          file=sys.stderr)
