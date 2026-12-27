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

static int scan_space(unsigned char c) {
    return c<=32 && ailig_module_main(319,c,0);
}

/* Only bounded fields and discarded words occur in the two source grammars.
   Return the number of assignments so the optional third parameter works. */
static int scan_fields(const char *s,const char *fmt,...) {
    va_list args;
    va_start(args,fmt);
    int assigned=0;
    while (*fmt) {
        if (*fmt==' ') {
            while (scan_space((unsigned char)*s)) s++;
            fmt++;
            continue;
        }
        if (*fmt!='%') {
            if (*s!=*fmt) break;
            s++;
            fmt++;
            continue;
        }
        fmt++;
        int discard=*fmt=='*';
        if (discard) fmt++;
        size_t width=0;
        while (*fmt>='0' && *fmt<='9') {
            width=ailig_module_main(383,(unsigned char)*fmt++,width);
            if (width==UINT64_MAX) goto finished;
        }
        uint64_t plan=format_plan(fmt,375);
        if (!plan) break;
        fmt+=plan&255;
        unsigned mode=plan>>8;
        if (discard) {
            if (mode || width) break;
            width=SIZE_MAX;
        }
        if (!width) break;
        if (!mode) while (scan_space((unsigned char)*s)) s++;
        size_t n=0;
        while (n<width && ailig_module_main(351,(unsigned char)s[n],mode)) n++;
        if (!n) break;
        if (!discard) {
            char *out=va_arg(args,char *);
            memcpy(out,s,n);
            out[n]=0;
            assigned++;
        }
        s+=n;
    }
finished:
    va_end(args);
    return assigned;
}
