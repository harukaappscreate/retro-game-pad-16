// `_pad16`: the parts of RETRO GAME PAD 16 for Python (rom/dsp.py and
// app/pad16.py use it). The work is done in firmware/src/board.rs.
// Copyright (c) 2026 haruka_apps. MIT License.
#include <stdlib.h>
#include <string.h>
#include "py/runtime.h"
#include "py/objint.h"
#include "py/objlist.h"
#include "reversi.h"

// firmware/src/engine.rs: Hit
typedef struct { uint8_t slot, mono; float gain; uint32_t step; } hit_t;
#define SLOTS 64
#define HITS 24
#define POINTS 80

uint32_t pad16_present(void);
void pad16_poll(int32_t *out);
void pad16_lights(const uint32_t *colours);
uint32_t pad16_power(int32_t *cells, int32_t *degrees);
void pad16_sample(uint32_t slot, const int16_t *data, uint32_t len);
uint32_t pad16_length(uint32_t slot);
uint32_t pad16_line(int16_t *line);
uint32_t pad16_pitch(int32_t semitones);
void pad16_play(const hit_t *h);
void pad16_arm(const hit_t *hits);
void pad16_start(void);
void pad16_stop(void);
bool pad16_step(uint32_t n, uint32_t len, const hit_t *hits, uint32_t count);
bool pad16_where(uint32_t *n, uint32_t *pos);
void pad16_tone(int32_t v);
void pad16_level(float level, float echo, uint32_t delay);
void pad16_wave(uint32_t n, int8_t *out);
void pad16_mic(uint32_t what, int16_t *to);
uint32_t pad16_mic_most(void);
uint32_t pad16_mic_level(void);
uint32_t pad16_mic_trim(int16_t *data, uint32_t *from);

// Memory of the 16 recorded sounds, of the 48 others if they had to be copied,
// and of the recording that is going on. (Not Python's: core 1 reads it.)
static int16_t *s_recorded[16], *s_copy, *s_take;

static void *want(size_t n) {
    void *p = malloc(n);
    if (!p) mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("no memory for sound"));
    return p;
}

static uint32_t slot_of(mp_obj_t o) {
    mp_int_t n = mp_obj_get_int(o);
    if (n < 0 || n >= SLOTS) mp_raise_ValueError(MP_ERROR_TEXT("sound"));
    return n;
}

static mp_obj_t p_present(void) { return mp_obj_new_bool((pad16_present() & 7) == 7); }
static MP_DEFINE_CONST_FUN_OBJ_0(p_present_obj, p_present);

static mp_obj_t p_poll(void) {
    int32_t v[7];
    mp_obj_t o[7];
    pad16_poll(v);
    for (int i = 0; i < 7; i++) o[i] = mp_obj_new_int(v[i]);
    return mp_obj_new_tuple(7, o);
}
static MP_DEFINE_CONST_FUN_OBJ_0(p_poll_obj, p_poll);

static mp_obj_t p_lights(mp_obj_t list) {
    mp_obj_t *o;
    mp_obj_get_array_fixed_n(list, 16, &o);
    uint32_t c[16];
    for (int i = 0; i < 16; i++) c[i] = mp_obj_get_int(o[i]) & 0xFFFFFF;
    pad16_lights(c);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(p_lights_obj, p_lights);

// (0 good, 1 mixed cells, 2 low, 3 empty, 4 hot; degrees; mV of the four cells)
static mp_obj_t p_power(void) {
    int32_t v[6];
    v[0] = pad16_power(&v[2], &v[1]);
    mp_obj_t o[6];
    for (int i = 0; i < 6; i++) o[i] = mp_obj_new_int(v[i]);
    return mp_obj_new_tuple(6, o);
}
static MP_DEFINE_CONST_FUN_OBJ_0(p_power_obj, p_power);

// sounds.bin: a table of 48 x (offset, length), then the samples.
static mp_obj_t p_load(mp_obj_t data) {
    mp_buffer_info_t b;
    mp_get_buffer_raise(data, &b, MP_BUFFER_READ);
    uint32_t table[96];
    if (b.len < sizeof table) mp_raise_ValueError(MP_ERROR_TEXT("sounds"));
    memcpy(table, b.buf, sizeof table);
    const uint8_t *from = b.buf;
    // Samples must be on even places, and stay: a file in the flash does, what
    // Python has read into its memory does not.
    if ((uintptr_t)from & 1 || mp_obj_is_type(data, &mp_type_bytes)) {
        if (!s_copy) memcpy(s_copy = want(b.len), from, b.len);
        from = (const uint8_t *)s_copy;
    }
    for (int i = 0; i < 48; i++) {
        uint32_t at = table[i * 2], n = table[i * 2 + 1];
        if ((at & 1) || at > b.len || n > (b.len - at) / 2) mp_raise_ValueError(MP_ERROR_TEXT("sounds"));
        pad16_sample(i, (const int16_t *)(from + at), n);
    }
    uint32_t n = pad16_line(NULL);
    if (n) pad16_line(want(n * 2));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(p_load_obj, p_load);

static mp_obj_t p_length(mp_obj_t slot, mp_obj_t semitones) {
    uint64_t n = (uint64_t)pad16_length(slot_of(slot)) << 16;
    return mp_obj_new_int(n / pad16_pitch(mp_obj_get_int(semitones)));
}
static MP_DEFINE_CONST_FUN_OBJ_2(p_length_obj, p_length);

static mp_obj_t p_play(size_t n, const mp_obj_t *a) {
    hit_t h = { slot_of(a[0]), mp_obj_is_true(a[3]) ? 2 : 0, mp_obj_get_float(a[2]), pad16_pitch(mp_obj_get_int(a[1])) };
    pad16_play(&h);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(p_play_obj, 4, 4, p_play);

// For each pad: (slot, semitones, mono) or None.
static mp_obj_t p_arm(mp_obj_t list) {
    mp_obj_t *o, *k;
    mp_obj_get_array_fixed_n(list, 16, &o);
    hit_t h[16];
    for (int i = 0; i < 16; i++) {
        h[i] = (hit_t){ 255, 0, 1.0f, 65536 };
        if (o[i] == mp_const_none) continue;
        mp_obj_get_array_fixed_n(o[i], 3, &k);
        h[i].slot = slot_of(k[0]);
        h[i].step = pad16_pitch(mp_obj_get_int(k[1]));
        h[i].mono = mp_obj_is_true(k[2]) ? 2 : 0;
    }
    pad16_arm(h);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(p_arm_obj, p_arm);

static mp_obj_t p_start(void) { pad16_start(); return mp_const_none; }
static MP_DEFINE_CONST_FUN_OBJ_0(p_start_obj, p_start);
static mp_obj_t p_stop(void) { pad16_stop(); return mp_const_none; }
static MP_DEFINE_CONST_FUN_OBJ_0(p_stop_obj, p_stop);

// Step n: its length in samples, [(slot, semitones, gain, mono), ...]
static mp_obj_t p_step(mp_obj_t n, mp_obj_t len, mp_obj_t list) {
    size_t count;
    mp_obj_t *o, *k;
    mp_obj_get_array(list, &count, &o);
    if (count > HITS) count = HITS;
    hit_t h[HITS];
    for (size_t i = 0; i < count; i++) {
        mp_obj_get_array_fixed_n(o[i], 4, &k);
        h[i] = (hit_t){ slot_of(k[0]), mp_obj_is_true(k[3]), mp_obj_get_float(k[2]), pad16_pitch(mp_obj_get_int(k[1])) };
    }
    return mp_obj_new_bool(pad16_step(mp_obj_get_int(n), mp_obj_get_int(len), h, count));
}
static MP_DEFINE_CONST_FUN_OBJ_3(p_step_obj, p_step);

static mp_obj_t p_where(void) {
    uint32_t n, pos;
    if (!pad16_where(&n, &pos)) return mp_const_none;
    mp_obj_t o[2] = { mp_obj_new_int(n), mp_obj_new_int(pos) };
    return mp_obj_new_tuple(2, o);
}
static MP_DEFINE_CONST_FUN_OBJ_0(p_where_obj, p_where);

static mp_obj_t p_tone(mp_obj_t v) { pad16_tone(mp_obj_get_int(v)); return mp_const_none; }
static MP_DEFINE_CONST_FUN_OBJ_1(p_tone_obj, p_tone);

static mp_obj_t p_level(mp_obj_t level, mp_obj_t echo, mp_obj_t delay) {
    pad16_level(mp_obj_get_float(level), mp_obj_get_float(echo), mp_obj_get_int(delay));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_3(p_level_obj, p_level);

static mp_obj_t p_wave(mp_obj_t n) {
    int8_t w[POINTS];
    pad16_wave(mp_obj_get_int(n), w);
    mp_obj_t list = mp_obj_new_list(POINTS, NULL);
    for (int i = 0; i < POINTS; i++) mp_obj_list_store(list, MP_OBJ_NEW_SMALL_INT(i), mp_obj_new_float(w[i] / 127.0f));
    return list;
}
static MP_DEFINE_CONST_FUN_OBJ_1(p_wave_obj, p_wave);

// 0 off, 1 listen, 2 record from now on.
static mp_obj_t p_mic(mp_obj_t what) {
    mp_int_t w = mp_obj_get_int(what);
    if (w && !s_take) s_take = want(pad16_mic_most() * 2);
    pad16_mic(w, s_take);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(p_mic_obj, p_mic);

static mp_obj_t p_mic_level(void) { return mp_obj_new_float(pad16_mic_level() / 32768.0f); }
static MP_DEFINE_CONST_FUN_OBJ_0(p_mic_level_obj, p_mic_level);

static void forget(uint32_t slot) {
    pad16_sample(slot, NULL, 0);
    if (slot >= 48) {
        free(s_recorded[slot - 48]);
        s_recorded[slot - 48] = NULL;
    }
}

// What was recorded becomes a sound; False if it was silent.
static mp_obj_t p_mic_keep(mp_obj_t where) {
    uint32_t slot = slot_of(where), from = 0;
    if (slot < 48 || !s_take) return mp_const_false;
    uint32_t n = pad16_mic_trim(s_take, &from);
    if (!n) return mp_const_false;
    forget(slot);
    int16_t *p = want(n * 2);
    memcpy(p, s_take + from, n * 2);
    pad16_sample(slot, s_recorded[slot - 48] = p, n);
    return mp_const_true;
}
static MP_DEFINE_CONST_FUN_OBJ_1(p_mic_keep_obj, p_mic_keep);

static mp_obj_t p_drop(mp_obj_t slot) { forget(slot_of(slot)); return mp_const_none; }
static MP_DEFINE_CONST_FUN_OBJ_1(p_drop_obj, p_drop);

// A program has ended: all is quiet and dark, and the memory is free again.
static mp_obj_t p_leave(void) {
    uint32_t dark[16] = { 0 };
    hit_t none[16];
    for (int i = 0; i < 16; i++) none[i] = (hit_t){ 255, 0, 0, 65536 };
    pad16_arm(none);
    pad16_stop();
    pad16_mic(0, NULL);
    pad16_tone(0);
    pad16_level(1.0f, 0.0f, 1);
    for (int i = 0; i < SLOTS; i++) forget(i);
    free(s_copy);
    free(s_take);
    s_copy = s_take = NULL;
    pad16_lights(dark);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(p_leave_obj, p_leave);

// For GAL REVERSI TWILIGHT: Python's numbers of 64 bits are slow here.
static uint64_t board_of(mp_obj_t o) {
    uint64_t v = 0;
    if (mp_obj_is_small_int(o)) return MP_OBJ_SMALL_INT_VALUE(o);
    mp_obj_int_to_bytes(o, 8, (byte *)&v, false, false, false);
    return v;
}
static mp_obj_t p_rv_legal(mp_obj_t p, mp_obj_t o) { return mp_obj_new_int_from_ull(rv_legal(board_of(p), board_of(o))); }
static MP_DEFINE_CONST_FUN_OBJ_2(p_rv_legal_obj, p_rv_legal);
static mp_obj_t p_rv_flips(mp_obj_t p, mp_obj_t o, mp_obj_t q) {
    return mp_obj_new_int_from_ull(rv_flips(board_of(p), board_of(o), mp_obj_get_int(q) & 63));
}
static MP_DEFINE_CONST_FUN_OBJ_3(p_rv_flips_obj, p_rv_flips);
// (p, o, depth, a, b, end, style)
static mp_obj_t p_rv_search(size_t n, const mp_obj_t *a) {
    return mp_obj_new_int(rv_search(board_of(a[0]), board_of(a[1]), mp_obj_get_int(a[2]), mp_obj_get_int(a[3]),
                                    mp_obj_get_int(a[4]), mp_obj_is_true(a[5]), mp_obj_get_int(a[6])));
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(p_rv_search_obj, 7, 7, p_rv_search);

static const mp_rom_map_elem_t table[] = {
    { MP_ROM_QSTR(MP_QSTR_reversi_legal), MP_ROM_PTR(&p_rv_legal_obj) },
    { MP_ROM_QSTR(MP_QSTR_reversi_flips), MP_ROM_PTR(&p_rv_flips_obj) },
    { MP_ROM_QSTR(MP_QSTR_reversi_search), MP_ROM_PTR(&p_rv_search_obj) },
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR__pad16) },
    { MP_ROM_QSTR(MP_QSTR_present), MP_ROM_PTR(&p_present_obj) },
    { MP_ROM_QSTR(MP_QSTR_poll), MP_ROM_PTR(&p_poll_obj) },
    { MP_ROM_QSTR(MP_QSTR_lights), MP_ROM_PTR(&p_lights_obj) },
    { MP_ROM_QSTR(MP_QSTR_power), MP_ROM_PTR(&p_power_obj) },
    { MP_ROM_QSTR(MP_QSTR_load), MP_ROM_PTR(&p_load_obj) },
    { MP_ROM_QSTR(MP_QSTR_length), MP_ROM_PTR(&p_length_obj) },
    { MP_ROM_QSTR(MP_QSTR_play), MP_ROM_PTR(&p_play_obj) },
    { MP_ROM_QSTR(MP_QSTR_arm), MP_ROM_PTR(&p_arm_obj) },
    { MP_ROM_QSTR(MP_QSTR_start), MP_ROM_PTR(&p_start_obj) },
    { MP_ROM_QSTR(MP_QSTR_stop), MP_ROM_PTR(&p_stop_obj) },
    { MP_ROM_QSTR(MP_QSTR_step), MP_ROM_PTR(&p_step_obj) },
    { MP_ROM_QSTR(MP_QSTR_where), MP_ROM_PTR(&p_where_obj) },
    { MP_ROM_QSTR(MP_QSTR_tone), MP_ROM_PTR(&p_tone_obj) },
    { MP_ROM_QSTR(MP_QSTR_level), MP_ROM_PTR(&p_level_obj) },
    { MP_ROM_QSTR(MP_QSTR_wave), MP_ROM_PTR(&p_wave_obj) },
    { MP_ROM_QSTR(MP_QSTR_mic), MP_ROM_PTR(&p_mic_obj) },
    { MP_ROM_QSTR(MP_QSTR_mic_level), MP_ROM_PTR(&p_mic_level_obj) },
    { MP_ROM_QSTR(MP_QSTR_mic_keep), MP_ROM_PTR(&p_mic_keep_obj) },
    { MP_ROM_QSTR(MP_QSTR_drop), MP_ROM_PTR(&p_drop_obj) },
    { MP_ROM_QSTR(MP_QSTR_leave), MP_ROM_PTR(&p_leave_obj) },
};
static MP_DEFINE_CONST_DICT(globals, table);
const mp_obj_module_t pad16_module = { .base = { &mp_type_module }, .globals = (mp_obj_dict_t *)&globals };
MP_REGISTER_MODULE(MP_QSTR__pad16, pad16_module);
