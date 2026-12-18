#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc == 1) {
        int packet = 0, c;
        while ((c = getchar()) != EOF) {
            if (c > 15) return 2;
            if ((packet & 15) == c && packet < 240) packet += 16;
            else {
                if (packet) putchar(packet);
                packet = 16 + c;
            }
        }
        if (packet) putchar(packet);
    } else {
        unsigned long long remaining = strtoull(argv[1], NULL, 10);
        int prior = -1, c;
        while ((c = getchar()) != EOF) {
            unsigned count = (unsigned)c / 16;
            if (!count || count > remaining || (prior >= 0 && prior < 240 &&
                (prior & 15) == (c & 15))) return 2;
            for (unsigned i = 0; i < count; i++) putchar(c & 15);
            remaining -= count;
            prior = c;
        }
        if (remaining) return 3;
    }
    return ferror(stdin) || ferror(stdout);
}
