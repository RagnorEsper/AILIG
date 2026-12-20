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
    unsigned outgoing = inputs->count > 6 ? ((inputs->count - 6 + 1) / 2) * 16 : 0;
    unsigned i = 0;
    for (node a = inputs + 1; a < inputs + inputs->span; a += a->span, ++i) {
        unsigned src = slot_amd64(f,a);
        if (i < 6) emit(out,"    movq %u(%%rsp), %s\n",src,arg_regs[i]);
        else {
            if (i == 6) emit(out,"    movq %%rsp, %%r11\n    subq $%u, %%rsp\n",outgoing);
            emit(out,"    movq %u(%%r11), %%rax\n    movq %%rax, %u(%%rsp)\n",src,8*(i-6));
        }
    }
    emit(out,"    call .L%s_%u\n",f->component,(unsigned)id);
    if (outgoing) emit(out,"    addq $%u, %%rsp\n",outgoing);
}

static void binary_amd64(struct json_buf *out, struct frame_amd64 *f,
                         const char *op, unsigned right) {
    static const struct { const char *op, *ins; } simple[] = {
        {"bool.and","andq"}, {"bool.or","orq"}, {"u64.and","andq"}, {"u64.or","orq"},
        {"u64.xor","xorq"}, {"u64.add.wrapping","addq"}, {"u64.sub.wrapping","subq"},
        {"u64.mul.wrapping","imulq"}, {NULL,NULL}
    };
    for (size_t i = 0; simple[i].op; ++i) {
        if (!strcmp(op,simple[i].op)) {
            emit(out,"    %s %u(%%rsp), %%rax\n",simple[i].ins,right);
            return;
        }
    }
    if (strncmp(op,"u64.",4)) { out->error = -1; return; }
    op += 4;
    static const struct { const char *op, *cc; } comparisons[] = {
        {"eq","e"}, {"lt","b"}, {"le","be"}, {"gt","a"}, {"ge","ae"}, {NULL,NULL}
    };
    for (size_t i = 0; comparisons[i].op; ++i) {
        if (!strcmp(op,comparisons[i].op)) {
            emit(out,"    cmpq %u(%%rsp), %%rax\n    set%s %%al\n    movzbl %%al, %%eax\n",
                 right,comparisons[i].cc);
            return;
        }
    }
    if (!strcmp(op,"mul.saturating")) {
        emit(out,"    mulq %u(%%rsp)\n    testq %%rdx, %%rdx\n"
                 "    movq $-1, %%rdx\n    cmovneq %%rdx, %%rax\n",right);
        return;
    }
    if (!strcmp(op,"add.saturating") || !strcmp(op,"sub.saturating")) {
        emit(out,"    %.3sq %u(%%rsp), %%rax\n    movq $%d, %%rdx\n    cmovcq %%rdx, %%rax\n",
             op,right,*op == 'a' ? -1 : 0);
        return;
    }
    f->trap = 1;
    if (!strcmp(op,"shr") || !strcmp(op,"shl")) {
        emit(out,"    movl %u(%%rsp), %%ecx\n    cmpl $64, %%ecx\n"
                 "    jae %s_overflow\n    %sq %%cl, %%rax\n",right,f->symbol,op);
    } else if (!strcmp(op,"rem") || !strcmp(op,"div.checked")) {
        emit(out,"    cmpq $0, %u(%%rsp)\n    je %s_overflow\n"
                 "    xorq %%rdx, %%rdx\n    divq %u(%%rsp)\n",right,f->symbol,right);
        if (*op == 'r') emit(out,"    movq %%rdx, %%rax\n");
    } else if (!strcmp(op,"mul.checked") || !strcmp(op,"add.checked") || !strcmp(op,"sub.checked")) {
        emit(out,"    %.3sq %u(%%rsp)%s\n    jc %s_overflow\n",op,right,
             *op == 'm' ? "" : ", %rax",f->symbol);
    } else out->error = -1;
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
        if (!strcmp(op,"bool.not")) emit(out,"    xorq $1, %%rax\n");
        else if (!strcmp(op,"u64.not")) emit(out,"    notq %%rax\n");
        else if (!strcmp(op,"u64.to-u32.checked")) {
            f->trap = 1;
            emit(out,"    movl %%eax, %%edx\n    cmpq %%rdx, %%rax\n    jne %s_overflow\n",f->symbol);
        } else if (inputs->count == 2) binary_amd64(out,f,op,slot_amd64(f,first+first->span));
        else out->error = -1;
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

static void function_amd64(struct json_buf *out, struct records *functions, node body,
                           const char *component, unsigned id, const char *exported) {
    node blocks = member(body,"blocks");
    const char *entry = str_field(body,"entry_block");
    struct frame_amd64 f = {.component=component, .names=scope_new(),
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
    unsigned frame = ((offset + 7) & ~15u) + 8;
    if (exported) emit(out,".globl %s\n.type %s,@function\n%s:\n",exported,exported,exported);
    emit(out,"%s:\n    subq $%u, %%rsp\n",f.symbol,frame);
    for (i = 0; i < functions->items[id].count; ++i) {
        unsigned dst = f.base[first] + 8*i;
        if (i < 6) emit(out,"    movq %s, %u(%%rsp)\n",arg_regs[i],dst);
        else emit(out,"    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n",
                  frame + 8 + 8*(i-6),dst);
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
        function_amd64(&out,c->functions,b,component,id,*symbol ? symbol : NULL);
    }
    if (out.error) free(out.data);
    else *assembly = out.data;
    return out.error;
}
