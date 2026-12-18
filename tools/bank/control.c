#include <inttypes.h>
#include <stdio.h>

static uint64_t apply(const uint64_t *v) {
    uint64_t version = v[0], batch = v[1], key = v[4], mode = v[6], state = v[8];
    uint64_t cell = key < 8 ? (state >> (8 * key)) & 255 : 256;
    if (mode == 1) return cell;
    if (mode || (version >= 5 && v[2])) return state;
    uint64_t mask = version >= 3 ? v[5] & 255 : 255;
    if (version >= 2 && (key >= 8 || ((cell ^ v[3]) & mask))) return state;
    uint64_t result = state;
    for (int i = 0; i < 8; ++i, batch >>= 8) {
        unsigned shift = (batch & 7) * 8;
        uint64_t value = (batch >> 3) & 31;
        if (value == 31) value = ((result >> shift) + 1) & 255;
        result = (result & ~(UINT64_C(255) << shift)) | (value << shift);
    }
    uint64_t total = 0;
    for (uint64_t word = result; word; word >>= 8) total += word & 255;
    return version >= 4 && total > v[7] ? state : result;
}

int main(void) {
    uint64_t v[9];
    while (scanf("%" SCNu64, &v[0]) == 1) {
        for (int i = 1; i < 9; i++)
            if (scanf("%" SCNu64, &v[i]) != 1) return 2;
        printf("%" PRIu64 "\n", apply(v));
    }
    return ferror(stdin) ? 1 : 0;
}
