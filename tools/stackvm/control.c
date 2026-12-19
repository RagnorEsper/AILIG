#include <inttypes.h>
#include <stdio.h>

static uint64_t run(uint64_t code, unsigned n) {
    unsigned pc = 0, depth = 0, status = 6;
    uint8_t s[6];
    for (unsigned fuel = 32; fuel; --fuel) {
        if (pc >= n) {status = 5; break;}
        unsigned op = (code >> (pc * 8)) & 255;
        unsigned arg = op & 15;
        if (!op) {status = 1; break;}
        if (op >= 96 && op < 128) {
            if (arg >= n) {status = 5; break;}
            if (op < 112) {pc = arg; continue;}
            if (!depth) {status = 3; break;}
            pc = s[--depth] ? pc + 1 : arg;
            continue;
        }
        if (op >= 16 && op <= 31) {
            if (depth == 6) {status = 4; break;}
            s[depth++] = arg;
        } else if (op == 32 || op == 48) {
            if (!depth) {status = 3; break;}
            if (op == 32) --depth;
            else {
                if (depth == 6) {status = 4; break;}
                s[depth] = s[depth - 1];
                ++depth;
            }
        } else if (op == 64 || op == 80 || op == 128 || op == 144) {
            if (depth < 2) {status = 3; break;}
            unsigned b = s[depth-1], a = s[depth-2];
            if (op == 128) {s[depth-1] = a; s[depth-2] = b;}
            else {
                s[depth-2] = op == 64 ? a+b : op == 80 ? a-b : a*b;
                --depth;
            }
        } else {status = 2; break;}
        ++pc;
    }
    uint64_t stack = 1;
    for (unsigned i=0; i<depth; ++i) stack = stack*256+s[i];
    return ((uint64_t)status << 60) | ((uint64_t)pc << 56) | stack;
}

int main(void) {
    uint64_t code;
    unsigned n;
    while (scanf("%" SCNu64 " %u", &code, &n) == 2) {
        if (n > 8) return 2;
        printf("%" PRIu64 "\n", run(code,n));
    }
    return ferror(stdin);
}
