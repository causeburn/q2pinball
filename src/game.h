/* Q2 Pinball: the game, apart from the device (q2.c) and the PC test harness (host.c). */
#ifndef Q2PINBALL_GAME_H
#define Q2PINBALL_GAME_H
#define GW 375 /* the 375 x 320 landscape view */
#define GH 320
/* the Q2's keys as its input socket names them */
#define KEY_RETURN 170
#define KEY_PLAY 171
#define KEY_CENTRE 218
#define KEY_PREV 222
#define KEY_NEXT 223

#define SAVE_MAGIC 0x51325042u /* "Q2PB" */
#define HISCORES 5
enum { INFERNO, HEAVEN, CANADA, CYBER, BOARDS };
typedef struct { unsigned score; char name[4]; } hiscore_t;
typedef struct { unsigned magic; hiscore_t hi[HISCORES]; unsigned check; } game_save_t;

void game_init(const game_save_t *loaded, unsigned seed);
void game_input(const char *message);  /* one datagram: "k d 218", "w -12", "v 40 55" */
int game_step(void);                   /* one 1/60 s frame; non-zero: leave */
const unsigned *game_render(void);     /* GW x GH, row-major, 0x00RRGGBB */
const game_save_t *game_save(int *dirty);
int game_volume_request(void);         /* a level (0-100) to write to the volume file, or -1 */

/* sound: called from the audio thread, 48 kHz stereo S16 */
void game_set_music(int board, const short *pcm, int frames); /* 24 kHz stereo, looped */
void game_set_gain(const char *arg);               /* the output's soft volume: "NN", "hNN" or 0 */
void game_mix(short *out, int frames);

/* the test harness's helpers */
void game_bot(void);
int game_state_id(void);
int game_select_id(void);
unsigned game_score(void);
float game_play_seconds(void);
void game_debug_shapes(void); /* draws the collision shapes over the last render */
void game_cheat(int what, int value);
int game_ball(int i, float *xy);
#endif
