/* Straight-line freestanding memory 0.4. All identifiers and source
   references are checked before printing. Only constant ABI symbols are
   emitted. Rebuilding both documents also checks every redundant field. */
enum { M4_MAX = 256, M4_NUM = 1, M4_REF, M4_UNIT, M4_RELEASED };
struct m4_op {
    char id[64], opcode[24], x[80], y[80];
    unsigned kind, first, second;
};
struct m4 {
    char module[64], param[2][64], result[80];
    struct m4_op ops[M4_MAX];
    unsigned count, ret;
};
static const char *const m4_types[] = {"", "u64", "ref", "unit"};
#define M4_U "{\"kind\":\"primitive\",\"name\":\"u64\"}"
#define M4_R "{\"access\":\"unique\",\"kind\":\"reference\",\"region\":\"local\",\"target\":" M4_U "}"
#define M4_V "{\"kind\":\"primitive\",\"name\":\"unit\"}"
#define M4_F "{\"abi\":\"ailig\",\"effects\":[\"memory\"],\"kind\":\"function\",\"parameters\":[" M4_U "," M4_U "],\"result\":" M4_U "}"
#define M4_HEAD "ailig memory 0.4\nmodule %s\nprofile freestanding\ntype ref = " M4_R \
    "\ntype u64 = " M4_U "\ntype unit = " M4_V "\nfn main = {\"effects\":[\"memory\"]," \
    "\"entry\":\"entry\",\"export\":true,\"parameters\":[\"u64\",\"u64\"],\"result\":\"u64\"}\n"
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

/* Extract just the variable fields. Canonical re-encoding is mandatory
   before any result is returned to the caller. */
static int m4_decode(struct m4 *m, node root) {
    node body = m4_item(member(root,"bodies"),0);
    node block = m4_item(member(body,"blocks"),0);
    node ops = member(block,"operations");
    if (!array_node(ops) || ops->count > M4_MAX ||
        !m4_copy(m->module,64,str_field(member(root,"interface"),"module")) ||
        !m4_copy(m->result,80,str_field(member(member(block,"terminator"),"value"),"source"))) return 0;
    for (unsigned i=0;i<2;i++)
        if (!m4_copy(m->param[i],64,str_field(m4_item(member(block,"parameters"),i),"name"))) return 0;
    for (node op=ops+1;op<ops+ops->span;op+=op->span) {
        struct m4_op *v=&m->ops[m->count++];
        node args=member(op,"inputs");
        if (!m4_copy(v->opcode,24,str_field(op,"op")) || !m4_copy(v->id,64,str_field(op,"id")) ||
            !m4_copy(v->x,80,str_field(m4_item(args,0),"source"))) return 0;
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
        if (row==7 && sscanf(line,"block entry = [{\"name\":\"%63[^\"]\",\"type\":\"u64\"},{\"name\":\"%63[^\"]",
                             m->param[0],m->param[1])!=2) return 0;
        if (row>=8) {
            if (!strncmp(line,"return ",7))
                return sscanf(line,"return {\"value\":{\"source\":\"%79[^\"]",m->result)==1;
            if (m->count==M4_MAX) return 0;
            struct m4_op *v=&m->ops[m->count++];
            if (sscanf(line,"let %63[^:]:%*s = %23s",v->id,v->opcode)!=2) return 0;
            const char *x=strstr(line,"\"source\":\"");
            if (!x || sscanf(x+10,"%79[^\"]",v->x)!=1) return 0;
            const char *y=strstr(x+10,"\"source\":\"");
            if (y && sscanf(y+10,"%79[^\"]",v->y)!=1) return 0;
        }
        line=next;
    }
    return 0;
}

static unsigned m4_find(const struct m4 *m, const char *name, unsigned count) {
    if (!strncmp(name,"param:",6)) {
        for (unsigned i=0;i<2;i++) if (!strcmp(name+6,m->param[i])) return i;
    } else {
        const char *suffix=strchr(name,':');
        if (suffix && !strcmp(suffix,":value")) {
            size_t n=suffix-name;
            for (unsigned i=0;i<count;i++)
                if (strlen(m->ops[i].id)==n && !memcmp(name,m->ops[i].id,n)) return i+2;
        }
    }
    return M4_MAX+2;
}

static int m4_valid_name(const char *s) {
    return identifier(s) && !strpbrk(s,".-");
}

static int m4_check(struct m4 *m, unsigned *types) {
    if (!identifier(m->module) || !m4_valid_name(m->param[0]) || !m4_valid_name(m->param[1]) ||
        !cj_before(m->param[0],m->param[1]) || !m->count) return 0;
    types[0]=types[1]=M4_NUM;
    unsigned live=0;
    for (unsigned i=0;i<m->count;i++) {
        struct m4_op *v=&m->ops[i];
        if (!m4_valid_name(v->id) || !strcmp(v->id,"param")) return 0;
        for (unsigned j=0;j<i;j++) if (!strcmp(v->id,m->ops[j].id)) return 0;
        size_t n=strlen(v->opcode);
        if (n<8 || n>9) return 0;
        v->kind=(unsigned)ailig_declaration_body(53,cir_word(v->opcode,8),
            (unsigned char)v->opcode[8],0,0);
        v->first=m4_find(m,v->x,i);
        v->second=m4_find(m,v->y,i);
        if (!v->kind || v->first>=i+2 || (*v->y && v->second>=i+2)) return 0;
        unsigned second=*v->y ? types[v->second] : 0;
        uint64_t result=ailig_declaration_body(35,v->kind,types[v->first],second,live);
        if (result<1 || result>3) return 0;
        types[i+2]=(unsigned)result;
        if (result==M4_REF) live++;
        if (v->kind==4) { types[v->first]=M4_RELEASED; live--; }
    }
    m->ret=m4_find(m,m->result,m->count);
    return m->ret<m->count+2 && ailig_declaration_body(35,5,types[m->ret],0,live)==1;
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
    char hashes[4][65]={{0}}, hex[65];
    struct json_buf api={0}, body={0};
    const char *key=source ? "type" : "type_sha256";
    if (source) emit(&body,M4_HEAD,m->module);
    else {
        const char *descriptors[]={M4_F,M4_U,M4_R,M4_V};
        freestanding_api(&api,m->module,hashes,descriptors,4);
        emit(&body,"{\"blocks\":[{\"name\":\"entry\",\"operations\":[");
    }
    const char *num=source ? "u64" : hashes[M4_NUM];
    const char *ref=source ? "ref" : hashes[M4_REF];
    if (source) emit(&body,"block entry = [{\"name\":\"%s\",\"type\":\"u64\"},"
                     "{\"name\":\"%s\",\"type\":\"u64\"}]\n",m->param[0],m->param[1]);
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        unsigned op=v->kind, result=op==1 ? M4_REF : op==3 ? M4_NUM : M4_UNIT;
        if (source) emit(&body,"let %s:%s = %s ",v->id,m4_types[result],v->opcode);
        else if (i) emit(&body,",");
        emit(&body,"{%s" M4_EFFECT,op==1 ? M4_ALLOC : "");
        if (!source) emit(&body,"\"id\":\"%s\",",v->id);
        emit(&body,"\"inputs\":[{\"name\":\"%s\",\"source\":\"%s\",\"%s\":\"%s\"}",
             op==2 || op==3 ? "reference" : "value",v->x,key,op==1 ? num : ref);
        if (op==2) emit(&body,",{\"name\":\"value\",\"source\":\"%s\",\"%s\":\"%s\"}",v->y,key,num);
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
    emit(&body,"],\"parameters\":[{\"name\":\"%s\",\"type_sha256\":\"%s\"},"
         "{\"name\":\"%s\",\"type_sha256\":\"%s\"}],\"terminator\":{\"kind\":\"return\","
         "\"value\":{\"source\":\"%s\",\"type_sha256\":\"%s\"}}}]",m->param[0],num,m->param[1],num,m->result,num);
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

static void m4_assembly(struct json_buf *out, const struct m4 *m) {
    unsigned frame=(unsigned)ailig_module_main(87,0,(m->count+2)*8);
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

static int freestanding_process(int record, const char *data, size_t length, node root, char **output) {
    struct m4 *m=calloc(1,sizeof(*m));
    struct projection projection={0};
    unsigned types[M4_MAX+2]={0};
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
        else *output=result.data;
    }
done:
    free(canonical.data);
    free(copy);
    free(m);
    return rc;
}

int layout_freestanding_source(const char *data, size_t length, char **cir) {
    return freestanding_process(length>=9 && !memcmp(data,"ailig 0.4",9),data,length,NULL,cir);
}
