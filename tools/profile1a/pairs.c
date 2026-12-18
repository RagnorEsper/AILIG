#define _GNU_SOURCE
#include <inttypes.h>
#include <stdlib.h>
#include <stdio.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

extern uint64_t ailig_entry(uint64_t, uint64_t);
extern uint64_t BATCH(const uint64_t *, uint64_t, uint64_t);

static uint64_t scalar(const uint64_t *words, uint64_t state) {
    uint64_t sum = 0;
    for (unsigned i = 0; i < N; ++i) {
        state = ailig_entry(words[i], RESET ? 0 : state);
        sum = sum * 257 + state;
    }
    return sum;
}

static uint64_t now(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) exit(3);
    return (uint64_t)ts.tv_sec * 1000000000 + ts.tv_nsec;
}

int main(int argc, char **argv) {
    if (argc != N + 3) return 2;
    long size = sysconf(_SC_PAGESIZE);
    if (size < 8 * N) return 3;
    char *base = mmap(NULL, 3 * size, PROT_NONE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (base == MAP_FAILED) return 4;
    uint64_t init = strtoull(argv[1], NULL, 10), expected = strtoull(argv[2], NULL, 10);
    uint64_t *words = NULL;
    for (unsigned side = 0; side < 2; ++side) {
        if (mprotect(base + size, size, PROT_READ | PROT_WRITE)) return 5;
        words = (uint64_t *)(base + size + side * (size - 8 * N));
        for (unsigned i = 0; i < N; ++i) words[i] = strtoull(argv[i+3], NULL, 10);
        if (mprotect(base + size, size, PROT_READ)) return 6;
        if (scalar(words, init) != expected || BATCH(words, init, N) != expected) return 7;
    }
    for (unsigned pair = 0; pair < 12; ++pair) {
        uint64_t elapsed[2];
        for (unsigned slot = 0; slot < 2; ++slot) {
            unsigned batch = slot ^ (pair & 1);
            uint64_t start = now();
            for (unsigned i = 0; i < 32768 / N; ++i) {
                uint64_t actual = batch ? BATCH(words, init, N) : scalar(words, init);
                if (actual != expected) return 8;
            }
            elapsed[batch] = now() - start;
        }
        printf("%" PRIu64 " %" PRIu64 "\n", elapsed[0], elapsed[1]);
    }
    return 0;
}
