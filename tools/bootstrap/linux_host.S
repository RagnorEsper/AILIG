# Linux x86-64. CRT calls main. No process-global buffers or file handles.
.text
.globl main
main:
    push %rbp
    sub $8,%rsp
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    mov %edi,%ebx
    mov %rsi,%r13
    xor %r12d,%r12d
    cmp $1,%ebx
    jbe .Lstdin
    mov 8(%r13),%rdi
    # Pack at most sixteen option bytes into two little-endian words.
    xor %ecx,%ecx
    xor %esi,%esi
    xor %edx,%edx
.Loption:
    movzbq (%rdi),%rax
    test %rax,%rax
    jz .Ldispatch
    cmp $128,%ecx
    je .Lpath
    shl %cl,%rax
    cmp $64,%ecx
    jae .Lhigh
    or %rax,%rsi
    jmp .Lnext
.Lhigh:
    or %rax,%rdx
.Lnext:
    inc %rdi
    add $8,%ecx
    jmp .Loption
.Ldispatch:
    mov $7,%edi
    call ailig_module_main
    cmp $5,%rax
    ja .Lerror
    mov %eax,%r12d
    test %eax,%eax
    jz .Lpath
    add $8,%r13
    dec %ebx
    cmp $1,%ebx
    je .Lstdin
.Lpath:
    cmp $2,%ebx
    jne .Lerror
    mov 8(%r13),%rdi
    cmpb $45,(%rdi)
    jne .Lopen
    cmpb $0,1(%rdi)
    je .Lstdin
.Lopen:
    mov $2,%eax
    mov $524288,%esi
    xor %edx,%edx
    syscall
    cmp $-4,%rax
    je .Lopen
    test %rax,%rax
    js .Lopen_error
    mov %eax,%ebx
    jmp .Lmap
.Lstdin:
    xor %ebx,%ebx
.Lmap:
    mov $1048577,%r14d
    cmp $3,%r12d
    je .Lcir
    cmp $5,%r12d
    jne .Lallocate
.Lcir:
    mov $67108865,%r14d
.Lallocate:
    # Reserve 16 bytes per possible token after the aligned source.
    # Anonymous pages are committed on demand. CIR has no token table.
    mov $9,%eax
    xor %edi,%edi
    mov %r14,%rbp
    cmp $1048577,%r14
    jne .Lmapping
    mov $17825808,%ebp
.Lmapping:
    mov %rbp,%rsi
    mov $3,%edx
    mov $34,%r10d
    mov $-1,%r8
    xor %r9d,%r9d
    syscall
    test %rax,%rax
    js .Lerror
    mov %rax,%r13
    xor %r15d,%r15d
.Lread:
    # The mapping reserves an extra byte for overflow detection only.
    mov $15,%edi
    cmp $1048577,%r14
    je .Lplan
    mov $23,%edi
.Lplan:
    mov %r15,%rsi
    mov $1,%edx
    call ailig_module_main
    lea 1(%r15),%rdx
    cmp %r14,%rdx
    je .Lprobe
    cmp %r15,%rax
    jbe .Lerror
    cmp %r14,%rax
    jae .Lerror
    mov %rax,%rdx
    sub %r15,%rdx
    jmp .Lrequest
.Lprobe:
    cmp $-1,%rax
    jne .Lerror
    mov $1,%edx
.Lrequest:
    xor %eax,%eax
    mov %ebx,%edi
    lea (%r13,%r15),%rsi
    syscall
    cmp $-4,%rax
    je .Lread
    test %rax,%rax
    js .Lerror
    jz .Lready
    add %rax,%r15
    cmp %r14,%r15
    jb .Lread
.Lready:
    test %ebx,%ebx
    jz .Lprocess
    mov %ebx,%edi
    mov $3,%eax
    syscall
.Lprocess:
    mov %r13,%rdi
    mov %r15,%rsi
    mov %r12d,%edx
    xor %ecx,%ecx
    cmp $1048577,%r14
    jne .Linvoke
    lea 1048592(%r13),%rcx
.Linvoke:
    call reader_process
    mov %eax,%ebx
    mov %r13,%rdi
    mov %rbp,%rsi
    mov $11,%eax
    syscall
    mov %ebx,%eax
    jmp .Lreturn
.Lopen_error:
    mov $2,%edi
    lea .Lmissing(%rip),%rsi
    mov $26,%edx
    call reader_write
.Lerror:
    mov $2,%eax
.Lreturn:
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    add $8,%rsp
    pop %rbp
    ret

# int reader_write(fd, bytes, length). Retry short writes and EINTR.
.globl reader_write
reader_write:
    test %rdx,%rdx
    jz .Ldone
.Lwrite:
    mov $1,%eax
    syscall
    cmp $-4,%rax
    je .Lwrite
    test %rax,%rax
    jle .Lfailed
    add %rax,%rsi
    sub %rax,%rdx
    jne .Lwrite
.Ldone:
    xor %eax,%eax
    ret
.Lfailed:
    mov $2,%eax
    ret
.section .rodata
.Lmissing: .ascii "source: cannot open input\n"
.section .note.GNU-stack,"",@progbits
