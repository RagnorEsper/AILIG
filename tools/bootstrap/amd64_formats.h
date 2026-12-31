/* Hosted reference and native format-bank oracle. */
static const char *const amd64_formats[]={
    "    movq %u(%%rsp), %s\n", /* 0 */
    "    movq %%rsp, %%r11\n    subq $%u, %%rsp\n", /* 1 */
    "    movq %u(%%r11), %%rax\n    movq %%rax, %u(%%rsp)\n", /* 2 */
    "    call .L%s_%u\n", /* 3 */
    "    addq $%u, %%rsp\n", /* 4 */
    "    %s %u(%%rsp), %%rax\n", /* 5 */
    "    %s $1, %%rax\n", /* 6 */
    "    %s %%rax\n", /* 7 */
    "    %s %u(%%rsp), %%ecx\n", /* 8 */
    "    %s $64, %%ecx\n", /* 9 */
    "    %s %s_overflow\n", /* 10 */
    "    %s %%cl, %%rax\n", /* 11 */
    "    %s $0, %u(%%rsp)\n", /* 12 */
    "    %s %%rdx, %%rdx\n", /* 13 */
    "    %s %u(%%rsp)\n", /* 14 */
    "    %s %%rdx, %%rax\n", /* 15 */
    "    %s $-1, %%rdx\n", /* 16 */
    "    %s $0, %%rdx\n", /* 17 */
    "    %s %%al\n", /* 18 */
    "    %s %%al, %%eax\n", /* 19 */
    "    %s %%eax, %%edx\n", /* 20 */
    "    movabsq $0x%llx, %%rax\n", /* 21 */
    "    movq %u(%%rsp), %%rax\n", /* 22 */
    "    movq %%rax, %u(%%rsp)\n", /* 23 */
    "    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n", /* 24 */
    "    jmp %s_block%u\n", /* 25 */
    "%s_block%u:\n", /* 26 */
    "    movq %u(%%rsp), %%rax\n    jmp %s_return\n", /* 27 */
    "    cmpq $0, %u(%%rsp)\n    je %s_block%u_false\n", /* 28 */
    "%s_block%u_false:\n", /* 29 */
    ".L%s_%u", /* 30 */
    ".globl %s\n.type %s,@function\n%s:\n", /* 31 */
    "%s:\n    subq $%u, %%rsp\n", /* 32 */
    "    movq %s, %u(%%rsp)\n", /* 33 */
    "%s_return:\n    addq $%u, %%rsp\n    ret\n", /* 34 */
    "%s_overflow:\n    ud2\n", /* 35 */
    ".size %s,.-%s\n", /* 36 */
    ".text\n", /* 37 */
    "ailig_%s_%s", /* 38 */
    "%rdi", /* 39 */
    "%rsi", /* 40 */
    "%rdx", /* 41 */
    "%rcx", /* 42 */
    "%r8", /* 43 */
    "%r9", /* 44 */
};
