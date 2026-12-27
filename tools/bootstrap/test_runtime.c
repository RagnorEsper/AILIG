/* Run actual emitted heap-v1 code and the Linux byte-filter runtime. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <unistd.h>

typedef void *(*allocator)(void *,uint64_t,uint64_t);
typedef uint64_t (*releaser)(void *,void *,uint64_t,uint64_t);
extern void *ailig_heap_allocate_v1(void *,uint64_t,uint64_t);
extern uint64_t ailig_heap_release_v1(void *,void *,uint64_t,uint64_t);
extern uint64_t heap_one_heap_v1(uint64_t *,uint64_t,void *,allocator,releaser);
extern uint64_t heap_branch_heap_v1(uint64_t *,uint64_t,void *,allocator,releaser);
extern uint64_t heap_multi_heap_v1(uint64_t *,uint64_t,void *,allocator,releaser);
extern uint64_t ailig_module_normalizebyte(uint64_t,uint64_t);
typedef uint64_t (*step_fn)(uint64_t,uint64_t);
struct filter_result { uint64_t written,status; };
extern struct filter_result ailig_byte_filter_v1(const uint8_t *,uint64_t,uint8_t *,uint64_t,uint64_t,step_fn);

struct grant { void *live[5]; uint64_t *borrowed; unsigned allocs,frees,peak,mode; };
static void *allocate(void *ctx,uint64_t n,uint64_t align) {
    struct grant *g=ctx;
    if (!g || n!=8 || align!=8) abort();
    g->allocs++;
    if (g->mode==1) return NULL;
    if (g->mode==2) return (char *)g->borrowed+1;
    if (g->mode==3) return g->borrowed;
    if (g->mode==4 && g->live[0]) return g->live[0];
    if (g->mode==6 && g->allocs==2) return NULL;
    void *p=ailig_heap_allocate_v1(NULL,n,align);
    if (!p) abort();
    unsigned live=0;
    for (unsigned i=0;i<5;i++) {
        if (g->live[i]==p) abort();
        if (g->live[i]) live++;
    }
    for (unsigned i=0;i<5;i++) if (!g->live[i]) {
        g->live[i]=p;
        if (++live>g->peak) g->peak=live;
        return p;
    }
    abort();
}
static uint64_t release(void *ctx,void *p,uint64_t n,uint64_t align) {
    struct grant *g=ctx;
    if (!g || n!=8 || align!=8) abort();
    for (unsigned i=0;i<5;i++) if (g->live[i]==p) {
        if (g->mode==5) return 1;
        if (ailig_heap_release_v1(NULL,p,n,align)) abort();
        g->live[i]=NULL;g->frees++;return 0;
    }
    abort();
}
static uint64_t identity(uint64_t a,uint64_t b) {(void)b;return a;}
static uint64_t invalid(uint64_t a,uint64_t b) {(void)a;(void)b;return 257;}
static int filter(void) {
    uint8_t source[]={13,10,13,13,10,0,255,13},dst[12];
    const uint8_t expected[]={10,13,10,0,255,13};
    memset(dst,0xa5,sizeof dst);
    struct filter_result r=ailig_byte_filter_v1(source,sizeof source,dst,sizeof dst,8,ailig_module_normalizebyte);
    if (r.status || r.written!=sizeof expected || memcmp(dst,expected,sizeof expected) || dst[6]!=0xa5) return 10;
    for (uint64_t fuel=0;fuel<=8;fuel++) {
        uint8_t ref[8];size_t n=0;
        for (uint64_t i=0;i<fuel;i++) if (!(source[i]==13 && i+1<8 && source[i+1]==10)) ref[n++]=source[i];
        memset(dst,0xa5,sizeof dst);
        r=ailig_byte_filter_v1(source,8,dst,8,fuel,ailig_module_normalizebyte);
        if (r.status!=(fuel<8) || r.written!=n || memcmp(dst,ref,n) || dst[n]!=0xa5) return 11;
    }
    r=ailig_byte_filter_v1(NULL,0,NULL,0,0,identity);
    if (r.status || r.written) return 12;
    r=ailig_byte_filter_v1(source,8,dst,7,8,identity);
    if (r.status!=2 || r.written) return 13;
    uint8_t overlap[16]={0};
    r=ailig_byte_filter_v1(overlap,8,overlap+1,8,8,identity);
    if (r.status!=2 || r.written) return 14;
    r=ailig_byte_filter_v1(NULL,1,dst,8,1,identity);
    if (r.status!=2 || r.written) return 15;
    r=ailig_byte_filter_v1((uint8_t *)(UINTPTR_MAX-1),3,dst,8,3,identity);
    if (r.status!=2 || r.written) return 16;
    r=ailig_byte_filter_v1(source,8,(uint8_t *)(UINTPTR_MAX-1),8,8,identity);
    if (r.status!=2 || r.written) return 17;
    r=ailig_byte_filter_v1(source,8,dst,8,8,NULL);
    if (r.status!=2 || r.written) return 18;
    r=ailig_byte_filter_v1(source,8,dst,8,8,invalid);
    if (r.status!=2 || r.written) return 19;
    long page=sysconf(_SC_PAGESIZE);
    if (page<=0) return 20;
    uint8_t *mem=mmap(NULL,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (mem==MAP_FAILED || mprotect(mem+page,(size_t)page,PROT_NONE)) return 21;
    for (unsigned a=0;a<256;a++) {
        mem[page-1]=(uint8_t)a;
        r=ailig_byte_filter_v1(mem+page-1,1,dst,1,1,identity);
        if (r.status || r.written!=1 || dst[0]!=a) return 22;
        r=ailig_byte_filter_v1(mem+page-1,1,dst,1,1,ailig_module_normalizebyte);
        if (r.status || r.written!=1 || dst[0]!=a) return 23;
    }
    if (munmap(mem,(size_t)page*2)) return 24;
    return 0;
}
int main(int argc,char **argv) {
    struct rlimit core={0,0};
    if (setrlimit(RLIMIT_CORE,&core)) return 99;
    uint64_t cell=0;
    struct grant g={.borrowed=&cell};
    if (argc==2) {
        int mode=atoi(argv[1]);
        g.mode=(unsigned)mode;
        if (mode==7) heap_one_heap_v1(&cell,1,&g,NULL,release);
        else if (mode==8) heap_one_heap_v1(&cell,1,&g,allocate,NULL);
        else if (mode==4 || mode==6) heap_multi_heap_v1(&cell,1,&g,allocate,release);
        else heap_one_heap_v1(&cell,1,&g,allocate,release);
        return 90;
    }
    if (heap_one_heap_v1(&cell,UINT64_MAX,&g,allocate,release)!=UINT64_MAX ||
        cell!=UINT64_MAX || g.allocs!=1 || g.frees!=1 || g.peak!=1) return 1;
    if (heap_multi_heap_v1(&cell,UINT64_MAX,&g,allocate,release)!=UINT64_MAX-1 ||
        g.allocs!=4 || g.frees!=4 || g.peak!=2) return 2;
    cell=10;
    if (heap_branch_heap_v1(&cell,20,&g,allocate,release)!=20 || cell!=20 ||
        heap_branch_heap_v1(&cell,2,&g,allocate,release)!=20 || cell!=20 ||
        g.allocs!=6 || g.frees!=6) return 6;
    for (unsigned i=0;i<5;i++) if (g.live[i]) return 3;
    if (heap_one_heap_v1(&cell,42,NULL,ailig_heap_allocate_v1,ailig_heap_release_v1)!=42 || cell!=42) return 4;
    if (ailig_heap_allocate_v1(NULL,7,8) || ailig_heap_allocate_v1(NULL,8,16) ||
        ailig_heap_allocate_v1(&g,8,8) || !ailig_heap_release_v1(NULL,NULL,8,8)) return 5;
    return filter();
}
