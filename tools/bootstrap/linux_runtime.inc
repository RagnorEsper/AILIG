# Linux x86-64. Standalone readers enter through _start. No process-global buffers or file handles.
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
    call .Lcontroller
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
# Private ABI: r13 source, r15 length, r12 mode, r14 token arena,
# rbx token count. Main retains only the mapping (r13, rbp) after return.
.Lcontroller:
    sub $184,%rsp
    movq $0,168(%rsp)  # mapping length, also zero on early exits
    mov %rcx,%r14
    xor %ebx,%ebx
    mov %r12,%rsi
    mov %r15,%rdx
    mov $95,%edi
    call ailig_module_main
    cmp $7,%rax
    ja .Lbad
    je .Llarge
.ifdef .Ltokens
    test %rax,%rax
    jnz .Lbad
.else
    # Action 255 gives byte capacities for CIR (low) and assembly (high).
    # A single anonymous mapping is released on every controller exit.
    mov %eax,104(%rsp)
    mov $255,%edi
    mov %r12,%rsi
    xor %edx,%edx
    call ailig_module_main
    mov %eax,%esi
    shr $32,%rax
    cmp $67108865,%rsi
    ja .Lbad
    cmp $67108865,%rax
    ja .Lbad
    mov %rsi,128(%rsp)
    mov %rax,152(%rsp)
    add %rax,%rsi
    jz .LdispatchInput
    mov $9,%eax
    xor %edi,%edi
    mov $3,%edx
    mov $34,%r10d
    mov $-1,%r8
    xor %r9d,%r9d
    syscall
    test %rax,%rax
    jle .Lbad
    mov %rax,160(%rsp)
    mov %rsi,168(%rsp)
    mov %rax,112(%rsp)
    movq $0,120(%rsp)
    add 128(%rsp),%rax
    mov %rax,136(%rsp)
    movq $0,144(%rsp)
.LdispatchInput:
    mov 104(%rsp),%eax
    cmp $3,%eax
    je .LinputCir
    cmp $5,%eax
    je .LinputCir
    cmp $6,%eax
    jne .Llines
    # The mapping contains at least 16 bytes, zero-filled after EOF.
    mov 0(%r13),%rsi
    mov 8(%r13),%rdx
    mov $103,%edi
    call ailig_module_main
    test %rax,%rax
    jz .Llines
    cmp $1,%rax
    jne .Lbad
    mov %r13,%rdi
    mov %r15,%rsi
    lea 112(%rsp),%rdx
    xor %eax,%eax
    cmp $1,%r12d
    cmove %rax,%rdx
    call layout_freestanding_source
    cmp $-2,%eax
    je .Lbad
    cmp $1,%r12d
    je .Lchecked
    test %eax,%eax
    jz .Lemit
    mov $6,%esi
    jmp .Lreport
.endif
.Llines:
    # Stack slots: offset, physical line, begin, end, state, position,
    # token start, scanner state, fuel, packed event, token capacity.
    movq $0,0(%rsp)
    movq $1,8(%rsp)
    movq $0,16(%rsp)
    movq $0,24(%rsp)
    movq $0,32(%rsp)
    movq $0,80(%rsp)
.Lline:
    mov 0(%rsp),%rax
    cmp %r15,%rax
    ja .Lscanned
    mov $256,%esi
    je .LlineStep
    movzbq (%r13,%rax),%rsi
.LlineStep:
    mov $55,%edi
    mov 32(%rsp),%rdx
    call ailig_module_main
    mov %rax,32(%rsp)
    mov 0(%rsp),%rcx
    cmp $6,%rax
    ja .Lbad
    je .Lscan
    cmp $5,%eax
    je .Lnewline
    cmp $1,%eax
    jne .Lcontent
    mov %rcx,16(%rsp)
    jmp .Lextend
.Lcontent:
    cmp $3,%eax
    jne .LnextByte
.Lextend:
    inc %rcx
    mov %rcx,24(%rsp)
    jmp .LnextByte
.Lnewline:
    incq 8(%rsp)
    movq $0,32(%rsp)
.LnextByte:
    incq 0(%rsp)
    jmp .Lline
.Lscan:
    mov 24(%rsp),%rax
    cmp %rcx,%rax
    ja .Lbad
    mov 16(%rsp),%rcx
    sub %rcx,%rax
    jbe .Lbad
    lea 2(%rax,%rax),%rax
    mov %rax,64(%rsp)
    mov %rcx,40(%rsp)
    mov %rcx,48(%rsp)
    xor %eax,%eax
    test %rbx,%rbx
    jnz .LinitState
    mov $120,%eax
.LinitState:
    mov %rax,56(%rsp)
.Llex:
    subq $1,64(%rsp)
    jc .Lbad
    mov 40(%rsp),%rsi
    mov $256,%edi
    cmp 24(%rsp),%rsi
    je .LlexStep
    movzbq (%r13,%rsi),%rdi
.LlexStep:
    sub 16(%rsp),%rsi
    mov 56(%rsp),%rdx
    call ailig_lexeme_scan
    mov %rax,72(%rsp)
    mov %rax,%rsi
    movzbq %al,%rcx
    mov %rcx,56(%rsp)
    shr $16,%rax
    add 16(%rsp),%rax
    cmp 40(%rsp),%rax
    jne .Lbad
    mov $63,%edi
    mov 24(%rsp),%rdx
    sub 16(%rsp),%rdx
    call ailig_module_main
    cmp $4,%rax
    je .Ldiagnostic
    cmp $3,%rax
    je .Lnewline
    mov %eax,%ecx
    and $7,%ecx
    cmp $2,%ecx
    ja .Lbad
    shr $3,%rax
    add 16(%rsp),%rax
    cmp 24(%rsp),%rax
    ja .Lbad
    mov %rax,%rdx
    sub 40(%rsp),%rdx
    cmp $1,%rdx
    ja .Lbad
    mov %rax,40(%rsp)
    test %ecx,%ecx
    jz .Llex
    cmp $1,%ecx
    je .Lreset
    cmp 80(%rsp),%rbx
    jb .Lappend
    mov $31,%edi
    mov %rbx,%rsi
    mov $1,%edx
    call ailig_module_main
    cmp %rbx,%rax
    jbe .Lbad
    cmp $1048576,%rax
    ja .Lbad
    mov %rax,80(%rsp)
.Lappend:
    mov %rbx,%rdx
    shl $4,%rdx
    add %r14,%rdx
    mov 8(%rsp),%eax
    mov %eax,(%rdx)
    movzbl 73(%rsp),%eax
    test %eax,%eax
    jz .Lbad
    cmp $7,%eax
    ja .Lbad
    mov %eax,4(%rdx)
    mov 48(%rsp),%rax
    mov %eax,8(%rdx)
    mov 40(%rsp),%rcx
    sub %rax,%rcx
    jbe .Lbad
    mov %ecx,12(%rdx)
    inc %rbx
    mov 40(%rsp),%rax
.Lreset:
    mov %rax,48(%rsp)
    jmp .Llex
.Lscanned:
    mov $1,%eax
    test %rbx,%rbx
    jz .LexitController
.ifndef .Ltokens
    test %r12,%r12
    jnz .Lvalidate
.endif
    movabs $0x31304b4f544c4941,%rax
    mov %rax,88(%rsp)
    mov %r15d,96(%rsp)
    mov %ebx,100(%rsp)
    mov $1,%edi
    lea 88(%rsp),%rsi
    mov $16,%edx
    call reader_write
    test %eax,%eax
    jnz .Lbad
    mov $1,%edi
    mov %r13,%rsi
    mov %r15,%rdx
    call reader_write
    test %eax,%eax
    jnz .Lbad
    mov $1,%edi
    mov %r14,%rsi
    mov %rbx,%rdx
    shl $4,%rdx
    call reader_write
    jmp .LexitController
# The bridge writes into borrowed regions at 112 (CIR) and 136 (assembly).
.ifndef .Ltokens
.Lvalidate:
    mov %r13,%rdi
    mov %r15,%rsi
    mov %r14,%rdx
    mov %rbx,%rcx
    lea 112(%rsp),%r8
    xor %eax,%eax
    cmp $1,%r12d
    cmove %rax,%r8
    call layout_validate_tokens
    cmp $-2,%eax
    je .Lbad
    cmp $3,%eax
    je .LgraphError
    cmp $4,%eax
    je .LgraphError
    cmp $1,%r12d
    je .Lchecked
    test %eax,%eax
    jnz .Lchecked
.Lemit:
    lea 112(%rsp),%rbx
    mov (%rbx),%rdi
    test %rdi,%rdi
    jz .Lbad
    mov 8(%rbx),%rsi
    cmp $4,%r12d
    je .Lassemble
    mov %rsi,%rdx
    mov %rdi,%rsi
    jmp .Lprint
.LinputCir:
    mov %r13,%rdi
    mov %r15,%rsi
    cmp $5,%r12d
    je .Lassemble
    xor %edx,%edx
    call layout_process_cir
    cmp $-2,%eax
    je .Lbad
.Lchecked:
    xor %esi,%esi
    test %eax,%eax
    setne %sil
    jmp .Lreport
.LgraphError:
    mov %eax,%esi
    jmp .Lreport
.Lassemble:
    lea 136(%rsp),%rdx
    call layout_process_cir
    cmp $-2,%eax
    je .Lbad
    mov $5,%esi
    test %eax,%eax
    jnz .Lreport
    lea 136(%rsp),%rbx
    mov (%rbx),%rsi
    test %rsi,%rsi
    jz .Lbad
    mov 8(%rbx),%rdx
.Lprint:
    mov $1,%edi
    call reader_write
    jmp .LexitController
.endif
.Ldiagnostic:
    mov 56(%rsp),%rsi
    shl $50,%rsi
    mov 40(%rsp),%rax
    shl $29,%rax
    or %rax,%rsi
    mov 8(%rsp),%rax
    shl $8,%rax
    or %rax,%rsi
    or $7,%rsi
    xor %r12d,%r12d
    jmp .Lreport
.Llarge:
    mov $2,%esi
    xor %r12d,%r12d
.Lreport:
    # Stack slots 0..63 are now free for the staged diagnostic.
    mov %rsi,%rbx
    and $255,%esi
    mov %r12,%rdx
    mov $79,%edi
    call ailig_module_main
    cmp $6,%rax
    ja .Lbad
    cmp $3,%rax
    je .Lbad
    mov %rax,%r12
    xor %r15d,%r15d
    xor %r14d,%r14d
.Lchunk:
    mov $71,%edi
    mov %rbx,%rsi
    mov %r14,%rdx
    call ailig_module_main
    test %rax,%rax
    jz .Lmessage
    cmp $-1,%rax
    je .Lbad
    cmp $8,%r14
    jae .Lbad
    inc %r14
.Lbyte:
    mov %al,(%rsp,%r15)
    inc %r15
    shr $8,%rax
    jnz .Lbyte
    jmp .Lchunk
.Lmessage:
    test %r15,%r15
    jz .Lbad
    cmpb $10,-1(%rsp,%r15)
    jne .Lbad
    mov %r12d,%edi
    shr $2,%edi
    inc %edi
    mov %rsp,%rsi
    mov %r15,%rdx
    call reader_write
    test %eax,%eax
    jnz .Lbad
    mov %r12d,%eax
    and $3,%eax
    jmp .LexitController
.Lbad:
    mov $2,%eax
.LexitController:
.ifndef .Ltokens
    mov 168(%rsp),%rsi
    test %rsi,%rsi
    jz .LcontrollerDone
    mov %eax,%ebx
    mov 160(%rsp),%rdi
    mov $11,%eax
    syscall
    test %rax,%rax
    mov $2,%eax
    cmovz %ebx,%eax
.LcontrollerDone:
.endif
    add $184,%rsp
    ret

.ifndef .Ltokens
# SysV byte primitives. Keep DF clear on every return.
.macro bytefn name
.globl ailig_\name
.hidden ailig_\name
.type ailig_\name,@function
ailig_\name:
.endm

bytefn memmove
    mov %rdi,%rax
    sub %rsi,%rax
    cmp %rdx,%rax
    jae ailig_memcpy
    mov %rdi,%rax
    lea -1(%rdi,%rdx),%rdi
    lea -1(%rsi,%rdx),%rsi
    mov %rdx,%rcx
    std
    rep movsb
    cld
    ret

bytefn memcpy
    mov %rdi,%rax
    mov %rdx,%rcx
    rep movsb
    ret

bytefn memset
    mov %rdi,%r8
    mov %esi,%eax
    mov %rdx,%rcx
    rep stosb
    mov %r8,%rax
    ret

bytefn memcmp
    xor %eax,%eax
    mov %rdx,%rcx
    repe cmpsb
    je .LbyteReturn
    movzbl -1(%rdi),%eax
    movzbl -1(%rsi),%ecx
    sub %ecx,%eax
.LbyteReturn:
    ret

bytefn memchr
    test %rdx,%rdx
    jz .LbyteNull
    mov %esi,%eax
    mov %rdx,%rcx
    repne scasb
    jne .LbyteNull
    lea -1(%rdi),%rax
    ret

bytefn strlen
    xor %eax,%eax
    mov $-1,%rcx
    repne scasb
    not %rcx
    lea -1(%rcx),%rax
    ret

bytefn strcmp
    mov $-1,%rdx
bytefn strncmp
    xor %eax,%eax
.LbyteCompare:
    test %rdx,%rdx
    jz .LbyteReturn
    movzbl (%rdi),%eax
    movzbl (%rsi),%ecx
    sub %ecx,%eax
    jne .LbyteReturn
    test %ecx,%ecx
    jz .LbyteReturn
    inc %rdi
    inc %rsi
    dec %rdx
    jmp .LbyteCompare

bytefn strchr
    cmp %sil,(%rdi)
    je .LbyteFound
    cmpb $0,(%rdi)
    je .LbyteNull
    inc %rdi
    jmp ailig_strchr

bytefn strpbrk
    mov (%rdi),%al
    test %al,%al
    jz .LbyteNull
    mov %rsi,%rcx
.LbyteSet:
    cmpb $0,(%rcx)
    je .LbyteAdvance
    cmp (%rcx),%al
    je .LbyteFound
    inc %rcx
    jmp .LbyteSet
.LbyteAdvance:
    inc %rdi
    jmp ailig_strpbrk

bytefn strstr
    xor %ecx,%ecx
.LbyteMatch:
    mov (%rsi,%rcx),%al
    test %al,%al
    jz .LbyteFound
    cmpb $0,(%rdi,%rcx)
    je .LbyteNull
    cmp (%rdi,%rcx),%al
    jne .LbyteRestart
    inc %rcx
    jmp .LbyteMatch
.LbyteRestart:
    inc %rdi
    jmp ailig_strstr
.LbyteFound:
    mov %rdi,%rax
    ret
.LbyteNull:
    xor %eax,%eax
    ret

.purgem bytefn
.endif

# Versioned bounded byte transducer, independent of any specific filter.
# (source, length, destination, capacity, fuel, step) -> (written,status).
# step(byte,next) returns 0..255 or 256 (skip); next=256 at end.
# status 0 complete, 1 fuel exhaustion, 2 invalid contract.
.ifndef .Ltokens
.globl ailig_byte_filter_v1
.hidden ailig_byte_filter_v1
.type ailig_byte_filter_v1,@function
ailig_byte_filter_v1:
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    sub $16,%rsp
    xor %ebx,%ebx
    xor %r15d,%r15d
    mov %rdi,%r12
    mov %rsi,%r13
    mov %rdx,%r14
    mov %r8,0(%rsp)
    mov %r9,8(%rsp)
    test %r9,%r9
    jz .LfilterInvalid
    cmp %rsi,%rcx
    jb .LfilterInvalid
    test %rcx,%rcx
    jz .LfilterSrc
    test %rdx,%rdx
    jz .LfilterInvalid
    lea -1(%rcx),%rax
    add %rdx,%rax
    jc .LfilterInvalid
    mov %rax,%r10
.LfilterSrc:
    test %rsi,%rsi
    jz .LfilterDone
    test %rdi,%rdi
    jz .LfilterInvalid
    lea -1(%rsi),%rax
    add %rdi,%rax
    jc .LfilterInvalid
    # Both nonempty: inclusive ranges must not overlap.
    cmp %r14,%rax
    jb .LfilterCheck
    cmp %r12,%r10
    jb .LfilterCheck
    jmp .LfilterInvalid
.LfilterCheck:
    cmp %r13,%rbx
    je .LfilterDone
    cmpq $0,0(%rsp)
    je .LfilterFuel
    movzbl (%r12,%rbx),%edi
    mov $256,%esi
    lea 1(%rbx),%rax
    cmp %r13,%rax
    jae .LfilterStep
    movzbl (%r12,%rax),%esi
.LfilterStep:
    call *8(%rsp)
    cmp $256,%rax
    ja .LfilterInvalid
    je .LfilterAdvance
    mov %al,(%r14,%r15)
    inc %r15
.LfilterAdvance:
    inc %rbx
    decq 0(%rsp)
    jmp .LfilterCheck
.LfilterDone:
    xor %edx,%edx
    jmp .LfilterReturn
.LfilterFuel:
    mov $1,%edx
    jmp .LfilterReturn
.LfilterInvalid:
    mov $2,%edx
.LfilterReturn:
    mov %r15,%rax
    add $16,%rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    ret
.size ailig_byte_filter_v1,.-ailig_byte_filter_v1
.endif

# Owned variable region v1. The provider is an explicit SysV callback
# (base, old bytes, new bytes), not ambient authority. Descriptor fields
# are base, bytes, generation and exclusive-loan state. Caller guarantees
# real owned extents and a stable descriptor disjoint from allocated storage.
.ifndef .Ltokens
.globl ailig_region_resize_v1
.hidden ailig_region_resize_v1
.type ailig_region_resize_v1,@function
ailig_region_resize_v1:
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    mov %rdi,%r12
    mov %rsi,%r13
    mov %rdx,%r14
    mov %rcx,%r15
    test %r15,%r15
    jz .LregionBad
    call .LregionCheck
    test %eax,%eax
    jz .LregionBad
    cmpq $0,24(%r12)
    jne .LregionBad
    xor %ebx,%ebx
    mov %r13,%rax
    or %r14,%rax
    jz .LregionSized
    mov $567,%edi
    mov %r13,%rsi
    mov %r14,%rdx
    call ailig_module_main
    test %rax,%rax
    jz .LregionBad
    mov %rax,%rbx
.LregionSized:
    cmp 8(%r12),%rbx
    je .LregionOK
    cmpq $-1,16(%r12)
    je .LregionBad
    mov 0(%r12),%rdi
    mov 8(%r12),%rsi
    mov %rbx,%rdx
    call *%r15
    test %rbx,%rbx
    jz .LregionReleased
    test %rax,%rax
    jz .LregionFail
    # A successful provider may have revoked the old pointer: its
    # returned address must obey the contract, or trap terminally.
    test $7,%rax
    jnz .LregionProviderTrap
    lea -1(%rbx),%rcx
    add %rax,%rcx
    jc .LregionProviderTrap
    cmp %r12,%rcx
    jb .LregionCommit
    lea 31(%r12),%rcx
    cmp %rax,%rcx
    jb .LregionCommit
    jmp .LregionProviderTrap
.LregionReleased:
    test %rax,%rax
    jnz .LregionFail
.LregionCommit:
    mov %rax,0(%r12)
    mov %rbx,8(%r12)
    incq 16(%r12)
.LregionOK:
    xor %eax,%eax
    jmp .LregionReturn
.LregionFail:
    mov $1,%eax
    jmp .LregionReturn
.LregionBad:
    mov $2,%eax
.LregionReturn:
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    ret
.LregionProviderTrap:
    ud2
.size ailig_region_resize_v1,.-ailig_region_resize_v1

# Private validator: %r12=descriptor; no memory access on null,
# misalignment or wrap. Return EAX boolean. Other caller-saved
# registers except RAX/R10/R11 remain intact. Real mapping is a
# trusted caller/provider contract.
.LregionCheck:
    xor %eax,%eax
    test %r12,%r12
    jz .LregionCheckEnd
    test $7,%r12
    jnz .LregionCheckEnd
    mov %r12,%r10
    add $31,%r10
    jc .LregionCheckEnd
    cmpq $1,24(%r12)
    ja .LregionCheckEnd
    mov 8(%r12),%r11
    test %r11,%r11
    jnz .LregionNonempty
    cmpq $0,0(%r12)
    jne .LregionCheckEnd
    cmpq $0,24(%r12)
    jne .LregionCheckEnd
    jmp .LregionCheckOK
.LregionNonempty:
    cmp $134217728,%r11
    ja .LregionCheckEnd
    cmpq $0,16(%r12)
    je .LregionCheckEnd
    mov 0(%r12),%rax
    test %rax,%rax
    jz .LregionCheckBad
    test $7,%rax
    jnz .LregionCheckBad
    dec %r11
    add %rax,%r11
    jc .LregionCheckBad
    cmp %r12,%r11
    jb .LregionCheckOK
    cmp %rax,%r10
    jb .LregionCheckOK
.LregionCheckBad:
    xor %eax,%eax
    ret
.LregionCheckOK:
    mov $1,%eax
.LregionCheckEnd:
    ret

.globl ailig_region_borrow_v1
.hidden ailig_region_borrow_v1
.type ailig_region_borrow_v1,@function
ailig_region_borrow_v1:
    push %r12
    mov %rdi,%r12
    call .LregionCheck
    test %eax,%eax
    jz .LborrowBad
    cmp 16(%r12),%rcx
    jne .LborrowBad
    cmpq $0,24(%r12)
    jne .LborrowBad
    test %rdx,%rdx
    jz .LborrowBad
    mov 8(%r12),%rax
    cmp %rsi,%rax
    jb .LborrowBad
    sub %rsi,%rax
    cmp %rdx,%rax
    jb .LborrowBad
    mov 0(%r12),%rax
    add %rsi,%rax
    movq $1,24(%r12)
    xor %edx,%edx
    pop %r12
    ret
.LborrowBad:
    xor %eax,%eax
    mov $2,%edx
    pop %r12
    ret
.size ailig_region_borrow_v1,.-ailig_region_borrow_v1

.globl ailig_region_end_loan_v1
.hidden ailig_region_end_loan_v1
.type ailig_region_end_loan_v1,@function
ailig_region_end_loan_v1:
    push %r12
    mov %rdi,%r12
    call .LregionCheck
    test %eax,%eax
    jz .LendLoanBad
    cmp 16(%r12),%rsi
    jne .LendLoanBad
    cmpq $1,24(%r12)
    jne .LendLoanBad
    movq $0,24(%r12)
    xor %eax,%eax
    pop %r12
    ret
.LendLoanBad:
    mov $2,%eax
    pop %r12
    ret
.size ailig_region_end_loan_v1,.-ailig_region_end_loan_v1

# Monotone bounded scalar iteration. SysV inputs are
# (state,target,maximum,fuel,action,step) with explicit callback.
.globl ailig_scalar_until_v1
.hidden ailig_scalar_until_v1
.type ailig_scalar_until_v1,@function
ailig_scalar_until_v1:
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    sub $16,%rsp
    mov %rdi,%rbx
    mov %rsi,%r12
    mov %rdx,%r13
    mov %rcx,%r14
    mov %r8,%r15
    mov %r9,0(%rsp)
    test %r9,%r9
    jz .LscalarBad
    cmp %r13,%rbx
    ja .LscalarBad
    cmp %r13,%r12
    ja .LscalarBad
.LscalarCheck:
    cmp %r12,%rbx
    jae .LscalarDone
    test %r14,%r14
    jz .LscalarFuel
    mov %r15,%rdi
    mov %rbx,%rsi
    mov %r12,%rdx
    call *0(%rsp)
    cmp %rbx,%rax
    jbe .LscalarBad
    cmp %r13,%rax
    ja .LscalarBad
    mov %rax,%rbx
    dec %r14
    jmp .LscalarCheck
.LscalarDone:
    xor %edx,%edx
    jmp .LscalarReturn
.LscalarFuel:
    mov $1,%edx
    jmp .LscalarReturn
.LscalarBad:
    mov $2,%edx
.LscalarReturn:
    mov %rbx,%rax
    add $16,%rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    ret
.size ailig_scalar_until_v1,.-ailig_scalar_until_v1

# Byte-prefix scanner: (source,length,initial index,fuel,action,step).
# It stops before the first byte rejected with step=0; >1 is a
# contract violation. No access beyond the provided source interval.
.globl ailig_byte_prefix_v1
.hidden ailig_byte_prefix_v1
.type ailig_byte_prefix_v1,@function
ailig_byte_prefix_v1:
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    sub $16,%rsp
    xor %ebx,%ebx
    mov %rdi,%r12
    mov %rsi,%r13
    mov %rdx,%r14
    mov %rcx,%r15
    mov %r8,0(%rsp)
    mov %r9,8(%rsp)
    test %r9,%r9
    jz .LprefixBad
    test %r13,%r13
    jz .LprefixDone
    test %r12,%r12
    jz .LprefixBad
    lea -1(%r13),%rax
    add %r12,%rax
    jc .LprefixBad
    lea -1(%r13),%rax
    add %r14,%rax
    jc .LprefixBad
.LprefixCheck:
    cmp %r13,%rbx
    je .LprefixDone
    test %r15,%r15
    jz .LprefixFuel
    mov 0(%rsp),%rdi
    movzbl (%r12,%rbx),%esi
    lea (%r14,%rbx),%rdx
    call *8(%rsp)
    test %rax,%rax
    jz .LprefixDone
    cmp $1,%rax
    jne .LprefixBad
    inc %rbx
    dec %r15
    jmp .LprefixCheck
.LprefixDone:
    xor %edx,%edx
    jmp .LprefixReturn
.LprefixFuel:
    mov $1,%edx
    jmp .LprefixReturn
.LprefixBad:
    mov $2,%edx
.LprefixReturn:
    mov %rbx,%rax
    add $16,%rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    ret
.size ailig_byte_prefix_v1,.-ailig_byte_prefix_v1
.endif

# Generic bounded word machine; no graph-specific opcodes. The AILIG plan
# supplies the next instruction. All accesses are indexed through grants.
.ifndef .Ltokens
.globl ailig_word_machine_v1
.hidden ailig_word_machine_v1
.type ailig_word_machine_v1,@function
ailig_word_machine_v1:
    xor %esi,%esi
    xor %edx,%edx
    xor %ecx,%ecx
    jmp .LwmEntry
.size ailig_word_machine_v1,.-ailig_word_machine_v1
# Fixed grants use the existing machine with no allocation capability.
# Mode 6 has the V6 byte instructions, no owner descriptors or provider.
.globl ailig_word_machine_fixed
.hidden ailig_word_machine_fixed
.type ailig_word_machine_fixed,@function
ailig_word_machine_fixed:
    xor %esi,%esi
    xor %edx,%edx
    mov $6,%ecx
    jmp .LwmEntry
.size ailig_word_machine_fixed,.-ailig_word_machine_fixed
.globl ailig_word_machine_v2
.hidden ailig_word_machine_v2
.type ailig_word_machine_v2,@function
ailig_word_machine_v2:
    mov $1,%ecx
    jmp .LwmEntry
.size ailig_word_machine_v2,.-ailig_word_machine_v2
.globl ailig_word_machine_v3
.hidden ailig_word_machine_v3
.type ailig_word_machine_v3,@function
ailig_word_machine_v3:
    mov %rcx,%r9
    mov $2,%ecx
    jmp .LwmEntry
.globl ailig_word_machine_v4
.hidden ailig_word_machine_v4
.type ailig_word_machine_v4,@function
ailig_word_machine_v4:
    mov %rcx,%r9
    mov $3,%ecx
    jmp .LwmEntry
.globl ailig_word_machine_v5
.hidden ailig_word_machine_v5
.type ailig_word_machine_v5,@function
ailig_word_machine_v5:
    mov %rcx,%r9
    mov $4,%ecx
    jmp .LwmEntry
.globl ailig_word_machine_v6
.hidden ailig_word_machine_v6
.type ailig_word_machine_v6,@function
ailig_word_machine_v6:
    mov %rcx,%r9
    xor %r8d,%r8d
    mov $5,%ecx
.LwmEntry:
    push %rbx
    push %r12
    push %r13
    push %r14
    push %r15
    sub $832,%rsp
    # 0..127 registers; 128..152 original v1 control; 160 mask;
    # 168 provider; 176 original region list; 184 v2 flag; 192/200
    # saved result; 208/216 scratch; 224..479 private region views;
    # 480..735 private owner descriptors; 736 output; 744 slot;
    # 752 publish flag; 760 inclusive end of output descriptor span.
    movq $0,736(%rsp)
    movq $0,752(%rsp)
    cmp $6,%ecx
    je .LwmEntryArgs
    cmp $2,%ecx
    jb .LwmEntryArgs
    mov %r9,736(%rsp)
    mov %r8,744(%rsp)
.LwmEntryArgs:
    mov %rsi,160(%rsp)
    mov %rdx,168(%rsp)
    mov %rcx,184(%rsp)
    movq $0,216(%rsp)           # cleanup disabled until views initialized
    mov %rdi,%r12
    mov %rsp,%r13
    test %r12,%r12
    jz .LwmBad
    test $7,%r12
    jnz .LwmBad
    mov %r12,%rax
    add $175,%rax
    jc .LwmBad
    mov 128(%r12),%r14
    mov %r14,176(%rsp)
    mov 136(%r12),%r15
    cmp $8,%r15
    ja .LwmBad
    mov %r15,%rcx
    mov 160(%rsp),%rax
    shr %cl,%rax
    test %rax,%rax
    jnz .LwmBad
    cmpq $0,160(%rsp)
    je .LwmMaskOK
    cmpq $0,168(%rsp)
    je .LwmBad
.LwmMaskOK:
    cmpq $6,184(%rsp)
    je .LwmPreControl
    cmpq $2,184(%rsp)
    jb .LwmPreControl
    cmpq $5,184(%rsp)
    je .LwmMultiMask
    mov 744(%rsp),%rax
    cmp %r15,%rax
    jae .LwmBad
    bt %rax,160(%rsp)
    jnc .LwmBad
    mov $31,%r10d
    jmp .LwmOutCheck
.LwmMultiMask:
    cmpq $0,160(%rsp)
    je .LwmBad
    mov %r15,%r10
    shl $5,%r10
    dec %r10
.LwmOutCheck:
    mov 736(%rsp),%r9
    test %r9,%r9
    jz .LwmBad
    test $7,%r9
    jnz .LwmBad
    add %r9,%r10
    jc .LwmBad
    mov %r10,760(%rsp)
    cmp %r13,%r10
    jb .LwmOutPlan
    lea 879(%r13),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmOutPlan:
    cmp %r12,%r10
    jb .LwmPreControl
    lea 175(%r12),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmPreControl:
    mov 144(%r12),%rax
    mov %rax,128(%rsp)
    mov 152(%r12),%rbx
    cmp $65535,%rbx
    ja .LwmBad
    mov 160(%r12),%rax
    mov %rax,136(%rsp)
    mov 168(%r12),%rax
    test %rax,%rax
    jz .LwmBad
    mov %rax,144(%rsp)
    # Verify descriptors and interval permissions before any program step.
    test %r15,%r15
    jz .LwmCopy
    test %r14,%r14
    jz .LwmBad
    test $7,%r14
    jnz .LwmBad
    mov %r15,%rax
    shl $5,%rax
    dec %rax
    add %r14,%rax
    jc .LwmBad
    cmpq $0,736(%rsp)
    je .LwmRegionStart
    mov 736(%rsp),%r9
    mov 760(%rsp),%r10
    cmp %r14,%r10
    jb .LwmOutEmpty
    mov %r15,%rax
    shl $5,%rax
    lea -1(%r14,%rax),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmOutEmpty:
    cmpq $5,184(%rsp)
    je .LwmRegionStart
    cmpq $4,184(%rsp)
    je .LwmResumeCheck
    mov 0(%r9),%rax
    or 8(%r9),%rax
    or 16(%r9),%rax
    or 24(%r9),%rax
    jnz .LwmBad
    jmp .LwmRegionStart
# V5 adopts exactly one byte owner, validated before changing either
# the descriptor or any writable grant. Empty released owners may have
# a nonzero generation. No aliases to the prior span survive adoption.
.LwmResumeCheck:
    mov 744(%rsp),%rax
    shl $5,%rax
    cmpq $1,16(%r14,%rax)
    jne .LwmBad
    push %r12
    mov %r9,%r12
    call .LregionCheck
    pop %r12
    test %eax,%eax
    jz .LwmBad
    cmpq $0,24(%r9)
    jne .LwmBad
    mov 8(%r9),%r10
    test %r10,%r10
    jz .LwmRegionStart
    mov 0(%r9),%rax
    lea -1(%rax,%r10),%r10
    cmp %r13,%r10
    jb .LwmResumePlan
    lea 879(%r13),%r11
    cmp %rax,%r11
    jae .LwmBad
.LwmResumePlan:
    cmp %r12,%r10
    jb .LwmResumeDesc
    lea 175(%r12),%r11
    cmp %rax,%r11
    jae .LwmBad
.LwmResumeDesc:
    cmp %r14,%r10
    jb .LwmRegionStart
    mov %r15,%r11
    shl $5,%r11
    lea -1(%r14,%r11),%r11
    cmp %rax,%r11
    jae .LwmBad
.LwmRegionStart:
    xor %r8d,%r8d
.LwmRegion:
    cmp %r15,%r8
    je .LwmCopy
    mov %r8,%rdi
    shl $5,%rdi
    add %r14,%rdi
    mov 16(%rdi),%rcx
    cmp $4,%rcx
    je .LwmWidthOK
    cmp $8,%rcx
    je .LwmWidthOK
    cmpq $2,184(%rsp)
    jb .LwmBad
    cmp $1,%rcx
    jne .LwmBad
    # V3 byte grants remain read-only; V4 permits fixed writable
    # bytes, V5 additionally permits owned byte regions.
    cmpq $4,184(%rsp)
    jae .LwmWidthOK
    bt %r8,160(%rsp)
    jc .LwmBad
    cmpq $3,184(%rsp)
    je .LwmWidthOK
    cmpq $0,24(%rdi)
    jne .LwmBad
.LwmWidthOK:
    cmpq $1,24(%rdi)
    ja .LwmBad
    bt %r8,160(%rsp)
    jnc .LwmFixedInput
    cmpq $1,24(%rdi)
    jne .LwmBad
    cmpq $0,0(%rdi)
    jne .LwmBad
    cmpq $0,8(%rdi)
    jne .LwmBad
.LwmFixedInput:
    mov 8(%rdi),%rax
    cmp $1,%rcx
    je .LwmByteExtent
    cmp $33554432,%rax
    ja .LwmBad
    jmp .LwmExtent
.LwmByteExtent:
    cmp $134217728,%rax
    ja .LwmBad
.LwmExtent:
    imul %rcx,%rax
    cmp $134217728,%rax
    ja .LwmBad
    test %rax,%rax
    jz .LwmNextRegion
    mov 0(%rdi),%r9
    test %r9,%r9
    jz .LwmBad
    dec %rcx
    test %rcx,%r9
    jnz .LwmBad
    dec %rax
    add %r9,%rax
    jc .LwmBad
    mov %rax,%r10                # inclusive end
    # No granted interval may alias this machine's active frame.
    cmp %r13,%r10
    jb .LwmFrameOK
    lea 879(%r13),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmFrameOK:
    cmpq $0,736(%rsp)
    je .LwmInputOutOK
    mov 736(%rsp),%rax
    cmp %rax,%r10
    jb .LwmResumeInput
    mov 760(%rsp),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmResumeInput:
    cmpq $4,184(%rsp)
    jne .LwmInputOutOK
    mov 736(%rsp),%rax
    mov 8(%rax),%rcx
    test %rcx,%rcx
    jz .LwmInputOutOK
    mov 0(%rax),%rax
    cmp %rax,%r10
    jb .LwmInputOutOK
    lea -1(%rax,%rcx),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmInputOutOK:
    cmpq $0,24(%rdi)
    je .LwmPairs
    # A writable grant must not cover the plan or region descriptors.
    cmp %r12,%r10
    jb .LwmCheckDesc
    lea 175(%r12),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmCheckDesc:
    cmp %r14,%r10
    jb .LwmPairs
    mov %r15,%rax
    shl $5,%rax
    lea -1(%r14,%rax),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmPairs:
    xor %r11d,%r11d
.LwmPair:
    cmp %r8,%r11
    je .LwmNextRegion
    mov %r11,%rsi
    shl $5,%rsi
    add %r14,%rsi
    mov 24(%rsi),%rax
    or 24(%rdi),%rax
    jz .LwmNextPair
    mov 8(%rsi),%rax
    test %rax,%rax
    jz .LwmNextPair
    imul 16(%rsi),%rax
    dec %rax
    add 0(%rsi),%rax
    cmp %r9,%rax
    jb .LwmNextPair
    cmp 0(%rsi),%r10
    jae .LwmBad
.LwmNextPair:
    inc %r11
    jmp .LwmPair
.LwmNextRegion:
    inc %r8
    jmp .LwmRegion
.LwmCopy:
    cmpq $5,184(%rsp)
    jne .LwmCopyReady
    # V6: every selected slot is a retained byte owner. All descriptors
    # and all live spans must validate before any ownership is moved.
    xor %r8d,%r8d
.LwmMultiOwner:
    cmp %r15,%r8
    je .LwmCopyReady
    mov %r8,%rdi
    shl $5,%rdi
    add 736(%rsp),%rdi
    bt %r8,160(%rsp)
    jc .LwmMultiSelected
    mov 0(%rdi),%rax
    or 8(%rdi),%rax
    or 16(%rdi),%rax
    or 24(%rdi),%rax
    jnz .LwmBad
    jmp .LwmMultiNext
.LwmMultiSelected:
    mov %r8,%rax
    shl $5,%rax
    cmpq $1,16(%r14,%rax)
    jne .LwmBad
    push %r12
    mov %rdi,%r12
    call .LregionCheck
    pop %r12
    test %eax,%eax
    jz .LwmBad
    cmpq $0,24(%rdi)
    jne .LwmBad
    mov 8(%rdi),%r10
    test %r10,%r10
    jz .LwmMultiNext
    mov 0(%rdi),%r9
    lea -1(%r9,%r10),%r10
    cmp %r13,%r10
    jb .LwmMultiPlan
    lea 879(%r13),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmMultiPlan:
    cmp %r12,%r10
    jb .LwmMultiDesc
    lea 175(%r12),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmMultiDesc:
    cmp %r14,%r10
    jb .LwmMultiOut
    mov %r15,%rax
    shl $5,%rax
    lea -1(%r14,%rax),%rax
    cmp %r9,%rax
    jae .LwmBad
.LwmMultiOut:
    cmp 736(%rsp),%r10
    jb .LwmMultiPairs
    cmp 760(%rsp),%r9
    jbe .LwmBad
.LwmMultiPairs:
    xor %r11d,%r11d
.LwmMultiPair:
    cmp %r15,%r11
    je .LwmMultiNext
    cmp %r8,%r11
    je .LwmMultiPairNext
    mov %r11,%rsi
    shl $5,%rsi
    bt %r11,160(%rsp)
    jnc .LwmMultiFixed
    # Only earlier retained owners have been checked. Later owners
    # will compare themselves against this one on their own pass.
    cmp %r8,%r11
    ja .LwmMultiPairNext
    add 736(%rsp),%rsi
    mov 8(%rsi),%rax
    jmp .LwmMultiPairExtent
.LwmMultiFixed:
    add %r14,%rsi
    mov 8(%rsi),%rax
    imul 16(%rsi),%rax
.LwmMultiPairExtent:
    test %rax,%rax
    jz .LwmMultiPairNext
    dec %rax
    add 0(%rsi),%rax
    cmp %r9,%rax
    jb .LwmMultiPairNext
    cmp 0(%rsi),%r10
    jae .LwmBad
.LwmMultiPairNext:
    inc %r11
    jmp .LwmMultiPair
.LwmMultiNext:
    inc %r8
    jmp .LwmMultiOwner
.LwmCopyReady:
    mov %r12,%rsi
    mov %r13,%rdi
    mov $16,%ecx
    rep movsq
    # Copy views; the plan never changes the caller's descriptor table.
    mov %r14,%rsi
    lea 224(%rsp),%r14
    mov %r14,%rdi
    mov %r15,%rcx
    shl $2,%rcx
    rep movsq
    lea 480(%rsp),%rdi
    xor %eax,%eax
    mov $32,%ecx
    rep stosq
    movq $1,216(%rsp)
    cmpq $5,184(%rsp)
    je .LwmMultiAdopt
    cmpq $4,184(%rsp)
    jne .LwmStep
    # Transfer the retained owner only after all preflight checks pass.
    # It returns on every normal exit; other private owners are cleaned.
    mov 744(%rsp),%rax
    shl $5,%rax
    mov 736(%rsp),%rsi
    lea 480(%r13,%rax),%rdi
    mov $4,%ecx
    rep movsq
    mov 480(%r13,%rax),%rdx
    mov %rdx,0(%r14,%rax)
    mov 488(%r13,%rax),%rdx
    mov %rdx,8(%r14,%rax)
    mov 736(%rsp),%rdi
    xor %eax,%eax
    mov $4,%ecx
    rep stosq
    movq $1,752(%rsp)
    jmp .LwmStep
.LwmMultiAdopt:
    xor %r8d,%r8d
.LwmMultiAdoptLoop:
    cmp %r15,%r8
    je .LwmStep
    bt %r8,160(%rsp)
    jnc .LwmMultiAdoptNext
    mov %r8,%rdx
    shl $5,%rdx
    mov 736(%rsp),%rsi
    add %rdx,%rsi
    lea 480(%r13,%rdx),%rdi
    mov $4,%ecx
    rep movsq
    mov 480(%r13,%rdx),%rax
    mov %rax,0(%r14,%rdx)
    mov 488(%r13,%rdx),%rax
    mov %rax,8(%r14,%rdx)
    mov 736(%rsp),%rdi
    add %rdx,%rdi
    xor %eax,%eax
    mov $4,%ecx
    rep stosq
.LwmMultiAdoptNext:
    inc %r8
    jmp .LwmMultiAdoptLoop
.LwmStep:
    cmpq $0,128(%rsp)
    je .LwmFuel
    decq 128(%rsp)
    cmp $65535,%rbx
    ja .LwmBad
    mov 136(%rsp),%rdi
    mov %rbx,%rsi
    xor %edx,%edx
    xor %ecx,%ecx
    call *144(%rsp)
    inc %rbx
    mov %rax,%rdx
    shr $32,%rdx
    test $0xff000000,%eax
    jnz .LwmBad
    mov %eax,%r8d
    shr $8,%r8d
    and $15,%r8d
    mov %eax,%r9d
    shr $12,%r9d
    and $15,%r9d
    mov %eax,%r10d
    shr $16,%r10d
    and $15,%r10d
    mov %eax,%r11d
    shr $20,%r11d
    and $15,%r11d
    and $255,%eax
    cmp $1,%eax
    je .LwmSet
    cmp $2,%eax
    je .LwmMov
    cmp $3,%eax
    je .LwmAdd
    cmp $4,%eax
    je .LwmSub
    cmp $5,%eax
    je .LwmShift
    cmp $6,%eax
    je .LwmAnd
    cmp $7,%eax
    je .LwmRead
    cmp $8,%eax
    je .LwmWrite
    cmp $9,%eax
    je .LwmRule
    cmp $10,%eax
    je .LwmEq
    cmp $11,%eax
    je .LwmNe
    cmp $12,%eax
    je .LwmLt
    cmp $13,%eax
    je .LwmJump
    cmp $14,%eax
    je .LwmHalt
    cmp $15,%eax
    je .LwmAddi
    cmpq $0,184(%rsp)
    je .LwmBad
    cmp $16,%eax
    je .LwmResize
    cmp $17,%eax
    je .LwmCount
    cmpq $2,184(%rsp)
    jb .LwmBad
    cmp $18,%eax
    je .LwmPublish
    cmp $19,%eax
    je .LwmReadLE
    cmp $20,%eax
    je .LwmReadPrefix
    cmp $21,%eax
    je .LwmPairPrefix
    cmpq $3,184(%rsp)
    jb .LwmBad
    cmp $22,%eax
    je .LwmWriteLE
    cmp $23,%eax
    je .LwmWritePrefix
    cmpq $4,184(%rsp)
    jb .LwmBad
    cmp $24,%eax
    je .LwmMoveBytes
    cmpq $5,184(%rsp)
    jb .LwmBad
    cmp $25,%eax
    je .LwmEqualBytes
    jmp .LwmBad
.LwmSet:
    movslq %edx,%rax
    jmp .LwmStore
.LwmMov:
    mov (%r13,%r9,8),%rax
    jmp .LwmStore
.LwmAdd:
    mov (%r13,%r9,8),%rax
    add (%r13,%r10,8),%rax
    jc .LwmBad
    jmp .LwmStore
.LwmSub:
    mov (%r13,%r9,8),%rax
    sub (%r13,%r10,8),%rax
    jc .LwmBad
    jmp .LwmStore
.LwmShift:
    cmp $63,%rdx
    ja .LwmBad
    mov %edx,%ecx
    mov (%r13,%r9,8),%rax
    shr %cl,%rax
    jmp .LwmStore
.LwmAnd:
    mov (%r13,%r9,8),%rax
    and %rdx,%rax
    jmp .LwmStore
.LwmRead:
    call .LwmAddress
    test %rdi,%rdi
    jz .LwmBad
    cmpq $1,16(%rsi)
    jne .LwmReadWide
    movzbl (%rdi),%eax
    jmp .LwmStore
.LwmReadWide:
    cmpq $4,16(%rsi)
    jne .LwmRead64
    mov (%rdi),%eax
    jmp .LwmStore
.LwmRead64:
    mov (%rdi),%rax
    jmp .LwmStore
.LwmReadLE:
    call .LwmAddress
    test %rdi,%rdi
    jz .LwmBad
    cmpq $1,16(%rsi)
    jne .LwmBad
    mov 8(%rsi),%rax
    sub (%r13,%r9,8),%rax
    cmp $4,%rax
    jb .LwmBad
    mov (%rdi),%eax
    jmp .LwmStore
# READ_PREFIX: width 1..8, zero-padded only beyond the granted end.
# No access beyond the grant, including a protected next page.
.LwmReadPrefix:
    call .LwmAddress
    test %rdi,%rdi
    jz .LwmBad
    cmpq $1,16(%rsi)
    jne .LwmBad
    mov (%r13,%r10,8),%rdx
    test %rdx,%rdx
    jz .LwmBad
    cmp $8,%rdx
    ja .LwmBad
    mov 8(%rsi),%rax
    sub (%r13,%r9,8),%rax
    cmp %rdx,%rax
    cmovb %rax,%rdx
    xor %eax,%eax
    xor %ecx,%ecx
.LwmPrefixByte:
    movzbl (%rdi),%esi
    shl %cl,%rsi
    or %rsi,%rax
    inc %rdi
    add $8,%ecx
    dec %rdx
    jnz .LwmPrefixByte
    jmp .LwmStore
# PAIR_PREFIX: two byte grants; callback returns 2 to continue,
# or a terminal event in 0..255. Result packs continued count/event.
# Fuel includes each pair (in addition to the instruction itself).
.LwmPairPrefix:
    test $0xff000000,%edx
    jnz .LwmBad
    mov %r8,768(%rsp)
    mov %edx,%eax
    and $65535,%eax
    mov %rax,776(%rsp)
    mov %edx,%eax
    shr $20,%eax
    and $15,%eax
    mov %rax,824(%rsp)
    shr $16,%edx
    and $15,%edx
    call .LwmAddress
    test %rdi,%rdi
    jz .LwmBad
    cmpq $1,16(%rsi)
    jne .LwmBad
    mov %rdi,784(%rsp)
    mov 8(%rsi),%rax
    sub (%r13,%r9,8),%rax
    mov %rax,792(%rsp)
    mov %r10,%r9
    mov 824(%rsp),%rdx
    call .LwmAddress
    test %rdi,%rdi
    jz .LwmBad
    cmpq $1,16(%rsi)
    jne .LwmBad
    mov %rdi,800(%rsp)
    mov 8(%rsi),%rax
    sub (%r13,%r9,8),%rax
    mov %rax,808(%rsp)
    movq $0,816(%rsp)
.LwmPairStep:
    cmpq $0,128(%rsp)
    je .LwmFuel
    decq 128(%rsp)
    mov 816(%rsp),%rax
    cmp 792(%rsp),%rax
    jae .LwmBad
    cmp 808(%rsp),%rax
    jae .LwmBad
    mov 784(%rsp),%rsi
    movzbl (%rsi,%rax),%esi
    mov 800(%rsp),%rdx
    movzbl (%rdx,%rax),%edx
    mov 776(%rsp),%rdi
    xor %ecx,%ecx
    call *144(%rsp)
    cmp $2,%rax
    jne .LwmPairEnd
    incq 816(%rsp)
    jmp .LwmPairStep
.LwmPairEnd:
    cmp $255,%rax
    ja .LwmBad
    mov 816(%rsp),%rdx
    shl $8,%rdx
    or %rdx,%rax
    mov 768(%rsp),%r8
    jmp .LwmStore
.LwmWrite:
    call .LwmAddress
    test %rdi,%rdi
    jz .LwmBad
    cmpq $1,24(%rsi)
    jne .LwmBad
    mov (%r13,%r10,8),%rax
    cmpq $1,16(%rsi)
    je .LwmWriteByte
    cmpq $4,16(%rsi)
    jne .LwmWrite64
    mov %eax,%ecx
    cmp %rcx,%rax
    jne .LwmBad
    mov %eax,(%rdi)
    jmp .LwmStep
.LwmWriteByte:
    cmp $255,%rax
    ja .LwmBad
    mov %al,(%rdi)
    jmp .LwmStep
# WRITE_LE32: byte index a, checked u32 value b, writable byte region.
.LwmWriteLE:
    call .LwmAddress
    test %rdi,%rdi
    jz .LwmBad
    cmpq $1,24(%rsi)
    jne .LwmBad
    cmpq $1,16(%rsi)
    jne .LwmBad
    mov 8(%rsi),%rax
    sub (%r13,%r9,8),%rax
    cmp $4,%rax
    jb .LwmBad
    mov (%r13,%r10,8),%rax
    mov %eax,%ecx
    cmp %rcx,%rax
    jne .LwmBad
    mov %eax,(%rdi)
    jmp .LwmStep
# WRITE_PREFIX: exact width c (1..8), value b; no partial/truncating store.
.LwmWritePrefix:
    call .LwmAddress
    test %rdi,%rdi
    jz .LwmBad
    cmpq $1,24(%rsi)
    jne .LwmBad
    cmpq $1,16(%rsi)
    jne .LwmBad
    mov (%r13,%r11,8),%rdx
    test %rdx,%rdx
    jz .LwmBad
    cmp $8,%rdx
    ja .LwmBad
    mov 8(%rsi),%rax
    sub (%r13,%r9,8),%rax
    cmp %rdx,%rax
    jb .LwmBad
    mov (%r13,%r10,8),%rax
    cmp $8,%rdx
    je .LwmWritePrefixByte
    lea (,%rdx,8),%rcx
    mov %rax,%rsi
    shr %cl,%rsi
    test %rsi,%rsi
    jnz .LwmBad
.LwmWritePrefixByte:
    mov %al,(%rdi)
    shr $8,%rax
    inc %rdi
    dec %rdx
    jnz .LwmWritePrefixByte
    jmp .LwmStep
# MOVE_BYTES: a=source offset, b=destination offset, c=byte count;
# imm low nibble=source slot, next nibble=destination slot. Both byte
# grants must cover the entire interval before writing. Overlap is
# handled like memmove (only within the same writable grant). A zero
# length permits an end offset. Fuel charges one unit for each byte.
.LwmMoveBytes:
    test $0xffffff00,%edx
    jnz .LwmBad
    mov %edx,%eax
    and $15,%eax
    cmp %r15,%rax
    jae .LwmBad
    shl $5,%rax
    lea (%r14,%rax),%rsi
    cmpq $1,16(%rsi)
    jne .LwmBad
    shr $4,%edx
    cmp %r15,%rdx
    jae .LwmBad
    shl $5,%rdx
    lea (%r14,%rdx),%rdi
    cmpq $1,16(%rdi)
    jne .LwmBad
    cmpq $1,24(%rdi)
    jne .LwmBad
    mov (%r13,%r11,8),%rcx
    mov 8(%rsi),%rax
    sub (%r13,%r9,8),%rax
    jb .LwmBad
    cmp %rcx,%rax
    jb .LwmBad
    mov 8(%rdi),%rax
    sub (%r13,%r10,8),%rax
    jb .LwmBad
    cmp %rcx,%rax
    jb .LwmBad
    cmp %rcx,128(%rsp)
    jb .LwmFuel
    sub %rcx,128(%rsp)
    test %rcx,%rcx
    jz .LwmStep
    mov 0(%rsi),%rsi
    add (%r13,%r9,8),%rsi
    mov 0(%rdi),%rdi
    add (%r13,%r10,8),%rdi
    cmp %rsi,%rdi
    jbe .LwmMoveForward
    lea -1(%rsi,%rcx),%rsi
    lea -1(%rdi,%rcx),%rdi
    std
    rep movsb
    cld
    jmp .LwmStep
.LwmMoveForward:
    rep movsb
    jmp .LwmStep
# V6 bounded equality: two complete byte ranges, no writes. The
# destination register is d; one fuel unit per byte regardless of mismatch.
.LwmEqualBytes:
    test $0xffffff00,%edx
    jnz .LwmBad
    mov %edx,%eax
    and $15,%eax
    cmp %r15,%rax
    jae .LwmBad
    shl $5,%rax
    lea (%r14,%rax),%rsi
    cmpq $1,16(%rsi)
    jne .LwmBad
    shr $4,%edx
    cmp %r15,%rdx
    jae .LwmBad
    shl $5,%rdx
    lea (%r14,%rdx),%rdi
    cmpq $1,16(%rdi)
    jne .LwmBad
    mov (%r13,%r11,8),%rcx
    mov 8(%rsi),%rax
    sub (%r13,%r9,8),%rax
    jb .LwmBad
    cmp %rcx,%rax
    jb .LwmBad
    mov 8(%rdi),%rax
    sub (%r13,%r10,8),%rax
    jb .LwmBad
    cmp %rcx,%rax
    jb .LwmBad
    cmp %rcx,128(%rsp)
    jb .LwmFuel
    sub %rcx,128(%rsp)
    mov $1,%eax
    test %rcx,%rcx
    jz .LwmStore
    mov 0(%rsi),%rsi
    add (%r13,%r9,8),%rsi
    mov 0(%rdi),%rdi
    add (%r13,%r10,8),%rdi
    cld
    repe cmpsb
    mov $0,%eax
    sete %al
    jmp .LwmStore
.LwmWrite64:
    mov %rax,(%rdi)
    jmp .LwmStep
.LwmRule:
    mov %r8,152(%rsp)
    mov %rdx,%rdi
    mov (%r13,%r9,8),%rsi
    mov (%r13,%r10,8),%rdx
    mov (%r13,%r11,8),%rcx
    call *144(%rsp)
    mov 152(%rsp),%r8
    jmp .LwmStore
.LwmEq:
    mov (%r13,%r9,8),%rax
    cmp (%r13,%r10,8),%rax
    je .LwmJump
    jmp .LwmStep
.LwmNe:
    mov (%r13,%r9,8),%rax
    cmp (%r13,%r10,8),%rax
    jne .LwmJump
    jmp .LwmStep
.LwmLt:
    mov (%r13,%r9,8),%rax
    cmp (%r13,%r10,8),%rax
    jb .LwmJump
    jmp .LwmStep
.LwmJump:
    cmp $65535,%rdx
    ja .LwmBad
    mov %rdx,%rbx
    jmp .LwmStep
# RESIZE checks authority and leaves ownership in the private table.
# After successful provider call revalidate against all other grants,
# caller control structures and our stack before exposing the new view.
.LwmCount:
    cmp %r15,%rdx
    jae .LwmBad
    shl $5,%rdx
    mov 8(%r14,%rdx),%rax
    jmp .LwmStore
.LwmResize:
    cmp %r15,%rdx
    jae .LwmBad
    bt %rdx,160(%rsp)
    jnc .LwmBad
    mov %rdx,208(%rsp)          # slot
    shl $5,%rdx
    lea 480(%r13,%rdx),%rdi
    mov 8(%rdi),%rax
    mov %rax,152(%rsp)          # previous bytes
    mov (%r13,%r9,8),%rsi
    mov 16(%r14,%rdx),%rdx
    test %rsi,%rsi
    jnz .LwmResizeCall
    xor %edx,%edx
.LwmResizeCall:
    mov 168(%rsp),%rcx
    call ailig_region_resize_v1
    cmp $1,%rax
    je .LwmAllocFail
    test %rax,%rax
    jnz .LwmBad
    mov 208(%rsp),%r8
    mov %r8,%rdx
    shl $5,%rdx
    lea 480(%r13,%rdx),%rsi
    lea (%r14,%rdx),%rdi
    mov 0(%rsi),%r9
    mov 8(%rsi),%rax
    mov %r9,0(%rdi)
    xor %edx,%edx
    divq 16(%rdi)
    test %rdx,%rdx
    jnz .LwmProviderTrap
    mov %rax,8(%rdi)
    mov 8(%rsi),%r10
    test %r10,%r10
    jz .LwmStep
    dec %r10
    add %r9,%r10               # inclusive end; region_resize checked wrap
    cmp %r13,%r10
    jb .LwmResizePlan
    lea 879(%r13),%rax
    cmp %r9,%rax
    jae .LwmProviderTrap
.LwmResizePlan:
    cmp %r12,%r10
    jb .LwmResizeDesc
    lea 175(%r12),%rax
    cmp %r9,%rax
    jae .LwmProviderTrap
.LwmResizeDesc:
    mov 176(%rsp),%rcx
    cmp %rcx,%r10
    jb .LwmResizePairs
    mov %r15,%rax
    shl $5,%rax
    lea -1(%rcx,%rax),%rax
    cmp %r9,%rax
    jae .LwmProviderTrap
.LwmResizePairs:
    cmpq $2,184(%rsp)
    jb .LwmResizeOutOK
    mov 736(%rsp),%rax
    cmp %rax,%r10
    jb .LwmResizeOutOK
    mov 760(%rsp),%rax
    cmp %r9,%rax
    jae .LwmProviderTrap
.LwmResizeOutOK:
    xor %r11d,%r11d
.LwmResizePair:
    cmp %r15,%r11
    je .LwmZeroTail
    cmp %r8,%r11
    je .LwmResizeNext
    mov %r11,%rcx
    shl $5,%rcx
    add %r14,%rcx
    mov 8(%rcx),%rax
    test %rax,%rax
    jz .LwmResizeNext
    imul 16(%rcx),%rax
    dec %rax
    add 0(%rcx),%rax
    cmp %r9,%rax
    jb .LwmResizeNext
    cmp 0(%rcx),%r10
    jae .LwmProviderTrap
.LwmResizeNext:
    inc %r11
    jmp .LwmResizePair
.LwmZeroTail:
    mov 8(%rsi),%rcx
    sub 152(%rsp),%rcx
    jbe .LwmStep
    mov %r9,%rdi
    add 152(%rsp),%rdi
    xor %eax,%eax
    rep stosb
    jmp .LwmStep
.LwmAllocFail:
    xor %eax,%eax
    mov $3,%edx
    jmp .LwmReturn
.LwmProviderTrap:
    ud2
.LwmAddi:
    mov (%r13,%r9,8),%rax
    movslq %edx,%rdx
    test %rdx,%rdx
    js .LwmNegative
    add %rdx,%rax
    jc .LwmBad
    jmp .LwmStore
.LwmNegative:
    neg %rdx
    sub %rdx,%rax
    jc .LwmBad
.LwmStore:
    mov %rax,(%r13,%r8,8)
    jmp .LwmStep
.LwmPublish:
    cmpq $5,184(%rsp)
    jae .LwmBad
    cmp 744(%rsp),%rdx
    jne .LwmBad
    shl $5,%rdx
    cmpq $0,488(%r13,%rdx)
    je .LwmBad
    movq $1,752(%rsp)
.LwmHalt:
    mov (%r13,%r9,8),%rax
    xor %edx,%edx
    jmp .LwmReturn
.LwmFuel:
    xor %eax,%eax
    mov $1,%edx
    jmp .LwmReturn
.LwmBad:
    xor %eax,%eax
    mov $2,%edx
.LwmReturn:
    mov %rax,192(%rsp)
    mov %rdx,200(%rsp)
    cmpq $0,216(%rsp)
    je .LwmRestore
    cmpq $0,160(%rsp)
    je .LwmRestore
    cmpq $5,184(%rsp)
    je .LwmMultiReturn
    xor %ebx,%ebx
.LwmCleanup:
    cmp %r15,%rbx
    je .LwmFinish
    cmpq $0,752(%rsp)
    je .LwmCleanupOwned
    cmp 744(%rsp),%rbx
    je .LwmCleanupNext
.LwmCleanupOwned:
    bt %rbx,160(%rsp)
    jnc .LwmCleanupNext
    mov %rbx,%rdi
    shl $5,%rdi
    lea 480(%r13,%rdi),%rdi
    cmpq $0,8(%rdi)
    je .LwmCleanupNext
    xor %esi,%esi
    xor %edx,%edx
    mov 168(%rsp),%rcx
    call ailig_region_resize_v1
    test %rax,%rax
    jnz .LwmProviderTrap
.LwmCleanupNext:
    inc %rbx
    jmp .LwmCleanup
.LwmFinish:
    cmpq $0,752(%rsp)
    je .LwmRestore
    mov 744(%rsp),%rax
    shl $5,%rax
    lea 480(%r13,%rax),%rsi
    mov 736(%rsp),%rdi
    mov $4,%ecx
    rep movsq
    jmp .LwmRestore
.LwmMultiReturn:
    xor %ebx,%ebx
.LwmMultiReturnLoop:
    cmp %r15,%rbx
    je .LwmRestore
    bt %rbx,160(%rsp)
    jnc .LwmMultiReturnNext
    mov %rbx,%rax
    shl $5,%rax
    lea 480(%r13,%rax),%rsi
    mov 736(%rsp),%rdi
    add %rax,%rdi
    mov $4,%ecx
    rep movsq
.LwmMultiReturnNext:
    inc %rbx
    jmp .LwmMultiReturnLoop
.LwmRestore:
    mov 192(%rsp),%rax
    mov 200(%rsp),%rdx
    add $832,%rsp
    pop %r15
    pop %r14
    pop %r13
    pop %r12
    pop %rbx
    ret
# Address resolution: return RDI=address or null and RSI=descriptor.
# Preserves machine operand index registers (r8..r11).
.LwmAddress:
    xor %edi,%edi
    cmp %r15,%rdx
    jae .LwmAddressDone
    mov %rdx,%rsi
    shl $5,%rsi
    add %r14,%rsi
    mov (%r13,%r9,8),%rax
    cmp 8(%rsi),%rax
    jae .LwmAddressDone
    imul 16(%rsi),%rax
    add 0(%rsi),%rax
    mov %rax,%rdi
.LwmAddressDone:
    ret
.size ailig_word_machine_v3,.-ailig_word_machine_v3
.size ailig_word_machine_v4,.-ailig_word_machine_v4
.size ailig_word_machine_v5,.-ailig_word_machine_v5
.size ailig_word_machine_v6,.-ailig_word_machine_v6
.endif

# Private temporary regions. The caller supplies the previous logical size.
# Action 263 rounds both extents. A failed resize leaves the old mapping live.
.ifndef .Ltokens
.globl ailig_temp_resize
.hidden ailig_temp_resize
.type ailig_temp_resize,@function
ailig_temp_resize:
    push %rdi
    mov $263,%edi
    call ailig_module_main
    pop %rdi
    cmp $-1,%rax
    je .LtempFail
    mov %eax,%esi
    shr $32,%rax
    mov %rax,%rdx
    test %rdi,%rdi
    jnz .LtempExisting
    test %rsi,%rsi
    jnz .LtempFail
    test %rdx,%rdx
    jz .LtempFail
    mov %rdx,%rsi
    mov $3,%edx
    mov $34,%r10d
    mov $-1,%r8
    xor %r9d,%r9d
    mov $9,%eax
    jmp .LtempCall
.LtempExisting:
    test %rsi,%rsi
    jz .LtempFail
    mov %rdi,%rax
    cmp %rsi,%rdx
    je .LtempReturn
    test %rdx,%rdx
    jz .LtempRelease
    mov $1,%r10d  # MREMAP_MAYMOVE
    mov $25,%eax
.LtempCall:
    syscall
    test %rax,%rax
    js .LtempFail
.LtempReturn:
    ret
.LtempRelease:
    mov $11,%eax
    syscall
    test %rax,%rax
    jz .LtempReturn
    # A non-null result signals a violated ownership contract on release.
    mov %rdi,%rax
    ret
.LtempFail:
    xor %eax,%eax
    ret
.size ailig_temp_resize,.-ailig_temp_resize

# Explicit Linux provider for heap ABI v1, never invoked implicitly.
# Context is NULL; the currently supported allocation shape is one u64.
.globl ailig_heap_allocate_v1
.hidden ailig_heap_allocate_v1
.type ailig_heap_allocate_v1,@function
ailig_heap_allocate_v1:
    test %rdi,%rdi
    jnz .LheapAllocFail
    cmp $8,%rsi
    jne .LheapAllocFail
    cmp $8,%rdx
    jne .LheapAllocFail
    xor %esi,%esi
    jmp ailig_temp_resize
.LheapAllocFail:
    xor %eax,%eax
    ret
.size ailig_heap_allocate_v1,.-ailig_heap_allocate_v1

.globl ailig_heap_release_v1
.hidden ailig_heap_release_v1
.type ailig_heap_release_v1,@function
ailig_heap_release_v1:
    test %rdi,%rdi
    jnz .LheapReleaseFail
    test %rsi,%rsi
    jz .LheapReleaseFail
    test $7,%rsi
    jnz .LheapReleaseFail
    cmp $8,%rdx
    jne .LheapReleaseFail
    cmp $8,%rcx
    jne .LheapReleaseFail
    mov %rsi,%rdi
    mov $8,%esi
    xor %edx,%edx
    jmp ailig_temp_resize
.LheapReleaseFail:
    mov $1,%eax
    ret
.size ailig_heap_release_v1,.-ailig_heap_release_v1

.endif

.ifdef .Lstandalone
.globl _start
_start:
    mov (%rsp),%rdi
    lea 8(%rsp),%rsi
    call main
    mov %eax,%edi
    mov $60,%eax
    syscall
.endif

.section .rodata
.Lmissing: .ascii "source: cannot open input\n"
.section .note.GNU-stack,"",@progbits
