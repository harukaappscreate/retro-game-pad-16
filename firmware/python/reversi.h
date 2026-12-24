// The rules and the search of app/reversi.py in C, move for move the same.
// A side is a 64-bit number, square = y * 8 + x.
// Copyright (c) 2026 haruka_apps. MIT License.
#include <stdbool.h>
#include <stdint.h>

#define NO_A 0xFEFEFEFEFEFEFEFEull
#define NO_H 0x7F7F7F7F7F7F7F7Full
#define CORNER 0x8100000000000081ull
#define XSQ 0x0042000000004200ull
#define CSQ 0x4281000000008142ull
#define EDGE 0x3C0081818181003Cull
#define REST (~(CORNER | XSQ | CSQ | EDGE))

static int count64(uint64_t b) {
    int n = 0;
    for (; b; b &= b - 1) n++;
    return n;
}

static uint64_t rv_legal(uint64_t p, uint64_t o) {
    static const uint8_t by[4] = { 1, 8, 9, 7 };
    static const uint64_t up[4] = { NO_A, ~0ull, NO_A, NO_H }, down[4] = { NO_H, ~0ull, NO_H, NO_A };
    uint64_t free = ~(p | o), out = 0;
    for (int k = 0; k < 4; k++) {
        int s = by[k];
        uint64_t x = p << s & up[k] & o, y = p >> s & down[k] & o;
        for (int i = 0; i < 5; i++) x |= x << s & up[k] & o, y |= y >> s & down[k] & o;
        out |= (x << s & up[k] & free) | (y >> s & down[k] & free);
    }
    return out;
}

static uint64_t rv_flips(uint64_t p, uint64_t o, int q) {
    static const uint8_t by[4] = { 1, 8, 9, 7 };
    static const uint64_t up[4] = { NO_A, ~0ull, NO_A, NO_H }, down[4] = { NO_H, ~0ull, NO_H, NO_A };
    uint64_t bit = 1ull << q, out = 0;
    for (int k = 0; k < 4; k++) {
        int s = by[k];
        uint64_t run = 0, x = bit << s & up[k];
        for (; x & o; x = x << s & up[k]) run |= x;
        if (x & p) out |= run;
        run = 0, x = bit >> s & down[k];
        for (; x & o; x = x >> s & down[k]) run |= x;
        if (x & p) out |= run;
    }
    return out;
}

// style: 0 plain, 1 luna, 2 natsume, 3 seira
static int rv_value(uint64_t p, uint64_t o, int style) {
#define DIFF(what) (count64(p & (what)) - count64(o & (what)))
    int v = 90 * DIFF(CORNER) - 28 * DIFF(XSQ) - 9 * DIFF(CSQ), all = DIFF(~0ull);
    if (style == 1) return (v >> 1) + 3 * all;
    int moves = count64(rv_legal(p, o)) - count64(rv_legal(o, p));
    if (style == 2) return v + 9 * DIFF(EDGE) + 2 * moves;
    return v + (style == 3 ? 11 : 8) * moves + 3 * DIFF(EDGE) - all;
#undef DIFF
}

static int rv_search(uint64_t p, uint64_t o, int depth, int a, int b, bool end, int style) {
    uint64_t moves = rv_legal(p, o);
    if (!moves) {
        if (rv_legal(o, p)) return -rv_search(o, p, depth, -b, -a, end, style);
        int n = count64(p) - count64(o);
        return 100 * n + (n > 0 ? 5000 : n < 0 ? -5000 : 0);
    }
    if (depth <= 0 && !end) return rv_value(p, o, style);
    static const uint64_t order[5] = { CORNER, EDGE, REST, CSQ, XSQ };  // the promising ones first
    int best = -99999;
    for (int k = 0; k < 5; k++) {
        for (uint64_t m = moves & order[k]; m; m &= m - 1) {
            int q = __builtin_ctzll(m);
            uint64_t f = rv_flips(p, o, q);
            int v = -rv_search(o & ~f, p | f | 1ull << q, depth - 1, -b, -a, end, style);
            if (v > best) {
                best = v;
                if (v > a) {
                    a = v;
                    if (a >= b) return best;
                }
            }
        }
    }
    return best;
}
