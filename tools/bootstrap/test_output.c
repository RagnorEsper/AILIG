/* GNU ld wraps only the reader's allocations, not libc's internal I/O. */
#include "output.h"
#include <stdio.h>
#include <stdlib.h>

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

int main(int argc, char **argv) {
    check_growth();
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
