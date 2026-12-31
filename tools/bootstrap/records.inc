/* Flat unsigned records, a single projection block and terminal ABI traps.
   Recover field descriptions from a signature or a typed CIR descriptor.
   Re-encoding checks the redundant type hashes, selectors and data flow. */
enum { R_FIELDS=8 };
struct r_field {
    char name[32], type[8], value[32];
    unsigned bytes, offset, index;
};
struct r_layout {
    struct r_field fields[R_FIELDS];
    unsigned count, size, align;
};
struct projection {
    char module[64], param[32], result[32];
    struct r_layout in, out;
};

#ifndef AILIG_NATIVE_TEMP
static int r_parse(struct r_layout *r, const char *s) {
    while (*s) {
        if (r->count==R_FIELDS) return 0;
        struct r_field *f=&r->fields[r->count++];
        if (scan_fields(s,"%31[a-z0-9_]:%7[u0-9]",f->name,f->type)!=2) return 0;
        s+=strlen(f->name)+1+strlen(f->type);
        if (!*s) return 1;
        if (*s++!=',') return 0;
    }
    return 0;
}

static int r_extract(struct projection *p,char *text,const struct source_row *rows,unsigned count) {
    char input[360], output[360];
    char *line=text;
    for (unsigned i=0;line;i++) {
        char *next=source_next_row(text,line,rows,count,i);
        if (i==1 && scan_fields(line,"module %63s",p->module)!=1) return 0;
        if (i==3 && (scan_fields(line,"export fn main(%31[^:]:record<%359[^>]>) -> record<%359[^>]>",
                            p->param,input,output)!=3 || !r_parse(&p->in,input) || !r_parse(&p->out,output))) return 0;
        if (i>=5 && i<5+p->in.count) {
            if (scan_fields(line," let %31[^:]",p->in.fields[i-5].value)!=1) return 0;
        } else if (i==5+p->in.count) {
            if (scan_fields(line," let %31[^:]",p->result)!=1) return 0;
            const char *args=source_find(line," = record.make ");
            if (!args) return 0;
            args+=15;
            for (unsigned j=0;j<p->out.count;j++) {
                if (j && *args++!=' ') return 0;
                char *v=p->out.fields[j].value;
                if (scan_fields(args,"%31[a-z0-9_]",v)!=1) return 0;
                args+=strlen(v);
            }
            return 1;
        }
        line=next;
    }
    return 0;
}

#else
_Static_assert(sizeof(struct r_field)==84 && offsetof(struct r_field,type)==32 &&
    offsetof(struct r_field,value)==40 && offsetof(struct projection,in)==128 &&
    offsetof(struct projection,out)==812 && offsetof(struct projection,result)==96 &&
    offsetof(struct projection,in.count)==800 && offsetof(struct projection,out.count)==1484,
    "record source descriptor ABI");
static int r_extract(struct projection *p,char *text,const struct source_row *rows,unsigned count) {
    if (count<6) return 0;
    size_t n=(size_t)rows[count-1].start+rows[count-1].length+1;
    struct ailig_region_v1 unused={0};
    const struct ailig_word_region_v1 sig[]={
        {text+rows[3].start,rows[3].length,1,0},{p,sizeof *p,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 first={
        .initial={offsetof(struct projection,param),offsetof(struct projection,in),
            offsetof(struct projection,out),offsetof(struct projection,in.count),
            offsetof(struct projection,out.count),sizeof(struct r_field)},
        .regions=sig,.region_count=3,.fuel=64*(rows[3].length+1),
        .program_action=137,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&first,4,ailig_temp_resize,&unused,2);
    if (got.status || got.value!=1) return 0;
    const struct ailig_word_region_v1 values[]={
        {text,n,1,0},{rows,(size_t)count*3,4,0},{p,sizeof *p,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 second={
        .initial={count},.regions=values,.region_count=4,.fuel=64*(n+1),
        .program_action=138,.step=ailig_graph_main};
    got=ailig_word_machine_v4(&second,8,ailig_temp_resize,&unused,3);
    return !got.status && got.value==1;
}
#endif

static int r_decode_fields(struct r_layout *r, node type) {
    node fields=member(type,"fields");
    if (!array_node(fields) || !cj_count(fields) || cj_count(fields)>R_FIELDS) return 0;
#ifdef AILIG_NATIVE_TEMP
    const struct cj_context *ctx=cj_context(fields);
    const struct ailig_word_region_v1 grants[]={{fields,3*(size_t)cj_span(fields),8,0},
        {ctx->strings,ctx->size,1,0},{r,sizeof *r,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=4,.fuel=8192,
        .program_action=150,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&unused,3);
    return !got.status && got.value==1;
#else
    for (unsigned i=0;i<cj_count(fields);i++) {
        node item=m4_item(fields,i);
        struct r_field *f=&r->fields[r->count++];
        if (!m4_copy(f->name,32,str_field(item,"name")) ||
            !m4_copy(f->type,8,str_field(member(item,"type"),"name"))) return 0;
    }
    return 1;
#endif
}

static int r_decode(struct projection *p, node root) {
    node api=member(root,"interface"), types=member(api,"types"), fn=NULL;
    if (!array_node(types) || cj_count(types)>7 || !m4_copy(p->module,64,str_field(api,"module"))) return 0;
#ifdef AILIG_NATIVE_TEMP
    uint64_t state[10]={0};
    if (!memory_catalogue(types,1,state) || !state[2] || state[2]>cj_span(types)) return 0;
    fn=types+state[2]-1;
#else
    for (unsigned i=0;i<cj_count(types);i++) {
        node type=member(m4_item(types,i),"type");
        if (!strcmp(str_field(type,"kind"),"function")) fn=type;
    }
#endif
    if (!r_decode_fields(&p->in,m4_item(member(fn,"parameters"),0)) ||
        !r_decode_fields(&p->out,member(fn,"result"))) return 0;
#ifdef AILIG_NATIVE_TEMP
    struct memory_hierarchy_row row={0};
    node blocks=memory_single_block(root,&row);
    if (!blocks || row.arity!=1) return 0;
    node ops=memory_hierarchy_node(blocks,row.second),params=memory_hierarchy_node(blocks,row.first);
    if (!params || !m4_project_strings(params,p->param,32,1,5,2)) return 0;
    if (!array_node(ops) || !cj_span(ops)) return 0;
    const struct cj_context *ctx=cj_context(ops);
    const struct ailig_word_region_v1 grants[]={{ops,3*(size_t)cj_span(ops),8,0},
        {ctx->strings,ctx->size,1,0},{p,sizeof *p,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=4,.fuel=8192,
        .program_action=151,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&unused,3);
    return !got.status && got.value==1;
#else
    node block=m4_item(member(m4_item(member(root,"bodies"),0),"blocks"),0);
    node ops=member(block,"operations");
    if (!m4_copy(p->param,32,str_field(m4_item(member(block,"parameters"),0),"name"))) return 0;
    for (unsigned i=0;i<p->in.count;i++)
        if (!m4_copy(p->in.fields[i].value,32,str_field(m4_item(ops,i),"id"))) return 0;
    node make=m4_item(ops,p->in.count);
    if (!m4_copy(p->result,32,str_field(make,"id"))) return 0;
    for (unsigned i=0;i<p->out.count;i++) {
        const char *s=str_field(m4_item(member(make,"inputs"),i),"source");
        if (scan_fields(s,"%31[a-z0-9_]",p->out.fields[i].value)!=1) return 0;
    }
    return 1;
#endif
}

#ifndef AILIG_NATIVE_TEMP
static int r_layout_check(struct r_layout *r, struct projection *p, int output) {
    for (unsigned i=0;i<r->count;i++) {
        struct r_field *f=&r->fields[i];
        if (!m4_valid_name(f->name) || !m4_valid_name(f->value) ||
            (i && !cj_before(r->fields[i-1].name,f->name))) return 0;
        f->bytes=(unsigned)ailig_declaration_body(52,cir_label(f->type),0,0,0);
        if (!f->bytes || f->bytes>8) return 0;
        unsigned width=f->bytes;
        if (output) {
            unsigned j=0;
            while (j<p->in.count && strcmp(p->in.fields[j].value,f->value)) j++;
            if (j==p->in.count) return 0;
            f->index=j;
            width=p->in.fields[j].bytes;
        } else {
            if (!strcmp(f->value,p->result)) return 0;
            for (unsigned j=0;j<i;j++) if (!strcmp(f->value,r->fields[j].value)) return 0;
        }
        uint64_t plan=ailig_module_main(887,(width<<8)|f->bytes,(r->align<<8)|r->size);
        if (plan==UINT64_MAX) return 0;
        f->offset=plan&255;
        r->size=(plan>>8)&255;
        r->align=(plan>>16)&255;
    }
    uint64_t size=ailig_declaration_body(36,r->align,r->align,r->size,0);
    if (!size || size>64) return 0;
    r->size=(unsigned)size;
    return 1;
}

#else
static uint64_t record_layout_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==143 || action==111) return ailig_graph_main(action,a,b,c);
    if (action==113) return ailig_module_main(887,a,b);
    if (action==114) return ailig_declaration_body(36,a,a,b,0);
    if (action==115) return ailig_declaration_body(52,a,0,0,0);
    if (action==144) return ailig_module_main(143,a,b);
    if (action==151 || action==199) return ailig_module_main(action,a,b);
    return UINT64_MAX;
}
static int r_layout_check(struct r_layout *r,struct projection *p,int output) {
    if (r!=(output ? &p->out : &p->in)) return 0;
    const struct ailig_word_region_v1 grants[]={{p,sizeof *p,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={output ? offsetof(struct projection,out) : offsetof(struct projection,in)},
        .regions=grants,.region_count=2,.fuel=65536,.program_action=143,.step=record_layout_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,2,ailig_temp_resize,&unused,1);
    return !got.status && got.value==1;
}
#endif

#ifndef AILIG_NATIVE_TEMP
static void r_fields(struct json_buf *b, const struct r_layout *r, int source) {
    emit_fnode(b,source ? 30 : 31);
    for (unsigned i=0;i<r->count;i++) {
        const struct r_field *f=&r->fields[i];
        if (i) emit_fnode(b,29);
        if (source) emit_fnode(b,28,f->name,f->type);
        else emit_fnode(b,27,f->name,f->type);
    }
    emit_fnode(b,source ? 25 : 26);
}

static void r_source(struct json_buf *b, const struct projection *p) {
    emit_fnode(b,24,p->module,p->param);
    r_fields(b,&p->in,1);
    emit_fnode(b,23);
    r_fields(b,&p->out,1);
    emit_fnode(b,22,p->param);
    r_fields(b,&p->in,1);
    emit_fnode(b,21);
    for (unsigned i=0;i<p->in.count;i++) {
        const struct r_field *f=&p->in.fields[i];
        emit_fnode(b,20,f->value,f->type,f->name,p->param);
    }
    emit_fnode(b,19,p->result);
    r_fields(b,&p->out,1);
    emit_fnode(b,18);
    for (unsigned i=0;i<p->out.count;i++) emit_fnode(b,17,p->out.fields[i].value);
    emit_fnode(b,16,p->result);
}

static void r_cir(struct json_buf *out, const struct projection *p) {
    struct json_buf types[7]={{0}}, api={0}, body={0};
    char hash[7][65]={{0}};
    const char *descriptors[7];
    unsigned ids[R_FIELDS], n=3;
    r_fields(&types[1],&p->in,0);
    r_fields(&types[2],&p->out,0);
    if (types[1].error || types[2].error) { out->error=-2; goto done; }
    emit_fnode(&types[0],15,types[1].data,types[2].data);
    for (unsigned i=0;i<p->in.count;i++) {
        const char *name=p->in.fields[i].type;
        unsigned j=0;
        while (j<i && strcmp(name,p->in.fields[j].type)) j++;
        if (j==i) {
            ids[i]=n;
            emit_fnode(&types[n++],14,name);
        } else ids[i]=ids[j];
    }
    for (unsigned i=0;i<n;i++) {
        if (types[i].error) { out->error=-2; goto done; }
        descriptors[i]=types[i].data;
    }
    freestanding_api(&api,DOC_RECORD,p->module,hash,descriptors,n);
    emit_fnode(&body,13);
    for (unsigned i=0;i<p->in.count;i++) {
        const struct r_field *f=&p->in.fields[i];
        emit_fnode(&body,12,
             f->value,p->param,hash[1],hash[ids[i]],f->name);
    }
    emit_fnode(&body,11,p->result);
    for (unsigned i=0;i<p->out.count;i++) {
        const struct r_field *f=&p->out.fields[i];
        emit_fnode(&body,10,
             i ? "," : "",f->name,f->value,hash[ids[f->index]]);
    }
    emit_fnode(&body,9,
         hash[2],p->param,hash[1],p->result,hash[2]);
    finish_body(&body,DOC_RECORD,NULL,&api);
    emit_fnode(out,8);
    append_json(out,&body);
    finish_document(out,DOC_RECORD,NULL,&api);
done:
    for (unsigned i=0;i<7;i++) discard_json(&types[i]);
    discard_json(&api);
    discard_json(&body);
}

#else
/* AILIG determines descriptor order, projection operations and the
   first-occurrence ordinal of each unsigned primitive width. */
static size_t r_schedule(unsigned mode,unsigned ni,unsigned no,const uint32_t *widths,
                         uint32_t *ids,uint64_t requests[64]) {
    uint32_t width_ids[9]={0};
    const struct ailig_word_region_v1 grants[]={
        {widths,mode==3 ? ni : 0,4,0},{requests,64,8,1},
        {ids,mode==3 ? ni : 0,4,1},{width_ids,9,4,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={mode,ni,no},.regions=grants,.region_count=4,
        .fuel=1024,.program_action=93,.step=ailig_graph_main
    };
    struct ailig_native_result_v1 r=ailig_word_machine_v1(&plan);
    return r.status || !r.value || r.value>65 ? 0 : (size_t)r.value;
}

static void r_fields(struct json_buf *b,const struct r_layout *r,int source) {
    uint64_t requests[64];
    size_t n=r_schedule(!!source,r->count,0,NULL,NULL,requests);
    if (!n) {b->error=-2;return;}
    for (size_t j=0;j<n-1 && !b->error;j++) {
        unsigned code=requests[j]&255,i=(requests[j]>>8)&65535;
        switch(code) {
        case 1: emit_fnode(b,source ? 30 : 31);break;
        case 2: emit_fnode(b,29);break;
        case 3:
            if (i>=r->count) {b->error=-2;return;}
            emit_fnode(b,source ? 28 : 27,r->fields[i].name,r->fields[i].type);break;
        case 4: emit_fnode(b,source ? 25 : 26);break;
        default: b->error=-2;return;
        }
    }
}

static void r_source(struct json_buf *b,const struct projection *p) {
    uint64_t requests[64];
    size_t n=r_schedule(2,p->in.count,p->out.count,NULL,NULL,requests);
    if (!n) {b->error=-2;return;}
    for (size_t j=0;j<n-1 && !b->error;j++) {
        unsigned code=requests[j]&255,i=(requests[j]>>8)&65535;
        switch(code) {
        case 5: emit_fnode(b,24,p->module,p->param);break;
        case 6: r_fields(b,&p->in,1);break;
        case 7: emit_fnode(b,23);break;
        case 8: r_fields(b,&p->out,1);break;
        case 9: emit_fnode(b,22,p->param);break;
        case 10: emit_fnode(b,21);break;
        case 11: {
            if (i>=p->in.count) {b->error=-2;return;}
            const struct r_field *f=&p->in.fields[i];
            emit_fnode(b,20,f->value,f->type,f->name,p->param);break;
        }
        case 12: emit_fnode(b,19,p->result);break;
        case 13: emit_fnode(b,18);break;
        case 14:
            if (i>=p->out.count) {b->error=-2;return;}
            emit_fnode(b,17,p->out.fields[i].value);break;
        case 15: emit_fnode(b,16,p->result);break;
        default: b->error=-2;return;
        }
    }
}

static void r_cir(struct json_buf *out,const struct projection *p) {
    struct json_buf types[7]={{0}},api={0},body={0};
    char hash[7][65]={{0}};
    const char *descriptors[7];
    uint32_t widths[R_FIELDS],ids[R_FIELDS]={0};
    uint64_t requests[64];
    for (unsigned i=0;i<p->in.count;i++) widths[i]=p->in.fields[i].bytes;
    size_t n=r_schedule(3,p->in.count,p->out.count,widths,ids,requests);
    if (!n) {out->error=-2;return;}
    r_fields(&types[1],&p->in,0);r_fields(&types[2],&p->out,0);
    if (types[1].error || types[2].error) {out->error=-2;goto done;}
    emit_fnode(&types[0],15,types[1].data,types[2].data);
    for (size_t j=0;j<n-1 && !body.error && !out->error;j++) {
        unsigned code=requests[j]&255,i=(requests[j]>>8)&65535,extra=requests[j]>>24;
        switch(code) {
        case 16:
            if (i>=p->in.count || extra<3 || extra>=7) {out->error=-2;break;}
            emit_fnode(&types[extra],14,p->in.fields[i].type);break;
        case 17:
            if (extra<3 || extra>7) {out->error=-2;break;}
            for (unsigned t=0;t<extra;t++) {
                if (types[t].error || !types[t].data) {out->error=-2;goto done;}
                descriptors[t]=types[t].data;
            }
            freestanding_api(&api,DOC_RECORD,p->module,hash,descriptors,extra);break;
        case 18: emit_fnode(&body,13);break;
        case 19: {
            if (i>=p->in.count || ids[i]>=7) {out->error=-2;break;}
            const struct r_field *f=&p->in.fields[i];
            emit_fnode(&body,12,f->value,p->param,hash[1],hash[ids[i]],f->name);break;
        }
        case 20: emit_fnode(&body,11,p->result);break;
        case 21: {
            if (i>=p->out.count) {out->error=-2;break;}
            const struct r_field *f=&p->out.fields[i];
            if (f->index>=p->in.count || ids[f->index]>=7) {out->error=-2;break;}
            emit_fnode(&body,10,i ? "," : "",f->name,f->value,hash[ids[f->index]]);break;
        }
        case 22: emit_fnode(&body,9,hash[2],p->param,hash[1],p->result,hash[2]);break;
        default: out->error=-2;break;
        }
    }
    if (!out->error) {
        finish_body(&body,DOC_RECORD,NULL,&api);emit_fnode(out,8);
        append_json(out,&body);finish_document(out,DOC_RECORD,NULL,&api);
    }
done:
    for (unsigned i=0;i<7;i++) discard_json(&types[i]);
    discard_json(&api);discard_json(&body);
}
#endif

#ifndef AILIG_NATIVE_TEMP
static void r_assembly(struct json_buf *out, const struct projection *p) {
    emit_fnode(out,7);
    for (unsigned i=0;i<2;i++) {
        const char *reg=i ? "%rdi" : "%rsi";
        unsigned align=i ? p->out.align : p->in.align;
        emit_fnode(out,6,reg,reg);
        if (align>1) emit_fnode(out,5,align-1,reg);
    }
    emit_fnode(out,4,p->in.size,p->out.size);
    uint64_t used=0;
    for (unsigned i=0;i<p->in.count;i++)
        used=ailig_module_main(895,(p->in.fields[i].bytes<<8)|p->in.fields[i].offset,used);
    for (unsigned i=0;i<p->in.size;i++)
        if (!(used&(UINT64_C(1)<<i))) emit_fnode(out,3,i);
    for (unsigned i=0;i<p->out.size;i++) emit_fnode(out,2,i);
    for (unsigned i=0;i<p->out.count;i++) {
        const struct r_field *f=&p->out.fields[i];
        const char *reg=f->bytes==1 ? "%al" : f->bytes==2 ? "%ax" : f->bytes==4 ? "%eax" : "%rax";
        emit_fnode(out,1,p->in.fields[f->index].offset,reg,reg,f->offset);
    }
    emit_fnode(out,0);
}
#else
static void r_assembly(struct json_buf *out,const struct projection *p) {
    uint32_t input[2*R_FIELDS],output[3*R_FIELDS],requests[3*(5+128+R_FIELDS)];
    uint32_t occupied[64]={0};
    for (unsigned i=0;i<p->in.count;i++) {
        input[2*i]=p->in.fields[i].offset;input[2*i+1]=p->in.fields[i].bytes;
    }
    for (unsigned i=0;i<p->out.count;i++) {
        const struct r_field *f=&p->out.fields[i];
        output[3*i]=p->in.fields[f->index].offset;output[3*i+1]=f->offset;output[3*i+2]=f->bytes;
    }
    const struct ailig_word_region_v1 regions[]={
        {input,2*p->in.count,4,0},{output,3*p->out.count,4,0},
        {occupied,p->in.size,4,1},{requests,sizeof requests/sizeof *requests,4,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={p->in.count,p->out.count,p->in.size,p->out.size,p->in.align,p->out.align},
        .regions=regions,.region_count=4,.fuel=4096,.program_action=89,.step=ailig_graph_main
    };
    struct ailig_native_result_v1 r=ailig_word_machine_v1(&plan);
    if (r.status || !r.value || r.value>regions[3].count+1 || (r.value-1)%3) {out->error=-2;return;}
    for (size_t i=0;i<r.value-1 && !out->error;i+=3) {
        unsigned a=requests[i+1],b=requests[i+2];
        switch (requests[i]) {
        case 1: emit_fnode(out,7);break;
        case 2: {
            if (a>1) {out->error=-2;return;}
            const char *reg=a ? "%rdi" : "%rsi";
            emit_fnode(out,6,reg,reg);
            if (b>1) emit_fnode(out,5,b-1,reg);
            break;
        }
        case 3: emit_fnode(out,4,a,b);break;
        case 4: emit_fnode(out,3,a);break;
        case 5: emit_fnode(out,2,a);break;
        case 6: case 7: case 8: case 9: {
            static const char *const regs[]={"%al","%ax","%eax","%rax"};
            const char *reg=regs[requests[i]-6];
            emit_fnode(out,1,a,reg,reg,b);break;
        }
        case 10: emit_fnode(out,0);break;
        default: out->error=-2;return;
        }
    }
}
#endif
