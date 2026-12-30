/* System V AMD64, GNU as syntax. Only called on checked scalar CIR.
   External symbols come exclusively from the fixed bootstrap ABI. */
struct bootstrap_export {
    char component[16],entry[16];
    unsigned argc,optional;
};

enum { AMD64_EXPORTS=16 };
static int export_amd64(unsigned index,struct bootstrap_export *e) {
    if (index>=AMD64_EXPORTS) return 0;
#ifdef AILIG_NATIVE_TEMP
    for (unsigned field=0;field<4;field++) {
        uint64_t word=ailig_module_main(735,index,field);
        char *dst=field<2 ? e->component+8*field : e->entry+8*(field-2);
        for (unsigned j=0;j<8;j++) dst[j]=(char)(word>>(8*j));
    }
    uint64_t meta=ailig_module_main(735,index,4);
    if (meta==UINT64_MAX || !(meta&255) || (meta&255)>6 || (meta>>8)>1 ||
        !memchr(e->component,0,sizeof e->component) || !memchr(e->entry,0,sizeof e->entry)) return 0;
    e->argc=(unsigned)(meta&255);
    e->optional=(unsigned)(meta>>8);
#else
    static const struct bootstrap_export exports[]={
        {"lexeme","scan",3,0}, {"declaration","signature",3,0}, {"declaration","body",5,0},
        {"value","main",4,0}, {"flow","main",4,0}, {"graph","core",4,0}, {"module","main",3,0},
        {"module","shafeed",2,1}, {"module","shapermute",3,1}, {"module","sharound",5,1},
        {"module","shaschedule",2,1}, {"module","normalizebyte",2,1},
        {"graphplans","main",4,0}, {"layoutplans","main",4,0}, {"controlplans","main",4,0}, {"decodeplans","main",4,0}
    };
    *e=exports[index];
#endif
    return 1;
}

enum { AMD64_REGISTER_BASE=39, AMD64_FORMAT_COUNT=45, AMD64_TEXT_CAP=129 };

static const char *amd64_text(unsigned id,char text[AMD64_TEXT_CAP]) {
#ifdef AILIG_NATIVE_TEMP
    if (id>=AMD64_FORMAT_COUNT) return NULL;
    return native_text_bank(727,id,text,AMD64_TEXT_CAP);
#else
    (void)text;
    #include "amd64_formats.h"
    return id<sizeof amd64_formats/sizeof *amd64_formats ? amd64_formats[id] : NULL;
#endif
}

#ifdef AILIG_NATIVE_TEMP
static void emit_amd64_input(struct json_buf *out,unsigned id,struct format_input input) {
#else
static void emit_amd64(struct json_buf *out,unsigned id,...) {
#endif
    if (out->error) return;
    char text[AMD64_TEXT_CAP];
    const char *fmt=amd64_text(id,text);
    if (!fmt) { out->error=-1; return; }
#ifdef AILIG_NATIVE_TEMP
    emit_input(out,fmt,input);
#else
    va_list args;
    va_start(args,id);
    emitv(out,fmt,args);
    va_end(args);
#endif
}

#ifdef AILIG_NATIVE_TEMP
static int format_amd64_input(char *dst,size_t cap,unsigned id,struct format_input input) {
#else
static int format_amd64(char *dst,size_t cap,unsigned id,...) {
#endif
    char text[AMD64_TEXT_CAP];
    const char *fmt=amd64_text(id,text);
    if (!fmt) return -1;
#ifdef AILIG_NATIVE_TEMP
    return render_input(dst,cap,fmt,input);
#else
    va_list args;
    va_start(args,id);
    int n=render_args(dst,cap,fmt,args);
    va_end(args);
    return n;
#endif
}

#ifdef AILIG_NATIVE_TEMP
#define emit_amd64(out,...) emit_amd64_input((out),FMT_HEAD(__VA_ARGS__,0),FMT_TAIL_INPUT(__VA_ARGS__,0))
#define format_amd64(dst,cap,...) format_amd64_input((dst),(cap),FMT_HEAD(__VA_ARGS__,0),FMT_TAIL_INPUT(__VA_ARGS__,0))
#endif

static const char *amd64_register(unsigned index,char text[AMD64_TEXT_CAP]) {
    return index<6 ? amd64_text(AMD64_REGISTER_BASE+index,text) : NULL;
}

struct frame_amd64 {
    const struct cir_check *check;
    const char *component;
    char symbol[64];
    struct scope *names, *args, *values;
    uint32_t *base;
    int trap;
#ifdef AILIG_NATIVE_TEMP
    size_t call_cursor,call_end;
    const struct cir_verified_cfg *cfg;
    uint32_t targets[2];
    size_t target_count,target_cursor;
#endif
};

static unsigned slot_amd64(struct frame_amd64 *f, node input) {
    return (unsigned)cir_binding(f->values,f->args,str_field(input,"source"));
}

/* After complete semantic validation, the shared argument plan resolves
   all source slots and computes destinations as immutable typed pairs.
   Only the existing emitter interprets the resulting placement tags. */
#ifdef AILIG_NATIVE_TEMP
static uint64_t *argument_schedule(struct json_buf *out,struct frame_amd64 *f,node args,
                                  unsigned call,uint64_t base) {
    size_t count=cj_count(args);
    uint64_t *pairs=count?table_new(2*count,sizeof(*pairs)):NULL;
    if (count && !pairs) { out->error=-2;return NULL; }
    if (!arguments_plan(args,f->values,f->args,count,2+call,
        (struct ailig_word_region_v1){pairs,2*count,8,1},
        (struct ailig_word_region_v1){&base,1,8,0})) {
        temp_release(pairs,2*count*sizeof(*pairs));out->error=-1;return NULL;
    }
    return pairs;
}
#endif

static void call_amd64(struct json_buf *out, struct frame_amd64 *f, struct records *functions,
                       const char *callee, node inputs,uint64_t resolved) {
#ifdef AILIG_NATIVE_TEMP
    (void)callee;
    uint64_t id=resolved;
#else
    (void)resolved;
    uint64_t id = scope_get(functions->ids,callee,strlen(callee));
#endif
    if (id >= records_count(functions)) { out->error = -1; return; }
    uint64_t size = ailig_module_main(87,1,cj_count(inputs));
    if (size > 8*MAX_ITEMS || size % 16) { out->error = -1; return; }
    unsigned outgoing = (unsigned)size;
#ifdef AILIG_NATIVE_TEMP
    size_t count=cj_count(inputs);
    uint64_t *pairs=argument_schedule(out,f,inputs,1,outgoing);
    if (out->error) return;
    for (size_t i=0;i<count && !out->error;i++) {
        unsigned src=(unsigned)pairs[2*i];
        uint64_t place=pairs[2*i+1];
#else
    unsigned i = 0;
    for (node a = inputs + 1; a < cj_end(inputs); a = cj_next(a,cj_end(inputs)), ++i) {
        unsigned src = slot_amd64(f,a);
        uint64_t place=ailig_module_main(759,outgoing,i);
#endif
        if (place==UINT64_MAX) { out->error=-1; break; }
        unsigned tag=(unsigned)(place>>32);
        if (!tag) {
            char text[AMD64_TEXT_CAP];
            const char *reg=amd64_register((unsigned)place,text);
            if (!reg) { out->error=-1; break; }
            emit_amd64(out,0,src,reg);
        }
        else {
            if (tag==1) emit_amd64(out,1,outgoing);
            else if (tag!=2) { out->error=-1; break; }
            emit_amd64(out,2,src,(uint32_t)place);
        }
    }
#ifdef AILIG_NATIVE_TEMP
    temp_release(pairs,2*count*sizeof(*pairs));
#endif
    if (out->error) return;
    emit_amd64(out,3,f->component,(unsigned)id);
    if (outgoing) emit_amd64(out,4,outgoing);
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
        case 1: emit_amd64(out,5,mnemonic,right); break;
        case 2: emit_amd64(out,6,mnemonic); break;
        case 3: emit_amd64(out,7,mnemonic); break;
        case 4: emit_amd64(out,8,mnemonic,right); break;
        case 5: emit_amd64(out,9,mnemonic); break;
        case 6: f->trap = 1; emit_amd64(out,10,mnemonic,f->symbol); break;
        case 7: emit_amd64(out,11,mnemonic); break;
        case 8: emit_amd64(out,12,mnemonic,right); break;
        case 9: emit_amd64(out,13,mnemonic); break;
        case 10: emit_amd64(out,14,mnemonic,right); break;
        case 11: emit_amd64(out,15,mnemonic); break;
        case 12: emit_amd64(out,16,mnemonic); break;
        case 13: emit_amd64(out,17,mnemonic); break;
        case 14: emit_amd64(out,18,mnemonic); break;
        case 15: emit_amd64(out,19,mnemonic); break;
        case 16: emit_amd64(out,20,mnemonic); break;
        default: out->error = -1; return;
        }
    }
}

static void operation_amd64(struct json_buf *out, struct frame_amd64 *f,
                            struct records *functions,struct cir_op_view d,unsigned dest,
                            uint64_t program,unsigned result_type,uint64_t target) {
    const char *op=d.op;
#ifndef AILIG_NATIVE_TEMP
    const char *id=d.id;
#endif
    node inputs=d.inputs,first=inputs+1;
    if (program==UINT64_MAX) { out->error=-1; return; }
    for (;program && !out->error;program>>=8) {
        switch (program&255) {
        case 21: {
            uint64_t value;
            if (!cir_literal(member(first,"literal"),port_type(f->check,first),&value)) {
                out->error=-1; break;
            }
            emit_amd64(out,21,(unsigned long long)value);
            break;
        }
        case 22: emit_amd64(out,22,slot_amd64(f,first)); break;
        case 23: emit_amd64(out,23,dest); break;
        case 64: call_amd64(out,f,functions,d.callee,inputs,target); break;
        case 65:
#ifndef AILIG_NATIVE_TEMP
            if (scope_put(f->values,id,strlen(id),dest)!=1) out->error=-2;
#endif
            break;
        case 66: {
            node second=cj_count(inputs)==2 ? cj_end(first) : NULL;
            uint64_t plan=scalar_operation(op,port_type(f->check,first),
                second ? port_type(f->check,second) : 0,result_type);
            render_amd64(out,f,plan,second ? slot_amd64(f,second) : 0);
            break;
        }
        default: out->error=-1; break;
        }
    }
}

static int advance_amd64(struct json_buf *out,unsigned *offset,size_t count) {
    uint64_t next=ailig_module_main(743,*offset,count);
    if (next==UINT64_MAX) { out->error=-1; return 0; }
    *offset=(unsigned)next;
    return 1;
}

static void edge_amd64(struct json_buf *out, struct frame_amd64 *f, const char *target, node args) {
#ifdef AILIG_NATIVE_TEMP
    (void)target;
    if (f->target_cursor>=f->target_count) {out->error=-1;return;}
    uint64_t id=f->targets[f->target_cursor++];
#else
    uint64_t id = scope_get(f->names,target,strlen(target));
    if (id == UINT64_MAX) { out->error = -1; return; }
#endif
    unsigned dst = ailig_cell32_read(f->base+id,0);
#ifdef AILIG_NATIVE_TEMP
    size_t count=cj_count(args);
    uint64_t *pairs=argument_schedule(out,f,args,0,dst);
    if (out->error) return;
    for (size_t i=0;i<count && !out->error;i++)
        emit_amd64(out,24,(unsigned)pairs[2*i],(unsigned)pairs[2*i+1]);
    temp_release(pairs,2*count*sizeof(*pairs));
#else
    for (node a=args+1;!out->error && a<cj_end(args);a=cj_next(a,cj_end(args))) {
        emit_amd64(out,24,slot_amd64(f,a),dst);
        if (!advance_amd64(out,&dst,1)) return;
    }
#endif
    emit_amd64(out,25,f->symbol,(unsigned)id);
}

#ifdef AILIG_NATIVE_TEMP
/* Resolve the terminator exclusively from its verified CSR row. */
static int amd64_verified_targets(struct frame_amd64 *f,size_t row,uint64_t program) {
    const struct cir_verified_cfg *cfg=f->cfg;
    if (!cfg || cfg->vertices>MAX_ITEMS || cfg->edge_count>MAX_ITEMS ||
        cfg->edge_count>cfg->edges.bytes/sizeof(uint32_t)) return 0;
    const struct ailig_word_region_v1 grants[]={{cfg->offsets,cfg->vertices+1,4,0},
        {cfg->edges.base,cfg->edge_count,4,0},{f->targets,2,4,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={cfg->vertices,row,program},
        .regions=grants,.region_count=4,.fuel=256,.program_action=185,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    if (got.status || !got.value || got.value>3) return 0;
    f->target_cursor=0;f->target_count=got.value-1;return 1;
}

static int amd64_verified_frame(const struct cir_array_index *idx,uint32_t *bases,unsigned *offset) {
    if (!idx->count || idx->width!=4 || !bases) return -1;
    node array=idx->array;
    const struct ailig_word_region_v1 grants[]={{array,3*(size_t)cj_span(array),8,0},
        {idx->rows,5*idx->count,8,0},{bases,idx->count,4,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={idx->count},.regions=grants,.region_count=4,
        .fuel=128+64*(uint64_t)idx->count,.program_action=184,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    if (got.status || !got.value || got.value>UINT32_MAX+UINT64_C(1)) return -1;
    *offset=got.value-1;return 1;
}

/* The already accepted call graph and local recipe rows drive emission.
   No new call-name lookup or repeated local symbol insertion is needed. */
static int amd64_local_schedule(struct frame_amd64 *f,struct records *functions,
                                 struct cir_recipe_index *recipes,unsigned base) {
    int opened=cir_local_index_open(f->values,f->args,recipes);
    if (opened!=1) return opened==-2?-2:-1;
    if (f->call_cursor>f->call_end || f->call_end>functions->edge_count) return -1;
    size_t remaining=f->call_end-f->call_cursor;
    const struct ailig_word_region_v1 grants[]={{recipes->plans,3*recipes->count,8,1},
        {f->values->slots,14*recipes->count,8,1},
        {remaining?functions->edges+f->call_cursor:NULL,remaining,4,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={recipes->count,base,records_count(functions)},
        .regions=grants,.region_count=4,.fuel=128+128*(uint64_t)recipes->count,
        .program_action=181,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    if (got.status || !got.value || got.value-1>remaining) return -1;
    f->call_cursor+=(size_t)got.value-1;
    return 1;
}
#endif

static void block_amd64(struct json_buf *out, struct frame_amd64 *f,
                        struct records *functions, struct cir_projection fields, unsigned index,unsigned result) {
    node params=project_at(&fields,2),ops=project_at(&fields,1);
    unsigned offset=ailig_cell32_read(f->base+index,0);
    size_t count=cj_count(params);
#ifdef AILIG_NATIVE_TEMP
    (void)result;
    if (index>=f->cfg->vertices || !f->cfg->blocks ||
        f->cfg->signatures.bytes<(index+1)*sizeof(struct signature)) {out->error=-1;return;}
    struct signature_view sig=signature_at((const struct signature *)f->cfg->signatures.base+index);
    if (sig.count!=count || sig.first>f->cfg->params_used ||
        count>f->cfg->params_used-sig.first ||
        f->cfg->params_used>f->cfg->parameters.bytes/sizeof(struct parameter)) {out->error=-1;return;}
    const struct parameter *ports=count?(const struct parameter *)f->cfg->parameters.base+sig.first:NULL;
    int bound=scope_from_parameters(f->args,ports,count,1,offset);
#else
    struct parameter *ports=count?table_new(count,sizeof(*ports)):NULL;
    if (count && !ports) { out->error=-2; return; }
    int bound=named_ports(f->check,params,ports)?
        scope_from_parameters(f->args,ports,count,1,offset):-1;
    temp_release(ports,count*sizeof(*ports));
#endif
    if (bound!=1) { out->error=bound; return; }
    emit_amd64(out,26,f->symbol,index);
    if (!advance_amd64(out,&offset,count)) return;
#ifdef AILIG_NATIVE_TEMP
    struct cir_recipe_index recipes=f->cfg->blocks[index].operations;
    if (recipes.root!=ops || recipes.count!=cj_count(ops)) {out->error=-1;return;}
    int scheduled=amd64_local_schedule(f,functions,&recipes,offset);
    if (scheduled!=1) out->error=scheduled;
#else
    struct cir_recipe_index recipes={0};
    int opened=cir_recipe_open(f->check,&recipes,ops,0,result);
    if (opened!=1) { out->error=opened==-2?-2:-1;return; }
#endif
    for (size_t i=0;i<recipes.count && !out->error;i++) {
        const uint64_t *r=recipes.plans+3*i;
#ifdef AILIG_NATIVE_TEMP
        unsigned dest=(unsigned)ailig_cell_read(&f->values->slots[i].value,0);
        operation_amd64(out,f,functions,recipe_operation_at(&recipes,i),dest,r[1],(unsigned)r[2],r[0]);
#else
        operation_amd64(out,f,functions,recipe_operation_at(&recipes,i),offset,r[1],(unsigned)r[2],UINT64_MAX);
        if (!advance_amd64(out,&offset,1)) break;
#endif
    }
#ifndef AILIG_NATIVE_TEMP
    cir_recipe_close(&recipes);
#endif
    if (out->error) return;
    node end=project_at(&fields,3);
#ifdef AILIG_NATIVE_TEMP
    recipes=f->cfg->blocks[index].terminator;
    if (recipes.root!=end || recipes.count!=1) {out->error=-1;return;}
#else
    opened=cir_recipe_open(f->check,&recipes,end,1,result);
    if (opened!=1) { out->error=opened==-2?-2:-1;return; }
#endif
    struct cir_term_view d=recipe_terminator_at(&recipes);
    uint64_t program=recipes.plans[1];
#ifndef AILIG_NATIVE_TEMP
    cir_recipe_close(&recipes);
#endif
    if (program==UINT64_MAX) { out->error=-1; return; }
#ifdef AILIG_NATIVE_TEMP
    if (!amd64_verified_targets(f,index,program)) {out->error=-1;return;}
#endif
    for (;program && !out->error;program>>=8) {
        switch (program&255) {
        case 27: emit_amd64(out,27,slot_amd64(f,d.value),f->symbol); break;
        case 28: emit_amd64(out,28,slot_amd64(f,d.condition),f->symbol,index); break;
        case 29: emit_amd64(out,29,f->symbol,index); break;
        case 64: edge_amd64(out,f,d.yes,d.yes_args); break;
        case 65: edge_amd64(out,f,d.yes,d.yes_args); break;
        case 66: edge_amd64(out,f,d.no,d.no_args); break;
        default: out->error=-1; break;
        }
    }
#ifdef AILIG_NATIVE_TEMP
    if (!out->error && f->target_cursor!=f->target_count) out->error=-1;
#endif
}

/* Build names and frame bases as one private AILIG materialization.
   Only the existing hash-index publication and grants are host-owned. */
static inline int block_frame_index(struct scope *names,const struct cir_array_index *idx,
                             uint32_t *bases,unsigned *offset) {
    if (!idx->count || !names || names->used || names->capacity || !bases || idx->width!=4) return -1;
#ifdef AILIG_NATIVE_TEMP
    size_t cap=grown(0,idx->count);
    if (cap<idx->count || cap>MAX_ITEMS) return -2;
    struct slot *slots=table_new(cap,sizeof(*slots));
    uint32_t *buckets=table_new(2*cap,sizeof(*buckets));
    if (!slots || !buckets) {
        temp_release(slots,cap*sizeof(*slots));temp_release(buckets,2*cap*sizeof(*buckets));return -2;
    }
    node array=idx->array;
    const struct cj_context *ctx=cj_context(array);
    const struct ailig_word_region_v1 grants[]={{array,3*(size_t)cj_span(array),8,0},
        {idx->rows,5*idx->count,8,0},{ctx->strings,ctx->size,1,0},{slots,idx->count*sizeof(*slots),1,1},
        {bases,idx->count,4,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={idx->count},.regions=grants,.region_count=6,
        .fuel=128+512*(uint64_t)idx->count,.program_action=170,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,32,ailig_temp_resize,&unused,5);
    struct scope prepared={.used=idx->count,.capacity=cap,.slots=slots,.buckets=buckets,
        .slot_owner={slots,cap*sizeof(*slots),1,0},.bucket_owner={buckets,2*cap*sizeof(*buckets),1,0}};
    if (got.status || !got.value || got.value>UINT32_MAX+UINT64_C(1) || !scope_rehash(&prepared,buckets,cap)) {
        temp_release(slots,cap*sizeof(*slots));temp_release(buckets,2*cap*sizeof(*buckets));return -1;
    }
    *names=prepared;*offset=(unsigned)(got.value-1);return 1;
#else
    unsigned pos=0;
    for (size_t i=0;i<idx->count;i++) {
        struct cir_projection row=cir_index_row(idx,i);
        const char *name=project_string(&row,0);
        if (scope_put(names,name,strlen(name),i)!=1) return -2;
        ailig_cell32_write(bases+i,pos);
        uint64_t next=ailig_module_main(743,pos,cj_count(project_at(&row,2)));
        if (next==UINT64_MAX) return -1;
        next=ailig_module_main(743,next,cj_count(project_at(&row,1)));
        if (next==UINT64_MAX) return -1;
        pos=(unsigned)next;
    }
    *offset=pos;return 1;
#endif
}

static void function_amd64(struct json_buf *out, struct cir_check *check, struct cir_projection body,
                           const char *component, unsigned id, const char *exported) {
    node blocks=project_at(&body,0);
#ifndef AILIG_NATIVE_TEMP
    const char *entry=project_string(&body,2);
#endif
    struct records *functions = check->functions;
#ifdef AILIG_NATIVE_TEMP
    if (!check->cfg || id>=check->cfg_count) {out->error=-1;return;}
    struct cir_array_index idx=check->cfg[id].index;
    if (idx.array!=blocks || idx.width!=4 || idx.count!=cj_count(blocks)) {out->error=-1;return;}
#else
    struct cir_array_index idx={0};
    int opened=cir_index_open(&idx,blocks,VS_BLOCK,4,1,1);
    if (opened!=1) { out->error=opened==-2?-2:-1;return; }
#endif
    struct frame_amd64 f = {.check=check, .component=component,
                            .base=table_new(cj_count(blocks),sizeof(unsigned))};
    if (!f.base) { out->error = -2; goto done; }
#ifdef AILIG_NATIVE_TEMP
    f.cfg=check->cfg+id;
    if (f.cfg->vertices!=idx.count || f.cfg->entry>=idx.count) {out->error=-1;goto done;}
    f.call_cursor=ailig_cell32_read(functions->offsets+id,0);
    f.call_end=ailig_cell32_read(functions->offsets+id+1,0);
    if (f.call_cursor>f.call_end || f.call_end>functions->edge_count) {out->error=-1;goto done;}
#else
    f.names=scope_new();
    if (!f.names) {out->error=-2;goto done;}
#endif
    int label=format_amd64(f.symbol,sizeof(f.symbol),30,component,id);
    if (label<0 || (size_t)label>=sizeof f.symbol) { out->error=-1; goto done; }
    unsigned offset=0,i=0;
#ifdef AILIG_NATIVE_TEMP
    int framed=amd64_verified_frame(&idx,f.base,&offset);
    uint64_t first=f.cfg->entry;
#else
    int framed=block_frame_index(f.names,&idx,f.base,&offset);
    uint64_t first=scope_get(f.names,entry,strlen(entry));
#endif
    if (framed!=1) { out->error=framed;goto done; }
    if (first == UINT64_MAX) { out->error = -1; goto done; }
    /* The return address consumes eight bytes at entry. Align before calls. */
    uint64_t size = ailig_module_main(87,0,offset);
    if (size < offset || size > offset + 8 || size % 16 != 8) { out->error = -1; goto done; }
    unsigned frame = (unsigned)size;
    if (exported) emit_amd64(out,31,exported,exported,exported);
    emit_amd64(out,32,f.symbol,frame);
    struct signature_view signature=signature_at(&functions->items[id]);
    unsigned argc=signature.count;
    unsigned dst=ailig_cell32_read(f.base+first,0);
    for (i=0;i<argc;i++) {
        uint64_t place=ailig_module_main(767,frame,i);
        if (place==UINT64_MAX) { out->error=-1; goto done; }
        unsigned tag=(unsigned)(place>>32);
        if (!tag) {
            char text[AMD64_TEXT_CAP];
            const char *reg=amd64_register((unsigned)place,text);
            if (!reg) { out->error=-1; goto done; }
            emit_amd64(out,33,reg,dst);
        } else if (tag==1) emit_amd64(out,24,(uint32_t)place,dst);
        else { out->error=-1; goto done; }
        if (!advance_amd64(out,&dst,1)) goto done;
    }
    emit_amd64(out,25,f.symbol,(unsigned)first);
    for (i=0;!out->error && i<idx.count;++i) {
        f.args = scope_new();
        f.values = scope_new();
        if (!f.args || !f.values) out->error = -2;
        else block_amd64(out,&f,functions,cir_index_row(&idx,i),i,(unsigned)signature.result);
        scope_free(f.args);
        scope_free(f.values);
    }
#ifdef AILIG_NATIVE_TEMP
    if (!out->error && f.call_cursor!=f.call_end) out->error=-1;
#endif
    uint64_t suffix=ailig_module_main(783,(unsigned)f.trap+2*(exported!=NULL),0);
    if (suffix==UINT64_MAX) { out->error=-1; goto done; }
    for (;suffix && !out->error;suffix>>=8) {
        switch (suffix&255) {
        case 34: emit_amd64(out,34,f.symbol,frame); break;
        case 35: emit_amd64(out,35,f.symbol); break;
        case 36: emit_amd64(out,36,exported,exported); break;
        default: out->error=-1; break;
        }
    }
done:
    scope_free(f.names);
    temp_release(f.base,cj_count(blocks)*sizeof(*f.base));
#ifndef AILIG_NATIVE_TEMP
    cir_index_close(&idx);
#endif
}

static int public_amd64(node entries,const char *name) {
    node a=entries+1;
    while (a<cj_end(entries) && strcmp(cj_text(a),name)) a=cj_next(a,cj_end(entries));
    return a<cj_end(entries);
}

static int assembly_amd64(struct cir_check *c, struct layout_output *assembly) {
#ifdef AILIG_NATIVE_TEMP
    struct cir_projection linked=c->linked,api=c->api;
    if (linked.object!=c->root || api.object!=project_at(&linked,2)) return -1;
#else
    struct cir_projection linked,api;
    if (!project_shape(c->root,VS_LINKED,6,&linked) || !project_shape(project_at(&linked,2),VS_INTERFACE,7,&api)) return -1;
#endif
    node entries=project_at(&linked,1),bodies=project_at(&linked,0);
    const char *module=project_string(&api,1);
    if (strncmp(module,"bootstrap.",10)) return -1;
    const char *component = module + 10;
    size_t required=0;
    struct bootstrap_export exports[AMD64_EXPORTS];
    for (unsigned i=0;i<AMD64_EXPORTS;i++) {
        if (!export_amd64(i,&exports[i])) return -1;
        const struct bootstrap_export *e=&exports[i];
        if (strcmp(component,e->component)) continue;
        uint64_t id = scope_get(c->functions->ids,e->entry,strlen(e->entry));
        int optional=e->optional;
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
#ifdef AILIG_NATIVE_TEMP
    struct cir_array_index idx=c->body_index;
    if (idx.array!=bodies || idx.width!=7 || idx.count!=cj_count(bodies) ||
        idx.count!=c->cfg_count) return -1;
#else
    struct cir_array_index idx={0};
    int opened=cir_index_open(&idx,bodies,VS_BODY,7,4,1);
    if (opened!=1) return opened==-2?-2:-1;
#endif
    struct json_buf out = output_buffer(assembly);
    emit_amd64(&out,37);
    for (size_t id=0;!out.error && id<idx.count;id++) {
        struct cir_projection body=cir_index_row(&idx,id);
        const char *name=project_string(&body,3);
        char symbol[64] = {0};
        for (unsigned j=0;j<AMD64_EXPORTS;j++) {
            const struct bootstrap_export *e=&exports[j];
            if (!strcmp(component,e->component) && !strcmp(name,e->entry) &&
                public_amd64(entries,name)) {
                int label=format_amd64(symbol,sizeof(symbol),38,e->component,e->entry);
                if (label<0 || (size_t)label>=sizeof symbol) out.error=-1;
            }
        }
        function_amd64(&out,c,body,component,(unsigned)id,*symbol ? symbol : NULL);
#ifdef AILIG_NATIVE_TEMP
        cir_verified_body_release(c->cfg+id);
#endif
    }
    output_finish(assembly,&out,out.error);
#ifndef AILIG_NATIVE_TEMP
    cir_index_close(&idx);
#endif
    return out.error;
}
