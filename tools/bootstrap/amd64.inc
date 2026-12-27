/* System V AMD64, GNU as syntax. Only called on checked scalar CIR.
   External symbols come exclusively from the fixed bootstrap ABI. */
static const struct bootstrap_export {
    const char *component, *entry;
    unsigned argc;
} exports_amd64[] = {
    {"lexeme","scan",3}, {"declaration","signature",3}, {"declaration","body",5},
    {"value","main",4}, {"flow","main",4}, {"graph","main",4}, {"module","main",3},
    {"module","shafeed",2}, {"module","shapermute",3}, {"module","sharound",5}, {"module","shaschedule",2}
};

static const char *const arg_regs[] = {"%rdi","%rsi","%rdx","%rcx","%r8","%r9"};

struct frame_amd64 {
    const struct cir_check *check;
    const char *component;
    char symbol[64];
    struct scope *names, *args, *values;
    uint32_t *base;
    int trap;
};

static unsigned slot_amd64(struct frame_amd64 *f, node input) {
    return (unsigned)cir_binding(f->values,f->args,str_field(input,"source"));
}

static void call_amd64(struct json_buf *out, struct frame_amd64 *f, struct records *functions,
                       const char *callee, node inputs) {
    uint64_t id = scope_get(functions->ids,callee,strlen(callee));
    if (id == UINT64_MAX) { out->error = -1; return; }
    uint64_t size = ailig_module_main(87,1,cj_count(inputs));
    if (size > 8*MAX_ITEMS || size % 16) { out->error = -1; return; }
    unsigned outgoing = (unsigned)size;
    unsigned i = 0;
    for (node a = inputs + 1; a < cj_end(inputs); a = cj_next(a,cj_end(inputs)), ++i) {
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

/* Event 51 returns up to seven mnemonic bytes and a one-based operand
   form. Never interpret a generated string as a printf format. */
static void render_amd64(struct json_buf *out, struct frame_amd64 *f,
                         uint64_t plan, unsigned right) {
    if (plan <= 1) { out->error = -1; return; }
    while (plan && !out->error) {
        uint64_t line = ailig_declaration_body(51,plan & 255,0,0,0);
        plan >>= 8;
        char mnemonic[8] = {0};
        for (unsigned i = 0; i < 7; ++i) mnemonic[i] = (char)(line >> (8*i));
        switch (line >> 56) {
        case 1: emit(out,"    %s %u(%%rsp), %%rax\n",mnemonic,right); break;
        case 2: emit(out,"    %s $1, %%rax\n",mnemonic); break;
        case 3: emit(out,"    %s %%rax\n",mnemonic); break;
        case 4: emit(out,"    %s %u(%%rsp), %%ecx\n",mnemonic,right); break;
        case 5: emit(out,"    %s $64, %%ecx\n",mnemonic); break;
        case 6: f->trap = 1; emit(out,"    %s %s_overflow\n",mnemonic,f->symbol); break;
        case 7: emit(out,"    %s %%cl, %%rax\n",mnemonic); break;
        case 8: emit(out,"    %s $0, %u(%%rsp)\n",mnemonic,right); break;
        case 9: emit(out,"    %s %%rdx, %%rdx\n",mnemonic); break;
        case 10: emit(out,"    %s %u(%%rsp)\n",mnemonic,right); break;
        case 11: emit(out,"    %s %%rdx, %%rax\n",mnemonic); break;
        case 12: emit(out,"    %s $-1, %%rdx\n",mnemonic); break;
        case 13: emit(out,"    %s $0, %%rdx\n",mnemonic); break;
        case 14: emit(out,"    %s %%al\n",mnemonic); break;
        case 15: emit(out,"    %s %%al, %%eax\n",mnemonic); break;
        case 16: emit(out,"    %s %%eax, %%edx\n",mnemonic); break;
        default: out->error = -1; return;
        }
    }
}

static void operation_amd64(struct json_buf *out, struct frame_amd64 *f,
                            struct records *functions, node v, unsigned dest) {
    const char *op = str_field(v,"op"), *id = str_field(v,"id");
    node inputs = member(v,"inputs"), first = inputs + 1;
    unsigned operation = cir_operation(op);
    if (operation == 2) {
        uint64_t value;
        if (!cir_literal(member(first,"literal"),port_type(f->check,first),&value)) {
            out->error = -1;
            return;
        }
        emit(out,"    movabsq $0x%llx, %%rax\n",(unsigned long long)value);
    } else if (operation == 1) {
        call_amd64(out,f,functions,str_field(v,"callee"),inputs);
    } else {
        emit(out,"    movq %u(%%rsp), %%rax\n",slot_amd64(f,first));
        node second = cj_count(inputs) == 2 ? cj_end(first) : NULL;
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
    unsigned dst = ailig_cell32_read(f->base+id,0);
    for (node a = args + 1; a < cj_end(args); a = cj_next(a,cj_end(args)), dst += 8)
        emit(out,"    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n",slot_amd64(f,a),dst);
    emit(out,"    jmp %s_block%u\n",f->symbol,(unsigned)id);
}

static void block_amd64(struct json_buf *out, struct frame_amd64 *f,
                        struct records *functions, node block, unsigned index) {
    node params = member(block,"parameters"), ops = member(block,"operations");
    unsigned offset = ailig_cell32_read(f->base+index,0);
    emit(out,"%s_block%u:\n",f->symbol,index);
    for (node p = params + 1; p < cj_end(params); p = cj_next(p,cj_end(params)), offset += 8) {
        const char *key = str_field(p,"name");
        if (scope_put(f->args,key,strlen(key),offset) != 1) { out->error = -2; return; }
    }
    for (node op = ops + 1; op < cj_end(ops) && !out->error; op = cj_next(op,cj_end(ops)), offset += 8)
        operation_amd64(out,f,functions,op,offset);
    if (out->error) return;
    node end = member(block,"terminator");
    unsigned action = cir_terminator(str_field(end,"kind"));
    if (action == 1) {
        emit(out,"    movq %u(%%rsp), %%rax\n    jmp %s_return\n",
             slot_amd64(f,member(end,"value")),f->symbol);
    } else if (action == 2) {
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
                            .base=table_new(cj_count(blocks),sizeof(unsigned))};
    if (!f.names || !f.base) { out->error = -2; goto done; }
    render(f.symbol,sizeof(f.symbol),".L%s_%u",component,id);
    unsigned offset = 0, i = 0;
    for (node b = blocks + 1; b < cj_end(blocks); b = cj_next(b,cj_end(blocks)), ++i) {
        const char *name = str_field(b,"name");
        if (scope_put(f.names,name,strlen(name),i) != 1) { out->error = -2; goto done; }
        ailig_cell32_write(f.base+i,offset);
        offset += 8 * (cj_count(member(b,"parameters")) + cj_count(member(b,"operations")));
    }
    uint64_t first = scope_get(f.names,entry,strlen(entry));
    if (first == UINT64_MAX) { out->error = -1; goto done; }
    /* The return address consumes eight bytes at entry. Align before calls. */
    uint64_t size = ailig_module_main(87,0,offset);
    if (size < offset || size > offset + 8 || size % 16 != 8) { out->error = -1; goto done; }
    unsigned frame = (unsigned)size;
    if (exported) emit(out,".globl %s\n.type %s,@function\n%s:\n",exported,exported,exported);
    emit(out,"%s:\n    subq $%u, %%rsp\n",f.symbol,frame);
    unsigned argc=signature_at(&functions->items[id]).count;
    for (i = 0; i < argc; ++i) {
        unsigned dst = ailig_cell32_read(f.base+first,0) + 8*i;
        uint64_t place = ailig_module_main(87,2,i);
        if (place < 6) emit(out,"    movq %s, %u(%%rsp)\n",arg_regs[place],dst);
        else if (place < 8 || place > 8*MAX_ITEMS || place % 8) { out->error = -1; goto done; }
        else emit(out,"    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n",
                  frame + (unsigned)place,dst);
    }
    emit(out,"    jmp %s_block%u\n",f.symbol,(unsigned)first);
    i = 0;
    for (node b = blocks + 1; !out->error && b < cj_end(blocks); b = cj_next(b,cj_end(blocks)), ++i) {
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
    temp_release(f.base,cj_count(blocks)*sizeof(*f.base));
}

static int public_amd64(node entries,const char *name) {
    node a=entries+1;
    while (a<cj_end(entries) && strcmp(a->text,name)) a=cj_next(a,cj_end(entries));
    return a<cj_end(entries);
}

static int assembly_amd64(struct cir_check *c, struct layout_output *assembly) {
    node root = c->root, entries = member(root,"entrypoints"), bodies = member(root,"bodies");
    const char *module = str_field(member(root,"interface"),"module");
    if (strncmp(module,"bootstrap.",10)) return -1;
    const char *component = module + 10;
    size_t required = 0;
    for (size_t i = 0; i < sizeof(exports_amd64)/sizeof(exports_amd64[0]); ++i) {
        const struct bootstrap_export *e = &exports_amd64[i];
        if (strcmp(component,e->component)) continue;
        uint64_t id = scope_get(c->functions->ids,e->entry,strlen(e->entry));
        int optional=!strcmp(component,"module") && strcmp(e->entry,"main");
        int public=public_amd64(entries,e->entry);
        if (!public && optional) continue;
        if (id == UINT64_MAX || !public) return -1;
        struct signature_view sig=signature_at(&c->functions->items[id]);
        if (sig.count != e->argc || sig.result != T_U64) return -1;
        for (size_t j = 0; j < sig.count; ++j)
            if (parameter_type(&c->functions->params[sig.first+j]) != T_U64) return -1;
        ++required;
    }
    if (!required) return -1;
    struct json_buf out = output_buffer(assembly);
    emit(&out,".text\n");
    unsigned id = 0;
    for (node b = bodies + 1; !out.error && b < cj_end(bodies); b = cj_next(b,cj_end(bodies)), ++id) {
        const char *name = str_field(b,"function");
        char symbol[64] = {0};
        for (size_t j = 0; j < sizeof(exports_amd64)/sizeof(exports_amd64[0]); ++j) {
            const struct bootstrap_export *e = &exports_amd64[j];
            if (!strcmp(component,e->component) && !strcmp(name,e->entry) &&
                public_amd64(entries,name))
                render(symbol,sizeof(symbol),"ailig_%s_%s",e->component,e->entry);
        }
        function_amd64(&out,c,b,component,id,*symbol ? symbol : NULL);
    }
    output_finish(assembly,&out,out.error);
    return out.error;
}
