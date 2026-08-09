<!--
  The portrait draws itself: every row is wiped in by its own SMIL-animated
  clipPath, then both raised fingers spring up on their own layers.

  scripts/trace.py         reference image -> half-block character grid
  scripts/traced_art.py    generated; do not hand-edit
  scripts/make_portrait.py character grid -> assets/portrait.svg

  Rebuild:  python3 scripts/make_portrait.py
  Re-trace: PORTRAIT_SRC=/path/to/reference.png python3 scripts/trace.py 148
-->

<div align="center">
  <img src="assets/portrait.svg" width="820" alt="ASCII portrait typing itself out in a terminal" />
</div>
