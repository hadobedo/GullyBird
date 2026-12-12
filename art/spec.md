# Gully Bird · sunset

864 × 1340. Top-left coordinates, square corners, paint in order, clip at screen edges. Alpha in percent. P COLOR_PURPLE #ae8ad8, M COLOR_THEME_ACCENT_PRIMARY #ec8fb7, B COLOR_PURE_BLACK, W COLOR_PURE_WHITE, A COLOR_PHONE_OS_BLUE #4c9dff. Fill sky P.

## Pipes

Left X repeats every 468. Preview (X, gap top G) = (354,516), (822,384). Draw shaft y 0 height 1200. Columns are x offset, width, colour, alpha.

    12 132 B 100
    18 120 P 100
    18 39 M 100
    30 12 W 48
    57 15 M 50
    111 27 B 20
    129 9 B 24

Erase x X y G width 156 height 288 with opaque P. Draw two collars at Y = G − 48 and G + 288. Same columns, height 48.

    0 156 B 100
    6 144 P 100
    6 48 M 100
    21 15 W 48
    120 30 B 23

Across each collar at X + 6 width 144, add these rows (y offset from Y, height, colour, alpha).

    0 6 B 100
    42 6 B 100
    6 6 W 45
    33 9 B 25

Collars need gap-relative positioning. Use 156 for rims and 132 for shaft collision if supported. With a fixed 156 hitbox, the outer 12 on each side of the shaft count as solid despite looking clear.

## Foreground

Nearest neighbour. sun.png (42,96,144). coast.png at (0,816,384), (384,816,384), (768,816,384). Transparent above y 1098. Keep G + 336 ≤ 1098 so both rims stay visible. This static strip covers pipe bases. Pink bands in clouds stand in for a sky gradient.

## Water

Full width static rows (y, height, colour, alpha). Last row ends at screen edge.

    1200 140 A 100
    1200 9 W 90
    1209 21 W 28
    1290 50 P 36

Scroll left with pipes. Repeat every 156 starting at x 0 in preview. W alpha 45 (x offset, y, width, height).

    6 1242 54 6
    72 1260 24 6
    108 1311 42 6

## Player and text

gull.png (192,612,96), hitbox (210,630,60,60). Score and messages W over B shadow 6 down. Center score at x 432, top 24. Preview 7 uses 12-unit cells, rows 11111/00001/00010/00100/00100/00100/00100. Center GET READY or GAME OVER at (432,480). Mockups are concepts. preview.png shows exact geometry.
