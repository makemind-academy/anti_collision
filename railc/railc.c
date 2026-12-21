/*
 * railc.c — a C stand-in for the rail controller of two overhead cranes.
 *
 * There is no hardware in this sample. This program plays the controller
 * and the two cranes that share one 30 m rail in a steel yard. Two
 * operators each watching their own hook do not see the other crane, and a
 * screen that shows both is looked at after the bang. So the rail
 * controller itself keeps the cranes 3.0 m apart. It stops a crane before
 * the step that would close the gap, and refuses a move towards the other
 * at that distance. A crane it has stopped stays stopped: when the other
 * moves away, nothing starts by itself. A crane moves 1.0 m per report,
 * and reports come every 0.3 s. Positions are in decimetres.
 *
 *   in:  a right | a left | a stop | b right | b left | b stop
 *   out: {"event":"crane A stopped by the controller at 17.0 m · 3.0 m from crane B"}
 *        {"a":170,"b":200,"ma":0,"mb":0}
 *
 * Build: cc -O2 -o railc railc.c
 */
#include <stdio.h>
#include <string.h>
#include <sys/select.h>

#define RAIL_DM 300
#define GAP_DM 30
#define STEP_DM 10

static int pos[2] = { 50, 200 }; /* crane A is always left of crane B */
static int dir[2];               /* -1 left, 0 stopped, +1 right */

/* Whether crane c may take one step in direction d, and if not, why. */
static int blocked(int c, int d) {
    int next = pos[c] + d * STEP_DM;
    if (next < 0 || next > RAIL_DM) return 1;
    if (c == 0 && d > 0 && pos[1] - next < GAP_DM) return 2;
    if (c == 1 && d < 0 && next - pos[0] < GAP_DM) return 2;
    return 0;
}

int main(void) {
    setvbuf(stdout, NULL, _IOLBF, 0);
    /* Unbuffered: a second command already sent must stay visible to select(). */
    setvbuf(stdin, NULL, _IONBF, 0);
    char line[32];
    for (;;) {
        fd_set fds;
        FD_ZERO(&fds);
        FD_SET(0, &fds);
        struct timeval tv = { 0, 300000 };
        if (select(1, &fds, NULL, NULL, &tv) > 0) {
            if (!fgets(line, sizeof line, stdin)) return 0;
            if ((line[0] != 'a' && line[0] != 'b') || line[1] != ' ') continue;
            int c = line[0] - 'a';
            char name = (char)('A' + c), other = (char)('B' - c);
            const char *arg = line + 2;
            if (strncmp(arg, "stop", 4) == 0) {
                if (dir[c]) {
                    dir[c] = 0;
                    printf("{\"event\":\"crane %c stopped at %d.%d m\"}\n", name, pos[c] / 10, pos[c] % 10);
                }
                continue;
            }
            int d = strncmp(arg, "right", 5) == 0 ? 1 : strncmp(arg, "left", 4) == 0 ? -1 : 0;
            if (!d) continue;
            int why = blocked(c, d);
            if (why == 2) {
                int gap = pos[1] - pos[0];
                printf("{\"event\":\"refused: crane %c is %d.%d m from crane %c · it cannot move towards it\"}\n", name,
                       gap / 10, gap % 10, other);
            } else if (why == 1) {
                printf("{\"event\":\"refused: crane %c is at the end of the rail\"}\n", name);
            } else {
                dir[c] = d;
                printf("{\"event\":\"crane %c moving %s\"}\n", name, d > 0 ? "right" : "left");
            }
            continue;
        }
        for (int c = 0; c < 2; c++) {
            if (!dir[c]) continue;
            char name = (char)('A' + c), other = (char)('B' - c);
            int why = blocked(c, dir[c]);
            if (!why) {
                pos[c] += dir[c] * STEP_DM;
                continue;
            }
            /* Stopped before the step, not after it. */
            dir[c] = 0;
            if (why == 2) {
                int gap = pos[1] - pos[0];
                printf("{\"event\":\"crane %c stopped by the controller at %d.%d m · %d.%d m from crane %c\"}\n", name,
                       pos[c] / 10, pos[c] % 10, gap / 10, gap % 10, other);
            } else {
                printf("{\"event\":\"crane %c stopped at the end of the rail · %d.%d m\"}\n", name, pos[c] / 10,
                       pos[c] % 10);
            }
        }
        printf("{\"a\":%d,\"b\":%d,\"ma\":%d,\"mb\":%d}\n", pos[0], pos[1], dir[0], dir[1]);
    }
}
