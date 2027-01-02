/* Exercise syntax before schema validation can mask parser errors. */
#define AILIG_NATIVE_TEST_ORACLES
#include "scopes.c"
#include <stdio.h>

#ifdef AILIG_NATIVE_TEMP
/* Former scalar queries kept as independent oracles for the fused route. */
static unsigned borrowed_hash_tag(node root,const char *hash) {
    node desc=member(member(root,"interface"),"types");
    if (!array_node(desc) || !desc->ordinal || strlen(hash)!=64) return 0;
    const struct cj_context *ctx=cj_context(desc);
    const struct ailig_word_region_v1 grants[]={{desc,3*(size_t)cj_span(desc),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},
        {memory_type_bank,sizeof memory_type_bank,1,0},{hash,65,1,0}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=5,
        .fuel=256+1024*(uint64_t)cj_span(desc),.program_action=193,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_fixed(&plan);
    return got.status?0:(unsigned)got.value;
}

static uint64_t memory_cir_route(node root) {
    node bodies=member(root,"bodies"),blocks=NULL,ops=NULL;
    unsigned functions=array_node(bodies)?cj_count(bodies):0,count=0,tag0=0,tag1=0;
    if (functions<=1) {
        blocks=member(m4_item(bodies,0),"blocks");count=array_node(blocks)?cj_count(blocks):0;
        if (count<=1) {
            node block=m4_item(blocks,0),params=member(block,"parameters");
            tag1=borrowed_hash_tag(root,str_field(m4_item(params,1),"type_sha256"));
            tag0=borrowed_hash_tag(root,str_field(m4_item(params,0),"type_sha256"));
            ops=member(block,"operations");
            if (!array_node(ops)) ops=NULL;
        }
    }
    static const char bank[]="op\0const.value\0mem.alloc\0mem.free";
    const struct cj_context *ctx=cj_context(root);
    const struct ailig_word_region_v1 grants[]={{ops,ops?3*(size_t)cj_span(ops):0,8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{bank,sizeof bank,1,0}};
    const struct ailig_word_plan_v1 plan={.initial={functions,count,tag0,tag1},
        .regions=grants,.region_count=4,.fuel=256+(ops?512*(uint64_t)cj_span(ops):0),
        .program_action=194,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_fixed(&plan);
    return got.status?UINT64_MAX:got.value;
}

static int check_cir_workspace(node root,unsigned functions,unsigned path) {
    const struct cj_context *ctx=cj_context(root);
    uint64_t state[6]={0};
    const struct ailig_word_region_v1 grants[]={{state,6,8,1},{ctx->src,ctx->size,1,0},
        {NULL,0,1,1},{ctx->strings,ctx->size,1,0},{root,3*(size_t)cj_span(root),8,0},
        {NULL,0,1,1},{NULL,0,1,1},{memory_route_bank,sizeof memory_route_bank,1,0}};
    struct ailig_region_v1 owners[8]={{0}};
    const struct ailig_word_plan_v1 plan={.initial={2,0,sizeof(struct m4),[9]=5},
        .regions=grants,.region_count=8,.fuel=1024+384*ctx->size,
        .program_action=192,.step=ailig_graph_main};
    struct ailig_native_result_v1 r=ailig_word_machine_v6(&plan,4,ailig_temp_resize,owners);
    int ok=!r.status && r.value==1 && state[0]==1 && state[2]==ctx->size && !state[3] &&
           state[4]==path && owners[2].base && (path ?
           owners[2].bytes==sizeof(struct borrowed_module)+functions*sizeof(struct borrowed_path) &&
           ((struct borrowed_module *)owners[2].base)->capacity==functions :
           owners[2].bytes==sizeof(struct m4));
    if (ailig_region_resize_v1(&owners[2],0,0,ailig_temp_resize)) return 0;
    return ok;
}

/* Isolated V5 fixtures for the descriptor tests. Production uses V6. */
static int freestanding_workspace(struct ailig_region_v1 *owner,int path,unsigned functions) {
    const struct ailig_word_region_v1 grant={NULL,0,1,1};
    const struct ailig_word_plan_v1 plan={.initial={[9]=path?2:1,[10]=functions,[11]=sizeof(struct m4)},
        .regions=&grant,.region_count=1,.fuel=64,.program_action=192,.step=ailig_graph_main};
    struct ailig_native_result_v1 r=ailig_word_machine_v5(&plan,1,ailig_temp_resize,owner,0);
    if (r.status || r.value!=1 || !owner->base) return -2;
    if (!path) return owner->bytes==sizeof(struct m4)?0:-2;
    if (owner->bytes!=sizeof(struct borrowed_module)+functions*sizeof(struct borrowed_path)) return -2;
    return ((struct borrowed_module *)owner->base)->capacity==functions?0:-2;
}
/* Transfer all owners before freeing the module that contains block_owner.
   No path or source-row pointers may be read after this call. */
static void freestanding_release(struct borrowed_module *mod,struct ailig_region_v1 *workspace,
                                 struct ailig_region_v1 *rows,struct ailig_region_v1 *source) {
    struct ailig_region_v1 blocks={0};
    if (mod) {
        blocks=mod->block_owner;
        mod->block_owner=(struct ailig_region_v1){0};
    }
    release_owned_four(rows,source,&blocks,workspace);
}
static int normalize_source(const char *data,size_t length,unsigned *rows,struct ailig_region_v1 *owner) {
    const struct ailig_word_region_v1 grants[]={{NULL,0,1,1},{data,length,1,0}};
    const struct ailig_word_plan_v1 plan={.initial={3},.regions=grants,.region_count=2,
        .fuel=128+24*(uint64_t)length,.program_action=244,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,1,ailig_temp_resize,owner,0);
    if (got.status==3) return -2;
    uint32_t n=(uint32_t)got.value,count=(uint32_t)(got.value>>32);
    if (got.status || !count || count>n || n>=owner->bytes || !owner->base) return -1;
    *rows=count;
    return (int)n;
}

/* Synthetic fixture formatting only; production native paths use banks. */
#define emit(b,...) emit_input((b),FMT_HEAD(__VA_ARGS__,0),FMT_TAIL_INPUT(__VA_ARGS__,0))
#endif

static int accepts(const char *s) {
    size_t n = strlen(s);
    struct cj_parser p = {.src=s, .size=n, .strings=malloc(n+1)};
    if (!p.strings) exit(2);
    memcpy(p.strings,s,n+1);
    int ok = cj_parse(&p,0) && p.pos == n && p.nodes[0].span == p.used &&
             p.nodes[0].bytes == n;
    cj_release_nodes(&p);
    free(p.strings);
    return ok;
}

/* Old action 167 has a separately documented ABI. Verify the packed
   frame transition agrees on every byte, kind, state and boundary count. */
static int frame_address_plans(void) {
    const uint64_t counts[]={0,1,127,128,CJ_MAX_NODES-1,CJ_MAX_NODES};
    for (unsigned state=0;state<8;state++) for (unsigned kind=0;kind<2;kind++)
      for (unsigned i=0;i<sizeof counts/sizeof *counts;i++) for (unsigned c=0;c<=256;c++) {
        uint64_t control=(counts[i]<<8)|(kind?8:0)|state;
        uint64_t old=ailig_module_main(167,c,control);
        uint64_t expected=0;
        if (old && (old>>8)<=CJ_MAX_NODES)
            expected=(((old>>8)<<8 | (control&8) | ((old>>4)&7))<<8) | (old&15);
        if (ailig_module_main(559,c,control)!=expected) return 0;
      }
    if (ailig_module_main(559,'0',UINT64_MAX) ||
        ailig_module_main(559,'0',UINT64_C(16)|2)) return 0;
    const uint64_t bounds[]={0,1,2,127,128,CJ_MAX_NODES-1,CJ_MAX_NODES,
                             (uint64_t)CJ_MAX_NODES+1,UINT64_MAX};
    for (unsigned i=0;i<sizeof bounds/sizeof *bounds;i++)
      for (unsigned j=0;j<sizeof bounds/sizeof *bounds;j++) {
        uint64_t index=bounds[i], cap=bounds[j];
        uint64_t offset=index<cap && cap<=CJ_MAX_NODES ? 32*index : UINT64_MAX;
        uint64_t stride=index && index<=cap && cap<=CJ_MAX_NODES ? 32*index : 0;
        if (ailig_module_main(543,index,cap)!=offset ||
            ailig_module_main(551,index,cap)!=stride) return 0;
      }
    return 1;
}

/* Independent bounded arithmetic oracles for table and token plans. */
static int token_allocation_plans(void) {
    const uint64_t sizes[]={0,1,7,8,16,24,65512,65536,1048576,134217728,134217729,UINT64_MAX};
    const uint64_t limit=128u<<20;
    for (unsigned i=0;i<sizeof sizes/sizeof *sizes;i++)
      for (unsigned j=0;j<sizeof sizes/sizeof *sizes;j++) {
        uint64_t n=sizes[i],width=sizes[j];
        uint64_t wanted=n && width && n<=limit/width ? n*width : 0;
        if (ailig_module_main(567,n,width)!=wanted) return 0;
        uint64_t stream=n && n<=width && width<=MAX_ITEMS ? 16+16*n+width : 0;
        uint64_t row=n && n<=width && width<=MAX_ITEMS ? (16*n+width+7)&~UINT64_C(7) : 0;
        if (ailig_module_main(591,width,n)!=stream || ailig_module_main(583,n,width)!=row) return 0;
      }
    const uint32_t extents[]={0,8,16,65512,65520,17825792,17825800,UINT32_MAX};
    const uint32_t caps[]={0,65512,65520,17825792,17825800};
    const uint32_t occupied[]={0,8,65504,65512,65520,17825792,UINT32_MAX};
    for (unsigned i=0;i<sizeof extents/sizeof *extents;i++)
      for (unsigned j=0;j<sizeof caps/sizeof *caps;j++)
        for (unsigned k=0;k<sizeof occupied/sizeof *occupied;k++) {
            uint64_t extent=extents[i],cap=caps[j],used=occupied[k];
            uint64_t wanted=UINT64_MAX;
            if (extent && extent<=17825792 && cap<=17825792 && used<=cap && !((extent|used)&7))
                wanted=extent<=cap-used ? used : (extent<65512 ? UINT64_C(65512) : extent)<<32;
            if (ailig_module_main(575,extent,(cap<<32)|used)!=wanted) return 0;
        }
    const uint32_t values[]={0,1,7,8,1048575,1048576,1048577,UINT32_MAX};
    for (unsigned i=0;i<sizeof values/sizeof *values;i++)
      for (unsigned j=0;j<sizeof values/sizeof *values;j++)
        for (unsigned k=0;k<sizeof values/sizeof *values;k++)
          for (unsigned event=0;event<=8;event++) {
            uint64_t offset=values[i],n=values[j],size=values[k];
            uint64_t wanted=n && offset+n<=size && size<=MAX_ITEMS &&
                            event && event<=7 && event!=5 ? offset+n : UINT64_MAX;
            if (ailig_module_main(599,(n<<32)|offset,((uint64_t)event<<32)|size)!=wanted) return 0;
            if (ailig_module_main(607,(offset<<32)|n,(size<<32)|event)!=
                (n && n>=event && offset>=size)) return 0;
          }
    for (unsigned open=0;open<=2;open++) for (unsigned flags=0;flags<=4;flags++) {
        uint64_t wanted=open>1 || flags>3 ? UINT64_MAX :
            !open ? 1 : flags&1 ? 2 : flags&2 ? 3 : 0;
        if (ailig_module_main(615,flags,open)!=wanted) return 0;
    }
    return 1;
}

static uint64_t recipe_word(const unsigned char *bytes,size_t n) {
    uint64_t word=0;
    for (size_t i=0;i<n;i++) word|=(uint64_t)bytes[i]<<(8*i);
    return word;
}

/* Independent freestanding control and layout oracles, including
   invalid inputs and coverage at the highest bit of a 64-byte record. */
static int freestanding_plans(void) {
    for (unsigned flags=0;flags<8;flags++) {
        int record=flags&1, root=flags&2, output=flags&4;
        unsigned char stages[]={record?(root?3:4):(root?1:2),record?6:5,
            record?(root?10:9):(root?8:7),11,record?(root?15:14):(root?13:12)};
        if (ailig_module_main(863,flags,0)!=recipe_word(stages,output?5:4) ||
            ailig_module_main(863,flags,1)!=UINT64_MAX) return 0;
    }
    if (ailig_module_main(863,8,0)!=UINT64_MAX) return 0;
    const unsigned counts[]={0,1,255,256,257}, lengths[]={0,1,512,2147483647};
    for (unsigned c=0;c<sizeof counts/sizeof *counts;c++)
      for (unsigned l=0;l<sizeof lengths/sizeof *lengths;l++)
       for (unsigned flags=0;flags<8;flags++) for (unsigned w=0;w<=9;w++)
        for (unsigned p=1;p<=5;p++) {
            unsigned count=counts[c],length=lengths[l],third=flags&1,array=flags&2,unit=flags&4;
            int ok=count && count<=256 && (p==1 || p==2 || p==5) &&
                (!third || (p==5 && count<256)) &&
                (w==8 || ((w==1 || w==4) && p==2 && !third && !array && !length)) &&
                (!array || (p==1 && unit)) && (!!length==(!!array || p==5));
            uint64_t want=ok ? ((uint64_t)(count+2+third)<<8)|(2+third) : UINT64_MAX;
            if (ailig_module_main(871,((uint64_t)count<<12)|(flags<<8)|(p<<4)|w,length)!=want) return 0;
        }
    for (unsigned k=0;k<=6;k++) for (unsigned p=1;p<=5;p++)
      for (unsigned w=1;w<=8;w*=2) for (unsigned flags=0;flags<4;flags++) {
        int array=flags&1, unit=flags&2;
        uint64_t want=0;
        if (!k || k>5 || (w!=8 && k!=2 && k!=3)) want=UINT64_MAX;
        else if (array && k==1) want=1;
        else if (k==5) want=2;
        else if ((k==2 || k==4) && !unit) want=UINT64_MAX;
        else if (array || p!=1) {
            if (k==1) want=UINT64_MAX;
            else if (k==4) want=3;
        }
        if (ailig_module_main(879,k,w|(p<<4)|(flags<<8))!=want) return 0;
    }
    for (unsigned size=0;size<=65;size++) for (unsigned align=0;align<=9;align++)
      for (unsigned w=0;w<=9;w++) for (unsigned src=0;src<=9;src++) {
        uint64_t want=UINT64_MAX;
        if (w && w<=8 && !(w&(w-1)) && w==src && size<=64 && align<=8) {
            unsigned offset=(size+w-1)&~(w-1);
            if (offset+w<=64) want=offset|((offset+w)<<8)|((align>w?align:w)<<16);
        }
        if (ailig_module_main(887,w|(src<<8),size|(align<<8))!=want) return 0;
    }
    const uint64_t priors[]={0,UINT64_C(0xaaaaaaaaaaaaaaaa),UINT64_MAX};
    for (unsigned offset=0;offset<=65;offset++) for (unsigned w=0;w<=9;w++)
      for (unsigned j=0;j<sizeof priors/sizeof *priors;j++) {
        uint64_t want=priors[j];
        if (w && w<=8 && offset+w<=64)
            for (unsigned bit=offset;bit<offset+w;bit++) want|=UINT64_C(1)<<bit;
        if (ailig_module_main(895,offset|(w<<8),priors[j])!=want) return 0;
    }
    const unsigned offsets[]={0,1,7,8,16,24,32,2048,65535,65536};
    for (unsigned a=0;a<sizeof offsets/sizeof *offsets;a++)
      for (unsigned b=0;b<sizeof offsets/sizeof *offsets;b++)
       for (unsigned d=0;d<sizeof offsets/sizeof *offsets;d++)
        for (unsigned e=0;e<sizeof offsets/sizeof *offsets;e++) {
            uint64_t plan=((uint64_t)offsets[d]<<32)|((uint64_t)(offsets[b]&65535)<<16)|(offsets[a]&65535);
            unsigned pointer=plan&65535,scalar=(plan>>16)&65535,dest=plan>>32,base=offsets[e];
            unsigned ok=dest && dest<base && pointer<dest && scalar<dest && !((pointer|scalar|dest)&7);
            if (ailig_module_main(903,plan,base)!=ok) return 0;
        }
    return 1;
}

static int serialization_plans(void) {
    static const unsigned char scalar[]={5,12,64,16,17,65};
    static const unsigned char call[]={5,11,12,64,15,17,65};
    static const unsigned char literal[]={5,12,13,14,17,65};
    static const unsigned char ret[]={20,64,1}, jump[]={21,65,22,1};
    static const unsigned char branch[]={23,64,24,66,25,65,26,1};
    const uint64_t ops[]={recipe_word(scalar,sizeof scalar),recipe_word(call,sizeof call),
                          recipe_word(literal,sizeof literal)};
    const uint64_t counts[]={0,1,2,3,4,5,6,7,8,9,10,11,MAX_ITEMS-1,MAX_ITEMS,MAX_ITEMS+1,UINT64_MAX};
    const char *terms[]={"return","jump","branch","returnx","", "jumpx"};
    for (size_t i=0;i<sizeof counts/sizeof *counts;i++) {
        uint64_t n=counts[i];
        for (unsigned k=0;k<5;k++) {
            int ok=k==0 ? n==7 || n==8 : k==1 ? n>=7 && n<=MAX_ITEMS : k==2 && n==6;
            if (ailig_module_main(623,n,k)!=(ok?ops[k]:UINT64_MAX)) return 0;
        }
        for (size_t k=0;k<sizeof terms/sizeof *terms;k++) {
            uint64_t expected=UINT64_MAX;
            if (n<=MAX_ITEMS) {
                if (k==0 && n==2) expected=recipe_word(ret,sizeof ret);
                if (k==1 && n>=4) expected=recipe_word(jump,sizeof jump);
                if (k==2 && n>=10) expected=recipe_word(branch,sizeof branch);
            }
            if (ailig_module_main(631,cir_word(terms[k],strlen(terms[k])),n)!=expected) return 0;
        }
        for (size_t j=0;j<sizeof counts/sizeof *counts;j++) {
            uint64_t close=counts[j],expected=UINT64_MAX;
            if (n>=10 && n<=MAX_ITEMS && close>=5 && close<=n-5)
                expected=close|((close+2)<<21)|((close+4)<<42);
            if (ailig_module_main(639,n,close)!=expected) return 0;
            expected=UINT64_MAX;
            if (n<=MAX_ITEMS && close<=MAX_ITEMS && (!n || (n&1)))
                expected=2*close<n ? 2*close : UINT64_MAX-1;
            if (ailig_module_main(647,n,close)!=expected) return 0;
        }
        for (unsigned c=0;c<=256;c++)
            if (ailig_module_main(655,c,n)!=(c=='0' && n>1)) return 0;
    }
    const char *tokens[]={"bool","u32","u64","call","true","false","", "boolx","u64x"};
    for (unsigned i=0;i<sizeof tokens/sizeof *tokens;i++)
      for (unsigned event=0;event<8;event++) for (unsigned len=0;len<10;len++) {
        uint64_t word=cir_word(tokens[i],strlen(tokens[i]));
        unsigned expected=i<6 && event==1 && len==strlen(tokens[i]) ? i+1 : 0;
        if (ailig_module_main(663,word,((uint64_t)event<<32)|len)!=expected) return 0;
      }
    return 1;
}

/* Independent schema words and arithmetic/recipe boundary oracles. */
static int validator_plans(void) {
    #include "cir_validation_text.h"
    for (unsigned i=0;i<=VS_COUNT;i++) for (unsigned j=0;j<=16;j++) {
        uint64_t expected=0;
        if (i<VS_COUNT && j<16) {
            size_t n=strlen(validation_text[i]);
            for (unsigned k=0;k<8 && j*8+k<n;k++)
                expected|=(uint64_t)(unsigned char)validation_text[i][j*8+k]<<(8*k);
        }
        if (ailig_module_main(791,i,j)!=expected) return 0;
    }
    const uint64_t counts[]={0,1,2,3,4,5,7,8,9,10,MAX_ITEMS,MAX_ITEMS+1,UINT64_MAX};
    const uint8_t call[]={9,64,68}, lit[]={10,65,68}, unary[]={10,66,68},
        binary[]={10,67,68}, ret[]={12,64}, jump[]={13,65}, branch[]={14,66,67,68};
    for (unsigned action=0;action<5;action++) {
        for (unsigned j=0;j<sizeof counts/sizeof *counts;j++) {
            uint64_t n=counts[j],expected=UINT64_MAX;
            if (action==1 && n<=MAX_ITEMS) expected=recipe_word(call,sizeof call);
            if (action==2 && n==1) expected=recipe_word(lit,sizeof lit);
            if (!action && n==1) expected=recipe_word(unary,sizeof unary);
            if (!action && n==2) expected=recipe_word(binary,sizeof binary);
            if (ailig_module_main(799,action,n)!=expected) return 0;
            expected=UINT64_MAX;
            if (n>=1 && n<=3) {
                if (action==1) expected=recipe_word(ret,sizeof ret);
                if (action==2) expected=recipe_word(jump,sizeof jump);
                if (action==3) expected=recipe_word(branch,sizeof branch);
            }
            if (ailig_module_main(807,action,n)!=expected) return 0;
            expected=UINT64_MAX;
            if (action==1 && !n) expected=VS_VALUE;
            if (action==2 && n<=1) expected=VS_LEFT+n;
            if (action==4 && n>=1 && n<=3) expected=VS_BOOL+n-1;
            if (ailig_module_main(839,action,n)!=expected) return 0;
            expected=action>=1 && action<=3 && action==n?action:0;
            if (ailig_module_main(831,action,n)!=expected) return 0;
        }
    }
    const uint32_t nodes[]={0,1,2,7,CJ_MAX_NODES-1,CJ_MAX_NODES,CJ_MAX_NODES+1,UINT32_MAX};
    for (unsigned i=0;i<sizeof nodes/sizeof *nodes;i++)
      for (unsigned j=0;j<sizeof nodes/sizeof *nodes;j++) for (unsigned flag=0;flag<3;flag++) {
        uint64_t index=nodes[i],span=nodes[j],expected=UINT64_MAX;
        if (index && index<span && span<=CJ_MAX_NODES && flag<=1) expected=(UINT64_C(1)<<32)|index;
        if (ailig_module_main(815,((uint64_t)flag<<32)|index,span)!=expected) return 0;
      }
    const uint32_t sizes[]={0,1,2,65,66,67,68,100,128,CIR_LIMIT,CIR_LIMIT+1,UINT32_MAX};
    for (unsigned i=0;i<sizeof sizes/sizeof *sizes;i++)
      for (unsigned j=0;j<sizeof sizes/sizeof *sizes;j++)
        for (unsigned k=0;k<sizeof sizes/sizeof *sizes;k++)
          for (unsigned l=0;l<sizeof sizes/sizeof *sizes;l++) {
            uint64_t total=sizes[i],key=sizes[j],off=sizes[k],width=sizes[l],expected=UINT64_MAX;
            if (total<=CIR_LIMIT && key && key<off && width==66 && off+width<total)
                expected=((total-off-width)<<32)|(key-1);
            if (ailig_module_main(823,(total<<32)|key,(off<<32)|width)!=expected) return 0;
          }
    for (unsigned flags=0;flags<10;flags++) for (unsigned r=0;r<2;r++) {
        uint64_t expected=flags>7 || r?0:flags&1?2:flags&2?3:flags&4?0:1;
        if (ailig_module_main(847,flags,r)!=expected) return 0;
    }
    for (unsigned part=0;part<4;part++) for (unsigned len=0;len<12;len++)
      for (unsigned byte=0;byte<=256;byte++) {
        uint64_t expected=UINT64_MAX;
        if (part<=2 && len<=10 && byte>0 && byte<=255) {
            if (byte=='.') {
                if (len && part<2) expected=3|((uint64_t)(part+1)<<8);
            } else if (len<8 || (part==2 && len<10))
                expected=(len<8?1:2)|((uint64_t)part<<8)|((uint64_t)(len+1)<<16);
        }
        if (ailig_module_main(855,part|((uint64_t)len<<8),byte)!=expected) return 0;
      }
    return 1;
}

/* All scalar AMD64 formats, ABI entries and boundary recipes. The hosted
   strings are independently compared to the words in the AILIG object. */
static int amd64_plans(void) {
    #include "amd64_formats.h"
    for (unsigned i=0;i<=AMD64_FORMAT_COUNT;i++) for (unsigned j=0;j<=16;j++) {
        uint64_t expected=0;
        if (i<AMD64_FORMAT_COUNT && j<16) {
            size_t n=strlen(amd64_formats[i]);
            for (unsigned k=0;k<8 && j*8+k<n;k++)
                expected|=(uint64_t)(unsigned char)amd64_formats[i][j*8+k]<<(8*k);
        }
        if (ailig_module_main(727,i,j)!=expected) return 0;
    }
    for (unsigned i=0;i<=AMD64_EXPORTS;i++) for (unsigned j=0;j<=5;j++) {
        struct bootstrap_export e;
        uint64_t expected=0;
        if (i<AMD64_EXPORTS && j<5) {
            if (!export_amd64(i,&e)) return 0;
            if (j==4) expected=e.argc|((uint64_t)e.optional<<8);
            else {
                const char *word=j<2?e.component+8*j:e.entry+8*(j-2);
                for (unsigned k=0;k<8;k++)
                    expected|=(uint64_t)(unsigned char)word[k]<<(8*k);
            }
        }
        if (ailig_module_main(735,i,j)!=expected) return 0;
    }
    const uint64_t counts[]={0,1,2,5,6,7,8,9,15,16,17,MAX_ITEMS-1,MAX_ITEMS,
                             CJ_MAX_NODES,CJ_MAX_NODES+1,UINT64_MAX};
    const uint64_t sizes[]={0,1,7,8,15,16,24,32,8*MAX_ITEMS,8*MAX_ITEMS+16,
                            8*CJ_MAX_NODES,8*CJ_MAX_NODES+8,UINT64_MAX};
    for (unsigned i=0;i<sizeof sizes/sizeof *sizes;i++)
      for (unsigned j=0;j<sizeof counts/sizeof *counts;j++) {
        uint64_t base=sizes[i],n=counts[j],expected=UINT64_MAX;
        if (!(base&7) && base<=8*CJ_MAX_NODES && n<=CJ_MAX_NODES &&
            n<=(8*CJ_MAX_NODES-base)/8) expected=base+8*n;
        if (ailig_module_main(743,base,n)!=expected) return 0;
        expected=UINT64_MAX;
        if (!(base&15) && base<=8*MAX_ITEMS && n<MAX_ITEMS) {
            if (n<6) expected=n;
            else if (8*(n-5)<=base) expected=((n==6?UINT64_C(1):UINT64_C(2))<<32)|8*(n-6);
        }
        if (ailig_module_main(759,base,n)!=expected) return 0;
        expected=UINT64_MAX;
        if ((base&15)==8 && base<=8*CJ_MAX_NODES+8 && n<MAX_ITEMS)
            expected=n<6?n:(UINT64_C(1)<<32)|(base+8*(n-5));
        if (ailig_module_main(767,base,n)!=expected) return 0;
      }
    const uint8_t branch[]={28,65,29,66}, lit[]={21,65,23}, call[]={64,65,23},
                  scalar[]={22,66,65,23}, suffix0[]={34}, suffix1[]={34,35},
                  suffix2[]={34,36}, suffix3[]={34,35,36};
    const uint64_t term[]={UINT64_MAX,27,64,recipe_word(branch,sizeof branch)};
    const uint64_t suffix[]={recipe_word(suffix0,sizeof suffix0),recipe_word(suffix1,sizeof suffix1),
                             recipe_word(suffix2,sizeof suffix2),recipe_word(suffix3,sizeof suffix3)};
    for (unsigned action=0;action<6;action++) {
        for (unsigned r=0;r<2;r++) {
            if (ailig_module_main(751,action,r)!=(action<4 && !r?term[action]:UINT64_MAX) ||
                ailig_module_main(783,action,r)!=(action<4 && !r?suffix[action]:UINT64_MAX)) return 0;
        }
        for (unsigned i=0;i<sizeof counts/sizeof *counts;i++) {
            uint64_t n=counts[i],expected=UINT64_MAX;
            if (action==0 && n>=1 && n<=2) expected=recipe_word(scalar,sizeof scalar);
            if (action==1 && n<=MAX_ITEMS) expected=recipe_word(call,sizeof call);
            if (action==2 && n==1) expected=recipe_word(lit,sizeof lit);
            if (ailig_module_main(775,action,n)!=expected) return 0;
        }
    }
    return 1;
}

/* Independent shape, binding, recipe, and row interval oracles. */
static int aggregate_serialization(void) {
    const uint64_t bounds[]={0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,
                              262143,262144,MAX_ITEMS-1,MAX_ITEMS,MAX_ITEMS+1,UINT64_MAX};
    const unsigned char block[]={29,64,30,65,31,66,1};
    for (size_t i=0;i<sizeof bounds/sizeof *bounds;i++) {
        uint64_t n=bounds[i];
        for (unsigned mode=0;mode<5;mode++) {
            uint64_t base=mode==0?4:5+mode, first=mode==2?4:3;
            uint64_t expected=UINT64_MAX;
            if (mode<=2 && n>=base && n<=MAX_ITEMS) {
                uint64_t span=n-base;
                if (!span || span%4==3) expected=first|(((span+1)/4)<<8);
            }
            if (ailig_module_main(671,n,mode)!=expected) return 0;
            if (ailig_module_main(695,n,mode)!=(mode==0 && n>=2 && n<=MAX_ITEMS ?
                recipe_word(block,sizeof block):UINT64_MAX)) return 0;
            for (unsigned flags=0;flags<8;flags++) {
                expected=UINT64_MAX;
                if (n<262144 && flags<6) {
                    uint64_t seq=flags>=3?27:28;
                    seq|=UINT64_C(10)<<8;
                    if (n) seq=(seq<<8)|3;
                    expected=(seq<<32)|(4*(n+1)+flags%3);
                }
                if (ailig_module_main(679,n,flags)!=expected) return 0;
            }
            const unsigned codes[]={64,34,65,65};
            expected=UINT64_MAX;
            if (mode<4 && n<MAX_ITEMS) expected=n?((uint64_t)codes[mode]<<8)|3:codes[mode];
            if (ailig_module_main(703,mode,n)!=expected) return 0;
        }
    }
    const uint32_t edges[]={0,1,2,3,4,MAX_ITEMS-1,MAX_ITEMS,MAX_ITEMS+1,UINT32_MAX};
    for (size_t i=0;i<sizeof edges/sizeof *edges;i++)
      for (size_t j=0;j<sizeof edges/sizeof *edges;j++)
        for (size_t k=0;k<sizeof edges/sizeof *edges;k++)
          for (unsigned mode=0;mode<3;mode++) {
            uint64_t cur=edges[i],stop=edges[j],limit=edges[k],expected=UINT64_MAX;
            if (mode<=1 && limit<=MAX_ITEMS && cur+1<stop && stop+mode<=limit)
                expected=stop+mode;
            if (ailig_module_main(687,(stop<<32)|cur,((uint64_t)mode<<32)|limit)!=expected) return 0;
          }
    for (unsigned state=0;state<5;state++) for (unsigned tag=0;tag<6;tag++) {
        uint64_t expected=state>2 || tag>3 ? UINT64_MAX :
            state==0 && tag==2 ? 1 : state==1 && tag==3 ? 2 : state;
        if (ailig_module_main(711,state,tag)!=expected) return 0;
    }
    const char *tokens[]={"export","value","param",":","->","exportx","valuex",""};
    const unsigned events[]={1,1,1,3,4};
    for (unsigned i=0;i<sizeof tokens/sizeof *tokens;i++)
      for (unsigned event=0;event<8;event++) for (unsigned len=0;len<9;len++) {
        unsigned expected=i<5 && event==events[i] && len==strlen(tokens[i])? i+1 : 0;
        if (ailig_module_main(719,cir_word(tokens[i],strlen(tokens[i])),
                              ((uint64_t)event<<32)|len)!=expected) return 0;
      }
    return 1;
}

static int metadata(void) {
    const char src[] = "{\"a\":[1,{},[false]],\"b\":true}";
    char strings[sizeof src];
    memcpy(strings, src, sizeof src);
    struct cj_parser p = {.src=src, .size=sizeof(src)-1, .strings=strings};
    const unsigned expected[][4] = {
        /* byte offset, length, subtree size, direct members */
        {0,29,9,2}, {1,3,1,0}, {5,14,5,3}, {6,1,1,0},
        {8,2,1,0}, {11,7,2,1}, {12,5,1,0}, {20,3,1,0}, {24,4,1,0}
    };
    int ok = cj_parse(&p,0) && p.pos == p.size && p.used == sizeof expected / sizeof *expected;
    for (size_t i=0; ok && i<p.used; ++i) {
        node v = p.nodes+i;
        ok = cj_raw(v) == src+expected[i][0] && v->bytes == expected[i][1] &&
             v->span == expected[i][2] && v->count == expected[i][3];
    }
    cj_release_nodes(&p);
    return ok;
}

static int fields(void) {
    const char src[] = "{\"a\":{\"ab\":0},\"aa\":[{},1],\"ab\":\"found\",\"z\":{}}";
    char strings[sizeof src];
    memcpy(strings, src, sizeof src);
    struct cj_parser p = {.src=src, .size=sizeof(src)-1, .strings=strings};
    int ok = cj_parse(&p,0) && p.pos == p.size;
    node root = p.nodes;
    ok = ok && shape(root,"a aa ab z") && !shape(root,"a aa ab") &&
         !shape(root,"a ab aa z") && !shape(root,"a aa ab z zz") &&
         !shape(root,"a aa abc z") && !shape(root,"a aa a z") &&
         !shape(root,"a  aa ab z") && !shape(root,"") &&
         shape(member(root,"a"),"ab") && shape(member(root,"z"),"") &&
         !shape(member(root,"aa"),"") && !member(root,"") &&
         !member(root,"aaa") && !member(root,"zz") && !member(root,"b") &&
         !strcmp(str_field(root,"ab"),"found") && !member(member(root,"aa"),"ab");
    cj_release_nodes(&p);
    return ok;
}

/* Independent schema-bank oracle: vary nested lengths and every schema
   cross-pair. Compare published offsets with the legacy name lookup. */
static int schema_projections(void) {
    #include "cir_validation_text.h"
    unsigned checked=0;
    for (unsigned schema=VS_PRIMITIVE;schema<=VS_LINKED;schema++) {
        for (unsigned variant=0;variant<4;variant++) {
            char src[4096],strings[4096],keys[VS_CAP],names[8][VS_CAP];
            strcpy(keys,validation_text[schema]);
            size_t used=0;
            src[used++]='{';
            unsigned count=0;
            for (char *k=strtok(keys," ");k;k=strtok(NULL," ")) {
                if (count>=8) return 0;
                strcpy(names[count],k);
                const char *value=variant==0?"0":variant==1?"[1,{\"x\":[true,false]}]":
                    variant==2?"{\"a\":{\"b\":[0,1]},\"z\":{}}":"\"text\"";
                used+=(size_t)snprintf(src+used,sizeof src-used,"%s\"%s\":%s",count?",":"",k,value);
                count++;
            }
            src[used++]='}';src[used]=0;
            memcpy(strings,src,used+1);
            struct cj_parser p={.src=src,.size=used,.strings=strings};
            int ok=cj_parse(&p,0) && p.pos==used;
            for (unsigned candidate=VS_PRIMITIVE;ok && candidate<=VS_LINKED;candidate++) {
                struct cir_projection view;
                unsigned n=1;
                for (const char *k=validation_text[candidate];*k;k++) if (*k==' ') n++;
                int accepted=project_shape(p.nodes,candidate,n,&view);
                if (accepted!=(candidate==schema)) { ok=0; break; }
                if (accepted) {
                    for (unsigned i=0;i<count;i++)
                        if (project_at(&view,i)!=member(p.nodes,names[i])) ok=0;
                    if (project_shape(p.nodes,candidate,count-1,&view) ||
                        project_shape(p.nodes,candidate,count+1,&view)) ok=0;
                }
                checked++;
            }
            cj_release_nodes(&p);
            if (!ok) return 0;
        }
    }
    printf("CIR schema projection: %u cross-schema cases with independent member offsets\n",checked);
    return 1;
}


static int wide_fields(void) {
    char src[8192],schema[1024],strings[8192],key[16];
    size_t used=0,n=0;
    src[used++]='{';
    for (unsigned i=0;i<128;i++) {
        used+=(size_t)snprintf(src+used,sizeof src-used,"%s\"k%03u\":[%u,{}]",i?",":"",i,i);
        n+=(size_t)snprintf(schema+n,sizeof schema-n,"%sk%03u",i?" ":"",i);
    }
    src[used++]='}';src[used]=0;
    memcpy(strings,src,used+1);
    struct cj_parser p={.src=src,.size=used,.strings=strings};
    int ok=cj_parse(&p,0) && p.pos==used && shape(p.nodes,schema);
    for (unsigned i=0;ok && i<128;i++) {
        snprintf(key,sizeof key,"k%03u",i);
        node v=member(p.nodes,key);
        ok=v && *cj_raw(v)=='[' && cj_count(v)==2 && cj_span(v)==3 &&
            shape(v+2,"");
    }
    ok=ok && !member(p.nodes,"k128") && !member(p.nodes,"k000x") && !member(p.nodes,"j");
    schema[n++]=' ';schema[n]=0;
    ok=ok && !shape(p.nodes,schema);
    cj_release_nodes(&p);
    return ok;
}

static int descriptor(const struct cir_check *c, const char *src, unsigned expected) {
    size_t length = strlen(src);
    struct cj_parser p = {.src=src, .size=length, .strings=malloc(length+1)};
    if (!p.strings) exit(2);
    memcpy(p.strings,src,length+1);
    int ok = cj_parse(&p,0) && p.pos == length &&
        (c ? port_type(c,p.nodes) : primitive_type(p.nodes)) == expected;
    cj_release_nodes(&p);
    free(p.strings);
    return ok;
}

static int types(void) {
    char src[160], hashes[3][65];
    struct cir_check c = {0};
    const char *names[] = {"bool","u32","u64","u8","i32","u128","boolx","u32extra9",""};
    for (size_t i=0; i<sizeof names/sizeof *names; ++i) {
        snprintf(src,sizeof src,"{\"kind\":\"primitive\",\"name\":\"%s\"}",names[i]);
        if (!descriptor(NULL,src,i<3 ? i+1 : 0)) return 0;
    }
    if (!descriptor(NULL,"{\"kind\":\"primitivX\",\"name\":\"bool\"}",0) ||
        !descriptor(NULL,"{\"kind\":\"primitive\",\"name\":false}",0)) return 0;
    for (unsigned i=0; i<3; ++i) {
        memset(hashes[i],'a',64);
        hashes[i][63] = 'b'+i;
        hashes[i][64] = 0;
        c.hash[i+1] = hashes[i];
    }
    for (unsigned i=0; i<3; ++i) {
        snprintf(src,sizeof src,"{\"type_sha256\":\"%.64s\"}",hashes[i]);
        if (!descriptor(&c,src,i+1)) return 0;
        for (unsigned j=0; j<64; ++j) {
            char *byte = strchr(src,':')+2+j;
            *byte = 'f';
            if (!descriptor(&c,src,0)) return 0;
            *byte = hashes[i][j];
        }
        if (i == 2) {
            snprintf(src,sizeof src,"{\"type_sha256\":\"%.64s0\"}",hashes[i]);
            if (!descriptor(&c,src,0)) return 0;
            snprintf(src,sizeof src,"{\"type_sha256\":\"%.64s\"}",hashes[i]);
        }
        c.hash[i+1] = NULL;
        if (!descriptor(&c,src,0)) return 0;
        c.hash[i+1] = hashes[i];
    }
    return descriptor(&c,"{}",0) && descriptor(&c,"{\"type_sha256\":\"abc\"}",0);
}

static int policy(void) {
    static const struct {
        const char *raw;
        unsigned type;
        int accepted;
        uint64_t value;
    } cases[] = {
        {"true",T_BOOL,1,1}, {"false",T_BOOL,1,0}, {"0",T_BOOL,0,0},
        {"4294967295",T_U32,1,UINT32_MAX}, {"4294967296",T_U32,0,0},
        {"18446744073709551615",T_U64,1,UINT64_MAX},
        {"18446744073709551616",T_U64,0,0}, {"true",T_U64,0,0}
    };
    for (size_t i=0; i<sizeof cases/sizeof *cases; ++i) {
        struct cj v = {.raw=cases[i].raw, .bytes=strlen(cases[i].raw)};
        uint64_t value = 0;
        if (cir_literal(&v,cases[i].type,&value) != cases[i].accepted ||
            (cases[i].accepted && value != cases[i].value)) return 0;
    }
    if (cir_operation("call.pure") != 1 || cir_operation("call.purex") ||
        cir_operation("const.u64") != 2 || cir_operation("const") ||
        cir_terminator("jump") != 2 || cir_terminator("branch") != 3 ||
        cir_terminator("return") != 1 || cir_terminator("returns")) return 0;
    for (unsigned i=2; i<=36; ++i) {
        uint64_t plan = ailig_declaration_body(51,i,0,0,0);
        if (!(plan & 255) || !(plan >> 56) || (plan >> 56)>16) return 0;
    }
    return ailig_declaration_body(40,cir_label("ailig"),cir_label("function"),1,3)==1 &&
           !ailig_declaration_body(40,cir_label("ailig"),cir_label("function"),0,3) &&
           !ailig_declaration_body(41,3,0,1,1) &&
           ailig_declaration_body(42,MAX_ITEMS-1,1,0,0)==1 &&
           !ailig_declaration_body(42,MAX_ITEMS,1,0,0) &&
           !ailig_declaration_body(42,MAX_ITEMS+1,0,0,0) &&
           ailig_declaration_body(43,'t',1,1,0)==2 &&
           !ailig_declaration_body(43,'f',1,1,0) &&
           !ailig_declaration_body(44,2,2,1,3) &&
           ailig_declaration_body(44,2,2,0,3)==1 &&
           ailig_declaration_body(45,cir_label(":value"),cir_label("param:"),11,0)==3 &&
           !ailig_declaration_body(50,1,0,1,0) &&
           !ailig_declaration_body(51,37,0,0,0) &&
           !ailig_declaration_body(52,cir_label("i32"),0,0,0) &&
           !ailig_declaration_body(53,cir_label("ref.load"),'x',0,0) &&
           ailig_declaration_body(54,2,4,5,3)==((UINT64_C(32)<<32)|24);
}

/* Independent reference transition and packer; compare intermediate
   descriptors as well as semantic opcode result, including invalid
   transitions and the extended final component. */
static int mnemonic_projections(void) {
    const char *names[]={"","x",".","..","a.","a.b","a..b","a.b.","a.b.c.d",
        "call.pure","call.purex","const","const.","const.u64","const.u32","const.bool",
        "u64.add.wrapping","u64.sub.checked","u64.mul.wrapping","u32.add.checked",
        "u64.div.checked","u64.rem.checked","u64.and","u32.or","u64.xor",
        "u64.shl","u64.shr","u64.eq","u64.lt","u64.le","u64.ne","u64.ge","u64.gt",
        "bool.not","bool.and","bool.or","return","returns","jump","branch","branchx",
        "param:value","param:","x:value","param:x:value","abcdefgh","abcdefghi",
        "abcdefgh.abcdefgh.abcdefghij","abcdefgh.abcdefgh.abcdefghijk",
        "abcdefghi.b.c","a.abcdefghi.c","a.b.1234567890","a.b.12345678901"};
    unsigned checked=0;
    for (unsigned i=0;i<sizeof names/sizeof *names;i++) {
        const char *name=names[i];size_t n=strlen(name);
        unsigned op=(unsigned)ailig_declaration_body(46,n==9?cir_word(name,8):0,
            n==9?(unsigned char)name[8]:0,n>=6?cir_word(name,6):0,0);
        uint64_t label=n<=8?cir_word(name,n):0;
        if (cir_operation(name)!=op || cir_label(name)!=label ||
            cir_terminator(name)!=ailig_declaration_body(48,label,0,0,0)) return 0;
#ifdef AILIG_NATIVE_TEMP
        uint64_t mode=n>=6?ailig_declaration_body(45,cir_word(name+n-6,6),cir_word(name,6),n,0):0;
        if (cir_name_class(4,name,NULL)!=mode) return 0;
#endif
        for (unsigned a=0;a<=3;a++) for (unsigned b=0;b<=3;b++) for (unsigned out=0;out<=3;out++) {
            uint64_t expected[4],actual[4]={UINT64_MAX,UINT64_MAX,UINT64_MAX,UINT64_MAX};
            int valid=scalar_mnemonic_reference(name,a,b,out,expected);
            if (scalar_mnemonic(name,a,b,out,actual)!=valid ||
                (valid && memcmp(actual,expected,sizeof actual))) {
                fprintf(stderr,"mnemonic mismatch %s (%u,%u,%u)\n",name,a,b,out);
                return 0;
            }
            uint64_t recipe=valid?ailig_declaration_body(37,expected[0],expected[2],expected[1],expected[3]):0;
            if (scalar_operation(name,a,b,out)!=recipe) return 0;
            checked++;
        }
    }
    uint64_t bad[4];
    if (scalar_mnemonic("u64.add.wrapping",4,3,3,bad) ||
        scalar_mnemonic("u64.add.wrapping",3,4,3,bad) ||
        scalar_mnemonic("u64.add.wrapping",3,3,4,bad)) return 0;
    printf("CIR mnemonic projection: %u descriptor/recipe cases\n",checked);
    return 1;
}

static int signature_projections(void) {
    const char *primitive[]={"{\"kind\":\"primitive\",\"name\":\"bool\"}",
        "{\"kind\":\"primitive\",\"name\":\"u32\"}",
        "{\"kind\":\"primitive\",\"name\":\"u64\"}"};
    const char *invalid[]={"0","[]","{}","{\"kind\":\"primitive\",\"name\":\"i64\"}",
        "{\"kind\":\"primitive\",\"name\":\"u64x\"}",
        "{\"kind\":\"primitivex\",\"name\":\"u64\"}",
        "{\"kind\":\"primitive\",\"name\":42}",
        "{\"kind\":\"primitive\",\"name\":\"u64\",\"z\":0}"};
    unsigned checked=0;
#ifdef AILIG_NATIVE_TEMP
    struct cir_check retained={0};
#endif
    for (unsigned variant=0;variant<16;variant++) {
        unsigned count=variant==0?0:variant<=3?1:variant==4?3:variant==5?128:2;
        char src[8192],strings[8192];size_t used=0;
        src[used++]='[';
        unsigned expected[128],needed=0;
        for (unsigned i=0;i<count;i++) {
            unsigned tag=(variant<=3?variant-1:i%3);
            expected[i]=tag+1;needed|=1u<<tag;
            const char *item=variant>=8 && i==1?invalid[variant-8]:primitive[tag];
            used+=(size_t)snprintf(src+used,sizeof src-used,"%s%s",i?",":"",item);
        }
        src[used++]=']';src[used]=0;memcpy(strings,src,used+1);
        struct cj_parser p={.src=src,.size=used,.strings=strings};
        if (!cj_parse(&p,0) || p.pos!=used) return 0;
        for (unsigned mask=0;mask<8;mask++) {
            struct parameter table[129];
            memset(table,0xa5,sizeof table);
            int valid=variant<8 && (mask&needed)==needed;
            int one=signature_types(p.nodes,mask,NULL,0);
            int two=signature_types(p.nodes,mask,table,1);
            int ok=one==valid && two==valid;
#ifdef AILIG_NATIVE_TEMP
            for (unsigned t=0;t<3;t++) retained.hash[t+1]=(mask&(1u<<t))?primitive[t]:NULL;
            size_t before=retained.parameter_workspace.bytes;
            int owned=declaration_ports_owned(&retained,p.nodes,1);
            if (owned!=valid || retained.parameter_workspace.bytes<before ||
                (owned && count && memcmp(retained.params,table,count*sizeof(*table)))) ok=0;
#endif
            if (valid) for (unsigned i=0;i<count;i++) {
                if (parameter_type(&table[i])!=expected[i] || table[i].length) ok=0;
                for (unsigned j=0;j<NAME_LIMIT;j++) if (table[i].name[j]) ok=0;
            }
            const unsigned char *guard=(const unsigned char *)&table[count];
            for (unsigned j=0;j<sizeof table[count];j++) if (guard[j]!=0xa5) ok=0;
            if (!ok) { fprintf(stderr,"signature projection variant=%u mask=%u expected=%d validate=%d materialize=%d first=%llu\n",variant,mask,valid,one,two,(unsigned long long)table[0].type); cj_release_nodes(&p); return 0; }
            checked+=2;
        }
        cj_release_nodes(&p);
    }
#ifdef AILIG_NATIVE_TEMP
    if (ailig_region_resize_v1(&retained.parameter_workspace,0,0,ailig_temp_resize)) return 0;
    puts("CIR retained signature workspace: 128 differential cases, reuse");
#endif
    printf("CIR signature parameter projection: %u mask/materialization cases\n",checked);
    return 1;
}

/* Named-port projection and bulk binding: test exact names and type
   catalog, order, guard record, long arrays, both scope value modes,
   and reference resolution against the portable lookup oracle. */
static int named_port_projections(void) {
    char hashes[3][65];
    for (unsigned i=0;i<3;i++) { memset(hashes[i],'a'+i,64);hashes[i][64]=0; }
    char maxname[97],longname[98];memset(maxname,'a',96);maxname[96]=0;
    memset(longname,'a',97);longname[97]=0;
    unsigned checked=0,lookups=0;
#ifdef AILIG_NATIVE_TEMP
    struct cir_check retained={0};
#endif
    for (unsigned variant=0;variant<12;variant++) {
        unsigned count=variant==0?0:variant==1?128:variant==2?1:2;
        char *src=malloc(32768),*strings=malloc(32768);
        if (!src || !strings) exit(2);
        char names[128][98];unsigned tags[128],needed=0;size_t used=0;
        src[used++]='[';
        for (unsigned i=0;i<count;i++) {
            unsigned tag=i%3;tags[i]=tag+1;needed|=1u<<tag;
            snprintf(names[i],sizeof names[i],"p%03u",i);
            if (variant==2) strcpy(names[i],maxname);
            if (variant==3) strcpy(names[i],i?"ab":"a");
            if (variant==4) strcpy(names[i],"same");
            if (variant==5) strcpy(names[i],i?"a":"b");
            if (variant==6 && i==1) strcpy(names[i],longname);
            if (variant==7 && i==1) strcpy(names[i],"9bad");
            if (variant==8 && i==1) names[i][0]=0;
            const char *hash=variant==9 && i==1?"unknown":hashes[tag];
            if (variant==10 && i==1)
                used+=(size_t)snprintf(src+used,32768-used,"%s{\"name\":\"%s\",\"type_sha256\":\"%s\",\"z\":0}",i?",":"",names[i],hash);
            else if (variant==11 && i==1)
                used+=(size_t)snprintf(src+used,32768-used,"%s{\"name\":0,\"type_sha256\":\"%s\"}",i?",":"",hash);
            else
                used+=(size_t)snprintf(src+used,32768-used,"%s{\"name\":\"%s\",\"type_sha256\":\"%s\"}",i?",":"",names[i],hash);
        }
        src[used++]=']';src[used]=0;memcpy(strings,src,used+1);
        struct cj_parser p={.src=src,.size=used,.strings=strings};
        if (!cj_parse(&p,0) || p.pos!=used) return 0;
        for (unsigned mask=0;mask<8;mask++) {
            struct cir_check c={0};
            for (unsigned t=0;t<3;t++) c.hash[t+1]=(mask&(1u<<t))?hashes[t]:NULL;
            struct parameter records[129];
            memset(records,0xa5,sizeof records);
            int valid=variant<4 && (mask&needed)==needed;
            int got=named_ports(&c,p.nodes,records),ok=got==valid;
#ifdef AILIG_NATIVE_TEMP
            for (unsigned t=0;t<3;t++) retained.hash[t+1]=c.hash[t+1];
            size_t before=retained.parameter_workspace.bytes;
            int owned=declaration_ports_owned(&retained,p.nodes,0);
            if (owned!=valid || retained.parameter_workspace.bytes<before ||
                (owned && count && memcmp(retained.params,records,count*sizeof(*records)))) ok=0;
#endif
            if (valid && got) {
                for (unsigned i=0;i<count;i++) {
                    if (parameter_type(records+i)!=tags[i] || records[i].length!=strlen(names[i]) ||
                        memcmp(records[i].name,names[i],records[i].length)) ok=0;
                    for (unsigned j=records[i].length;j<NAME_LIMIT;j++) if (records[i].name[j]) ok=0;
                }
                struct scope *locals=scope_new(),*args=scope_new();
                if (!locals || !args) exit(2);
                if (scope_from_parameters(locals,records,count,0,0)!=1 ||
                    scope_from_parameters(args,records,count,1,24)!=1) ok=0;
#ifdef AILIG_NATIVE_TEMP
                struct parameter arena[131]={{0}};
                memcpy(arena+1,records,count*sizeof(*records));
                struct signature rows[]={{0,0},{0,((uint64_t)count<<32)|1},{0,count+1}};
                struct scope *bound_type=scope_new(),*bound_stack=scope_new();
                if (!bound_type || !bound_stack ||
                    scope_from_signature_arena(bound_type,rows,3,arena,count+2,1,count,0,0)!=1 ||
                    scope_from_signature_arena(bound_stack,rows,3,arena,count+2,1,count,1,24)!=1) ok=0;
                for (unsigned i=0;ok && i<count;i++) {
                    if (scope_get(bound_type,names[i],strlen(names[i]))!=tags[i] ||
                        scope_get(bound_stack,names[i],strlen(names[i]))!=24+8*i) ok=0;
                }
                scope_free(bound_type);scope_free(bound_stack);
#endif
                for (unsigned i=0;ok && i<count;i++) {
                    char srcname[110];
                    if (scope_get(locals,names[i],strlen(names[i]))!=tags[i] ||
                        scope_get(args,names[i],strlen(names[i]))!=24+8*i) ok=0;
                    snprintf(srcname,sizeof srcname,"%.96s:value",names[i]);
                    if (cir_binding(locals,args,srcname)!=tags[i] ||
                        cir_binding(locals,args,srcname)!=cir_binding_reference(locals,args,srcname)) ok=0;
                    snprintf(srcname,sizeof srcname,"param:%.96s",names[i]);
                    if (cir_binding(locals,args,srcname)!=24+8*i ||
                        cir_binding(locals,args,srcname)!=cir_binding_reference(locals,args,srcname)) ok=0;
                    lookups+=2;
                }
                scope_free(locals);scope_free(args);
            }
            const unsigned char *guard=(const unsigned char *)&records[count];
            for (unsigned j=0;j<sizeof records[count];j++) if (guard[j]!=0xa5) ok=0;
            if (!ok) { fprintf(stderr,"named port projection variant=%u mask=%u expected=%d got=%d\n",variant,mask,valid,got);return 0; }
            checked++;
        }
        cj_release_nodes(&p);free(strings);free(src);
    }
#ifdef AILIG_NATIVE_TEMP
    if (ailig_region_resize_v1(&retained.parameter_workspace,0,0,ailig_temp_resize)) return 0;
    puts("CIR retained named-port workspace: 96 differential cases, reuse");
#endif
    struct scope *local=scope_new(),*param=scope_new();
    if (!local || !param) exit(2);
    if (scope_put(local,"param:x",7,11)!=1 || scope_put(param,"x:value",7,22)!=1 ||
        scope_put(param,"y:value",7,33)!=1) return 0;
    const char *queries[]={"param:x:value","param:y:value","param:z:value","param:","",
        "x:value","x:valuex","averylongname:value","param:y","param:value","value","param:x:value:value"};
    for (unsigned i=0;i<sizeof queries/sizeof *queries;i++) {
        if (cir_binding(local,param,queries[i])!=cir_binding_reference(local,param,queries[i])) return 0;
        lookups++;
    }
    if (cir_binding(local,param,"param:x:value")!=11 ||
        cir_binding(local,param,"param:y:value")!=33 ||
        cir_binding(NULL,NULL,"param:y:value")!=UINT64_MAX) return 0;
    scope_free(local);scope_free(param);
    printf("CIR named ports: %u catalog/order/extent cases; %u reference lookups\n",checked,lookups);
    return 1;
}

static int argument_projections(void) {
    struct cir_check c={0};
    char hashes[3][65];
    for (unsigned t=0;t<3;t++) { memset(hashes[t],'a'+t,64);hashes[t][64]=0;c.hash[t+1]=hashes[t]; }
    c.locals=scope_new();c.parameters=scope_new();
    if (!c.locals || !c.parameters ||
        scope_put(c.locals,"x",1,T_U64)!=1 || scope_put(c.parameters,"y",1,T_BOOL)!=1 ||
        scope_put(c.locals,"param:z",7,T_U32)!=1 || scope_put(c.parameters,"z:value",7,T_BOOL)!=1) return 0;
    unsigned cases=0;
    for (unsigned named=0;named<2;named++) for (unsigned variant=0;variant<13;variant++) {
        unsigned count=variant==0?0:variant==1?128:3;
        char *raw=malloc(32768),*strings=malloc(32768);
        struct parameter *params=calloc(count+1,sizeof(*params)),*other=calloc(count+1,sizeof(*other));
        if (!raw || !strings || !params || !other) exit(2);
        size_t used=0;raw[used++]='[';
        for (unsigned i=0;i<count;i++) {
            unsigned k=i%3;
            unsigned t=k==0?T_U64:k==1?T_BOOL:T_U32;
            const char *ref=k==0?"x:value":k==1?"param:y":"param:z:value";
            char name[32];snprintf(name,sizeof name,"arg%04u",i);
            if (variant==2 && i==1) ref="missing:value";
            if (variant==3 && i==1) ref="param:z:value"; /* local wins */
            if (variant==4 && i==1) t=T_U32;
            if (variant==5 && i==1) ref="param:";
            if (variant==6 && i==1) strcpy(name,"arg00001");
            if (variant==7 && i==1) strcpy(name,"arg0002");
            if (variant==8 && i==1) strcpy(name,"arg001");
            if (variant==9 && i==1) ref="x";
            if (variant==10 && i==1) ref="param:y:value";
            const char *hash=variant==11 && i==1?hashes[T_U32-1]:hashes[t-1];
            if (named)
                used+=(size_t)snprintf(raw+used,32768-used,"%s{\"name\":\"%s\",\"source\":\"%s\",\"type_sha256\":\"%s\"}",i?",":"",name,ref,hash);
            else
                used+=(size_t)snprintf(raw+used,32768-used,"%s{\"source\":\"%s\",\"type_sha256\":\"%s\"}",i?",":"",ref,hash);
            params[i].type=t;other[i].type=t;
            if (variant==12 && i==1) params[i].type=T_U32;
        }
        raw[used++]=']';raw[used]=0;memcpy(strings,raw,used+1);
        struct cj_parser p={.src=raw,.size=used,.strings=strings};
        if (!cj_parse(&p,0) || p.pos!=used) return 0;
        int oracle=arguments_reference(&c,p.nodes,params,count,named);
        int got=arguments_match(&c,p.nodes,params,count,named);
        int same=entry_signature_match(params,other,count);
        if (oracle!=got || same!=(variant!=12) || !entry_signature_match(params,params,count)) {
            fprintf(stderr,"argument projection named=%u variant=%u native=%d reference=%d signature=%d\n",named,variant,got,oracle,same);return 0;
        }
        if ((variant==0 || variant==1) && !got) return 0;
#ifdef AILIG_NATIVE_TEMP
        /* Use a nonzero parameter offset, retain an unrelated sentinel,
           and ensure invalid target metadata never produces an edge ID. */
        struct parameter *arena=calloc(count+2,sizeof(*arena));
        if (!arena) exit(2);
        arena[0].type=T_BOOL;memcpy(arena+1,params,count*sizeof(*params));
        arena[count+1].type=T_U64;
        struct scope ids={.used=5};
        struct records table={.ids=&ids,.params=arena,.params_used=count+2};
        uint64_t selected[]={3,1,count,T_U64};
        uint64_t bound=bound_arguments_verified(&c,p.nodes,&table,selected,named?T_U64:0);
        if (bound!=(oracle?4:0)) return 0;
        selected[0]=5;
        if (bound_arguments_verified(&c,p.nodes,&table,selected,named?T_U64:0)) return 0;
        selected[0]=3;selected[1]=count+3;
        if (bound_arguments_verified(&c,p.nodes,&table,selected,named?T_U64:0)) return 0;
        selected[1]=1;selected[2]=count+1;
        if (bound_arguments_verified(&c,p.nodes,&table,selected,named?T_U64:0)) return 0;
        selected[2]=count;
        if (named && bound_arguments_verified(&c,p.nodes,&table,selected,T_BOOL)) return 0;
        free(arena);
        if (variant<=1) {
            uint64_t base=named?ailig_module_main(87,1,count):24;
            uint64_t pairs[258];
            memset(pairs,0xa5,sizeof pairs);
            if (!arguments_plan(p.nodes,c.locals,c.parameters,count,2+named,
                (struct ailig_word_region_v1){pairs,2*count,8,1},
                (struct ailig_word_region_v1){&base,1,8,0})) return 0;
            for (unsigned i=0;i<count;i++) {
                unsigned k=i%3;
                uint64_t source=k==0?T_U64:k==1?T_BOOL:T_U32;
                uint64_t place=ailig_module_main(named?759:743,base,i);
                if (pairs[2*i]!=source || pairs[2*i+1]!=place) return 0;
            }
            if (pairs[2*count]!=UINT64_C(0xa5a5a5a5a5a5a5a5)) return 0;
        }
#endif
        if (count && arguments_match(&c,p.nodes,params,count-1,named)) return 0;
        cases++;cj_release_nodes(&p);free(raw);free(strings);free(params);free(other);
    }
    scope_free(c.locals);scope_free(c.parameters);
#ifdef AILIG_NATIVE_TEMP
    puts("CIR bound argument metadata: 117 cases");
#endif
    printf("CIR arguments and entry signatures: %u differential array/signature cases\n",cases);
    return 1;
}

static int object_array_projections(void) {
    unsigned cases=0,frames=0,exports=0;
    for (unsigned variant=0;variant<9;variant++) {
        unsigned count=variant==0?0:variant==1?128:2;
        char *raw=malloc(32768),*strings=malloc(32768);
        if (!raw || !strings) exit(2);
        size_t size=0;raw[size++]='[';
        for (unsigned i=0;i<count;i++) {
            char name[100];snprintf(name,sizeof name,"b%03u",i);
            if (variant==2) strcpy(name,i?"ab":"a");
            if (variant==3) strcpy(name,"repeat");
            if (variant==4) strcpy(name,i?"a":"b");
            if (variant==5 && i) strcpy(name,"9bad");
            if (variant==6 && i) { memset(name,'a',97);name[97]=0; }
            if (variant==7 && i) name[0]=0;
            const char *key=variant==8 && i?"other":"operations";
            size+=(size_t)snprintf(raw+size,32768-size,"%s{\"name\":\"%s\",\"%s\":[0,1],\"parameters\":[2],\"terminator\":{}}",i?",":"",name,key);
        }
        raw[size++]=']';raw[size]=0;memcpy(strings,raw,size+1);
        struct cj_parser p={.src=raw,.size=size,.strings=strings};
        if (!cj_parse(&p,0) || p.pos!=size) return 0;
        struct cir_array_index idx={0};
        int got=cir_index_open(&idx,p.nodes,VS_BLOCK,4,1,1),valid=variant<=2;
        if (got!=valid) {
            fprintf(stderr,"object index variant=%u expected=%d got=%d\n",variant,valid,got);return 0;
        }
        if (got) {
            size_t i=0;
            for (node b=p.nodes+1;b<cj_end(p.nodes);b=cj_next(b,cj_end(p.nodes)),++i) {
                struct cir_projection oracle,row=cir_index_row(&idx,i);
                if (!project_shape(b,VS_BLOCK,4,&oracle) || row.object!=b ||
                    memcmp(oracle.field,row.field,4*sizeof(uint64_t))) return 0;
            }
            if (count) {
                struct scope *names=scope_new();
                uint32_t bases[129];
                memset(bases,0xa5,sizeof bases);
                unsigned end=0;
                if (!names || block_frame_index(names,&idx,bases,&end)!=1 || end!=24*count) return 0;
                for (unsigned j=0;j<count;j++) {
                    struct cir_projection row=cir_index_row(&idx,j);
                    const char *name=project_string(&row,0);
                    if (bases[j]!=24*j || scope_get(names,name,strlen(name))!=j) return 0;
                }
                if (bases[count]!=UINT32_C(0xa5a5a5a5)) return 0;
#ifdef AILIG_NATIVE_TEMP
                memset(bases,0xa5,sizeof bases);end=0;
                if (amd64_verified_frame(&idx,bases,&end)!=1 || end!=24*count) return 0;
                for (unsigned j=0;j<count;j++) if (bases[j]!=24*j) return 0;
                if (bases[count]!=UINT32_C(0xa5a5a5a5)) return 0;
#endif
                scope_free(names);frames++;
            }
            cir_index_close(&idx);
        }
        cases++;cj_release_nodes(&p);free(raw);free(strings);
    }
    const char *entries[]={"[\"a\",\"c\"]","[\"a\"]","[\"a\",\"b\",\"c\"]","[\"c\",\"a\"]",
        "[\"a\",\"c\",\"c\"]","[]","[0,\"c\"]","[\"a\",\"cc\"]"};
    for (unsigned variant=0;variant<sizeof entries/sizeof *entries;variant++) {
        char raw[512],strings[512];
        int size=snprintf(raw,sizeof raw,"[[{\"export\":true,\"name\":\"a\",\"type_sha256\":\"x\"},{\"export\":false,\"name\":\"b\",\"type_sha256\":\"x\"},{\"export\":true,\"name\":\"c\",\"type_sha256\":\"x\"}],%s]",entries[variant]);
        if (size<0 || (size_t)size>=sizeof raw) return 0;
        memcpy(strings,raw,(size_t)size+1);
        struct cj_parser p={.src=raw,.size=(size_t)size,.strings=strings};
        if (!cj_parse(&p,0) || p.pos!=(size_t)size) return 0;
        node functions=p.nodes+1,entry=cj_end(functions);
        struct cir_array_index idx={0};
        if (cir_index_open(&idx,functions,VS_FUNCTION,3,2,1)!=1) return 0;
        if (cir_exports_match(&idx,entry)!=(variant<=1)) {
            fprintf(stderr,"export index variant=%u\n",variant);return 0;
        }
        exports++;cir_index_close(&idx);cj_release_nodes(&p);
    }
    printf("CIR collective indexes: %u schema/order cases; %u frame schedules; %u export schedules\n",cases,frames,exports);
    return 1;
}

static int collective_recipe_projections(void) {
    struct cir_check c={0};
    char hashes[3][65];
    for (unsigned t=0;t<3;t++) { memset(hashes[t],'a'+t,64);hashes[t][64]=0;c.hash[t+1]=hashes[t]; }
    unsigned checked=0,terms=0;
    for (unsigned variant=0;variant<10;variant++) {
        unsigned count=variant==0?0:variant==1?128:3;
        char *raw=malloc(65536),*strings=malloc(65536);
        if (!raw || !strings) exit(2);
        size_t n=0;raw[n++]='[';
        for (unsigned i=0;i<count;i++) {
            unsigned k=i%3,arity=k==0?2:k==1?1:2;
            const char *family=k==0?"call.pure":k==1?"const.u64":"u64.add.wrapping";
            const char *inputs=arity==1?"[0]":"[0,1]";
            const char *effects=variant==2 && i==1?"[0]":"[]";
            const char *name=variant==3 && i==1?"9bad":"result";
            const char *port=variant==4 && i==1?"wrong":"value";
            const char *hash=variant==5 && i==1?hashes[0]+1:hashes[2];
            if (variant==6 && i==1) inputs="[]";
            if (variant==7 && i==1) family="call.pure";
            const char *field=variant==8 && i==1?"outputz":"outputs";
            if (k==0)
                n+=(size_t)snprintf(raw+n,65536-n,"%s{\"callee\":\"f\",\"effects\":%s,\"id\":\"%s\",\"inputs\":%s,\"op\":\"%s\",\"%s\":[{\"name\":\"%s\",\"type_sha256\":\"%s\"}]}",i?",":"",effects,name,inputs,family,field,port,hash);
            else
                n+=(size_t)snprintf(raw+n,65536-n,"%s{\"effects\":%s,\"id\":\"%s\",\"inputs\":%s,\"op\":\"%s\",\"%s\":[{\"name\":\"%s\",\"type_sha256\":\"%s\"}]}",i?",":"",effects,name,inputs,family,field,port,hash);
        }
        raw[n++]=']';raw[n]=0;memcpy(strings,raw,n+1);
        struct cj_parser parser={.src=raw,.size=n,.strings=strings};
        if (!cj_parse(&parser,0) || parser.pos!=n) return 0;
        if (variant==9) c.hash[T_U64]=NULL;
        struct cir_recipe_index idx={0};
        int valid=variant<2,got=cir_recipe_open(&c,&idx,parser.nodes,0,T_U64);
        if (got!=valid) { fprintf(stderr,"collective operation variant=%u expected=%d got=%d\n",variant,valid,got);return 0; }
        if (got) {
            size_t i=0;
            for (node item=parser.nodes+1;item<cj_end(parser.nodes);item=cj_next(item,cj_end(parser.nodes)),++i) {
                struct cir_op_view ref,view=recipe_operation_at(&idx,i);
                if (!project_operation(item,&ref) || ref.inputs!=view.inputs || ref.outputs!=view.outputs ||
                    ref.effects!=view.effects || ref.schema!=view.schema || strcmp(ref.id,view.id) ||
                    strcmp(ref.op,view.op) || strcmp(ref.callee,view.callee)) return 0;
                unsigned family=cir_operation(ref.op),argc=cj_count(ref.inputs);
                if (idx.plans[3*i]!=ailig_module_main(799,family,argc)>>8 ||
                    idx.plans[3*i+1]!=ailig_module_main(775,family,argc) ||
                    idx.plans[3*i+2]!=T_U64) return 0;
            }
            cir_recipe_close(&idx);
        }
        c.hash[T_U64]=hashes[2];checked++;
        cj_release_nodes(&parser);free(raw);free(strings);
    }
    const char *examples[]={
        "{\"kind\":\"return\",\"value\":0}",
        "{\"arguments\":[],\"kind\":\"jump\",\"target\":\"a\"}",
        "{\"condition\":0,\"false_arguments\":[],\"false_target\":\"a\",\"kind\":\"branch\",\"true_arguments\":[],\"true_target\":\"ab\"}",
        "{\"condition\":0,\"false_arguments\":[],\"false_target\":\"a\",\"kind\":\"branch\",\"true_arguments\":[],\"true_target\":\"a\"}",
        "{\"kind\":\"jump\",\"value\":0}",
        "{\"kind\":\"retur\",\"value\":0}",
        "{\"kind\":\"return\",\"valuex\":0}"
    };
    for (unsigned v=0;v<sizeof examples/sizeof *examples;v++) {
        char strings[512];size_t n=strlen(examples[v]);memcpy(strings,examples[v],n+1);
        struct cj_parser parser={.src=examples[v],.size=n,.strings=strings};
        if (!cj_parse(&parser,0) || parser.pos!=n) return 0;
        struct cir_recipe_index idx={0};
        int got=cir_recipe_open(&c,&idx,parser.nodes,1,T_U64);
        if (got!=(v<3)) { fprintf(stderr,"collective terminator variant=%u got=%d\n",v,got);return 0; }
        if (got) {
            struct cir_term_view ref,t=recipe_terminator_at(&idx);
            if (!project_terminator(parser.nodes,&ref) || t.schema!=ref.schema || strcmp(t.kind,ref.kind) ||
                t.value!=ref.value || t.condition!=ref.condition || t.yes_args!=ref.yes_args || t.no_args!=ref.no_args) return 0;
            unsigned family=cir_terminator(ref.kind);
            if (idx.plans[0]!=ailig_module_main(807,family,T_U64)>>8 ||
                idx.plans[1]!=ailig_module_main(751,family,0)) return 0;
            cir_recipe_close(&idx);
        }
        terms++;cj_release_nodes(&parser);
    }
    printf("CIR collective recipes: %u operation arrays, %u terminator cases\n",checked,terms);
    return 1;
}

#ifdef AILIG_NATIVE_TEMP
static int local_effect_continuations(void) {
    struct cir_check c={0};
    char hash[65];memset(hash,'c',64);hash[64]=0;c.hash[T_U64]=hash;
    unsigned cases=0;
    for (unsigned variant=0;variant<10;variant++) {
        size_t count=variant==0?0:variant==1?128:3;
        char *raw=malloc(65536),*strings=malloc(65536);
        if (!raw || !strings) exit(2);
        size_t n=0;raw[n++]='[';
        for (size_t i=0;i<count;i++) {
            char name[101];snprintf(name,sizeof name,"item%04zu",variant==2?0:i);
            if ((variant==3 || variant==9) && i==1) strcpy(name,"param");
            if ((variant==4 || variant==7) && i==1) {size_t len=variant==4?97:96;memset(name,'x',len);name[len]=0;}
            n+=(size_t)snprintf(raw+n,65536-n,"%s{\"effects\":[],\"id\":\"%s\",\"inputs\":[0],\"op\":\"const.u64\",\"outputs\":[{\"name\":\"value\",\"type_sha256\":\"%s\"}]}",i?",":"",name,hash);
        }
        raw[n++]=']';raw[n]=0;memcpy(strings,raw,n+1);
        struct cj_parser parser={.src=raw,.size=n,.strings=strings};
        if (!cj_parse(&parser,0) || parser.pos!=n) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
        struct cir_recipe_index idx={0};
        int opened=cir_recipe_open(&c,&idx,parser.nodes,0,T_U64);
        if (variant==4 && opened==0) {cj_release_nodes(&parser);free(raw);free(strings);cases++;continue;}
        if (opened!=1) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
        c.parameters=scope_new();c.locals=scope_new();
        if (!c.parameters || !c.locals || scope_put(c.parameters,variant==9?"other":"value",5,T_U64)!=1) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
        int expected=variant<2 || variant>4;
        int got=cir_local_scope_open(&c,&idx);
        if (got!=expected) {fprintf(stderr,"local index variant=%u got=%d\n",variant,got);return 0;}
        if (got) {
            for (size_t i=0;i<count;i++) {
                struct cir_op_view d=recipe_operation_at(&idx,i);
                if (scope_get(c.locals,d.id,strlen(d.id))!=UINT64_MAX) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
            }
            uint64_t ctx[4]={0};
            if (count && cir_binding(c.locals,c.parameters,"item0000:value")!=UINT64_MAX) return 0;
            if (variant==5) {
                if (cir_effect_step(&idx,c.locals,0,ctx)!=65) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
                ctx[3]=0;
                if (cir_effect_step(&idx,c.locals,0,ctx)!=0 || scope_get(c.locals,"item0000",8)!=UINT64_MAX) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
            } else if (variant==6) {
                if (cir_effect_step(&idx,c.locals,0,ctx)!=65) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
                ctx[2]=64;ctx[3]=1;
                if (cir_effect_step(&idx,c.locals,0,ctx)!=0 || scope_get(c.locals,"item0000",8)!=UINT64_MAX) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
            } else {
                for (size_t i=0;i<count;i++) {
                    uint64_t req=cir_effect_step(&idx,c.locals,0,ctx);
                    if (req!=65 || ctx[0]!=i) {fprintf(stderr,"effect cursor variant=%u at=%zu req=%llu\n",variant,i,(unsigned long long)req);return 0;}
                    for (size_t j=i?i-1:0;j<count && j<=i+1;j++) {
                        struct cir_op_view d=recipe_operation_at(&idx,j);
                        uint64_t val=scope_get(c.locals,d.id,strlen(d.id));
                        if (val!=(j<i?T_U64:UINT64_MAX)) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
                    }
                    ctx[3]=1;
                }
                if (cir_effect_step(&idx,c.locals,0,ctx)!=1) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
                if (count && cir_binding(c.locals,c.parameters,"item0000:value")!=T_U64) return 0;
                for (size_t i=0;i<count;i++) {
                    struct cir_op_view d=recipe_operation_at(&idx,i);
                    if (scope_get(c.locals,d.id,strlen(d.id))!=T_U64) {fprintf(stderr,"local effect assertion line %d variant %u\n",__LINE__,variant);return 0;}
                }
            }
        }
        scope_free(c.locals);scope_free(c.parameters);cir_recipe_close(&idx);
        cj_release_nodes(&parser);free(raw);free(strings);cases++;
    }
    printf("CIR ordered local index and continuation: %u cases\n",cases);
    return 1;
}
static int scalar_effect_projections(void) {
    struct cir_check c={0};
    char hashes[3][65];
    for (unsigned t=0;t<3;t++) {memset(hashes[t],'a'+t,64);hashes[t][64]=0;c.hash[t+1]=hashes[t];}
    c.locals=scope_new();c.parameters=scope_new();
    if (!c.locals || !c.parameters || scope_put(c.locals,"x",1,T_U64)!=1 ||
        scope_put(c.parameters,"flag",4,T_BOOL)!=1 || scope_put(c.parameters,"y",1,T_U32)!=1) return 0;
    const char *refs[]={"x:value","param:flag","param:y","missing:value","x:value","param:flag","x:value"};
    unsigned tags[]={T_U64,T_BOOL,T_U32,T_U64,T_U32,T_BOOL,T_U64};
    unsigned cases=0,fused=0;
    for (unsigned v=0;v<7;v++) for (unsigned mode=0;mode<3;mode++) {
        unsigned count=mode==2?2:1;
        const char *first=mode==1?"value":mode==2?"left":"";
        if (v==5) first="wrong";
        char raw[512],strings[512];int n;
        if (!mode) n=snprintf(raw,sizeof raw,"{\"source\":\"%s\",\"type_sha256\":\"%s\"}",refs[v],hashes[tags[v]-1]);
        else if (mode==1) n=snprintf(raw,sizeof raw,"[{\"name\":\"%s\",\"source\":\"%s\",\"type_sha256\":\"%s\"}]",first,refs[v],hashes[tags[v]-1]);
        else n=snprintf(raw,sizeof raw,"[{\"name\":\"%s\",\"source\":\"%s\",\"type_sha256\":\"%s\"},{\"name\":\"%s\",\"source\":\"param:y\",\"type_sha256\":\"%s\"}]",first,refs[v],hashes[tags[v]-1],v==6?"left":"right",hashes[T_U32-1]);
        memcpy(strings,raw,(size_t)n+1);
        struct cj_parser parser={.src=raw,.size=(size_t)n,.strings=strings};
        if (!cj_parse(&parser,0) || parser.pos!=(size_t)n) return 0;
        uint64_t types[2]={0};int got=scalar_operands_plan(&c,parser.nodes,count,mode!=0,types);
        int want=v!=3 && v!=4 && !(v==5 && mode) && !(v==6 && mode==2);
        if (got!=want || (got && (types[0]!=tags[v] || (count==2 && types[1]!=T_U32)))) {
            fprintf(stderr,"scalar operand case %u mode %u got %d want %d\n",v,mode,got,want);return 0;
        }
        const char *names[]={"bool.not","u32.not","u64.not","u32.add.wrapping","u64.add.wrapping",
            "u32.eq","u64.eq","u64.extend","u32.truncate","u32.add.checked","u64.add.saturating",
            "u32.add.wrappingx","bad",""};
        for (unsigned out=1;out<=3;out++) {
            if (!mode) {
                int expected=got && ailig_module_main(831,types[0],out);
                if (scalar_effect_verified(&c,parser.nodes,count,0,NULL,out)!=expected) return 0;
                fused++;
            } else for (unsigned k=0;k<sizeof names/sizeof *names;k++) {
                int expected=got && scalar_operation(names[k],(unsigned)types[0],(unsigned)types[1],out);
                int actual=scalar_effect_verified(&c,parser.nodes,count,1,names[k],out);
                if (actual!=expected) {
                    fprintf(stderr,"fused scalar v=%u mode=%u op=%s out=%u got=%d expected=%d\n",v,mode,names[k],out,actual,expected);
                    return 0;
                }
                fused++;
            }
        }
        cj_release_nodes(&parser);cases++;
    }
    const char *values[]={"true","false","0","4294967295","4294967296","18446744073709551615","18446744073709551616","true","1","1","1","-1"};
    const char *ops[]={"const.bool","const.bool","const.u32","const.u32","const.u32","const.u64","const.u64","const.u64","const.bool","const.u32","const.u64","const.u64"};
    unsigned types[]={T_BOOL,T_BOOL,T_U32,T_U32,T_U32,T_U64,T_U64,T_U64,T_BOOL,T_U64,T_U64,T_U64};
    for (unsigned v=0;v<sizeof types/sizeof *types;v++) {
        char raw[256],strings[256];
        int n=snprintf(raw,sizeof raw,"[{\"literal\":%s,\"name\":\"%s\",\"type_sha256\":\"%s\"}]",values[v],v==10?"value":"literal",hashes[types[v]-1]);
        memcpy(strings,raw,(size_t)n+1);
        struct cj_parser parser={.src=raw,.size=(size_t)n,.strings=strings};
        int parsed=cj_parse(&parser,0) && parser.pos==(size_t)n;
        int want=v<4 || v==5;
        int got=parsed && scalar_literal_plan(&c,parser.nodes,ops[v],types[v]);
        if (got!=want) {fprintf(stderr,"scalar literal case %u got %d want %d\n",v,got,want);return 0;}
        cj_release_nodes(&parser);cases++;
    }
    scope_free(c.locals);scope_free(c.parameters);
    printf("CIR fused scalar effect verification: %u cases\n",fused);
    printf("CIR native scalar operand and literal effects: %u cases\n",cases);
    return 1;
}

static int declaration_arenas(void) {
    struct records *r=records_new();
    if (!r) return 0;
    size_t total=0;
    struct parameter par[7]={0};
    for (size_t j=0;j<7;j++) {
        par[j].type=UINT64_MAX-j;par[j].length=j==0?0:j==1?96:(uint32_t)j;
        memset(par[j].name,(int)('a'+j),sizeof par[j].name);
    }
    for (unsigned i=0;i<257;i++) {
        char name[16];snprintf(name,sizeof name,"decl%03u",i);
        if (records_put(r,name,strlen(name),UINT64_MAX-i,par,i%7)!=1) return 0;
        total+=i%7;
        if (r->params_used!=total || r->ids->used!=i+1 ||
            r->parameter_owner.base!=r->params || r->signature_owner.base!=r->items ||
            r->parameter_owner.bytes!=r->params_capacity*sizeof(*par) ||
            r->signature_owner.bytes!=r->capacity*sizeof(*r->items)) return 0;
    }
    for (unsigned i=0;i<257;i++) {
        char name[16];snprintf(name,sizeof name,"decl%03u",i);
        uint64_t result;const struct parameter *params;
        if (records_get(r,name,strlen(name),&result,&params)!=(int)(i%7) ||
            result!=UINT64_MAX-i || (i%7?memcmp(params,par,(i%7)*sizeof(*par)):params!=NULL) ||
            records_put(r,name,strlen(name),0,NULL,0)!=0) return 0;
    }
    /* Copy a live borrowed parameter slice even over owner growth. */
    uint64_t result;const struct parameter *params;
    if (records_get(r,"decl006",7,&result,&params)!=6) return 0;
    size_t before=r->params_capacity;
    unsigned copies=0;
    while (r->params_capacity==before) {
        char name[16];snprintf(name,sizeof name,"copy%03u",copies);
        if (records_get(r,"decl006",7,&result,&params)!=6 ||
            records_put(r,name,strlen(name),77,params,6)!=1 ||
            records_get(r,name,strlen(name),&result,&params)!=6 ||
            result!=77 || memcmp(params,par,6*sizeof(*par))) return 0;
        total+=6;copies++;
    }
    uint64_t g=r->parameter_owner.generation;
    par[6].length=97;
    if (records_put(r,"bad",3,0,par,7)!=-1 || r->params_used!=total ||
        r->ids->used!=257+copies || r->parameter_owner.generation!=g ||
        records_put(r,"decl000",7,0,par,7)!=0) return 0;
    if (advance_row(r,257+copies) || records_put(r,"sealed",6,0,NULL,0)!=-1) return 0;
    records_free(r);
    printf("Declaration stages: 257 insertions, 257 lookups, 257 duplicates, %u borrowed copies, 3 rejection cases\n",copies);
    return 1;
}

static int bound_scope_rejections(void) {
    struct parameter arena[]={{.type=T_BOOL,.length=1,.name="z"},
        {.type=T_U64,.length=1,.name="x"},{.type=T_U32,.length=1,.name="y"}};
    struct signature rows[]={{0,UINT64_C(2)<<32|1},{0,UINT64_C(1)<<32}};
    struct scope *s=scope_new();
    if (!s) return 0;
    for (unsigned variant=0;variant<6;variant++) {
        size_t index=variant==0?2:0,count=variant==1?1:2,used=variant==2?2:3;
        unsigned mode=variant==3?2:0;
        if (variant==4) rows[0].range=UINT64_C(2)<<32|UINT32_MAX;
        if (variant==5) arena[2].type=0;
        if (scope_from_signature_arena(s,rows,2,arena,used,index,count,mode,24)!=-1 ||
            s->slots || s->buckets || s->used || s->capacity) return 0;
        rows[0].range=UINT64_C(2)<<32|1;arena[2].type=T_U32;
    }
    if (scope_from_signature_arena(s,rows,2,arena,3,0,2,1,24)!=1 ||
        scope_get(s,"x",1)!=24 || scope_get(s,"y",1)!=32) return 0;
    scope_free(s);
    puts("CIR full-arena scope: six rejections without publication, successful retry");
    return 1;
}

static int projected_document_routes(void) {
    const char *memory="ailig.structured-memory-module/0.4";
    const char *other="ailig.structured-linked-module/0.3";
    unsigned cases=0;
    for (unsigned flags=0;flags<8;flags++) {
        char raw[256];
        snprintf(raw,sizeof raw,"{\"interface\":{\"profile\":\"%s\"},\"schema\":\"%s\"%s}",
            flags&2?"freestanding":"pure",flags&1?memory:other,flags&4?",\"z\":null":"");
        struct cj_parser p={.src=raw,.size=strlen(raw)};
        if (!cj_parse(&p,0) || p.pos!=p.size) {fprintf(stderr,"doc parse flags=%u\n",flags);return 0;}
        for (unsigned want=0;want<2;want++) {
            struct ailig_word_plan_v1 old={.initial={1,want,1,flags},.fuel=128,.program_action=191,.step=ailig_graph_main};
            struct ailig_native_result_v1 expected=ailig_word_machine_v1(&old);
            uint64_t actual=document_request(&p,want,1,1);
            if (expected.status || actual!=expected.value) {
                fprintf(stderr,"doc route flags=%u want=%u got=%llu expected=%llu\n",flags,want,
                    (unsigned long long)actual,(unsigned long long)expected.value);return 0;
            }
            cases++;
            p.pos--;
            if (document_request(&p,want,1,1)!=(UINT64_C(0xffffffff)<<32|6)) {fprintf(stderr,"doc incomplete flags=%u want=%u got=%llx\n",flags,want,(unsigned long long)document_request(&p,want,1,1));return 0;}
            p.pos++;cases++;
        }
        cj_release_nodes(&p);
    }
    const char *invalid[]={"[]","{}","{\"interface\":[]}", "{\"interface\":{\"profile\":0}}",
        "{\"interface\":{\"profile\":\"freestandingx\"},\"schema\":\"ailig.structured-memory-module/0.4x\"}",
        "{\"a\":null,\"schema\":0}"};
    for (unsigned i=0;i<sizeof invalid/sizeof *invalid;i++) {
        struct cj_parser p={.src=invalid[i],.size=strlen(invalid[i])};
        if (!cj_parse(&p,0)) {fprintf(stderr,"doc malformed parse %u\n",i);return 0;}
        unsigned flags=(unsigned)matches_id(str_field(p.nodes,"schema"),VS_MEMORY_SCHEMA) |
            (2u*(unsigned)matches_id(str_field(member(p.nodes,"interface"),"profile"),VS_FREESTANDING)) |
            (4u*(unsigned)(p.has_null!=0));
        struct ailig_word_plan_v1 old={.initial={1,1,1,flags},.fuel=128,.program_action=191,.step=ailig_graph_main};
        struct ailig_native_result_v1 expected=ailig_word_machine_v1(&old);
        uint64_t actual=document_request(&p,1,1,1);
        if (expected.status || actual!=expected.value) {
            fprintf(stderr,"doc malformed route %u got=%llu expected=%llu\n",i,
                (unsigned long long)actual,(unsigned long long)expected.value);return 0;
        }
        cases++;cj_release_nodes(&p);
    }
    printf("CIR projected document classification and extent: %u cases\n",cases);
    return 1;
}

static int retained_body_schedules(void) {
    unsigned cases=0;
    const size_t counts[]={0,1,7,31,128};
    for (unsigned mode=0;mode<2;mode++) for (unsigned retain=0;retain<2;retain++)
      for (unsigned k=0;k<sizeof counts/sizeof *counts;k++) {
        size_t count=counts[k],stride=mode?sizeof(struct cir_verified_block):sizeof(struct cir_verified_cfg);
        struct ailig_region_v1 schedule={0},table={0},reference={0};
        int got=cir_control_schedule_owned(count,mode,retain,stride,&schedule,&table);
        if (!count && !mode && retain) {
            if (got!=-2 || schedule.base || table.base) return 0;
        } else {
            if (got!=1 || cir_control_schedule(count,mode,&reference)!=1 ||
                schedule.bytes!=reference.bytes || memcmp(schedule.base,reference.base,schedule.bytes) ||
                table.bytes!=(retain?count*stride:0)) return 0;
            for (size_t i=0;i<table.bytes;i++) if (((const unsigned char *)table.base)[i]) return 0;
            release_owned_four(&schedule,&table,&reference,NULL);
        }
        cases++;
    }
    struct ailig_region_v1 schedule={0},table={0};
    if (cir_control_schedule_owned(1048576,0,1,1024,&schedule,&table)!=-2 ||
        cir_control_schedule_owned(1,0,1,7,&schedule,&table)!=0 ||
        cir_control_schedule_owned(1,2,1,8,&schedule,&table)!=0 || schedule.base || table.base) return 0;
    cases+=3;
    printf("CIR retained schedule/table ownership: %u cases\n",cases);
    return 1;
}

static int canonical_identity_oracles(void) {
    unsigned cases=0;
    const unsigned schemas[]={VS_TYPE_SCHEMA,VS_INTERFACE_SCHEMA,VS_BODY_SCHEMA,VS_LINKED_SCHEMA};
    for (unsigned t=0;t<4;t++) for (unsigned variant=0;variant<5;variant++) {
        char expected[VS_CAP],base[512],raw[640],digest[65];
        validation_string(schemas[t],expected);
        const char *tag=variant==2?"wrong-schema":expected;
        snprintf(base,sizeof base,"{\"a\":0,\"read_only\":%s,\"schema\":\"%s\"}",
            variant==1?"false":"true",tag);
        sha256_hex(base,strlen(base),digest);
        if (variant==3) digest[0]=digest[0]=='0'?'1':'0';
        snprintf(raw,sizeof raw,"%.*s,\"z_sha256\":\"%s%s\"}",(int)strlen(base)-1,base,digest,variant==4?"0":"");
        struct cj_parser p={.src=raw,.size=strlen(raw)};
        if (!cj_parse(&p,0)) return 0;
        node hash=member(p.nodes,"z_sha256"),ro=member(p.nodes,"read_only"),schema=member(p.nodes,"schema");
        int reference=identity_fields_reference(p.nodes,hash,ro,cj_text(schema),schemas[t]);
        int valid=identity_fields(p.nodes,hash,ro,schema,schemas[t]);
        if (reference!=(variant==0) || valid!=reference) {
            fprintf(stderr,"identity schema=%u variant=%u native=%d reference=%d\n",t,variant,valid,reference);return 0;
        }
        cases++;cj_release_nodes(&p);
    }
    printf("CIR checked identity omission/digest: %u cases\n",cases);
    return 1;
}

static int body_binding_oracles(void) {
    struct scope *functions=scope_new();
    if (!functions || scope_put(functions,"foo",3,0)!=1 || scope_put(functions,"bar",3,1)!=1) return 0;
    const char *variants[]={"{\"blocks\":[],\"function\":\"foo\",\"interface\":{\"x\":1}}",
        "{\"blocks\":[],\"function\":\"bar\",\"interface\":{\"x\":1}}",
        "{\"blocks\":[],\"function\":\"missing\",\"interface\":{\"x\":1}}",
        "{\"blocks\":0,\"function\":\"foo\",\"interface\":{\"x\":1}}",
        "{\"blocks\":[],\"function\":\"foo\",\"interface\":{\"x\":2}}",
        "{\"blocks\":[],\"function\":\"foo\",\"interface\":{\"x\":10}}"};
    const char api_text[]="{\"x\":1}";
    struct cj_parser api={.src=api_text,.size=sizeof api_text-1};
    if (!cj_parse(&api,0)) return 0;
    unsigned cases=0;
    for (unsigned i=0;i<sizeof variants/sizeof *variants;i++) {
        struct cj_parser body={.src=variants[i],.size=strlen(variants[i])};
        if (!cj_parse(&body,0)) return 0;
        struct cir_projection fields={.object=body.nodes};
        fields.field[0]=member(body.nodes,"blocks")-body.nodes;
        fields.field[3]=member(body.nodes,"function")-body.nodes;
        fields.field[4]=member(body.nodes,"interface")-body.nodes;
        for (unsigned index=0;index<3;index++) {
            int got=body_binding_verified(fields,api.nodes,functions,index);
            if (got!=(i<2 && index==i)) {fprintf(stderr,"body binding %u index=%u got=%d\n",i,index,got);return 0;}
            cases++;
        }
        cj_release_nodes(&body);
    }
    cj_release_nodes(&api);scope_free(functions);
    printf("CIR exact body/interface/catalog binding: %u cases\n",cases);
    return 1;
}

static int signature_mark_oracles(void) {
    struct scope *s=scope_new();char a[65],b[65],missing[65];
    memset(a,'a',64);memset(b,'b',64);memset(missing,'c',64);a[64]=b[64]=missing[64]=0;
    size_t used=0;
    if (!s || scope_put(s,a,64,5)!=1 || scope_put(s,b,64,7)!=1) return 0;
    if (signature_mark_verified(s,a,10,&used)!=6 || used!=1 ||
        signature_mark_verified(s,a,10,&used)!=6 || used!=1 ||
        signature_mark_verified(s,missing,10,&used) || used!=1 ||
        signature_mark_verified(s,b,7,&used) || used!=1 ||
        signature_mark_verified(s,b,10,&used)!=8 || used!=2 ||
        signature_mark_verified(s,b,10,&used)!=8 || used!=2 ||
        signature_mark_verified(s,"a",10,&used) || used!=2) return 0;
    scope_free(s);puts("CIR descriptor marking: seven first/reused/missing/range cases");
    return 1;
}

static int paired_branch_effects(void) {
    uint64_t recipe[]={UINT64_C(0x444342),0,0};
    struct cir_recipe_index idx={.count=1,.plans=recipe};
    uint64_t state[4]={0};
    if (cir_effect_step(&idx,NULL,1,state)!=66) return 0;
    state[3]=1;
    if (cir_effect_step(&idx,NULL,1,state)!=67) return 0;
    state[3]=1;
    if (cir_effect_step(&idx,NULL,1,state)!=1) return 0;
    memset(state,0,sizeof state);recipe[0]=67;
    if (cir_effect_step(&idx,NULL,1,state)!=0) return 0;
    memset(state,0,sizeof state);recipe[0]=68;
    if (cir_effect_step(&idx,NULL,1,state)!=0) return 0;
    struct records *r=records_new();
    if (!r || records_put(r,"a",1,0,NULL,0)!=1 ||
        records_put(r,"b",1,0,NULL,0)!=1 || records_put(r,"c",1,0,NULL,0)!=1) return 0;
    char raw[]="[]",strings[]="[]";
    struct cj_parser p={.src=raw,.size=2,.strings=strings};
    if (!cj_parse(&p,0)) return 0;
    struct cir_check c={.blocks=r};
    struct cir_term_view d={.yes="b",.no="missing",.yes_args=p.nodes,.no_args=p.nodes};
    if (check_term_effect(&c,d,"a",67,0) || r->sealed || r->edge_count || r->edges) return 0;
    d.no="c";
    if (!check_term_effect(&c,d,"a",67,0) || !r->sealed || r->edge_count!=2 ||
        r->edges[0]!=1 || r->edges[1]!=2) return 0;
    cj_release_nodes(&p);records_free(r);
    puts("CIR paired branch publication: complete, malformed, rejected and atomic success");
    return 1;
}

static int target_and_csr_projections(void) {
    struct records *r=records_new();
    struct parameter par={.type=T_U64,.length=1,.name="x"};
    if (!r) return 0;
    for (unsigned i=0;i<129;i++) {
        char name[16];snprintf(name,sizeof name,"vertex%03u",i);
        if (records_put(r,name,strlen(name),(i%3)+1,&par,i%2)!=1) return 0;
    }
    unsigned targets=0,stages=0;
    for (unsigned i=0;i<129;i++) {
        char name[16];snprintf(name,sizeof name,"vertex%03u",i);
        uint64_t row[4]={0};
        if (!target_signature_plan(r,name,i%2,(i%3)+1,0,row) || row[0]!=i ||
            row[1]!=i/2 || row[2]!=i%2 || row[3]!=(i%3)+1) {
            fprintf(stderr,"target at %u rejected\n",i);return 0;
        }
        if (!target_signature_plan(r,name,0,0,1,row) || row[0]!=i ||
            target_signature_plan(r,name,2,0,0,row) ||
            target_signature_plan(r,name,i%2,((i+1)%3)+1,0,row)) return 0;
        uint64_t entry=entry_target_verified(r,name,&par,i%2);
        uint64_t mismatched=entry_target_verified(r,name,&par,1-i%2);
        if (entry!=i+1 || mismatched) {
            fprintf(stderr,"entry target %u got %llu mismatch %llu\n",i,
                (unsigned long long)entry,(unsigned long long)mismatched);return 0;
        }
        if (i%2) {
            struct parameter wrong=par;wrong.type=T_BOOL;
            if (entry_target_verified(r,name,&wrong,1)) return 0;
        }
        if (entry_arena_verified(r,name,r,i)!=i+1 ||
            entry_arena_verified(r,name,r,i==128?127:i+1) ||
            entry_arena_verified(r,name,r,129)) return 0;
        targets+=4;
    }
    puts("CIR two-arena entry binding: 387 cases");
    if (entry_target_verified(r,"missing",NULL,0) || entry_target_verified(r,"",NULL,0)) return 0;
    puts("CIR entry target agreement: 324 cases");
    uint64_t row[4]={0};
    if (target_signature_plan(r,"missing",0,0,1,row) ||
        target_signature_plan(r,"",0,0,1,row)) return 0;
    targets+=2;
    uint64_t saved=r->items[0].range;r->items[0].range=UINT64_C(1)<<32 | UINT32_MAX;
    if (target_signature_plan(r,"vertex000",0,0,1,row)) return 0;
    r->items[0].range=saved;targets++;
    uint32_t bad[]={1,129};
    if (append_edges(r,0,bad,2)!=-1 || r->sealed || r->edge_count || r->offsets || r->edges) return 0;
    stages++;
    uint32_t values[1025],expected[1025];size_t used=0,current=0;
    uint32_t offsets[130]={0};
    for (size_t vertex=0;vertex<129;vertex+=3) {
        size_t n=vertex%11+1;
        for (size_t i=0;i<n;i++) values[i]=(uint32_t)((vertex+i+1)%129);
        while (current<vertex) offsets[++current]=(uint32_t)used;
        if (append_edges(r,vertex,values,n)) {fprintf(stderr,"CSR append %zu failed\n",vertex);return 0;}
        memcpy(expected+used,values,n*sizeof(*values));used+=n;
        if (r->row!=current || r->edge_count!=used || r->edge_capacity<used ||
            memcmp(r->edges,expected,used*sizeof(*expected)) ||
            memcmp(r->offsets,offsets,(current+1)*sizeof(*offsets))) return 0;
        stages++;
        if (vertex==0) {
            if (append_edges(r,vertex,values,n)) return 0;
            memcpy(expected+used,values,n*sizeof(*values));used+=n;stages++;
        }
    }
    size_t old_capacity=r->edge_capacity;
    uint64_t generation=r->edge_owner.generation;
    if (append_edges(r,0,values,1)!=-1 || append_edges(r,128,bad,2)!=-1 ||
        r->row!=current || r->edge_count!=used || r->edge_capacity!=old_capacity ||
        r->edge_owner.generation!=generation || memcmp(r->edges,expected,used*sizeof(*expected))) return 0;
    stages+=2;
    while (current<129) offsets[++current]=(uint32_t)used;
    if (advance_row(r,129) || advance_row(r,129) || memcmp(r->offsets,offsets,sizeof offsets) ||
        r->edge_count!=used || r->row!=129 || append_edges(r,128,values,1)!=-1) return 0;
    stages+=3;
    records_free(r);
    r=records_new();
    if (!r || records_put(r,"entry",5,0,NULL,0)!=1 || advance_row(r,1) ||
        r->edge_count || r->edges || r->offsets[0] || r->offsets[1]) return 0;
    records_free(r);stages++;
    printf("CIR destination/signature %u cases; CSR publication %u stages\n",targets,stages);
    return 1;
}

static int amd64_verified_cfg_targets(void) {
    uint32_t offsets[]={0,0,1,3},edges[]={0,1,0};
    struct cir_verified_cfg cfg={.vertices=3,.edge_count=3,.entry=2,.offsets=offsets,
        .edges={edges,sizeof edges,1,0}};
    struct frame_amd64 f={.cfg=&cfg};
    uint64_t branch=28 | (UINT64_C(65)<<8) | (UINT64_C(29)<<16) | (UINT64_C(66)<<24);
    if (!amd64_verified_targets(&f,0,27) || f.target_count!=0 ||
        !amd64_verified_targets(&f,1,64) || f.target_count!=1 || f.targets[0]!=0 ||
        !amd64_verified_targets(&f,2,branch) || f.target_count!=2 ||
        f.targets[0]!=1 || f.targets[1]!=0 ||
        amd64_verified_targets(&f,2,64) || amd64_verified_targets(&f,1,27) ||
        amd64_verified_targets(&f,3,27) || amd64_verified_targets(&f,0,99)) return 0;
    edges[2]=3;
    if (amd64_verified_targets(&f,2,branch)) return 0;
    edges[2]=0;offsets[3]=4;
    if (amd64_verified_targets(&f,2,branch)) return 0;
    offsets[3]=0;
    if (amd64_verified_targets(&f,2,branch)) return 0;
    puts("CIR verified CFG target scheduling: 10 cases");
    return 1;
}

static int amd64_verified_call_schedules(void) {
    unsigned cases=0;
    for (unsigned v=0;v<8;v++) {
        size_t count=v==0?0:v==1?128:3,edge_count=0;
        uint64_t plans[384]={0};
        struct slot slots[128]={0};
        uint32_t edges[129]={0};
        for (size_t i=0;i<count;i++) {
            slots[i].value=UINT64_MAX;
            plans[3*i]=65;
            plans[3*i+1]=i%3==0?1524032:i%3==1?1523989:390152726;
            plans[3*i+2]=T_U64;
            if (i%3==0) edges[edge_count++]=(uint32_t)(i%7);
        }
        size_t available=edge_count;
        if (v==2) available=0;
        if (v==3) edges[0]=7;
        if (v==5) plans[4]=UINT64_MAX;
        if (v==6) slots[1].value=0;
        if (v==7) edges[available++]=0;
        uint64_t base=v==4?UINT64_MAX:24;
        const struct ailig_word_region_v1 grants[]={{count?plans:NULL,3*count,8,1},
            {count?slots:NULL,14*count,8,1},{available?edges:NULL,available,4,0},{NULL,0,4,1}};
        const struct ailig_word_plan_v1 plan={.initial={count,base,7},
            .regions=grants,.region_count=4,.fuel=128+128*count,.program_action=181,.step=ailig_graph_main};
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
        uint64_t want=v<2 || v==7?edge_count+1:0;
        if (got.status || got.value!=want) {
            fprintf(stderr,"AMD64 graph slot schedule %u: %llu/%llu want %llu\n",v,
                (unsigned long long)got.status,(unsigned long long)got.value,(unsigned long long)want);return 0;
        }
        if (want) for (size_t i=0,j=0;i<count;i++) {
            if (slots[i].value!=24+8*i ||
                plans[3*i]!=(i%3==0?edges[j++]:UINT64_MAX)) return 0;
        }
        cases++;
    }
    printf("CIR verified AMD64 call and slot schedule: %u cases\n",cases);
    return 1;
}

#endif

static int interface_decisions(void) {
    const uint64_t plans[]={0,1,2,258,0};
    for (unsigned i=0;i<sizeof plans/sizeof *plans;i++)
        if (ailig_module_main(239,i,0)!=plans[i]) return 0;
    if (ailig_module_main(247,0,1) || ailig_module_main(247,20,0) ||
        ailig_module_main(247,20,1)!=1 || ailig_module_main(247,20,2)!=2 ||
        ailig_module_main(247,20,3)!=UINT64_MAX ||
        ailig_module_main(247,CIR_LIMIT+1,1)!=UINT64_MAX) return 0;
    struct cir_type types[4]={0};
    const struct cir_type *sorted[]={types,types+1,types+2,types+3};
    const char *keys[]={"b","a","a"};
    for (unsigned i=0;i<3;i++) {
        strcpy(types[i].hash,keys[i]);
        emit(&types[i].json,"\"%s\"",keys[i]);
    }
    struct json_buf api={0};
    emit(&api,"{\"module\":\"test\"");
    finish_interface(&api,DOC_RECORD,sorted,4);
    int valid=!api.error && api.data && strstr(api.data,"\"types\":[\"a\",\"b\"]}")!=NULL;
    discard_json(&api);
    for (unsigned i=0;i<4;i++) discard_json(&types[i].json);
    return valid;
}

#ifdef AILIG_NATIVE_TEMP
static int normalized_source_oracles(void) {
    const char alphabet[]={'x','\r','\n',0};
    for (unsigned len=1;len<=5;len++) for (unsigned bits=0;bits<(1u<<(2*len));bits++) {
        char input[5],expected[7];
        for (unsigned i=0;i<len;i++) input[i]=alphabet[(bits>>(2*i))&3];
        struct ailig_region_v1 owner={0};
        unsigned lines=0;
        int got=normalize_source(input,len,&lines,&owner);
        if (memchr(input,0,len)) {
            if (got!=-1 || owner.base || owner.bytes) return 0;
            continue;
        }
        unsigned n=0;
        for (unsigned i=0;i<len;i++)
            if (input[i]!='\r' || i+1==len || input[i+1]!='\n') expected[n++]=input[i];
        if (!n || expected[n-1]!='\n') expected[n++]='\n';
        expected[n]=0;
        unsigned count=0;
        for (unsigned i=0;i<n;i++) count+=expected[i]==10;
        int ok=lines==count && got==(int)n && owner.bytes==len+2 && !memcmp(owner.base,expected,n+1);
        if (ailig_region_resize_v1(&owner,0,0,ailig_temp_resize) || !ok) return 0;
    }
    return 1;
}

static int document_byte_oracles(void) {
    if (!normalized_source_oracles()) return 0;
    char a[]="ailig 0.4\n", b[]="ailig 0.4";
    for (size_t n=0;n<=sizeof a;n++) for(size_t m=0;m<=sizeof b;m++) {
        unsigned eq=n==m && !memcmp(a,b,n);
        unsigned prefix=n>=m && !memcmp(a,b,m);
        if(document_bytes_effect(a,n,b,m,0,0)!=eq ||
           document_bytes_effect(a,n,b,m,1,0)!=prefix) return 0;
    }
    for (size_t cap=0;cap<=8;cap++) for(size_t n=0;n<=8;n++) for(unsigned newline=0;newline<=1;newline++) {
        char bytes[8],expected[8];
        memset(bytes,'x',sizeof bytes);if(n && newline)bytes[n-1]='\n';
        memcpy(expected,bytes,sizeof bytes);
        size_t answer=0;
        if(n<cap) {
            size_t end=n+(!n || !newline);
            if(end<cap){if(end>n)expected[n]='\n';expected[end]=0;answer=end;}
        }
        if(document_bytes_effect(bytes,cap,NULL,0,2,n)!=answer ||
           memcmp(bytes,expected,sizeof bytes)) return 0;
    }
    puts("Document byte plan: 264 exact/prefix comparisons and 162 newline/NUL extent cases");
    return 1;
}

static int sha_grant_oracles(void) {
    uint64_t words[100];
    char out[65], sentinel[65];
    memset(sentinel,0x5a,sizeof sentinel);
    for (unsigned mode=0;mode<6;mode++) {
        memcpy(out,sentinel,sizeof out);
        const char *abc="abc";
        size_t split=mode<3?3:mode-3;
        struct ailig_native_result_v1 got=sha_plan_run(abc,split,abc+split,3-split,words,
            mode==0?99:100,out,mode==1?64:65,mode==2?8:100000);
        if (mode<3) {
            if ((!got.status && got.value) || memcmp(out,sentinel,sizeof out)) return 0;
        } else {
            if (got.status || got.value!=1 || strcmp(out,"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")) return 0;
        }
    }
    memcpy(out,sentinel,sizeof out);
    struct ailig_native_result_v1 got=sha_plan_run(NULL,1,NULL,0,words,100,out,65,100000);
    if (got.status!=2 || memcmp(out,sentinel,sizeof out)) return 0;
    got=sha_plan_run(out,3,NULL,0,words,100,out,65,100000);
    if (got.status!=2 || memcmp(out,sentinel,sizeof out)) return 0;
    puts("SHA plan: independent digest, short workspace/output, fuel, invalid input and alias oracles");
    return 1;
}

static int output_publication_oracles(void) {
    char bytes[16]={0}, other[16]={0};
    struct layout_output out={bytes,0,sizeof bytes};
    struct json_buf buf={.data=bytes,.len=15,.cap=sizeof bytes,.borrowed=1};
    if (!output_ready(&out) || output_publication(&out,&buf,1,0)!=1 || out.length!=15) return 0;
    if (output_ready(&out)) return 0;
    out.length=0;
    bytes[15]=1;
    if (output_finish(&out,&buf,0)!=-2 || out.length || out.data!=bytes) return 0;
    bytes[15]=0;
    if (output_finish(&out,&buf,-1)!=-1 || out.length || out.data!=bytes) return 0;
    for (unsigned mode=0;mode<8;mode++) {
        out=(struct layout_output){bytes,0,sizeof bytes};
        buf=(struct json_buf){.data=bytes,.len=15,.cap=sizeof bytes,.borrowed=1};
        if(mode==0)buf.len=16;
        if(mode==1)buf.cap=15;
        if(mode==2)buf.data=other;
        if(mode==3)buf.data=NULL;
        if(mode==4)buf.borrowed=0;
        if(mode==5)out.capacity=0;
        if(mode==6)out.length=3;
        if(mode==7)out.capacity=CIR_LIMIT+2;
        size_t before=out.length;
        if(output_publication(&out,&buf,1,0) || out.length!=before) return 0;
        if(output_publication(&out,&buf,1,-2)!=3 || out.length!=before) return 0;
    }
    out=(struct layout_output){0};
    buf=(struct json_buf){.data=bytes,.len=15,.cap=16,.heap_output=1};
    if (!output_ready(&out) || output_publication(&out,&buf,1,0)!=1 || out.length!=15) return 0;
    puts("Output publication: borrowed/heap, exact extent, invalid metadata, failure and terminator oracles");
    return 1;
}
#endif

static int split_digest(void) {
    char data[130], left[130], right[130], expected[65], actual[65];
    for (size_t i=0;i<sizeof data;i++) data[i]=(char)i;
    for (size_t n=0;n<=sizeof data;n++) {
        sha256_hex(data,n,expected);
        for (size_t i=0;i<=n;i++) {
            memcpy(left,data,i);
            memcpy(right,data+i,n-i);
            sha256_parts(left,i,right,n-i,actual);
            if (strcmp(actual,expected)) return 0;
        }
    }
    return 1;
}

static int document_decisions(void) {
    const uint64_t grow=UINT64_C(1)<<32;
    const uint64_t full=(CIR_LIMIT+1)*grow+CIR_LIMIT;
    if (ailig_module_main(215,0,0)!=grow ||
        ailig_module_main(215,0,CIR_LIMIT)!=grow+CIR_LIMIT ||
        ailig_module_main(215,0,UINT64_MAX)!=UINT64_MAX ||
        ailig_module_main(215,8*grow+3,4)!=7 ||
        ailig_module_main(215,8*grow+3,5)!=grow+8 ||
        ailig_module_main(215,8*grow+8,0)!=UINT64_MAX ||
        ailig_module_main(215,full,0)!=CIR_LIMIT ||
        ailig_module_main(215,full,1)!=UINT64_MAX ||
        ailig_module_main(215,full+grow,0)!=UINT64_MAX ||
        ailig_module_main(223,8,0)!=9 || ailig_module_main(223,8,8)!=1 ||
        ailig_module_main(223,8,9) || ailig_module_main(223,CIR_LIMIT+1,0) ||
        ailig_module_main(231,0,0) || ailig_module_main(231,4,0)) return 0;
    struct json_buf b={0}, empty={0};
    append_json(&b,&empty);
    emit(&b,"{}");
    char hex[65];
    seal(&b,0,3,HASH_BODY,hex);
    int ok=b.error==-2 && b.len==2 && !strcmp(b.data,"{}");
    discard_json(&b);
    return ok;
}

static int memory_decisions(void) {
    for (unsigned end=1;end<=258;end++) {
        for (unsigned i=0;i<end;i++) {
            uint64_t next=i+1<end ? i+1 : UINT64_MAX;
            if (ailig_declaration_body(64,i,end,0,0)!=next ||
                ailig_declaration_body(64,i,end,1,0)!=(65536u|i)) return 0;
        }
    }
    if (ailig_declaration_body(64,0,0,1,0)!=UINT64_MAX ||
        ailig_declaration_body(64,0,259,1,0)!=UINT64_MAX ||
        ailig_declaration_body(64,0,2,2,0)!=UINT64_MAX) return 0;
    const uint64_t plans[]={0,0x060a09,0x070201,0x060801,11,UINT64_C(0x060504030201),0};
    for (unsigned i=0;i<sizeof plans/sizeof *plans;i++)
        if (ailig_declaration_body(65,i,0,0,0)!=plans[i]) return 0;
    return 1;
}

static unsigned memory_reference_oracle(struct m4 *m,const char *name,unsigned count) {
#ifdef AILIG_NATIVE_TEMP
    char query[80]={0};unsigned slot=258;
    if (strlen(name)>=sizeof query) return 258;
    strcpy(query,name);m->count=count;
    return memory_reference_slots(m,2+m->third,query,1,&slot,NULL,0)?slot:258;
#else
    return m4_find(m,name,count);
#endif
}
static int slot_access(void) {
    uint64_t counters[]={11,UINT64_MAX,33};
    if (ailig_cell_add(counters+1,1)!=0 || counters[1] ||
        ailig_cell_add(counters+1,UINT64_MAX)!=UINT64_MAX ||
        counters[0]!=11 || counters[2]!=33) return 0;
    if (ailig_cell_copy(counters,counters+1)!=UINT64_MAX || counters[0]!=UINT64_MAX || counters[2]!=33) return 0;
    const char *mixed="u64.add.wrapping";
    for (unsigned mask=0;mask<4;mask++)
        for (unsigned left=0;left<8;left++)
            for (unsigned right=0;right<8;right++) {
                unsigned expected=(mask&1 ? left : 0)|(mask&2 ? right : 0);
                if (ailig_module_main(927,mask,left|(right<<8))!=expected) return 0;
            }
    if (ailig_module_main(911,cir_word(mixed,8),cir_word(mixed+8,8))!=M4_ADD ||
        ailig_module_main(911,cir_word(mixed,8),cir_word(mixed+8,8)^1)) return 0;
    uint64_t plan=1|(3u<<8)|(1u<<16)|(4u<<24)|(UINT64_C(1)<<32)|(UINT64_C(4)<<40);
    if (ailig_module_main(519,M4_ADD,0)!=plan || ailig_module_main(519,M4_ADD,1)!=plan ||
        ailig_module_main(519,M4_GE+1,0)!=UINT64_MAX) return 0;
    uint64_t slots[M4_MAX+2]={0};
    for (unsigned i=0;i<M4_MAX+2;i++) {
        uint64_t value=UINT64_MAX-i;
        if (!slot_store(slots,i,value)) return 0;
        if (slots[i]!=value) return 0;
    }
    for (unsigned i=0;i<M4_MAX+2;i++)
        if (ailig_slot_read(slots,i)!=UINT64_MAX-i) return 0;
    if (slot_store(slots,M4_MAX+2,1) || slot_store(slots,UINT32_MAX,1)) return 0;
    struct m4 m={.param={"a","abcdefghZ"}};
    strcpy(m.ops[0].id,"a");
    strcpy(m.ops[1].id,"abcdefghY");
    memset(m.ops[255].id,'x',63);
    char longest[80];
    snprintf(longest,sizeof longest,"%s:value",m.ops[255].id);
    if (memory_reference_oracle(&m,"param:a",0)!=0 || memory_reference_oracle(&m,"param:abcdefghZ",0)!=1 ||
        memory_reference_oracle(&m,"a:value",1)!=2 || memory_reference_oracle(&m,"abcdefghY:value",2)!=3 ||
        memory_reference_oracle(&m,longest,256)!=257 || memory_reference_oracle(&m,longest,255)!=258 ||
        memory_reference_oracle(&m,"abcdefghY:value",1)!=258) return 0;
    const char *invalid[]={"","param:","a","a:values","a:value:value","param:a:value",
                           "param:abcdefghY","abcdefghZ:value","abcdefg:value","paramx:a"};
    for (size_t i=0;i<sizeof invalid/sizeof *invalid;i++)
        if (memory_reference_oracle(&m,invalid[i],2)!=258) return 0;
    const unsigned expired[]={0,1,4,3,4,4};
    for (unsigned i=0;i<sizeof expired/sizeof *expired;i++)
        if (ailig_declaration_body(58,i,0,0,0)!=expired[i]) return 0;
    /* Index takes the pointer second, store takes it first. */
    return ailig_declaration_body(59,M4_INDEX,1,0,0)==((UINT64_C(16)<<32)|(8<<16)) &&
           ailig_declaration_body(59,2,1,0,0)==((UINT64_C(16)<<32)|8) &&
           ailig_declaration_body(59,3,256,255,258)==((UINT64_C(2056)<<32)|2048) &&
           !ailig_declaration_body(59,3,257,255,0) &&
           !ailig_declaration_body(59,2,0,0,2) &&
           !ailig_declaration_body(59,1,0,256,0);
}

static int output_contract(const char *path) {
    char source[4096];
    FILE *file=fopen(path,"rb");
    if (!file) return 0;
    size_t n=fread(source,1,sizeof source,file);
    int complete=feof(file) && !ferror(file);
    fclose(file);
    struct layout_output cir={0}, assembly={0};
    int ok=0;
    if (!complete || !n || layout_freestanding_source(source,n,&cir) ||
        !cir.data || !cir.length || cir.length!=strlen(cir.data)) goto done;
    const uint64_t cap=CIR_LIMIT+1, plans[]={0,0,cap,0,cap+(cap<<32),cap<<32,UINT64_MAX};
    for (unsigned i=0;i<7;i++) if (ailig_module_main(255,i,0)!=plans[i]) goto done;
    char bytes[65536];
    if (cir.length+2>sizeof bytes) goto done;
    struct layout_output loan={bytes,0,cir.length};
    bytes[cir.length]=42;
    if (layout_freestanding_source(source,n,&loan)!=-2 || loan.length ||
        loan.data!=bytes || bytes[cir.length]!=42) goto done;
    loan.capacity++;
    bytes[loan.capacity]=43;
    if (layout_freestanding_source(source,n,&loan) || loan.length!=cir.length ||
        memcmp(bytes,cir.data,cir.length+1) || bytes[loan.capacity]!=43) goto done;
    layout_output_release(&loan);
    if (loan.capacity || loan.data || loan.length) goto done;
    char *owned=cir.data;
    size_t length=cir.length;
    if (layout_freestanding_source(source,n,&cir)!=-1 ||
        layout_process_cir(owned,length,&cir)!=-1 ||
        cir.data!=owned || cir.length!=length) goto done;
    if (!layout_process_cir(owned,length-1,&assembly) ||
        assembly.data || assembly.length) goto done;
    if (layout_process_cir(owned,length,&assembly)) goto done;
    layout_output_release(&cir);
    layout_output_release(&cir);
    if (cir.data || cir.length || !assembly.data || !assembly.length ||
        assembly.length!=strlen(assembly.data)) goto done;
    if (layout_freestanding_source(source,n,&cir) || cir.length!=length) goto done;
    ok=1;
done:
    layout_output_release(&cir);
    layout_output_release(&assembly);
    return ok && !assembly.data && !assembly.length;
}

/* Binary-framed input for differential testing of the actual parser.
   Emits prefix verdict and exact node metadata, independent of addresses. */
static int index_stream(void) {
    uint32_t length;
    while (fread(&length,1,sizeof length,stdin)==sizeof length) {
        if (length>1024*1024) return 2;
        char *src=malloc((size_t)length+1), *strings=malloc((size_t)length+1);
        if (!src || !strings) return 2;
        if (fread(src,1,length,stdin)!=length) return 2;
        src[length]=0;
        memcpy(strings,src,(size_t)length+1);
        struct cj_parser p={.src=src,.size=length,.strings=strings};
        if (cj_parse(&p,0)) {
            printf("ok %zu %zu %d",p.pos,p.used,p.has_null);
            for (size_t i=0;i<p.used;i++) {
                node v=p.nodes+i;
                printf(";%zu,%zu,%u,%u,%u",(size_t)(cj_raw(v)-src),
                       cj_text(v) ? (size_t)(cj_text(v)-strings) : 0,
                       v->bytes,v->span,v->count);
            }
            putchar('\n');
        } else printf("bad %d\n",p.limit);
        cj_release_nodes(&p);free(strings);free(src);
    }
    return ferror(stdin) ? 2 : 0;
}

static int borrowed_descriptor_route_oracles(void) {
    char h[4][65];
    for(unsigned i=0;i<4;i++) {memset(h[i],'a'+i,64);h[i][64]=0;}
    const char *types[]={"{\"kind\":\"primitive\",\"name\":\"u64\"}",
        "{\"kind\":\"reference\",\"target\":{\"name\":\"u64\"}}",
        "{\"kind\":\"primitive\",\"name\":\"bool\"}",
        "{\"kind\":\"reference\",\"target\":{\"name\":\"bool\"}}"};
    const unsigned tags[]={M4_NUM,M4_REF,M4_BOOL,0};
    const char *ops[]={"u64.add","const.value","mem.alloc","mem.free","mem.load"};
    char desc[1024];size_t used=0;
    for (unsigned i=0;i<4;i++)
        used+=(size_t)snprintf(desc+used,sizeof desc-used,"%s{\"type\":%s,\"type_sha256\":\"%s\"}",i?",":"",types[i],h[i]);
    if (used>=sizeof desc) return 0;
    unsigned cases=0;
    for(unsigned a=0;a<4;a++) for(unsigned b=0;b<4;b++) for(unsigned op=0;op<5;op++)
        for(unsigned bodies=1;bodies<=2;bodies++) for(unsigned blocks=1;blocks<=2;blocks++) {
            char block[1024],body[2200],src[6000];
            snprintf(block,sizeof block,"{\"operations\":[{}, {\"op\":\"u64.add\"},{\"op\":\"%s\"}],\"parameters\":[{\"type_sha256\":\"%s\"},{\"type_sha256\":\"%s\"}]}",ops[op],h[a],h[b]);
            /* Canonical parser deliberately rejects spaces, even in this
               metadata-only fixture. */
            char *space=strchr(block,' ');if(space) memmove(space,space+1,strlen(space));
            snprintf(body,sizeof body,"{\"blocks\":[%s%s%s]}",block,blocks==2?",":"",blocks==2?block:"");
            snprintf(src,sizeof src,"{\"bodies\":[%s%s%s],\"interface\":{\"types\":[%s]}}",body,bodies==2?",":"",bodies==2?body:"",desc);
            struct cj_parser p={.src=src,.size=strlen(src)};
#ifndef AILIG_NATIVE_TEMP
            p.strings=malloc(p.size+1);if(!p.strings)return 0;memcpy(p.strings,src,p.size+1);
#endif
            int ok=cj_parse(&p,0) && p.pos==p.size;
            if(ok) for(unsigned j=0;j<4;j++) if(borrowed_hash_tag(p.nodes,h[j])!=tags[j]) ok=0;
            int expected=bodies>1 || blocks>1 || b==1 || (a==1 && op>=1 && op<=3);
#ifdef AILIG_NATIVE_TEMP
            if(ok && op==0 && bodies==1 && blocks==1) {
                node catalogue=member(member(p.nodes,"interface"),"types");
                for(unsigned c=0;c<5;c++) {
                    char hashes[3][65];
                    memcpy(hashes[0],h[a],65);memcpy(hashes[1],h[b],65);
                    memcpy(hashes[2],h[c%4],65);
                    unsigned n=c==4?2:3, out[3]={99,99,99};
                    int valid=tags[a] && tags[b] && (n==2 || tags[c]);
                    if(borrowed_port_types(catalogue,hashes,n,out)!=valid ||
                       out[0]!=(valid?tags[a]:99) || out[1]!=(valid?tags[b]:99) ||
                       out[2]!=(valid && n==3?tags[c]:99)) ok=0;
                    /* Missing terminator, short and unknown hashes must never
                       expose partial results from an earlier parameter. */
                    unsigned untouched[3]={99,99,99};
                    hashes[1][64]='x';
                    if(borrowed_port_types(catalogue,hashes,n,untouched)) ok=0;
                    hashes[1][64]=0;hashes[1][63]=0;
                    if(borrowed_port_types(catalogue,hashes,n,untouched)) ok=0;
                    hashes[1][63]='z';
                    if(borrowed_port_types(catalogue,hashes,n,untouched) ||
                       untouched[0]!=99 || untouched[1]!=99 || untouched[2]!=99) ok=0;
                }
            }
            if(ok && (memory_cir_route(p.nodes)!=(2*bodies+(unsigned)expected) ||
                      !check_cir_workspace(p.nodes,bodies,expected))) ok=0;
#else
            if(ok && borrowed_route(src,p.size,p.nodes)!=expected) ok=0;
#endif
            cj_release_nodes(&p);
#ifndef AILIG_NATIVE_TEMP
            free(p.strings);
#endif
            if(!ok) {fprintf(stderr,"memory metadata route failed a=%u b=%u op=%u bodies=%u blocks=%u\n",a,b,op,bodies,blocks);return 0;}
            ++cases;
        }
    printf("Borrowed descriptor resolution and CIR route: %u independent metadata combinations\n",cases);
    return 1;
}

#ifdef AILIG_NATIVE_TEMP
/* Compare the path schedule with independent, per-block action 92.
   Exercise both document formats, every terminator and the last row. */
static int cir_arena_oracle(void) {
    for (unsigned mode=0;mode<5;mode++) {
        struct ailig_region_v1 workspace={0},index={0},source={0};
        unsigned n=mode==3?5:2;
        if (freestanding_workspace(&workspace,1,n)) return 0;
        struct borrowed_module *mod=workspace.base;
        struct memory_hierarchy_row rows[5]={0};
        for (unsigned i=0;i<n;i++) {
            rows[i].second=mode==3?(i==4?118:255):i+1;
            rows[i].name[0]=(char)('a'+i);
        }
        if (mode==1) rows[1].second=0;
        if (mode==2) rows[1].second=256;
        int ok=borrowed_cir_arena(mod,rows,6);
        if (mode>=1 && mode<=3) {
            ok=!ok && !mod->count && !mod->block_used && !mod->block_owner.base &&
                mod->oom==(mode==3);
        } else {
            struct borrowed_path *p=&mod->paths[1];
            rows[0].arity=2;rows[1].arity=mode==4?4:3;
            ok=ok && mod->block_used==3 && mod->unit && mod->boolean &&
                mod->block_owner.bytes==3*sizeof(struct borrowed_block) &&
                !strcmp(p->name,"b") && p->count==2 && p->block_start==1 &&
                borrowed_cir_blocks(p,rows)==(mode==0);
            if (!mode) ok=ok && !strcmp(p->blocks[0].name,"a") &&
                p->blocks[0].arity==2 && !p->blocks[0].m.third &&
                p->blocks[1].arity==3 && p->blocks[1].m.third==1;
        }
        freestanding_release(mod,&workspace,&index,&source);
        if (!ok) return 0;
    }
    return 1;
}

static int source_arena_oracle(void) {
    for (unsigned mode=0;mode<4;mode++) {
        struct ailig_region_v1 workspace={0},index={0},source={0};
        unsigned functions=mode==3?5:2;
        if (freestanding_workspace(&workspace,1,functions)) return 0;
        struct borrowed_module *mod=workspace.base;
        struct source_row rows[2400]={0};
        unsigned n=0;
        for (unsigned f=0;f<functions;f++) {
            rows[n++].kind=SRC_FN;
            unsigned blocks=mode==3?(f==4?118:255):f+1;
            for (unsigned j=0;j<blocks;j++) {
                rows[n++].kind=j?SRC_BLOCK:SRC_ENTRY;
                unsigned ops=mode==3?0:(!f?256+(mode==1):j);
                for (unsigned k=0;k<ops;k++) rows[n++].kind=SRC_LET;
                rows[n++].kind=SRC_ENDBLOCK;
            }
            rows[n++].kind=SRC_END;
        }
        int ok=borrowed_schedule_rows(mod,"",0,rows,n-(mode==2));
        if (mode) {
            ok=!ok && !mod->count && !mod->block_used && !mod->block_owner.base &&
                mod->oom==(mode==3);
        } else {
            ok=ok && mod->count==2 && mod->block_used==3 &&
                mod->block_owner.bytes==3*sizeof(struct borrowed_block) &&
                !mod->paths[0].blocks && !mod->paths[1].blocks &&
                mod->paths[1].block_start==1 && borrowed_bind_arena(mod) &&
                mod->paths[0].blocks[0].m.count==256 &&
                mod->paths[1].blocks[0].m.count==0 && mod->paths[1].blocks[1].m.count==1;
        }
        freestanding_release(mod,&workspace,&index,&source);
        if (!ok) return 0;
    }
    return 1;
}

static int source_effect_oracle(void) {
    const char *lines[]={
        "fn main = {\"effects\":[\"memory\"],\"entry\":\"entry\",\"export\":true,\"parameters\":[\"ref\",\"u64\"],\"result\":\"u64\"}",
        "block entry = [{\"name\":\"cell\",\"type\":\"ref\"},{\"name\":\"value\",\"type\":\"u64\"}]",
        "let one:u64 = const.value {\"effects\":[],\"inputs\":[{\"literal\":1,\"name\":\"literal\",\"type\":\"u64\"}]}",
        "return {\"value\":{\"source\":\"one:value\",\"type\":\"u64\"}}",
        "endblock",
        "end"
    };
    const unsigned kinds[]={SRC_FN,SRC_ENTRY,SRC_LET,SRC_RETURN,SRC_ENDBLOCK,SRC_END};
    for (unsigned mode=2; ;mode--) {
        char data[512];
        struct source_row rows[6];
        unsigned n=0;
        for (unsigned i=0;i<6;i++) {
            unsigned len=strlen(lines[i]);
            if (n+len+1>sizeof data) return 0;
            rows[i]=(struct source_row){n,len,kinds[i]};
            memcpy(data+n,lines[i],len);
            n+=len;
            data[n++]='\n';
        }
        if (mode) rows[mode+1].length=3;
        struct ailig_region_v1 workspace={0},index={0},source={0};
        if (freestanding_workspace(&workspace,1,1)) return 0;
        struct borrowed_module *mod=workspace.base;
        int ok=borrowed_extract(mod,data,n,rows,6);
        if (mode) ok=!ok && !mod->oom;
        else ok=ok && mod->count==1 && mod->block_used==1 &&
            mod->paths[0].blocks && mod->paths[0].blocks[0].m.count==1 &&
            mod->paths[0].blocks[0].m.ops[0].value==1;
        freestanding_release(mod,&workspace,&index,&source);
        if (!ok || !mode) return ok;
    }
}

static int borrowed_header_oracle(void) {
    char data[72];
    memset(data,'x',sizeof data);
    memcpy(data,"module ",7);
    for (unsigned n=0;n<=64;n++) for (unsigned flags=0;flags<4;flags++) {
        struct borrowed_module mod={0};
        struct source_row rows[]={{0,n+7,SRC_MODULE},{0,0,flags&1?SRC_UNIT:0},
                                   {0,0,flags&2?SRC_BOOL:0}};
        int ok=borrowed_schedule_rows(&mod,data,n+7,rows,3);
        if (!n || n==64) {
            if (ok) return 0;
            continue;
        }
        if (!ok || memcmp(mod.module,data+7,n) || mod.module[n] ||
            mod.unit!=(flags&1) || mod.boolean!=(flags>>1) ||
            rows[0].kind || rows[1].kind || rows[2].kind ||
            mod.count || mod.capacity || mod.entry || mod.block_owner.base) return 0;
    }
    struct borrowed_module mod={0};
    struct source_row truncated={0,9,SRC_MODULE};
    return !borrowed_schedule_rows(&mod,data,8,&truncated,1);
}

static int borrowed_row_decoder_oracle(void) {
    const unsigned events[]={SRC_JUMP,SRC_BRANCH,SRC_RETURN};
    const unsigned decoders[]={2,3,1};
    for (unsigned i=0;i<3;i++) {
        struct source_row rows[]={{0,1,SRC_FN},{2,3,SRC_ENTRY},{6,1,SRC_LET},
            {8,2,SRC_LET},{11,4,events[i]},{16,1,SRC_ENDBLOCK},{18,1,SRC_END}};
        const struct ailig_word_region_v1 regions[]={{rows,21,4,1},{NULL,0,4,1}};
        const struct ailig_word_plan_v1 plan={.initial={7,1},.regions=regions,.region_count=2,
            .fuel=768,.program_action=134,.step=ailig_graph_main};
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,2,ailig_temp_resize,&unused,1);
        if (got.status || got.value!=1 || rows[3].kind!=(SRC_LET|(1u<<24)) ||
            rows[4].kind!=(events[i]|(decoders[i]<<24)) || rows[4].start!=11 ||
            rows[4].length!=4 || rows[5].kind || rows[6].kind) return 0;
    }
    return 1;
}

static int borrowed_schedule_oracle(void) {
    struct borrowed_block *blocks=calloc(PATH_FRAME_BLOCKS,sizeof(*blocks));
    uint32_t words[PATH_FRAME_BLOCKS*32];
    if (!blocks) return 0;
    for (unsigned j=0;j<PATH_FRAME_BLOCKS;j++) {
        blocks[j].arity=2+j%2;
        blocks[j].count=j%3;
        blocks[j].edges[0].arity=2+(j/2)%2;
        blocks[j].edges[1].arity=2+(j/4)%2;
    }
    int ok=1;
    for (unsigned mode=0;ok && mode<4;mode++) {
        unsigned source=mode&1;
        blocks[0].arity=2+(mode>>1);
        const struct ailig_word_region_v1 grants[]={
            {blocks,PATH_FRAME_BLOCKS*sizeof(*blocks),1,0},{words,PATH_FRAME_BLOCKS*32,4,1},{NULL,0,4,1}};
        const struct ailig_word_plan_v1 plan={.initial={source},.regions=grants,.region_count=3,
            .fuel=64+512*PATH_FRAME_BLOCKS,.program_action=263,.step=ailig_graph_main};
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
        ok=!got.status && got.value>1 && got.value<=PATH_FRAME_BLOCKS*32+1;
        size_t at=0;
        for (unsigned j=0;ok && j<PATH_FRAME_BLOCKS;j++) {
            const struct borrowed_block *b=&blocks[j];
            uint64_t expected[40];
            const struct ailig_word_region_v1 old[]={{NULL,0,8,0},{expected,40,8,1}};
            const struct ailig_word_plan_v1 single={.initial={source,!j,b->arity,b->count,
                b->edges[0].arity,b->edges[1].arity},.regions=old,.region_count=2,
                .fuel=512,.program_action=92,.step=ailig_graph_main};
            struct ailig_native_result_v1 ref=ailig_word_machine_v1(&single);
            ok=!ref.status && ref.value && ref.value<=41 && at<got.value-1 && words[at++]==(20u|(j<<8));
            if (ok && source && !j) ok=at<got.value-1 && words[at++]==19u+b->arity;
            for (unsigned i=0;ok && i+1<ref.value;i++)
                ok=at<got.value-1 && words[at++]==expected[i];
        }
        for (unsigned code=source?23:24;ok && code<=(source?23u:30u);code++)
            ok=at<got.value-1 && words[at++]==code;
        if (at+1!=got.value) ok=0;
        blocks[PATH_FRAME_BLOCKS-1].arity=4;
        got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
        if (got.status || got.value) ok=0;
        struct borrowed_block *last=&blocks[PATH_FRAME_BLOCKS-1];
        last->arity=2;
        last->count=3;
        got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
        if (got.status || got.value) ok=0;
        last->count=2;
        for (unsigned edge=0;edge<2;edge++) {
            unsigned saved=last->edges[edge].arity;
            last->edges[edge].arity=4;
            got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
            if (got.status || got.value) ok=0;
            last->edges[edge].arity=saved;
        }
        last->count=(PATH_FRAME_BLOCKS-1)%3;
    }
    /* The single largest row must also fit its entire trailer. */
    blocks[0].arity=3;
    blocks[0].count=2;
    blocks[0].edges[0].arity=blocks[0].edges[1].arity=3;
    for (unsigned source=0;ok && source<2;source++) {
        unsigned n=source?26:29;
        struct ailig_word_region_v1 grants[]={
            {blocks,sizeof(*blocks),1,0},{words,n,4,1},{NULL,0,4,1}};
        const struct ailig_word_plan_v1 plan={.initial={source},.regions=grants,.region_count=3,
            .fuel=576,.program_action=263,.step=ailig_graph_main};
        struct ailig_region_v1 unused={0};
        words[n]=UINT32_MAX;
        struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
        ok=!got.status && got.value==n+1 && words[n-1]==(source?23u:30u) && words[n]==UINT32_MAX;
        grants[1].count=n-1;
        words[n-1]=UINT32_MAX;
        got=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
        if ((!got.status && got.value) || words[n-1]!=UINT32_MAX) ok=0;
    }
    free(blocks);
    if (!ok) fputs("invalid path schedule\n",stderr);
    return ok;
}

/* Direct projection oracles: no canonical re-encoder can hide a
   missing/incorrect decoded field. */
static uint64_t memory_function_query(node array,const char *query,unsigned action) {
    if (!array_node(array) || !array->ordinal || !query || !*query ||
        (action!=196 && action!=197)) return 0;
    static const char bank[]="name\0type_sha256\0type\0result\0kind\0reference\0u64";
    const struct cj_context *ctx=cj_context(array);
    const struct ailig_word_region_v1 grants[]={{array,3*(size_t)cj_span(array),8,0},
        {ctx->strings,ctx->size,1,0},{ctx->src,ctx->size,1,0},{bank,sizeof bank,1,0},
        {query,strlen(query)+1,1,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=6,
        .fuel=256+1024*(uint64_t)cj_span(array),.program_action=action,.step=ailig_graph_main};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,32,ailig_temp_resize,&unused,5);
    return got.status?0:got.value;
}
static int memory_decode_oracles(void) {
    static const char *const valid[]={
        "[{\"id\":\"a\",\"inputs\":[{\"kind\":\"value\",\"source\":\"p:param\",\"type_sha256\":\"x\"}],\"op\":\"mem.load\"}]",
        "[{\"id\":\"a\",\"inputs\":[{\"kind\":\"literal\",\"literal\":18446744073709551615,\"type_sha256\":\"x\"}],\"op\":\"const.value\"}]",
        "[{\"id\":\"a\",\"inputs\":[{\"kind\":\"literal\",\"literal\":[3,18446744073709551615],\"type_sha256\":\"x\"}],\"op\":\"mem.alloc\"}]",
        "[{\"callee\":\"helper\",\"id\":\"a\",\"inputs\":[{\"kind\":\"value\",\"source\":\"p:param\",\"type_sha256\":\"x\"},{\"kind\":\"value\",\"source\":\"q:param\",\"type_sha256\":\"x\"},{\"kind\":\"value\",\"source\":\"r:param\",\"type_sha256\":\"x\"}],\"op\":\"call.memory\"},{\"id\":\"b\",\"inputs\":[{\"kind\":\"value\",\"source\":\"a:value\",\"type_sha256\":\"x\"}],\"op\":\"mem.alloc\",\"storage\":\"heap\"}]",
        "[]"
    };
    const unsigned modes[]={0,1,2,4,4};
    for(size_t i=0;i<sizeof valid/sizeof *valid;i++) {
        struct cj_parser p={.src=valid[i],.size=strlen(valid[i])};
        struct m4 *m=calloc(1,sizeof *m);if(!m)return 0;m->length=2;
        int ok=cj_parse(&p,0) && m4_decode_operations(m,p.nodes,modes[i]);
        if(ok) {
            if(i==0) ok=m->count==1 && !strcmp(m->ops[0].id,"a") && !strcmp(m->ops[0].x,"p:param") && !strcmp(m->ops[0].opcode,"mem.load");
            if(i==1) ok=m->count==1 && m->ops[0].value==UINT64_MAX && !m->ops[0].x[0];
            if(i==2) ok=m->count==1 && m->literal[0]==3 && m->literal[1]==UINT64_MAX;
            if(i==3) ok=m->count==2 && !strcmp(m->ops[0].callee,"helper") && !strcmp(m->ops[0].z,"r:param") &&
                !strcmp(m->ops[1].id,"b") && m->ops[1].heap==1 && !strcmp(m->ops[1].x,"a:value");
            if(i==4) ok=!m->count;
        }
        cj_release_nodes(&p);free(m);
        if(!ok) {fprintf(stderr,"memory operation oracle %zu failed\n",i);return 0;}
    }
    static const char *const invalid[]={
        "[{\"inputs\":[],\"op\":\"mem.load\"}]",
        "[{\"id\":\"a\",\"inputs\":[],\"op\":\"mem.load\"}]",
        "[{\"id\":\"a\",\"inputs\":[{\"kind\":\"literal\",\"literal\":18446744073709551616,\"type_sha256\":\"x\"}],\"op\":\"const.value\"}]",
        "[{\"id\":\"a\",\"inputs\":[{\"kind\":\"value\",\"source\":\"p:param\",\"type_sha256\":\"x\"}],\"op\":\"call.memory\"}]"
    };
    for(size_t i=0;i<sizeof invalid/sizeof *invalid;i++) {
        struct cj_parser p={.src=invalid[i],.size=strlen(invalid[i])};
        struct m4 *m=calloc(1,sizeof *m);if(!m)return 0;
        int ok=cj_parse(&p,0) && !m4_decode_operations(m,p.nodes,i==2?1:4) && !m->count;
        cj_release_nodes(&p);free(m);if(!ok)return 0;
    }
    const char *params[]={"{\"kind\":\"primitive\",\"name\":\"u64\"}",
        "{\"kind\":\"reference\",\"target\":{\"kind\":\"primitive\",\"name\":\"u64\"}}",
        "{\"kind\":\"reference\",\"target\":{\"element\":{\"name\":\"u8\"},\"kind\":\"array\",\"length\":4}}",
        "{\"element\":{\"name\":\"u8\"},\"kind\":\"slice\"}"};
    const char *result[]={"u64","u32","u8"};
    const unsigned width[]={8,4,1},tag[]={M4_NUM,M4_REF,M4_BUF,M4_BUF};
    for(unsigned a=0;a<4;a++) for(unsigned b=0;b<3;b++) {
        char src[1800];
        snprintf(src,sizeof src,"{\"functions\":[{\"name\":\"main\",\"type_sha256\":\"sig\"}],\"types\":[{\"type\":{\"kind\":\"function\",\"parameters\":[%s],\"result\":{\"kind\":\"primitive\",\"name\":\"%s\"}},\"type_sha256\":\"sig\"},{\"type\":{\"kind\":\"array\"}},{\"type\":{\"kind\":\"reference\",\"target\":{\"length\":4}}},{\"type\":{\"name\":\"unit\"}},{\"type\":{\"name\":\"bool\"}}]}",params[a],result[b]);
        struct cj_parser p={.src=src,.size=strlen(src)};
        if(!cj_parse(&p,0))return 0;
        node types=member(p.nodes,"types"),funcs=member(p.nodes,"functions");
        uint64_t state[10]={0},borrowed[10]={0},record[10]={0},len=0,found=memory_function_query(funcs,"main",196);
        struct m4 *m=calloc(1,sizeof *m);if(!m)return 0;
        struct ailig_region_v1 workspace={0},rows={0},source={0};
        if (freestanding_workspace(&workspace,1,64)) return 0;
        struct borrowed_module *mod=workspace.base;
        mod->count=64;
        for (unsigned i=0;i<64;i++) strcpy(mod->paths[i].name,"main");
        int batch=borrowed_cir_results(mod,funcs,types)==(b==0);
        if (!b) for (unsigned i=0;i<64;i++) batch=batch && mod->paths[i].result_tag==M4_NUM;
        strcpy(mod->paths[63].name,"absent");
        batch=batch && !borrowed_cir_results(mod,funcs,types);
        freestanding_release(mod,&workspace,&rows,&source);
        int ok=batch && found && !strcmp(cj_text(funcs+found-1),"sig") && !memory_function_query(funcs,"absent",196) &&
            memory_function_query(types,"sig",197)==(b==0?M4_NUM:0) &&
            memory_catalogue(types,0,state) && state[1]==3 && state[2] && state[3]==1 &&
            cir_literal(types+state[4]-1,T_U32,&len) && len==4 &&
            memory_catalogue(types,1,record) && record[2]==state[2] &&
            memory_catalogue(types,2,borrowed) && borrowed[1]==6 &&
            memory_function_header(m,types+state[2]-1) && m->width==width[b] && m->parameter==tag[a] &&
            m->span==(a==3) && m->bytes==(a>=2);
        cj_release_nodes(&p);free(m);
        if(!ok) {fprintf(stderr,"memory signature/catalogue oracle %u/%u failed\n",a,b);return 0;}
    }
    const char *terms[]={
        "{\"kind\":\"return\",\"value\":{\"source\":\"v:value\"}}",
        "{\"arguments\":[{\"source\":\"a:param\",\"type_sha256\":\"h\"}],\"kind\":\"jump\",\"target\":\"next\"}",
        "{\"condition\":{\"source\":\"predicate:value\"},\"false_arguments\":[{\"source\":\"b:param\",\"type_sha256\":\"h\"}],\"false_target\":\"no\",\"kind\":\"branch\",\"true_arguments\":[{\"source\":\"a:param\",\"type_sha256\":\"h\"},{\"source\":\"v:value\",\"type_sha256\":\"h\"}],\"true_target\":\"yes\"}",
        "{\"arguments\":[],\"kind\":\"jump\",\"target\":\"empty\"}",
        "{\"kind\":\"return\"}",
        "{\"arguments\":[{\"source\":\"a:param\"}],\"kind\":\"jump\",\"target\":\"invalid\"}"
    };
    unsigned expected[]={1,2,3,2,0,0};
    for(size_t i=0;i<sizeof terms/sizeof *terms;i++) {
        struct cj_parser p={.src=terms[i],.size=strlen(terms[i])};
        char result_value[80]={0},condition[80]={0};struct borrowed_edge edges[2]={0};
        int ok=cj_parse(&p,0) && memory_decode_terminator(p.nodes,result_value,condition,edges)==expected[i];
        if(ok && i==0) ok=!strcmp(result_value,"v:value");
        if(ok && i==1) ok=edges[0].arity==1 && !strcmp(edges[0].target,"next") && !strcmp(edges[0].args[0],"a:param");
        if(ok && i==2) ok=!strcmp(condition,"predicate:value") && edges[0].arity==2 && edges[1].arity==1 &&
            !strcmp(edges[0].target,"yes") && !strcmp(edges[1].target,"no") &&
            !strcmp(edges[0].args[1],"v:value") && !strcmp(edges[1].args[0],"b:param");
        if(ok && i==3) ok=!edges[0].arity && !strcmp(edges[0].target,"empty");
        cj_release_nodes(&p);if(!ok){fprintf(stderr,"memory terminator oracle %zu failed\n",i);return 0;}
    }
    const char *hierarchy[]={
        "[{\"blocks\":[{\"name\":\"entry\",\"operations\":[],\"parameters\":[{}],\"terminator\":{}},{\"name\":\"next\",\"operations\":[{}],\"parameters\":[{},{},{}],\"terminator\":{}}],\"function\":\"main\"},{\"blocks\":[{\"name\":\"entry\",\"operations\":[{},{}],\"parameters\":[{},{}],\"terminator\":{}}],\"function\":\"helper\"}]",
        "[{\"blocks\":[],\"function\":\"main\"}]",
        "[{\"blocks\":[{}],\"function\":\"\"}]",
        "[{\"blocks\":{},\"function\":\"main\"}]",
        "[{\"blocks\":[{\"name\":\"b\",\"operations\":[],\"parameters\":[],\"terminator\":{}}],\"function\":\"main\"}]",
        "[{\"blocks\":[{\"name\":\"b\",\"operations\":{},\"parameters\":[{}],\"terminator\":{}}],\"function\":\"main\"}]",
        "[{\"blocks\":[{\"name\":\"b\",\"operations\":[],\"parameters\":[{}],\"terminator\":[]}],\"function\":\"main\"}]",
        "[{\"blocks\":[{\"name\":\"b\",\"operations\":[],\"parameters\":[{},{},{},{}],\"terminator\":{}}],\"function\":\"main\"}]",
        "[]"
    };
    for(size_t i=0;i<sizeof hierarchy/sizeof *hierarchy;i++) {
        struct cj_parser p={.src=hierarchy[i],.size=strlen(hierarchy[i])};
        struct memory_hierarchy_row bodies[2]={0},blocks[2]={0};
        int ok=cj_parse(&p,0);
        if(ok) {
            int projected=memory_hierarchy_rows(p.nodes,bodies,2,0);
            if(i==0) {
                ok=projected && !memory_hierarchy_rows(p.nodes,bodies,1,0) &&
                    !strcmp(bodies[0].name,"main") && bodies[0].second==2 &&
                    !strcmp(bodies[1].name,"helper") && bodies[1].second==1;
                for(unsigned j=0;ok && j<2;j++) {
                    node array=memory_hierarchy_node(p.nodes,bodies[j].first);
                    ok=array==member(m4_item(p.nodes,j),"blocks") && memory_hierarchy_rows(array,blocks,2,1);
                    for(unsigned k=0;ok && k<bodies[j].second;k++) {
                        node ref=m4_item(array,k);
                        ok=!strcmp(blocks[k].name,str_field(ref,"name")) &&
                            memory_hierarchy_node(array,blocks[k].first)==member(ref,"parameters") &&
                            memory_hierarchy_node(array,blocks[k].second)==member(ref,"operations") &&
                            memory_hierarchy_node(array,blocks[k].third)==member(ref,"terminator") &&
                            blocks[k].arity==cj_count(member(ref,"parameters")) &&
                            blocks[k].operations==cj_count(member(ref,"operations"));
                    }
                }
            } else if(i<4) ok=!projected;
            else if(i<8) ok=projected && !memory_hierarchy_rows(memory_hierarchy_node(p.nodes,bodies[0].first),blocks,2,1);
            else ok=projected;
        }
        cj_release_nodes(&p);
        if(!ok){fprintf(stderr,"memory hierarchy oracle %zu failed\n",i);return 0;}
    }
    const char *source_terms[]={
        "return {\"value\":{\"source\":\"v:value\",\"type\":\"u64\"}}",
        "jump {\"arguments\":[{\"source\":\"a:param\",\"type\":\"ref\"}],\"target\":\"next\"}",
        "branch {\"condition\":{\"source\":\"p:value\",\"type\":\"bool\"},\"false_arguments\":[{\"source\":\"a:param\",\"type\":\"ref\"}],\"false_target\":\"no\",\"true_arguments\":[{\"source\":\"b:param\",\"type\":\"u64\"},{\"source\":\"v:value\",\"type\":\"u64\"}],\"true_target\":\"yes\"}",
        "jump {\"arguments\":[],\"target\":\"empty\"}",
        "return {\"value\":{\"source\":\"\",\"type\":\"u64\"}}",
        "jump {\"arguments\":[{\"source\":\"a:param\",\"type\":\"ref\"},],\"target\":\"next\"}",
        "return {\"value\":{\"source\":\"v:value\",\"type\":\"u64\"}}extra",
        "jump {\"arguments\":[],\"target\":\"\"}"
    };
    const unsigned kind[]={1,2,3,2,1,2,1,2};
    for(size_t i=0;i<sizeof source_terms/sizeof *source_terms;i++) {
        char result[80]={0},condition[80]={0};struct borrowed_edge edges[2]={0};
        unsigned got=memory_source_terminator(source_terms[i],strlen(source_terms[i]),kind[i],result,condition,edges);
        int ok=got==(i<4?kind[i]:0);
        if(ok && i==0) ok=!strcmp(result,"v:value");
        if(ok && i==1) ok=edges[0].arity==1 && !strcmp(edges[0].target,"next") && !strcmp(edges[0].args[0],"a:param");
        if(ok && i==2) ok=!strcmp(condition,"p:value") && edges[0].arity==2 && edges[1].arity==1 &&
            !strcmp(edges[0].target,"yes") && !strcmp(edges[1].target,"no") &&
            !strcmp(edges[0].args[1],"v:value") && !strcmp(edges[1].args[0],"a:param");
        if(ok && i==3) ok=!edges[0].arity && !strcmp(edges[0].target,"empty");
        if(!ok){fprintf(stderr,"memory source terminator oracle %zu failed\n",i);return 0;}
    }
    struct m4 *sem=calloc(1,sizeof *sem);
    if(!sem)return 0;
    strcpy(sem->param[0],"p");strcpy(sem->param[1],"q");strcpy(sem->param[2],"r");
    sem->count=5;
    const char *ids[]={"constant","alloc","loaded","called","sum"};
    const char *opcodes[]={"const.value","mem.alloc","ref.load","call.memory","u64.add.wrapping"};
    const char *xs[]={"","param:q","alloc:value","param:p","loaded:value"};
    const char *ys[]={"","","","param:q","constant:value"};
    for(unsigned i=0;i<5;i++) {
        strcpy(sem->ops[i].id,ids[i]);strcpy(sem->ops[i].opcode,opcodes[i]);
        strcpy(sem->ops[i].x,xs[i]);strcpy(sem->ops[i].y,ys[i]);
    }
    strcpy(sem->ops[3].z,"param:r");strcpy(sem->ops[3].callee,"helper");sem->ops[1].heap=1;
    struct memory_call_signature sigs[2]={{"main",2|(M4_NUM<<8)|(M4_NUM<<16)},
        {"helper",3|(M4_NUM<<8)|(M4_REF<<16)}};
    uint64_t metadata[10]={0};
    int semantic_ok=memory_resolve_symbols(sem,3) && sem->ops[0].first==258 &&
        sem->ops[1].first==1 && sem->ops[2].first==4 && sem->ops[3].third==2 &&
        sem->ops[4].first==5 && sem->ops[4].second==3 &&
        borrowed_metadata(sem,0,2,sigs,metadata);
    const unsigned kinds[]={M4_CONST,1,3,M4_CALL,M4_ADD};
    const unsigned left[]={65535,1,4,0,5},right[]={65535,65535,65535,1,3},third[]={65535,65535,65535,2,65535};
    for(unsigned i=0;semantic_ok && i<5;i++) {
        uint64_t expected=kinds[i]|((uint64_t)(i==1)<<8)|((uint64_t)left[i]<<16)|
            ((uint64_t)right[i]<<32)|((uint64_t)third[i]<<48);
        semantic_ok=metadata[2*i]==expected && metadata[2*i+1]==(i==3?sigs[1].shape:0) &&
            sem->ops[i].kind==kinds[i];
    }
    if(semantic_ok) semantic_ok=sem->ops[3].argc==3 && sem->ops[3].callee_index==1 &&
        sem->ops[3].arg2tag==M4_NUM && sem->ops[3].result_tag==M4_REF;
    uint32_t slots[5]={0,4,0,0,0};
    if(semantic_ok) semantic_ok=borrowed_publish_allocations(sem,slots) && sem->ops[1].allocation==4;
    slots[1]=5;if(semantic_ok)semantic_ok=!borrowed_publish_allocations(sem,slots);
    struct borrowed_module *module=calloc(1,sizeof(*module)+2*sizeof(struct borrowed_path));
    if(!module){free(sem);return 0;}
    module->count=2;module->paths[1].return_origins=3;
    struct borrowed_block *fused=calloc(1,sizeof(*fused));
    if (!fused) {free(module);free(sem);return 0;}
    fused->arity=3;fused->m=*sem;
    for (unsigned prior=0;semantic_ok && prior<=5;prior++) {
        uint64_t types[M4_MAX+2+8]={M4_REF,M4_NUM,M4_NUM};
        module->paths[0].allocations=prior;module->paths[0].heap=0;
        int valid=borrowed_type_block(module,0,fused,types,sigs);
        semantic_ok=valid==(prior<5);
        if (valid) semantic_ok=fused->m.ops[1].allocation==prior &&
            module->paths[0].allocations==prior+1 && module->paths[0].heap==1 &&
            types[3]==M4_NUM && types[4]==M4_REF && types[5]==M4_NUM &&
            types[6]==M4_REF && types[7]==M4_NUM;
    }
    free(fused);
    uint64_t loan[15]={0},freed[5]={0,128,0,0,0};
    if(semantic_ok) semantic_ok=borrowed_loan_metadata_rows(module,sem,loan) &&
        loan[3]==(1u|(1u<<15)) && loan[4]==0 && loan[5]==0 &&
        loan[6]==3 && loan[7]==4 && loan[8]==0 &&
        loan[9]==(M4_CALL|(3u<<16)) && loan[10]==0 && loan[11]==0 &&
        borrowed_publish_freed(sem,freed,5,1) && sem->ops[1].allocation==4;
    sem->ops[3].arg2tag=M4_REF;
    if(semantic_ok) semantic_ok=borrowed_loan_metadata_rows(module,sem,loan) &&
        loan[9]==(M4_CALL|(3u<<16)|(1u<<24)) && loan[11]==1;
    module->paths[1].return_origins=0;
    if(semantic_ok) semantic_ok=!borrowed_loan_metadata_rows(module,sem,loan);
    freed[1]=3;if(semantic_ok)semantic_ok=!borrowed_publish_freed(sem,freed,5,1);
    freed[1]=128;if(semantic_ok)semantic_ok=!borrowed_publish_freed(sem,freed,4,1);
    free(module);
    strcpy(sem->ops[3].callee,"main");if(semantic_ok)semantic_ok=!borrowed_metadata(sem,0,2,sigs,metadata);
    strcpy(sem->ops[3].callee,"absent");if(semantic_ok)semantic_ok=!borrowed_metadata(sem,0,2,sigs,metadata);
    strcpy(sem->ops[3].callee,"helper");strcpy(sem->ops[2].x,"called:value");
    if(semantic_ok)semantic_ok=memory_resolve_symbols(sem,3) && sem->ops[2].first==258;
    strcpy(sem->ops[2].id,"alloc");if(semantic_ok)semantic_ok=!memory_resolve_symbols(sem,3);
    strcpy(sem->ops[2].id,"param");if(semantic_ok)semantic_ok=!memory_resolve_symbols(sem,3);
    strcpy(sem->ops[2].id,"bad-name");if(semantic_ok)semantic_ok=!memory_resolve_symbols(sem,3);
    strcpy(sem->ops[2].id,"loaded");strcpy(sem->ops[2].opcode,"unknown");
    if(semantic_ok)semantic_ok=!borrowed_metadata(sem,0,2,sigs,metadata);
    free(sem);
    if(!semantic_ok){fprintf(stderr,"borrowed semantic metadata oracle failed\n");return 0;}
    /* Independent old-rule projection and original packed-row schedules. */
    struct m4 *scalar=calloc(1,sizeof *scalar);
    if(!scalar)return 0;
    scalar->count=4;scalar->width=8;scalar->parameter=M4_NUM;scalar->unit=1;
    const char *scalar_ops[]={"mem.alloc","ref.store","ref.load","mem.free"};
    uint64_t actual[4]={0},shapes[4]={0},expected_projection[4]={0};
    uint32_t packed[4]={0};int projection_ok=1;
    for(unsigned i=0;i<4;i++) {
        struct m4_op *v=&scalar->ops[i];
        strcpy(v->opcode,scalar_ops[i]);v->first=i;v->second=i+1;
        if(i==1)strcpy(v->y,"param:b");
        unsigned kind=(unsigned)ailig_declaration_body(53,cir_word(v->opcode,8),(unsigned char)v->opcode[8],0,0);
        uint64_t route=ailig_module_main(879,kind,8|(M4_NUM<<4)|(1u<<9));
        expected_projection[i]=kind|(route<<8)|((uint64_t)i<<16)|((uint64_t)(i==1?i+1:65535)<<32);
        packed[i]=kind;
    }
    projection_ok=memory_scalar_metadata(scalar,actual) && !memcmp(actual,expected_projection,sizeof actual)
        && memory_encode_shapes(scalar,0,shapes);
    for(unsigned i=0;projection_ok && i<4;i++) {
        uint64_t shape=ailig_graph_main(91,packed[i],0,ailig_module_main(519,packed[i],0));
        projection_ok=scalar->ops[i].kind==packed[i] && shapes[i]==shape;
    }
    for(unsigned mode=0;projection_ok && mode<2;mode++) {
        uint64_t old[64]={0},fresh[64]={0};
        const struct ailig_word_region_v1 old_regions[]={{packed,4,4,0},{old,64,8,1}};
        const struct ailig_word_region_v1 new_regions[]={{scalar->ops,4*sizeof(*scalar->ops),1,0},
            {fresh,64,8,1},{NULL,0,1,1}};
        struct ailig_word_plan_v1 old_plan={.initial={4,0,0,8,0,0},.regions=old_regions,
            .region_count=2,.fuel=4096,.program_action=mode?83:87,.step=ailig_graph_main};
        struct ailig_word_plan_v1 new_plan=old_plan;new_plan.regions=new_regions;
        new_plan.region_count=3;new_plan.program_action=mode?213:212;
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 x=ailig_word_machine_v1(&old_plan),
            y=ailig_word_machine_v5(&new_plan,4,ailig_temp_resize,&unused,2);
        projection_ok=!x.status && !y.status && x.value>1 && x.value==y.value && !memcmp(old,fresh,sizeof old);
    }
    for(unsigned profile=0;projection_ok && profile<2;profile++) {
        uint64_t old[64]={0},fresh[64]={0};
        const struct ailig_word_region_v1 old_regions[]={{packed,4,4,0},{old,64,8,1}};
        const struct ailig_word_region_v1 direct[]={{scalar->ops,4*sizeof(*scalar->ops),1,0},
            {fresh,64,8,1},{NULL,0,1,1}};
        struct ailig_word_plan_v1 prior={.initial={4,profile,0,8,0,2},.regions=old_regions,
            .region_count=2,.fuel=4096,.program_action=87,.step=ailig_graph_main};
        struct ailig_word_plan_v1 next=prior;next.initial[15]=48;next.regions=direct;
        next.region_count=3;next.program_action=217;next.step=ailig_graph_main;
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 x=ailig_word_machine_v1(&prior),
            y=ailig_word_machine_v5(&next,4,ailig_temp_resize,&unused,2);
        projection_ok=!x.status && !y.status && x.value>1 && x.value==y.value;
        for(unsigned j=0;projection_ok && j<x.value-1;j++){
            unsigned code=old[j]&255,index=(old[j]>>8)&65535,extra=old[j]>>24;
            if((old[j]&0xffffff)!=(fresh[j]&0xffffff)){projection_ok=0;break;}
            if(code<30){
                const struct m4_op *v=&scalar->ops[index];
                if(code>=1 && code<=10){
                    uint64_t grant=ailig_declaration_body(59,v->kind,v->first,index,v->second);
                    if(!ailig_module_main(903,grant,48)){projection_ok=0;break;}
                    if(code==1)extra=grant&65535;
                    if(code==2)extra=(grant>>16)&65535;
                    if(code==6)extra=grant>>32;
                }
                if(code==11 || code==28)extra=8*(index+2);
                if(code==12 || code==13)extra=8*v->first;
                if(code==14 || code==15 || (code>=25 && code<=27))extra=8*v->second;
                if(code==20){
                    uint64_t move=ailig_declaration_body(54,v->kind,v->first,index,v->second);
                    extra=(move&65535)|((move>>32)<<16);
                }
            }
            projection_ok=extra==(fresh[j]>>24);
        }
    }
    scalar->bytes=1;scalar->count=3;
    const char *byte_ops[]={"slice.index","ref.load","u8.to-u64.wrapping"};
    for(unsigned i=0;i<3;i++) {
        struct m4_op *v=&scalar->ops[i];memset(v->opcode,0,sizeof v->opcode);
        strcpy(v->opcode,byte_ops[i]);uint64_t words[3]={0};
        for(unsigned j=0;j<strlen(v->opcode);j++)words[j/8]|=(uint64_t)(unsigned char)v->opcode[j]<<(8*(j%8));
        unsigned op=(unsigned)ailig_graph_main(103,words[0],words[1],words[2]);
        packed[i]=op>>8;expected_projection[i]=(op&255)|((uint64_t)v->first<<16)|
            ((uint64_t)(*v->y?v->second:65535)<<32);
    }
    if(projection_ok)projection_ok=memory_scalar_metadata(scalar,actual) && !memcmp(actual,expected_projection,3*sizeof(*actual));
    for(unsigned i=0;projection_ok && i<3;i++)projection_ok=scalar->ops[i].kind==packed[i];
    strcpy(scalar->ops[2].opcode,"unknown");
    if(projection_ok)projection_ok=!memory_scalar_metadata(scalar,actual);
    memset(scalar->ops[2].opcode,'x',24);
    if(projection_ok)projection_ok=!memory_scalar_metadata(scalar,actual);
    free(scalar);
    if(!projection_ok){fprintf(stderr,"scalar/byte emission projection oracle failed\n");return 0;}
    /* Direct rows preserve target identity, exact typed slots and the
       complete branch schedule; reject missing, mistyped and aliased ports. */
    struct borrowed_path path={.count=3};
    path.blocks=calloc(path.count,sizeof(*path.blocks));
    if(!path.blocks)return 0;
    struct borrowed_block *block=&path.blocks[0];
    block->count=2;block->base=0;block->predicate=3;
    block->m.count=1;block->m.third=1;block->arity=3;
    strcpy(block->m.param[0],"p");strcpy(block->m.param[1],"q");strcpy(block->m.param[2],"r");
    strcpy(block->m.ops[0].id,"cond");
    strcpy(path.blocks[1].name,"destination");strcpy(path.blocks[2].name,"destinations");
    for(unsigned k=1;k<3;k++){
        path.blocks[k].base=4+k*3;path.blocks[k].arity=3;
        path.blocks[k].tags[0]=M4_REF;path.blocks[k].tags[1]=M4_REF;path.blocks[k].tags[2]=M4_NUM;
    }
    const uint64_t tags[4]={M4_REF,M4_REF,M4_NUM,M4_BOOL};
    int edge_ok=1;unsigned pred=0;char query[80]="cond:value";
    edge_ok=memory_reference_slots(&block->m,3,query,1,&pred,tags,M4_BOOL) && pred==3 &&
        !memory_reference_slots(&block->m,3,query,1,&pred,tags,M4_NUM);
    uint32_t legacy_edges[2][6]={{0}};
    for(unsigned k=0;edge_ok && k<2;k++){
        struct borrowed_edge *e=&block->edges[k];e->arity=3;
        strcpy(e->target,path.blocks[k+1].name);
        strcpy(e->args[0],"param:p");strcpy(e->args[1],"param:q");strcpy(e->args[2],"param:r");
        edge_ok=memory_reference_slots(&block->m,3,e->args[0],3,e->slots,NULL,0) &&
            borrowed_edge_rows(&path,e,tags,4) && e->target_index==k+1 &&
            e->slots[0]==0 && e->slots[1]==1 && e->slots[2]==2;
        legacy_edges[k][0]=k+1;legacy_edges[k][1]=path.blocks[k+1].base;legacy_edges[k][2]=3;
        legacy_edges[k][3]=0;legacy_edges[k][4]=1;legacy_edges[k][5]=2;
    }
    for(unsigned mode=0;edge_ok && mode<=2;mode++){
        uint32_t old[30]={0},fresh[30]={0};
        const struct ailig_word_region_v1 legacy[]={{legacy_edges,6*mode,4,0},{old,30,4,1}};
        const struct ailig_word_region_v1 direct[]={{block->edges,mode*sizeof(*block->edges),1,0},
            {fresh,30,4,1},{path.blocks,path.count*sizeof(*path.blocks),1,0},{NULL,0,1,1}};
        struct ailig_word_plan_v1 prior={.initial={mode,block->base,3,2},.regions=legacy,
            .region_count=2,.fuel=512,.program_action=86,.step=ailig_graph_main};
        struct ailig_word_plan_v1 next=prior;next.regions=direct;next.region_count=4;next.program_action=216;
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 x=ailig_word_machine_v1(&prior),
            y=ailig_word_machine_v5(&next,8,ailig_temp_resize,&unused,3);
        edge_ok=!x.status && !y.status && x.value>1 && x.value==y.value && !memcmp(old,fresh,sizeof old);
    }
    struct borrowed_edge *e=&block->edges[0];
    e->slots[1]=0;if(edge_ok)edge_ok=!borrowed_edge_rows(&path,e,tags,4);
    e->slots[1]=2;if(edge_ok)edge_ok=!borrowed_edge_rows(&path,e,tags,4);
    e->slots[1]=1;strcpy(e->target,"dest");if(edge_ok)edge_ok=!borrowed_edge_rows(&path,e,tags,4);
    strcpy(e->target,"destination");e->arity=2;if(edge_ok)edge_ok=!borrowed_edge_rows(&path,e,tags,4);
    free(path.blocks);
    if(!edge_ok){fprintf(stderr,"direct terminator slot/edge/schedule oracle failed\n");return 0;}
    puts("PASS: direct terminator slots, exact target identity, typed and unique edge ports, return/jump/branch schedules");
    puts("PASS: scalar and byte projection, encode shapes, direct-row assembly schedules, and invalid opcode oracles");
    puts("PASS: whole-block symbol, semantic and loan projection; identity, forward reference, call shape, allocation and free rejection oracles");
    puts("PASS: 8 source terminator oracles; canonical return/jump/branch and malformed rows");
    puts("PASS: 9 hierarchy oracles including multi-body/block offsets, empty array, capacity and malformed fields");
    puts("PASS: 5 whole operation arrays, 4 malformed arrays and 12 independent signature/catalogue layouts, 6 terminator projections");
    return 1;
}
#endif

#ifdef AILIG_NATIVE_TEMP
/* Compare the nested path repetition and direct loan joins with an
   independent host traversal / the retained packed-grant plan. */
static int borrowed_loan_repeat_oracles(void) {
    struct borrowed_module *mod=calloc(1,sizeof(*mod)+2*sizeof(struct borrowed_path));
    struct borrowed_block *old=calloc(1,sizeof(*old)),*fresh=calloc(1,sizeof(*fresh));
    if (!mod || !old || !fresh) {free(mod);free(old);free(fresh);return 0;}
    mod->count=2;struct borrowed_path *path=&mod->paths[0];
    int ok=1;unsigned admitted=0,rejected=0;
    for (unsigned trial=0;ok && trial<512;trial++) {
        old->arity=2;old->m.count=(trial&256)?0:4;
        path->allocations=5;path->heap=(trial>>4)&1 ? 5:0;
        mod->paths[1].return_origins=(trial>>5)&3;
        struct m4_op *v=old->m.ops;
        v[0]=(struct m4_op){.kind=1,.allocation=(trial>>2)&3};
        v[1]=(struct m4_op){.kind=M4_CALL,.first=0,.second=(trial&1)?0:1,
            .callee_index=(trial>>7)&1?2:1,.arg2tag=M4_REF,.result_tag=(trial>>6)&1?M4_REF:M4_NUM};
        v[2]=(struct m4_op){.kind=4,.first=(trial>>3)&1?3:2};
        v[3]=(struct m4_op){.kind=(trial>>1)&1?3:M4_XOR,.first=(trial>>2)&1?2:0};
        memcpy(fresh,old,sizeof(*old));
        uint64_t slots_a[6]={0x101,0x202},slots_b[6]={0x101,0x202};
        uint64_t meta[12]={0},freed[4]={0};
        unsigned live=0;
        int prior=borrowed_loan_metadata_rows(mod,&old->m,meta);
        struct ailig_native_result_v1 r={0};
        if (prior) {
            const struct ailig_word_region_v1 grants[]={{meta,3*old->m.count,8,0},
                {slots_a,2+old->m.count,8,1},{freed,old->m.count,8,1}};
            const struct ailig_word_plan_v1 plan={.initial={old->m.count,2,0},.regions=grants,
                .region_count=3,.fuel=512,.program_action=73,.step=ailig_graph_main};
            r=ailig_word_machine_v1(&plan);
            prior=!r.status && r.value && borrowed_publish_freed(&old->m,freed,path->allocations,path->heap);
        }
        int next=borrowed_loan_operations(mod,path,fresh,slots_b,&live);
        ok=prior==next;
        if (ok && prior) {
            admitted++;
            ok=live==r.value-1 && !memcmp(slots_a,slots_b,sizeof slots_a) &&
                !memcmp(old->m.ops,fresh->m.ops,sizeof old->m.ops);
        } else rejected++;
        if (!ok) fprintf(stderr,"fused loan repeat mismatch at %u (%d/%d)\n",trial,prior,next);
    }
    free(mod);free(old);free(fresh);
    if (ok) printf("PASS: fused loan operations %u admitted and %u rejected\n",admitted,rejected);
    return ok;
}

static int borrowed_path_provenance_oracles(void) {
    struct borrowed_module *mod=calloc(1,sizeof(*mod)+2*sizeof(struct borrowed_path));
    struct borrowed_block *a=calloc(3,sizeof(*a)),*b=calloc(3,sizeof(*b)),*c=calloc(3,sizeof(*c));
    if (!mod || !a || !b || !c) {free(mod);free(a);free(b);free(c);return 0;}
    mod->count=2;struct borrowed_path *p=&mod->paths[0];
    unsigned admitted=0,rejected=0;int ok=1;
    for (unsigned trial=0;ok && trial<256;trial++) {
        memset(a,0,3*sizeof(*a));
        p->count=3;p->allocations=0;p->heap=0;
        p->result_tag=(trial&1)?M4_REF:M4_NUM;
        mod->paths[1].return_origins=(trial>>1)&3;
        for (unsigned j=0;j<3;j++) {
            a[j].arity=2;a[j].tags[0]=M4_REF;a[j].tags[1]=M4_REF;
            a[j].m.count=1;
            a[j].m.ops[0]=(struct m4_op){.kind=M4_CALL,.first=0,.second=(trial>>3)&1?0:1,
                .callee_index=1,.arg2tag=M4_REF,.result_tag=(trial>>4)&1?M4_REF:M4_NUM};
            a[j].m.ret=(trial>>5)&1?2:0;
        }
        a[0].count=2;
        for (unsigned j=0;j<2;j++) {
            a[0].edges[j].target_index=j+1;a[0].edges[j].arity=2;
            a[0].edges[j].slots[0]=(trial>>6)&1?1:0;
            a[0].edges[j].slots[1]=(trial>>7)&1?0:1;
        }
        p->operation_count=3;
        if (trial&32) {
            /* Heap ownership across a block edge, free and possible
               use-after-free; each function owns its private descriptors. */
            p->count=2;p->allocations=1;p->heap=1;p->result_tag=M4_NUM;
            a[0].m.ops[0]=(struct m4_op){.kind=1,.allocation=0};
            a[0].count=1;a[0].edges[0].target_index=1;
            a[0].edges[0].slots[0]=0;a[0].edges[0].slots[1]=2;
            a[1].m.count=2;a[1].m.ops[0]=(struct m4_op){.kind=4,.first=1,.allocation=99};
            a[1].m.ops[1]=(struct m4_op){.kind=3,.first=(trial&8)?1:0};
        }
        memcpy(b,a,3*sizeof(*a));memcpy(c,a,3*sizeof(*a));uint32_t order[]={0,1,2},derived[3]={0};
        struct borrowed_state prior[3]={0},next[3]={0},third[3]={0};
        p->blocks=a;p->return_origins=0;
        int x=borrowed_provenance_order_previous(mod,0,order,prior);
        unsigned returned=p->return_origins;
        p->blocks=b;p->return_origins=0;
        int y=borrowed_provenance_order(mod,0,order,next);
        ok=x==y;
        if (ok && x) {
            admitted++;
            ok=returned==p->return_origins && !memcmp(prior,next,p->count*sizeof(*prior)) &&
                !memcmp(a,b,p->count*sizeof(*a));
        } else rejected++;
        p->blocks=c;p->return_origins=0;
        int z=borrowed_provenance_run(mod,0,derived,third,1);
        if (ok) ok=x==z && !memcmp(order,derived,p->count*sizeof(*order));
        if (ok && x) ok=returned==p->return_origins && !memcmp(prior,third,p->count*sizeof(*prior)) &&
                !memcmp(a,c,p->count*sizeof(*a));
        if (!ok) fprintf(stderr,"path provenance composition mismatch trial %u (%d/%d/%d)\n",trial,x,y,z);
    }
    if (ok) {
        memset(b,0,3*sizeof(*b));p->blocks=b;p->count=2;p->operation_count=0;
        p->result_tag=M4_NUM;p->allocations=p->heap=0;
        b[0].arity=b[1].arity=2;b[0].tags[0]=b[1].tags[0]=M4_REF;
        uint32_t duplicate[]={0,0},outside[]={0,2};
        struct borrowed_state states[3]={0};
        ok=!borrowed_provenance_order(mod,0,duplicate,states);
        memset(states,0,sizeof states);
        if (ok) ok=!borrowed_provenance_order(mod,0,outside,states);
        uint32_t derived[3];
        for (unsigned malformed=0;ok && malformed<4;malformed++) {
            memset(states,0,sizeof states);
            b[0].count=malformed==0?0:malformed==3?3:1;
            b[0].edges[0].target_index=malformed==2?2:1;
            b[1].count=malformed==1?1:0;b[1].edges[0].target_index=0;
            ok=!borrowed_provenance_run(mod,0,derived,states,1);
        }
    }
    free(a);free(b);free(c);free(mod);
    if(ok) printf("PASS: composed provenance %u admitted and %u rejected paths, exact derived order and malformed CFG/order\n",admitted,rejected);
    return ok;
}

/* Direct DAG scheduling: scrambled physical block numbers, fan-out,
   joins and the maximum admitted per-function block extent. */
static int borrowed_path_topology_oracles(void) {
    const unsigned extents[]={1,2,3,8,17,64,127,255};
    struct borrowed_module *mod=calloc(1,sizeof(*mod)+sizeof(struct borrowed_path));
    if (!mod) return 0;
    mod->count=1;
    struct borrowed_path *p=&mod->paths[0];p->result_tag=M4_NUM;
    unsigned count=0;int ok=1;
    for (unsigned trial=0;ok && trial<sizeof extents/sizeof *extents;trial++) {
        unsigned n=extents[trial];p->count=n;
        p->blocks=calloc(n,sizeof(*p->blocks));
        if (!p->blocks) {ok=0;break;}
        uint32_t offsets[256],edges[510],prior[255],fresh[255],logical[255];
        struct borrowed_state old[255]={0},next[255]={0};
        unsigned m=0;
        logical[0]=0;
        for (unsigned i=1;i<n;i++) logical[i]=n-i;
        for (unsigned i=0;i<n;i++) {
            struct borrowed_block *b=&p->blocks[logical[i]];
            b->arity=2;b->tags[0]=M4_REF;b->tags[1]=M4_NUM;b->m.ret=1;
            if (i+1<n) {
                b->count=1;b->edges[0].target_index=logical[i+1];
                if (i+2<n) {b->count=2;b->edges[1].target_index=logical[i+2];}
                for (unsigned k=0;k<b->count;k++) {
                    b->edges[k].arity=2;b->edges[k].slots[0]=0;b->edges[k].slots[1]=1;
                }
            }
        }
        for (unsigned i=0;i<n;i++) {
            offsets[i]=m;
            for (unsigned k=0;k<p->blocks[i].count;k++) edges[m++]=p->blocks[i].edges[k].target_index;
        }
        offsets[n]=m;
        ok=!graph_schedule(n,offsets,m,edges,0,prior) &&
            borrowed_provenance_order_previous(mod,0,prior,old) &&
            borrowed_provenance_run(mod,0,fresh,next,1) &&
            !memcmp(prior,fresh,n*sizeof(*prior)) && !memcmp(old,next,n*sizeof(*old));
        free(p->blocks);p->blocks=NULL;
        count++;
    }
    free(mod);
    if(ok) printf("PASS: %u direct topology/loan schedules through 255 blocks\n",count);
    else fprintf(stderr,"direct path topology failed at extent %u\n",extents[count-1]);
    return ok;
}

static void *arena_fail_resize(void *p,size_t old,size_t size) {
    (void)p;(void)old;(void)size;
    return NULL;
}

static int workspace_oracles(void) {
    for (unsigned n=0;n<=PATH_SCHEMA_FUNCTIONS+1;n++) {
        struct ailig_region_v1 workspace={0},rows={0},source={0};
        int status=freestanding_workspace(&workspace,1,n);
        if (!n || n>PATH_SCHEMA_FUNCTIONS) {
            if (!status || workspace.base || workspace.bytes) return 0;
            continue;
        }
        struct borrowed_module *mod=workspace.base;
        if (status || !mod || mod->capacity!=n || mod->count || mod->block_owner.base ||
            mod->paths[n-1].blocks || mod->paths[n-1].count) return 0;
        freestanding_release(mod,&workspace,&rows,&source);
        if (workspace.base || workspace.bytes) return 0;
    }
    struct ailig_region_v1 workspace={0},rows={0},source={0};
    if (!freestanding_workspace(&workspace,0,1) || workspace.base ||
        freestanding_workspace(&workspace,0,0) || workspace.bytes!=sizeof(struct m4)) return 0;
    freestanding_release(NULL,&workspace,&rows,&source);
    return !workspace.base && !workspace.bytes;
}

static struct borrowed_block *borrowed_add_block(struct borrowed_module *mod,struct borrowed_path *p) {
    if (!mod->count || mod->count>mod->capacity || p!=&mod->paths[mod->count-1] ||
        p->blocks || mod->block_owner.bytes%sizeof(*p->blocks)) return NULL;
    const struct ailig_word_region_v1 grants[]={
        {mod->paths,mod->count*sizeof(*p),1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={mod->count,mod->block_used,
        mod->block_owner.bytes/sizeof(*p->blocks)},.regions=grants,.region_count=2,
        .fuel=128,.program_action=255,.step=ailig_graph_main};
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,2,ailig_temp_resize,&mod->block_owner,1);
    if (got.status==3 || (!got.status && got.value==UINT64_MAX)) {mod->oom=1;return NULL;}
    if (got.status || got.value!=mod->block_used+1u) return NULL;
    mod->block_used=(unsigned)got.value;
    return borrowed_block_at(mod,p,p->count-1);
}
static int borrowed_module_arena_oracles(void) {
    const unsigned extents[]={1,2,5,9,17,33};
    enum { N=sizeof extents/sizeof *extents, MAX=512 };
    struct borrowed_module *mod=calloc(1,sizeof(*mod)+N*sizeof(struct borrowed_path));
    if (!mod) return 0;
    mod->capacity=N;mod->count=1;
    struct borrowed_path *p=&mod->paths[0];
    const struct ailig_word_region_v1 grants[]={{p,sizeof(*p),1,1},{NULL,0,1,1}};
    struct ailig_word_plan_v1 plan={.initial={1,0,0},.regions=grants,.region_count=2,
        .fuel=128,.program_action=255,.step=ailig_graph_main};
    struct ailig_native_result_v1 failed=ailig_word_machine_v5(&plan,2,arena_fail_resize,&mod->block_owner,1);
    int ok=failed.status==3 && !mod->block_owner.base && !p->count && !p->block_start;
    unsigned used=0,growth=0;
    uint32_t offsets[N+1],expected_rows[N+1],edges[MAX],expected[MAX];
    size_t m=0,actual=0;
    for (unsigned f=0;ok && f<N;f++) {
        mod->count=f+1;p=&mod->paths[f];expected_rows[f]=(uint32_t)m;
        for (unsigned j=0;ok && j<extents[f];j++) {
            uint64_t generation=mod->block_owner.generation;
            struct borrowed_block *b=borrowed_add_block(mod,p);
            if (!b) {ok=0;break;}
            growth+=generation!=mod->block_owner.generation;
            ok=!p->blocks && p->block_start==used-j && p->count==j+1 &&
                mod->block_used==used+1 && !b->m.count && !b->name[0];
            b->m.ret=used+1;b->m.count=(f+j)%5;p->operation_count+=b->m.count;
            for (unsigned k=0;k<b->m.count;k++) {
                b->m.ops[k].kind=(f+j+k)%3 ? M4_CALL : M4_ADD;
                b->m.ops[k].callee_index=(f+2*j+k)%N;
                if (b->m.ops[k].kind==M4_CALL) expected[m++]=b->m.ops[k].callee_index;
            }
            used++;
            if (f==0 && j==0 && ok) {
                struct ailig_region_v1 before=mod->block_owner;
                plan.initial[1]=1;plan.initial[2]=1;
                failed=ailig_word_machine_v5(&plan,2,arena_fail_resize,&mod->block_owner,1);
                ok=failed.status==3 && !memcmp(&before,&mod->block_owner,sizeof before) &&
                    p->count==1 && !p->block_start && b->m.ret==1;
            }
            for (unsigned t=0;t<=f;t++) if (mod->paths[t].blocks) ok=0;
        }
    }
    expected_rows[N]=(uint32_t)m;
    if (ok) {
        mod->paths[1].block_start++;
        ok=!borrowed_bind_arena(mod) && !mod->paths[0].blocks &&
            !borrowed_module_call_edges(mod,offsets,NULL,0,0,&actual);
        mod->paths[1].block_start--;
    }
    if (ok) ok=borrowed_bind_arena(mod) && growth>=6 && !borrowed_add_block(mod,&mod->paths[N-1]);
    for (unsigned f=0;ok && f<N;f++) for (unsigned j=0;j<extents[f];j++)
        if (mod->paths[f].blocks[j].m.ret!=mod->paths[f].block_start+j+1) ok=0;
    if (ok) ok=borrowed_module_call_edges(mod,offsets,NULL,0,0,&actual) && actual==m &&
        !memcmp(offsets,expected_rows,sizeof offsets) &&
        borrowed_module_call_edges(mod,offsets,edges,m,1,&actual) && actual==m &&
        !memcmp(edges,expected,m*sizeof(*edges));
    for (unsigned f=0;ok && f<N;f++) {
        size_t count=0;uint32_t old[MAX];
        ok=borrowed_path_call_edges(&mod->paths[f],N,old,offsets[f+1]-offsets[f],1,&count) &&
            count==offsets[f+1]-offsets[f] && !memcmp(old,edges+offsets[f],count*sizeof(*old));
    }
    if (ok) {
        offsets[1]++;
        ok=!borrowed_module_call_edges(mod,offsets,edges,m,1,&actual);offsets[1]--;
        ok=ok && !borrowed_module_call_edges(mod,offsets,edges,m-1,1,&actual) &&
            !borrowed_module_call_edges(mod,offsets,edges,m+1,1,&actual);
        mod->paths[N-1].operation_count++;
        ok=ok && !borrowed_module_call_edges(mod,offsets,NULL,0,0,&actual);
        mod->paths[N-1].operation_count--;
        p=&mod->paths[0];p->blocks[0].m.count=1;p->blocks[0].m.ops[0].kind=M4_CALL;
        p->blocks[0].m.ops[0].callee_index=N;
        ok=ok && !borrowed_module_call_edges(mod,offsets,NULL,0,0,&actual);
    }
    if (ailig_region_resize_v1(&mod->block_owner,0,0,ailig_temp_resize)) ok=0;
    free(mod);
    if (ok) printf("PASS: module arena %u functions, %u blocks, %u growths, %zu CSR edges, partition/provider failures\n",N,used,growth,m);
    return ok;
}

static int borrowed_module_arena_limits(void) {
    enum { N=5, LIMIT=PATH_STORAGE_BUDGET/sizeof(struct borrowed_block) };
    struct borrowed_module *mod=calloc(1,sizeof(*mod)+N*sizeof(struct borrowed_path));
    if (!mod) return 0;
    mod->capacity=N;
    int ok=1;
    for (unsigned f=0;ok && f<N;f++) {
        mod->count=f+1;
        struct borrowed_path *p=&mod->paths[f];
        unsigned target=f<N-1?PATH_FRAME_BLOCKS:LIMIT-(N-1)*PATH_FRAME_BLOCKS;
        for (unsigned j=0;ok && j<target;j++) {
            struct borrowed_block *b=borrowed_add_block(mod,p);
            if (!b) {ok=0;break;}
            b->m.ret=mod->block_used;
        }
        struct ailig_region_v1 before=mod->block_owner;
        ok=ok && !borrowed_add_block(mod,p) && p->count==target &&
            !memcmp(&before,&mod->block_owner,sizeof before) && mod->oom==(f==N-1);
    }
    if (ok) ok=mod->block_used==LIMIT && mod->block_owner.bytes==LIMIT*sizeof(struct borrowed_block) &&
        borrowed_bind_arena(mod);
    for (unsigned f=0;ok && f<N;f++) {
        const struct borrowed_path *p=&mod->paths[f];
        for (unsigned j=0;j<p->count;j++) if (p->blocks[j].m.ret!=p->block_start+j+1) ok=0;
    }
    if (ailig_region_resize_v1(&mod->block_owner,0,0,ailig_temp_resize)) ok=0;
    free(mod);
    if (ok) printf("PASS: arena exact %u-row storage budget, 255-row function limits and rejected growth\n",LIMIT);
    return ok;
}

/* Compare module-wide traversal with independent path invocations.
   The second function starts at a nonzero arena offset. */
static int borrowed_module_oracles(void) {
    struct borrowed_module *mod=calloc(1,sizeof(*mod)+2*sizeof(struct borrowed_path));
    if (!mod) return 0;
    mod->capacity=2;mod->unit=1;mod->boolean=1;
    int ok=1;
    for (unsigned f=0;ok && f<2;f++) {
        mod->count++;
        struct borrowed_path *p=&mod->paths[f];
        memcpy(p->name,f?"worker":"main",f?7:5);
        p->result_tag=f?M4_REF:M4_NUM;
        for (unsigned j=0;j<3;j++) {
            struct borrowed_block *b=borrowed_add_block(mod,p);
            if (!b) {ok=0;break;}
            b->arity=2;b->tags[0]=b->tags[1]=M4_REF;
            if (j==0) {
                b->count=2;
                for (unsigned k=0;k<2;k++) {
                    b->edges[k].arity=2;b->edges[k].target_index=k+1;
                    b->edges[k].slots[0]=0;b->edges[k].slots[1]=1;
                }
            }
        }
    }
    struct memory_call_signature sig[2];
    ok=ok && borrowed_bind_arena(mod) && borrowed_module_signatures(mod,sig) &&
        mod->entry==0 && !strcmp(sig[1].name,"worker") && sig[1].shape==0x20202;
    struct borrowed_path *a=mod->paths,*b=a+1;
    unsigned accepted=0,rejected=0;
    if (ok) {
        a->operation_count=1;
        a->blocks[0].m.count=1;
        a->blocks[0].m.ops[0]=(struct m4_op){.kind=M4_CALL,.first=0,.second=1,
            .callee_index=1,.arg2tag=M4_REF,.result_tag=M4_REF};
        for (unsigned t=0;ok && t<64;t++) {
            b->blocks[1].m.ret=t&1;b->blocks[2].m.ret=(t>>1)&1;
            b->blocks[0].edges[0].slots[0]=(t>>2)&1;
            b->blocks[0].edges[0].slots[1]=(t>>3)&1;
            a->blocks[0].edges[0].slots[0]=(t&16)?2:0;
            a->blocks[0].edges[0].slots[1]=(t>>5)&1;
            uint32_t order[3];struct borrowed_state states[3]={0};
            int prior=borrowed_provenance_run(mod,1,order,states,1);
            memset(states,0,sizeof states);
            prior=prior && borrowed_provenance_run(mod,0,order,states,1);
            unsigned origins=b->return_origins;
            b->return_origins=a->return_origins=0;
            int next=borrowed_module_provenance(mod)==0;
            ok=prior==next && (!next || origins==b->return_origins);
            if (next) accepted++;else rejected++;
        }
        b->blocks[0].edges[0].slots[0]=0;b->blocks[0].edges[0].slots[1]=1;
        a->blocks[0].edges[0].slots[0]=0;a->blocks[0].edges[0].slots[1]=1;
        ok=ok && !borrowed_module_provenance(mod);
        a->blocks[0].m.ops[0].callee_index=0;
        ok=ok && borrowed_module_provenance(mod)!=0;
        a->blocks[0].m.ops[0].callee_index=1;
        b->blocks[0].edges[0].target_index=3;
        ok=ok && borrowed_module_provenance(mod)!=0;
        b->blocks[0].edges[0].target_index=1;
        b->block_start--;
        ok=ok && borrowed_module_provenance(mod)!=0;
        b->block_start++;
        const char *invalid[]={"main","abc","worker.bad","worker-bad",""};
        for (unsigned i=0;ok && i<5;i++) {
            memset(b->name,0,sizeof b->name);
            memcpy(b->name,invalid[i],strlen(invalid[i]));
            ok=!borrowed_module_signatures(mod,sig);
        }
        memset(b->name,'x',sizeof b->name);
        ok=ok && !borrowed_module_signatures(mod,sig);
    }
    if (ailig_region_resize_v1(&mod->block_owner,0,0,ailig_temp_resize)) ok=0;
    free(mod);
    if (ok && accepted && rejected)
        printf("PASS: module provenance %u admitted, %u rejected, malformed CSR/CFG and signature boundaries\n",accepted,rejected);
    return ok && accepted && rejected;
}

/* Two functions share block names. Edges must remain local even when a
   matching target exists elsewhere in the contiguous module. */
static int borrowed_module_semantic_oracles(void) {
    struct borrowed_module *mod=calloc(1,sizeof(*mod)+2*sizeof(struct borrowed_path));
    if (!mod) return 0;
    struct memory_call_signature sigs[2];
    mod->capacity=2;
    int ok=1;
    for (unsigned f=0;ok && f<2;f++) {
        mod->count++;
        struct borrowed_path *p=&mod->paths[f];
        strcpy(p->name,f?"worker":"main");p->result_tag=M4_NUM;
        for (unsigned j=0;j<2;j++) {
            struct borrowed_block *b=borrowed_add_block(mod,p);
            if (!b) {ok=0;break;}
            strcpy(b->name,j?"work":"entry");b->arity=2;
            b->tags[0]=M4_REF;b->tags[1]=M4_NUM;
            strcpy(b->m.param[0],"cell");strcpy(b->m.param[1],"value");
            if (!j) {
                b->count=1;b->edges[0].arity=2;
                strcpy(b->edges[0].target,"work");
                strcpy(b->edges[0].args[0],"param:cell");
                strcpy(b->edges[0].args[1],"param:value");
            } else {
                b->m.count=1;strcpy(b->m.ops[0].id,"sum");
                strcpy(b->m.ops[0].opcode,"u64.add.wrapping");
                strcpy(b->m.ops[0].x,"param:value");strcpy(b->m.ops[0].y,"param:value");
                strcpy(b->m.result,"sum:value");
            }
        }
    }
    ok=ok && borrowed_bind_arena(mod) && borrowed_module_signatures(mod,sigs) &&
        borrowed_module_semantics(mod,sigs) && !borrowed_module_provenance(mod);
    for (unsigned i=0;ok && i<2;i++) {
        struct borrowed_path *p=&mod->paths[i];
        ok=p->blocks[0].edges[0].target_index==1 && p->blocks[1].base==2 &&
            p->blocks[1].m.ret==2 && p->frame==40 && p->storage_base==5 && p->operation_count==1;
    }
    if (ok) {
        struct borrowed_block *b=mod->paths[1].blocks;
        char *fields[]={b->name,b->m.param[0],b->edges[0].target,b->edges[0].args[1],
            b[1].m.ops[0].id,b[1].m.ops[0].opcode,b[1].m.ops[0].callee,b[1].m.result};
        const size_t sizes[]={64,64,64,80,64,24,64,80};
        for (unsigned i=0;ok && i<8;i++) {
            char saved[80];memcpy(saved,fields[i],sizes[i]);memset(fields[i],'a',sizes[i]);
            ok=!borrowed_module_semantics(mod,sigs);
            memcpy(fields[i],saved,sizes[i]);
            ok=ok && borrowed_module_semantics(mod,sigs);
        }
        strcpy(b[1].name,"workx");
        ok=ok && !borrowed_module_semantics(mod,sigs);
        strcpy(b[1].name,"work");strcpy(b->m.param[1],"cell");
        ok=ok && !borrowed_module_semantics(mod,sigs);
        strcpy(b->m.param[1],"value");mod->paths[1].block_start--;
        ok=ok && !borrowed_module_semantics(mod,sigs);
    }
    if (ailig_region_resize_v1(&mod->block_owner,0,0,ailig_temp_resize)) ok=0;
    free(mod);
    if (ok) puts("PASS: module typing, local targets, frames, eight field bounds and malformed partitions");
    else fprintf(stderr,"module typing oracle failed\n");
    return ok;
}

static int borrowed_repeat_oracles(void) {
    enum { N=5, CAP=30 };
    struct borrowed_path p={.count=N};
    p.blocks=calloc(N,sizeof(*p.blocks));
    if (!p.blocks) return 0;
    unsigned comparisons=0;
    int ok=1;
    for (unsigned trial=0;ok && trial<128;trial++) {
        uint32_t expected[CAP],actual[CAP];
        size_t count=0,got=0;
        p.operation_count=0;
        for (unsigned j=0;j<N;j++) {
            struct m4 *m=&p.blocks[j].m;
            m->count=(trial+j)%7;
            p.operation_count+=m->count;
            for (unsigned k=0;k<m->count;k++) {
                struct m4_op *v=&m->ops[k];
                v->kind=(trial+j+k)%3 ? M4_CALL : M4_ADD;
                v->callee_index=(trial+2*j+k)%N;
                if (v->kind==M4_CALL) expected[count++]=v->callee_index;
            }
        }
        memset(actual,0xa5,sizeof actual);
        ok=borrowed_path_call_edges(&p,N,NULL,0,0,&got) && got==count &&
            borrowed_path_call_edges(&p,N,actual,count,1,&got) && got==count &&
            !memcmp(expected,actual,count*sizeof(*actual));
        if (ok && count) ok=!borrowed_path_call_edges(&p,N,actual,count-1,1,&got);
        if (ok) ok=!borrowed_path_call_edges(&p,N,actual,count+1,1,&got);
        if (ok) {p.operation_count++;ok=!borrowed_path_call_edges(&p,N,NULL,0,0,&got);p.operation_count--;}
        comparisons++;
    }
    if (ok) {
        p.blocks[0].m.count=M4_MAX+1;
        ok=!borrowed_path_call_edges(&p,N,NULL,0,0,&(size_t){0});
        p.blocks[0].m.count=1;p.operation_count=1;
        for (unsigned i=1;i<N;i++) p.blocks[i].m.count=0;
        p.blocks[0].m.ops[0].kind=M4_CALL;p.blocks[0].m.ops[0].callee_index=N;
        if (ok) ok=!borrowed_path_call_edges(&p,N,NULL,0,0,&(size_t){0});
        p.blocks[0].m.ops[0].callee_index=0;
        const struct ailig_word_region_v1 grants[]={{p.blocks,N*sizeof(*p.blocks),1,0},
            {NULL,0,4,1},{NULL,0,4,1}};
        struct ailig_word_plan_v1 plan={.initial={N,N,1,0},.regions=grants,.region_count=3,
            .fuel=1,.program_action=251,.step=ailig_graph_main};
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
        if (ok) ok=r.status==1 && !r.value;
    }
    unsigned joins=0;
    for (unsigned trial=0;ok && trial<256;trial++) {
        const unsigned source=trial%N,edge_count=(trial>>1)%3;
        struct borrowed_block *b=&p.blocks[source];
        b->count=edge_count;
        uint32_t packed[8]={0};
        uint64_t slots[5]={0x101,0x202,0x80404,0,0};
        struct borrowed_state old[N]={0},fresh[N]={0};
        unsigned live=(trial>>5)&1 ? 8 : 0;
        for (unsigned j=0;j<N;j++) {
            p.blocks[j].arity=3;
            p.blocks[j].tags[0]=M4_REF;
            p.blocks[j].tags[1]=((trial>>3)&1)?M4_REF:M4_NUM;
            p.blocks[j].tags[2]=M4_NUM;
            if ((trial>>6)&1) {old[j].initialized=1;old[j].live=(trial>>7)&1?8:0;}
        }
        for (unsigned k=0;k<edge_count;k++) {
            struct borrowed_edge *e=&b->edges[k];
            e->target_index=(source+k+1)%N;e->arity=3;
            e->slots[0]=(trial+k)%3;e->slots[1]=(trial+k+1)%3;e->slots[2]=4;
            packed[4*k]=e->target_index;
            for (unsigned i=0;i<3;i++)
                packed[4*k+i+1]=p.blocks[e->target_index].tags[i]==M4_REF ? e->slots[i]:512;
        }
        memcpy(fresh,old,sizeof old);
        unsigned ret=edge_count?512:((trial>>4)&1?0:512);
        const struct ailig_word_region_v1 a[]={{packed,4*edge_count,4,0},{slots,5,8,0},{old,N*8,4,1}};
        const struct ailig_word_region_v1 d[]={{p.blocks,N*sizeof(*p.blocks),1,0},
            {slots,5,8,0},{fresh,N*8,4,1},{NULL,0,4,1}};
        struct ailig_word_plan_v1 prior={.initial={edge_count,live,0,ret},.regions=a,
            .region_count=3,.fuel=640,.program_action=79,.step=ailig_graph_main};
        struct ailig_word_plan_v1 direct={.initial={edge_count,live,0,ret,source,N},.regions=d,
            .region_count=4,.fuel=768,.program_action=252,.step=ailig_graph_main};
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 x=ailig_word_machine_v1(&prior),
            y=ailig_word_machine_v3(&direct,8,ailig_temp_resize,&unused,3);
        ok=!x.status && !y.status && x.value==y.value && !memcmp(old,fresh,sizeof old);
        joins++;
    }
    free(p.blocks);
    if (!ok) {fprintf(stderr,"borrowed repeat oracle failed: %u/%u\n",comparisons,joins);return 0;}
    printf("PASS: %u nested path repetitions and %u direct loan joins\n",comparisons,joins);
    return 1;
}
#endif

int main(int argc, char **argv) {
    if (argc==2 && !strcmp(argv[1],"--index-stream")) return index_stream();
    if (argc>1 && !output_contract(argv[1])) { fputs("invalid output ownership\n",stderr); return 1; }
    if (!interface_decisions()) { fputs("invalid interface plan\n",stderr); return 1; }
    if (!split_digest()) return 1;
#ifdef AILIG_NATIVE_TEMP
    if (!sha_grant_oracles() || !output_publication_oracles() || !document_byte_oracles()) return 1;
#endif
    if (!document_decisions()) { fputs("invalid document plan\n",stderr); return 1; }
    if (!memory_decisions()) { fputs("invalid memory decision\n",stderr); return 1; }
    if (!slot_access()) { fputs("invalid slot access\n",stderr); return 1; }
    if (!policy()) { fputs("invalid CIR policy\n", stderr); return 1; }
    if (!types()) { fputs("invalid CIR type resolution\n", stderr); return 1; }
    if (!fields() || !wide_fields() || !schema_projections()) { fputs("invalid field traversal\n", stderr); return 1; }
    if (ailig_module_main(207,0,2) || ailig_module_main(207,2,2) ||
        ailig_module_main(207,UINT64_MAX,1) || ailig_module_main(207,2,3) != 3)
        return 1;
    if (!borrowed_descriptor_route_oracles()) return 1;
#ifdef AILIG_NATIVE_TEMP
    if (!source_effect_oracle() || !cir_arena_oracle() || !source_arena_oracle() || !borrowed_header_oracle() || !borrowed_row_decoder_oracle() || !borrowed_schedule_oracle()) return 1;
    if (!workspace_oracles() || !memory_decode_oracles() || !borrowed_module_semantic_oracles() || !borrowed_module_oracles() || !borrowed_module_arena_oracles() || !borrowed_module_arena_limits() || !borrowed_repeat_oracles() || !borrowed_loan_repeat_oracles() || !borrowed_path_provenance_oracles() || !borrowed_path_topology_oracles()) return 1;
#endif
    if (!freestanding_plans()) { fputs("invalid freestanding plans\n",stderr); return 1; }
#ifdef AILIG_NATIVE_TEMP
    if (!local_effect_continuations() || !scalar_effect_projections() || !declaration_arenas() || !target_and_csr_projections() || !paired_branch_effects() || !bound_scope_rejections() || !projected_document_routes() || !retained_body_schedules() || !canonical_identity_oracles() || !body_binding_oracles() || !signature_mark_oracles() || !amd64_verified_call_schedules() || !amd64_verified_cfg_targets()) { fputs("invalid local effect continuation\n",stderr); return 1; }
#endif
    if (!validator_plans() || !mnemonic_projections() || !signature_projections() || !named_port_projections() || !argument_projections() || !object_array_projections() || !collective_recipe_projections()) { fputs("invalid validator plans\n",stderr); return 1; }
    if (!amd64_plans()) { fputs("invalid AMD64 plans\n",stderr); return 1; }
    if (!aggregate_serialization()) { fputs("invalid aggregate serialization plans\n",stderr); return 1; }
    if (!serialization_plans()) { fputs("invalid serialization plans\n",stderr); return 1; }
    if (!token_allocation_plans()) { fputs("invalid token/allocation plans\n",stderr); return 1; }
    if (!frame_address_plans()) { fputs("invalid frame/address plan\n",stderr); return 1; }
    if (!metadata()) { fputs("invalid tree metadata\n", stderr); return 1; }
    if (ailig_module_main(167,'0',((uint64_t)UINT32_MAX << 8) | 2) ||
        ailig_module_main(175,7,7) || ailig_module_main(175,8,7) ||
        ailig_module_main(175,0,UINT64_C(4294967296)) ||
        ailig_module_main(175,1,UINT64_C(4294967296)) != UINT32_MAX ||
        ailig_module_main(183,0,128) != 128 || ailig_module_main(183,128,255) ||
        ailig_module_main(183,128,256) != 256 || ailig_module_main(183,UINT64_MAX,UINT64_MAX))
        return 1;
    const char *valid[] = {"{}", "[]", "{\"\":0,\"a\":[{},[],true,false,null]}",
                           "[[1],{\"a\":1,\"aa\":2}]", "12345678901234567890"};
    const char *bad[] = {"", "{", "[", "[}", "{]", "[1,]", "[,0]", "[1 2]",
                         "{\"a\":0,}", "{\"a\":1,\"a\":2}", "{\"b\":0,\"a\":0}",
                         "{\"a\"0}", "{\"a\":}", "{0:1}", "{\"a\":1]", "[]0",
                         "0,", "00", "true ", "123456789012345678901", "\"\\n\""};
    for (size_t i=0; i<sizeof(valid)/sizeof(*valid); ++i)
        if (!accepts(valid[i])) { fprintf(stderr,"rejected %s\n",valid[i]); return 1; }
    for (size_t i=0; i<sizeof(bad)/sizeof(*bad); ++i)
        if (accepts(bad[i])) { fprintf(stderr,"accepted %s\n",bad[i]); return 1; }
    if (!accepts("{\"a\":{\"z\":0},\"aa\":1}") ||
        accepts("{\"aa\":0,\"a\":1}") || accepts("{\"\":0,\"\":1}") ||
        accepts("{\"z\":{\"a\":0},\"b\":1}")) return 1;
    /* Force repeated reallocations while an outer key is live. */
    char wide[1024];
    strcpy(wide, "{\"a\":[");
    for (int i=0; i<300; ++i) strcat(wide, "0,");
    strcat(wide, "0],\"b\":{}}");
    if (!accepts(wide)) return 1;
    wide[strlen(wide)-6] = 'a';
    if (accepts(wide)) return 1;
    char buf[140];
    for (size_t n=32; n<=33; ++n) {
        memset(buf,'[',n);
        buf[n]='0';
        memset(buf+n+1,']',n);
        buf[2*n+1]=0;
        if (accepts(buf) != (n==32)) return 1;
    }
    for (size_t n=128; n<=129; ++n) {
        buf[0]='"';
        memset(buf+1,'x',n);
        buf[n+1]='"';
        buf[n+2]=0;
        if (accepts(buf) != (n==128)) return 1;
    }
    memset(buf,'a',97);
    buf[97]=0;
    if (identifier(buf)) return 1;
    buf[96]=0;
    if (!identifier(buf) || !identifier("a.b_c-9") || identifier("9a")) return 1;
    puts("CIR syntax: containers, order, scalar limits and identifiers passed");
    return 0;
}
