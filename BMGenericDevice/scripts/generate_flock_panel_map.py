#!/usr/bin/env python3
"""Generate include/FlockPanelMap.h - the tables for the Flock costume's 16x16
WS2812B "solar panel" sheet (BTF-Lighting 16x16 flexible matrix), for all four
mounting rotations.

The sheet is wired as the vendor diagram shows: rows, serpentine, data in at
the top-right corner (LED 0), data out at the bottom-right. That is the
WIRING orientation - the sheet held LED-side up with its input wire at the
top right. How it ends up mounted on the head piece is anyone's guess until
it is glued in, so instead of baking one orientation this emits a table set
per quarter turn and the firmware picks one at runtime (BLE 0x8B, persisted):
tap 90 degrees in the app until the picture is upright.

Rotation semantics: "turn the PICTURE n quarter turns clockwise". Picture
space is what the app sends (row 0 the top row); every table below is
computed in picture space, so a rotated set keeps rain falling, text reading
and the sweep running left -> right as mounted.

Per orientation:
  map    {x, y, seg, vdist} per physical LED. x 0 left -> 255 right, y 0
         bottom -> 255 top (so panel_rain falls, panel_fire rises), seg four
         vertical bands 0 left -> 3 right, vdist 255 at a band's left edge
         falling to 0 at its right edge (the same convention as the bike's
         rack matrix, which these effects were tuned on).
  order  logical playback order for setRenderOrder(): a left -> right wipe,
         so every 1D effect (streams, meteors, cylon...) crosses the panel
         as a front instead of snaking the serpentine. The direction toggle
         reverses it at runtime.
  grid   grid[row * width + col] -> LOGICAL playback position for
         setMatrixGrid(): the display overlay's rows and columns.

Wiring is a constant below. To confirm it on hardware run the app's wiring
test (BLE 0x83): a red top edge, a green left column and a readable white F
mean the layout AND the chosen rotation are right; a mirrored F names a
flip (set START_CORNER), a shredded F means LAYOUT is wrong.

Run from anywhere:  python3 BMGenericDevice/scripts/generate_flock_panel_map.py
"""

import os

WIDTH = 16
HEIGHT = 16
SEGMENTS = 4

# Wiring, in the sheet's own orientation (held with its input wire top-right):
#   'row_serpentine'     rows of WIDTH, alternating direction (the vendor
#                        diagram for this sheet)
#   'column_serpentine'  columns of HEIGHT, alternating direction
# START_CORNER is where LED 0 sits: 'top_left' | 'top_right' | 'bottom_left'
# | 'bottom_right'. The first run leaves that corner along its row (or column).
LAYOUT = 'row_serpentine'
START_CORNER = 'top_right'


def sheet_position(p):
    """Physical LED index -> (col, row) on the sheet, col 0 left, row 0 TOP."""
    if LAYOUT == 'row_serpentine':
        row, k = divmod(p, WIDTH)
        col = WIDTH - 1 - k if row % 2 == 1 else k
    elif LAYOUT == 'column_serpentine':
        col, k = divmod(p, HEIGHT)
        row = HEIGHT - 1 - k if col % 2 == 1 else k
    else:
        raise ValueError(f"unknown LAYOUT {LAYOUT!r}")
    # The formulas above start at the top-left; the start corner flips them.
    if START_CORNER.endswith('right'):
        col = WIDTH - 1 - col
    if START_CORNER.startswith('bottom'):
        row = HEIGHT - 1 - row
    return col, row


def picture_to_sheet(pc, pr, quarter_turns):
    """Where picture cell (pc, pr) lands on the sheet once the picture is
    turned quarter_turns clockwise. Picture dims are the sheet's, swapped for
    odd turns."""
    w, h = (WIDTH, HEIGHT) if quarter_turns % 2 == 0 else (HEIGHT, WIDTH)
    c, r = pc, pr
    for _ in range(quarter_turns):
        # One clockwise quarter turn of a w x h image: the left column becomes
        # the top row, read left -> right from the bottom of that column.
        c, r, w, h = h - 1 - r, c, h, w
    return c, r


def tables_for(quarter_turns):
    """(width, height, map_entries, order, grid) in picture space."""
    mw, mh = (WIDTH, HEIGHT) if quarter_turns % 2 == 0 else (HEIGHT, WIDTH)
    sheet_to_led = {}
    for p in range(WIDTH * HEIGHT):
        sheet_to_led[sheet_position(p)] = p
    assert len(sheet_to_led) == WIDTH * HEIGHT, "wiring maps two LEDs to one cell"

    # Picture-space position of every physical LED.
    picture = [None] * (WIDTH * HEIGHT)
    for pr in range(mh):
        for pc in range(mw):
            p = sheet_to_led[picture_to_sheet(pc, pr, quarter_turns)]
            assert picture[p] is None
            picture[p] = (pc, pr)

    entries = []
    for p in range(WIDTH * HEIGHT):
        pc, pr = picture[p]
        rn = pc / (mw - 1)                     # the left -> right progression
        x = round(rn * 255)
        y = round((mh - 1 - pr) * 255 / (mh - 1))
        seg = min(SEGMENTS - 1, int(rn * SEGMENTS))
        frac = rn * SEGMENTS - seg
        vdist = round((1 - frac) * 255)
        entries.append((x, y, seg, vdist, rn, pc, pr))

    order = sorted(range(len(entries)), key=lambda p: (entries[p][4], entries[p][5], entries[p][6]))
    inverse_order = [0] * len(order)
    for logical, physical in enumerate(order):
        inverse_order[physical] = logical

    grid = [0] * (mw * mh)
    for p, (_, _, _, _, _, pc, pr) in enumerate(entries):
        grid[pr * mw + pc] = inverse_order[p]
    assert sorted(grid) == list(range(mw * mh)), "grid is not a permutation"
    return mw, mh, entries, order, grid


def main():
    out = os.path.join(os.path.dirname(__file__), "..", "include", "FlockPanelMap.h")
    with open(out, "w") as f:
        f.write("// GENERATED by scripts/generate_flock_panel_map.py - do not hand-edit.\n")
        f.write(f"// {WIDTH}x{HEIGHT} Flock solar-panel matrix, wiring '{LAYOUT}' from\n")
        f.write(f"// '{START_CORNER}'. One table set per mounting rotation (quarter turns\n")
        f.write("// clockwise of the picture), all in picture space: x 0 left -> 255\n")
        f.write("// right, y 0 bottom -> 255 top, seg four left -> right bands, vdist 255\n")
        f.write("// at a band's left edge -> 0 at its right; the stream order is a\n")
        f.write("// left -> right wipe; the grid is the display's rows and columns.\n")
        f.write("#ifndef FLOCK_PANEL_MAP_H\n#define FLOCK_PANEL_MAP_H\n\n")
        f.write("#include <LightShow.h>\n\n")
        f.write(f"#define FLOCK_PANEL_WIDTH {WIDTH}\n")
        f.write(f"#define FLOCK_PANEL_HEIGHT {HEIGHT}\n")
        f.write(f"#define FLOCK_PANEL_LED_COUNT {WIDTH * HEIGHT}\n")
        f.write(f"#define FLOCK_PANEL_SEGMENTS {SEGMENTS}\n")
        f.write("#define FLOCK_PANEL_ROTATIONS 4\n\n")
        f.write("// One orientation's tables, with the picture's own width/height (swapped\n")
        f.write("// from the sheet's for the odd quarter turns).\n")
        f.write("struct FlockPanelTables {\n")
        f.write("    uint8_t width;\n    uint8_t height;\n")
        f.write("    const PanelPixel *map;    // per physical LED, see setPixelMap\n")
        f.write("    const uint16_t *order;    // logical -> physical, see setRenderOrder\n")
        f.write("    const uint16_t *grid;     // row-major LOGICAL positions, see setMatrixGrid\n")
        f.write("};\n\n")

        for q in range(4):
            mw, mh, entries, order, grid = tables_for(q)
            f.write(f"// ---- {q * 90} degrees: picture {mw}x{mh} ----\n")
            f.write(f"// {{x, y, seg, vdist}} per physical LED, {WIDTH} per line = one wired row.\n")
            f.write(f"const PanelPixel FLOCK_PANEL_MAP_R{q}[FLOCK_PANEL_LED_COUNT] = {{\n")
            per_line = WIDTH if LAYOUT == 'row_serpentine' else HEIGHT
            for p0 in range(0, len(entries), per_line):
                cells = ", ".join(f"{{{x},{y},{s},{v}}}" for x, y, s, v, *_ in entries[p0:p0 + per_line])
                f.write(f"    {cells},  // led {p0}..{p0 + per_line - 1}\n")
            f.write("};\n\n")
            f.write(f"const uint16_t FLOCK_PANEL_STREAM_ORDER_R{q}[FLOCK_PANEL_LED_COUNT] = {{\n")
            for i0 in range(0, len(order), 16):
                f.write("    " + ", ".join(f"{p:3d}" for p in order[i0:i0 + 16]) + ",\n")
            f.write("};\n\n")
            f.write(f"// grid[row * {mw} + col], row 0 = top row of the picture.\n")
            f.write(f"const uint16_t FLOCK_PANEL_GRID_R{q}[FLOCK_PANEL_LED_COUNT] = {{\n")
            for i0 in range(0, len(grid), mw):
                f.write("    " + ", ".join(f"{p:3d}" for p in grid[i0:i0 + mw]) + ",\n")
            f.write("};\n\n")

        f.write("// Indexed by quarter turns clockwise (BLE 0x8B).\n")
        f.write("const FlockPanelTables FLOCK_PANEL_TABLES[FLOCK_PANEL_ROTATIONS] = {\n")
        for q in range(4):
            mw, mh = (WIDTH, HEIGHT) if q % 2 == 0 else (HEIGHT, WIDTH)
            f.write(f"    {{{mw}, {mh}, FLOCK_PANEL_MAP_R{q}, FLOCK_PANEL_STREAM_ORDER_R{q}, FLOCK_PANEL_GRID_R{q}}},\n")
        f.write("};\n\n#endif // FLOCK_PANEL_MAP_H\n")

    print(f"wrote {os.path.normpath(out)}: {WIDTH * HEIGHT} LEDs, wiring '{LAYOUT}' "
          f"from '{START_CORNER}', 4 rotations")


if __name__ == "__main__":
    main()
