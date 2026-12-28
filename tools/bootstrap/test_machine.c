/* Independent runtime and graph controls. The generated AILIG plan is
   executed by the same native word machine as the production reader. */
#include "runtime_abi.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>

extern int graph_walk(size_t,const uint32_t *,size_t,const uint32_t *,size_t,const uint32_t *);
extern uint64_t ailig_graph_main(uint64_t,uint64_t,uint64_t,uint64_t);

#define INS(op,d,a,b,c,imm) ((uint64_t)(op)|((uint64_t)(d)<<8)|((uint64_t)(a)<<12)|((uint64_t)(b)<<16)|((uint64_t)(c)<<20)|((uint64_t)(uint32_t)(imm)<<32))
static uint64_t program[32];
static size_t calls;
static uint64_t step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    ++calls;
    if (action==99) return a<32 ? program[a] : 0;
    return a+b+c+action;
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
int main(void) {
    int status=machine();
    if (!status) status=graphs();
    if (status) fprintf(stderr,"word machine/graph test %d failed\n",status);
    else puts("PASS: bounded word machine, grants, 1500 independent graph cases and long chain");
    return status;
}
