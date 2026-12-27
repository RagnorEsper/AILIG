/* Straight-line freestanding memory 0.4. All identifiers and source
   references are checked before printing. Only constant ABI symbols are
   emitted. Rebuilding both documents also checks every redundant field. */
enum { M4_MAX = 256, M4_NUM = 1, M4_REF, M4_UNIT, M4_RELEASED, M4_BUF, M4_ARRAY };
enum { M4_INDEX = 5, M4_ADD = 6 };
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

static void m4_encode(struct json_buf *out, const struct m4 *m, int source) {
    char hashes[7][65]={{0}};
    struct json_buf api={0}, body={0};
    const char *key=source ? "type" : "type_sha256";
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
    const char *num=source ? scalar : hashes[M4_NUM];
    const char *ref=source ? "ref" : hashes[M4_REF];
    const char *buffer=source ? "buf" : hashes[M4_BUF];
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        uint64_t plan=ailig_module_main(519,v->kind,!!m->array);
        if (plan==UINT64_MAX) { body.error=-2; break; }
        unsigned result=plan&255, port_id=(plan>>8)&255, type_id=(plan>>16)&255;
        unsigned second_port=(plan>>24)&255, second_type=(plan>>32)&255;
        unsigned flags=(plan>>40)&255;
        static const char *const ports[]={"value","reference","index","left","right"};
        const char *type_names[]={NULL,num,ref,NULL,NULL,buffer};
        if (source) emit_fnode(&body,64,v->id,result==M4_NUM ? scalar : m4_types[result],v->opcode);
        else if (i) emit_fnode(&body,29);
        emit_fnode(&body,63,flags&2 ? M4_ALLOC : "",flags&4 ? "\"effects\":[]," : M4_EFFECT);
        if (!source) emit_fnode(&body,62,v->id);
        if (flags&1) {
            emit_fnode(&body,61);
            for (unsigned j=0;j<m->length;j++)
                emit_fnode(&body,60,j ? "," : "",(unsigned long long)m->literal[j]);
            emit_fnode(&body,59,key,source ? "array" : hashes[M4_ARRAY]);
        } else {
            emit_fnode(&body,58,ports[port_id],v->x,key,type_names[type_id]);
            if (second_type)
                emit_fnode(&body,57,ports[second_port],v->y,key,type_names[second_type]);
        }
        emit_fnode(&body,56);
        if (!source) emit_fnode(&body,55,v->opcode,hashes[result]);
        emit_fnode(&body,54,flags&2 ? M4_STACK : "",source ? "\n" : "");
    }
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

#include "records.inc"

static int freestanding_process(int record, const char *data, size_t length, node root, struct layout_output *output) {
    struct m4 *m=table_new(1,sizeof(*m));
    struct projection projection={0};
    uint64_t types[M4_MAX+2]={0};
    struct json_buf canonical={0}, result=output_buffer(output);
    char *copy=NULL;
    size_t copy_size=0;
    int rc=-1;
    if (!m) return -2;
    uint64_t program=ailig_module_main(863,(unsigned)!!record |
                                       (2u*(root!=NULL)) | (4u*(output!=NULL)),0);
    if (program==UINT64_MAX) goto done;
    for (;program;program>>=8) {
        switch (program&255) {
        case 1: if (!m4_decode(m,root)) goto done; break;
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
            if (!((program&255)==4 ? r_extract(&projection,copy) : m4_extract(m,copy))) goto done;
            for (size_t i=0;i<n;i++) if (!copy[i]) copy[i]='\n';
            data=copy;
            length=n;
            break;
        }
        case 5: if (!m4_check(m,types)) goto done; break;
        case 6:
            if (!identifier(projection.module) || !m4_valid_name(projection.param) ||
                !m4_valid_name(projection.result) || !r_layout_check(&projection.in,&projection,0) ||
                !r_layout_check(&projection.out,&projection,1)) goto done;
            break;
        case 7: m4_encode(&canonical,m,1); break;
        case 8: m4_encode(&canonical,m,0); break;
        case 9: r_source(&canonical,&projection); break;
        case 10: r_cir(&canonical,&projection); break;
        case 11:
            if (canonical.error) { rc=-2; goto done; }
            if (canonical.len!=length || memcmp(canonical.data,data,length)) goto done;
            rc=0;
            break;
        case 12: m4_encode(&result,m,0); break;
        case 13: m4_assembly(&result,m); break;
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
    return rc;
}

int layout_freestanding_source(const char *data, size_t length, struct layout_output *cir) {
    if (!data || !length || !output_ready(cir)) return -1;
    return freestanding_process(length>=9 && !memcmp(data,"ailig 0.4",9),data,length,NULL,cir);
}
