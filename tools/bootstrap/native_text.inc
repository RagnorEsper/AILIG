/* Internal formats only. Templates are constants from the CIR and AMD64
   emitters. Input bytes are never interpreted as a format string. */
static void exchange_bytes(char *a,char *b,size_t width) {
    for (size_t i=0;i<width;i++) {
        char tmp=a[i];
        a[i]=b[i];
        b[i]=tmp;
    }
}

typedef int (*cir_compare)(const void *,const void *);

static void sift(char *base,size_t count,size_t width,size_t parent,cir_compare compare) {
    for (;;) {
        size_t child=ailig_module_main(303,parent,count);
        if (child>=count) return;
        char *root=base+parent*width, *left=base+child*width;
        unsigned flags=compare(left,root)>0;
        if (child+1<count) {
            char *right=left+width;
            flags|=(unsigned)(compare(right,root)>0)<<1;
            flags|=(unsigned)(compare(right,left)>0)<<2;
        }
        child=ailig_module_main(359,child,flags);
        if (child>=count) return;
        exchange_bytes(base+parent*width,base+child*width,width);
        parent=child;
    }
}

/* In-place max heap, bounded stack even on reverse-sorted names. */
static void cir_sort(void *items,size_t count,size_t width,cir_compare compare) {
    char *base=items;
    /* The high word is the live heap size. A decrease extracts the root. */
    uint64_t cursor=UINT64_MAX;
    for (;;) {
        uint64_t step=ailig_module_main(327,count,cursor);
        if (!step) return;
        if (step==UINT64_MAX) __builtin_trap();
        size_t live=step>>32;
        cursor=(uint32_t)step;
        if (live<count) exchange_bytes(base,base+live*width,width);
        sift(base,live,width,cursor,compare);
        count=live;
    }
}

/* The C adapter is limited to binding explicit argument descriptors. Parsing,
   bank expansion, number grouping and clipping are word-machine plans. */
static uint64_t format_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    switch (action) {
    case 24: case 111: case 145: case 146: case 148: case 149: case 152: case 153: case 154: case 155:
        return ailig_graph_main(action,a,b,c);
    case 23: case 215: case 335: case 343: case 367: case 527:
        return ailig_module_main(action,a,b);
    case 147:
        if (a==471 || a==511 || a==727 || a==791) return ailig_module_main(a,b,c);
        return 0;
    default: return UINT64_MAX;
    }
}

static const char *native_text_bank(unsigned bank,unsigned id,char *dst,size_t cap) {
    const struct ailig_word_region_v1 grants[]={{dst,cap,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={bank,id},.regions=grants,.region_count=2,
        .fuel=64+16*(uint64_t)cap,.program_action=146,.step=format_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,2,ailig_temp_resize,&unused,1);
    return !got.status && got.value && got.value<=cap ? dst : NULL;
}

enum { NATIVE_FORMAT_MAX=512 };
struct format_schedule {
    uint64_t words[3*NATIVE_FORMAT_MAX];
    size_t used;
};
static int prepare_format(const char *fmt,struct format_schedule *schedule) {
    size_t n=strlen(fmt);
    if (n>NATIVE_FORMAT_MAX) return 0;
    const struct ailig_word_region_v1 grants[]={{fmt,n,1,0},
        {schedule->words,sizeof schedule->words/sizeof *schedule->words,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=3,
        .fuel=64+64*(uint64_t)n,.program_action=145,.step=format_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    if (got.status || !got.value || got.value>grants[1].count+1 || (got.value-1)%3) return 0;
    schedule->used=(size_t)got.value-1;
    return 1;
}

static size_t number_text(char bytes[24],uint64_t number,unsigned base,unsigned width) {
    const struct ailig_word_region_v1 grants[]={{bytes,24,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={number,base,width},.regions=grants,.region_count=2,
        .fuel=512,.program_action=148,.step=format_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,2,ailig_temp_resize,&unused,1);
    return !got.status && got.value && got.value<=25 ? (size_t)got.value-1 : 0;
}

/* Native emitters bind typed values at the call site, not a platform
   va_list. The zero sentinel permits an empty argument list. The mapping
   expands TEXT(t) into its existing precision and string expressions.
   Each expression is evaluated exactly once, in a compound literal. */
struct format_argument {
    const char *text;
    uint64_t number;
    unsigned kind;
};
struct format_input {
    const struct format_argument *args;
    size_t count;
};
static struct format_argument format_text_arg(const char *s) {
    return (struct format_argument){.text=s,.kind=1};
}
static struct format_argument format_numeric_arg(uint64_t n) {
    return (struct format_argument){.number=n,.kind=2};
}
#define FMT_ARG(x) _Generic((x), char *:format_text_arg, const char *:format_text_arg, default:format_numeric_arg)(x)
#define FMT_COUNT_IMPL(a1,a2,a3,a4,a5,a6,a7,a8,a9,a10,a11,a12,a13,a14,a15,a16,a17,a18,a19,a20,a21,a22,a23,a24,n,...) n
#define FMT_COUNT(...) FMT_COUNT_IMPL(__VA_ARGS__,24,23,22,21,20,19,18,17,16,15,14,13,12,11,10,9,8,7,6,5,4,3,2,1,0)
#define FMT_CAT_IMPL(a,b) a##b
#define FMT_CAT(a,b) FMT_CAT_IMPL(a,b)
#define FMT_MAP1(a) FMT_ARG(a)
#define FMT_MAP2(a,...) FMT_ARG(a),FMT_MAP1(__VA_ARGS__)
#define FMT_MAP3(a,...) FMT_ARG(a),FMT_MAP2(__VA_ARGS__)
#define FMT_MAP4(a,...) FMT_ARG(a),FMT_MAP3(__VA_ARGS__)
#define FMT_MAP5(a,...) FMT_ARG(a),FMT_MAP4(__VA_ARGS__)
#define FMT_MAP6(a,...) FMT_ARG(a),FMT_MAP5(__VA_ARGS__)
#define FMT_MAP7(a,...) FMT_ARG(a),FMT_MAP6(__VA_ARGS__)
#define FMT_MAP8(a,...) FMT_ARG(a),FMT_MAP7(__VA_ARGS__)
#define FMT_MAP9(a,...) FMT_ARG(a),FMT_MAP8(__VA_ARGS__)
#define FMT_MAP10(a,...) FMT_ARG(a),FMT_MAP9(__VA_ARGS__)
#define FMT_MAP11(a,...) FMT_ARG(a),FMT_MAP10(__VA_ARGS__)
#define FMT_MAP12(a,...) FMT_ARG(a),FMT_MAP11(__VA_ARGS__)
#define FMT_MAP13(a,...) FMT_ARG(a),FMT_MAP12(__VA_ARGS__)
#define FMT_MAP14(a,...) FMT_ARG(a),FMT_MAP13(__VA_ARGS__)
#define FMT_MAP15(a,...) FMT_ARG(a),FMT_MAP14(__VA_ARGS__)
#define FMT_MAP16(a,...) FMT_ARG(a),FMT_MAP15(__VA_ARGS__)
#define FMT_MAP17(a,...) FMT_ARG(a),FMT_MAP16(__VA_ARGS__)
#define FMT_MAP18(a,...) FMT_ARG(a),FMT_MAP17(__VA_ARGS__)
#define FMT_MAP19(a,...) FMT_ARG(a),FMT_MAP18(__VA_ARGS__)
#define FMT_MAP20(a,...) FMT_ARG(a),FMT_MAP19(__VA_ARGS__)
#define FMT_MAP21(a,...) FMT_ARG(a),FMT_MAP20(__VA_ARGS__)
#define FMT_MAP22(a,...) FMT_ARG(a),FMT_MAP21(__VA_ARGS__)
#define FMT_MAP23(a,...) FMT_ARG(a),FMT_MAP22(__VA_ARGS__)
#define FMT_MAP24(a,...) FMT_ARG(a),FMT_MAP23(__VA_ARGS__)
#define FMT_MAP(...) FMT_CAT(FMT_MAP,FMT_COUNT(__VA_ARGS__))(__VA_ARGS__)
/* A mandatory final sentinel makes the empty case strictly C11. */
#define FMT_HEAD(first,...) first
#define FMT_TAIL_INPUT(first,...) ((struct format_input){(const struct format_argument[]){FMT_MAP(__VA_ARGS__)},FMT_COUNT(__VA_ARGS__)-1})

enum { NATIVE_ARGUMENT_MAX=NATIVE_FORMAT_MAX/2, NATIVE_ARGUMENT_INLINE=1024 };
struct format_arguments {
    uint64_t spans[2*NATIVE_ARGUMENT_MAX];
    char inline_bytes[NATIVE_ARGUMENT_INLINE];
    char *bytes;
    size_t size,count;
};
static void release_format(struct format_arguments *bound) {
    if (bound->bytes && bound->bytes!=bound->inline_bytes)
        temp_release(bound->bytes,bound->size);
    bound->bytes=NULL;
}

/* One pass over the typed argument array: bind actual pointers/lengths only.
   AILIG chooses the packed offsets, total size, and output schedule. */
static int bind_format(const struct format_schedule *schedule,struct format_input input,
                       struct format_arguments *bound) {
    const char *pieces[NATIVE_ARGUMENT_MAX];
    uint64_t lengths[NATIVE_ARGUMENT_MAX];
    char numbers[NATIVE_ARGUMENT_MAX][24];
    uint64_t tags[NATIVE_FORMAT_MAX],requests[3*NATIVE_ARGUMENT_MAX];
    bound->bytes=NULL;
    if (input.count>NATIVE_FORMAT_MAX || (input.count && !input.args)) return 0;
    for (size_t i=0;i<input.count;i++) tags[i]=input.args[i].kind;
    const struct ailig_word_region_v1 typed_grants[]={{schedule->words,schedule->used,8,0},
        {tags,input.count,8,0},{requests,3*NATIVE_ARGUMENT_MAX,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 typed_plan={.regions=typed_grants,.region_count=4,
        .fuel=64+32*(uint64_t)schedule->used,.program_action=155,.step=format_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&typed_plan,8,ailig_temp_resize,&unused,3);
    if (got.status || !got.value || got.value>3*NATIVE_ARGUMENT_MAX+1 || (got.value-1)%3) return 0;
    size_t count=(size_t)(got.value-1)/3;
    for (size_t i=0;i<count;i++) {
        uint64_t request=requests[3*i],index=requests[3*i+1],precision=requests[3*i+2];
        if (index>=input.count || (precision!=UINT64_MAX && precision>=input.count)) return 0;
        unsigned kind=(request>>8)&255;
        if (kind==2 || kind==3) {
            int limit=precision==UINT64_MAX ? -1 : (int)input.args[precision].number;
            const char *s=input.args[index].text;
            if (!s) return 0;
            size_t n;
            if (limit<0) n=strlen(s);
            else {
                const char *end=limit ? memchr(s,0,(size_t)limit) : s;
                n=end ? (size_t)(end-s) : (size_t)limit;
            }
            pieces[i]=s;lengths[i]=n;
        } else if (kind==4 || kind==5) {
            uint64_t number=input.args[index].number;
            if (kind==4) number=(unsigned)number;
            size_t n=number_text(numbers[i],number,(request>>16)&255,(unsigned)(request>>24));
            if (!n) return 0;
            pieces[i]=numbers[i];lengths[i]=n;
        } else return 0;
    }
    const struct ailig_word_region_v1 grants[]={{lengths,count,8,0},
        {bound->spans,count*2,8,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=3,
        .fuel=64+32*(uint64_t)count,.program_action=152,.step=format_step};
    got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    if (got.status || !got.value || got.value>134217729) return 0;
    bound->count=count;bound->size=(size_t)got.value-1;
    bound->bytes=bound->size<=sizeof bound->inline_bytes ? bound->inline_bytes :
        temp_resize(NULL,0,bound->size);
    if (!bound->bytes) return 0;
    for (size_t i=0;i<count;i++) {
        size_t at=bound->spans[2*i],n=bound->spans[2*i+1];
        if (n!=lengths[i] || at>bound->size || n>bound->size-at) {
            release_format(bound);return 0;
        }
        if (n) memcpy(bound->bytes+at,pieces[i],n);
    }
    return 1;
}

static int render_bound(char *dst,size_t cap,const char *fmt,
                        const struct format_schedule *schedule,const struct format_arguments *bound) {
    const struct ailig_word_region_v1 grants[]={{schedule->words,schedule->used,8,0},
        {fmt,strlen(fmt),1,0},{bound->bytes,bound->size,1,0},{bound->spans,bound->count*2,8,0},
        {dst,cap,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=6,
        .fuel=128+48*(uint64_t)schedule->used+(uint64_t)cap,.program_action=153,.step=format_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,32,ailig_temp_resize,&unused,5);
    if (got.status || !got.value || got.value>INT32_MAX+UINT64_C(1)) return -1;
    return (int)(got.value-1);
}

static int render_input(char *dst,size_t cap,const char *fmt,struct format_input input) {
    struct format_schedule schedule;
    struct format_arguments bound;
    if (!prepare_format(fmt,&schedule) || !bind_format(&schedule,input,&bound)) return -1;
    int result=render_bound(dst,cap,fmt,&schedule,&bound);
    release_format(&bound);
    return result;
}

#define render(dst,cap,...) render_input((dst),(cap),FMT_HEAD(__VA_ARGS__,0),FMT_TAIL_INPUT(__VA_ARGS__,0))

/* The scanner, exact substring matcher and numeric list parser all run
   bounded AILIG plans. This dispatcher only binds existing rule families;
   no byte interpretation or cursor decision remains here. */
#include "runtime_abi.h"
extern uint64_t ailig_graph_main(uint64_t,uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_declaration_body(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t);
extern void *ailig_temp_resize(void *,size_t,size_t);

static uint64_t source_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    switch(action) {
    case 94: case 95: case 96: case 99: case 100: case 124: case 125: case 126: return ailig_graph_main(action,a,b,c);
    case 319: case 351: case 375: case 383: return ailig_module_main(action,a,b);
    case 97: return ailig_declaration_body(47,3,a,b,0); /* T_U64 */
    case 98: return ailig_declaration_body(49,a,b,0,0);
    default: return UINT64_MAX;
    }
}

/* Return completed assignments, including a valid partial prefix. C
   applies only the granted offset/length pairs to the varargs destinations. */
/* Input spans are computed by action 94. V4 copies and terminates each
   field under a separate exact writable byte grant. */
static int source_copy_field(const char *s,size_t n,size_t at,size_t len,char *out) {
    const struct ailig_word_region_v1 regions[]={{s,n,1,0},{out,len+1,1,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={at,len},.regions=regions,.region_count=3,
        .fuel=32*(len+1),.program_action=122,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
static __attribute__((unused)) int scan_fields(const char *s,const char *fmt,...) {
    size_t n=strlen(s),f=strlen(fmt);
    if (n>UINT32_MAX-1 || f>UINT32_MAX-1) return 0;
    uint32_t spans[32];
    const struct ailig_word_region_v1 regions[]={
        {s,n+1,1,0},{fmt,f+1,1,0},{spans,32,4,1},{NULL,0,4,1}
    };
    const struct ailig_word_plan_v1 plan={
        .regions=regions,.region_count=4,.fuel=32*(n+f+2)+256,
        .program_action=94,.step=source_step
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    if (r.status || !r.value || r.value>17) return 0;
    unsigned assigned=(unsigned)r.value-1;
    va_list args;
    va_start(args,fmt);
    for (unsigned i=0;i<assigned;i++) {
        size_t at=spans[2*i],len=spans[2*i+1];
        if (at>n || len>n-at || !len) {va_end(args);return 0;}
        char *out=va_arg(args,char *);
        if (!source_copy_field(s,n,at,len,out)) {va_end(args);return 0;}
    }
    va_end(args);
    return (int)assigned;
}

/* Exact, explicitly bounded search/count; no terminator is needed. */
static uint64_t source_match(const char *s,size_t n,const char *key,size_t k,unsigned count) {
    if (n>134217728 || k>134217728) return 0;
    const struct ailig_word_region_v1 regions[]={{s,n,1,0},{key,k,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={count},.regions=regions,.region_count=3,
        .fuel=32*(n+1)*(1+(k+7)/8)+256,.program_action=95,.step=source_step
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    return r.status ? 0 : r.value;
}

static char *source_find(const char *s,const char *key) {
    uint64_t r=source_match(s,strlen(s),key,strlen(key),0);
    return r ? (char *)s+r-1 : NULL;
}
static __attribute__((unused)) char *source_char(const char *s,int c) {
    char key[2]={(char)c,0};
    return source_find(s,key);
}

static __attribute__((unused)) size_t source_numbers(const char *s,unsigned count,uint64_t *values) {
    size_t n=strlen(s);
    const struct ailig_word_region_v1 regions[]={
        {s,n+1,1,0},{values,count ? count : 1,8,1},{NULL,0,4,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={count},.regions=regions,.region_count=3,
        .fuel=32*(n+1)+256,.program_action=96,.step=source_step
    };
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    return r.status || r.value>n+1 ? 0 : (size_t)r.value;
}

/* Region ownership is transferred by AILIG only on full completion. */
struct source_row { uint32_t start,length,kind; };
_Static_assert(sizeof(struct source_row)==12,"source row grant");
static int source_delimiters(char *s,size_t n,const struct source_row *rows,unsigned count,int restore) {
    const struct ailig_word_region_v1 regions[]={{s,n,1,1},{rows,3*(size_t)count,4,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={count,n,restore},.regions=regions,.region_count=3,
        .fuel=32*(n+1),.program_action=123,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,ailig_temp_resize,&unused,2);
    return !got.status && got.value==1;
}
static int source_rows(const char *s,size_t n,struct ailig_region_v1 *owner) {
    uint64_t rows=source_match(s,n,"\n",1,1);
    if (!rows || rows==1) return -1;
    rows--;
    const struct ailig_word_region_v1 regions[]={{s,n,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={rows},.regions=regions,.region_count=2,
        .fuel=32*(n+1)+128*rows+256,.program_action=99,.step=source_step
    };
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,2,ailig_temp_resize,owner,1);
    if (r.status==3) return -2;
    if (r.status || r.value!=rows+1 || owner->bytes!=12*rows) return -1;
    return 0;
}
