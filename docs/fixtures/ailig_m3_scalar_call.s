.text
.globl _start
_start:
    andq $-16, %rsp
    movq $71, %rbx
    movq $72, %rbp
    movq $73, %r12
    movq $74, %r13
    movq $75, %r14
    movq $76, %r15
    subq $16, %rsp
    movq $7, (%rsp)
    movq $1, %rdi
    movq $2, %rsi
    movq $255, %rdx
    movq $4, %rcx
    movq $5, %r8
    movq $6, %r9
    call scalar_probe
    cmpq $24, %rax
    jne fail
    cmpq $71, %rbx
    jne fail
    cmpq $72, %rbp
    jne fail
    cmpq $73, %r12
    jne fail
    cmpq $74, %r13
    jne fail
    cmpq $75, %r14
    jne fail
    cmpq $76, %r15
    jne fail
    cmpq $7, (%rsp)
    jne fail
    addq $16, %rsp
    xorl %edi, %edi
    jmp exit_probe
fail:
    movl $1, %edi
exit_probe:
    movl $60, %eax
    syscall

.type scalar_probe,@function
scalar_probe:
    movq %rsp, %rax
    andq $15, %rax
    cmpq $8, %rax
    jne fail
    cmpq $1, %rdi
    jne fail
    cmpq $2, %rsi
    jne fail
    cmpq $255, %rdx
    jne fail
    cmpq $4, %rcx
    jne fail
    cmpq $5, %r8
    jne fail
    cmpq $6, %r9
    jne fail
    cmpq $7, 8(%rsp)
    jne fail
    movsbq %dl, %rdx
    leaq (%rdi,%rsi), %rax
    addq %rdx, %rax
    addq %rcx, %rax
    addq %r8, %rax
    addq %r9, %rax
    addq 8(%rsp), %rax
    movzwl %ax, %eax
    ret
.size scalar_probe,.-scalar_probe
.section .note.GNU-stack,"",@progbits
