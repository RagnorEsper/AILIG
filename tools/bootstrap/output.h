#ifndef AILIG_BOOTSTRAP_OUTPUT_H
#define AILIG_BOOTSTRAP_OUTPUT_H
#include <stddef.h>
#include <stdint.h>

/* NULL requests validation only. A zeroed descriptor receives a heap
   allocation. Nonzero capacity lends a writable region (including the NUL)
   owned by the caller. Its contents are unspecified on failure. Never alias
   the input. Only success publishes a nonzero payload length. */
struct layout_output { char *data; size_t length, capacity; };
#if defined(__x86_64__)
_Static_assert(sizeof(struct layout_output)==24 && offsetof(struct layout_output,capacity)==16 &&
               offsetof(struct layout_output,length)==8, "linux_host.S output ABI");
#endif

void layout_output_release(struct layout_output *);
int layout_validate_tokens(const unsigned char *, uint32_t,
                           const unsigned char *, uint32_t, struct layout_output *);
int layout_process_cir(const char *, size_t, struct layout_output *);
int layout_freestanding_source(const char *, size_t, struct layout_output *);
#endif
