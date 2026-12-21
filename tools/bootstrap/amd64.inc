/* System V AMD64, GNU as syntax. Only called on checked scalar CIR.
   External symbols come exclusively from the fixed bootstrap ABI. */
static const struct bootstrap_export {
    const char *component, *entry;
    unsigned argc;
} exports_amd64[] = {
    {"lexeme","scan",3}, {"declaration","signature",3}, {"declaration","body",5},
    {"value","main",4}, {"flow","main",4}, {"graph","main",4}, {"module","main",3}
};

static const char *const arg_regs[] = {"%rdi","%rsi","%rdx","%rcx","%r8","%r9"};

struct frame_amd64 {
    const struct cir_check *check;
    const char *component;
    char symbol[64];
    struct scope *names, *args, *values;
    unsigned *base;
    int trap;
};

static unsigned slot_amd64(struct frame_amd64 *f, node input) {
    const char *ref = str_field(input,"source");
    size_t n = strlen(ref);
    /* The validator rejects the only ambiguous binding, param:value. */
    uint64_t offset = UINT64_MAX;
    if (n > 6 && !strcmp(ref+n-6,":value"))
        offset = scope_get(f->values,ref,n-6);
    if (offset == UINT64_MAX && !strncmp(ref,"param:",6))
        offset = scope_get(f->args,ref+6,n-6);
    return (unsigned)offset;
}

static void call_amd64(struct json_buf *out, struct frame_amd64 *f, struct records *functions,
                       const char *callee, node inputs) {
    uint64_t id = scope_get(functions->ids,callee,strlen(callee));
    if (id == UINT64_MAX) { out->error = -1; return; }
    uint64_t size = ailig_module_main(87,1,inputs->count);
    if (size > 8*MAX_ITEMS || size % 16) { out->error = -1; return; }
    unsigned outgoing = (unsigned)size;
    unsigned i = 0;
    for (node a = inputs + 1; a < inputs + inputs->span; a += a->span, ++i) {
        unsigned src = slot_amd64(f,a);
        uint64_t place = ailig_module_main(87,2,i);
        if (place < 6) emit(out,"    movq %u(%%rsp), %s\n",src,arg_regs[place]);
        else {
            if (place < 8 || place > outgoing || place % 8) { out->error = -1; return; }
            if (place == 8) emit(out,"    movq %%rsp, %%r11\n    subq $%u, %%rsp\n",outgoing);
            emit(out,"    movq %u(%%r11), %%rax\n    movq %%rax, %u(%%rsp)\n",src,(unsigned)place-8);
        }
    }
    emit(out,"    call .L%s_%u\n",f->component,(unsigned)id);
    if (outgoing) emit(out,"    addq $%u, %%rsp\n",outgoing);
}

/* Each byte selects one instruction. Opcodes and their order are produced
   by declaration.instruction. The renderer never interpolates source text. */
static void render_amd64(struct json_buf *out, struct frame_amd64 *f,
                         uint64_t plan, unsigned right) {
    if (plan <= 1) { out->error = -1; return; }
    while (plan && !out->error) {
        unsigned op = plan & 255;
        plan >>= 8;
        switch (op) {
        case 2: emit(out,"    andq %u(%%rsp), %%rax\n",right); break;
        case 3: emit(out,"    orq %u(%%rsp), %%rax\n",right); break;
        case 4: emit(out,"    xorq $1, %%rax\n"); break;
        case 5: emit(out,"    xorq %u(%%rsp), %%rax\n",right); break;
        case 6: emit(out,"    notq %%rax\n"); break;
        case 7: emit(out,"    movl %u(%%rsp), %%ecx\n",right); break;
        case 8: emit(out,"    cmpl $64, %%ecx\n"); break;
        case 9: case 13: case 21: case 36:
            f->trap = 1;
            emit(out,"    %s %s_overflow\n",op==9 ? "jae" : op==13 ? "je" :
                 op==21 ? "jc" : "jne",f->symbol);
            break;
        case 10: emit(out,"    shlq %%cl, %%rax\n"); break;
        case 11: emit(out,"    shrq %%cl, %%rax\n"); break;
        case 12: emit(out,"    cmpq $0, %u(%%rsp)\n",right); break;
        case 14: emit(out,"    xorq %%rdx, %%rdx\n"); break;
        case 15: emit(out,"    divq %u(%%rsp)\n",right); break;
        case 16: emit(out,"    movq %%rdx, %%rax\n"); break;
        case 17: emit(out,"    addq %u(%%rsp), %%rax\n",right); break;
        case 18: emit(out,"    subq %u(%%rsp), %%rax\n",right); break;
        case 19: emit(out,"    imulq %u(%%rsp), %%rax\n",right); break;
        case 20: emit(out,"    mulq %u(%%rsp)\n",right); break;
        case 22: emit(out,"    movq $-1, %%rdx\n"); break;
        case 23: emit(out,"    movq $0, %%rdx\n"); break;
        case 24: emit(out,"    cmovcq %%rdx, %%rax\n"); break;
        case 25: emit(out,"    testq %%rdx, %%rdx\n"); break;
        case 26: emit(out,"    cmovneq %%rdx, %%rax\n"); break;
        case 27: emit(out,"    cmpq %u(%%rsp), %%rax\n",right); break;
        case 28: case 29: case 30: case 31: case 32: {
            static const char *const codes[] = {"e","b","be","a","ae"};
            emit(out,"    set%s %%al\n",codes[op-28]);
            break;
        }
        case 33: emit(out,"    movzbl %%al, %%eax\n"); break;
        case 34: emit(out,"    movl %%eax, %%edx\n"); break;
        case 35: emit(out,"    cmpq %%rdx, %%rax\n"); break;
        default: out->error = -1; return;
        }
    }
}

static void operation_amd64(struct json_buf *out, struct frame_amd64 *f,
                            struct records *functions, node v, unsigned dest) {
    const char *op = str_field(v,"op"), *id = str_field(v,"id");
    node inputs = member(v,"inputs"), first = inputs + 1;
    if (!strncmp(op,"const.",6)) {
        node lit = member(first,"literal");
        unsigned long long value = 0;
        if (*lit->raw == 't') value = 1;
        else if (*lit->raw != 'f')
            for (size_t i = 0; i < lit->bytes; ++i) value = value * 10 + (lit->raw[i] - '0');
        emit(out,"    movabsq $0x%llx, %%rax\n",value);
    } else if (!strcmp(op,"call.pure")) {
        call_amd64(out,f,functions,str_field(v,"callee"),inputs);
    } else {
        emit(out,"    movq %u(%%rsp), %%rax\n",slot_amd64(f,first));
        node second = inputs->count == 2 ? first + first->span : NULL;
        uint64_t plan = scalar_operation(op, port_type(f->check,first),
            second ? port_type(f->check,second) : 0, port_type(f->check,member(v,"outputs")+1));
        render_amd64(out,f,plan,second ? slot_amd64(f,second) : 0);
    }
    if (scope_put(f->values,id,strlen(id),dest) != 1) out->error = -2;
    emit(out,"    movq %%rax, %u(%%rsp)\n",dest);
}

static void edge_amd64(struct json_buf *out, struct frame_amd64 *f, const char *target, node args) {
    uint64_t id = scope_get(f->names,target,strlen(target));
    if (id == UINT64_MAX) { out->error = -1; return; }
    unsigned dst = f->base[id];
    for (node a = args + 1; a < args + args->span; a += a->span, dst += 8)
        emit(out,"    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n",slot_amd64(f,a),dst);
    emit(out,"    jmp %s_block%u\n",f->symbol,(unsigned)id);
}

static void block_amd64(struct json_buf *out, struct frame_amd64 *f,
                        struct records *functions, node block, unsigned index) {
    node params = member(block,"parameters"), ops = member(block,"operations");
    unsigned offset = f->base[index];
    emit(out,"%s_block%u:\n",f->symbol,index);
    for (node p = params + 1; p < params + params->span; p += p->span, offset += 8) {
        const char *key = str_field(p,"name");
        if (scope_put(f->args,key,strlen(key),offset) != 1) { out->error = -2; return; }
    }
    for (node op = ops + 1; op < ops + ops->span && !out->error; op += op->span, offset += 8)
        operation_amd64(out,f,functions,op,offset);
    if (out->error) return;
    node end = member(block,"terminator");
    const char *kind = str_field(end,"kind");
    if (!strcmp(kind,"return")) {
        emit(out,"    movq %u(%%rsp), %%rax\n    jmp %s_return\n",
             slot_amd64(f,member(end,"value")),f->symbol);
    } else if (!strcmp(kind,"jump")) {
        edge_amd64(out,f,str_field(end,"target"),member(end,"arguments"));
    } else {
        emit(out,"    cmpq $0, %u(%%rsp)\n    je %s_block%u_false\n",
             slot_amd64(f,member(end,"condition")),f->symbol,index);
        edge_amd64(out,f,str_field(end,"true_target"),member(end,"true_arguments"));
        emit(out,"%s_block%u_false:\n",f->symbol,index);
        edge_amd64(out,f,str_field(end,"false_target"),member(end,"false_arguments"));
    }
}

static void function_amd64(struct json_buf *out, struct cir_check *check, node body,
                           const char *component, unsigned id, const char *exported) {
    node blocks = member(body,"blocks");
    const char *entry = str_field(body,"entry_block");
    struct records *functions = check->functions;
    struct frame_amd64 f = {.check=check, .component=component, .names=scope_new(),
                            .base=calloc(blocks->count,sizeof(unsigned))};
    if (!f.names || !f.base) { out->error = -2; goto done; }
    snprintf(f.symbol,sizeof(f.symbol),".L%s_%u",component,id);
    unsigned offset = 0, i = 0;
    for (node b = blocks + 1; b < blocks + blocks->span; b += b->span, ++i) {
        const char *name = str_field(b,"name");
        if (scope_put(f.names,name,strlen(name),i) != 1) { out->error = -2; goto done; }
        f.base[i] = offset;
        offset += 8 * (member(b,"parameters")->count + member(b,"operations")->count);
    }
    uint64_t first = scope_get(f.names,entry,strlen(entry));
    if (first == UINT64_MAX) { out->error = -1; goto done; }
    /* The return address consumes eight bytes at entry. Align before calls. */
    uint64_t size = ailig_module_main(87,0,offset);
    if (size < offset || size > offset + 8 || size % 16 != 8) { out->error = -1; goto done; }
    unsigned frame = (unsigned)size;
    if (exported) emit(out,".globl %s\n.type %s,@function\n%s:\n",exported,exported,exported);
    emit(out,"%s:\n    subq $%u, %%rsp\n",f.symbol,frame);
    for (i = 0; i < functions->items[id].count; ++i) {
        unsigned dst = f.base[first] + 8*i;
        uint64_t place = ailig_module_main(87,2,i);
        if (place < 6) emit(out,"    movq %s, %u(%%rsp)\n",arg_regs[place],dst);
        else if (place < 8 || place > 8*MAX_ITEMS || place % 8) { out->error = -1; goto done; }
        else emit(out,"    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n",
                  frame + (unsigned)place,dst);
    }
    emit(out,"    jmp %s_block%u\n",f.symbol,(unsigned)first);
    i = 0;
    for (node b = blocks + 1; !out->error && b < blocks + blocks->span; b += b->span, ++i) {
        f.args = scope_new();
        f.values = scope_new();
        if (!f.args || !f.values) out->error = -2;
        else block_amd64(out,&f,functions,b,i);
        scope_free(f.args);
        scope_free(f.values);
    }
    emit(out,"%s_return:\n    addq $%u, %%rsp\n    ret\n",f.symbol,frame);
    if (f.trap) emit(out,"%s_overflow:\n    ud2\n",f.symbol);
    if (exported) emit(out,".size %s,.-%s\n",exported,exported);
done:
    scope_free(f.names);
    free(f.base);
}

static int assembly_amd64(struct cir_check *c, char **assembly) {
    node root = c->root, entries = member(root,"entrypoints"), bodies = member(root,"bodies");
    const char *module = str_field(member(root,"interface"),"module");
    if (strncmp(module,"bootstrap.",10)) return -1;
    const char *component = module + 10;
    size_t required = 0;
    for (size_t i = 0; i < sizeof(exports_amd64)/sizeof(exports_amd64[0]); ++i) {
        const struct bootstrap_export *e = &exports_amd64[i];
        if (strcmp(component,e->component)) continue;
        uint64_t id = scope_get(c->functions->ids,e->entry,strlen(e->entry));
        if (id == UINT64_MAX) return -1;
        struct signature sig = c->functions->items[id];
        if (sig.count != e->argc || sig.result != T_U64) return -1;
        for (size_t j = 0; j < sig.count; ++j)
            if (c->functions->params[sig.first+j].type != T_U64) return -1;
        node a = entries + 1;
        while (a < entries + entries->span && strcmp(a->text,e->entry)) a += a->span;
        if (a == entries + entries->span) return -1;
        ++required;
    }
    if (!required) return -1;
    struct json_buf out = {0};
    emit(&out,".text\n");
    unsigned id = 0;
    for (node b = bodies + 1; !out.error && b < bodies + bodies->span; b += b->span, ++id) {
        const char *name = str_field(b,"function");
        char symbol[64] = {0};
        for (size_t j = 0; j < sizeof(exports_amd64)/sizeof(exports_amd64[0]); ++j) {
            const struct bootstrap_export *e = &exports_amd64[j];
            if (!strcmp(component,e->component) && !strcmp(name,e->entry))
                snprintf(symbol,sizeof(symbol),"ailig_%s_%s",e->component,e->entry);
        }
        function_amd64(&out,c,b,component,id,*symbol ? symbol : NULL);
    }
    if (out.error) free(out.data);
    else *assembly = out.data;
    return out.error;
}
