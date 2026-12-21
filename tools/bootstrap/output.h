#ifndef AILIG_BOOTSTRAP_OUTPUT_H
#define AILIG_BOOTSTRAP_OUTPUT_H
#include <stddef.h>
#include <stdint.h>

/* Pass NULL for validation only, or a zero-initialized output. Success
   transfers one allocation to the caller. Length excludes the trailing NUL.
   Release before reuse. A failed call never transfers ownership. */
struct layout_output { char *data; size_t length; };
#if defined(__x86_64__)
_Static_assert(sizeof(struct layout_output)==16 &&
               offsetof(struct layout_output,length)==8, "linux_host.S output ABI");
#endif

void layout_output_release(struct layout_output *);
int layout_validate_tokens(const unsigned char *, uint32_t,
                           const unsigned char *, uint32_t, struct layout_output *);
int layout_process_cir(const char *, size_t, struct layout_output *);
int layout_freestanding_source(const char *, size_t, struct layout_output *);
#endif
