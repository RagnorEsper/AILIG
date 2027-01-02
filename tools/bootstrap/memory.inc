/* Straight-line freestanding memory 0.4. All identifiers and source
   references are checked before printing. Only constant ABI symbols are
   emitted. Rebuilding both documents also checks every redundant field. */
enum { M4_MAX = 256, M4_NUM = 1, M4_REF, M4_UNIT, M4_RELEASED, M4_BUF, M4_ARRAY, M4_BOOL, M4_BYTE };
enum { M4_INDEX = 5, M4_ADD = 6, M4_EQ = 7, M4_GE = 11, M4_CALL = 12, M4_CONST = 13, M4_WIDEN = 14, M4_OR = 15, M4_MUL = 16, M4_LENGTH = 17, M4_NARROW = 18, M4_SUB=24, M4_BINARY_MUL=25, M4_AND=26, M4_BINARY_OR=27, M4_XOR=28 };
#define MEMORY_BINARY_BANK "u64.sub.wrapping\0u64.mul.wrapping\0u64.and\0u64.or\0u64.xor"
static const char *const memory_binary_mnemonics[]={"subq","imulq","andq","orq","xorq"};
#ifndef AILIG_NATIVE_TEMP
static unsigned memory_binary_kind(const char *op) {
    static const char *const names[]={"u64.sub.wrapping","u64.mul.wrapping","u64.and","u64.or","u64.xor"};
    for (unsigned i=0;i<5;i++) if (!strcmp(op,names[i])) return M4_SUB+i;
    return 0;
}
static int memory_binary(unsigned kind) {return kind>=M4_SUB && kind<=M4_XOR;}
#endif
struct m4_op {
    char id[64], opcode[24], x[80], y[80], z[80], callee[64];
    unsigned kind, first, second, third, callee_index, arg2tag, result_tag, argc, allocation, heap;
    uint64_t value;
};
struct m4 {
    char module[64], param[3][64], result[80];
    struct m4_op ops[M4_MAX];
    unsigned count, ret;
    unsigned third, parameter, length, frame, base, unit, array, width, bytes, span;
    uint64_t literal[512];
};
static const char *const m4_types[] = {"", "u64", "ref", "unit", "", "buf", "array", "bool", "u8"};
#define M4_U "{\"kind\":\"primitive\",\"name\":\"u64\"}"
#define M4_R "{\"access\":\"unique\",\"kind\":\"reference\",\"region\":\"local\",\"target\":" M4_U "}"
#define M4_V "{\"kind\":\"primitive\",\"name\":\"unit\"}"
#define M4_B "{\"kind\":\"primitive\",\"name\":\"bool\"}"
#define M4_EFFECT "\"effects\":[\"memory\"],"
#define M4_HEAP_ALLOC "\"capability\":\"heap\","
#define M4_HEAP ",\"region\":\"local\",\"representation\":\"native\",\"storage\":\"heap\""
#define M4_ALLOC "\"capability\":null,"
#define M4_STACK ",\"region\":\"local\",\"representation\":\"native\",\"storage\":\"stack\""

static int m4_copy(char *out, size_t cap, const char *s) {
    size_t n = strlen(s);
    if (!n || n >= cap) return 0;
#ifdef AILIG_NATIVE_TEMP
    return source_copy_field(s,n,0,n,out);
#else
    memcpy(out,s,n+1);
    return 1;
#endif
}

static node m4_item(node array, unsigned i) {
    if (!array_node(array) || i >= cj_count(array)) return NULL;
#ifdef AILIG_NATIVE_TEMP
    if (!array->ordinal || !cj_span(array)) return NULL;
    const size_t span=cj_span(array);
    const struct ailig_word_region_v1 grants[]={{array,3*span,8,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={i},.regions=grants,.region_count=2,
        .fuel=64+32*((uint64_t)i+1),.program_action=141,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,2,ailig_temp_resize,&unused,1);
    return !got.status && got.value && got.value<=span ? array+got.value-1 : NULL;
#else
    node item = array+1;
    while (i--) item=cj_next(item,cj_end(array));
    return item;
#endif
}

#ifdef AILIG_NATIVE_TEMP
/* Reuse one bounded projection for ports, named operands and CFG edges.
   The caller selects the canonical field position; mandatory re-encoding
   still checks all keys and fields, not only the projected text. */
static int m4_project_strings(node array,char *dest,size_t width,unsigned max,
                              unsigned span,unsigned field) {
    if (!array_node(array) || !array->ordinal || !cj_span(array)) return 0;
    const struct cj_context *ctx=cj_context(array);
    const struct ailig_word_region_v1 grants[]={{array,3*(size_t)cj_span(array),8,0},
        {ctx->strings,ctx->size,1,0},{dest,width*max,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={span,field,width,max},
        .regions=grants,.region_count=4,.fuel=128+64*(uint64_t)max+width*max,
        .program_action=156,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&unused,3);
    return !got.status && got.value && got.value<=max+1 && got.value==cj_count(array)+1u;
}
_Static_assert(offsetof(struct m4_op,y)==offsetof(struct m4_op,x)+80 &&
               offsetof(struct m4_op,z)==offsetof(struct m4_op,x)+160,"CIR operands contiguous");
#endif

#ifndef AILIG_NATIVE_TEMP
#define source_find strstr
#define source_char strchr
#endif

/* The published native row index conveys the text boundaries and row
   class. Portable extraction computes its own boundaries and classes. */
enum { SRC_MODULE=1,SRC_ARRAY,SRC_UNIT,SRC_SPAN,SRC_BUF,SRC_BOOL,SRC_FN,SRC_ENTRY,
       SRC_BLOCK,SRC_LET,SRC_JUMP,SRC_BRANCH,SRC_RETURN,SRC_ENDBLOCK,SRC_END };
#ifndef AILIG_NATIVE_TEMP
struct source_row { uint32_t start,length,kind; };
static unsigned source_row_kind(const char *line) {
    if (!strncmp(line,"module ",7)) return SRC_MODULE;
    if (!strncmp(line,"type array = ",13)) return SRC_ARRAY;
    if (!strncmp(line,"type unit = ",12)) return SRC_UNIT;
    if (!strncmp(line,"type span = ",12)) return SRC_SPAN;
    if (!strncmp(line,"type buf = ",11)) return SRC_BUF;
    if (!strncmp(line,"type bool = ",12)) return SRC_BOOL;
    if (!strncmp(line,"fn ",3)) return SRC_FN;
    if (!strncmp(line,"block entry = ",14)) return SRC_ENTRY;
    if (!strncmp(line,"block ",6)) return SRC_BLOCK;
    if (!strncmp(line,"let ",4)) return SRC_LET;
    if (!strncmp(line,"jump ",5)) return SRC_JUMP;
    if (!strncmp(line,"branch ",7)) return SRC_BRANCH;
    if (!strncmp(line,"return ",7)) return SRC_RETURN;
    if (!strcmp(line,"endblock")) return SRC_ENDBLOCK;
    if (!strcmp(line,"end")) return SRC_END;
    return 0;
}
#endif

#ifndef AILIG_NATIVE_TEMP
static char *source_next_row(char *data,char *line,const struct source_row *rows,unsigned count,unsigned row) {
#ifdef AILIG_NATIVE_TEMP
    (void)line;
    return row+1<count ? data+rows[row+1].start : NULL;
#else
    (void)data;(void)rows;(void)count;(void)row;
    char *next=source_char(line,'\n');
    if (next) *next++=0;
    return next;
#endif
}

#endif

/* Scalar decimal parsing shares overflow checks with pure CIR. */
#ifndef AILIG_NATIVE_TEMP
static int m4_number(const char **at, uint64_t *value) {
    const char *start=*at;
    while (**at>='0' && **at<='9') ++*at;
    size_t n=*at-start;
    struct cj number={.raw=start,.bytes=n};
    return n && n<=20 && cir_literal(&number,T_U64,value);
}
#endif

static int m4_literals(struct m4 *m, const char *s) {
    if (!m->array || !m->length || m->length>512) return 0;
#ifdef AILIG_NATIVE_TEMP
    return source_numbers(s,m->length,m->literal)!=0;
#else
    if (*s++!='[') return 0;
    for (unsigned i=0;i<m->length;i++) {
        if (i && *s++!=',') return 0;
        if (!m4_number(&s,&m->literal[i])) return 0;
    }
    return *s==']';
#endif
}

/* Extract just the variable fields. Canonical re-encoding is mandatory
   before any result is returned to the caller. */
#ifndef AILIG_NATIVE_TEMP
static unsigned m4_width(const char *name) {
    return !strcmp(name,"u64") ? 8 : !strcmp(name,"u32") ? 4 : !strcmp(name,"u8") ? 1 : 0;
}
#endif

#ifdef AILIG_NATIVE_TEMP
static uint64_t memory_cir_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==199) return ailig_module_main(action,a,b);
    if (action==145) return ailig_module_main(143,a,b);
    return ailig_graph_main(action,a,b,c);
}
/* Immutable hierarchy becomes bounded effect rows before any body or
   block is materialized. C binds only the already-projected node grants. */
struct memory_hierarchy_row {
    char name[64];
    uint32_t first,second,third,arity,operations,reserved[3];
};
_Static_assert(sizeof(struct memory_hierarchy_row)==96 &&
    offsetof(struct memory_hierarchy_row,first)==64 &&
    offsetof(struct memory_hierarchy_row,arity)==76,"memory hierarchy projection ABI");

static node memory_hierarchy_node(node array,uint32_t offset) {
    return offset && offset<=cj_span(array) ? array+offset-1 : NULL;
}
static int memory_hierarchy_rows(node array,struct memory_hierarchy_row *rows,
                                 unsigned capacity,unsigned block) {
    if (!array_node(array) || !array->ordinal || cj_count(array)>capacity) return 0;
    static const char bank[]="function\0blocks\0name\0parameters\0operations\0terminator";
    const struct cj_context *ctx=cj_context(array);
    const struct ailig_word_region_v1 grants[]={{array,3*(size_t)cj_span(array),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{bank,sizeof bank,1,0},
        {rows,cj_count(array)*sizeof(*rows),1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=6,
        .fuel=256+2048*(uint64_t)cj_span(array),.program_action=block?203:202,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,32,ailig_temp_resize,&unused,5);
    return !got.status && got.value==cj_count(array)+1u;
}
static node memory_single_block(node root,struct memory_hierarchy_row *row) {
    struct memory_hierarchy_row body={0};
    node bodies=member(root,"bodies");
    if (!memory_hierarchy_rows(bodies,&body,1,0) || cj_count(bodies)!=1 || body.second!=1) return NULL;
    node blocks=memory_hierarchy_node(bodies,body.first);
    return memory_hierarchy_rows(blocks,row,1,1) && cj_count(blocks)==1 ? blocks : NULL;
}
_Static_assert(sizeof(struct m4_op)==440 && offsetof(struct m4_op,id)==0 &&
    offsetof(struct m4_op,opcode)==64 && offsetof(struct m4_op,x)==88 &&
    offsetof(struct m4_op,callee)==328 && offsetof(struct m4_op,heap)==428,
    "memory operation projection ABI");

/* Materialize the entire immutable operation array in one plan.
   Only literal requests remain: the existing numeric AILIG plan
   consumes them, without any host JSON field traversal. */
static int m4_decode_operations(struct m4 *m,node ops,unsigned mode) {
    if (!array_node(ops) || !ops->ordinal || cj_count(ops)>M4_MAX || mode>4) return 0;
    static const char bank[]="id\0op\0inputs\0callee\0storage\0literal\0heap\0const.value\0mem.alloc\0call.memory";
    uint64_t state[2+M4_MAX]={mode};
    size_t count=cj_count(ops),span=cj_span(ops);
    const struct cj_context *ctx=cj_context(ops);
    const struct ailig_word_region_v1 grants[]={{ops,3*span,8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},
        {bank,sizeof bank,1,0},{count?m->ops:NULL,count*sizeof(*m->ops),1,1},
        {state,2+M4_MAX,8,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=7,
        .fuel=256+2048*(uint64_t)span,.program_action=195,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,64,ailig_temp_resize,&unused,6);
    if (got.status || got.value!=count+1 || state[0]!=mode || state[1]>count) return 0;
    for (size_t i=0;i<state[1];i++) {
        size_t relative=(uint32_t)state[2+i],effect=state[2+i]>>32;
        size_t base=effect&~(size_t)7,kind=effect&7;
        if (relative>=span || base%sizeof(*m->ops) || base/sizeof(*m->ops)>=count) return 0;
        node literal=ops+relative;
        if (kind==1) {
            if (!cir_literal(literal,T_U64,&m->ops[base/sizeof(*m->ops)].value)) return 0;
        } else if (kind==2) {
            if (!array_node(literal) || cj_count(literal)!=m->length || m->length>512 ||
                !cir_numeric_materialize(ctx->src,ctx->size,literal,T_U64,m->literal,m->length)) return 0;
        } else return 0;
    }
    m->count=(unsigned)count;
    return 1;
}

/* Resolve a function name and its result descriptor via two bounded
   AILIG array scans; a hash is a borrowed immutable parser string. */
/* Shared immutable type catalogue used by all three CIR decoders. */
static int memory_catalogue(node types,unsigned mode,uint64_t state[10]) {
    if (!array_node(types) || !types->ordinal || mode>2) return 0;
    static const char bank[]="type\0kind\0name\0function\0array\0reference\0target\0length\0unit\0bool";
    const struct cj_context *ctx=cj_context(types);
    state[0]=mode;
    const struct ailig_word_region_v1 grants[]={{types,3*(size_t)cj_span(types),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{bank,sizeof bank,1,0},
        {state,10,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=6,
        .fuel=256+1024*(uint64_t)cj_span(types),.program_action=198,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,32,ailig_temp_resize,&unused,5);
    return !got.status && got.value==1;
}
static int memory_function_header(struct m4 *m,node fn) {
    if (!fn || !fn->ordinal) return 0;
    static const char bank[]="result\0name\0u64\0u32\0u8\0parameters\0kind\0slice\0element\0reference\0target\0array";
    const struct cj_context *ctx=cj_context(fn);
    uint64_t state[4]={0};
    const struct ailig_word_region_v1 grants[]={{fn,3*(size_t)cj_span(fn),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{bank,sizeof bank,1,0},
        {state,4,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=6,
        .fuel=256+1024*(uint64_t)cj_span(fn),.program_action=200,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,32,ailig_temp_resize,&unused,5);
    if (got.status || got.value!=1) return 0;
    m->width=(unsigned)state[0];m->parameter=(unsigned)state[1];m->span=(unsigned)state[2];m->bytes=(unsigned)state[3];
    return 1;
}
#endif

#ifdef AILIG_NATIVE_TEMP
static int memory_scalar_return(struct m4 *m,node term);
#endif
static int m4_decode(struct m4 *m, node root) {
#ifdef AILIG_NATIVE_TEMP
    struct memory_hierarchy_row row={0};
    node blocks=memory_single_block(root,&row);
    if (!blocks || row.arity<2) return 0;
    node ops=memory_hierarchy_node(blocks,row.second),params=memory_hierarchy_node(blocks,row.first);
    node term=memory_hierarchy_node(blocks,row.third);
    if (!ops || !params || !term) return 0;
#else
    node body = m4_item(member(root,"bodies"),0);
    node block = m4_item(member(body,"blocks"),0);
    node ops = member(block,"operations");
#endif
    node desc=member(member(root,"interface"),"types");
    if (!array_node(desc) || cj_count(desc)>6) return 0;
#ifdef AILIG_NATIVE_TEMP
    uint64_t state[10]={0};
    if (!memory_catalogue(desc,0,state) || !state[2] || state[2]>cj_span(desc) || state[3]>6 ||
        !memory_function_header(m,desc+state[2]-1)) return 0;
    m->array=(unsigned)(state[1]&1);m->unit=(unsigned)((state[1]>>1)&1);
    for (size_t i=0;i<state[3];i++) {
        uint64_t length;
        if (!state[4+i] || state[4+i]>cj_span(desc) ||
            !cir_literal(desc+state[4+i]-1,T_U32,&length) || !length || length>2147483647) return 0;
        m->length=(unsigned)length;
    }
#else
    for (node d=desc+1;d<cj_end(desc);d=cj_next(d,cj_end(desc))) {
        node t=member(d,"type");
        const char *kind=str_field(t,"kind");
        if (!strcmp(kind,"function")) {
            node first=m4_item(member(t,"parameters"),0);
            m->width=m4_width(str_field(member(t,"result"),"name"));
            m->span=!strcmp(str_field(first,"kind"),"slice") && !strcmp(str_field(member(first,"element"),"name"),"u8");
            m->bytes=m->span || !strcmp(str_field(member(member(first,"target"),"element"),"name"),"u8");
            m->parameter=m->span ? M4_BUF : !strcmp(str_field(first,"kind"),"reference") ?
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
#endif
    if (!m->parameter) return 0;
    if (!array_node(ops) || cj_count(ops) > M4_MAX ||
        !m4_copy(m->module,64,str_field(member(root,"interface"),"module"))) return 0;
#ifdef AILIG_NATIVE_TEMP
    if (!memory_scalar_return(m,term)) return 0;
#else
    if (!m4_copy(m->result,80,str_field(member(member(block,"terminator"),"value"),"source"))) return 0;
#endif
#ifdef AILIG_NATIVE_TEMP
    m->third=row.arity==3;
    if (!array_node(params) || cj_count(params)!=2+m->third ||
        !m4_project_strings(params,(char *)m->param,64,3,5,2)) return 0;
#else
    m->third=m4_item(member(block,"parameters"),2)!=NULL;
    for (unsigned i=0;i<2+m->third;i++)
        if (!m4_copy(m->param[i],64,str_field(m4_item(member(block,"parameters"),i),"name"))) return 0;
#endif
#ifdef AILIG_NATIVE_TEMP
    return m4_decode_operations(m,ops,(m->bytes?1u:0u)|(m->array?2u:0u));
#else
    for (node op=ops+1;op<cj_end(ops);op=cj_next(op,cj_end(ops))) {
        struct m4_op *v=&m->ops[m->count++];
        node args=member(op,"inputs");
        if (!array_node(args)) return 0;
        if (!m4_copy(v->opcode,24,str_field(op,"op")) || !m4_copy(v->id,64,str_field(op,"id"))) return 0;
        node first=m4_item(args,0);
        if (m->bytes && !strcmp(v->opcode,"const.value")) {
            if (cj_count(args)!=1 || !cir_literal(member(first,"literal"),T_U64,&v->value)) return 0;
        } else if (m->array && !strcmp(v->opcode,"mem.alloc")) {
            node values=member(first,"literal");
            if (!array_node(values) || cj_count(values)!=m->length || m->length>512) return 0;
            unsigned j=0;
            for (node a=values+1;a<cj_end(values);a=cj_next(a,cj_end(values)))
                if (!cir_literal(a,T_U64,&m->literal[j++])) return 0;
        } else {
            if (!m4_copy(v->x,80,str_field(first,"source"))) return 0;
        }
        if (cj_count(args)==2 && !m4_copy(v->y,80,str_field(m4_item(args,1),"source"))) return 0;
    }
    return 1;
#endif
}

#ifdef AILIG_NATIVE_TEMP
/* AILIG materializes operands directly into the operation descriptor.
   The only non-complete result is the start of an array literal, which
   is consumed by the existing AILIG number-list plan. */
static int source_header(const char *line,void *descriptor,size_t size,unsigned mode,
                         unsigned name,unsigned secondary) {
    size_t n=strlen(line);
    const struct ailig_word_region_v1 regions[]={{line,n,1,0},{descriptor,size,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={mode,name,secondary},.regions=regions,.region_count=3,
        .fuel=32*(n+1),.program_action=129,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
static int source_operation(struct m4 *m,struct m4_op *v,const char *line,unsigned profile) {
    if (!source_header(line,v,sizeof(*v),0,offsetof(struct m4_op,id),offsetof(struct m4_op,opcode))) return 0;
    size_t n=strlen(line);
    const uint32_t offsets[]={offsetof(struct m4_op,x),offsetof(struct m4_op,y),
        offsetof(struct m4_op,z),offsetof(struct m4_op,callee),offsetof(struct m4_op,heap),
        offsetof(struct m4_op,value)};
    const struct ailig_word_region_v1 regions[]={{line,n,1,0},{v,sizeof(*v),1,1},
        {offsets,6,4,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={profile,offsetof(struct m4_op,opcode)},
        .regions=regions,.region_count=4,.fuel=64*(n+1),.program_action=124,.step=source_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,8,ailig_temp_resize,&unused,3);
    if (got.status || !got.value) return 0;
    return got.value==1 || (profile==2 && got.value<=n && m4_literals(m,line+got.value-1));
}
#endif

#ifdef AILIG_NATIVE_TEMP
static int memory_entry(struct m4 *m,const char *line,size_t n) {
    const struct ailig_word_region_v1 regions[]={{line,n,1,0},{m,sizeof *m,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={offsetof(struct m4,param),offsetof(struct m4,parameter),offsetof(struct m4,width),offsetof(struct m4,third)},
        .regions=regions,.region_count=3,.fuel=64*(n+1),.program_action=139,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
#endif

#ifdef AILIG_NATIVE_TEMP
static int memory_buffer(struct m4 *m,const char *line,size_t n) {
    const struct ailig_word_region_v1 grants[]={{line,n,1,0},{m,sizeof *m,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={offsetof(struct m4,bytes),offsetof(struct m4,length)},
        .regions=grants,.region_count=3,.fuel=64*(n+1),.program_action=142,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
/* Canonical source terminators are now materialized as a complete
   bounded row, matching the CIR projection's result/condition/edges. */
static unsigned memory_source_terminator(const char *line,size_t n,unsigned kind,
                                         char result[80],char condition[80],void *edges) {
    const struct ailig_word_region_v1 grants[]={{line,n,1,0},{result,80,1,1},
        {condition,80,1,1},{edges,648,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={kind},.regions=grants,.region_count=5,
        .fuel=128*(n+1),.program_action=204,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,16,ailig_temp_resize,&unused,4);
    return !got.status && got.value==kind ? kind:0;
}
static int memory_return(char *out,const char *line) {
    char condition[80]={0},edges[648]={0};
    return memory_source_terminator(line,strlen(line),1,out,condition,edges)==1;
}
static int m4_extract(struct m4 *m,char *data,struct source_row *rows,unsigned count) {
    const struct ailig_word_region_v1 regions[]={{rows,(size_t)count*3,4,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={count},.regions=regions,.region_count=2,
        .fuel=64*((uint64_t)count+1),.program_action=140,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,2,ailig_temp_resize,&unused,1);
    if (got.status || !got.value || got.value>M4_MAX+1) return 0;
    m->count=(unsigned)got.value-1;
    for (unsigned row=0;row<count;row++) {
        unsigned request=rows[row].kind,event=request&255;
        if (!event) continue;
        const char *line=data+rows[row].start;
        if (event==SRC_MODULE) {
            if (!m4_copy(m->module,64,line+7)) return 0;
        } else if (event==SRC_ARRAY) m->array=1;
        else if (event==SRC_UNIT) m->unit=1;
        else if (event==SRC_SPAN) {m->span=1;m->bytes=1;}
        else if (event==SRC_BUF) {
            if (!memory_buffer(m,line,rows[row].length)) return 0;
        } else if (event==SRC_ENTRY) {
            if (!memory_entry(m,line,rows[row].length)) return 0;
        } else if (event==SRC_LET) {
            unsigned index=request>>8;
            if (index>=m->count || !source_operation(m,&m->ops[index],line,m->bytes ? 1 : m->array ? 2 : 0)) return 0;
        } else if (event==SRC_RETURN) {
            if (!memory_return(m->result,line)) return 0;
        } else return 0;
    }
    return m->parameter!=0 && m->result[0]!=0;
}
#else
static int m4_extract(struct m4 *m,char *data,struct source_row *rows,unsigned count) {
    char *line=data;
    for (unsigned row=0;line;row++) {
        char *next=source_next_row(data,line,rows,count,row);
        unsigned event=source_row_kind(line);
        if (row==1 && scan_fields(line,"module %63s",m->module)!=1) return 0;
        if (event==SRC_ARRAY) m->array=1;
        if (event==SRC_UNIT) m->unit=1;
        if (event==SRC_SPAN) { m->span=1; m->bytes=1; }
        if (event==SRC_BUF) {
            m->bytes=source_find(line,"\"name\":\"u8\"")!=NULL;
            const char *at=source_find(line,"\"length\":");
            uint64_t length;
            if (!at) return 0;
            at+=9;
            if (!m4_number(&at,&length) || !length || length>2147483647) return 0;
            m->length=(unsigned)length;
        }
        if (event==SRC_ENTRY) {
            char type[8], scalar[8];
            int fields=scan_fields(line,"block entry = [{\"name\":\"%63[^\"]\",\"type\":\"%7[^\"]\"},{\"name\":\"%63[^\"]\",\"type\":\"%7[^\"]\"},{\"name\":\"%63[^\"]",
                       m->param[0],type,m->param[1],scalar,m->param[2]);
            if (fields<4) return 0;
            m->third=fields==5;
            m->width=m4_width(scalar);
            m->parameter=!strcmp(type,"ref") ? M4_REF : (!strcmp(type,"buf") || !strcmp(type,"span")) ? M4_BUF : M4_NUM;
        } else if (m->parameter) {
            if (event==SRC_RETURN)
                return scan_fields(line,"return {\"value\":{\"source\":\"%79[^\"]",m->result)==1;
            if (m->count==M4_MAX) return 0;
            struct m4_op *v=&m->ops[m->count++];
            if (scan_fields(line,"let %63[^:]:%*s = %23s",v->id,v->opcode)!=2) return 0;
            if (!strcmp(v->opcode,"call.memory")) {
                const char *callee=source_find(line,"\"callee\":\"");
                if (!callee || scan_fields(callee+10,"%63[^\"]",v->callee)!=1) return 0;
            }
            if (m->bytes && !strcmp(v->opcode,"const.value")) {
                const char *literal=source_find(line,"\"literal\":");
                if (!literal) return 0;
                literal+=10;
                if (!m4_number(&literal,&v->value)) return 0;
                line=next;
                continue;
            }
            if (m->array && !strcmp(v->opcode,"mem.alloc")) {
                const char *at=source_find(line,"\"literal\":");
                if (!at || !m4_literals(m,at+10)) return 0;
                line=next;
                continue;
            }
            const char *x=source_find(line,"\"source\":\"");
            if (!x || scan_fields(x+10,"%79[^\"]",v->x)!=1) return 0;
            const char *y=source_find(x+10,"\"source\":\"");
            if (y && scan_fields(y+10,"%79[^\"]",v->y)!=1) return 0;
        }
        line=next;
    }
    return 0;
}
#endif

#ifndef AILIG_NATIVE_TEMP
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

#endif

static int m4_valid_name(const char *s) {
#ifdef AILIG_NATIVE_TEMP
    return indexed_identifier(s,1);
#else
    return identifier(s) && !strpbrk(s,".-");
#endif
}

_Static_assert(M4_MAX+2 == AILIG_SLOT_COUNT, "slot_read.ailig array extent");

#if !defined(AILIG_NATIVE_TEMP) || defined(AILIG_NATIVE_TEST_ORACLES)
static int slot_store(uint64_t *slots, unsigned index, uint64_t type) {
    uint64_t offset=ailig_declaration_body(62,index,0,0,0);
    if (offset>=sizeof(uint64_t)*(M4_MAX+2) || (offset&7)) return 0;
    return ailig_slot_write(slots,index,type)==type;
}
#endif

#ifndef AILIG_NATIVE_TEMP
/* Fixed byte arrays and runtime slices carry real extents. Slice ABI is
   (base, length, index[, value]); writes require one derived byte loan. */
static int byte_check(struct m4 *m,uint64_t *types) {
    unsigned arity=2+m->third, indexed=0, writes=0;
    if (m->parameter!=M4_BUF || m->width!=8 || m->array ||
        (!m->span && (m->third || m->unit || !m->length)) ||
        (m->span && m->length) || !m->count || m->length>2147483647 ||
        m->count>M4_MAX-m->third || !identifier(m->module)) return 0;
    for (unsigned i=0;i<arity;i++)
        if (!m4_valid_name(m->param[i]) || (i && !cj_before(m->param[i-1],m->param[i])) ||
            !slot_store(types,i,i ? M4_NUM : M4_BUF)) return 0;
    m->base=8*(m->count+arity); /* hidden runtime extent, after every SSA slot */
    m->frame=(m->base+8*m->span+7)/16*16+8;
    if (m->frame>4096) return 0;
    for (unsigned i=0;i<m->count;i++) {
        struct m4_op *v=&m->ops[i];
        if (!m4_valid_name(v->id) || !strcmp(v->id,"param") ||
            m4_search(m,v->id,strlen(v->id),arity,i+arity)!=M4_MAX+2) return 0;
        unsigned result;
        if (!strcmp(v->opcode,"const.value")) {
            v->kind=M4_CONST; result=M4_NUM;
        } else {
            v->first=m4_find(m,v->x,i); v->second=m4_find(m,v->y,i);
            if (v->first>=i+arity || (*v->y && v->second>=i+arity)) return 0;
            unsigned left=ailig_slot_read(types,v->first);
            unsigned right=*v->y ? ailig_slot_read(types,v->second) : 0;
            if (!strcmp(v->opcode,m->span ? "slice.index" : "ref.index") && left==M4_NUM && right==M4_BUF) {
                v->kind=M4_INDEX; result=M4_REF; indexed++;
            } else if (m->span && !strcmp(v->opcode,"slice.length") && left==M4_BUF && !right) {
                v->kind=M4_LENGTH; result=M4_NUM;
            } else if (!strcmp(v->opcode,"ref.load") && left==M4_REF && !right) {
                v->kind=3; result=M4_BYTE;
            } else if (m->span && m->unit && !strcmp(v->opcode,"ref.store") && left==M4_REF && right==M4_BYTE) {
                v->kind=2; result=M4_UNIT; writes++;
            } else if (!strcmp(v->opcode,"u8.to-u64.wrapping") && left==M4_BYTE && !right) {
                v->kind=M4_WIDEN; result=M4_NUM;
            } else if (m->span && !strcmp(v->opcode,"u64.to-u8.wrapping") && left==M4_NUM && !right) {
                v->kind=M4_NARROW; result=M4_BYTE;
            } else if (left==M4_NUM && right==M4_NUM) {
                if (!strcmp(v->opcode,"u64.add.wrapping")) v->kind=M4_ADD;
                else if (!strcmp(v->opcode,"u64.mul.wrapping")) v->kind=M4_MUL;
                else if (!strcmp(v->opcode,"u64.or")) v->kind=M4_OR;
                else if (!(v->kind=memory_binary_kind(v->opcode))) return 0;
                result=M4_NUM;
            } else return 0;
        }
        if (!slot_store(types,i+arity,result)) return 0;
    }
    if (writes && indexed!=1) return 0; /* a single derived exclusive byte loan */
    m->ret=m4_find(m,m->result,m->count);
    return m->ret<m->count+arity && ailig_slot_read(types,m->ret)==M4_NUM;
}

static int m4_check(struct m4 *m, uint64_t *types) {
    if (m->bytes) return byte_check(m,types);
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
        unsigned binary=memory_binary_kind(v->opcode);
        if (n==16 || binary) {
            v->kind=binary ? binary : (unsigned)ailig_module_main(911,cir_word(v->opcode,8),cir_word(v->opcode+8,8));
            /* Only the existing borrowed/indexed buffer ABI is composable here. */
            if ((v->kind!=M4_ADD && !binary) || m->width!=8 || (!m->array && m->parameter==M4_NUM)) return 0;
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

#else
/* Native validation plans own all slot-type evolution, operation policy,
   local loan liveness and bulk expiry. C only grants resolved identifiers
   and binds existing AILIG declaration rules to the word-machine ABI. */
static uint64_t memory_check_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    switch(action) {
    case 101: case 102: case 104: case 105: return ailig_graph_main(action,a,b,c);
    case 106: return ailig_declaration_body(55,a,b,0,0);
    case 107: return ailig_declaration_body(57,a,b,0,c);
    case 108: return ailig_declaration_body(58,a,0,0,0);
    case 109: return ailig_declaration_body(35,a,b&255,b>>8,c);
    default: return UINT64_MAX;
    }
}

static uint64_t memory_emission_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    switch(action) {
    case 199: return ailig_module_main(action,a,b);
    case 300: return ailig_module_main(911,a,b);
    case 301: return ailig_declaration_body(53,a,b,0,0);
    case 303: return ailig_module_main(879,a,b);
    case 304: return ailig_module_main(519,a,b);
    case 305: return ailig_declaration_body(59,a,b,c&65535,c>>16);
    case 306: return ailig_module_main(903,a,b);
    case 307: return ailig_declaration_body(54,a,b,c&65535,c>>16);
    default: return ailig_graph_main(action,a,b,c);
    }
}
static int memory_scalar_metadata(struct m4 *m,uint64_t *metadata) {
    static const char bank[]=MEMORY_BINARY_BANK;
    const struct ailig_word_region_v1 grants[]={{m->ops,m->count*sizeof(*m->ops),1,1},
        {metadata,m->count,8,1},{NULL,0,1,1},{bank,sizeof bank,1,0}};
    const struct ailig_word_plan_v1 plan={.initial={m->count,!!m->bytes,
        m->width|(m->parameter<<4)|(m->array<<8)|(m->unit<<9)},
        .regions=grants,.region_count=4,.fuel=512*(m->count+1),
        .program_action=249,.step=memory_emission_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
static int memory_encode_shapes(const struct m4 *m,unsigned profile,uint64_t *metadata) {
    const struct ailig_word_region_v1 grants[]={{(void *)m->ops,m->count*sizeof(*m->ops),1,0},
        {metadata,m->count,8,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={m->count,!!m->array,profile},
        .regions=grants,.region_count=3,.fuel=128*(m->count+1),
        .program_action=248,.step=memory_emission_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}

/* Queries use their original bounded 80-byte source fields, without
   copying or C-side range parsing. Output slots are caller-owned. */
static int memory_reference_slots(const struct m4 *m,unsigned arity,const char *queries,
                                  unsigned count,unsigned *slots,const uint64_t *types,unsigned tag) {
    const struct ailig_word_region_v1 regions[]={{m->param,sizeof m->param,1,0},
        {m->ops,m->count*sizeof(*m->ops),1,0},{queries,80*count,1,0},{slots,count,4,1},
        {types,tag?m->count+arity:0,8,0},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={m->count,arity,count,tag},.regions=regions,
        .region_count=6,.fuel=1024*(uint64_t)(count+1)*(m->count+arity+1),
        .program_action=214,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,32,ailig_temp_resize,&unused,5);
    return !got.status && got.value==1;
}
static int memory_resolve_symbols(struct m4 *m,unsigned arity) {
    const struct ailig_word_region_v1 grants[]={{m->param,sizeof m->param,1,0},
        {m->ops,m->count*sizeof(*m->ops),1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={m->count,arity},
        .regions=grants,.region_count=3,.fuel=1024*(uint64_t)(m->count+1)*(m->count+4),
        .program_action=205,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}

static int byte_check(struct m4 *m,uint64_t *types) {
    unsigned arity=2+m->third;
    if (m->parameter!=M4_BUF || m->width!=8 || m->array ||
        (!m->span && (m->third || m->unit || !m->length)) ||
        (m->span && m->length) || !m->count || m->length>2147483647 ||
        m->count>M4_MAX-m->third || !identifier(m->module)) return 0;
    for (unsigned i=0;i<arity;i++)
        if (!m4_valid_name(m->param[i]) || (i && !cj_before(m->param[i-1],m->param[i]))) return 0;
    m->base=8*(m->count+arity);
    m->frame=(m->base+8*m->span+7)/16*16+8;
    if (m->frame>4096) return 0;
    uint64_t metadata[M4_MAX];
    if (!memory_resolve_symbols(m,arity) || !memory_scalar_metadata(m,metadata)) return 0;
    if (!memory_reference_slots(m,arity,m->result,1,&m->ret,NULL,0)) return 0;
    const struct ailig_word_region_v1 regions[]={
        {metadata,m->count,8,0},{types,M4_MAX+2,8,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={m->count,arity,m->span|(m->unit<<1),m->ret},.regions=regions,.region_count=2,
        .fuel=128*(m->count+1),.program_action=102,.step=memory_check_step
    };
    struct ailig_native_result_v1 result=ailig_word_machine_v1(&plan);
    return !result.status && result.value==1;
}

static int m4_check(struct m4 *m,uint64_t *types) {
    if (m->bytes) return byte_check(m,types);
    if (!identifier(m->module) || !m4_valid_name(m->param[0]) || !m4_valid_name(m->param[1]) ||
        !cj_before(m->param[0],m->param[1]) || !m->count) return 0;
    unsigned flags=m->third | (m->array<<1) | (m->unit<<2);
    uint64_t header=ailig_module_main(871,((uint64_t)m->count<<12)|(flags<<8)|
                                      (m->parameter<<4)|m->width,m->length);
    if (header==UINT64_MAX) return 0;
    unsigned arity=header&255;
    if (m->third && (!m4_valid_name(m->param[2]) || !cj_before(m->param[1],m->param[2]))) return 0;
    m->base=(unsigned)ailig_module_main(87,0,(header>>8)*8);
    m->frame=(unsigned)ailig_declaration_body(56,m->base,m->array ? m->length : 0,0,0);
    if (!m->frame || m->frame>4096) return 0;
    uint64_t metadata[M4_MAX];
    if (!memory_resolve_symbols(m,arity) || !memory_scalar_metadata(m,metadata)) return 0;
    if (!memory_reference_slots(m,arity,m->result,1,&m->ret,NULL,0)) return 0;
    const struct ailig_word_region_v1 regions[]={
        {metadata,m->count,8,0},{types,M4_MAX+2,8,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={m->count,arity,m->parameter,m->array|(m->width<<8),m->length,m->ret},
        .regions=regions,.region_count=2,.fuel=192*(m->count+1),
        .program_action=101,.step=memory_check_step
    };
    struct ailig_native_result_v1 result=ailig_word_machine_v1(&plan);
    return !result.status && result.value==1;
}
#endif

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

#ifndef AILIG_NATIVE_TEMP
static void m4_encode_ops(struct json_buf *body,const struct m4 *m,int source,
                          char hashes[][65],const char *scalar) {
    const char *key=source ? "type" : "type_sha256";
    const char *num=source ? scalar : hashes[M4_NUM];
    const char *ref=source ? "ref" : hashes[M4_REF];
    const char *buffer=source ? "buf" : hashes[M4_BUF];
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        if (v->kind==M4_CALL) {
            if (source) emit_fnode(body,64,v->id,m4_types[v->result_tag],v->opcode);
            else if (i) emit_fnode(body,29);
            emit_fnode(body,127,v->callee);
            if (!source) emit_fnode(body,62,v->id);
            if (v->argc==3) emit_fnode(body,144,v->x,key,ref,v->y,key,ref,v->z,key,num);
            else emit_fnode(body,128,v->x,key,ref,v->y,key,source ? m4_types[v->arg2tag] : hashes[v->arg2tag]);
            if (!source) emit_fnode(body,55,v->opcode,hashes[v->result_tag]);
            emit_fnode(body,129,source ? "\n" : "");
            continue;
        }
        if (v->kind==M4_CONST) {
            if (source) emit_fnode(body,64,v->id,"u64",v->opcode);
            else if (i) emit_fnode(body,29);
            emit_fnode(body,63,"","\"effects\":[],");
            if (!source) emit_fnode(body,62,v->id);
            emit_fnode(body,146,(unsigned long long)v->value,key,num);
            if (!source) emit_fnode(body,55,v->opcode,hashes[M4_NUM]);
            emit_fnode(body,54,"",source ? "\n" : "");
            continue;
        }
        uint64_t plan=ailig_module_main(519,memory_binary(v->kind)?M4_ADD:v->kind,!!m->array);
        if (plan==UINT64_MAX) { body->error=-2; break; }
        unsigned result=plan&255, port_id=(plan>>8)&255, type_id=(plan>>16)&255;
        unsigned second_port=(plan>>24)&255, second_type=(plan>>32)&255;
        unsigned flags=(plan>>40)&255;
        static const char *const ports[]={"value","reference","index","left","right"};
        const char *type_names[]={NULL,num,ref,NULL,NULL,buffer};
        if (source) emit_fnode(body,64,v->id,result==M4_NUM ? scalar : m4_types[result],v->opcode);
        else if (i) emit_fnode(body,29);
        emit_fnode(body,63,flags&2 ? (v->heap ? M4_HEAP_ALLOC : M4_ALLOC) : "",flags&4 ? "\"effects\":[]," : M4_EFFECT);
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
        emit_fnode(body,54,flags&2 ? (v->heap ? M4_HEAP : M4_STACK) : "",source ? "\n" : "");
    }
}

#else
/* AILIG owns the canonical operation-event order. C binds validated
   names, type identities and literal values to typed fragments. */
static void memory_encode_ops(struct json_buf *body,const struct m4 *m,int source,
                              char hashes[][65],const char *scalar,unsigned profile) {
    uint64_t metadata[M4_MAX],requests[10*M4_MAX+514];
    if (!memory_encode_shapes(m,profile,metadata)) {body->error=-2;return;}
    const struct ailig_word_region_v1 regions[]={
        {metadata,m->count,8,0},{requests,10*m->count+(m->array ? 514 : 0),8,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={m->count,!!source,m->length},.regions=regions,.region_count=2,
        .fuel=256*(m->count+1)+4096,.program_action=90,.step=ailig_graph_main
    };
    struct ailig_native_result_v1 r=ailig_word_machine_v1(&plan);
    if (r.status || !r.value || r.value>regions[1].count+1) {body->error=-2;return;}
    const char *key=source ? "type" : "type_sha256";
    const char *types[9]={0};
    for (unsigned i=1;i<(profile ? 9u : 8u);i++) types[i]=source ? m4_types[i] : hashes[i];
    types[M4_NUM]=source ? scalar : hashes[M4_NUM];
    if (source && profile==2) types[M4_BUF]="span";
    static const char *const ports[]={"value","reference","index","left","right","slice"};
    for (size_t j=0;j<r.value-1 && !body->error;j++) {
        unsigned code=requests[j]&255,i=(requests[j]>>8)&65535,extra=requests[j]>>24;
        if (i>=m->count) {body->error=-2;return;}
        const struct m4_op *v=&m->ops[i];
        uint64_t shape=metadata[i];
        unsigned result=shape&255,port=(shape>>8)&255,tag=(shape>>16)&255,
            second_port=(shape>>24)&255,second_tag=(shape>>32)&255,flags=(shape>>40)&255;
        if (result>=9 || tag>=9 || second_tag>=9 || port>=6 || second_port>=6) {body->error=-2;return;}
        const char *storage=flags&2 ? (v->heap ? M4_HEAP : M4_STACK) : "";
        switch (code) {
        case 1: emit_fnode(body,64,v->id,types[result],v->opcode);break;
        case 2: emit_fnode(body,64,v->id,types[v->result_tag],v->opcode);break;
        case 3: emit_fnode(body,29);break;
        case 4: emit_fnode(body,127,v->callee);break;
        case 5: emit_fnode(body,63,flags&2 ? (v->heap ? M4_HEAP_ALLOC : M4_ALLOC) : "",
                            flags&4 ? "\"effects\":[]," : M4_EFFECT);break;
        case 6: emit_fnode(body,62,v->id);break;
        case 7: emit_fnode(body,128,v->x,key,types[M4_REF],v->y,key,types[v->arg2tag]);break;
        case 8: emit_fnode(body,144,v->x,key,types[M4_REF],v->y,key,types[M4_REF],v->z,key,types[M4_NUM]);break;
        case 9: emit_fnode(body,146,(unsigned long long)v->value,key,types[M4_NUM]);break;
        case 10: emit_fnode(body,61);break;
        case 11:
            if (extra>=m->length || extra>=512) {body->error=-2;return;}
            emit_fnode(body,60,extra ? "," : "",(unsigned long long)m->literal[extra]);break;
        case 12: emit_fnode(body,59,key,types[M4_ARRAY]);break;
        case 13: emit_fnode(body,58,ports[port],v->x,key,types[tag]);break;
        case 14: emit_fnode(body,57,ports[second_port],v->y,key,types[second_tag]);break;
        case 15: emit_fnode(body,56);break;
        case 16: emit_fnode(body,55,v->opcode,types[result]);break;
        case 17: emit_fnode(body,55,v->opcode,types[v->result_tag]);break;
        case 18: emit_fnode(body,54,storage,source ? "\n" : "");break;
        case 19: emit_fnode(body,129,source ? "\n" : "");break;
        default: body->error=-2;return;
        }
    }
}

static void m4_encode_ops(struct json_buf *body,const struct m4 *m,int source,
                          char hashes[][65],const char *scalar) {
    memory_encode_ops(body,m,source,hashes,scalar,0);
}
#endif

static void byte_encode(struct json_buf *out,const struct m4 *m,int source) {
    char array[128], buf[256], fn[512], hashes[9][65]={{0}}, ordered[6][65]={{0}};
    const char *byte="{\"kind\":\"primitive\",\"name\":\"u8\"}";
    const char *ref="{\"access\":\"unique\",\"kind\":\"reference\",\"region\":\"local\",\"target\":{\"kind\":\"primitive\",\"name\":\"u8\"}}";
    struct json_buf api={0}, body={0};
    int b;
    if (m->span) b=render_fnode(buf,sizeof buf,150);
    else {
        int a=render_fnode(array,sizeof array,147,m->length);
        b=a<0 || (size_t)a>=sizeof array ? -1 : render_fnode(buf,sizeof buf,75,array);
    }
    int f=b<0 || (size_t)b>=sizeof buf ? -1 : render_fnode(fn,sizeof fn,74,buf,m->third ? "," M4_U : "");
    if (f<0 || (size_t)f>=sizeof fn) {out->error=-2;return;}
    const char *buffer=m->span ? "span" : "buf";
    const char *names[9]={NULL,"u64","ref","unit",NULL,buffer,NULL,NULL,"u8"};
    if (source) {
        emit_fnode(&body,73,m->module);
        if (m->span) {emit_fnode(&body,151,ref,buf);emit_fnode(&body,152,M4_U);}
        else {emit_fnode(&body,71,buf);emit_fnode(&body,80,ref,"u64",M4_U);}
        emit_fnode(&body,148,byte);
        if (m->unit) emit_fnode(&body,69);
        emit_fnode(&body,68,buffer,m->third ? ",\"u64\"" : "");
        emit_fnode(&body,67,m->param[0],buffer,m->param[1]);
        if (m->third) emit_fnode(&body,66,m->param[2]);
        emit_fnode(&body,65);
    } else {
        const char *descriptors[]={fn,M4_U,ref,buf,byte,M4_V};
        freestanding_api(&api,DOC_MEMORY,m->module,ordered,descriptors,5+m->unit);
        const unsigned ids[]={0,M4_NUM,M4_REF,M4_BUF,M4_BYTE,M4_UNIT};
        for (unsigned i=1;i<5+m->unit;i++) {memcpy(hashes[ids[i]],ordered[i],65);names[ids[i]]=hashes[ids[i]];}
        emit_fnode(&body,13);
    }
#ifdef AILIG_NATIVE_TEMP
    memory_encode_ops(&body,m,source,hashes,"u64",m->span ? 2 : 1);
#else
    const char *key=source ? "type" : "type_sha256";
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        unsigned tag=v->kind==M4_INDEX ? M4_REF : v->kind==3 || v->kind==M4_NARROW ? M4_BYTE : v->kind==2 ? M4_UNIT : M4_NUM;
        if (source) emit_fnode(&body,64,v->id,m4_types[tag],v->opcode);
        else if (i) emit_fnode(&body,29);
        emit_fnode(&body,63,"",(v->kind==3 || v->kind==2 || (m->span && v->kind==M4_INDEX)) ? M4_EFFECT : "\"effects\":[],");
        if (!source) emit_fnode(&body,62,v->id);
        if (v->kind==M4_CONST) emit_fnode(&body,146,(unsigned long long)v->value,key,names[M4_NUM]);
        else {
            unsigned left=v->kind==3 || v->kind==2 ? M4_REF : v->kind==M4_WIDEN ? M4_BYTE : v->kind==M4_LENGTH ? M4_BUF : M4_NUM;
            const char *port=v->kind==3 || v->kind==2 ? "reference" : v->kind==M4_WIDEN || v->kind==M4_NARROW ? "value" : v->kind==M4_INDEX ? "index" : v->kind==M4_LENGTH ? "slice" : "left";
            emit_fnode(&body,58,port,v->x,key,names[left]);
            if (v->kind==M4_INDEX) emit_fnode(&body,57,m->span ? "slice" : "reference",v->y,key,names[M4_BUF]);
            else if (v->kind==2) emit_fnode(&body,57,"value",v->y,key,names[M4_BYTE]);
            else if (v->kind==M4_ADD || v->kind==M4_MUL || v->kind==M4_OR || memory_binary(v->kind))
                emit_fnode(&body,57,"right",v->y,key,names[M4_NUM]);
            emit_fnode(&body,56);
        }
        if (!source) emit_fnode(&body,55,v->opcode,names[tag]);
        emit_fnode(&body,54,"",source ? "\n" : "");
    }
#endif
    if (source) {emit_fnode(&body,53,m->result); *out=body; return;}
    emit_fnode(&body,52);
    emit_fnode(&body,51,"",m->param[0],names[M4_BUF]);
    for (unsigned i=1;i<2+m->third;i++) emit_fnode(&body,51,",",m->param[i],names[M4_NUM]);
    emit_fnode(&body,50,m->result,names[M4_NUM]);
    finish_body(&body,DOC_MEMORY,NULL,&api);
    emit_fnode(out,8); append_json(out,&body); finish_document(out,DOC_MEMORY,NULL,&api);
    discard_json(&body); discard_json(&api);
}

static void m4_encode(struct json_buf *out, const struct m4 *m, int source) {
    if (m->bytes) {byte_encode(out,m,source);return;}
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
#ifndef AILIG_NATIVE_TEMP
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
        if (v->kind==M4_ADD || memory_binary(v->kind)) {
            /* Both operands were resolved as u64 by m4_check. Reuse the
               scalar AMD64 emitter's internal formats and stack slots. */
            emit_fnode(out,44,8*v->first);
            emit_amd64(out,5,memory_binary(v->kind)?memory_binary_mnemonics[v->kind-M4_SUB]:"addq",8*v->second);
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

static void byte_assembly(struct json_buf *out,const struct m4 *m) {
    emit_fnode(out,49,m->frame);
    if (m->span) {
        emit_fnode(out,153,m->base);
        if (m->third) emit_fnode(out,154);
    } else {
        emit_fnode(out,84,0,(unsigned long long)m->length-1);
        emit_fnode(out,47);
    }
    for (unsigned i=0;i<m->count;i++) {
        const struct m4_op *v=&m->ops[i];
        unsigned dst=8*(i+2+m->third);
        if (v->kind==M4_CONST) {emit_fnode(out,37,(unsigned long long)v->value,dst);continue;}
        if (v->kind==M4_INDEX) {
            emit_fnode(out,45,8*v->second);emit_fnode(out,44,8*v->first);
            if (m->span) emit_amd64(out,5,"cmpq",m->base);
            else emit_fnode(out,43,m->length);
            emit_fnode(out,42);emit_fnode(out,149);
        } else if (v->kind==3) {
            emit_fnode(out,45,8*v->first);emit_fnode(out,88);
        } else if (v->kind==2) {
            emit_fnode(out,45,8*v->first);emit_fnode(out,44,8*v->second);emit_fnode(out,86);
            continue;
        } else if (v->kind==M4_LENGTH) emit_fnode(out,44,m->base);
        else {
            emit_fnode(out,44,8*v->first);
            if (v->kind==M4_NARROW) emit_fnode(out,155);
            else if (v->kind!=M4_WIDEN)
                emit_amd64(out,5,memory_binary(v->kind)?memory_binary_mnemonics[v->kind-M4_SUB]:v->kind==M4_ADD ? "addq" : v->kind==M4_MUL ? "imulq" : "orq",8*v->second);
        }
        emit_fnode(out,40,dst);
    }
    emit_fnode(out,35,8*m->ret,m->frame);
}

static void m4_assembly(struct json_buf *out, const struct m4 *m) {
    if (m->bytes) {byte_assembly(out,m);return;}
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

#else
/* Validation produces bounded metadata; AILIG schedules the entire
   emission stream. The host only binds requests to typed fragments. */
static void m4_assembly(struct json_buf *out,const struct m4 *m) {
    uint64_t requests[6*M4_MAX+512+8];
    unsigned profile=m->bytes ? (m->span ? 3 : 2) : (m->array || m->parameter!=M4_NUM ? 1 : 0);
    const struct ailig_word_region_v1 regions[]={
        {(void *)m->ops,m->count*sizeof(*m->ops),1,0},
        {requests,6*m->count+(profile==1 && m->array ? 512 : 0)+8,8,1},{NULL,0,1,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={m->count,profile,m->parameter!=M4_NUM,m->width,m->third,m->length,[15]=m->base},
        .regions=regions,.region_count=3,.fuel=384*(m->count+1)+4096,
        .program_action=250,.step=memory_emission_step
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,4,ailig_temp_resize,&unused,2);
    if (r.status || !r.value || r.value>regions[1].count+1) {out->error=-2;return;}
    for (size_t j=0;j<r.value-1 && !out->error;j++) {
        unsigned code=requests[j]&255,i=(requests[j]>>8)&65535,extra=requests[j]>>24;
        if (code>=42 && code<=46) {
            if (i>=m->count) {out->error=-2;return;}
            emit_amd64(out,5,memory_binary_mnemonics[code-42],extra);continue;
        }
        if (code>=30) {
            switch(code) {
            case 30: emit_fnode(out,34,m->frame);break;
            case 31: emit_fnode(out,49,m->frame);break;
            case 32: emit_fnode(out,48,8ULL*(m->length ? m->length : 1)-1);break;
            case 33: emit_fnode(out,84,m->width-1,(unsigned long long)m->width-1);break;
            case 34: emit_fnode(out,m->width==4 ? 89 : 90);break;
            case 35: emit_fnode(out,47);break;
            case 36: emit_fnode(out,46);break;
            case 37: emit_fnode(out,153,m->base);break;
            case 38: emit_fnode(out,154);break;
            case 39: emit_fnode(out,84,0,(unsigned long long)m->length-1);break;
            case 40: emit_fnode(out,32,8*m->ret,m->frame);break;
            case 41: emit_fnode(out,35,8*m->ret,m->frame);break;
            default: out->error=-2;return;
            }
            continue;
        }
        if (i>=m->count) {out->error=-2;return;}
        const struct m4_op *v=&m->ops[i];
        switch(code) {
        case 1: emit_fnode(out,45,extra);break;
        case 2: emit_fnode(out,44,extra);break;
        case 3: case 16: emit_fnode(out,43,m->length);break;
        case 4: case 18: emit_fnode(out,42);break;
        case 5: emit_fnode(out,41);break;
        case 6: case 28: emit_fnode(out,40,extra);break;
        case 7: emit_fnode(out,m->width==8 ? 39 : m->width==4 ? 85 : 86);break;
        case 8: emit_fnode(out,m->width==8 ? 38 : m->width==4 ? 87 : 88);break;
        case 9:
            if (extra>=m->length || extra>=512) {out->error=-2;return;}
            emit_fnode(out,37,(unsigned long long)m->literal[extra],m->base+8*extra);break;
        case 10: emit_fnode(out,36,m->base);break;
        case 11: emit_fnode(out,37,(unsigned long long)v->value,extra);break;
        case 12: emit_fnode(out,45,extra);break;
        case 13: emit_fnode(out,44,extra);break;
        case 14: emit_fnode(out,45,extra);break;
        case 15: emit_fnode(out,44,extra);break;
        case 17: emit_amd64(out,5,"cmpq",m->base);break;
        case 19: emit_fnode(out,149);break;
        case 20: if (extra) emit_fnode(out,33,extra&65535,extra>>16);break;
        case 21: emit_fnode(out,88);break;
        case 22: emit_fnode(out,86);break;
        case 23: emit_fnode(out,44,m->base);break;
        case 24: emit_fnode(out,155);break;
        case 25: emit_amd64(out,5,"addq",extra);break;
        case 26: emit_amd64(out,5,"imulq",extra);break;
        case 27: emit_amd64(out,5,"orq",extra);break;
        default: out->error=-2;return;
        }
    }
}
#endif

/* Borrowed scalar DAGs. All reference values originate at entry; every
   edge copies distinct loans into fresh slots. At a join actual provenance
   is path-specific, so no two distinct loans can alias on any path. */
/* Graph identities are dynamic indices. The remaining frame and loan
   bounds belong to the scalar ABI, not to graph cardinality. Every block
   has at least two slots, so the 510-slot frame allows at most 255 blocks. */
enum { PATH_PORTS = 3, PATH_FRAME_BLOCKS = 255, PATH_SCHEMA_FUNCTIONS = 64, PATH_SCHEMA_BLOCKS = 4096, PATH_SCHEMA_OPS = 10000, PATH_STORAGE_BUDGET = 128u<<20 };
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
    char module[64], name[64];
    unsigned count, unit, boolean, frame, result_tag, return_origins, allocations, storage_base, heap;
    struct borrowed_block *blocks;
    union { unsigned capacity, block_start; };
    unsigned operation_count;
};

struct borrowed_module {
    char module[64];
    unsigned count, capacity, unit, boolean, entry;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 block_owner;
    unsigned block_used;
#else
    size_t block_bytes;
#endif
    int oom;
    struct borrowed_path paths[];
};
/* Native paths retain offsets until the whole module is sealed. No
   raw block alias is stored across growth, including failed growth. */
#ifdef AILIG_NATIVE_TEMP
_Static_assert(sizeof(struct borrowed_path)==184 && offsetof(struct borrowed_path,count)==128 &&
    offsetof(struct borrowed_path,block_start)==176 && sizeof(struct borrowed_block)==117944 &&
    offsetof(struct borrowed_block,m.count)==112976 && M4_MAX==256 &&
    PATH_STORAGE_BUDGET/sizeof(struct borrowed_block)==1137,"module arena ABI");
static struct borrowed_block *borrowed_block_at(struct borrowed_module *mod,
                                               const struct borrowed_path *p,unsigned i) {
    return (struct borrowed_block *)mod->block_owner.base+p->block_start+i;
}
static int borrowed_bind_arena(struct borrowed_module *mod) {
    if (!mod->count || mod->count!=mod->capacity || mod->count>PATH_SCHEMA_FUNCTIONS ||
        mod->block_used>mod->block_owner.bytes/sizeof(struct borrowed_block)) return 0;
    const struct ailig_word_region_v1 grants[]={
        {mod->paths,mod->count*sizeof(*mod->paths),1,0},
        {mod->block_owner.base,mod->block_used*sizeof(struct borrowed_block),1,0},
        {NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={mod->count,mod->block_used},
        .regions=grants,.region_count=3,.fuel=64*(mod->count+1),
        .program_action=256,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    if (got.status || got.value!=1) return 0;
    for (unsigned i=0;i<mod->count;i++) mod->paths[i].blocks=borrowed_block_at(mod,&mod->paths[i],0);
    return 1;
}
#else
static struct borrowed_block *borrowed_add_block(struct borrowed_module *mod,struct borrowed_path *p) {
    if (p->count==PATH_FRAME_BLOCKS) return NULL;
    if (p->count==p->capacity) {
        unsigned cap=p->capacity ? 2*p->capacity : 1;
        if (cap>PATH_FRAME_BLOCKS) cap=PATH_FRAME_BLOCKS;
        size_t old=p->capacity*sizeof(*p->blocks),bytes=cap*sizeof(*p->blocks);
        if (bytes-old>PATH_STORAGE_BUDGET-mod->block_bytes) {mod->oom=1;return NULL;}
        struct borrowed_block *blocks=p->capacity ? table_grow(p->blocks,p->capacity,cap,sizeof(*blocks)) :
            table_new(cap,sizeof(*blocks));
        if (!blocks) {mod->oom=1;return NULL;}
        memset((char *)blocks+old,0,bytes-old);
        mod->block_bytes+=bytes-old;
        p->blocks=blocks;p->capacity=cap;
    }
    return &p->blocks[p->count++];
}
#endif
#ifdef AILIG_NATIVE_TEMP
_Static_assert(sizeof(struct borrowed_module)==128 && offsetof(struct borrowed_module,capacity)==68 &&
               PATH_SCHEMA_FUNCTIONS==64 && sizeof(struct m4)<=131072,"workspace ABI");
static int freestanding_workspace(struct ailig_region_v1 *owner,int path,unsigned functions) {
    const struct ailig_word_region_v1 grant={NULL,0,1,1};
    const struct ailig_word_plan_v1 plan={.initial={[9]=path?2:1,[10]=functions,[11]=sizeof(struct m4)},
        .regions=&grant,.region_count=1,.fuel=64,.program_action=192,.step=ailig_graph_main};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,1,ailig_temp_resize,owner,0);
    if (r.status || r.value!=1 || !owner->base) return -2;
    if (!path) return owner->bytes==sizeof(struct m4)?0:-2;
    if (owner->bytes!=sizeof(struct borrowed_module)+functions*sizeof(struct borrowed_path)) return -2;
    return ((struct borrowed_module *)owner->base)->capacity==functions?0:-2;
}
/* Transfer all owners before freeing the module that contains block_owner.
   No path or source-row pointers may be read after this call. */
static void freestanding_release(struct borrowed_module *mod,struct ailig_region_v1 *workspace,
                                 struct ailig_region_v1 *rows,struct ailig_region_v1 *source) {
    struct ailig_region_v1 blocks={0};
    if (mod) {
        blocks=mod->block_owner;
        mod->block_owner=(struct ailig_region_v1){0};
    }
    release_owned_four(rows,source,&blocks,workspace);
}
#else
static void borrowed_release(struct borrowed_module *mod,size_t allocated) {
    if (mod) for (unsigned i=0;i<mod->count;i++)
        temp_release(mod->paths[i].blocks,mod->paths[i].capacity*sizeof(*mod->paths[i].blocks));
    temp_release(mod,allocated);
}
#endif

#ifndef AILIG_NATIVE_TEMP
static unsigned borrowed_tag(const char *name) {
    return !strcmp(name,"ref") ? M4_REF : !strcmp(name,"u64") ? M4_NUM :
        !strcmp(name,"bool") ? M4_BOOL : 0;
}
#endif
#ifdef AILIG_NATIVE_TEMP
static const char memory_type_bank[]="type_sha256\0type\0name\0kind\0target\0u64\0bool\0reference";
static unsigned borrowed_hash_tag(node root,const char *hash) {
    node desc=member(member(root,"interface"),"types");
    if (!array_node(desc) || !desc->ordinal || strlen(hash)!=64) return 0;
    const struct cj_context *ctx=cj_context(desc);
    const struct ailig_word_region_v1 grants[]={{desc,3*(size_t)cj_span(desc),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},
        {memory_type_bank,sizeof memory_type_bank,1,0},{hash,65,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=6,
        .fuel=256+1024*(uint64_t)cj_span(desc),.program_action=193,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,32,ailig_temp_resize,&unused,5);
    return got.status?0:(unsigned)got.value;
}

/* Resolve all parameter tags in one descriptor walk. The machine's output
   is private until every requested hash has been resolved. */
static int borrowed_port_types(node desc,const char hashes[][65],unsigned count,unsigned *tags) {
    if (!array_node(desc) || !desc->ordinal || count<2 || count>PATH_PORTS) return 0;
    const struct cj_context *ctx=cj_context(desc);
    uint32_t pending[PATH_PORTS];
    const struct ailig_word_region_v1 grants[]={{desc,3*(size_t)cj_span(desc),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},
        {memory_type_bank,sizeof memory_type_bank,1,0},{hashes,65*count,1,0},
        {pending,count,4,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=7,
        .fuel=256+2048*(uint64_t)cj_span(desc),.program_action=262,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,64,ailig_temp_resize,&unused,6);
    if (got.status || got.value!=1) return 0;
    memcpy(tags,pending,count*sizeof(*pending));
    return 1;
}
#else
static unsigned borrowed_hash_tag(node root,const char *hash) {
    node desc=member(member(root,"interface"),"types");
    if (!array_node(desc)) return 0;
    for (node d=desc+1;d<cj_end(desc);d=cj_next(d,cj_end(desc))) {
        if (strcmp(str_field(d,"type_sha256"),hash)) continue;
        node t=member(d,"type");
        if (!strcmp(str_field(t,"name"),"u64")) return M4_NUM;
        if (!strcmp(str_field(t,"name"),"bool")) return M4_BOOL;
        if (!strcmp(str_field(t,"kind"),"reference") &&
            !strcmp(str_field(member(t,"target"),"name"),"u64")) return M4_REF;
    }
    return 0;
}
#endif

/* Extract only variable fields; canonical re-encoding checks punctuation,
   declared types and every unused/redundant field. */
#ifndef AILIG_NATIVE_TEMP
static int borrowed_source_edge(struct borrowed_edge *e,const char *line) {
    const char *end=source_char(line,']');
    if (!end) return 0;
    const char *x=line;
    while ((x=source_find(x,"\"source\":\"")) && x<end) {
        if (e->arity==PATH_PORTS || scan_fields(x+10,"%79[^\"]",e->args[e->arity])!=1) return 0;
        e->arity++;
        x+=10;
    }
    const char *target=source_char(end,':');
    return target && scan_fields(target,":\"%63[^\"]",e->target)==1;
}
#endif

#ifdef AILIG_NATIVE_TEMP
_Static_assert(sizeof(struct borrowed_edge)==324 && offsetof(struct borrowed_edge,arity)==304 &&
    offsetof(struct borrowed_edge,args)==64,"memory terminator projection ABI");
static unsigned memory_decode_terminator(node term,char result[80],char condition[80],
                                         struct borrowed_edge edges[2]) {
    if (!term || !term->ordinal) return 0;
    static const char bank[]="kind\0return\0jump\0branch\0value\0source\0condition\0target\0arguments\0true_target\0true_arguments\0false_target\0false_arguments";
    const struct cj_context *ctx=cj_context(term);
    const struct ailig_word_region_v1 grants[]={{term,3*(size_t)cj_span(term),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{bank,sizeof bank,1,0},
        {result,80,1,1},{condition,80,1,1},{edges,2*sizeof(*edges),1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=8,
        .fuel=256+2048*(uint64_t)cj_span(term),.program_action=201,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,128,ailig_temp_resize,&unused,7);
    return !got.status && got.value<=3?(unsigned)got.value:0;
}
static int memory_scalar_return(struct m4 *m,node term) {
    char condition[80]={0};struct borrowed_edge edges[2]={0};
    return memory_decode_terminator(term,m->result,condition,edges)==1;
}
#else
static int borrowed_cir_edge(struct borrowed_edge *e,node args,const char *target) {
    if (!array_node(args) || cj_count(args)>PATH_PORTS ||
        !m4_copy(e->target,64,target)) return 0;
    e->arity=cj_count(args);
    for (unsigned i=0;i<e->arity;i++)
        if (!m4_copy(e->args[i],80,str_field(m4_item(args,i),"source"))) return 0;
    return 1;
}
#endif

#ifdef AILIG_NATIVE_TEMP
static int source_parameters(struct borrowed_block *b,const char *line) {
    size_t n=strlen(line);
    const struct ailig_word_region_v1 regions[]={{line,n,1,0},{b,sizeof(*b),1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={offsetof(struct borrowed_block,name),
        offsetof(struct borrowed_block,m.param),offsetof(struct borrowed_block,tags),
        offsetof(struct borrowed_block,arity),offsetof(struct borrowed_block,m.third)},
        .regions=regions,.region_count=3,.fuel=32*(n+1),.program_action=130,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
#endif

#ifdef AILIG_NATIVE_TEMP
/* The row owner is still private. Publish only after the AILIG schedule
   validates the entire path/block/operation cursor sequence. C binds
   the validated intervals after the plan allocates the full arena. */
_Static_assert(offsetof(struct borrowed_module,boolean)==offsetof(struct borrowed_module,unit)+4,
               "adjacent module flags");
static int borrowed_schedule_rows(struct borrowed_module *mod,const char *data,size_t length,
                                  struct source_row *rows,unsigned count) {
    if (mod->count || mod->block_used || mod->block_owner.base || mod->capacity>PATH_SCHEMA_FUNCTIONS) return 0;
    const struct ailig_word_region_v1 regions[]={{rows,(size_t)count*3,4,1},{NULL,0,1,1},
        {mod->module,sizeof mod->module,1,1},{&mod->unit,2,4,1},{data,length,1,0},
        {mod->paths,mod->capacity*sizeof(*mod->paths),1,1},{&mod->count,1,4,1},{&mod->block_used,1,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={count,mod->capacity,[15]=1},.regions=regions,.region_count=8,
        .fuel=160*((uint64_t)count+1),.program_action=134,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,2,ailig_temp_resize,&mod->block_owner,1);
    if (got.status==3 || (!got.status && got.value==UINT64_MAX)) mod->oom=1;
    return !got.status && got.value==1;
}
static int borrowed_extract(struct borrowed_module *mod,char *data,size_t length,struct source_row *rows,unsigned count) {
    if (!borrowed_schedule_rows(mod,data,length,rows,count) || !borrowed_bind_arena(mod)) return 0;
    for (unsigned row=0;row<count;row++) {
        unsigned request=rows[row].kind,event=request&255;
        if (!event) continue;
        const char *line=data+rows[row].start;
        unsigned f=(request>>8)&255,bi=(request>>16)&255,oi=request>>24;
        if (f>=mod->count) return 0;
        struct borrowed_path *p=&mod->paths[f];
        if (event==SRC_FN) {
            if (!source_header(line,p,sizeof(*p),1,offsetof(struct borrowed_path,name),offsetof(struct borrowed_path,result_tag))) return 0;
            continue;
        }
        if (bi>=p->count) return 0;
        struct borrowed_block *b=&p->blocks[bi];
        if (event==SRC_BLOCK || event==SRC_ENTRY) {
            if (!source_parameters(b,line)) return 0;
            continue;
        }
        if (event==SRC_LET) {
            if (oi>=b->m.count || oi>=M4_MAX) return 0;
            struct m4_op *v=&b->m.ops[oi];
            if (!source_operation(&b->m,v,line,3)) return 0;
        } else if (event==SRC_JUMP || event==SRC_BRANCH || event==SRC_RETURN) {
            if (!oi || oi>3) return 0;
            unsigned decoded=memory_source_terminator(line,rows[row].length,
                oi,b->m.result,b->condition,b->edges);
            if (!decoded) return 0;
            b->count=decoded-1;
        } else return 0;
    }
    return 1;
}
#else
static int borrowed_extract(struct borrowed_module *mod,char *data,size_t length,struct source_row *rows,unsigned count) {
    (void)length;
    struct borrowed_block *b=NULL;
    struct borrowed_path *p=NULL;
    unsigned row=0;
    for (char *line=data;line;row++) {
        char *next=source_next_row(data,line,rows,count,row);
        unsigned event=source_row_kind(line);
        if (event==SRC_MODULE) {
            if (!m4_copy(mod->module,64,line+7)) return 0;
        } else if ((event==SRC_UNIT)) mod->unit=1;
        else if ((event==SRC_BOOL)) mod->boolean=1;
        else if ((event==SRC_FN)) {
            if (p || mod->count==mod->capacity) return 0;
            p=&mod->paths[mod->count++];
            char type[8];
            const char *result=source_find(line,"\"result\":\"");
            if (scan_fields(line,"fn %63s",p->name)!=1 || !result ||
                scan_fields(result+10,"%7[^\"]",type)!=1) return 0;
            p->result_tag=borrowed_tag(type);
        } else if (event==SRC_END) {
            if (b || !p || !p->count) return 0;
            p=NULL;
        }
        else if ((event==SRC_BLOCK || event==SRC_ENTRY)) {
            if (!p || b || !(b=borrowed_add_block(mod,p))) return 0;
            if (scan_fields(line,"block %63s",b->name)!=1) return 0;
            const char *x=line;
            while ((x=source_find(x,"{\"name\":\""))) {
                char type[8];
                if (b->arity==PATH_PORTS ||
                    scan_fields(x,"{\"name\":\"%63[^\"]\",\"type\":\"%7[^\"]",b->m.param[b->arity],type)!=2) return 0;
                b->tags[b->arity++]=borrowed_tag(type);
                x+=9;
            }
            b->m.third=b->arity==3;
        } else if (b && (event==SRC_LET)) {
            if (b->m.count==M4_MAX) return 0;
            struct m4_op *v=&b->m.ops[b->m.count++];
            if (scan_fields(line,"let %63[^:]:%*s = %23s",v->id,v->opcode)!=2) return 0;
            if (!strcmp(v->opcode,"mem.alloc"))
                v->heap=source_find(line,"\"storage\":\"heap\"")!=NULL;
            if (!strcmp(v->opcode,"call.memory")) {
                const char *callee=source_find(line,"\"callee\":\"");
                if (!callee || scan_fields(callee+10,"%63[^\"]",v->callee)!=1) return 0;
            }
            if (!strcmp(v->opcode,"const.value")) {
                const char *literal=source_find(line,"\"literal\":");
                if (!literal) return 0;
                literal+=10;
                if (!m4_number(&literal,&v->value)) return 0;
            } else {
                const char *x=source_find(line,"\"source\":\"");
                if (!x || scan_fields(x+10,"%79[^\"]",v->x)!=1) return 0;
                const char *y=source_find(x+10,"\"source\":\"");
                if (y && scan_fields(y+10,"%79[^\"]",v->y)!=1) return 0;
                const char *z=y ? source_find(y+10,"\"source\":\"") : NULL;
                if (z && scan_fields(z+10,"%79[^\"]",v->z)!=1) return 0;
            }
        } else if (b && (event==SRC_JUMP)) {
            b->count=1;
            if (!borrowed_source_edge(&b->edges[0],line+5)) return 0;
        } else if (b && (event==SRC_BRANCH)) {
            b->count=2;
            const char *f=source_find(line,"\"false_arguments\":[");
            const char *t=source_find(line,"\"true_arguments\":[");
            if (!f || !t || scan_fields(line,"branch {\"condition\":{\"source\":\"%79[^\"]",b->condition)!=1 ||
                !borrowed_source_edge(&b->edges[1],f) || !borrowed_source_edge(&b->edges[0],t)) return 0;
        } else if (b && (event==SRC_RETURN)) {
            if (scan_fields(line,"return {\"value\":{\"source\":\"%79[^\"]",b->m.result)!=1) return 0;
        } else if (b && event==SRC_ENDBLOCK) b=NULL;
        line=next;
    }
    return !b && !p && mod->count==mod->capacity;
}

#endif

#ifdef AILIG_NATIVE_TEMP
_Static_assert(offsetof(struct memory_hierarchy_row,second)==68 &&
    offsetof(struct borrowed_path,name)==64 && offsetof(struct borrowed_block,name)==117120 &&
    offsetof(struct borrowed_block,arity)==117924 && offsetof(struct borrowed_block,m.third)==112984,
    "CIR arena projection ABI");
static int borrowed_cir_arena(struct borrowed_module *mod,const struct memory_hierarchy_row *rows,uint64_t flags) {
    if (mod->count || mod->block_used || mod->block_owner.base || !mod->capacity ||
        mod->capacity>PATH_SCHEMA_FUNCTIONS) return 0;
    const struct ailig_word_region_v1 regions[]={
        {rows,mod->capacity*sizeof(*rows),1,0},{NULL,0,1,1},
        {mod->paths,mod->capacity*sizeof(*mod->paths),1,1},{&mod->count,1,4,1},
        {&mod->block_used,1,4,1},{&mod->unit,2,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={mod->capacity,flags,[15]=2},
        .regions=regions,.region_count=6,.fuel=160*(mod->capacity+1u),
        .program_action=134,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,2,ailig_temp_resize,&mod->block_owner,1);
    if (got.status==3 || (!got.status && got.value==UINT64_MAX)) mod->oom=1;
    return !got.status && got.value==1 && borrowed_bind_arena(mod);
}

static int borrowed_cir_blocks(struct borrowed_path *p,const struct memory_hierarchy_row *rows) {
    const struct ailig_word_region_v1 regions[]={{rows,p->count*sizeof(*rows),1,0},
        {NULL,0,1,1},{p->blocks,p->count*sizeof(*p->blocks),1,1}};
    const struct ailig_word_plan_v1 plan={.initial={p->count,[15]=3},.regions=regions,
        .region_count=3,.fuel=160*(p->count+1u),.program_action=134,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,2,ailig_temp_resize,&unused,1);
    return !got.status && got.value==1;
}
_Static_assert(offsetof(struct borrowed_path,result_tag)==144,"signature result offset");
static int borrowed_cir_results(struct borrowed_module *mod,node funcs,node desc) {
    if (!array_node(funcs) || !array_node(desc) || !funcs->ordinal || !desc->ordinal ||
        cj_context(funcs)!=cj_context(desc) || !mod->count || mod->count>mod->capacity ||
        mod->count>PATH_SCHEMA_FUNCTIONS) return 0;
    static const char bank[]="name\0type_sha256\0type\0result\0kind\0reference\0u64";
    const struct cj_context *ctx=cj_context(funcs);
    uint32_t slots[PATH_SCHEMA_FUNCTIONS+1]={0};
    for (unsigned action=196;action<=197;action++) {
        node array=action==196?funcs:desc;
        const struct ailig_word_region_v1 grants[]={{array,3*(size_t)cj_span(array),8,0},
            {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{bank,sizeof bank,1,0},
            {mod->paths,mod->count*sizeof(*mod->paths),1,action==197},
            {slots,mod->count+1,4,1},{NULL,0,1,1}};
        const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=7,
            .fuel=128+mod->count*(256+1024*(uint64_t)cj_span(array)),
            .program_action=action,.step=memory_cir_step};
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,64,ailig_temp_resize,&unused,6);
        if (got.status || got.value!=mod->count+1u) return 0;
    }
    return 1;
}
static int borrowed_decode_path(struct borrowed_path *p,node desc,
                                node bodies,const struct memory_hierarchy_row *body) {
    node blocks=memory_hierarchy_node(bodies,body->first);
    struct memory_hierarchy_row rows[PATH_FRAME_BLOCKS];
    memset(rows,0,sizeof rows);
    if (!body->second || body->second>PATH_FRAME_BLOCKS ||
        !memory_hierarchy_rows(blocks,rows,PATH_FRAME_BLOCKS,1) || cj_count(blocks)!=body->second) return 0;
    if (p->count!=body->second || !borrowed_cir_blocks(p,rows)) return 0;
#else
static int borrowed_decode_path(struct borrowed_module *mod,struct borrowed_path *p,node root,
                                node body) {
    node blocks=member(body,"blocks");
    if (!array_node(blocks) || !cj_count(blocks) || cj_count(blocks)>PATH_FRAME_BLOCKS ||
        !m4_copy(p->name,64,str_field(body,"function"))) return 0;
#endif
#ifndef AILIG_NATIVE_TEMP
    node api=member(root,"interface"), funcs=member(api,"functions"), desc=member(api,"types");
    if (!array_node(funcs) || !array_node(desc)) return 0;
    const char *hash=NULL;
    for (node f=funcs+1;f<cj_end(funcs);f=cj_next(f,cj_end(funcs)))
        if (!strcmp(str_field(f,"name"),p->name)) hash=str_field(f,"type_sha256");
    if (!hash) return 0;
    for (node d=desc+1;d<cj_end(desc);d=cj_next(d,cj_end(desc))) {
        if (strcmp(str_field(d,"type_sha256"),hash)) continue;
        node result=member(member(d,"type"),"result");
        p->result_tag=!strcmp(str_field(result,"kind"),"reference") ? M4_REF :
            !strcmp(str_field(result,"name"),"u64") ? M4_NUM : 0;
    }
#endif
    if (!p->result_tag) return 0;
#ifdef AILIG_NATIVE_TEMP
    for (unsigned index=0;index<body->second;index++) {
        const struct memory_hierarchy_row *row=&rows[index];
        struct borrowed_block *b=&p->blocks[index];
        node params=memory_hierarchy_node(blocks,row->first),ops=memory_hierarchy_node(blocks,row->second),
             term=memory_hierarchy_node(blocks,row->third);
        if (!params || !ops || !term || row->arity<2) return 0;
#else
    for (node n=blocks+1;n<cj_end(blocks);n=cj_next(n,cj_end(blocks))) {
        struct borrowed_block *b=borrowed_add_block(mod,p);
        if (!b) return 0;
        node params=member(n,"parameters"), ops=member(n,"operations"), term=member(n,"terminator");
        if (!m4_copy(b->name,64,str_field(n,"name")) || !array_node(params) ||
            cj_count(params)<2 || cj_count(params)>PATH_PORTS || !array_node(ops) || cj_count(ops)>M4_MAX) return 0;
        b->arity=cj_count(params); b->m.third=b->arity==3;
#endif
#ifdef AILIG_NATIVE_TEMP
        char hashes[PATH_PORTS][65]={0};
        if (!m4_project_strings(params,(char *)b->m.param,64,PATH_PORTS,5,2) ||
            !m4_project_strings(params,(char *)hashes,65,PATH_PORTS,5,4)) return 0;
        if (!borrowed_port_types(desc,hashes,b->arity,b->tags)) return 0;
#else
        for (unsigned i=0;i<b->arity;i++) {
            node param=m4_item(params,i);
            if (!m4_copy(b->m.param[i],64,str_field(param,"name"))) return 0;
            b->tags[i]=borrowed_hash_tag(root,str_field(param,"type_sha256"));
        }
#endif
#ifdef AILIG_NATIVE_TEMP
        if (!m4_decode_operations(&b->m,ops,4)) return 0;
#else
        for (node op=ops+1;op<cj_end(ops);op=cj_next(op,cj_end(ops))) {
            struct m4_op *v=&b->m.ops[b->m.count++];
            node args=member(op,"inputs");
            if (!array_node(args) || !m4_copy(v->id,64,str_field(op,"id")) ||
                !m4_copy(v->opcode,24,str_field(op,"op"))) return 0;
            if (!strcmp(v->opcode,"mem.alloc"))
                v->heap=!strcmp(str_field(op,"storage"),"heap");
            if (!strcmp(v->opcode,"const.value")) {
                if (cj_count(args)!=1 || !cir_literal(member(m4_item(args,0),"literal"),T_U64,&v->value)) return 0;
            } else {
                if (!m4_copy(v->x,80,str_field(m4_item(args,0),"source"))) return 0;
                if (cj_count(args)>=2 && !m4_copy(v->y,80,str_field(m4_item(args,1),"source"))) return 0;
                if (cj_count(args)>=3 && !m4_copy(v->z,80,str_field(m4_item(args,2),"source"))) return 0;
                if (!strcmp(v->opcode,"call.memory") &&
                    !m4_copy(v->callee,64,str_field(op,"callee"))) return 0;
            }
        }
#endif
#ifdef AILIG_NATIVE_TEMP
        unsigned decoded=memory_decode_terminator(term,b->m.result,b->condition,b->edges);
        if (!decoded) return 0;
        b->count=decoded-1;
#else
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
#endif
    }
    return 1;
}

static int borrowed_decode(struct borrowed_module *mod,node root) {
    node bodies=member(root,"bodies"), desc=member(member(root,"interface"),"types");
    if (!array_node(bodies) || cj_count(bodies)!=mod->capacity || !array_node(desc) ||
        !m4_copy(mod->module,64,str_field(member(root,"interface"),"module"))) return 0;
#ifdef AILIG_NATIVE_TEMP
    uint64_t state[10]={0};
    if (!memory_catalogue(desc,2,state)) return 0;
#else
    for (node d=desc+1;d<cj_end(desc);d=cj_next(d,cj_end(desc))) {
        const char *type=str_field(member(d,"type"),"name");
        if (!strcmp(type,"unit")) mod->unit=1;
        if (!strcmp(type,"bool")) mod->boolean=1;
    }
#endif
#ifdef AILIG_NATIVE_TEMP
    struct memory_hierarchy_row rows[PATH_SCHEMA_FUNCTIONS];
    memset(rows,0,sizeof rows);
    if (!memory_hierarchy_rows(bodies,rows,PATH_SCHEMA_FUNCTIONS,0)) return 0;
    if (!borrowed_cir_arena(mod,rows,state[1]) ||
        !borrowed_cir_results(mod,member(member(root,"interface"),"functions"),desc)) return 0;
    for (unsigned i=0;i<mod->count;i++)
        if (!borrowed_decode_path(&mod->paths[i],desc,bodies,&rows[i])) return 0;
#else
    for (node d=bodies+1;d<cj_end(bodies);d=cj_next(d,cj_end(bodies)))
        if (!borrowed_decode_path(mod,&mod->paths[mod->count++],root,d)) return 0;
#endif
    return 1;
}

#ifndef AILIG_NATIVE_TEMP
static int borrowed_signature(const struct borrowed_path *p) {
    const struct borrowed_block *b=&p->blocks[0];
    return (p->result_tag==M4_NUM || (p->result_tag==M4_REF && strcmp(p->name,"main"))) &&
        b->tags[0]==M4_REF &&
        ((b->arity==2 && (b->tags[1]==M4_REF || b->tags[1]==M4_NUM)) ||
         (b->arity==3 && b->tags[1]==M4_REF && b->tags[2]==M4_NUM));
}

#else
/* Project all signatures from the sealed module before resolving calls. */
struct memory_call_signature { char name[64];uint64_t shape; };
_Static_assert(sizeof(struct memory_call_signature)==72 &&
    offsetof(struct memory_call_signature,shape)==64 &&
    offsetof(struct m4_op,kind)==392 && offsetof(struct m4_op,first)==396 &&
    offsetof(struct m4_op,second)==400 && offsetof(struct m4_op,third)==404 &&
    offsetof(struct m4_op,callee_index)==408 && offsetof(struct m4_op,arg2tag)==412 &&
    offsetof(struct m4_op,result_tag)==416 && offsetof(struct m4_op,argc)==420 &&
    offsetof(struct m4_op,allocation)==424,"borrowed semantic projection ABI");
static uint64_t borrowed_type_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==151) return ailig_module_main(151,a,b);
    if (action==109) return ailig_declaration_body(35,a,b&255,b>>8,c);
    if (action==145) return ailig_module_main(143,a,b);
    if (action==199) return ailig_module_main(199,a,b);
    if (action==300) return ailig_module_main(911,a,b);
    if (action==301) return ailig_declaration_body(53,a,b,0,0);
    if (action==302) return ailig_module_main(919,a,b);
    return ailig_graph_main(action,a,b,c);
}
#ifdef AILIG_NATIVE_TEST_ORACLES
static int borrowed_metadata(struct m4 *m,unsigned f,unsigned functions,
                             const struct memory_call_signature *signatures,uint64_t *metadata) {
    static const char bank[]="const.value\0call.memory\0" MEMORY_BINARY_BANK;
    const struct ailig_word_region_v1 grants[]={{m->ops,m->count*sizeof(*m->ops),1,1},
        {signatures,functions*sizeof(*signatures),1,0},{metadata,2*m->count,8,1},
        {bank,sizeof bank,1,0},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={m->count,f,functions},
        .regions=grants,.region_count=5,.fuel=512*(uint64_t)(m->count+1)*(functions+1),
        .program_action=245,.step=borrowed_type_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,16,ailig_temp_resize,&unused,4);
    return !got.status && got.value==1;
}
static int borrowed_publish_allocations(struct m4 *m,const uint32_t *allocations) {
    const struct ailig_word_region_v1 grants[]={{m->ops,m->count*sizeof(*m->ops),1,1},
        {allocations,m->count,4,0},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={m->count},.regions=grants,.region_count=3,
        .fuel=64*(m->count+1),.program_action=207,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
static int borrowed_type_block(struct borrowed_module *mod,unsigned f,
                               struct borrowed_block *b,uint64_t *types,
                               const struct memory_call_signature *signatures) {
    struct borrowed_path *p=&mod->paths[f];
    struct m4 *m=&b->m;
    uint64_t metadata[2*M4_MAX];
    uint32_t allocations[M4_MAX]={0};
    static const char bank[]="const.value\0call.memory\0" MEMORY_BINARY_BANK;
    const struct ailig_word_region_v1 regions[]={
        {m->param,sizeof m->param,1,0},{m->ops,m->count*sizeof(*m->ops),1,1},
        {signatures,mod->count*sizeof(*signatures),1,0},{metadata,2*m->count,8,1},
        {bank,sizeof bank,1,0},{types,M4_MAX+2+8,8,1},{allocations,m->count,4,1},{NULL,0,1,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={m->count,b->arity,p->unit|(p->boolean<<1),p->allocations,p->heap,f,mod->count},
        .regions=regions,.region_count=8,.fuel=1024*(uint64_t)(m->count+1)*(m->count+mod->count+6),
        .program_action=260,.step=borrowed_type_step
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,128,ailig_temp_resize,&unused,7);
    if (got.status || !got.value) return 0;
    p->allocations=(unsigned)(got.value-1)&255;p->heap=(unsigned)(got.value-1)>>8;
    return 1;
}
#endif
_Static_assert(offsetof(struct m4,param)==64 && offsetof(struct m4,result)==256 &&
    offsetof(struct borrowed_block,condition)==117184 && offsetof(struct borrowed_block,predicate)==117932 &&
    offsetof(struct m4_op,opcode)==64 && offsetof(struct m4_op,callee)==328,
    "path semantics ABI");
_Static_assert(offsetof(struct borrowed_path,frame)==140 && offsetof(struct borrowed_path,storage_base)==156 &&
    offsetof(struct borrowed_path,unit)==132 && offsetof(struct borrowed_path,boolean)==136,
    "module frame ABI");
static int borrowed_module_semantics(struct borrowed_module *mod,
                                     const struct memory_call_signature *signatures) {
    if (!mod->count || mod->count>mod->capacity || mod->count>PATH_SCHEMA_FUNCTIONS ||
        mod->block_used>mod->block_owner.bytes/sizeof(struct borrowed_block)) return 0;
    static const char bank[]="const.value\0call.memory\0" MEMORY_BINARY_BANK;
    uint64_t control[20],metadata[2*M4_MAX],types[M4_MAX+2];
    const struct ailig_word_region_v1 regions[]={
        {control,20,8,1},{mod->block_owner.base,mod->block_used*sizeof(struct borrowed_block),1,1},
        {signatures,mod->count*sizeof(*signatures),1,0},{metadata,2*M4_MAX,8,1},
        {bank,sizeof bank,1,0},{types,M4_MAX+2,8,1},{mod->paths,mod->count*sizeof(*mod->paths),1,1},
        {NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={mod->count,mod->block_used},
        .regions=regions,.region_count=8,.program_action=261,.step=borrowed_type_step,
        .fuel=(uint64_t)mod->block_used*(1024ULL*(M4_MAX+1)*(M4_MAX+mod->count+6)+
            16384ULL*(M4_MAX+PATH_FRAME_BLOCKS+1))};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,128,ailig_temp_resize,&unused,7);
    return !got.status && got.value==1;
}
_Static_assert(sizeof(struct borrowed_block)==117944 && offsetof(struct borrowed_block,name)==117120 &&
    offsetof(struct borrowed_block,edges)==117264 && offsetof(struct borrowed_block,tags)==117912 &&
    offsetof(struct borrowed_block,arity)==117924 && offsetof(struct borrowed_block,count)==117928 &&
    offsetof(struct borrowed_block,base)==117936 && sizeof(struct borrowed_edge)==324 &&
    offsetof(struct borrowed_edge,arity)==304 && offsetof(struct borrowed_edge,target_index)==308 &&
    offsetof(struct borrowed_edge,slots)==312,"borrowed edge row projection ABI");
#ifdef AILIG_NATIVE_TEST_ORACLES
static int borrowed_edge_rows(const struct borrowed_path *p,struct borrowed_edge *e,
                              const uint64_t *types,unsigned count) {
    const struct ailig_word_region_v1 regions[]={{e,sizeof(*e),1,0},
        {p->blocks,p->count*sizeof(*p->blocks),1,0},{types,count,8,0},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={p->count,count},.regions=regions,
        .region_count=4,.fuel=128*(p->count+2),.program_action=215,.step=borrowed_type_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&unused,3);
    if (got.status || !got.value || got.value>p->count) return 0;
    e->target_index=(unsigned)(got.value-1);
    return 1;
}
#endif
#endif

#ifndef AILIG_NATIVE_TEMP
static int borrowed_check_path(struct borrowed_module *mod,unsigned f) {
    struct borrowed_path *p=&mod->paths[f];

    if (!p->count || strcmp(p->blocks[0].name,"entry")) return 0;
    if (!borrowed_signature(p)) return 0;
    unsigned slots=0;
    for (unsigned j=0;j<p->count;j++) {
        struct borrowed_block *b=&p->blocks[j];
        struct m4 *m=&b->m;
        unsigned arity=b->arity;
        if (arity<2 || arity>PATH_PORTS || m->count>M4_MAX-m->third ||
            !m4_valid_name(b->name) || (j && !cj_before(p->blocks[j-1].name,b->name))) return 0;
        uint64_t types[M4_MAX+2]={0};
        for (unsigned i=0;i<arity;i++) {
            if (!m4_valid_name(m->param[i]) || (i && !cj_before(m->param[i-1],m->param[i])) ||
                !b->tags[i] || (b->tags[i]==M4_BOOL && !p->boolean)) return 0;
            if (!slot_store(types,i,b->tags[i])) return 0;
        }
        b->base=slots; slots+=m->count+arity;
        if (slots>510) return 0;
        for (unsigned i=0;i<m->count;i++) {
            struct m4_op *v=&m->ops[i];
            if (!m4_valid_name(v->id) || !strcmp(v->id,"param") ||
                m4_search(m,v->id,strlen(v->id),arity,arity+i)!=M4_MAX+2) return 0;
            if (!strcmp(v->opcode,"const.value")) {
                if (*v->x || *v->y || *v->z || !slot_store(types,i+arity,M4_NUM)) return 0;
                v->kind=M4_CONST;
                continue;
            }
            v->first=m4_find(m,v->x,i);
            v->second=m4_find(m,v->y,i);
            if (v->first>=i+arity || (*v->y && v->second>=i+arity)) return 0;
            unsigned left=ailig_slot_read(types,v->first), right=*v->y ? ailig_slot_read(types,v->second) : 0;
            size_t n=strlen(v->opcode);
            v->kind=n==16 ? (unsigned)ailig_module_main(911,cir_word(v->opcode,8),cir_word(v->opcode+8,8)) :
                n==8 || n==9 ? (unsigned)ailig_declaration_body(53,cir_word(v->opcode,8),(unsigned char)v->opcode[8],0,0) :
                n==6 ? (unsigned)ailig_module_main(919,cir_word(v->opcode,6),n) : 0;
            unsigned binary=memory_binary_kind(v->opcode);
            if (binary) v->kind=binary;
            unsigned result;
            if (!strcmp(v->opcode,"call.memory")) {
                unsigned callee=0;
                while (callee<mod->count && strcmp(v->callee,mod->paths[callee].name)) callee++;
                if (callee==mod->count || callee==f) return 0;
                const struct borrowed_path *target=&mod->paths[callee];
                unsigned second=target->blocks[0].tags[1];
                v->argc=target->blocks[0].arity;
                if (left!=M4_REF || right!=second || (second==M4_REF && v->first==v->second)) return 0;
                if (v->argc==3) {
                    v->third=m4_find(m,v->z,i);
                    if (v->third>=i+arity || ailig_slot_read(types,v->third)!=M4_NUM) return 0;
                } else if (*v->z) return 0;
                v->kind=M4_CALL; v->callee_index=callee; v->arg2tag=second;
                result=v->result_tag=target->result_tag;
            } else if (memory_binary(v->kind)) {
                if (left!=M4_NUM || right!=M4_NUM || *v->z) return 0;
                result=M4_NUM;
            } else if (v->kind>=M4_ADD && v->kind<=M4_GE) {
                if (left!=M4_NUM || right!=M4_NUM || (v->kind!=M4_ADD && !p->boolean)) return 0;
                result=v->kind==M4_ADD ? M4_NUM : M4_BOOL;
            } else if (v->kind==1) {
                if (left!=M4_NUM || right || *v->z || p->allocations==5) return 0;
                if (v->heap) p->heap++;
                v->allocation=p->allocations++;
                result=M4_REF;
            } else if (v->kind==4) {
                if (left!=M4_REF || right || *v->z || !p->unit) return 0;
                result=M4_UNIT;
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
                for (unsigned i=0;i<e->arity;i++) {
                    e->slots[i]=m4_find(m,e->args[i],m->count);
                    if (e->slots[i]>=m->count+arity || ailig_slot_read(types,e->slots[i])!=next->tags[i]) return 0;
                    if (next->tags[i]==M4_REF)
                        for (unsigned q=0;q<i;q++) if (e->slots[q]==e->slots[i]) return 0;
                }
            }
        } else {
            m->ret=m4_find(m,m->result,m->count);
            if (m->ret>=m->count+arity || ailig_slot_read(types,m->ret)!=p->result_tag) return 0;
        }
    }
    /* Native heap ABI v1: one exported (ref,u64) function; heap-only
       allocations and no internal calls. The runtime grant is explicit. */
    if (p->heap && (p->heap!=p->allocations || mod->count!=1 ||
                    p->blocks[0].arity!=2 || p->blocks[0].tags[1]!=M4_NUM ||
                    p->result_tag!=M4_NUM)) return 0;
    p->storage_base=slots; slots+=p->allocations+3*(p->heap!=0);
    if (slots>510) return 0;
    p->frame=(8*slots+7)/16*16+8;
    return p->frame<=4096;
}

#endif

/* A block's distinct input loans are fresh symbolic origins. Propagate
   entry-origin masks separately: this preserves correlation at joins while
   still conservatively summarizing every possible returned argument. */
struct borrowed_state {
    unsigned incoming[PATH_PORTS], owners[PATH_PORTS], live, initialized;
};
_Static_assert(sizeof(struct borrowed_state)==8*sizeof(uint32_t), "loan state ABI");
_Static_assert(offsetof(struct borrowed_state,owners)==3*sizeof(uint32_t) &&
               offsetof(struct borrowed_state,live)==6*sizeof(uint32_t) &&
               offsetof(struct borrowed_state,initialized)==7*sizeof(uint32_t), "loan state offsets");
#ifdef AILIG_NATIVE_TEMP
/* The type-checked descriptors and already-published callee summaries
   are read directly. Plan 73 owns the loan transitions; plan 209 binds
   the resulting single allocation identities without host traversal. */
#ifdef AILIG_NATIVE_TEST_ORACLES
static int borrowed_loan_metadata_rows(const struct borrowed_module *mod,const struct m4 *m,uint64_t *ops) {
    const struct ailig_word_region_v1 grants[]={
        {m->ops,m->count*sizeof(*m->ops),1,0},{mod->paths,mod->count*sizeof(*mod->paths),1,0},
        {ops,3*m->count,8,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={m->count,mod->count,sizeof(*mod->paths),
        offsetof(struct borrowed_path,return_origins)},.regions=grants,.region_count=4,
        .fuel=128*(m->count+1),.program_action=208,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&unused,3);
    return !got.status && got.value==1;
}
static int borrowed_publish_freed(struct m4 *m,const uint64_t *freed,unsigned allocations,unsigned heap) {
    const struct ailig_word_region_v1 grants[]={{m->ops,m->count*sizeof(*m->ops),1,1},
        {freed,m->count,8,0},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={m->count,allocations,heap},
        .regions=grants,.region_count=3,.fuel=64*(m->count+1),.program_action=209,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
#endif

#ifdef AILIG_NATIVE_TEST_ORACLES
static int borrowed_loan_operations(struct borrowed_module *mod,struct borrowed_path *p,
                                    struct borrowed_block *b,uint64_t *slots,unsigned *live) {
    struct m4 *m=&b->m;
    const struct ailig_word_region_v1 grants[]={
        {m->ops,m->count*sizeof(*m->ops),1,1},{mod->paths,mod->count*sizeof(*mod->paths),1,0},
        {slots,b->arity+m->count,8,1},{NULL,0,1,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={m->count,b->arity,*live,mod->count,sizeof(*mod->paths),
            offsetof(struct borrowed_path,return_origins),p->allocations,p->heap},
        .regions=grants,.region_count=4,.fuel=256*(m->count+1),
        .program_action=253,.step=ailig_graph_main
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&unused,3);
    if (r.status || !r.value || r.value>256) return 0;
    *live=(unsigned)(r.value-1);
    return 1;
}
/* Entry parameters and edge/return joins are separate plans over the
   same packed loan slots. The host supplies storage and normalized
   target/slot indices; it does not decide alias or ownership merges. */
static int borrowed_provenance_order_previous(struct borrowed_module *mod,unsigned f,
                                    const uint32_t *order,struct borrowed_state *states) {
    struct borrowed_path *p=&mod->paths[f];
    unsigned returned=0;
    for (unsigned step=0;step<p->count;step++) {
        unsigned j=order[step];
        if (j>=p->count) return 0;
        struct borrowed_block *b=&p->blocks[j];
        struct m4 *m=&b->m;
        uint64_t slots[M4_MAX+2]={0};
        const struct ailig_word_region_v1 entry_grants[3]={
            {states,8*p->count,4,1},{b->tags,b->arity,4,0},{slots,b->arity+m->count,8,1}
        };
        const struct ailig_word_plan_v1 entry={
            .initial={j,b->arity},.regions=entry_grants,.region_count=3,
            .fuel=48*(b->arity+1),.program_action=76,.step=ailig_graph_main
        };
        struct ailig_native_result_v1 r=ailig_word_machine_v1(&entry);
        if (r.status || !r.value || r.value>256) return 0;
        unsigned live=(unsigned)(r.value-1);
        if (!borrowed_loan_operations(mod,p,b,slots,&live)) return 0;
        const struct ailig_word_region_v1 edge_grants[]={
            {p->blocks,p->count*sizeof(*p->blocks),1,0},{slots,b->arity+m->count,8,0},
            {states,8*p->count,4,1},{NULL,0,4,1}
        };
        const struct ailig_word_plan_v1 edge={
            .initial={b->count,live,returned,!b->count && p->result_tag==M4_REF ? m->ret : 512,j,p->count},
            .regions=edge_grants,.region_count=4,.fuel=256*(b->count+1),
            .program_action=252,.step=ailig_graph_main
        };
        struct ailig_region_v1 unused={0};
        r=ailig_word_machine_v3(&edge,8,ailig_temp_resize,&unused,3);
        if (r.status || !r.value || r.value>4) return 0;
        returned=(unsigned)(r.value-1);
    }
    p->return_origins=returned;
    return p->result_tag!=M4_REF || returned!=0;
}
/* One AILIG plan owns all block, entry, operation and edge transitions.
   The C binding supplies disjoint grants only once per function. */
static int borrowed_provenance_run(struct borrowed_module *mod,unsigned f,
                                   const uint32_t *order,struct borrowed_state *states,unsigned derive) {
    struct borrowed_path *p=&mod->paths[f];
    if (!p->count || p->count>PATH_FRAME_BLOCKS) return 0;
    uint64_t slots[M4_MAX+2],control[19+PATH_FRAME_BLOCKS];
    const struct ailig_word_region_v1 grants[]={
        {p->blocks,p->count*sizeof(*p->blocks),1,1},{mod->paths,mod->count*sizeof(*mod->paths),1,0},
        {slots,M4_MAX+2,8,1},{states,8*p->count,4,1},{order,p->count,4,derive},
        {control,19+p->count,8,1},{NULL,0,1,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={p->count,mod->count,sizeof(*mod->paths),offsetof(struct borrowed_path,return_origins),
            p->allocations,p->heap,p->result_tag,p->operation_count,derive},
        .regions=grants,.region_count=7,
        .fuel=1024*(uint64_t)(p->count+1)+256*(uint64_t)(p->operation_count+1),
        .program_action=254,.step=ailig_graph_main
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,64,ailig_temp_resize,&unused,6);
    if (r.status || !r.value || r.value>4) return 0;
    p->return_origins=(unsigned)(r.value-1);
    return 1;
}
static int borrowed_provenance_order(struct borrowed_module *mod,unsigned f,
                                    const uint32_t *order,struct borrowed_state *states) {
    return borrowed_provenance_run(mod,f,order,states,0);
}
#endif
#else
static int borrowed_provenance_order(struct borrowed_module *mod,unsigned f,
                                    const uint32_t *order,struct borrowed_state *states) {
    struct borrowed_path *p=&mod->paths[f];
    states[0].initialized=1;
    for (unsigned i=0;i<p->blocks[0].arity;i++)
        if (p->blocks[0].tags[i]==M4_REF) states[0].incoming[i]=1u<<i;
    unsigned returned=0;
    for (unsigned step=0;step<p->count;step++) {
        unsigned j=order[step];
        if (j>=p->count) return 0;
        struct borrowed_block *b=&p->blocks[j];
        struct m4 *m=&b->m;
        unsigned local[M4_MAX+2]={0}, roots[M4_MAX+2]={0}, owner[M4_MAX+2]={0};
        unsigned live=states[j].live;
        if (!states[j].initialized) return 0;
        for (unsigned i=0;i<b->arity;i++) if (b->tags[i]==M4_REF) {
            local[i]=1u<<i; roots[i]=states[j].incoming[i];
            owner[i]=states[j].owners[i];
            if (!roots[i] || (roots[i]&~(3u|live))) return 0;
        }
        for (unsigned i=0;i<m->count;i++) {
            struct m4_op *v=&m->ops[i];
            unsigned dst=i+b->arity;
            if (v->kind==1) {
                unsigned bit=1u<<(3+v->allocation);
                local[dst]=roots[dst]=owner[dst]=bit;
                live|=bit;
                continue;
            }
            if (v->kind==2 || v->kind==3 || v->kind==4 || v->kind==M4_CALL) {
                if (!roots[v->first] || (roots[v->first]&~(3u|live))) return 0;
            }
            if (v->kind==4) {
                unsigned bit=owner[v->first];
                if (!bit || roots[v->first]!=bit || !(live&bit)) return 0;
                if (p->heap) {
                    unsigned index=0;
                    while (index<p->allocations && bit!=(1u<<(3+index))) index++;
                    if (index==p->allocations) return 0;
                    v->allocation=index;
                }
                live&=~bit;
            }
            if (v->kind!=M4_CALL) continue;
            if (v->arg2tag==M4_REF && (!roots[v->second] || (roots[v->second]&~(3u|live)))) return 0;
            unsigned left=local[v->first], right=v->arg2tag==M4_REF ? local[v->second] : 0;
            if (!left || (v->arg2tag==M4_REF && (!right || (left&right)))) return 0;
            if (v->result_tag==M4_REF) {
                unsigned mask=mod->paths[v->callee_index].return_origins;
                unsigned rhs=v->arg2tag==M4_REF ? roots[v->second] : 0;
                local[i+b->arity]=(unsigned)ailig_module_main(927,mask,left|(right<<8));
                roots[i+b->arity]=(unsigned)ailig_module_main(927,mask,roots[v->first]|(rhs<<8));
                if (!local[i+b->arity] || !roots[i+b->arity]) return 0;
            }
        }
        for (unsigned k=0;k<b->count;k++) {
            const struct borrowed_edge *e=&b->edges[k];
            const struct borrowed_block *next=&p->blocks[e->target_index];
            unsigned seen=0, carried=0, target=e->target_index;
            if (states[target].initialized && states[target].live!=live) return 0;
            for (unsigned i=0;i<e->arity;i++) if (next->tags[i]==M4_REF) {
                unsigned slot=e->slots[i], mask=local[slot];
                if (!mask || (seen&mask) || (roots[slot]&~(3u|live))) return 0;
                if (states[target].initialized && states[target].owners[i]!=owner[slot]) return 0;
                seen|=mask; carried|=owner[slot];
                states[target].owners[i]=owner[slot];
                states[target].incoming[i]|=roots[slot];
            }
            if (carried!=live) return 0;
            states[target].live=live; states[target].initialized=1;
        }
        if (!b->count && live) return 0;
        if (!b->count && p->result_tag==M4_REF) {
            if (!roots[m->ret] || (roots[m->ret]&~3u)) return 0;
            returned|=roots[m->ret];
        }
    }
    p->return_origins=returned;
    return p->result_tag!=M4_REF || returned!=0;
}

#endif

/* CSR grants are exact to actual graph extent. The AILIG schedule
   owns graph ordering; the effect adapter applies provenance in that order.
   This uses O(vertices + edges) space instead of a quadratic bit matrix. */
#ifdef AILIG_NATIVE_TEMP
_Static_assert(sizeof(struct borrowed_block)==117944 &&
    offsetof(struct borrowed_block,m.ops)==336 &&
    offsetof(struct borrowed_block,m.count)==112976 && offsetof(struct borrowed_block,m.ret)==112980 &&
    sizeof(struct m4_op)==440 && offsetof(struct m4_op,kind)==392 &&
    offsetof(struct m4_op,callee_index)==408,"borrowed path repeat ABI");
#ifdef AILIG_NATIVE_TEST_ORACLES
static int borrowed_path_call_edges(const struct borrowed_path *p,unsigned functions,
                                    uint32_t *edges,size_t bound,int emit,size_t *count) {
    const struct ailig_word_region_v1 regions[]={
        {p->blocks,p->count*sizeof(*p->blocks),1,0},{edges,bound,4,1},{NULL,0,4,1}
    };
    const struct ailig_word_plan_v1 plan={.initial={p->count,functions,p->operation_count,emit},
        .regions=regions,.region_count=3,.fuel=128+64*(uint64_t)(p->count+p->operation_count+1),
        .program_action=251,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    if (got.status || !got.value || got.value>p->operation_count+1) return 0;
    *count=(size_t)(got.value-1);
    return !emit || *count==bound;
}
static int borrowed_module_call_edges(const struct borrowed_module *mod,uint32_t *rows,
                                      uint32_t *edges,size_t bound,int emit,size_t *count) {
    if (!mod->count || mod->count>PATH_SCHEMA_FUNCTIONS || mod->block_used>1137 ||
        mod->block_used>mod->block_owner.bytes/sizeof(struct borrowed_block)) return 0;
    const struct ailig_word_region_v1 grants[]={
        {mod->paths,mod->count*sizeof(*mod->paths),1,0},
        {mod->block_owner.base,mod->block_used*sizeof(struct borrowed_block),1,0},
        {rows,mod->count+1,4,1},{edges,bound,4,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={mod->count,mod->block_used,emit},
        .regions=grants,.region_count=5,.fuel=128+64*(mod->count+mod->block_used+PATH_SCHEMA_OPS),
        .program_action=257,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,16,ailig_temp_resize,&unused,4);
    if (got.status || !got.value || got.value>PATH_SCHEMA_OPS+1) return 0;
    *count=(size_t)(got.value-1);
    return !emit || *count==bound;
}

#endif

_Static_assert(offsetof(struct borrowed_path,result_tag)==144 &&
    offsetof(struct borrowed_path,return_origins)==148 && offsetof(struct borrowed_path,allocations)==152 &&
    offsetof(struct borrowed_path,heap)==160 && offsetof(struct borrowed_path,operation_count)==180 &&
    PATH_SCHEMA_OPS==10000 && PATH_SCHEMA_FUNCTIONS==64 && PATH_FRAME_BLOCKS==255,
    "module provenance ABI");
static int borrowed_module_provenance(struct borrowed_module *mod) {
    if (!mod->count || mod->count>mod->capacity || mod->count>PATH_SCHEMA_FUNCTIONS ||
        mod->block_used>mod->block_owner.bytes/sizeof(struct borrowed_block)) return -1;
    uint64_t slots[M4_MAX+2],control[344];
    uint32_t states[8*PATH_FRAME_BLOCKS],order[PATH_FRAME_BLOCKS],edges[PATH_SCHEMA_OPS];
    const struct ailig_word_region_v1 grants[]={
        {mod->block_owner.base,mod->block_used*sizeof(struct borrowed_block),1,1},
        {mod->paths,mod->count*sizeof(*mod->paths),1,1},{slots,M4_MAX+2,8,1},
        {states,8*PATH_FRAME_BLOCKS,4,1},{order,PATH_FRAME_BLOCKS,4,1},
        {control,344,8,1},{edges,PATH_SCHEMA_OPS,4,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={mod->count,mod->block_used},
        .regions=grants,.region_count=8,.program_action=258,.step=ailig_graph_main,
        .fuel=2048*(uint64_t)(mod->block_used+mod->count+1)+512*PATH_SCHEMA_OPS};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,128,ailig_temp_resize,&unused,7);
    return !r.status && r.value==1 ? 0 : -1;
}
#else
static int borrowed_provenance(struct borrowed_module *mod,unsigned f) {
    struct borrowed_path *p=&mod->paths[f];
    size_t n=p->count;
    size_t m=0;
    for (size_t j=0;j<n;j++) m+=p->blocks[j].count;
    uint32_t *offsets=table_new(n+1,sizeof(*offsets));
    uint32_t *edges=m ? table_new(m,sizeof(*edges)) : NULL;
    uint32_t *order=table_new(n,sizeof(*order));
    struct borrowed_state *states=table_new(n,sizeof(*states));
    int rc=-2;
    if (!offsets || (m && !edges) || !order || !states) goto done;
    size_t at=0;
    for (size_t j=0;j<n;j++) {
        offsets[j]=(uint32_t)at;
        for (unsigned k=0;k<p->blocks[j].count;k++)
            edges[at++]=p->blocks[j].edges[k].target_index;
    }
    offsets[n]=(uint32_t)at;
    rc=graph_schedule(n,offsets,m,edges,0,order);
    if (!rc && !borrowed_provenance_order(mod,f,order,states)) rc=-1;
done:
    temp_release(states,n*sizeof(*states));
    temp_release(order,n*sizeof(*order));
    temp_release(edges,m*sizeof(*edges));
    temp_release(offsets,(n+1)*sizeof(*offsets));
    return rc;
}
#endif
#ifdef AILIG_NATIVE_TEMP
static uint64_t borrowed_signature_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==145) return ailig_module_main(143,a,b);
    if (action==151) return ailig_module_main(151,a,b);
    return ailig_graph_main(action,a,b,c);
}
static int borrowed_module_signatures(struct borrowed_module *mod,struct memory_call_signature *out) {
    if (!mod->count || mod->count>PATH_SCHEMA_FUNCTIONS || mod->count>mod->capacity ||
        mod->block_used>mod->block_owner.bytes/sizeof(struct borrowed_block)) return 0;
    const struct ailig_word_region_v1 grants[]={{mod->paths,mod->count*sizeof(*mod->paths),1,1},
        {mod->block_owner.base,mod->block_used*sizeof(struct borrowed_block),1,0},
        {out,mod->count*sizeof(*out),1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={mod->count,mod->block_used,mod->unit,mod->boolean},
        .regions=grants,.region_count=4,.program_action=259,.step=borrowed_signature_step,
        .fuel=2048*(uint64_t)(mod->count+1)};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&unused,3);
    if (r.status || !r.value || r.value>mod->count) return 0;
    mod->entry=(unsigned)r.value-1;
    return 1;
}
#endif
static int borrowed_check(struct borrowed_module *mod) {
    if (!identifier(mod->module) || !mod->count) return -1;
#ifdef AILIG_NATIVE_TEMP
    struct memory_call_signature signatures[PATH_SCHEMA_FUNCTIONS];
    if (!borrowed_module_signatures(mod,signatures)) return -1;
    if (!borrowed_module_semantics(mod,signatures)) return -1;
    return borrowed_module_provenance(mod);
#else
    unsigned main_count=0;
    for (unsigned i=0;i<mod->count;i++) {
        struct borrowed_path *p=&mod->paths[i];
        if (!m4_valid_name(p->name) || (i && !cj_before(mod->paths[i-1].name,p->name)) ||
            !p->count || !borrowed_signature(p)) return -1;
        if (!strcmp(p->name,"main")) {mod->entry=i; main_count++;}
        p->unit=mod->unit; p->boolean=mod->boolean;
    }
    if (main_count!=1) return -1;
    size_t n=mod->count,m=0,blocks=0,ops=0;
    for (size_t i=0;i<n;i++) {
        if (!borrowed_check_path(mod,i)) return -1;
        const struct borrowed_path *p=&mod->paths[i];
        blocks+=p->count;
        if (blocks>PATH_SCHEMA_BLOCKS) return -1;
        for (unsigned j=0;j<p->count;j++) {
            ops+=p->blocks[j].m.count;
            if (ops>PATH_SCHEMA_OPS) return -1;
            for (unsigned k=0;k<p->blocks[j].m.count;k++)
                if (p->blocks[j].m.ops[k].kind==M4_CALL) m++;
        }
    }
    uint32_t *offsets=table_new(n+1,sizeof(*offsets));
    uint32_t *edges=m ? table_new(m,sizeof(*edges)) : NULL;
    uint32_t *order=table_new(n,sizeof(*order));
    int rc=-2;
    if (!offsets || (m && !edges) || !order) goto done;
    size_t at=0;
    for (size_t i=0;i<n;i++) {
        const struct borrowed_path *p=&mod->paths[i];
        offsets[i]=(uint32_t)at;
        for (unsigned j=0;j<p->count;j++)
            for (unsigned k=0;k<p->blocks[j].m.count;k++)
                if (p->blocks[j].m.ops[k].kind==M4_CALL)
                    edges[at++]=p->blocks[j].m.ops[k].callee_index;
    }
    offsets[n]=(uint32_t)at;
    rc=graph_schedule(n,offsets,m,edges,1,order);
    if (rc) goto done;
    while (n) {
        rc=borrowed_provenance(mod,order[--n]);
        if (rc) break;
    }
done:
    temp_release(order,mod->count*sizeof(*order));
    temp_release(edges,m*sizeof(*edges));
    temp_release(offsets,(mod->count+1)*sizeof(*offsets));
    return rc;
#endif
}

#ifndef AILIG_NATIVE_TEMP
static void borrowed_encode_args(struct json_buf *body,const struct borrowed_path *p,
                                 const struct borrowed_edge *e,int source,char hashes[][65]) {
    for (unsigned i=0;i<e->arity;i++) {
        unsigned t=p->blocks[e->target_index].tags[i];
        if (i) emit_fnode(body,29);
        emit_fnode(body,98,e->args[i],source ? "type" : "type_sha256",source ? m4_types[t] : hashes[t]);
    }
}

#else
/* One schedule per path. Each row needs at most 32 requests including
   its cursor, optional header, three parameters, two three-port edges
   and the final trailer (29 requests at most in CIR, 26 in source). */
static void borrowed_encode_schedule(struct json_buf *body,const struct borrowed_path *p,
                                     int source,int entry,char hashes[][65],const struct json_buf *api) {
    uint32_t requests[PATH_FRAME_BLOCKS*32];
    if (!p->count || p->count>PATH_FRAME_BLOCKS || !p->blocks) {body->error=-2;return;}
    const struct ailig_word_region_v1 grants[]={
        {p->blocks,p->count*sizeof(*p->blocks),1,0},{requests,p->count*32,4,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={!!source},.regions=grants,.region_count=3,
        .fuel=64+512*(uint64_t)p->count,.program_action=263,.step=ailig_graph_main
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    if (r.status || r.value<2 || r.value>p->count*32+1) {body->error=-2;return;}
    const char *key=source ? "type" : "type_sha256";
    const struct borrowed_block *b=NULL;
    unsigned next=0;
    size_t insert=0;
    char digest[65];
    for (size_t k=0;k<r.value-1 && !body->error;k++) {
        unsigned code=requests[k]&255,i=(requests[k]>>8)&65535,edge=requests[k]>>24;
        if (code==20) {
            if (i!=next || i>=p->count) {body->error=-2;return;}
            b=&p->blocks[next++];
            continue;
        }
        if (!b || edge>1) {body->error=-2;return;}
        const struct m4 *m=&b->m;
        const struct borrowed_edge *e=&b->edges[edge];
        switch(code) {
        case 23:
            if (!source || next!=p->count || k+2!=r.value) {body->error=-2;return;}
            emit_fnode(body,108);
            return;
        case 24:
            if (source || next!=p->count || k+8!=r.value) {body->error=-2;return;}
            emit_fnode(body,122);break;
        case 25: insert=body->len;emit_fragment(body,10);break;
        case 26: emit_fnode(body,78,p->name);break;
        case 27: emit_fragment(body,12);break;
        case 28: append_json(body,api);break;
        case 29: emit_fragment(body,13);break;
        case 30:
            if (source || !insert || next!=p->count || k+2!=r.value) {body->error=-2;return;}
            seal(body,insert,HASH_BODY,digest);
            return;
        case 21: case 22: {
            const char *exported=entry ? "true" : "false";
            if (code==22) emit_fnode(body,142,p->name,exported,m4_types[p->result_tag]);
            else emit_fnode(body,141,p->name,exported,m4_types[b->tags[1]],m4_types[p->result_tag]);
            break;
        }
        case 1: emit_fnode(body,91,b->name);break;
        case 2:
            if (i>=b->arity) {body->error=-2;return;}
            emit_fnode(body,92,m->param[i],m4_types[b->tags[i]]);break;
        case 3: emit_fnode(body,65);break;
        case 4: emit_fnode(body,13);break;
        case 5: emit_fnode(body,29);emit_fnode(body,93,b->name);break;
        case 6: m4_encode_ops(body,m,source,hashes,"u64");break;
        case 7: emit_fnode(body,52);break;
        case 8:
            if (i>=b->arity) {body->error=-2;return;}
            emit_fnode(body,51,i ? "," : "",m->param[i],hashes[b->tags[i]]);break;
        case 9: emit_fnode(body,source ? 110 : 121);break;
        case 10: emit_fnode(body,98,b->condition,key,source ? "bool" : hashes[M4_BOOL]);break;
        case 11: emit_fnode(body,112);break;
        case 12: {
            if (edge>=b->count || i>=e->arity || e->target_index>=p->count) {body->error=-2;return;}
            unsigned t=p->blocks[e->target_index].tags[i];
            emit_fnode(body,98,e->args[i],key,source ? m4_types[t] : hashes[t]);break;
        }
        case 13: emit_fnode(body,source ? 113 : 114,e->target);break;
        case 14: emit_fnode(body,source ? 115 : 116,e->target);break;
        case 15: emit_fnode(body,source ? 94 : 96);break;
        case 16: emit_fnode(body,source ? 95 : 97,e->target);break;
        case 17:
            if (source) emit_fnode(body,143,m->result,m4_types[p->result_tag]);
            else emit_fnode(body,118,m->result,hashes[p->result_tag]);
            break;
        case 19: emit_fnode(body,29);break;
        default: body->error=-2;return;
        }
    }
    if (!body->error) body->error=-2; /* Missing terminal request. */
}
#endif

static void borrowed_encode_path(struct json_buf *out,const struct borrowed_path *p,int entry,int source,char hashes[][65],const struct json_buf *api) {
    struct json_buf body={0};
#ifdef AILIG_NATIVE_TEMP
    borrowed_encode_schedule(&body,p,source,entry,hashes,api);
#else
    const unsigned second=p->blocks[0].tags[1];
    if (source) {
        const char *exported=entry ? "true" : "false";
        if (p->blocks[0].arity==3) emit_fnode(&body,142,p->name,exported,m4_types[p->result_tag]);
        else emit_fnode(&body,141,p->name,exported,m4_types[second],m4_types[p->result_tag]);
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
        } else if (source) emit_fnode(&body,143,m->result,m4_types[p->result_tag]);
        else emit_fnode(&body,118,m->result,hashes[p->result_tag]);
    }
    if (source) emit_fnode(&body,108);
    else {
        emit_fnode(&body,122);
        size_t insert=body.len;
        emit_fragment(&body,10);
        emit_fnode(&body,78,p->name);
        emit_fragment(&body,12);
        append_json(&body,api);
        emit_fragment(&body,13);
        char digest[65];
        seal(&body,insert,HASH_BODY,digest);
    }
#endif
    append_json(out,&body);
    discard_json(&body);
}

#ifdef AILIG_NATIVE_TEMP
/* The signature plan assigns unique descriptor ordinals and export flags.
   The adapter only builds/hash-seals each requested descriptor. */
static void borrowed_interface(struct json_buf *api,const struct borrowed_module *mod,char hashes[][65]) {
    uint32_t meta[PATH_SCHEMA_FUNCTIONS],descriptors[10],functions[PATH_SCHEMA_FUNCTIONS],map[6]={0};
    struct cir_type types[10]={0};
    const struct cir_type *sorted[10];
    for (unsigned i=0;i<mod->count;i++) {
        const struct borrowed_path *p=&mod->paths[i];
        meta[i]=p->blocks[0].arity|(p->blocks[0].tags[1]<<8)|(p->result_tag<<16);
    }
    const struct ailig_word_region_v1 regions[]={{meta,mod->count,4,0},
        {descriptors,10,4,1},{functions,mod->count,4,1},{map,6,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={mod->count,mod->unit|(mod->boolean<<1),mod->entry},
        .regions=regions,.region_count=4,.fuel=128*(mod->count+1),
        .program_action=117,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&plan);
    if (got.status || got.value<3 || got.value>11) {api->error=-2;return;}
    unsigned count=(unsigned)got.value-1;
    const char *const primitive[]={NULL,M4_U,M4_R,M4_V,NULL,NULL,NULL,M4_B};
    for (unsigned i=0;i<count;i++) {
        unsigned d=descriptors[i];
        struct cir_type *t=&types[i];
        sorted[i]=t;type_begin(&t->json,DOC_MEMORY);
        if (d<8 && primitive[d]) {
            emit_fnode(&t->json,78,primitive[d]);
            type_end(t);memcpy(hashes[d],t->hash,65);
        } else if (d>=8 && d<14) {
            unsigned shape=(d-8)/2,returns=(d-8)%2;
            const char *result=returns ? M4_R : M4_U;
            if (shape==2) emit_fnode(&t->json,140,M4_R,M4_R,M4_U,result);
            else emit_fnode(&t->json,79,M4_R,shape==1 ? M4_R : M4_U,result);
            type_end(t);
        } else {api->error=-2;goto done;}
        if (t->json.error) {api->error=t->json.error;goto done;}
    }
    emit_fnode(api,124);
    for (unsigned i=0;i<mod->count;i++) {
        unsigned slot=functions[i]&255;
        if (slot>=count || (functions[i]>>8)>1) {api->error=-2;goto done;}
        emit_fnode(api,125,i ? "," : "",functions[i]>>8 ? "true" : "false",mod->paths[i].name,types[slot].hash);
    }
    emit_fnode(api,126,mod->module);
    finish_interface(api,DOC_MEMORY,sorted,count);
done:
    for (unsigned i=0;i<count;i++) discard_json(&types[i].json);
}
#endif

static void borrowed_encode(struct json_buf *out,const struct borrowed_module *mod,int source) {
    char hashes[8][65]={{0}};
    struct json_buf api={0};
    if (source) {
        emit_fnode(out,73,mod->module);
        if (mod->boolean) emit_fnode(out,109);
        emit_fnode(out,70);
        if (mod->unit) emit_fnode(out,69);
    } else {
#ifdef AILIG_NATIVE_TEMP
        borrowed_interface(&api,mod,hashes);
#else
        struct cir_type types[10]={0};
        const struct cir_type *sorted[10];
        struct cir_type *signatures[3][2]={{0}};
        unsigned count=0;
        const unsigned tags[]={M4_NUM,M4_REF,M4_UNIT,M4_BOOL};
        const char *descriptors[]={M4_U,M4_R,M4_V,M4_B};
        for (unsigned i=0;i<4;i++) {
            if ((tags[i]==M4_UNIT && !mod->unit) || (tags[i]==M4_BOOL && !mod->boolean)) continue;
            struct cir_type *t=&types[count];
            sorted[count++]=t;
            type_begin(&t->json,DOC_MEMORY);
            emit_fnode(&t->json,78,descriptors[i]);
            type_end(t); memcpy(hashes[tags[i]],t->hash,65);
        }
        emit_fnode(&api,124);
        for (unsigned i=0;i<mod->count;i++) {
            const struct borrowed_path *p=&mod->paths[i];
            unsigned shape=p->blocks[0].arity==3 ? 2 : p->blocks[0].tags[1]==M4_REF;
            unsigned returns=p->result_tag==M4_REF;
            struct cir_type *t=signatures[shape][returns];
            if (!t) {
                t=signatures[shape][returns]=&types[count];
                sorted[count++]=t;
                type_begin(&t->json,DOC_MEMORY);
                const char *result=returns ? M4_R : M4_U;
                if (shape==2) emit_fnode(&t->json,140,M4_R,M4_R,M4_U,result);
                else emit_fnode(&t->json,79,M4_R,shape==1 ? M4_R : M4_U,result);
                type_end(t);
            }
            emit_fnode(&api,125,i ? "," : "", i==mod->entry ? "true" : "false",p->name,t->hash);
        }
        emit_fnode(&api,126,mod->module);
        finish_interface(&api,DOC_MEMORY,sorted,count);
        for (unsigned i=0;i<count;i++) discard_json(&types[i].json);
#endif
        emit_fnode(out,8);
    }
    for (unsigned i=0;i<mod->count;i++) {
        if (i && !source) emit_fnode(out,29);
        borrowed_encode_path(out,&mod->paths[i],i==mod->entry,source,hashes,&api);
    }
    if (!source) finish_document(out,DOC_MEMORY,NULL,&api);
    discard_json(&api);
}

#ifndef AILIG_NATIVE_TEMP
static void borrowed_emit_edge(struct json_buf *out,const struct borrowed_path *p,
                                const struct borrowed_block *b,const struct borrowed_edge *e,const char *symbol) {
    for (unsigned i=0;i<e->arity;i++)
        emit_fnode(out,104,8*(b->base+e->slots[i]),8*(p->blocks[e->target_index].base+i));
    emit_fnode(out,134,symbol,e->target_index);
}

#endif

static void borrowed_symbol(char *symbol,size_t cap,const struct borrowed_module *mod,unsigned i) {
    if (i==mod->entry) m4_copy(symbol,cap,mod->paths[i].heap ? "ailig_entry_heap_v1" : "ailig_entry");
    else render_fnode(symbol,cap,138,i);
}

#ifdef AILIG_NATIVE_TEMP
/* AILIG selects operation requests, expands heap-cell checks, and
   schedules exact edge transfers. The C adapter binds those requests
   to existing typed text fragments and symbol grants, not op semantics. */
static void borrowed_asm_operations(struct json_buf *out,const struct borrowed_module *mod,
                                    const struct borrowed_path *p,const struct borrowed_block *b,
                                    unsigned grant) {
    const struct m4 *m=&b->m;
    uint64_t requests[10*M4_MAX];
    const struct ailig_word_region_v1 regions[]={
        {(void *)m->ops,m->count*sizeof(*m->ops),1,0},{requests,10*m->count,8,1},{NULL,0,1,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={m->count,p->heap!=0,p->allocations},.regions=regions,.region_count=3,
        .fuel=160*(m->count+1),.program_action=247,.step=ailig_graph_main
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,4,ailig_temp_resize,&unused,2);
    if (r.status || !r.value || r.value>10*m->count+1) {out->error=-2;return;}
    for (size_t i=0;i<r.value-1 && !out->error;i++) {
        unsigned code=requests[i]&255,index=(requests[i]>>8)&65535,extra=requests[i]>>24;
        if (index>=m->count) {out->error=-2;return;}
        const struct m4_op *v=&m->ops[index];
        unsigned first=8*(b->base+v->first),second=8*(b->base+v->second),dst=8*(b->base+index+b->arity);
        unsigned storage=8*(p->storage_base+v->allocation);
        switch (code) {
        case 1: case 2: {
            char callee[32];
            borrowed_symbol(callee,sizeof callee,mod,v->callee_index);
            if (code==2) emit_fnode(out,145,first,second,8*(b->base+v->third),callee,dst);
            else emit_fnode(out,135,first,second,callee,dst);
            break;
        }
        case 3: emit_fnode(out,37,(unsigned long long)v->value,dst);break;
        case 4: emit_fnode(out,44,first);break;
        case 5: emit_amd64(out,5,"addq",second);break;
        case 6: emit_amd64(out,5,"cmpq",second);break;
        case 8: emit_amd64(out,19,"movzbl");break;
        case 9: emit_fnode(out,40,dst);break;
        case 10: emit_fnode(out,45,first);break;
        case 11: emit_fnode(out,44,second);break;
        case 12: emit_fnode(out,39);break;
        case 13: emit_fnode(out,38);break;
        case 14: emit_fnode(out,40,storage);break;
        case 15: emit_fnode(out,36,storage);break;
        case 16: emit_fnode(out,159,grant,grant+8);break;
        case 18:
            if (extra>=p->allocations) {out->error=-2;return;}
            emit_fnode(out,160,8*(p->storage_base+extra));break;
        case 19: emit_fnode(out,161);break;
        case 20: emit_fnode(out,162,grant,first,grant+16);break;
        case 21: emit_fnode(out,158,storage);break;
        case 27: case 28: case 29: case 30: case 31:
            emit_amd64(out,5,memory_binary_mnemonics[code-27],second);break;
        case 22: case 23: case 24: case 25: case 26: {
            static const char *const cc[]={"sete","setb","setbe","seta","setae"};
            emit_amd64(out,18,cc[code-22]);break;
        }
        default: out->error=-2;return;
        }
    }
}
static void borrowed_asm_terminator(struct json_buf *out,const struct borrowed_path *p,
                                    const struct borrowed_block *b,const char *symbol,unsigned j) {
    uint32_t requests[30];
    const struct ailig_word_region_v1 regions[]={
        {b->edges,b->count*sizeof(*b->edges),1,0},{requests,30,4,1},
        {p->blocks,p->count*sizeof(*p->blocks),1,0},{NULL,0,1,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={b->count,b->base,b->predicate,b->m.ret},.regions=regions,.region_count=4,
        .fuel=512,.program_action=216,.step=ailig_graph_main
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&unused,3);
    if (r.status || !r.value || r.value>31 || (r.value-1)%3) {out->error=-2;return;}
    for (size_t i=0;i<r.value-1 && !out->error;i+=3) {
        unsigned a=requests[i+1],d=requests[i+2];
        switch (requests[i]) {
        case 1: emit_amd64(out,28,a,symbol,j);break;
        case 2: emit_fnode(out,104,a,d);break;
        case 3: emit_fnode(out,134,symbol,a);break;
        case 4: emit_amd64(out,29,symbol,j);break;
        case 5: emit_fnode(out,119,a,p->frame);break;
        default: out->error=-2;return;
        }
    }
}
#endif

static void borrowed_assembly_path(struct json_buf *out,const struct borrowed_module *mod,unsigned f) {
    const struct borrowed_path *p=&mod->paths[f];
    char symbol[32];
    borrowed_symbol(symbol,sizeof symbol,mod,f);
    if (p->heap) emit_fnode(out,156,p->frame);
    else if (f==mod->entry) emit_fnode(out,49,p->frame);
    else emit_fnode(out,130,symbol,symbol,p->frame);
    const char *regs[]={"rdi","rsi"};
    for (unsigned i=0;i<2;i++) if (p->blocks[0].tags[i]==M4_REF)
        emit_fnode(out,131,regs[i],regs[i],symbol,regs[i],symbol,regs[i],symbol);
    if (p->blocks[0].tags[1]==M4_REF) emit_fnode(out,132,symbol);
    emit_fnode(out,47);
    if (p->blocks[0].arity==3) emit_fnode(out,46);
    unsigned grant=8*(p->storage_base+p->allocations);
    if (p->heap) {
        emit_fnode(out,157,grant,grant+8,grant+16);
        for (unsigned i=0;i<p->allocations;i++) emit_fnode(out,158,8*(p->storage_base+i));
    }
    for (unsigned j=0;j<p->count;j++) {
        const struct borrowed_block *b=&p->blocks[j];
#ifdef AILIG_NATIVE_TEMP
        emit_fnode(out,133,symbol,j);
        borrowed_asm_operations(out,mod,p,b,grant);
        borrowed_asm_terminator(out,p,b,symbol,j);
#else
        const struct m4 *m=&b->m;
        emit_fnode(out,133,symbol,j);
        for (unsigned i=0;i<m->count;i++) {
            const struct m4_op *v=&m->ops[i];
            unsigned first=8*(b->base+v->first), second=8*(b->base+v->second), dst=8*(b->base+i+b->arity);
            if (v->kind==M4_CALL) {
                char callee[32];
                borrowed_symbol(callee,sizeof callee,mod,v->callee_index);
                if (v->argc==3) emit_fnode(out,145,first,second,8*(b->base+v->third),callee,dst);
                else emit_fnode(out,135,first,second,callee,dst);
            } else if (v->kind==M4_CONST) {
                emit_fnode(out,37,(unsigned long long)v->value,dst);
            } else if ((v->kind>=M4_ADD && v->kind<=M4_GE) || memory_binary(v->kind)) {
                emit_fnode(out,44,first);
                if (memory_binary(v->kind)) emit_amd64(out,5,memory_binary_mnemonics[v->kind-M4_SUB],second);
                else if (v->kind==M4_ADD) emit_amd64(out,5,"addq",second);
                else {
                    static const char *const cc[]={"sete","setb","setbe","seta","setae"};
                    emit_amd64(out,5,"cmpq",second);
                    emit_amd64(out,18,cc[v->kind-M4_EQ]);
                    emit_amd64(out,19,"movzbl");
                }
                emit_fnode(out,40,dst);
            } else if (v->kind==1) {
                unsigned storage=8*(p->storage_base+v->allocation);
                if (p->heap) {
                    emit_fnode(out,159,grant,grant+8);
                    for (unsigned k=0;k<p->allocations;k++) emit_fnode(out,160,8*(p->storage_base+k));
                    emit_fnode(out,40,storage); emit_fnode(out,40,dst);
                    emit_fnode(out,45,first);
                    emit_fnode(out,161);
                } else {
                    emit_fnode(out,44,first); emit_fnode(out,40,storage);
                    emit_fnode(out,36,storage); emit_fnode(out,40,dst);
                }
            } else if (v->kind==4 && p->heap) {
                emit_fnode(out,162,grant,first,grant+16);
                emit_fnode(out,158,8*(p->storage_base+v->allocation));
            } else if (v->kind!=4) {
                emit_fnode(out,45,first);
                if (v->kind==2) {emit_fnode(out,44,second);emit_fnode(out,39);}
                else {emit_fnode(out,38);emit_fnode(out,40,dst);}
            }
        }
        if (b->count==2) {
            emit_amd64(out,28,8*(b->base+b->predicate),symbol,j);
            borrowed_emit_edge(out,p,b,&b->edges[0],symbol);
            emit_amd64(out,29,symbol,j);
            borrowed_emit_edge(out,p,b,&b->edges[1],symbol);
        } else if (b->count==1) borrowed_emit_edge(out,p,b,&b->edges[0],symbol);
        else emit_fnode(out,119,8*(b->base+m->ret),p->frame);
#endif
    }
    emit_fnode(out,136,symbol,symbol,symbol);
}

static void borrowed_assembly(struct json_buf *out,const struct borrowed_module *mod) {
    for (unsigned i=0;i<mod->count;i++) borrowed_assembly_path(out,mod,i);
    emit_fnode(out,137);
}

#ifndef AILIG_NATIVE_TEMP
static unsigned borrowed_functions(const char *data,size_t length,node root) {
    if (root) {
        node bodies=member(root,"bodies");
        return array_node(bodies) ? cj_count(bodies) : 0;
    }
    unsigned count=0;
    for (size_t i=0;i<length;i++)
        if (data[i]=='\n' && length-i>=4 && !memcmp(data+i,"\nfn ",4)) count++;
    return count;
}

#endif

#ifdef AILIG_NATIVE_TEMP
/* Packed result: function count in high bits, borrowed route in bit 0.
   One bounded scan replaces up to eight separate scans of original text. */
static uint64_t source_route(const char *data,size_t length) {
    const struct ailig_word_region_v1 regions[]={{data,length,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=regions,.region_count=2,
        .fuel=160*(length+1),.program_action=133,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,2,ailig_temp_resize,&unused,1);
    return got.status ? UINT64_MAX : got.value;
}
#endif

#ifdef AILIG_NATIVE_TEMP
static uint64_t memory_cir_route(node root) {
    node bodies=member(root,"bodies"),blocks=NULL,ops=NULL;
    unsigned functions=array_node(bodies)?cj_count(bodies):0,count=0,tag0=0,tag1=0;
    if (functions<=1) {
        blocks=member(m4_item(bodies,0),"blocks");count=array_node(blocks)?cj_count(blocks):0;
        if (count<=1) {
            node block=m4_item(blocks,0),params=member(block,"parameters");
            tag1=borrowed_hash_tag(root,str_field(m4_item(params,1),"type_sha256"));
            tag0=borrowed_hash_tag(root,str_field(m4_item(params,0),"type_sha256"));
            ops=member(block,"operations");
            if (!array_node(ops)) ops=NULL;
        }
    }
    static const char bank[]="op\0const.value\0mem.alloc\0mem.free";
    const struct cj_context *ctx=cj_context(root);
    const struct ailig_word_region_v1 grants[]={{ops,ops?3*(size_t)cj_span(ops):0,8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{bank,sizeof bank,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={functions,count,tag0,tag1},
        .regions=grants,.region_count=5,.fuel=256+(ops?512*(uint64_t)cj_span(ops):0),
        .program_action=194,.step=memory_cir_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,16,ailig_temp_resize,&unused,4);
    return got.status?UINT64_MAX:got.value;
}
#else
static int borrowed_route(const char *data,size_t length,node root) {
    if (borrowed_functions(data,length,root)>1) return 1;
    if (root) {
        node blocks=member(m4_item(member(root,"bodies"),0),"blocks");
        if (array_node(blocks) && cj_count(blocks)>1) return 1;
        node params=member(m4_item(blocks,0),"parameters"), param=m4_item(params,1);
        if (borrowed_hash_tag(root,str_field(param,"type_sha256"))==M4_REF) return 1;
        if (borrowed_hash_tag(root,str_field(m4_item(params,0),"type_sha256"))==M4_REF) {
            node ops=member(m4_item(blocks,0),"operations");
            if (array_node(ops)) for (node op=ops+1;op<cj_end(ops);op=cj_next(op,cj_end(ops)))
                if (!strcmp(str_field(op,"op"),"const.value") || !strcmp(str_field(op,"op"),"mem.alloc") || !strcmp(str_field(op,"op"),"mem.free")) return 1;
        }
        return 0;
    }
    unsigned blocks=0, scalar_ref=0, constant=0;
    for (size_t i=0;i<length;i++) {
        if (data[i]=='\n' && length-i>=7 && !memcmp(data+i,"\nblock ",7) && ++blocks>1) return 1;
        if (length-i>=13 && !memcmp(data+i,"[\"ref\",\"ref\"]",13)) return 1;
        if (length-i>=19 && !memcmp(data+i,"[\"ref\",\"ref\",\"u64\"]",19)) return 1;
        if (length-i>=13 && !memcmp(data+i,"[\"ref\",\"u64\"]",13)) scalar_ref=1;
        if ((length-i>=15 && !memcmp(data+i," = const.value ",15)) ||
            (length-i>=13 && !memcmp(data+i," = mem.alloc ",13)) ||
            (length-i>=12 && !memcmp(data+i," = mem.free ",12))) constant=1;
    }
    return scalar_ref && constant;
}
#endif

#include "records.inc"

#ifdef AILIG_NATIVE_TEMP
_Static_assert(MAX_ITEMS==1048576,"source limit must match plan 244");
static int normalize_source(const char *data,size_t length,unsigned *rows,struct ailig_region_v1 *owner) {
    const struct ailig_word_region_v1 grants[]={{NULL,0,1,1},{data,length,1,0}};
    const struct ailig_word_plan_v1 plan={.initial={3},.regions=grants,.region_count=2,
        .fuel=128+24*(uint64_t)length,.program_action=244,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,1,ailig_temp_resize,owner,0);
    if (got.status==3) return -2;
    uint32_t n=(uint32_t)got.value,count=(uint32_t)(got.value>>32);
    if (got.status || !count || count>n || n>=owner->bytes || !owner->base) return -1;
    *rows=count;
    return (int)n;
}

static uint64_t document_bytes_effect(const void *data,size_t length,const void *expected,
                                     size_t extent,unsigned mode,size_t written) {
    const struct ailig_word_region_v1 grants[]={{data,length,1,mode==2},
        {expected,extent,1,0},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={mode,written},
        .regions=grants,.region_count=3,.fuel=64+extent,
        .program_action=244,.step=ailig_graph_main};
    struct ailig_region_v1 owners[3]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,4,ailig_temp_resize,owners);
    return got.status?0:got.value;
}
#endif

static int freestanding_process(int record, const char *data, size_t length, node root, struct layout_output *output) {
    struct m4 *m=NULL;
    struct borrowed_module *borrowed=NULL;
    int path;
    unsigned functions;
#ifdef AILIG_NATIVE_TEMP
    uint64_t route=record?0:root?memory_cir_route(root):source_route(data,length);
    if (route==UINT64_MAX) return -1;
    path=(int)(route&1);functions=path?(unsigned)(route>>1):0;
#else
    path=!record && borrowed_route(data,length,root);
    functions=path ? borrowed_functions(data,length,root) : 0;
#endif
    if (path && (!functions || functions>PATH_SCHEMA_FUNCTIONS)) return -1;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 workspace={0};
    if (!record && !freestanding_workspace(&workspace,path,functions)) {
        if (path) borrowed=workspace.base;
        else m=workspace.base;
    }
#else
    size_t allocated=sizeof(struct borrowed_module)+functions*sizeof(struct borrowed_path);
    if (path) borrowed=table_new(1,allocated);
    else if (!record) m=table_new(1,sizeof(*m));
    if (borrowed) borrowed->capacity=functions;
#endif
    struct projection projection={0};
    uint64_t types[M4_MAX+2]={0};
    struct json_buf canonical={0}, result=output_buffer(output);
    char *copy=NULL;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 row_owner={0},source_owner={0};
#else
    size_t copy_size=0;
#endif
    int rc=-1;
#ifdef AILIG_NATIVE_TEMP
    int response=0,finalized=0;
#endif
    if (!record && (path ? !borrowed : !m)) {rc=-2;goto done;}
    uint64_t program=ailig_module_main(863,(unsigned)!!record |
                                       (2u*(root!=NULL)) | (4u*(output!=NULL)),0);
    if (program==UINT64_MAX) goto done;
#ifdef AILIG_NATIVE_TEMP
    uint64_t state[]={program,0};
    const struct ailig_word_region_v1 grants[]={{state,2,8,1}};
    /* AILIG controls effect admission, failure termination, and the
       publication gate; each host effect reports success or failure. */
    for (unsigned budget=0;budget<9;budget++) {
        const struct ailig_word_plan_v1 plan={.initial={0,(uint64_t)(int64_t)response,0,output!=NULL},
            .regions=grants,.region_count=1,
            .fuel=64,.program_action=192,.step=ailig_graph_main};
        struct ailig_native_result_v1 got=ailig_word_machine_v1(&plan);
        if (got.status || !got.value) {rc=-1;goto done;}
        unsigned action=(uint32_t)got.value;
        if (action==17) {rc=(int32_t)(got.value>>32);goto done;}
        if (action==16) {
            rc=0;
            if (output) {rc=output_finish(output,&result,rc);finalized=1;}
            goto done;
        }
#else
    for (;program;program>>=8) {
        unsigned action=program&255;
#endif
        switch (action) {
        case 1: if (!(path ? borrowed_decode(borrowed,root) : m4_decode(m,root))) goto effect_failure; break;
        case 3: if (!r_decode(&projection,root)) goto effect_failure; break;
        case 2: case 4: {
#ifdef AILIG_NATIVE_TEMP
            unsigned lines=0;
            int normalized=normalize_source(data,length,&lines,&source_owner);
            if (normalized<0) {rc=normalized;goto effect_failure;}
            size_t n=(size_t)normalized;
            copy=source_owner.base;
#else
            if (length>MAX_ITEMS || memchr(data,0,length)) goto effect_failure;
            copy_size=length+2;
            copy=temp_resize(NULL,0,copy_size);
            if (!copy) { rc=-2; goto effect_failure; }
            struct byte_filter_result normalized=ailig_byte_filter_v1(
                (const uint8_t *)data,length,(uint8_t *)copy,copy_size,length,ailig_module_normalizebyte);
            if (normalized.status || normalized.written>length) goto effect_failure;
            size_t n=(size_t)normalized.written;
            if (!n || copy[n-1]!='\n') {ailig_span_write((uint8_t *)copy,copy_size,n,'\n');n++;}
            ailig_span_write((uint8_t *)copy,copy_size,n,0);
#endif
            struct source_row *rows=NULL;
            unsigned row_count=0;
#ifdef AILIG_NATIVE_TEMP
            int indexed=source_rows(copy,n,lines,&row_owner);
            if (indexed) {rc=indexed;goto effect_failure;}
            rows=row_owner.base;row_count=(unsigned)(row_owner.bytes/sizeof *rows);
            if (!source_delimiters(copy,n,rows,row_count,0)) goto effect_failure;
#endif
            if (!(action==4 ? r_extract(&projection,copy,rows,row_count) :
                path ? borrowed_extract(borrowed,copy,n,rows,row_count) : m4_extract(m,copy,rows,row_count))) goto effect_failure;
#ifdef AILIG_NATIVE_TEMP
            if (!source_delimiters(copy,n,rows,row_count,1)) goto effect_failure;
#else
            for (size_t i=0;i<n;i++) if (!copy[i]) copy[i]='\n';
#endif
            data=copy;
            length=n;
            break;
        }
        case 5:
            if (path) {int status=borrowed_check(borrowed);if (status) {rc=status;goto effect_failure;}}
            else if (!m4_check(m,types)) goto effect_failure;
            break;
        case 6:
            if (!identifier(projection.module) || !m4_valid_name(projection.param) ||
                !m4_valid_name(projection.result) || !r_layout_check(&projection.in,&projection,0) ||
                !r_layout_check(&projection.out,&projection,1)) goto effect_failure;
            break;
        case 7: if (path) borrowed_encode(&canonical,borrowed,1); else m4_encode(&canonical,m,1); break;
        case 8: if (path) borrowed_encode(&canonical,borrowed,0); else m4_encode(&canonical,m,0); break;
        case 9: r_source(&canonical,&projection); break;
        case 10: r_cir(&canonical,&projection); break;
        case 11:
            if (canonical.error) { rc=-2; goto effect_failure; }
#ifdef AILIG_NATIVE_TEMP
            if (!document_bytes_effect(data,length,canonical.data,canonical.len,0,0)) goto effect_failure;
#else
            if (canonical.len!=length || memcmp(canonical.data,data,length)) goto effect_failure;
#endif
            rc=0;
#ifdef AILIG_NATIVE_TEMP
            discard_json(&canonical);
            canonical=(struct json_buf){0};
#endif
            break;
        case 12: if (path) borrowed_encode(&result,borrowed,0); else m4_encode(&result,m,0); break;
        case 13: if (path) borrowed_assembly(&result,borrowed); else m4_assembly(&result,m); break;
        case 14: r_cir(&result,&projection); break;
        case 15: r_assembly(&result,&projection); break;
        default: rc=-1; goto effect_failure;
        }
#ifdef AILIG_NATIVE_TEMP
        if (action>=12 && result.error) {rc=-2;goto effect_failure;}
        continue;
effect_failure:
        response=rc?rc:-1;
        continue;
#else
        continue;
effect_failure:
        goto done;
#endif
    }
#ifdef AILIG_NATIVE_TEMP
    rc=-1; /* Exhaustion before a terminal result is invalid. */
#else
    if (output && rc==0) {
        if (result.error) rc=-2;
        rc=output_finish(output,&result,rc);
    }
#endif
done:
    discard_json(&canonical);
#ifdef AILIG_NATIVE_TEMP
    if (output && !finalized) discard_json(&result);
#endif
    if (borrowed && borrowed->oom) rc=-2;
#ifdef AILIG_NATIVE_TEMP
    freestanding_release(borrowed,&workspace,&row_owner,&source_owner);
#else
    temp_release(copy,copy_size);
    borrowed_release(borrowed,allocated);
    temp_release(m,sizeof(*m));
#endif
    return rc;
}

int layout_freestanding_source(const char *data, size_t length, struct layout_output *cir) {
    if (!data || !length || !output_ready(cir)) return -1;
#ifdef AILIG_NATIVE_TEMP
    return freestanding_process(document_bytes_effect(data,length,"ailig 0.4",9,1,0)==1,data,length,NULL,cir);
#else
    return freestanding_process(length>=9 && !memcmp(data,"ailig 0.4",9),data,length,NULL,cir);
#endif
}
