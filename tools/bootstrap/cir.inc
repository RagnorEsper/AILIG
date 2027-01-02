/* Native lowering of validated pure scalar layouts to canonical CIR 0.3.
   Included by scopes.c so the token rows stay private to the native host. */
#include <stdio.h>
#include <stdarg.h>
#include "sha256.h"

#ifdef AILIG_NATIVE_TEMP
#include "native_text.inc"
#else
#define render_args vsnprintf
#define render snprintf
#define scan_fields sscanf
#define cir_sort qsort
#endif

enum { CIR_LIMIT = 64 * 1024 * 1024 };
struct json_buf {
#ifdef AILIG_NATIVE_TEMP
    /* On the native ABI the byte view shares the actual V5 descriptor.
       An externally lent span is always a fixed grant, never an owner. */
    union {
        struct ailig_region_v1 owner;
        struct { char *data; size_t cap; };
    };
#else
    char *data;
    size_t cap;
#endif
    size_t len;
    int error, borrowed, heap_output;
};
#ifdef AILIG_NATIVE_TEMP
_Static_assert(offsetof(struct json_buf,data)==offsetof(struct ailig_region_v1,base) &&
               offsetof(struct json_buf,cap)==offsetof(struct ailig_region_v1,bytes) &&
               sizeof(size_t)==sizeof(uint64_t),"native output descriptor ABI");
enum { OUTPUT_DISCARD=7, OUTPUT_FRAGMENT=8 };
static int native_output_edit(struct json_buf *,size_t,const char *,size_t,unsigned,size_t *);
#endif

static void discard_json(struct json_buf *b) {
    if (b->borrowed) return;
#ifdef AILIG_NATIVE_TEMP
    size_t ignored;
    if (b->data && !native_output_edit(b,0,NULL,0,OUTPUT_DISCARD,&ignored)) __builtin_trap();
    b->len=0;
#else
#ifndef AILIG_STANDALONE
    if (b->heap_output) { free(b->data); return; }
#endif
    temp_release(b->data,b->cap);
#endif
}

#ifdef AILIG_NATIVE_TEMP
/* Scalar metadata is a checked writable grant, not a pointer exposed to
   the program. The host only binds physical pointers and frees storage. */
static uint64_t output_publication(struct layout_output *out,const struct json_buf *buf,
                                   unsigned mode,int status) {
    unsigned flags=!!out->data;
#ifdef AILIG_STANDALONE
    flags|=2;
#endif
    if (buf) flags|=(4u*!!buf->data)|(8u*!!buf->borrowed)|
        (16u*(out->data==buf->data))|(32u*!!buf->heap_output);
    const struct ailig_word_region_v1 grants[]={{&out->length,2,8,mode!=0},
        {buf?buf->data:NULL,buf && buf->data?buf->cap:0,1,0}};
    const struct ailig_word_plan_v1 plan={.initial={mode,flags,(uint64_t)(int64_t)status,
        buf?buf->len:0,buf?buf->cap:0},.regions=grants,.region_count=2,
        .fuel=80,.program_action=243,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_fixed(&plan);
    return got.status?0:got.value;
}
#endif

static int output_ready(const struct layout_output *out) {
#ifdef AILIG_NATIVE_TEMP
    return !out || output_publication((struct layout_output *)out,NULL,0,0)==1;
#else
#ifdef AILIG_STANDALONE
    if (out && !out->capacity) return 0;
#endif
    return !out || (!out->length && out->capacity<=CIR_LIMIT+1 &&
                    (!!out->data == !!out->capacity));
#endif
}

static struct json_buf output_buffer(const struct layout_output *out) {
#ifdef AILIG_STANDALONE
    if (!out || !out->capacity) return (struct json_buf){.error=-2};
#else
    if (!out || !out->capacity) return (struct json_buf){.heap_output=1};
#endif
    return (struct json_buf){.data=out->data,.cap=out->capacity,.borrowed=1};
}

static int output_finish(struct layout_output *out, struct json_buf *buf, int status) {
    if (!out) return status;
#ifdef AILIG_NATIVE_TEMP
    uint64_t decision=output_publication(out,buf,1,status);
    if (decision==1) out->data=buf->data;
    else {
        discard_json(buf);
        if (decision!=3 || !status) return -2;
    }
#else
    if (!status) {
        out->data=buf->data;
        out->length=buf->len;
    } else discard_json(buf);
#endif
    return status;
}

#ifdef AILIG_NATIVE_TEMP
#ifndef AILIG_STANDALONE
static void *output_heap_resize(void *data,size_t old,size_t requested) {
    (void)old;
    if (!requested) {free(data);return NULL;}
    return realloc(data,requested);
}
#endif
/* The same plan edits fixed output and the resumable private owner.
   No copy of a raw pointer survives V5 adoption or a failed resize. */
static int native_output_edit(struct json_buf *b,size_t pos,const char *data,size_t more,
                              unsigned edit,size_t *next) {
    if (edit!=OUTPUT_DISCARD) {
        if (b->error) return 0;
        if (b->len>CIR_LIMIT || more>CIR_LIMIT || b->cap>CIR_LIMIT+1u) {b->error=-2;return 0;}
    }
    struct ailig_word_region_v1 regions[]={{data,edit?more:0,1,0},{NULL,0,1,1}};
    if (b->borrowed) regions[1]=(struct ailig_word_region_v1){b->data,b->cap,1,1};
    ailig_resize_grant_v1 provider=ailig_temp_resize;
#ifndef AILIG_STANDALONE
    if (b->heap_output) provider=output_heap_resize;
#endif
    const struct ailig_word_plan_v1 plan={.initial={b->len,pos,more,edit,!b->borrowed},
        .regions=regions,.region_count=2,.fuel=edit==OUTPUT_DISCARD?32:(edit==OUTPUT_FRAGMENT?4096:edit>=2?1024:128)+(edit?b->len+more:0),
        .program_action=135,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=b->borrowed
        ? ailig_word_machine_fixed(&plan)
        : ailig_word_machine_v5(&plan,2,provider,&b->owner,1);
    if (got.status || !got.value || got.value>CIR_LIMIT+1u) {b->error=-2;return 0;}
    *next=(size_t)got.value-1;
    return 1;
}
#endif

/* Action 215 returns the committed length and a growth flag. The capacity
   includes the terminator, while the length counts only payload bytes. */
#ifdef AILIG_NATIVE_TEMP
static void emit_input(struct json_buf *b,const char *fmt,struct format_input input) {
    if (b->error) return;
    struct format_schedule schedule;
    struct format_arguments bound;
    if (!prepare_format(fmt,&schedule) || !bind_format(&schedule,input,&bound)) {b->error=-2;return;}
    if (b->len>CIR_LIMIT || b->cap>CIR_LIMIT+1u) {release_format(&bound);b->error=-2;return;}
    struct ailig_word_region_v1 regions[]={{schedule.words,schedule.used,8,0},
        {fmt,strlen(fmt),1,0},{bound.bytes,bound.size,1,0},{bound.spans,bound.count*2,8,0},
        {NULL,0,1,1}};
    if (b->borrowed) regions[4]=(struct ailig_word_region_v1){b->data,b->cap,1,1};
    ailig_resize_grant_v1 provider=ailig_temp_resize;
#ifndef AILIG_STANDALONE
    if (b->heap_output) provider=output_heap_resize;
#endif
    const struct ailig_word_plan_v1 plan={.initial={b->len,!b->borrowed},
        .regions=regions,.region_count=5,
        .fuel=256+96*(uint64_t)schedule.used+bound.size+strlen(fmt),
        .program_action=154,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=b->borrowed
        ? ailig_word_machine_fixed(&plan)
        : ailig_word_machine_v5(&plan,16,provider,&b->owner,4);
    release_format(&bound);
    if (got.status || !got.value || got.value>CIR_LIMIT+1u) {b->error=-2;return;}
    b->len=(size_t)got.value-1;
}
#endif

#ifndef AILIG_NATIVE_TEMP
static int reserve_json(struct json_buf *b, size_t more, size_t *next) {
    if (b->error) return 0;
    if (b->len>UINT32_MAX || b->cap>UINT32_MAX) { b->error=-2; return 0; }
    uint64_t state=((uint64_t)b->cap<<32)|b->len;
    uint64_t step=ailig_module_main(215,state,more);
    if (step==UINT64_MAX) { b->error=-2; return 0; }
    *next=(uint32_t)step;
    if (step>>32) {
        if (b->borrowed) { b->error=-2; return 0; }
        uint64_t plan = ailig_module_main(23, b->len, more);
        if (plan < *next || plan > CIR_LIMIT) { b->error = -2; return 0; }
        size_t cap = (size_t)plan + 1; /* trailing NUL outside payload */
        char *p;
#ifndef AILIG_STANDALONE
        if (b->heap_output) p=realloc(b->data,cap);
        else
#endif
            p=temp_resize(b->data,b->cap,cap);
        if (!p) { b->error = -2; return 0; }
        b->data = p;
        b->cap = cap;
    }
    return 1;
}

static void emitv(struct json_buf *b,const char *fmt,va_list args) {
    if (b->error) return;
    va_list copy;
    size_t next;
    va_copy(copy,args);
    int n=render_args(NULL,0,fmt,copy);
    va_end(copy);
    if (n<0) { b->error=-2; return; }
    if (!reserve_json(b,n,&next)) return;
    va_copy(copy,args);
    int written=render_args(b->data+b->len,(size_t)n+1,fmt,copy);
    va_end(copy);
    if (written!=n) { b->error=-2; return; }
    b->len=next;
}
#endif

#ifndef AILIG_NATIVE_TEMP
static void emit(struct json_buf *b,const char *fmt,...) {
    va_list args;
    va_start(args,fmt);
    emitv(b,fmt,args);
    va_end(args);
}
#endif

static void append_json(struct json_buf *b, const struct json_buf *item) {
    if (item->error) { b->error = item->error; return; }
    size_t next;
#ifdef AILIG_NATIVE_TEMP
    if (!native_output_edit(b,b->len,item->data,item->len,1,&next)) return;
#else
    if (!reserve_json(b, item->len, &next)) return;
    if (item->len) memcpy(b->data + b->len, item->data, item->len);
    b->data[next] = 0;
#endif
    b->len = next;
}

/* Hash the unsigned object, then insert the field at its sorted position. */
enum hash_member { HASH_LINKED, HASH_MEMORY_MODULE, HASH_TYPE, HASH_MODULE, HASH_BODY };

static void seal(struct json_buf *b, size_t begin, size_t pos, enum hash_member field, char hex[65]) {
    if (b->error) return;
    uint64_t tail=ailig_module_main(223,b->len,pos);
    if (!tail || !b->data || begin>pos || pos>b->len || b->len>=b->cap) {
        b->error=-2;return;
    }
    /* A body can start inside the final document. Keep offsets, never a
       pointer into the buffer across an insertion that can move it. */
    sha256_hex(b->data+begin,b->len-begin,hex);
    size_t next;
#ifdef AILIG_NATIVE_TEMP
    if (!native_output_edit(b,pos,hex,64,2u+(unsigned)field,&next)) return;
#else
    char member[96];
    static const char *const keys[]={"linked_sha256","memory_module_sha256",
                                     "type_sha256","module_sha256","body_sha256"};
    if ((unsigned)field>=sizeof keys/sizeof *keys) { b->error=-2; return; }
    int n = render(member, sizeof(member), ",\"%s\":\"%s\"", keys[field], hex);
    if (n < 0 || (size_t)n >= sizeof(member)) { b->error = -2; return; }
    if (!reserve_json(b, n, &next)) return;
    memmove(b->data + pos + n, b->data + pos, (size_t)tail);
    memcpy(b->data + pos, member, n);
#endif
    b->len = next;
}

enum document_kind { DOC_SCALAR=1, DOC_RECORD, DOC_MEMORY };

/* Shared canonical fragments. Hosted builds preserve literal reference bytes. */
static void emit_fragment(struct json_buf *b,unsigned id) {
#ifdef AILIG_NATIVE_TEMP
    size_t next;
    if (!native_output_edit(b,id,NULL,0,OUTPUT_FRAGMENT,&next)) return;
    b->len=next;
#else
    static const char *const fragments[]={
        "],\"entrypoints\":[",
        "\"main\"",
        "],\"interface\":",
        ",\"read_only\":true,\"schema\":\"ailig.structured-linked-module/0.3\"}",
        ",\"read_only\":true,\"schema\":\"ailig.structured-memory-module/0.4\",\"statics\":[]}",
        "{\"profile\":\"pure\",\"read_only\":true,\"schema\":\"ailig.language-type-descriptor/0.3\",\"type\":",
        "{\"profile\":\"freestanding\",\"read_only\":true,\"schema\":\"ailig.language-type-descriptor/0.3\",\"type\":",
        ",\"profile\":\"pure\",\"read_only\":true,\"schema\":\"ailig.typed-module-interface/0.3\",\"types\":[",
        ",\"profile\":\"freestanding\",\"read_only\":true,\"schema\":\"ailig.typed-module-interface/0.3\",\"types\":[",
        "]}",
        ",\"entry_block\":\"entry\",\"function\":\"",
        "main",
        "\",\"interface\":",
        ",\"read_only\":true,\"schema\":\"ailig.structured-memory-function-body/0.4\"}",
        ",\"read_only\":true,\"schema\":\"ailig.structured-function-body/0.3\"}",
    };
    if (id>=sizeof fragments/sizeof *fragments) { b->error=-2; return; }
    emit(b,"%s",fragments[id]);
#endif
}

/* The bodies are streamed before this suffix. Action 231 determines the
   entrypoint source, field order and schema for each document kind. */
static void finish_document(struct json_buf *out, enum document_kind kind,
                            const struct json_buf *entries, const struct json_buf *api) {
    if (out->error) return;
    uint64_t steps=ailig_module_main(231,kind,0);
    char digest[65];
    for (;steps && !out->error;steps>>=8) {
        switch (steps&255) {
        case 1: emit_fragment(out,0); break;
        case 2:
            if (!entries) { out->error=-2; return; }
            append_json(out,entries);
            break;
        case 3: emit_fragment(out,1); break;
        case 4: emit_fragment(out,2); break;
        case 5: append_json(out,api); break;
        case 6:
        case 7: {
            size_t pos=out->len;
            if (steps==6) {
                emit_fragment(out,3);
                seal(out,0,pos,HASH_LINKED,digest);
            } else if (steps==7) {
                emit_fragment(out,4);
                seal(out,0,pos,HASH_MEMORY_MODULE,digest);
            } else out->error=-2;
            return;
        }
        default: out->error=-2; return;
        }
    }
    if (!out->error) out->error=-2;
}

typedef const struct input_token *tok;
#define TEXT(t) (int)token_length(t), (t)->text
struct cir_type { char hash[65]; struct json_buf json; };
#ifdef AILIG_NATIVE_TEMP
static int key_span(struct json_buf *keys,struct order_entry *item,const char *text,
                    size_t size,size_t payload) {
    size_t next;
    item->span=keys->len|((uint64_t)size<<32);
    item->payload=payload;
    if (!native_output_edit(keys,keys->len,text,size,1,&next)) return 0;
    keys->len=next;
    return 1;
}
#else
struct cir_block { tok name; size_t start; };

static int by_hash(const void *a, const void *b) {
    const struct cir_type *const *left = a, *const *right = b;
    return strcmp((*left)->hash, (*right)->hash);
}

static int by_name(const void *a, const void *b) {
    tok x = ((const struct cir_block *)a)->name, y = ((const struct cir_block *)b)->name;
    int order = memcmp(x->text, y->text, token_length(x) < token_length(y) ? token_length(x) : token_length(y));
    return order ? order : (int)token_length(x) - (int)token_length(y);
}

#endif

static unsigned serial_token(tok t) {
    uint64_t meta=((uint64_t)token_event(t)<<32)|token_length(t);
    return (unsigned)ailig_module_main(663,token_word(t),meta);
}

static int scalar_id(tok t) {
    unsigned tag=serial_token(t);
    return tag>=1 && tag<=3 ? (int)tag-1 : -1;
}

/* Scalar node formats are internal constants, never supplied by input. */
#ifdef AILIG_NATIVE_TEMP
static void emit_node_input(struct json_buf *b,unsigned id,struct format_input input) {
#else
static void emit_node(struct json_buf *b,unsigned id,...) {
#endif
    if (b->error) return;
#ifdef AILIG_NATIVE_TEMP
    char text[129];
    const char *fmt=native_text_bank(471,id,text,sizeof text);
    if (!fmt) {b->error=-2;return;}
#else
    static const char *const formats[]={
        "{\"kind\":\"primitive\",\"name\":\"%.*s\"}",
        "}",
        "{\"abi\":\"ailig\",\"effects\":[],\"kind\":\"function\",\"parameters\":[",
        ",",
        "],\"result\":",
        "{",
        "\"name\":\"%s\",",
        "\"source\":\"param:p%08u\"",
        "\"source\":\"param:%.*s\"",
        "\"source\":\"%.*s:value\"",
        ",\"type_sha256\":\"%s\"}",
        "\"callee\":\"%.*s\",",
        "\"effects\":[],\"id\":\"%.*s\",\"inputs\":[",
        "{\"literal\":%.*s,\"name\":\"literal\",\"type_sha256\":\"%s\"}",
        "],\"op\":\"const.%.*s\"",
        "],\"op\":\"call.pure\"",
        "],\"op\":\"%.*s\"",
        ",\"outputs\":[{\"name\":\"value\",\"type_sha256\":\"%s\"}]}",
        "[",
        "]",
        "{\"kind\":\"return\",\"value\":",
        "{\"arguments\":",
        ",\"kind\":\"jump\",\"target\":\"%.*s\"",
        "{\"condition\":",
        ",\"false_arguments\":",
        ",\"false_target\":\"%.*s\",\"kind\":\"branch\",\"true_arguments\":",
        ",\"true_target\":\"%.*s\"",
        "{\"name\":\"p%08u\"",
        "{\"name\":\"%.*s\"",
        "{\"name\":\"%.*s\",\"operations\":[",
        "],\"parameters\":[",
        "],\"terminator\":",
        "%.*s",
        "{\"functions\":[",
        "{\"export\":%s,\"name\":\"%.*s\",\"type_sha256\":\"%s\"}",
        "%s\"%.*s\"",
        "],\"module\":\"%.*s\"",
        "{\"blocks\":[",
        "{\"bodies\":[",
    };
    if (id>=sizeof formats/sizeof *formats) { b->error=-2; return; }
    const char *fmt=formats[id];
#endif
#ifdef AILIG_NATIVE_TEMP
    emit_input(b,fmt,input);
#else
    va_list args;
    va_start(args,id);
    emitv(b,fmt,args);
    va_end(args);
#endif
}

/* Freestanding source, CIR and assembly templates are controlled by AILIG.
   This bank is distinct from scalar action 471. The host copies bounded
   words and supplies already validated arguments to the common formatter. */
static const char *fnode_format(unsigned id,char text[513]) {
#ifdef AILIG_NATIVE_TEMP
    return native_text_bank(511,id,text,513);
#else
    (void)text;
    #include "freestanding_formats.h"
    return id<sizeof freestanding_formats/sizeof *freestanding_formats ? freestanding_formats[id] : NULL;
#endif
}

#ifdef AILIG_NATIVE_TEMP
static void emit_fnode_input(struct json_buf *b,unsigned id,struct format_input input) {
#else
static void emit_fnode(struct json_buf *b,unsigned id,...) {
#endif
    if (b->error) return;
    char text[513];
    const char *fmt=fnode_format(id,text);
    if (!fmt) { b->error=-2; return; }
#ifdef AILIG_NATIVE_TEMP
    emit_input(b,fmt,input);
#else
    va_list args;
    va_start(args,id);
    emitv(b,fmt,args);
    va_end(args);
#endif
}

#ifdef AILIG_NATIVE_TEMP
static int render_fnode_input(char *dst,size_t cap,unsigned id,struct format_input input) {
#else
static int render_fnode(char *dst,size_t cap,unsigned id,...) {
#endif
    char text[513];
    const char *fmt=fnode_format(id,text);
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
#define emit_node(b,...) emit_node_input((b),FMT_HEAD(__VA_ARGS__,0),FMT_TAIL_INPUT(__VA_ARGS__,0))
#define emit_fnode(b,...) emit_fnode_input((b),FMT_HEAD(__VA_ARGS__,0),FMT_TAIL_INPUT(__VA_ARGS__,0))
#define render_fnode(dst,cap,...) render_fnode_input((dst),(cap),FMT_HEAD(__VA_ARGS__,0),FMT_TAIL_INPUT(__VA_ARGS__,0))
#endif

static void primitive(struct json_buf *b, tok t) {
    emit_node(b,0, TEXT(t));
}

/* Action 239: the low byte selects the profile and name source.
   Bit 8 selects the memory body schema. */
static const char *document_profile(enum document_kind kind) {
    switch (ailig_module_main(239,kind,0)&255) {
    case 1: return "pure";
    case 2: return "freestanding";
    default: return NULL;
    }
}

static void type_begin(struct json_buf *b, enum document_kind kind) {
    const char *profile=document_profile(kind);
    if (!profile) { b->error=-2; return; }
    emit_fragment(b,kind==DOC_SCALAR?5:6);
}

static void type_end(struct cir_type *type) {
    emit_node(&type->json,1);
    if (!type->json.error)
        seal(&type->json, 0, type->json.len - 1, HASH_TYPE, type->hash);
}

/* Bounded plans are computed in AILIG before any pointer arithmetic. */
static unsigned header_token(tok t) {
    return (unsigned)ailig_module_main(719,token_word(t),
                    ((uint64_t)token_event(t)<<32)|token_length(t));
}

static uint64_t header_plan(const struct token_row *row, unsigned block) {
    unsigned mode=block ? 0 : 1+(header_token(row->tokens)==1);
    return ailig_module_main(671,row_count(row),mode);
}

static size_t serial_next(const struct layout *l,size_t current,size_t limit,unsigned function) {
    if (current>=limit || limit>l->used) return SIZE_MAX;
    uint64_t pair=((uint64_t)row_next(l->rows+current)<<32)|current;
    uint64_t next=ailig_module_main(687,pair,((uint64_t)function<<32)|limit);
    return next==UINT64_MAX ? SIZE_MAX : (size_t)next;
}

/* The list program chooses the separator and item action. The host
   consumes the item opcode only after checking it matches the service. */
static int list_item(struct json_buf *b,unsigned kind,size_t ordinal,unsigned item) {
    uint64_t seq=ailig_module_main(703,kind,ordinal);
    if ((seq&255)==3) { emit_node(b,3); seq>>=8; }
    if (seq!=item) { b->error=-1; return 0; }
    return !b->error;
}

/* Collect every scalar in declarations before emitting the sorted interface. */
static int collect_scalars(const struct layout *l, struct cir_type *scalars) {
    for (size_t i = 0; i < l->used; ++i) {
        const struct token_row *row = &l->rows[i];
        for (size_t j = 1; j < row_count(row); ++j) {
            tok prev = row->tokens + j - 1, t = prev + 1;
            unsigned tag=header_token(prev);
            if (tag!=4 && tag!=5) continue;
            int id = scalar_id(t);
            if (id < 0) return -1;
            if (!scalars[id].json.len) {
                type_begin(&scalars[id].json,DOC_SCALAR);
                primitive(&scalars[id].json, t);
                type_end(&scalars[id]);
                if (scalars[id].json.error) return -2;
            }
        }
    }
    return 0;
}

static int signature_type(const struct token_row *row, struct cir_type *sig) {
    tok t = row->tokens;
    uint64_t plan=header_plan(row,0);
    if (plan==UINT64_MAX || scalar_id(t+row_count(row)-1)<0) return -1;
    size_t first=plan&255, count=plan>>8;
    struct json_buf *b = &sig->json;
    type_begin(b,DOC_SCALAR);
    emit_node(b,2);
    for (size_t j=0;j<count && !b->error;j++) {
        tok type=t+first+4*j+2;
        if (scalar_id(type)<0) return -1;
        if (list_item(b,0,j,64)) primitive(b,type);
    }
    emit_node(b,4);
    primitive(b, t + row_count(row) - 1);
    emit_node(b,1);
    type_end(sig);
    return b->error;
}

/* Low two bits select the scalar descriptor. A nonzero high part is the
   one-based parameter position; zero denotes a local operation result. */
struct wires {
    struct scope *ids;
    const struct cir_type *types;
    int rename;
};

static void emit_ref(struct json_buf *b, struct wires *w, tok name, const char *port) {
    uint64_t code = scope_get(w->ids, name->text, token_length(name));
    if (code == UINT64_MAX) { b->error = -1; return; }
#ifdef AILIG_NATIVE_TEMP
    uint64_t plan=ailig_module_main(487,code,(unsigned)w->rename);
    if (plan==UINT64_MAX) { b->error=-1; return; }
    unsigned form=plan&255;
    unsigned type=(plan>>8)&255;
    unsigned index=plan>>32;
#else
    unsigned form=code>>2?(w->rename?3:2):1;
    unsigned type=code&3, index=(unsigned)(code>>2)-1;
#endif
    emit_node(b,5);
    if (port) emit_node(b,6, port);
    if (form!=1) {
        if (form==3) emit_node(b,7, index);
        else emit_node(b,8, TEXT(name));
    } else emit_node(b,9, TEXT(name));
    emit_node(b,10, w->types[type].hash);
}

/* Recipe bytes select the existing canonical templates and the two
   host services (operand references and binding publication). */
static void emit_op(struct json_buf *b, struct wires *w, const struct token_row *row) {
    size_t count=row_count(row);
    if (count<6) { b->error=-1; return; }
    tok t=row->tokens, key=t+1, kind=t+3, op=t+5;
    int id=scalar_id(kind);
    unsigned tag=serial_token(op);
    unsigned mode=token_event(op)==2 || tag==5 || tag==6 ? 2 : tag==4 ? 1 : 0;
    uint64_t program=ailig_module_main(623,count,mode);
    uint64_t plan=ailig_module_main(479,count,mode);
    if (id<0 || program==UINT64_MAX || plan==UINT64_MAX) { b->error=-1; return; }
    const char *hash=w->types[id].hash;
    size_t first=plan&255, n=plan>>8;
    for (;program && !b->error;program>>=8) {
        switch (program&255) {
        case 5: emit_node(b,5); break;
        case 11: emit_node(b,11,TEXT(t+6)); break;
        case 12: emit_node(b,12,TEXT(key)); break;
        case 13: {
            size_t skip=0, length=token_length(op);
            while (skip<length && ailig_module_main(655,
                    ailig_cell8_read((const uint8_t *)op->text+skip,0),length-skip)) ++skip;
            emit_node(b,13,(int)(length-skip),op->text+skip,hash);
            break;
        }
        case 14: emit_node(b,14,TEXT(kind)); break;
        case 15: emit_node(b,15); break;
        case 16: emit_node(b,16,TEXT(op)); break;
        case 17: emit_node(b,17,hash); break;
        case 64:
            for (size_t j=0;j<n && !b->error;j++) {
                char port[32];
                if (j) emit_node(b,3);
                const char *name;
                if (mode==1) {
                    render(port,sizeof port,"arg%04u",(unsigned)j);
                    name=port;
                } else {
                    static const char *const ports[]={"value","left","right"};
                    uint64_t pick=ailig_module_main(495,n,j);
                    if (pick>=3) { b->error=-1; break; }
                    name=ports[pick];
                }
                emit_ref(b,w,t+first+j,name);
            }
            break;
        case 65:
            if (scope_put(w->ids,key->text,token_length(key),id)!=1) b->error=-1;
            break;
        default: b->error=-1; break;
        }
    }
}

static void emit_args(struct json_buf *b, struct wires *w, tok start, tok stop) {
    if (stop<start) { b->error=-1; return; }
    size_t span=(size_t)(stop-start);
    emit_node(b,18);
    for (size_t i=0;!b->error;i++) {
        uint64_t offset=ailig_module_main(647,span,i);
        if (offset==UINT64_MAX-1) break;
        if (offset>=span) { b->error=-1; break; }
        if (i) emit_node(b,3);
        emit_ref(b,w,start+offset,NULL);
    }
    emit_node(b,19);
}

/* AILIG supplies the serialization sequence. The host only finds the
   closing token and materializes the validated arm indices. */
static void emit_term(struct json_buf *b, struct wires *w, const struct token_row *row) {
    size_t count=row_count(row);
    if (!count) { b->error=-1; return; }
    tok t=row->tokens;
    uint64_t program=token_event(t)==1 ? ailig_module_main(631,token_word(t),count) : UINT64_MAX;
    if (program==UINT64_MAX) { b->error=-1; return; }
    unsigned kind=program&255;
    tok last=t+count-1, true_start=t, true_end=last, false_start=t, false_target=t;
    if (kind==21) true_start=t+3;
    if (kind==23) {
        size_t close=5;
        while (close<count-1 && t[close].text[0]!=')') ++close;
        uint64_t arms=ailig_module_main(639,count,close);
        if (arms==UINT64_MAX) { b->error=-1; return; }
        const uint64_t mask=(UINT64_C(1)<<21)-1;
        true_start=t+5;
        true_end=t+(arms&mask);
        false_target=t+((arms>>21)&mask);
        false_start=t+(arms>>42);
    }
    for (;program && !b->error;program>>=8) {
        switch (program&255) {
        case 1: case 20: case 21: case 23: case 24:
            emit_node(b,(unsigned)(program&255)); break;
        case 22: emit_node(b,22,TEXT(t+1)); break;
        case 25: emit_node(b,25,TEXT(false_target)); break;
        case 26: emit_node(b,26,TEXT(t+3)); break;
        case 64: emit_ref(b,w,t+1,NULL); break;
        case 65: emit_args(b,w,true_start,true_end); break;
        case 66: emit_args(b,w,false_start,last); break;
        default: b->error=-1; break;
        }
    }
}

static void emit_block(struct json_buf *b, const struct layout *l, size_t start,
                       const struct cir_type *types) {
    const struct token_row *h = l->rows + start;
    tok t = h->tokens;
    size_t next=serial_next(l,start,l->used,0);
    uint64_t shape=header_plan(h,1);
    if (next==SIZE_MAX || shape==UINT64_MAX) { b->error=-1; return; }
    size_t term=next-1, first=shape&255, count=shape>>8;
    uint64_t program=ailig_module_main(695,next-start,0);
    if (program==UINT64_MAX) { b->error=-1; return; }
    struct wires w = {scope_new(), types, 0};
    if (!w.ids) { b->error = -2; return; }
    uint64_t rename=0;
    for (size_t j=0;j<count && !rename;j++) {
        unsigned tag=header_token(t+first+4*j);
        rename=ailig_module_main(711,rename,tag==2 ? tag : 0);
    }
    for (size_t i=start+1;rename==1 && i<term;i++) {
        unsigned tag=header_token(l->rows[i].tokens+1);
        rename=ailig_module_main(711,rename,tag==3 ? tag : 0);
    }
    w.rename=rename==2;
    struct json_buf params={0};
    for (size_t j=0;j<count && !b->error && !params.error;j++) {
        tok name=t+first+4*j;
        int id=scalar_id(name+2);
        uint64_t plan=id<0 ? UINT64_MAX : ailig_module_main(679,j,(unsigned)id+3*w.rename);
        if (plan==UINT64_MAX || scope_put(w.ids,name->text,token_length(name),(uint32_t)plan)!=1) {
            b->error=-1; break;
        }
        for (uint64_t seq=plan>>32;seq && !params.error;seq>>=8) {
            switch (seq&255) {
            case 3: emit_node(&params,3); break;
            case 27: emit_node(&params,27,(unsigned)j); break;
            case 28: emit_node(&params,28,TEXT(name)); break;
            case 10: emit_node(&params,10,types[id].hash); break;
            default: params.error=-1; break;
            }
        }
    }
    for (;program && !b->error;program>>=8) {
        switch (program&255) {
        case 29: emit_node(b,29,TEXT(t+1)); break;
        case 64:
            for (size_t i=start+1;!b->error && i<term;i++) {
                if (list_item(b,2,i-start-1,65)) emit_op(b,&w,&l->rows[i]);
            }
            break;
        case 30: case 31: case 1: emit_node(b,(unsigned)(program&255)); break;
        case 65: if (params.len || params.error) append_json(b,&params); break;
        case 66: emit_term(b,&w,&l->rows[term]); break;
        default: b->error=-1; break;
        }
    }
    discard_json(&params);
    scope_free(w.ids);
}

static void finish_interface(struct json_buf *api, enum document_kind kind,
                             const struct cir_type **types, size_t count) {
    const char *profile=document_profile(kind);
    if (!profile) { api->error=-2; return; }
    size_t insert=api->len;
    emit_fragment(api,kind==DOC_SCALAR?7:8);
#ifdef AILIG_NATIVE_TEMP
    struct order_entry *order=table_new(count,sizeof(*order));
    struct json_buf keys={0};
    if (!order) {api->error=-2;return;}
    for (size_t i=0;i<count && !api->error;i++) {
        const struct cir_type *type=types[i];
        if (type->json.error) api->error=type->json.error;
        else if (!key_span(&keys,order+i,type->hash,strlen(type->hash),i)) api->error=-2;
    }
    if (!api->error && !canonical_order(keys.data,keys.len,order,count)) api->error=-2;
    discard_json(&keys);
    for (size_t i=0;i<count && !api->error;i++) {
        unsigned slot=(uint32_t)order[i].result,action=order[i].result>>32;
        if (slot>=count) {api->error=-2;break;}
        if (!action) continue;
        if (action==2) emit_node(api,3);
        else if (action!=1) {api->error=-2;break;}
        append_json(api,&types[slot]->json);
    }
    temp_release(order,count*sizeof(*order));
#else
    cir_sort(types,count,sizeof(*types),by_hash);
    const char *previous=NULL;
    for (size_t i=0;i<count && !api->error;i++) {
        const struct cir_type *type=types[i];
        if (type->json.error) { api->error=type->json.error; return; }
        int cmp=previous ? strcmp(previous,type->hash) : 0;
        unsigned order=!previous ? 1 : cmp==0 ? 0 : cmp<0 ? 2 : 3;
        uint64_t action=ailig_module_main(247,type->json.len,order);
        if (!action) continue;
        if (action==2) emit_node(api,3);
        else if (action!=1) { api->error=-2; return; }
        append_json(api,&type->json);
        previous=type->hash;
    }
#endif
    emit_fragment(api,9);
    char digest[65];
    seal(api,0,insert,HASH_MODULE,digest);
}

static void finish_body(struct json_buf *body, size_t begin, enum document_kind kind,
                        tok name, const struct json_buf *api) {
    uint64_t plan=ailig_module_main(239,kind,0);
    size_t insert=body->len;
    emit_fragment(body,10);
    if ((plan&255)==1 && name) emit_node(body,32,TEXT(name));
    else if ((plan&255)==2 && !name) emit_fragment(body,11);
    else { body->error=-2; return; }
    emit_fragment(body,12);
    append_json(body,api);
    if (plan>>8==1)
        emit_fragment(body,13);
    else if (!(plan>>8))
        emit_fragment(body,14);
    else { body->error=-2; return; }
    char digest[65];
    seal(body,begin,insert,HASH_BODY,digest);
}

static int emit_interface(const struct layout *l, tok module, struct cir_type *types,
                          struct json_buf *interface, struct json_buf *entries) {
    size_t n = 0;
    for (size_t i=0;i<l->used;) {
        i=serial_next(l,i,l->used,1);
        if (i==SIZE_MAX) return -1;
        ++n;
    }
    struct cir_type *signatures = table_new(n, sizeof(*signatures));
    const struct cir_type **sorted = table_new(n + 3, sizeof(*sorted));
    if (!sorted || !signatures) {
        temp_release(signatures,(n)*sizeof(*signatures));
        temp_release(sorted,(n+3)*sizeof(*sorted));
        return -2;
    }
    for (size_t i = 0; i < 3; ++i) sorted[i] = types + i;
    emit_node(interface,33);
    int status = 0;
    size_t pos = 3;
    for (size_t i=0;i<l->used;i=serial_next(l,i,l->used,1)) {
        const struct token_row *h = l->rows + i;
        int exported = header_token(h->tokens)==1;
        tok name = h->tokens + 1 + exported;
        struct cir_type *sig = signatures + (pos - 3);
        sorted[pos++] = sig;
        status = signature_type(h, sig);
        if (status) goto done;
        if (list_item(interface,1,pos-4,34))
            emit_node(interface,34,exported ? "true" : "false",TEXT(name),sig->hash);
        if (exported) emit_node(entries,35, entries->len ? "," : "", TEXT(name));
    }
    emit_node(interface,36, TEXT(module));
    finish_interface(interface,DOC_SCALAR,sorted,pos);
    status = interface->error ? interface->error : entries->error;
done:
    for (size_t i = 0; i < n; ++i) discard_json(&signatures[i].json);
    temp_release(signatures,(n)*sizeof(*signatures));
    temp_release(sorted,(n+3)*sizeof(*sorted));
    return status;
}

static void emit_body(struct json_buf *body, const struct layout *l, size_t start,
                      const struct cir_type *types, const struct json_buf *interface) {
    const struct token_row *h = l->rows + start;
    tok name=h->tokens+1+(header_token(h->tokens)==1);
    size_t end=serial_next(l,start,l->used,1);
    if (end==SIZE_MAX) { body->error=-1; return; }
    size_t stop=end-1, n=0;
    for (size_t i=start+1;i<stop;) {
        i=serial_next(l,i,stop,0);
        if (i==SIZE_MAX) { body->error=-1; return; }
        ++n;
    }
#ifdef AILIG_NATIVE_TEMP
    struct order_entry *blocks=table_new(n,sizeof(*blocks));
    if (!blocks) {body->error=-2;return;}
    struct json_buf keys={0};
    size_t j=0;
    for (size_t i=start+1;i<stop;i=serial_next(l,i,stop,0)) {
        tok t=l->rows[i].tokens+1;
        if (!key_span(&keys,blocks+j++,t->text,token_length(t),i)) {body->error=-2;break;}
    }
    if (!body->error && !canonical_order(keys.data,keys.len,blocks,n)) body->error=-2;
    discard_json(&keys);
#else
    struct cir_block *blocks = table_new(n, sizeof(*blocks));
    if (!blocks) { body->error = -2; return; }
    size_t j = 0;
    for (size_t i=start+1;i<stop;i=serial_next(l,i,stop,0))
        blocks[j++] = (struct cir_block){l->rows[i].tokens + 1, i};
    cir_sort(blocks, n, sizeof(*blocks), by_name);
#endif
    size_t begin=body->len;
    emit_node(body,37);
    for (size_t i = 0; i < n && !body->error; ++i) {
#ifdef AILIG_NATIVE_TEMP
        size_t row=(uint32_t)blocks[i].result;
        if (row<=start || row>=stop) {body->error=-2;break;}
#else
        size_t row=blocks[i].start;
#endif
        if (list_item(body,2,i,65)) emit_block(body,l,row,types);
    }
    temp_release(blocks,(n)*sizeof(*blocks));
    emit_node(body,19);
    finish_body(body,begin,DOC_SCALAR,name,interface);
}

/* This subset has no string literals. Require safe, printable ASCII before
   inserting token text in JSON, even for externally supplied AILTOK01. */
static int safe_text(tok t) {
    for (size_t i = 0; i < token_length(t); ++i) {
        unsigned char c = t->text[i];
#ifdef AILIG_NATIVE_TEMP
        if (!ailig_module_main(503,c,token_event(t))) return 0;
#else
        if (c < 33 || c > 126 || c == '"' || c == '\\') return 0;
        if (token_event(t) == 2 && (c < '0' || c > '9')) return 0;
#endif
    }
    return 1;
}

#ifdef AILIG_NATIVE_TEMP
/* Preflight scans original validated records and determines the complete
   scalar inventory in AILIG. The host constructs only the three fixed
   canonical descriptors selected by the returned mask. */
static int native_emission_preflight(const struct layout *l,tok module,unsigned *mask) {
    const struct ailig_word_region_v1 grants[]={
        {l->native_records,16*l->native_count,1,0},{l->native_source,l->native_size,1,0},
        {module->text,token_length(module),1,0}};
    const struct ailig_word_plan_v1 p={.initial={l->native_count},.regions=grants,
        .region_count=3,.fuel=128+64*l->native_count+16*l->native_size,
        .program_action=65,.step=ailig_graph_main};
    struct ailig_native_result_v1 r=ailig_word_machine_fixed(&p);
    if (r.status || !r.value || r.value>8) return -1;
    *mask=(unsigned)r.value-1;
    return 0;
}
static int native_collect_scalars(unsigned mask,struct cir_type *types) {
    static const char *const names[]={"bool","u32","u64"};
    for (unsigned id=0;id<3;id++) if (mask&(1u<<id)) {
        struct input_token scalar={1,(uint32_t)strlen(names[id]),names[id]};
        type_begin(&types[id].json,DOC_SCALAR);
        primitive(&types[id].json,&scalar);
        type_end(&types[id]);
        if (types[id].json.error) return -2;
    }
    return 0;
}
#endif

static int emit_scalar_cir(const struct layout *l, const char *name, size_t length, struct json_buf *pending) {
    if (!l || !l->validated || !name || !length || length > NAME_LIMIT || !pending) return -1;
    struct input_token module = {1, length, name};
#ifdef AILIG_NATIVE_TEMP
    unsigned mask=0;
    if (l->row_meta && l->native_records) {
        if (native_emission_preflight(l,&module,&mask)) return -1;
    } else
#endif
    {
        if (!safe_text(&module)) return -1;
        for (size_t i = 0; i < l->used; ++i)
            for (size_t j = 0; j < row_count(l->rows+(i)); ++j)
                if (!safe_text(l->rows[i].tokens + j)) return -1;
    }
    struct cir_type types[3] = {0};
    struct json_buf interface = {0}, entries = {0}, linked = *pending;
    int status;
#ifdef AILIG_NATIVE_TEMP
    if (l->row_meta && l->native_records) status=native_collect_scalars(mask,types);
    else
#endif
    status=collect_scalars(l,types);
    if (!status) status = emit_interface(l, &module, types, &interface, &entries);
    if (status) goto done;
    emit_node(&linked,38);
    for (size_t i=0,j=0;i<l->used && !linked.error;j++) {
        size_t next=serial_next(l,i,l->used,1);
        if (next==SIZE_MAX) { linked.error=-1; break; }
#ifdef AILIG_NATIVE_TEMP
        if (list_item(&linked,3,j,65)) emit_body(&linked,l,i,types,&interface);
#else
        struct json_buf body={0};
        emit_body(&body,l,i,types,&interface);
        if (list_item(&linked,3,j,65)) append_json(&linked,&body);
        discard_json(&body);
#endif
        i=next;
    }
    finish_document(&linked,DOC_SCALAR,&entries,&interface);
    status = linked.error;
done:
    *pending=linked;
    for (size_t i = 0; i < 3; ++i) discard_json(&types[i].json);
    discard_json(&interface);
    discard_json(&entries);
    return status;
}

int layout_cir(const struct layout *l, const char *name, size_t length, struct layout_output *output) {
    if (!output || !output_ready(output)) return -1;
    struct json_buf pending=output_buffer(output);
    int status=emit_scalar_cir(l,name,length,&pending);
    return output_finish(output,&pending,status);
}

void layout_output_release(struct layout_output *output) {
    if (!output) return;
#ifndef AILIG_STANDALONE
    if (!output->capacity) free(output->data);
#endif
    *output = (struct layout_output){0};
}
#undef TEXT
