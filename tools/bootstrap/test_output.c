/* GNU ld wraps only the reader's allocations, not libc's internal I/O. */
#include "output.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static size_t calls, fail_at, live;
void *__real_malloc(size_t);
void *__real_calloc(size_t, size_t);
void *__real_realloc(void *, size_t);
void __real_free(void *);

void *__wrap_malloc(size_t n) {
    if (++calls==fail_at) return NULL;
    void *p=__real_malloc(n);
    live+=p!=NULL;
    return p;
}

void *__wrap_calloc(size_t n, size_t width) {
    if (++calls==fail_at) return NULL;
    void *p=__real_calloc(n,width);
    live+=p!=NULL;
    return p;
}

void *__wrap_realloc(void *old, size_t n) {
    if (!n) abort();
    if (++calls==fail_at) return NULL;
    int fresh=old==NULL;
    void *p=__real_realloc(old,n);
    live+=fresh && p!=NULL;
    return p;
}

void __wrap_free(void *p) {
    if (p && !live) abort();
    if (p) --live;
    __real_free(p);
}

#ifdef AILIG_NATIVE_TEMP
void *__real_ailig_temp_resize(void *,size_t,size_t);
void *__wrap_ailig_temp_resize(void *old,size_t used,size_t requested) {
    if (requested && ++calls==fail_at) return NULL;
    void *p=__real_ailig_temp_resize(old,used,requested);
    if (!old && p) ++live;
    if (old && !requested) {
        if (!live || p) abort();
        --live;
    }
    return p;
}
#endif

struct scope;
extern struct scope *scope_new(void);
extern void scope_free(struct scope *);
extern int scope_put(struct scope *,const char *,size_t,uint64_t);
extern uint64_t scope_get(struct scope *,const char *,size_t);

/* Failure of either the new index or the dense array must leave the old
   table usable, including a subsequent retry of the same insertion. */
static void check_growth(void) {
    for (size_t point=1;point<=2;point++) {
        struct scope *s=scope_new();
        if (!s) abort();
        for (unsigned i=0;i<8;i++)
            if (scope_put(s,(const char *)&i,sizeof i,i)!=1) abort();
        calls=0;
        fail_at=point;
        if (scope_put(s,"retry",5,42)!=-1) abort();
        fail_at=0;
        for (unsigned i=0;i<8;i++)
            if (scope_get(s,(const char *)&i,sizeof i)!=i) abort();
        if (scope_put(s,"retry",5,42)!=1 || scope_get(s,"retry",5)!=42) abort();
        scope_free(s);
        if (live) abort();
    }
}

/* Binary names with a shared prefix cross repeated index growth;
   the value oracle is independent of hash-table placement. */
static void check_dense_scope(void) {
    struct scope *s=scope_new();
    if (!s) abort();
    for (unsigned i=0;i<512;i++) {
        unsigned char name[96]={0xff,0,0x7f};
        name[94]=(unsigned char)i;name[95]=(unsigned char)(i>>8);
        if (scope_put(s,(const char *)name,sizeof name,i+17)!=1) abort();
    }
    for (unsigned i=0;i<513;i++) {
        unsigned char name[96]={0xff,0,0x7f};
        name[94]=(unsigned char)i;name[95]=(unsigned char)(i>>8);
        if (scope_get(s,(const char *)name,sizeof name)!=(i<512 ? i+17 : UINT64_MAX)) abort();
        if (i<512 && scope_put(s,(const char *)name,sizeof name,0)!=0) abort();
    }
    /* Every name length, including the packing boundaries, must retain
       embedded zeros and distinguish the last byte from a shared prefix. */
    unsigned char name[97]={0xde,0,0xad};
    for (unsigned n=1;n<=96;n++) {
        name[n-1]^=0x80;
        if (scope_put(s,(const char *)name,n,1000+n)!=1 ||
            scope_get(s,(const char *)name,n)!=1000+n ||
            scope_get(s,(const char *)name,n-1)!=(n==1 ? UINT64_MAX : 999+n)) abort();
        name[n-1]^=1;
        if (scope_get(s,(const char *)name,n)!=UINT64_MAX) abort();
        name[n-1]^=1;
    }
    if (scope_put(s,(const char *)name,97,1)!=-1 || scope_get(s,(const char *)name,97)!=UINT64_MAX) abort();
    scope_free(s);
    if (live) abort();
}

static int attempt(const char *source, size_t size, int borrowed) {
    char a[65536], b[65536];
    struct layout_output cir={0}, assembly={0};
    if (borrowed) {
        cir=(struct layout_output){a,0,sizeof a};
        assembly=(struct layout_output){b,0,sizeof b};
    }
    int status=layout_freestanding_source(source,size,&cir);
    if (status && (cir.data!=(borrowed ? a : NULL) || cir.length)) abort();
    if (!status) status=layout_process_cir(cir.data,cir.length,&assembly);
    if (status && (assembly.data!=(borrowed ? b : NULL) || assembly.length)) abort();
    if (!status && (!assembly.data || !assembly.length)) abort();
    layout_output_release(&cir);
    layout_output_release(&assembly);
    if (live) abort();
    return status;
}

/* A known valid pure token stream enters the actual layout_validate_tokens
   API, including unaligned records and fault injection at every allocation. */
static void check_token_owner(void) {
    const unsigned char source[]=
        "ailig 0.3\n"
        "module probe\n"
        "profile pure\n"
        "export fn main(a:u64) -> u64\n"
        "  block entry(a:u64)\n"
        "    let value:u64 = 7\n"
        "    return value\n"
        "end\n"
        ;
    const uint32_t records[][4]={
        {1,7,0,9},
        {2,1,10,6},
        {2,1,17,5},
        {3,1,23,7},
        {3,1,31,4},
        {4,1,36,6},
        {4,1,43,2},
        {4,1,46,4},
        {4,3,50,1},
        {4,1,51,1},
        {4,3,52,1},
        {4,1,53,3},
        {4,3,56,1},
        {4,4,58,2},
        {4,1,61,3},
        {5,1,67,5},
        {5,1,73,5},
        {5,3,78,1},
        {5,1,79,1},
        {5,3,80,1},
        {5,1,81,3},
        {5,3,84,1},
        {6,1,90,3},
        {6,1,94,5},
        {6,3,99,1},
        {6,1,100,3},
        {6,3,104,1},
        {6,2,106,1},
        {7,1,112,6},
        {7,1,119,5},
        {8,1,125,3},
    };
    const size_t record_count=sizeof records/sizeof records[0];
    unsigned char bytes[sizeof records+1];
    memcpy(bytes+1,records,sizeof records);
    struct layout_output cir={0};
    calls=fail_at=0;
    if (layout_validate_tokens(source,sizeof(source)-1,bytes+1,record_count,&cir) ||
        !cir.data || !cir.length || !calls) abort();
    size_t total=calls;
    layout_output_release(&cir);
    if (live) abort();
    for (size_t failure=1;failure<=total;failure++) {
        calls=0;fail_at=failure;
        if (!layout_validate_tokens(source,sizeof(source)-1,bytes+1,record_count,&cir) ||
            cir.data || cir.length || live) abort();
    }
    calls=fail_at=0;
    bytes[1+(record_count-1)*16+4]=5; /* illegal EOF event in last record */
    if (layout_validate_tokens(source,sizeof(source)-1,bytes+1,record_count,&cir)!=-2 ||
        cir.data || cir.length || live) abort();
    printf("Token layout: %zu allocation failures checked\n",total);
}

int main(int argc, char **argv) {
    check_growth();
    check_dense_scope();
    check_token_owner();
    char source[16384]; /* Includes the 8-byte composition fixture. */
    FILE *file=argc==2 ? fopen(argv[1],"rb") : NULL;
    if (!file) return 2;
    size_t size=fread(source,1,sizeof source,file);
    if (!size || !feof(file) || ferror(file)) return 2;
    fclose(file);
    for (int borrowed=0;borrowed<=1;borrowed++) {
        calls=fail_at=0;
        if (attempt(source,size,borrowed) || !calls) return 1;
        size_t total=calls;
        for (fail_at=1;fail_at<=total;fail_at++) {
            calls=0;
            if (!attempt(source,size,borrowed)) return 1;
        }
        printf("Output %s: %zu allocation failures checked\n",borrowed ? "borrowed" : "owned",total);
    }
    return 0;
}
