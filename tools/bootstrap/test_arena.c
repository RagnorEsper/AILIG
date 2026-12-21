/* Re-enter the Linux reader without process teardown masking lost mappings. */
#include <fcntl.h>
#include <stdint.h>
#include <sys/resource.h>
#include <unistd.h>

extern void *ailig_temp_resize(void *,size_t,size_t);

static int check_regions(void) {
    if (ailig_temp_resize(NULL,0,0) || ailig_temp_resize(NULL,1,2) ||
        ailig_temp_resize(NULL,0,SIZE_MAX)) return 1;
    unsigned char *p=ailig_temp_resize(NULL,0,1);
    if (!p || *p || ailig_temp_resize(p,1,4096)!=p) return 2;
    p[0]=37;
    p[4095]=42;
    p=ailig_temp_resize(p,4096,8193);
    if (!p || p[0]!=37 || p[4095]!=42 || p[8192]) return 3;
    if (ailig_temp_resize(p,8193,134217729) || p[4095]!=42) return 4;
    p=ailig_temp_resize(p,8193,4096);
    if (!p || p[4095]!=42 || ailig_temp_resize(p,4096,0)) return 5;
    return 0;
}

struct scope;
extern struct scope *scope_new(void);
extern void scope_free(struct scope *);
extern int scope_put(struct scope *,const char *,size_t,uint64_t);
extern uint64_t scope_get(struct scope *,const char *,size_t);

static int full_scope(void) {
    const unsigned limit=1u<<20;
    struct scope *s=scope_new();
    if (!s) return 0;
    int valid=0;
    for (unsigned i=0;i<limit;i++)
        if (scope_put(s,(const char *)&i,sizeof i,i)!=1) goto done;
    if (scope_put(s,(const char *)&limit,sizeof limit,1)!=-1) goto done;
    for (unsigned i=limit;i-- > 0;)
        if (scope_get(s,(const char *)&i,sizeof i)!=i) goto done;
    valid=1;
done:
    scope_free(s);
    return valid;
}

extern int reader_main(int, char **);
static int invoke(char *mode, char *path) {
    char *args[]={"reader",mode,path,NULL};
    return reader_main(3,args);
}

int main(int argc, char **argv) {
    if (argc!=2 || check_regions()) return 1;
    struct rlimit limit={192UL<<20,192UL<<20};
    if (setrlimit(RLIMIT_AS,&limit)) return 2;
    if (!full_scope()) return 11;
    int sink=open("/dev/null",O_WRONLY), full=open("/dev/full",O_WRONLY);
    if (sink<0 || full<0 || dup2(sink,2)<0) return 3;
    for (int i=0;i<8;i++) {
        if (dup2(sink,1)<0 || invoke("--asm",argv[1])) return 4;
        if (invoke("--asm-cir",argv[1])!=1) return 5;
        if (dup2(full,1)<0 || invoke("--cir",argv[1])!=2) return 6;
    }
    /* The source and token arena fits, but the two output regions do not. */
    limit.rlim_cur=64UL<<20;
    if (setrlimit(RLIMIT_AS,&limit) || dup2(sink,1)<0) return 7;
    unsigned char *small=ailig_temp_resize(NULL,0,4096);
    if (!small) return 9;
    *small=99;
    if (ailig_temp_resize(small,4096,96UL<<20) || *small!=99 ||
        ailig_temp_resize(small,4096,0)) return 10;
    if (invoke("--asm",argv[1])!=2 || invoke("--validate",argv[1])) return 8;
    return 0;
}
