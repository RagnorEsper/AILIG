#ifndef AILIG_BOOTSTRAP_RUNTIME_ABI_H
#define AILIG_BOOTSTRAP_RUNTIME_ABI_H
#include <stdint.h>
#include <stddef.h>

/* Experimental System V AMD64 runtime v1 contracts. The caller owns
   the descriptor, supplies the actual extent and the explicit provider.
   A provider must preserve the old allocation on failed resize. */
struct ailig_region_v1 {
    void *base;
    uint64_t bytes, generation, borrowed;
};
struct ailig_native_result_v1 { uint64_t value, status; };
typedef void *(*ailig_resize_grant_v1)(void *,size_t,size_t);
typedef uint64_t (*ailig_scalar_step_v1)(uint64_t,uint64_t,uint64_t);

_Static_assert(sizeof(struct ailig_region_v1)==32 &&
               offsetof(struct ailig_region_v1,generation)==16 &&
               offsetof(struct ailig_region_v1,borrowed)==24,
               "native region ABI");
/* Resize status: 0 success, 1 provider failure, 2 invalid contract.
   (count,width)=(0,0) releases; otherwise both must be positive.
   On failure preserve the descriptor. A borrowed descriptor cannot resize.
   A successful size change advances generation; same-size is a no-op. */
uint64_t ailig_region_resize_v1(struct ailig_region_v1 *,uint64_t,uint64_t,ailig_resize_grant_v1);
/* One exclusive, nonempty loan at a time. Return address/status, with
   status=2 on stale generation, invalid extent, or an existing loan.
   Release the loan with the same generation before resize/release. */
struct ailig_native_result_v1 ailig_region_borrow_v1(struct ailig_region_v1 *,uint64_t,uint64_t,uint64_t);
uint64_t ailig_region_end_loan_v1(struct ailig_region_v1 *,uint64_t);
/* Monotonically advance scalar state towards target. Callback:
   step(action,state,target) -> strictly larger state <= maximum.
   Byte prefix: step(action,byte,index) -> 0 stop, 1 advance, else invalid.
   Result status 0 complete/stopped, 1 fuel exhausted, 2 invalid. */
struct ailig_native_result_v1 ailig_scalar_until_v1(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t,ailig_scalar_step_v1);
struct ailig_native_result_v1 ailig_byte_prefix_v1(const uint8_t *,uint64_t,uint64_t,uint64_t,uint64_t,ailig_scalar_step_v1);

#endif
