#ifndef AILIG_STORAGE_ABI_H
#define AILIG_STORAGE_ABI_H
#include <stdint.h>

enum { AILIG_SLOT_COUNT = 258 };
/* Stage zero alone needs direct accesses to compile the replacements.
   Every later reader links the generated memory functions. Cell read is
   observationally const; each call uses only the borrowed scalar cell. */
#ifdef AILIG_SEED_STORAGE
static inline uint64_t ailig_slot_read(uint64_t *slots,uint64_t index) { return slots[index]; }
static inline uint64_t ailig_slot_write(uint64_t *slots,uint64_t index,uint64_t value) { return slots[index]=value; }
static inline uint64_t ailig_cell_read(const uint64_t *cell,uint64_t unused) { (void)unused; return *cell; }
static inline uint64_t ailig_cell_write(uint64_t *cell,uint64_t value) { return *cell=value; }
static inline uint64_t ailig_cell_replace(uint64_t *cell,uint64_t value) { uint64_t old=*cell; if (old!=value) *cell=value; return old; }
static inline uint64_t ailig_cell_mark(uint64_t *cell,uint64_t *count,uint64_t value) { if (*cell!=value) {*cell=value; ++*count;} return *count; }
static inline uint64_t ailig_cell_start(uint64_t *block,uint64_t *function,uint64_t row) { *block=row; *function=row; return row; }
static inline uint64_t ailig_cell_copy(uint64_t *dst,const uint64_t *src) { return *dst=*src; }
static inline uint64_t ailig_cell_add(uint64_t *cell,uint64_t delta) { return *cell+=delta; }
static inline uint8_t ailig_cell8_read(const uint8_t *cell,uint8_t unused) { (void)unused; return *cell; }
static inline uint8_t ailig_cell8_write(uint8_t *cell,uint8_t value) { return *cell=value; }
static inline uint32_t ailig_cell32_read(const uint32_t *cell,uint32_t unused) { (void)unused; return *cell; }
static inline uint32_t ailig_cell32_write(uint32_t *cell,uint32_t value) { return *cell=value; }
static inline uint64_t ailig_word_read(const uint8_t *p,uint64_t unused) {
    (void)unused; uint64_t word=0;
    for (unsigned i=0;i<4;i++) word|=(uint64_t)p[i]<<(8*i);
    return word;
}
static inline uint64_t ailig_word_read8(const uint8_t *p,uint64_t unused) {
    (void)unused; uint64_t word=0;
    for (unsigned i=0;i<8;i++) word|=(uint64_t)p[i]<<(8*i);
    return word;
}
static inline uint64_t ailig_span_read(const uint8_t *p,uint64_t n,uint64_t i) {
    if (i>=n || !p || (uintptr_t)p>UINTPTR_MAX-(n-1)) __builtin_trap();
    return p[i];
}
static inline uint64_t ailig_span_write(uint8_t *p,uint64_t n,uint64_t i,uint64_t v) {
    if (i>=n || !p || (uintptr_t)p>UINTPTR_MAX-(n-1)) __builtin_trap();
    return p[i]=(uint8_t)v;
}
#else
extern uint64_t ailig_span_read(const uint8_t *,uint64_t,uint64_t);
extern uint64_t ailig_span_write(uint8_t *,uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_word_read(const uint8_t *,uint64_t);
extern uint64_t ailig_word_read8(const uint8_t *,uint64_t);
extern uint64_t ailig_slot_read(uint64_t *,uint64_t);
extern uint64_t ailig_slot_write(uint64_t *,uint64_t,uint64_t);
extern uint64_t ailig_cell_read(const uint64_t *,uint64_t);
extern uint64_t ailig_cell_write(uint64_t *,uint64_t);
extern uint64_t ailig_cell_replace(uint64_t *,uint64_t);
extern uint64_t ailig_cell_mark(uint64_t *,uint64_t *,uint64_t);
extern uint64_t ailig_cell_start(uint64_t *,uint64_t *,uint64_t);
extern uint64_t ailig_cell_copy(uint64_t *,const uint64_t *);
extern uint64_t ailig_cell_add(uint64_t *,uint64_t);
extern uint8_t ailig_cell8_read(const uint8_t *,uint8_t);
extern uint8_t ailig_cell8_write(uint8_t *,uint8_t);
extern uint32_t ailig_cell32_read(const uint32_t *,uint32_t);
extern uint32_t ailig_cell32_write(uint32_t *,uint32_t);
#endif
#endif
