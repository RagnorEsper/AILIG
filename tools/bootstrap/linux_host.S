# Compatibility entry for existing cc builds and tests that rename main.
# The direct GNU as path reads linux_runtime.inc without a C preprocessor.
#ifdef TOKEN_ONLY
.set .Ltokens,1
#endif
#if defined(TOKEN_ONLY) || defined(AILIG_STANDALONE)
.set .Lstandalone,1
#endif
#include "linux_runtime.inc"
