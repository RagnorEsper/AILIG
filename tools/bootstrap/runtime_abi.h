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

/* Bounded word machine v1: pure AILIG plan and rule callback, 16
   scalar registers, <=8 typed disjoint writable regions. A region's
   logical count is supplied by the authorized caller; no raw addresses
   can be constructed by the plan. The callback must be pure/terminating.
   It returns one instruction from step(program_action,pc,0,0);
   RULE invokes step(imm,reg[a],reg[b],reg[c]).
   Word encoding [imm:32][reserved:8][c:4][b:4][a:4][d:4][op:8].
   SET(1), MOV(2), ADD(3), SUB(4), SHR(5), AND(6), READ(7),
   WRITE(8), RULE(9), JEQ(10), JNE(11), JLT(12), JMP(13),
   HALT(14), ADDI(15). ADD/SUB/ADDI checked; SET/ADDI sign-extend
   immediate. AND zero-extends. READ d=region[imm][a]; WRITE
   region[imm][a]=b; branches compare a,b, target imm; HALT returns a.
   Fuel counts instructions including HALT. Status 0 complete, 1 fuel,
   2 invalid; value zero on noncompletion. No rollback of prior writes.
   This is an experimental finite runtime, not a normative CIR opcode. */
struct ailig_word_region_v1 {
    const void *base;
    uint64_t count,width,writable;
};
typedef uint64_t (*ailig_word_step_v1)(uint64_t,uint64_t,uint64_t,uint64_t);
struct ailig_word_plan_v1 {
    uint64_t initial[16];
    const struct ailig_word_region_v1 *regions;
    uint64_t region_count,fuel,entry,program_action;
    ailig_word_step_v1 step;
};
_Static_assert(sizeof(struct ailig_word_region_v1)==32 &&
               sizeof(struct ailig_word_plan_v1)==176 &&
               offsetof(struct ailig_word_plan_v1,regions)==128 &&
               offsetof(struct ailig_word_plan_v1,step)==168,"word plan ABI");
struct ailig_native_result_v1 ailig_word_machine_v1(const struct ailig_word_plan_v1 *);

/* V2 adds ephemeral owned regions. Bits in owned_mask select empty
   writable slots, with fixed width; caller explicitly grants resize.
   RESIZE(16): region[imm] extent = reg[a] elements, zero frees;
   COUNT(17): d = current region[imm] element count. Only v2 permits
   these opcodes; RESIZE requires an owned slot. Prefix is preserved,
   newly exposed bytes zeroed. No raw addresses/loans escape the plan.
   Status 3 means provider allocation failure. All live owned regions
   are released on every normal exit (including invalid/fuel/failure).
   Provider contract violations or inability to clean up trap terminally.
   External writes are not rolled back. v1 ABI/semantics remain intact. */
struct ailig_native_result_v1 ailig_word_machine_v2(
    const struct ailig_word_plan_v1 *,uint64_t,ailig_resize_grant_v1);

/* V3: one explicitly designated owned slot may be transferred to an
   initially zero, disjoint caller-owned region descriptor. PUBLISH(18)
   is a terminal instruction returning reg[a]; its immediate must name
   the designated live slot. Ordinary HALT and all failures publish
   nothing. Other owned slots are cleaned before publishing. The
   receiver owns the returned descriptor and must release it using the
   same provider. The caller may not alias output with any input, grant
   or machine control structure. V3 also accepts read-only byte grants
   and READ_LE32(19): d = little-endian u32 at byte index a in region imm,
   requiring four accessible bytes (unaligned permitted). No pointer
   becomes a plan scalar. READ_PREFIX(20): d = little-endian word
   of up to reg[b] bytes (1..8) starting at a valid byte index a;
   zero-pad the unavailable tail, never read beyond the extent.
   PAIR_PREFIX(21): for byte grants A/B, compare at reg[a]/reg[b]
   through step(action,byteA,byteB,0). Immediate low16 = action,
   bits16..19=A, 20..23=B, upper8 zero. Event 2 advances both;
   0..255 otherwise terminates, yielding (advanced<<8)|event in d.
   Exhaustion before termination is invalid; each pair costs fuel.
   V3 read-only byte grants permit up to 128 MiB (other widths retain
   their bounds). V1/V2 reject these extensions. */
struct ailig_native_result_v1 ailig_word_machine_v3(
    const struct ailig_word_plan_v1 *,uint64_t,ailig_resize_grant_v1,
    struct ailig_region_v1 *,uint64_t);

/* V4 preserves V3 and permits fixed writable byte grants (no owned byte
   grants). WRITE(8) to width 1 checks u8. WRITE_LE32(22) writes a checked
   u32 at byte index a. WRITE_PREFIX(23) writes value b at byte index a,
   width reg[c] in 1..8, exact extent and no value truncation. Failed
   instructions perform no partial store, but earlier writes remain.
   All V3 control, interval, alias and ownership checks remain in force. */
struct ailig_native_result_v1 ailig_word_machine_v4(
    const struct ailig_word_plan_v1 *,uint64_t,ailig_resize_grant_v1,
    struct ailig_region_v1 *,uint64_t);

/* V5 adopts the designated byte owner (initially empty or a live,
   unborrowed region), transferring it only after preflight. Its descriptor
   is returned on every normal exit, including HALT, fuel and allocation
   failure; before adoption preflight failures leave it untouched. All
   other owned slots are released. Owned byte grants are allowed; no
   rollback of earlier writes/resize. The caller must not retain raw aliases
   across the call. MOVE_BYTES(24) takes source offset a, destination offset
   b, count c, region IDs in imm low/high nibbles. Both complete intervals
   must fit; destination writable. Overlap within one grant uses memmove
   semantics. Zero bytes permit end offsets. One fuel unit per byte;
   invalid intervals or insufficient fuel write nothing for that instruction.
   No C callbacks besides the explicit resize provider and pure step. */
struct ailig_native_result_v1 ailig_word_machine_v5(
    const struct ailig_word_plan_v1 *,uint64_t,ailig_resize_grant_v1,
    struct ailig_region_v1 *,uint64_t);

/* V6 retains every owned slot, indexed by the same slot number in an
   array of region_count descriptors. Mask must be nonzero; unselected
   descriptors must be zero. Selected slots are writable empty byte
   grants; their descriptors may be empty or live/unborrowed. Preflight
   checks owner spans against each other, all grants and controls before
   any adoption; fixed grants retain the earlier overlap rules. All
   owners return on every normal exit; no rollback of prior resize/write. HALT returns the scalar result; PUBLISH is
   invalid (there is no single designated output).
   EQUAL_BYTES(25) returns 1/0 in d for two checked byte intervals
   (offsets a,b; count c; region IDs imm low/high nibbles). No writes;
   zero length permits end offsets. Charges one fuel unit per byte
   regardless of equality. Invalid ranges or fuel fail closed. V6 and fixed. */
struct ailig_native_result_v1 ailig_word_machine_v6(
    const struct ailig_word_plan_v1 *,uint64_t,ailig_resize_grant_v1,
    struct ailig_region_v1 *);

/* Fixed grants only. Same interval, fuel, byte and word checks as V6.
   No provider, owner, adoption or output descriptor. RESIZE and PUBLISH
   are invalid even for an empty grant. The V1..V6 contracts are unchanged. */
struct ailig_native_result_v1 ailig_word_machine_fixed(const struct ailig_word_plan_v1 *);

#endif
