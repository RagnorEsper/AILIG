/* Test the actual private ABI adapter, not only the generated selectors. */
#include "scopes.c"

static unsigned fail_next, live;
void *__real_ailig_temp_resize(void *,size_t,size_t);
void *__wrap_ailig_temp_resize(void *old,size_t used,size_t requested) {
    if (requested && fail_next) { fail_next=0;return NULL; }
    void *p=__real_ailig_temp_resize(old,used,requested);
    if (!old && p) live++;
    if (old && !requested) {
        if (!live || p) abort();
        live--;
    }
    return p;
}

int main(void) {
    char input[2050],expected[4096],actual[4096];
    for (size_t i=0;i<sizeof input-1;i++) input[i]=(char)('a'+i%26);
    input[sizeof input-1]=0;
    const char *fmt="%s:%.*s:%%:%08u:%llx:%.*s";
    int n=snprintf(expected,sizeof expected,fmt,input,1025,input,42u,
                   0x123456789abcdef0ull,0,input);
    const size_t caps[]={0,1,2,63,1024,1025,2048,4096};
    for (size_t i=0;i<sizeof caps/sizeof *caps;i++) {
        size_t cap=caps[i];
        memset(actual,0x5a,sizeof actual);
        int actual_n=render(cap?actual:NULL,cap,fmt,input,1025,input,42u,
                            0x123456789abcdef0ull,0,input);
        size_t used=cap?cap-1:0;
        if (used>(size_t)n) used=(size_t)n;
        if (actual_n!=n || live || (cap && (memcmp(actual,expected,used) || actual[used])) ||
            (used+(cap!=0)<sizeof actual && actual[used+(cap!=0)]!=0x5a)) return 1;
    }
    memset(actual,0x5a,sizeof actual);
    fail_next=1;
    if (render(actual,sizeof actual,"%s",input)!=-1 || fail_next || live || actual[0]!=0x5a) return 2;
    if (render(actual,sizeof actual,"%s:%.*s","",0,input)!=1 || strcmp(actual,":") || live) return 3;
    if (render(actual,sizeof actual,"") || actual[0] || live) return 4;
    if (render(actual,sizeof actual,"literal %%")!=9 || strcmp(actual,"literal %") || live) return 5;
    puts("PASS: native format adapter, inline/owned arena, cap zero and truncation, allocation failure and cleanup");
    return 0;
}
