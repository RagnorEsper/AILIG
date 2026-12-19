#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static uint64_t number(uint64_t text) {
    return ((text & 255) - 48) * 10 + ((text >> 8) & 255) - 48;
}

static uint64_t run(const char *task, uint64_t word, uint64_t state) {
    if (!strcmp(task, "expr")) {
        state += number(word);
        for (unsigned shift = 16; shift <= 40; shift += 24) {
            uint64_t right = number(word >> (shift + 8));
            switch ((word >> shift) & 255) {
                case '+': state += right; break;
                case '-': state -= right; break;
                default: state *= right;
            }
        }
        return state;
    }
    for (unsigned i = 0; i < 8; ++i, word >>= 8) {
        uint64_t byte = word & 255;
        if (!strcmp(task, "vm")) {
            uint64_t operand = byte >> 2;
            switch (byte & 3) {
                case 0: state += operand; break;
                case 1: state ^= operand; break;
                case 2: state *= operand; break;
                default: state -= operand;
            }
        } else if (!strcmp(task, "rle")) {
            state = (state & 15) == byte ? state + 16 : (state << 8) | 16 | byte;
        } else if (!strcmp(task, "store")) {
            unsigned offset = (byte & 7) * 8;
            uint64_t value = byte >> 3;
            if (value == 31) value = ((state >> offset) + 1) & 255;
            state = (state & ~(UINT64_C(255) << offset)) | (value << offset);
        } else {
            exit(2);
        }
    }
    return state;
}

int main(int argc, char **argv) {
    if (argc < 4) return 2;
    uint64_t state = strtoull(argv[2], NULL, 10), checksum = 0;
    for (int i = 3; i < argc; ++i) {
        uint64_t word = strtoull(argv[i], NULL, 10);
        state = run(argv[1], word, !strcmp(argv[1], "rle") ? 0 : state);
        checksum = checksum * 257 + state;
    }
    printf("%" PRIu64 "\n", checksum);
    return 0;
}
