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

/* The C adapter is limited to binding the native varargs ABI. Parsing,
   bank expansion, number grouping and clipping are word-machine plans. */
static uint64_t format_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    switch (action) {
    case 24: case 111: case 145: case 146: case 148: case 149:
        return ailig_graph_main(action,a,b,c);
    case 335: case 343: case 367: case 527:
        return ailig_module_main(action,a,b);
    case 147:
        if (a==471 || a==511 || a==727) return ailig_module_main(a,b,c);
        return 0;
    default: return UINT64_MAX;
    }
}

static int write_part(char *dst,size_t cap,size_t *len,const char *s,size_t n) {
    const struct ailig_word_region_v1 grants[]={{s,n,1,0},{dst,cap,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={*len},.regions=grants,.region_count=3,
        .fuel=64+(uint64_t)n,.program_action=149,.step=format_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,4,ailig_temp_resize,&unused,2);
    if (got.status || !got.value || got.value>INT32_MAX+UINT64_C(1)) return 0;
    *len=(size_t)got.value-1;
    return 1;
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

static int render_scheduled(char *dst,size_t cap,const char *fmt,
                            const struct format_schedule *schedule,va_list args) {
    size_t len=0;
    for (size_t i=0;i<schedule->used;i+=3) {
        uint64_t request=schedule->words[i];
        if (!request) {
            if (!write_part(dst,cap,&len,fmt+schedule->words[i+1],schedule->words[i+2])) return -1;
            continue;
        }
        unsigned kind=(request>>8)&255;
        if (kind==1) {
            if (!write_part(dst,cap,&len,"%",1)) return -1;
        } else if (kind==2 || kind==3) {
            int limit=kind==3?va_arg(args,int):-1;
            const char *s=va_arg(args,const char *);
            size_t n;
            if (limit<0) n=strlen(s);
            else {
                const char *end=limit ? memchr(s,0,(size_t)limit) : s;
                n=end ? (size_t)(end-s) : (size_t)limit;
            }
            if (!write_part(dst,cap,&len,s,n)) return -1;
        } else if (kind==4 || kind==5) {
            uint64_t number=kind==5?va_arg(args,unsigned long long):va_arg(args,unsigned);
            char bytes[24];
            size_t n=number_text(bytes,number,(request>>16)&255,(unsigned)(request>>24));
            if (!n || !write_part(dst,cap,&len,bytes,n)) return -1;
        } else return -1;
    }
    if (cap) dst[len<cap?len:cap-1]=0;
    return (int)len;
}

static int render_args(char *dst,size_t cap,const char *fmt,va_list args) {
    struct format_schedule schedule;
    if (!prepare_format(fmt,&schedule)) return -1;
    return render_scheduled(dst,cap,fmt,&schedule,args);
}

static int render(char *dst,size_t cap,const char *fmt,...) {
    va_list args;
    va_start(args,fmt);
    int result=render_args(dst,cap,fmt,args);
    va_end(args);
    return result;
}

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
static int scan_fields(const char *s,const char *fmt,...) {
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
