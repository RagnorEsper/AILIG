/* Independent runtime and graph controls. The generated AILIG plan is
   executed by the same native word machine as the production reader. */
#include "runtime_abi.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <unistd.h>

extern int graph_walk(size_t,const uint32_t *,size_t,const uint32_t *,size_t,const uint32_t *);
extern uint64_t ailig_module_main(uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_graph_main(uint64_t,uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_declaration_body(uint64_t,uint64_t,uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_declaration_signature(uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_value_main(uint64_t,uint64_t,uint64_t,uint64_t);

#define INS(op,d,a,b,c,imm) ((uint64_t)(op)|((uint64_t)(d)<<8)|((uint64_t)(a)<<12)|((uint64_t)(b)<<16)|((uint64_t)(c)<<20)|((uint64_t)(uint32_t)(imm)<<32))
static uint64_t program[32];
static size_t calls;
static uint64_t step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    ++calls;
    if (action==99) return a<32 ? program[a] : 0;
    return a+b+c+action;
}
extern uint64_t ailig_flow_main(uint64_t,uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_module_shapermute(uint64_t,uint64_t,uint64_t);

/* The fixed path cannot resize, publish, alias a writable span or
   accidentally fall back to the ownership rules of V6. */
static int fixed_grants(void) {
    uint8_t a[8]={0},b[8]={7,0,0,0,0,0,0,0};
    struct ailig_word_region_v1 grants[]={{a,sizeof a,1,1},{b,sizeof b,1,0},{NULL,0,1,1}};
    struct ailig_word_plan_v1 p={.initial={0,7,8},.regions=grants,.region_count=3,
        .fuel=11,.program_action=99,.step=step};
    program[0]=INS(8,0,0,1,0,0);
    program[1]=INS(25,3,0,0,2,0x10);
    program[2]=INS(14,0,3,0,0,0);
    struct ailig_native_result_v1 g=ailig_word_machine_fixed(&p);
    if (g.status || g.value!=1 || memcmp(a,b,sizeof a)) return 401;
    p.fuel--;
    g=ailig_word_machine_fixed(&p);
    if (g.status!=1 || g.value) return 402;
    p.fuel++;
    grants[1].base=a;
    calls=0;
    if (ailig_word_machine_fixed(&p).status!=2 || calls) return 403;
    grants[1].base=b;
    program[0]=INS(8,0,0,1,0,1);
    if (ailig_word_machine_fixed(&p).status!=2) return 404;
    for (unsigned slot=0;slot<3;slot++) {
        program[0]=INS(16,0,1,0,0,slot);
        if (ailig_word_machine_fixed(&p).status!=2) return 405;
        program[0]=INS(18,0,1,0,0,slot);
        if (ailig_word_machine_fixed(&p).status!=2) return 406;
    }
    program[0]=INS(14,0,1,0,0,0);
    if (ailig_word_machine_v6(&p,0,NULL,NULL).status!=2) return 407;
    p.regions=NULL;p.region_count=0;
    g=ailig_word_machine_fixed(&p);
    if (g.status || g.value!=7) return 408;
    puts("PASS: fixed grants, no provider, bounds, overlap, fuel and transfer refusal");
    return 0;
}

/* Check word-level rules independently of the plan assembler. In particular,
   the original local IDs 38, 45, 48, 111 and 900 had multiple meanings. */
static int fixed_rules(void) {
    static const uint64_t values[]={0,1,3,7,15,16,255,256,471,511,727,791,0xffff,0x10000,
        0xfffffff,0x10000000,UINT32_MAX,1ull<<32,UINT64_MAX};
    for (unsigned i=0;i<sizeof values/sizeof *values;i++)
    for (unsigned j=0;j<sizeof values/sizeof *values;j++) {
        uint64_t a=values[i],b=values[j],c=(i+j)%2;
        uint64_t pack=(a>15 || (b>UINT32_MAX && b!=UINT64_MAX))
            ? UINT64_MAX : (c<<36)|((uint64_t)(uint32_t)b<<4)|a;
        if (ailig_graph_main(2106,a,b,c)!=pack) return 409;
        if (ailig_graph_main(2106,0,0,a)!=(a>0xfffffff?UINT64_MAX:a<<36)) return 410;
        uint64_t ref=(uint32_t)(pack>>4);
        if (ref==UINT32_MAX) ref=UINT64_MAX;
        if (ailig_graph_main(2107,pack,a,b)!=ailig_declaration_body(pack&15,ref,pack>>36,a,b)) return 411;
        if (ailig_graph_main(2201,pack,a,b)!=ailig_flow_main(pack&15,ref,a,b)) return 412;
        if (ailig_graph_main(2300,a,b,c)!=ailig_value_main(a,b>>4,b&15,c)) return 413;
        if (ailig_graph_main(2100,a,b,c)!=ailig_declaration_body(38,a,b,0,c) ||
            ailig_graph_main(2102,a,b,c)!=ailig_declaration_body(45,a,b,c,0) ||
            ailig_graph_main(2104,a,b,c)!=ailig_declaration_body(48,a,b,c,0) ||
            ailig_graph_main(2125,a,b,c)!=ailig_declaration_body(32,(uint32_t)a,a>>32,b,c)) return 414;
        if (ailig_graph_main(2000,a,b,c)!=ailig_module_main(a,b,c) ||
            ailig_graph_main(1135,a,b,c)!=ailig_module_main(111,a,b)) return 415;
        uint64_t text=(a==471 || a==511 || a==727 || a==791)?ailig_module_main(a,b,c):0;
        if (ailig_graph_main(2001,a,b,c)!=text) return 416;
        if (ailig_graph_main(2004,a,b,c)!=ailig_module_shapermute(a,c,b) ||
            ailig_graph_main(2122,a,b,c)!=ailig_declaration_body(37,1819242338,a,b,c)) return 417;
    }
    puts("PASS: fixed rule routes, overloaded local actions, packed fields and sentinel boundaries");
    return 0;
}

static int machine(void) {
    uint32_t input[]={7,11}, output[2]={0,0};
    uint64_t wide[]={0,0};
    struct ailig_word_region_v1 r[]={{input,2,4,0},{output,2,4,1},{wide,2,8,1}};
    struct ailig_word_plan_v1 p={.regions=r,.region_count=3,.fuel=32,.program_action=99,.step=step};
    /* Compute 7+11+3+1 = 22, write both widths, read, arithmetic, branch. */
    const uint64_t plan[]={
        INS(1,0,0,0,0,0), INS(7,1,0,0,0,0), INS(15,0,0,0,0,1),
        INS(7,2,0,0,0,0), INS(1,3,0,0,0,3), INS(9,4,1,2,3,1),
        INS(8,0,0,4,0,1), INS(8,0,0,4,0,2), INS(7,5,0,0,0,2),
        INS(3,6,5,3,0,0), INS(4,6,6,3,0,0), INS(5,6,6,0,0,1),
        INS(6,6,6,0,0,7), INS(2,7,6,0,0,0), INS(1,8,0,0,0,3),
        INS(10,0,7,8,0,17), INS(0,0,0,0,0,0), INS(11,0,7,8,0,16),
        INS(12,0,8,4,0,20), INS(0,0,0,0,0,0), INS(15,7,7,0,0,-1),
        INS(13,0,0,0,0,23), INS(0,0,0,0,0,0), INS(14,0,7,0,0,0)
    };
    memcpy(program,plan,sizeof plan);
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=2 || output[1]!=22 || wide[1]!=22 || output[0] || wide[0]) return 1;
    for (unsigned fuel=0;fuel<20;fuel++) {
        p.fuel=fuel; calls=0;
        got=ailig_word_machine_v1(&p);
        if (got.status!=1 || got.value || calls>fuel+1) return 2;
    }
    p.fuel=32;
    /* All per-step failures must prevent the offending access. */
    const uint64_t invalid[]={
        INS(0,0,0,0,0,0),INS(7,0,1,0,0,0),INS(7,0,0,0,0,3),
        INS(8,0,0,1,0,0),INS(8,0,0,1,0,1),INS(3,0,1,1,0,0),
        INS(4,0,0,1,0,0),INS(5,0,1,0,0,64),INS(15,0,1,0,0,1),
        INS(15,0,0,0,0,-1),INS(13,0,0,0,0,65536),
        INS(14,0,0,0,0,0)|UINT64_C(0x01000000)
    };
    p.initial[1]=UINT64_MAX;
    uint32_t before=output[0];
    for (size_t i=0;i<sizeof invalid/sizeof *invalid;i++) {
        program[0]=invalid[i];
        got=ailig_word_machine_v1(&p);
        if (got.status!=2 || got.value || output[0]!=before || input[0]!=7) return 3;
    }
    program[0]=INS(14,0,0,0,0,0);
    /* Validate initial region contracts before invoking a pure callback. */
    struct ailig_word_region_v1 saved=r[1];
    const struct ailig_word_region_v1 bad[]={
        {NULL,1,4,1},{(void *)(uintptr_t)1,1,4,1},
        {(void *)(UINTPTR_MAX-3),2,4,1},{output,1,1,1},
        {output,1,4,2},{output,33554433,4,1},{input,2,4,1},
        {&p,1,8,1},{r,1,8,1}
    };
    for (size_t i=0;i<sizeof bad/sizeof *bad;i++) {
        r[1]=bad[i];calls=0;
        if (ailig_word_machine_v1(&p).status!=2 || calls) return 4;
    }
    r[1]=saved;
    p.step=NULL; if (ailig_word_machine_v1(&p).status!=2) return 5; p.step=step;
    p.region_count=9;if (ailig_word_machine_v1(&p).status!=2) return 6;
    p.region_count=3;
    if (ailig_word_machine_v1(NULL).status!=2 ||
        ailig_word_machine_v1((void *)(UINTPTR_MAX-7)).status!=2) return 7;
    /* Read-only overlapping input is permitted. Empty grants cannot be read. */
    r[1]=r[0]; if (ailig_word_machine_v1(&p).status) return 8;
    r[1]=(struct ailig_word_region_v1){NULL,0,4,0};program[0]=INS(7,0,0,0,0,1);
    if (ailig_word_machine_v1(&p).status!=2) return 9;
    long page=sysconf(_SC_PAGESIZE);
    if (page<=0) return 10;
    uint8_t *mem=mmap(NULL,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (mem==MAP_FAILED || mprotect(mem+page,(size_t)page,PROT_NONE)) return 11;
    uint32_t *last=(uint32_t *)(mem+page-4);*last=0xabcdef01;
    r[0]=(struct ailig_word_region_v1){last,1,4,0};
    program[0]=INS(7,0,0,0,0,0);program[1]=INS(14,0,0,0,0,0);
    got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=*last) return 12;
    program[0]=INS(7,0,1,0,0,0);p.initial[1]=1;
    if (ailig_word_machine_v1(&p).status!=2) return 13;
    if (munmap(mem,(size_t)page*2)) return 14;
    return 0;
}

/* Force every successful resize to move, with dirty fresh bytes.
   The runtime must preserve the prefix, zero newly exposed bytes,
   and release every owned slot on all normal exits. */
struct live_region { void *base;size_t size; };
static struct live_region live[8];
static unsigned allocations, releases, fail_at, peak, active, malicious;
static void *alias;
static void *resize_provider(void *base,size_t old,size_t size) {
    unsigned slot=0;
    if (base) {
        for (;slot<8;slot++) if (live[slot].base==base) break;
        if (slot==8 || live[slot].size!=old) abort();
    } else {
        if (old) abort();
        for (;slot<8;slot++) if (!live[slot].base) break;
        if (slot==8) abort();
    }
    if (size && malicious==1) return alias;
    if (!size) {
        if (!base) abort();
        if (malicious==2) return base;
        free(base);live[slot]=(struct live_region){0};--active;++releases;
        return NULL;
    }
    if (++allocations==fail_at) return NULL;
    void *next=malloc(size);
    if (!next) abort();
    memset(next,0xa5,size);
    if (base) {memcpy(next,base,old<size?old:size);free(base);}
    else {++active;if(active>peak)peak=active;}
    live[slot]=(struct live_region){next,size};
    return next;
}
static void reset_provider(unsigned fail) {
    if (active) abort();
    allocations=releases=peak=0;fail_at=fail;
}
static int dynamic_machine(void) {
    struct ailig_word_region_v1 r[]={{NULL,0,8,1},{NULL,0,4,1}};
    const struct ailig_word_region_v1 original[]={{NULL,0,8,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 p={
        .initial={0,4,2,1,77,3},.regions=r,.region_count=2,
        .fuel=32,.program_action=99,.step=step
    };
    const uint64_t plan[]={
        INS(16,0,1,0,0,0),INS(8,0,0,4,0,0),INS(16,0,2,0,0,1),
        INS(8,0,0,4,0,1),INS(16,0,3,0,0,0),INS(16,0,1,0,0,0),
        INS(7,6,5,0,0,0),INS(7,7,0,0,0,0),INS(17,8,0,0,0,0),
        INS(3,7,7,8,0,0),INS(3,7,7,6,0,0),INS(16,0,0,0,0,1),INS(14,0,7,0,0,0)
    };
    memcpy(program,plan,sizeof plan);
    reset_provider(0);
    struct ailig_native_result_v1 got=ailig_word_machine_v2(&p,3,resize_provider);
    if (got.status || got.value!=81 || active || allocations!=4 || releases!=2 ||
        peak!=2 || memcmp(r,original,sizeof r)) return 30;
    for (unsigned fail=1;fail<=4;fail++) {
        reset_provider(fail);
        got=ailig_word_machine_v2(&p,3,resize_provider);
        if (got.status!=3 || got.value || active || allocations!=fail ||
            memcmp(r,original,sizeof r)) return 31;
    }
    for (unsigned fuel=0;fuel<13;fuel++) {
        reset_provider(0);p.fuel=fuel;
        got=ailig_word_machine_v2(&p,3,resize_provider);
        if (got.status!=1 || got.value || active || memcmp(r,original,sizeof r)) return 32;
    }
    p.fuel=32;
    reset_provider(0);
    program[4]=INS(7,6,5,0,0,1); /* OOB read after two allocations */
    got=ailig_word_machine_v2(&p,3,resize_provider);
    if (got.status!=2 || active || releases!=2) return 33;
    memcpy(program,plan,sizeof plan);
    reset_provider(0);
    if (ailig_word_machine_v1(&p).status!=2 ||
        ailig_word_machine_v2(&p,4,resize_provider).status!=2 ||
        ailig_word_machine_v2(&p,3,NULL).status!=2 ||
        ailig_word_machine_v2(&p,2,resize_provider).status!=2 || allocations) return 34;
    uint64_t fixed=77;r[0]=(struct ailig_word_region_v1){&fixed,1,8,1};
    if (ailig_word_machine_v2(&p,3,resize_provider).status!=2 || allocations) return 35;
    r[0]=original[0];p.initial[1]=UINT64_MAX;
    if (ailig_word_machine_v2(&p,3,resize_provider).status!=2 || allocations) return 36;
    p.initial[1]=4;
    /* Zero release + same extent are no-ops; explicit free revokes bounds. */
    program[0]=INS(16,0,0,0,0,0);program[1]=INS(16,0,1,0,0,0);
    program[2]=INS(16,0,1,0,0,0);program[3]=INS(16,0,0,0,0,0);
    program[4]=INS(7,6,0,0,0,0);
    reset_provider(0);
    got=ailig_word_machine_v2(&p,3,resize_provider);
    if (got.status!=2 || active || allocations!=1 || releases!=1) return 37;
    /* Validate actual u32 write rejection and zero initialization. */
    program[0]=INS(16,0,2,0,0,1);program[1]=INS(7,7,0,0,0,1);
    program[2]=INS(14,0,7,0,0,0);
    reset_provider(0);
    got=ailig_word_machine_v2(&p,3,resize_provider);
    if (got.status || got.value || active || releases!=1) return 38;
    program[1]=INS(8,0,0,4,0,1);p.initial[4]=UINT64_MAX;
    reset_provider(0);
    got=ailig_word_machine_v2(&p,3,resize_provider);
    if (got.status!=2 || active || releases!=1) return 39;
    return 0;
}

/* Actual AILIG materialization: CSR arrays, fill ranges and implicit
   roots from the graph selector, independent of the C controller. */
static int materialization(void) {
    uint32_t masks[31],off[32],edges[961],roots[31];
    for (unsigned n=1;n<=31;n++) for (unsigned trial=0;trial<64;trial++) {
        unsigned expected=0;
        for (unsigned i=0;i<n;i++) masks[i]=((UINT32_C(2654435761)*(trial+1)+UINT32_C(2246822519)*(i+1))^(trial>>1))&((1u<<n)-1);
        memset(off,0xa5,sizeof off);memset(edges,0xa5,sizeof edges);memset(roots,0xa5,sizeof roots);
        const struct ailig_word_region_v1 r[]={{masks,n,4,0},{off,n+1,4,1},
                                                {edges,961,4,1},{roots,n,4,1}};
        const struct ailig_word_plan_v1 p={.initial={n},.regions=r,.region_count=4,
                       .fuel=8*n*n+16*n+16,.program_action=18,.step=ailig_graph_main};
        struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
        for (unsigned i=0;i<n;i++) {
            if (off[i]!=expected || roots[i]!=i) return 40;
            for (unsigned j=0;j<n;j++) if (masks[i]&(1u<<j)) {
                if (edges[expected++]!=j) return 41;
            }
        }
        if (got.status || got.value!=expected || off[n]!=expected) return 42;
        masks[n-1]|=1u<<n;
        got=ailig_word_machine_v1(&p);
        if (got.status || got.value!=UINT64_MAX) return 43;
    }
    uint32_t data[12]={0};
    const struct ailig_word_region_v1 fill={data,12,4,1};
    struct ailig_word_plan_v1 p={.initial={2,9,17,0},.regions=&fill,.region_count=1,
                                  .fuel=80,.program_action=21,.step=ailig_graph_main};
    if (ailig_word_machine_v1(&p).status) return 44;
    for (unsigned i=0;i<12;i++) if (data[i]!=(i>=2 && i<9 ? 17u : 0u)) return 45;
    p.initial[3]=1;
    if (ailig_word_machine_v1(&p).status) return 46;
    for (unsigned i=0;i<12;i++) if (data[i]!=(i>=2 && i<9 ? i : 0u)) return 47;
    /* All roots implicit; no third region allocation or root materialization. */
    uint32_t offsets[]={0,1,1,1},adj[]={1};
    const struct ailig_word_region_v1 graph[]={{offsets,4,4,0},{adj,1,4,0},
                                    {NULL,0,4,0},{NULL,0,8,1},{NULL,0,8,1}};
    p=(struct ailig_word_plan_v1){.initial={3,1,3},.regions=graph,.region_count=5,
                                  .fuel=1024,.program_action=22,.step=ailig_graph_main};
    reset_provider(0);
    struct ailig_native_result_v1 got=ailig_word_machine_v2(&p,24,resize_provider);
    if (got.status || got.value || active || peak!=2) return 48;
    adj[0]=0;reset_provider(0);
    got=ailig_word_machine_v2(&p,24,resize_provider);
    if (got.status || got.value!=3 || active) return 49;
    adj[0]=3;reset_provider(0);
    got=ailig_word_machine_v2(&p,24,resize_provider);
    if (got.status || got.value!=UINT64_MAX || allocations) return 50;
    return 0;
}

static int empty_owner(const struct ailig_region_v1 *o) {
    return !o->base && !o->bytes && !o->generation && !o->borrowed;
}
static int transfer(void) {
    struct ailig_region_v1 out={0};
    uint8_t bytes[]={0,0x78,0x56,0x34,0x12};
    struct ailig_word_region_v1 r[]={{bytes,5,1,0},{NULL,0,4,1},{NULL,0,8,1}};
    struct ailig_word_plan_v1 p={.initial={0,1},.regions=r,.region_count=3,
                                   .fuel=16,.program_action=99,.step=step};
    const uint64_t plan[]={INS(16,0,1,0,0,1),INS(16,0,1,0,0,2),
        INS(19,2,1,0,0,0),INS(8,0,0,2,0,1),INS(18,0,2,0,0,1)};
    memcpy(program,plan,sizeof plan);
    reset_provider(0);
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,6,resize_provider,&out,1);
    if (got.status || got.value!=0x12345678 || !out.base || out.bytes!=4 ||
        out.generation!=1 || out.borrowed || active!=1 || releases!=1 ||
        *(uint32_t *)out.base!=0x12345678) return 60;
    /* A returned owner is a normal v1 owner, with exclusive loans. */
    struct ailig_native_result_v1 loan=ailig_region_borrow_v1(&out,0,4,1);
    if (loan.status || loan.value!=(uintptr_t)out.base ||
        ailig_region_resize_v1(&out,0,0,resize_provider)!=2 ||
        ailig_region_end_loan_v1(&out,1) ||
        ailig_region_resize_v1(&out,0,0,resize_provider) || active) return 61;
    out=(struct ailig_region_v1){0};
    for (unsigned f=0;f<5;f++) {
        reset_provider(0);p.fuel=f;
        got=ailig_word_machine_v3(&p,6,resize_provider,&out,1);
        if (got.status!=1 || active || !empty_owner(&out)) return 62;
    }
    p.fuel=16;
    for(unsigned k=1;k<=2;k++) {
        reset_provider(k);got=ailig_word_machine_v3(&p,6,resize_provider,&out,1);
        if (got.status!=3 || active || !empty_owner(&out)) return 63;
    }
    reset_provider(0);program[4]=INS(14,0,2,0,0,0);
    got=ailig_word_machine_v3(&p,6,resize_provider,&out,1);
    if (got.status || active || !empty_owner(&out)) return 64;
    program[4]=INS(18,0,2,0,0,2);
    got=ailig_word_machine_v3(&p,6,resize_provider,&out,1);
    if (got.status!=2 || active || !empty_owner(&out)) return 65;
    memcpy(program,plan,sizeof plan);reset_provider(0);
    out.generation=9;
    if (ailig_word_machine_v3(&p,6,resize_provider,&out,1).status!=2 ||
        out.generation!=9 || allocations) return 66;
    out=(struct ailig_region_v1){0};
    if (ailig_word_machine_v3(&p,6,resize_provider,NULL,1).status!=2 ||
        ailig_word_machine_v3(&p,6,resize_provider,&out,0).status!=2 ||
        ailig_word_machine_v3(&p,6,resize_provider,(void *)&p,1).status!=2 ||
        ailig_word_machine_v3(&p,6,resize_provider,(void *)r,1).status!=2 ||
        ailig_word_machine_v2(&p,6,resize_provider).status!=2 || allocations) return 67;
    r[0]=(struct ailig_word_region_v1){&out,32,1,0};
    if (ailig_word_machine_v3(&p,6,resize_provider,&out,1).status!=2 ||
        !empty_owner(&out) || allocations) return 68;
    long page=sysconf(_SC_PAGESIZE);
    if (page<=0) return 69;
    uint8_t *mem=mmap(NULL,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (mem==MAP_FAILED || mprotect(mem+page,(size_t)page,PROT_NONE)) return 69;
    memcpy(mem+page-5,bytes,5);
    r[0]=(struct ailig_word_region_v1){mem+page-5,5,1,0};
    got=ailig_word_machine_v3(&p,6,resize_provider,&out,1);
    if (got.status || got.value!=0x12345678 || !out.base ||
        ailig_region_resize_v1(&out,0,0,resize_provider) || active) return 70;
    out=(struct ailig_region_v1){0};p.initial[1]=2;
    got=ailig_word_machine_v3(&p,6,resize_provider,&out,1);
    if (got.status!=2 || active || !empty_owner(&out)) return 71;
    if (munmap(mem,(size_t)page*2)) return 72;
    return 0;
}

/* Padded prefix reads never overread even at an inaccessible next page. */
static int prefix_machine(void) {
    long page=sysconf(_SC_PAGESIZE);
    if(page<=0) return 76;
    uint8_t *mem=mmap(NULL,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(mem==MAP_FAILED || mprotect(mem+page,(size_t)page,PROT_NONE)) return 76;
    uint8_t *last=mem+page-8;
    for(unsigned i=0;i<8;i++) last[i]=(uint8_t)(i+1);
    struct ailig_word_region_v1 r[]={{last,8,1,0},{NULL,0,4,1}};
    struct ailig_word_plan_v1 p={.regions=r,.region_count=2,.fuel=2,
                                  .program_action=99,.step=step};
    struct ailig_region_v1 out={0};
    program[0]=INS(20,2,0,1,0,0);program[1]=INS(14,0,2,0,0,0);
    for(unsigned start=0;start<8;start++) for(unsigned width=1;width<=8;width++) {
        p.initial[0]=start;p.initial[1]=width;
        uint64_t expect=0;
        for(unsigned i=0;i<width && start+i<8;i++)
            expect|=(uint64_t)last[start+i]<<(8*i);
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,2,resize_provider,&out,1);
        if(got.status || got.value!=expect || !empty_owner(&out)) return 77;
    }
    p.initial[0]=8;
    if(ailig_word_machine_v3(&p,2,resize_provider,&out,1).status!=2) return 78;
    p.initial[0]=0;p.initial[1]=0;
    if(ailig_word_machine_v3(&p,2,resize_provider,&out,1).status!=2) return 79;
    p.initial[1]=9;
    if(ailig_word_machine_v3(&p,2,resize_provider,&out,1).status!=2) return 80;
    if(munmap(mem,(size_t)page*2)) return 81;
    /* The full 64 MiB CIR input contract must not regress to the
       32 MiB element ceiling for word grants. Only touch the final byte. */
    size_t large=64u<<20;
    mem=mmap(NULL,large+(size_t)page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if(mem==MAP_FAILED || mprotect(mem+large,(size_t)page,PROT_NONE)) return 82;
    mem[large-1]=0xab;r[0]=(struct ailig_word_region_v1){mem,large,1,0};
    p.initial[0]=large-1;p.initial[1]=8;
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,2,resize_provider,&out,1);
    if(got.status || got.value!=0xab || !empty_owner(&out)) return 83;
    if(munmap(mem,large+(size_t)page)) return 84;
    return 0;
}

static uint64_t pair_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==99) return step(action,a,b,c);
    if (action==101) return 256;
    return a==b ? (a ? 2 : 1) : 3;
}
static int pair_machine(void) {
    long page=sysconf(_SC_PAGESIZE);
    if (page<=0) return 85;
    uint8_t *mem=mmap(NULL,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (mem==MAP_FAILED || mprotect(mem+page,(size_t)page,PROT_NONE)) return 85;
    uint8_t *last=mem+page-4;
    memcpy(last,"abc",4);
    const uint8_t other[]="abc";
    struct ailig_word_region_v1 r[]={{last,4,1,0},{other,4,1,0},{NULL,0,4,1}};
    struct ailig_word_plan_v1 p={.regions=r,.region_count=3,.fuel=6,.program_action=99,.step=pair_step};
    struct ailig_region_v1 out={0};
    program[0]=INS(21,2,0,1,0,100|(1<<20));program[1]=INS(14,0,2,0,0,0);
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,4,resize_provider,&out,2);
    if (got.status || got.value!=(3*256+1) || !empty_owner(&out)) return 86;
    p.fuel=5;
    if (ailig_word_machine_v3(&p,4,resize_provider,&out,2).status!=1) return 87;
    p.fuel=6;r[0].count=3;
    if (ailig_word_machine_v3(&p,4,resize_provider,&out,2).status!=2) return 88;
    r[0].count=4;p.initial[1]=1;
    got=ailig_word_machine_v3(&p,4,resize_provider,&out,2);
    if (got.status || got.value!=3) return 89;
    p.initial[1]=0;program[0]=INS(21,2,0,1,0,101|(1<<20));
    if (ailig_word_machine_v3(&p,4,resize_provider,&out,2).status!=2) return 90;
    program[0]=INS(21,2,0,1,0,100|(1<<20));
    if (ailig_word_machine_v1(&p).status!=2 || munmap(mem,(size_t)page*2)) return 91;
    return 0;
}

static void put_word(uint8_t *p,uint32_t word) {
    for (unsigned i=0;i<4;i++) p[i]=(uint8_t)(word>>(8*i));
}
/* Separate oracle for every field and every row boundary, using unaligned
   input. Each corruption must return no published allocation. */
static int token_materialization(void) {
    uint8_t storage[1+128*16],*raw=storage+1;
    uint32_t expected[128*4];
    for(unsigned trial=0;trial<512;trial++) {
        unsigned n=1+trial%128, line=1, offset=0, start=0, lines=1;
        memset(expected,0,sizeof expected);
        for(unsigned i=0;i<n;i++) {
            if(i && (i+trial)%7==0) {expected[4*start+3]=4*i;start=i;line+=2;lines++;}
            unsigned ev=1+(trial+i)%6;if(ev>=5)ev++;
            unsigned len=1+(i+trial)%3;
            put_word(raw+16*i,line);put_word(raw+16*i+4,ev);
            put_word(raw+16*i+8,offset);put_word(raw+16*i+12,len);
            expected[4*i]=ev;expected[4*i+1]=len;expected[4*i+2]=offset;
            offset+=len+1;
        }
        expected[4*start+3]=4*n;
        struct ailig_word_region_v1 r[]={{raw,n*16,1,0},{NULL,0,4,1}};
        struct ailig_word_plan_v1 p={.initial={0,n,1024},.regions=r,.region_count=2,
                             .fuel=64+48*n,.program_action=23,.step=ailig_graph_main};
        struct ailig_region_v1 out={0};
        reset_provider(0);
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,2,resize_provider,&out,1);
        if(got.status || got.value!=lines || !out.base || out.bytes!=16*n ||
           memcmp(out.base,expected,16*n) || active!=1 ||
           ailig_region_resize_v1(&out,0,0,resize_provider) || active) return 73;
        out=(struct ailig_region_v1){0};
        /* Each field is independently falsified, including last record. */
        unsigned field=trial%4;
        uint32_t bad=field==0 ? 0 : field==1 ? 5 : field==2 ? UINT32_MAX : 0;
        put_word(raw+16*(n-1)+4*field,bad);
        got=ailig_word_machine_v3(&p,2,resize_provider,&out,1);
        if(got.status || got.value || active || !empty_owner(&out)) return 74;
        r[0].count--;
        got=ailig_word_machine_v3(&p,2,resize_provider,&out,1);
        if(got.status || got.value || active || !empty_owner(&out)) return 75;
    }
    return 0;
}

/* Exact dense slot and bucket encoding oracle independent of the
   native scope facade. Check all lengths and a forged bucket ID. */
static int symbol_plans(void) {
    unsigned char key[96];
    for (unsigned i=0;i<96;i++) key[i]=(uint8_t)(i*113u);
    for (unsigned n=1;n<=96;n++) {
        uint64_t slot[14]={0};uint32_t bucket[16]={0};
        uint64_t hash=UINT64_C(14695981039346656037);
        for (unsigned i=0;i<n;i++) hash=(hash^key[i])*UINT64_C(1099511628211);
        unsigned pos=(unsigned)(hash&15);
        struct ailig_word_region_v1 r[]={{slot,14,8,1},{bucket+pos,1,4,1},
                                       {key,n,1,0},{NULL,0,4,1}};
        struct ailig_word_plan_v1 p={.initial={0x123456789abcdef0,1,n},.regions=r,
            .region_count=4,.fuel=128,.program_action=35,.step=ailig_graph_main};
        struct ailig_region_v1 out={0};
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,8,resize_provider,&out,3);
        const unsigned char *bytes=(const unsigned char *)slot;
        if (got.status || got.value!=1 || slot[0]!=p.initial[0] ||
            bytes[8]!=n || memcmp(bytes+9,key,n) || bucket[pos]!=1) return 95;
        r[0]=(struct ailig_word_region_v1){slot,sizeof(slot),1,0};
        r[1]=(struct ailig_word_region_v1){bucket,16,4,0};
        p.initial[0]=1;p.initial[1]=n;p.fuel=8192;p.program_action=33;
        got=ailig_word_machine_v3(&p,8,resize_provider,&out,3);
        if (got.status || got.value!=(UINT64_C(1)<<32 | (pos+1))) return 96;
        bucket[pos]=2;
        got=ailig_word_machine_v3(&p,8,resize_provider,&out,3);
        if (got.status || got.value) return 97;
    }
    return 0;
}

/* Independent row/prologue oracle. The plan consumes a previously
   verified token index, not raw token-stream records. */
static unsigned indexed_token(uint32_t *index,unsigned i,char *src,unsigned *offset,
                              unsigned event,const char *word) {
    unsigned n=(unsigned)strlen(word);
    index[4*i]=event;index[4*i+1]=n;index[4*i+2]=*offset;index[4*i+3]=0;
    memcpy(src+*offset,word,n);*offset+=n;
    return i+1;
}
static int row_materialization(void) {
    for (unsigned trial=0;trial<512;trial++) {
        uint32_t index[4*128]={0},rows[4*64]={0},expected[4*64]={0};
        char src[1024];unsigned offset=0,i=0,open=0,fn=0,block=0;
        i=indexed_token(index,i,src,&offset,7,"ailig 0.3");index[3]=4;
        i=indexed_token(index,i,src,&offset,1,"module");
        i=indexed_token(index,i,src,&offset,1,"probe");index[7]=12;
        i=indexed_token(index,i,src,&offset,1,"profile");
        i=indexed_token(index,i,src,&offset,1,"pure");index[15]=20;
        unsigned count=trial%33;
        for (unsigned row=0;row<count;row++) {
            const char *words[]={"end","block","other","end","block","endx"};
            unsigned kind=(trial*17+row*13+row*row)%6;
            unsigned event=kind==4 ? 2 : 1,extra=kind==3;
            unsigned start=i;
            i=indexed_token(index,i,src,&offset,event,words[kind]);
            if (extra) i=indexed_token(index,i,src,&offset,1,"x");
            index[4*start+3]=4*i;
            expected[4*row]=start;expected[4*row+2]=i-start;
            if (!open) {open=1;fn=block=row;}
            else if (kind==0) {expected[4*fn+3]=expected[4*block+3]=row;open=0;}
            else if (kind==1) {if (block!=fn) expected[4*block+3]=row;block=row;}
        }
        struct ailig_word_region_v1 r[]={{index,4*i,4,0},{src,offset,1,0},
                                      {rows,4*count,4,1},{NULL,0,4,1}};
        struct ailig_word_plan_v1 p={.initial={i,count+3},.regions=r,.region_count=4,
            .fuel=256+96*(count+3),.program_action=39,.step=ailig_graph_main};
        struct ailig_region_v1 out={0};
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,8,resize_provider,&out,3);
        if (got.status || got.value!=open+1 || memcmp(rows,expected,16*count)) return 92;
        /* The integrated plan must preserve every byte of the previous
           three-stage index/row/metadata contract, using only its owners. */
        uint8_t raw[1+128*16];uint32_t line=1,end=0,bodybytes=0;
        for(unsigned k=0;k<i;k++){
            if(k==end){if(k)line++;end=index[4*k+3]/4;}
            put_word(raw+1+16*k,line);put_word(raw+5+16*k,index[4*k]);
            put_word(raw+9+16*k,index[4*k+2]);put_word(raw+13+16*k,index[4*k+1]);
            if(k>=5)bodybytes+=index[4*k+1];
        }
        uint64_t meta[3*64]={0},summary=0;
        const struct ailig_word_region_v1 meta_grants[]={{index,4*i,4,0},{src,offset,1,0},
            {rows,4*count,4,0},{meta,3*count,8,1},{NULL,0,4,1}};
        struct ailig_word_plan_v1 meta_plan={.initial={count},.regions=meta_grants,.region_count=5,
            .fuel=8192,.program_action=40,.step=ailig_graph_main};
        got=ailig_word_machine_v3(&meta_plan,16,resize_provider,&out,4);
        if(got.status || got.value!=1)return 285;
        const struct ailig_word_region_v1 owned_grants[]={{raw+1,16*i,1,0},{src,offset,1,0},
            {NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1},{&summary,1,8,1}};
        struct ailig_word_plan_v1 owned_plan={.initial={i,offset},.regions=owned_grants,.region_count=6,
            .fuel=512+240*i+8*offset,.program_action=218,.step=ailig_graph_main};
        struct ailig_region_v1 owners[6]={0};
        reset_provider(0);got=ailig_word_machine_v6(&owned_plan,28,resize_provider,owners);
        if(got.status || got.value!=1 || summary!=((uint64_t)(open+1)<<32|bodybytes) ||
            owners[2].bytes!=16*i || owners[3].bytes!=16*count || owners[4].bytes!=24*count ||
            memcmp(owners[2].base,index,16*i) ||
            (count && (memcmp(owners[3].base,rows,16*count)||memcmp(owners[4].base,meta,24*count)))) {
            fprintf(stderr,"owned token projection trial %u status %llu value %llu summary %llx expected %llx\n",
                trial,(unsigned long long)got.status,(unsigned long long)got.value,(unsigned long long)summary,
                (unsigned long long)((uint64_t)(open+1)<<32|bodybytes));return 286;
        }
        const struct ailig_word_region_v1 release_grants[]={{NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1}};
        const struct ailig_word_plan_v1 release_plan={.regions=release_grants,.region_count=4,.fuel=16,
            .program_action=219,.step=ailig_graph_main};
        struct ailig_region_v1 release[4]={owners[2],owners[3],owners[4],{0}};
        got=ailig_word_machine_v6(&release_plan,15,resize_provider,release);
        if(got.status || got.value!=1 || active)return 287;
        if(count && trial<16)for(unsigned failure=1;failure<=3;failure++){
            memset(owners,0,sizeof owners);reset_provider(failure);
            got=ailig_word_machine_v6(&owned_plan,28,resize_provider,owners);
            if(got.status!=3 || active!=failure-1)return 288;
            release[0]=owners[2];release[1]=owners[3];release[2]=owners[4];release[3]=(struct ailig_region_v1){0};
            got=ailig_word_machine_v6(&release_plan,15,resize_provider,release);
            if(got.status || got.value!=1 || active)return 289;
        }
        /* Mutate each exact header token byte; header errors must not
           write body metadata. Module name is deliberately unconstrained. */
        unsigned header[]={0,1,3,4},h=header[trial%4];
        unsigned byte=index[4*h+2]+trial%index[4*h+1];
        src[byte]^=1;memset(rows,0,sizeof rows);
        got=ailig_word_machine_v3(&p,8,resize_provider,&out,3);
        if (got.status || got.value) return 93;
        for (unsigned j=0;j<4*count;j++) if (rows[j]) return 94;
    }
    return 0;
}

static uint64_t textword(const char *s,size_t n) {
    uint64_t word=0;
    if (n>8) return 0;
    for (size_t i=0;i<n;i++) word|=(uint64_t)(unsigned char)s[i]<<(8*i);
    return word;
}
static int semantic_metadata(void) {
    /* Exact first token words, flags and offset/count/next. Include
       embedded NUL and a keyword-shaped token with the wrong event. */
    uint32_t index[32*4]={0},rows[8*4]={0};
    uint64_t meta[8*3]={0},expected[8*3]={0};
    char source[256];unsigned used=0,offset=0;
    const char *first[]={"export","block","let","return","verylongword","export","entry","end"};
    for (unsigned i=0;i<8;i++) {
        unsigned start=used,event=i==5 ? 2 : 1;
        used=indexed_token(index,used,source,&offset,event,first[i]);
        used=indexed_token(index,used,source,&offset,1,i==1 ? "entry" : "name");
        rows[4*i]=start;rows[4*i+2]=2;rows[4*i+3]=i+1;
        unsigned flags=i==5 || i==6 ? 0 : 1;
        if (i==0) flags|=2;
        if (i==1) flags|=4;
        expected[3*i]=(UINT64_C(2)<<32)|start;
        expected[3*i+1]=((uint64_t)flags<<32)|(i+1);
        expected[3*i+2]=flags&1 ? textword(first[i],strlen(first[i])) : 0;
        if (i==6) source[index[start*4+2]+1]=0;
    }
    struct ailig_word_region_v1 r[]={{index,used*4,4,0},{source,offset,1,0},
        {rows,32,4,0},{meta,24,8,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 p={.initial={8},.regions=r,.region_count=5,
        .fuel=4096,.program_action=40,.step=ailig_graph_main};
    struct ailig_region_v1 out={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,16,resize_provider,&out,4);
    if (got.status || got.value!=1 || memcmp(meta,expected,sizeof meta)) return 101;
    return 0;
}

static int semantic_events(void) {
    for (unsigned trial=0;trial<256;trial++) {
        uint64_t meta[3*20]={0};uint32_t output[4*160]={0},expected[160]={0};
        unsigned rows=2+trial%13,returns=(trial/13)&1,start=2,stop=start+rows,token=5,n=0;
        for (unsigned i=0;i<rows;i++) {
            unsigned count=i==0 ? 4 : i==rows-1 ? (returns ? 2 : 4) : 6;
            const char *word=i==0 ? "block" : i==rows-1 ? (returns ? "return" : "jump") : "let";
            meta[3*(start+i)]=(uint64_t)count<<32|token;
            meta[3*(start+i)+1]=UINT64_C(1)<<32;
            meta[3*(start+i)+2]=textword(word,strlen(word));
            if (returns || i+1<rows) {
                for (unsigned j=0;j<count;j++) expected[n++]=token+j;
                expected[n++]=UINT32_MAX;
            }
            token+=count;
        }
        if (returns) expected[n++]=UINT32_MAX-2;
        expected[1]=UINT32_MAX-1;
        struct ailig_word_region_v1 r[]={{meta,60,8,0},{NULL,0,4,1}};
        struct ailig_word_plan_v1 p={.initial={start,stop,stop+1},.regions=r,.region_count=2,
            .fuel=4096,.program_action=41,.step=ailig_graph_main};
        struct ailig_region_v1 out={0};
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,2,resize_provider,&out,1);
        if (got.status || got.value!=((uint64_t)(returns+1)<<32|n)) return 102;
        struct ailig_word_region_v1 fill[]={{meta,60,8,0},{output,4*n,4,1},{NULL,0,4,1}};
        struct ailig_word_plan_v1 f={.initial={start,returns ? stop : stop-1,n,returns},
            .regions=fill,.region_count=3,.fuel=4096,.program_action=42,.step=ailig_graph_main};
        got=ailig_word_machine_v3(&f,4,resize_provider,&out,2);
        if (got.status || got.value!=n) return 103;
        for (unsigned i=0;i<n;i++) if (output[4*i]!=expected[i]) return 104;
        const struct ailig_word_region_v1 retained[]={{meta,60,8,0},{NULL,0,1,1}};
        struct ailig_word_plan_v1 combined=p;combined.regions=retained;combined.program_action=220;
        struct ailig_region_v1 events={0};reset_provider(0);
        got=ailig_word_machine_v5(&combined,2,resize_provider,&events,1);
        if(got.status || got.value!=((uint64_t)(returns+1)<<32|n) || events.bytes!=16*n)return 290;
        for(unsigned i=0;i<n;i++)if(((uint32_t*)events.base)[4*i]!=expected[i])return 291;
        void *base=events.base;unsigned before=allocations;
        got=ailig_word_machine_v5(&combined,2,resize_provider,&events,1);
        if(got.status || got.value!=((uint64_t)(returns+1)<<32|n) || events.base!=base || allocations!=before)return 292;
        if(ailig_region_resize_v1(&events,0,0,resize_provider)||active)return 293;
        /* NUL/event validity, premature terminator, malformed width. */
        meta[3*(start+trial%rows)+1]=0;
        got=ailig_word_machine_v3(&p,2,resize_provider,&out,1);
        if (got.status || got.value) return 105;
    }
    return 0;
}

/* Independent two-pass scheduling oracle, including the exact failure
   marker after the requests the old controller would already execute. */
static unsigned schedule_oracle(const uint64_t *meta,unsigned base,unsigned count,
                                unsigned function,uint32_t *out) {
    unsigned state=2,row=0,used=0,budget=count;
    while (state!=5) {
        if (!budget-- || row>=count || state<2 || state>4) break;
        unsigned absolute=base+row,next=(uint32_t)meta[3*absolute+1];
        unsigned flags=(unsigned)(meta[3*absolute+1]>>32),last=next;
        if (function && (next<=absolute+1 || next>base+count)) break;
        out[used++]=absolute*8+state;
        if (function) last=next-base-1;
        if (last<=row || last>=count) break;
        if (state!=4 && (flags&(function ? 4 : 2))) state=3;
        row=last+1;
        if (row==count) {
            if (state==2) break;
            if (state==3) {state=4;row=0;}
            else if (state==4) state=5;
        }
    }
    if (state!=5) out[used++]=UINT32_MAX;
    return used;
}
static int semantic_schedules(void) {
    for (unsigned trial=0;trial<512;trial++) {
        uint64_t meta[3*128]={0};uint32_t expected[129]={0};
        unsigned function=trial&1,base=function?1:0,count=0;
        unsigned parts=1+trial%16;
        for (unsigned i=0;i<parts;i++) {
            unsigned span=2+(i+trial)%4,row=base+count;
            unsigned flagged=(i==trial%parts && trial%7!=0);
            unsigned next=row+span-(function ? 0 : 1);
            meta[3*row+1]=(uint64_t)(flagged?(function?4:2):0)<<32|next;
            count+=span;
        }
        if (trial%5==0) meta[3*base+1]=(uint64_t)0xffffffff;
        unsigned n=schedule_oracle(meta,base,count,function,expected);
        struct ailig_word_region_v1 r[]={{meta,3*128,8,0},{NULL,0,4,1}};
        struct ailig_word_plan_v1 p={.initial={base,count,function},.regions=r,.region_count=2,
            .fuel=64+64*count,.program_action=44,.step=ailig_graph_main};
        struct ailig_region_v1 out={0};reset_provider(0);
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,2,resize_provider,&out,1);
        if (got.status || got.value!=n || out.bytes!=4*(count+1) ||
            memcmp(out.base,expected,n*4) ||
            ailig_region_resize_v1(&out,0,0,resize_provider) || active) return 106;
    }
    return 0;
}

/* Independent byte-for-byte oracle for both synthetic block and
   ordinary function signatures. Every legal parameter name length. */
static int signature_plans(void) {
    for (unsigned block=0;block<2;block++) for (unsigned len=1;len<=96;len++) {
        char name[97];memset(name,'a',len);name[len]=0;
        const char *tokens[]={block?"block":"fn","f","(",name,":","u64",",","z",":","bool",")","->","bool"};
        const unsigned events[]={1,1,3,1,3,1,3,1,3,1,3,4,1};
        unsigned count=block?11:13,used=0;
        uint8_t storage[1+13*16],*raw=storage+1,source[256];
        for (unsigned i=0;i<count;i++) {
            unsigned n=(unsigned)strlen(tokens[i]);
            put_word(raw+16*i,1);put_word(raw+16*i+4,events[i]);
            put_word(raw+16*i+8,used);put_word(raw+16*i+12,n);
            memcpy(source+used,tokens[i],n);used+=n;
        }
        struct ailig_word_region_v1 sig[]={{raw,count*16,1,0},{source,used,1,0},{NULL,0,8,1}};
        struct ailig_word_plan_v1 p={.initial={[0]=count,[1]=block,[2]=2,[13]=16},
            .regions=sig,.region_count=3,.fuel=8192,.program_action=51,.step=ailig_graph_main};
        struct ailig_region_v1 desc={0},params={0};reset_provider(0);
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,4,resize_provider,&desc,2);
        const uint64_t expect_desc[]={3,2,64*16+4,3,3,7};
        if (got.status || got.value!=1 || desc.bytes!=sizeof expect_desc ||
            memcmp(desc.base,expect_desc,sizeof expect_desc) || active!=1) return 107;
        struct ailig_word_region_v1 fill[]={{desc.base,desc.bytes/8,8,0},
            {raw,count*16,1,0},{source,used,1,0},{NULL,0,8,1}};
        struct ailig_word_plan_v1 f={.initial={2},.regions=fill,.region_count=4,
            .fuel=1024,.program_action=52,.step=ailig_graph_main};
        got=ailig_word_machine_v3(&f,8,resize_provider,&params,3);
        uint8_t expected[224]={0};
        put_word(expected,64*16+4);put_word(expected+8,len);memcpy(expected+12,name,len);
        put_word(expected+112,3);put_word(expected+120,1);expected[124]='z';
        if (got.status || got.value!=2 || params.bytes!=sizeof expected ||
            memcmp(params.base,expected,sizeof expected) || active!=2 ||
            ailig_region_resize_v1(&params,0,0,resize_provider) ||
            ailig_region_resize_v1(&desc,0,0,resize_provider) || active) return 108;
        const struct ailig_word_region_v1 combined_grants[]={{raw,count*16,1,0},{source,used,1,0},
            {NULL,0,1,1},{NULL,0,1,1}};
        struct ailig_word_plan_v1 combined=p;combined.regions=combined_grants;combined.region_count=4;combined.program_action=221;
        params=(struct ailig_region_v1){0};reset_provider(0);
        got=ailig_word_machine_v5(&combined,12,resize_provider,&params,3);
        if(got.status || got.value!=4 || params.bytes!=sizeof expected || memcmp(params.base,expected,sizeof expected) ||
            active!=1 || ailig_region_resize_v1(&params,0,0,resize_provider) || active)return 294;
        combined.initial[2]=1;params=(struct ailig_region_v1){0};reset_provider(0);
        got=ailig_word_machine_v5(&combined,12,resize_provider,&params,3);
        if(got.status || got.value || params.base || active)return 295;
        if(len==1){
            combined.initial[2]=2;
            for(unsigned failure=1;failure<=2;failure++){
                params=(struct ailig_region_v1){0};reset_provider(failure);
                got=ailig_word_machine_v5(&combined,12,resize_provider,&params,3);
                if(got.status!=3 || params.base || active)return 296;
            }
        }
        desc=(struct ailig_region_v1){0};p.initial[2]=1;reset_provider(0);
        got=ailig_word_machine_v3(&p,4,resize_provider,&desc,2);
        if (got.status || got.value || !empty_owner(&desc) || active) return 109;
    }
    const char *literal[]={"\"abc\"","\"abcd\"","\"_w\"","\"AB\"","\"a\"","\"ab\""};
    const uint64_t tags[]={48,48,18,18,65,65};
    for (unsigned i=0;i<6;i++) {
        size_t n=strlen(literal[i]);
        struct ailig_word_region_v1 grants[]={{literal[i],n,1,0},{NULL,0,8,1}};
        struct ailig_word_plan_v1 p={.initial={tags[i],n},.regions=grants,
            .region_count=2,.fuel=128,.program_action=53,.step=ailig_graph_main};
        struct ailig_region_v1 unused={0};reset_provider(0);
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,2,resize_provider,&unused,1);
        if (got.status || got.value!=(i%2==0) || active || !empty_owner(&unused)) return 110;
    }
    return 0;
}

static int provider_trap(unsigned mode) {
    struct rlimit core={0,0};
    if (setrlimit(RLIMIT_CORE,&core)) return 97;
    uint64_t fixed=7;
    const struct ailig_word_region_v1 r[]={{NULL,0,8,1},{&fixed,1,8,0}};
    const struct ailig_word_plan_v1 p={.initial={1},.regions=r,.region_count=2,
                                  .fuel=8,.program_action=99,.step=step};
    program[0]=INS(16,0,0,0,0,0);program[1]=INS(14,0,0,0,0,0);
    malicious=mode;alias=&fixed;
    if (mode==4 || mode==5) {
        struct ailig_region_v1 owners[2]={{0}};
        const struct ailig_word_region_v1 bytes[]={{NULL,0,1,1},{NULL,0,1,1}};
        struct ailig_word_plan_v1 multi=p;
        multi.regions=bytes;multi.initial[0]=8;
        malicious=0;
        if (mode==5 && ailig_region_resize_v1(&owners[1],8,1,resize_provider)) return 97;
        malicious=1;alias=mode==4?(void *)&owners[1]:owners[1].base;
        (void)ailig_word_machine_v6(&multi,3,resize_provider,owners);
    } else if (mode>=3) {
        struct ailig_region_v1 out={0};
        malicious=1;alias=&out;
        (void)ailig_word_machine_v3(&p,1,resize_provider,&out,0);
    } else (void)ailig_word_machine_v2(&p,1,resize_provider);
    return 98; /* must trap rather than return with ambiguous ownership */
}

/* Independent recursive oracle exclusively for small test graphs. */
static int visit(uint32_t u,const uint32_t *off,const uint32_t *edges,
                 unsigned char *color,unsigned *seen) {
    if (color[u]==1) return 3;
    if (color[u]==2) return 0;
    color[u]=1; ++*seen;
    for (unsigned i=off[u];i<off[u+1];i++)
        if (visit(edges[i],off,edges,color,seen)) return 3;
    color[u]=2;return 0;
}
static uint32_t random_state=0x412886f1;
static uint32_t next(void) {
    random_state^=random_state<<13;random_state^=random_state>>17;random_state^=random_state<<5;
    return random_state;
}
static int graphs(void) {
    uint32_t off[97],edges[96*4],roots[96];
    for (unsigned trial=0;trial<1500;trial++) {
        unsigned n=1+next()%96,m=0,count=next()%(n+1);
        unsigned char color[96]={0};unsigned seen=0;
        for (unsigned i=0;i<n;i++) {
            off[i]=m;
            unsigned degree=next()%5;
            for (unsigned j=0;j<degree;j++) {
                /* Half DAGs, half arbitrary; vary disconnected/duplicate roots. */
                if (!(trial&1)) {
                    if (i+1<n) edges[m++]=i+1+next()%(n-i-1);
                } else edges[m++]=next()%n;
            }
        }
        off[n]=m;
        for (unsigned i=0;i<count;i++) roots[i]=next()%n;
        int expected=0;
        for (unsigned i=0;i<count;i++) if (visit(roots[i],off,edges,color,&seen)) {expected=3;break;}
        if (!expected && seen!=n) expected=4;
        int actual=graph_walk(n,off,m,edges,count,roots);
        if (actual!=expected) {fprintf(stderr,"graph %u expected %d got %d\n",trial,expected,actual);return 20;}
        if (m) {uint32_t keep=edges[m-1];edges[m-1]=n;
            if (graph_walk(n,off,m,edges,count,roots)!=-1) return 21;
            edges[m-1]=keep;
        }
        if (count) {uint32_t keep=roots[count-1];roots[count-1]=n;
            if (graph_walk(n,off,m,edges,count,roots)!=-1) return 22;
            roots[count-1]=keep;
        }
        off[n]=m+1;if (graph_walk(n,off,m,edges,count,roots)!=-1) return 23;
    }
    /* Long chain crosses packed color boundaries; exact end, cycle, sparse root. */
    enum { N=4096 };
    uint32_t *o=calloc(N+1,4),*e=calloc(N,4);
    if (!o || !e) return 24;
    for (unsigned i=0;i<N;i++){o[i]=i;e[i]=(i+1)%N;}
    o[N]=N-1;o[N-1]=N-1;uint32_t root=0;
    if (graph_walk(N,o,N-1,e,1,&root)!=0) return 25;
    o[N]=N;o[N-1]=N-1;
    if (graph_walk(N,o,N,e,1,&root)!=3) return 26;
    o[N]=N-1;root=1;
    if (graph_walk(N,o,N-1,e,1,&root)!=4) return 27;
    free(o);free(e);
    uint32_t one[2]={0,0};
    if (graph_walk(1,one,0,NULL,0,NULL)!=4 ||
        graph_walk(1,one,0,NULL,1,NULL)!=-1 ||
        graph_walk(1,NULL,0,NULL,0,NULL)!=-1) return 28;
    return 0;
}
/* Native plan 72 is checked against a separately constructed
   permutation oracle, including high indices, duplicate edges, malformed
   CSR and cycles. Input grants are immutable and output extents exact. */
static int topology_plans(void) {
    enum { LIMIT=1025 };
    const unsigned sizes[]={1,2,31,32,33,63,64,65,127,128,129,257,LIMIT};
    uint32_t off[LIMIT+1],edges[3*LIMIT],degree[LIMIT],order[LIMIT],rank[LIMIT];
    uint32_t perm[LIMIT],inverse[LIMIT],rng=UINT32_C(0x98bc3712);
    for (unsigned si=0;si<sizeof sizes/sizeof sizes[0];si++) {
        unsigned n=sizes[si];
        for (unsigned trial=0;trial<16;trial++) {
            for (unsigned i=0;i<n;i++) perm[i]=i;
            for (unsigned i=n-1;i>1;i--) {
                rng=rng*UINT32_C(1664525)+UINT32_C(1013904223);
                unsigned j=1+rng%i,t=perm[i];perm[i]=perm[j];perm[j]=t;
            }
            for (unsigned i=0;i<n;i++) inverse[perm[i]]=i;
            unsigned m=0;
            for (unsigned i=0;i<n;i++) {
                off[i]=m;
                unsigned k=inverse[i];
                if (k+1<n) {
                    edges[m++]=perm[k+1];
                    if (trial&1) edges[m++]=perm[k+1]; /* duplicates */
                    if (k+2<n) edges[m++]=perm[k+2];
                }
            }
            off[n]=m;
            memset(degree,0,n*sizeof(*degree));memset(order,0xff,n*sizeof(*order));
            const struct ailig_word_region_v1 r[]={
                {off,n+1,4,0},{edges,m,4,0},{degree,n,4,1},{order,n,4,1}
            };
            struct ailig_word_plan_v1 p={.initial={n,m,trial&1},.regions=r,.region_count=4,
                .fuel=64*(n+m+1),.program_action=72,.step=ailig_graph_main};
            struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
            if (got.status || got.value!=1) return 90;
            memset(rank,0xff,n*sizeof(*rank));
            for (unsigned i=0;i<n;i++) {
                if (order[i]>=n || rank[order[i]]!=UINT32_MAX) return 91;
                rank[order[i]]=i;
            }
            for (unsigned i=0;i<n;i++) for (unsigned j=off[i];j<off[i+1];j++)
                if (rank[i]>=rank[edges[j]]) return 92;
            /* Deliberate self-cycle (same extents). */
            if (m) {
                unsigned src=0;while (off[src]==off[src+1]) src++;
                unsigned save=edges[off[src]];edges[off[src]]=src;
                memset(degree,0,n*sizeof(*degree));got=ailig_word_machine_v1(&p);
                if (got.status || got.value) return 93;
                edges[off[src]]=n;
                memset(degree,0,n*sizeof(*degree));got=ailig_word_machine_v1(&p);
                if (got.status || got.value) return 94;
                edges[off[src]]=save;
            }
            off[n]=m+1;
            memset(degree,0,n*sizeof(*degree));got=ailig_word_machine_v1(&p);
            if (got.status || got.value) return 95;
        }
    }
    /* Two disconnected vertices: valid in a module, invalid CFG. */
    uint32_t o[]={0,0,0},d[2]={0},q[2]={0};
    const struct ailig_word_region_v1 r[]={{o,3,4,0},{NULL,0,4,0},{d,2,4,1},{q,2,4,1}};
    struct ailig_word_plan_v1 p={.initial={2,0,0},.regions=r,.region_count=4,
        .fuel=192,.program_action=72,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
    if (got.status || got.value) return 96;
    p.initial[2]=1;got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=1 || q[0]!=0 || q[1]!=1) return 97;
    return 0;
}
static unsigned origin_union(unsigned mask,unsigned a,unsigned b) {
    return ((mask&1)?a:0)|((mask&2)?b:0);
}
static uint64_t loan_oracle(unsigned meta,unsigned live,unsigned left,unsigned right) {
    unsigned kind=meta&255,bit=(meta>>8)&255,mask=(meta>>16)&3,argref=(meta>>24)&1;
    unsigned local=left&255,roots=(left>>8)&255,owner=left>>16;
    unsigned rlocal=argref?(right&255):0,rroots=argref?((right>>8)&255):0;
    unsigned state=0,freed=0;
    if (kind==1) {state=bit|(bit<<8)|(bit<<16);live|=bit;}
    else if (kind==2 || kind==3 || kind==4 || kind==12) {
        if (!roots || (roots&~(3u|live))) return 0;
        if (kind==4) {
            if (!owner || roots!=owner || !(live&owner)) return 0;
            live&=~owner;freed=owner;
        }
        if (kind==12) {
            if (argref && (!rroots || (rroots&~(3u|live)))) return 0;
            if (!local || (argref && (!rlocal || (local&rlocal)))) return 0;
            if (mask) {
                unsigned a=origin_union(mask,local,rlocal),b=origin_union(mask,roots,rroots);
                if (!a || !b) return 0;
                state=a|(b<<8);
            }
        }
    }
    return 1+((uint64_t)state|((uint64_t)live<<24)|((uint64_t)freed<<32));
}
static int loan_plans(void) {
    const unsigned kinds[]={1,2,3,4,12,13};
    const unsigned slots[]={0,0x101,0x202,0x301,0x80808,0x101010,0x809,0x303};
    for (unsigned k=0;k<sizeof kinds/sizeof kinds[0];k++)
        for (unsigned i=0;i<sizeof slots/sizeof slots[0];i++)
            for (unsigned j=0;j<sizeof slots/sizeof slots[0];j++)
                for (unsigned v=0;v<8;v++) {
                    unsigned live=(v&1)?24:0;
                    unsigned meta=kinds[k]|(8u<<8)|((v>>1)<<16)|((v&1)<<24);
                    uint64_t got=ailig_graph_main(74,(uint64_t)meta|((uint64_t)live<<32),slots[i],slots[j]);
                    if (got!=loan_oracle(meta,live,slots[i],slots[j])) return 98;
                }
    uint64_t rows[]={1|(8u<<8),0,0,12|(1u<<16)|(1u<<24),0,1,4,2,0,3,3,0};
    uint64_t state[]={0x101,0x202,0,0,0,0},freed[4]={0};
    const struct ailig_word_region_v1 r[]={{rows,12,8,0},{state,6,8,1},{freed,4,8,1}};
    struct ailig_word_plan_v1 p={.initial={4,2,0},.regions=r,.region_count=3,
        .fuel=240,.program_action=73,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=1 || state[2]!=0x80808 || state[3]!=0x101 ||
        state[4] || state[5] || freed[0] || freed[1] || freed[2]!=8 || freed[3]) return 99;
    rows[10]=2; /* load through a freed owner */
    got=ailig_word_machine_v1(&p);
    if (got.status || got.value) return 100;
    rows[10]=6; /* invalid future slot */
    got=ailig_word_machine_v1(&p);
    if (got.status || got.value) return 101;
    return 0;
}
/* Exercise state transitions independently from the C effect adapter.
   Each test reaches a high-index vertex, including an initialized join,
   varied local masks and live ownership, and exact return policy. */
static int loan_edge_plans(void) {
    enum { N=74 };
    uint32_t states[N*8],tags[]={2,2,1};
    uint64_t slots[5];
    const struct ailig_word_region_v1 entry_grants[]={
        {states,N*8,4,1},{tags,3,4,0},{slots,5,8,1}
    };
    struct ailig_word_plan_v1 ep={.initial={0,3},.regions=entry_grants,.region_count=3,
        .fuel=192,.program_action=76,.step=ailig_graph_main};
    memset(states,0,sizeof states);memset(slots,0,sizeof slots);
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&ep);
    if (got.status || got.value!=1 || states[0]!=1 || states[1]!=2 ||
        states[7]!=1 || slots[0]!=0x101 || slots[1]!=0x202 || slots[2]) return 102;
    ep.initial[0]=73;got=ailig_word_machine_v1(&ep);
    if (got.status || got.value) return 103;
    uint32_t edges[]={73,0,1,512,72,1,0,512};
    const struct ailig_word_region_v1 grants[]={
        {edges,8,4,0},{slots,5,8,0},{states,N*8,4,1}
    };
    struct ailig_word_plan_v1 plan={.initial={2,0,0,512},.regions=grants,.region_count=3,
        .fuel=480,.program_action=79,.step=ailig_graph_main};
    got=ailig_word_machine_v1(&plan);
    if (got.status || got.value!=1 || states[73*8]!=1 || states[73*8+1]!=2 ||
        states[72*8]!=2 || states[72*8+1]!=1 || states[73*8+7]!=1) return 104;
    ep.initial[0]=73;got=ailig_word_machine_v1(&ep);
    if (got.status || got.value!=1 || slots[0]!=0x101 || slots[1]!=0x202) return 105;
    edges[1]=1;edges[2]=0;plan.initial[0]=1;
    got=ailig_word_machine_v1(&plan);
    if (got.status || got.value!=1 || states[73*8]!=3 || states[73*8+1]!=3) return 106;
    edges[2]=1;got=ailig_word_machine_v1(&plan);
    if (got.status || got.value) return 107;
    edges[1]=0;edges[2]=1;
    /* live owner must be carried and remain the same at a join. */
    for (unsigned trial=0;trial<256;trial++) {
        unsigned live=trial&1 ? 8 : 0,initialized=(trial>>1)&1;
        unsigned owner=(trial>>2)&1 ? 8 : 0;
        unsigned roots=(trial>>3)&1 ? 8 : 1;
        unsigned local=(trial>>4)&1 ? 2 : 1;
        unsigned incoming_owner=(trial>>5)&1 ? 8 : 0;
        unsigned incoming_live=(trial>>6)&1 ? 8 : 0;
        unsigned old_roots=(trial>>7)&1 ? 2 : 0;
        memset(states,0,sizeof states);slots[0]=local|(roots<<8)|(owner<<16);slots[1]=0x202;
        uint32_t *target=states+73*8;
        target[0]=old_roots;target[3]=incoming_owner;target[6]=incoming_live;target[7]=initialized;
        plan.initial[1]=live;
        int valid=!(local&2) && !(roots&~(3u|live)) && owner==live &&
            (!initialized || (incoming_live==live && incoming_owner==owner));
        got=ailig_word_machine_v1(&plan);
        if (got.status || (got.value!=0)!=valid) return 108;
        if (valid && (target[0]!=(roots|old_roots) || target[1]!=2 ||
            target[3]!=owner || target[6]!=live || target[7]!=1)) return 109;
    }
    plan.initial[0]=0;plan.initial[1]=0;plan.initial[2]=2;plan.initial[3]=0;
    slots[0]=0x101;got=ailig_word_machine_v1(&plan);
    if (got.status || got.value!=4) return 110;
    slots[0]=0x80808;got=ailig_word_machine_v1(&plan);
    if (got.status || got.value) return 111;
    plan.initial[1]=8;plan.initial[3]=512;got=ailig_word_machine_v1(&plan);
    if (got.status || got.value) return 112;
    return 0;
}
/* Reference request lists are independent of the generated plan.
   Compare exact action identity, source operation and heap-cell ordinal. */
static int asm_request_plans(void) {
    const uint32_t metadata[]={1,2,3,4,6,7,8,9,10,11,12|(2<<8),12|(3<<8),13};
    const unsigned seq[][7]={
        {4,14,15,9},{10,11,12},{10,13,9},{0},{4,5,9},
        {4,6,22,8,9},{4,6,23,8,9},{4,6,24,8,9},{4,6,25,8,9},{4,6,26,8,9},{1},{2},{3}
    };
    const unsigned heap_alloc[]={16,17,14,9,10,19,0},heap_free[]={20,21,0};
    uint64_t out[130];
    const struct ailig_word_region_v1 grants[]={{metadata,13,4,0},{out,130,8,1}};
    struct ailig_word_plan_v1 p={.initial={13,0,0},.regions=grants,.region_count=2,
        .fuel=1792,.program_action=83,.step=ailig_graph_main};
    for (unsigned heap=0;heap<2;heap++) for (unsigned alloc=0;alloc<=5;alloc++) {
        p.initial[1]=heap;p.initial[2]=alloc;
        struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
        size_t count=0;
        for (unsigned i=0;i<13;i++) {
            const unsigned *list=heap && i==0 ? heap_alloc : heap && i==3 ? heap_free : seq[i];
            for (;*list;list++) {
                if (*list==17) {
                    for (unsigned k=0;k<alloc;k++)
                        if (out[count++]!=(18|((uint64_t)i<<8)|((uint64_t)k<<24))) return 113;
                } else if (out[count++]!=(*list|((uint64_t)i<<8))) return 114;
            }
        }
        if (got.status || got.value!=count+1) return 115;
    }
    uint32_t edges[12]={73,200,3,0,4,5,71,400,2,2,1,0},requests[30];
    const struct ailig_word_region_v1 eg[]={{edges,12,4,0},{requests,30,4,1}};
    p=(struct ailig_word_plan_v1){.initial={2,100,7,9},.regions=eg,.region_count=2,
        .fuel=384,.program_action=86,.step=ailig_graph_main};
    const uint32_t expected[]={1,856,0,2,800,1600,2,832,1608,2,840,1616,3,73,0,
        4,0,0,2,816,3200,2,808,3208,3,71,0};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=sizeof expected/sizeof *expected+1 ||
        memcmp(requests,expected,sizeof expected)) return 116;
    p.initial[0]=1;got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=13 || memcmp(requests,expected+3,12*sizeof(uint32_t))) return 117;
    p.initial[0]=0;got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=4 || requests[0]!=5 || requests[1]!=872 || requests[2]) return 118;
    return 0;
}
/* Independent explicit schedules: compare complete prologue, body and
   return requests, including literal indices and record padding. */
static int profile_emission_plans(void) {
    const uint32_t scalar[]={1,2,3,4},buffer[]={1,5,2,3,4,6},
        bytes[]={13,5,3,2,17,18,14,6,16,15};
    const unsigned scalars[][7]={{20},{20},{20},{0}},
        buffers[][7]={{9,10,6},{1,2,3,4,5,6},{1,2,7},{1,8,6},{0},{13,25,28}},
        byteops[][7]={{11},{14,13,16,18,19,28},{12,21,28},{12,15,22},
            {23,28},{13,24,28},{13,28},{13,25,28},{13,26,28},{13,27,28}};
    uint64_t output[128]; uint32_t occupied[16];
    for (unsigned mode=0;mode<4;mode++) {
        const uint32_t *kinds=mode==0 ? scalar : mode==1 ? buffer : bytes;
        unsigned n=mode==0 ? 4 : mode==1 ? 6 : 10;
        const unsigned (*seq)[7]=mode==0 ? scalars : mode==1 ? buffers : byteops;
        const unsigned pre[][6]={{30},{31,34,35,36},{31,39,35},{31,37,38}};
        const struct ailig_word_region_v1 grants[]={{kinds,n,4,0},{output,128,8,1}};
        struct ailig_word_plan_v1 p={.initial={n,mode,0,4,mode==1 || mode==3,3},
            .regions=grants,.region_count=2,.fuel=8192,.program_action=87,.step=ailig_graph_main};
        struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
        unsigned at=0;
        for (unsigned j=0;pre[mode][j];j++) if (output[at++]!=pre[mode][j]) return 119;
        for (unsigned i=0;i<n;i++) for (unsigned j=0;seq[i][j];j++) {
            unsigned code=seq[i][j];
            if (mode==3 && code==16) code=17;
            unsigned repeat=code==9 ? 3 : 1;
            for (unsigned k=0;k<repeat;k++)
                if (output[at++]!=(code|((uint64_t)i<<8)|((uint64_t)k<<24))) return 120;
        }
        if (output[at++]!=((mode==0 ? 40u : 41u)|((uint64_t)n<<8)) ||
            got.status || got.value!=at+1) return 121;
    }
    const uint32_t input[]={0,1,4,4},fields[]={4,0,4,0,4,1};
    uint32_t req[96];memset(occupied,0,sizeof occupied);
    const struct ailig_word_region_v1 grants[]={
        {input,4,4,0},{fields,6,4,0},{occupied,8,4,1},{req,96,4,1}};
    struct ailig_word_plan_v1 p={.initial={2,2,8,8,4,4},.regions=grants,.region_count=4,
        .fuel=4096,.program_action=89,.step=ailig_graph_main};
    const uint32_t expected[]={1,0,0,2,0,4,2,1,4,3,8,8,
        4,1,0,4,2,0,4,3,0,5,0,0,5,1,0,5,2,0,5,3,0,5,4,0,5,5,0,5,6,0,5,7,0,
        8,4,0,6,0,4,10,0,0};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=sizeof expected/sizeof *expected+1 ||
        memcmp(req,expected,sizeof expected)) return 122;
    return 0;
}
static uint64_t cir_request(unsigned code,unsigned index,unsigned extra) {
    return code|((uint64_t)index<<8)|((uint64_t)extra<<24);
}
static int cir_encoding_plans(void) {
    const unsigned kinds[]={5,3,2,17,18,14,6,16,15,13};
    const uint64_t base[]={0x40501010202ULL,0x20108ULL,0x800020103ULL,0x40000050501ULL,0x40000010008ULL,0x40000080001ULL,0x40104010301ULL,0x40104010301ULL,0x40104010301ULL,0x2040000000001ULL};
    for (unsigned i=0;i<10;i++) {
        uint64_t a=ailig_graph_main(91,kinds[i],1,UINT64_MAX);
        uint64_t b=ailig_graph_main(91,kinds[i],2,UINT64_MAX);
        if (a!=base[i] || b!=(i==0 ? UINT64_C(0x505010202) : base[i])) return 123;
    }
    uint64_t meta[]={
        UINT64_C(3298534948869),UINT64_C(1)<<48 | UINT64_C(3)<<56,
        UINT64_C(0x2040000000001),UINT64_C(4419538190850)
    };
    const unsigned cir[][10]={{5,6,10,11,11,12,15,16,18},{3,4,6,8,17,19},
        {3,5,6,9,16,18},{3,5,6,13,14,15,16,18}};
    const unsigned source[][10]={{1,5,10,11,11,12,15,18},{2,4,8,19},
        {1,5,9,18},{1,5,13,14,15,18}};
    uint64_t requests[64];
    const struct ailig_word_region_v1 grants[]={{meta,4,8,0},{requests,64,8,1}};
    struct ailig_word_plan_v1 p={.initial={4,0,2},.regions=grants,.region_count=2,
        .fuel=4096,.program_action=90,.step=ailig_graph_main};
    for (unsigned src=0;src<2;src++) {
        p.initial[1]=src;
        struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
        unsigned at=0;
        for (unsigned i=0;i<4;i++) {
            const unsigned *seq=src ? source[i] : cir[i];
            unsigned lit=0;
            for (unsigned j=0;seq[j];j++)
                if (requests[at++]!=cir_request(seq[j],i,seq[j]==11 ? lit++ : 0)) return 124;
        }
        if (got.status || got.value!=at+1) return 125;
    }
    const struct ailig_word_region_v1 blockgrants[]={{NULL,0,8,0},{requests,64,8,1}};
    p=(struct ailig_word_plan_v1){.initial={0,1,3,2,3,2},.regions=blockgrants,.region_count=2,
        .fuel=512,.program_action=92,.step=ailig_graph_main};
    const unsigned block[][3]={{4,0,0},{6,0,0},{7,0,0},{8,0,0},{8,1,0},{8,2,0},
        {9,3,0},{10,3,0},{11,3,0},{12,0,1},{19,1,0},{12,1,1},{13,2,1},
        {12,0,0},{19,1,0},{12,1,0},{19,2,0},{12,2,0},{14,3,0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=sizeof block/sizeof *block+1) return 126;
    for (unsigned i=0;i<sizeof block/sizeof *block;i++)
        if (requests[i]!=cir_request(block[i][0],block[i][1],block[i][2])) return 127;
    const uint32_t widths[]={8,1,8,2,4,1},expected[]={3,4,3,5,6,4};
    uint32_t ids[6]={0},map[9]={0};
    const struct ailig_word_region_v1 records[]={{widths,6,4,0},{requests,64,8,1},{ids,6,4,1},{map,9,4,1}};
    p=(struct ailig_word_plan_v1){.initial={3,6,2},.regions=records,.region_count=4,
        .fuel=1024,.program_action=93,.step=ailig_graph_main};
    got=ailig_word_machine_v1(&p);
    const unsigned rec[][3]={{16,0,3},{16,1,4},{16,3,5},{16,4,6},{17,6,7},{18,6,0},
        {19,0,0},{19,1,0},{19,2,0},{19,3,0},{19,4,0},{19,5,0},{20,6,0},{21,0,0},{21,1,0},{22,2,0}};
    if (got.status || got.value!=sizeof rec/sizeof *rec+1 || memcmp(ids,expected,sizeof ids)) return 128;
    for (unsigned i=0;i<sizeof rec/sizeof *rec;i++)
        if (requests[i]!=cir_request(rec[i][0],rec[i][1],rec[i][2])) return 129;
    return 0;
}
/* Independent fixed type-table and layout oracles, including rejection. */
static uint64_t profile_meta(unsigned k,unsigned r,unsigned a,unsigned b) {
    return k|((uint64_t)r<<8)|((uint64_t)a<<16)|((uint64_t)b<<32);
}
static int memory_semantic_plans(void) {
    uint64_t meta[5],types[8]={0};
    struct ailig_word_region_v1 grants[]={{meta,4,8,0},{types,8,8,1}};
    struct ailig_word_plan_v1 p={.initial={4,2,1,8<<8,0,4},.regions=grants,
        .region_count=2,.fuel=2048,.program_action=101,.step=ailig_graph_main};
    meta[0]=profile_meta(1,0,0,65535);meta[1]=profile_meta(2,0,2,1);
    meta[2]=profile_meta(3,0,2,65535);meta[3]=profile_meta(4,0,2,65535);
    /* Source order: borrow, store, load, release. */
    const uint64_t scalar[]={1,1,4,3,1,3};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=1 || memcmp(types,scalar,sizeof scalar)) return 130;
    p.initial[5]=2;got=ailig_word_machine_v1(&p);
    if (got.status || got.value) return 131;
    meta[0]=profile_meta(1,1,0,65535);meta[1]=profile_meta(5,2,1,2);
    meta[2]=profile_meta(3,0,3,65535);meta[3]=profile_meta(4,3,2,65535);
    p=(struct ailig_word_plan_v1){.initial={4,2,1,(8<<8)|1,32,4},.regions=grants,
        .region_count=2,.fuel=2048,.program_action=101,.step=ailig_graph_main};
    const uint64_t array[]={1,1,4,4,1,3};
    got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=1 || memcmp(types,array,sizeof array)) return 132;
    p.initial[5]=3;got=ailig_word_machine_v1(&p);
    if (got.status || got.value) return 133;
    meta[0]=profile_meta(19,0,1,0);meta[1]=profile_meta(18,0,2,65535);
    meta[2]=profile_meta(2,0,3,4);meta[3]=profile_meta(14,0,4,65535);
    p=(struct ailig_word_plan_v1){.initial={4,3,3,6},.regions=grants,
        .region_count=2,.fuel=2048,.program_action=102,.step=ailig_graph_main};
    const uint64_t span[]={5,1,1,2,8,3,1};
    got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=1 || memcmp(types,span,sizeof span)) return 134;
    p.initial[2]=0;got=ailig_word_machine_v1(&p);
    if (got.status || got.value) return 135;
    const char opcode[24]="slice.index";uint64_t words[3];
    memcpy(words,opcode,sizeof words);
    if (ailig_graph_main(103,words[0],words[1],words[2])!=1299 ||
        ailig_graph_main(103,words[0],words[1],1)) return 136;
    const char params[3][64]={"alpha","beta","charlie"};
    const struct {char id[64];uint64_t padding;} ops[]={{"alphabet",0},{"alpha",0},{"long_identifier_abc",0}};
    const char query[]="alpha";
    struct ailig_word_region_v1 names[]={{params,sizeof params,1,0},{ops,sizeof ops,1,0},
        {query,5,1,0},{NULL,0,4,1}};
    struct ailig_region_v1 unused={0};
    p=(struct ailig_word_plan_v1){.initial={0,6,3,5,sizeof ops[0]},.regions=names,
        .region_count=4,.fuel=2048,.program_action=110,.step=ailig_graph_main};
    got=ailig_word_machine_v3(&p,8,resize_provider,&unused,3);
    if (got.status || got.value!=1) return 137;
    p.initial[0]=3;got=ailig_word_machine_v3(&p,8,resize_provider,&unused,3);
    if (got.status || got.value!=5) return 138;
    p.initial[3]=4;names[2].count=4;got=ailig_word_machine_v3(&p,8,resize_provider,&unused,3);
    if (got.status || got.value) return 139;
    const char longname[]="long_identifier_abc";
    names[2]=(struct ailig_word_region_v1){longname,sizeof longname-1,1,0};
    p.initial[3]=sizeof longname-1;
    got=ailig_word_machine_v3(&p,8,resize_provider,&unused,3);
    if (got.status || got.value!=6) return 142;
    meta[0]=profile_meta(5,2,1,0);meta[1]=profile_meta(3,0,2,65535);
    meta[2]=profile_meta(6,4,3,1);
    grants[0].count=3;
    p=(struct ailig_word_plan_v1){.initial={3,2,5,8<<8,32,4},.regions=grants,
        .region_count=2,.fuel=2048,.program_action=101,.step=ailig_graph_main};
    const uint64_t borrowed[]={5,1,2,1,1};
    got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=1 || memcmp(types,borrowed,sizeof borrowed)) return 143;
    p.initial[3]=4<<8;got=ailig_word_machine_v1(&p);
    if (got.status || got.value) return 144;
    uint32_t fields[]={0x0101,0x0808,0x0202},offsets[5],expected[]={0,8,16,24,8};
    const struct ailig_word_region_v1 record[]={{fields,3,4,0},{offsets,5,4,1}};
    p=(struct ailig_word_plan_v1){.initial={3,0},.regions=record,.region_count=2,
        .fuel=1024,.program_action=112,.step=ailig_graph_main};
    got=ailig_word_machine_v1(&p);
    if (got.status || got.value!=1 || memcmp(offsets,expected,sizeof expected)) return 140;
    fields[0]=0x0201;got=ailig_word_machine_v1(&p);
    if (got.status || got.value) return 141;
    return 0;
}
static uint64_t borrowed_meta(unsigned kind,unsigned heap,unsigned a,unsigned b,unsigned c) {
    return kind|((uint64_t)heap<<8)|((uint64_t)a<<16)|((uint64_t)b<<32)|((uint64_t)c<<48);
}
static int borrowed_type_oracles(void) {
    const unsigned missing=65535;
    uint64_t metadata[]={borrowed_meta(13,0,missing,missing,missing),0,
        borrowed_meta(1,1,2,missing,missing),0,
        borrowed_meta(2,0,3,1,missing),0,borrowed_meta(3,0,3,missing,missing),0,
        borrowed_meta(4,0,3,missing,missing),0,borrowed_meta(6,0,2,5,missing),0};
    uint64_t types[8]={2,1};
    const uint64_t expected[]={2,1,1,2,3,1,3,1};
    uint32_t ordinals[6]={0};
    struct ailig_word_region_v1 regions[]={{metadata,12,8,0},{types,8,8,1},{ordinals,6,4,1}};
    struct ailig_word_plan_v1 plan={.initial={6,2,1,1,1},.regions=regions,.region_count=3,
        .fuel=2048,.program_action=115,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&plan);
    if (got.status || got.value!=515 || memcmp(types,expected,sizeof expected) || ordinals[1]!=1) return 145;
    plan.initial[3]=5;got=ailig_word_machine_v1(&plan);
    if (got.status || got.value) return 146;
    plan.initial[3]=1;plan.initial[2]=0;got=ailig_word_machine_v1(&plan);
    if (got.status || got.value) return 147;
    types[0]=2;types[1]=2;types[2]=1;
    metadata[0]=borrowed_meta(12,0,0,1,2);metadata[1]=3|(2<<8)|(2<<16);
    plan.initial[0]=1;plan.initial[1]=3;plan.initial[2]=0;plan.initial[3]=0;plan.initial[4]=0;
    got=ailig_word_machine_v1(&plan);
    if (got.status || got.value!=1 || types[3]!=2) return 148;
    metadata[0]=borrowed_meta(12,0,0,0,2);got=ailig_word_machine_v1(&plan);
    if (got.status || got.value) return 149;
    metadata[0]=borrowed_meta(12,0,0,1,1);got=ailig_word_machine_v1(&plan);
    if (got.status || got.value) return 150;
    metadata[0]=borrowed_meta(7,0,2,2,missing);
    got=ailig_word_machine_v1(&plan);if (got.status || got.value) return 151;
    plan.initial[2]=2;got=ailig_word_machine_v1(&plan);
    if (got.status || got.value!=1 || types[3]!=7) return 152;
    uint32_t ports[]={0|(2<<16),2|(1<<16),1|(2<<16)};
    const struct ailig_word_region_v1 edges[]={{ports,3,4,0},{types,4,8,0}};
    plan=(struct ailig_word_plan_v1){.initial={3,4},.regions=edges,.region_count=2,
        .fuel=256,.program_action=116,.step=ailig_graph_main};
    got=ailig_word_machine_v1(&plan);if (got.status || got.value!=1) return 153;
    ports[2]=0|(2<<16);got=ailig_word_machine_v1(&plan);if (got.status || got.value) return 154;
    ports[2]=2|(2<<16);got=ailig_word_machine_v1(&plan);if (got.status || got.value) return 155;
    ports[2]=4|(2<<16);got=ailig_word_machine_v1(&plan);if (got.status || got.value) return 156;
    return 0;
}
static int borrowed_interface_oracles(void) {
    /* All six signature shapes, a duplicate, an exported function not first. */
    uint32_t meta[]={2|(1<<8)|(1<<16),2|(1<<8)|(2<<16),
        2|(2<<8)|(1<<16),2|(2<<8)|(2<<16),3|(2<<8)|(1<<16),
        3|(2<<8)|(2<<16),2|(2<<8)|(1<<16)};
    uint32_t ids[10],functions[7],map[6]={0};
    const uint32_t expected[]={1,2,3,7,8,9,10,11,12,13};
    const uint32_t bindings[]={4,5,6,7,8|256,9,6};
    const struct ailig_word_region_v1 regions[]={{meta,7,4,0},{ids,10,4,1},
        {functions,7,4,1},{map,6,4,1}};
    struct ailig_word_plan_v1 plan={.initial={7,3,4},.regions=regions,
        .region_count=4,.fuel=2048,.program_action=117,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v1(&plan);
    if (got.status || got.value!=11 || memcmp(ids,expected,sizeof expected) ||
        memcmp(functions,bindings,sizeof bindings)) return 157;
    memset(map,0,sizeof map);plan.initial[1]=0;
    got=ailig_word_machine_v1(&plan);
    if (got.status || got.value!=9 || ids[2]!=8 || ids[7]!=13 || functions[4]!=(6|256)) return 158;
    memset(map,0,sizeof map);meta[0]=2|(7<<8)|(1<<16);
    got=ailig_word_machine_v1(&plan);
    if (got.status || got.value) return 159;
    return 0;
}
static int descriptor_csr_oracles(void) {
    /* Deliberately unaligned fields exercise LE32 byte grants rather than
       the real host struct layout. Count pass must not write outputs. */
    uint8_t ops[4][13]={{0}},blocks[3][25]={{0}};
    const uint32_t kinds[]={12,3,12,12},targets[]={2,99,1,2};
    for (unsigned i=0;i<4;i++) {
        memcpy(ops[i]+1,&kinds[i],4);memcpy(ops[i]+7,&targets[i],4);
    }
    uint32_t edges[6],offsets[4],frame[6];
    struct ailig_region_v1 unused={0};
    struct ailig_word_region_v1 grants[]={{ops,sizeof ops,1,0},{NULL,0,4,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 p={.initial={4,13,1,7,3,0},.regions=grants,
        .region_count=3,.fuel=512,.program_action=118,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,4,resize_provider,&unused,2);
    if (got.status || got.value!=4) return 160;
    grants[1]=(struct ailig_word_region_v1){edges,3,4,1};p.initial[5]=1;
    got=ailig_word_machine_v3(&p,4,resize_provider,&unused,2);
    const uint32_t call_expected[]={2,1,2};
    if (got.status || got.value!=4 || memcmp(edges,call_expected,sizeof call_expected)) return 161;
    p.initial[4]=2;got=ailig_word_machine_v3(&p,4,resize_provider,&unused,2);
    if (got.status || got.value) return 162;
    const uint32_t degrees[]={2,1,0},first[]={1,2,0},second[]={2,0,0};
    for (unsigned i=0;i<3;i++) {
        memcpy(blocks[i]+1,&degrees[i],4);memcpy(blocks[i]+7,&first[i],4);
        memcpy(blocks[i]+15,&second[i],4);
    }
    struct ailig_word_region_v1 cfg[]={{blocks,sizeof blocks,1,0},{NULL,0,4,1},
        {NULL,0,4,1},{NULL,0,4,1}};
    p=(struct ailig_word_plan_v1){.initial={3,25,1,7,8,0},.regions=cfg,
        .region_count=4,.fuel=512,.program_action=119,.step=ailig_graph_main};
    got=ailig_word_machine_v3(&p,8,resize_provider,&unused,3);
    if (got.status || got.value!=4) return 163;
    p.initial[5]=1;cfg[1]=(struct ailig_word_region_v1){offsets,4,4,1};
    cfg[2]=(struct ailig_word_region_v1){edges,3,4,1};
    got=ailig_word_machine_v3(&p,8,resize_provider,&unused,3);
    const uint32_t cfg_offsets[]={0,2,3,3},cfg_edges[]={1,2,2};
    if (got.status || got.value!=4 || memcmp(offsets,cfg_offsets,sizeof cfg_offsets) ||
        memcmp(edges,cfg_edges,sizeof cfg_edges)) return 164;
    uint32_t wrong=3;memcpy(blocks[1]+7,&wrong,4);
    got=ailig_word_machine_v3(&p,8,resize_provider,&unused,3);
    if (got.status || got.value) return 165;
    const uint32_t arities[]={2,3,2},counts[]={3,2,0};
    for (unsigned i=0;i<3;i++) {
        memcpy(blocks[i]+1,&counts[i],4);memcpy(blocks[i]+7,&arities[i],4);
    }
    grants[0]=(struct ailig_word_region_v1){blocks,sizeof blocks,1,1};
    grants[1]=(struct ailig_word_region_v1){frame,3,4,1};
    p=(struct ailig_word_plan_v1){.initial={3,25,1,7,2,2,0x01010201,15},
        .regions=grants,.region_count=3,.fuel=512,.program_action=120,.step=ailig_graph_main};
    got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    const uint32_t expected_frame[]={12,136,5},bases[]={0,5,10};
    if (got.status || got.value!=1 || memcmp(frame,expected_frame,sizeof expected_frame)) return 166;
    for (unsigned i=0;i<3;i++) if (memcmp(blocks[i]+15,bases+i,4)) return 173;
    p.initial[6]=0x01010202;got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    if (got.status || got.value) return 167;
    p.initial[5]=0;got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    if (got.status || got.value!=1 || frame[1]!=120) return 168;
    wrong=509;memcpy(blocks[0]+1,&wrong,4);
    got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    if (got.status || got.value) return 169;
    uint32_t rows[]={3,5,2,1,3,0,4092,9992,1};
    const struct ailig_word_region_v1 rowgrants[]={{rows,9,4,0},{offsets,4,4,1}};
    p=(struct ailig_word_plan_v1){.initial={3},.regions=rowgrants,.region_count=2,
        .fuel=256,.program_action=121,.step=ailig_graph_main};
    got=ailig_word_machine_v1(&p);
    const uint32_t expected_rows[]={0,2,2,3};
    if (got.status || got.value!=4 || memcmp(offsets,expected_rows,sizeof offsets)) return 170;
    rows[6]++;got=ailig_word_machine_v1(&p);if (got.status || got.value) return 171;
    rows[6]--;rows[7]++;got=ailig_word_machine_v1(&p);if (got.status || got.value) return 172;
    return 0;
}
static int byte_write_v4_oracles(void) {
    uint8_t target[18],original[18];
    memset(target,0x5a,sizeof target);memcpy(original,target,sizeof target);
    struct ailig_word_region_v1 grants[]={{target+1,16,1,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 p={.initial={1,0x12345678,4},.regions=grants,.region_count=2,
        .fuel=32,.program_action=99,.step=step};
    struct ailig_region_v1 unused={0};
    program[0]=INS(22,0,0,1,0,0);program[1]=INS(14,0,1,0,0,0);
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&p,2,resize_provider,&unused,1);
    if (got.status!=2 || memcmp(target,original,sizeof target)) return 174;
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status || got.value!=0x12345678 || memcmp(target+2,"\x78\x56\x34\x12",4) ||
        target[0]!=0x5a || target[6]!=0x5a) return 175;
    memcpy(original,target,sizeof target);p.initial[0]=14;
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status!=2 || memcmp(target,original,sizeof target)) return 176;
    p.initial[0]=0;p.initial[1]=UINT64_C(1)<<32;
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status!=2 || memcmp(target,original,sizeof target)) return 177;
    p.initial[0]=8;p.initial[1]=UINT64_C(0x8877665544332211);p.initial[2]=8;
    program[0]=INS(23,0,0,1,2,0);
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status || memcmp(target+9,"\x11\x22\x33\x44\x55\x66\x77\x88",8) || target[17]!=0x5a) return 178;
    memcpy(original,target,sizeof target);p.initial[2]=7;
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status!=2 || memcmp(target,original,sizeof target)) return 179;
    p.initial[2]=8;p.initial[0]=9;
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status!=2 || memcmp(target,original,sizeof target)) return 180;
    program[0]=INS(8,0,0,1,0,0);p.initial[0]=0;p.initial[1]=256;
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status!=2 || memcmp(target,original,sizeof target)) return 181;
    p.initial[1]=0xa5;got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status || target[1]!=0xa5) return 182;
    grants[0].writable=0;got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    if (got.status!=2 || target[1]!=0xa5) return 183;
    grants[0].writable=1;
    struct ailig_word_region_v1 alias[]={{target+1,16,1,1},{target+2,2,1,0},{NULL,0,4,1}};
    p.regions=alias;p.region_count=3;
    got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    if (got.status!=2) return 184;
    /* Protected adjacent page: exact boundary write succeeds, crossing
       fails without touching even the in-bounds prefix. */
    long page=sysconf(_SC_PAGESIZE);
    if (page<=0) return 189;
    uint8_t *guard=mmap(NULL,2*(size_t)page,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (guard==MAP_FAILED) return 189;
    if (mprotect(guard+page,(size_t)page,PROT_NONE)) {munmap(guard,2*(size_t)page);return 189;}
    uint8_t *tail=guard+page-8;
    memset(tail,0x5a,8);
    struct ailig_word_region_v1 guarded[]={{tail,8,1,1},{NULL,0,4,1}};
    p=(struct ailig_word_plan_v1){.initial={4,0x11223344},.regions=guarded,.region_count=2,
        .fuel=32,.program_action=99,.step=step};
    program[0]=INS(22,0,0,1,0,0);
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    int ok=!got.status && !memcmp(tail+4,"\x44\x33\x22\x11",4);
    uint8_t snapshot[8];memcpy(snapshot,tail,8);p.initial[0]=5;
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    ok=ok && got.status==2 && !memcmp(snapshot,tail,8);
    p.initial[0]=1;p.initial[1]=UINT64_MAX;p.initial[2]=8;program[0]=INS(23,0,0,1,2,0);
    got=ailig_word_machine_v4(&p,2,resize_provider,&unused,1);
    ok=ok && got.status==2 && !memcmp(snapshot,tail,8);
    munmap(guard,2*(size_t)page);
    if (!ok) return 190;
    struct ailig_word_region_v1 owned_bytes[]={{NULL,0,1,1}};
    p=(struct ailig_word_plan_v1){.regions=owned_bytes,.region_count=1,.fuel=32,
        .program_action=99,.step=step};
    got=ailig_word_machine_v4(&p,1,resize_provider,&unused,0);
    if (got.status!=2 || unused.base) return 191;
    const char text[]="prefix alpha_identifier tail";
    char field[17]={0};
    struct ailig_word_region_v1 copy[]={{text,sizeof text-1,1,0},{field,sizeof field,1,1},{NULL,0,4,1}};
    p=(struct ailig_word_plan_v1){.initial={7,16},.regions=copy,.region_count=3,
        .fuel=512,.program_action=122,.step=ailig_graph_main};
    got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    if (got.status || got.value!=1 || strcmp(field,"alpha_identifier")) return 185;
    p.initial[0]=sizeof text-1;got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    if (got.status || got.value) return 186;
    char lines[]="a\nbb\n";
    const uint32_t rows[]={0,1,0,2,2,0};
    struct ailig_word_region_v1 lines_grants[]={{lines,5,1,1},{rows,6,4,0},{NULL,0,4,1}};
    p=(struct ailig_word_plan_v1){.initial={2,5,0},.regions=lines_grants,.region_count=3,
        .fuel=256,.program_action=123,.step=ailig_graph_main};
    got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    if (got.status || got.value!=1 || memcmp(lines,"a\0bb\0",5)) return 187;
    p.initial[2]=1;got=ailig_word_machine_v4(&p,4,resize_provider,&unused,2);
    if (got.status || got.value!=1 || strcmp(lines,"a\nbb\n")) return 188;
    return 0;
}

static int source_operand_oracles(void) {
    /* Layout independent of struct m4_op: deliberately unaligned fields. */
    uint8_t descriptor[400]={0};
    const uint32_t offsets[]={33,113,193,273,337,345};
    const char *call="let result:u64 = call.memory {\"callee\":\"worker\",\"inputs\":[{\"source\":\"param:left\"},{\"source\":\"param:right\"},{\"source\":\"param:delta\"}]}";
    memcpy(descriptor+1,"call.memory",12);
    struct ailig_word_region_v1 grants[]={{call,strlen(call),1,0},{descriptor,sizeof descriptor,1,1},
        {offsets,6,4,0},{NULL,0,4,1}};
    struct ailig_word_plan_v1 plan={.initial={3,1},.regions=grants,.region_count=4,
        .fuel=8192,.program_action=124,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value!=1 || strcmp((char *)descriptor+33,"param:left") ||
        strcmp((char *)descriptor+113,"param:right") || strcmp((char *)descriptor+193,"param:delta") ||
        strcmp((char *)descriptor+273,"worker")) return 192;
    const char *missing="let result:u64 = call.memory {\"inputs\":[{\"source\":\"param:left\"}]}";
    grants[0]=(struct ailig_word_region_v1){missing,strlen(missing),1,0};
    got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 193;
    const char *heap="let own:ref = mem.alloc {\"inputs\":[{\"source\":\"param:value\"}],\"storage\":\"heap\"}";
    memset(descriptor,0,sizeof descriptor);memcpy(descriptor+1,"mem.alloc",10);
    grants[0]=(struct ailig_word_region_v1){heap,strlen(heap),1,0};
    got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    uint32_t flag=0;memcpy(&flag,descriptor+337,4);
    if (got.status || got.value!=1 || flag!=1 || strcmp((char *)descriptor+33,"param:value")) return 194;
    const char *array="let own:buf = mem.alloc {\"literal\":[1,2,3]}";
    grants[0]=(struct ailig_word_region_v1){array,strlen(array),1,0};plan.initial[0]=2;
    got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value!=(uint64_t)(strchr(array,'[')-array+1)) return 195;
    const char *constant="let value:u64 = const.value {\"literal\":18446744073709551615}";
    memset(descriptor,0,sizeof descriptor);memcpy(descriptor+1,"const.value",12);
    grants[0]=(struct ailig_word_region_v1){constant,strlen(constant),1,0};plan.initial[0]=1;
    got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    uint64_t value=0;memcpy(&value,descriptor+345,8);
    if (got.status || got.value!=1 || value!=UINT64_MAX) return 196;
    const char *overflow="let value:u64 = const.value {\"literal\":18446744073709551616}";
    grants[0]=(struct ailig_word_region_v1){overflow,strlen(overflow),1,0};
    got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 197;
    return 0;
}
static int source_edge_capacity_oracles(void) {
    uint8_t descriptor[320]={0};
    const char *edge="{\"arguments\":[{\"source\":\"param:cell\"},{\"source\":\"value:value\"}],\"target\":\"exit\"}";
    struct ailig_word_region_v1 grants[]={{edge,strlen(edge),1,0},{descriptor,sizeof descriptor,1,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 plan={.initial={3,243,307},.regions=grants,.region_count=3,
        .fuel=4096,.program_action=127,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
    uint32_t arity=0;memcpy(&arity,descriptor+307,4);
    if (got.status || got.value!=1 || arity!=2 || strcmp((char *)descriptor+3,"param:cell") ||
        strcmp((char *)descriptor+83,"value:value") || strcmp((char *)descriptor+243,"exit")) return 198;
    const char *bad="{\"arguments\":[{\"source\":\"a\"},{\"source\":\"b\"},{\"source\":\"c\"},{\"source\":\"d\"}],\"target\":\"exit\"}";
    grants[0]=(struct ailig_word_region_v1){bad,strlen(bad),1,0};
    got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value) return 199;
    /* All reachable capacity transitions, including exact byte boundary. */
    const unsigned caps[]={0,1,2,4,8,16,32,64,128,255};
    const uint64_t stride=128;
    for (unsigned j=0;j<sizeof caps/sizeof *caps;j++) {
        unsigned cap=caps[j],next=j+1<sizeof caps/sizeof *caps ? caps[j+1] : 0;
        for (unsigned count=0;count<=cap;count++) {
            uint64_t packed=count|((uint64_t)cap<<8);
            unsigned expect=count<cap ? cap : next;
            uint64_t cost=expect>cap ? (expect-cap)*stride : 0;
            if (ailig_graph_main(128,cost,packed,stride)!=expect) return 200;
            if (cost && ailig_graph_main(128,cost-1,packed,stride)!=UINT64_MAX) return 201;
        }
    }
    return 0;
}
static uint64_t route_reference(const char *text) {
    unsigned functions=0,blocks=0;
    for (const char *x=text;*x;x++) {
        functions+=!strncmp(x,"\nfn ",4);
        blocks+=!strncmp(x,"\nblock ",7);
    }
    int borrowed=functions>1 || blocks>1 || strstr(text,"[\"ref\",\"ref\"]") ||
        strstr(text,"[\"ref\",\"ref\",\"u64\"]") || (strstr(text,"[\"ref\",\"u64\"]") &&
            (strstr(text," = const.value ") || strstr(text," = mem.alloc ") || strstr(text," = mem.free ")));
    return 2u*functions+(unsigned)borrowed;
}
static int source_header_route_oracles(void) {
    uint8_t descriptor[300]={0};
    const char *op="let written:unit = ref.store {}";
    struct ailig_word_region_v1 grants[]={{op,strlen(op),1,0},{descriptor,sizeof descriptor,1,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 plan={.initial={0,1,65},.regions=grants,.region_count=3,.fuel=8192,
        .program_action=129,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value!=1 || strcmp((char *)descriptor+1,"written") ||
        strcmp((char *)descriptor+65,"ref.store")) return 202;
    const char *fn="fn worker = {\"result\":\"ref\"}";
    grants[0]=(struct ailig_word_region_v1){fn,strlen(fn),1,0};plan.initial[0]=1;
    got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
    uint32_t value=0;memcpy(&value,descriptor+65,4);
    if (got.status || got.value!=1 || strcmp((char *)descriptor+1,"worker") || value!=2) return 203;
    const char *bad="let :u64 = ref.load {}";
    grants[0]=(struct ailig_word_region_v1){bad,strlen(bad),1,0};plan.initial[0]=0;
    got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value) return 204;
    const char *block="block next = [{\"name\":\"a\",\"type\":\"ref\"},{\"name\":\"b\",\"type\":\"u64\"},{\"name\":\"c\",\"type\":\"bool\"}]";
    grants[0]=(struct ailig_word_region_v1){block,strlen(block),1,0};
    plan=(struct ailig_word_plan_v1){.initial={1,65,257,269,273},.regions=grants,.region_count=3,
        .fuel=8192,.program_action=130,.step=ailig_graph_main};
    got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
    uint32_t values[5];memcpy(values,descriptor+257,sizeof values);
    const uint32_t expected[]={2,1,7,3,1};
    if (got.status || got.value!=1 || strcmp((char *)descriptor+1,"next") ||
        strcmp((char *)descriptor+65,"a") || strcmp((char *)descriptor+129,"b") ||
        strcmp((char *)descriptor+193,"c") || memcmp(values,expected,sizeof values)) return 205;
    const char *four="block next = [{\"name\":\"a\",\"type\":\"ref\"},{\"name\":\"b\",\"type\":\"u64\"},{\"name\":\"c\",\"type\":\"bool\"},{\"name\":\"d\",\"type\":\"ref\"}]";
    grants[0]=(struct ailig_word_region_v1){four,strlen(four),1,0};
    got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value) return 206;
    const char *parts[]={"\nfn ","\nblock ","[\"ref\",\"ref\"]","[\"ref\",\"ref\",\"u64\"]",
        "[\"ref\",\"u64\"]"," = const.value "," = mem.alloc "," = mem.free "};
    struct ailig_word_region_v1 read[]={{NULL,0,1,0},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.regions=read,.region_count=2,.fuel=65536,.program_action=133,.step=ailig_graph_main};
    for (unsigned mask=0;mask<256;mask++) {
        char text[256]="noise";
        for (unsigned j=0;j<8;j++) if (mask&(1u<<j)) strcat(text,parts[j]);
        for (unsigned j=0;j<2;j++) {
            if (j) strcat(text,"\nfn \nfn \nblock \nblock ");
            read[0]=(struct ailig_word_region_v1){text,strlen(text),1,0};
            got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
            if (got.status || got.value!=route_reference(text)) return 207;
        }
    }
    /* Truncated patterns must not match beyond the exact grant. */
    for (unsigned j=0;j<8;j++) for (size_t n=0;n<=strlen(parts[j]);n++) {
        char text[32]={0};memcpy(text,parts[j],n);
        read[0]=(struct ailig_word_region_v1){text,n,1,0};
        got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
        if (got.status || got.value!=route_reference(text)) return 208;
    }
    return 0;
}
static int borrowed_source_schedule_oracles(void) {
    uint32_t rows[3*1024]={0};
    const unsigned events[]={1,3,6,7,8,10,10,12,14,9,13,14,15,7,8,10,11,14,15};
    const uint32_t expected[]={1,3,6,7,8,10,0x0100000a,0x0300000c,0,0x00010009,0x0101000d,0,0,
        0x00000107,0x00000108,0x0000010a,0x0200010b,0,0};
    unsigned count=sizeof events/sizeof *events;
    struct ailig_word_region_v1 regions[]={{rows,3*count,4,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 plan={.initial={count,2},.regions=regions,.region_count=2,
        .fuel=100000,.program_action=134,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    for (unsigned i=0;i<count;i++) {rows[3*i]=i*10;rows[3*i+1]=9;rows[3*i+2]=events[i];}
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value!=1) return 209;
    for (unsigned i=0;i<count;i++) if (rows[3*i]!=i*10 || rows[3*i+1]!=9 || rows[3*i+2]!=expected[i]) return 210;
    /* Boundary of 256 operations, then 257 rejected rather than wrapping. */
    for (unsigned n=256;n<=257;n++) {
        count=n+4;memset(rows,0,sizeof rows);rows[2]=7;rows[5]=8;
        for (unsigned i=0;i<n;i++) rows[3*(i+2)+2]=10;
        rows[3*(n+2)+2]=14;rows[3*(n+3)+2]=15;
        regions[0].count=3*count;plan.initial[0]=count;plan.initial[1]=1;
        got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
        if (got.status || got.value!=(n==256)) return 211;
        if (n==256 && rows[3*(n+1)+2]!=0xff00000a) return 212;
    }
    for (unsigned n=255;n<=256;n++) {
        count=2*n+2;memset(rows,0,sizeof rows);rows[2]=7;
        for (unsigned i=0;i<n;i++) {rows[3*(2*i+1)+2]=9;rows[3*(2*i+2)+2]=14;}
        rows[3*(count-1)+2]=15;regions[0].count=3*count;plan.initial[0]=count;
        got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
        if (got.status || got.value!=(n==255)) return 213;
        if (n==255 && rows[3*(2*n-1)+2]!=0x00fe0009) return 214;
    }
    const unsigned malformed[][5]={{7,8,15,0,0},{7,7,14,15,0},{7,15,0,0,0},{7,8,14,7,15},{7,8,8,14,15}};
    for (unsigned j=0;j<sizeof malformed/sizeof *malformed;j++) {
        for (unsigned i=0;i<5;i++) rows[3*i+2]=malformed[j][i];
        regions[0].count=15;plan.initial[0]=5;
        got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
        if (got.status || got.value) return 215;
    }
    return 0;
}
static int resumed_byte_owner_oracles(void) {
    uint8_t input[8]={1,2,3,4,5,6,7,8};
    struct ailig_word_region_v1 r[]={{input,8,1,0},{NULL,0,1,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 p={.initial={0,8,8},.regions=r,.region_count=3,.fuel=64,
        .program_action=99,.step=step};
    struct ailig_region_v1 out={0};
    program[0]=INS(16,0,1,0,0,1);
    program[1]=INS(24,0,0,0,2,0x10);
    program[2]=INS(14,0,2,0,0,0);
    reset_provider(0);
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    if (got.status || got.value!=8 || out.bytes!=8 || out.generation!=1 || active!=1 ||
        memcmp(out.base,input,8)) return 216;
    p.initial[1]=16;program[1]=INS(14,0,1,0,0,0);
    got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    uint8_t expected[16]={1,2,3,4,5,6,7,8};
    if (got.status || got.value!=16 || out.bytes!=16 || out.generation!=2 || active!=1 ||
        memcmp(out.base,expected,16)) return 217;
    /* Every possible complete overlapping copy within a 16-byte region. */
    program[0]=INS(24,0,0,1,2,0x11);program[1]=INS(14,0,2,0,0,0);
    for (unsigned from=0;from<=16;from++) for (unsigned to=0;to<=16;to++)
        for (unsigned n=0;n<=16-from && n<=16-to;n++) {
            for (size_t j=0;j<16;j++) expected[j]=(uint8_t)(j+33);
            memcpy(out.base,expected,16);memmove(expected+to,expected+from,n);
            p.initial[0]=from;p.initial[1]=to;p.initial[2]=n;
            got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
            if (got.status || got.value!=n || memcmp(out.base,expected,16) ||
                out.generation!=2 || active!=1) return 218;
        }
    memcpy(expected,out.base,16);
    struct ailig_region_v1 saved=out;
    p.initial[0]=0;p.initial[1]=15;p.initial[2]=2;
    got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    if (got.status!=2 || memcmp(&out,&saved,sizeof out) || memcmp(out.base,expected,16)) return 219;
    p.initial[1]=8;p.initial[2]=8;p.fuel=8;
    got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    if (got.status!=1 || memcmp(out.base,expected,16) || memcmp(&out,&saved,sizeof out)) return 220;
    /* Alias of incoming owner with a fixed grant must fail before adoption. */
    p.fuel=64;r[0]=(struct ailig_word_region_v1){out.base,16,1,0};calls=0;
    got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    if (got.status!=2 || calls || memcmp(&out,&saved,sizeof out)) return 221;
    r[0]=(struct ailig_word_region_v1){input,8,1,0};
    out.borrowed=1;calls=0;got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    if (got.status!=2 || calls || !out.borrowed) return 222;
    out.borrowed=0;
    /* An allocation failure retains the prior live owner and cleans others. */
    p.initial[1]=32;program[0]=INS(16,0,2,0,0,2);
    program[1]=INS(16,0,1,0,0,1);program[2]=INS(14,0,1,0,0,0);
    fail_at=allocations+2;got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    if (got.status!=3 || active!=1 || memcmp(&out,&saved,sizeof out) || memcmp(out.base,expected,16)) return 223;
    fail_at=0;
    program[0]=INS(16,0,0,0,0,1);program[1]=INS(14,0,0,0,0,0);
    got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    if (got.status || out.base || out.bytes || out.generation!=3 || active) return 224;
    p.initial[1]=8;program[0]=INS(16,0,1,0,0,1);program[1]=INS(14,0,1,0,0,0);
    got=ailig_word_machine_v5(&p,6,resize_provider,&out,1);
    if (got.status || out.generation!=4 || out.bytes!=8 ||
        ailig_region_resize_v1(&out,0,0,resize_provider) || active) return 225;
    /* Older versions reject owned byte grants and opcode 24. */
    out=(struct ailig_region_v1){0};
    if (ailig_word_machine_v4(&p,6,resize_provider,&out,1).status!=2 || active) return 226;
    long page=sysconf(_SC_PAGESIZE);
    if (page<=0) return 227;
    uint8_t *mem=mmap(NULL,(size_t)page*2,PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);
    if (mem==MAP_FAILED || mprotect(mem+page,(size_t)page,PROT_NONE)) return 227;
    uint8_t *end=mem+page-8;memcpy(end,input,8);
    struct ailig_word_region_v1 fixed[]={{end,8,1,0},{expected,16,1,1},{NULL,0,1,1}};
    p=(struct ailig_word_plan_v1){.initial={0,8,8},.regions=fixed,.region_count=3,.fuel=10,
        .program_action=99,.step=step};
    program[0]=INS(24,0,0,1,2,0x10);program[1]=INS(14,0,2,0,0,0);
    got=ailig_word_machine_v5(&p,4,resize_provider,&out,2);
    if (got.status || memcmp(expected+8,input,8)) return 228;
    uint8_t snapshot[16];memcpy(snapshot,expected,16);p.initial[2]=9;p.fuel=64;
    got=ailig_word_machine_v5(&p,4,resize_provider,&out,2);
    if (got.status!=2 || memcmp(snapshot,expected,16)) return 229;
    if (munmap(mem,(size_t)page*2)) return 230;
    return 0;
}

static int byte_equality_oracles(void) {
    uint8_t a[]={1,2,0,4,5},b[]={9,2,0,4,8};
    struct ailig_word_region_v1 grants[]={{a,sizeof a,1,0},{b,sizeof b,1,0},{NULL,0,1,1}};
    struct ailig_region_v1 owners[3]={{0}};
    struct ailig_word_plan_v1 p={.initial={1,1,3},.regions=grants,.region_count=3,
        .fuel=5,.program_action=99,.step=step};
    program[0]=INS(25,3,0,1,2,0x10);program[1]=INS(14,0,3,0,0,0);
    reset_provider(0);
    struct ailig_native_result_v1 g=ailig_word_machine_v6(&p,4,resize_provider,owners);
    if (g.status || g.value!=1 || allocations || active) return 390;
    b[3]=7;
    g=ailig_word_machine_v6(&p,4,resize_provider,owners);
    if (g.status || g.value || allocations || active) return 391;
    p.fuel=4;
    g=ailig_word_machine_v6(&p,4,resize_provider,owners);
    if (g.status!=1 || g.value) return 392;
    p.fuel=20;p.initial[0]=4;
    g=ailig_word_machine_v6(&p,4,resize_provider,owners);
    if (g.status!=2 || g.value) return 393;
    p.initial[0]=p.initial[1]=5;p.initial[2]=0;
    g=ailig_word_machine_v6(&p,4,resize_provider,owners);
    if (g.status || g.value!=1) return 394;
    p.initial[0]=6;
    g=ailig_word_machine_v6(&p,4,resize_provider,owners);
    if (g.status!=2 || g.value) return 395;
    p.initial[0]=p.initial[1]=0;p.initial[2]=5;
    program[0]=INS(25,3,0,1,2,0);
    g=ailig_word_machine_v6(&p,4,resize_provider,owners);
    if (g.status || g.value!=1) return 396;
    program[0]=INS(25,3,0,1,2,0x110);
    g=ailig_word_machine_v6(&p,4,resize_provider,owners);
    if (g.status!=2 || g.value) return 397;
    program[0]=INS(25,3,0,1,2,0x10);
    struct ailig_region_v1 prior={0};
    g=ailig_word_machine_v5(&p,4,resize_provider,&prior,2);
    if (g.status!=2 || g.value) return 398;
    if (a[0]!=1 || b[3]!=7 || allocations || active) return 399;
    puts("PASS: V6 exact byte ranges, unequal, overlap, empty, bounds, fuel and old ABI");
    return 0;
}

static int multi_owner_oracles(void) {
    uint8_t input[8]={1,2,3,4,5,6,7,8};
    struct ailig_word_region_v1 r[]={{input,8,1,0},{NULL,0,1,1},{NULL,0,1,1}};
    struct ailig_word_plan_v1 p={.initial={0,8,16},.regions=r,.region_count=3,
        .fuel=64,.program_action=99,.step=step};
    struct ailig_region_v1 owners[3]={{0}};
    program[0]=INS(16,0,1,0,0,1);program[1]=INS(16,0,2,0,0,2);
    program[2]=INS(24,0,0,0,1,0x10);program[3]=INS(24,0,0,1,1,0x21);
    program[4]=INS(14,0,2,0,0,0);
    reset_provider(0);
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&p,6,resize_provider,owners);
    uint8_t expected[16]={0,0,0,0,0,0,0,0,1,2,3,4,5,6,7,8};
    if (got.status || got.value!=16 || active!=2 || owners[1].bytes!=8 ||
        owners[2].bytes!=16 || memcmp(owners[1].base,input,8) ||
        memcmp(owners[2].base,expected,16)) return 285;
    struct ailig_region_v1 saved[3];memcpy(saved,owners,sizeof saved);
    /* All malformed preflights must leave every descriptor untouched. */
    for (unsigned v=0;v<12;v++) {
        memcpy(owners,saved,sizeof saved);r[0]=(struct ailig_word_region_v1){input,8,1,0};
        r[1]=(struct ailig_word_region_v1){NULL,0,1,1};uint64_t mask=6;
        struct ailig_region_v1 *out=owners;
        switch(v) {
        case 0: owners[2].borrowed=1;break;
        case 1: owners[2]=owners[1];break;
        case 2: r[0].base=owners[2].base;break;
        case 3: owners[0].generation=1;break;
        case 4: mask=0;break;
        case 5: mask=8;break;
        case 6: r[1].width=4;break;
        case 7: r[0]=(struct ailig_word_region_v1){owners,1,8,0};break;
        case 8: out=(void *)&p;break;
        case 9: out=(void *)r;break;
        case 10: owners[1]=(struct ailig_region_v1){&owners[2],8,1,0};break;
        case 11: owners[1]=(struct ailig_region_v1){&p,8,1,0};break;
        }
        struct ailig_region_v1 snapshot[3];memcpy(snapshot,owners,sizeof snapshot);
        calls=0;got=ailig_word_machine_v6(&p,mask,resize_provider,out);
        if (got.status!=2 || calls || active!=2 || memcmp(snapshot,owners,sizeof snapshot)) return 286;
    }
    memcpy(owners,saved,sizeof saved);r[0]=(struct ailig_word_region_v1){input,8,1,0};
    r[1]=(struct ailig_word_region_v1){NULL,0,1,1};
    p.initial[1]=32;p.initial[2]=64;fail_at=allocations+2;
    got=ailig_word_machine_v6(&p,6,resize_provider,owners);
    if (got.status!=3 || active!=2 || owners[1].bytes!=32 ||
        owners[1].generation!=2 || memcmp(owners[1].base,input,8) ||
        memcmp(&owners[2],&saved[2],sizeof owners[2])) return 287;
    fail_at=0;p.fuel=1;got=ailig_word_machine_v6(&p,6,resize_provider,owners);
    if (got.status!=1 || active!=2 || owners[1].bytes!=32 || owners[2].bytes!=16) return 288;
    p.fuel=64;program[0]=INS(18,0,1,0,0,1);
    got=ailig_word_machine_v6(&p,6,resize_provider,owners);
    if (got.status!=2 || active!=2 || owners[1].bytes!=32 || owners[2].bytes!=16) return 289;
    program[0]=INS(16,0,0,0,0,1);program[1]=INS(16,0,0,0,0,2);
    program[2]=INS(14,0,0,0,0,0);
    got=ailig_word_machine_v6(&p,6,resize_provider,owners);
    if (got.status || active || owners[1].bytes || owners[2].bytes ||
        owners[1].generation!=3 || owners[2].generation!=2) return 290;
    puts("V6 multiple owners: disjoint preflight, allocation failure, fuel, invalid publication and release passed");
    return 0;
}

/* Exercise the production V6 path without any of the old C effects.
   The fixture supplies only effect results and the canonical byte span. */
static int freestanding_lifetime_oracles(void) {
    const char raw[]="a\r\nbb",normalized[]="a\nbb\n";
    const char doc[]="{\"bodies\":[{},{}]}",strings[]="\0bodies";
    const char bank[]="type_sha256\0type\0name\0kind\0target\0u64\0bool\0reference\0"
        "op\0const.value\0mem.alloc\0mem.free\0bodies\0blocks\0parameters\0operations\0interface\0types";
    const uint32_t nodes[]={0,0,18,5,1,1, 1,1,8,1,0,2, 10,0,7,3,2,3,
                            11,0,2,1,0,4, 14,0,2,1,0,5};
    const unsigned expected[][4]={{2,5,7,12},{4,6,9,14},{1,5,8,13},{3,6,10,15}};
    for (unsigned flags=0;flags<8;flags++) for (unsigned fault=0;fault<9;fault++) {
        uint64_t state[6]={0};
        const int memory_cir=(flags&3)==2;
        size_t length=memory_cir?sizeof doc-1:5;
        struct ailig_region_v1 owners[8]={{0}};
        const struct ailig_word_region_v1 grants[]={{state,6,8,1},{memory_cir?doc:raw,length,1,0},
            {NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1}};
        struct ailig_word_plan_v1 p={.initial={flags,0,1024,[9]=3},.regions=grants,
            .region_count=7,.fuel=8192,.program_action=192,.step=ailig_graph_main};
        reset_provider(0);
        struct ailig_native_result_v1 g;
        if (memory_cir) {
            const struct ailig_word_region_v1 input[]={grants[0],grants[1],grants[2],
                {strings,sizeof strings,1,0},{nodes,15,8,0},grants[5],grants[6],{bank,sizeof bank,1,0}};
            struct ailig_word_plan_v1 first=p;
            first.initial[9]=5;first.regions=input;first.region_count=8;
            g=ailig_word_machine_v6(&first,4,resize_provider,owners);
        } else g=ailig_word_machine_v6(&p,124,resize_provider,owners);
        if (g.status || g.value!=expected[flags&3][0] || state[0]!=1) return 420;
        if (owners[2].bytes!=((flags&1)?0:memory_cir?496:1024)) return 421;
        if (flags&2) {
            if (owners[3].base || owners[4].base) return 422;
        } else {
            const uint32_t *row=owners[4].base;
            if (state[2]!=5 || state[3]!=2 || owners[4].bytes!=24 ||
                memcmp(owners[3].base,"a\0bb\0",6) || row[0] || row[1]!=1 ||
                row[3]!=2 || row[4]!=2) return 423;
        }
        if (ailig_region_resize_v1(&owners[5],19,1,resize_provider)) return 424;
        g=ailig_word_machine_v6(&p,124,resize_provider,owners);
        if (g.status || g.value!=expected[flags&3][1] || owners[4].base ||
            (!(flags&2) && memcmp(owners[3].base,normalized,6))) return 425;
        g=ailig_word_machine_v6(&p,124,resize_provider,owners);
        if (g.status || g.value!=expected[flags&3][2]) return 426;
        if (ailig_region_resize_v1(&owners[6],length+1,1,resize_provider)) return 427;
        char *bytes=owners[6].base;
        memcpy(bytes,memory_cir?doc:(flags&2)?raw:normalized,length+1);
        p.initial[4]=length;
        if (fault==1) bytes[1]^=1;         /* same length, different bytes */
        if (fault==2) bytes[length]=1;          /* no terminator */
        if (fault==3) p.initial[4]=length-1;      /* truncated length */
        if (fault==4) p.initial[5]=1;      /* encoding failure */
        if (fault==5) p.initial[7]=1;      /* nested owner failed */
        if (fault==6) p.initial[3]=(uint64_t)-3;
        if (fault==7) p.initial[0]^=4;     /* changed output request */
        if (fault==8) p.initial[9]=4;      /* cancellation */
        g=ailig_word_machine_v6(&p,124,resize_provider,owners);
        if (!fault && (flags&4)) {
            if (g.status || g.value!=expected[flags&3][3] || owners[6].base) return 428;
            g=ailig_word_machine_v6(&p,124,resize_provider,owners);
        }
        int want=fault==6?-3:(fault==4 || fault==5)?-2:-1;
        uint64_t result=fault?(17|((uint64_t)(uint32_t)want<<32)):16;
        if (g.status || g.value!=result || active || state[0]!=5 || allocations!=releases) return 429;
        for (unsigned i=2;i<7;i++) if (owners[i].base || owners[i].bytes) return 430;
    }
    /* A VM allocation failure returns partial owners. Cancellation must
       work with a fresh fuel budget and no extra allocation. */
    for (unsigned fail=1;fail<=4;fail++) {
        uint64_t state[6]={0};
        struct ailig_region_v1 owners[7]={{0}};
        const struct ailig_word_region_v1 grants[]={{state,6,8,1},{raw,5,1,0},
            {NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1},{NULL,0,1,1}};
        struct ailig_word_plan_v1 p={.initial={0,0,1024,[9]=3},.regions=grants,
            .region_count=7,.fuel=8192,.program_action=192,.step=ailig_graph_main};
        reset_provider(fail);
        if (fail==4) p.fuel=1;
        struct ailig_native_result_v1 g=ailig_word_machine_v6(&p,124,resize_provider,owners);
        if (g.status!=(fail==4?1:3) || (fail<=3 && active!=fail-1)) return 431;
        p.initial[3]=(uint64_t)-2;p.initial[9]=4;p.fuel=64;
        g=ailig_word_machine_v6(&p,124,resize_provider,owners);
        if (g.status || g.value!=(17|((uint64_t)(uint32_t)-2<<32)) || active) return 432;
    }
    puts("PASS: 72 source/CIR lifetime cases plus 4 allocation and fuel failures");
    return 0;
}

static int canonical_order_oracles(void) {
    /* Prefixes and ties across an odd number of runs. Check the entire
       permutation independently, including positions of empty keys. */
    enum { N=1025 };
    uint64_t keys[N][3];
    char bytes[N][16];
    unsigned seen[N]={0};
    for (unsigned i=0;i<N;i++) {
        unsigned len=i%11;
        memset(bytes[i],'a',len);
        if (len) bytes[i][len-1]=(char)('a'+(i*7)%5);
        bytes[i][len]=0;
        keys[i][0]=sizeof bytes[i]*i+((uint64_t)len<<32);
        keys[i][1]=i;
        keys[i][2]=UINT64_MAX;
    }
    const struct ailig_word_region_v1 grants[]={{bytes,sizeof bytes,1,0},
        {keys,3*N,8,1},{NULL,0,8,1}};
    const struct ailig_word_plan_v1 plan={.initial={N},.regions=grants,.region_count=3,
        .fuel=128+2048*N+512*sizeof bytes,.program_action=266,.step=ailig_graph_main};
    struct ailig_region_v1 scratch={0};
    reset_provider(1);
    struct ailig_native_result_v1 g=ailig_word_machine_v3(&plan,4,resize_provider,&scratch,2);
    if (g.status!=3 || active || scratch.base || keys[0][2]!=UINT64_MAX) return 446;
    uint64_t saved=keys[N-1][0];
    keys[N-1][0]=sizeof bytes+(UINT64_C(1)<<32);
    g=ailig_word_machine_v3(&plan,4,resize_provider,&scratch,2);
    if (g.status || g.value || active || scratch.base || keys[0][2]!=UINT64_MAX) return 447;
    keys[N-1][0]=saved;
    g=ailig_word_machine_v3(&plan,4,resize_provider,&scratch,2);
    if (g.status || g.value!=1 || active || scratch.base || releases!=2) return 448;
    unsigned last=0,unique=0;
    for (unsigned i=0;i<N;i++) {
        unsigned j=(uint32_t)keys[i][2];
        if (j>=N || seen[j]++) return 449;
        int cmp=i?strcmp(bytes[last],bytes[j]):-1;
        if (cmp>0 || (!cmp && last>=j)) return 450;
        unsigned action=!cmp || !bytes[j][0] ? 0 : unique ? 2 : 1;
        if (keys[i][2]>>32!=action) return 451;
        if (action) unique++;
        last=j;
    }
    puts("PASS: 1025 ordered keys, prefix, empty, stable ties, invalid span, failed allocation and retry");
    return 0;
}

static int packed_interface_oracles(void) {
    /* All hashes share 63 digits. Sorting must inspect the very last
       digit, retain the first occurrence and copy the complete slice. */
    const char *keys="9270138465";
    for (unsigned duplicate=0;duplicate<=1;duplicate++) {
        char arena[1024],expected[1024]="[",entry[10][96]={{0}};
        uint64_t offsets[11]={0},order[10];
        for (unsigned i=0;i<10;i++) {
            unsigned key=(unsigned)(keys[i]-'0') % (duplicate ? 4u : 10u);
            int n=snprintf(arena+offsets[i],sizeof arena-offsets[i],"{%u:\"%064u\"}",i,key);
            if (n!=70) return 438;
            if (!entry[key][0]) strcpy(entry[key],arena+offsets[i]);
            offsets[i+1]=offsets[i]+n;
        }
        for (unsigned i=0;i<(duplicate?4u:10u);i++) {
            if (i) strcat(expected,",");
            strcat(expected,entry[i]);
        }
        const struct ailig_word_region_v1 grants[]={{arena,offsets[10],1,0},
            {NULL,0,1,1},{offsets,11,8,0},{order,10,8,1}};
        const struct ailig_word_plan_v1 plan={.initial={1},.regions=grants,.region_count=4,
            .fuel=65536+sizeof arena,.program_action=265,.step=ailig_graph_main};
        struct ailig_region_v1 owner={0};
        reset_provider(2);
        if (ailig_region_resize_v1(&owner,2,1,resize_provider)) return 439;
        strcpy(owner.base,"[");
        struct ailig_region_v1 before=owner;
        offsets[4]=offsets[3];
        struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,2,resize_provider,&owner,1);
        if (r.status || r.value || allocations!=1 || memcmp(&owner,&before,sizeof owner)) return 440;
        offsets[4]=280;
        r=ailig_word_machine_v5(&plan,2,resize_provider,&owner,1);
        if (r.status!=3 || memcmp(&owner,&before,sizeof owner) || strcmp(owner.base,"[")) return 441;
        r=ailig_word_machine_v5(&plan,2,resize_provider,&owner,1);
        if (r.status || r.value!=strlen(expected)+1 || strcmp(owner.base,expected) ||
            owner.generation!=before.generation+1 || allocations!=3 || peak!=1) return 442;
        if (ailig_region_resize_v1(&owner,0,0,resize_provider) || active) return 443;
    }
    puts("PASS: packed interface order, duplicates, invalid offsets, failed growth and retry");
    return 0;
}

static int fragment_oracles(void) {
    static const char *const fragments[]={
        "],\"entrypoints\":[",
        "\"main\"",
        "],\"interface\":",
        ",\"read_only\":true,\"schema\":\"ailig.structured-linked-module/0.3\"}",
        ",\"read_only\":true,\"schema\":\"ailig.structured-memory-module/0.4\",\"statics\":[]}",
        "{\"profile\":\"pure\",\"read_only\":true,\"schema\":\"ailig.language-type-descriptor/0.3\",\"type\":",
        "{\"profile\":\"freestanding\",\"read_only\":true,\"schema\":\"ailig.language-type-descriptor/0.3\",\"type\":",
        ",\"profile\":\"pure\",\"read_only\":true,\"schema\":\"ailig.typed-module-interface/0.3\",\"types\":[",
        ",\"profile\":\"freestanding\",\"read_only\":true,\"schema\":\"ailig.typed-module-interface/0.3\",\"types\":[",
        "]}",
        ",\"entry_block\":\"entry\",\"function\":\"",
        "main",
        "\",\"interface\":",
        ",\"read_only\":true,\"schema\":\"ailig.structured-memory-function-body/0.4\"}",
        ",\"read_only\":true,\"schema\":\"ailig.structured-function-body/0.3\"}",
    };
    for (unsigned i=0;i<=15;i++) {
        char bytes[144]="X";
        size_t n=i<15?strlen(fragments[i]):0;
        struct ailig_word_region_v1 grants[]={{NULL,0,1,0},{bytes,n+1,1,1}};
        const struct ailig_word_plan_v1 p={.initial={1,i,0,8,0},.regions=grants,
            .region_count=2,.fuel=4096,.program_action=135,.step=ailig_graph_main};
        struct ailig_native_result_v1 r=ailig_word_machine_fixed(&p);
        if (r.status || r.value || strcmp(bytes,"X")) return 444;
        if (i==15) break;
        grants[1].count++;
        r=ailig_word_machine_fixed(&p);
        if (r.status || r.value!=n+2 || *bytes!='X' || strcmp(bytes+1,fragments[i])) return 445;
    }
    puts("PASS: 15 fragments at exact capacity and one byte short, unknown ID rejected");
    return 0;
}

static int seal_range_oracles(void) {
    static const char *keys[]={"linked_sha256","memory_module_sha256","type_sha256",
                              "module_sha256","body_sha256"};
    char hex[65],expected[128],out[128];
    memset(hex,'d',64);hex[64]=0;
    for (unsigned field=0;field<5;field++) {
        int len=snprintf(expected,sizeof expected,"raw{0,\"%s\":\"%s\"}",keys[field],hex);
        if (len<0 || (size_t)len>=sizeof expected) return 433;
        struct ailig_word_region_v1 grants[]={{hex,64,1,0},{out,(size_t)len,1,1}};
        struct ailig_word_plan_v1 p={.initial={6,5,64,2+field,0},.regions=grants,
            .region_count=2,.fuel=1100,.program_action=135,.step=ailig_graph_main};
        strcpy(out,"raw{0}");
        struct ailig_native_result_v1 g=ailig_word_machine_fixed(&p);
        if (g.status || g.value || strcmp(out,"raw{0}")) return 434;
        grants[1].count++;
        g=ailig_word_machine_fixed(&p);
        if (g.status || g.value!=(uint64_t)len+1 || strcmp(out,expected)) return 435;
    }
    /* Neither a mode nor a flag can turn a fixed output span into an owner. */
    struct ailig_word_region_v1 fixed[]={{NULL,0,1,0},{out,sizeof out,1,1}};
    struct ailig_word_plan_v1 discard={.initial={6,0,0,7,0},.regions=fixed,
        .region_count=2,.fuel=32,.program_action=135,.step=ailig_graph_main};
    strcpy(out,"raw{0}");
    struct ailig_native_result_v1 g=ailig_word_machine_fixed(&discard);
    if (g.status || g.value || strcmp(out,"raw{0}")) return 436;
    discard.initial[4]=1;
    g=ailig_word_machine_fixed(&discard);
    if (!g.status || strcmp(out,"raw{0}")) return 437;
    puts("PASS: five canonical keys at exact capacity and one byte short");
    return 0;
}

static int output_edit_oracles(void) {
    struct ailig_region_v1 out={0};
    const char text[]="abcd";
    struct ailig_word_region_v1 grants[]={{text,4,1,0},{NULL,0,1,1}};
    struct ailig_word_plan_v1 plan={.initial={0,0,4,1,1},.regions=grants,.region_count=2,
        .fuel=1024,.program_action=135,.step=ailig_graph_main};
    reset_provider(0);
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,2,resize_provider,&out,1);
    if (got.status || got.value!=5 || out.bytes!=257 || strcmp(out.base,"abcd")) return 231;
    grants[0]=(struct ailig_word_region_v1){"XY",2,1,0};plan.initial[0]=4;plan.initial[1]=2;plan.initial[2]=2;
    got=ailig_word_machine_v5(&plan,2,resize_provider,&out,1);
    if (got.status || got.value!=7 || out.generation!=1 || strcmp(out.base,"abXYcd")) return 232;
    /* Reservation grows without modifying the committed bytes. */
    grants[0]=(struct ailig_word_region_v1){NULL,0,1,0};plan.initial[0]=6;plan.initial[1]=6;plan.initial[2]=300;plan.initial[3]=0;
    got=ailig_word_machine_v5(&plan,2,resize_provider,&out,1);
    if (got.status || got.value!=307 || out.bytes!=307 || out.generation!=2 || strcmp(out.base,"abXYcd")) return 233;
    if (ailig_region_resize_v1(&out,0,0,resize_provider) || active) return 234;
    char fixed[8]="abcd";
    struct ailig_word_region_v1 borrowed[]={{"XY",2,1,0},{fixed,sizeof fixed,1,1},{NULL,0,1,1}};
    plan=(struct ailig_word_plan_v1){.initial={4,2,2,1,0},.regions=borrowed,.region_count=3,.fuel=1024,
        .program_action=135,.step=ailig_graph_main};out=(struct ailig_region_v1){0};
    got=ailig_word_machine_v5(&plan,4,resize_provider,&out,2);
    if (got.status || got.value!=7 || strcmp(fixed,"abXYcd")) return 235;
    plan.initial[0]=6;plan.initial[1]=2;
    got=ailig_word_machine_v5(&plan,4,resize_provider,&out,2);
    if (got.status || got.value || strcmp(fixed,"abXYcd")) return 236;
    return 0;
}
static int json_text_arena_oracles(void) {
    /* A minimal root and one quoted child, packed independently of the
       compiler's C node layout. The original source stays immutable. */
    const char src[]="[\"abc\"]";
    uint32_t nodes[]={0,0,7,2,1,1, 1,2,5,1,0,2};
    char strings[8]={0};
    struct ailig_word_region_v1 grants[]={{src,7,1,0},{nodes,12,4,0},{strings,7,1,1},{NULL,0,1,1}};
    struct ailig_word_plan_v1 plan={.initial={2,7,0},.regions=grants,.region_count=4,
        .fuel=1024,.program_action=136,.step=ailig_graph_main};
    struct ailig_region_v1 out={0};
    reset_provider(0);
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,resize_provider,&out,3);
    const char expected[7]={'[','"','a','b','c',0,']'};
    if (got.status || got.value!=1 || memcmp(strings,expected,7) || strcmp(src,"[\"abc\"]") || active) return 237;
    /* Each invariant independently corrupted. */
    const unsigned fields[]={6,7,8,9,11}, bad[]={7,3,0,2,1};
    for (unsigned i=0;i<sizeof fields/sizeof *fields;i++) {
        unsigned saved=nodes[fields[i]];nodes[fields[i]]=bad[i];
        got=ailig_word_machine_v5(&plan,8,resize_provider,&out,3);nodes[fields[i]]=saved;
        if (got.status || got.value) return 238;
    }
    grants[2]=(struct ailig_word_region_v1){NULL,0,1,1};plan.initial[2]=1;plan.region_count=3;
    got=ailig_word_machine_v5(&plan,4,resize_provider,&out,2);
    if (got.status || got.value!=1 || out.bytes!=7 || memcmp(out.base,expected,7) ||
        ailig_region_resize_v1(&out,0,0,resize_provider) || active) return 239;
    out=(struct ailig_region_v1){0};reset_provider(1);
    got=ailig_word_machine_v5(&plan,4,resize_provider,&out,2);
    if (got.status!=3 || out.base || active) return 240;
    reset_provider(0);
    return 0;
}
static int source_projection_oracles(void) {
    /* An independent, intentionally unaligned descriptor and a complete
       two-field projection; the ABI offsets are not inferred from C structs. */
    const char signature[]="export fn main(arg:record<a:u8,b:u64>) -> record<c:u16,d:u8>";
    uint8_t raw[1498]={0};uint8_t *desc=raw+1;raw[0]=raw[1497]=0xa5;
    const struct ailig_word_region_v1 sig[]={{signature,sizeof signature-1,1,0},{desc,1496,1,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 plan={.initial={64,128,812,800,1484,84},
        .regions=sig,.region_count=3,.fuel=8192,.program_action=137,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value!=1 || strcmp((char*)desc+64,"arg") ||
        strcmp((char*)desc+128,"a") || strcmp((char*)desc+160,"u8") ||
        strcmp((char*)desc+212,"b") || strcmp((char*)desc+844,"u16") ||
        desc[800]!=2 || desc[1484]!=2 || raw[0]!=0xa5 || raw[1497]!=0xa5) return 241;
    char text[]="ailig 0.4\nmodule native.copy\nprofile freestanding\nunused\nunused\n    let x:u8 = record.get a arg\n    let y:u64 = record.get b arg\n    let res:record<c:u16,d:u8> = record.make y x\n";
    uint32_t rows[24]={0};unsigned count=0,start=0;
    for (unsigned i=0;i<sizeof text-1;i++) if (text[i]=='\n') {
        rows[count*3]=start;rows[count*3+1]=i-start;start=i+1;count++;text[i]=0;
    }
    struct ailig_word_region_v1 values[]={{text,sizeof text-1,1,0},{rows,24,4,0},{desc,1496,1,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.initial={count},.regions=values,.region_count=4,
        .fuel=8192,.program_action=138,.step=ailig_graph_main};
    got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value!=1 || strcmp((char*)desc,"native.copy") ||
        strcmp((char*)desc+168,"x") || strcmp((char*)desc+252,"y") ||
        strcmp((char*)desc+96,"res") || strcmp((char*)desc+852,"y") ||
        strcmp((char*)desc+936,"x") || raw[0]!=0xa5 || raw[1497]!=0xa5) return 242;
    desc[1484]=3;got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 243;
    desc[1484]=9;got=ailig_word_machine_v4(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 244;
    const char *entry[]={
        "block entry = [{\"name\":\"buffer\",\"type\":\"span\"},{\"name\":\"index\",\"type\":\"u64\"},{\"name\":\"value\",\"type\":\"u64\"}]",
        "block entry = [{\"name\":\"cell\",\"type\":\"ref\"},{\"name\":\"value\",\"type\":\"u32\"}]",
        "block entry = [{\"name\":\"cell\",\"type\":\"ref\"},{\"name\":\"value\",\"type\":\"u8\"}]",
        "block entry = [{\"name\":\"n\",\"type\":\"u64\"},{\"name\":\"x\",\"type\":\"u64\"}]",
        "block entry = [{\"name\":\"cell\",\"type\":\"ref\"}]",
        "block entry = [{\"name\":\"cell\",\"type\":\"ref\"},{\"name\":\"v\",\"type\":\"u16\"}]"};
    const unsigned tags[]={5,2,2,1},widths[]={8,4,1,8};
    uint8_t memory[204];
    struct ailig_word_region_v1 grants[]={{NULL,0,1,0},{memory,sizeof memory,1,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.initial={0,192,196,200},.regions=grants,.region_count=3,
        .fuel=8192,.program_action=139,.step=ailig_graph_main};
    for (unsigned i=0;i<6;i++) {
        memset(memory,0,sizeof memory);grants[0].base=entry[i];grants[0].count=strlen(entry[i]);
        got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
        if (i<4 ? (got.status || got.value!=1 || memory[192]!=tags[i] ||
            memory[196]!=widths[i] || memory[200]!=(i==0) || !memory[0] || !memory[64]) :
            (!got.status && got.value)) return 245;
    }
    const uint32_t kinds[]={0,1,2,7,8,10,10,13,14,15};
    uint32_t schedule[30];
    for (unsigned i=0;i<10;i++) {schedule[3*i]=i*7;schedule[3*i+1]=6;schedule[3*i+2]=kinds[i];}
    struct ailig_word_region_v1 requests[]={{schedule,30,4,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.initial={10},.regions=requests,.region_count=2,
        .fuel=1024,.program_action=140,.step=ailig_graph_main};
    got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value!=3 || schedule[17]!=10 || schedule[20]!=266 ||
        schedule[23]!=13 || schedule[26] || schedule[29] || schedule[18]!=42) return 246;
    for (unsigned i=0;i<10;i++) schedule[3*i+2]=kinds[i];
    schedule[23]=11;got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value) return 247;
    return 0;
}
static int compact_descriptor_oracles(void) {
    /* root span 7, three children with spans 2, 3, 1. No C node layout. */
    uint64_t nodes[21]={0};
    nodes[1]=7ull<<32;nodes[2]=3;
    nodes[4]=2ull<<32;nodes[10]=3ull<<32;nodes[19]=1ull<<32;
    const uint64_t indices[]={2,4,7,0};
    struct ailig_word_region_v1 index[]={{nodes,21,8,0},{NULL,0,4,1}};
    struct ailig_word_plan_v1 plan={.regions=index,.region_count=2,.fuel=1024,
        .program_action=141,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    for (unsigned i=0;i<4;i++) {
        plan.initial[0]=i;
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
        if (got.status || got.value!=indices[i]) return 248;
    }
    nodes[4]=8ull<<32;plan.initial[0]=1;
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value) return 249;
    const char *buffers[]={
        "type buf = {\"element\":{\"kind\":\"primitive\",\"name\":\"u8\"},\"length\":1}",
        "type buf = {\"element\":{\"name\":\"u64\"},\"length\":2147483647}",
        "type buf = {\"length\":0}", "type buf = {\"length\":2147483648}",
        "type buf = {\"length\":2,\"length\":3}", "type buf = {\"length\":}"};
    uint8_t metadata[10]={0};metadata[0]=metadata[9]=0x5a;
    struct ailig_word_region_v1 grants[]={{NULL,0,1,0},{metadata+1,8,1,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.initial={0,4},.regions=grants,.region_count=3,
        .fuel=8192,.program_action=142,.step=ailig_graph_main};
    for (unsigned i=0;i<6;i++) {
        grants[0].base=buffers[i];grants[0].count=strlen(buffers[i]);
        got=ailig_word_machine_v4(&plan,4,resize_provider,&unused,2);
        uint32_t length;memcpy(&length,metadata+5,4);
        if (i<2 ? (got.status || got.value!=1 || metadata[1]!=(i==0) ||
            length!=(i==0?1u:2147483647u)) : (got.status || got.value)) return 250;
        if (metadata[0]!=0x5a || metadata[9]!=0x5a) return 251;
    }
    uint8_t storage[1498]={0};uint8_t *d=storage+1;storage[0]=storage[1497]=0x5a;
    const unsigned fields[]={128,212,812,896};
    const char *names[]={"a","b","c","d"},*types[]={"u8","u64","u64","u8"},*values[]={"x","y","y","x"};
    for (unsigned i=0;i<4;i++) {
        strcpy((char*)d+fields[i],names[i]);strcpy((char*)d+fields[i]+32,types[i]);strcpy((char*)d+fields[i]+40,values[i]);
    }
    strcpy((char*)d+96,"res");d[800]=d[1484]=2;
    const struct ailig_word_region_v1 record[]={{d,1496,1,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.initial={128},.regions=record,.region_count=2,
        .fuel=65536,.program_action=143,.step=ailig_graph_main};
    got=ailig_word_machine_v4(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value!=1 || d[200]!=1 || d[284]!=8 || d[288]!=8 ||
        d[804]!=16 || d[808]!=8) return 252;
    plan.initial[0]=812;got=ailig_word_machine_v4(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value!=1 || d[884]!=8 || d[892]!=1 || d[972]!=8 ||
        d[1488]!=16 || d[1492]!=8 || storage[0]!=0x5a || storage[1497]!=0x5a) return 253;
    strcpy((char*)d+844,"u16");got=ailig_word_machine_v4(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value) return 254;
    strcpy((char*)d+844,"u64");d[852]='z';got=ailig_word_machine_v4(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value) return 254;
    d[252]='x';plan.initial[0]=128;
    got=ailig_word_machine_v4(&plan,2,resize_provider,&unused,1);
    if (got.status || got.value) return 255;
    const char *names_to_check[]={"native.copy","native-copy","name_1","1name","","a/b","A"};
    struct ailig_word_region_v1 name_grants[]={{NULL,0,1,0},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.regions=name_grants,.region_count=2,
        .fuel=1024,.program_action=144,.step=ailig_graph_main};
    for (unsigned mode=0;mode<2;mode++) for (unsigned i=0;i<7;i++) {
        name_grants[0].base=names_to_check[i];name_grants[0].count=strlen(names_to_check[i]);
        plan.initial[0]=mode;
        unsigned expect=i==2 || (!mode && i<2);
        got=ailig_word_machine_v3(&plan,2,resize_provider,&unused,1);
        if (got.status || got.value!=expect) return 255;
    }
    return 0;
}
static int format_oracles(void) {
    struct ailig_region_v1 unused={0};
    char target[513],expected[513];
    const unsigned banks[]={471,511,727},caps[]={129,513,129},ids[]={38,256,45};
    struct ailig_word_region_v1 grants[]={{target,0,1,1},{NULL,0,4,1}};
    struct ailig_word_plan_v1 plan={.regions=grants,.region_count=2,
        .fuel=16384,.program_action=146,.step=ailig_graph_main};
    for (unsigned b=0;b<3;b++) for (unsigned id=0;id<ids[b];id++) {
        unsigned n=0;
        for (unsigned w=0;w<(caps[b]-1)/8;w++) {
            uint64_t part=ailig_module_main(banks[b],id,w);
            unsigned j=0;
            for (;j<8;j++) {unsigned byte=(part>>(8*j))&255;if (!byte) break;expected[n++]=(char)byte;}
            if (j!=8) break;
        }
        expected[n]=0;grants[0].count=caps[b];plan.initial[0]=banks[b];plan.initial[1]=id;
        memset(target,0x5a,sizeof target);
        struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,2,resize_provider,&unused,1);
        if (got.status || got.value!=(n?n+1:0) || (n && memcmp(target,expected,n+1))) return 248;
    }
    const uint64_t values[]={0,1,9,10,255,99999999,100000000,UINT32_MAX,UINT64_C(4294967296),UINT64_MAX};
    plan=(struct ailig_word_plan_v1){.regions=grants,.region_count=2,.fuel=1024,
        .program_action=148,.step=ailig_graph_main};grants[0].count=24;
    for (unsigned b=10;b<=16;b+=6) for (unsigned width=0;width<=8;width+=4) for (unsigned i=0;i<10;i++) {
        plan.initial[0]=values[i];plan.initial[1]=b;plan.initial[2]=width;
        int n=snprintf(expected,sizeof expected,b==10?"%0*llu":"%0*llx",(int)width,(unsigned long long)values[i]);
        struct ailig_native_result_v1 got=ailig_word_machine_v4(&plan,2,resize_provider,&unused,1);
        if (got.status || got.value!=(uint64_t)n+1 || memcmp(target,expected,(size_t)n)) return 249;
    }
    const char fmt[]="ab%08u:%%:%.*s:%llx!";
    uint64_t schedule[64]={0};
    struct ailig_word_region_v1 requests[]={{fmt,sizeof fmt-1,1,0},{schedule,64,8,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.regions=requests,.region_count=3,.fuel=8192,
        .program_action=145,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value!=28 || schedule[0] || schedule[1] || schedule[2]!=2 ||
        ((schedule[3]>>8)&255)!=4 || schedule[6] || schedule[7]!=6 || schedule[8]!=1 ||
        ((schedule[9]>>8)&255)!=1 || ((schedule[15]>>8)&255)!=3 ||
        ((schedule[21]>>8)&255)!=5 || schedule[24] || schedule[26]!=1) return 250;
    requests[0]=(struct ailig_word_region_v1){"bad%",4,1,0};
    got=ailig_word_machine_v3(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value) return 251;
    requests[0]=(struct ailig_word_region_v1){"%q",2,1,0};
    got=ailig_word_machine_v3(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value) return 252;
    const char piece[]="abc";
    struct ailig_word_region_v1 append[]={{piece,3,1,0},{target,0,1,1},{NULL,0,1,1}};
    plan=(struct ailig_word_plan_v1){.initial={2},.regions=append,.region_count=3,.fuel=1024,
        .program_action=149,.step=ailig_graph_main};
    for (unsigned cap=0;cap<=8;cap++) {
        memset(target,0x5a,sizeof target);append[1].count=cap;
        got=ailig_word_machine_v5(&plan,4,resize_provider,&unused,2);
        unsigned copy=cap>3?cap-3:0;if (copy>3) copy=3;
        if (got.status || got.value!=6 || memcmp(target+2,piece,copy) ||
            target[0]!=0x5a || target[1]!=0x5a || target[2+copy]!=0x5a) return 253;
    }
    plan.initial[0]=INT32_MAX;
    got=ailig_word_machine_v5(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value) return 254;
    uint64_t lengths[]={8,3,2},spans[6]={0};
    struct ailig_word_region_v1 bind[]={{lengths,3,8,0},{spans,6,8,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.regions=bind,.region_count=3,.fuel=1024,
        .program_action=152,.step=ailig_graph_main};
    got=ailig_word_machine_v3(&plan,4,resize_provider,&unused,2);
    const uint64_t packed[]={0,8,8,3,11,2};
    if (got.status || got.value!=14 || memcmp(spans,packed,sizeof packed)) return 257;
    lengths[1]=UINT64_MAX;
    got=ailig_word_machine_v3(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value) return 258;
    memcpy(spans,packed,sizeof packed);
    /* Restore the schedule after the negative format tests. */
    requests[0]=(struct ailig_word_region_v1){fmt,sizeof fmt-1,1,0};
    plan=(struct ailig_word_plan_v1){.regions=requests,.region_count=3,.fuel=8192,
        .program_action=145,.step=ailig_graph_main};
    got=ailig_word_machine_v3(&plan,4,resize_provider,&unused,2);
    if (got.status || got.value!=28) return 259;
    const char arena[]="00000012abcff",wanted[]="ab00000012:%:abc:ff!";
    struct ailig_word_region_v1 join[]={{schedule,27,8,0},{fmt,sizeof fmt-1,1,0},
        {arena,sizeof arena-1,1,0},{spans,6,8,0},{target+1,0,1,1},{NULL,0,1,1}};
    plan=(struct ailig_word_plan_v1){.regions=join,.region_count=6,.fuel=8192,
        .program_action=153,.step=ailig_graph_main};
    for (unsigned cap=0;cap<=sizeof wanted+2;cap++) {
        memset(target,0x5a,sizeof target);join[4].count=cap;
        got=ailig_word_machine_v5(&plan,32,resize_provider,&unused,5);
        size_t n=cap?cap-1:0;if (n>sizeof wanted-1) n=sizeof wanted-1;
        if (got.status || got.value!=sizeof wanted || target[0]!=0x5a ||
            (cap && (memcmp(target+1,wanted,n) || target[1+n])) ||
            target[1+n+(cap!=0)]!=0x5a) return 260;
    }
    join[4].count=0;spans[4]=UINT64_MAX;
    got=ailig_word_machine_v5(&plan,32,resize_provider,&unused,5);
    if (got.status || got.value) return 261;
    spans[4]=11;join[3].count=4;
    got=ailig_word_machine_v5(&plan,32,resize_provider,&unused,5);
    if (got.status || got.value) return 262;
    join[3].count=6;join[0].count=26;
    got=ailig_word_machine_v5(&plan,32,resize_provider,&unused,5);
    if (got.status || got.value) return 263;
    /* Independently verify exact typed descriptor consumption. */
    uint64_t tags[]={2,2,1,2},effects[9]={0};
    struct ailig_word_region_v1 typed[]={{schedule,27,8,0},{tags,4,8,0},
        {effects,9,8,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.regions=typed,.region_count=4,.fuel=4096,
        .program_action=155,.step=ailig_graph_main};
    got=ailig_word_machine_v3(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value!=10 || effects[0]!=schedule[3] || effects[1]!=0 ||
        effects[2]!=UINT64_MAX || effects[3]!=schedule[15] || effects[4]!=2 ||
        effects[5]!=1 || effects[6]!=schedule[21] || effects[7]!=3 || effects[8]!=UINT64_MAX) return 264;
    tags[1]=1;
    got=ailig_word_machine_v3(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 265;
    tags[1]=2;typed[1].count=3;
    got=ailig_word_machine_v3(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 266;
    uint64_t extra[]={2,2,1,2,2};
    typed[1]=(struct ailig_word_region_v1){extra,5,8,0};
    got=ailig_word_machine_v3(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 267;

    /* A complete append: existing prefix, exact borrowed capacity,
       insufficient borrowed capacity, malformed tail, resumed owner. */
    join[0].count=27;join[4]=(struct ailig_word_region_v1){target+1,sizeof wanted+3,1,1};
    plan=(struct ailig_word_plan_v1){.initial={3,0},.regions=join,.region_count=6,.fuel=8192,
        .program_action=154,.step=ailig_graph_main};
    memset(target,0x5a,sizeof target);memcpy(target+1,"pre",4);
    got=ailig_word_machine_v5(&plan,32,resize_provider,&unused,5);
    if (got.status || got.value!=sizeof wanted+3 || memcmp(target+1,"pre",3) ||
        strcmp(target+4,wanted) || target[0]!=0x5a || target[sizeof wanted+4]!=0x5a) return 268;
    memset(target,0x5a,sizeof target);memcpy(target+1,"pre",4);
    join[4].count=sizeof wanted+2;
    got=ailig_word_machine_v5(&plan,32,resize_provider,&unused,5);
    if (got.status || got.value || strcmp(target+1,"pre") || target[5]!=0x5a) return 269;
    join[4].count=sizeof wanted+3;spans[4]=UINT64_MAX;
    got=ailig_word_machine_v5(&plan,32,resize_provider,&unused,5);
    if (got.status || got.value || strcmp(target+1,"pre") || target[5]!=0x5a) return 270;
    spans[4]=11;join[4]=(struct ailig_word_region_v1){NULL,0,1,1};
    plan.region_count=5;plan.initial[0]=0;plan.initial[1]=1;unused=(struct ailig_region_v1){0};
    reset_provider(1);
    got=ailig_word_machine_v5(&plan,16,resize_provider,&unused,4);
    if (got.status!=3 || unused.base || active) return 271;
    reset_provider(0);
    got=ailig_word_machine_v5(&plan,16,resize_provider,&unused,4);
    if (got.status || got.value!=sizeof wanted || !unused.base || strcmp(unused.base,wanted)) return 272;
    uint64_t generation=unused.generation;
    plan.initial[0]=sizeof wanted-1;
    got=ailig_word_machine_v5(&plan,16,resize_provider,&unused,4);
    if (got.status || got.value!=2*(sizeof wanted-1)+1 || unused.generation!=generation ||
        memcmp(unused.base,wanted,sizeof wanted-1) ||
        strcmp((char *)unused.base+sizeof wanted-1,wanted)) return 273;
    if (ailig_region_resize_v1(&unused,0,0,resize_provider) || active) return 274;
    return 0;
}
static int record_cir_materialization_oracles(void) {
    uint64_t packed[30]={0};
    const char text[]="\0a\0u64\0";
    packed[1]=10ull<<32;packed[2]=1;
    packed[4]=9ull<<32;packed[5]=2;
    packed[9]=1ull<<32;packed[10]=(1ull<<32)|3;
    packed[16]=5ull<<32;packed[17]=2;
    packed[27]=3ull<<32;packed[28]=(1ull<<32)|5;
    uint8_t target[686]={0};target[0]=target[685]=0x5a;
    struct ailig_word_region_v1 grants[]={{packed,30,8,0},{text,sizeof text,1,0},
        {target+1,684,1,1},{NULL,0,1,1}};
    struct ailig_word_plan_v1 plan={.regions=grants,.region_count=4,.fuel=8192,
        .program_action=150,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value!=1 || strcmp((char*)target+1,"a") ||
        strcmp((char*)target+33,"u64") || target[673]!=1 || target[0]!=0x5a || target[685]!=0x5a) return 248;
    packed[16]=4ull<<32;got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 249;
    packed[16]=5ull<<32;packed[28]=(1ull<<32)|10;got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 250;
    uint64_t operations[147]={0};
    char strings[]="\0x\0res\0x:value\0";
    operations[1]=49ull<<32;operations[2]=2;
    operations[4]=25ull<<32;
    operations[15]=1ull<<32;operations[16]=(1ull<<32)|3;
    operations[79]=23ull<<32;
    operations[90]=3ull<<32;operations[91]=(1ull<<32)|5;
    operations[97]=8ull<<32;operations[98]=1;
    operations[100]=7ull<<32;
    operations[111]=7ull<<32;operations[112]=(1ull<<32)|9;
    uint8_t projection[1498]={0};projection[0]=projection[1497]=0x5a;
    uint8_t *desc=projection+1;desc[800]=desc[1484]=1;
    grants[0]=(struct ailig_word_region_v1){operations,147,8,0};
    grants[1]=(struct ailig_word_region_v1){strings,sizeof strings,1,0};
    grants[2]=(struct ailig_word_region_v1){desc,1496,1,1};
    plan.program_action=151;
    got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value!=1 || strcmp((char*)desc+168,"x") ||
        strcmp((char*)desc+96,"res") || strcmp((char*)desc+852,"x") ||
        projection[0]!=0x5a || projection[1497]!=0x5a) return 251;
    strings[8]='-';got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 252;
    strings[8]=':';operations[79]=22ull<<32;got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 253;
    return 0;
}

static int document_control_oracles(void) {
    for (unsigned want=0;want<2;want++) for (unsigned phase=0;phase<=6;phase++)
        for (int status=-3;status<=2;status++) for (unsigned flags=0;flags<=8;flags++) {
            uint64_t action=0;int result=0;
            if (phase==0 && !status && !flags) action=1;
            if (phase==1) {
                if (status!=1) {action=6;result=status==-2?-2:-1;}
                else if (flags<=7) {
                    if (flags&1) action=3;
                    else if (flags&2) action=4;
                    else if (!flags) action=2;
                    else {action=6;result=-1;}
                }
            }
            if (phase==2) {
                if (status || !want) {action=6;result=status;}
                else action=5;
            }
            if (phase==3 || phase==4 || (phase==5 && want)) {action=6;result=status;}
            struct ailig_word_plan_v1 p={.initial={phase,want,(uint64_t)(int64_t)status,flags},
                .fuel=128,.program_action=191,.step=ailig_graph_main};
            struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
            if (got.status || got.value!=(action|((uint64_t)(uint32_t)result<<32))) return 381;
        }
    /* Independently check all eight established freestanding programs,
       acceptance stages, and exact error propagation. */
    static const unsigned sequences[8][6]={
        {2,5,7,11,0},{4,6,9,11,0},{1,5,8,11,0},{3,6,10,11,0},
        {2,5,7,11,12,0},{4,6,9,11,14,0},{1,5,8,11,13,0},{3,6,10,11,15,0}
    };
    for (unsigned flags=0;flags<8;flags++) {
        unsigned want=flags>>2,accepted=0;
        uint64_t program=ailig_module_main(863,flags,0),remaining=program;
        uint64_t cursor[]={program,0};
        const struct ailig_word_region_v1 grants[]={{cursor,2,8,1}};
        for (unsigned i=0;i<6;i++) {
            unsigned effect=sequences[flags][i];
            struct ailig_word_plan_v1 p={.initial={0,0,0,want},.regions=grants,.region_count=1,
                .fuel=64,.program_action=192,.step=ailig_graph_main};
            struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
            if (got.status || got.value!=(effect?effect:16)) return 382;
            if (!effect) break;
            for(int err=-3;err<0;err++) {
                p.initial[1]=(uint64_t)(int64_t)err;
                got=ailig_word_machine_v1(&p);
                if (got.status || got.value!=(17|((uint64_t)(uint32_t)err<<32))) return 383;
            }
            if (effect==11) accepted=1;
            if (effect>=12) accepted=2;
            remaining>>=8;
            if (cursor[0]!=remaining || cursor[1]!=accepted) return 385;
        }
    }
    for(unsigned want=0;want<2;want++) for(unsigned state=0;state<=3;state++) {
        for(unsigned effect=0;effect<=17;effect++) {
            uint64_t expected=0;
            if(state<=2) {
                if(!effect) expected=state==1+want?16:17|((uint64_t)UINT32_MAX<<32);
                else if(effect<=11 && !state) expected=effect;
                else if(effect>=12 && effect<=15 && state==1 && want) expected=effect;
            }
            uint64_t cursor[]={effect,state};
            const struct ailig_word_region_v1 grants[]={{cursor,2,8,1}};
            const struct ailig_word_plan_v1 p={.initial={0,0,0,want},.regions=grants,.region_count=1,
                .fuel=64,.program_action=192,.step=ailig_graph_main};
            struct ailig_native_result_v1 got=ailig_word_machine_v1(&p);
            if(got.status || got.value!=expected) return 384;
        }
    }
    return 0;
}

static int upper_control_oracles(void) {
    const struct ailig_word_region_v1 grant={NULL,0,4,1};
    for (unsigned mode=0;mode<2;mode++) {
        for (unsigned count=0;count<=128;count++) {
            struct ailig_region_v1 out={0};
            struct ailig_word_plan_v1 plan={.initial={mode,count},.regions=&grant,.region_count=1,
                .fuel=128+64*(uint64_t)count,.program_action=189,.step=ailig_graph_main};
            reset_provider(0);
            struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,1,resize_provider,&out,0);
            size_t n=(count+1)*(mode?2:1),at=0;
            if (got.status || got.value!=n || out.bytes!=4*n || active!=1) return 371;
            const uint32_t *words=out.base;
            if (mode) {
                for (unsigned row=0;row<count;row++) if (words[at++]!=(row*8+2)) return 372;
                if (words[at++]!=3) return 373;
            }
            for (unsigned row=0;row<count;row++) if (words[at++]!=(row*8+4)) return 374;
            if (words[at++]!=5 || at!=n) return 375;
            if (ailig_region_resize_v1(&out,0,0,resize_provider) || active) return 376;
        }
    }
    struct ailig_region_v1 out={0};
    struct ailig_word_plan_v1 plan={.initial={1,3},.regions=&grant,.region_count=1,
        .fuel=512,.program_action=189,.step=ailig_graph_main};
    reset_provider(1);
    if (ailig_word_machine_v3(&plan,1,resize_provider,&out,0).status!=3 ||
        !empty_owner(&out) || active) return 377;
    reset_provider(0);
    plan.initial[0]=2;
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,1,resize_provider,&out,0);
    if (got.status || got.value || allocations || !empty_owner(&out)) return 378;
    plan.initial[0]=0;plan.initial[1]=1048577;
    got=ailig_word_machine_v3(&plan,1,resize_provider,&out,0);
    if (got.status || got.value || allocations || !empty_owner(&out)) return 379;
    for (unsigned want=0;want<2;want++) for(unsigned phase=0;phase<=5;phase++) {
        for (int status=-4;status<=2;status++) {
            uint64_t action=0;int result=0;
            if (phase==0 && status==0) action=1;
            if (phase==1) {
                if (status==1) action=2;
                else {action=5;result=status==0?-1:-2;}
            }
            if (phase==2) {
                if (status || !want) {action=5;result=status;}
                else action=3;
            }
            if (want && phase==3) {
                if (status) {action=5;result=status;}
                else action=4;
            }
            if (want && phase==4) {action=status?6:5;result=status;}
            uint64_t expected=action|((uint64_t)(uint32_t)result<<32);
            plan=(struct ailig_word_plan_v1){.initial={phase,want,(uint64_t)(int64_t)status},
                .fuel=64,.program_action=190,.step=ailig_graph_main};
            got=ailig_word_machine_v1(&plan);
            if (got.status || got.value!=expected) return 380;
        }
    }
    return 0;
}

static int cir_array_oracles(void) {
    uint64_t packed[33]={0}; const char strings[]="\0a\0xyz\0";
    packed[1]=11ull<<32;packed[2]=2;
    packed[4]=5ull<<32;packed[5]=2;packed[9]=1ull<<32;packed[10]=(1ull<<32)|3;
    packed[19]=5ull<<32;packed[20]=2;packed[24]=3ull<<32;packed[25]=(1ull<<32)|5;
    char dest[18];memset(dest,0x5a,sizeof dest);
    struct ailig_word_region_v1 grants[]={{packed,33,8,0},{strings,sizeof strings,1,0},
        {dest+1,16,1,1},{NULL,0,1,1}};
    struct ailig_word_plan_v1 plan={.initial={5,2,8,2},.regions=grants,.region_count=4,.fuel=4096,
        .program_action=156,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value!=3 || strcmp(dest+1,"a") || strcmp(dest+9,"xyz") ||
        dest[0]!=0x5a || dest[17]!=0x5a || dest[3]!=0x5a || dest[13]!=0x5a) return 275;
    packed[25]=(1ull<<32)|10;
    got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value || dest[17]!=0x5a) return 276;
    packed[25]=(1ull<<32)|5;packed[19]=4ull<<32;
    got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 277;
    packed[19]=5ull<<32;plan.initial[3]=1;
    got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 278;

    uint64_t values[2]={0};
    const char raw[]="[12,34]";
    uint64_t numbers[9]={0,3ull<<32,2,1,(1ull<<32)|2,0,4,(1ull<<32)|2,0};
    struct ailig_word_region_v1 num[]={{raw,sizeof raw-1,1,0},{numbers,9,8,0},
        {values,2,8,1},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.initial={3,1},.regions=num,.region_count=4,.fuel=4096,
        .program_action=157,.step=ailig_graph_main};
    got=ailig_word_machine_v3(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value!=1 || values[0]!=12 || values[1]!=34) return 279;
    numbers[6]=7;got=ailig_word_machine_v3(&plan,8,resize_provider,&unused,3);
    if (got.status || got.value) return 280;
    num[1]=(struct ailig_word_region_v1){NULL,0,8,0};num[2].count=1;plan.initial[1]=0;
    const char *samples[]={"0","18446744073709551615","18446744073709551616","4294967295","4294967296","true","false","-1","12x",""};
    const uint64_t expected[]={0,UINT64_MAX,0,UINT32_MAX,0,1,0,0,0,0};
    const unsigned types[]={3,3,3,2,2,1,1,3,3,3},ok[]={1,1,0,1,0,1,1,0,0,0};
    for (unsigned k=0;k<10;k++) {
        num[0]=(struct ailig_word_region_v1){samples[k],strlen(samples[k]),1,0};plan.initial[0]=types[k];
        got=ailig_word_machine_v3(&plan,8,resize_provider,&unused,3);
        if (got.status || got.value!=ok[k] || (ok[k] && values[0]!=expected[k])) return 281;
    }
    char hashes[3][64];memset(hashes[0],'a',64);memset(hashes[1],'b',64);memset(hashes[2],'c',64);
    char key[64];memcpy(key,hashes[1],64);
    struct ailig_word_region_v1 hashgrants[]={{key,64,1,0},{hashes[0],64,1,0},{hashes[1],64,1,0},
        {hashes[2],64,1,0},{NULL,0,4,1}};
    plan=(struct ailig_word_plan_v1){.regions=hashgrants,.region_count=5,.fuel=256,
        .program_action=158,.step=ailig_graph_main};
    for (unsigned k=0;k<3;k++) {
        memcpy(key,hashes[k],64);got=ailig_word_machine_v3(&plan,16,resize_provider,&unused,4);
        if (got.status || got.value!=k+1) return 282;
        key[63]='z';got=ailig_word_machine_v3(&plan,16,resize_provider,&unused,4);
        if (got.status || got.value) return 283;
    }
    memcpy(key,hashes[1],64);hashgrants[2]=(struct ailig_word_region_v1){NULL,0,1,0};
    got=ailig_word_machine_v3(&plan,16,resize_provider,&unused,4);
    if (got.status || got.value) return 284;
    return 0;
}

static int record_lifecycle_oracles(void) {
    /* Independent linear-probe reference across every supported name width.
       Poison the unused slots: successful publication must clear the tail. */
    for (unsigned trial=0;trial<96;trial++) {
        uint8_t dense[8*112],expect[8*112],key[96];uint32_t buckets[16]={0},reference[16]={0};
        memset(dense,0xa5,sizeof dense);memset(expect,0xa5,sizeof expect);
        struct ailig_region_v1 unused={0};
        struct ailig_word_region_v1 grants[]={{dense,sizeof dense,1,1},{buckets,16,4,1},{key,0,1,0},{NULL,0,1,1}};
        struct ailig_word_plan_v1 plan={.regions=grants,.region_count=4,.fuel=8192,.program_action=222,.step=ailig_graph_main};
        for (unsigned i=0;i<9;i++) {
            unsigned n=1+(trial+i*7)%96;uint64_t value=trial*100+i;
            for (unsigned j=0;j<n;j++) key[j]=(uint8_t)(i+j*13);
            grants[2].count=n;plan.initial[0]=i;plan.initial[1]=n;plan.initial[2]=value;
            struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
            if (got.status || got.value!=(i==8?3:1)) {fprintf(stderr,"upsert trial=%u i=%u status=%lu value=%lu\n",trial,i,got.status,got.value);return 285;}
            if (i<8) {
                uint64_t hash=UINT64_C(14695981039346656037);
                for (unsigned j=0;j<n;j++) hash=(hash^key[j])*UINT64_C(1099511628211);
                unsigned pos=hash&15;while(reference[pos]) pos=(pos+1)&15;
                reference[pos]=i+1;uint8_t *slot=expect+112*i;
                memset(slot,0,112);memcpy(slot,&value,8);slot[8]=n;memcpy(slot+9,key,n);
                plan.initial[0]=i+1;
                got=ailig_word_machine_v5(&plan,8,resize_provider,&unused,3);
                if (got.status || got.value!=2) return 286;
            }
            if (memcmp(dense,expect,sizeof dense)||memcmp(buckets,reference,sizeof buckets)) return 287;
        }
    }
    for (unsigned fail=0;fail<=2;fail++) {
        reset_provider(fail);
        uint32_t ids[]={1,4};uint64_t state[2]={0};
        struct ailig_word_region_v1 grants[]={{ids,2,4,0},{NULL,0,1,1},{state,2,8,1},{NULL,0,1,1}};
        struct ailig_region_v1 owners[4]={{0}};
        struct ailig_word_plan_v1 plan={.initial={5,2,0},.regions=grants,.region_count=4,.fuel=1024,.program_action=223,.step=ailig_graph_main};
        struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,10,resize_provider,owners);
        if (fail) {
            if (got.status!=3||state[0]||state[1]) return 288;
            fail_at=0;got=ailig_word_machine_v6(&plan,10,resize_provider,owners);
        }
        if (got.status||got.value!=1||state[0]!=2||state[1]!=2||owners[1].bytes!=24||
            memcmp(owners[3].base,ids,sizeof ids)) return 289;
        grants[0]=(struct ailig_word_region_v1){NULL,0,4,0};plan.initial[1]=5;plan.initial[2]=1;
        got=ailig_word_machine_v6(&plan,10,resize_provider,owners);
        const uint32_t expected[]={0,0,0,2,2,2};
        if (got.status||got.value!=1||state[0]!=2||state[1]!=5||
            memcmp(owners[1].base,expected,sizeof expected)) return 290;
        if (ailig_region_resize_v1(&owners[1],0,0,resize_provider)||
            ailig_region_resize_v1(&owners[3],0,0,resize_provider)||active) return 291;
    }
    reset_provider(1);
    struct ailig_word_region_v1 grant={NULL,0,1,1};
    struct ailig_region_v1 owner={0};
    struct ailig_word_plan_v1 plan={.regions=&grant,.region_count=1,.fuel=128,.program_action=224,.step=ailig_graph_main};
    plan.initial[2]=41;
    for (unsigned i=0;i<41;i++) {
        plan.initial[0]=i;plan.initial[1]=40-i;
        struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,1,resize_provider,&owner,0);
        if (!i) {
            if (got.status!=3||owner.base) return 292;
            fail_at=0;got=ailig_word_machine_v5(&plan,1,resize_provider,&owner,0);
        }
        if (got.status||got.value!=i+1) return 293;
        for (unsigned j=0;j<=i;j++) if (((uint32_t *)owner.base)[j]!=40-j) return 294;
    }
    plan.initial[0]=41;plan.initial[1]=41;
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,1,resize_provider,&owner,0);
    if (got.status||got.value||ailig_region_resize_v1(&owner,0,0,resize_provider)||active) return 295;
    return 0;
}


static int collective_scope_oracles(void) {
    /* Cross-check full materialized slots and the independent FNV
       bucket oracle, retrying each failed owner allocation. */
    for (unsigned trial=1;trial<=32;trial++) for (unsigned mode=0;mode<2;mode++) {
        uint8_t params[32*112]={0},expected[32*112]={0};
        for (unsigned i=0;i<trial;i++) {
            uint8_t *p=params+112*i,*e=expected+112*i;uint64_t type=1+i%3,val=mode?24+8*i:type;
            uint32_t n=1+(i*7+trial)%96;
            memcpy(p,&type,8);memcpy(p+8,&n,4);memcpy(e,&val,8);e[8]=(uint8_t)n;
            for (unsigned j=0;j<n;j++) p[12+j]=e[9+j]=(uint8_t)(i+j*11);
        }
        for (unsigned fail=0;fail<=2;fail++) {
            reset_provider(fail);
            struct ailig_word_region_v1 grants[]={{params,112*trial,1,0},{NULL,0,1,1},{NULL,0,1,1}};
            struct ailig_word_plan_v1 plan={.initial={trial,mode,24},.regions=grants,.region_count=3,
                .fuel=100000,.program_action=225,.step=ailig_graph_main};
            struct ailig_region_v1 owners[3]={{0}};
            struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,6,resize_provider,owners);
            if (fail) {
                if (got.status!=3 || ailig_region_resize_v1(&owners[1],0,0,resize_provider) ||
                    ailig_region_resize_v1(&owners[2],0,0,resize_provider) || active) return 296;
                fail_at=0;got=ailig_word_machine_v6(&plan,6,resize_provider,owners);
            }
            size_t cap=got.value;
            if (got.status||cap<trial||cap>32||owners[1].bytes!=cap*112||
                owners[2].bytes!=cap*8||memcmp(owners[1].base,expected,112*trial)) return 297;
            uint32_t buckets[64]={0};
            for (unsigned i=0;i<trial;i++) {
                const uint8_t *e=expected+112*i;uint64_t h=UINT64_C(14695981039346656037);
                for (unsigned j=0;j<e[8];j++) h=(h^e[9+j])*UINT64_C(1099511628211);
                size_t at=h&(2*cap-1);while(buckets[at]) at=(at+1)&(2*cap-1);buckets[at]=i+1;
            }
            if (memcmp(buckets,owners[2].base,cap*8)||
                ailig_region_resize_v1(&owners[1],0,0,resize_provider)||
                ailig_region_resize_v1(&owners[2],0,0,resize_provider)||active) return 298;
        }
    }
    /* Local predeclaration rejects "param" only with a live "value"
       parameter, and never publishes a duplicate or a partial owner. */
    for (unsigned reserved=0;reserved<2;reserved++) for (unsigned variant=0;variant<3;variant++) {
        uint64_t rows[16]={0},nodes[9]={0};char strings[]=" aparam";
        rows[1]=5;rows[3]=1;rows[9]=6;rows[12]=2;
        nodes[3]=UINT64_C(1)<<32;nodes[4]=3;
        nodes[6]=(uint64_t)(variant==2?1:2)<<32;nodes[7]=variant==2?3:7;
        uint8_t parameter[112]={0};uint32_t pb[8]={0};
        parameter[8]=5;memcpy(parameter+9,"value",5);
        uint64_t h=UINT64_C(14695981039346656037);
        for (unsigned j=0;j<5;j++) h=(h^(uint8_t)"value"[j])*UINT64_C(1099511628211);
        pb[h&7]=1;
        if (variant==0) {strings[2]='b';nodes[7]=3;}
        const int valid=variant==0 || (variant==1 && !reserved);
        for (unsigned fail=0;fail<=2;fail++) {
            reset_provider(fail);
            struct ailig_word_region_v1 grants[]={{rows,16,8,0},{nodes,9,8,0},{strings,sizeof strings,1,0},
                {NULL,0,1,1},{NULL,0,1,1},{parameter,reserved?112:0,1,0},{pb,reserved?8:0,4,0}};
            struct ailig_word_plan_v1 plan={.initial={2},.regions=grants,.region_count=7,
                .fuel=100000,.program_action=226,.step=ailig_graph_main};
            struct ailig_region_v1 owners[7]={{0}};
            struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,24,resize_provider,owners);
            if (fail) {
                if (got.status!=3 || ailig_region_resize_v1(&owners[3],0,0,resize_provider) ||
                    ailig_region_resize_v1(&owners[4],0,0,resize_provider)||active) return 299;
                fail_at=0;got=ailig_word_machine_v6(&plan,24,resize_provider,owners);
            }
            if (got.status||!!got.value!=valid) {fprintf(stderr,"collective local reserved=%u variant=%u status=%lu value=%lu\n",reserved,variant,got.status,got.value);return 300;}
            if (valid) {
                uint8_t *slots=owners[3].base;uint64_t value;memcpy(&value,slots,8);
                if (value!=UINT64_MAX||slots[8]!=1||slots[9]!='a'||
                    slots[120]!=(variant?5:1)||memcmp(slots+121,strings+2,slots[120])) return 301;
            }
            if (ailig_region_resize_v1(&owners[3],0,0,resize_provider)||
                ailig_region_resize_v1(&owners[4],0,0,resize_provider)||active) return 302;
        }
    }
    puts("Collective scopes: 192 parameter and 18 local index allocation/retry cases");
    return 0;
}

int main(int argc,char **argv) {
    if (argc==2) return provider_trap((unsigned)atoi(argv[1]));
    int status=machine();
    if (!status) status=fixed_grants();
    if (!status) status=fixed_rules();
    if (!status) status=dynamic_machine();
    if (!status) status=transfer();
    if (!status) status=prefix_machine();
    if (!status) status=pair_machine();
    if (!status) status=token_materialization();
    if (!status) status=row_materialization();
    if (!status) status=symbol_plans();
    if (!status) status=record_lifecycle_oracles();
    if (!status) status=collective_scope_oracles();
    if (!status) status=semantic_metadata();
    if (!status) status=semantic_events();
    if (!status) status=semantic_schedules();
    if (!status) status=signature_plans();
    if (!status) status=materialization();
    if (!status) status=topology_plans();
    if (!status) status=loan_plans();
    if (!status) status=loan_edge_plans();
    if (!status) status=asm_request_plans();
    if (!status) status=profile_emission_plans();
    if (!status) status=cir_encoding_plans();
    if (!status) status=memory_semantic_plans();
    if (!status) status=borrowed_type_oracles();
    if (!status) status=borrowed_interface_oracles();
    if (!status) status=descriptor_csr_oracles();
    if (!status) status=byte_write_v4_oracles();
    if (!status) status=source_operand_oracles();
    if (!status) status=source_edge_capacity_oracles();
    if (!status) status=source_header_route_oracles();
    if (!status) status=borrowed_source_schedule_oracles();
    if (!status) status=resumed_byte_owner_oracles();
    if (!status) status=multi_owner_oracles();
    if (!status) status=byte_equality_oracles();
    if (!status) status=output_edit_oracles();
    if (!status) status=fragment_oracles();
    if (!status) status=canonical_order_oracles();
    if (!status) status=packed_interface_oracles();
    if (!status) status=seal_range_oracles();
    if (!status) status=freestanding_lifetime_oracles();
    if (!status) status=json_text_arena_oracles();
    if (!status) status=source_projection_oracles();
    if (!status) status=compact_descriptor_oracles();
    if (!status) status=format_oracles();
    if (!status) status=record_cir_materialization_oracles();
    if (!status) status=cir_array_oracles();
    if (!status) status=upper_control_oracles();
    if (!status) status=document_control_oracles();
    if (!status) status=graphs();
    if (status) fprintf(stderr,"word machine/graph test %d failed\n",status);
    else puts("PASS: bounded word machine v1/v2/v3/v4/v5/v6, checked byte writes, owned growth/cleanup, transfer, 512 token indexes, 512 row/link and integrated retained-owner oracles, 96 dense-slot and 96 lifecycle upsert oracles, dual-owner CSR and pending-call failure/retry, 256 retained-event/512 schedule oracles, 192 combined signature/parameter and 6 payload oracles, 1984 legacy CSR mask cases, 208 dynamic topology oracles up to 1025 vertices plus malformed/cyclic/disconnected cases, 3072 loan transition oracles and multi-operation loan plan, 256 join/edge oracles, entry/return transitions and exact assembly request sequences including four memory profiles and record padding, canonical operation/block/record encoders, memory/byte/name/layout semantic oracles, borrowed block/edge type and signature oracles, unaligned descriptor CSR/frame, field copy, delimiter and source operand/edge and descriptor capacity oracles, header/parameter and 512 source route combinations, in-place borrowed row schedules, resumable byte owners, bounded moves, output edits and JSON text arenas, direct record projection and memory entry oracles, compact descriptor and buffer/subtree oracles, template bank/schedule, numeric rendering, bounded append and indexed typed format argument/join and owned append oracles, packed CIR record/array/numeric/hash materialization oracles, 258 body schedule and 84 token continuation oracles, 756 document transitions and eight freestanding programs, grants, 1500 independent graph cases and long chain");
    return status;
}
