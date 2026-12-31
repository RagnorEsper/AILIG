/* Hosted reference and exhaustive native template test; never linked into the native reader. */
static const char *const freestanding_formats[]={
        "ret\n9:\nud2\n.size ailig_entry,.-ailig_entry\n.section .note.GNU-stack,\"\",@progbits\n", /* 0 */
        "mov %u(%%rsi), %s\nmov %s, %u(%%rdi)\n", /* 1 */
        "movb $0, %u(%%rdi)\n", /* 2 */
        "cmpb $0, %u(%%rsi)\njne 9f\n", /* 3 */
        "movq %%rdi, %%rax\nsubq %%rsi, %%rax\ncmpq $%u, %%rax\njb 9f\nmovq %%rsi, %%rax\nsubq %%rdi, %%rax\ncmpq $%u, %%rax\njb 9f\n", /* 4 */
        "testq $%u, %s\njnz 9f\n", /* 5 */
        "testq %s, %s\njz 9f\n", /* 6 */
        ".text\n.globl ailig_entry\n.hidden ailig_entry\n.type ailig_entry,@function\nailig_entry:\n", /* 7 */
        "{\"bodies\":[", /* 8 */
        "],\"op\":\"record.make\",\"outputs\":[{\"name\":\"value\",\"type_sha256\":\"%s\"}]}],\"parameters\":[{\"name\":\"%s\",\"type_sha256\":\"%s\"}],\"terminator\":{\"kind\":\"return\",\"value\":{\"source\":\"%s:value\",\"type_sha256\":\"%s\"}}}]", /* 9 */
        "%s{\"name\":\"%s\",\"source\":\"%s:value\",\"type_sha256\":\"%s\"}", /* 10 */
        "{\"effects\":[],\"id\":\"%s\",\"inputs\":[", /* 11 */
        "{\"effects\":[],\"id\":\"%s\",\"inputs\":[{\"name\":\"value\",\"source\":\"param:%s\",\"type_sha256\":\"%s\"}],\"op\":\"record.get\",\"outputs\":[{\"name\":\"value\",\"type_sha256\":\"%s\"}],\"selector\":\"%s\"},", /* 12 */
        "{\"blocks\":[{\"name\":\"entry\",\"operations\":[", /* 13 */
        "{\"kind\":\"primitive\",\"name\":\"%s\"}", /* 14 */
        "{\"abi\":\"ailig\",\"effects\":[],\"kind\":\"function\",\"parameters\":[%s],\"result\":%s}", /* 15 */
        "\n    return %s\nend\n", /* 16 */
        " %s", /* 17 */
        " = record.make", /* 18 */
        "    let %s:", /* 19 */
        "    let %s:%s = record.get %s %s\n", /* 20 */
        ")\n", /* 21 */
        "\n  block entry(%s:", /* 22 */
        ") -> ", /* 23 */
        "ailig 0.4\nmodule %s\nprofile freestanding\nexport fn main(%s:", /* 24 */
        ">", /* 25 */
        "],\"kind\":\"record\"}", /* 26 */
        "{\"name\":\"%s\",\"type\":{\"kind\":\"primitive\",\"name\":\"%s\"}}", /* 27 */
        "%s:%s", /* 28 */
        ",", /* 29 */
        "record<", /* 30 */
        "{\"fields\":[", /* 31 */
        "    movq %u(%%rsp), %%rax\n    jmp ailig_entry_return\nailig_entry_return:\n    addq $%u, %%rsp\n    ret\n.size ailig_entry,.-ailig_entry\n.section .note.GNU-stack,\"\",@progbits\n", /* 32 */
        "    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n", /* 33 */
        ".text\n.globl ailig_entry\n.hidden ailig_entry\n.type ailig_entry,@function\nailig_entry:\n    subq $%u, %%rsp\n    movq %%rdi, 0(%%rsp)\n    movq %%rsi, 8(%%rsp)\n    jmp ailig_entry_block0\nailig_entry_block0:\n", /* 34 */
        "    movq %u(%%rsp), %%rax\n    addq $%u, %%rsp\n    ret\nailig_entry_invalid_buffer:\n    ud2\n.size ailig_entry,.-ailig_entry\n.section .note.GNU-stack,\"\",@progbits\n", /* 35 */
        "    leaq %u(%%rsp), %%rax\n", /* 36 */
        "    movabsq $0x%llx, %%rax\n    movq %%rax, %u(%%rsp)\n", /* 37 */
        "    movq (%%rcx), %%rax\n", /* 38 */
        "    movq %%rax, (%%rcx)\n", /* 39 */
        "    movq %%rax, %u(%%rsp)\n", /* 40 */
        "    leaq (%%rcx,%%rax,8), %%rax\n", /* 41 */
        "    jae ailig_entry_invalid_buffer\n", /* 42 */
        "    cmpq $%u, %%rax\n", /* 43 */
        "    movq %u(%%rsp), %%rax\n", /* 44 */
        "    movq %u(%%rsp), %%rcx\n", /* 45 */
        "    movq %%rdx, 16(%%rsp)\n", /* 46 */
        "    movq %%rdi, 0(%%rsp)\n    movq %%rsi, 8(%%rsp)\n", /* 47 */
        "    testq %%rdi, %%rdi\n    jz ailig_entry_invalid_buffer\n    testq $7, %%rdi\n    jnz ailig_entry_invalid_buffer\n    movabsq $%llu, %%rax\n    addq %%rdi, %%rax\n    jc ailig_entry_invalid_buffer\n", /* 48 */
        ".text\n.globl ailig_entry\n.hidden ailig_entry\n.type ailig_entry,@function\nailig_entry:\n    subq $%u, %%rsp\n", /* 49 */
        "],\"terminator\":{\"kind\":\"return\",\"value\":{\"source\":\"%s\",\"type_sha256\":\"%s\"}}}]", /* 50 */
        "%s{\"name\":\"%s\",\"type_sha256\":\"%s\"}", /* 51 */
        "],\"parameters\":[", /* 52 */
        "return {\"value\":{\"source\":\"%s\",\"type\":\"u64\"}}\nendblock\nend\n", /* 53 */
        "%s}%s", /* 54 */
        ",\"op\":\"%s\",\"outputs\":[{\"name\":\"value\",\"type_sha256\":\"%s\"}]", /* 55 */
        "]", /* 56 */
        ",{\"name\":\"%s\",\"source\":\"%s\",\"%s\":\"%s\"}", /* 57 */
        "\"inputs\":[{\"name\":\"%s\",\"source\":\"%s\",\"%s\":\"%s\"}", /* 58 */
        "],\"name\":\"value\",\"%s\":\"%s\"}", /* 59 */
        "%s%llu", /* 60 */
        "\"inputs\":[{\"literal\":[", /* 61 */
        "\"id\":\"%s\",", /* 62 */
        "{%s%s", /* 63 */
        "let %s:%s = %s ", /* 64 */
        "]\n", /* 65 */
        ",{\"name\":\"%s\",\"type\":\"u64\"}", /* 66 */
        "block entry = [{\"name\":\"%s\",\"type\":\"%s\"},{\"name\":\"%s\",\"type\":\"u64\"}", /* 67 */
        "fn main = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":true,\"parameters\":[\"%s\",\"u64\"%s],\"result\":\"u64\"}\n", /* 68 */
        "type unit = {\"kind\":\"primitive\",\"name\":\"unit\"}\n", /* 69 */
        "type ref = {\"access\":\"unique\",\"kind\":\"reference\",\"region\":\"local\",\"target\":{\"kind\":\"primitive\",\"name\":\"u64\"}}\ntype u64 = {\"kind\":\"primitive\",\"name\":\"u64\"}\n", /* 70 */
        "type buf = %s\n", /* 71 */
        "type array = %s\ntype unit = {\"kind\":\"primitive\",\"name\":\"unit\"}\n", /* 72 */
        "ailig memory 0.4\nmodule %s\nprofile freestanding\n", /* 73 */
        "{\"abi\":\"ailig\",\"effects\":[\"memory\"],\"kind\":\"function\",\"parameters\":[%s,{\"kind\":\"primitive\",\"name\":\"u64\"}%s],\"result\":{\"kind\":\"primitive\",\"name\":\"u64\"}}", /* 74 */
        "{\"access\":\"unique\",\"kind\":\"reference\",\"region\":\"local\",\"target\":%s}", /* 75 */
        "{\"element\":{\"kind\":\"primitive\",\"name\":\"u64\"},\"kind\":\"array\",\"length\":%u}", /* 76 */
        "{\"functions\":[{\"export\":true,\"name\":\"main\",\"type_sha256\":\"%s\"}],\"module\":\"%s\"", /* 77 */
        "%s", /* 78 */
        "{\"abi\":\"ailig\",\"effects\":[\"memory\"],\"kind\":\"function\",\"parameters\":[%s,%s],\"result\":%s}", /* 79 */
        "type ref = %s\ntype %s = %s\n", /* 80 */
        "fn main = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":true,\"parameters\":[\"ref\",\"%s\"],\"result\":\"%s\"}\n", /* 81 */
        "block entry = [{\"name\":\"%s\",\"type\":\"ref\"},{\"name\":\"%s\",\"type\":\"%s\"}", /* 82 */
        "return {\"value\":{\"source\":\"%s\",\"type\":\"%s\"}}\nendblock\nend\n", /* 83 */
        "    testq %%rdi, %%rdi\n    jz ailig_entry_invalid_buffer\n    testq $%u, %%rdi\n    jnz ailig_entry_invalid_buffer\n    movabsq $%llu, %%rax\n    addq %%rdi, %%rax\n    jc ailig_entry_invalid_buffer\n", /* 84 */
        "    movl %%eax, (%%rcx)\n", /* 85 */
        "    movb %%al, (%%rcx)\n", /* 86 */
        "    movl (%%rcx), %%eax\n", /* 87 */
        "    movzbq (%%rcx), %%rax\n", /* 88 */
        "    movl %%esi, %%esi\n", /* 89 */
        "    movzbl %%sil, %%esi\n", /* 90 */
        "block %s = [", /* 91 */
        "{\"name\":\"%s\",\"type\":\"%s\"}", /* 92 */
        "{\"name\":\"%s\",\"operations\":[", /* 93 */
        "jump {\"arguments\":[", /* 94 */
        "],\"target\":\"%s\"}\nendblock\n", /* 95 */
        "],\"terminator\":{\"arguments\":[", /* 96 */
        "],\"kind\":\"jump\",\"target\":\"%s\"}}", /* 97 */
        "{\"source\":\"%s\",\"%s\":\"%s\"}", /* 98 */
        "    testq %%%s, %%%s\n    jz ailig_entry_invalid_buffer\n    testq $7, %%%s\n    jnz ailig_entry_invalid_buffer\n    movabsq $7, %%rax\n    addq %%%s, %%rax\n    jc ailig_entry_invalid_buffer\n", /* 99 */
        "    cmpq %%rdi, %%rsi\n    je ailig_entry_invalid_buffer\n", /* 100 */
        "    movq %%%s, %u(%%rsp)\n", /* 101 */
        "ailig_entry_block%u:\n", /* 102 */
        "    jmp ailig_entry_block%u\n", /* 103 */
        "    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n", /* 104 */
        "endblock\n", /* 105 */
        "return {\"value\":{\"source\":\"%s\",\"type\":\"u64\"}}\nendblock\n", /* 106 */
        "fn main = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":true,\"parameters\":[\"%s\",\"%s\"],\"result\":\"u64\"}\n", /* 107 */
        "end\n", /* 108 */
        "type bool = {\"kind\":\"primitive\",\"name\":\"bool\"}\n", /* 109 */
        "branch {\"condition\":", /* 110 */
        "],\"false_arguments\":[", /* 111 */
        ",\"false_arguments\":[", /* 112 */
        "],\"false_target\":\"%s\",\"true_arguments\":[", /* 113 */
        "],\"false_target\":\"%s\",\"kind\":\"branch\",\"true_arguments\":[", /* 114 */
        "],\"true_target\":\"%s\"}\nendblock\n", /* 115 */
        "],\"true_target\":\"%s\"}}", /* 116 */
        "{\"value\":{\"source\":\"%s\",\"type_sha256\":\"%s\"},\"kind\":\"return\"}", /* 117 */
        "],\"terminator\":{\"kind\":\"return\",\"value\":{\"source\":\"%s\",\"type_sha256\":\"%s\"}}}", /* 118 */
        "    movq %u(%%rsp), %%rax\n    addq $%u, %%rsp\n    ret\n", /* 119 */
        "ailig_entry_invalid_buffer:\n    ud2\n.size ailig_entry,.-ailig_entry\n.section .note.GNU-stack,\"\",@progbits\n", /* 120 */
        "],\"terminator\":{\"condition\":", /* 121 */
        "]", /* 122 */
        "fn %s = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":%s,\"parameters\":[\"ref\",\"%s\"],\"result\":\"u64\"}\n", /* 123 */
        "{\"functions\":[", /* 124 */
        "%s{\"export\":%s,\"name\":\"%s\",\"type_sha256\":\"%s\"}", /* 125 */
        "],\"module\":\"%s\"", /* 126 */
        "{\"callee\":\"%s\",\"effects\":[\"memory\"],", /* 127 */
        "\"inputs\":[{\"name\":\"arg0000\",\"source\":\"%s\",\"%s\":\"%s\"},{\"name\":\"arg0001\",\"source\":\"%s\",\"%s\":\"%s\"}]", /* 128 */
        ",\"ownership\":\"borrow\"}%s", /* 129 */
        ".text\n.type %s,@function\n%s:\n    subq $%u, %%rsp\n", /* 130 */
        "    testq %%%s, %%%s\n    jz %s_invalid_buffer\n    testq $7, %%%s\n    jnz %s_invalid_buffer\n    movabsq $7, %%rax\n    addq %%%s, %%rax\n    jc %s_invalid_buffer\n", /* 131 */
        "    cmpq %%rdi, %%rsi\n    je %s_invalid_buffer\n", /* 132 */
        "%s_block%u:\n", /* 133 */
        "    jmp %s_block%u\n", /* 134 */
        "    movq %u(%%rsp), %%rdi\n    movq %u(%%rsp), %%rsi\n    call %s\n    movq %%rax, %u(%%rsp)\n", /* 135 */
        "%s_invalid_buffer:\n    ud2\n.size %s,.-%s\n", /* 136 */
        ".section .note.GNU-stack,\"\",@progbits\n", /* 137 */
        ".Lailig_entry_fn%u", /* 138 */
        "fn %s = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":%s,\"parameters\":[\"ref\",\"ref\",\"u64\"],\"result\":\"u64\"}\n", /* 139 */
        "{\"abi\":\"ailig\",\"effects\":[\"memory\"],\"kind\":\"function\",\"parameters\":[%s,%s,%s],\"result\":%s}", /* 140 */
        "fn %s = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":%s,\"parameters\":[\"ref\",\"%s\"],\"result\":\"%s\"}\n", /* 141 */
        "fn %s = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":%s,\"parameters\":[\"ref\",\"ref\",\"u64\"],\"result\":\"%s\"}\n", /* 142 */
        "return {\"value\":{\"source\":\"%s\",\"type\":\"%s\"}}\nendblock\n", /* 143 */
        "\"inputs\":[{\"name\":\"arg0000\",\"source\":\"%s\",\"%s\":\"%s\"},{\"name\":\"arg0001\",\"source\":\"%s\",\"%s\":\"%s\"},{\"name\":\"arg0002\",\"source\":\"%s\",\"%s\":\"%s\"}]", /* 144 */
        "    movq %u(%%rsp), %%rdi\n    movq %u(%%rsp), %%rsi\n    movq %u(%%rsp), %%rdx\n    call %s\n    movq %%rax, %u(%%rsp)\n", /* 145 */
        "\"inputs\":[{\"literal\":%llu,\"name\":\"literal\",\"%s\":\"%s\"}]", /* 146 */
        "{\"element\":{\"kind\":\"primitive\",\"name\":\"u8\"},\"kind\":\"array\",\"length\":%u}", /* 147 */
        "type u8 = %s\n", /* 148 */
        "    leaq (%%rcx,%%rax), %%rax\n", /* 149 */
        "{\"element\":{\"kind\":\"primitive\",\"name\":\"u8\"},\"kind\":\"slice\"}", /* 150 */
        "type ref = %s\ntype span = %s\n", /* 151 */
        "type u64 = %s\n", /* 152 */
        "    testq %%rsi, %%rsi\n    jz ailig_entry_span_ready\n    testq %%rdi, %%rdi\n    jz ailig_entry_invalid_buffer\n    movq %%rsi, %%rax\n    decq %%rax\n    addq %%rdi, %%rax\n    jc ailig_entry_invalid_buffer\nailig_entry_span_ready:\n    movq %%rdi, 0(%%rsp)\n    movq %%rdx, 8(%%rsp)\n    movq %%rsi, %u(%%rsp)\n", /* 153 */
        "    movq %%rcx, 16(%%rsp)\n", /* 154 */
        "    movzbq %%al, %%rax\n", /* 155 */
        ".text\n.globl ailig_entry_heap_v1\n.hidden ailig_entry_heap_v1\n.type ailig_entry_heap_v1,@function\nailig_entry_heap_v1:\n    subq $%u, %%rsp\n", /* 156 */
        "    testq %%rcx, %%rcx\n    jz ailig_entry_heap_v1_invalid_buffer\n    testq %%r8, %%r8\n    jz ailig_entry_heap_v1_invalid_buffer\n    movq %%rdx, %u(%%rsp)\n    movq %%rcx, %u(%%rsp)\n    movq %%r8, %u(%%rsp)\n", /* 157 */
        "    movq $0, %u(%%rsp)\n", /* 158 */
        "    movq %u(%%rsp), %%rdi\n    movq $8, %%rsi\n    movq $8, %%rdx\n    call *%u(%%rsp)\n    testq %%rax, %%rax\n    jz ailig_entry_heap_v1_invalid_buffer\n    testq $7, %%rax\n    jnz ailig_entry_heap_v1_invalid_buffer\n    cmpq 0(%%rsp), %%rax\n    je ailig_entry_heap_v1_invalid_buffer\n", /* 159 */
        "    cmpq %u(%%rsp), %%rax\n    je ailig_entry_heap_v1_invalid_buffer\n", /* 160 */
        "    movq %%rcx, (%%rax)\n", /* 161 */
        "    movq %u(%%rsp), %%rdi\n    movq %u(%%rsp), %%rsi\n    movq $8, %%rdx\n    movq $8, %%rcx\n    call *%u(%%rsp)\n    testq %%rax, %%rax\n    jnz ailig_entry_heap_v1_invalid_buffer\n", /* 162 */
    };
