/*
 * app.c - Lab 11: arrow-key mini game for the vexpress-a9 target.
 *
 * The upstream version of this program uses ncurses. The toolchain used in this
 * work (arm-training-linux-musleabihf) has no ncurses in its sysroot and the
 * SD-card root filesystem does not ship libncurses, so the same gameplay is
 * implemented with termios raw mode + ANSI escape sequences, i.e. zero
 * external library dependencies beyond libc.
 *
 * Modes:
 *   app          interactive: arrow keys move the player, q quits
 *   app --demo   non-interactive: replays a built-in key script and prints
 *                every step; exits 0 when the score target is reached
 *
 * The program is deliberately split in small functions so the remote
 * debugging lab (Lab 12) can set breakpoints, step lines, inspect locals and
 * dump a backtrace.
 */
#define _DEFAULT_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <termios.h>
#include <time.h>

#define GRID_W 8
#define GRID_H 5
#define MAX_STEPS 40
#define WIN_SCORE 3

struct game {
	int px, py;      /* player position            */
	int tx, ty;      /* current target position    */
	int score;       /* targets collected          */
	int steps;       /* moves performed            */
	int quit;        /* set when the player quits  */
};

static struct termios saved_tio;
static int raw_mode_on = 0;

static void term_raw(int on)
{
	struct termios tio;

	if (!isatty(0))
		return;
	if (on) {
		if (tcgetattr(0, &saved_tio) < 0)
			return;
		tio = saved_tio;
		tio.c_lflag &= ~(ICANON | ECHO);
		tio.c_cc[VMIN] = 1;
		tio.c_cc[VTIME] = 0;
		tcsetattr(0, TCSANOW, &tio);
		raw_mode_on = 1;
	} else if (raw_mode_on) {
		tcsetattr(0, TCSANOW, &saved_tio);
		raw_mode_on = 0;
	}
}

/* Return 'U','D','L','R','Q' or 0 on end of input. */
static int read_key(void)
{
	int c;
	unsigned char seq[16];

	c = getchar();
	if (c == EOF)
		return 0;
	if (c != 27) {
		if (c == 'q' || c == 'Q')
			return 'Q';
		return 0;
	}
	/* escape sequence: ESC [ A/B/C/D */
	if (getchar() != '[')
		return 0;
	c = getchar();
	switch (c) {
	case 'A': return 'U';
	case 'B': return 'D';
	case 'C': return 'R';
	case 'D': return 'L';
	default:  return 0;
	}
	(void)seq;
}

static void place_target(struct game *g)
{
	do {
		g->tx = rand() % GRID_W;
		g->ty = rand() % GRID_H;
	} while (g->tx == g->px && g->ty == g->py);
}

static int move_player(struct game *g, int dir)
{
	int nx = g->px, ny = g->py;
	int hit = 0;

	switch (dir) {
	case 'U': ny--; break;
	case 'D': ny++; break;
	case 'L': nx--; break;
	case 'R': nx++; break;
	default: return 0;
	}
	if (nx < 0 || nx >= GRID_W || ny < 0 || ny >= GRID_H)
		return 0;
	g->px = nx;
	g->py = ny;
	g->steps++;
	if (g->px == g->tx && g->py == g->ty) {
		g->score++;
		hit = 1;
		place_target(g);
	}
	return hit;
}

static void render(const struct game *g)
{
	int x, y;

	printf("\033[H\033[J");
	printf("lab11 mini-game  score=%d/%d steps=%d/%d\n",
	       g->score, WIN_SCORE, g->steps, MAX_STEPS);
	printf("+");
	for (x = 0; x < GRID_W; x++)
		printf("-");
	printf("+\n");
	for (y = 0; y < GRID_H; y++) {
		printf("|");
		for (x = 0; x < GRID_W; x++) {
			if (x == g->px && y == g->py)
				printf("@");
			else if (x == g->tx && y == g->ty)
				printf("*");
			else
				printf(" ");
		}
		printf("|\n");
	}
	printf("+");
	for (x = 0; x < GRID_W; x++)
		printf("-");
	printf("+\n");
	printf("arrows=move  q=quit\n");
	fflush(stdout);
}

static int run_interactive(void)
{
	struct game g;
	int key, hit;

	memset(&g, 0, sizeof(g));
	g.px = GRID_W / 2;
	g.py = GRID_H / 2;
	place_target(&g);

	term_raw(1);
	render(&g);
	while (!g.quit) {
		key = read_key();
		if (!key)
			break;
		if (key == 'Q') {
			g.quit = 1;
			break;
		}
		hit = move_player(&g, key);
		render(&g);
		if (hit)
			printf("target collected\n");
		if (g.score >= WIN_SCORE)
			break;
	}
	term_raw(0);
	printf("\nfinal score=%d steps=%d\n", g.score, g.steps);
	return g.score >= WIN_SCORE ? 0 : 1;
}

static int run_demo(void)
{
	/* built-in key script: enough moves to collect WIN_SCORE targets */
	static const char script[] = "RRDDLLUU";
	struct game g;
	size_t i;
	int hit;

	memset(&g, 0, sizeof(g));
	srand(1234);
	g.px = GRID_W / 2;
	g.py = GRID_H / 2;
	place_target(&g);

	printf("demo mode: target=(%d,%d) player=(%d,%d)\n",
	       g.tx, g.ty, g.px, g.py);
	for (i = 0; i < sizeof(script) - 1; i++) {
		hit = move_player(&g, script[i]);
		printf("key=%c player=(%d,%d) target=(%d,%d) score=%d steps=%d hit=%d\n",
		       script[i], g.px, g.py, g.tx, g.ty, g.score, g.steps, hit);
		if (g.score >= WIN_SCORE)
			break;
	}
	printf("demo done: score=%d steps=%d\n", g.score, g.steps);
	return (g.score > 0) ? 0 : 2;
}

int main(int argc, char **argv)
{
	if (argc > 1 && strcmp(argv[1], "--demo") == 0)
		return run_demo();
	return run_interactive();
}