/* Straight-line freestanding memory 0.4. All identifiers and source
   references are checked before printing. Only constant ABI symbols are
   emitted. Rebuilding both documents also checks every redundant field. */
enum { M4_MAX = 256, M4_NUM = 1, M4_REF, M4_UNIT, M4_RELEASED, M4_BUF, M4_ARRAY };
enum { M4_INDEX = 5 };
struct m4_op {
    char id[64], opcode[24], x[80], y[80];
    unsigned kind, first, second;
};
struct m4 {
    char module[64], param[3][64], result[80];
    struct m4_op ops[M4_MAX];
    unsigned count, ret;
    unsigned third, parameter, length, frame, base, unit, array;
    uint64_t literal[512];
};
static const char *const m4_types[] = {"", "u64", "ref", "unit", "", "buf", "array"};
#define M4_U "{\"kind\":\"primitive\",\"name\":\"u64\"}"
#define M4_R "{\"access\":\"unique\",\"kind\":\"reference\",\"region\":\"local\",\"target\":" M4_U "}"
#define M4_V "{\"kind\":\"primitive\",\"name\":\"unit\"}"
#define M4_EFFECT "\"effects\":[\"memory\"],"
#define M4_ALLOC "\"capability\":null,"
#define M4_STACK ",\"region\":\"local\",\"representation\":\"native\",\"storage\":\"stack\""

static int m4_copy(char *out, size_t cap, const char *s) {
    size_t n = strlen(s);
    if (!n || n >= cap) return 0;
    memcpy(out,s,n+1);
    return 1;
}

static node m4_item(node array, unsigned i) {
    if (!array_node(array) || i >= array->count) return NULL;
    node item = array+1;
    while (i--) item += item->span;
    return item;
}

/* Scalar decimal parsing shares overflow checks with pure CIR. */
static int m4_number(const char **at, uint64_t *value) {
    const char *start=*at;
    while (**at>='0' && **at<='9') ++*at;
    size_t n=*at-start;
    struct cj number={.raw=start,.bytes=n};
    return n && n<=20 && cir_literal(&number,T_U64,value);
}

static int m4_literals(struct m4 *m, const char *s) {
    if (!m->array || !m->length || m->length>512 || *s++!='[') return 0;
    for (unsigned i=0;i<m->length;i++) {
        if (i && *s++!=',') return 0;
        if (!m4_number(&s,&m->literal[i])) return 0;
    }
    return *s==']';
}

/* Extract just the variable fields. Canonical re-encoding is mandatory
   before any result is returned to the caller. */
static int m4_decode(struct m4 *m, node root) {
    node body = m4_item(member(root,"bodies"),0);
    node block = m4_item(member(body,"blocks"),0);
    node ops = member(block,"operations");
    node desc=member(member(root,"interface"),"types");
    if (!array_node(desc) || desc->count>6) return 0;
    for (node d=desc+1;d<desc+desc->span;d+=d->span) {
        node t=member(d,"type");
        const char *kind=str_field(t,"kind");
        if (!strcmp(kind,"function")) {
            node first=m4_item(member(t,"parameters"),0);
            m->parameter=!strcmp(str_field(first,"kind"),"reference") ?
                (!strcmp(str_field(member(first,"target"),"kind"),"array") ? M4_BUF : M4_REF) : M4_NUM;
        } else if (!strcmp(kind,"array")) m->array=1;
        else if (!strcmp(kind,"reference")) {
            node n=member(member(t,"target"),"length");
            uint64_t length;
            if (n) {
                if (!cir_literal(n,T_U32,&length) || !length || length>2147483647) return 0;
                m->length=(unsigned)length;
            }
        } else if (!strcmp(str_field(t,"name"),"unit")) m->unit=1;
    }
    if (!m->parameter) return 0;
    if (!array_node(ops) || ops->count > M4_MAX ||
        !m4_copy(m->module,64,str_field(member(root,"interface"),"module")) ||
        !m4_copy(m->result,80,str_field(member(member(block,"terminator"),"value"),"source"))) return 0;
    m->third=m4_item(member(block,"parameters"),2)!=NULL;
    for (unsigned i=0;i<2+m->third;i++)
        if (!m4_copy(m->param[i],64,str_field(m4_item(member(block,"parameters"),i),"name"))) return 0;
    for (node op=ops+1;op<ops+ops->span;op+=op->span) {
        struct m4_op *v=&m->ops[m->count++];
        node args=member(op,"inputs");
        if (!m4_copy(v->opcode,24,str_field(op,"op")) || !m4_copy(v->id,64,str_field(op,"id"))) return 0;
        node first=m4_item(args,0);
        if (m->array && !strcmp(v->opcode,"mem.alloc")) {
            node values=member(first,"literal");
            if (!array_node(values) || values->count!=m->length || m->length>512) return 0;
            unsigned j=0;
            for (node a=values+1;a<values+values->span;a+=a->span)
                if (!cir_literal(a,T_U64,&m->literal[j++])) return 0;
        } else if (!m4_copy(v->x,80,str_field(first,"source"))) return 0;
        if (args->count==2 && !m4_copy(v->y,80,str_field(m4_item(args,1),"source"))) return 0;
    }
    return 1;
}

static int m4_extract(struct m4 *m, char *data) {
    char *line=data;
    for (unsigned row=0;line;row++) {
        char *next=strchr(line,'\n');
        if (next) *next++=0;
        if (row==1 && sscanf(line,"module %63s",m->module)!=1) return 0;
        if (!strncmp(line,"type array = ",13)) m->array=1;
        if (!strncmp(line,"type unit = ",12)) m->unit=1;
        if (!strncmp(line,"type buf = ",11)) {
            const char *at=strstr(line,"\"length\":");
            uint64_t length;
            if (!at) return 0;
            at+=9;
            if (!m4_number(&at,&length) || !length || length>2147483647) return 0;
            m->length=(unsigned)length;
        }
        if (!strncmp(line,"block entry = ",14)) {
            char type[8];
            int fields=sscanf(line,"block entry = [{\"name\":\"%63[^\"]\",\"type\":\"%7[^\"]\"},{\"name\":\"%63[^\"]\",\"type\":\"u64\"},{\"name\":\"%63[^\"]",
                       m->param[0],type,m->param[1],m->param[2]);
            if (fields<3) return 0;
            m->third=fields==4;
            m->parameter=!strcmp(type,"ref") ? M4_REF : !strcmp(type,"buf") ? M4_BUF : M4_NUM;
        } else if (m->parameter) {
            if (!strncmp(line,"return ",7))
                return sscanf(line,"return {\"value\":{\"source\":\"%79[^\"]",m->result)==1;
            if (m->count==M4_MAX) return 0;
            struct m4_op *v=&m->ops[m->count++];
            if (sscanf(line,"let %63[^:]:%*s = %23s",v->id,v->opcode)!=2) return 0;
            if (m->array && !strcmp(v->opcode,"mem.alloc")) {
                const char *at=strstr(line,"\"literal\":");
                if (!at || !m4_literals(m,at+10)) return 0;
                line=next;
                continue;
            }
            const char *x=strstr(line,"\"source\":\"");
            if (!x || sscanf(x+10,"%79[^\"]",v->x)!=1) return 0;
            const char *y=strstr(x+10,"\"source\":\"");
            if (y && sscanf(y+10,"%79[^\"]",v->y)!=1) return 0;
        }
        line=next;
    }
    return 0;
}

/* Compare identifiers in bounded chunks. */
static int m4_equal(const char *a, size_t n, const char *b) {
    size_t len=strlen(b);
    for (size_t pos=0;pos<n;pos+=8) {
        size_t width=n-pos<8 ? n-pos : 8;
        uint64_t right=n==len ? cir_word(b+pos,width) : 0;
        if (ailig_declaration_body(61,cir_word(a+pos,width),right,n,len)!=1) return 0;
    }
    return n!=0;
}

/* Event 64 supplies the next candidate, a tagged match or UINT64_MAX. */
static unsigned m4_search(const struct m4 *m, const char *id, size_t length,
                          unsigned first, unsigned end) {
    unsigned arity=2+m->third;
    if (end>M4_MAX+2) return M4_MAX+2;
    for (unsigned i=first;i<end;) {
        const char *candidate=i<arity ? m->param[i] : m->ops[i-arity].id;
        int equal=m4_equal(id,length,candidate);
        uint64_t step=ailig_declaration_body(64,i,end,equal,0);
        if (step==(65536u|i)) return i;
        if (step<=i || step>=end) break;
        i=(unsigned)step;
    }
    return M4_MAX+2;
}

static unsigned m4_find(const struct m4 *m, const char *name, unsigned count) {
    size_t n=strlen(name);
    unsigned arity=2+m->third;
    if (n<6 || count>M4_MAX-m->third) return M4_MAX+2;
    uint64_t range=ailig_declaration_body(m->third ? 63 : 60,cir_word(name,6),cir_word(name+n-6,6),n,count);
    unsigned first=range>>16, end=range&65535;
    if (!range || end>count+arity) return M4_MAX+2;
    const char *id=first ? name : name+6;
    return m4_search(m,id,n-6,first,end);
}

static int m4_valid_name(const char *s) {
    return identifier(s) && !strpbrk(s,".-");
}

/* Stage zero alone needs these two direct accesses to compile their
   replacements. All subsequent stages require the generated definitions. */
_Static_assert(M4_MAX+2 == 258, "slot_read.ailig array extent");
#ifdef AILIG_SEED_STORAGE
static uint64_t ailig_slot_read(uint64_t *slots, uint64_t index) { return slots[index]; }
static uint64_t ailig_slot_write(uint64_t *slots, uint64_t index, uint64_t value) { return slots[index]=value; }
#else
extern uint64_t ailig_slot_read(uint64_t *, uint64_t);
extern uint64_t ailig_slot_write(uint64_t *, uint64_t, uint64_t);
#endif

static int slot_store(uint64_t *slots, unsigned index, uint64_t type) {
    uint64_t offset=ailig_declaration_body(62,index,0,0,0);
    if (offset>=sizeof(uint64_t)*(M4_MAX+2) || (offset&7)) return 0;
    return ailig_slot_write(slots,index,type)==type;
}

static int m4_check(struct m4 *m, uint64_t *types) {
    if (!identifier(m->module) || !m4_valid_name(m->param[0]) || !m4_valid_name(m->param[1]) ||
        !cj_before(m->param[0],m->param[1]) || !m->count) return 0;
    if (m->third && (m->parameter!=M4_BUF || m->count>=M4_MAX ||
        !m4_valid_name(m->param[2]) || !cj_before(m->param[1],m->param[2]) ||
        !slot_store(types,2,M4_NUM))) return 0;
    unsigned arity=2+m->third;
    if (m->array && (m->parameter!=M4_NUM || !m->unit)) return 0;
    if (!!m->length != (m->array || m->parameter==M4_BUF)) return 0;
    if (!slot_store(types,0,m->parameter)) return 0;
    if (!slot_store(types,1,M4_NUM)) return 0;
    unsigned live=0, allocation=0;
    m->base=(unsigned)ailig_module_main(87,0,(m->count+arity)*8);
    m->frame=(unsigned)ailig_declaration_body(56,m->base,m->array ? m->length : 0,0,0);
    if (!m->frame || m->frame>4096) return 0;
    for (unsigned i=0;i<m->count;i++) {
        struct m4_op *v=&m->ops[i];
        if (!m4_valid_name(v->id) || !strcmp(v->id,"param")) return 0;
        if (m4_search(m,v->id,strlen(v->id),arity,arity+i)!=M4_MAX+2) return 0;
        size_t n=strlen(v->opcode);
        if (n<8 || n>9) return 0;
        v->kind=(unsigned)ailig_declaration_body(53,cir_word(v->opcode,8),
            (unsigned char)v->opcode[8],0,0);
        if (m->array && v->kind==1) {
            if (allocation || !m->length || m->length>512) return 0;
            allocation=i+arity;
            if (!slot_store(types,allocation,M4_BUF)) return 0;
            live=1;
            continue;
        }
        v->first=m4_find(m,v->x,i);
        v->second=m4_find(m,v->y,i);
        if (!v->kind || v->first>=i+arity || (*v->y && v->second>=i+arity)) return 0;
        unsigned second=*v->y ? ailig_slot_read(types,v->second) : 0;
        if (v->kind==M4_INDEX) {
            if (ailig_declaration_body(55,ailig_slot_read(types,v->first),second,0,0)!=M4_REF) return 0;
            if (!slot_store(types,i+arity,M4_REF)) return 0;
            continue;
        }
        if ((v->kind==2 || v->kind==4) && !m->unit) return 0;
        if (m->array || m->parameter!=M4_NUM) {
            if (v->kind==1) return 0;
            if (v->kind==4) {
                if (ailig_declaration_body(57,live,allocation,second,v->first)!=M4_UNIT) return 0;
                for (unsigned j=allocation;j<i+arity;j++)
                    if (!slot_store(types,j,ailig_declaration_body(58,ailig_slot_read(types,j),0,0,0))) return 0;
                if (!slot_store(types,i+arity,M4_UNIT)) return 0;
                live=0;
                continue;
            }
        }
        uint64_t result=ailig_declaration_body(35,v->kind,ailig_slot_read(types,v->first),second,
                                              m->parameter==M4_NUM ? live : 1);
        if (result<1 || result>3) return 0;
        if (!slot_store(types,i+arity,(unsigned)result)) return 0;
        if (result==M4_REF) live++;
        if (v->kind==4) { if (!slot_store(types,v->first,M4_RELEASED)) return 0; live--; }
    }
    if (m->array && !allocation) return 0;
    m->ret=m4_find(m,m->result,m->count);
    return m->ret<m->count+arity && ailig_declaration_body(35,5,ailig_slot_read(types,m->ret),0,live)==1;
}

/* Hash and sort the distinct descriptors for a single exported main. */
static void freestanding_api(struct json_buf *api, const char *module, char hashes[][65],
                             const char *const *descriptors, unsigned count) {
    struct json_buf types[7]={{0}};
    unsigned order[]={0,1,2,3,4,5,6};
    char hex[65];
    for (unsigned i=0;i<count;i++) {
        emit(&types[i],"{\"profile\":\"freestanding\",\"read_only\":true,"
             "\"schema\":\"ailig.language-type-descriptor/0.3\",\"type\":%s}",descriptors[i]);
        seal(&types[i],types[i].len-1,"type_sha256",hashes[i]);
        for (unsigned j=i;j && cj_before(hashes[order[j]],hashes[order[j-1]]);j--) {
            unsigned tmp=order[j]; order[j]=order[j-1]; order[j-1]=tmp;
        }
    }
    emit(api,"{\"functions\":[{\"export\":true,\"name\":\"main\",\"type_sha256\":\"%s\"}],"
         "\"module\":\"%s\"",hashes[0],module);
    size_t pos=api->len;
    emit(api,",\"profile\":\"freestanding\",\"read_only\":true,"
         "\"schema\":\"ailig.typed-module-interface/0.3\",\"types\":[");
    for (unsigned i=0;i<count;i++) {
        if (i && !strcmp(hashes[order[i]],hashes[order[i-1]])) {
            free(types[order[i]].data);
            continue;
        }
        if (i) emit(api,",");
        append_json(api,&types[order[i]]);
        free(types[order[i]].data);
    }
    emit(api,"]}");
    seal(api,pos,"module_sha256",hex);
}

static void m4_encode(struct json_buf *out, const struct m4 *m, int source) {
    char hashes[7][65]={{0}}, hex[65];
    struct json_buf api={0}, body={0};
    const char *key=source ? "type" : "type_sha256";
    char array[128], buf[256], fn[512];
    snprintf(array,sizeof array,"{\"element\":" M4_U ",\"kind\":\"array\",\"length\":%u}",m->length);
    snprintf(buf,sizeof buf,"{\"access\":\"unique\",\"kind\":\"reference\",\"region\":\"local\",\"target\":%s}",array);
    const char *arg=m->parameter==M4_BUF ? buf : m->parameter==M4_REF ? M4_R : M4_U;
    snprintf(fn,sizeof fn,"{\"abi\":\"ailig\",\"effects\":[\"memory\"],\"kind\":\"function\",\"parameters\":[%s,"
             M4_U "%s],\"result\":" M4_U "}",arg,m->third ? "," M4_U : "");
    if (source) {
        emit(&body,"ailig memory 0.4\nmodule %s\nprofile freestanding\n",m->module);
        if (m->array) emit(&body,"type array = %s\ntype unit = " M4_V "\n",array);
        if (m->length) emit(&body,"type buf = %s\n",buf);
        emit(&body,"type ref = " M4_R "\ntype u64 = " M4_U "\n");
        if (m->unit && !m->array) emit(&body,"type unit = " M4_V "\n");
        emit(&body,"fn main = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":true,"
             "\"parameters\":[\"%s\",\"u64\"%s],\"result\":\"u64\"}\n",m4_types[m->parameter],m->third ? ",\"u64\"" : "");
        emit(&body,"block entry = [{\"name\":\"%s\",\"type\":\"%s\"},"
             "{\"name\":\"%s\",\"type\":\"u64\"}",m->param[0],m4_types[m->parameter],m->param[1]);
        if (m->third) emit(&body,",{\"name\":\"%s\",\"type\":\"u64\"}",m->param[2]);
        emit(&body,"]\n");
    } else {
        /* Duplicate descriptors are collapsed by freestanding_api. */
        const char *descriptors[]={fn,M4_U,M4_R,m->unit ? M4_V : M4_U,M4_U,
                                   m->length ? buf : M4_U,m->array ? array : M4_U};
        freestanding_api(&api,m->module,hashes,descriptors,7);
        emit(&body,"{\"blocks\":[{\"name\":\"entry\",\"operations\":[");
    }
    const char *num=source ? "u64" : hashes[M4_NUM];
    const char *ref=source ? "ref" : hashes[M4_REF];
    const char *buffer=source ? "buf" : hashes[M4_BUF];
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        unsigned op=v->kind, result=op==1 && m->array ? M4_BUF :
            (op==1 || op==M4_INDEX) ? M4_REF : op==3 ? M4_NUM : M4_UNIT;
        if (source) emit(&body,"let %s:%s = %s ",v->id,m4_types[result],v->opcode);
        else if (i) emit(&body,",");
        emit(&body,"{%s%s",op==1 ? M4_ALLOC : "",op==M4_INDEX ? "\"effects\":[]," : M4_EFFECT);
        if (!source) emit(&body,"\"id\":\"%s\",",v->id);
        if (op==1 && m->array) {
            emit(&body,"\"inputs\":[{\"literal\":[");
            for (unsigned j=0;j<m->length;j++)
                emit(&body,"%s%llu",j ? "," : "",(unsigned long long)m->literal[j]);
            emit(&body,"],\"name\":\"value\",\"%s\":\"%s\"}",key,source ? "array" : hashes[M4_ARRAY]);
        } else {
            const char *port=op==M4_INDEX ? "index" : (op==2 || op==3) ? "reference" : "value";
            const char *type=op==1 || op==M4_INDEX ? num : op==4 && m->array ? buffer : ref;
            emit(&body,"\"inputs\":[{\"name\":\"%s\",\"source\":\"%s\",\"%s\":\"%s\"}",port,v->x,key,type);
            if (op==2 || op==M4_INDEX)
                emit(&body,",{\"name\":\"%s\",\"source\":\"%s\",\"%s\":\"%s\"}",
                     op==2 ? "value" : "reference",v->y,key,op==2 ? num : buffer);
        }
        emit(&body,"]");
        if (!source) emit(&body,",\"op\":\"%s\",\"outputs\":[{\"name\":\"value\","
                          "\"type_sha256\":\"%s\"}]",v->opcode,hashes[result]);
        emit(&body,"%s}%s",op==1 ? M4_STACK : "",source ? "\n" : "");
    }
    if (source) {
        emit(&body,"return {\"value\":{\"source\":\"%s\",\"type\":\"u64\"}}\nendblock\nend\n",m->result);
        *out=body;
        return;
    }
    emit(&body,"],\"parameters\":[");
    for (unsigned i=0;i<2+m->third;i++)
        emit(&body,"%s{\"name\":\"%s\",\"type_sha256\":\"%s\"}",i ? "," : "",
             m->param[i],i ? num : hashes[m->parameter]);
    emit(&body,"],\"terminator\":{\"kind\":\"return\","
         "\"value\":{\"source\":\"%s\",\"type_sha256\":\"%s\"}}}]",m->result,num);
    size_t pos=body.len;
    emit(&body,",\"entry_block\":\"entry\",\"function\":\"main\",\"interface\":");
    append_json(&body,&api);
    emit(&body,",\"read_only\":true,\"schema\":\"ailig.structured-memory-function-body/0.4\"}");
    seal(&body,pos,"body_sha256",hex);
    emit(out,"{\"bodies\":[");
    append_json(out,&body);
    emit(out,"],\"entrypoints\":[\"main\"],\"interface\":");
    append_json(out,&api);
    pos=out->len;
    emit(out,",\"read_only\":true,\"schema\":\"ailig.structured-memory-module/0.4\",\"statics\":[]}");
    seal(out,pos,"memory_module_sha256",hex);
    free(body.data);
    free(api.data);
}

/* Keep the checked addresses in their own slots. Values never become pointers. */
static void buffer_assembly(struct json_buf *out, const struct m4 *m) {
    emit(out,".text\n.globl ailig_entry\n.hidden ailig_entry\n.type ailig_entry,@function\n"
         "ailig_entry:\n    subq $%u, %%rsp\n",m->frame);
    if (m->parameter!=M4_NUM) {
        unsigned long long last=8ULL*(m->length ? m->length : 1)-1;
        emit(out,"    testq %%rdi, %%rdi\n    jz ailig_entry_invalid_buffer\n"
             "    testq $7, %%rdi\n    jnz ailig_entry_invalid_buffer\n"
             "    movabsq $%llu, %%rax\n    addq %%rdi, %%rax\n"
             "    jc ailig_entry_invalid_buffer\n",last);
    }
    emit(out,"    movq %%rdi, 0(%%rsp)\n    movq %%rsi, 8(%%rsp)\n");
    if (m->third) emit(out,"    movq %%rdx, 16(%%rsp)\n");
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        /* Event 65 selects the instruction sequence, low byte first. */
        uint64_t program=ailig_declaration_body(65,v->kind,0,0,0);
        if (!program) { out->error=-1; return; }
        if (program==11) continue; /* Release affects validation only. */
        uint64_t plan=ailig_declaration_body(59,v->kind,v->first,i+m->third,v->second);
        unsigned pointer=plan & 65535, scalar=(plan>>16) & 65535, dst=plan>>32;
        if (!dst || dst>=m->base || pointer>=dst || scalar>=dst ||
            ((pointer|scalar|dst)&7)) { out->error=-1; return; }
        for (;program;program>>=8) {
            switch (program&255) {
            case 1: emit(out,"    movq %u(%%rsp), %%rcx\n",pointer); break;
            case 2: emit(out,"    movq %u(%%rsp), %%rax\n",scalar); break;
            case 3: emit(out,"    cmpq $%u, %%rax\n",m->length); break;
            case 4: emit(out,"    jae ailig_entry_invalid_buffer\n"); break;
            case 5: emit(out,"    leaq (%%rcx,%%rax,8), %%rax\n"); break;
            case 6: emit(out,"    movq %%rax, %u(%%rsp)\n",dst); break;
            case 7: emit(out,"    movq %%rax, (%%rcx)\n"); break;
            case 8: emit(out,"    movq (%%rcx), %%rax\n"); break;
            case 9:
                for (unsigned j=0;j<m->length;j++)
                    emit(out,"    movabsq $0x%llx, %%rax\n    movq %%rax, %u(%%rsp)\n",
                         (unsigned long long)m->literal[j],m->base+8*j);
                break;
            case 10: emit(out,"    leaq %u(%%rsp), %%rax\n",m->base); break;
            default: out->error=-1; return;
            }
        }
    }
    emit(out,"    movq %u(%%rsp), %%rax\n    addq $%u, %%rsp\n    ret\n"
         "ailig_entry_invalid_buffer:\n    ud2\n.size ailig_entry,.-ailig_entry\n"
         ".section .note.GNU-stack,\"\",@progbits\n",8*m->ret,m->frame);
}

static void m4_assembly(struct json_buf *out, const struct m4 *m) {
    if (m->array || m->parameter!=M4_NUM) {
        buffer_assembly(out,m);
        return;
    }
    unsigned frame=m->frame;
    emit(out,".text\n.globl ailig_entry\n.hidden ailig_entry\n.type ailig_entry,@function\n"
         "ailig_entry:\n    subq $%u, %%rsp\n    movq %%rdi, 0(%%rsp)\n    movq %%rsi, 8(%%rsp)\n"
         "    jmp ailig_entry_block0\nailig_entry_block0:\n",frame);
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        uint64_t move=ailig_declaration_body(54,v->kind,v->first,i,v->second);
        if (!move) continue;
        unsigned src=(uint32_t)move, dest=move>>32;
        emit(out,"    movq %u(%%rsp), %%rax\n    movq %%rax, %u(%%rsp)\n",src,dest);
    }
    emit(out,"    movq %u(%%rsp), %%rax\n    jmp ailig_entry_return\nailig_entry_return:\n"
         "    addq $%u, %%rsp\n    ret\n.size ailig_entry,.-ailig_entry\n"
         ".section .note.GNU-stack,\"\",@progbits\n",8*m->ret,frame);
}

#include "records.inc"

static int freestanding_process(int record, const char *data, size_t length, node root, struct layout_output *output) {
    struct m4 *m=calloc(1,sizeof(*m));
    struct projection projection={0};
    uint64_t types[M4_MAX+2]={0};
    struct json_buf canonical={0}, result={0};
    char *copy=NULL;
    int rc=-1;
    if (!m) return -2;
    if (root) {
        if (!(record ? r_decode(&projection,root) : m4_decode(m,root))) goto done;
    } else {
        if (length>MAX_ITEMS || memchr(data,0,length)) goto done;
        copy=malloc(length+2);
        if (!copy) { rc=-2; goto done; }
        size_t n=0;
        for (size_t i=0;i<length;i++) {
            if (data[i]=='\r' && i+1<length && data[i+1]=='\n') continue;
            copy[n++]=data[i];
        }
        if (!n || copy[n-1]!='\n') copy[n++]='\n';
        copy[n]=0;
        if (!(record ? r_extract(&projection,copy) : m4_extract(m,copy))) goto done;
        for (size_t i=0;i<n;i++) if (!copy[i]) copy[i]='\n';
        data=copy;
        length=n;
    }
    if (record) {
        if (!identifier(projection.module) || !m4_valid_name(projection.param) ||
            !m4_valid_name(projection.result) || !r_layout_check(&projection.in,&projection,0) ||
            !r_layout_check(&projection.out,&projection,1)) goto done;
        if (root) r_cir(&canonical,&projection);
        else r_source(&canonical,&projection);
    } else {
        if (!m4_check(m,types)) goto done;
        m4_encode(&canonical,m,!root);
    }
    if (canonical.error) { rc=-2; goto done; }
    if (canonical.len!=length || memcmp(canonical.data,data,length)) goto done;
    rc=0;
    if (output) {
        if (record) {
            if (root) r_assembly(&result,&projection);
            else r_cir(&result,&projection);
        } else if (root) m4_assembly(&result,m);
        else m4_encode(&result,m,0);
        if (result.error) { free(result.data); rc=-2; }
        else *output=(struct layout_output){result.data,result.len};
    }
done:
    free(canonical.data);
    free(copy);
    free(m);
    return rc;
}

int layout_freestanding_source(const char *data, size_t length, struct layout_output *cir) {
    if (!data || !length || (cir && (cir->data || cir->length))) return -1;
    return freestanding_process(length>=9 && !memcmp(data,"ailig 0.4",9),data,length,NULL,cir);
}
