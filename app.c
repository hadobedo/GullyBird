// Gully Bird: a one-button flyer with Flappy-style physics. layout.py draws it (geometry in build/geom.h). The physics
// steps at 60 Hz (PDT); values are written at the tick rate (PHONE_TICK_S in the Makefile). Values:
//   INT(2), INT(4), INT(5) the bird: the layer it is in (pos % G_LAYERS) holds its row (pos / G_LAYERS), the others -1;
//                              top = pos * G_FINE (96 heights)
//   INT(1) waves. On hosts without live pages, INT(1) and INT(6) select shafts and waves, INT(0) the gaps.
//   TEXT(0) score   TEXT(1) message   TEXT(2) best
// Pipe j sits at x = j * G_TOWER_D - t * G_SCROLL (t: steps scrolled); pipes before g_first are hidden.
// reFlappy's step order, with gentler flight. At 60 Hz, add gravity (1 until the first flap, 0.26 after),
// cap speed at 7, then y = (int)(y + speed) in whole pixels (3 units per px). A flap sets speed to -4.3
// and is refused above the top (no ceiling). Touching the water (y >= 380) ends the run at once.
// Pipes hit a 20x20 px box with edges counting. The world scrolls 120 px/s.
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#include "phone.h"
#include "proto.h"
#include "app_gen.h"
#include "geom.h"
#include "flap.h"
#include "field.h"

#define PDT       (1.0 / 60.0)  // seconds per physics step
#define START_Y   738.0     // 246 original px * 3
#define BOB_A     12.0      // the ready screen's bob: 4 original px
#define BOB_RATE  480.0     // degrees/s: 8 degrees per 60 Hz frame
#define FIRST_X   1650      // first pipe's left edge at 550 px, 450 px ahead of the bird's right edge
#define RETRY_S   0.7       // taps ignored this long after a crash
#define MAX_STEPS 10        // physics steps caught up per tick at most (a stall doesn't fast-forward the game)
#define OVER_S    0.5       // the game-over message appears this long after a crash

enum { READY, PLAY, DEAD, PAUSED };
static int g_state = READY;
static int g_tap_pending;
static double g_y = START_Y, g_acc, g_tprev, g_tdead, g_bob;   // g_y: the bird's top in units (g_py * 3 in play)
static int g_py = 246;            // the bird's top in reFlappy px (whole pixels)
static double g_pv, g_pg = 1.0;   // its speed (px/frame) and gravity (px/frame^2)
static int g_scroll;              // fifths of a scroll phase carried into the next frame
static long g_t;                  // steps scrolled
static long g_first = 1L << 40;   // first real pipe
static long g_next;               // next pipe to pass the bird (scoring)
static int g_gap[64];             // gap of pipe j: g_gap[j & 63], made up to j = g_made
static long g_made = -1;
static int g_score, g_best;
// the wing flap (art/flap.md): poses up, mid, down; a quick cycle after each tap, then a slow glide loop. Frames go out
// with phone_frame() only when the pose changes, and only on hosts that show them at full rate (PH_CAP_LIVE).
enum { F_UP, F_MID, F_DOWN };
static const unsigned char *const FLAP_PX[3] = { FLAP_UP, FLAP_MID, FLAP_DOWN };
static const struct { int pose, n; } TAP_CYC[] = {{F_UP, 2}, {F_MID, 2}, {F_DOWN, 4}, {F_MID, 2}},
                                     GLIDE_CYC[] = {{F_UP, 8}, {F_MID, 16}, {F_DOWN, 6}, {F_MID, 12}};
static int g_ftap = 1 << 30;      // frames since the last tap (60 Hz steps)
static int g_fglide;              // frames into the glide loop
static int g_pose = -1, g_sent = -1;   // the pose now, the pose the host has
static double g_tsent;         // when the pose last went out
static char g_bestf[160];

enum { WING, UI, POINT, SMACK, DIE, N_SOUNDS };
#ifdef PHONE_AUDIO_APP_SHOWN
#include "sounds.h"

#define CLIP(name) { pcm_##name, sizeof pcm_##name / 4 }
static const struct { const int16_t *pcm; int frames; } clips[N_SOUNDS] = {
    CLIP(tapwing), CLIP(uisound), CLIP(point), CLIP(smack), CLIP(die)
};
static int stream;
static int64_t cursor, starts[N_SOUNDS];

static void sound(int id, int delay_ms) {
    if (stream > 0) starts[id] = cursor + delay_ms * 48;
}

static void sound_stop(void) {
    if (stream > 0) phone_audio_close(stream);
    stream = 0;
    memset(starts, 0, sizeof starts);
    cursor = 0;
}

static void sound_begin(double now) {
    if (phone_shown() != 1) { sound_stop(); return; }
    if (stream <= 0) {
        stream = phone_audio_open(PHONE_AUDIO_TV | PHONE_AUDIO_PAD | PHONE_AUDIO_APP_SHOWN);
        static int said; if (stream > 0 || !said) { said = 1; phone_log("sound: %s (host caps %x)", stream > 0 ? "on" : "not available", phone_host_caps()); }
    }
    int64_t frame = (int64_t)(now * 48000);
    if (cursor < frame) cursor = frame;   // skip missed samples after a stall
}

static void sound_push(double now) {
    // Keep 20 ms ahead, at most two nonblocking writes per tick.
    int64_t end = (int64_t)(now * 48000) + 960;
    while (stream > 0 && cursor < end) {
        int n = end - cursor > 480 ? 480 : (int)(end - cursor);
        int mix[960] = {0}, active = 0;
        for (int k = 0; k < N_SOUNDS; k++) {
            if (!starts[k]) continue;
            int64_t pos = cursor - starts[k];
            if (pos >= clips[k].frames) { starts[k] = 0; continue; }
            active = 1;
            for (int i = pos < 0 ? -pos : 0; i < n && pos + i < clips[k].frames; i++) {
                mix[2*i] += clips[k].pcm[2*(pos+i)];
                mix[2*i+1] += clips[k].pcm[2*(pos+i)+1];
            }
        }
        if (!active) break;
        int16_t pcm[960];
        for (int i = 0; i < 2*n; i++) {
            int v = mix[i] / 2;
            pcm[i] = v < -32768 ? -32768 : v > 32767 ? 32767 : v;
        }
        int w = phone_audio_write(stream, pcm, n);
        static int logged; if (logged < 3) { logged++; phone_log("sound: wrote %d of %d frames", w, n); }
        cursor += n;
    }
}
#else
static void sound(int id, int delay_ms) {}
static void sound_stop(void) {}
static void sound_begin(double now) {}
static void sound_push(double now) {}
#endif

static long tower_x(long j) { return j * G_TOWER_D - g_t * G_SCROLL; }
static int gap_of(long j) {
    while (g_made < j) g_gap[++g_made & 63] = rand() % G_NGAP;   // an independent gap per pipe
    return g_gap[j & 63];
}
static int pos(void) {            // the drawn height: 0 .. G_ROWS * G_LAYERS - 1, G_FINE apart
    int r = (int)(g_y / G_FINE + 0.5), n = G_ROWS * G_LAYERS;
    return r < 0 ? 0 : r >= n ? n - 1 : r;
}
static int crashed(void) {        // whole-pixel bird hitbox against the current scroll phase
    long y0 = (long)g_py * 3, y1 = y0 + G_BIRD_H, x0 = G_BIRD_X, x1 = G_BIRD_X + G_BIRD_W;
    if (y1 >= G_LAND_Y) return 1;
    for (long j = g_next > g_first ? g_next - 1 : g_first; tower_x(j) <= x1; j++) {
        long x = tower_x(j);
        if (x + G_TOWER_W < x0) continue;
        int bottom = G_GAP_B0 + gap_of(j) * G_GAP_BSTEP, top = bottom - G_GAP_H;
        if (y0 > top && y1 < bottom) continue;
        if (x + G_INSET <= x1 && x + G_TOWER_W - G_INSET >= x0) return 1;   // shaft
        if (phone_live_picture_supported() && ((y0 <= top && y1 >= top - G_RIM_H) || (y1 >= bottom && y0 <= bottom + G_RIM_H))) return 1;
    }
    return 0;
}

// The whole field flips with one texture. No bound element can move a collar separately.
static long g_field_step = -1;
static void field_push(void) {
    long first = g_t / G_PHASES;
    if (first < g_first) first = g_first;
    long step = tower_x(first) < G_W ? g_t : -2;   // empty during ready and the lead-in
    if (step == g_field_step) return;

    static unsigned char field[G_BLOCKS * G_BLOCKS][16];
    static const unsigned char clear[16] = {0x40};   // BC7 mode 6, transparent black
    for (int i = 0; i < G_BLOCKS * G_BLOCKS; i++) memcpy(field[i], clear, 16);
    for (long j = first; tower_x(j) < G_W; j++) {
        long x = tower_x(j);
        if (x + G_TOWER_W <= 0) continue;
        const signed char *at = FIELD_X[x / G_SCROLL + G_TOWER_W / G_SCROLL];
        const unsigned char *rows = FIELD_PATCH[at[1]][gap_of(j)];
        for (int y = 0; y < G_BLOCKS; y++) {
            for (int k = 0; k < G_PATCH; k++) {
                int col = at[0] + k;
                if (col >= 0 && col < G_BLOCKS)
                    memcpy(field[FIELD_TILE[y * G_BLOCKS + col]], FIELD_ROW[rows[y]][k], 16);
            }
        }
    }
    if (phone_picture(PIC_FIELD, field, sizeof field) == 0) g_field_step = step;
}

static void fallback_push(void) {
    int ph = g_t % G_PHASES;
    phone_int(1, ph < 32 ? ph : -1);
    phone_int(6, ph < 32 ? -1 : ph - 32);
    int v = 0, place = 1;
    for (int c = 0; c < G_COLS; c++, place *= G_NGAP + 1) {
        long left = c * G_COL_W, j = (g_t * G_SCROLL + left) / G_TOWER_D;
        if (tower_x(j) + G_TOWER_W <= left) j++;
        if (j >= g_first && tower_x(j) < left + G_COL_W) v += (gap_of(j) + 1) * place;
    }
    phone_int(0, v);
}

static void push(double now) {
    { static const int ints[G_LAYERS] = {2, 4, 5}; int p = pos();
      for (int l = 0; l < G_LAYERS; l++) phone_int(ints[l], p % G_LAYERS == l ? p / G_LAYERS : -1); }
    if (phone_live_picture_supported()) phone_int(1, g_t % (G_WAVE_D / G_SCROLL));
    else fallback_push();
    char b[64];
    snprintf(b, sizeof b, "%d", g_score); phone_text(0, g_state == READY ? " " : b);
    snprintf(b, sizeof b, "Best %d", g_best); phone_text(2, g_best && g_state == DEAD ? b : " ");
    phone_text(1, g_state == READY ? "GET READY!~n~~n~Press Cross to flap" :
                   g_state == PAUSED ? "Paused~n~~n~Press Cross to go on" :
                   g_state == DEAD ? (now - g_tdead >= OVER_S ? "GAME OVER~n~~n~Press Cross to retry" : " ") : " ");
}

static int cyc_pose(const void *c, int nc, int f) {   // the pose f frames into cycle c (looped)
    const struct { int pose, n; } *k = c; int total = 0;
    for (int i = 0; i < nc; i++) total += k[i].n;
    f %= total;
    for (int i = 0; i < nc; i++) { if (f < k[i].n) return k[i].pose; f -= k[i].n; }
    return F_MID;
}
static void flap_step(void) {      // one 60 Hz frame of the wing: the tap cycle once, else the glide loop; dead: wings level
    if (g_state == DEAD) { g_pose = F_MID; return; }
    if (g_ftap < 10) g_pose = cyc_pose(TAP_CYC, 4, g_ftap++);
    else { g_pose = cyc_pose(GLIDE_CYC, 4, g_fglide++); }
}
static void flap_push(double now) {   // send the pose when it changes, and again every 0.5 s (the host ends a moving
                                       // picture after 1 s without a frame); only while the phone shows the app
    if (g_pose < 0 || !(phone_host_caps() & PH_CAP_LIVE) || phone_shown() == 0) return;
    if (g_pose == g_sent && now - g_tsent < 0.5) return;
    if (phone_frame(PIC_GULL, FLAP_PX[g_pose], sizeof FLAP_UP) == 0) { g_sent = g_pose; g_tsent = now; }
}
static void step(double now) {     // one reFlappy frame, in its order: the world moves and scores, the bird, then hits
    if (g_state == PAUSED) return;
    flap_step();
    if (g_state == READY || g_state == PLAY) {
        g_scroll += 2;
        if (g_scroll >= 5) { g_scroll -= 5; g_t++; }
    }
    if (g_state == READY) {           // the ground scrolls (no pipes yet), the bird bobs 4 px, 8 degrees a frame
        g_bob += PDT * BOB_RATE;
        g_y = START_Y + BOB_A * sin(g_bob * M_PI / 180.0);
        return;
    }
    if (g_state == PLAY) {            // a point when the pipe's left edge reaches the bird's
        while (tower_x(g_next) <= G_BIRD_X) { g_score++; g_next++; sound(POINT, 0); }
    }
    g_pv += g_pg;
    if (g_pv > 7.0) g_pv = 7.0;
    int prev_y = g_py, floor_y = (G_LAND_Y - G_BIRD_H) / 3;
    g_py = (int)(g_py + g_pv);
    if (g_py > floor_y) { g_py = floor_y; g_pg = 0; g_pv = 0; }
    g_y = g_py * 3.0;
    if (g_state == DEAD) {   // another impact when the bird drops from a tower to the water
        if (prev_y < floor_y && g_py == floor_y) sound(SMACK, 0);
        return;
    }
    if (crashed()) {
        g_state = DEAD; g_tdead = now;
        sound(SMACK, 0);
        sound(DIE, 120);
        if (g_score > g_best) { g_best = g_score; FILE *f = fopen(g_bestf, "w"); if (f) { fprintf(f, "%d\n", g_best); fclose(f); } }
        phone_log("crash: score %d, best %d", g_score, g_best);
    }
}

void app_init(void) {
    snprintf(g_bestf, sizeof g_bestf, "%s/best", phone_dir());
    FILE *f = fopen(g_bestf, "r");
    if (f) { if (fscanf(f, "%d", &g_best) != 1) g_best = 0; fclose(f); }
    srand((unsigned)(phone_now() * 1000));
    g_y = START_Y;
    phone_log("best %d", g_best);
    g_tprev = phone_now();
    push(g_tprev);
}

static void tap(double now) {
    if (g_state != DEAD) {
        if (g_state == READY) {
            g_score = 0; g_scroll = 0; g_acc = 0; g_tprev = now;
            g_first = (FIRST_X + G_TOWER_D - 1) / G_TOWER_D;
            g_t = (g_first * G_TOWER_D - FIRST_X) / G_SCROLL;
            g_next = g_first; g_made = g_first - 1; g_gap[g_made & 63] = rand() % G_NGAP;
            g_y = START_Y; g_py = (int)(START_Y / 3.0);   // the bob is only drawn
        }
        if (g_state != PLAY) sound(UI, 0);
        g_state = PLAY;
        if (g_py >= 0) { g_pv = -4.3; g_pg = 0.26; g_ftap = 0; sound(WING, 0); }   // reFlappy refuses a flap above the top
    } else if (now - g_tdead >= RETRY_S) {
        sound(UI, 0);
        g_state = READY; g_y = START_Y; g_py = 246; g_pv = 0; g_pg = 1.0; g_bob = 0; g_first = 1L << 40; g_next = 0;
    }
}

void app_tick(double now) {
    sound_begin(now);
    int field = phone_live_picture_supported(), visible = phone_live_picture_visible();
    int on_game_page = phone_live() && phone_shown() != 0 && (!field || visible);
    if (g_state == PLAY && !on_game_page) g_state = PAUSED;
    // Cross also posts a phone event. Only use it when there's no fresh pad sample.
    uint16_t held, pressed;
    int pad = phone_pad_state(&held, &pressed);
    if (on_game_page && (pad ? pressed & PHONE_PAD_CROSS : g_tap_pending)) {
        if (g_state == READY) phone_log("first flap: %s", pad ? "DualSense" : "tap");
        tap(now);
    }
    g_tap_pending = 0;

    g_acc += now - g_tprev; g_tprev = now;
    if (g_acc > MAX_STEPS * PDT) g_acc = MAX_STEPS * PDT;
    for (; g_acc >= PDT; g_acc -= PDT) step(now);
    sound_push(now);
    push(now);
    if (phone_live() && (phone_host_caps() & PH_CAP_EXT)) phone_variant(!field);
    // The live page owns slot 0. Only the gull goes in the commit with its position.
    phone_sync_frames(visible ? 1u << PIC_GULL : 0);
    if (!field || visible) flap_push(now);
    if (visible) field_push();
    else g_field_step = -1;
}

void app_event(int ev) {
    if (ev == PHONE_EV_HIDDEN) sound_stop();
    double now = phone_now();
    if (ev == PHONE_EV_SHOWN || ev == PHONE_EV_PAGE(0) || ev == PHONE_EV_PAGE(1)) {
        if (ev != PHONE_EV_SHOWN && g_state == PLAY) g_state = PAUSED;
        g_sent = -1;                  // the host may show the built-in pictures again
        g_field_step = -1;
    } else if (ev == EV_GULLYBIRD_TAP) {
        g_tap_pending = 1;
    }
    push(now);
}
