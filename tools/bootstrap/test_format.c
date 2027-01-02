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
    if (render(actual,sizeof actual,"%u","wrong")!=-1 ||
        render(actual,sizeof actual,"%s",3u)!=-1 ||
        render(actual,sizeof actual,"%.*s",input,input)!=-1 ||
        render(actual,sizeof actual,"%s")!=-1 ||
        render(actual,sizeof actual,"literal",1u)!=-1 || live) return 6;
    unsigned value=0;
    if (render(actual,sizeof actual,"%u",++value)!=1 || value!=1 || strcmp(actual,"1")) return 7;
    struct json_buf b={0};
    emit_input(&b,"%s",FMT_TAIL_INPUT(0,"pre",0));
    if (b.error || b.len!=3 || strcmp(b.data,"pre") || live!=1) return 8;
    emit_input(&b,"%s",FMT_TAIL_INPUT(0,input,0));
    if (b.error || b.len!=3+sizeof input-1 || memcmp(b.data,"pre",3) ||
        strcmp(b.data+3,input) || live!=1) return 9;
    struct ailig_region_v1 before=b.owner;
    size_t next;
    fail_next=1;
    if (native_output_edit(&b,b.len,NULL,b.cap,0,&next) || !b.error || fail_next ||
        live!=1 || memcmp(&b.owner,&before,sizeof before) || strcmp(b.data+3,input)) return 14;
    discard_json(&b);
    if (live || b.data || b.cap || b.len || b.owner.generation!=before.generation+1) return 10;
    discard_json(&b);
    if (live || b.owner.generation!=before.generation+1) return 15;
    char fixed[8]="pre";
    b=(struct json_buf){.data=fixed,.len=3,.cap=sizeof fixed,.borrowed=1};
    emit_input(&b,"%s",FMT_TAIL_INPUT(0,"abcd",0));
    if (b.error || b.len!=7 || strcmp(fixed,"preabcd")) return 11;
    emit_input(&b,"%s",FMT_TAIL_INPUT(0,"x",0));
    if (!b.error || b.len!=7 || strcmp(fixed,"preabcd") || live) return 12;
    discard_json(&b);
    if (b.data!=fixed || b.cap!=sizeof fixed || b.len!=7 || strcmp(fixed,"preabcd")) return 16;
    b=(struct json_buf){0};fail_next=1;
    emit_input(&b,"%s",FMT_TAIL_INPUT(0,"x",0));
    if (!b.error || b.data || live || fail_next) return 13;
    puts("PASS: typed format adapter, inline/owned arena, cap zero and truncation, exact descriptors, borrowed and owned append, allocation failure and cleanup");
    return 0;
}
