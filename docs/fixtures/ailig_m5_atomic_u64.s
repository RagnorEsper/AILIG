.text
.macro begin name
    .globl \name
    .hidden \name
    .type \name,@function
\name:
.endm
.macro end name
    .size \name, .-\name
.endm

begin ailig_load_acquire
    movq (%rdi), %rax
    ret
end ailig_load_acquire

begin ailig_store_release
    movq %rsi, (%rdi)
    ret
end ailig_store_release

begin ailig_fetch_add_seq_cst
    movq %rsi, %rax
    lock xaddq %rax, (%rdi)
    ret
end ailig_fetch_add_seq_cst

begin ailig_fence_seq_cst
    mfence
    ret
end ailig_fence_seq_cst

.section .note.GNU-stack,"",@progbits
