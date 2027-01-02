/* Re-enter the Linux reader without process teardown masking lost mappings. */
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdarg.h>
#include <string.h>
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

extern __typeof__(memcpy) ailig_memcpy;
extern __typeof__(memmove) ailig_memmove;
extern __typeof__(memset) ailig_memset;
extern __typeof__(memcmp) ailig_memcmp;
extern __typeof__(memchr) ailig_memchr;
extern __typeof__(strlen) ailig_strlen;
extern __typeof__(strcmp) ailig_strcmp;
extern __typeof__(strncmp) ailig_strncmp;
extern __typeof__(strchr) ailig_strchr;
extern __typeof__(strpbrk) ailig_strpbrk;
extern __typeof__(strstr) ailig_strstr;

static int sign(int x) { return (x>0)-(x<0); }

extern uint64_t ailig_module_main(uint64_t,uint64_t,uint64_t);
extern uint64_t ailig_graph_main(uint64_t,uint64_t,uint64_t,uint64_t);
#include "runtime_abi.h"
/* Local grants for the independently linked text adapter under test. */
static void *temp_resize(void *p,size_t old,size_t size) {
    struct ailig_region_v1 owner={p,old,p!=NULL,0};
    if (ailig_region_resize_v1(&owner,size,size?1:0,ailig_temp_resize)) return size?NULL:p;
    return owner.base;
}
static void temp_release(void *p,size_t size) {
    if (p && temp_resize(p,size,0)) abort();
}
#include "native_text.inc"
#include "sha256.h"

/* Isolated 99/123 fixtures. The native reader composes both under 192. */
static int source_delimiters(char *s,size_t n,const struct source_row *rows,unsigned count,int restore) {
    const struct ailig_word_region_v1 regions[]={{s,n,1,1},{rows,3*(size_t)count,4,0}};
    const struct ailig_word_plan_v1 plan={.initial={count,n,restore},.regions=regions,.region_count=2,
        .fuel=32*(n+1),.program_action=123,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_fixed(&plan);
    return !got.status && got.value==1;
}
static int source_rows(const char *s,size_t n,size_t rows,struct ailig_region_v1 *owner) {
    if (!rows || rows>n) return -1;
    const struct ailig_word_region_v1 regions[]={{s,n,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={
        .initial={rows},.regions=regions,.region_count=2,
        .fuel=32*(n+1)+128*rows+256,.program_action=99,.step=ailig_graph_main
    };
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,2,ailig_temp_resize,owner,1);
    if (r.status==3) return -2;
    if (r.status || r.value!=rows+1 || owner->bytes!=12*rows) return -1;
    return 0;
}

static int cmp_unsigned(const void *a,const void *b) {
    unsigned x=*(const unsigned *)a,y=*(const unsigned *)b;
    return (x>y)-(x<y);
}

#include "freestanding_formats.h"

static int check_freestanding_plans(void) {
    size_t count=sizeof freestanding_formats/sizeof *freestanding_formats;
    char text[1024];
    for (size_t id=0;id<count;id++) {
        if (!native_text_bank(511,(unsigned)id,text,sizeof text) || strcmp(text,freestanding_formats[id])) return 0;
        size_t len=strlen(freestanding_formats[id]);
        for (size_t j=0;j<64;j++) {
            uint64_t expected=0;
            for (size_t k=0;k<8 && j*8+k<len;k++)
                expected|=(uint64_t)(unsigned char)freestanding_formats[id][j*8+k]<<(8*k);
            if (ailig_module_main(511,id,j)!=expected) return 0;
        }
    }
    if (ailig_module_main(511,count,0) || ailig_module_main(511,0,64) ||
        ailig_module_main(511,UINT64_MAX,UINT64_MAX)) return 0;
    for (unsigned op=0;op<13;op++) for (unsigned array=0;array<3;array++) {
        uint64_t expected=UINT64_MAX;
        if (op>=1 && op<=5 && array<2) {
            unsigned result=op==1 && array?5:(op==1 || op==5)?2:op==3?1:3;
            unsigned port=op==5?2:(op==2 || op==3)?1:0;
            unsigned type=(op==1 || op==5)?1:op==4 && array?5:2;
            unsigned second_port=op==5?1:0, second_type=op==2?1:op==5?5:0;
            unsigned flags=(op==1 && array?1:0)|(op==1?2:0)|(op==5?4:0);
            expected=result|(port<<8)|(type<<16)|(second_port<<24)|
                     ((uint64_t)second_type<<32)|((uint64_t)flags<<40);
        }
        if (op==6 && array<2) expected=1|(3u<<8)|(1u<<16)|(4u<<24)|(UINT64_C(1)<<32)|(UINT64_C(4)<<40);
        if (op>=7 && op<=11 && array<2) expected=7|(3u<<8)|(1u<<16)|(4u<<24)|(UINT64_C(1)<<32)|(UINT64_C(4)<<40);
        if (ailig_module_main(519,op,array)!=expected) return 0;
    }
    return 1;
}

static int check_node_plans(void) {
    if (!check_freestanding_plans()) return 0;
    for (unsigned kind=0;kind<4;kind++)
        for (unsigned count=0;count<20;count++) {
            uint64_t expected=UINT64_MAX;
            if (kind==2 && count==6) expected=6;
            if (kind==1 && count>=7) expected=7+((count-7)<<8);
            if (!kind && (count==7 || count==8)) expected=6+((count-6)<<8);
            if (ailig_module_main(479,count,kind)!=expected) return 0;
        }
    for (unsigned param=0;param<64;param++)
        for (unsigned type=0;type<4;type++)
            for (unsigned rename=0;rename<3;rename++) {
                uint64_t expected=UINT64_MAX;
                if (type<3 && rename<2)
                    expected=(param?(2+rename):1)+(type<<8)+((uint64_t)(param?param-1:0)<<32);
                if (ailig_module_main(487,4*param+type,rename)!=expected) return 0;
            }
    for (unsigned count=0;count<4;count++)
        for (unsigned index=0;index<4;index++) {
            uint64_t expected=count<=2 && index<count?(count==1?0:index+1):UINT64_MAX;
            if (ailig_module_main(495,count,index)!=expected) return 0;
        }
    for (unsigned c=0;c<256;c++)
        for (unsigned event=0;event<5;event++) {
            int expected=c>=33 && c<=126 && c!='"' && c!=92 &&
                         (event!=2 || (c>='0' && c<='9'));
            if (ailig_module_main(503,c,event)!=(unsigned)expected) return 0;
        }
    return ailig_module_main(471,39,0)==0 && ailig_module_main(471,0,16)==0 &&
           ailig_module_main(479,1048577,1)==UINT64_MAX &&
           ailig_module_main(487,UINT64_MAX,0)==UINT64_MAX;
}

extern uint64_t ailig_graph_main(uint64_t,uint64_t,uint64_t,uint64_t);

static int check_table_buffer_plans(void) {
    const uint64_t sizes[]={0,1,2,31,32,63,64,1048575,1048576,1048577,
                            INT32_MAX,UINT32_MAX,UINT64_MAX};
    for (size_t i=0;i<sizeof sizes/sizeof *sizes;i++)
        for (size_t j=0;j<sizeof sizes/sizeof *sizes;j++) {
            uint64_t a=sizes[i],b=sizes[j];
            uint64_t expected=a<=1048576 && b<=1048576-a ? a|(b<<32) : UINT64_MAX;
            if (ailig_module_main(535,a,b)!=expected) return 0;
        }
    for (size_t i=0;i<sizeof sizes/sizeof *sizes;i++)
        for (size_t j=0;j<sizeof sizes/sizeof *sizes;j++)
            for (size_t k=0;k<sizeof sizes/sizeof *sizes;k++) {
                uint64_t length=sizes[i],cap=sizes[j],n=sizes[k];
                if (length>UINT32_MAX || cap>UINT32_MAX) continue;
                uint64_t expected=UINT64_MAX;
                if (length<=INT32_MAX && n<=INT32_MAX-length) {
                    uint64_t room=length<cap?cap-1-length:0;
                    uint64_t copy=n<room?n:room;
                    expected=(copy<<32)|(length+n);
                }
                if (ailig_module_main(527,(cap<<32)|length,n)!=expected) return 0;
            }
    return 1;
}

static int check_graph_storage(void) {
    for (uint64_t node=0;node<100;node++) {
        uint64_t expect=(node/32)|((node%32)<<32);
        if (ailig_graph_main(11,node,100,0)!=expect) return 0;
    }
    if (ailig_graph_main(11,32,32,0)!=UINT64_MAX ||
        ailig_graph_main(11,0,1048577,0)!=UINT64_MAX) return 0;
    uint64_t word=UINT64_C(0xd555bf002ee89463);
    for (unsigned slot=0;slot<33;slot++) {
        uint64_t read=slot<32?(word>>(2*slot))&3:UINT64_MAX;
        if (ailig_graph_main(12,word,slot,0)!=read) return 0;
        for (uint64_t value=0;value<4;value++) {
            uint64_t expected=UINT64_MAX;
            if (slot<32 && value<3)
                expected=(word&~(UINT64_C(3)<<(2*slot)))|(value<<(2*slot));
            if (ailig_graph_main(13,word,slot,value)!=expected) return 0;
        }
    }
    for (uint64_t i=0;i<100;i++) {
        uint64_t frame=ailig_graph_main(14,i,i,100);
        if (frame!=(i|(i<<32)) ||
            ailig_graph_main(15,frame,100,100)!=(i|((i+1)<<32)) ||
            ailig_graph_main(15,frame,i,100)!=UINT64_MAX) return 0;
    }
    return ailig_graph_main(14,1048575,1048576,1048576)==
           (UINT64_C(1048576)<<32|1048575) &&
           ailig_graph_main(14,1,0,1)==UINT64_MAX &&
           ailig_graph_main(14,0,1048577,1)==UINT64_MAX &&
           ailig_graph_main(15,UINT64_MAX,1048576,1048576)==UINT64_MAX;
}

static int check_plans(void) {
    if (!check_graph_storage() || !check_table_buffer_plans()) return 0;
    /* Equal children must preserve the left child. */
    if (ailig_module_main(359,3,3)!=3 || ailig_module_main(359,3,6)!=4 ||
        ailig_module_main(359,3,0)!=UINT64_MAX ||
        ailig_module_main(359,3,8)!=UINT64_MAX) return 0;
    const char *keys[]={"linked","memory_module","type","module","body"};
    char expected[40], actual[40];
    for (size_t f=0;f<5;f++) {
        snprintf(expected,sizeof expected,",\"%s_sha256\":\"",keys[f]);
        memset(actual,0,sizeof actual);
        for (size_t i=0;i<4;i++) {
            uint64_t word=ailig_module_main(391,f,i);
            memcpy(actual+8*i,&word,8);
        }
        if (strcmp(actual,expected)) return 0;
    }
    if (ailig_module_main(391,5,0) || ailig_module_main(391,0,4)) return 0;
    char field[360], input[361];
    memset(input,'a',360);
    input[360]=0;
    if (scan_fields(input,"%359[^>]",field)!=1 || strlen(field)!=359 ||
        scan_fields(input,"%360s",field) || scan_fields(input,"%0s",field) ||
        scan_fields(input,"%7[a-z0-9_",field) || scan_fields(input,"%7[^]",field) ||
        render(actual,sizeof actual,"%")!=-1 ||
        render(actual,sizeof actual,"%ll")!=-1 ||
        render(actual,sizeof actual,"%09u",1u)!=-1) return 0;
    const char *fmt="%04llx/%08llu/%x";
    return render(actual,sizeof actual,fmt,15ULL,42ULL,16u)==
           snprintf(expected,sizeof expected,fmt,15ULL,42ULL,16u) && !strcmp(actual,expected);
}

/* Fixed digests independently calculated from bytes i mod 256. */
static int check_storage_cells(void) {
    uint64_t guarded[]={UINT64_C(0x1122334455667788),0,UINT64_C(0x8877665544332211)};
    for (unsigned i=0;i<256;i++) {
        uint64_t value=UINT64_MAX-i*UINT64_C(0x0101010101010101);
        if (ailig_cell_write(&guarded[1],value)!=value ||
            ailig_cell_read(&guarded[1],i)!=value ||
            guarded[0]!=UINT64_C(0x1122334455667788) ||
            guarded[2]!=UINT64_C(0x8877665544332211)) return 0;
    }
    return 1;
}

static int check_sha(void) {
    unsigned char data[4096];
    char hex[65];
    for (size_t i=0;i<sizeof data;i++) data[i]=(unsigned char)i;
    static const struct { size_t n; const char *hex; } vectors[]={
        {0,"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},
        {1,"6e340b9cffb37a989ca544e6bb780a2c78901d3fb33738768511a30617afa01d"},
        {55,"463eb28e72f82e0a96c0a4cc53690c571281131f672aa229e0d45ae59b598b59"},
        {56,"da2ae4d6b36748f2a318f23e7ab1dfdf45acdc9d049bd80e59de82a60895f562"},
        {57,"2fe741af801cc238602ac0ec6a7b0c3a8a87c7fc7d7f02a3fe03d1c12eac4d8f"},
        {63,"29af2686fd53374a36b0846694cc342177e428d1647515f078784d69cdb9e488"},
        {64,"fdeab9acf3710362bd2658cdc9a29e8f9c757fcf9811603a8c447cd1d9151108"},
        {65,"4bfd2c8b6f1eec7a2afeb48b934ee4b2694182027e6d0fc075074f2fabb31781"},
        {119,"da18797ed7c3a777f0847f429724a2d8cd5138e6ed2895c3fa1a6d39d18f7ec6"},
        {120,"f52b23db1fbb6ded89ef42a23ce0c8922c45f25c50b568a93bf1c075420bbb7c"},
        {127,"92ca0fa6651ee2f97b884b7246a562fa71250fedefe5ebf270d31c546bfea976"},
        {128,"471fb943aa23c511f6f72f8d1652d9c880cfa392ad80503120547703e56a2be5"},
        {129,"5099c6a56203f9687f7d33f4bfdf576d31dc91f6b695ecea38b2770c87631135"},
        {255,"3f8591112c6bbe5c963965954e293108b7208ed2af893e500d859368c654eabe"},
        {256,"40aff2e9d2d8922e47afd4648e6967497158785fbd1da870e7110266bf944880"},
        {1024,"785b0751fc2c53dc14a4ce3d800e69ef9ce1009eb327ccf458afe09c242c26c9"},
        {4096,"c8f5d0341d54d951a71b136e6e2afcb14d11ed8489a7ae126a8fee0df6ecf193"},
    };
    for (size_t i=0;i<sizeof vectors/sizeof *vectors;i++) {
        size_t n=vectors[i].n;
        sha256_hex((const char *)data,n,hex);
        if (strcmp(hex,vectors[i].hex)) return 0;
        for (size_t split=0;split<=n;split+=n>256?127:1) {
            sha256_parts((const char *)data,split,(const char *)data+split,n-split,hex);
            if (strcmp(hex,vectors[i].hex)) return 0;
        }
    }
    if (ailig_module_main(455,0,0)!=UINT64_C(0x71374491428a2f98) ||
        ailig_module_main(455,35,0)!=UINT64_C(0x5be0cd191f83d9ab) ||
        ailig_module_main(455,36,0)!=UINT64_MAX ||
        ailig_module_main(463,56,56)!=128 ||
        ailig_module_main(463,56,126)!=1 ||
        ailig_module_main(463,56,127)!=192 ||
        ailig_module_main(463,56,128)!=UINT64_MAX ||
        ailig_module_main(463,56,55)!=UINT64_MAX) return 0;
    uint64_t rnd=123;
    for (size_t i=0;i<2048;i++) {
        uint64_t words[5];
        for (size_t j=0;j<5;j++) {
            rnd=rnd*UINT64_C(6364136223846793005)+1;
            words[j]=rnd;
        }
        uint64_t choice=ailig_module_main(407,words[2],words[3]);
        uint64_t majority=ailig_module_main(415,words[0],(uint32_t)words[1]);
        uint64_t step=ailig_module_main(423,sha_pair((uint32_t)choice,(uint32_t)words[4]),
                                       sha_pair(words[4]>>32,words[1]>>32));
        uint64_t expect=sha_pair((uint32_t)(step+majority),step>>32);
        if (ailig_module_shapermute(words[0],0,words[1])!=sha_pair((uint32_t)words[0],(uint32_t)words[1]) ||
            ailig_module_shapermute(words[0],1,words[1])!=sha_pair(words[0]>>32,(uint32_t)words[1]) ||
            ailig_module_shapermute(words[0],2,words[1])!=UINT64_MAX ||
            ailig_module_sharound(words[0],words[1],words[2],words[3],words[4])!=expect ||
            ailig_module_shaschedule(words[0],words[1])!=ailig_module_main(399,words[0],words[1]) ||
            ailig_module_shafeed(words[0],words[1])!=ailig_module_main(431,words[0],words[1])) return 0;
    }
    char million[1000];
    memset(million,'a',sizeof million);
    /* A larger vector also exercises repeated blocks. */
    sha256_hex(million,sizeof million,hex);
    return !strcmp(hex,"41edece42d63e8d9bf515a9ba6932e1c20cbc9f5a5d134645adb5db1b9737ea3") &&
        ailig_module_main(439,55,0)==64 &&
        ailig_module_main(439,56,0)==128 &&
        ailig_module_main(439,67108865,0)==UINT64_MAX;
}

static int check_source_plans(void) {
    /* Independent C reference for overlapping substring occurrences. */
    const char text[]="abababa:1234567890123456:abababa";
    const char *patterns[]={"","aba","bab","not","1234567890123456","abababa","a",":"};
    for (unsigned k=0;k<sizeof patterns/sizeof *patterns;k++) {
        size_t n=strlen(text),w=strlen(patterns[k]);
        const char *match=strstr(text,patterns[k]);
        uint64_t expected=match ? (uint64_t)(match-text)+1 : 0;
        if (source_match(text,n,patterns[k],w,0)!=expected) return 0;
        if (w) {
            unsigned count=0;
            for (size_t i=0;i+w<=n;i++) if (!memcmp(text+i,patterns[k],w)) count++;
            if (source_match(text,n,patterns[k],w,1)!=count+1) return 0;
        }
    }
    char a[80],b[80],x[80],y[80];
    const char *samples[]={"abc:123","  abc: 123","abc:","abc","",":123","abc:xyz","ABC:123"};
    for (unsigned k=0;k<sizeof samples/sizeof *samples;k++) {
        memset(a,0,sizeof a);memset(b,0,sizeof b);memset(x,0,sizeof x);memset(y,0,sizeof y);
        int expected=sscanf(samples[k],"%63[^:]:%7s",a,b);if (expected<0) expected=0;
        if (scan_fields(samples[k],"%63[^:]:%7s",x,y)!=expected || strcmp(a,x) || strcmp(b,y)) return 0;
    }
    uint64_t values[4]={0};
    if (source_numbers("18446744073709551615x",0,values)!=21 || values[0]!=UINT64_MAX ||
        source_numbers("18446744073709551616",0,values) ||
        source_numbers("000000000000000000000",0,values) ||
        source_numbers("[0,42,18446744073709551615,7] tail",4,values)!=30 ||
        values[0]!=0 || values[1]!=42 || values[2]!=UINT64_MAX || values[3]!=7 ||
        source_numbers("[0,42]",3,values) || source_numbers("[0,42,7]",2,values)) return 0;
    const char rows[]="module sample\ntype array = {}\nblock entry = []\nlet value:u64 = const.value {}\nreturn {}\nendblock\nend\nunknown\n\n";
    const unsigned kinds[]={1,2,8,10,13,14,15,0,0};
    struct ailig_region_v1 owner={0};
    if (source_rows(rows,sizeof rows-1,sizeof kinds/sizeof *kinds,&owner) || owner.bytes!=sizeof kinds/sizeof *kinds*sizeof(struct source_row)) return 0;
    const struct source_row *got=owner.base;
    size_t at=0;
    int valid=1;
    for (unsigned i=0;i<sizeof kinds/sizeof *kinds;i++) {
        size_t len=(size_t)(strchr(rows+at,'\n')-(rows+at));
        if (got[i].start!=at || got[i].length!=len || got[i].kind!=kinds[i]) valid=0;
        at+=len+1;
    }
    if (ailig_region_resize_v1(&owner,0,0,ailig_temp_resize)) return 0;
    return valid && at==sizeof rows-1;
}

static int check_text(void) {
    unsigned a[257], b[257];
    for (size_t n=0;n<=257;n++) {
        for (size_t i=0;i<n;i++) a[i]=b[i]=(unsigned)((n-i)%23);
        unsigned char keys[257];
        struct order_entry order[257];
        for (size_t i=0;i<n;i++) {
            keys[i]=(unsigned char)a[i];
            order[i]=(struct order_entry){i | (UINT64_C(1)<<32),i,0};
        }
        if (!canonical_order(keys,n,order,n)) return 0;
        qsort(b,n,sizeof(*b),cmp_unsigned);
        for (size_t i=0;i<n;i++) {
            unsigned j=(uint32_t)order[i].result;
            unsigned action=!i ? 1 : b[i]==b[i-1] ? 0 : 2;
            if (j>=n || a[j]!=b[i] || (order[i].result>>32)!=action ||
                (!action && j<=(uint32_t)order[i-1].result)) return 0;
        }
    }
    char x[96],y[96];
    sha256_hex("abc",3,x);
    if (strcmp(x,"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")) return 0;
    const unsigned long long values[]={0,1,9,10,15,16,99999999,100000000,100000001,
        UINT32_MAX,UINT64_C(4294967296),UINT64_C(10000000000000000),UINT64_MAX};
    for (size_t i=0;i<sizeof values/sizeof *values;i++) {
        unsigned long long v=values[i];
        const char *numbers="%llu/%llx/%08u/%04u";
        if (render(x,sizeof x,numbers,v,v,(unsigned)v,(unsigned)v)!=
            snprintf(y,sizeof y,numbers,v,v,(unsigned)v,(unsigned)v) || strcmp(x,y)) return 0;
    }
    if (ailig_module_main(327,0,UINT64_MAX) || ailig_module_main(327,1,0) ||
        ailig_module_main(327,5,3)!=UINT64_MAX ||
        ailig_module_main(327,UINT64_C(4294967296),0)!=UINT64_MAX ||
        ailig_module_main(335,5,16|(9u<<8))!=UINT64_MAX ||
        ailig_module_main(343,5,0)!=UINT64_MAX) return 0;
    const char slice[]={'a','b','c'};
    const char *fmt="%%:%.*s:%s:%04u:%08u:%llu:%llx";
    for (size_t cap=0;cap<=sizeof x;cap++) {
        memset(x,33,sizeof x);
        memset(y,33,sizeof y);
        unsigned long long max=UINT64_MAX;
        int len=render(x,cap,fmt,3,slice,"test",0u,42u,max,max);
        if (len!=snprintf(y,cap,fmt,3,slice,"test",0u,42u,max,max) ||
            memcmp(x,y,sizeof x)) return 0;
    }
    if (scan_fields("  let abc:u64 = add"," let %3[^:]:%*s = %3s",x,y)!=2 ||
        strcmp(x,"abc") || strcmp(y,"add") ||
        scan_fields("a9_:u64","%3[a-z0-9_]:%7[u0-9]",x,y)!=2 ||
        strcmp(x,"a9_") || strcmp(y,"u64") ||
        scan_fields(":", "%3[^:]",x)!=0) return 0;
    for (unsigned c=0;c<256;c++) {
        int digit=c>='0' && c<='9';
        if (ailig_module_main(351,c,0)!=(c && c!=' ' && (c<9 || c>13)) ||
            ailig_module_main(351,c,256+':')!=(c && c!=':') ||
            ailig_module_main(351,c,255) ||
            ailig_module_main(319,c,0)!=(c==' ' || (c>=9 && c<=13)) ||
            ailig_module_main(319,c,1)!=(digit || (c>='a' && c<='z') || c=='_') ||
            ailig_module_main(319,c,2)!=(digit || c=='u')) return 0;
    }
    return ailig_module_main(311,10,0)==UINT64_MAX &&
           ailig_module_main(303,UINT64_MAX,1)==UINT64_MAX;
}

static int check_hash(void) {
    uint64_t hash=UINT64_C(14695981039346656037);
    for (unsigned i=0;i<256;i++) {
        uint64_t next=ailig_module_main(279,hash,i);
        hash=(hash^i)*UINT64_C(1099511628211);
        if (next!=hash) return 0;
    }
    for (unsigned cap=1;cap<=1048576;cap*=2) {
        unsigned mask=2*cap-1;
        if (ailig_module_main(287,hash,cap)!=(hash&mask) ||
            ailig_module_main(295,mask,cap)!=0 ||
            ailig_module_main(295,mask+1,cap)!=UINT64_MAX) return 0;
    }
    return ailig_module_main(287,hash,0)==UINT64_MAX &&
           ailig_module_main(287,hash,3)==UINT64_MAX &&
           ailig_module_main(287,hash,2097152)==UINT64_MAX;
}

static int check_bytes(void) {
    char a[128], b[128];
    const char *samples[]={"","a","aaaaab","aaab","ab","ba","\377a","a\200","a\0b"};
    for (size_t n=0;n<=96;n++) {
        memset(a,255,sizeof a);
        if (ailig_memset(b,255,sizeof b)!=b) return 0;
        for (size_t i=0;i<n;i++) a[i]=(char)i;
        if (ailig_memcpy(b,a,n)!=b || memcmp(a,b,sizeof a)) return 0;
        for (int i=0;i<2;i++) {
            int d=i?0:3, src=3-d;
            memmove(a+d,a+src,n);
            if (ailig_memmove(b+d,b+src,n)!=b+d || memcmp(a,b,sizeof a)) return 0;
        }
        if (ailig_memchr(a,255,n)!=memchr(a,255,n) || ailig_memcmp(a,b,n)) return 0;
        b[0]=127;
        if (sign(ailig_memcmp(a,b,n))!=sign(memcmp(a,b,n))) return 0;
    }
    for (size_t i=0;i<sizeof samples/sizeof *samples;i++)
        for (size_t j=0;j<sizeof samples/sizeof *samples;j++) {
            const char *x=samples[i], *y=samples[j];
            if (ailig_strlen(x)!=strlen(x) || ailig_strchr(x,*y)!=strchr(x,*y) ||
                ailig_strpbrk(x,y)!=strpbrk(x,y) || ailig_strstr(x,y)!=strstr(x,y) ||
                sign(ailig_strcmp(x,y))!=sign(strcmp(x,y))) return 0;
            for (size_t k=0;k<8;k++)
                if (sign(ailig_strncmp(x,y,k))!=sign(strncmp(x,y,k))) return 0;
        }
    return 1;
}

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
    char row_text[]="a\nb\n";const struct source_row rows[]={{0,1,0},{2,1,0}};
    if (!source_delimiters(row_text,4,rows,2,0) || memcmp(row_text,"a\0b\0",4) ||
        !source_delimiters(row_text,4,rows,2,1) || memcmp(row_text,"a\nb\n",4)) return 1;
    struct rlimit limit={192UL<<20,192UL<<20};
    if (setrlimit(RLIMIT_AS,&limit)) return 2;
    if (!check_node_plans() || !check_storage_cells() || !check_sha() || !check_plans() || !check_text() || !check_source_plans() || !check_hash() || !check_bytes()) return 12;
    /* Same low hash bits, starting at the last bucket for capacity 8. */
    struct scope *s=scope_new();
    char keys[]={16,32,48,64,80,96,112,(char)128,(char)144};
    for (int i=0;i<8;i++)
        if (scope_put(s,keys+i,1,i)!=1) return 13;
    if (scope_get(s,keys+8,1)!=UINT64_MAX) return 14;
    for (unsigned i=0;i<8;i++)
        if (scope_get(s,keys+i,1)!=i || scope_put(s,keys+i,1,42)!=0) return 15;
    scope_free(s);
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
