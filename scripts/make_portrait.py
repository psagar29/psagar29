#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Renders assets/portrait.svg — a self-typing terminal portrait.

Technique (same family as navi3582/animated-github-profile): every row gets its
own <clipPath> whose rect width is animated 0 -> full with SMIL, staggered by
row. No JS, no CSS keyframes, no external fonts — GitHub's <img> sandbox strips
those, but SMIL survives.

The artwork comes from trace.py. The finger rides its own layer so it can pop
in once everything else has settled.
"""
import os
from traced_art import BASE, FINGER, FINGER_ROW, FINGER_COL

# ---------- artwork grid ----------
# The portrait is drawn as merged <rect> runs on exactly the metrics the ▀▄█
# glyphs used, so the shape and blocky staircase are identical — but the rows
# actually touch.
#
# Why not glyphs: a block glyph inks 13px inside a 15.4px line, so a 2.4px seam
# runs between every row. Everywhere else that's just texture, but the mouth is
# a near-horizontal 2-3 row band, so the seam ran down its whole length and cut
# it into two parallel lines. Thinning the mouth to one row only traded that for
# disconnected steps. Rects tile exactly, so a thick band renders as one solid
# stroke — and it no longer depends on the viewer's font metrics either.
CELL_W  = 7.8           # sub-cell width  (was the glyph advance)
CELL_H  = 7.7           # sub-cell height (was half the line height)
ROW_H   = CELL_H * 2    # one character row = two sub-rows
OVERLAP = 0.35          # rect bleed, to defeat anti-aliased seams
FS      = 13.0
CHAR_W  = CELL_W
LINE_H  = ROW_H

# ---------- caption type, deliberately larger than the art cells ----------
# The portrait is ~150 cells wide; if the captions shared its font-size they'd
# be unreadable once the image is scaled down in a README.
TEXT_FS = 21.0
TEXT_CW = 12.6
TEXT_LH = 28.0

PAD_X   = 22.0
PAD_Y   = 16.0
GAP     = 16.0          # breathing room between captions and artwork
CHROME  = 34.0
RADIUS  = 10.0

# ---------- palette (reads correctly on GitHub light AND dark) ----------
BG      = "#0d1117"
BORDER  = "#30363d"
BAR     = "#161b22"
FG      = "#c9d1d9"
DIM     = "#6e7681"
GREEN   = "#3fb950"
CURSOR  = "#c9d1d9"   # same ink as everything else

# ---------- timing ----------
STAGGER = 0.035
WIPE    = 0.30
PAUSE   = 0.30
POP     = 0.52

# One ink for everything — prompt, arrows and all three lines — so the type
# matches the portrait instead of splitting into green/bright/dim tiers.
PROLOGUE = [("pranav@github", FG), (" ~ ", FG), ("% ./whoami.sh", FG)]
EPILOGUE = [
    [("→ ", FG), ("always curious", FG)],
    [("→ ", FG), ("absolute learning machine", FG)],
    [("→ ", FG), ("in pursuit of greatness", FG)],
]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# The left hand gets a raised finger too — the right one mirrored, standing up
# out of the knuckle. The reference's left hand is relaxed, so this is added.
# Peeling the hand's existing diagonal instead just un-squashes a stroke, which
# doesn't read as a finger going up.
#
# The crossing forearm runs straight through here, so a halo one cell wider than
# the finger is knocked out of the base. That's the same occlusion the reference
# uses where the arm passes in front of the torso: the finger reads as being in
# front rather than fused to the arm.
# The figure already has a second raised finger — its own left hand, up in the
# middle of the crossed arms. Nothing needs inventing; peel that stroke onto its
# own layer so it pops like the right one. This box is its tip and shaft, ending
# just above the knuckle at row 46 so the hand stays put and the finger springs
# out of it.
LEFT_BOX = (39, 46, 76, 89)     # row0, row1, col0, col1 (half-open)
LEFT_ROW = LEFT_BOX[1] - 1
LEFT_COL = LEFT_BOX[2]


def composite():
    """BASE arrives with the right finger already peeled out by trace.py; peel
    the left hand's finger here the same way."""
    width = max(len(r) for r in BASE)
    rows = [list(r.ljust(width)) for r in BASE]
    r0, r1, c0, c1 = LEFT_BOX
    left = []
    for r in range(r0, r1):
        left.append("".join(rows[r][c0:c1]).rstrip())
        for c in range(c0, c1):
            rows[r][c] = " "
    return ["".join(r).rstrip() for r in rows], width, left


def row_rects(line, x0, ytop, fill):
    """One character row -> merged horizontal rect runs, two sub-rows deep.

    '█' fills both sub-rows, '▀' the upper, '▄' the lower. Adjacent cells merge
    into one rect, so neighbours share an edge instead of a seam.
    """
    out = []
    for half, want in ((0, "█▀"), (1, "█▄")):
        run = None
        for c in range(len(line) + 1):
            on = c < len(line) and line[c] in want
            if on and run is None:
                run = c
            elif not on and run is not None:
                # Grown by OVERLAP on all sides. Rects that merely share an edge
                # still leave a 1px anti-aliased seam where the rasterizer blends
                # both edges against the background; overlapping removes it. The
                # fill is flat and opaque, so the overlap is invisible.
                out.append(
                    f'<rect x="{x0 + run * CELL_W - OVERLAP:.2f}" '
                    f'y="{ytop + half * CELL_H - OVERLAP:.2f}" '
                    f'width="{(c - run) * CELL_W + 2 * OVERLAP:.2f}" '
                    f'height="{CELL_H + 2 * OVERLAP:.2f}" fill="{fill}"/>'
                )
                run = None
    return "".join(out)


def build():
    art, cols, LEFT_FINGER = composite()
    W = max(cols * CHAR_W, 46 * TEXT_CW) + PAD_X * 2

    defs, body = [], []
    seq = 0                      # stagger index, drives the typing order
    y = CHROME + PAD_Y

    def emit(content, y, begin, fs, cw, dur=WIPE):
        """One typed line: clip + text + a cursor that rides the wipe edge."""
        cid = f"c{len(defs)}"
        defs.append(
            f'<clipPath id="{cid}"><rect x="0" y="{y - fs:.1f}" width="0" '
            f'height="{fs * 1.4:.1f}">'
            f'<animate attributeName="width" from="0" to="{W:.1f}" '
            f'begin="{begin:.2f}s" dur="{dur:.2f}s" fill="freeze"/></rect></clipPath>'
        )
        x = PAD_X
        parts = [f'<g clip-path="url(#{cid})">']
        for txt, col in content:
            if txt:
                parts.append(
                    f'<text x="{x:.1f}" y="{y:.1f}" xml:space="preserve" fill="{col}" '
                    f'font-size="{fs}" textLength="{len(txt) * cw:.1f}" '
                    f'lengthAdjust="spacingAndGlyphs">{esc(txt)}</text>'
                )
            x += len(txt) * cw
        parts.append("</g>")
        body.append("".join(parts))

        span = sum(len(s) for s, _ in content)
        if span:
            travel = dur * min(1.0, span * cw / W)
            body.append(
                f'<rect x="{PAD_X:.1f}" y="{y - fs + 1.5:.1f}" width="{cw:.1f}" '
                f'height="{fs:.1f}" fill="{CURSOR}" opacity="0">'
                f'<set attributeName="opacity" to="0.85" begin="{begin:.2f}s"/>'
                f'<animate attributeName="x" from="{PAD_X:.1f}" '
                f'to="{PAD_X + span * cw:.1f}" begin="{begin:.2f}s" '
                f'dur="{travel:.2f}s" fill="freeze"/>'
                f'<set attributeName="opacity" to="0" '
                f'begin="{begin + travel:.2f}s"/></rect>'
            )

    # --- prologue ---
    y += TEXT_LH
    emit(PROLOGUE, y, seq * STAGGER, TEXT_FS, TEXT_CW, dur=0.45)
    seq += 1
    y += GAP

    # --- portrait ---
    art_top = y
    for i, line in enumerate(art):
        if line.strip():
            cid = f"a{i}"
            top = art_top + i * ROW_H
            defs.append(
                f'<clipPath id="{cid}"><rect x="0" y="{top - OVERLAP:.2f}" width="0" '
                f'height="{ROW_H + 2 * OVERLAP:.2f}">'
                f'<animate attributeName="width" from="0" to="{W:.1f}" '
                f'begin="{seq * STAGGER:.2f}s" dur="{WIPE:.2f}s" fill="freeze"/>'
                f'</rect></clipPath>'
            )
            body.append(
                f'<g clip-path="url(#{cid})">{row_rects(line, PAD_X, top, FG)}</g>'
            )
            # cursor riding the wipe edge — this is what makes it read as typing
            span = len(line)
            travel = WIPE * min(1.0, span * CELL_W / W)
            begin = seq * STAGGER
            body.append(
                f'<rect x="{PAD_X:.1f}" y="{top:.2f}" width="{CELL_W:.1f}" '
                f'height="{ROW_H:.2f}" fill="{CURSOR}" opacity="0">'
                f'<set attributeName="opacity" to="0.85" begin="{begin:.2f}s"/>'
                f'<animate attributeName="x" from="{PAD_X:.1f}" '
                f'to="{PAD_X + span * CELL_W:.1f}" begin="{begin:.2f}s" '
                f'dur="{travel:.2f}s" fill="freeze"/>'
                f'<set attributeName="opacity" to="0" '
                f'begin="{begin + travel:.2f}s"/></rect>'
            )
        seq += 1
    y = art_top + len(art) * ROW_H

    def pop_finger(lines, col, base_row, begin):
        """A finger layer that springs up out of the hand it sits on."""
        n = len(lines)
        base_y = art_top + (base_row + 1) * ROW_H
        rects = "".join(
            row_rects(fl, PAD_X + col * CELL_W, -(n - i) * ROW_H, FG)
            for i, fl in enumerate(lines) if fl.strip()
        )
        return (
            f'<g transform="translate(0 {base_y:.2f})">'
            f'<g opacity="0" transform="scale(1 0)">'
            f'<set attributeName="opacity" to="1" begin="{begin:.2f}s"/>'
            # keySplines control points must stay within [0,1] or SMIL treats
            # the animation as in error and skips it entirely. The overshoot
            # lives in `values`, not in the easing curve.
            f'<animateTransform attributeName="transform" type="scale" '
            f'values="1 0; 1 1.14; 1 0.95; 1 1" keyTimes="0; 0.58; 0.82; 1" '
            f'begin="{begin:.2f}s" dur="{POP:.2f}s" fill="freeze" '
            f'calcMode="spline" keySplines="0 0 0.2 1; 0.4 0 0.6 1; 0.4 0 0.6 1"/>'
            f'{rects}</g></g>'
        )

    # --- the punchline: right hand first, then the left a beat later ---
    finger_at = (1 + FINGER_ROW) * STAGGER + WIPE + PAUSE
    left_at = finger_at + 0.34
    body.append(pop_finger(FINGER, FINGER_COL, FINGER_ROW, finger_at))
    body.append(pop_finger(LEFT_FINGER, LEFT_COL, LEFT_ROW, left_at))
    finger_at = left_at

    # --- epilogue ---
    y += GAP
    t0 = finger_at + POP + 0.15
    for i, spans in enumerate(EPILOGUE):
        y += TEXT_LH
        emit(spans, y, t0 + i * 0.30, TEXT_FS, TEXT_CW, dur=0.42)

    # --- blinking cursor, parks under the last line ---
    y += TEXT_LH
    blink = t0 + len(EPILOGUE) * 0.30
    body.append(
        f'<rect x="{PAD_X:.1f}" y="{y - TEXT_FS + 1.5:.1f}" width="{TEXT_CW:.1f}" '
        f'height="{TEXT_FS:.1f}" fill="{CURSOR}" opacity="0">'
        f'<set attributeName="opacity" to="1" begin="{blink:.2f}s"/>'
        f'<animate attributeName="opacity" values="1;1;0;0;1" dur="1.1s" '
        f'begin="{blink:.2f}s" repeatCount="indefinite"/></rect>'
    )

    H = y + PAD_Y

    lights = "".join(
        f'<circle cx="{PAD_X + i * 17:.1f}" cy="{CHROME / 2:.1f}" r="5.5" fill="{c}"/>'
        for i, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f"))
    )
    title = (
        f'<text x="{W / 2:.1f}" y="{CHROME / 2 + 4:.1f}" text-anchor="middle" '
        f'fill="{DIM}" font-size="12">pranav@github — ~/psagar29</text>'
    )

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
        f'viewBox="0 0 {W:.1f} {H:.1f}" role="img" '
        f'aria-label="ASCII portrait of a stick figure raising his middle finger, '
        f'typing itself out in a terminal" '
        f'font-family="ui-monospace,SFMono-Regular,SF Mono,Menlo,Consolas,Liberation Mono,monospace" '
        f'font-size="{TEXT_FS}">'
        f'<defs>{"".join(defs)}</defs>'
        f'<rect x="0.5" y="0.5" width="{W - 1:.1f}" height="{H - 1:.1f}" rx="{RADIUS}" '
        f'fill="{BG}" stroke="{BORDER}"/>'
        f'<path d="M0.5 {CHROME:.1f} V{RADIUS + 0.5} a{RADIUS} {RADIUS} 0 0 1 {RADIUS} {-RADIUS} '
        f'H{W - RADIUS - 0.5:.1f} a{RADIUS} {RADIUS} 0 0 1 {RADIUS} {RADIUS} V{CHROME:.1f} Z" fill="{BAR}"/>'
        f'<line x1="0.5" y1="{CHROME:.1f}" x2="{W - 0.5:.1f}" y2="{CHROME:.1f}" stroke="{BORDER}"/>'
        f'{lights}{title}{"".join(body)}</svg>'
    )


if __name__ == "__main__":
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = os.path.join(here, "assets", "portrait.svg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    svg = build()
    with open(out, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"wrote {out}  ({len(svg):,} bytes)")
