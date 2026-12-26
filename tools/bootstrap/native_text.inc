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
        if (child+1<count && compare(base+child*width,base+(child+1)*width)<0) child++;
        if (compare(base+parent*width,base+child*width)>=0) return;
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
    if (n>INT32_MAX-*len) return 0;
    if (*len<cap) {
        size_t room=cap-1-*len;
        if (room && n) memcpy(dst+*len,s,n<room?n:room);
    }
    *len+=n;
    return 1;
}

static int render_args(char *dst,size_t cap,const char *fmt,va_list args) {
    size_t len=0;
    while (*fmt) {
        const char *start=fmt;
        while (*fmt && *fmt!='%') fmt++;
        if (!write_part(dst,cap,&len,start,(size_t)(fmt-start))) return -1;
        if (!*fmt) break;
        fmt++;
        if (*fmt=='%') {
            if (!write_part(dst,cap,&len,fmt++,1)) return -1;
            continue;
        }
        if (*fmt=='s' || !strncmp(fmt,".*s",3)) {
            int limit=-1;
            if (*fmt=='.') { limit=va_arg(args,int); fmt+=2; }
            const char *s=va_arg(args,const char *);
            size_t n=0;
            if (limit<0) n=strlen(s);
            else while (n<(size_t)limit && s[n]) n++;
            if (!write_part(dst,cap,&len,s,n)) return -1;
            fmt++;
            continue;
        }
        unsigned width=0;
        if (*fmt=='0' && (fmt[1]=='4' || fmt[1]=='8')) {
            width=(unsigned)(fmt[1]-'0');
            fmt+=2;
        }
        int wide=!strncmp(fmt,"ll",2);
        if (wide) fmt+=2;
        if (*fmt!='u' && *fmt!='x') return -1;
        unsigned base=*fmt++=='x'?16:10;
        uint64_t n=wide?va_arg(args,unsigned long long):va_arg(args,unsigned);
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
        while (*fmt>='0' && *fmt<='9') width=width*10+(*fmt++-'0');
        if (discard) width=SIZE_MAX;
        if (!width) break;
        int kind=0;
        char delimiter=0;
        if (*fmt=='s') {
            fmt++;
            while (scan_space((unsigned char)*s)) s++;
        } else if (!strncmp(fmt,"[a-z0-9_]",9)) {
            kind=1;
            fmt+=9;
        } else if (!strncmp(fmt,"[u0-9]",6)) {
            kind=2;
            fmt+=6;
        } else if (!strncmp(fmt,"[^",2) && fmt[2] && fmt[3]==']') {
            delimiter=fmt[2];
            fmt+=4;
        } else break;
        unsigned mode=delimiter ? 256u+(unsigned char)delimiter : (unsigned)kind;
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
    va_end(args);
    return assigned;
}
