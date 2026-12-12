#!/usr/bin/env python3
"""Gully Bird: geometry shared with app.c through build/geom.h.

One moving picture holds every shaft and both its collars. Transparent pixels show
the same sky, sun and coast through every gap. INT(1) scrolls just the waves.
INT(2), INT(4), INT(5) each show 32 gull heights, staggered by FINE.
The fallback screen uses INT(1) and INT(6) for shafts and waves, INT(0) for gaps.
Texts: 0 score, 1 message (ready / game over / paused), 2 best.
"""
import os, sys
from math import gcd
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'FruitBasket/sdk/layout'))
from phonekit import App, look, picture
from phonekit.look import pt
from phonekit.ui import *
sys.path.insert(0, os.path.join(HERE, 'FruitBasket/apps'))
from author import ABOUT, CREDITS

W = 864                     # field width
FIELD_H = 1340              # field height: the page between the nav bar and the bottom edge
LAND_Y = 1200               # top of the ground (400 original px * 3)
# the sunset look (art/spec.md, art/*.png): purple sky, purple and pink towers, a sea for ground
SKY, PINK, LIT, INK, SEA = 'COLOR_PURPLE', 'COLOR_THEME_ACCENT_PRIMARY', 'COLOR_PURE_WHITE', 'COLOR_PURE_BLACK', 'COLOR_PHONE_OS_BLUE'
ART = os.path.join(HERE, 'art')

BIRD_X, BIRD_W, BIRD_H = 240, 60, 60   # the hitbox (reFlappy: 20x20 px at x 80); the gull picture is GULL_S square
GULL_S = 96                 # 32 art pixels, centred on the hitbox
ROWS, BIRD_STEP = 32, 36    # bird top = row * BIRD_STEP + layer * FINE (row 31, layer 2: 1140, on the ground)
LAYERS = 3                  # copies of the bird's 32 rows, FINE apart: 96 heights
FINE = BIRD_STEP // LAYERS
BIRD_INTS = (2, 4, 5)       # the layers' values
TOWER_W, TOWER_D = 156, 540 # 52 px wide, 180 px between left edges
SCROLL = 15                 # 5 px per phase, two phases every five 60 Hz frames
PHASES = TOWER_D // SCROLL
WAVE_D = 180                # whole repeats per pipe interval, so the sea wraps with the scroll
COLS = 3                    # static background strips, also used for gaps on older hosts
COL_W = W // COLS
RIM_H, INSET = 48, 12       # the 156-wide collar overhangs a 132-wide shaft
FIELD = 256                 # one square BC7 texture, stretched to W x LAND_Y
BLOCKS = FIELD // 4
PATCH = 16                  # 16 BC7 blocks (64 texels) across, a pipe plus its offset into the first block
assert (PATCH - 1) * W >= TOWER_W * BLOCKS and PATCH * W <= TOWER_D * BLOCKS
GAP_H, GAP_B0, GAP_BSTEP, NGAP = 288, 603, 69, 7   # gap bottoms 603..1017
RING = 10
assert PHASES * SCROLL == TOWER_D
assert TOWER_D % WAVE_D == WAVE_D % SCROLL == 0
assert COLS * COL_W == W and COL_W <= TOWER_D - TOWER_W, 'two pipes must never occupy the same strip'
assert (ROWS - 1) * BIRD_STEP + (LAYERS - 1) * FINE + BIRD_H == LAND_Y

app = App(name='Gully Bird', slug='gullybird', glyph='audio_play', about=ABOUT, credits=CREDITS, no_credits=(0,),
          version='0.1', changes='First release',
          description='Fly a gull through the gaps between beach towers. One button.', **look.app_args())
look.use(app, {0: app.name})


FALLBACK = False


@app.variant
def fallback(on):
    global FALLBACK
    FALLBACK = on
    # Different binding trees must never reuse a screen name in the same game.
    app.root_tag = app.root_tag + 'f' if on else app.root_tag[:-1]


def box(name, color, x, y, w, h, alpha=None):
    """A rect at (x, y) in its parent, clipped to the field's width (no negative margins); None if nothing is left."""
    x0, x1 = max(0, x), min(W, x + w)
    if x1 <= x0: return None
    return rect(name, color=color, alpha=alpha,
                lp=LP(w=x1 - x0, h=h, ha='HALIGN_LEFT', m=(x0, y, 0, 0)))


def tower_xs(p):
    """Pipe x's on screen at phase p (pipes sit at k * TOWER_D - p * SCROLL)."""
    return [x for x in range(-p * SCROLL, W, TOWER_D) if x > -TOWER_W]


# Purple at 80% over the black outline makes the body darker than the sky.
SHAFT = ((INSET, TOWER_W - 2 * INSET, INK, None), (18, 120, SKY, 80), (18, 39, PINK, None),
         (30, 12, LIT, 48), (57, 15, PINK, 50), (111, 27, INK, 20), (129, 9, INK, 24))


def tower(i, x):
    return [box('RECT_T%d_%d' % (i, n), c, x + dx, 0, w, LAND_Y, alpha=a) for n, (dx, w, c, a) in enumerate(SHAFT)]


def waves(p):
    path, value = (INT(1), p) if p < 32 else (INT(6), p - 32)
    k = []
    if FALLBACK:
        for i, x in enumerate(tower_xs(p)): k += tower(i, x)
    for i in range(W // WAVE_D + 2):
        x = i * WAVE_D - p * SCROLL % WAVE_D
        k += [box('RECT_V%d_%d' % (i, n), LIT, x + dx, y, w, 6, alpha=45)
              for n, (dx, y, w) in enumerate(((6, 1242, 54), (72, 1260, 24), (108, 1311, 42)))]
    return panel('PAN_Waves%d' % p, [e for e in k if e], FILL(), binding=bind_if('Visible', path, value))


FLAP = ('gull_up', 'gull_mid', 'gull_down')   # the wing-flap frames (art/flap.md); app.c swaps them with phone_frame()
# Live page slot 0 starts clear. FruitBasket reclaims its grid icon when the app closes.
TEX_FIELD = app.picture(Image.new('RGBA', (FIELD, FIELD)), FIELD, slot='field')
TEX_GULL = app.picture(Image.open(os.path.join(ART, 'gull_mid.png')).convert('RGBA'), 128, slot='gull')
TEX_SUN = app.picture(Image.open(os.path.join(ART, 'sun.png')).convert('RGBA'), 128)
# Use the same sky pixels for the backdrop and the windows, including on hosts with a different tint for COLOR_PURPLE.
SKY_RGB = '#ae8ad8'
TEX_SKY = app.picture(Image.new('RGBA', (128, 128), SKY_RGB))
COAST_Y = 816
coast = Image.open(os.path.join(ART, 'coast.png')).convert('RGBA')
assert GAP_B0 - GAP_H - RIM_H >= 96 + 144   # even the highest collar clears the sun
assert GAP_B0 + (NGAP - 1) * GAP_BSTEP + RIM_H <= COAST_Y + 3 * coast.getbbox()[1]
# Tile the original coast at 3x, then split it on the same boundaries as the windows.
shore = Image.new('RGBA', (W // 3, coast.height), SKY_RGB)
for x in range(0, shore.width, coast.width): shore.alpha_composite(coast, (x, 0))
TEX_COAST = [app.picture(shore.crop((c * COL_W // 3, 0, (c + 1) * COL_W // 3, shore.height))
                         .resize((128, 128), Image.Resampling.NEAREST)) for c in range(COLS)]


def digit(c, value):
    """Alpha on the image itself: images inside initially hidden panels can stay blank."""
    base = NGAP + 1
    return bind_alpha(INT(0), {v: 100 for v in range(base ** COLS) if v // base ** c % base == value}, default=0)


def background(c, cover=False):
    """Restore the same sky and shore wherever a phase includes a shaft that hasn't entered play yet."""
    x = c * COL_W
    def tile(name, tex, left, y, w, h):
        return image('IMG_%s%d%s' % (name, c, 'Cover' if cover else ''), tex,
                     LP(w=w, h=h, ha='HALIGN_LEFT', m=(left, y, 0, 0)), fill=True,
                     binding=digit(c, 0) if cover else None)
    k = [tile('Sky', TEX_SKY, x, 0, COL_W, COAST_Y),
         tile('Coast', TEX_COAST[c], x, COAST_Y, COL_W, LAND_Y - COAST_Y)]
    if c == 0: k.append(tile('Sun', TEX_SUN, 42, 96, 144, 144))
    return k


def window(c, g):
    top = GAP_B0 + g * GAP_BSTEP - GAP_H
    return image('IMG_W%d_%d' % (c, g), TEX_SKY,
                 LP(w=COL_W, h=GAP_H, ha='HALIGN_LEFT', m=(c * COL_W, top, 0, 0)),
                 fill=True, binding=digit(c, g + 1))


def gull(i, layer):
    """The gull picture at row i of layer `layer` (bind_alpha: an image in a hidden panel stays blank once shown)."""
    top = i * BIRD_STEP + layer * FINE - (GULL_S - BIRD_H) // 2
    return image('IMG_B%d_%d' % (layer, i), TEX_GULL,
                 LP(w=GULL_S, h=GULL_S, ha='HALIGN_LEFT', m=(BIRD_X - (GULL_S - BIRD_W) // 2, max(0, top), 0, 0)),
                 binding=bind_alpha(INT(BIRD_INTS[layer]), {i: 100}, default=0))


@app.screen
def screen():
    kids = [box('RECT_Sea', SEA, 0, LAND_Y, W, FIELD_H - LAND_Y),
            box('RECT_Foam', LIT, 0, LAND_Y, W, 9, alpha=90),
            box('RECT_Shallow', LIT, 0, LAND_Y + 9, W, 21, alpha=28),
            box('RECT_Deep', SKY, 0, LAND_Y + 90, W, 50, alpha=36)]
    for c in range(COLS): kids += background(c)
    kids += [waves(p) for p in range(PHASES if FALLBACK else WAVE_D // SCROLL)]
    if FALLBACK:
        for c in range(COLS): kids += background(c, cover=True)
        kids += [window(c, g) for c in range(COLS) for g in range(NGAP)]
    else:
        kids.append(image('IMG_Field', TEX_FIELD, LP(w=W, h=LAND_Y), fill=True))
    kids += [gull(i, l) for l in range(LAYERS) for i in range(ROWS)]
    for sh, col in (('Sh', INK), ('', LIT)):   # white text over a black copy 6 lower: readable on sky and towers
        d = 6 if sh else 0
        kids += [label('TXT_Score' + sh, '0', 'WIDGET_HEADER_TEXT', LP(ha='HALIGN_CENTER', m=(0, pt(16) + d, 0, 0)),
                       color=col, size=pt(54), binding=bind_text(TEXT(0))),
                 label('TXT_Msg' + sh, ' ', 'WIDGET_HEADER_TEXT', LP(w=W - 80, ha='HALIGN_CENTER', m=(0, 330 + d, 0, 0)),
                       color=col, size=pt(28), halign='CENTER', wrap=True, rich=True, binding=bind_text(TEXT(1))),
                 label('TXT_Best' + sh, ' ', 'WIDGET_SUBHEADER_TEXT', LP(ha='HALIGN_CENTER', m=(0, pt(84) + d, 0, 0)),
                       color=col, size=pt(17), halign='CENTER', binding=bind_text(TEXT(2)))]
    # The whole field is a button for hosts without direct pad input.
    ring = [rect('RECT_Ring_%s' % s, color='COLOR_PURE_WHITE', lp=lp_, binding=focus_binding())
            for s, lp_ in (('T', LP(h=RING)), ('B', LP(h=RING, va='VALIGN_BOTTOM')),
                           ('L', LP(w=RING, ha='HALIGN_LEFT', va='VALIGN_STRETCH')),
                           ('R', LP(w=RING, ha='HALIGN_RIGHT', va='VALIGN_STRETCH')))]
    kids.append(panel('PAN_Tap', ring, FILL(), [focusable(), selectable(event('GULLYBIRD_TAP'))]))
    return panel('PAN_Field', kids, LP(h=FIELD_H))


def geom_h(path):
    """build/geom.h: the geometry app.c simulates against."""
    d = dict(W=W, LAND_Y=LAND_Y, BIRD_X=BIRD_X, BIRD_W=BIRD_W, BIRD_H=BIRD_H, ROWS=ROWS, BIRD_STEP=BIRD_STEP,
             LAYERS=LAYERS, FINE=FINE, TOWER_W=TOWER_W, TOWER_D=TOWER_D, SCROLL=SCROLL, PHASES=PHASES,
             COL_W=COL_W, COLS=COLS, INSET=INSET, RIM_H=RIM_H, WAVE_D=WAVE_D, BLOCKS=BLOCKS, PATCH=PATCH,
             GAP_H=GAP_H, GAP_B0=GAP_B0, GAP_BSTEP=GAP_BSTEP, NGAP=NGAP)
    open(path, 'w').write('// generated by layout.py\n' + ''.join('#define G_%s %d\n' % kv for kv in d.items()))


def flap_h(path):
    """build/flap.h: the gull's flap frames as BC7 for phone_frame(PIC_GULL, ...): FLAP_UP, FLAP_MID, FLAP_DOWN."""
    out = ['// generated by layout.py: art/gull_{up,mid,down}.png, 128 x 128 BC7 in the texture\'s tiled order']
    for n in FLAP:
        b = picture.bc7(picture.load_rgba(os.path.join(ART, n + '.png'), 128, 128))
        out.append('static const unsigned char FLAP_%s[%d] = {%s};' % (n.split('_')[1].upper(), len(b), ','.join(str(x) for x in b)))
    open(path, 'w').write('\n'.join(out) + '\n')


def pipe(x, g):
    """Draw in collision units before sampling the whole pipe on the field's texel grid."""
    im = Image.new('RGBA', (W, LAND_Y))
    bottom = GAP_B0 + g * GAP_BSTEP
    top = bottom - GAP_H
    shaft = Image.new('RGB', (TOWER_W - 2 * INSET, LAND_Y))
    d = ImageDraw.Draw(shaft, 'RGBA')
    rgb = {SKY: (174, 138, 216), PINK: (236, 143, 183), LIT: (255, 255, 255), INK: (0, 0, 0)}
    for dx, w, c, a in SHAFT:
        d.rectangle((dx - INSET, 0, dx - INSET + w - 1, LAND_Y - 1), rgb[c] + (round((a or 100) * 255 / 100),))
    im.paste(shaft, (x + INSET, 0))
    im.paste((0, 0, 0, 0), (x, top, x + TOWER_W, bottom))
    rim = Image.new('RGB', (TOWER_W, RIM_H), 'black')
    d = ImageDraw.Draw(rim, 'RGBA')
    d.rectangle((6, 0, 149, 47), '#8b6ead')
    d.rectangle((6, 0, 53, 47), '#ec8fb7')
    d.rectangle((21, 0, 35, 47), (255, 255, 255, 122))
    d.rectangle((120, 0, 149, 47), (0, 0, 0, 59))
    d.rectangle((6, 0, 149, 5), 'black')
    d.rectangle((6, 42, 149, 47), 'black')
    d.rectangle((6, 6, 149, 11), (255, 255, 255, 115))
    d.rectangle((6, 33, 149, 41), (0, 0, 0, 64))
    im.paste(rim, (x, top - RIM_H))
    im.paste(rim, (x, bottom))
    return im


def edge_block(block, alpha):
    """Mode 6 shares one index for colour and opacity, smearing the black edge into the sky.
    Mode 5 keeps the two RGB endpoints and gives opacity its own two-bit index."""
    v = int.from_bytes(block, 'little')
    out = 32 | ((v >> 7) & ((1 << 42) - 1)) << 8   # mode 5, no rotation, six 7-bit RGB values
    color = ((v >> 64) & 7) | (v >> 67 << 4)       # expand the first 3-bit index to 4 bits
    flip = alpha[0] >= 128   # the first index of each palette has one bit less
    out |= 255 << (50 if flip else 58)
    for i, a in enumerate(alpha):
        shift = 2 * i + (i == 0)
        out |= (((color >> (4 * i) & 15) + 2) // 5) << (65 + shift)
        out |= ((255 - a if flip else a) // 85) << (96 + shift)
    return out.to_bytes(16, 'little')


def pipe_rows(x, g):
    im = pipe(x, g)
    left = x * BLOCKS // W * 4
    crop = (left, 0, left + PATCH * 4, FIELD)
    patch = im.resize((FIELD, FIELD), Image.Resampling.NEAREST).crop(crop)
    # Three horizontal samples give the edge four coverage levels as it scrolls.
    alpha = im.getchannel('A').resize((3 * FIELD, FIELD), Image.Resampling.NEAREST)
    alpha = alpha.resize((FIELD, FIELD), Image.Resampling.BOX).crop(crop)
    masks = np.asarray(alpha).reshape(BLOCKS, 4, PATCH, 4).transpose(0, 2, 1, 3).reshape(-1, 16)
    patch.putalpha(255)
    data = picture.bc7(np.asarray(patch))
    blocks = []
    for i, mask in zip(picture.tile_order(PATCH, BLOCKS), masks):
        b = data[i*16:i*16+16]
        a = mask.tobytes()
        if a == bytes(16): b = b'\x40' + bytes(15)   # transparent mode 6
        elif a != b'\xff' * 16: b = edge_block(b, a)
        blocks.append(b)
    return [b''.join(blocks[i:i+PATCH]) for i in range(0, len(blocks), PATCH)]


def field_h(path):
    """Nine steps = ten BC7 blocks. Identical shaft, sky and collar rows share their bytes."""
    period = W // gcd(SCROLL * BLOCKS, W)
    steps = range(-(TOWER_W // SCROLL), (W - 1) // SCROLL + 1)
    positions = [(s * SCROLL * BLOCKS // W, s % period) for s in steps]
    rows = {}
    patches = [[[rows.setdefault(r, len(rows)) for r in pipe_rows(s * SCROLL, g)]
                for g in range(NGAP)] for s in range(period)]
    assert len(rows) <= 256
    with open(path, 'w') as f:
        f.write('// generated by layout.py: 4 x 4 BC7 blocks, indexed by scroll step and gap\n')
        def table(typ, name, values):
            def array(a):
                return str(a) if isinstance(a, int) else '{' + ','.join(map(array, a)) + '}'
            f.write('static const %s %s = %s;\n' % (typ, name, array(values)))
        table('signed char', 'FIELD_X[][2]', positions)
        table('unsigned short', 'FIELD_TILE[]', picture.tile_order(BLOCKS, BLOCKS))
        table('unsigned char', 'FIELD_PATCH[][G_NGAP][G_BLOCKS]', patches)
        table('unsigned char', 'FIELD_ROW[][G_PATCH][16]', [[r[i:i+16] for i in range(0, len(r), 16)] for r in rows])


if __name__ == '__main__':
    app.main()
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else 'build')
    geom_h(os.path.join(out, 'geom.h'))
    flap_h(os.path.join(out, 'flap.h'))
    field_h(os.path.join(out, 'field.h'))
