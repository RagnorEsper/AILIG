/* Run actual emitted heap-v1 code and the Linux byte-filter runtime. */
#include <stdint.h>
#include "runtime_abi.h"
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
extern void *ailig_temp_resize(void *,size_t,size_t);
extern uint64_t ailig_module_main(uint64_t,uint64_t,uint64_t);
static unsigned provider_calls,provider_mode;
static struct ailig_region_v1 *provider_owner;
static void *region_grant(void *p,size_t old,size_t n) {
    ++provider_calls;
    if (provider_mode==1) return n ? NULL : p;
    if (provider_mode==2) return (void *)(uintptr_t)1;
    if (provider_mode==3) return provider_owner;
    return ailig_temp_resize(p,old,n);
}
static int regions(void) {
    struct ailig_region_v1 r={0};
    if (ailig_region_resize_v1(&r,3,17,region_grant) || r.bytes!=51 || !r.base ||
        r.generation!=1 || r.borrowed || provider_calls!=1) return 30;
    memset(r.base,0x5a,51);
    struct ailig_native_result_v1 loan=ailig_region_borrow_v1(&r,3,7,1);
    if (loan.status || loan.value!=(uintptr_t)r.base+3 || r.borrowed!=1) return 31;
    if (ailig_region_borrow_v1(&r,0,1,1).status!=2 ||
        ailig_region_resize_v1(&r,1,1,region_grant)!=2 ||
        ailig_region_resize_v1(&r,0,0,region_grant)!=2 ||
        ailig_region_end_loan_v1(&r,2)!=2 || provider_calls!=1 ||
        ailig_region_end_loan_v1(&r,1) || r.borrowed ||
        ailig_region_end_loan_v1(&r,1)!=2) return 32;
    if (ailig_region_resize_v1(&r,1025,8,region_grant) || r.bytes!=8200 ||
        r.generation!=2 || provider_calls!=2) return 33;
    for (unsigned i=0;i<51;i++) if (((uint8_t *)r.base)[i]!=0x5a) return 34;
    if (ailig_region_borrow_v1(&r,0,1,1).status!=2 ||
        ailig_region_borrow_v1(&r,8200,1,2).status!=2 ||
        ailig_region_borrow_v1(&r,0,0,2).status!=2 ||
        ailig_region_borrow_v1(&r,1,UINT64_MAX,2).status!=2) return 35;
    loan=ailig_region_borrow_v1(&r,8199,1,2);
    if (loan.status || ailig_region_end_loan_v1(&r,2)) return 36;
    struct ailig_region_v1 before=r;
    if (ailig_region_resize_v1(&r,8200,1,region_grant) || provider_calls!=2 ||
        memcmp(&before,&r,sizeof r)) return 37;
    provider_mode=1;
    if (ailig_region_resize_v1(&r,9000,1,region_grant)!=1 ||
        memcmp(&before,&r,sizeof r) ||
        ailig_region_resize_v1(&r,0,0,region_grant)!=1 ||
        memcmp(&before,&r,sizeof r) || provider_calls!=4) return 38;
    provider_mode=0;
    if (ailig_region_resize_v1(&r,0,8,region_grant)!=2 ||
        ailig_region_resize_v1(&r,1,0,region_grant)!=2 ||
        ailig_region_resize_v1(&r,UINT64_MAX,8,region_grant)!=2 ||
        ailig_region_resize_v1(&r,134217728,2,region_grant)!=2 ||
        ailig_region_resize_v1(&r,1,1,NULL)!=2 || provider_calls!=4) return 39;
    struct ailig_region_v1 bad={NULL,8,1,0};
    if (ailig_region_resize_v1(&bad,1,1,region_grant)!=2 ||
        ailig_region_resize_v1(NULL,1,1,region_grant)!=2 ||
        ailig_region_resize_v1((void *)(UINTPTR_MAX-7),1,1,region_grant)!=2 ||
        ailig_region_resize_v1((void *)(uintptr_t)1,1,1,region_grant)!=2) return 40;
    bad=(struct ailig_region_v1){&bad,8,1,0};
    if (ailig_region_resize_v1(&bad,1,1,region_grant)!=2) return 41;
    r.generation=UINT64_MAX;
    if (ailig_region_resize_v1(&r,0,0,region_grant)!=2 || provider_calls!=4) return 42;
    r.generation=2;
    if (ailig_region_resize_v1(&r,0,0,region_grant) || r.base || r.bytes ||
        r.generation!=3 || r.borrowed || provider_calls!=5) return 43;
    if (ailig_region_resize_v1(&r,8,1,region_grant) || r.generation!=4 ||
        ailig_region_borrow_v1(&r,0,1,2).status!=2 ||
        ailig_region_resize_v1(&r,0,0,region_grant) || r.generation!=5) return 44;
    return 0;
}
static uint64_t scalar_step(uint64_t a,uint64_t state,uint64_t target) {
    (void)target;return state+a;
}
static uint64_t prefix_step(uint64_t a,uint64_t byte,uint64_t index) {
    if (byte==255) return 2;
    return byte==index+a;
}
static int runners(void) {
    struct ailig_native_result_v1 r;
    for (uint64_t fuel=0;fuel<=6;fuel++) {
        r=ailig_scalar_until_v1(2,10,12,fuel,2,scalar_step);
        if (r.status!=(fuel<4) || r.value!=2+2*(fuel<4?fuel:4)) return 50;
    }
    if (ailig_scalar_until_v1(1,2,3,1,0,scalar_step).status!=2 ||
        ailig_scalar_until_v1(1,2,3,1,3,scalar_step).status!=2 ||
        ailig_scalar_until_v1(1,4,3,1,1,scalar_step).status!=2 ||
        ailig_scalar_until_v1(4,2,3,1,1,scalar_step).status!=2 ||
        ailig_scalar_until_v1(1,2,3,1,1,NULL).status!=2) return 51;
    for (uint64_t n=0;n<=1048576;n=n ? n*2 : 1) {
        uint64_t expected=0;
        while (expected<n) expected=ailig_module_main(271,expected,n);
        r=ailig_scalar_until_v1(0,n,1048576,32,271,ailig_module_main);
        if (r.status || r.value!=expected) return 52;
    }
    uint8_t b[]={4,5,6,0,255};
    for (uint64_t fuel=0;fuel<=5;fuel++) {
        r=ailig_byte_prefix_v1(b,5,2,fuel,2,prefix_step);
        if (r.status!=(fuel<=3) || r.value!=(fuel<3?fuel:3)) return 53;
    }
    r=ailig_byte_prefix_v1(b+4,1,0,1,0,prefix_step);
    if (r.status!=2 || r.value) return 54;
    if (ailig_byte_prefix_v1(NULL,1,0,1,0,prefix_step).status!=2 ||
        ailig_byte_prefix_v1(b,5,UINT64_MAX-1,5,0,prefix_step).status!=2 ||
        ailig_byte_prefix_v1((void *)(UINTPTR_MAX-1),3,0,3,0,prefix_step).status!=2 ||
        ailig_byte_prefix_v1(b,5,0,5,0,NULL).status!=2 ||
        ailig_byte_prefix_v1(NULL,0,UINT64_MAX,0,0,prefix_step).status) return 55;
    long page=sysconf(_SC_PAGESIZE);
    if (page<=0) return 56;
    uint8_t *mem=mmap(NULL,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (mem==MAP_FAILED || mprotect(mem+page,(size_t)page,PROT_NONE)) return 57;
    for (unsigned a=0;a<256;a++) {
        mem[page-1]=(uint8_t)a;
        for (uint64_t action=119;action<=127;action+=8) {
            uint64_t expected=ailig_module_main(action,a,1);
            r=ailig_byte_prefix_v1(mem+page-1,1,1,1,action,ailig_module_main);
            if (r.status!=(expected>1?2:0) || r.value!=(expected==1)) return 58;
        }
    }
    if (munmap(mem,(size_t)page*2)) return 59;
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
        if (mode==9 || mode==10) {
            struct ailig_region_v1 region={0};
            provider_mode=(unsigned)mode-7;
            provider_owner=&region;
            ailig_region_resize_v1(&region,8,1,region_grant);
        } else if (mode==7) heap_one_heap_v1(&cell,1,&g,NULL,release);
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
    int result=filter();
    if (!result) result=regions();
    if (!result) result=runners();
    return result;
}
