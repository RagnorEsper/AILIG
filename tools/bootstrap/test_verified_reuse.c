/* Prove that lowering consumes the exact verified projections, rather
   than silently re-projecting them. Counts are functional invariants,
   not timing or performance measurements. */
#include "runtime_abi.h"
#include "output.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static size_t calls[256];
#define REUSE_WRAP(V) \
struct ailig_native_result_v1 __real_ailig_word_machine_v##V( \
    const struct ailig_word_plan_v1 *,uint64_t,ailig_resize_grant_v1,struct ailig_region_v1 *,uint64_t); \
struct ailig_native_result_v1 __wrap_ailig_word_machine_v##V( \
    const struct ailig_word_plan_v1 *p,uint64_t mask,ailig_resize_grant_v1 provider, \
    struct ailig_region_v1 *out,uint64_t slot) { \
    if (p && p->program_action<256) ++calls[p->program_action]; \
    return __real_ailig_word_machine_v##V(p,mask,provider,out,slot); \
}
REUSE_WRAP(3)
REUSE_WRAP(5)
struct ailig_native_result_v1 __real_ailig_word_machine_fixed(const struct ailig_word_plan_v1 *);
struct ailig_native_result_v1 __wrap_ailig_word_machine_fixed(const struct ailig_word_plan_v1 *p) {
    if (p && p->program_action<256) ++calls[p->program_action];
    return __real_ailig_word_machine_fixed(p);
}
struct ailig_native_result_v1 __real_ailig_word_machine_v6(
    const struct ailig_word_plan_v1 *,uint64_t,ailig_resize_grant_v1,struct ailig_region_v1 *);
struct ailig_native_result_v1 __wrap_ailig_word_machine_v6(
    const struct ailig_word_plan_v1 *p,uint64_t mask,ailig_resize_grant_v1 provider,
    struct ailig_region_v1 *out) {
    if (p && p->program_action<256) ++calls[p->program_action];
    return __real_ailig_word_machine_v6(p,mask,provider,out);
}

int main(int argc,char **argv) {
    if (argc!=2) return 2;
    FILE *file=fopen(argv[1],"rb");
    if (!file || fseek(file,0,SEEK_END)) return 2;
    long n=ftell(file);
    if (n<=0 || n>64*1024*1024 || fseek(file,0,SEEK_SET)) return 2;
    char *input=malloc((size_t)n);
    if (!input || fread(input,1,(size_t)n,file)!=(size_t)n || fclose(file)) return 2;
    if (layout_process_cir(input,(size_t)n,NULL)) return 1;
    size_t verified[256];memcpy(verified,calls,sizeof calls);memset(calls,0,sizeof calls);
    struct layout_output output={0};
    if (layout_process_cir(input,(size_t)n,&output) || !output.length) return 1;
    const unsigned reused[]={227,228,229,230};
    for (size_t i=0;i<sizeof reused/sizeof *reused;i++) {
        unsigned action=reused[i];
        if (!verified[action] || verified[action]!=calls[action]) {
            fprintf(stderr,"projection %u: validation %zu, emission %zu\n",action,verified[action],calls[action]);
            return 1;
        }
    }
    if (!calls[181] || !calls[184]) return 1; /* real lowering ran */
    layout_output_release(&output);
    free(input);
    puts("PASS: named ports, body/block projection, operation rows and recipes consumed once; actual AMD64 lowering ran");
    return 0;
}
