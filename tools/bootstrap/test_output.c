/* GNU ld wraps only the reader's allocations, not libc's internal I/O. */
#include "output.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static size_t calls, fail_at, live;
static const struct layout_output *observed;
static const char *initial_data;

/* Revalidation allocates after emission. Observe the caller's descriptor
   during those allocations, including the failure that aborts the check. */
static int fail_allocation(void) {
    if (observed && (observed->length || observed->data!=initial_data)) abort();
    return ++calls==fail_at;
}
void *__real_malloc(size_t);
void *__real_calloc(size_t, size_t);
void *__real_realloc(void *, size_t);
void __real_free(void *);

void *__wrap_malloc(size_t n) {
    if (fail_allocation()) return NULL;
    void *p=__real_malloc(n);
    live+=p!=NULL;
    return p;
}

void *__wrap_calloc(size_t n, size_t width) {
    if (fail_allocation()) return NULL;
    void *p=__real_calloc(n,width);
    live+=p!=NULL;
    return p;
}

void *__wrap_realloc(void *old, size_t n) {
    if (!n) abort();
    if (fail_allocation()) return NULL;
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
    if (requested && fail_allocation()) return NULL;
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

struct records;
struct parameter { uint64_t type; uint32_t length; char name[96]; };
extern struct records *records_new(void);
extern void records_free(struct records *);
extern int records_put(struct records *,const char *,size_t,uint64_t,const struct parameter *,size_t);
extern size_t records_count(struct records *);
extern int records_get(struct records *,const char *,size_t,uint64_t *,const struct parameter **);
extern int records_edge(struct records *,const char *,size_t,const char *,size_t);
extern int records_walk(struct records *,const char *const *,const size_t *,size_t);

/* At the ninth row both declaration arenas and both symbol structures
   grow. Every provider failure must leave the first eight rows intact. */
static void check_declaration_retry(void) {
    size_t points=0;
    for (size_t point=0;point<=points;point++) {
        struct records *r=records_new();
        struct parameter par={.type=17,.length=96,.name="wide"};
        if (!r) abort();
        for (unsigned i=0;i<8;i++)
            if (records_put(r,(const char *)&i,sizeof i,i+100,&par,1)!=1) abort();
        calls=0;fail_at=point;
        int rc=records_put(r,"retry",5,42,&par,1);
        if (!point) {
            if (rc!=1) abort();
            points=calls;
            if (points<2 || points>8) abort();
        } else {
            fail_at=0;
            if (rc!=-1 || records_count(r)!=8) abort();
            uint64_t result;const struct parameter *params;
            if (records_get(r,"retry",5,&result,&params)!=-1) abort();
            for (unsigned i=0;i<8;i++) {
                if (records_get(r,(const char *)&i,sizeof i,&result,&params)!=1 ||
                    result!=i+100 || params->type!=17 || params->length!=96 ||
                    memcmp(params->name,par.name,96)) abort();
            }
            if (records_put(r,"retry",5,42,&par,1)!=1) abort();
        }
        uint64_t result;const struct parameter *params;
        if (records_count(r)!=9 || records_get(r,"retry",5,&result,&params)!=1 ||
            result!=42 || params->type!=17 || params->length!=96) abort();
        records_free(r);
        if (live) abort();
    }
    printf("Declaration allocation failure/retry: %zu cases\n",points);
}

/* Offset-owner creation and edge-arena growth must preserve the logical
   graph on provider failure, allowing a successful retry. */
static void check_csr_retry(void) {
    for (size_t point=1;point<=2;point++) {
        struct records *r=records_new();
        if (!r || records_put(r,"entry",5,0,NULL,0)!=1 ||
            records_put(r,"tail",4,0,NULL,0)!=1) abort();
        calls=0;fail_at=point;
        if (records_edge(r,"entry",5,"tail",4)!=-2) abort();
        fail_at=0;
        for (unsigned i=0;i<8;i++)
            if (records_edge(r,"entry",5,"tail",4)) abort();
        calls=0;fail_at=1;
        if (records_edge(r,"entry",5,"tail",4)!=-2) abort();
        fail_at=0;
        if (records_edge(r,"entry",5,"tail",4)) abort();
        const char *roots[]={"entry"};size_t lengths[]={5};
        if (records_walk(r,roots,lengths,1)) abort();
        records_free(r);
        if (live) abort();
    }
    puts("CSR allocation failure/retry: 4 cases");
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

static int attempt(const char *source, size_t size, int borrowed, int input_cir) {
    char a[65536], b[65536];
    struct layout_output cir={0}, assembly={0};
    if (borrowed) {
        cir=(struct layout_output){a,0,sizeof a};
        assembly=(struct layout_output){b,0,sizeof b};
    }
    int status=0;
    if (input_cir) status=layout_process_cir(source,size,&assembly);
    else {
        status=layout_freestanding_source(source,size,&cir);
        if (status && (cir.data!=(borrowed ? a : NULL) || cir.length)) abort();
        if (!status) status=layout_process_cir(cir.data,cir.length,&assembly);
    }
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
        "fn helper(a:u64) -> u64\n"
        "  block entry(a:u64)\n"
        "    return a\n"
        "end\n"
        "export fn main(a:u64,b:bool) -> u64\n"
        "  block entry(a:u64,b:bool)\n"
        "    let value:u64 = call helper a\n"
        "    branch b then first(value) else other(value)\n"
        "  block first(v:u64)\n"
        "    return v\n"
        "  block other(v:u64)\n"
        "    return v\n"
        "end\n"
        ;
    const uint32_t records[][4]={
        {1,7,0,9},
        {2,1,10,6},
        {2,1,17,5},
        {3,1,23,7},
        {3,1,31,4},
        {4,1,36,2},
        {4,1,39,6},
        {4,3,45,1},
        {4,1,46,1},
        {4,3,47,1},
        {4,1,48,3},
        {4,3,51,1},
        {4,4,53,2},
        {4,1,56,3},
        {5,1,62,5},
        {5,1,68,5},
        {5,3,73,1},
        {5,1,74,1},
        {5,3,75,1},
        {5,1,76,3},
        {5,3,79,1},
        {6,1,85,6},
        {6,1,92,1},
        {7,1,94,3},
        {8,1,98,6},
        {8,1,105,2},
        {8,1,108,4},
        {8,3,112,1},
        {8,1,113,1},
        {8,3,114,1},
        {8,1,115,3},
        {8,3,118,1},
        {8,1,119,1},
        {8,3,120,1},
        {8,1,121,4},
        {8,3,125,1},
        {8,4,127,2},
        {8,1,130,3},
        {9,1,136,5},
        {9,1,142,5},
        {9,3,147,1},
        {9,1,148,1},
        {9,3,149,1},
        {9,1,150,3},
        {9,3,153,1},
        {9,1,154,1},
        {9,3,155,1},
        {9,1,156,4},
        {9,3,160,1},
        {10,1,166,3},
        {10,1,170,5},
        {10,3,175,1},
        {10,1,176,3},
        {10,3,180,1},
        {10,1,182,4},
        {10,1,187,6},
        {10,1,194,1},
        {11,1,200,6},
        {11,1,207,1},
        {11,1,209,4},
        {11,1,214,5},
        {11,3,219,1},
        {11,1,220,5},
        {11,3,225,1},
        {11,1,227,4},
        {11,1,232,5},
        {11,3,237,1},
        {11,1,238,5},
        {11,3,243,1},
        {12,1,247,5},
        {12,1,253,5},
        {12,3,258,1},
        {12,1,259,1},
        {12,3,260,1},
        {12,1,261,3},
        {12,3,264,1},
        {13,1,270,6},
        {13,1,277,1},
        {14,1,281,5},
        {14,1,287,5},
        {14,3,292,1},
        {14,1,293,1},
        {14,3,294,1},
        {14,1,295,3},
        {14,3,298,1},
        {15,1,304,6},
        {15,1,311,1},
        {16,1,313,3},
    };
    const size_t record_count=sizeof records/sizeof records[0];
    unsigned char bytes[sizeof records+1];
    memcpy(bytes+1,records,sizeof records);
    struct layout_output cir={0};
    observed=&cir;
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
    char buffer[65536];
    initial_data=buffer;
    cir=(struct layout_output){buffer,0,sizeof buffer};
    if (layout_validate_tokens(source,sizeof(source)-1,bytes+1,record_count,&cir) ||
        !cir.length || cir.data!=buffer || live || !calls) abort();
    fail_at=calls;
    calls=0;
    cir.length=0;
    if (!layout_validate_tokens(source,sizeof(source)-1,bytes+1,record_count,&cir) ||
        cir.length || cir.data!=buffer || live) abort();
    calls=fail_at=0;
    if (layout_validate_tokens(source,sizeof(source)-1,bytes+1,record_count,&cir) ||
        !cir.length || cir.data!=buffer || live) abort();
    observed=NULL;
    initial_data=NULL;
    cir=(struct layout_output){0};
    bytes[1+(record_count-1)*16+4]=5; /* illegal EOF event in last record */
    if (layout_validate_tokens(source,sizeof(source)-1,bytes+1,record_count,&cir)!=-2 ||
        cir.data || cir.length || live) abort();
    printf("Token layout: %zu allocation failures checked\n",total);
}

int main(int argc, char **argv) {
    /* These checks have no dependency on the input fixture. */
    if (argc==2 && !strcmp(argv[1],"--shared")) {
        check_growth();
        check_csr_retry();
        check_declaration_retry();
        check_dense_scope();
        check_token_owner();
        return 0;
    }
    char source[16384]; /* Includes the 8-byte composition fixture. */
    int input_cir=argc==3 && !strcmp(argv[1],"--cir");
    int validate=argc==3 && !strcmp(argv[1],"--validate");
    FILE *file=(argc==2 || input_cir || validate) ? fopen(argv[argc-1],"rb") : NULL;
    if (!file) return 2;
    size_t size=fread(source,1,sizeof source,file);
    if (!size || !feof(file) || ferror(file)) return 2;
    fclose(file);
    if (validate) {
        calls=fail_at=0;
        if (layout_freestanding_source(source,size,NULL) || live || !calls) return 1;
        size_t total=calls;
        for (size_t point=1;point<=total;point++) {
            calls=0;fail_at=point;
            if (!layout_freestanding_source(source,size,NULL) || live) return 1;
        }
        calls=fail_at=0;
        if (layout_freestanding_source(source,size,NULL) || live) return 1;
        printf("Validation: %zu allocation failures and retry checked\n",total);
        return 0;
    }
    for (int borrowed=0;borrowed<=1;borrowed++) {
        calls=fail_at=0;
        if (attempt(source,size,borrowed,input_cir) || !calls) return 1;
        size_t total=calls;
        for (fail_at=1;fail_at<=total;fail_at++) {
            calls=0;
            if (!attempt(source,size,borrowed,input_cir)) return 1;
        }
        printf("Output %s: %zu allocation failures checked\n",borrowed ? "borrowed" : "owned",total);
    }
    return 0;
}
