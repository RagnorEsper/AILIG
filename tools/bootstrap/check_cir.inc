/* Independent consumer of canonical scalar CIR. The parser keeps exact byte
   spans for identity checks. No source rows or emitter state are consulted. */
#ifdef AILIG_NATIVE_TEMP
/* Packed offsets remain immutable after publication. Ordinal zero is
   reserved for a synthetic scalar (literal parser); otherwise the
   preceding context header is located through the one-based ordinal. */
struct cj {
    union { const char *raw; struct { uint32_t raw_offset,text_offset; }; };
    uint32_t bytes, span, count, ordinal;
};
struct cj_context { const char *src; char *strings; size_t size; };
_Static_assert(sizeof(struct cj)==24 && sizeof(struct cj_context)==24 &&
               offsetof(struct cj,bytes)==8 && offsetof(struct cj,ordinal)==20,
               "native offset node ABI");
#else
struct cj {
    const char *raw, *text;
    uint32_t bytes, span, count;
};
_Static_assert(sizeof(struct cj)==32, "portable CIR node stride");
#endif
typedef const struct cj *node;
enum { CJ_MAX_NODES=4*MAX_ITEMS };

#ifdef AILIG_NATIVE_TEMP
static const struct cj_context *cj_context(node v) {
    return (const struct cj_context *)((const unsigned char *)v-
                                      (size_t)v->ordinal*sizeof(*v));
}
static const char *cj_raw(node v) {
    return v->ordinal ? cj_context(v)->src+v->raw_offset : v->raw;
}
static const char *cj_text(node v) {
    return v->ordinal && v->text_offset ? cj_context(v)->strings+v->text_offset : NULL;
}
#else
static const char *cj_raw(node v) { return v->raw; }
static const char *cj_text(node v) { return v->text; }
#endif

static uint32_t cj_bytes(node v) { return ailig_cell32_read(&v->bytes,0); }
static uint32_t cj_span(node v) { return ailig_cell32_read(&v->span,0); }
static uint32_t cj_count(node v) { return ailig_cell32_read(&v->count,0); }
static node cj_end(node v) { return v+cj_span(v); }

/* Metadata comes from the checked parser; every sibling step is bounded
   by the containing subtree before a C pointer is formed. */
static node cj_next(node v,node end) {
    uint64_t bytes=ailig_module_main(551,cj_span(v),(size_t)(end-v));
    if (!bytes) __builtin_trap(); /* internal metadata invariant */
    return v+cj_span(v);
}
struct cj_parser {
    const char *src;
    char *strings;
    struct cj *nodes;
    size_t size, pos, used, capacity;
    int limit, has_null;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 node_owner, strings_owner;
#endif
};

#ifndef AILIG_NATIVE_TEMP
static struct cj *cj_at(struct cj_parser *p,size_t index) {
    uint64_t offset=ailig_module_main(543,index,p->capacity);
    return offset==UINT64_MAX ? NULL : (struct cj *)((unsigned char *)p->nodes+offset);
}

static int cj_take(struct cj_parser *p, char c) {
    if (p->pos == p->size || p->src[p->pos] != c) return 0;
    ++p->pos;
    return 1;
}

/* Only unsigned integers, booleans, unescaped printable ASCII strings,
   sorted objects and arrays occur in the canonical bootstrap subset. */
struct cj_frame {
    uint64_t index, control;
    const char *prev;
};

static int cj_start(struct cj_parser *p, unsigned depth, struct cj_frame *f) {
    if (p->pos == p->size) return 0;
    /* Zero padding cannot complete a truncated literal. */
    size_t left = p->size - p->pos;
    uint64_t word = 0;
    for (size_t i = 0; i < 5 && i < left; ++i)
        word |= (uint64_t)(unsigned char)p->src[p->pos+i] << (8*i);
    enum { OBJECT = 1, ARRAY, STRING, NIL, TRUE_WORD, FALSE_WORD, ZERO, POSITIVE };
    uint64_t kind = ailig_module_main(111, word, depth);
    if (!kind || kind > POSITIVE) return 0;
    if (p->used == p->capacity) {
        size_t cap = ailig_module_main(183, p->used, CJ_MAX_NODES);
        if (cap <= p->used || cap > CJ_MAX_NODES) { p->limit = 1; return 0; }
        struct cj *next = temp_resize(p->nodes,p->capacity*sizeof(*next),cap*sizeof(*next));
        if (!next) { p->limit = 1; return 0; }
        p->nodes = next;
        p->capacity = cap;
    }
    size_t index = p->used, begin = p->pos;
    struct cj *v=cj_at(p,index);
    if (!v) return 0;
    ++p->used;
    *f = (struct cj_frame){.index=index};
    *v = (struct cj){.raw=p->src + begin};
    const char *text = NULL;
    if (kind == OBJECT || kind == ARRAY) {
        ailig_cell_write(&f->control,kind == OBJECT ? 9 : 2);
        ++p->pos;
    } else if (kind == STRING || kind == POSITIVE) {
        int quoted = kind == STRING;
        ++p->pos;
        if (quoted) text = p->strings + p->pos;
        struct ailig_native_result_v1 scanned=prefix_scan(
            (const uint8_t *)p->src+p->pos,p->size-p->pos,p->pos-begin-quoted,quoted ? 119 : 127);
        p->pos+=(size_t)scanned.value;
        if (scanned.status) return 0;
        if (quoted) {
            if (!cj_take(p, '"')) return 0;
            p->strings[p->pos-1] = 0;
        }
    } else {
        size_t width = kind == ZERO ? 1 : kind == FALSE_WORD ? 5 : 4;
        if (width > left) return 0;
        if (kind == NIL) p->has_null = 1;
        p->pos += width;
    }
    v->text = text;
    return 1;
}

#endif

/* Zero terminates both printable-ASCII keys. Only equal nonzero bytes
   permit another read. */
static int cj_before(const char *a, const char *b) {
#ifdef AILIG_NATIVE_TEMP
    size_t left=strlen(a),right=strlen(b);
    const struct ailig_word_region_v1 grants[]={{a,left,1,0},{b,right,1,0},{NULL,0,8,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=3,
        .fuel=64+32*((uint64_t)left+right),.program_action=67,.step=token_plan_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
#else
    for (;;) {
        uint64_t order = ailig_module_main(151, (unsigned char)*a, (unsigned char)*b);
        if (order != 2) return order == 1;
        ++a;
        ++b;
    }
#endif
}

#ifndef AILIG_NATIVE_TEMP
static int cj_parse(struct cj_parser *p, unsigned depth) {
    /* Keep indices, never pointers into the reallocatable node array. */
    struct cj_frame frames[33];
    if (depth || !cj_start(p, 0, frames)) return 0;
    for (;;) {
        struct cj_frame *f = frames + depth;
        uint64_t control=ailig_cell_read(&f->control,0);
        if (control&7) {
            enum { CLOSE = 1, KEY, VALUE, COMMA, COLON };
            if (p->pos == p->size) return 0;
            unsigned char c = p->src[p->pos];
            /* AILIG returns the next packed frame and the action byte. */
            uint64_t step=ailig_module_main(559,c,control);
            unsigned action=step&255;
            if (!action) return 0;
            control=step>>8;
            ailig_cell_write(&f->control,control);
            if (action == KEY || action == VALUE) {
                uint64_t child = ailig_module_main(159, depth, 1);
                if (child >= 33 || child != depth + 1) return 0;
                depth = (unsigned)child;
                if (!cj_start(p, depth, frames + depth)) return 0;
                continue;
            }
            if (action == COMMA || action == COLON) {
                ++p->pos;
                continue;
            }
            if (action != CLOSE) return 0;
            ++p->pos;
        }
        size_t index=ailig_cell_read(&f->index,0);
        struct cj *v=cj_at(p,index);
        if (!v) return 0;
        uint64_t bytes = ailig_module_main(175, v->raw - p->src, p->pos);
        uint64_t span = ailig_module_main(175,index,p->used);
        if (!bytes || bytes > p->pos || !span || span > p->used) return 0;
        ailig_cell32_write(&v->bytes,(uint32_t)bytes);
        ailig_cell32_write(&v->span,(uint32_t)span);
        ailig_cell32_write(&v->count,(uint32_t)(control>>8));
        uint64_t parent = ailig_module_main(159, depth, 0);
        if (!depth) return parent == UINT64_MAX;
        if (parent != depth - 1) return 0;
        depth = (unsigned)parent;
        struct cj_frame *outer = frames + depth;
        if ((ailig_cell_read(&outer->control,0)&7)==7) {
            if (!v->text || (outer->prev && !cj_before(outer->prev, v->text))) return 0;
            outer->prev = v->text;
        }
    }
}

#else
/* The plan shares the exact scalar rules with the portable parser. */
static uint64_t json_plan_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==24 || action==25 || action==26 || action==27 || action==28 || action==160)
        return ailig_graph_main(action,a,b,c);
    return ailig_module_main(action,a,b);
}

static int cj_parse(struct cj_parser *p,unsigned depth) {
    if (depth || !p->src || !p->size || p->nodes ||
        p->node_owner.base || p->strings_owner.base) return 0;
    if (p->size>CIR_LIMIT) {p->limit=1;return 0;}
    const struct ailig_word_region_v1 grants[]={
        {p->src,p->size,1,0},{NULL,0,8,1},{NULL,0,8,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=3,
        .fuel=128+(uint64_t)p->size*128,.program_action=25,.step=json_plan_step};
    struct ailig_native_result_v1 result=ailig_word_machine_v3(
        &plan,6,ailig_temp_resize,&p->node_owner,1);
    if (result.status || result.value==UINT64_MAX) {
        p->limit=result.status==3 || result.value==UINT64_MAX;
        return 0;
    }
    if (!result.value) return 0;
    size_t used=(uint32_t)result.value>>1, pos=result.value>>32;
    size_t slots=p->node_owner.bytes/sizeof(struct cj);
    if (!p->node_owner.base || p->node_owner.bytes%sizeof(struct cj) ||
        !used || slots<=used || slots-1>CJ_MAX_NODES || pos>p->size) return 0;
    size_t capacity=slots-1;
    struct cj *index=(struct cj *)((unsigned char *)p->node_owner.base+sizeof(struct cj_context));
    /* The AILIG plan validates the published ordinal/span records and
       constructs the text arena directly from the read-only source. */
    unsigned owned=p->strings==NULL, slot=owned?2:3;
    const struct ailig_word_region_v1 text_grants[]={
        {p->src,p->size,1,0},{index,used*6,4,0},{p->strings,owned?0:p->size,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 text_plan={.initial={used,pos,owned},.regions=text_grants,.region_count=slot+1,
        .fuel=64+p->size+64*used,.program_action=136,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 text_result=ailig_word_machine_v5(&text_plan,1u<<slot,ailig_temp_resize,
        owned?&p->strings_owner:&unused,slot);
    if (owned) p->strings=p->strings_owner.base;
    if (text_result.status || text_result.value!=1) {p->limit=text_result.status==3;return 0;}
    struct cj_context context={p->src,p->strings,p->size};
    memcpy(p->node_owner.base,&context,sizeof context);
    p->nodes=index;
    p->capacity=capacity;
    p->used=used;
    p->pos=pos;
    p->has_null=(result.value&1)!=0;
    return 1;
}
#endif

static void cj_release_nodes(struct cj_parser *p) {
#ifdef AILIG_NATIVE_TEMP
    if (p->node_owner.base &&
        ailig_region_resize_v1(&p->node_owner,0,0,ailig_temp_resize))
        __builtin_trap();
    if (p->strings_owner.base) {
        if (ailig_region_resize_v1(&p->strings_owner,0,0,ailig_temp_resize)) __builtin_trap();
        p->strings=NULL;
    }
#else
    temp_release(p->nodes,p->capacity*sizeof(*p->nodes));
#endif
    p->nodes=NULL;
    p->used=p->capacity=0;
}

/* The parser guarantees strictly ordered keys. A lookup can stop at
   the first greater key. Schema mode instead consumes a space-separated
   list of nonempty field names in lockstep with the object. */
enum { CJ_SCHEMA = 191, CJ_LOOKUP = 199, CJ_STRIDE = 207 };

#ifdef AILIG_NATIVE_TEMP
static node cj_fields(node v,const char *expected,unsigned mode) {
    if (!v || !v->ordinal || *cj_raw(v)!='{' || !cj_span(v) || !expected ||
        (mode!=CJ_SCHEMA && mode!=CJ_LOOKUP)) return NULL;
    const struct cj_context *ctx=cj_context(v);
    size_t span=cj_span(v), n=strlen(expected)+1;
    if (n>(128u<<20)) return NULL;
    const struct ailig_word_region_v1 grants[]={
        {v,3*span,8,0},{ctx->strings,ctx->size,1,0},{expected,n,1,0},{NULL,0,4,1}};
    struct ailig_region_v1 unused={0};
    const struct ailig_word_plan_v1 plan={.initial={span,cj_count(v),mode},
        .regions=grants,.region_count=4,.fuel=64+(uint64_t)span*(256+n),
        .program_action=28,.step=json_plan_step};
    struct ailig_native_result_v1 result=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    if (result.status || !result.value || result.value>span) return NULL;
    return v+(result.value-1);
}
#else
static node cj_fields(node v, const char *expected, unsigned mode) {
    if (!v || *cj_raw(v) != '{' || !cj_span(v)) return NULL;
    node k = v + 1, end = cj_end(v);
    for (size_t i = 0; i < cj_count(v); ++i) {
        if (end - k < 2 || !cj_text(k)) return NULL;
        const char *actual = cj_text(k);
        if (mode == CJ_SCHEMA && (!*actual || !*expected)) return NULL;
        const char *start = expected;
        uint64_t event;
        for (;;) {
            event = ailig_module_main(mode, (unsigned char)*actual, (unsigned char)*expected);
            if (event != 2) break;
            ++actual;
            ++expected;
        }
        if (mode == CJ_LOOKUP && event == 1) return k + 1;
        if (mode == CJ_SCHEMA && event == 1) {
            return i + 1 == cj_count(v) && cj_span(k+1) == (size_t)(end - k - 1) ? v : NULL;
        }
        if (event != 3) return NULL;
        if (mode == CJ_SCHEMA) ++expected;
        else expected = start;
        size_t step = ailig_module_main(CJ_STRIDE, cj_span(k+1), end - k);
        if (!step || step > (size_t)(end - k)) return NULL;
        k += step;
    }
    return mode == CJ_SCHEMA && !cj_count(v) && !*expected && k == end ? v : NULL;
}

#endif

static inline int shape(node v, const char *keys) {
    return cj_fields(v, keys, CJ_SCHEMA) != NULL;
}

enum { VS_PRIMITIVE=0,
       VS_DESCRIPTOR=1,
       VS_SIGNATURE=2,
       VS_PORT=3,
       VS_INTERFACE=4,
       VS_FUNCTION=5,
       VS_NAMED_REF=6,
       VS_REF=7,
       VS_CALL=8,
       VS_OPERATION=9,
       VS_LITERAL=10,
       VS_RETURN=11,
       VS_JUMP=12,
       VS_BRANCH=13,
       VS_BODY=14,
       VS_BLOCK=15,
       VS_LINKED=16,
       VS_TYPE_SCHEMA=17,
       VS_INTERFACE_SCHEMA=18,
       VS_BODY_SCHEMA=19,
       VS_LINKED_SCHEMA=20,
       VS_MEMORY_SCHEMA=21,
       VS_PURE=22,
       VS_FREESTANDING=23,
       VS_VALUE=24,
       VS_LEFT=25,
       VS_RIGHT=26,
       VS_LITERAL_NAME=27,
       VS_PARAM=28,
       VS_BOOL=29,
       VS_U32=30,
       VS_U64=31, VS_COUNT=32, VS_CAP=129 };

static const char *validation_string(unsigned field,char text[VS_CAP]) {
#ifdef AILIG_NATIVE_TEMP
    return field<VS_COUNT?native_text_bank(791,field,text,VS_CAP):NULL;
#else
    (void)text;
    #include "cir_validation_text.h"
    return field<sizeof validation_text/sizeof *validation_text?validation_text[field]:NULL;
#endif
}

static int matches_id(const char *actual,unsigned field) {
    char text[VS_CAP];
    const char *expected=validation_string(field,text);
    return expected && !strcmp(actual,expected);
}

static node member(node v, const char *name) {
    return cj_fields(v, name, CJ_LOOKUP);
}

static const char *str_field(node v, const char *name) {
    node field = member(v, name);
    return field && cj_text(field) ? cj_text(field) : "";
}

/* One exact schema traversal publishes relative offsets. The C adapter
   binds grants and resolves offsets only after the AILIG plan succeeds.
   Portable builds retain independent traversal for differential checks. */
struct cir_projection { node object; uint64_t field[8]; };
static int project_shape(node v,unsigned schema,unsigned count,struct cir_projection *out) {
    if (!v || *cj_raw(v)!='{' || !count || count>8 || cj_count(v)!=count) return 0;
    char text[VS_CAP];
    const char *keys=validation_string(schema,text);
    if (!keys) return 0;
    out->object=v;
#ifdef AILIG_NATIVE_TEMP
    if (!v->ordinal || !cj_span(v)) return 0;
    const struct cj_context *ctx=cj_context(v);
    size_t n=strlen(keys)+1,span=cj_span(v);
    const struct ailig_word_region_v1 grants[]={{v,3*span,8,0},
        {ctx->strings,ctx->size,1,0},{keys,n,1,0},{out->field,count,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=5,
        .fuel=128+count*(64+n*4),.program_action=160,.step=json_plan_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,16,ailig_temp_resize,&unused,4);
    return !got.status && got.value==1;
#else
    if (!shape(v,keys)) return 0;
    node key=v+1,end=cj_end(v);
    for (unsigned i=0;i<count;i++) {
        if (end-key<2) return 0;
        out->field[i]=(uint64_t)(key+1-v);
        key=cj_next(key+1,end);
    }
    return key==end;
#endif
}
static node project_at(const struct cir_projection *p,unsigned i) {
    return p->object+p->field[i];
}
static const char *project_string(const struct cir_projection *p,unsigned i) {
    const char *s=cj_text(project_at(p,i));
    return s?s:"";
}

static int array_node(node v) { return v && *cj_raw(v) == '['; }
static int empty_array(node v) { return array_node(v) && !cj_count(v); }
#ifdef AILIG_NATIVE_TEMP
static uint64_t identifier_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==144) return ailig_graph_main(action,a,b,c);
    if (action==145) return ailig_module_main(143,a,b);
    return UINT64_MAX;
}
static int indexed_identifier(const char *s,unsigned local) {
    size_t n=strlen(s);
    const struct ailig_word_region_v1 grants[]={{s,n,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={local},.regions=grants,.region_count=2,
        .fuel=64+16*(uint64_t)n,.program_action=144,.step=identifier_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,2,ailig_temp_resize,&unused,1);
    return !got.status && got.value==1;
}
static int identifier(const char *s) {return indexed_identifier(s,0);}
#else
static int identifier(const char *s) {
    if (!*s) return 0;
    for (size_t i = 0; s[i]; ++i)
        if (ailig_module_main(143, (unsigned char)s[i], i) != 1) return 0;
    return 1;
}
#endif

static inline int identity_fields_reference(node v,node hash,node ro,const char *tag,unsigned schema) {
    if (!hash || !cj_text(hash) || cj_bytes(hash)!=66 || !ro || *cj_raw(ro)!='t' ||
        !matches_id(tag,schema) || hash==v+2) return 0;
    /* All four hash fields follow at least one member in canonical order. */
    uint64_t plan=ailig_module_main(823,((uint64_t)cj_bytes(v)<<32)|(size_t)(cj_raw(hash-1)-cj_raw(v)),
                                    ((uint64_t)(cj_raw(hash)-cj_raw(v))<<32)|cj_bytes(hash));
    if (plan==UINT64_MAX) return 0;
    size_t prefix=(uint32_t)plan,suffix=(size_t)(plan>>32);
    const char *tail=cj_raw(v)+cj_bytes(v)-suffix;
    char digest[65];
    sha256_parts(cj_raw(v),prefix,tail,suffix,digest);
    return !strcmp(digest, cj_text(hash));
}

#ifdef AILIG_NATIVE_TEMP
static uint64_t identity_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==823 || action==199) return ailig_module_main(action,a,b);
    return ailig_graph_main(action,a,b,c);
}

/* Bind the checked projection and immutable byte/text arenas. The plan
   chooses the authenticated hash omission and performs exact digest
   equality. Only SHA compression consumes the physical byte ranges. */
static uint64_t identity_projection(node v,node hash,node ro,node tag,unsigned schema,
                                    const char *digest,unsigned mode) {
    if (!v || !v->ordinal || !hash || !ro || !tag) return mode?0:UINT64_MAX;
    char key[VS_CAP];
    const char *expected=validation_string(schema,key);
    if (!expected) return mode?0:UINT64_MAX;
    const struct cj_context *ctx=cj_context(v);
    const struct ailig_word_region_v1 grants[]={{v,3*(size_t)cj_span(v),8,0},
        {ctx->src,ctx->size,1,0},{ctx->strings,ctx->size,1,0},
        {expected,strlen(expected)+1,1,0},{digest,digest?65:0,1,0},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={(size_t)(hash-v),(size_t)(ro-v),(size_t)(tag-v),mode},
        .regions=grants,.region_count=6,.fuel=2048,.program_action=239,.step=identity_step};
    struct ailig_region_v1 owners[6]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,32,ailig_temp_resize,owners);
    return got.status?(mode?0:UINT64_MAX):got.value;
}
#endif

static int identity_fields(node v,node hash,node ro,node tag,unsigned schema) {
#ifdef AILIG_NATIVE_TEMP
    uint64_t projection=identity_projection(v,hash,ro,tag,schema,NULL,0);
    if (projection==UINT64_MAX) return 0;
    size_t prefix=(uint32_t)projection,suffix=projection>>32;
    char digest[65];
    sha256_parts(cj_raw(v),prefix,cj_raw(v)+cj_bytes(v)-suffix,suffix,digest);
    return identity_projection(v,hash,ro,tag,schema,digest,1)==1;
#else
    return identity_fields_reference(v,hash,ro,tag && cj_text(tag)?cj_text(tag):"",schema);
#endif
}

enum { T_BOOL = 1, T_U32, T_U64 };
struct cir_array_index {
    node array; size_t count,width; uint64_t *rows;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 owner;
#endif
};
static void cir_index_close(struct cir_array_index *idx) {
#ifdef AILIG_NATIVE_TEMP
    idx->rows=NULL;
    if (ailig_region_resize_v1(&idx->owner,0,0,ailig_temp_resize)) __builtin_trap();
#else
    temp_release(idx->rows,idx->count*(idx->width+1)*sizeof(uint64_t));
#endif
    *idx=(struct cir_array_index){0};
}
struct cir_recipe_index {
    node root;
    size_t count;
    uint64_t *rows,*plans;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 row_owner,plan_owner;
#endif
};
static void cir_recipe_close(struct cir_recipe_index *idx) {
#ifdef AILIG_NATIVE_TEMP
    idx->rows=idx->plans=NULL;
    if (idx->row_owner.base || idx->plan_owner.base)
        release_owned_four(&idx->row_owner,&idx->plan_owner,NULL,NULL);
#else
    temp_release(idx->rows,8*idx->count*sizeof(uint64_t));
    temp_release(idx->plans,3*idx->count*sizeof(uint64_t));
#endif
    *idx=(struct cir_recipe_index){0};
}
#ifdef AILIG_NATIVE_TEMP
/* Private validated projections, signatures and recipes belong to the
   document until emission consumes them. Validation-only retains none. */
struct cir_verified_block {
    struct cir_recipe_index operations,terminator;
};
struct cir_verified_cfg {
    size_t vertices,edge_count,entry,params_used;
    uint32_t *offsets;
    struct ailig_region_v1 edges,signatures,parameters,offset_owner,block_owner;
    struct cir_array_index index;
    struct cir_verified_block *blocks;
};

static void cir_verified_body_release(struct cir_verified_cfg *cfg) {
    if (cfg->blocks) {
        for (size_t i=0;i<cfg->vertices;i++) {
            cir_recipe_close(&cfg->blocks[i].operations);
            cir_recipe_close(&cfg->blocks[i].terminator);
        }
        cfg->blocks=NULL;
    }
    if (ailig_region_resize_v1(&cfg->block_owner,0,0,ailig_temp_resize)) __builtin_trap();
    cir_index_close(&cfg->index);
    cfg->offsets=NULL;
    release_owned_four(&cfg->offset_owner,&cfg->edges,&cfg->signatures,&cfg->parameters);
    *cfg=(struct cir_verified_cfg){0};
}
static void cir_verified_release(struct cir_verified_cfg *cfg,size_t count,struct ailig_region_v1 *owner) {
    if (cfg) for (size_t i=0;i<count;i++) cir_verified_body_release(cfg+i);
    if (ailig_region_resize_v1(owner,0,0,ailig_temp_resize)) __builtin_trap();
}
#endif

struct cir_check {
    size_t params_capacity;
    const char *hash[4];
    struct scope *signatures;
    struct records *functions, *blocks;
    struct scope *locals, *parameters;
    struct parameter *params;
    node root;
    int limit;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 parameter_workspace,cfg_owner;
    size_t function_index, block_index, cfg_count;
    struct cir_verified_cfg *cfg;
    int retain_cfg;
    struct cir_array_index body_index;
    struct cir_projection linked,api;
#endif
};

/* The parser stores unescaped printable ASCII. Reject oversized words
   before packing so no suffix can alias a supported descriptor. */
static inline uint64_t cir_word(const char *s, size_t length) {
    return packed_word(s,length);
}

#ifdef AILIG_NATIVE_TEMP
/* Separate effect bindings for the descriptor plans; declaration action
   IDs are local to this plan and must not leak into graph dispatch. */
static uint64_t cir_name_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    switch (action) {
    case 38: return ailig_declaration_body(38,a,b,0,c);
    case 43: case 45: case 46: case 48: return ailig_declaration_body(action,a,b,c,0);
    case 815: case 151: case 191: case 271: case 743: case 751: case 759: case 775: case 799: case 807: case 831: case 855: return ailig_module_main(action,a,b);
    case 145: return ailig_module_main(143,a,b);
    /* Fixed pure declaration bindings; the plan selects the family. */
    case 900: return ailig_declaration_body(37,UINT64_C(1819242338),a,b,c);
    case 901: return ailig_declaration_body(37,UINT64_C(3289973),a,b,c);
    case 902: return ailig_declaration_body(37,UINT64_C(3421813),a,b,c);
    case 24: case 30: case 31: case 32: case 37: case 111:
    case 161: case 162: case 163: case 164: case 165: case 166: case 167: case 168: case 169: case 170: case 171: case 172: case 173: case 174: case 175: case 176: case 177: case 178: case 181: case 184: case 185: case 189: case 225: case 226: case 227: case 228: case 229: case 230: case 231: case 232: case 233: case 234: case 235: case 236: case 238: case 240: case 241: return ailig_graph_main(action,a,b,c);
    default: return UINT64_MAX;
    }
}
static uint64_t cir_name_class(unsigned mode,const char *primary,const char *secondary) {
    size_t n=strlen(primary),m=secondary?strlen(secondary):0;
    const struct ailig_word_region_v1 grants[]={{primary,n,1,0},
        {secondary,m,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={mode},.regions=grants,.region_count=3,
        .fuel=256,.program_action=162,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    return got.status?0:got.value;
}
#endif

/* Complete schema projection for object arrays. Rows contain only checked
   relative indexes; publication follows success of the whole plan. */
static int cir_index_open(struct cir_array_index *idx,node array,unsigned schema,
                         unsigned width,unsigned order,unsigned ident) {
    if (!array_node(array) || !width || width>8 || order>width || ident>1) return 0;
    size_t count=cj_count(array),words=count*(width+1);
    *idx=(struct cir_array_index){.array=array,.count=count,.width=width};
#ifdef AILIG_NATIVE_TEMP
    char keys[VS_CAP];
    if (!array->ordinal || !cj_span(array) || !validation_string(schema,keys)) goto bad;
    const struct cj_context *ctx=cj_context(array);
    const struct ailig_word_region_v1 grants[]={{array,3*(size_t)cj_span(array),8,0},
        {ctx->strings,ctx->size,1,0},{keys,strlen(keys)+1,1,0},{NULL,0,1,1},
        {ctx->src,ctx->size,1,0}};
    const struct ailig_word_plan_v1 plan={.initial={width,count,order,ident},.regions=grants,.region_count=5,
        .fuel=256+count*(1024+512*width),.program_action=230,.step=cir_name_step};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&idx->owner,3);
    if (got.status==3) {cir_index_close(idx);return -2;}
    if (got.status || got.value!=1) goto bad;
    if (idx->owner.bytes!=words*sizeof(uint64_t)) __builtin_trap();
    idx->rows=idx->owner.base;
#else
    uint64_t *rows=count?table_new(words,sizeof(*rows)):NULL;
    if (count && !rows) {cir_index_close(idx);return -2;}
    idx->rows=rows;
    size_t i=0;
    const char *prev="";
    for (node item=array+1;item<cj_end(array);item=cj_next(item,cj_end(array)),++i) {
        struct cir_projection p;
        if (i>=count || !project_shape(item,schema,width,&p)) goto bad;
        if (order) {
            const char *name=project_string(&p,order-1);
            if ((ident && !identifier(name)) || !cj_before(prev,name)) goto bad;
            prev=name;
        }
        size_t at=i*(width+1);
        rows[at]=(uint64_t)(item-array);
        for (unsigned j=0;j<width;j++) rows[at+j+1]=(uint64_t)(project_at(&p,j)-array);
    }
    if (i!=count) goto bad;
#endif
    return 1;
bad:
    cir_index_close(idx);return 0;
}
static struct cir_projection cir_index_row(const struct cir_array_index *idx,size_t i) {
    const uint64_t *row=idx->rows+i*(idx->width+1);
    struct cir_projection got={.object=idx->array+row[0]};
    for (size_t j=0;j<idx->width;j++) got.field[j]=row[j+1]-row[0];
    return got;
}

static unsigned primitive_type(node v) {
    struct cir_projection fields;
    if (!project_shape(v,VS_PRIMITIVE,2,&fields)) return 0;
    const char *kind=project_string(&fields,0), *name=project_string(&fields,1);
#ifdef AILIG_NATIVE_TEMP
    uint64_t tag=cir_name_class(2,kind,name);
#else
    size_t n=strlen(name);
    if (strlen(kind)!=9 || n>8) return 0;
    uint64_t tag=ailig_declaration_body(38,cir_word(kind,8),(unsigned char)kind[8],
                                       0,cir_word(name,n));
#endif
    return tag <= T_U64 ? (unsigned)tag : 0;
}

static unsigned port_hash(const struct cir_check *c,const char *id) {
    if (strlen(id) != 64) return 0;
#ifdef AILIG_NATIVE_TEMP
    const struct ailig_word_region_v1 grants[]={{id,64,1,0},
        {c->hash[1],c->hash[1]?64:0,1,0},{c->hash[2],c->hash[2]?64:0,1,0},
        {c->hash[3],c->hash[3]?64:0,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=5,
        .fuel=256,.program_action=158,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,16,ailig_temp_resize,&unused,4);
    return !got.status && got.value<=T_U64 ? (unsigned)got.value : 0;
#else
    /* Each registered descriptor has passed identity_fields(). Cursor = 8*tag + chunk. */
    uint64_t cursor = 8;
    while (cursor >= 8 && cursor < 32) {
        const char *hash = c->hash[cursor >> 3];
        size_t offset = (cursor & 7) * 8;
        uint64_t next = ailig_declaration_body(39, cir_word(id + offset,8),
            hash ? cir_word(hash + offset,8) : 0, cursor, hash != NULL);
        if (next <= T_U64) return (unsigned)next;
        if (next <= cursor) return 0;
        cursor = next;
    }
    return 0;
#endif
}

static unsigned port_type(const struct cir_check *c,node v) {
    return port_hash(c,str_field(v,"type_sha256"));
}

/* The same semantic events drive validation and AMD64 lowering. */
static uint64_t cir_label(const char *name) {
#ifdef AILIG_NATIVE_TEMP
    return cir_name_class(3,name,NULL);
#else
    size_t n=strlen(name);
    return n<=8?cir_word(name,n):0;
#endif
}

static inline unsigned cir_operation(const char *op) {
#ifdef AILIG_NATIVE_TEMP
    return (unsigned)cir_name_class(0,op,NULL);
#else
    size_t n=strlen(op);
    return (unsigned)ailig_declaration_body(46,n==9?cir_word(op,8):0,
        n==9?(unsigned char)op[8]:0,n>=6?cir_word(op,6):0,0);
#endif
}

static inline unsigned cir_terminator(const char *kind) {
#ifdef AILIG_NATIVE_TEMP
    return (unsigned)cir_name_class(1,kind,NULL);
#else
    return (unsigned)ailig_declaration_body(48,cir_label(kind),0,0,0);
#endif
}

/* Operation/terminator descriptors are shared by semantic checking and
   lowering. The schema choice is checked again against the opcode
   recipe; shape alone never determines semantics. */
struct cir_op_view { node inputs,outputs,effects; const char *op,*id,*callee; unsigned schema; };
static inline int project_operation(node v,struct cir_op_view *out) {
    if (!v) return 0;
    unsigned call=cj_count(v)==6;
    struct cir_projection p;
    unsigned schema=call?VS_CALL:VS_OPERATION;
    if (!project_shape(v,schema,5+call,&p)) return 0;
    *out=(struct cir_op_view){.inputs=project_at(&p,2+call),
        .outputs=project_at(&p,4+call),.effects=project_at(&p,call),
        .op=project_string(&p,3+call),.id=project_string(&p,1+call),
        .callee=call?project_string(&p,0):"",.schema=schema};
    return array_node(out->inputs) && array_node(out->outputs) && cj_count(out->outputs)==1;
}
struct cir_term_view {
    const char *kind,*yes,*no; node value,condition,yes_args,no_args;
    unsigned schema;
};
static inline int project_terminator(node v,struct cir_term_view *out) {
    if (!v) return 0;
    struct cir_projection p;
    *out=(struct cir_term_view){0};
    switch (cj_count(v)) {
    case 2:
        if (!project_shape(v,VS_RETURN,2,&p)) return 0;
        out->schema=VS_RETURN; out->kind=project_string(&p,0); out->value=project_at(&p,1); break;
    case 3:
        if (!project_shape(v,VS_JUMP,3,&p)) return 0;
        out->schema=VS_JUMP; out->kind=project_string(&p,1);
        out->yes=project_string(&p,2); out->yes_args=project_at(&p,0); break;
    case 6:
        if (!project_shape(v,VS_BRANCH,6,&p)) return 0;
        out->schema=VS_BRANCH; out->kind=project_string(&p,3);
        out->condition=project_at(&p,0); out->yes=project_string(&p,5);
        out->yes_args=project_at(&p,4); out->no=project_string(&p,2);
        out->no_args=project_at(&p,1); break;
    default: return 0;
    }
    return 1;
}

/* Canonical primitive arrays are materialized directly from the immutable
   subtree and original JSON bytes. The host grants an exact parameter
   vector or no output for validation-only; publication follows success. */
static int signature_types(node args,unsigned mask,struct parameter *output,unsigned materialize) {
    if (!array_node(args) || mask>7 || materialize>1 ||
        (materialize && cj_count(args) && !output)) return 0;
#ifdef AILIG_NATIVE_TEMP
    _Static_assert(sizeof(struct parameter)==112 && offsetof(struct parameter,type)==0,
                   "scalar signature projection ABI");
    if (!args->ordinal || !cj_span(args)) return 0;
    const struct cj_context *ctx=cj_context(args);
    size_t count=cj_count(args);
    const struct ailig_word_region_v1 grants[]={{args,3*(size_t)cj_span(args),8,0},
        {ctx->src,ctx->size,1,0},{output,materialize?14*count:0,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={materialize,mask},.regions=grants,
        .region_count=4,.fuel=128+256*(uint64_t)count,.program_action=163,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    return !got.status && got.value==1;
#else
    size_t i=0;
    for (node a=args+1;a<cj_end(args);a=cj_next(a,cj_end(args))) {
        unsigned type=primitive_type(a);
        if (!type || !(mask&(1u<<(type-1)))) return 0;
        if (materialize) {
            output[i]=(struct parameter){0};
            ailig_cell_write(&output[i].type,type);
        }
        ++i;
    }
    return i==cj_count(args);
#endif
}

/* Named ports carry their validated names into the records table. This
   permits both semantic binding and lowering to consume a parameter
   record rather than re-walk the JSON tree. */
static inline int named_ports(const struct cir_check *c,node args,struct parameter *output) {
    if (!array_node(args) || (cj_count(args) && !output)) return 0;
#ifdef AILIG_NATIVE_TEMP
    _Static_assert(sizeof(struct parameter)==112 && offsetof(struct parameter,length)==8 &&
                   offsetof(struct parameter,name)==12,"named port projection ABI");
    if (!args->ordinal || !cj_span(args)) return 0;
    const struct cj_context *ctx=cj_context(args);
    size_t count=cj_count(args);
    const struct ailig_word_region_v1 grants[]={{args,3*(size_t)cj_span(args),8,0},
        {ctx->src,ctx->size,1,0},{c->hash[1],c->hash[1]?64:0,1,0},
        {c->hash[2],c->hash[2]?64:0,1,0},{c->hash[3],c->hash[3]?64:0,1,0},
        {output,count*sizeof(*output),1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=7,
        .fuel=128+3072*(uint64_t)count,.program_action=164,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,64,ailig_temp_resize,&unused,6);
    return !got.status && got.value==1;
#else
    const char *prev="";
    size_t i=0;
    for (node a=args+1;a<cj_end(args);a=cj_next(a,cj_end(args))) {
        struct cir_projection port;
        if (!project_shape(a,VS_PORT,2,&port)) return 0;
        unsigned type=port_hash(c,project_string(&port,1));
        const char *key=project_string(&port,0);
        size_t n=strlen(key);
        if (type>T_U64 || !n || n>NAME_LIMIT ||
            !ailig_declaration_body(41,type,c->hash[type]!=NULL,identifier(key),cj_before(prev,key))) return 0;
        prev=key;
        output[i]=(struct parameter){0};
        ailig_cell_write(&output[i].type,type);
        ailig_cell32_write(&output[i].length,(uint32_t)n);
        memcpy(output[i].name,key,n);
        ++i;
    }
    return i==cj_count(args);
#endif
}

#ifdef AILIG_NATIVE_TEMP
static int scope_adopt(struct scope *s,size_t count,struct ailig_native_result_v1 got,
                       struct ailig_region_v1 *dense,struct ailig_region_v1 *buckets) {
    if (got.status || !got.value) {
        release_owned_four(dense,buckets,NULL,NULL);
        return got.status==3?-2:0;
    }
    size_t cap=got.value;
    if (cap<count || cap>MAX_ITEMS || dense->bytes!=cap*sizeof(struct slot) ||
        buckets->bytes!=2*cap*sizeof(uint32_t)) __builtin_trap();
    *s=(struct scope){.used=count,.capacity=cap,.slots=dense->base,.buckets=buckets->base,
        .slot_owner=*dense,.bucket_owner=*buckets};
    *dense=*buckets=(struct ailig_region_v1){0};
    return 1;
}
#endif

/* Only already validated named ports may initialize an empty scope.
   Native materialization allocates and fills the dense slots and hash
   index together. The caller observes no partial publication. */
static inline int scope_from_parameters(struct scope *s,const struct parameter *params,size_t count,
                                 unsigned mode,uint64_t base) {
    if (!s || s->used || s->capacity || count>MAX_ITEMS || (count && !params) || mode>1) return -1;
    if (!count) return 1;
#ifdef AILIG_NATIVE_TEMP
    const struct ailig_word_region_v1 grants[]={{params,count*sizeof(*params),1,0},{NULL,0,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={count,mode,base},.regions=grants,.region_count=3,
        .fuel=1024+count*(2048+32*(uint64_t)count),.program_action=225,.step=cir_name_step};
    struct ailig_region_v1 owners[3]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,6,ailig_temp_resize,owners);
    int adopted=scope_adopt(s,count,got,&owners[1],&owners[2]);
    return adopted?adopted:-1;
#else
    for (size_t i=0;i<count;i++) {
        uint64_t type=parameter_type(params+i);
        if (!type || type>T_U64) return -1;
        uint64_t value=mode?ailig_module_main(743,base,i):type;
        if (scope_put(s,params[i].name,params[i].length,value)!=1) return -1;
    }
    return 1;
#endif
}

#ifdef AILIG_NATIVE_TEMP
/* Build a block scope from complete verified signature/parameter arenas.
   The AILIG effect handles record selection, range, arity, and both owners.
   Only the validated materialization is adopted by the scope adapter. */
static int scope_from_signature_arena(struct scope *s,const struct signature *items,size_t vertices,
    const struct parameter *params,size_t used,size_t index,size_t count,unsigned mode,uint64_t base) {
    if (!s || s->used || s->capacity || count>MAX_ITEMS || vertices>MAX_ITEMS || used>MAX_ITEMS) return -1;
    const struct ailig_word_region_v1 grants[]={{params,used*sizeof(*params),1,0},
        {NULL,0,1,1},{NULL,0,1,1},{items,2*vertices,8,0}};
    const struct ailig_word_plan_v1 plan={.initial={count,mode,base,index,used,vertices},.regions=grants,.region_count=4,
        .fuel=1024+count*(2048+32*(uint64_t)count),.program_action=235,.step=cir_name_step};
    struct ailig_region_v1 owners[4]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,6,ailig_temp_resize,owners);
    if (!got.status && !count && got.value==UINT64_MAX) {
        if (owners[1].base || owners[2].base) __builtin_trap();
        return 1;
    }
    int adopted=scope_adopt(s,count,got,&owners[1],&owners[2]);
    return adopted?adopted:-1;
}
#endif

static int check_types(struct cir_check *c, node types) {
    struct cir_array_index idx={0};
    int opened=cir_index_open(&idx,types,VS_DESCRIPTOR,5,5,0);
    if (opened!=1) { if (opened==-2) c->limit=1;return 0; }
    int ok=0;
    for (size_t i=0;i<idx.count;i++) {
        struct cir_projection fields=cir_index_row(&idx,i);
        node t=fields.object;
        if (!identity_fields(t,project_at(&fields,4),project_at(&fields,1),
                project_at(&fields,2),VS_TYPE_SCHEMA)) goto done;
        const char *hash=project_string(&fields,4);
        node type=project_at(&fields,3);
        uint64_t kind = ailig_declaration_body(50,primitive_type(type),1,
            matches_id(project_string(&fields,0),VS_PURE),0);
        if (!kind || kind > 4) goto done;
        if (kind <= T_U64) { c->hash[kind] = hash; continue; }
        struct cir_projection sig;
        if (!project_shape(type,VS_SIGNATURE,5,&sig) ||
            !ailig_declaration_body(40,cir_label(project_string(&sig,0)),
                cir_label(project_string(&sig,2)),empty_array(project_at(&sig,1)),
                primitive_type(project_at(&sig,4)))) goto done;
        node args=project_at(&sig,3);
        if (!signature_types(args,7,NULL,0)) goto done;
        if (scope_put(c->signatures,hash,64,type - c->root) != 1) goto done;
    }
    ok=1;
done:
    cir_index_close(&idx);return ok;
}

#ifdef AILIG_NATIVE_TEMP
static int declaration_ports_owned(struct cir_check *c,node args,int signature) {
    const struct cj_context *ctx=cj_context(args);
    size_t count=cj_count(args);
    if (!args->ordinal || !cj_span(args)) return 0;
    const struct ailig_word_region_v1 grants[]={{args,3*(size_t)cj_span(args),8,0},
        {ctx->src,ctx->size,1,0},{c->hash[1],c->hash[1]?64:0,1,0},
        {c->hash[2],c->hash[2]?64:0,1,0},{c->hash[3],c->hash[3]?64:0,1,0},{NULL,0,1,1}};
    const struct ailig_word_region_v1 sig_grants[]={grants[0],grants[1],{NULL,0,1,1}};
    unsigned mask=(c->hash[T_BOOL]!=NULL)|((c->hash[T_U32]!=NULL)<<1)|((c->hash[T_U64]!=NULL)<<2);
    const struct ailig_word_plan_v1 plan={.initial={1,mask},.regions=signature?sig_grants:grants,
        .region_count=signature?3:6,.fuel=256+3072*(uint64_t)count,
        .program_action=signature?228:227,.step=cir_name_step};
    c->params=NULL;
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,signature?4:32,
        ailig_temp_resize,&c->parameter_workspace,signature?2:5);
    c->params=c->parameter_workspace.base;
    c->params_capacity=c->parameter_workspace.bytes/sizeof(*c->params);
    if (got.status==3) c->limit=1;
    return !got.status && got.value==1;
}
#endif

static int declare_ports(struct cir_check *c, struct records *table, const char *name,
                         node args, unsigned result, int signature) {
    if (!array_node(args) || !ailig_declaration_body(42,table->params_used,cj_count(args),0,0)) return 0;
#ifdef AILIG_NATIVE_TEMP
    if (!declaration_ports_owned(c,args,signature)) return 0;
#else
    if (cj_count(args)>c->params_capacity) {
        struct parameter *p = temp_resize(c->params,c->params_capacity*sizeof(*p),
                                                cj_count(args)*sizeof(*p));
        if (!p) { c->limit = 1; return 0; }
        c->params = p;
        c->params_capacity=cj_count(args);
    }
    if (signature) {
        unsigned mask=(c->hash[T_BOOL]!=NULL)|((c->hash[T_U32]!=NULL)<<1)|((c->hash[T_U64]!=NULL)<<2);
        if (!signature_types(args,mask,c->params,1)) return 0;
    } else if (!named_ports(c,args,c->params)) return 0;
#endif
    int rc = records_put(table,name,strlen(name),result,c->params,cj_count(args));
    if (rc < 0) c->limit = 1;
    return rc == 1;
}

static int cir_exports_match(const struct cir_array_index *idx,node entries) {
    if (idx->width!=3 || !array_node(entries) || !cj_count(entries)) return 0;
#ifdef AILIG_NATIVE_TEMP
    const struct cj_context *ctx=cj_context(idx->array);
    if (ctx!=cj_context(entries)) return 0;
    const struct ailig_word_region_v1 grants[]={{idx->array,3*(size_t)cj_span(idx->array),8,0},
        {idx->rows,4*idx->count,8,0},{entries,3*(size_t)cj_span(entries),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={idx->count},.regions=grants,.region_count=6,
        .fuel=128+1024*(uint64_t)idx->count,.program_action=171,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,32,ailig_temp_resize,&unused,5);
    return !got.status && got.value==1;
#else
    node entry=entries+1;
    for (size_t i=0;i<idx->count;i++) {
        struct cir_projection fn=cir_index_row(idx,i);
        const char *name=project_string(&fn,1);
        char flag=*cj_raw(project_at(&fn,0));
        int selected=entry<cj_end(entries) && cj_text(entry) && !strcmp(cj_text(entry),name);
        uint64_t action=ailig_declaration_body(43,flag,selected,1,0);
        if (!action) return 0;
        if (action==2) entry=cj_next(entry,cj_end(entries));
    }
    return entry==cj_end(entries);
#endif
}

#ifdef AILIG_NATIVE_TEMP
/* Exact lookup and distinct-reference publication are one checked effect. */
static uint64_t signature_mark_verified(struct scope *signatures,const char *key,size_t span,size_t *used) {
    const struct ailig_word_region_v1 grants[]={{key,strlen(key),1,0},
        {signatures->slots,signatures->used*sizeof(struct slot),1,1},
        {signatures->buckets,2*signatures->capacity,4,0},{used,1,8,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={signatures->used,span},
        .regions=grants,.region_count=5,.fuel=1024+512*(uint64_t)signatures->capacity,
        .program_action=241,.step=cir_name_step};
    struct ailig_region_v1 owners[5]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,16,ailig_temp_resize,owners);
    return got.status?0:got.value;
}
#endif

static int check_interface(struct cir_check *c, node api, node entries) {
    struct cir_projection fields;
    if (!project_shape(api,VS_INTERFACE,7,&fields) ||
        !identity_fields(api,project_at(&fields,2),project_at(&fields,4),
            project_at(&fields,5),VS_INTERFACE_SCHEMA) ||
        !identifier(project_string(&fields,1)) || !matches_id(project_string(&fields,3),VS_PURE) ||
        !check_types(c,project_at(&fields,6)) || !array_node(entries) || !cj_count(entries)) return 0;
    node functions=project_at(&fields,0);
    struct cir_array_index idx={0};
    int opened=cir_index_open(&idx,functions,VS_FUNCTION,3,2,1);
    if (opened!=1) { if (opened==-2) c->limit=1;return 0; }
    int ok=0;
    if (!cir_exports_match(&idx,entries)) goto done;
    size_t used=0;
    for (size_t i=0;i<idx.count;i++) {
        struct cir_projection fn=cir_index_row(&idx,i);
        const char *name=project_string(&fn,1),*key=project_string(&fn,2);
#ifdef AILIG_NATIVE_TEMP
        uint64_t verified=signature_mark_verified(c->signatures,key,cj_span(c->root),&used);
        if (!verified) goto done;
        node type=c->root+(verified-1);
#else
        if (strlen(key) != 64 || !c->signatures->used) goto done;
        struct slot *slot = find(c->signatures,key,64);
        if (!slot) goto done;
        /* Node indexes fit in 32 bits. Mark referenced function descriptors. */
        uint64_t marked=ailig_cell_read(&slot->value,0);
        uint64_t next=ailig_module_main(815,marked,cj_span(c->root));
        if (next==UINT64_MAX) goto done;
        node type=c->root+(uint32_t)next;
        ailig_cell_mark(&slot->value,&used,next);
#endif
        struct cir_projection sig;
        if (!project_shape(type,VS_SIGNATURE,5,&sig)) goto done;
        unsigned result=primitive_type(project_at(&sig,4));
        if (!c->hash[result] || !declare_ports(c,c->functions,name,project_at(&sig,3),result,1))
            goto done;
    }
    ok=used == c->signatures->used;
#ifdef AILIG_NATIVE_TEMP
    if (ok && c->retain_cfg) c->api=fields;
#endif
done:
    cir_index_close(&idx);return ok;
}

static inline uint64_t cir_binding_reference(struct scope *locals,struct scope *params,const char *s) {
    size_t n=strlen(s);
    if (n<6) return UINT64_MAX;
    uint64_t mode=ailig_declaration_body(45,cir_word(s+n-6,6),cir_word(s,6),n,0);
    uint64_t value=mode&1?scope_get(locals,s,n-6):UINT64_MAX;
    if (value==UINT64_MAX && (mode&2)) value=scope_get(params,s+6,n-6);
    return value;
}
static uint64_t cir_binding(struct scope *locals,struct scope *params,const char *s) {
#ifdef AILIG_NATIVE_TEMP
    size_t n=strlen(s);
    const struct ailig_word_region_v1 grants[]={{s,n,1,0},
        {locals?locals->slots:NULL,locals?locals->used*sizeof(struct slot):0,1,0},
        {locals?locals->buckets:NULL,locals?2*locals->capacity:0,4,0},
        {params?params->slots:NULL,params?params->used*sizeof(struct slot):0,1,0},
        {params?params->buckets:NULL,params?2*params->capacity:0,4,0},{NULL,0,4,1}};
    size_t cap=(locals?locals->capacity:0)+(params?params->capacity:0);
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=6,
        .fuel=2048+1024*(uint64_t)cap,.program_action=166,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,32,ailig_temp_resize,&unused,5);
    return got.status?UINT64_MAX:got.value;
#else
    return cir_binding_reference(locals,params,s);
#endif
}

static inline unsigned source_type(struct cir_check *c, node ref, int port) {
    struct cir_projection fields;
    if (!project_shape(ref,port?VS_NAMED_REF:VS_REF,2+port,&fields)) return 0;
    const char *s=project_string(&fields,port);
    uint64_t type=cir_binding(c->locals,c->parameters,s);
    return (unsigned)ailig_module_main(831,type,port_hash(c,project_string(&fields,1+port)));
}

#ifdef AILIG_NATIVE_TEMP
static uint64_t cir_numeric_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==159) return ailig_declaration_body(47,a,b,c,0);
    if (action==98) return ailig_declaration_body(49,a,b,0,0);
    return ailig_graph_main(action,a,b,c);
}
static int cir_numeric_materialize(const char *raw,size_t size,node array,unsigned type,
                                   uint64_t *values,size_t count) {
    const struct ailig_word_region_v1 grants[]={{raw,size,1,0},
        {array,array?3*(size_t)cj_span(array):0,8,0},{values,count,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={type,array!=NULL},.regions=grants,.region_count=4,
        .fuel=128+16*(uint64_t)size+64*(uint64_t)count,.program_action=157,.step=cir_numeric_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    return !got.status && got.value==1;
}
#endif

static int cir_literal(node v, unsigned type, uint64_t *value) {
    if (!v || !cj_bytes(v)) return 0;
#ifdef AILIG_NATIVE_TEMP
    uint64_t unused;
    return cir_numeric_materialize(cj_raw(v),cj_bytes(v),NULL,type,value?value:&unused,1);
#else
    uint64_t number = 0;
    for (size_t i = 0; i < cj_bytes(v); ++i) {
        unsigned char byte = cj_raw(v)[i];
        if (!ailig_declaration_body(47,type,byte,number,0)) return 0;
        if (type == T_BOOL) { number = byte == 't'; break; }
        number = ailig_declaration_body(49,number,byte,0,0);
    }
    if (value) *value = number;
    return 1;
#endif
}

/* Pack the three ASCII components without truncation. AILIG event 37
   validates the input and output types and returns the instruction bytes.
   Zero rejects the CIR. One is valid CIR outside this backend's subset. */
static inline int scalar_mnemonic_reference(const char *op,unsigned a,unsigned b,unsigned out,
                                              uint64_t parts[4]) {
    parts[0]=parts[1]=parts[2]=0;
    parts[3]=100*a+10*b+out;
    unsigned part=0,length=0;
    for (;*op;++op) {
        uint64_t step=ailig_module_main(855,part|((uint64_t)length<<8),(unsigned char)*op);
        if (!step || step==UINT64_MAX) return 0;
        switch (step&255) {
        case 1: parts[part]|=(uint64_t)(unsigned char)*op<<(8*length); break;
        case 2: parts[3]|=(uint64_t)(unsigned char)*op<<(16+8*(length-8)); break;
        case 3: break;
        default: return 0;
        }
        part=(step>>8)&255;
        length=step>>16;
    }
    return length && part;
}

static int scalar_mnemonic(const char *op,unsigned a,unsigned b,unsigned out,uint64_t parts[4]) {
#ifdef AILIG_NATIVE_TEMP
    size_t n=strlen(op);
    const struct ailig_word_region_v1 grants[]={{op,n,1,0},{parts,4,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={a,b,out},.regions=grants,.region_count=3,
        .fuel=128+32*(uint64_t)n,.program_action=161,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
#else
    if (a>3 || b>3 || out>3) return 0;
    return scalar_mnemonic_reference(op,a,b,out,parts);
#endif
}
static inline uint64_t scalar_operation(const char *op,unsigned a,unsigned b,unsigned out) {
    uint64_t parts[4];
    if (!scalar_mnemonic(op,a,b,out,parts)) return 0;
    return ailig_declaration_body(37,parts[0],parts[2],parts[1],parts[3]);
}

/* The native argument validation plan binds an exact CIR array to its
   expected signature and two read-only scope indexes. The host only
   supplies grants and publishes the edge after successful validation. */
static inline int arguments_reference(struct cir_check *c,node args,
                                      const struct parameter *params,size_t count,int named) {
    size_t i=0;
    for (node a=args+1;a<cj_end(args);a=cj_next(a,cj_end(args)),++i) {
        if (i>=count) return 0;
        if (named) {
            char port[32];
            render(port,sizeof(port),"arg%04u",(unsigned)i);
            if (strcmp(str_field(a,"name"),port)) return 0;
        }
        if (source_type(c,a,named)!=parameter_type(params+i)) return 0;
    }
    return i==count;
}

#ifdef AILIG_NATIVE_TEMP
static int arguments_plan(node args,const struct scope *l,const struct scope *p,size_t count,
                          unsigned mode,struct ailig_word_region_v1 records,
                          struct ailig_word_region_v1 catalog) {
    const struct ailig_word_region_v1 grants[]={{cj_raw(args),cj_bytes(args),1,0},
        {l?l->slots:NULL,l?l->used*sizeof(struct slot):0,1,0},
        {l?l->buckets:NULL,l?2*l->capacity:0,4,0},
        {p?p->slots:NULL,p?p->used*sizeof(struct slot):0,1,0},
        {p?p->buckets:NULL,p?2*p->capacity:0,4,0},records,catalog,{NULL,0,4,1}};
    uint64_t cap=(l?l->capacity:0)+(p?p->capacity:0);
    const struct ailig_word_plan_v1 plan={.initial={count,mode},.regions=grants,.region_count=8,
        .fuel=128+count*(4096+1024*cap),.program_action=167,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,128,ailig_temp_resize,&unused,7);
    return !got.status && got.value==1;
}
#endif

static inline int arguments_match(struct cir_check *c,node args,const struct parameter *params,
                           size_t count,int named) {
    if (!array_node(args) || cj_count(args)!=count || (count && !params) || (named!=0 && named!=1)) return 0;
#ifdef AILIG_NATIVE_TEMP
    unsigned char hashes[3][64]={{0}};
    for (unsigned i=0;i<3;i++) if (c->hash[i+1]) memcpy(hashes[i],c->hash[i+1],64);
    return arguments_plan(args,c->locals,c->parameters,count,(unsigned)named,
        (struct ailig_word_region_v1){params,count*sizeof(*params),1,0},
        (struct ailig_word_region_v1){hashes,sizeof hashes,1,0});
#else
    return arguments_reference(c,args,params,count,named);
#endif
}

static inline int entry_signature_match(const struct parameter *a,const struct parameter *b,size_t count) {
    if (count && (!a || !b)) return 0;
#ifdef AILIG_NATIVE_TEMP
    const struct ailig_word_region_v1 grants[]={{a,count*14,8,0},{b,count*14,8,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={count},.regions=grants,.region_count=3,
        .fuel=128+16*(uint64_t)count,.program_action=168,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
#else
    for (size_t j=0;j<count;j++)
        if (!parameter_type(a+j) || parameter_type(a+j)>T_U64 || parameter_type(a+j)!=parameter_type(b+j)) return 0;
    return 1;
#endif
}

#ifdef AILIG_NATIVE_TEMP
/* Resolve a canonical target once, with exact record and parameter grants.
   AILIG verifies arity, result and signature range before exposing IDs. */
static int target_signature_plan(const struct records *r,const char *name,size_t argc,
                                  unsigned result,unsigned mode,uint64_t target[4]) {
    const struct scope *ids=r->ids;
    const struct ailig_word_region_v1 grants[]={{name,strlen(name),1,0},
        {ids->slots,ids->used*sizeof(struct slot),1,0},{ids->buckets,2*ids->capacity,4,0},
        {r->items,2*ids->used,8,0},{target,4,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={ids->used,r->params_used,argc,result,mode},.regions=grants,.region_count=6,
        .fuel=2048+1024*(uint64_t)ids->capacity,.program_action=178,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,32,ailig_temp_resize,&unused,5);
    return !got.status && got.value==1;
}

/* Resolve and compare the entry signature in one AILIG decision.
   Zero rejects; otherwise the entry ID is encoded as ID+1. */
static inline uint64_t entry_target_verified(const struct records *r,const char *name,
                                      const struct parameter *expected,size_t count) {
    const struct scope *ids=r->ids;
    const struct ailig_word_region_v1 grants[]={{name,strlen(name),1,0},
        {ids->slots,ids->used*sizeof(struct slot),1,0},{ids->buckets,2*ids->capacity,4,0},
        {r->items,2*ids->used,8,0},{NULL,0,8,0},
        {expected,count*14,8,0},{r->params,r->params_used*14,8,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={ids->used,r->params_used,count,0,1},.regions=grants,.region_count=8,
        .fuel=2048+1024*(uint64_t)ids->capacity+32*(uint64_t)count,.program_action=232,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,128,ailig_temp_resize,&unused,7);
    return got.status?0:got.value;
}

/* Both signature catalogs stay read-only. The entry decision reads their
   record ranges directly, eliminating the source slice as well. */
static uint64_t entry_arena_verified(const struct records *r,const char *name,
                                      const struct records *source,size_t index) {
    const struct scope *ids=r->ids;
    const struct ailig_word_region_v1 grants[]={{name,strlen(name),1,0},
        {ids->slots,ids->used*sizeof(struct slot),1,0},{ids->buckets,2*ids->capacity,4,0},
        {r->items,2*ids->used,8,0},{source->items,2*source->ids->used,8,0},
        {source->params,source->params_used*14,8,0},{r->params,r->params_used*14,8,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={ids->used,r->params_used,index,source->ids->used,source->params_used},
        .regions=grants,.region_count=8,
        .fuel=2048+1024*(uint64_t)ids->capacity+32*(uint64_t)source->params_used,.program_action=236,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,128,ailig_temp_resize,&unused,7);
    return got.status?0:got.value;
}

/* A bounded continuation consumes the verified target record, full arena
   and reference scopes. No C parameter slicing or named-mode decision. */
static uint64_t bound_arguments_verified(struct cir_check *c,node args,const struct records *r,
                                         const uint64_t target[4],unsigned result) {
    if (!array_node(args)) return 0;
    struct {unsigned char hashes[3][64];uint64_t target[5];} catalog={0};
    _Static_assert(sizeof catalog==232,"bound argument catalog ABI");
    for (unsigned i=0;i<3;i++) if (c->hash[i+1]) memcpy(catalog.hashes[i],c->hash[i+1],64);
    memcpy(catalog.target,target,4*sizeof(uint64_t));catalog.target[4]=r->ids->used;
    const struct scope *l=c->locals,*p=c->parameters;
    size_t count=cj_count(args);
    const struct ailig_word_region_v1 grants[]={{cj_raw(args),cj_bytes(args),1,0},
        {l?l->slots:NULL,l?l->used*sizeof(struct slot):0,1,0},
        {l?l->buckets:NULL,l?2*l->capacity:0,4,0},
        {p?p->slots:NULL,p?p->used*sizeof(struct slot):0,1,0},
        {p?p->buckets:NULL,p?2*p->capacity:0,4,0},
        {r->params,r->params_used*sizeof(struct parameter),1,0},
        {&catalog,sizeof catalog,1,0},{NULL,0,4,1}};
    uint64_t cap=(l?l->capacity:0)+(p?p->capacity:0);
    const struct ailig_word_plan_v1 plan={.initial={count,result},.regions=grants,.region_count=8,
        .fuel=512+count*(4096+1024*cap),.program_action=233,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,128,ailig_temp_resize,&unused,7);
    return got.status?0:got.value;
}

static uint64_t verified_argument_target(struct cir_check *c,node args,const struct records *r,
                                         const char *to,unsigned result) {
    uint64_t target[4]={0};
    if (!array_node(args) || !target_signature_plan(r,to,0,0,1,target)) return 0;
    return bound_arguments_verified(c,args,r,target,result);
}
#endif

static int check_args(struct cir_check *c, node args, struct records *table,
                      const char *from, const char *to, unsigned result) {
#ifdef AILIG_NATIVE_TEMP
    (void)from;
    uint64_t verified=verified_argument_target(c,args,table,to,result);
    if (!verified) return 0;
    uint32_t id=(uint32_t)(verified-1);
    int rc=append_edges(table,result?c->function_index:c->block_index,&id,1);
#else
    uint64_t id = scope_get(table->ids,to,strlen(to));
    if (id == UINT64_MAX || !array_node(args)) return 0;
    struct signature_view sig=signature_at(&table->items[id]);
    if (!ailig_declaration_body(44,cj_count(args),sig.count,result,sig.result) ||
        !arguments_match(c,args,sig.count?table->params+sig.first:NULL,sig.count,result!=0)) return 0;
    int rc = records_edge(table,from,strlen(from),to,strlen(to));
#endif
    if (rc == -2) c->limit = 1;
    return rc == 0;
}

/* Collective operation/terminator projection and semantic/lowering recipes.
   Native rows contain checked relative indexes; the portable path computes
   them independently. Semantic effects still execute in source order. */
static const char *recipe_text(node v) {
    const char *s=cj_text(v);return s?s:"";
}
static struct cir_op_view recipe_operation_at(const struct cir_recipe_index *idx,size_t i) {
    const uint64_t *r=idx->rows+8*i;
    node root=idx->root;
    unsigned call=r[1]==6;
    return (struct cir_op_view){.inputs=root+r[4+call],.outputs=root+r[6+call],
        .effects=root+r[2+call],.op=recipe_text(root+r[5+call]),
        .id=recipe_text(root+r[3+call]),.callee=call?recipe_text(root+r[2]):"",
        .schema=call?VS_CALL:VS_OPERATION};
}
static struct cir_term_view recipe_terminator_at(const struct cir_recipe_index *idx) {
    const uint64_t *r=idx->rows;
    node root=idx->root;
    struct cir_term_view t={0};
    switch (r[1]) {
    case 2: t.schema=VS_RETURN;t.kind=recipe_text(root+r[2]);t.value=root+r[3];break;
    case 3: t.schema=VS_JUMP;t.kind=recipe_text(root+r[3]);t.yes_args=root+r[2];t.yes=recipe_text(root+r[4]);break;
    case 6: t.schema=VS_BRANCH;t.kind=recipe_text(root+r[5]);t.condition=root+r[2];
        t.no_args=root+r[3];t.no=recipe_text(root+r[4]);t.yes_args=root+r[6];t.yes=recipe_text(root+r[7]);break;
    default: break;
    }
    return t;
}
static int cir_recipe_open(const struct cir_check *c,struct cir_recipe_index *idx,node v,
                           unsigned mode,unsigned result) {
    if (!v || mode>1 || (!mode && !array_node(v))) return 0;
    size_t count=mode?1:cj_count(v);
    *idx=(struct cir_recipe_index){.root=v,.count=count};
#ifdef AILIG_NATIVE_TEMP
    if (!v->ordinal || !cj_span(v)) goto bad;
    const struct cj_context *ctx=cj_context(v);
    char schemas[5][VS_CAP]={{0}};
    const unsigned ids[]={VS_OPERATION,VS_CALL,VS_RETURN,VS_JUMP,VS_BRANCH};
    for (unsigned i=0;i<5;i++) if (!validation_string(ids[i],schemas[i])) goto bad;
    unsigned char hashes[3][64]={{0}};
    for (unsigned i=0;i<3;i++) if (c->hash[i+1]) memcpy(hashes[i],c->hash[i+1],64);
    uint64_t output_type=result;
    const struct ailig_word_region_v1 grants[]={{v,3*(size_t)cj_span(v),8,0},
        {ctx->strings,ctx->size,1,0},{schemas,sizeof schemas,1,0},{NULL,0,1,1},
        {ctx->src,ctx->size,1,0},{NULL,0,1,1},{hashes,sizeof hashes,1,0},{&output_type,1,8,0}};
    const struct ailig_word_plan_v1 plan={.initial={mode,count},.regions=grants,.region_count=8,
        .fuel=512+8192*(uint64_t)count,.program_action=229,.step=cir_name_step};
    struct ailig_region_v1 owners[8]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,40,ailig_temp_resize,owners);
    idx->row_owner=owners[3];idx->plan_owner=owners[5];
    if (got.status==3) {cir_recipe_close(idx);return -2;}
    if (got.status || got.value!=1) goto bad;
    if (idx->row_owner.bytes!=64*count || idx->plan_owner.bytes!=24*count) __builtin_trap();
    idx->rows=idx->row_owner.base;idx->plans=idx->plan_owner.base;
#else
    idx->rows=count?table_new(8*count,sizeof(uint64_t)):NULL;
    idx->plans=count?table_new(3*count,sizeof(uint64_t)):NULL;
    if (count && (!idx->rows || !idx->plans)) { cir_recipe_close(idx);return -2; }
    node item=mode?v:v+1;
    for (size_t i=0;i<count;i++) {
        unsigned width=cj_count(item),schema;
        if (!mode) schema=width==6?VS_CALL:VS_OPERATION;
        else if (width==2) schema=VS_RETURN;
        else if (width==3) schema=VS_JUMP;
        else if (width==6) schema=VS_BRANCH;
        else goto bad;
        struct cir_projection p;
        if ((!mode && width!=5 && width!=6) || !project_shape(item,schema,width,&p)) goto bad;
        uint64_t *r=idx->rows+8*i,*d=idx->plans+3*i;
        r[0]=(uint64_t)(item-v);r[1]=width;
        for (unsigned j=0;j<6;j++) r[2+j]=j<width?(uint64_t)(project_at(&p,j)-v):0;
        if (!mode) {
            struct cir_op_view op;
            if (!project_operation(item,&op)) goto bad;
            uint64_t family=cir_operation(op.op),program=ailig_module_main(799,family,cj_count(op.inputs));
            if (program==UINT64_MAX || op.schema!=(unsigned)(program&255)-1 ||
                !identifier(op.id) || !empty_array(op.effects)) goto bad;
            struct cir_projection output;
            if (!project_shape(op.outputs+1,VS_PORT,2,&output) ||
                !matches_id(project_string(&output,0),VS_VALUE)) goto bad;
            d[2]=port_hash(c,project_string(&output,1));
            if (!d[2]) goto bad;
            d[0]=program>>8;d[1]=ailig_module_main(775,family,cj_count(op.inputs));
        } else {
            struct cir_term_view t;
            if (!project_terminator(item,&t)) goto bad;
            uint64_t family=cir_terminator(t.kind),program=ailig_module_main(807,family,result);
            if (program==UINT64_MAX || t.schema!=(unsigned)(program&255)-1 ||
                (t.schema==VS_BRANCH && !strcmp(t.yes,t.no))) goto bad;
            d[0]=program>>8;d[1]=ailig_module_main(751,family,0);d[2]=0;
        }
        item=cj_next(item,cj_end(v));
    }
    if (item!=cj_end(v)) goto bad;
#endif
    return 1;
bad:
    cir_recipe_close(idx);return 0;
}

#ifdef AILIG_NATIVE_TEMP
/* Canonical scalar inputs share the argument plan's exact hash and scope
   lookup contract. A bare reference is used by return/branch effects. */
static inline int scalar_operands_plan(struct cir_check *c,node inputs,unsigned count,unsigned named,
                                 uint64_t types[2]) {
    const struct scope *l=c->locals,*p=c->parameters;
    unsigned char hashes[3][64]={{0}};
    if (!inputs || !count || count>2) return 0;
    for (unsigned i=0;i<3;i++) if (c->hash[i+1]) memcpy(hashes[i],c->hash[i+1],64);
    const struct ailig_word_region_v1 grants[]={{cj_raw(inputs),cj_bytes(inputs),1,0},
        {l?l->slots:NULL,l?l->used*sizeof(struct slot):0,1,0},
        {l?l->buckets:NULL,l?2*l->capacity:0,4,0},
        {p?p->slots:NULL,p?p->used*sizeof(struct slot):0,1,0},
        {p?p->buckets:NULL,p?2*p->capacity:0,4,0},
        {types,count,8,1},{hashes,sizeof hashes,1,0},{NULL,0,4,1}};
    uint64_t cap=(l?l->capacity:0)+(p?p->capacity:0);
    const struct ailig_word_plan_v1 plan={.initial={count,named},.regions=grants,.region_count=8,
        .fuel=128+count*(4096+1024*cap),.program_action=176,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,128,ailig_temp_resize,&unused,7);
    return !got.status && got.value==1;
}

static int scalar_effect_verified(struct cir_check *c,node inputs,unsigned count,
                                  unsigned named,const char *op,unsigned result) {
    const struct scope *l=c->locals,*p=c->parameters;
    unsigned char hashes[192+28]={0};
    if (!inputs || !count || count>2) return 0;
    for (unsigned i=0;i<3;i++) if (c->hash[i+1]) memcpy(hashes+64*i,c->hash[i+1],64);
    size_t length=op?strlen(op):0;
    if (length>28) return 0;
    if (length) memcpy(hashes+192,op,length);
    uint64_t scratch[4]={0,0,result,0};
    const struct ailig_word_region_v1 grants[]={{cj_raw(inputs),cj_bytes(inputs),1,0},
        {l?l->slots:NULL,l?l->used*sizeof(struct slot):0,1,0},
        {l?l->buckets:NULL,l?2*l->capacity:0,4,0},
        {p?p->slots:NULL,p?p->used*sizeof(struct slot):0,1,0},
        {p?p->buckets:NULL,p?2*p->capacity:0,4,0},
        {scratch,4,8,1},{hashes,192+length,1,0},{NULL,0,4,1}};
    uint64_t cap=(l?l->capacity:0)+(p?p->capacity:0);
    const struct ailig_word_plan_v1 plan={.initial={count,named},.regions=grants,.region_count=8,
        .fuel=1024+count*(4096+1024*cap),.program_action=231,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,128,ailig_temp_resize,&unused,7);
    return !got.status && got.value!=0;
}

static int scalar_literal_plan(struct cir_check *c,node inputs,const char *op,unsigned out) {
    unsigned char hashes[3][64]={{0}};
    for (unsigned i=0;i<3;i++) if (c->hash[i+1]) memcpy(hashes[i],c->hash[i+1],64);
    size_t bytes=cj_bytes(inputs);
    const struct ailig_word_region_v1 grants[]={{cj_raw(inputs),bytes,1,0},{op,strlen(op),1,0},
        {hashes,sizeof hashes,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={out},.regions=grants,.region_count=4,
        .fuel=512+32*bytes,.program_action=177,.step=cir_numeric_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    return !got.status && got.value==1;
}
#endif

/* Pure effect handlers consume already projected operands. Native AILIG
   controls the cursor, the continuation, and ordered publication. */
static int check_op_effect(struct cir_check *c,struct cir_op_view d,const char *fn,
                           unsigned effect,unsigned out) {
    const char *op=d.op;
    node in=d.inputs;
    switch (effect) {
    case 64:
        return check_args(c,in,c->functions,fn,d.callee,out);
    case 65: {
#ifdef AILIG_NATIVE_TEMP
        return scalar_literal_plan(c,in,op,out);
#else
        uint64_t kind=ailig_module_main(839,4,out);
        struct cir_projection literal;
        return matches_id(op+6,(unsigned)kind) && project_shape(in+1,VS_LITERAL,3,&literal) &&
            matches_id(project_string(&literal,1),VS_LITERAL_NAME) &&
            ailig_module_main(831,port_hash(c,project_string(&literal,2)),out) &&
            cir_literal(project_at(&literal,0),out,NULL);
#endif
    }
    case 66: case 67: {
#ifdef AILIG_NATIVE_TEMP
        return scalar_effect_verified(c,in,effect==66?1:2,1,op,out);
#else
        node first=in+1;
        unsigned a=source_type(c,first,1),b=0,arity=effect==66?1:2;
        uint64_t port=ailig_module_main(839,arity,0);
        if (!a || !matches_id(str_field(first,"name"),(unsigned)port)) return 0;
        if (arity==2) {
            node second=cj_end(first);
            b=source_type(c,second,1);
            if (!b || !matches_id(str_field(second,"name"),VS_RIGHT)) return 0;
        }
        return scalar_operation(op,a,b,out)!=0;
#endif
    }
    default: return 0;
    }
}

static int check_term_effect(struct cir_check *c,struct cir_term_view d,const char *name,
                             unsigned effect,unsigned result) {
    switch (effect) {
    case 64:
#ifdef AILIG_NATIVE_TEMP
        return scalar_effect_verified(c,d.value,1,0,NULL,result);
#else
        return ailig_module_main(831,source_type(c,d.value,0),result)!=0;
#endif
    case 65: return check_args(c,d.yes_args,c->blocks,name,d.yes,0);
    case 67:
#ifdef AILIG_NATIVE_TEMP
    {
        uint64_t yes=verified_argument_target(c,d.yes_args,c->blocks,d.yes,0);
        uint64_t no=verified_argument_target(c,d.no_args,c->blocks,d.no,0);
        if (!yes || !no) return 0;
        uint32_t ids[]={(uint32_t)(yes-1),(uint32_t)(no-1)};
        int rc=append_edges(c->blocks,c->block_index,ids,2);
        if (rc==-2) c->limit=1;
        return rc==0;
    }
#else
        return check_args(c,d.yes_args,c->blocks,name,d.yes,0);
#endif
    case 66:
#ifdef AILIG_NATIVE_TEMP
        return scalar_effect_verified(c,d.condition,1,0,NULL,T_BOOL);
#else
        return source_type(c,d.condition,0)==T_BOOL;
#endif
    case 68:
#ifdef AILIG_NATIVE_TEMP
        return 0; /* branch pair already handled by effect 67 */
#else
        return check_args(c,d.no_args,c->blocks,name,d.no,0);
#endif
    default: return 0;
    }
}

#ifdef AILIG_NATIVE_TEMP
/* Allocate once. AILIG builds the unique index with UNBOUND values;
   future names can be looked up but cannot resolve as typed operands.
   Only a successful continuation publishes each result type. */
static int cir_local_index_open(struct scope *s,struct scope *params,const struct cir_recipe_index *idx) {
    size_t count=idx->count;
    if (!s || s->used || s->capacity || count>MAX_ITEMS) return 0;
    if (!count) return 1;
    node v=idx->root;
    const struct cj_context *ctx=cj_context(v);
    const struct ailig_word_region_v1 grants[]={{idx->rows,8*count,8,0},
        {v,3*(size_t)cj_span(v),8,0},{ctx->strings,ctx->size,1,0},
        {NULL,0,1,1},{NULL,0,1,1},
        {params->slots,params->used*sizeof(*params->slots),1,0},{params->buckets,2*params->capacity,4,0}};
    const struct ailig_word_plan_v1 plan={.initial={count},.regions=grants,.region_count=7,
        .fuel=2048+128*(uint64_t)params->capacity+count*(4096+2048*(uint64_t)count),
        .program_action=226,.step=cir_name_step};
    struct ailig_region_v1 owners[7]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,24,ailig_temp_resize,owners);
    return scope_adopt(s,count,got,&owners[3],&owners[4]);
}

static int cir_local_scope_open(struct cir_check *c,const struct cir_recipe_index *idx) {
    return cir_local_index_open(c->locals,c->parameters,idx);
}

static uint64_t cir_effect_step(const struct cir_recipe_index *idx,struct scope *locals,
                                unsigned mode,uint64_t state[4]) {
    const struct ailig_word_region_v1 grants[]={{idx->plans,3*idx->count,8,0},
        {mode?NULL:locals->slots,mode?0:14*locals->used,8,1},{state,4,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={idx->count,mode},.regions=grants,.region_count=4,
        .fuel=128+128*(uint64_t)idx->count,.program_action=234,.step=cir_name_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    return got.status?0:got.value;
}

static int cir_effects(struct cir_check *c,const struct cir_recipe_index *idx,
                        const char *name,unsigned result,unsigned mode) {
    uint64_t state[4]={0};
    for (size_t budget=3*idx->count+2;budget;--budget) {
        uint64_t effect=cir_effect_step(idx,c->locals,mode,state);
        if (effect==1) return 1;
        if (effect<64 || effect>68 || state[0]>=idx->count) return 0;
        state[3]=(uint64_t)(mode?check_term_effect(c,recipe_terminator_at(idx),name,(unsigned)effect,result):
            check_op_effect(c,recipe_operation_at(idx,state[0]),name,(unsigned)effect,
                (unsigned)idx->plans[3*state[0]+2]));
    }
    return 0;
}
#else
static int check_op(struct cir_check *c,struct cir_op_view d,const char *fn,uint64_t program,unsigned out) {
    for (;program;program>>=8) {
        unsigned effect=program&255;
        if (effect==68) {
            if (matches_id(d.id,VS_PARAM) && scope_get(c->parameters,"value",5)!=UINT64_MAX) return 0;
            if (scope_put(c->locals,d.id,strlen(d.id),out)!=1) return 0;
        } else if (!check_op_effect(c,d,fn,effect,out)) return 0;
    }
    return 1;
}
#endif

static int check_block(struct cir_check *c, struct cir_projection fields, const char *fn, unsigned result) {
    node params=project_at(&fields,2),ops=project_at(&fields,1),term=project_at(&fields,3);
    if (!array_node(ops) || !array_node(params)) return 0;
    const char *name=project_string(&fields,0);
#ifdef AILIG_NATIVE_TEMP
    int bound=scope_from_signature_arena(c->parameters,c->blocks->items,records_count(c->blocks),
        c->blocks->params,c->blocks->params_used,c->block_index,cj_count(params),0,0);
#else
    const struct parameter *ports=NULL;
    uint64_t ignored=0;
    int count=records_get(c->blocks,name,strlen(name),&ignored,&ports);
    if (count<0 || (unsigned)count!=cj_count(params)) return 0;
    int bound=scope_from_parameters(c->parameters,ports,(size_t)count,0,0);
#endif
    if (bound!=1) { if (bound==-2) c->limit=1; return 0; }
    struct cir_recipe_index index={0};
    int opened=cir_recipe_open(c,&index,ops,0,result);
    if (opened!=1) { if (opened==-2) c->limit=1;return 0; }
#ifdef AILIG_NATIVE_TEMP
    int published=cir_local_scope_open(c,&index);
    if (published==-2) c->limit=1;
    int valid=published==1 && cir_effects(c,&index,fn,result,0);
#else
    int valid=1;
    for (size_t i=0;i<index.count;i++) {
        const uint64_t *recipe=index.plans+3*i;
        if (!check_op(c,recipe_operation_at(&index,i),fn,recipe[0],(unsigned)recipe[2])) { valid=0;break; }
    }
#endif
#ifdef AILIG_NATIVE_TEMP
    if (valid && c->cfg) {
        c->cfg[c->function_index].blocks[c->block_index].operations=index;
        index=(struct cir_recipe_index){0};
    }
#endif
    cir_recipe_close(&index);
    if (!valid) return 0;
    opened=cir_recipe_open(c,&index,term,1,result);
    if (opened!=1) { if (opened==-2) c->limit=1;return 0; }
#ifdef AILIG_NATIVE_TEMP
    valid=cir_effects(c,&index,name,result,1);
#else
    struct cir_term_view d=recipe_terminator_at(&index);
    uint64_t program=index.plans[0];
    for (;program;program>>=8) {
        if (!check_term_effect(c,d,name,program&255,result)) { valid=0;break; }
    }
#endif
#ifdef AILIG_NATIVE_TEMP
    if (valid && c->cfg) {
        c->cfg[c->function_index].blocks[c->block_index].terminator=index;
        index=(struct cir_recipe_index){0};
    }
#endif
    cir_recipe_close(&index);
    return valid;
}

#ifdef AILIG_NATIVE_TEMP
/* The plan owns the ordering and publishes only a complete request list.
   Host code binds each request to its typed effect and stops on failure. */
static inline int cir_control_schedule(size_t count,unsigned mode,struct ailig_region_v1 *owner) {
    const struct ailig_word_region_v1 grant={NULL,0,4,1};
    const struct ailig_word_plan_v1 plan={.initial={mode,count},.regions=&grant,.region_count=1,
        .fuel=128+64*(uint64_t)count,.program_action=189,.step=cir_name_step};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,1,ailig_temp_resize,owner,0);
    size_t expected=(count+1)*(mode?2:1);
    if (got.status || got.value!=expected || owner->bytes!=4*expected) {
        if (ailig_region_resize_v1(owner,0,0,ailig_temp_resize)) __builtin_trap();
        return got.status==3?-2:0;
    }
    return 1;
}

/* Reserve the traversal and optional retained metadata table together.
   V6 returns both owners, including failure; publish neither on failure. */
static int cir_control_schedule_owned(size_t count,unsigned mode,unsigned retain,size_t stride,
                                        struct ailig_region_v1 *schedule,struct ailig_region_v1 *table) {
    const struct ailig_word_region_v1 grants[]={{NULL,0,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={mode,count,[11]=retain,[12]=stride},
        .regions=grants,.region_count=2,.fuel=256+96*(uint64_t)count,.program_action=238,.step=cir_name_step};
    struct ailig_region_v1 owners[2]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,3,ailig_temp_resize,owners);
    size_t expected=(count+1)*(mode?2:1);
    if (got.status || got.value!=expected || owners[0].bytes!=4*expected ||
        owners[1].bytes!=(retain?count*stride:0)) {
        release_owned_four(&owners[0],&owners[1],NULL,NULL);
        return got.status==3 || got.value==UINT64_MAX?-2:0;
    }
    *schedule=owners[0];*table=owners[1];
    return 1;
}
#endif

#ifdef AILIG_NATIVE_TEMP
static int body_binding_verified(struct cir_projection fields,node api,const struct scope *functions,size_t index) {
    node v=fields.object;
    const struct cj_context *ctx=cj_context(v);
    const struct ailig_word_region_v1 grants[]={{v,3*(size_t)cj_span(v),8,0},
        {ctx->src,ctx->size,1,0},{ctx->strings,ctx->size,1,0},
        {functions->slots,functions->used*sizeof(struct slot),1,0},
        {functions->buckets,2*functions->capacity,4,0},{cj_raw(api),cj_bytes(api),1,0},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={fields.field[4],fields.field[3],fields.field[0],index,functions->used},
        .regions=grants,.region_count=7,
        .fuel=1024+cj_bytes(api)+512*(uint64_t)functions->capacity,.program_action=240,.step=cir_name_step};
    struct ailig_region_v1 owners[7]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,64,ailig_temp_resize,owners);
    return !got.status && got.value==1;
}
#endif

static int check_body(struct cir_check *c, struct cir_projection fields, node api, size_t index) {
    if (!identity_fields(fields.object,project_at(&fields,1),project_at(&fields,5),
            project_at(&fields,6),VS_BODY_SCHEMA)) return 0;
    node blocks=project_at(&fields,0);
    const char *fn=project_string(&fields,3),*entry=project_string(&fields,2);
#ifdef AILIG_NATIVE_TEMP
    if (!body_binding_verified(fields,api,c->functions->ids,index)) return 0;
#else
    node copy=project_at(&fields,4);
    if (cj_bytes(copy) != cj_bytes(api) || memcmp(cj_raw(copy),cj_raw(api),cj_bytes(api)) ||
        scope_get(c->functions->ids,fn,strlen(fn)) != index || !array_node(blocks)) return 0;
#endif
    struct cir_array_index idx={0};
    int opened=cir_index_open(&idx,blocks,VS_BLOCK,4,1,1);
    if (opened!=1) { if (opened==-2) c->limit=1;return 0; }
    int ok=0;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 schedule={0},table={0};
    int scheduled=cir_control_schedule_owned(idx.count,1,c->cfg!=NULL,sizeof(struct cir_verified_block),&schedule,&table);
    if (scheduled!=1) {if (scheduled==-2) c->limit=1;goto native_done;}
    uint64_t id=UINT64_MAX;
    struct signature_view sig=signature_at(&c->functions->items[index]);
    c->function_index=index;
    if (c->cfg) {
        struct cir_verified_cfg *cfg=c->cfg+index;
        cfg->vertices=idx.count;
        cfg->blocks=table.base;cfg->block_owner=table;
        table=(struct ailig_region_v1){0};
    }
    for (size_t j=0;j<schedule.bytes/4;j++) {
        uint32_t request=((const uint32_t *)schedule.base)[j];
        size_t row=request>>3;
        switch (request&7) {
        case 2: {
            if (row>=idx.count) goto native_done;
            struct cir_projection block=cir_index_row(&idx,row);
            if (!declare_ports(c,c->blocks,project_string(&block,0),project_at(&block,2),0,0)) goto native_done;
            break;
        }
        case 3: {
            uint64_t verified=entry_arena_verified(c->blocks,entry,c->functions,index);
            if (!verified) goto native_done;
            id=verified-1;
            break;
        }
        case 4: {
            if (row>=idx.count) goto native_done;
            c->block_index=row;
            c->locals=scope_new();c->parameters=scope_new();
            if (!c->locals || !c->parameters) c->limit=1;
            int checked=!c->limit && check_block(c,cir_index_row(&idx,row),fn,sig.result);
            scope_free(c->locals);scope_free(c->parameters);
            if (!checked) goto native_done;
            break;
        }
        case 5: {
            int status=advance_row(c->blocks,records_count(c->blocks));
            uint32_t root=(uint32_t)id;
            if (!status) status=graph_walk(records_count(c->blocks),c->blocks->offsets,
                c->blocks->edge_count,c->blocks->edges,1,&root);
            if (status==-2) c->limit=1;
            ok=status==0;
            if (ok && c->cfg) {
                struct records *r=c->blocks;
                struct cir_verified_cfg *cfg=c->cfg+index;
                cfg->edge_count=r->edge_count;cfg->entry=id;cfg->offsets=r->offsets;
                cfg->offset_owner=r->offset_owner;cfg->edges=r->edge_owner;cfg->signatures=r->signature_owner;
                cfg->parameters=r->parameter_owner;cfg->params_used=r->params_used;
                cfg->index=idx;idx=(struct cir_array_index){0};
                r->offsets=NULL;r->edges=NULL;r->items=NULL;r->params=NULL;
                r->offset_owner=r->edge_owner=r->signature_owner=r->parameter_owner=(struct ailig_region_v1){0};
            }
            goto native_done;
        }
        default: goto native_done;
        }
    }
native_done:
    release_owned_four(&schedule,&table,NULL,NULL);
#else
    for (size_t i=0;i<idx.count;i++) {
        struct cir_projection block=cir_index_row(&idx,i);
        const char *name=project_string(&block,0);
        if (!declare_ports(c,c->blocks,name,project_at(&block,2),0,0)) goto done;
    }
    size_t length = strlen(entry);
    uint64_t id = scope_get(c->blocks->ids,entry,length);
    if (id == UINT64_MAX) goto done;
    struct signature_view sig=signature_at(&c->functions->items[index]), head=signature_at(&c->blocks->items[id]);
    if (!ailig_declaration_body(44,sig.count,head.count,0,0)) goto done;
    if (!entry_signature_match(sig.count?c->functions->params+sig.first:NULL,
            head.count?c->blocks->params+head.first:NULL,sig.count)) goto done;
    for (size_t i=0;i<idx.count;i++) {
        c->locals = scope_new();
        c->parameters = scope_new();
        if (!c->locals || !c->parameters) c->limit = 1;
        int block_ok = !c->limit && check_block(c,cir_index_row(&idx,i),fn,sig.result);
        scope_free(c->locals);
        scope_free(c->parameters);
        if (!block_ok) goto done;
    }
    int status = records_walk(c->blocks,&entry,&length,1);
    if (status == -2) c->limit = 1;
    ok=status==0;
done:
#endif
    cir_index_close(&idx);return ok;
}

static int check_linked(struct cir_check *c) {
    node root = c->root;
    struct cir_projection fields;
    if (!project_shape(root,VS_LINKED,6,&fields) ||
        !identity_fields(root,project_at(&fields,3),project_at(&fields,4),
            project_at(&fields,5),VS_LINKED_SCHEMA)) return 0;
    node api=project_at(&fields,2),bodies=project_at(&fields,0);
    if (!check_interface(c,api,project_at(&fields,1)) || !array_node(bodies) ||
        cj_count(bodies) != records_count(c->functions)) return 0;
    struct cir_array_index idx={0};
    int opened=cir_index_open(&idx,bodies,VS_BODY,7,4,1);
    if (opened!=1) { if (opened==-2) c->limit=1;return 0; }
    int ok=0;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 schedule={0},table={0};
    int scheduled=cir_control_schedule_owned(idx.count,0,c->retain_cfg,sizeof(struct cir_verified_cfg),&schedule,&table);
    if (scheduled!=1) {if (scheduled==-2) c->limit=1;goto done;}
    if (c->retain_cfg) {
        c->cfg=table.base;c->cfg_owner=table;c->cfg_count=idx.count;
        table=(struct ailig_region_v1){0};
    }
    for (size_t j=0;j<schedule.bytes/4;j++) {
        uint32_t request=((const uint32_t *)schedule.base)[j];
        size_t row=request>>3;
        if ((request&7)==4) {
            if (row>=idx.count) goto done;
            c->blocks=records_new();
            if (!c->blocks) {c->limit=1;goto done;}
            int checked=check_body(c,cir_index_row(&idx,row),api,row);
            records_free(c->blocks);
            if (!checked) goto done;
        } else if (request==5) {
            int status=records_walk(c->functions,NULL,NULL,0);
            if (status==-2) c->limit=1;
            ok=status==0;
            if (ok && c->retain_cfg) {
                c->linked=fields;c->body_index=idx;idx=(struct cir_array_index){0};
            }
            goto done;
        } else goto done;
    }
done:
    release_owned_four(&schedule,&table,NULL,NULL);
#else
    for (size_t i=0;i<idx.count;i++) {
        c->blocks=records_new();
        if (!c->blocks) {c->limit=1;goto done;}
        int checked=check_body(c,cir_index_row(&idx,i),api,i);
        records_free(c->blocks);
        if (!checked) goto done;
    }
    int status=records_walk(c->functions,NULL,NULL,0);
    if (status==-2) c->limit=1;
    ok=status==0;
done:
#endif
    cir_index_close(&idx);return ok;
}

#include "amd64.inc"
#include "memory.inc"

#ifdef AILIG_NATIVE_TEMP
static uint64_t document_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==847 || action==199) return ailig_module_main(action,a,b);
    return ailig_graph_main(action,a,b,c);
}

/* Bind the parsed immutable arenas; the AILIG continuation derives
   routing and validates complete consumption before requesting an effect. */
static uint64_t document_request(const struct cj_parser *p,unsigned want,uint64_t phase,int response) {
    static const char bank[]="schema\0interface\0profile\0ailig.structured-memory-module/0.4\0freestanding";
    const struct ailig_word_region_v1 grants[]={{p->nodes,3*p->used,8,0},
        {p->nodes?p->strings:NULL,p->nodes?p->size:0,1,0},{p->src,p->size,1,0},
        {bank,sizeof bank,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={phase,want,(uint64_t)(int64_t)response,
        p->has_null!=0,[9]=p->pos,[10]=p->size},.regions=grants,.region_count=5,
        .fuel=512+512*(uint64_t)p->used,.program_action=237,.step=document_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,16,ailig_temp_resize,&unused,4);
    return got.status?0:got.value;
}

/* The document continuation owns routing and the optional emission gate.
   Host bindings own parser/records lifetimes, released exactly once below. */
static int native_process_cir(const char *data,size_t length,struct json_buf *assembly) {
    struct cj_parser p={.src=data,.size=length};
    struct cir_check c={.retain_cfg=assembly!=NULL};
    int status=-1,response=0;
    uint64_t phase=0;
    for (unsigned budget=0;budget<4;budget++) {
        uint64_t request=document_request(&p,assembly!=NULL,phase,response);
        if (!request) break;
        phase=(uint32_t)request;
        switch (phase) {
        case 1:
            response=cj_parse(&p,0);
            if (p.limit) response=-2;
            break;
        case 2:
            c.root=p.nodes;c.signatures=scope_new();c.functions=records_new();
            if (!c.signatures || !c.functions) c.limit=1;
            response=!c.limit && check_linked(&c)?0:-1;
            if (c.limit) response=-2;
            break;
        case 3: case 4:
            response=freestanding_process(phase==4,data,length,p.nodes,assembly);break;
        case 5:
            response=assembly_amd64(&c,assembly);break;
        case 6: status=(int32_t)(request>>32);goto done;
        default: goto done;
        }
    }
done:
    c.params=NULL;
    if (ailig_region_resize_v1(&c.parameter_workspace,0,0,ailig_temp_resize)) __builtin_trap();
    scope_free(c.signatures);records_free(c.functions);
    cir_verified_release(c.cfg,c.cfg_count,&c.cfg_owner);cir_index_close(&c.body_index);
    cj_release_nodes(&p);
    return p.limit?-2:status;
}
#else
static int portable_process_cir(const char *data,size_t length,struct json_buf *assembly) {
    struct cj_parser p = {.src=data, .size=length, .strings=temp_resize(NULL,0,length)};
    if (!p.strings) return -2;
    memcpy(p.strings,data,length);
    int status = -1;
    if (cj_parse(&p,0) && p.pos == length) {
        unsigned flags=(unsigned)matches_id(str_field(p.nodes,"schema"),VS_MEMORY_SCHEMA) |
            (2u*(unsigned)matches_id(str_field(member(p.nodes,"interface"),"profile"),VS_FREESTANDING)) |
            (4u*(unsigned)(p.has_null!=0));
        uint64_t route=ailig_module_main(847,flags,0);
        if (route==2 || route==3) {
            status=freestanding_process(route==3,data,length,p.nodes,assembly);
            goto finished;
        }
        if (route!=1) goto finished;
        struct cir_check c = {.root=p.nodes,
                              .signatures=scope_new(), .functions=records_new()};
        if (!c.signatures || !c.functions) c.limit = 1;
        if (!c.limit && check_linked(&c)) status = assembly ? assembly_amd64(&c,assembly) : 0;
        if (c.limit) status = -2;
        temp_release(c.params,c.params_capacity*sizeof(*c.params));
        scope_free(c.signatures);
        records_free(c.functions);
    }
finished:
    cj_release_nodes(&p);
    temp_release(p.strings,length);
    return p.limit ? -2 : status;
}
#endif

/* Zero is valid, -1 is malformed or unsupported, -2 is a resource limit. */
int layout_process_cir(const char *data, size_t length, struct layout_output *assembly) {
    if (!output_ready(assembly)) return -1;
    if (!data || !length) return -1;
    if (length > CIR_LIMIT) return -2;
    struct json_buf pending=output_buffer(assembly);
#ifdef AILIG_NATIVE_TEMP
    int status=native_process_cir(data,length,assembly?&pending:NULL);
#else
    int status=portable_process_cir(data,length,assembly?&pending:NULL);
#endif
    return output_finish(assembly,&pending,status);
}

int layout_check_cir(const char *data, size_t length) {
    return layout_process_cir(data,length,NULL);
}
