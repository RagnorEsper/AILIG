/* Optional local CPU-time probe. For AILIG_NATIVE_TEMP link bootstrap.o,
   linux_host.S compiled with -Dmain=reader_main, and scopes.c compiled
   with AILIG_NATIVE_TEMP. Compile without it for the independent C oracle. */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>

extern uint64_t ailig_module_main(uint64_t,uint64_t,uint64_t);
#include "sha256.h"

int main(void) {
    static char data[1u<<20];
    for (size_t i=0;i<sizeof data;i++) data[i]=(char)(unsigned char)i;
    char hex[65];
    clock_t start=clock();
    for (unsigned i=0;i<5;i++) sha256_hex(data,sizeof data,hex);
    printf("%s %.6f CPU seconds per MiB\n",hex,
           (double)(clock()-start)/CLOCKS_PER_SEC/5);
    return strcmp(hex,"fbbab289f7f94b25736c58be46a994c441fd02552cc6022352e3d86d2fab7c83")!=0;
}
