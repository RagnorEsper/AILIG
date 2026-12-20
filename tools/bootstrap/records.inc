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

static int r_parse(struct r_layout *r, const char *s) {
    while (*s) {
        if (r->count==R_FIELDS) return 0;
        struct r_field *f=&r->fields[r->count++];
        if (sscanf(s,"%31[a-z0-9_]:%7[u0-9]",f->name,f->type)!=2) return 0;
        s+=strlen(f->name)+1+strlen(f->type);
        if (!*s) return 1;
        if (*s++!=',') return 0;
    }
    return 0;
}

static int r_extract(struct projection *p, char *text) {
    char input[360], output[360];
    char *line=text;
    for (unsigned i=0;line;i++) {
        char *next=strchr(line,'\n');
        if (next) *next++=0;
        if (i==1 && sscanf(line,"module %63s",p->module)!=1) return 0;
        if (i==3 && (sscanf(line,"export fn main(%31[^:]:record<%359[^>]>) -> record<%359[^>]>",
                            p->param,input,output)!=3 || !r_parse(&p->in,input) || !r_parse(&p->out,output))) return 0;
        if (i>=5 && i<5+p->in.count) {
            if (sscanf(line," let %31[^:]",p->in.fields[i-5].value)!=1) return 0;
        } else if (i==5+p->in.count) {
            if (sscanf(line," let %31[^:]",p->result)!=1) return 0;
            const char *args=strstr(line," = record.make ");
            if (!args) return 0;
            args+=15;
            for (unsigned j=0;j<p->out.count;j++) {
                if (j && *args++!=' ') return 0;
                char *v=p->out.fields[j].value;
                if (sscanf(args,"%31[a-z0-9_]",v)!=1) return 0;
                args+=strlen(v);
            }
            return 1;
        }
        line=next;
    }
    return 0;
}

static int r_decode_fields(struct r_layout *r, node type) {
    node fields=member(type,"fields");
    if (!array_node(fields) || !fields->count || fields->count>R_FIELDS) return 0;
    for (unsigned i=0;i<fields->count;i++) {
        node item=m4_item(fields,i);
        struct r_field *f=&r->fields[r->count++];
        if (!m4_copy(f->name,32,str_field(item,"name")) ||
            !m4_copy(f->type,8,str_field(member(item,"type"),"name"))) return 0;
    }
    return 1;
}

static int r_decode(struct projection *p, node root) {
    node api=member(root,"interface"), types=member(api,"types"), fn=NULL;
    if (!array_node(types) || types->count>7 || !m4_copy(p->module,64,str_field(api,"module"))) return 0;
    for (unsigned i=0;i<types->count;i++) {
        node type=member(m4_item(types,i),"type");
        if (!strcmp(str_field(type,"kind"),"function")) fn=type;
    }
    if (!r_decode_fields(&p->in,m4_item(member(fn,"parameters"),0)) ||
        !r_decode_fields(&p->out,member(fn,"result"))) return 0;
    node block=m4_item(member(m4_item(member(root,"bodies"),0),"blocks"),0);
    node ops=member(block,"operations");
    if (!m4_copy(p->param,32,str_field(m4_item(member(block,"parameters"),0),"name"))) return 0;
    for (unsigned i=0;i<p->in.count;i++)
        if (!m4_copy(p->in.fields[i].value,32,str_field(m4_item(ops,i),"id"))) return 0;
    node make=m4_item(ops,p->in.count);
    if (!m4_copy(p->result,32,str_field(make,"id"))) return 0;
    for (unsigned i=0;i<p->out.count;i++) {
        const char *s=str_field(m4_item(member(make,"inputs"),i),"source");
        if (sscanf(s,"%31[a-z0-9_]",p->out.fields[i].value)!=1) return 0;
    }
    return 1;
}

static int r_layout_check(struct r_layout *r, const struct projection *p, int output) {
    for (unsigned i=0;i<r->count;i++) {
        struct r_field *f=&r->fields[i];
        if (!m4_valid_name(f->name) || !m4_valid_name(f->value) ||
            (i && strcmp(r->fields[i-1].name,f->name)>=0)) return 0;
        static const char *const names[]={"u8","u16","u32","u64"};
        unsigned k=0;
        while (k<4 && strcmp(f->type,names[k])) k++;
        if (k==4) return 0;
        f->bytes=1u<<k;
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
        uint64_t offset=ailig_declaration_body(36,f->bytes,width,r->size,0);
        if (offset>64-f->bytes) return 0;
        f->offset=(unsigned)offset;
        r->size=f->offset+f->bytes;
        if (r->align<f->bytes) r->align=f->bytes;
    }
    uint64_t size=ailig_declaration_body(36,r->align,r->align,r->size,0);
    if (!size || size>64) return 0;
    r->size=(unsigned)size;
    return 1;
}

static void r_fields(struct json_buf *b, const struct r_layout *r, int source) {
    emit(b,source ? "record<" : "{\"fields\":[");
    for (unsigned i=0;i<r->count;i++) {
        const struct r_field *f=&r->fields[i];
        if (i) emit(b,",");
        if (source) emit(b,"%s:%s",f->name,f->type);
        else emit(b,"{\"name\":\"%s\",\"type\":{\"kind\":\"primitive\",\"name\":\"%s\"}}",f->name,f->type);
    }
    emit(b,source ? ">" : "],\"kind\":\"record\"}");
}

static void r_source(struct json_buf *b, const struct projection *p) {
    emit(b,"ailig 0.4\nmodule %s\nprofile freestanding\nexport fn main(%s:",p->module,p->param);
    r_fields(b,&p->in,1);
    emit(b,") -> ");
    r_fields(b,&p->out,1);
    emit(b,"\n  block entry(%s:",p->param);
    r_fields(b,&p->in,1);
    emit(b,")\n");
    for (unsigned i=0;i<p->in.count;i++) {
        const struct r_field *f=&p->in.fields[i];
        emit(b,"    let %s:%s = record.get %s %s\n",f->value,f->type,f->name,p->param);
    }
    emit(b,"    let %s:",p->result);
    r_fields(b,&p->out,1);
    emit(b," = record.make");
    for (unsigned i=0;i<p->out.count;i++) emit(b," %s",p->out.fields[i].value);
    emit(b,"\n    return %s\nend\n",p->result);
}

static void r_cir(struct json_buf *out, const struct projection *p) {
    struct json_buf types[7]={{0}}, api={0}, body={0};
    char hash[7][65]={{0}}, digest[65];
    const char *descriptors[7];
    unsigned ids[R_FIELDS], n=3;
    r_fields(&types[1],&p->in,0);
    r_fields(&types[2],&p->out,0);
    if (types[1].error || types[2].error) { out->error=-2; goto done; }
    emit(&types[0],"{\"abi\":\"ailig\",\"effects\":[],\"kind\":\"function\","
         "\"parameters\":[%s],\"result\":%s}",types[1].data,types[2].data);
    for (unsigned i=0;i<p->in.count;i++) {
        const char *name=p->in.fields[i].type;
        unsigned j=0;
        while (j<i && strcmp(name,p->in.fields[j].type)) j++;
        if (j==i) {
            ids[i]=n;
            emit(&types[n++],"{\"kind\":\"primitive\",\"name\":\"%s\"}",name);
        } else ids[i]=ids[j];
    }
    for (unsigned i=0;i<n;i++) {
        if (types[i].error) { out->error=-2; goto done; }
        descriptors[i]=types[i].data;
    }
    freestanding_api(&api,p->module,hash,descriptors,n);
    emit(&body,"{\"blocks\":[{\"name\":\"entry\",\"operations\":[");
    for (unsigned i=0;i<p->in.count;i++) {
        const struct r_field *f=&p->in.fields[i];
        emit(&body,"{\"effects\":[],\"id\":\"%s\",\"inputs\":[{\"name\":\"value\","
             "\"source\":\"param:%s\",\"type_sha256\":\"%s\"}],\"op\":\"record.get\","
             "\"outputs\":[{\"name\":\"value\",\"type_sha256\":\"%s\"}],\"selector\":\"%s\"},",
             f->value,p->param,hash[1],hash[ids[i]],f->name);
    }
    emit(&body,"{\"effects\":[],\"id\":\"%s\",\"inputs\":[",p->result);
    for (unsigned i=0;i<p->out.count;i++) {
        const struct r_field *f=&p->out.fields[i];
        emit(&body,"%s{\"name\":\"%s\",\"source\":\"%s:value\",\"type_sha256\":\"%s\"}",
             i ? "," : "",f->name,f->value,hash[ids[f->index]]);
    }
    emit(&body,"],\"op\":\"record.make\",\"outputs\":[{\"name\":\"value\",\"type_sha256\":\"%s\"}]}],"
         "\"parameters\":[{\"name\":\"%s\",\"type_sha256\":\"%s\"}],"
         "\"terminator\":{\"kind\":\"return\",\"value\":{\"source\":\"%s:value\",\"type_sha256\":\"%s\"}}}]",
         hash[2],p->param,hash[1],p->result,hash[2]);
    size_t pos=body.len;
    emit(&body,",\"entry_block\":\"entry\",\"function\":\"main\",\"interface\":");
    append_json(&body,&api);
    emit(&body,",\"read_only\":true,\"schema\":\"ailig.structured-function-body/0.3\"}");
    seal(&body,pos,"body_sha256",digest);
    emit(out,"{\"bodies\":[");
    append_json(out,&body);
    emit(out,"],\"entrypoints\":[\"main\"],\"interface\":");
    append_json(out,&api);
    pos=out->len;
    emit(out,",\"read_only\":true,\"schema\":\"ailig.structured-linked-module/0.3\"}");
    seal(out,pos,"linked_sha256",digest);
done:
    for (unsigned i=0;i<7;i++) free(types[i].data);
    free(api.data);
    free(body.data);
}

static void r_assembly(struct json_buf *out, const struct projection *p) {
    emit(out,".text\n.globl ailig_entry\n.hidden ailig_entry\n.type ailig_entry,@function\nailig_entry:\n");
    for (unsigned i=0;i<2;i++) {
        const char *reg=i ? "%rdi" : "%rsi";
        unsigned align=i ? p->out.align : p->in.align;
        emit(out,"testq %s, %s\njz 9f\n",reg,reg);
        if (align>1) emit(out,"testq $%u, %s\njnz 9f\n",align-1,reg);
    }
    emit(out,"movq %%rdi, %%rax\nsubq %%rsi, %%rax\ncmpq $%u, %%rax\njb 9f\n"
         "movq %%rsi, %%rax\nsubq %%rdi, %%rax\ncmpq $%u, %%rax\njb 9f\n",p->in.size,p->out.size);
    unsigned char used[64]={0};
    for (unsigned i=0;i<p->in.count;i++)
        memset(used+p->in.fields[i].offset,1,p->in.fields[i].bytes);
    for (unsigned i=0;i<p->in.size;i++)
        if (!used[i]) emit(out,"cmpb $0, %u(%%rsi)\njne 9f\n",i);
    for (unsigned i=0;i<p->out.size;i++) emit(out,"movb $0, %u(%%rdi)\n",i);
    for (unsigned i=0;i<p->out.count;i++) {
        const struct r_field *f=&p->out.fields[i];
        const char *reg=f->bytes==1 ? "%al" : f->bytes==2 ? "%ax" : f->bytes==4 ? "%eax" : "%rax";
        emit(out,"mov %u(%%rsi), %s\nmov %s, %u(%%rdi)\n",p->in.fields[f->index].offset,reg,reg,f->offset);
    }
    emit(out,"ret\n9:\nud2\n.size ailig_entry,.-ailig_entry\n.section .note.GNU-stack,\"\",@progbits\n");
}
