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

static int write_part(char *dst,size_t cap,size_t *len,const char *s,size_t n) {
    /* The contract of render_args is bounded by INT32_MAX. AILIG chooses
       the committed logical length and physically writable payload. */
    if (*len>UINT32_MAX || cap>UINT32_MAX) return 0;
    uint64_t plan=ailig_module_main(527,((uint64_t)cap<<32)|*len,n);
    if (plan==UINT64_MAX) return 0;
    size_t copy=plan>>32;
    if (copy) memcpy(dst+*len,s,copy);
    *len=(uint32_t)plan;
    return 1;
}

/* Read at most nine bytes, stopping at the template terminator. The low
   byte of each plan is the number of bytes consumed after the percent. */
static uint64_t format_plan(const char *fmt,unsigned action) {
    uint64_t key=0;
    size_t i=0;
    for (;i<8 && fmt[i];i++) key|=(uint64_t)(unsigned char)fmt[i]<<(8*i);
    return ailig_module_main(action,key,i==8?(unsigned char)fmt[8]:0);
}

static int render_args(char *dst,size_t cap,const char *fmt,va_list args) {
    size_t len=0;
    while (*fmt) {
        const char *start=fmt;
        while (*fmt && *fmt!='%') fmt++;
        if (!write_part(dst,cap,&len,start,(size_t)(fmt-start))) return -1;
        if (!*fmt) break;
        fmt++;
        uint64_t plan=format_plan(fmt,367);
        if (!plan) return -1;
        unsigned kind=(plan>>8)&255;
        fmt+=plan&255;
        if (kind==1) {
            if (!write_part(dst,cap,&len,"%",1)) return -1;
            continue;
        }
        if (kind==2 || kind==3) {
            int limit=kind==3?va_arg(args,int):-1;
            const char *s=va_arg(args,const char *);
            size_t n=0;
            if (limit<0) n=strlen(s);
            else while (n<(size_t)limit && s[n]) n++;
            if (!write_part(dst,cap,&len,s,n)) return -1;
            continue;
        }
        if (kind!=4 && kind!=5) return -1;
        unsigned base=(plan>>16)&255, width=plan>>24;
        uint64_t n=kind==5?va_arg(args,unsigned long long):va_arg(args,unsigned);
        /* At most three little-endian groups for an unsigned 64-bit value.
           AILIG pads every non-leading group to eight digits. */
        uint64_t groups[3];
        size_t first=3;
        do {
            uint64_t mode=base|((uint64_t)width<<8);
            groups[--first]=ailig_module_main(335,n,mode);
            n=ailig_module_main(343,n,base);
            width=0;
        } while (n && first);
        if (n) return -1;
        for (size_t i=first;i<3;i++) {
            const char *part=(const char *)&groups[i];
            const char *end=memchr(part,0,8);
            if (!write_part(dst,cap,&len,part,end?(size_t)(end-part):8)) return -1;
        }
    }
    if (cap) dst[len<cap?len:cap-1]=0;
    return (int)len;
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
