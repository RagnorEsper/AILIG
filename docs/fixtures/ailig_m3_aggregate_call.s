# Linux process wrapper for the proposed freestanding call convention.
.text
.globl _start
_start:
    andq $-16, %rsp
    subq $16, %rsp
    movq %rsp, %rdi
    leaq input(%rip), %rsi
    xorl %edx, %edx
    call dispatch
    testl %eax, %eax
    jne fail
    cmpl $1, (%rsp)
    jne fail
    cmpl $0, 4(%rsp)
    jne fail
    cmpq $258, 8(%rsp)
    jne fail
    # An invalid index must be rejected without writing the result.
    movq %rsp, %rdi
    leaq input(%rip), %rsi
    movl $1, %edx
    call dispatch
    cmpl $1, %eax
    jne fail
    # Corrupt padding in the record and confirm rejection at the test boundary.
    movq %rsp, %rdi
    leaq invalid_input(%rip), %rsi
    xorl %edx, %edx
    call dispatch
    cmpl $2, %eax
    jne fail
    cmpq $258, 8(%rsp)
    jne fail
    xorl %edi, %edi
    jmp exit_fixture
fail:
    movl $1, %edi
exit_fixture:
    movl $60, %eax
    syscall

# Fixture statuses are observed only by the wrapper. A language-visible CIR trap
# is terminal under the proposed lowering contract.
dispatch:
    cmpl $1, %edx
    jae bad_index
    leaq targets(%rip), %r10
    movslq (%r10,%rdx,4), %rax
    addq %r10, %rax
    subq $8, %rsp
    call *%rax
    addq $8, %rsp
    ret
bad_index:
    movl $1, %eax
    ret

# Input record: a:u8, b:u16, c:u8. Alignment 2, size 6.
# Output option<u64>: 4-byte tag, 4-byte padding, 8-byte payload.
convert:
    cmpb $0, 1(%rsi)
    jne bad_padding
    cmpb $0, 5(%rsi)
    jne bad_padding
    movzbl (%rsi), %eax
    movzwl 2(%rsi), %ecx
    addl %ecx, %eax
    movzbl 4(%rsi), %ecx
    addl %ecx, %eax
    movq $1, (%rdi)
    movq %rax, 8(%rdi)
    xorl %eax, %eax
    ret
bad_padding:
    movl $2, %eax
    ret

.section .rodata
.p2align 2
targets:
    .long convert-targets
.p2align 1
input:
    .byte 1, 0
    .short 255
    .byte 2, 0
invalid_input:
    .byte 1, 1
    .short 255
    .byte 2, 0
.section .note.GNU-stack,"",@progbits
