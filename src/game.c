/* Q2 Pinball: the boards (1 Inferno, 2 Heaven, 3 Canada, 4 Cyberpunk), their rules, their drawing and the sound mixer.
 *
 * Everything here is plain C with no library calls, so the same file runs on the Q2 (q2.c) and
 * in the PC test harness (host.c). The art is baked by tools/gen_assets.py into build/assets.bin
 * (embedded below) and build/assets.h (where each picture, glyph and sound is).
 *
 * Coordinates are the 375 x 320 view's pixels, y down. The physics runs at 600 steps a second.
 */
#include "game.h"
#include "assets.h"

#define STR2(x) #x
#define STR(x) STR2(x)
extern const unsigned assets_blob[];
__asm__(".section .rodata\n.balign 4\n.globl assets_blob\nassets_blob:\n.incbin \"" STR(ASSETS_BIN) "\"\n.previous\n");
#define A assets_blob

/* ---------------------------------------------------------------- small maths, no libm */
#define PI 3.14159265f
static float fsqrt(float x) { return x > 0 ? __builtin_sqrtf(x) : 0; }
static float fabsf_(float x) { return x < 0 ? -x : x; }
static float clampf(float x, float a, float b) { return x < a ? a : x > b ? b : x; }
static int clampi(int x, int a, int b) { return x < a ? a : x > b ? b : x; }
static float fsin(float x) {
    while (x > PI) x -= 2 * PI;
    while (x < -PI) x += 2 * PI;
    if (x > PI / 2) x = PI - x;
    else if (x < -PI / 2) x = -PI - x;
    float x2 = x * x;
    return x * (1 - x2 / 6 * (1 - x2 / 20 * (1 - x2 / 42 * (1 - x2 / 72))));
}
static float fcos(float x) { return fsin(x + PI / 2); }
static unsigned rng = 1;
static unsigned rnd(void) { rng ^= rng << 13, rng ^= rng >> 17, rng ^= rng << 5; return rng; }
static float frnd(float a, float b) { return a + (b - a) * (float)(rnd() & 0xffff) / 65535.f; }
static void *mset(void *p, int v, unsigned n) { unsigned char *d = p; while (n--) *d++ = (unsigned char)v; return p; }
static void wcopy(unsigned *d, const unsigned *s, int n) {
    for (; n >= 8; n -= 8, d += 8, s += 8) {
        unsigned a = s[0], b = s[1], c = s[2], e = s[3], f = s[4], g = s[5], h = s[6], i = s[7];
        d[0] = a, d[1] = b, d[2] = c, d[3] = e, d[4] = f, d[5] = g, d[6] = h, d[7] = i;
    }
    while (n--) *d++ = *s++;
}
static int slen(const char *s) { int n = 0; while (s[n]) ++n; return n; }
/* n with thousands commas into out */
static void fmt_num(char *out, unsigned n) {
    char t[16]; int k = 0, d = 0;
    do { if (d && d % 3 == 0) t[k++] = ','; t[k++] = (char)('0' + n % 10); n /= 10; ++d; } while (n);
    for (int i = 0; i < k; ++i) out[i] = t[k - 1 - i];
    out[k] = 0;
}
static void cat(char *out, const char *a) { int n = slen(out); while (*a) out[n++] = *a++; out[n] = 0; }
static void cpy(char *out, const char *a) { out[0] = 0; cat(out, a); }
static void cat_int(char *out, int v) { char t[16]; fmt_num(t, (unsigned)v); cat(out, t); }

/* ---------------------------------------------------------------- sound: events to the mixer */
#define VOICES 14
typedef struct { int snd, pos, vol, pan, rate; } voice_t; /* pos and rate Q12, vol 0..256, pan -128..128 */
static voice_t voices[VOICES];
static struct { int snd, vol, pan, rate; } sq[64];
static volatile unsigned sq_head, sq_tail;
static const short *music_pcms[BOARDS];           /* one piece of music a board */
static int music_lens[BOARDS];
static volatile int music_board;
static volatile int music_on, music_rate = 65536; /* Q16, 1.0 = as recorded */
#define MUSIC_VOL 150                             /* 0..256 */
static volatile int music_vol = MUSIC_VOL;
static volatile int soft_gain = 65536;
static unsigned music_pos_hi;                     /* frame */
static unsigned music_pos_lo;                     /* Q16 fraction */
static int music_fade = 256;

static void sfx_rate(int snd, int vol, float x, int rate) { /* rate: 4096 is as recorded */
    unsigned h = sq_head;
    if (h - __atomic_load_n(&sq_tail, __ATOMIC_ACQUIRE) >= 64) return;
    sq[h & 63].snd = snd, sq[h & 63].vol = clampi(vol, 0, 256);
    sq[h & 63].pan = clampi((int)((x - 187.f) * 0.5f), -90, 90);
    sq[h & 63].rate = rate;
    __atomic_store_n(&sq_head, h + 1, __ATOMIC_RELEASE);
}
static void sfx(int snd, int vol, float x) { sfx_rate(snd, vol, x, 4096); }
/* alternating sets: the same event plays the next file of its set each time */
static int alt_flip, alt_plunger, alt_bumper, alt_drain;
static void sfx_flipper(float x) { sfx(alt_flip++ & 1 ? SND_FLIPPERUP5 : SND_FLIPPERUP2, 200, x); }
static void sfx_plunger(void) { sfx(alt_plunger++ & 1 ? SND_PLUNGER2 : SND_PLUNGER1, 230, 285); }
static void sfx_bumper(float x) {
    static const int s[3] = { SND_BUMPER4, SND_BUMPER7, SND_BUMPER8 };
    sfx(s[alt_bumper++ % 3], 220, x);
}
static void sfx_drain(void) { sfx(alt_drain++ & 1 ? SND_DRAIN7 : SND_DRAIN1, 240, 179); }

void game_set_music(int board, const short *pcm, int frames) { music_lens[board] = frames, music_pcms[board] = pcm; }
void game_set_gain(const char *a) {
    if (!a || a[0] == 'h') { soft_gain = 65536; return; }
    int v = 0;
    while (*a >= '0' && *a <= '9') v = v * 10 + (*a++ - '0');
    v = clampi(v, 0, 100);
    soft_gain = 65536 * (v < 50 ? 2 * v : 18 * v - 800) / 1000; /* the Q2's Bluetooth soft volume */
}

/* 48 kHz stereo out; the sounds are 24 kHz, so each source sample is made two, linearly */
void game_mix(short *out, int frames) {
    static int prevL, prevR;
    while (__atomic_load_n(&sq_head, __ATOMIC_ACQUIRE) != sq_tail) {
        unsigned t = sq_tail;
        int best = -1;
        for (int i = 0; i < VOICES && best < 0; ++i) if (!voices[i].vol) best = i;
        if (best < 0) { /* all busy: the one furthest through */
            float most = -1;
            for (int i = 0; i < VOICES; ++i) {
                float f = (float)voices[i].pos / 4096.f / (float)SOUNDS[voices[i].snd].len;
                if (f > most) most = f, best = i;
            }
        }
        voices[best].snd = sq[t & 63].snd, voices[best].pos = 0;
        voices[best].vol = sq[t & 63].vol ? sq[t & 63].vol : 1, voices[best].pan = sq[t & 63].pan, voices[best].rate = sq[t & 63].rate;
        __atomic_store_n(&sq_tail, t + 1, __ATOMIC_RELEASE);
    }
    int half = (frames + 1) / 2;
    static int cur;
    if (cur != music_board) cur = music_board, music_pos_hi = music_pos_lo = 0;
    const short *music_pcm = music_pcms[cur];
    int music_frames = music_lens[cur];
    int mon = music_on && music_pcm, mrate = music_rate, mvol = music_vol, g = soft_gain;
    for (int i = 0; i < half; ++i) {
        int L = 0, R = 0;
        for (int v = 0; v < VOICES; ++v) {
            voice_t *c = &voices[v];
            if (!c->vol) continue;
            const short *s = (const short *)(A + SOUNDS[c->snd].off);
            int at = c->pos >> 12, len = SOUNDS[c->snd].len;
            int x = s[at];
            if (at + 1 < len) x += (s[at + 1] - x) * (c->pos & 4095) >> 12;
            x = x * c->vol >> 8;
            L += x * (128 - (c->pan > 0 ? c->pan : 0)) >> 7;
            R += x * (128 + (c->pan < 0 ? c->pan : 0)) >> 7;
            if ((c->pos += c->rate) >> 12 >= len) c->vol = 0;
        }
        L = L * 200 >> 8, R = R * 200 >> 8;
        /* the music fades in and out over about a fifth of a second */
        if (mon && music_fade < 256) ++music_fade;
        if (!mon && music_fade > 0) --music_fade;
        if (music_fade && music_pcm) {
            const short *m = music_pcm + 2 * music_pos_hi;
            int nx = music_pos_hi + 1 < (unsigned)music_frames ? 2 : -2 * (int)music_pos_hi; /* the last frame leads into the first */
            int f = (int)(music_pos_lo >> 1); /* Q15 */
            int ml = m[0] + ((m[nx] - m[0]) * f >> 15), mr = m[1] + ((m[nx + 1] - m[1]) * f >> 15);
            int k = mvol * music_fade >> 8;
            L += ml * k >> 8, R += mr * k >> 8;
            unsigned p = music_pos_lo + (unsigned)mrate;
            music_pos_hi += p >> 16, music_pos_lo = p & 0xffff;
            if (music_pos_hi >= (unsigned)music_frames) music_pos_hi = 0;
        }
        if (g < 65536) L = (int)((long long)L * g >> 16), R = (int)((long long)R * g >> 16);
        L = clampi(L, -32767, 32767), R = clampi(R, -32767, 32767);
        int o = 2 * i;
        if (o < frames) out[2 * o] = (short)((prevL + L) >> 1), out[2 * o + 1] = (short)((prevR + R) >> 1);
        if (o + 1 < frames) out[2 * o + 2] = (short)L, out[2 * o + 3] = (short)R;
        prevL = L, prevR = R;
    }
}

/* ---------------------------------------------------------------- the table's shapes */
enum { K_WALL, K_RUBBER, K_BUMPER, K_SLING, K_KICKER, K_LEDGE, K_DOME, K_GATE, K_ONEWAY, K_CUP, K_RAIL, K_POST, K_DOOR, K_DROP,
       K_HARP, K_GLASS, K_STAIR, K_PUCK, K_DAM, K_SIGN, K_RAMP };
typedef struct { float ax, ay, bx, by, r; unsigned char kind, id; } seg_t;
typedef struct { float x, y, r; unsigned char kind, id; } circ_t;
static seg_t segs[200];
static int nseg;
static circ_t circs[16];
static int ncirc;
#define BR 4.6f   /* the ball's radius */
#define CX 179
#define PL0 279
#define PL1 292
#define LANE_X 285.5f
#define CAP_Y 286.f /* the plunger cap's top at rest */
#define DROP_X 110.f
#define DROP_Y 219.f
#define DOME_X 179.f
static float dome_y; /* the skull dome's centre, or the seraph's */
#define DOME_Y dome_y
#define DOME_R 24.f
#define DRAIN_Y 332.f

static void seg(float ax, float ay, float bx, float by, float r, int kind, int id) {
    seg_t *s = &segs[nseg++];
    s->ax = ax, s->ay = ay, s->bx = bx, s->by = by, s->r = r, s->kind = (unsigned char)kind, s->id = (unsigned char)id;
}
static void poly(const float *p, int n, int closed, float r, int kind, int id) {
    for (int i = 0; i + 1 < n; ++i) seg(p[2 * i], p[2 * i + 1], p[2 * i + 2], p[2 * i + 3], r, kind, id);
    if (closed) seg(p[2 * n - 2], p[2 * n - 1], p[0], p[1], r, kind, id);
}
static void arc(float cx, float cy, float rx, float ry, float a0, float a1, int n, float r, int kind, int id) {
    float px = cx + rx * fcos(a0), py = cy + ry * fsin(a0);
    for (int i = 1; i <= n; ++i) {
        float a = a0 + (a1 - a0) * i / n, x = cx + rx * fcos(a), y = cy + ry * fsin(a);
        seg(px, py, x, y, r, kind, id);
        px = x, py = y;
    }
}
static void circ(float x, float y, float r, int kind, int id) {
    circ_t *c = &circs[ncirc++];
    c->x = x, c->y = y, c->r = r, c->kind = (unsigned char)kind, c->id = (unsigned char)id;
}
enum { B_SNAKE, B_TEAL, B_PYRAMID, B_STAR, BUMPERS };
static int kicker_seg;
/* the right bone kicker turns slowly about its centre (one turn in KICK_TURN frames) */
#define KICK_CX 246.f
#define KICK_CY 166.f
#define KICK_HX 14.f
#define KICK_HY -10.5f
#define KICK_TURN 720
static float kick_ang;
static void place_kicker(void) {
    float c = fcos(kick_ang), sn = fsin(kick_ang);
    seg_t *k = &segs[kicker_seg];
    k->ax = KICK_CX + KICK_HX * c - KICK_HY * sn, k->ay = KICK_CY + KICK_HX * sn + KICK_HY * c;
    k->bx = 2 * KICK_CX - k->ax, k->by = 2 * KICK_CY - k->ay;
}
/* the stairway's centre line in Heaven: a cubic from its foot up to the gate */
static void stair_at(float t, float side, float *x, float *y) { /* side: px to the right of the way up */
    static const float P[4][2] = { { 243, 203 }, { 268, 136 }, { 244, 80 }, { 195, 66 } };
    float u = 1 - t, a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t;
    float dx = u * u * (P[1][0] - P[0][0]) + 2 * u * t * (P[2][0] - P[1][0]) + t * t * (P[3][0] - P[2][0]);
    float dy = u * u * (P[1][1] - P[0][1]) + 2 * u * t * (P[2][1] - P[1][1]) + t * t * (P[3][1] - P[2][1]);
    float l = fsqrt(dx * dx + dy * dy);
    *x = a * P[0][0] + b * P[1][0] + c * P[2][0] + d * P[3][0] - side * dy / l;
    *y = a * P[0][1] + b * P[1][1] + c * P[2][1] + d * P[3][1] + side * dx / l;
}
#define STAIR_W 10.1f
#define SUN_Y 214.f
static const float GLASS_X[3] = { 150, 179, 208 };
static void build_heaven(void) {
    dome_y = 124;
    /* the pearly gate, solid all round, with a peaked roof the ball rolls off */
    static const float gate[] = { 166, 57, 157.8f, 57, 157.8f, 28, 179, 21.5f, 200.2f, 28, 200.2f, 57, 192, 57 };
    poly(gate, 7, 0, 1, K_GATE, 0);
    seg(166, 57, 192, 57, 1, K_DOOR, 0);
    /* the stairway: a solid inner rail, and an outer rail that lets a ball from above drop onto the steps */
    float ix, iy, ox, oy;
    stair_at(0, -STAIR_W, &ix, &iy), stair_at(0, STAIR_W, &ox, &oy);
    circ(ix, iy, 2.8f, K_POST, 0), circ(ox, oy, 2.8f, K_POST, 0);
    seg(ox, oy, 277, 217, 1, K_WALL, 0); /* the cloud bank's underside */
    for (int k = 1; k <= 18; ++k) {
        float x, y;
        stair_at(k / 18.f, -STAIR_W, &x, &y), seg(ix, iy, x, y, 1.3f, K_WALL, 0), ix = x, iy = y;
        stair_at(k / 18.f, STAIR_W, &x, &y), seg(ox, oy, x, y, 1.3f, K_STAIR, 0), ox = x, oy = y;
    }
    seg(277, 72, 256, 111, 1, K_WALL, 0); /* the bank's top, sloping onto the steps */
    /* three clouds, the seraph, the sun */
    circ(116, 48, 16, K_BUMPER, B_SNAKE);
    circ(139, 87, 14, K_BUMPER, B_TEAL);
    circ(105, 88, 14, K_BUMPER, B_PYRAMID);
    circ(DOME_X, DOME_Y, DOME_R, K_DOME, 0);
    circ(179, SUN_Y, 7, K_BUMPER, B_STAR);
    static const float harp[] = { 84, 113, 97, 118, 106, 126, 109, 136, 113, 148, 109, 160, 99, 171, 84, 181 };
    poly(harp, 8, 0, 2.2f, K_HARP, 0);
    for (int k = 0; k < 3; ++k) seg(GLASS_X[k], 183, GLASS_X[k], 188, 5.8f, K_GLASS, k);
    /* the angel-wing slings: they kick off the long side */
    for (int k = 0; k < 2; ++k) {
        float a = k ? 245 : 113, d = k ? 227 : 131;
        seg(a, 243, d, 272, 1.4f, K_SLING, k);
        seg(a, 243, a, 262, 1.4f, K_WALL, 0), seg(a, 262, d, 272, 1.4f, K_WALL, 0);
    }
}
/* ---- Canada: a frozen lake. The net is the gate, the falls start the multiball, the ice resurfacer
 * drives across the middle and is a moving target. */
#define FALLS_X 108.f
#define FALLS_Y 119.f
#define NET_Y 71.f
#define LOONIE_Y 215.f
#define SPIN_SLOW 0.14f /* the loonie's idle turn: pictures a frame, of 12 a turn */
#define ICER_Y 150.f
#define ICER_X0 152.f /* it turns round at these */
#define ICER_X1 202.f
#define ICER_OFF 36.f /* off the ice, behind the left boards */
#define PUCKS 6
static const float PUCK_X[PUCKS] = { 112, 119, 126, 222, 229, 236 }, PUCK_Y[PUCKS] = { 168, 180, 192, 196, 184, 172 };
static void build_canada(void) {
    dome_y = -100;
    static const float cliff[] = { 80, 35, 119, 40, 131, 49, 135, 70, 133, 104, 84, 106 };
    poly(cliff, 6, 0, 1, K_WALL, 0);
    /* the net, with a peaked top the ball rolls off */
    static const float net[] = { 159, 71, 159, 33, 179, 19.5f, 199, 33, 199, 71 };
    poly(net, 5, 0, 1, K_GATE, 0);
    seg(159, NET_Y, 199, NET_Y, 1, K_DOOR, 0);
    /* three maple leaves */
    circ(233, 54, 14, K_BUMPER, B_SNAKE);
    circ(221, 98, 13.2f, K_BUMPER, B_TEAL);
    circ(254, 88, 12.4f, K_BUMPER, B_PYRAMID);
    /* the loonie is no obstacle: loonie_hit() */
    static const float dam[] = { 278, 116, 268, 123, 255, 141, 253, 147, 258, 158, 278, 172 };
    poly(dam, 6, 0, 1, K_DAM, 0);
    /* C A N and A D A: two banks of pucks, each puck's stretch ends half way to the next */
    for (int k = 0; k < PUCKS; ++k) {
        int a = k % 3 ? k - 1 : k, b = k % 3 < 2 ? k + 1 : k;
        seg((PUCK_X[a] + PUCK_X[k]) / 2, (PUCK_Y[a] + PUCK_Y[k]) / 2, (PUCK_X[b] + PUCK_X[k]) / 2, (PUCK_Y[b] + PUCK_Y[k]) / 2, 7, K_PUCK, k);
    }
    /* the canoes */
    seg(115.5f, 242, 130, 265, 3.2f, K_SLING, 0);
    seg(242.5f, 242, 228, 265, 3.2f, K_SLING, 1);
}
/* ---- Cyberpunk: a city at night. The data portal is the gate, a glass ramp runs up to it over everything
 * else, and the mainframe's slot starts System Overload once HACK is spelled. */
#define SLOT_X 244.f
#define SLOT_Y 150.f
#define CUBE_X 152.f
#define CUBE_Y 204.f
#define KEYS 4
#define RAMP_W 9.5f
static const float KEY_X[KEYS] = { 216, 228, 260, 271 }, KEY_Y[KEYS] = { 155, 161, 161, 155 };
/* the ramp's centre line, a cubic from its mouth up to the portal; side: px to the right of the way up */
static void ramp_at(float t, float side, float *x, float *y) {
    static const float P[4][2] = { { 204, 194 }, { 196, 128 }, { 134, 158 }, { 128, 74 } };
    float u = 1 - t, a = u * u * u, b = 3 * u * u * t, c = 3 * u * t * t, d = t * t * t;
    float dx = u * u * (P[1][0] - P[0][0]) + 2 * u * t * (P[2][0] - P[1][0]) + t * t * (P[3][0] - P[2][0]);
    float dy = u * u * (P[1][1] - P[0][1]) + 2 * u * t * (P[2][1] - P[1][1]) + t * t * (P[3][1] - P[2][1]);
    float l = fsqrt(dx * dx + dy * dy);
    *x = a * P[0][0] + b * P[1][0] + c * P[2][0] + d * P[3][0] - side * dy / l;
    *y = a * P[0][1] + b * P[1][1] + c * P[2][1] + d * P[3][1] + side * dx / l;
}
static void build_cyber(void) {
    dome_y = -100;
    /* the portal, with a peaked top the ball rolls off */
    static const float portal[] = { 115.5f, 69.6f, 103, 48, 115.5f, 26, 128, 19.5f, 140.5f, 26, 153, 48, 140.5f, 69.6f };
    poly(portal, 7, 0, 1, K_GATE, 0);
    seg(115.5f, 69.6f, 140.5f, 69.6f, 1, K_DOOR, 0);
    /* the ramp: its rails hold only a ball that is on it, its two posts stand on the table */
    for (int s = -1; s <= 1; s += 2) {
        float x, y, px, py;
        ramp_at(0, s * RAMP_W, &px, &py), circ(px, py, 2.8f, K_POST, 0);
        for (int k = 1; k <= 18; ++k) ramp_at(k / 18.f, s * RAMP_W, &x, &y), seg(px, py, x, y, 1, K_RAMP, 0), px = x, py = y;
    }
    /* three neon hexagons, and the cube */
    circ(190, 34, 15, K_BUMPER, B_SNAKE);
    circ(241, 46, 16.5f, K_BUMPER, B_TEAL);
    circ(203, 70, 13, K_BUMPER, B_PYRAMID);
    circ(CUBE_X, CUBE_Y, 9, K_BUMPER, B_STAR);
    /* the mainframe under its sloping housing, the slot in its underside */
    static const float box[] = { 278, 75, 222, 90, 219, 100, 219, 132, 229, 138, 233, 143, 255, 143, 261, 138, 278, 137 };
    poly(box, 9, 0, 1, K_WALL, 0);
    /* a wedge over the right outlane, or most balls that come down the right side would be lost */
    static const float wedge[] = { 278, 208, 266, 222, 278, 236 };
    poly(wedge, 3, 0, 1, K_WALL, 0);
    static const float sign[] = { 84, 105, 98, 113, 103, 119, 103, 168, 98, 174, 84, 183 };
    poly(sign, 6, 0, 1, K_SIGN, 0);
    for (int k = 0; k < KEYS; ++k) { /* each leans, so no ball rests on it */
        float d = k == 1 ? 1 : -1;
        seg(KEY_X[k] - 1, KEY_Y[k] - d, KEY_X[k] + 1, KEY_Y[k] + d, 5.2f, K_PUCK, k);
    }
    for (int k = 0; k < 2; ++k) { /* the laser slings kick off the long side */
        float a = k ? 245 : 113, d = k ? 227 : 131;
        seg(a, 243, d, 272, 1.4f, K_SLING, k);
        seg(a, 243, a, 262, 1.4f, K_WALL, 0), seg(a, 262, d, 272, 1.4f, K_WALL, 0);
    }
}
static void build_table(int board) {
    nseg = ncirc = 0;
    /* the outer wall: left side, the two rounded top corners, the right side (the plunger lane's) */
    seg(84, DRAIN_Y + 10, 84, 52, 0, K_WALL, 0);
    arc(133, 52, 49, 49, PI, 1.5f * PI, 14, 0, K_WALL, 0);
    seg(133, 3, 242, 3, 0, K_WALL, 0);
    arc(242, 52, 49, 49, 1.5f * PI, 2 * PI, 14, 0, K_WALL, 0);
    seg(291, 52, 291, DRAIN_Y + 10, 0, K_WALL, 0);
    /* the plunger lane's wall and the one-way flap at its top */
    seg(278, 70, 278, DRAIN_Y + 10, 1.5f, K_WALL, 0);
    seg(291, 57, 279.2f, 69.5f, 0.5f, K_ONEWAY, 0);
    /* outlane guides, their posts, and the inlane rails */
    seg(97, 240, 97, 273, 1.3f, K_WALL, 0);
    seg(261, 240, 261, 273, 1.3f, K_WALL, 0);
    circ(97, 240, 2.6f, K_POST, 1);
    circ(261, 240, 2.6f, K_POST, 2);
    seg(99, 274, 134, 294, 3.7f, K_RAIL, 0);
    seg(259, 274, 224, 294, 3.7f, K_RAIL, 1);
    if (board == HEAVEN) { build_heaven(); return; }
    if (board == CANADA) { build_canada(); return; }
    if (board == CYBER) { build_cyber(); return; }
    dome_y = 131;
    /* the left wall's bone ledge */
    static const float notch[] = { 84, 150, 92, 160, 104, 168, 108, 178, 104, 190, 92, 198, 84, 206 };
    poly(notch, 7, 0, 2.6f, K_LEDGE, 0);
    /* the gate: only its lower part is solid, so the ball rolls over the top of the picture */
    /* its top is a low roof, so a ball can't come to rest on it */
    static const float gate_l[] = { 166, 48, 166, 42, 179, 35 };
    static const float gate_r[] = { 192, 48, 192, 42, 179, 35 };
    poly(gate_l, 3, 0, 1, K_GATE, 0);
    poly(gate_r, 3, 0, 1, K_GATE, 0);
    seg(166, 48, 171, 48, 1, K_GATE, 0);
    seg(187, 48, 192, 48, 1, K_GATE, 0);
    seg(171, 48, 187, 48, 1, K_DOOR, 0);
    /* the 3X and 5X cups: horseshoes open at the top */
    arc(147, 78, 10, 7.5f, 0, PI, 8, 2, K_CUP, 0);
    arc(211, 78, 10, 7.5f, 0, PI, 8, 2, K_CUP, 1);
    /* bumpers: the snake eye, the teal eye, the pyramid's all-seeing eye */
    circ(113, 47, 16.5f, K_BUMPER, B_SNAKE);
    circ(117, 117, 11, K_BUMPER, B_TEAL);
    static const float pyr[] = { 243, 81, 260, 109, 226, 109 };
    poly(pyr, 3, 1, 1, K_BUMPER, B_PYRAMID);
    /* the skull dome (solid while the gate is closed) */
    circ(DOME_X, DOME_Y, DOME_R, K_DOME, 0);
    /* the right bone kicker, its rubber facing up and left, and the post under the EXTRA hole */
    kicker_seg = nseg;
    seg(0, 0, 1, 1, 2.8f, K_KICKER, 0);
    place_kicker();
    /* the middle star: a small solid bumper */
    circ(179, 208, 7, K_BUMPER, B_STAR);
    /* two short line bumpers */
    /* the skull drop target below the bone ledge (the red line bumpers are gone) */
    circ(DROP_X, DROP_Y, 5, K_DROP, 0);
    circ(246, 208, 2.6f, K_POST, 0);
}

/* ---------------------------------------------------------------- game state */
enum { ST_TITLE, ST_PLAY, ST_OVER, ST_THANKS, ST_INITIALS, ST_SELECT };
#define MAXB 4
#define TRAIL 10
typedef struct {
    float x, y, vx, vy;
    int on;           /* on the table */
    int held, where;  /* frames left held in a hole, and which */
    int hidden;       /* in the dome */
    float quiet, dist; /* since the last collision: seconds, pixels */
    int rolled;
    float tx[TRAIL], ty[TRAIL];
    int tn;
    unsigned inside;   /* triggers it is over (edge detection) */
    int launched;      /* has left the plunger lane */
    int ramp;          /* on Cyberpunk's glass ramp, over everything else */
    int still;         /* frames it has not moved */
    int nocap;         /* frames before a hole can take it again */
} ball_t;
typedef struct { float px, py, ang, w; int s, held, glow; } flip_t;
enum { H_SOUL, H_EXTRA, H_CUP3, H_CUP5, H_DOME, H_GATE, H_FALLS, H_SLOT, HOLES };
/* Heaven's trumpet and dove holes take the SOUL and EXTRA holes' places, and Canada's syrup and
 * donut do too; they have no cups */
static const float HOLES_X[BOARDS][4] = { { 116, 256, 147, 211 }, { 112, 254, -50, -50 }, { 106, 257, -50, -50 }, { 110, 256, -50, -50 } };
static const float HOLES_Y[BOARDS][4] = { { 144, 220, 79.5f, 79.5f }, { 199, 222, -50, -50 }, { 212, 206, -50, -50 }, { 202, 205, -50, -50 } };
#define HOLE_X HOLES_X[g.board]
#define HOLE_Y HOLES_Y[g.board]

static struct {
    int state, t;          /* state, frames in it */
    int ret_down, ret_t, centre_down, quit;
    int board, sel;        /* the board in play, the one lit on the select screen */
    int view, slide, slide_dir; /* the select screen's left-hand board; frames left of its slide, and which way */
    int glass[3], glass_t; /* Heaven's stained glass: down; frames until all three come back */
    int stairs, harp_t;    /* steps lit (0..STEPS), frames the harp's strings shake */
    /* Canada, and Cyberpunk's HACK */
    int puck[PUCKS];       /* the letters lit: they stay from ball to ball until a multiball ends */
    int barrel_t;          /* frames since the barrels started over the falls, 0: none */
    float icer_x, goalie, spin, spin_v; /* the resurfacer's place, the goalie's reach, the loonie's turn and its speed */
    int icer_gone;         /* off until the next ball, after a hat trick */
    int icer_dir, icer_turn, icer_hits, icer_cool; /* hits this ball: three are a hat trick */
    int hats_t, tail_t, penalty_t, duck_t; /* frames left: hats falling, the beaver's tail, PENALTY!, the music held low */
    /* Cyberpunk */
    int hack_t;            /* frames since the slot took the ball that starts System Overload, 0: none */
    int cubes, clock_t;    /* the cube's hits this ball: three are an Overclock; frames of it left */
    int denied_t, crash_t; /* frames left: ACCESS DENIED, the picture tearing after a tilt */
    int over_k, over_t;    /* how far System Overload's colours are in (0..256), and where their wave is */
    int anim;              /* the neon's clock, in quarter frames: faster in an Overclock */
    int paused;
    int drop_dn, drop_t;   /* the skull drop target: down, frames until it pops back up */
    ball_t b[MAXB];
    flip_t f[2];
    int key_l, key_r;
    /* plunger */
    int plunging;
    float pull, cap;       /* 0..1 held, cap offset px */
    int autoplunge;        /* frames to an automatic launch (ball save) */
    /* score and rules */
    unsigned score, gate_at, bonus, next_extra;
    int ball_no, balls_left, extra_balls, bonus_x;
    int lane[2], blane[3], star[3], kick[2];
    int dome_hits, jaw, locks, multiball, jackpots, jackpot_t, souls, special_lit;
    int gate_open, gate_t;    /* frames left */
    int extra_lit;
    int save_t;               /* ball save frames left */
    int cup_mult, cup_t, cup_which;
    int combo, combo_t;
    int tilted, nudge_t[8], nudges;
    /* end of ball */
    int ending, end_t, bonus_shown, bonus_total;
    int laugh_t;
    int entering;             /* frames since the ball went through the gate */
    /* effects */
    float pulse;              /* chaos star lightning, 0..1 */
    int shake_t, flash_t, flash_k;
    int callout_t;
    char callout[2][16];
    int callout_style[2];
    int sling_cool[2], sling_flash[2], dome_cool, bump_cool[BUMPERS], ledge_cool, kick_cool, coll_cool, door_cool;
    int hit_flash[BUMPERS], star_hits, cup_flash, esmile_t;
    /* game over and initials */
    unsigned final_score;
    int initials_pos, initials_slot;
    char initials[4];
    int wheel_acc;
    int intro_t; /* frames until the music is at full volume: Heaven's intro plays alone first */
    /* volume */
    int volume, vol_req;
    float play_s;
    int frame;
} g;

typedef struct { float x, y; int t; char s[12]; } popup_t;
#define POPUPS 12
static popup_t pops[POPUPS];
typedef struct { float x, y, vx, vy; int t, col; } spark_t;
#define SPARKS 64
static spark_t sparks[SPARKS];

static game_save_t save;
static int save_dirty;
static unsigned save_check(const game_save_t *s) {
    unsigned h = s->magic * 2654435761u;
    for (int i = 0; i < HISCORES; ++i)
        h = (h ^ s->hi[i].score) * 16777619u ^ (unsigned)(s->hi[i].name[0] | s->hi[i].name[1] << 8 | s->hi[i].name[2] << 16);
    return h ^ 0x5a17c3u;
}
static void default_scores(void) {
    static const unsigned d[HISCORES] = { 150000, 100000, 75000, 50000, 25000 };
    static const char *n[HISCORES] = { "CBN", "DMN", "IMP", "BAT", "SKL" };
    save.magic = SAVE_MAGIC;
    for (int i = 0; i < HISCORES; ++i) save.hi[i].score = d[i], cpy(save.hi[i].name, n[i]);
    save.check = save_check(&save);
}
const game_save_t *game_save(int *dirty) { *dirty = save_dirty, save_dirty = 0; return &save; }

/* ---------------------------------------------------------------- callouts, popups, sparks */
static void callout(const char *a, int sa, const char *b, int sb, int frames) {
    cpy(g.callout[0], a), cpy(g.callout[1], b ? b : "");
    g.callout_style[0] = sa, g.callout_style[1] = sb, g.callout_t = frames;
}
static void popup(float x, float y, unsigned pts) {
    int k = 0;
    for (int i = 1; i < POPUPS; ++i) if (pops[i].t < pops[k].t) k = i;
    pops[k].x = x, pops[k].y = y - 8, pops[k].t = 48;
    cpy(pops[k].s, "+"), cat_int(pops[k].s, (int)pts);
}
static void spark_burst(float x, float y, int n, int col) {
    for (int i = 0; i < n; ++i) {
        int k = (int)(rnd() % SPARKS);
        float a = frnd(0, 2 * PI), v = frnd(40, 160);
        sparks[k].x = x, sparks[k].y = y, sparks[k].vx = v * fcos(a), sparks[k].vy = v * fsin(a);
        sparks[k].t = 14 + (int)(rnd() % 14), sparks[k].col = col;
    }
}
static void shake(int frames) { if (frames > g.shake_t) g.shake_t = frames; }
static void flash(int frames, int k) { g.flash_t = frames, g.flash_k = k; }

/* ---------------------------------------------------------------- scoring */
static void open_gate(void);
#define POINTS 2 /* every score, on every board, is worth this many times its number in the code */
#define GATE_STEP 100000u
#define STEPS 13
static void award(unsigned pts, float x, float y) {
    if (g.tilted || g.state != ST_PLAY) return;
    pts *= POINTS;
    if (g.multiball) pts += pts / 2; /* 1.5 times until only one ball is left */
#ifdef HOST
    { extern void host_award(unsigned); host_award(pts); }
#endif
    g.score += pts;
    if (pts >= 100) popup(x, y, pts);
    if (!g.gate_open && g.score >= g.gate_at) open_gate();
    if (g.score >= g.next_extra) {
        g.next_extra += 100000;
        if (!g.extra_lit) g.extra_lit = 1, callout("EXTRA", 11, "BALL LIT", 6, 90);
    }
}
/* a shot's points: a cup's 3X or 5X, while lit, multiplies the next one */
static void award_shot(unsigned pts, float x, float y) {
    if (g.cup_t > 0) {
        pts *= (unsigned)g.cup_mult, g.cup_t = 0;
        char t[12] = "";
        cat_int(t, g.cup_mult), cat(t, "X SHOT");
        callout(t, 7, "", 0, 60);
    }
    award(pts, x, y);
}
/* a "shot": counts towards a combo when it follows another within 3 s */
static void shot(float x, float y) {
    if (g.tilted) return;
    if (g.combo_t > 0) {
        if (g.combo < 5) ++g.combo;
        char t[8] = "X";
        cat_int(t, g.combo);
        callout("COMBO", 7, t, 7, 70);
        award(100u * (unsigned)g.combo, x, y - 10);
        if (g.f[0].glow < 3) ++g.f[0].glow, ++g.f[1].glow;
    } else g.combo = 1;
    g.combo_t = 180;
}

/* ---------------------------------------------------------------- balls */
static ball_t *new_ball(float x, float y, float vx, float vy) {
    for (int i = 0; i < MAXB; ++i)
        if (!g.b[i].on) {
            ball_t *b = &g.b[i];
            mset(b, 0, sizeof *b);
            b->on = 1, b->x = x, b->y = y, b->vx = vx, b->vy = vy;
            return b;
        }
    return 0;
}
static int balls_on(void) { int n = 0; for (int i = 0; i < MAXB; ++i) n += g.b[i].on; return n; }
static void serve(int auto_launch) {
    ball_t *b = new_ball(LANE_X, CAP_Y - BR, 0, 0);
    if (b) b->launched = 0;
    g.autoplunge = auto_launch ? 50 : 0;
}

static void open_gate(void) {
    g.gate_open = 1, g.gate_t = 30 * 60;
    sfx(g.board == HEAVEN ? SND_HEAVEN_BELL : SND_GATE3, 256, 179);
    callout(g.board == CANADA ? "NET" : "GATE", 8, "OPEN!", 8, 120);
    flash(10, 140), shake(12);
    /* the dome sinks: a ball inside comes out */
    for (int i = 0; i < MAXB; ++i)
        if (g.b[i].on && g.b[i].hidden && g.b[i].where == H_DOME) g.b[i].held = 1;
}
static void close_gate(void) {
    g.gate_open = 0;
    g.gate_at = g.score + GATE_STEP;
    g.stairs = 0;
    sfx(g.board == CANADA ? SND_CANADA_MISSED : g.board == CYBER ? SND_CYBER_DENIED : SND_GATE3, g.board >= CANADA ? 256 : 200, 179);
    callout(g.board == CANADA ? "NET" : "GATE", 8, "CLOSED", 8, 100);
    if (g.board == HEAVEN) return; /* the seraph never sinks */
    if (g.board == CYBER) { /* and one in the portal */
        g.denied_t = 130;
        for (int i = 0; i < MAXB; ++i) {
            ball_t *b = &g.b[i];
            if (b->on && !b->ramp && b->x > 103 && b->x < 153 && b->y > 20 && b->y < 69.6f + BR + 1) b->y = 69.6f + BR + 2, b->x = clampf(b->x, 117, 139), b->vy = 60;
        }
        return;
    }
    if (g.board == CANADA) { /* a ball in the net's mouth is put out in front of it */
        for (int i = 0; i < MAXB; ++i) {
            ball_t *b = &g.b[i];
            if (b->on && b->x > 158 && b->x < 200 && b->y > 32 && b->y < NET_Y + BR + 1) b->y = NET_Y + BR + 2, b->vy = 60;
        }
        return;
    }
    /* the dome rises: a ball where it stands is pushed out below it */
    for (int i = 0; i < MAXB; ++i) {
        ball_t *b = &g.b[i];
        float dx = b->x - DOME_X, dy = b->y - DOME_Y;
        if (b->on && dx * dx + dy * dy < (DOME_R + BR) * (DOME_R + BR)) b->x = DOME_X, b->y = DOME_Y + DOME_R + BR + 1, b->vy = 120;
    }
}

#define MUSIC_IN 60 /* frames the music takes to fade in after an intro */
/* a board loads in: a new game's first, or the next one through the gate */
static void start_board(int board) {
    g.board = board, music_board = board;
    build_table(board);
    for (int i = 0; i < MAXB; ++i) g.b[i].on = 0;
    g.drop_dn = 0;
    g.lane[0] = g.lane[1] = 0, g.special_lit = 0;
    for (int i = 0; i < 3; ++i) g.blane[i] = g.star[i] = g.glass[i] = 0;
    g.kick[0] = 1, g.kick[1] = 0;
    g.dome_hits = g.jaw = g.locks = g.multiball = g.souls = 0;
    g.gate_open = 0, g.gate_at = g.score + GATE_STEP, g.stairs = 0, g.harp_t = 0;
    g.save_t = 0, g.cup_t = 0, g.combo = 0, g.combo_t = 0;
    g.tilted = 0, g.nudges = 0, g.ending = 0, g.laugh_t = 0, g.entering = 0;
    g.plunging = 0, g.pull = 0;
    g.f[0].glow = g.f[1].glow = 0;
    g.esmile_t = 0, g.star_hits = 0, g.cup_flash = 0;
    for (int i = 0; i < PUCKS; ++i) g.puck[i] = 0;
    g.barrel_t = g.hats_t = g.tail_t = g.penalty_t = g.duck_t = 0;
    g.spin_v = SPIN_SLOW, g.icer_gone = 0;
    g.hack_t = g.cubes = g.clock_t = g.denied_t = g.crash_t = g.over_k = 0;
    g.icer_x = CX, g.icer_dir = 1, g.icer_turn = g.icer_hits = g.icer_cool = 0, g.goalie = 0;
    music_rate = 65536;
    static const int INTRO[BOARDS] = { SND_SOUL, SND_HEAVEN_INTRO, SND_CANADA_INTRO, SND_CYBER_INTRO };
    g.intro_t = board == INFERNO ? 0 : SOUNDS[INTRO[board]].len / (24000 / 60) + MUSIC_IN;
    music_on = !g.intro_t;
    sfx(INTRO[board], 256, 187);
    serve(0);
}
static void start_game(int board) {
    g.state = ST_PLAY, g.t = 0, g.paused = 0;
    g.score = 0, g.next_extra = 60000;
    g.ball_no = 1, g.balls_left = 2, g.extra_balls = 0, g.extra_lit = 0;
    g.bonus = 0, g.bonus_x = 1;
    g.play_s = 0;
    start_board(board);
}
static void next_ball(void) {
    g.ending = 0, g.tilted = 0, g.nudges = 0;
    g.bonus = 0, g.bonus_x = 1, g.multiball = 0, g.cup_t = 0, g.combo_t = 0;
    for (int i = 0; i < 3; ++i) g.blane[i] = 0;
    g.f[0].glow = g.f[1].glow = 0;
    g.kick[0] = 1;
    g.icer_hits = 0, g.icer_gone = 0, g.penalty_t = 0;
    g.cubes = 0, g.clock_t = 0, g.crash_t = 0;
    serve(0);
}
/* the multiball is over: Canada's and Cyberpunk's letters start again */
static void end_multiball(void) {
    if (g.multiball) for (int i = 0; i < PUCKS; ++i) g.puck[i] = 0;
    g.multiball = 0, g.barrel_t = 0, g.hack_t = 0;
}
static int letters(void) { return g.board == CYBER ? KEYS : PUCKS; }
static int spelled(void) { for (int i = 0; i < letters(); ++i) if (!g.puck[i]) return 0; return 1; }
static int qualifies(unsigned s) { return s > save.hi[HISCORES - 1].score; }
static void to_title(void) {
    g.state = ST_TITLE, g.t = 0;
    music_on = 0;
}
static void end_game(int thanks) {
    g.final_score = g.score;
    for (int i = 0; i < MAXB; ++i) g.b[i].on = 0;
    g.state = thanks ? ST_THANKS : ST_OVER, g.t = 0;
    music_on = 0;
    music_rate = 65536;
    if (!thanks) sfx(SND_GAMEOVER, 256, 187);
}
static void to_initials(void) {
    g.state = ST_INITIALS, g.t = 0;
    g.initials_pos = 0;
    cpy(g.initials, "AAA");
    g.wheel_acc = 0;
}
static void store_initials(void) {
    int k = HISCORES - 1;
    while (k > 0 && save.hi[k - 1].score < g.final_score) --k;
    for (int i = HISCORES - 1; i > k; --i) save.hi[i] = save.hi[i - 1];
    save.hi[k].score = g.final_score;
    cpy(save.hi[k].name, g.initials);
    save.magic = SAVE_MAGIC, save.check = save_check(&save);
    save_dirty = 1;
}

/* ---------------------------------------------------------------- hits */
static const int CANADA_COL[BUMPERS] = { 0xff5050, 0xff9040, 0xffd040, 0xffd860 };
static const int CYBER_COL[BUMPERS] = { 0x40e0ff, 0xff40c0, 0xa060ff, 0x60f0ff };
/* three hits on the star, the sun, the loonie or the cube relight the kickbacks */
static void star_hit(float x, float y) {
    if (++g.star_hits < 3) return;
    g.star_hits = 0;
    if (g.kick[0] && g.kick[1]) return;
    g.kick[0] = g.kick[1] = 1;
    award(250, x, y - 10);
    callout("KICK", 11, "BACKS LIT", 6, 90);
}
/* Cyberpunk's cube: three hits in one ball are an Overclock */
static void cube_hit(float x, float y) {
    if (g.cubes >= 3 || g.tilted) return;
    if (++g.cubes < 3) { callout("CUBE", 3, g.cubes == 1 ? "1 OF 3" : "2 OF 3", 6, 70); return; }
    g.clock_t = 300;
    award(2500, x, y - 12);
    callout("OVER", 7, "CLOCK!", 7, 150);
    sfx(SND_SPECIALTARGET, 256, x);
    flash(6, 120), shake(10);
}
/* the ball rolls through the loonie and sets it spinning */
static void loonie_hit(const ball_t *b) {
    g.spin_v = clampf(g.spin_v + 0.9f, 0, 1.1f);
    g.hit_flash[B_STAR] = 10;
    sfx(SND_STARROLLOVER, 210, b->x);
    spark_burst(CX, LOONIE_Y, 8, 0xffd860);
    award(50, b->x, b->y);
    g.bonus += 3;
    star_hit(b->x, b->y);
}
static float hit_ny; /* the last contact's normal, y: > 0 below the thing hit */
static void hit(int kind, int id, float impact, ball_t *b) {
    float x = b->x, y = b->y;
    int quiet = impact < 60, centre = g.board == HEAVEN ? SND_STARROLLOVER : SND_SKULLHIT;
    switch (kind) {
    case K_BUMPER:
        if (g.bump_cool[id]) break;
        g.bump_cool[id] = 6, g.hit_flash[id] = 10;
        sfx_bumper(x);
        spark_burst(x, y, 10, g.board == CYBER ? CYBER_COL[id] : g.board == CANADA ? CANADA_COL[id] : g.board == HEAVEN ? 0xffe090 : id == B_TEAL ? 0x40c0ff : 0xff8020);
        award(15, x, y);
        g.bonus += 3;
        if (id == B_STAR) star_hit(x, y);
        if (id == B_STAR && g.board == CYBER) cube_hit(x, y);
        break;
    case K_SLING:
        if (g.sling_cool[id]) break;
        g.sling_cool[id] = 6, g.sling_flash[id] = 12;
        sfx(SND_BALLCOLLISION3, 220, x);
        spark_burst(x, y, 8, g.board == CYBER ? (id ? 0xff40c0 : 0x40e0ff) : 0xff3020);
        award(10, x, y);
        break;
    case K_KICKER:
        if (g.kick_cool) break;
        g.kick_cool = 6;
        sfx(SND_BALLCOLLISION3, 200, x);
        spark_burst(x, y, 6, 0xff3020);
        award(10, x, y);
        break;
    case K_LEDGE:
        if (quiet || g.ledge_cool) break;
        g.ledge_cool = 12;
        sfx(SND_BALLCOLLISION3, clampi((int)impact / 3, 40, 220), x);
        award(10, x, y);
        break;
    case K_DOME:
        if (g.dome_cool || impact < 120) break;
        g.dome_cool = 30;
        if (hit_ny < 0.55f) { /* a glancing blow off the dome's glass */
            if (g.board == HEAVEN) sfx(SND_BALLCOLLISION3, 160, x); else sfx(SND_SKULLHIT, 120, x);
            award(20, x, y);
            break;
        }
        /* a shot into the skull's face */
        shake(6);
        if (g.multiball) {
            if (g.jackpot_t) { sfx(centre, 200, x); award(100, x, y); break; }
            ++g.jackpots;
            g.jackpot_t = 600; /* relit after 10 s */
            sfx(SND_JACKPOT, 256, x);
            callout("JACKPOT", 9, "7,500", 7, 120);
            flash(8, 160), shake(18);
            award(2500, x, y);
            shot(x, y);
        } else if (!g.jaw) {
            sfx(centre, 230, x);
            ++g.dome_hits;
            award_shot(100, x, y);
            if (g.dome_hits >= 3) g.jaw = 1, sfx(g.board == HEAVEN ? SND_SPECIALTARGET : SND_SKULLJAWDROP, 256, x), callout("LOCK", 7, "IS LIT", 6, 90);
        }
        break;
    case K_DROP:
        if (g.drop_dn) break;
        g.drop_dn = 1, g.drop_t = 240;
        sfx(SND_SKULLHIT, 230, x);
        spark_burst(DROP_X, DROP_Y, 10, 0xfff0c0);
        award_shot(250, x, y);
        g.bonus += 10;
        break;
    case K_DOOR:
        if (g.door_cool || quiet) break;
        g.door_cool = 10;
        sfx(SND_DOORCLANG, clampi((int)impact / 2, 60, 256), x);
        spark_burst(x, g.board == CYBER ? 70 : g.board == CANADA ? NET_Y : g.board == HEAVEN ? 57 : 48, 12, g.board == CYBER ? 0xff3060 : g.board == CANADA ? 0xe0f0ff : 0xffa030);
        award(20, x, y);
        break;
    case K_HARP: { /* the shorter strings at the top sound higher */
        if (quiet || g.ledge_cool) break;
        static const int RATE[6] = { 6144, 5120, 4608, 4096, 3413, 3072 };
        g.ledge_cool = 12, g.harp_t = 40;
        sfx_rate(SND_HEAVEN_HARPSTRING, clampi((int)impact / 2, 90, 256), x, RATE[clampi((int)(y - 113) / 12, 0, 5)]);
        award(25, x, y);
        break;
    }
    case K_GLASS:
        if (g.glass[id]) break;
        g.glass[id] = 1, g.glass_t = 90;
        sfx(SND_HEAVEN_DING, 230, x);
        spark_burst(GLASS_X[id], 184, 10, 0xa0d0ff);
        award_shot(75, x, y);
        g.bonus += 15;
        if (g.glass[0] && g.glass[1] && g.glass[2]) {
            if (g.bonus_x < 5) ++g.bonus_x;
            char t[8] = "";
            cat_int(t, g.bonus_x), cat(t, "X");
            award(200, x, y - 12);
            callout("BONUS", 4, t, 7, 90);
        }
        break;
    case K_PUCK:
        if (g.puck[id] || g.multiball) { /* lit already: just a knock */
            if (quiet || g.coll_cool) break;
            g.coll_cool = 6;
            sfx(SND_BALLCOLLISION3, clampi((int)impact / 3, 40, 220), x);
            award(10, x, y);
            break;
        }
        if (g.tilted) break;
        g.puck[id] = 1;
        if (g.board == CYBER) { /* each key has its own note */
            static const int RATE[KEYS] = { 4096, 4871, 5793, 6889 };
            sfx_rate(SND_STARROLLOVER, 240, x, RATE[id]);
            spark_burst(KEY_X[id], KEY_Y[id], 10, id < 2 ? 0x40e0ff : 0xff40c0);
        } else {
            sfx(SND_HEAVEN_DING, 230, x);
            spark_burst(PUCK_X[id], PUCK_Y[id], 10, 0xff6060);
        }
        award_shot(75, x, y);
        g.bonus += 15;
        if (spelled()) {
            if (g.bonus_x < 5) ++g.bonus_x;
            award(500, x, y - 12);
            if (g.board == CYBER) {
                callout("SHOOT", 11, "SLOT!", 11, 150);
                sfx(SND_SPECIALTARGET, 256, x);
                flash(6, 120);
                break;
            }
            callout("SHOOT", 7, "FALLS!", 7, 150);
            sfx(SND_CANADA_OCANADA, 256, 187);
            g.duck_t = SOUNDS[SND_CANADA_OCANADA].len / (24000 / 60) + 20;
            flash(6, 120);
        }
        break;
    case K_DAM: /* the beaver's tail slaps the ball away */
        if (quiet || g.ledge_cool) break;
        g.ledge_cool = 12, g.tail_t = 18;
        sfx(SND_BALLCOLLISION3, clampi((int)impact / 2, 90, 240), x);
        award(25, x, y);
        break;
    case K_SIGN: /* the neon sign buzzes and throws the ball back */
        if (quiet || g.ledge_cool) break;
        g.ledge_cool = 12, g.tail_t = 24;
        sfx(SND_BALLCOLLISION3, clampi((int)impact / 2, 90, 240), x);
        spark_burst(x, y, 6, 0xff60d0);
        award(25, x, y);
        break;
    case K_STAIR: case K_RAMP:
    case K_CUP: case K_RAIL: case K_WALL: case K_POST: case K_RUBBER: case K_GATE: case K_ONEWAY:
        if (impact > 70 && !g.coll_cool) {
            g.coll_cool = 4;
            sfx(SND_BALLCOLLISION3, clampi((int)impact / 4, 30, 200), x);
        }
        break;
    }
}

/* ---------------------------------------------------------------- physics */
#define SUB 10
#define DT (1.f / (60 * SUB))
#define GRAV 440.f
#define VMAX 1150.f
#define OMEGA_UP 34.f
#define OMEGA_DN 20.f
static const float FL_R0 = 5.6f, FL_R1 = 3.0f; /* the flipper's radius at its pivot and tip */

/* push the ball out of a capsule a-b (radius r); returns the impact speed, -1 for no contact */
static float collide_seg(ball_t *b, const seg_t *s, float e, float *nx_, float *ny_) {
    float dx = s->bx - s->ax, dy = s->by - s->ay, l2 = dx * dx + dy * dy;
    float t = l2 > 0 ? ((b->x - s->ax) * dx + (b->y - s->ay) * dy) / l2 : 0;
    t = clampf(t, 0, 1);
    float cx = s->ax + dx * t, cy = s->ay + dy * t, ex = b->x - cx, ey = b->y - cy, d2 = ex * ex + ey * ey, rr = BR + s->r;
    if (d2 >= rr * rr) return -1;
    float d = fsqrt(d2);
    float nx, ny;
    if (d < 1e-4f) nx = -dy, ny = dx, d = fsqrt(l2), nx /= d, ny /= d, d = 0;
    else nx = ex / d, ny = ey / d;
    if (s->kind == K_STAIR) { /* solid only from inside, to a ball going out */
        if ((b->x - s->ax) * -dy + (b->y - s->ay) * dx > 0 || b->vx * -dy + b->vy * dx <= 0) return -1;
    }
    if (s->kind == K_ONEWAY) { /* solid only from above and to the left */
        if ((b->x - s->ax) * -0.70711f + (b->y - s->ay) * -0.70711f < 0) return -1;
    }
    b->x += nx * (rr - d), b->y += ny * (rr - d);
    float vn = b->vx * nx + b->vy * ny;
    *nx_ = nx, *ny_ = ny;
    if (vn >= 0) return 0;
    b->vx -= (1 + e) * vn * nx, b->vy -= (1 + e) * vn * ny;
    b->vx *= 0.995f, b->vy *= 0.995f;
    return -vn;
}
static float collide_circ(ball_t *b, const circ_t *c, float e, float *nx_, float *ny_) {
    float ex = b->x - c->x, ey = b->y - c->y, d2 = ex * ex + ey * ey, rr = BR + c->r;
    if (d2 >= rr * rr) return -1;
    float d = fsqrt(d2);
    float nx = d > 1e-4f ? ex / d : 0, ny = d > 1e-4f ? ey / d : -1;
    b->x = c->x + nx * rr, b->y = c->y + ny * rr;
    float vn = b->vx * nx + b->vy * ny;
    *nx_ = nx, *ny_ = ny;
    if (vn >= 0) return 0;
    b->vx -= (1 + e) * vn * nx, b->vy -= (1 + e) * vn * ny;
    return -vn;
}
static void kick(ball_t *b, float nx, float ny, float speed) {
    float vn = b->vx * nx + b->vy * ny;
    if (vn < speed) b->vx += (speed - vn) * nx, b->vy += (speed - vn) * ny;
}
static void flip_tip(const flip_t *f, float *tx, float *ty) {
    *tx = f->px + f->s * FLIP_LEN * fcos(f->ang), *ty = f->py + FLIP_LEN * fsin(f->ang);
}
static int collide_flipper(ball_t *b, flip_t *f) {
    float tx, ty;
    flip_tip(f, &tx, &ty);
    float dx = tx - f->px, dy = ty - f->py, l2 = dx * dx + dy * dy;
    float t = clampf(((b->x - f->px) * dx + (b->y - f->py) * dy) / l2, 0, 1);
    float cx = f->px + dx * t, cy = f->py + dy * t, ex = b->x - cx, ey = b->y - cy, d2 = ex * ex + ey * ey;
    float r = FL_R0 + (FL_R1 - FL_R0) * t, rr = BR + r;
    if (d2 >= rr * rr) return 0;
    float d = fsqrt(d2);
    float nx = d > 1e-4f ? ex / d : 0, ny = d > 1e-4f ? ey / d : -1;
    b->x += nx * (rr - d), b->y += ny * (rr - d);
    /* the flipper's surface moves where the ball touches it */
    float px = b->x - nx * BR - f->px, py = b->y - ny * BR - f->py, wz = f->s * f->w;
    float svx = -wz * py, svy = wz * px;
    float rvx = b->vx - svx, rvy = b->vy - svy, vn = rvx * nx + rvy * ny;
    if (vn < 0) {
        float e = fabsf_(f->w) > 1 ? 0.45f : 0.25f;
        b->vx -= (1 + e) * vn * nx, b->vy -= (1 + e) * vn * ny;
        /* a little grip along the rubber */
        float tvx = rvx - vn * nx, tvy = rvy - vn * ny;
        b->vx -= tvx * 0.02f, b->vy -= tvy * 0.02f;
        if (-vn > 80 && !g.coll_cool) g.coll_cool = 4, sfx(SND_BALLCOLLISION3, clampi((int)-vn / 5, 20, 150), b->x);
    }
    return 1;
}

static void ball_lost(ball_t *b);
static void capture(ball_t *b, int where, int frames) {
    b->held = frames, b->where = where, b->vx = b->vy = 0, b->ramp = 0;
    if (where < 4) b->x = HOLE_X[where], b->y = HOLE_Y[where];
}
static void eject(ball_t *b) {
    switch (b->where) {
    case H_SOUL: b->vx = 230, b->vy = 110; break;
    case H_EXTRA: b->vx = -230, b->vy = 110; break;
    case H_CUP3: b->y -= 3, b->vx = -95, b->vy = -170; break;
    case H_CUP5: b->y -= 3, b->vx = 95, b->vy = -170; break;
    case H_FALLS:
        b->hidden = 0, b->x = FALLS_X + 4, b->y = FALLS_Y + 6;
        b->vx = frnd(150, 200), b->vy = frnd(50, 80);
        break;
    case H_SLOT:
        b->hidden = 0, b->x = SLOT_X, b->y = SLOT_Y + 3;
        b->vx = frnd(-25, 25), b->vy = frnd(130, 180);
        break;
    case H_DOME:
        b->hidden = 0;
        if (g.gate_open && g.board != HEAVEN) b->x = DOME_X, b->y = DOME_Y, b->vx = frnd(-40, 40), b->vy = 80;
        else b->x = DOME_X, b->y = DOME_Y + DOME_R + BR + 1, b->vx = frnd(-60, 60), b->vy = 160;
        break;
    }
    if (b->where != H_DOME) sfx(SND_KICKHOLEEJECT, 220, b->x);
    b->nocap = 40;
    b->quiet = 0, b->dist = 0;
}
/* the ball came to rest in a hole or cup */
static void hole_scored(ball_t *b, int where) {
    sfx(where >= H_CUP3 ? SND_CUPCAPTURE : SND_KICKHOLEIN, 230, b->x);
    if (g.tilted) { capture(b, where, 40); return; }
    switch (where) {
    case H_SOUL:
        ++g.souls;
        g.bonus += 60;
        { char t[12] = "X"; cat_int(t, g.souls); callout(g.board == CYBER ? "DATA" : g.board == CANADA ? "SYRUP" : g.board == HEAVEN ? "FANFARE" : "SOUL", 12, t, 12, 80); }
        award_shot(200, b->x, b->y);
        break;
    case H_EXTRA:
        award_shot(200, b->x, b->y);
        if (g.extra_lit) {
            g.extra_lit = 0, ++g.extra_balls;
            sfx(SND_EXTRABALL, 256, b->x);
            callout("EXTRA", 11, "BALL!", 11, 120);
            flash(6, 120);
        }
        break;
    case H_CUP3: case H_CUP5:
        award_shot(300, b->x, b->y);
        g.cup_mult = where == H_CUP3 ? 3 : 5, g.cup_t = 600, g.cup_which = where;
        callout(where == H_CUP3 ? "3X" : "5X", 7, "NEXT SHOT", 6, 90);
        g.cup_flash = 150; /* its label flashes red over the cup for 2.5 s */
        break;
    }
    shot(b->x, b->y);
    capture(b, where, 60);
}
static void lock_ball(ball_t *b) {
    b->hidden = 1;
    capture(b, H_DOME, 90);
    b->x = DOME_X, b->y = DOME_Y;
    ++g.locks;
    g.jaw = 0, g.dome_hits = 0;
    award_shot(750, DOME_X, DOME_Y);
    shot(DOME_X, DOME_Y);
    if (g.locks >= 3) {
        g.locks = 0, g.multiball = 1, g.jackpots = 0;
        b->held = 120;
        sfx(SND_MULTIBALLSTART, 256, DOME_X);
        callout("MULTI", 8, "BALL!", 8, 150);
        flash(12, 180), shake(20);
        g.save_t = 15 * 60;
    } else {
        sfx(g.board == HEAVEN ? SND_HEAVEN_BELL : SND_BALLLOCK, 256, DOME_X);
        char t[12] = "LOCK ";
        cat_int(t, g.locks);
        callout("BALL", 7, t, 7, 100);
    }
}

/* a ball in the pool under the falls */
#define BARREL_FALL 38 /* frames a barrel takes to come down, and between barrels */
#define BARREL_GAP 24
static void falls_scored(ball_t *b) {
    b->hidden = 1;
    capture(b, H_FALLS, 45);
    b->x = FALLS_X, b->y = FALLS_Y;
    sfx(SND_KICKHOLEIN, 230, b->x);
    spark_burst(FALLS_X, FALLS_Y, 14, 0xc0f0ff);
    if (g.tilted) return;
    shot(FALLS_X, FALLS_Y); /* first: its COMBO callout gives way to the ones below */
    if (g.multiball) {
        if (g.jackpot_t || g.barrel_t) { award(100, FALLS_X, FALLS_Y); return; }
        ++g.jackpots;
        g.jackpot_t = 600; /* relit after 10 s */
        sfx(SND_JACKPOT, 256, FALLS_X);
        callout("JACKPOT", 9, "7,500", 7, 120);
        flash(8, 160), shake(18);
        award(2500, FALLS_X, FALLS_Y);
    } else if (spelled()) {
        /* three barrels go over the falls, and a ball comes out as each one lands */
        g.multiball = 1, g.jackpots = 0, g.jackpot_t = 0, g.barrel_t = 1;
        b->held = BARREL_FALL;
        sfx(SND_CANADA_MULTIBALL, 256, 179);
        callout("MULTI", 8, "BALL!", 8, 150);
        flash(12, 180), shake(20);
        g.save_t = 15 * 60;
        award_shot(750, FALLS_X, FALLS_Y);
    } else award_shot(200, FALLS_X, FALLS_Y);
}
/* a ball in the mainframe's slot. System Overload: a robot voice says so (and nothing is written), the
 * whole screen goes psychedelic, and three balls come out; it lasts until one ball is left */
#define HACK_WAIT 110 /* frames the voice has to itself, and between balls */
#define HACK_GAP 24
static void slot_scored(ball_t *b) {
    b->hidden = 1;
    capture(b, H_SLOT, 45);
    b->x = SLOT_X, b->y = SLOT_Y;
    sfx(SND_KICKHOLEIN, 230, b->x);
    spark_burst(SLOT_X, SLOT_Y, 14, 0x60ffc0);
    if (g.tilted) return;
    shot(SLOT_X, SLOT_Y);
    if (g.multiball) {
        if (g.jackpot_t || g.hack_t) { award(100, SLOT_X, SLOT_Y); return; }
        ++g.jackpots;
        g.jackpot_t = 600; /* relit after 10 s */
        sfx(SND_JACKPOT, 256, SLOT_X);
        callout("JACKPOT", 9, "7,500", 7, 120);
        flash(8, 160), shake(18);
        award(2500, SLOT_X, SLOT_Y);
    } else if (spelled()) {
        award_shot(750, SLOT_X, SLOT_Y);
        g.multiball = 1, g.jackpots = 0, g.jackpot_t = 0, g.hack_t = 1, g.over_t = 0;
        g.callout_t = 0;
        b->held = HACK_WAIT;
        sfx(SND_CYBER_OVERLOAD, 256, 187);
        g.duck_t = SOUNDS[SND_CYBER_OVERLOAD].len / (24000 / 60) + 10;
        shake(20);
        g.save_t = 15 * 60 + HACK_WAIT;
    } else award_shot(200, SLOT_X, SLOT_Y);
}
/* the ice resurfacer: a solid block with a sloping top that drives to and fro, and leaves while the net
 * is open, and after a hat trick until the next ball */
static int icer_solid(void) { return g.icer_x > 120; }
static void icer_move(void) {
    if (g.icer_cool) --g.icer_cool;
    if (g.icer_turn) { if (--g.icer_turn == 0) g.icer_dir = -g.icer_dir; return; }
    if (g.gate_open || g.icer_gone) { /* off to the left */
        if (g.icer_x <= ICER_OFF) { g.icer_dir = 1; return; }
        if (g.icer_dir > 0) { g.icer_turn = 16; return; }
        g.icer_x -= 1.2f;
        return;
    }
    g.icer_x += g.icer_dir * (g.icer_x < ICER_X0 ? 1.f : 25.f / 60);
    if (g.icer_dir > 0 ? g.icer_x >= ICER_X1 : g.icer_x <= ICER_X0) g.icer_turn = 24;
}
static void icer_collide(ball_t *b) {
    /* its outline round (icer_x, ICER_Y), clockwise: each edge's outward normal and distance */
    static const float E[5][3] = { { -0.356f, -0.9345f, 13.08f }, { 0.356f, -0.9345f, 13.08f }, { 1, 0, 21 }, { 0, 1, 10 }, { -1, 0, 21 } };
    float x = b->x - g.icer_x, y = b->y - ICER_Y, most = -100;
    int e = 0;
    for (int i = 0; i < 5; ++i) {
        float d = x * E[i][0] + y * E[i][1] - E[i][2] - BR;
        if (d >= 0) return;
        if (d > most) most = d, e = i;
    }
    float nx = E[e][0], ny = E[e][1], drive = g.icer_turn ? 0 : g.icer_dir * 25.f;
    b->x -= nx * most, b->y -= ny * most;
    float vn = (b->vx - drive) * nx + b->vy * ny;
    if (vn >= 0) return;
    b->vx -= 1.5f * vn * nx, b->vy -= 1.5f * vn * ny;
    if (-vn < 60) return;
    b->quiet = 0, b->dist = 0, b->rolled = 0;
    if (g.icer_cool || g.tilted) return;
    g.icer_cool = 40;
    sfx(SND_DOORCLANG, clampi((int)-vn / 2, 90, 230), b->x);
    spark_burst(b->x - nx * BR, b->y - ny * BR, 10, 0xffe080);
    g.bonus += 10;
    shot(b->x, b->y);
    if (++g.icer_hits == 3) {
        award_shot(1500, b->x, b->y);
        callout("HAT", 7, "TRICK!", 7, 150);
        sfx(SND_SPECIALTARGET, 256, b->x);
        g.hats_t = 270, g.icer_gone = 1;
        flash(6, 120), shake(10);
    } else {
        award_shot(100, b->x, b->y);
        if (g.icer_hits < 3) callout("HAT", 6, g.icer_hits == 1 ? "1 OF 3" : "2 OF 3", 6, 70);
    }
}

/* triggers: the ball's centre passing over them */
enum { T_LANE0, T_LANE1, T_BL0, T_BL1, T_BL2, T_STAR0, T_STAR1, T_STAR2, T_SPECIAL, T_STAIR, TRIGS };
#define OFF_T { -20, -20, -19, -19 }
#define TRIG TRIG_[g.board]
static const float TRIG_[BOARDS][TRIGS][4] = { {
    { 143, 124, 157, 144 }, { 201, 124, 215, 144 },
    { 143, 189, 149, 205 }, { 176, 181, 182, 192 }, { 209, 189, 215, 205 },
    { -20, -20, -19, -19 }, { -20, -20, -19, -19 }, { -20, -20, -19, -19 }, /* the stars are gone or solid now */
    { 168, 71, 190, 93 }, OFF_T,
}, {
    OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, { 186, 54, 202, 76 }, /* the top of the stairs */
}, {
    OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T,
}, {
    OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T, OFF_T,
} };
static void trigger(int t, ball_t *b) {
    if (g.tilted) return;
    float x = b->x, y = b->y;
    switch (t) {
    case T_LANE0: case T_LANE1:
        sfx(SND_ROLLOVER, 200, x);
        g.lane[t - T_LANE0] = 1;
        award_shot(50, x, y);
        g.bonus += 15;
        if (b->vy < 0) shot(x, y);
        if (g.lane[0] && g.lane[1]) {
            g.lane[0] = g.lane[1] = 0;
            g.special_lit = 1;
            award(200, x, y - 10);
            callout("SPECIAL", 9, "IS LIT", 6, 80);
        }
        break;
    case T_BL0: case T_BL1: case T_BL2:
        sfx(SND_ROLLOVER, 180, x);
        g.blane[t - T_BL0] = 1;
        award(50, x, y);
        g.bonus += 15;
        if (g.blane[0] && g.blane[1] && g.blane[2]) {
            g.blane[0] = g.blane[1] = g.blane[2] = 0;
            if (g.bonus_x < 5) ++g.bonus_x;
            char t2[8];
            t2[0] = 0, cat_int(t2, g.bonus_x), cat(t2, "X");
            callout("BONUS", 4, t2, 7, 90);
        }
        break;
    case T_STAR0: case T_STAR1: case T_STAR2:
        sfx(SND_STARROLLOVER, 200, x);
        g.star[t - T_STAR0] = 1;
        award(50, x, y);
        g.bonus += 15;
        if (g.star[0] && g.star[1] && g.star[2]) {
            g.star[0] = g.star[1] = g.star[2] = 0;
            g.kick[0] = g.kick[1] = 1;
            award(250, x, y - 10);
            callout("KICK", 11, "BACKS LIT", 6, 90);
        }
        break;
    case T_STAIR:
        if (b->vx >= 0) break;
        sfx(SND_SPECIALTARGET, 240, x);
        award_shot(750, x, y + 10);
        g.bonus += 60;
        callout("STAIRS", 7, "CLIMBED", 6, 80);
        shot(x, y + 10);
        break;
    case T_SPECIAL:
        if (!g.special_lit) { sfx(SND_ROLLOVER, 160, x); award(50, x, y); break; }
        g.special_lit = 0;
        sfx(SND_SPECIALTARGET, 240, x);
        award_shot(750, x, y);
        callout("SPECIAL", 9, g.multiball ? "2,250" : "1,500", 7, 90);
        shot(x, y);
        flash(6, 120);
        spark_burst(x, y, 16, 0xff3020);
        break;
    }
}

/* into the gate */
static void enter_gate(ball_t *b) {
    g.entering = 1;
    b->held = 100000, b->where = H_GATE, b->vx = b->vy = 0, b->hidden = 1, b->ramp = 0;
    if (g.board >= CANADA) /* everything else on the table stops */
        for (int i = 0; i < MAXB; ++i) if (g.b[i].on && &g.b[i] != b) g.b[i].held = 100000, g.b[i].where = H_GATE;
    g.barrel_t = g.hack_t = 0;
    if (g.board == CANADA) { /* a goal */
        sfx(SND_CANADA_GOAL, 256, 187);
        callout("GOAL!", 8, "", 0, 240);
        flash(8, 140), shake(30);
    } else if (g.board == CYBER) {
        sfx(SND_GATEENTER, 200, b->x), sfx(SND_CYBER_GRANTED, 256, 187);
        g.callout_t = 0;
        flash(16, 200), shake(20);
    } else {
        sfx(SND_GATEENTER, 256, b->x);
        flash(30, 255), shake(20);
    }
    music_on = 0;
}
/* a substep of a ball on Cyberpunk's ramp: only its rails touch it. At the top is the portal; while that is
 * shut the ball bangs into the shutters and drops off to the left */
static int ramp_substep(ball_t *b) {
    b->vy += GRAV * DT;
    b->x += b->vx * DT, b->y += b->vy * DT;
    for (int i = 0; i < nseg; ++i) {
        float nx, ny, im;
        if (segs[i].kind == K_RAMP && (im = collide_seg(b, &segs[i], 0.2f, &nx, &ny)) > 40) hit(K_RAMP, 0, im, b), b->quiet = 0, b->dist = 0;
    }
    if (b->y > 196) b->ramp = 0;
    if (b->y >= 79) return 1;
    b->ramp = 0;
    if (!g.tilted) {
        award_shot(750, b->x, b->y + 14);
        g.bonus += 60;
        shot(b->x, b->y + 14);
        if (g.gate_open && !g.entering) { enter_gate(b); return 0; }
        callout("DATA", 3, "UPLOAD", 6, 80);
    }
    sfx(SND_DOORCLANG, 220, b->x);
    spark_burst(b->x, 73, 14, 0xff3060);
    b->y = 80, b->vx = -frnd(90, 130), b->vy = frnd(10, 40);
    return 1;
}
/* one substep of one ball; 0 once it was captured or lost */
static int ball_substep(ball_t *b) {
    if (b->ramp) return ramp_substep(b);
    b->vy += GRAV * DT;
    float sp2 = b->vx * b->vx + b->vy * b->vy;
    if (sp2 > VMAX * VMAX) { float k = VMAX / fsqrt(sp2); b->vx *= k, b->vy *= k; }
    b->x += b->vx * DT, b->y += b->vy * DT;
    float nx, ny, im, best = -1;
    int bk = -1, bid = 0;
    for (int i = 0; i < nseg; ++i) {
        const seg_t *s = &segs[i];
        if (s->kind == K_DOOR && g.gate_open) continue;
        if (s->kind == K_GLASS && g.glass[s->id]) continue;
        if (s->kind == K_RAMP) continue;
        float mnx = s->ax < s->bx ? s->ax : s->bx, mxx = s->ax < s->bx ? s->bx : s->ax;
        float mny = s->ay < s->by ? s->ay : s->by, mxy = s->ay < s->by ? s->by : s->ay, m = BR + s->r;
        if (b->x < mnx - m || b->x > mxx + m || b->y < mny - m || b->y > mxy + m) continue;
        float e = s->kind == K_RAIL ? 0.3f : s->kind == K_KICKER || s->kind == K_BUMPER || s->kind == K_SLING ? 0.6f : 0.4f;
        if ((im = collide_seg(b, s, e, &nx, &ny)) < 0) continue;
        if (s->kind == K_BUMPER && !g.tilted) kick(b, nx, ny, 330);
        /* a line bumper kicks only off its inner face, toward the flippers, never toward an outlane */
        if (s->kind == K_SLING && !g.tilted && (s->id ? nx < 0 : nx > 0)) kick(b, nx, ny, 280);
        if ((s->kind == K_DAM || s->kind == K_SIGN) && !g.tilted && im > 60) kick(b, nx, ny, 260);
        if (s->kind == K_KICKER && !g.tilted && nx * (-0.6f * fcos(kick_ang) + 0.8f * fsin(kick_ang)) + ny * (-0.6f * fsin(kick_ang) - 0.8f * fcos(kick_ang)) > 0.5f) kick(b, nx, ny, 360);
        if (s->kind == K_CUP) b->vx *= 0.9f, b->vy *= 0.9f;
        if (im > best) best = im, bk = s->kind, bid = s->id;
    }
    for (int i = 0; i < ncirc; ++i) {
        const circ_t *c = &circs[i];
        if (c->kind == K_DOME && g.gate_open && g.board == INFERNO) continue;
        if (c->kind == K_DROP && g.drop_dn) continue;
        float dx = b->x - c->x, dy = b->y - c->y, m = BR + c->r;
        if (dx > m || dx < -m || dy > m || dy < -m) continue;
        if (c->kind == K_DOME && g.jaw && !g.multiball && !g.tilted && dx * dx + dy * dy < m * m && dy > 0.55f * fsqrt(dx * dx + dy * dy)) {
            lock_ball(b);
            return 0;
        }
        float e = c->kind == K_POST ? 0.6f : c->kind == K_BUMPER ? 0.5f : c->kind == K_DROP ? 0.2f : 0.4f;
        if ((im = collide_circ(b, c, e, &nx, &ny)) < 0) continue;
        if (c->kind == K_BUMPER && !g.tilted) kick(b, nx, ny, c->id == B_STAR ? 170 : 340); /* the star kicks half as hard */
        if (im > best) best = im, bk = c->kind, bid = c->id, hit_ny = ny;
    }
    if (g.board == CANADA && icer_solid()) icer_collide(b);
    int touched = 0;
    for (int k = 0; k < 2; ++k) touched |= collide_flipper(b, &g.f[k]);
    /* the plunger's cap */
    if (b->x > PL0 - 1 && b->y + BR > CAP_Y + g.cap) {
        b->y = CAP_Y + g.cap - BR;
        if (b->vy > 0) b->vy = b->vy > 60 ? -b->vy * 0.25f : 0;
        b->vx = 0;
        touched = 1;
    }
    if (bk >= 0) {
        /* a little randomness in every real bounce (about 2 degrees, 2% speed), so the ball can't
         * settle into a loop that repeats the same shots over and over */
        if (best > 40 && bk != K_ONEWAY) {
            float a = frnd(-0.035f, 0.035f), k = frnd(0.98f, 1.02f), c = fcos(a), sn = fsin(a);
            float vx = b->vx, vy = b->vy;
            b->vx = (vx * c - vy * sn) * k, b->vy = (vx * sn + vy * c) * k;
        }
        hit(bk, bid, best, b);
        if (best > 40) b->quiet = 0, b->dist = 0, b->rolled = 0;
    }
    if (touched) b->quiet = 0, b->dist = 0;
    /* holes and cups */
    for (int h = 0; h < 4 && !b->nocap; ++h) {
        float dx = b->x - HOLE_X[h], dy = b->y - HOLE_Y[h], sp = b->vx * b->vx + b->vy * b->vy;
        if (dx * dx + dy * dy < (h >= H_CUP3 ? 20.f : 16.f) && sp < (h >= H_CUP3 ? 700.f * 700.f : 600.f * 600.f)) {
            hole_scored(b, h);
            return 0;
        }
    }
    if (g.board == CANADA) {
        float dx = b->x - CX, dy = b->y - LOONIE_Y;
        int in = dx * dx + dy * dy < 11 * 11;
        if (in && !(b->inside >> TRIGS & 1) && !g.tilted) loonie_hit(b);
        b->inside = in ? b->inside | 1u << TRIGS : b->inside & ~(1u << TRIGS);
    }
    if (g.board == CANADA && !b->nocap) {
        float dx = (b->x - FALLS_X) / 16, dy = (b->y - FALLS_Y) / 8;
        if (dx * dx + dy * dy < 1) { falls_scored(b); return 0; }
    }
    if (g.board == CYBER) {
        if (!b->nocap && b->y > 142 && b->y < SLOT_Y && fabsf_(b->x - SLOT_X) < 9) { slot_scored(b); return 0; }
        /* up through the ramp's mouth */
        if (b->y < 193 && b->y > 184 && b->x > 197 && b->x < 211 && b->vy < -120 && fabsf_(b->vx) < -b->vy) { b->ramp = 1; return 1; }
    }
    /* the gate, when open */
    int through = g.board == CYBER ? b->y < 66 && b->y > 28 && b->x > 112 && b->x < 144 : g.board == CANADA ? b->y < 64 && b->y > 30 && b->x > 161 && b->x < 197 : g.board == HEAVEN ? b->y < 68 && b->y > 30 && b->x > 167 && b->x < 191 : b->y < 54 && b->x > 170 && b->x < 188;
    if (g.gate_open && through && !g.entering && !g.tilted) {
        enter_gate(b);
        return 0;
    }
    /* triggers */
    for (int t = 0; t < TRIGS; ++t) {
        int in = b->x >= TRIG[t][0] && b->x <= TRIG[t][2] && b->y >= TRIG[t][1] && b->y <= TRIG[t][3];
        if (in && !(b->inside >> t & 1)) trigger(t, b);
        b->inside = in ? b->inside | 1u << t : b->inside & ~(1u << t);
    }
    /* outlane kickbacks */
    if (b->y > 302 && b->vy > 0) {
        int side = b->x < 96 ? 0 : b->x > 263 && b->x < 278 ? 1 : -1;
        if (side >= 0 && g.kick[side] && !g.tilted) {
            g.kick[side] = 0;
            b->vy = -820, b->vx = side ? -20 : 20;
            sfx(SND_KICKBACK, 256, b->x);
            callout("KICK", 11, "BACK!", 11, 60);
            shake(6);
        }
    }
    if (b->y > DRAIN_Y) { ball_lost(b); return 0; }
    return 1;
}
static void balls_touch(void) {
    for (int i = 0; i < MAXB; ++i)
        for (int j = i + 1; j < MAXB; ++j) {
            ball_t *b = &g.b[i], *o = &g.b[j];
            if (!b->on || b->held || b->hidden || !o->on || o->held || o->hidden || b->ramp != o->ramp) continue;
            float dx = b->x - o->x, dy = b->y - o->y, d2 = dx * dx + dy * dy;
            if (d2 >= 4 * BR * BR || d2 < 1e-6f) continue;
            float d = fsqrt(d2), nx = dx / d, ny = dy / d, ov = 2 * BR - d;
            b->x += nx * ov / 2, b->y += ny * ov / 2, o->x -= nx * ov / 2, o->y -= ny * ov / 2;
            float vn = (b->vx - o->vx) * nx + (b->vy - o->vy) * ny;
            if (vn < 0) {
                b->vx -= vn * nx * 0.95f, b->vy -= vn * ny * 0.95f, o->vx += vn * nx * 0.95f, o->vy += vn * ny * 0.95f;
                if (-vn > 60 && !g.coll_cool) g.coll_cool = 4, sfx(SND_BALLCOLLISION3, clampi((int)-vn / 4, 30, 180), b->x);
            }
        }
}
/* once a frame, after the substeps */
static void ball_frame(ball_t *b, float ox, float oy) {
    if (b->held) {
        if (--b->held == 0) {
            if (b->hidden && g.multiball && b->where == H_DOME) {
                /* multiball: the locked balls come out of the dome together */
                b->hidden = 0;
                new_ball(DOME_X - 12, DOME_Y + DOME_R + BR + 2, -170, 140);
                new_ball(DOME_X + 12, DOME_Y + DOME_R + BR + 2, 170, 140);
                b->x = DOME_X, b->y = DOME_Y + DOME_R + BR + 2, b->vx = 0, b->vy = 180;
                b->quiet = 0;
            } else eject(b);
        }
        b->tn = 0;
        return;
    }
    if (b->nocap) --b->nocap;
    if (b->x < 78 || b->x > 297 || b->y < -4) { /* squeezed out through a wall (very rare): launch it again */
        b->x = LANE_X, b->y = CAP_Y - BR, b->vx = b->vy = 0, b->launched = b->tn = b->ramp = 0;
        g.autoplunge = 50;
        return;
    }
    float mx = b->x - ox, my = b->y - oy;
    /* come to rest on something other than the flippers or the plunger: knock it loose */
    b->still = b->y < 262 && b->x < PL0 - 1 && mx * mx + my * my < 0.01f ? b->still + 1 : 0;
    if (b->still > 90) b->still = 0, b->vx = frnd(-140, 140), b->vy = -frnd(60, 160);
    /* rolling a long way with nothing hit */
    b->dist += fsqrt(mx * mx + my * my), b->quiet += 1.f / 60;
    if (!b->rolled && b->launched && b->quiet > 0.6f && b->dist > 90) {
        b->rolled = 1;
        sfx(SND_BALLROLL3, 170, b->x);
    }
    /* left the plunger lane */
    if (!b->launched && b->y < 66 && b->x > 250) {
        b->launched = 1;
        if (!g.save_t) g.save_t = 10 * 60;
    }
    if (b->launched && b->x > 280 && b->y > 75 && b->vy > 0) b->launched = 0; /* fell back into the lane */
    /* the trail, while the gate is open */
    for (int i = TRAIL - 1; i > 0; --i) b->tx[i] = b->tx[i - 1], b->ty[i] = b->ty[i - 1];
    b->tx[0] = b->x, b->ty[0] = b->y;
    if (b->tn < TRAIL) ++b->tn;
}

static void ball_lost(ball_t *b) {
    b->on = 0;
    if (g.state != ST_PLAY) return;
    int left = balls_on();
    if (g.save_t > 0 && !g.tilted) {
        sfx(SND_BALLSAVE, 256, 179);
        callout("BALL", 12, "SAVED", 12, 90);
        if (!left || g.multiball) serve(1);
        return;
    }
    if (left) {
        if (left == 1 && g.multiball) {
            int held = 0;
            for (int i = 0; i < MAXB; ++i) held |= g.b[i].on && g.b[i].hidden && g.b[i].where == H_DOME;
            if (!held && !g.barrel_t && !g.hack_t) end_multiball(), g.f[0].glow = g.f[1].glow = 0;
        }
        return;
    }
    /* the last ball is gone */
    end_multiball();
    sfx_drain();
    g.laugh_t = g.board >= CANADA ? 150 : 100;
    if (g.board == INFERNO) sfx(SND_LAUGH1, 256, 179); /* the angel only looks sad, the moose says Sorry, the robot girl loses her connection */
    g.ending = 1, g.end_t = 0, g.bonus_shown = 0;
    g.bonus_total = g.tilted ? 0 : (int)g.bonus * g.bonus_x * POINTS;
    shake(8);
}

/* ---------------------------------------------------------------- input */
static int key_code(const char *m, int *down) {
    if (m[0] != 'k' || m[1] != ' ' || (m[2] != 'd' && m[2] != 'u') || m[3] != ' ') return -1;
    *down = m[2] == 'd';
    int v = 0;
    for (const char *p = m + 4; *p >= '0' && *p <= '9'; ++p) v = v * 10 + (*p - '0');
    return v;
}
static void nudge(void) {
    if (g.tilted || g.ending) return;
    int now = g.frame, n = 0;
    for (int i = 7; i > 0; --i) g.nudge_t[i] = g.nudge_t[i - 1];
    g.nudge_t[0] = now;
    for (int i = 0; i < 8; ++i) n += g.nudge_t[i] && now - g.nudge_t[i] <= 600;
    g.nudges = n;
    shake(8);
    for (int i = 0; i < MAXB; ++i) {
        ball_t *b = &g.b[i];
        if (!b->on || b->held) continue;
        b->vx += frnd(-90, 90), b->vy -= frnd(60, 130);
    }
    if (n == 3) sfx(SND_TILTWARNING, 256, 179), callout("DANGER", 9, "", 0, 70);
    if (n > 3) {
        g.tilted = 1;
        sfx(SND_TILT, 256, 179);
        if (g.board == CANADA) callout("PENALTY!", 9, "", 0, 240), g.penalty_t = 240;
        else if (g.board == CYBER) callout("TILT!", 8, "", 0, 240), g.penalty_t = 240, g.crash_t = 60;
        else callout("TILT!", 8, "", 0, 240);
        g.save_t = 0;
        for (int k = 0; k < 2; ++k) g.f[k].held = 0;
    }
}
static void set_volume(int v) {
    v = clampi(v, 0, 100);
    if (v == g.volume && g.vol_req < 0) return;
    g.volume = v, g.vol_req = v;
}
static void set_paused(int p) {
    g.paused = p;
    g.f[0].held = g.f[1].held = 0, g.plunging = 0, g.pull = 0, g.wheel_acc = 0;
    g.flash_t = g.shake_t = 0;
    sfx(SND_ROLLOVER, 160, 187);
}
/* two boards show at a time; choosing past either one slides the next in, round and round */
#define SLIDE 16
static void select_board(int d) {
    int right = g.sel != g.view;
    g.sel = (g.sel + d + BOARDS) % BOARDS;
    if (right == (d > 0)) g.view = (g.view + d + BOARDS) % BOARDS, g.slide = SLIDE, g.slide_dir = d;
    sfx(SND_ROLLOVER, 200, g.sel == g.view ? 112 : 263);
}
void game_input(const char *m) {
    int down, k = key_code(m, &down);
    if (m[0] == 'v' && m[1] == ' ') { /* the Q2's volume, and the output's soft gain */
        int v = 0;
        const char *p = m + 2;
        while (*p >= '0' && *p <= '9') v = v * 10 + (*p++ - '0');
        g.volume = clampi(v, 0, 100);
        while (*p == ' ') ++p;
        if (*p) game_set_gain(p);
        return;
    }
    if (m[0] == 'w' && m[1] == ' ') {
        int v = 0, neg = m[2] == '-';
        for (const char *p = m + 2 + neg; *p >= '0' && *p <= '9'; ++p) v = v * 10 + (*p - '0');
        if (neg) v = -v;
        if (g.state == ST_INITIALS) {
            g.wheel_acc += v;
            while (g.wheel_acc >= 40) g.wheel_acc -= 40, g.initials[g.initials_pos] = g.initials[g.initials_pos] <= 'A' ? 'Z' : g.initials[g.initials_pos] - 1;
            while (g.wheel_acc <= -40) g.wheel_acc += 40, g.initials[g.initials_pos] = g.initials[g.initials_pos] >= 'Z' ? 'A' : g.initials[g.initials_pos] + 1;
            return;
        }
        if (g.state != ST_PLAY || !g.paused) return; /* the wheel sets the volume only on the pause screen */
        g.wheel_acc += v;
        while (g.wheel_acc >= 20) g.wheel_acc -= 20, set_volume(g.volume + 2);
        while (g.wheel_acc <= -20) g.wheel_acc += 20, set_volume(g.volume - 2);
        return;
    }
    if (k < 0) return;
    /* Return held about a second leaves the game, on any screen. The Q2 repeats a held key's
     * press every quarter second or so, so only a press after a release starts the count. */
    if (k == KEY_RETURN) {
        /* a quick tap (released before the hold quits) pauses or resumes */
        if (!down && g.ret_down && g.ret_t < 40 && g.state == ST_PLAY && !g.ending && !g.entering) set_paused(!g.paused);
        if (!down && g.ret_down && g.ret_t < 40 && g.state == ST_SELECT) to_title();
        if (!down || !g.ret_down) g.ret_t = 0;
        g.ret_down = down;
        return;
    }
    if (k == KEY_CENTRE) g.centre_down = down;
    /* the Q2 repeats a held key's press every quarter second or so: one press is one press */
    {
        static unsigned char held[256];
        int was = held[k & 255];
        held[k & 255] = (unsigned char)down;
        if (down && was) return;
    }
    switch (g.state) {
    case ST_TITLE:
        if (down && g.t > 20 && (k == KEY_PLAY || k == KEY_CENTRE)) g.state = ST_SELECT, g.t = 0, sfx(SND_ROLLOVER, 200, 187);
        break;
    case ST_SELECT:
        if (!down) break;
        if (k == KEY_PREV || k == KEY_NEXT) select_board(k == KEY_NEXT ? 1 : -1);
        else if (g.t > 10 && (k == KEY_PLAY || k == KEY_CENTRE)) start_game(g.sel);
        break;
    case ST_PLAY:
        if (g.paused) {
            if (down && (k == KEY_PLAY || k == KEY_CENTRE)) set_paused(0);
            break;
        }
        if (k == KEY_PREV || k == KEY_NEXT) {
            int s = k == KEY_NEXT;
            if (down && !g.f[s].held && !g.tilted) {
                sfx_flipper(s ? 220 : 138);
                g.pulse = 1;
            }
            g.f[s].held = down && !g.tilted;
        }
        if (k == KEY_PLAY) {
            if (down) g.plunging = 1;
            else if (g.plunging) {
                g.plunging = 0;
                /* fire: a ball resting on the cap goes up the lane */
                for (int i = 0; i < MAXB; ++i) {
                    ball_t *b = &g.b[i];
                    if (b->on && !b->held && b->x > PL0 - 1 && b->y > CAP_Y + g.cap - BR - 3)
                        b->vy = -(520 + 640 * g.pull), b->y = CAP_Y - BR - 0.5f;
                }
                if (g.pull > 0.05f) sfx_plunger();
                g.pull = 0;
            }
        }
        if (k == KEY_CENTRE && down) nudge();
        break;
    case ST_OVER:
        if (down && g.t > 90 && (k == KEY_PLAY || k == KEY_CENTRE)) g.t = 100000;
        break;
    case ST_THANKS:
        if (down && g.t > 150 && (k == KEY_PLAY || k == KEY_CENTRE)) g.t = 100000;
        break;
    case ST_INITIALS:
        if (!down) break;
        if (k == KEY_NEXT) g.initials[g.initials_pos] = g.initials[g.initials_pos] >= 'Z' ? 'A' : g.initials[g.initials_pos] + 1;
        if (k == KEY_PREV) g.initials[g.initials_pos] = g.initials[g.initials_pos] <= 'A' ? 'Z' : g.initials[g.initials_pos] - 1;
        if (k == KEY_CENTRE || k == KEY_PLAY) {
            sfx(SND_ROLLOVER, 200, 187);
            if (++g.initials_pos >= 3) store_initials(), to_title();
        }
        break;
    }
}
int game_volume_request(void) { int v = g.vol_req; g.vol_req = -1; return v; }

/* ---------------------------------------------------------------- the frame */
void game_init(const game_save_t *loaded, unsigned seed) {
    mset(&g, 0, sizeof g);
    rng = seed ? seed : 1;
    build_table(0);
    for (int s = 0; s < 2; ++s) {
        g.f[s].px = s ? 220.f : 138.f, g.f[s].py = 298.f, g.f[s].s = s ? -1 : 1, g.f[s].ang = FLIP_A_DN;
    }
    if (loaded && loaded->magic == SAVE_MAGIC && loaded->check == save_check(loaded)) save = *loaded;
    else default_scores();
    g.volume = 50, g.vol_req = -1;
    to_title();
}
static void step_flippers(void) {
    for (int s = 0; s < 2; ++s) {
        flip_t *f = &g.f[s];
        float target = f->held && !g.tilted ? FLIP_A_UP : FLIP_A_DN;
        f->w = 0;
        if (f->ang > target) f->w = -OMEGA_UP;
        else if (f->ang < target) f->w = OMEGA_DN;
    }
}
static void move_flippers(void) {
    for (int s = 0; s < 2; ++s) {
        flip_t *f = &g.f[s];
        float target = f->held && !g.tilted ? FLIP_A_UP : FLIP_A_DN;
        f->ang += f->w * DT;
        if ((f->w < 0 && f->ang <= target) || (f->w > 0 && f->ang >= target)) f->ang = target, f->w = 0;
    }
}
static void step_play(void) {
    g.play_s += 1.f / 60;
    /* plunger */
    if (g.autoplunge > 0 && --g.autoplunge == 0) {
        for (int i = 0; i < MAXB; ++i)
            if (g.b[i].on && g.b[i].x > PL0 - 1 && g.b[i].y > 250) g.b[i].vy = -1000;
        sfx_plunger();
    }
    if (g.plunging) g.pull = clampf(g.pull + 1.f / 70, 0, 1);
    float cap_target = g.pull * 14;
    g.cap += (cap_target - g.cap) * (g.plunging ? 0.5f : 0.6f);
    if (g.board == CANADA && !g.entering) icer_move();
    /* physics: the flippers and every ball move together, substep by substep */
    {
        float ox[MAXB], oy[MAXB];
        int live[MAXB];
        for (int i = 0; i < MAXB; ++i) ox[i] = g.b[i].x, oy[i] = g.b[i].y, live[i] = g.b[i].on && !g.b[i].held;
        for (int k = 0; k < SUB; ++k) {
            step_flippers();
            move_flippers();
            if (g.board == INFERNO) {
                kick_ang += 2 * PI / (KICK_TURN * SUB);
                if (kick_ang > 2 * PI) kick_ang -= 2 * PI;
                place_kicker();
            }
            for (int i = 0; i < MAXB; ++i)
                if (live[i] && g.b[i].on && !g.b[i].held) live[i] = ball_substep(&g.b[i]);
            balls_touch();
        }
        for (int i = 0; i < MAXB; ++i) if (g.b[i].on && (live[i] || g.b[i].held)) ball_frame(&g.b[i], ox[i], oy[i]);
        if (g.state != ST_PLAY) return;
    }
    /* timers */
    if (g.save_t > 0) --g.save_t;
    if (g.cup_t > 0) --g.cup_t;
    if (g.jackpot_t > 0) --g.jackpot_t;
    if (g.combo_t > 0 && --g.combo_t == 0) g.combo = 0, g.f[0].glow = g.f[1].glow = g.multiball ? 3 : 0;
    if (g.multiball && !g.entering && !g.barrel_t && !g.hack_t && balls_on() == 1) { /* never left on with one ball */
        int locked = 0;
        for (int i = 0; i < MAXB; ++i) locked |= g.b[i].on && g.b[i].hidden && g.b[i].where == H_DOME;
        if (!locked) end_multiball(), g.f[0].glow = g.f[1].glow = 0;
    }
    if (g.multiball) g.f[0].glow = g.f[1].glow = 4;
    for (int i = 0; i < BUMPERS; ++i) { if (g.bump_cool[i]) --g.bump_cool[i]; if (g.hit_flash[i]) --g.hit_flash[i]; }
    for (int i = 0; i < 2; ++i) { if (g.sling_cool[i]) --g.sling_cool[i]; if (g.sling_flash[i]) --g.sling_flash[i]; }
    if (g.cup_flash) --g.cup_flash;
    /* the drop target pops back up once no ball is over it */
    if (g.drop_dn && --g.drop_t <= 0) {
        int clear = 1;
        for (int i = 0; i < MAXB; ++i) {
            float dx = g.b[i].x - DROP_X, dy = g.b[i].y - DROP_Y;
            if (g.b[i].on && dx * dx + dy * dy < 14 * 14) clear = 0;
        }
        if (clear) g.drop_dn = 0; else g.drop_t = 10;
    }
    if (g.board == HEAVEN) {
        /* the stained glass comes back together once all three are down and no ball is over it */
        if (g.glass[0] && g.glass[1] && g.glass[2] && --g.glass_t <= 0) {
            int clear = 1;
            for (int i = 0; i < MAXB; ++i)
                if (g.b[i].on && !g.b[i].held && g.b[i].y > 166 && g.b[i].y < 206 && g.b[i].x > 138 && g.b[i].x < 220) clear = 0;
            if (clear) g.glass[0] = g.glass[1] = g.glass[2] = 0; else g.glass_t = 10;
        }
        /* a step lights for every thirteenth of the way to the gate */
        if (!g.gate_open) {
            unsigned done = g.score + GATE_STEP > g.gate_at ? g.score + GATE_STEP - g.gate_at : 0;
            int lit = clampi((int)(done * STEPS / GATE_STEP), 0, STEPS);
            if (lit > g.stairs) sfx(SND_HEAVEN_DING, 200, 250);
            g.stairs = lit;
        }
        if (g.harp_t) --g.harp_t;
    }
    if (g.board == CANADA) {
        float bx = CX, by = 1000;
        for (int i = 0; i < MAXB; ++i) if (g.b[i].on && !g.b[i].hidden && g.b[i].y < by && g.b[i].x < PL0) by = g.b[i].y, bx = g.b[i].x;
        g.goalie += (clampf((bx - CX) * 0.12f, -7, 7) - g.goalie) * 0.12f; /* the goalie slides across with the ball */
        g.spin += g.spin_v, g.spin_v = SPIN_SLOW + (g.spin_v - SPIN_SLOW) * 0.985f;
        if (g.spin >= 12) g.spin -= 12;
        if (g.hats_t) --g.hats_t;
        if (g.tail_t) --g.tail_t;
        if (g.penalty_t) --g.penalty_t;
        if (g.barrel_t) { /* the first barrel's ball is the one held in the pool */
            int t = g.barrel_t++ - BARREL_FALL;
            if (t == BARREL_GAP || t == 2 * BARREL_GAP) {
                ball_t *b = new_ball(FALLS_X, FALLS_Y, 0, 0);
                if (b) b->where = H_FALLS, b->launched = 1, eject(b);
            }
            if (t >= 0 && t % BARREL_GAP == 0) spark_burst(FALLS_X, FALLS_Y, 14, 0xc0f0ff);
            if (t >= 2 * BARREL_GAP) g.barrel_t = 0;
        }
    }
    if (g.board == CYBER) {
        g.anim += g.clock_t ? 3 : 1;
        if (g.tail_t) --g.tail_t;
        if (g.penalty_t) --g.penalty_t;
        if (g.clock_t) --g.clock_t;
        if (g.denied_t) --g.denied_t;
        if (g.crash_t) --g.crash_t;
        ++g.over_t;
        g.over_k = clampi(g.over_k + (g.multiball && !g.entering ? 6 : -5), 0, 256);
        if (g.hack_t) { /* the first ball is the one held in the slot */
            int t = g.hack_t++ - HACK_WAIT;
            if (t == HACK_GAP || t == 2 * HACK_GAP) {
                ball_t *b = new_ball(SLOT_X, SLOT_Y, 0, 0);
                if (b) b->where = H_SLOT, b->launched = 1, eject(b);
            }
            if (t >= 0 && t % HACK_GAP == 0) spark_burst(SLOT_X, SLOT_Y, 14, 0x60ffc0);
            if (t >= 2 * HACK_GAP) g.hack_t = 0;
        }
    }
    /* esmile: 30 s into Hell, then every minute */
    if (g.board == INFERNO && !g.ending && !g.entering && ++g.esmile_t >= 30 * 60) g.esmile_t = -30 * 60, sfx(SND_ESMILE, 256, 179);
    if (g.dome_cool) --g.dome_cool;
    if (g.ledge_cool) --g.ledge_cool;
    if (g.kick_cool) --g.kick_cool;
    if (g.coll_cool) --g.coll_cool;
    if (g.door_cool) --g.door_cool;
    if (g.nudges && g.frame - g.nudge_t[0] > 600) g.nudges = 0;
    if (g.gate_open && !g.entering) {
        --g.gate_t;
        /* the music speeds up through the countdown */
        music_rate = 65536 + (30 * 60 - g.gate_t) * 16384 / (30 * 60);
        if (g.gate_t <= 0) close_gate(), music_rate = 65536;
    }
    if (g.entering && ++g.entering > (g.board == CANADA ? 240 : g.board == CYBER ? 150 : 70)) {
        if (g.board + 1 < BOARDS) start_board(g.board + 1), flash(20, 255);
        else end_game(1);
        return;
    }
    if (g.laugh_t) --g.laugh_t;
    /* the end of a ball: the demon laughs or the angel is sad, then the bonus counts up */
    if (g.ending) {
        ++g.end_t;
        if (g.end_t == 90 && g.bonus_total) callout("BONUS", 4, "", 0, 200);
        if (g.end_t > 90 && g.bonus_shown < g.bonus_total) {
            int step = g.bonus_total / 40 > 100 ? g.bonus_total / 40 : 100;
            int add = g.bonus_total - g.bonus_shown < step ? g.bonus_total - g.bonus_shown : step;
            g.bonus_shown += add;
            unsigned keep = g.cup_t; g.cup_t = 0;
            g.score += (unsigned)add;
#ifdef HOST
            { extern void host_award(unsigned); host_award(7); }
            { extern void host_bonus(unsigned); host_bonus((unsigned)add); }
#endif
            g.cup_t = (int)keep;
            if (!g.gate_open && g.score >= g.gate_at) open_gate();
            if (g.end_t % 3 == 0) sfx(SND_BONUSTICK, 180, 40);
            char t[16]; fmt_num(t, (unsigned)g.bonus_shown);
            cpy(g.callout[1], t), g.callout_style[1] = 0, g.callout_t = 60;
        } else if (g.end_t > 90 && g.end_t > 90 + 40 + (g.bonus_total ? 60 : 0) + 30) {
            if (g.extra_balls > 0) {
                --g.extra_balls;
                callout("SHOOT", 11, "AGAIN", 11, 90);
                next_ball();
            } else if (g.balls_left > 0) {
                --g.balls_left, ++g.ball_no;
                next_ball();
            } else end_game(0);
        }
    }
}
static void step_effects(void) {
    if (g.slide) --g.slide;
    if (g.pulse > 0) g.pulse -= 1.f / 30;
    if (g.shake_t) --g.shake_t;
    if (g.flash_t) --g.flash_t;
    if (g.callout_t) --g.callout_t;
    for (int i = 0; i < POPUPS; ++i) if (pops[i].t) --pops[i].t;
    for (int i = 0; i < SPARKS; ++i)
        if (sparks[i].t) {
            --sparks[i].t;
            sparks[i].x += sparks[i].vx / 60, sparks[i].y += sparks[i].vy / 60, sparks[i].vy += 200.f / 60;
        }
}
int game_step(void) {
    ++g.frame;
    if (g.ret_down && ++g.ret_t >= 60) { music_on = 0; return 1; }
    if (g.intro_t) --g.intro_t;
    music_vol = g.intro_t < MUSIC_IN ? MUSIC_VOL * (MUSIC_IN - g.intro_t) / MUSIC_IN : 0;
    if (g.duck_t) --g.duck_t, music_vol = music_vol * (100 - 75 * clampi(g.duck_t, 0, 20) / 20) / 100; /* O Canada over it */
    if (g.state == ST_PLAY && !g.ending && !g.entering) music_on = !g.paused && g.intro_t < MUSIC_IN;
    ++g.t;
    switch (g.state) {
    case ST_PLAY: if (!g.paused) step_play(); break;
    case ST_OVER:
        if (g.t > 300) { if (qualifies(g.final_score)) to_initials(); else to_title(); }
        break;
    case ST_THANKS:
        if (g.t > 900) { if (qualifies(g.final_score)) to_initials(); else to_title(); }
        break;
    case ST_INITIALS:
        if (g.t > 60 * 60) store_initials(), to_title();
        break;
    }
    step_effects();
    return 0;
}

/* ---------------------------------------------------------------- drawing */
static unsigned fb[GW * GH], out[GW * GH];
static void blit_full(int off) { wcopy(fb, A + off, GW * GH); }
static void blit_pic(int i) { /* an opaque patch */
    const pic_t *p = &PICS[i];
    for (int y = 0; y < p->h; ++y) wcopy(fb + (p->y + y) * GW + p->x, A + p->off + y * p->w, p->w);
}
static void blit_mix(int i, int a) { /* a patch mixed over what is there, a/256 of it */
    if (a <= 0) return;
    if (a >= 256) { blit_pic(i); return; }
    const pic_t *p = &PICS[i];
    for (int y = 0; y < p->h; ++y) {
        unsigned *d = fb + (p->y + y) * GW + p->x;
        const unsigned *s = A + p->off + y * p->w;
        for (int x = 0; x < p->w; ++x) {
            unsigned u = d[x], v = s[x];
            unsigned rb = (u & 0xff00ff) + ((((v & 0xff00ff) - (u & 0xff00ff)) * (unsigned)a >> 8) & 0xff00ff);
            unsigned gg = (u & 0xff00) + ((((v & 0xff00) - (u & 0xff00)) * (unsigned)a >> 8) & 0xff00);
            d[x] = (rb & 0xff00ff) | (gg & 0xff00);
        }
    }
}
/* a premultiplied sprite at (x, y) + its own offset, faded to a/256, lightened by add (0xRRGGBB, scaled by coverage) */
static int clip_x0; /* sprites stop here on the left */
static void blit_spr_at(const unsigned *src, int sx, int sy, int w, int h, int a, unsigned add) {
    int x0 = sx < clip_x0 ? clip_x0 - sx : 0, y0 = sy < 0 ? -sy : 0;
    int x1 = sx + w > GW ? GW - sx : w, y1 = sy + h > GH ? GH - sy : h;
    int ar = (int)(add >> 16 & 255), ag = (int)(add >> 8 & 255), ab = (int)(add & 255);
    for (int y = y0; y < y1; ++y) {
        unsigned *d = fb + (sy + y) * GW + sx;
        const unsigned *s = src + y * w;
        for (int x = x0; x < x1; ++x) {
            unsigned v = s[x];
            int al = (int)(v >> 24);
            if (!al) continue;
            int r = (int)(v >> 16 & 255), gg = (int)(v >> 8 & 255), b = (int)(v & 255);
            if (add) r += ar * al >> 8, gg += ag * al >> 8, b += ab * al >> 8;
            if (a < 256) r = r * a >> 8, gg = gg * a >> 8, b = b * a >> 8, al = al * a >> 8;
            unsigned u = d[x];
            int inv = 255 - al;
            int dr = (int)(u >> 16 & 255) * inv / 255 + r, dg = (int)(u >> 8 & 255) * inv / 255 + gg, db = (int)(u & 255) * inv / 255 + b;
            d[x] = (unsigned)(clampi(dr, 0, 255) << 16 | clampi(dg, 0, 255) << 8 | clampi(db, 0, 255));
        }
    }
}
static void blit_spr(int i, int dx, int dy, int a, unsigned add) {
    const pic_t *p = &PICS[i];
    blit_spr_at(A + p->off, p->x + dx, p->y + dy, p->w, p->h, a, add);
}
/* a patch of only the pixels that change (0: leave what is there) */
static void blit_key(int i) {
    const pic_t *p = &PICS[i];
    for (int y = 0; y < p->h; ++y) {
        unsigned *d = fb + (p->y + y) * GW + p->x;
        const unsigned *s = A + p->off + y * p->w;
        for (int x = 0; x < p->w; ++x) if (s[x]) d[x] = s[x] & 0xffffff;
    }
}
static int text_w(int st, const char *s) {
    int w = 0;
    for (; *s; ++s) w += *s >= 32 && *s < 127 ? GLYPHS[st][*s - 32].adv : 0;
    return w ? w - STYLE_S[st][0] : 0;
}
/* text in style st with its top at y; align: 0 left at x, 1 centred on x, 2 right at x */
static void text(int st, int x, int y, const char *s, int align, int a) {
    if (align) x -= align == 2 ? text_w(st, s) : text_w(st, s) / 2;
    for (; *s; ++s) {
        if (*s < 32 || *s > 126) continue;
        const glyph_t *gl = &GLYPHS[st][*s - 32];
        if (gl->w) blit_spr_at(A + gl->off, x + gl->ox, y + gl->oy, gl->w, gl->h, a, 0);
        x += gl->adv;
    }
}
static void add_px(int x, int y, int r, int gg, int b) {
    if (x < 0 || y < 0 || x >= GW || y >= GH) return;
    unsigned u = fb[y * GW + x];
    fb[y * GW + x] = (unsigned)(clampi((int)(u >> 16 & 255) + r, 0, 255) << 16 | clampi((int)(u >> 8 & 255) + gg, 0, 255) << 8 |
                                clampi((int)(u & 255) + b, 0, 255));
}
/* an additive soft disc */
static void glow(float cx, float cy, float rad, int col, int k) {
    int x0 = (int)(cx - rad), x1 = (int)(cx + rad) + 1, y0 = (int)(cy - rad), y1 = (int)(cy + rad) + 1;
    int r = col >> 16 & 255, gg = col >> 8 & 255, b = col & 255;
    for (int y = y0; y <= y1; ++y)
        for (int x = x0; x <= x1; ++x) {
            float dx = x + 0.5f - cx, dy = y + 0.5f - cy, f = 1 - (dx * dx + dy * dy) / (rad * rad);
            if (f <= 0) continue;
            int m = (int)(f * f * k);
            add_px(x, y, r * m >> 8, gg * m >> 8, b * m >> 8);
        }
}
static void fill(int x0, int y0, int x1, int y1, int r, int gg, int b, int a) {
    x0 = clampi(x0, 0, GW), x1 = clampi(x1, 0, GW), y0 = clampi(y0, 0, GH), y1 = clampi(y1, 0, GH);
    for (int y = y0; y < y1; ++y)
        for (int x = x0; x < x1; ++x) {
            unsigned u = fb[y * GW + x];
            int ur = (int)(u >> 16 & 255), ug = (int)(u >> 8 & 255), ub = (int)(u & 255);
            fb[y * GW + x] = (unsigned)((ur + ((r - ur) * a >> 8)) << 16 | (ug + ((gg - ug) * a >> 8)) << 8 | (ub + ((b - ub) * a >> 8)));
        }
}

static void draw_ball(const ball_t *b) {
    if (g.gate_open && b->tn > 1) { /* the fading neon trail */
        for (int i = b->tn - 1; i > 0; --i) {
            float f = 1 - (float)i / TRAIL;
            for (int k = 0; k < 3; ++k) {
                float x = b->tx[i] + (b->tx[i - 1] - b->tx[i]) * k / 3, y = b->ty[i] + (b->ty[i - 1] - b->ty[i]) * k / 3;
                glow(x, y, 1.5f + 3.5f * f, g.board == CYBER ? 0x20c0ff : g.board == CANADA ? 0x30ffa0 : 0xff40c0 + ((int)(120 * f) << 8), (int)(200 * f));
            }
        }
    }
    if (g.board == CYBER && g.over_k > 40) blit_spr(S_YBALL, (int)(b->x + 0.5f), (int)(b->y + 0.5f), 256, 0); /* a dark halo keeps it easy to follow */
    else blit_spr(S_BALL, (int)(b->x + 0.5f), (int)(b->y + 0.5f), 256, 0);
}
static const unsigned GLOW_COL[5] = { 0, 0x401000, 0x802000, 0xc05010, 0xffd0a0 };
#define LP(n) (open ? P_OPEN_##n : P_CLOSED_##n)
static void draw_table(void) {
    int open = g.gate_open;
    blit_full(open ? IMG_TABLE_OPEN : IMG_TABLE_CLOSED);
    int blink = (g.frame / 15) & 1;
    if (g.cup_t > 0 && g.cup_which == H_CUP3) blit_pic(LP(CUP3));
    if (g.cup_t > 0 && g.cup_which == H_CUP5) blit_pic(LP(CUP5));
    static const int locks[3] = { P_CLOSED_LOCK0, P_CLOSED_LOCK1, P_CLOSED_LOCK2 };
    if (!open) for (int k = 0; k < 3; ++k) if (g.dome_hits > k || (g.jaw && blink)) blit_pic(locks[k]);
    if (g.lane[0]) blit_pic(LP(LANE0));
    if (g.lane[1]) blit_pic(LP(LANE1));
    if (g.star_hits || g.hit_flash[B_STAR]) blit_pic(LP(STAR0));
    if (g.kick[0]) blit_pic(LP(KICK0));
    if (g.kick[1]) blit_pic(LP(KICK1));
    const int hl[3] = { LP(HLOCK0), LP(HLOCK1), LP(HLOCK2) }, ht[3] = { LP(HTILT0), LP(HTILT1), LP(HTILT2) };
    const int orb[3] = { LP(ORB0), LP(ORB1), LP(ORB2) };
    for (int k = 0; k < 3; ++k) if (g.locks > k || (g.multiball && blink)) blit_pic(hl[k]);
    for (int k = 0; k < 3; ++k) if (g.nudges > k) blit_pic(ht[k]);
    for (int k = 0; k < 3; ++k) if (g.balls_left + g.extra_balls > k) blit_pic(orb[k]);
    /* the dome skull's eyes glow with a slow pulse (about 2 s) */
    {
        float ph = fsin(g.frame * (2 * PI / 120));
        int a = (int)(150 + 100 * ph);
        if (!open && g.jaw) blit_pic(P_JAW), blit_mix(P_CLOSED_EYE, a);
        else blit_mix(open ? P_OPEN_EYE : P_CLOSED_EYE, a);
    }
    if (open && (g.frame % 48) >= 27) blit_pic(P_TAGOFF); /* GATE OPEN flashes, 450 ms on, 350 off */
    if (g.laugh_t > 0 && ((g.laugh_t / 8) & 1 || g.laugh_t > 60)) blit_pic(P_LAUGH);
    if (g.pulse > 0) blit_mix(P_PULSE, (int)(g.pulse * 256));
    /* the turning bone kicker */
    blit_spr(S_KICK00 + ((int)(kick_ang * KICK_FRAMES / (2 * PI) + 0.5f) % KICK_FRAMES), 0, 0, 256, 0);
    /* bumpers flash when hit */
    static const float BX[BUMPERS] = { 113, 117, 243, 179 }, BY[BUMPERS] = { 47, 117, 98, 208 }, BRR[BUMPERS] = { 20, 14, 16, 11 };
    for (int k = 0; k < BUMPERS; ++k) if (g.hit_flash[k]) glow(BX[k], BY[k], BRR[k], k == 1 ? 0x60d0ff : 0xff6030, g.hit_flash[k] * 18);
    /* the red line bumpers light up when hit */
    for (int k = 0; k < 2; ++k)
        if (g.sling_flash[k])
            for (int j = 0; j <= 4; ++j) {
                float x = k ? 227 + 7 * j / 4.f : 131 - 7 * j / 4.f, y = 232 + 12 * j / 4.f;
                glow(x, y, 6, 0xff7030, g.sling_flash[k] * 20);
            }
    blit_spr(g.drop_dn ? S_DROP_DN : S_DROP_UP, (int)DROP_X, (int)DROP_Y, 256, 0);
    if (g.extra_lit) glow(256, 220, 9, 0x40ff80, blink ? 200 : 90);
    if (g.jaw && !open && !g.multiball) glow(DOME_X, DOME_Y + 14, 12, 0xff5010, blink ? 160 : 60);
    if (g.multiball && !open) glow(DOME_X, DOME_Y, 30, 0xffc030, blink ? 110 : 40);
    if (g.save_t > 0 && g.state == ST_PLAY && !g.ending) glow(179, 314, 8, 0x40c0ff, (g.save_t < 180 ? blink : 1) ? 160 : 40);
    /* a cup's label flashes red over it when the ball lands there */
    if (g.cup_flash && (g.cup_flash > 40 || (g.cup_flash / 6) & 1) && (g.cup_flash / 9) % 4 != 3)
        text(18, g.cup_which == H_CUP3 ? 147 : 211, 40, g.cup_which == H_CUP3 ? "3X" : "5X", 1, 256);
}
#define HP(n) (open ? P_HOPEN_##n : P_HCLOSED_##n)
static void draw_heaven(void) {
    int open = g.gate_open, blink = (g.frame / 15) & 1;
    blit_full(open ? IMG_HEAVEN_OPEN : IMG_HEAVEN_CLOSED);
    if (!open && g.stairs > 0) blit_key(P_STAIR01 + g.stairs - 1);
    if (open) { /* light runs up the steps to the gate */
        for (int k = 0; k < 3; ++k) {
            float x, y;
            stair_at((float)((g.frame + k * 30) % 90) / 90.f, 0, &x, &y);
            glow(x, y, 13, 0xffe080, 110);
        }
    }
    /* the seraph turns, its wings beat, and its eye follows the nearest ball */
    int w = g.frame / 7 % WHEEL_FRAMES;
    if (w) blit_key((open ? P_OWHEEL01 : P_WHEEL01) + w - 1);
    {
        float bx = 179, by = 300, best = 1e9f;
        for (int i = 0; i < MAXB; ++i) {
            const ball_t *b = &g.b[i];
            float dx = b->x - DOME_X, dy = b->y - DOME_Y, d = dx * dx + dy * dy;
            if (b->on && !b->hidden && d < best) best = d, bx = b->x, by = b->y;
        }
        float dx = bx - DOME_X, dy = by - DOME_Y, d = fsqrt(dx * dx + dy * dy) + 0.01f;
        blit_spr(S_IRIS, (int)(DOME_X + 2.6f * dx / d + 0.5f), (int)(DOME_Y + 2.6f * dy / d + 0.5f), 256, 0);
    }
    const int lk[3] = { HP(LOCK0), HP(LOCK1), HP(LOCK2) }, hl[3] = { HP(HLOCK0), HP(HLOCK1), HP(HLOCK2) };
    const int ht[3] = { HP(HTILT0), HP(HTILT1), HP(HTILT2) }, orb[3] = { HP(ORB0), HP(ORB1), HP(ORB2) };
    const int dn[3] = { HP(DOWN0), HP(DOWN1), HP(DOWN2) };
    for (int k = 0; k < 3; ++k) {
        if (g.dome_hits > k || (g.jaw && blink)) blit_key(lk[k]);
        if (g.glass[k]) blit_key(dn[k]);
        if (g.locks > k || (g.multiball && blink)) blit_key(hl[k]);
        if (g.nudges > k) blit_key(ht[k]);
        if (g.balls_left + g.extra_balls > k) blit_key(orb[k]);
    }
    if (g.kick[0]) blit_key(HP(KICK0));
    if (g.kick[1]) blit_key(HP(KICK1));
    if (g.harp_t) blit_key(g.harp_t / 3 & 1 ? P_HARP0 : P_HARP1);
    if (open && (g.frame % 48) >= 27) blit_key(P_HTAGOFF);
    if (g.laugh_t > 0) blit_key(P_HSAD);
    static const float BX[BUMPERS] = { 116, 139, 105, 179 }, BY[BUMPERS] = { 48, 87, 88, SUN_Y }, BRR[BUMPERS] = { 21, 19, 19, 13 };
    static const int COL[BUMPERS] = { 0x60b0ff, 0xff80b0, 0xffc040, 0xffc040 };
    for (int k = 0; k < BUMPERS; ++k) if (g.hit_flash[k]) glow(BX[k], BY[k], BRR[k], COL[k], g.hit_flash[k] * 18);
    for (int k = 0; k < 2; ++k)
        if (g.sling_flash[k])
            for (int j = 0; j <= 4; ++j) glow(k ? 245 - 18 * j / 4.f : 113 + 18 * j / 4.f, 243 + 29 * j / 4.f, 7, 0xffd070, g.sling_flash[k] * 18);
    if (g.extra_lit) glow(254, 222, 10, 0x40ff80, blink ? 200 : 90);
    if (g.jaw && !g.multiball) glow(DOME_X, DOME_Y, 26, 0xffd060, blink ? 150 : 50);
    if (g.multiball) glow(DOME_X, DOME_Y, 32, 0xffe080, blink ? 130 : 50);
    if (g.save_t > 0 && !g.ending) glow(179, 314, 8, 0x40c0ff, (g.save_t < 180 ? blink : 1) ? 160 : 40);
}
#define CP(n) (open ? P_COPEN_##n : P_CCLOSED_##n)
static void draw_canada(void) {
    int open = g.gate_open, blink = (g.frame / 15) & 1, falls = spelled() || g.multiball;
    blit_full(open ? IMG_CANADA_OPEN : IMG_CANADA_CLOSED);
    /* the falls run, the northern lights drift; the goal light turns while the net is open */
    int w = g.frame / 4 % WATER_FRAMES, l = g.frame / 12 % WATER_FRAMES;
    if (w) blit_key(P_WATER01 + 3 * (w - 1));
    if (l && !open) blit_key(P_LIGHTS01 + 3 * (l - 1)), blit_key(P_LIGHTL01 + 3 * (l - 1));
    if (open) { int k = g.frame / 3 % BEAM_FRAMES; if (k) blit_key(P_BEAM01 + k - 1); }
    static const int AR[3] = { P_ARROW0, P_ARROW1, P_ARROW2 };
    if (falls && !(g.multiball && g.jackpot_t)) blit_key(AR[g.frame / 9 % 3]);
    const int pk[PUCKS] = { CP(PUCK0), CP(PUCK1), CP(PUCK2), CP(PUCK3), CP(PUCK4), CP(PUCK5) };
    const int let[PUCKS] = { CP(LET0), CP(LET1), CP(LET2), CP(LET3), CP(LET4), CP(LET5) };
    for (int k = 0; k < PUCKS; ++k) if (g.puck[k]) blit_key(pk[k]), blit_key(let[k]);
    if (falls && !g.multiball) blit_key((g.frame / 24) & 1 ? P_SHOOTOFF : P_SHOOT); /* SPELL CANADA turns into SHOOT FALLS */
    const int ht[3] = { CP(HTILT0), CP(HTILT1), CP(HTILT2) }, orb[3] = { CP(ORB0), CP(ORB1), CP(ORB2) };
    for (int k = 0; k < 3; ++k) {
        if (g.nudges > k) blit_key(ht[k]);
        if (g.balls_left + g.extra_balls > k) blit_key(orb[k]);
    }
    if (g.kick[0]) blit_key(CP(KICK0));
    if (g.kick[1]) blit_key(CP(KICK1));
    if (open && (g.frame % 48) >= 27) blit_key(P_CTAGOFF);
    if (g.tail_t) blit_key(g.tail_t > 12 || g.tail_t < 5 ? P_TAIL1 : P_TAIL2);
    if (g.barrel_t) /* three barrels come over the falls */
        for (int k = 0; k < 3; ++k) {
            int t = g.barrel_t - k * BARREL_GAP;
            if (t < 0 || t >= BARREL_FALL) continue;
            float f = (float)t / BARREL_FALL;
            blit_spr(S_BARREL0 + (t / 4 + k) % 5, 100 + 7 * k, (int)(44 + 72 * f * f), 256, 0);
        }
    static const float BX[BUMPERS] = { 233, 221, 254, 179 }, BY[BUMPERS] = { 54, 98, 88, LOONIE_Y }, BRR[BUMPERS] = { 19, 18, 17, 14 };
    blit_spr(S_LOONIE00 + (int)g.spin % 12, CX, (int)LOONIE_Y, 256, 0);
    for (int k = 0; k < BUMPERS; ++k) if (g.hit_flash[k]) glow(BX[k], BY[k], BRR[k], CANADA_COL[k], g.hit_flash[k] * 18);
    if (g.laugh_t > 0) blit_key(P_SORRY);
    /* the net: the goalie while it is shut, the puck of the night once it is in */
    if (!open) blit_spr(S_GOALIE, (int)(CX + g.goalie + 0.5f), 70, 256, 0), blit_spr(S_NETFRAME, 0, 0, 256, 0);
    if (g.entering) blit_spr(S_BALL, CX, 62, 256, 0), blit_spr(S_NETFRAME, 0, 0, 256, 0);
    if (g.icer_x > ICER_OFF + 1) {
        static const int TURN[4] = { 12, 13, 15, 14 }; /* seen part way round, from right to left */
        int k = g.icer_dir > 0 ? 0 : 6;
        if (g.icer_turn) { int q = clampi((23 - g.icer_turn) / 6, 0, 3); k = TURN[g.icer_dir > 0 ? q : 3 - q]; }
        else if (!g.entering) k += g.frame / 5 % 6;
        clip_x0 = 84;
        blit_spr(S_RESURF00 + k, (int)(g.icer_x + 0.5f), (int)ICER_Y, 256, g.icer_cool > 30 ? 0x606040 : 0);
        clip_x0 = 0;
    }
    for (int k = 0; k < 2; ++k)
        if (g.sling_flash[k])
            for (int j = 0; j <= 4; ++j) glow(k ? 242.5f - 14.5f * j / 4.f : 115.5f + 14.5f * j / 4.f, 242 + 23 * j / 4.f, 7, 0xff7050, g.sling_flash[k] * 18);
    if (g.extra_lit) glow(257, 206, 11, 0x40ff80, blink ? 200 : 90);
    if (g.save_t > 0 && !g.ending) glow(179, 314, 8, 0x40c0ff, (g.save_t < 180 ? blink : 1) ? 160 : 40);
    if (g.hats_t > 180 && (g.hats_t / 8) % 4) blit_spr(S_BANNER1, 0, 0, 256, 0); /* under the ball: it is still in play */
    if (g.penalty_t) fill(84, 0, 291, GH, 10, 10, 30, 100);
}
/* what falls over Canada's table: snow, hats, and the big words */
static void draw_canada_top(void) {
    for (int k = 0; k < 40; ++k) {
        int sp = 20 + k * 7 % 25, y = (g.frame * sp / 60 + k * 53) % GH, x = 88 + (k * 71 + (int)(6 * fsin((g.frame + k * 40) * 0.02f)) + 200) % 198;
        int a = 60 + k * 37 % 90;
        add_px(x, y, a, a, a);
        if (k % 3 == 0) add_px(x + 1, y, a / 2, a / 2, a / 2), add_px(x, y + 1, a / 2, a / 2, a / 2);
    }
    for (int k = 0; k < 18 && g.hats_t; ++k) {
        int t = 270 - g.hats_t - k * 19 % 90, y = -14 + t * (110 + k * 13 % 50) / 60;
        if (t < 0 || y > GH + 10) continue;
        float s = fsin(t * 0.08f + k);
        blit_spr(S_HAT00 + k % 6 * 3 + (s < -0.4f ? 0 : s > 0.4f ? 2 : 1), 100 + k * 67 % 172 + (int)(5 * s), y, 256, 0);
    }
    if (g.penalty_t && (g.penalty_t / 12) % 4 != 3) blit_spr(S_BANNER0, 0, 0, 256, 0);
    if (g.entering) { /* GOAL! and the red light */
        int on = (g.entering / 10) & 1;
        fill(84, 0, 291, GH, 255, 20, 30, on ? 90 : 20);
        blit_spr(S_BANNER2, 0, 0, 256, on ? 0x503010 : 0);
    }
}
/* ---- Cyberpunk */
#define YP(n) (open ? P_YOPEN_##n : P_YCLOSED_##n)
static int curve[256]; /* one turn of a sine, +-1024 */
/* a red, orange, yellow, green, cyan, blue, violet wheel: where in the wave, how bright the table is there */
static unsigned trip[256][64];
static void trip_init(void) {
    static const unsigned char HUE[8][3] = { { 255, 30, 160 }, { 255, 90, 50 }, { 255, 200, 40 }, { 90, 240, 90 }, { 20, 225, 235 }, { 60, 90, 255 }, { 175, 50, 255 }, { 255, 30, 160 } };
    for (int i = 0; i < 256; ++i) curve[i] = (int)(1024 * fsin(i * (2 * PI / 256)));
    for (int u = 0; u < 256; ++u) {
        float f = u * 7 / 256.f, band = 0.5f + 0.5f * fcos(u * (2 * PI / 64)); /* rings inside each colour */
        int k = (int)f;
        f -= k, band *= 0.7f + 0.3f * band;
        for (int l = 0; l < 64; ++l) {
            float v = l * 4.f + 2, q = clampf(v / 150, 0, 1), w = clampf((v - 95) / 110, 0, 1), m = 0.20f + 0.42f * band + 0.62f * q * fsqrt(q);
            w *= 0.8f + 0.2f * w; /* the lit parts of the table stay bright and easy to read */
            unsigned c = 0;
            for (int i = 0; i < 3; ++i) c = c << 8 | (unsigned)clampi((int)((HUE[k][i] + (HUE[k + 1][i] - HUE[k][i]) * f) * m * (1 - 0.8f * w) + 140 * w), 0, 255);
            trip[u][l] = c;
        }
    }
}
/* System Overload: every pixel keeps its light and dark but takes its colour from a wave that rolls out of the
 * mainframe, bent into a slow swirl. Smooth: about a pulse a second and no strobing. The panels keep their colours. */
static void draw_overload(int k) {
    /* the wave is worked out for every other pixel both ways: it is smooth, and the Q2 has little time */
    static unsigned map[GH / 2][(GW + 1) / 2], keep[GH][(GW + 31) / 32];
    static unsigned char wave[(GW + 1) / 2];
    static int sx[(GW + 1) / 2];
    if (!curve[64]) {
        const unsigned *m = A + MAP_OVERLOAD;
        trip_init();
        for (int y = 0; y < GH; ++y)
            for (int x = 0; x < GW; ++x) {
                unsigned v = m[y * GW + x];
                if (v >= 0xff000000u) keep[y][x >> 5] |= 1u << (x & 31);
                else map[y >> 1][x >> 1] = v;
            }
    }
    int t = g.over_t * 256 / 144; /* 2.4 s a turn */
    for (int x = 0; x < (GW + 1) / 2; ++x) sx[x] = curve[(x * 512 / 182 + t) & 255] * 90 * 64 / 1000;
    for (int y = 0; y < GH; ++y) {
        if (!(y & 1)) {
            int sy = curve[(y * 256 / 157 - t) & 255] * 90 * 64 / 1000 - g.over_t * 65536 / 144;
            for (int x = 0; x < (GW + 1) / 2; ++x) {
                unsigned a = map[y >> 1][x];
                wave[x] = (unsigned char)(((int)(a & 0xffff) + (curve[((a >> 16) - (unsigned)t) & 255] * (int)(a >> 24) >> 3) + sx[x] + sy) >> 8);
            }
        }
        unsigned *d = fb + y * GW;
        for (int x = 0; x < GW; ++x) {
            if (keep[y][x >> 5] >> (x & 31) & 1) continue;
            unsigned p = d[x];
            int r = (int)(p >> 16 & 255), gg = (int)(p >> 8 & 255), b = (int)(p & 255);
            int hi = r > gg ? r : gg, l = ((hi > b ? hi : b) * 3 + r + gg + b) * 85 >> 9;
            unsigned c = trip[wave[x >> 1]][l >> 2];
            if (l > 95) { /* a little of its own colour */
                int w = (l - 95) * 115 >> 8, cr = (int)(c >> 16) + (r * w >> 8), cg = (int)(c >> 8 & 255) + (gg * w >> 8), cb = (int)(c & 255) + (b * w >> 8);
                c = (unsigned)((cr > 255 ? 255 : cr) << 16 | (cg > 255 ? 255 : cg) << 8 | (cb > 255 ? 255 : cb));
            }
            if (k < 256) {
                unsigned rb = (p & 0xff00ff) + ((((c & 0xff00ff) - (p & 0xff00ff)) * (unsigned)k >> 8) & 0xff00ff);
                unsigned g_ = (p & 0xff00) + ((((c & 0xff00) - (p & 0xff00)) * (unsigned)k >> 8) & 0xff00);
                c = (rb & 0xff00ff) | (g_ & 0xff00);
            }
            d[x] = c;
        }
    }
}
/* the picture tears: rows slip, colours split, blocks drop out */
static void draw_glitch(int amt, unsigned seed) {
    static unsigned row[GW];
    unsigned r = seed * 2654435761u | 1;
#define NEXT(n) (r ^= r << 13, r ^= r >> 17, r ^= r << 5, (int)(r % (unsigned)(n)))
    int split = 1 + 3 * amt / 256;
    for (int y = 0; y < GH;) {
        int n = 3 + NEXT(24), w = NEXT(4), dx = w == 2 ? NEXT(53) - 26 : w == 3 ? NEXT(19) - 9 : 0;
        dx = dx * amt / 256;
        for (; n-- && y < GH; ++y) {
            unsigned *d = fb + y * GW;
            wcopy(row, d, GW);
            for (int x = 0; x < GW; ++x) {
                int q = (x - dx + GW) % GW;
                unsigned c = (row[(q + GW - split) % GW] & 0xff0000) | (row[q] & 0xff00) | (row[(q + split) % GW] & 0xff);
                d[x] = y & 1 ? c : c - (c >> 2 & 0x3f3f3f);
            }
        }
    }
    static const int COL[4] = { 0x28e6ff, 0xff32be, 0x1e1ec8, 0xf0f0ff };
    for (int k = 0; k < 9 * amt / 256; ++k) {
        int x = NEXT(GW - 40), y = NEXT(GH - 12), w = 16 + NEXT(74), h = 2 + NEXT(7), c = COL[NEXT(4)];
        fill(x, y, x + w, y + h, c >> 16, c >> 8 & 255, c & 255, 60 + NEXT(100));
    }
#undef NEXT
}
/* the robot girl; when the ball drains her signal breaks up, and she is gone until the next one */
static void draw_girl(void) {
    if (!g.ending) { blit_spr(S_GIRL, 0, 0, 256, 0); return; }
    if (!g.laugh_t) return;
    static const int K[15] = { 218, 205, 180, 115, 180, 128, 77, 128, 64, 38, 90, 40, 20, 40, 10 };
    const pic_t *p = &PICS[S_GIRL];
    int a = K[clampi((150 - g.laugh_t) / 9, 0, 14)];
    unsigned r = (unsigned)(g.laugh_t / 6) * 2654435761u | 1;
    for (int y = 0; y < p->h;) {
        static const int SLIP[8] = { 0, 0, 0, -7, 6, -3, 11, 0 };
        r ^= r << 13, r ^= r >> 17, r ^= r << 5;
        int n = 3 + (int)(r % 7), dx = SLIP[r >> 8 & 7];
        if (n > p->h - y) n = p->h - y;
        blit_spr_at(A + p->off + y * p->w, p->x + dx, p->y + y, p->w, n, y & 4 ? a : a * 3 / 4, 0);
        y += n;
    }
}
/* a data pulse on a circuit: f, 0..1, is how far along it */
static void pulse(const signed char *p, int n, float f, int col) { /* p: x - 180, y - 100 */
    float l[8], sum = 0;
    for (int i = 0; i + 1 < n; ++i) {
        float dx = p[2 * i + 2] - p[2 * i], dy = p[2 * i + 3] - p[2 * i + 1];
        sum += l[i] = fsqrt(dx * dx + dy * dy);
    }
    f *= sum;
    for (int i = 0; i + 1 < n; ++i) {
        if (f <= l[i]) {
            float x = 180 + p[2 * i] + (p[2 * i + 2] - p[2 * i]) * f / l[i], y = 100 + p[2 * i + 1] + (p[2 * i + 3] - p[2 * i + 1]) * f / l[i];
            glow(x, y, 6, col, 200), glow(x, y, 2.4f, 0xffffff, 256);
            return;
        }
        f -= l[i];
    }
}
static void draw_cyber(void) {
    int open = g.gate_open, blink = (g.frame / 15) & 1;
    blit_full(open ? IMG_CYBER_OPEN : IMG_CYBER_CLOSED);
    /* everything that hums: the street, the cube, the mainframe's screen, the lane, the open portal */
    int w = g.anim / 4 % CYBER_FRAMES, w2 = g.anim / 10 % CYBER_FRAMES, ln = g.anim / 6 % 4;
    if (w) blit_key(P_STREET01 + 4 * (w - 1));
    if (w2) blit_key(P_CUBE01 + 4 * (w2 - 1)), blit_key(P_SCREEN01 + 4 * (w2 - 1));
    if (ln) blit_key(P_LANE01 + ln - 1);
    if (open && g.anim / 3 % CYBER_FRAMES) blit_key(P_PORTAL01 + 4 * (g.anim / 3 % CYBER_FRAMES - 1));
    static const signed char C0[] = { -22, -88, -22, -72, -30, -64, -30, -26, -14, -10, -14, 4 }, C1[] = { -16, -90, -16, -68, -23, -61, -23, -30, -2, -9 },
        C2[] = { -76, -18, -76, -4, -84, 4 }, C3[] = { -68, 20, -60, 28, -60, 52, -48, 64, -48, 78 }, C4[] = { -72, 26, -66, 32, -66, 66, -58, 74, -58, 84 },
        C5[] = { 26, -8, 33, -1, 33, 34, 27, 40 }, C6[] = { 92, 60, 92, 84, 84, 92 }, C7[] = { 44, 76, 54, 86, 54, 106, 62, 114 };
    static const struct { const signed char *p; int n, ph, col; } TR[8] = { { C0, 6, 10, 0x28e6ff }, { C1, 5, 55, 0x3c78ff }, { C2, 3, 30, 0x9650ff }, { C3, 5, 70, 0x28e6ff },
        { C4, 5, 20, 0x9650ff }, { C5, 4, 0, 0x3c78ff }, { C6, 3, 80, 0x28e6ff }, { C7, 4, 60, 0x9650ff } };
    for (int k = 0; k < 8; ++k) pulse(TR[k].p, TR[k].n, (float)((g.anim + TR[k].ph * 2) % 200) / 200.f, TR[k].col);
    /* the keys, their letters, the hack's progress and the slot */
    const int let[KEYS] = { YP(LET0), YP(LET1), YP(LET2), YP(LET3) };
    int n = 0, ready = spelled();
    for (int k = 0; k < KEYS; ++k) if (g.puck[k]) ++n, blit_key(P_KEY0 + k), blit_key(let[k]);
    if (ready) blit_key(P_SLOT); else if (n) blit_key(P_BARS1 + n - 1);
    if (ready && !g.multiball) blit_key((g.frame / 24) & 1 ? YP(SHOOTOFF) : YP(SHOOT)); /* SPELL HACK turns into SHOOT SLOT */
    if ((ready || g.multiball) && !(g.multiball && g.jackpot_t)) glow(SLOT_X, 140, 16, 0x40ffb0, blink ? 190 : 70);
    const int ht[3] = { YP(HTILT0), YP(HTILT1), YP(HTILT2) }, orb[3] = { YP(ORB0), YP(ORB1), YP(ORB2) };
    for (int k = 0; k < 3; ++k) {
        if (g.nudges > k) blit_key(ht[k]);
        if (g.balls_left + g.extra_balls > k) blit_key(orb[k]);
    }
    if (g.kick[0]) blit_key(YP(KICK0));
    if (g.kick[1]) blit_key(YP(KICK1));
    if (open && (g.frame % 48) >= 27) blit_key(P_YTAGOFF);
    if (g.tail_t) for (int y = 112; y <= 176; y += 8) glow(95, y, 14, y / 24 & 1 ? 0xff40c0 : 0x40e0ff, g.tail_t * 7);
    static const float BX[BUMPERS] = { 190, 241, 203, CUBE_X }, BY[BUMPERS] = { 34, 46, 70, CUBE_Y }, BRR[BUMPERS] = { 21, 23, 19, 18 };
    for (int k = 0; k < BUMPERS; ++k) if (g.hit_flash[k]) glow(BX[k], BY[k], BRR[k], CYBER_COL[k], g.hit_flash[k] * 20);
    for (int k = 0; k < 2; ++k)
        if (g.sling_flash[k])
            for (int j = 0; j <= 4; ++j) glow(k ? 245 - 18 * j / 4.f : 113 + 18 * j / 4.f, 243 + 29 * j / 4.f, 7, k ? 0xff50c0 : 0x50e0ff, g.sling_flash[k] * 18);
    if (g.extra_lit) glow(256, 205, 11, 0x40ff80, blink ? 200 : 90);
    if (g.save_t > 0 && !g.ending) glow(179, 314, 8, 0x40c0ff, (g.save_t < 180 ? blink : 1) ? 160 : 40);
    draw_girl();
    if (g.clock_t) { /* an Overclock: the neon surges, rings run out of the cube */
        int k = clampi(g.clock_t, 0, 60) * (int)(170 + 86 * fsin(g.frame * 0.2f)) / 60;
        unsigned char up[256];
        for (int v = 0; v < 256; ++v) up[v] = (unsigned char)clampi(v > 80 ? v + ((v - 80) * k >> 8) : v, 0, 255);
        for (int y = 0; y < GH; ++y)
            for (int x = 84; x < 292; ++x) {
                unsigned p = fb[y * GW + x];
                fb[y * GW + x] = (unsigned)(up[p >> 16 & 255] << 16 | up[p >> 8 & 255] << 8 | up[p & 255]);
            }
        for (int q = 0; q < 3; ++q) {
            float f = (float)((g.frame + q * 20) % 60) / 60, rad = 10 + 46 * f;
            for (int j = 0; j < 40; ++j) glow(CUBE_X + rad * fcos(j * PI / 20), CUBE_Y + rad * fsin(j * PI / 20), 3.5f, 0xffe050, (int)((1 - f) * 2 * clampi(g.clock_t, 0, 60)));
        }
    }
}
/* the glass ramp, over the balls on the table and under those on it */
static void draw_ramp(void) { blit_spr(S_RAMP0 + (g.gate_open && (g.frame / 8) & 1 ? 5 : g.anim / 6 % 5), 0, 0, 256, 0); }
/* the big words: over the table, under the balls while they are in play */
static void draw_cyber_words(void) {
    if (g.denied_t && (g.denied_t / 10) % 4) blit_spr(S_YBANNER2, 0, 0, g.denied_t < 16 ? g.denied_t * 16 : 256, 0);
    if (g.clock_t > 200 && (g.clock_t / 8) % 4) blit_spr(S_YBANNER3, 0, 0, 256, 0);
}
static void draw_cyber_top(void) {
    if (g.ending && g.laugh_t > 20 && g.laugh_t < 140 && !g.penalty_t) blit_spr(S_LOST, 0, 0, 256, 0);
    if (g.entering) blit_spr(S_YBANNER1, 0, 0, 256, (g.entering / 10) & 1 ? 0x204030 : 0);
}
static void draw_flippers(void) {
    for (int s = 0; s < 2; ++s) {
        const flip_t *f = &g.f[s];
        int k = clampi((int)((f->ang - FLIP_A_UP) / (FLIP_A_DN - FLIP_A_UP) * (FLIP_FRAMES - 1) + 0.5f), 0, FLIP_FRAMES - 1);
        unsigned add = GLOW_COL[clampi(f->glow, 0, 4)];
        if (f->glow >= 4) add = g.board == CYBER ? 0x282838 : (g.frame & 4) ? 0xffe0c0 : 0xffffff;
        if (g.board == CANADA && g.tilted && k == FLIP_FRAMES - 1) { blit_spr(s ? S_CGREY1 : S_CGREY0, 0, 0, 256, 0); continue; }
        static const int FL[BOARDS][2] = { { S_FLIP0_00, S_FLIP1_00 }, { S_HFLIP0_00, S_HFLIP1_00 }, { S_CFLIP0_00, S_CFLIP1_00 }, { S_YFLIP0_00, S_YFLIP1_00 } };
        blit_spr(FL[g.board][s] + k, 0, 0, 256, f->glow ? add : 0);
    }
}
static void draw_plunger(void) {
    int c = (int)(g.cap + 0.5f);
    /* the spring, squeezed between the cap and the bottom */
    int top = 300 + c, bot = 318;
    for (int k = 0; k < 7; ++k) {
        int y = top + 1 + (bot - top) * k / 7;
        for (int x = PL0 + 3; x <= PL1 - 3; ++x) {
            int yy = y + (x - PL0 - 3) / 4;
            if (yy < GH) fb[yy * GW + x] = 0xc8d2e1;
        }
    }
    blit_spr(g.board == CYBER ? S_YPCAP : g.board == CANADA ? S_CPCAP : g.board == HEAVEN ? S_HPCAP : S_PCAP, 0, c, 256, 0);
}
/* a number in a style, or its narrower twin when it doesn't fit the box */
static void text_fit(int st, int narrow, int x, int y, const char *t, int maxw) {
    text(text_w(st, t) > maxw ? narrow : st, x, y, t, 1, 256);
}
/* callouts: the colour of the old style, a size that fits the left panel */
static int callout_st(int st, const char *s, int big) {
    static const int BIG[13] = { 14, 14, 14, 16, 22, 14, 6, 14, 13, 13, 13, 15, 16 };
    static const int SMALL[13] = { 0, 1, 7, 3, 4, 5, 6, 24, 23, 23, 10, 25, 3 };
    st = clampi(st, 0, 12);
    int b = BIG[st];
    if (!big || text_w(b, s) > 68) b = SMALL[st];
    if (b == 7 || b == 0) b = 24;
    if (b == 1) b = 6;
    return b;
}
static void draw_hud(void) {
    char t[24];
    fmt_num(t, g.score);
    text_fit(0, 17, 42, 41, t, 62);
    fmt_num(t, save.hi[0].score > g.score ? save.hi[0].score : g.score);
    text_fit(1, 21, 332, 43, t, 62);
    t[0] = 0, cat_int(t, g.bonus_x), cat(t, "X");
    text(4, 334, 191, t, 1, 256);
    cpy(t, "BALL "), cat_int(t, g.ball_no);
    text(3, 332, 251, t, 1, 256);
    if (g.gate_open) {
        int secs = (g.gate_t + 59) / 60, dx = 0, dy = 0;
        if (secs <= 10 && !g.entering) dx = (int)(rnd() % 3) - 1, dy = (int)(rnd() % 3) - 1;
        blit_spr(S_RING00 + clampi(secs, 0, 30), dx, dy, 256, 0);
        t[0] = 0, cat_int(t, secs);
        text(2, 334 + dx, 127 + dy, t, 1, 256);
    }
    if (g.multiball) text(7, 41, 180, "1.5X", 1, (g.frame / 20) % 3 != 2 ? 256 : 170); /* the multiball's score */
    /* callouts in the left panel */
    if (g.callout_t) {
        int a = g.callout_t > 12 ? 256 : g.callout_t * 21;
        int two = g.callout[0][0] && g.callout[1][0];
        if (g.callout[0][0]) text(callout_st(g.callout_style[0], g.callout[0], 1), 41, two ? 124 : 142, g.callout[0], 1, a);
        if (g.callout[1][0]) text(callout_st(g.callout_style[1], g.callout[1], 1), 41, 156, g.callout[1], 1, a);
    }
}
static void draw_effects(void) {
    for (int i = 0; i < SPARKS; ++i)
        if (sparks[i].t) {
            int c = sparks[i].col, k = sparks[i].t * 12;
            add_px((int)sparks[i].x, (int)sparks[i].y, (c >> 16 & 255) * k >> 8, (c >> 8 & 255) * k >> 8, (c & 255) * k >> 8);
            add_px((int)sparks[i].x + 1, (int)sparks[i].y, (c >> 16 & 255) * k >> 9, (c >> 8 & 255) * k >> 9, (c & 255) * k >> 9);
        }
    for (int i = 0; i < POPUPS; ++i)
        if (pops[i].t) {
            float ph = 1 - pops[i].t / 48.f;
            text(5, (int)pops[i].x, (int)(pops[i].y - 14 * ph), pops[i].s, 1, (int)(256 * (1 - ph * ph)));
        }
    /* the last 10 s of the gate: the screen's edges pulse red */
    if (g.gate_open && g.gate_t < 600 && !g.entering) {
        float ph = 0.5f + 0.5f * fsin(g.frame * (2 * PI / 30));
        int k = (int)(40 + 110 * ph);
        for (int d = 0; d < 10; ++d) {
            int a = k * (10 - d) / 10;
            fill(81 + d, 0, 82 + d, GH, 255, 20, 10, a);
            fill(293 - d, 0, 294 - d, GH, 255, 20, 10, a);
            fill(81, d, 294, d + 1, 255, 20, 10, a);
        }
    }
}
static void draw_play(void) {
    int under = g.board == CYBER && (g.over_k || g.denied_t || g.clock_t > 200); /* the ramp goes under the balls: under the big words and the wave */
    if (g.board == CYBER) {
        /* System Overload colours everything but the balls, the flippers, the plunger and the panels */
        draw_cyber();
        if (under) draw_ramp();
        if (g.over_k) draw_overload(g.over_k);
        draw_cyber_words();
    } else if (g.board == CANADA) draw_canada(); else if (g.board == HEAVEN) draw_heaven(); else draw_table();
    for (int i = 0; i < MAXB; ++i) if (g.b[i].on && !g.b[i].hidden && !g.b[i].ramp) draw_ball(&g.b[i]);
    if (g.board == CYBER) {
        if (!under) draw_ramp();
        for (int i = 0; i < MAXB; ++i) if (g.b[i].on && g.b[i].ramp) draw_ball(&g.b[i]);
    }
    draw_flippers();
    draw_plunger();
    if (g.board == CANADA) draw_canada_top();
    if (g.board == CYBER) draw_cyber_top();
    draw_hud();
    draw_effects();
    if (g.board == CYBER && g.crash_t) draw_glitch(g.crash_t > 40 ? 256 : 60 + g.crash_t * 5, (unsigned)(g.crash_t / 4 + 7));
    if (g.board == CYBER && g.penalty_t && (g.penalty_t / 12) % 5 != 4) blit_spr(S_YBANNER0, 0, 0, 256, 0);
}
static void draw_title(void) {
    blit_full(IMG_TITLE);
    if ((g.t / 20) % 3 != 2) text(7, 187, 214, "PRESS PLAY", 1, 256);
    char t[24];
    cpy(t, save.hi[0].name), cat(t, "  ");
    { char n[16]; fmt_num(n, save.hi[0].score); cat(t, n); }
    text(6, 347, 269, t, 2, 256); /* clear of the rounded corner */
}
static void draw_select(void) {
    static const int CARD[BOARDS][2] = { { S_CARD00, S_CARD01 }, { S_CARD10, S_CARD11 }, { S_CARD20, S_CARD21 }, { S_CARD30, S_CARD31 } };
    static const float X[5] = { -170, -80, 112, 263, 455 }; /* the places: two on the screen, one off each side */
    blit_full(IMG_SEL);
    float f = (float)g.slide / SLIDE, off = g.slide_dir * f * f; /* fast, then easing in */
    for (int lit = 0; lit < 2; ++lit) /* the lit card on top */
        for (int k = -1; k <= 2; ++k) {
            int b = (g.view + k + BOARDS) % BOARDS, on = b == g.sel && k >= 0 && k < 2;
            if (on != lit || (!g.slide && (k < 0 || k > 1))) continue;
            float p = clampf(k + off + 2, 0, 3.99f);
            int i = (int)p;
            blit_spr(CARD[b][on], (int)(X[i] + (X[i + 1 < 5 ? i + 1 : 4] - X[i]) * (p - i) + 0.5f), 0, 256, 0);
        }
}
static void draw_pause(void) {
    fill(0, 0, GW, GH, 0, 0, 0, 175);
    text(8, 187, 40, "PAUSED", 1, 256);
    text(3, 187, 104, "VOLUME", 1, 256);
    fill(110, 136, 266, 150, 30, 30, 40, 256);
    fill(112, 138, 112 + 152 * clampi(g.volume, 0, 100) / 100, 148, 255, 170, 50, 256);
    char t[8] = ""; cat_int(t, g.volume);
    text(6, 187, 158, t, 1, 256);
    text(24, 187, 196, "TURN THE WHEEL FOR VOLUME", 1, 230);
    text(6, 187, 236, "TAP RETURN OR PLAY TO RESUME", 1, (g.frame / 20) % 3 != 2 ? 256 : 120);
    text(10, 187, 268, "HOLD RETURN TO QUIT", 1, 230);
}
static void draw_over(void) {
    blit_full(IMG_OVER);
    char t[16]; fmt_num(t, g.final_score);
    text(26, 187, 228, t, 1, 256);
    int high = qualifies(g.final_score);
    if (high) text(15, 187, 257, "NEW HIGH SCORE!", 1, (g.t / 15) & 1 ? 256 : 160);
    if (g.t > 90) text(6, 187, high ? 282 : 272, "PRESS PLAY", 1, (g.t / 20) % 3 != 2 ? 256 : 0);
}
static void draw_thanks(void) {
    blit_full(IMG_THANKS);
    float ph = 0.5f + 0.5f * fsin(g.t * (2 * PI / 70));
    text(9, 187, 260, "MORE BOARDS COMING!", 1, (int)(256 * (0.55f + 0.45f * ph)));
    char t[32] = "FINAL SCORE  ";
    { char n[16]; fmt_num(n, g.final_score); cat(t, n); }
    text(24, 187, 288, t, 1, 256);
}
static void draw_initials(void) {
    blit_full(IMG_INIT);
    char t[16]; fmt_num(t, g.final_score);
    text(0, 187, 36, t, 1, 256);
    for (int i = 0; i < 3; ++i) {
        char c[2] = { g.initials[i], 0 };
        int x = 187 + (i - 1) * 36;
        text(i == g.initials_pos ? 19 : 12, x, 86, c, 1, i < g.initials_pos ? 200 : 256);
        if (i == g.initials_pos) fill(x - 10, 120, x + 10, 123, 255, 215, 90, (g.t / 12) & 1 ? 256 : 90);
    }
    for (int i = 0; i < HISCORES; ++i) {
        text(6, 137, 182 + 22 * i, save.hi[i].name, 0, 220);
        char n[16]; fmt_num(n, save.hi[i].score);
        text(6, 247, 182 + 22 * i, n, 1, 220);
    }
}
const unsigned *game_render(void) {
    switch (g.state) {
    case ST_TITLE: draw_title(); break;
    case ST_PLAY: draw_play(); if (g.paused) draw_pause(); break;
    case ST_SELECT: draw_select(); break;
    case ST_OVER: draw_over(); break;
    case ST_THANKS: draw_thanks(); break;
    case ST_INITIALS: draw_initials(); break;
    }
    if (g.flash_t) {
        int k = g.flash_k * g.flash_t / 12;
        k = clampi(k, 0, 255);
        for (int i = 0; i < GW * GH; ++i) {
            unsigned u = fb[i];
            int r = (int)(u >> 16 & 255) + k, gg = (int)(u >> 8 & 255) + k, b = (int)(u & 255) + k;
            fb[i] = (unsigned)((r > 255 ? 255 : r) << 16 | (gg > 255 ? 255 : gg) << 8 | (b > 255 ? 255 : b));
        }
    }
    if (g.shake_t) {
        int dx = (int)(rnd() % 5) - 2, dy = (int)(rnd() % 5) - 2;
        for (int y = 0; y < GH; ++y) {
            int sy = y - dy;
            unsigned *d = out + y * GW;
            if (sy < 0 || sy >= GH) { mset(d, 0, GW * 4); continue; }
            for (int x = 0; x < GW; ++x) {
                int sx = x - dx;
                d[x] = sx >= 0 && sx < GW ? fb[sy * GW + sx] : 0;
            }
        }
        return out;
    }
    return fb;
}

/* ---------------------------------------------------------------- the test harness's helpers */
int game_state_id(void) { return g.state; }
int game_select_id(void) { return g.sel; }
unsigned game_score(void) { return g.state == ST_PLAY ? g.score : g.final_score; }
float game_play_seconds(void) { return g.play_s; }
void game_cheat(int what, int value) {
    if (what == 0) g.score = (unsigned)value;
    if (what == 1) for (int i = 0; i < MAXB; ++i) if (g.b[i].on) g.b[i].x = (float)(value >> 16), g.b[i].y = (float)(value & 0xffff), g.b[i].vx = 0, g.b[i].vy = 0, g.b[i].launched = 1;
    if (what == 2) { g.final_score = g.score; if (value == ST_INITIALS) to_initials(); else g.state = value, g.t = 0; }
    if (what == 3) { if (!g.gate_open) open_gate(); g.gate_t = value; }
    if (what == 4) g.laugh_t = value;
    if (what == 8) start_game(value);
    if (what == 5) g.jaw = 1, g.dome_hits = 3;
    if (what == 6) g.locks = value;
    if (what == 9) for (int i = 0; i < PUCKS; ++i) g.puck[i] = value >> i & 1;
    if (what == 10) g.icer_hits = 3, g.hats_t = value;
    if (what == 12) g.cubes = 2, cube_hit(CUBE_X, CUBE_Y);
    if (what == 13) for (int i = 0; i < MAXB; ++i) if (g.b[i].on) { slot_scored(&g.b[i]); break; }
    if (what == 11) { g.nudge_t[0] = g.nudge_t[1] = g.nudge_t[2] = g.frame; nudge(); }
    if (what == 7) { for (int i = 0; i < MAXB; ++i) if (g.b[i].on) g.b[i].vx = (float)(value >> 16) - 2000, g.b[i].vy = (float)(value & 0xffff) - 2000; }
}
/* a fair player: flips when a ball falls onto a flipper's sweet spot, lets a cradled ball roll
 * down before flipping it, plunges with a varied pull, and misses now and then */
static int bot_hold[2], bot_rest[2], bot_plunge;
void game_bot(void) {
    if (g.state == ST_TITLE && g.t > 30) { game_input("k d 171"); game_input("k u 171"); return; }
    if (g.state == ST_SELECT && g.t > 30) { game_input("k d 171"); game_input("k u 171"); return; }
    if (g.state != ST_PLAY) return;
    int want[2] = { 0, 0 };
    for (int i = 0; i < MAXB; ++i) {
        ball_t *b = &g.b[i];
        if (!b->on || b->held || b->hidden) continue;
        if (b->x > PL0 - 1 && b->y > 250) {
            if (!bot_plunge && !g.plunging && !g.autoplunge && b->vy == 0) bot_plunge = 25 + (int)(rnd() % 50), game_input("k d 171");
            continue;
        }
        if (b->y > 267 && b->y < 310) {
            int s = b->x > CX;
            float fx = s ? 220 - b->x : b->x - 138; /* along the flipper from its pivot */
            /* look a little ahead */
            float ax = b->x + b->vx * 0.03f, ay = b->y + b->vy * 0.03f;
            float fa = s ? 220 - ax : ax - 138;
            if (b->vy > 15 && fa > 10 && fa < 32 && ay > 274 && (rnd() % 100) < 85) want[s] = 1;
            (void)fx;
        }
    }
    if (bot_plunge && --bot_plunge == 0) game_input("k u 171");
    for (int s = 0; s < 2; ++s) {
        if (want[s] && !bot_rest[s] && !bot_hold[s]) bot_hold[s] = 8;
        int on = bot_hold[s] > 0;
        if (bot_hold[s] > 0 && --bot_hold[s] == 0) bot_rest[s] = 10;
        else if (bot_rest[s]) --bot_rest[s];
        if (on != g.f[s].held) game_input(on ? (s ? "k d 223" : "k d 222") : (s ? "k u 223" : "k u 222"));
    }
}
void game_debug_shapes(void) {
    unsigned *d = fb;
    for (int i = 0; i < nseg; ++i) {
        const seg_t *s = &segs[i];
        float l = fsqrt((s->bx - s->ax) * (s->bx - s->ax) + (s->by - s->ay) * (s->by - s->ay));
        int n = (int)(l * 2) + 1;
        for (int k = 0; k <= n; ++k) {
            float x = s->ax + (s->bx - s->ax) * k / n, y = s->ay + (s->by - s->ay) * k / n;
            int xi = (int)x, yi = (int)y;
            if (xi >= 0 && yi >= 0 && xi < GW && yi < GH) d[yi * GW + xi] = s->kind == K_ONEWAY ? 0xffff00 : 0x00ff00;
        }
    }
    for (int i = 0; i < ncirc; ++i)
        for (int k = 0; k < 64; ++k) {
            float a = k * 2 * PI / 64;
            int xi = (int)(circs[i].x + circs[i].r * fcos(a)), yi = (int)(circs[i].y + circs[i].r * fsin(a));
            if (xi >= 0 && yi >= 0 && xi < GW && yi < GH) d[yi * GW + xi] = 0x00ffff;
        }
    if (g.board == CANADA)
        for (int k = 0; k < 64; ++k) d[(int)(FALLS_Y + 8 * fsin(k * PI / 32)) * GW + (int)(FALLS_X + 16 * fcos(k * PI / 32))] = 0xff00ff;
    for (int t = 0; t < TRIGS; ++t)
        for (int x = (int)TRIG[t][0]; TRIG[t][0] < 0 ? 0 : x <= (int)TRIG[t][2]; ++x) d[(int)TRIG[t][1] * GW + x] = d[(int)TRIG[t][3] * GW + x] = 0xff00ff;
    for (int s = 0; s < 2; ++s) {
        float tx, ty;
        flip_tip(&g.f[s], &tx, &ty);
        for (int k = 0; k <= 40; ++k) {
            int xi = (int)(g.f[s].px + (tx - g.f[s].px) * k / 40), yi = (int)(g.f[s].py + (ty - g.f[s].py) * k / 40);
            d[yi * GW + xi] = 0xffffff;
        }
    }
}
int game_ball(int i, float *xy) {
    if (i < 0 || i >= MAXB || !g.b[i].on) return 0;
    xy[0] = g.b[i].x, xy[1] = g.b[i].y, xy[2] = g.b[i].vx, xy[3] = g.b[i].vy;
    return 1 + g.b[i].held;
}
