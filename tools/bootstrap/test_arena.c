/* Re-enter the Linux reader without process teardown masking lost mappings. */
#include <fcntl.h>
#include <sys/resource.h>
#include <unistd.h>

extern int reader_main(int, char **);
static int invoke(char *mode, char *path) {
    char *args[]={"reader",mode,path,NULL};
    return reader_main(3,args);
}

int main(int argc, char **argv) {
    if (argc!=2) return 1;
    struct rlimit limit={192UL<<20,192UL<<20};
    if (setrlimit(RLIMIT_AS,&limit)) return 2;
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
    if (invoke("--asm",argv[1])!=2 || invoke("--validate",argv[1])) return 8;
    return 0;
}
