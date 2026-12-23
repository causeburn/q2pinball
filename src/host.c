/* The PC test harness: never shipped. Plays the game with a bot at the flippers and writes chosen
 * frames as PPM, or plays many games and reports how fast the score comes.
 * Usage: host shots OUTDIR | host stats GAMES | host sound OUT.raw */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "game.h"

static char *dir = ".";
static unsigned hv[64], hn[64], hsum[64];
static double bonus_sum;
void host_bonus(unsigned p) { bonus_sum += p; }
void host_award(unsigned p) {
    for (int i = 0; i < 64; ++i) if (hv[i] == p || !hn[i]) { hv[i] = p, ++hn[i], hsum[i] += p; return; }
}
static void shot(const char *name, int debug) {
    const unsigned *c = game_render();
    if (debug) game_debug_shapes(), c = game_render(), game_debug_shapes();
    char path[512];
    snprintf(path, sizeof path, "%s/%s.ppm", dir, name);
    FILE *f = fopen(path, "wb");
    fprintf(f, "P6\n%d %d\n255\n", GW, GH);
    for (int i = 0; i < GW * GH; ++i) {
        unsigned char rgb[3] = { (unsigned char)(c[i] >> 16), (unsigned char)(c[i] >> 8), (unsigned char)c[i] };
        fwrite(rgb, 1, 3, f);
    }
    fclose(f);
}
static void run(int n, int bot) {
    for (int i = 0; i < n; ++i) {
        if (bot) game_bot();
        game_step();
    }
}
static void key(int code, int down);
static int board; /* env BOARD: the one begin() picks */
static void begin(void) {
    key(KEY_PLAY, 1), key(KEY_PLAY, 0), run(15, 0);
    for (int i = 0; i < board; ++i) key(KEY_NEXT, 1), key(KEY_NEXT, 0);
    key(KEY_PLAY, 1), key(KEY_PLAY, 0);
}
static void key(int code, int down) {
    char m[16];
    snprintf(m, sizeof m, "k %c %d", down ? 'd' : 'u', code);
    game_input(m);
}

int main(int argc, char **argv) {
    const char *mode = argc > 1 ? argv[1] : "shots";
    if (getenv("BOARD")) board = atoi(getenv("BOARD"));
    if (!strcmp(mode, "stats")) {
        int games = argc > 2 ? atoi(argv[2]) : 20;
        double total_s = 0, total_pts = 0, gate_s = 0;
        int gates = 0;
        for (int k = 0; k < games; ++k) {
            game_init(0, 1000 + k + (argc > 3 ? atoi(argv[3]) : 0));
            run(40, 0);
            begin();
            int frames = 0, seen_gate = 0;
            while (game_state_id() == 1 && frames < 60 * 60 * 40) {
                game_bot();
                game_step();
                ++frames;
                if (!seen_gate && game_score() >= 100000) seen_gate = 1, gate_s += game_play_seconds(), ++gates;
            }
            if (frames == 60 * 60 * 40) {
                float b[4];
                for (int i = 0; i < 4; ++i) for (int j = 0; j < 3 && game_ball(i, b); ++j) printf("STUCK? ball %d at %.1f %.1f, going %.0f %.0f\n", i, b[0], b[1], b[2], b[3]), run(20, 1);
            }
            printf("game %2d: %7u points in %5.0f s of play (%.0f a minute)%s\n", k, game_score(), game_play_seconds(),
                   game_score() / (game_play_seconds() / 60), seen_gate ? ", reached the gate" : "");
            total_s += game_play_seconds(), total_pts += game_score();
        }
        for (int i = 0; i < 64 && hn[i]; ++i) printf("  %6u x %6u = %8u (%.0f%%)\n", hv[i], hn[i], hsum[i], 100.0 * hsum[i] / total_pts);
        printf("  end-of-ball bonus %.0f (%.0f%%)\n", bonus_sum, 100 * bonus_sum / total_pts);
        printf("average: %.0f points a minute; 100,000 takes about %.1f minutes; %d of %d games reached it",
               total_pts / (total_s / 60), 100000 / (total_pts / (total_s / 60)), gates, games);
        if (gates) printf(" (after %.1f min on average)", gate_s / gates / 60);
        printf("\n");
        return 0;
    }
    if (!strcmp(mode, "trace")) {
        game_init(0, argc > 2 ? atoi(argv[2]) : 7);
        run(40, 0);
        begin();
        int n = argc > 3 ? atoi(argv[3]) : 900;
        for (int f = 0; f < n; ++f) {
            game_bot(), game_step();
            float b[4];
            if (f % 5 == 0)
                for (int i = 0; i < 4; ++i)
                    if (game_ball(i, b)) printf("%4d b%d %6.1f %6.1f  v %6.0f %6.0f  score %u\n", f, i, b[0], b[1], b[2], b[3], game_score());
        }
        return 0;
    }
    if (!strcmp(mode, "gif")) { /* frames for an animation: host gif OUTDIR FRAMES STEP SEED */
        dir = argv[2];
        int n = atoi(argv[3]), step = atoi(argv[4]);
        game_init(0, argc > 5 ? atoi(argv[5]) : 7);
        run(40, 0);
        begin();
        for (int i = 0; i < n; ++i) {
            run(step, 1);
            char nm[32];
            snprintf(nm, sizeof nm, "f%04d", i);
            shot(nm, 0);
        }
        return 0;
    }
    if (!strcmp(mode, "sound")) {
        static short buf[2 * 48000];
        FILE *mf = fopen(board == CYBER ? "build/music4.raw" : board == CANADA ? "build/music3.raw" : board ? "build/music2.raw" : "build/music.raw", "rb");
        static short music[2 * 24000 * 40];
        int n = mf ? (int)fread(music, 4, 24000 * 40, mf) : 0;
        if (mf) fclose(mf);
        game_set_music(board, music, n);
        game_init(0, 5);
        FILE *o = fopen(argc > 2 ? argv[2] : "build/sound.raw", "wb");
        for (int s = 0; s < 40; ++s) {
            if (s == 1) begin();
            if (s == 14 && board == CANADA) game_cheat(9, 63);
            if (s == 24 && board == CANADA) game_cheat(3, 1);
            if (s == 30 && board == CANADA) game_cheat(3, 600), game_cheat(1, 179 << 16 | 60);
            if (board == CYBER) {
                if (s == 12) game_cheat(9, 15), game_cheat(13, 0);
                if (s == 28) game_cheat(3, 1);
                if (s == 34) game_cheat(3, 600), game_cheat(1, 128 << 16 | 60);
            }
            for (int f = 0; f < 60; ++f) { if (s) game_bot(); game_step(); }
            game_mix(buf, 48000);
            fwrite(buf, 4, 48000, o);
        }
        fclose(o);
        return 0;
    }
    if (!strcmp(mode, "heaven")) { /* a few stills of the menus and Heaven: host heaven OUTDIR */
        dir = argv[2];
        game_init(0, 21);
        run(60, 0), shot("title", 0);
        key(KEY_PLAY, 1), key(KEY_PLAY, 0), run(20, 0), shot("sel0", 0);
        key(KEY_NEXT, 1), key(KEY_NEXT, 0), run(5, 0), shot("sel1", 0);
        for (int i = 0; i < 3; ++i) { char n[16]; key(KEY_NEXT, 1), key(KEY_NEXT, 0), run(5, 0), snprintf(n, sizeof n, "slide%d", i), shot(n, 0), run(20, 0), snprintf(n, sizeof n, "sel%d", i + 2), shot(n, 0); }
        key(KEY_PREV, 1), key(KEY_PREV, 0), run(5, 0), shot("slideback", 0), run(20, 0), shot("selback", 0);
        key(KEY_NEXT, 1), key(KEY_NEXT, 0), run(20, 0);
        while (game_select_id() != HEAVEN) key(KEY_NEXT, 1), key(KEY_NEXT, 0);
        key(KEY_PLAY, 1), key(KEY_PLAY, 0), run(10, 0), shot("ready", 0), shot("shapes", 1);
        game_cheat(0, 62000), run(400, 1), shot("play", 0);
        game_cheat(3, 24 * 60), run(20, 1), shot("open", 0);
        game_cheat(4, 90), run(2, 0), shot("sad", 0);
        game_cheat(2, 2), run(120, 0), shot("over", 0);
        return 0;
    }
    if (!strcmp(mode, "canada")) { /* stills of Canada: host canada OUTDIR */
        dir = argv[2], board = CANADA;
        game_init(0, 21);
        run(60, 0), key(KEY_PLAY, 1), key(KEY_PLAY, 0), run(20, 0);
        for (; game_select_id() != CANADA; run(25, 0)) key(KEY_PREV, 1), key(KEY_PREV, 0);
        shot("sel2", 0);
        key(KEY_PLAY, 1), key(KEY_PLAY, 0), run(10, 0), shot("ready", 0), shot("shapes", 1);
        for (int i = 0; i < 6; ++i) { run(120, 1); char n[16]; snprintf(n, sizeof n, "play%d", i); shot(n, 0); }
        game_cheat(9, 63), run(10, 1), shot("spelled", 0);
        game_cheat(1, 108 << 16 | 119), run(22, 0), shot("barrel1", 0), run(24, 0), shot("barrel2", 0), run(40, 1), shot("multi", 0);
        game_cheat(10, 230), run(1, 1), shot("hats", 0);
        game_cheat(3, 24 * 60), run(20, 1), shot("open", 0), run(60, 1), shot("open2", 0);
        game_cheat(1, 179 << 16 | 60), run(26, 0), shot("goal1", 0), run(20, 0), shot("goal2", 0);
        board = CANADA, game_init(0, 22), run(60, 0), begin(), run(200, 1), game_cheat(11, 0), run(30, 0), shot("penalty", 0);
        run(200, 0);
        for (int i = 0; i < 600 && game_ball(0, (float[4]){ 0 }); ++i) run(1, 0);
        run(20, 0), shot("sorry", 0);
        return 0;
    }
    if (!strcmp(mode, "cyber")) { /* stills of Cyberpunk: host cyber OUTDIR */
        dir = argv[2];
        char n[16];
        game_init(0, 21);
        run(60, 0), key(KEY_PLAY, 1), key(KEY_PLAY, 0), run(20, 0), key(KEY_PREV, 1), key(KEY_PREV, 0), run(25, 0), shot("sel", 0);
        key(KEY_PLAY, 1), key(KEY_PLAY, 0), run(10, 0), shot("ready", 0), shot("shapes", 1);
        for (int i = 0; i < 6; ++i) { run(120, 1); snprintf(n, sizeof n, "play%d", i); shot(n, 0); }
        game_cheat(9, 7), run(10, 1), shot("hac", 0);
        game_cheat(9, 15), run(10, 1), shot("spelled", 0);
        game_cheat(13, 0), run(20, 0), shot("over0", 0);
        for (int i = 0; i < 6; ++i) { run(36, 1); snprintf(n, sizeof n, "over%d", i + 1); shot(n, 0); }
        game_init(0, 23), game_cheat(8, CYBER), run(300, 1), game_cheat(12, 0), run(20, 1), shot("clock", 0);
        game_cheat(3, 24 * 60), run(20, 1), shot("open", 0), run(60, 1), shot("open2", 0);
        game_cheat(3, 1), run(20, 0), shot("denied", 0);
        game_cheat(3, 600), game_cheat(1, 128 << 16 | 60), run(30, 0), shot("granted", 0);
        game_init(0, 22), game_cheat(8, CYBER), run(200, 1), game_cheat(11, 0), run(6, 0), shot("crash0", 0), run(12, 0), shot("crash1", 0), run(70, 0), shot("crash2", 0);
        game_init(0, 25), game_cheat(8, CYBER), run(400, 1);
        game_cheat(1, 179 << 16 | 325), run(700, 0), game_cheat(1, 179 << 16 | 325);
        for (int i = 0; i < 4; ++i) { run(24, 0); snprintf(n, sizeof n, "lost%d", i); shot(n, 0); }
        return 0;
    }
    if (!strcmp(mode, "readme")) { /* the README's screenshots: host readme OUTDIR */
        dir = argv[2];
        game_init(0, 21);
        run(60, 0);
        shot("title", 0);
        begin();
        for (int i = 0; i < 12; ++i) { run(90, 1); char n[16]; snprintf(n, sizeof n, "play%02d", i); shot(n, 0); }
        game_cheat(0, 101250);
        game_cheat(3, 30 * 60);
        for (int i = 0; i < 8; ++i) { run(40, 1); char n[16]; snprintf(n, sizeof n, "gate%02d", i); shot(n, 0); }
        game_cheat(4, 90);
        run(2, 0);
        shot("laugh", 0);
        game_cheat(2, 3);
        run(200, 0);
        shot("thanks", 0);
        game_cheat(2, 2);
        run(120, 0);
        shot("over", 0);
        return 0;
    }
    dir = argc > 2 ? argv[2] : ".";
    game_init(0, 12345);
    run(60, 0); /* PRESS PLAY is on */
    shot("01_title", 0);
    begin();
    run(10, 0);
    shot("02_ready", 0);
    shot("03_shapes", 1);
    key(KEY_PLAY, 1);
    run(50, 0);
    shot("04_pull", 0);
    key(KEY_PLAY, 0);
    run(12, 0);
    shot("05_launch", 0);
    run(30, 0);
    shot("06_top", 0);
    key(KEY_PREV, 1), key(KEY_NEXT, 1);
    run(6, 0);
    shot("07_flippers_up", 0);
    key(KEY_PREV, 0), key(KEY_NEXT, 0);
    for (int i = 0; i < 8; ++i) {
        run(150, 1);
        char n[32];
        snprintf(n, sizeof n, "1%d_play", i);
        shot(n, 0);
    }
    game_cheat(3, 30 * 60);
    run(30, 1);
    shot("20_gate_open", 0);
    game_cheat(3, 8 * 60);
    run(20, 1);
    shot("21_gate_last10", 0);
    game_cheat(5, 0);
    run(5, 1);
    shot("22_jaw", 0);
    game_cheat(4, 90);
    run(2, 0);
    shot("23_laugh", 0);
    game_cheat(2, 3); /* thanks */
    run(60, 0);
    shot("30_thanks", 0);
    game_cheat(2, 2); /* game over */
    run(60, 0);
    shot("31_over", 0);
    game_init(0, 3);
    run(40, 0);
    begin();
    game_cheat(0, 160000);
    game_cheat(2, 4); /* initials */
    game_input("w -45");
    key(KEY_CENTRE, 1), key(KEY_CENTRE, 0);
    run(10, 0);
    shot("32_initials", 0);
    game_init(0, 4);
    run(40, 0);
    begin();
    run(60, 1);
    key(KEY_RETURN, 1);
    int held = 0;
    while (!game_step() && held < 600) { ++held; if (held % 15 == 0) key(KEY_RETURN, 1); } /* the Q2 repeats a held key */
    printf("holding Return left the game after %d frames\n", held + 1);
    return 0;
}
