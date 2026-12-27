/* Straight-line freestanding memory 0.4. All identifiers and source
   references are checked before printing. Only constant ABI symbols are
   emitted. Rebuilding both documents also checks every redundant field. */
enum { M4_MAX = 256, M4_NUM = 1, M4_REF, M4_UNIT, M4_RELEASED, M4_BUF, M4_ARRAY, M4_BOOL };
enum { M4_INDEX = 5, M4_ADD = 6, M4_EQ = 7, M4_GE = 11 };
struct m4_op {
    char id[64], opcode[24], x[80], y[80];
    unsigned kind, first, second;
};
struct m4 {
    char module[64], param[3][64], result[80];
    struct m4_op ops[M4_MAX];
    unsigned count, ret;
    unsigned third, parameter, length, frame, base, unit, array, width;
    uint64_t literal[512];
};
static const char *const m4_types[] = {"", "u64", "ref", "unit", "", "buf", "array", "bool"};
#define M4_U "{\"kind\":\"primitive\",\"name\":\"u64\"}"
#define M4_R "{\"access\":\"unique\",\"kind\":\"reference\",\"region\":\"local\",\"target\":" M4_U "}"
#define M4_V "{\"kind\":\"primitive\",\"name\":\"unit\"}"
#define M4_B "{\"kind\":\"primitive\",\"name\":\"bool\"}"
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
    if (!array_node(array) || i >= cj_count(array)) return NULL;
    node item = array+1;
    while (i--) item=cj_next(item,cj_end(array));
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
static unsigned m4_width(const char *name) {
    return !strcmp(name,"u64") ? 8 : !strcmp(name,"u32") ? 4 : !strcmp(name,"u8") ? 1 : 0;
}

static int m4_decode(struct m4 *m, node root) {
    node body = m4_item(member(root,"bodies"),0);
    node block = m4_item(member(body,"blocks"),0);
    node ops = member(block,"operations");
    node desc=member(member(root,"interface"),"types");
    if (!array_node(desc) || cj_count(desc)>6) return 0;
    for (node d=desc+1;d<cj_end(desc);d=cj_next(d,cj_end(desc))) {
        node t=member(d,"type");
        const char *kind=str_field(t,"kind");
        if (!strcmp(kind,"function")) {
            node first=m4_item(member(t,"parameters"),0);
            m->width=m4_width(str_field(member(t,"result"),"name"));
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
    if (!array_node(ops) || cj_count(ops) > M4_MAX ||
        !m4_copy(m->module,64,str_field(member(root,"interface"),"module")) ||
        !m4_copy(m->result,80,str_field(member(member(block,"terminator"),"value"),"source"))) return 0;
    m->third=m4_item(member(block,"parameters"),2)!=NULL;
    for (unsigned i=0;i<2+m->third;i++)
        if (!m4_copy(m->param[i],64,str_field(m4_item(member(block,"parameters"),i),"name"))) return 0;
    for (node op=ops+1;op<cj_end(ops);op=cj_next(op,cj_end(ops))) {
        struct m4_op *v=&m->ops[m->count++];
        node args=member(op,"inputs");
        if (!array_node(args)) return 0;
        if (!m4_copy(v->opcode,24,str_field(op,"op")) || !m4_copy(v->id,64,str_field(op,"id"))) return 0;
        node first=m4_item(args,0);
        if (m->array && !strcmp(v->opcode,"mem.alloc")) {
            node values=member(first,"literal");
            if (!array_node(values) || cj_count(values)!=m->length || m->length>512) return 0;
            unsigned j=0;
            for (node a=values+1;a<cj_end(values);a=cj_next(a,cj_end(values)))
                if (!cir_literal(a,T_U64,&m->literal[j++])) return 0;
        } else if (!m4_copy(v->x,80,str_field(first,"source"))) return 0;
        if (cj_count(args)==2 && !m4_copy(v->y,80,str_field(m4_item(args,1),"source"))) return 0;
    }
    return 1;
}

static int m4_extract(struct m4 *m, char *data) {
    char *line=data;
    for (unsigned row=0;line;row++) {
        char *next=strchr(line,'\n');
        if (next) *next++=0;
        if (row==1 && scan_fields(line,"module %63s",m->module)!=1) return 0;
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
            char type[8], scalar[8];
            int fields=scan_fields(line,"block entry = [{\"name\":\"%63[^\"]\",\"type\":\"%7[^\"]\"},{\"name\":\"%63[^\"]\",\"type\":\"%7[^\"]\"},{\"name\":\"%63[^\"]",
                       m->param[0],type,m->param[1],scalar,m->param[2]);
            if (fields<4) return 0;
            m->third=fields==5;
            m->width=m4_width(scalar);
            m->parameter=!strcmp(type,"ref") ? M4_REF : !strcmp(type,"buf") ? M4_BUF : M4_NUM;
        } else if (m->parameter) {
            if (!strncmp(line,"return ",7))
                return scan_fields(line,"return {\"value\":{\"source\":\"%79[^\"]",m->result)==1;
            if (m->count==M4_MAX) return 0;
            struct m4_op *v=&m->ops[m->count++];
            if (scan_fields(line,"let %63[^:]:%*s = %23s",v->id,v->opcode)!=2) return 0;
            if (m->array && !strcmp(v->opcode,"mem.alloc")) {
                const char *at=strstr(line,"\"literal\":");
                if (!at || !m4_literals(m,at+10)) return 0;
                line=next;
                continue;
            }
            const char *x=strstr(line,"\"source\":\"");
            if (!x || scan_fields(x+10,"%79[^\"]",v->x)!=1) return 0;
            const char *y=strstr(x+10,"\"source\":\"");
            if (y && scan_fields(y+10,"%79[^\"]",v->y)!=1) return 0;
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

_Static_assert(M4_MAX+2 == AILIG_SLOT_COUNT, "slot_read.ailig array extent");

static int slot_store(uint64_t *slots, unsigned index, uint64_t type) {
    uint64_t offset=ailig_declaration_body(62,index,0,0,0);
    if (offset>=sizeof(uint64_t)*(M4_MAX+2) || (offset&7)) return 0;
    return ailig_slot_write(slots,index,type)==type;
}

static int m4_check(struct m4 *m, uint64_t *types) {
    if (!identifier(m->module) || !m4_valid_name(m->param[0]) || !m4_valid_name(m->param[1]) ||
        !cj_before(m->param[0],m->param[1]) || !m->count) return 0;
    unsigned flags=m->third | (m->array<<1) | (m->unit<<2);
    uint64_t header=ailig_module_main(871,((uint64_t)m->count<<12)|(flags<<8)|
                                      (m->parameter<<4)|m->width,m->length);
    if (header==UINT64_MAX) return 0;
    unsigned arity=header&255;
    if (m->third && (!m4_valid_name(m->param[2]) ||
        !cj_before(m->param[1],m->param[2]) || !slot_store(types,2,M4_NUM))) return 0;
    if (!slot_store(types,0,m->parameter)) return 0;
    if (!slot_store(types,1,M4_NUM)) return 0;
    unsigned live=0, allocation=0;
    m->base=(unsigned)ailig_module_main(87,0,(header>>8)*8);
    m->frame=(unsigned)ailig_declaration_body(56,m->base,m->array ? m->length : 0,0,0);
    if (!m->frame || m->frame>4096) return 0;
    for (unsigned i=0;i<m->count;i++) {
        struct m4_op *v=&m->ops[i];
        if (!m4_valid_name(v->id) || !strcmp(v->id,"param")) return 0;
        if (m4_search(m,v->id,strlen(v->id),arity,arity+i)!=M4_MAX+2) return 0;
        size_t n=strlen(v->opcode);
        if (n==16) {
            v->kind=(unsigned)ailig_module_main(911,cir_word(v->opcode,8),cir_word(v->opcode+8,8));
            /* Only the existing borrowed/indexed buffer ABI is composable here. */
            if (v->kind!=M4_ADD || m->width!=8 || (!m->array && m->parameter==M4_NUM)) return 0;
            v->first=m4_find(m,v->x,i);
            v->second=m4_find(m,v->y,i);
            if (v->first>=i+arity || v->second>=i+arity ||
                ailig_slot_read(types,v->first)!=M4_NUM || ailig_slot_read(types,v->second)!=M4_NUM ||
                !slot_store(types,i+arity,M4_NUM)) return 0;
            continue;
        }
        if (n<8 || n>9) return 0;
        v->kind=(unsigned)ailig_declaration_body(53,cir_word(v->opcode,8),
            (unsigned char)v->opcode[8],0,0);
        uint64_t route=ailig_module_main(879,v->kind,
            m->width|(m->parameter<<4)|(m->array<<8)|(m->unit<<9));
        if (route==UINT64_MAX) return 0;
        if (route==1) {
            if (allocation || !m->length || m->length>512) return 0;
            allocation=i+arity;
            if (!slot_store(types,allocation,M4_BUF)) return 0;
            live=1;
            continue;
        }
        v->first=m4_find(m,v->x,i);
        v->second=m4_find(m,v->y,i);
        if (v->first>=i+arity || (*v->y && v->second>=i+arity)) return 0;
        unsigned second=*v->y ? ailig_slot_read(types,v->second) : 0;
        if (route==2) {
            if (ailig_declaration_body(55,ailig_slot_read(types,v->first),second,0,0)!=M4_REF) return 0;
            if (!slot_store(types,i+arity,M4_REF)) return 0;
            continue;
        }
        if (route==3) {
            if (ailig_declaration_body(57,live,allocation,second,v->first)!=M4_UNIT) return 0;
            for (unsigned j=allocation;j<i+arity;j++)
                if (!slot_store(types,j,ailig_declaration_body(58,ailig_slot_read(types,j),0,0,0))) return 0;
            if (!slot_store(types,i+arity,M4_UNIT)) return 0;
            live=0;
            continue;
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
static void freestanding_api(struct json_buf *api, enum document_kind kind,
                             const char *module, char hashes[][65],
                             const char *const *descriptors, unsigned count) {
    struct cir_type types[7]={0};
    const struct cir_type *sorted[7];
    if (!count || count>7) { api->error=-2; return; }
    for (unsigned i=0;i<count;i++) {
        sorted[i]=&types[i];
        type_begin(&types[i].json,kind);
        emit_fnode(&types[i].json,78,descriptors[i]);
        type_end(&types[i]);
        if (types[i].json.error) { api->error=types[i].json.error; goto done; }
        memcpy(hashes[i],types[i].hash,sizeof types[i].hash);
    }
    emit_fnode(api,77,hashes[0],module);
    finish_interface(api,kind,sorted,count);
done:
    for (unsigned i=0;i<count;i++) discard_json(&types[i].json);
}

static void m4_encode_ops(struct json_buf *body,const struct m4 *m,int source,
                          char hashes[][65],const char *scalar) {
    const char *key=source ? "type" : "type_sha256";
    const char *num=source ? scalar : hashes[M4_NUM];
    const char *ref=source ? "ref" : hashes[M4_REF];
    const char *buffer=source ? "buf" : hashes[M4_BUF];
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        uint64_t plan=ailig_module_main(519,v->kind,!!m->array);
        if (plan==UINT64_MAX) { body->error=-2; break; }
        unsigned result=plan&255, port_id=(plan>>8)&255, type_id=(plan>>16)&255;
        unsigned second_port=(plan>>24)&255, second_type=(plan>>32)&255;
        unsigned flags=(plan>>40)&255;
        static const char *const ports[]={"value","reference","index","left","right"};
        const char *type_names[]={NULL,num,ref,NULL,NULL,buffer};
        if (source) emit_fnode(body,64,v->id,result==M4_NUM ? scalar : m4_types[result],v->opcode);
        else if (i) emit_fnode(body,29);
        emit_fnode(body,63,flags&2 ? M4_ALLOC : "",flags&4 ? "\"effects\":[]," : M4_EFFECT);
        if (!source) emit_fnode(body,62,v->id);
        if (flags&1) {
            emit_fnode(body,61);
            for (unsigned j=0;j<m->length;j++)
                emit_fnode(body,60,j ? "," : "",(unsigned long long)m->literal[j]);
            emit_fnode(body,59,key,source ? "array" : hashes[M4_ARRAY]);
        } else {
            emit_fnode(body,58,ports[port_id],v->x,key,type_names[type_id]);
            if (second_type)
                emit_fnode(body,57,ports[second_port],v->y,key,type_names[second_type]);
        }
        emit_fnode(body,56);
        if (!source) emit_fnode(body,55,v->opcode,hashes[result]);
        emit_fnode(body,54,flags&2 ? M4_STACK : "",source ? "\n" : "");
    }
}

static void m4_encode(struct json_buf *out, const struct m4 *m, int source) {
    char hashes[8][65]={{0}};
    struct json_buf api={0}, body={0};
    char array[128], buf[256], fn[512], primitive[64], reference[128];
    const char *scalar=m->width==8 ? "u64" : m->width==4 ? "u32" : "u8";
    int na=render_fnode(array,sizeof array,76,m->length);
    if (na<0 || (size_t)na>=sizeof array) { out->error=-2; return; }
    int nb=render_fnode(buf,sizeof buf,75,array);
    if (nb<0 || (size_t)nb>=sizeof buf) { out->error=-2; return; }
    int np=render_fnode(primitive,sizeof primitive,14,scalar);
    if (np<0 || (size_t)np>=sizeof primitive) { out->error=-2; return; }
    int nr=render_fnode(reference,sizeof reference,75,primitive);
    if (nr<0 || (size_t)nr>=sizeof reference) { out->error=-2; return; }
    const char *arg=m->parameter==M4_BUF ? buf : m->parameter==M4_REF ? M4_R : M4_U;
    int nf=m->width==8 ? render_fnode(fn,sizeof fn,74,arg,m->third ? "," M4_U : "") :
        render_fnode(fn,sizeof fn,79,reference,primitive,primitive);
    if (nf<0 || (size_t)nf>=sizeof fn) { out->error=-2; return; }
    if (source) {
        emit_fnode(&body,73,m->module);
        if (m->array) emit_fnode(&body,72,array);
        if (m->length) emit_fnode(&body,71,buf);
        if (m->width==8) emit_fnode(&body,70);
        else emit_fnode(&body,80,reference,scalar,primitive);
        if (m->unit && !m->array) emit_fnode(&body,69);
        if (m->width==8) {
            emit_fnode(&body,68,m4_types[m->parameter],m->third ? ",\"u64\"" : "");
            emit_fnode(&body,67,m->param[0],m4_types[m->parameter],m->param[1]);
        } else {
            emit_fnode(&body,81,scalar,scalar);
            emit_fnode(&body,82,m->param[0],m->param[1],scalar);
        }
        if (m->third) emit_fnode(&body,66,m->param[2]);
        emit_fnode(&body,65);
    } else {
        /* Duplicate descriptors are collapsed by freestanding_api. */
        const char *descriptors[]={fn,primitive,reference,m->unit ? M4_V : primitive,primitive,
                                   m->length ? buf : primitive,m->array ? array : primitive};
        freestanding_api(&api,DOC_MEMORY,m->module,hashes,descriptors,7);
        emit_fnode(&body,13);
    }
    m4_encode_ops(&body,m,source,hashes,scalar);
    const char *num=source ? scalar : hashes[M4_NUM];
    if (source) {
        if (m->width==8) emit_fnode(&body,53,m->result);
        else emit_fnode(&body,83,m->result,scalar);
        *out=body;
        return;
    }
    emit_fnode(&body,52);
    for (unsigned i=0;i<2+m->third;i++)
        emit_fnode(&body,51,i ? "," : "",
             m->param[i],i ? num : hashes[m->parameter]);
    emit_fnode(&body,50,m->result,num);
    finish_body(&body,DOC_MEMORY,NULL,&api);
    emit_fnode(out,8);
    append_json(out,&body);
    finish_document(out,DOC_MEMORY,NULL,&api);
    discard_json(&body);
    discard_json(&api);
}

/* Keep the checked addresses in their own slots. Values never become pointers. */
static void buffer_assembly(struct json_buf *out, const struct m4 *m) {
    emit_fnode(out,49,m->frame);
    if (m->parameter!=M4_NUM) {
        unsigned long long last=8ULL*(m->length ? m->length : 1)-1;
        if (m->width==8) emit_fnode(out,48,last);
        else emit_fnode(out,84,m->width-1,(unsigned long long)m->width-1);
    }
    if (m->width<8) emit_fnode(out,m->width==4 ? 89 : 90);
    emit_fnode(out,47);
    if (m->third) emit_fnode(out,46);
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        if (v->kind==M4_ADD) {
            /* Both operands were resolved as u64 by m4_check. Reuse the
               scalar AMD64 emitter's internal formats and stack slots. */
            emit_fnode(out,44,8*v->first);
            emit_amd64(out,5,"addq",8*v->second);
            emit_fnode(out,40,8*(i+2+m->third));
            continue;
        }
        /* Event 65 selects the instruction sequence, low byte first. */
        uint64_t program=ailig_declaration_body(65,v->kind,0,0,0);
        if (!program) { out->error=-1; return; }
        if (program==11) continue; /* Release affects validation only. */
        uint64_t plan=ailig_declaration_body(59,v->kind,v->first,i+m->third,v->second);
        unsigned pointer=plan & 65535, scalar=(plan>>16) & 65535, dst=plan>>32;
        if (!ailig_module_main(903,plan,m->base)) { out->error=-1; return; }
        for (;program;program>>=8) {
            switch (program&255) {
            case 1: emit_fnode(out,45,pointer); break;
            case 2: emit_fnode(out,44,scalar); break;
            case 3: emit_fnode(out,43,m->length); break;
            case 4: emit_fnode(out,42); break;
            case 5: emit_fnode(out,41); break;
            case 6: emit_fnode(out,40,dst); break;
            case 7: emit_fnode(out,m->width==8 ? 39 : m->width==4 ? 85 : 86); break;
            case 8: emit_fnode(out,m->width==8 ? 38 : m->width==4 ? 87 : 88); break;
            case 9:
                for (unsigned j=0;j<m->length;j++)
                    emit_fnode(out,37,
                         (unsigned long long)m->literal[j],m->base+8*j);
                break;
            case 10: emit_fnode(out,36,m->base); break;
            default: out->error=-1; return;
            }
        }
    }
    emit_fnode(out,35,8*m->ret,m->frame);
}

static void m4_assembly(struct json_buf *out, const struct m4 *m) {
    if (m->array || m->parameter!=M4_NUM) {
        buffer_assembly(out,m);
        return;
    }
    unsigned frame=m->frame;
    emit_fnode(out,34,frame);
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        uint64_t move=ailig_declaration_body(54,v->kind,v->first,i,v->second);
        if (!move) continue;
        unsigned src=(uint32_t)move, dest=move>>32;
        emit_fnode(out,33,src,dest);
    }
    emit_fnode(out,32,8*m->ret,frame);
}

/* Borrowed scalar DAGs. All reference values originate at entry; every
   edge copies distinct loans into fresh slots. At a join actual provenance
   is path-specific, so no two distinct loans can alias on any path. */
enum { PATH_MAX = 8, PATH_PORTS = 3 };
struct borrowed_edge {
    char target[64], args[PATH_PORTS][80];
    unsigned arity, target_index, slots[PATH_PORTS];
};
struct borrowed_block {
    struct m4 m;
    char name[64], condition[80];
    struct borrowed_edge edges[2]; /* 0 = true/jump, 1 = false */
    unsigned tags[PATH_PORTS], arity, count, predicate, base;
};
struct borrowed_path {
    char module[64];
    unsigned count, unit, boolean, frame;
    struct borrowed_block blocks[PATH_MAX];
};

static unsigned borrowed_tag(const char *name) {
    return !strcmp(name,"ref") ? M4_REF : !strcmp(name,"u64") ? M4_NUM :
        !strcmp(name,"bool") ? M4_BOOL : 0;
}
static unsigned borrowed_hash_tag(node root,const char *hash) {
    node desc=member(member(root,"interface"),"types");
    if (!array_node(desc)) return 0;
    for (node d=desc+1;d<cj_end(desc);d=cj_next(d,cj_end(desc))) {
        if (strcmp(str_field(d,"type_sha256"),hash)) continue;
        node t=member(d,"type");
        if (!strcmp(str_field(t,"name"),"u64")) return M4_NUM;
        if (!strcmp(str_field(t,"name"),"bool")) return M4_BOOL;
        if (!strcmp(str_field(t,"kind"),"reference")) return M4_REF;
    }
    return 0;
}

/* Extract only variable fields; canonical re-encoding checks punctuation,
   declared types and every unused/redundant field. */
static int borrowed_source_edge(struct borrowed_edge *e,const char *line) {
    const char *end=strchr(line,']');
    if (!end) return 0;
    const char *x=line;
    while ((x=strstr(x,"\"source\":\"")) && x<end) {
        if (e->arity==PATH_PORTS || scan_fields(x+10,"%79[^\"]",e->args[e->arity])!=1) return 0;
        e->arity++;
        x+=10;
    }
    const char *target=strchr(end,':');
    return target && scan_fields(target,":\"%63[^\"]",e->target)==1;
}

static int borrowed_cir_edge(struct borrowed_edge *e,node args,const char *target) {
    if (!array_node(args) || cj_count(args)>PATH_PORTS ||
        !m4_copy(e->target,64,target)) return 0;
    e->arity=cj_count(args);
    for (unsigned i=0;i<e->arity;i++)
        if (!m4_copy(e->args[i],80,str_field(m4_item(args,i),"source"))) return 0;
    return 1;
}

static int borrowed_extract(struct borrowed_path *p,char *data) {
    struct borrowed_block *b=NULL;
    for (char *line=data;line;) {
        char *next=strchr(line,'\n');
        if (next) *next++=0;
        if (!strncmp(line,"module ",7)) {
            if (!m4_copy(p->module,64,line+7)) return 0;
        } else if (!strncmp(line,"type unit = ",12)) p->unit=1;
        else if (!strncmp(line,"type bool = ",12)) p->boolean=1;
        else if (!strncmp(line,"block ",6)) {
            if (b || p->count==PATH_MAX) return 0;
            b=&p->blocks[p->count++];
            if (scan_fields(line,"block %63s",b->name)!=1) return 0;
            const char *x=line;
            while ((x=strstr(x,"{\"name\":\""))) {
                char type[8];
                if (b->arity==PATH_PORTS ||
                    scan_fields(x,"{\"name\":\"%63[^\"]\",\"type\":\"%7[^\"]",b->m.param[b->arity],type)!=2) return 0;
                b->tags[b->arity++]=borrowed_tag(type);
                x+=9;
            }
            b->m.third=b->arity==3;
        } else if (b && !strncmp(line,"let ",4)) {
            if (b->m.count==M4_MAX) return 0;
            struct m4_op *v=&b->m.ops[b->m.count++];
            if (scan_fields(line,"let %63[^:]:%*s = %23s",v->id,v->opcode)!=2) return 0;
            const char *x=strstr(line,"\"source\":\"");
            if (!x || scan_fields(x+10,"%79[^\"]",v->x)!=1) return 0;
            const char *y=strstr(x+10,"\"source\":\"");
            if (y && scan_fields(y+10,"%79[^\"]",v->y)!=1) return 0;
        } else if (b && !strncmp(line,"jump ",5)) {
            b->count=1;
            if (!borrowed_source_edge(&b->edges[0],line+5)) return 0;
        } else if (b && !strncmp(line,"branch ",7)) {
            b->count=2;
            const char *f=strstr(line,"\"false_arguments\":[");
            const char *t=strstr(line,"\"true_arguments\":[");
            if (!f || !t || scan_fields(line,"branch {\"condition\":{\"source\":\"%79[^\"]",b->condition)!=1 ||
                !borrowed_source_edge(&b->edges[1],f) || !borrowed_source_edge(&b->edges[0],t)) return 0;
        } else if (b && !strncmp(line,"return ",7)) {
            if (scan_fields(line,"return {\"value\":{\"source\":\"%79[^\"]",b->m.result)!=1) return 0;
        } else if (b && !strcmp(line,"endblock")) b=NULL;
        line=next;
    }
    return !b && p->count;
}

static int borrowed_decode(struct borrowed_path *p,node root) {
    node blocks=member(m4_item(member(root,"bodies"),0),"blocks");
    if (!array_node(blocks) || !cj_count(blocks) || cj_count(blocks)>PATH_MAX ||
        !m4_copy(p->module,64,str_field(member(root,"interface"),"module"))) return 0;
    node desc=member(member(root,"interface"),"types");
    if (!array_node(desc)) return 0;
    for (node d=desc+1;d<cj_end(desc);d=cj_next(d,cj_end(desc))) {
        const char *type=str_field(member(d,"type"),"name");
        if (!strcmp(type,"unit")) p->unit=1;
        if (!strcmp(type,"bool")) p->boolean=1;
    }
    for (node n=blocks+1;n<cj_end(blocks);n=cj_next(n,cj_end(blocks))) {
        struct borrowed_block *b=&p->blocks[p->count++];
        node params=member(n,"parameters"), ops=member(n,"operations"), term=member(n,"terminator");
        if (!m4_copy(b->name,64,str_field(n,"name")) || !array_node(params) ||
            cj_count(params)<2 || cj_count(params)>PATH_PORTS || !array_node(ops) || cj_count(ops)>M4_MAX) return 0;
        b->arity=cj_count(params); b->m.third=b->arity==3;
        for (unsigned i=0;i<b->arity;i++) {
            node param=m4_item(params,i);
            if (!m4_copy(b->m.param[i],64,str_field(param,"name"))) return 0;
            b->tags[i]=borrowed_hash_tag(root,str_field(param,"type_sha256"));
        }
        for (node op=ops+1;op<cj_end(ops);op=cj_next(op,cj_end(ops))) {
            struct m4_op *v=&b->m.ops[b->m.count++];
            node args=member(op,"inputs");
            if (!array_node(args) || !m4_copy(v->id,64,str_field(op,"id")) ||
                !m4_copy(v->opcode,24,str_field(op,"op")) ||
                !m4_copy(v->x,80,str_field(m4_item(args,0),"source"))) return 0;
            if (cj_count(args)==2 && !m4_copy(v->y,80,str_field(m4_item(args,1),"source"))) return 0;
        }
        const char *kind=str_field(term,"kind");
        if (!strcmp(kind,"jump")) {
            b->count=1;
            if (!borrowed_cir_edge(&b->edges[0],member(term,"arguments"),str_field(term,"target"))) return 0;
        } else if (!strcmp(kind,"branch")) {
            b->count=2;
            if (!m4_copy(b->condition,80,str_field(member(term,"condition"),"source")) ||
                !borrowed_cir_edge(&b->edges[0],member(term,"true_arguments"),str_field(term,"true_target")) ||
                !borrowed_cir_edge(&b->edges[1],member(term,"false_arguments"),str_field(term,"false_target"))) return 0;
        } else if (!m4_copy(b->m.result,80,str_field(member(term,"value"),"source"))) return 0;
    }
    return 1;
}

static int borrowed_check(struct borrowed_path *p) {
    if (!p->count || !identifier(p->module) || strcmp(p->blocks[0].name,"entry") ||
        p->blocks[0].arity!=2 || p->blocks[0].tags[0]!=M4_REF ||
        (p->blocks[0].tags[1]!=M4_REF && p->blocks[0].tags[1]!=M4_NUM)) return 0;
    unsigned slots=0;
    unsigned reach[PATH_MAX]={0};
    for (unsigned j=0;j<p->count;j++) {
        struct borrowed_block *b=&p->blocks[j];
        struct m4 *m=&b->m;
        unsigned arity=b->arity;
        if (arity<2 || arity>PATH_PORTS || m->count>M4_MAX-m->third ||
            !m4_valid_name(b->name) || (j && !cj_before(p->blocks[j-1].name,b->name))) return 0;
        uint64_t types[M4_MAX+2]={0};
        for (unsigned i=0;i<arity;i++) {
            if (!m4_valid_name(m->param[i]) || (i && !cj_before(m->param[i-1],m->param[i])) ||
                !b->tags[i] || (b->tags[i]==M4_BOOL && !p->boolean) ||
                !slot_store(types,i,b->tags[i])) return 0;
        }
        b->base=slots; slots+=m->count+arity;
        if (slots>510) return 0;
        for (unsigned i=0;i<m->count;i++) {
            struct m4_op *v=&m->ops[i];
            if (!m4_valid_name(v->id) || !strcmp(v->id,"param") ||
                m4_search(m,v->id,strlen(v->id),arity,arity+i)!=M4_MAX+2) return 0;
            v->first=m4_find(m,v->x,i);
            v->second=m4_find(m,v->y,i);
            if (v->first>=i+arity || (*v->y && v->second>=i+arity)) return 0;
            unsigned left=ailig_slot_read(types,v->first), right=*v->y ? ailig_slot_read(types,v->second) : 0;
            size_t n=strlen(v->opcode);
            v->kind=n==16 ? (unsigned)ailig_module_main(911,cir_word(v->opcode,8),cir_word(v->opcode+8,8)) :
                n==8 || n==9 ? (unsigned)ailig_declaration_body(53,cir_word(v->opcode,8),(unsigned char)v->opcode[8],0,0) :
                n==6 ? (unsigned)ailig_module_main(919,cir_word(v->opcode,6),n) : 0;
            unsigned result;
            if (v->kind>=M4_ADD && v->kind<=M4_GE) {
                if (left!=M4_NUM || right!=M4_NUM || (v->kind!=M4_ADD && !p->boolean)) return 0;
                result=v->kind==M4_ADD ? M4_NUM : M4_BOOL;
            } else {
                if (v->kind!=2 && v->kind!=3) return 0;
                result=(unsigned)ailig_declaration_body(35,v->kind,left,right,1);
                if (result!=M4_NUM && (result!=M4_UNIT || !p->unit)) return 0;
            }
            if (!slot_store(types,i+arity,result)) return 0;
        }
        if (b->count) {
            if (*m->result) return 0;
            if (b->count==2) {
                b->predicate=m4_find(m,b->condition,m->count);
                if (b->predicate>=m->count+arity || ailig_slot_read(types,b->predicate)!=M4_BOOL ||
                    !strcmp(b->edges[0].target,b->edges[1].target)) return 0;
            }
            for (unsigned k=0;k<b->count;k++) {
                struct borrowed_edge *e=&b->edges[k];
                unsigned target=0;
                for (;target<p->count;target++) if (!strcmp(e->target,p->blocks[target].name)) break;
                if (target==p->count) return 0;
                struct borrowed_block *next=&p->blocks[target];
                if (next->arity<2 || next->arity>PATH_PORTS || e->arity!=next->arity) return 0;
                e->target_index=target;
                reach[j]|=1u<<target;
                for (unsigned i=0;i<e->arity;i++) {
                    e->slots[i]=m4_find(m,e->args[i],m->count);
                    if (e->slots[i]>=m->count+arity || ailig_slot_read(types,e->slots[i])!=next->tags[i]) return 0;
                    if (next->tags[i]==M4_REF)
                        for (unsigned q=0;q<i;q++) if (e->slots[q]==e->slots[i]) return 0;
                }
            }
        } else {
            m->ret=m4_find(m,m->result,m->count);
            if (m->ret>=m->count+arity || ailig_slot_read(types,m->ret)!=M4_NUM) return 0;
        }
    }
    /* Bounded transitive closure. Edges may go backwards in lexical order,
       but cycles and unreachable blocks are invalid in memory CIR 0.4. */
    for (unsigned k=0;k<p->count;k++)
        for (unsigned j=0;j<p->count;j++)
            if (reach[j]&(1u<<k)) reach[j]|=reach[k];
    for (unsigned j=0;j<p->count;j++)
        if (reach[j]&(1u<<j)) return 0;
    if ((reach[0]|1u)!=(1u<<p->count)-1) return 0;
    p->frame=(8*slots+7)/16*16+8;
    return p->frame<=4096;
}

static void borrowed_encode_args(struct json_buf *body,const struct borrowed_path *p,
                                 const struct borrowed_edge *e,int source,char hashes[][65]) {
    for (unsigned i=0;i<e->arity;i++) {
        unsigned t=p->blocks[e->target_index].tags[i];
        if (i) emit_fnode(body,29);
        emit_fnode(body,98,e->args[i],source ? "type" : "type_sha256",source ? m4_types[t] : hashes[t]);
    }
}

static void borrowed_encode(struct json_buf *out, const struct borrowed_path *p,int source) {
    char hashes[8][65]={{0}}, fn[512];
    struct json_buf api={0}, body={0};
    const unsigned second=p->blocks[0].tags[1];
    const char *arg=second==M4_REF ? M4_R : M4_U;
    int n=render_fnode(fn,sizeof fn,79,M4_R,arg,M4_U);
    if (n<0 || (size_t)n>=sizeof fn) {out->error=-2;return;}
    if (source) {
        emit_fnode(&body,73,p->module);
        if (p->boolean) emit_fnode(&body,109);
        emit_fnode(&body,70);
        if (p->unit) emit_fnode(&body,69);
        emit_fnode(&body,107,"ref",m4_types[second]);
    } else {
        const char *descriptors[]={fn,M4_U,M4_R,p->unit ? M4_V : M4_U,p->boolean ? M4_B : M4_U};
        freestanding_api(&api,DOC_MEMORY,p->module,hashes,descriptors,5);
        memcpy(hashes[M4_BOOL],hashes[4],65);
    }
    for (unsigned j=0;j<p->count;j++) {
        const struct borrowed_block *b=&p->blocks[j];
        const struct m4 *m=&b->m;
        if (source) {
            emit_fnode(&body,91,b->name);
            for (unsigned i=0;i<b->arity;i++) {
                if (i) emit_fnode(&body,29);
                emit_fnode(&body,92,m->param[i],m4_types[b->tags[i]]);
            }
            emit_fnode(&body,65);
        } else if (!j) emit_fnode(&body,13);
        else {emit_fnode(&body,29);emit_fnode(&body,93,b->name);}
        m4_encode_ops(&body,m,source,hashes,"u64");
        if (!source) {
            emit_fnode(&body,52);
            for (unsigned i=0;i<b->arity;i++)
                emit_fnode(&body,51,i ? "," : "",m->param[i],hashes[b->tags[i]]);
        }
        if (b->count==2) {
            emit_fnode(&body,source ? 110 : 121);
            emit_fnode(&body,98,b->condition,source ? "type" : "type_sha256",source ? "bool" : hashes[M4_BOOL]);
            emit_fnode(&body,112);
            borrowed_encode_args(&body,p,&b->edges[1],source,hashes);
            emit_fnode(&body,source ? 113 : 114,b->edges[1].target);
            borrowed_encode_args(&body,p,&b->edges[0],source,hashes);
            emit_fnode(&body,source ? 115 : 116,b->edges[0].target);
        } else if (b->count==1) {
            emit_fnode(&body,source ? 94 : 96);
            borrowed_encode_args(&body,p,&b->edges[0],source,hashes);
            emit_fnode(&body,source ? 95 : 97,b->edges[0].target);
        } else if (source) emit_fnode(&body,106,m->result);
        else emit_fnode(&body,118,m->result,hashes[M4_NUM]);
    }
    if (source) {
        emit_fnode(&body,108);
        *out=body;
        return;
    }
    emit_fnode(&body,122);
    finish_body(&body,DOC_MEMORY,NULL,&api);
    emit_fnode(out,8);
    append_json(out,&body);
    finish_document(out,DOC_MEMORY,NULL,&api);
    discard_json(&body);
    discard_json(&api);
}

static void borrowed_emit_edge(struct json_buf *out,const struct borrowed_path *p,
                                const struct borrowed_block *b,const struct borrowed_edge *e) {
    for (unsigned i=0;i<e->arity;i++)
        emit_fnode(out,104,8*(b->base+e->slots[i]),8*(p->blocks[e->target_index].base+i));
    emit_fnode(out,103,e->target_index);
}

static void borrowed_assembly(struct json_buf *out,const struct borrowed_path *p) {
    emit_fnode(out,49,p->frame);
    const char *regs[]={"rdi","rsi"};
    for (unsigned i=0;i<2;i++) if (p->blocks[0].tags[i]==M4_REF)
        emit_fnode(out,99,regs[i],regs[i],regs[i],regs[i]);
    if (p->blocks[0].tags[1]==M4_REF) emit_fnode(out,100);
    emit_fnode(out,47);
    for (unsigned j=0;j<p->count;j++) {
        const struct borrowed_block *b=&p->blocks[j];
        const struct m4 *m=&b->m;
        emit_fnode(out,102,j);
        for (unsigned i=0;i<m->count;i++) {
            const struct m4_op *v=&m->ops[i];
            unsigned first=8*(b->base+v->first), second=8*(b->base+v->second), dst=8*(b->base+i+b->arity);
            if (v->kind>=M4_ADD && v->kind<=M4_GE) {
                emit_fnode(out,44,first);
                if (v->kind==M4_ADD) emit_amd64(out,5,"addq",second);
                else {
                    static const char *const cc[]={"sete","setb","setbe","seta","setae"};
                    emit_amd64(out,5,"cmpq",second);
                    emit_amd64(out,18,cc[v->kind-M4_EQ]);
                    emit_amd64(out,19,"movzbl");
                }
                emit_fnode(out,40,dst);
            } else {
                emit_fnode(out,45,first);
                if (v->kind==2) {emit_fnode(out,44,second);emit_fnode(out,39);}
                else {emit_fnode(out,38);emit_fnode(out,40,dst);}
            }
        }
        if (b->count==2) {
            emit_amd64(out,28,8*(b->base+b->predicate),"ailig_entry",j);
            borrowed_emit_edge(out,p,b,&b->edges[0]);
            emit_amd64(out,29,"ailig_entry",j);
            borrowed_emit_edge(out,p,b,&b->edges[1]);
        } else if (b->count==1) borrowed_emit_edge(out,p,b,&b->edges[0]);
        else emit_fnode(out,119,8*(b->base+m->ret),p->frame);
    }
    emit_fnode(out,120);
}

static int borrowed_route(const char *data,size_t length,node root) {
    if (root) {
        node blocks=member(m4_item(member(root,"bodies"),0),"blocks");
        if (array_node(blocks) && cj_count(blocks)>1) return 1;
        node param=m4_item(member(m4_item(blocks,0),"parameters"),1);
        return borrowed_hash_tag(root,str_field(param,"type_sha256"))==M4_REF;
    }
    unsigned blocks=0;
    for (size_t i=0;i<length;i++) {
        if (data[i]=='\n' && length-i>=7 && !memcmp(data+i,"\nblock ",7) && ++blocks>1) return 1;
        if (length-i>=13 && !memcmp(data+i,"[\"ref\",\"ref\"]",13)) return 1;
    }
    return 0;
}

#include "records.inc"

static int freestanding_process(int record, const char *data, size_t length, node root, struct layout_output *output) {
    struct m4 *m=table_new(1,sizeof(*m));
    int path=!record && borrowed_route(data,length,root);
    struct borrowed_path *borrowed=path ? table_new(1,sizeof(*borrowed)) : NULL;
    struct projection projection={0};
    uint64_t types[M4_MAX+2]={0};
    struct json_buf canonical={0}, result=output_buffer(output);
    char *copy=NULL;
    size_t copy_size=0;
    int rc=-1;
    if (!m || (path && !borrowed)) {temp_release(m,sizeof(*m));temp_release(borrowed,sizeof(*borrowed));return -2;}
    uint64_t program=ailig_module_main(863,(unsigned)!!record |
                                       (2u*(root!=NULL)) | (4u*(output!=NULL)),0);
    if (program==UINT64_MAX) goto done;
    for (;program;program>>=8) {
        switch (program&255) {
        case 1: if (!(path ? borrowed_decode(borrowed,root) : m4_decode(m,root))) goto done; break;
        case 3: if (!r_decode(&projection,root)) goto done; break;
        case 2: case 4: {
            if (length>MAX_ITEMS || memchr(data,0,length)) goto done;
            copy_size=length+2;
            copy=ailig_temp_resize(NULL,0,copy_size);
            if (!copy) { rc=-2; goto done; }
            size_t n=0;
            for (size_t i=0;i<length;i++) {
                if (data[i]=='\r' && i+1<length && data[i+1]=='\n') continue;
                copy[n++]=data[i];
            }
            if (!n || copy[n-1]!='\n') copy[n++]='\n';
            copy[n]=0;
            if (!((program&255)==4 ? r_extract(&projection,copy) : path ? borrowed_extract(borrowed,copy) : m4_extract(m,copy))) goto done;
            for (size_t i=0;i<n;i++) if (!copy[i]) copy[i]='\n';
            data=copy;
            length=n;
            break;
        }
        case 5: if (!(path ? borrowed_check(borrowed) : m4_check(m,types))) goto done; break;
        case 6:
            if (!identifier(projection.module) || !m4_valid_name(projection.param) ||
                !m4_valid_name(projection.result) || !r_layout_check(&projection.in,&projection,0) ||
                !r_layout_check(&projection.out,&projection,1)) goto done;
            break;
        case 7: if (path) borrowed_encode(&canonical,borrowed,1); else m4_encode(&canonical,m,1); break;
        case 8: if (path) borrowed_encode(&canonical,borrowed,0); else m4_encode(&canonical,m,0); break;
        case 9: r_source(&canonical,&projection); break;
        case 10: r_cir(&canonical,&projection); break;
        case 11:
            if (canonical.error) { rc=-2; goto done; }
            if (canonical.len!=length || memcmp(canonical.data,data,length)) goto done;
            rc=0;
            break;
        case 12: if (path) borrowed_encode(&result,borrowed,0); else m4_encode(&result,m,0); break;
        case 13: if (path) borrowed_assembly(&result,borrowed); else m4_assembly(&result,m); break;
        case 14: r_cir(&result,&projection); break;
        case 15: r_assembly(&result,&projection); break;
        default: rc=-1; goto done;
        }
    }
    if (output && rc==0) {
        if (result.error) rc=-2;
        output_finish(output,&result,rc);
    }
done:
    discard_json(&canonical);
    temp_release(copy,copy_size);
    temp_release(m,sizeof(*m));
    temp_release(borrowed,sizeof(*borrowed));
    return rc;
}

int layout_freestanding_source(const char *data, size_t length, struct layout_output *cir) {
    if (!data || !length || !output_ready(cir)) return -1;
    return freestanding_process(length>=9 && !memcmp(data,"ailig 0.4",9),data,length,NULL,cir);
}
