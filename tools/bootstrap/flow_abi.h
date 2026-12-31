/* System V AMD64. Callbacks belong to the trusted embedding host. */
#ifndef AILIG_FLOW_ABI_H
#define AILIG_FLOW_ABI_H
#include <stdint.h>

/* Check the approved digest and the import in sorted name order.
   Only return 0 after committing and validating the effect receipt. */
typedef int (*ailig_dispatch)(void *context, const char *program_sha256,
                              unsigned import_index, uint64_t *result);

/* 0 success, 1 base error or null output, 2 missing/failed dispatch.
   Output is written only on success. */
int ailig_flow(uint64_t *output, ailig_dispatch dispatch, void *context);

/* Available only in objects generated with --receipt. No live effects. */
int ailig_replay(uint64_t *output);
#endif
