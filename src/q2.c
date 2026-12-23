/* Q2 Pinball on the Shanling Q2 under Q2 Pod: the device's side.
 *
 * Linked against the Q2's own glibc 2.28 and alsa-lib (taken from its firmware), so there is no
 * MIPS sysroot: the few declarations below are glibc's and alsa-lib's, with MIPS o32 constants.
 * The framebuffer and input contract follow Diamond Bond's Buddy (q2-fidget, MIT) as Airhead does:
 * /dev/fb0 is the 320 x 375 portrait panel, 32 bpp, two pages, and the 375 x 320 landscape view is
 * stored turned clockwise; input arrives as text datagrams on /tmp/q2-q2pinball.input.sock.
 * With audio=1 in q2app the game owns the sound: argv[1] is the ALSA output (plughw:0,0 for the
 * jack, plug:bluealsa, or usb) and, off the jack, argv[2] the soft volume ("NN", or "hNN" to show
 * only), as Q2 Pod documents for a game with the sound (docs/internals.md, Card apps). */
#include "game.h"

#define APP_ID "q2pinball"
#define INPUT_SOCK "/tmp/q2-" APP_ID ".input.sock"
#define VOLUME_FILE "/tmp/q2-" APP_ID ".volume"
#define DAC "/dev/shanling_dac"
#define DAC_PCM 0xc0044d1bu
#define DAC_MUTE 0xc0044d1fu
#define RATE 48000
#define CHUNK 512
#define LATENCY 60000 /* us: short, so a flipper's sound follows the press */

struct timespec { long sec, nsec; };
struct pollfd { int fd; short events, revents; };
struct sched_param { int prio; };
int open(const char *, int, ...), close(int), read(int, void *, unsigned), write(int, const void *, unsigned);
int ioctl(int, unsigned, ...), poll(struct pollfd *, unsigned, int), usleep(unsigned);
int socket(int, int, int), bind(int, const void *, unsigned), recv(int, void *, unsigned, int);
int unlink(const char *), rename(const char *, const char *), mkdir(const char *, unsigned), fsync(int);
int clock_gettime(int, struct timespec *), setenv(const char *, const char *, int), atoi(const char *);
int snprintf(char *, unsigned, const char *, ...), strcmp(const char *, const char *);
char *getenv(const char *), *strstr(const char *, const char *);
void *mmap(void *, unsigned, int, int, int, long);
void (*signal(int, void (*)(int)))(int);
int munmap(void *, unsigned);
long lseek(int, long, int);
unsigned long pthread_self(void);
int pthread_create(unsigned long *, const void *, void *(*)(void *), void *), pthread_join(unsigned long, void **);
int pthread_setschedparam(unsigned long, int, const struct sched_param *);
int snd_pcm_open(void **, const char *, int, int), snd_pcm_close(void *), snd_pcm_drop(void *);
int snd_pcm_set_params(void *, int, int, unsigned, unsigned, int, unsigned);
int snd_pcm_recover(void *, int, int);
long snd_pcm_writei(void *, const void *, unsigned long);
#define O_RDONLY 0
#define O_WRONLY 1
#define O_RDWR 2
#define O_CREAT 0x100
#define O_TRUNC 0x200
#define O_CLOEXEC 0x80000
#define MSG_DONTWAIT 0x40
#define FBIOGET_VSCREENINFO 0x4600
#define FBIOGET_FSCREENINFO 0x4602
#define FBIOPAN_DISPLAY 0x4606
#define W GW
#define H GH

static void logf_(const char *text) { /* /tmp/q2pinball.log, for troubleshooting */
    int fd = open("/tmp/q2pinball.log", O_WRONLY | O_CREAT | 0x8 /* O_APPEND */ | O_CLOEXEC, 0644);
    if (fd < 0) return;
    int n = 0;
    while (text[n]) ++n;
    write(fd, text, (unsigned)n);
    close(fd);
}
static long long now_us(void) {
    struct timespec t;
    clock_gettime(1, &t);
    return (long long)t.sec * 1000000 + t.nsec / 1000;
}

/* ---------------------------------------------------------------- files */
static char dir[256], save_path[300], save_tmp[300], user_dir[300];
static void find_dir(const char *argv0) {
    const char *e = getenv("Q2_APP_DIR");
    if (e && *e) { snprintf(dir, sizeof dir, "%s", e); return; }
    int n = 0, cut = -1;
    while (argv0[n] && n < 255) dir[n] = argv0[n], cut = argv0[n] == '/' ? n : cut, ++n;
    dir[cut > 0 ? cut : 0] = 0;
    if (cut <= 0) dir[0] = '.', dir[1] = 0;
}
static void load(game_save_t *s) {
    int fd = open(save_path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return;
    if (read(fd, s, sizeof *s) != (int)sizeof *s) s->magic = 0;
    close(fd);
}
static void store(const game_save_t *s) {
    mkdir(user_dir, 0755);
    int fd = open(save_tmp, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
    if (fd < 0) return;
    int ok = write(fd, s, sizeof *s) == (int)sizeof *s && !fsync(fd);
    if (close(fd)) ok = 0;
    if (!ok || rename(save_tmp, save_path)) unlink(save_tmp);
}
/* the Q2's volume: a level, or "?" to be told it; written whole */
static void volume_file(const char *text) {
    int fd = open(VOLUME_FILE ".tmp", O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0644);
    if (fd < 0) return;
    int n = 0;
    while (text[n]) ++n;
    write(fd, text, (unsigned)n);
    close(fd);
    rename(VOLUME_FILE ".tmp", VOLUME_FILE);
}
static int read_flag(const char *path) {
    int v = 0, fd = open(path, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return 0;
    if (read(fd, &v, sizeof v) != (int)sizeof v) v = 0;
    close(fd);
    return v;
}

/* ---------------------------------------------------------------- sound */
static struct { void *pcm; int dac; volatile int quit; } au;
static const char *usb_device(char *out) {
    char b[1024], *u;
    int fd = open("/proc/asound/cards", O_RDONLY | O_CLOEXEC), n = fd >= 0 ? read(fd, b, sizeof b - 1) : 0;
    if (fd >= 0) close(fd);
    b[n > 0 ? n : 0] = 0;
    if (!(u = strstr(b, ": USB-Audio - "))) return "plughw:1,0";
    while (u > b && u[-1] != '\n') --u;
    snprintf(out, 16, "plughw:%d,0", atoi(u));
    return out;
}
static void sound_open(const char *dev) {
    char usb[16];
    int err = 0, off = 0;
    if (!strcmp(dev, "usb")) dev = usb_device(usb);
    int jack = !strcmp(dev, "plughw:0,0");
    au.dac = -1;
    /* the player lets go of the device a moment after the game starts: retry the open */
    for (int i = 0; i < (jack ? 20 : 50) && (err = snd_pcm_open(&au.pcm, dev, 0, 0)); ++i) au.pcm = 0, usleep(100000);
    if (err) { au.pcm = 0; return; }
    for (int i = 0; (err = snd_pcm_set_params(au.pcm, 2, 3, 2, RATE, 1, LATENCY)) == -16 && !jack && i < 50; ++i)
        usleep(100000); /* S16_LE, RW_INTERLEAVED; Bluetooth is busy until the player lets go */
    if (err) { snd_pcm_close(au.pcm), au.pcm = 0; return; }
    if (jack && (au.dac = open(DAC, O_RDWR | O_CLOEXEC)) >= 0) ioctl(au.dac, DAC_PCM, &off), ioctl(au.dac, DAC_MUTE, &off);
}
static const char *sound_dev;
static void *sound_thread(void *unused) {
    (void)unused;
    sound_open(sound_dev);
    {
        char m[96];
        snprintf(m, sizeof m, "sound %s: %s\n", sound_dev, au.pcm ? "open" : "failed");
        logf_(m);
    }
    if (!au.pcm) return 0;
    struct sched_param sp = { 40 };
    pthread_setschedparam(pthread_self(), 1, &sp); /* SCHED_FIFO */
    static short buf[2 * CHUNK];
    int mono = 0, swap = 0;
    for (unsigned n = 0; !au.quit; ++n) {
        if (n % 100 == 0) mono = read_flag("/tmp/q2mono"), swap = read_flag("/tmp/q2swap");
        game_mix(buf, CHUNK);
        if (mono > 0)
            for (int i = 0; i < 2 * CHUNK; i += 2)
                buf[i] = buf[i + 1] = mono == 2 ? buf[i] : mono == 3 ? buf[i + 1] : (short)((buf[i] + buf[i + 1]) >> 1);
        if (swap > 0)
            for (int i = 0; i < 2 * CHUNK; i += 2) { short l = buf[i]; buf[i] = buf[i + 1], buf[i + 1] = l; }
        for (int sent = 0, tries = 0; sent < CHUNK && !au.quit;) {
            long r = snd_pcm_writei(au.pcm, buf + 2 * sent, (unsigned long)(CHUNK - sent));
            if (r < 0) {
                if (snd_pcm_recover(au.pcm, (int)r, 1) < 0 || ++tries > 20) { usleep(20000); break; }
                continue;
            }
            if (!r) { usleep(1000); continue; }
            sent += (int)r;
        }
    }
    return 0;
}

/* ---------------------------------------------------------------- the screen: row-major view to the turned panel */
static void present(unsigned *page, unsigned line, const unsigned *c) {
    for (int x0 = 0; x0 < W; x0 += 8) {
        int x1 = x0 + 8 < W ? x0 + 8 : W;
        for (int y = 0; y < H; ++y) {
            const unsigned *s = c + y * W;
            unsigned *d = page + (H - 1 - y);
            for (int x = x0; x < x1; ++x) d[x * line] = s[x] | 0xff000000u; /* opaque: the panel honours alpha */
        }
    }
}

static volatile int term;
static void on_term(int sig) { (void)sig; term = 1; }

int main(int argc, char **argv) {
    au.dac = -1;
    signal(15, on_term); /* SIGTERM: Return + Centre held, or the idle close */
    unsigned var[40], fix[17];
#ifdef FAKE_FB /* the emulator test: a file stands in for the panel */
    int fb = open("fakefb.bin", O_RDWR | O_CLOEXEC);
    if (fb < 0) return 1;
    for (int i = 0; i < 40; ++i) var[i] = 0;
    for (int i = 0; i < 17; ++i) fix[i] = 0;
    var[0] = H, var[1] = W, var[3] = 2 * W, var[6] = 32, var[8] = 16, fix[11] = H * 4, fix[5] = 2 * W * H * 4;
#define ioctl_pan() 0
#else
    int fb = open("/dev/fb0", O_RDWR | O_CLOEXEC);
    if (fb < 0 || ioctl(fb, FBIOGET_VSCREENINFO, var) || ioctl(fb, FBIOGET_FSCREENINFO, fix)) return 1;
#define ioctl_pan() ioctl(fb, FBIOPAN_DISPLAY, var)
#endif
    unsigned line = fix[11] / 4, y0 = var[5], back = y0 ? 0 : W;
    {
        char m[160];
        snprintf(m, sizeof m, "start: fb %ux%u virt %ux%u bpp %u red@%u line %u mem %u args %d %s %s\n", var[0], var[1], var[2],
                 var[3], var[6], var[8], fix[11], fix[5], argc, argc > 1 ? argv[1] : "-", argc > 2 ? argv[2] : "-");
        logf_(m);
    }
    if (var[0] != H || var[1] != W || var[6] != 32 || line < H) { logf_("unexpected screen\n"); return 1; }
    int pages = var[3] >= 2 * W && 2 * W * line * 4 <= fix[5] ? 2 : 1; /* one page: draw in place */
    if (pages == 1) back = 0;
    unsigned *mem = mmap(0, fix[5], 3, 1, fb, 0);
    if (mem == (void *)-1) { logf_("mmap failed\n"); return 1; }

    struct { unsigned short family; char path[108]; } addr = { 1, INPUT_SOCK };
    int sock = socket(1, 1, 0); /* AF_UNIX, SOCK_DGRAM in MIPS numbering */
    unlink(INPUT_SOCK);
    if (sock >= 0) bind(sock, &addr, sizeof addr);

    find_dir(argc > 0 ? argv[0] : "");
    snprintf(user_dir, sizeof user_dir, "%s/userdata", dir);
    snprintf(save_path, sizeof save_path, "%s/userdata/q2pinball.sav", dir);
    snprintf(save_tmp, sizeof save_tmp, "%s/userdata/q2pinball.tmp", dir);
    game_save_t loaded;
    loaded.magic = 0;
    load(&loaded);
    game_init(&loaded, (unsigned)now_us());

    /* each board's music, streamed from the card through the page cache */
    static const char *const MUSIC[BOARDS] = { "music.raw", "music2.raw", "music3.raw", "music4.raw" };
    for (int i = 0; i < BOARDS; ++i) {
        char mpath[300];
        snprintf(mpath, sizeof mpath, "%s/%s", dir, MUSIC[i]);
        int mfd = open(mpath, O_RDONLY | O_CLOEXEC);
        long mlen = mfd >= 0 ? lseek(mfd, 0, 2) : 0;
        if (mlen > 0) {
            void *m = mmap(0, (unsigned)mlen, 1, 1, mfd, 0);
            if (m != (void *)-1) game_set_music(i, m, (int)(mlen / 4));
        }
        if (mfd >= 0) close(mfd);
    }

    setenv("LIBASOUND_THREAD_SAFE", "0", 1);
    unsigned long th = 0;
    if (argc > 1 && strcmp(argv[1], "-")) {
        game_set_gain(argc > 2 ? argv[2] : 0);
        sound_dev = argv[1];
        pthread_create(&th, 0, sound_thread, 0); /* opens the output itself: the screen never waits for it */
    }
    unlink(VOLUME_FILE);
    volume_file("?");

    /* Pacing, as Airhead: the page flip waits for the panel's refresh, so one step per flip, with
     * missed refreshes caught up; if the flip doesn't wait, a 60 Hz timer paces it. */
    const int period = 16667;
    int synced = 1, probe = 0, waited = 0;
    long long last = now_us(), next = last;
    for (int leave = 0; !leave && !term;) {
        long long t0 = now_us();
        int wait = synced ? 0 : next > t0 ? (int)(next - t0) / 1000 : 0;
        struct pollfd p = { sock, 1, 0 };
        poll(&p, sock >= 0, wait);
        char msg[64];
        for (int n; sock >= 0 && (n = recv(sock, msg, sizeof msg - 1, MSG_DONTWAIT)) > 0;) msg[n] = 0, game_input(msg);
        long long t = now_us();
        int steps;
        if (synced) {
            int gap = (int)(t - last);
            steps = gap > 10 * period ? 4 : (gap + period / 2) / period;
            steps = steps < 1 ? 1 : steps > 4 ? 4 : steps;
            last = t;
        } else {
            if (t < next) continue;
            steps = 0;
            while (t >= next && steps < 4) ++steps, next += period;
            if (t >= next) next = t + period;
        }
        while (steps--) leave |= game_step();
        present(mem + back * line, line, game_render());
        var[5] = back;
        long long f0 = now_us();
        ioctl_pan();
        long long f1 = now_us();
        if (pages == 2) back = back ? 0 : W;
        if (synced && probe < 30) {
            if (f1 - f0 > 2000) ++waited;
            if (++probe == 30 && waited < 3) synced = 0, next = now_us() + period;
        }
        int v = game_volume_request();
        if (v >= 0) { char tx[8]; snprintf(tx, sizeof tx, "%d", v); volume_file(tx); }
        int dirty;
        const game_save_t *s = game_save(&dirty);
        if (dirty) store(s);
    }
    int dirty;
    const game_save_t *s = game_save(&dirty);
    if (dirty) store(s);
    au.quit = 1;
    if (th) pthread_join(th, 0);
    if (au.pcm) snd_pcm_drop(au.pcm), snd_pcm_close(au.pcm);
    if (au.dac >= 0) { int one = 1; ioctl(au.dac, DAC_MUTE, &one); close(au.dac); }
    if (var[5] != y0) var[5] = y0, ioctl_pan();
    unlink(INPUT_SOCK);
    return 0;
}
