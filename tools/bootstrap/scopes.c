/* Native tables and DFS workspace for the pure bootstrap. */
#include <stdint.h>
#include "output.h"
#include "storage_abi.h"
#include "runtime_abi.h"
#include <stdlib.h>
#include <string.h>
#include <stddef.h>

#ifdef AILIG_NATIVE_TEMP
extern __typeof__(memcpy) ailig_memcpy;
#define memcpy ailig_memcpy
extern __typeof__(memmove) ailig_memmove;
#define memmove ailig_memmove
extern __typeof__(memset) ailig_memset;
#define memset ailig_memset
extern __typeof__(memcmp) ailig_memcmp;
#define memcmp ailig_memcmp
extern __typeof__(memchr) ailig_memchr;
#define memchr ailig_memchr
extern __typeof__(strlen) ailig_strlen;
#define strlen ailig_strlen
extern __typeof__(strcmp) ailig_strcmp;
#define strcmp ailig_strcmp
extern __typeof__(strncmp) ailig_strncmp;
#define strncmp ailig_strncmp
extern __typeof__(strchr) ailig_strchr;
#define strchr ailig_strchr
extern __typeof__(strpbrk) ailig_strpbrk;
#define strpbrk ailig_strpbrk
extern __typeof__(strstr) ailig_strstr;
#define strstr ailig_strstr
#endif

enum { MAX_ITEMS = 1048576, NAME_LIMIT = 96 };
struct slot {
    uint64_t value;
    unsigned char length;
    char name[NAME_LIMIT];
};
/* Only temporary objects use the mapping ABI. Portable and ctypes clients
   retain the original heap ownership contract for published outputs. */
#ifdef AILIG_NATIVE_TEMP
extern void *ailig_temp_resize(void *,size_t,size_t);
#else
static void *ailig_temp_resize(void *p, size_t old, size_t size) {
    (void)old;
    if (!size) { free(p); return NULL; }
    return realloc(p,size);
}
#endif

/* Existing pointer/count interfaces adapt to the explicit native region
   contract. Their caller remains responsible for invalidating raw aliases.
   New workspaces below keep the owner and a real exclusive loan. */
static void *temp_resize(void *p,size_t old,size_t size) {
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 owner={p,old,p!=NULL,0};
    uint64_t status=ailig_region_resize_v1(&owner,size,size ? 1 : 0,ailig_temp_resize);
    if (status) return size ? NULL : p;
    return owner.base;
#else
    return ailig_temp_resize(p,old,size);
#endif
}

static void temp_release(void *p, size_t size) {
    if (p && temp_resize(p,size,0)) {
#ifdef AILIG_STANDALONE
        __builtin_trap();
#else
        abort();
#endif
    }
}


extern uint64_t ailig_module_main(uint64_t, uint64_t, uint64_t);
extern uint64_t ailig_module_normalizebyte(uint64_t,uint64_t);
struct byte_filter_result { uint64_t written, status; };
typedef uint64_t (*byte_filter_step)(uint64_t,uint64_t);
#ifdef AILIG_NATIVE_TEMP
extern struct byte_filter_result ailig_byte_filter_v1(const uint8_t *,uint64_t,uint8_t *,
                                                     uint64_t,uint64_t,byte_filter_step);
#else
/* Portable development host only; actual Linux reader uses the versioned
   native runner. This caller owns two distinct extents. */
static struct byte_filter_result ailig_byte_filter_v1(const uint8_t *src,uint64_t len,uint8_t *dst,
                                                       uint64_t cap,uint64_t fuel,byte_filter_step step) {
    struct byte_filter_result r={0,0};
    if (cap<len || !step) {r.status=2;return r;}
    for (uint64_t i=0;i<len;i++) {
        if (!fuel--) {r.status=1;return r;}
        uint64_t value=step(src[i],i+1<len ? src[i+1] : 256);
        if (value>256) {r.status=2;return r;}
        if (value<256) dst[r.written++]=(uint8_t)value;
    }
    return r;
}
#endif

/* New anonymous mappings are zero-filled. The portable adapter needs calloc. */
static void *table_new(size_t n, size_t width) {
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 owner={0};
    if (ailig_region_resize_v1(&owner,n,width,ailig_temp_resize)) return NULL;
    return owner.base;
#else
    size_t bytes=ailig_module_main(567,n,width);
    return bytes ? calloc(1,bytes) : NULL;
#endif
}

static size_t grown(size_t capacity, size_t need) {
#ifdef AILIG_NATIVE_TEMP
    /* Doubling from zero to MAX_ITEMS takes at most 18 steps. The
       runner proves monotone progress; use an explicit bounded fuel. */
    struct ailig_native_result_v1 result=ailig_scalar_until_v1(
        capacity,need,MAX_ITEMS,32,271,ailig_module_main);
    return result.status ? 0 : (size_t)result.value;
#else
    while (capacity<need) {
        uint64_t next=ailig_module_main(271,capacity,need);
        if (next<=capacity || next>MAX_ITEMS) return 0;
        capacity=(size_t)next;
    }
    return capacity;
#endif
}

static void *table_grow(void *ptr, size_t old, size_t n, size_t width) {
    if (n<=old) return NULL;
    size_t previous=old ? ailig_module_main(567,old,width) : 0;
    if (old && !previous) return NULL;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 owner={ptr,previous,ptr!=NULL,0};
    if (ailig_region_resize_v1(&owner,n,width,ailig_temp_resize)) return NULL;
    return owner.base;
#else
    size_t bytes=ailig_module_main(567,n,width);
    if (!bytes) return NULL;
    return temp_resize(ptr,previous,bytes);
#endif
}

/* Portable parser's lexical loop remains an independent control. */
#ifndef AILIG_NATIVE_TEMP
static struct ailig_native_result_v1 prefix_scan(const uint8_t *src,size_t length,size_t index,uint64_t action) {
    struct ailig_native_result_v1 result={0,0};
    while (result.value<length) {
        uint64_t step=ailig_module_main(action,src[result.value],index+result.value);
        if (!step) break;
        if (step!=1) {result.status=2;break;}
        ++result.value;
    }
    return result;
}
#endif

/* Keep names dense. A bucket stores the slot number plus one, zero means empty. */
struct scope {
    size_t used, capacity;
    struct slot *slots;
    uint32_t *buckets;
};
_Static_assert(sizeof(struct slot)*MAX_ITEMS <= (128u<<20), "scope exceeds mapping limit");

void *scope_new(void) { return table_new(1,sizeof(struct scope)); }

void scope_free(struct scope *s) {
    if (!s) return;
    temp_release(s->slots,s->capacity*sizeof(*s->slots));
    temp_release(s->buckets,2*s->capacity*sizeof(*s->buckets));
    temp_release(s,sizeof(*s));
}

#ifdef AILIG_NATIVE_TEMP
_Static_assert(sizeof(struct slot)==112 && offsetof(struct slot,length)==8 &&
    offsetof(struct slot,name)==9 && offsetof(struct scope,capacity)==8 &&
    offsetof(struct scope,slots)==16 && offsetof(struct scope,buckets)==24,
    "Linux symbol lookup ABI");
extern uint64_t ailig_graph_main(uint64_t, uint64_t, uint64_t, uint64_t);
static uint64_t scope_lookup(struct scope *s,const char *name,size_t n) {
    const struct ailig_word_region_v1 grants[]={
        {s->slots,s->used*sizeof(struct slot),1,0},{s->buckets,2*s->capacity,4,0},
        {name,n,1,0},{NULL,0,4,1}};
    struct ailig_region_v1 unused={0};
    const struct ailig_word_plan_v1 plan={.initial={s->used,n},
        .regions=grants,.region_count=4,.fuel=1024+(uint64_t)s->capacity*512,
        .program_action=33,.step=ailig_graph_main};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    if (r.status || !(uint32_t)r.value || (uint32_t)r.value>2*s->capacity || r.value>>32>s->used)
        __builtin_trap();
    return r.value;
}

static int scope_insert(struct scope *s,const char *name,size_t n,uint64_t value,size_t index) {
    if (index>=2*s->capacity || s->used>=s->capacity) return -1;
    const struct ailig_word_region_v1 grants[]={
        {s->slots+s->used,14,8,1},{s->buckets+index,1,4,1},{name,n,1,0},{NULL,0,4,1}};
    struct ailig_region_v1 unused={0};
    const struct ailig_word_plan_v1 plan={.initial={value,s->used+1,n},
        .regions=grants,.region_count=4,.fuel=128,.program_action=35,.step=ailig_graph_main};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,8,ailig_temp_resize,&unused,3);
    if (r.status || r.value!=1) return -1;
    ailig_cell_add(&s->used,1);
    return 1;
}
#else
static uint32_t *bucket(struct scope *s, const char *name, size_t n) {
    uint64_t hash = UINT64_C(14695981039346656037);
    for (size_t i=0;i<n;i++)
        hash=(hash^(unsigned char)name[i])*UINT64_C(1099511628211);
    size_t mask=2*s->capacity-1;
    size_t index=hash&mask;
    while (s->buckets[index]) {
        struct slot *p=s->slots+s->buckets[index]-1;
        if (p->length==n && !memcmp(p->name,name,n)) break;
        index=(index+1)&mask;
    }
    return &s->buckets[index];
}

#endif

static struct slot *find(struct scope *s, const char *name, size_t n) {
    if (!s->used) return NULL;
#ifdef AILIG_NATIVE_TEMP
    uint32_t id=(uint32_t)(scope_lookup(s,name,n)>>32);
#else
    uint32_t id=ailig_cell32_read(bucket(s,name,n),0);
#endif
    return id ? &s->slots[id-1] : NULL;
}

extern uint64_t ailig_graph_main(uint64_t, uint64_t, uint64_t, uint64_t);
#ifdef AILIG_NATIVE_TEMP
static int scope_rehash(struct scope *s,uint32_t *index,size_t cap) {
    const struct ailig_word_region_v1 grants[]={
        {s->slots,s->used*sizeof(struct slot),1,0},{index,2*cap,4,1},{NULL,0,4,1}};
    struct ailig_region_v1 unused={0};
    const struct ailig_word_plan_v1 plan={.initial={s->used},
        .regions=grants,.region_count=3,.fuel=64+(uint64_t)s->used*(1024+16*(uint64_t)cap),
        .program_action=29,.step=ailig_graph_main};
    struct ailig_native_result_v1 result=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    return !result.status && result.value==1;
}
#endif

#ifdef AILIG_NATIVE_TEMP
static uint64_t scope_growth_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==271) return ailig_module_main(action,a,b);
    return ailig_graph_main(action,a,b,c);
}

static int scope_grow_insert(struct scope *s,const char *name,size_t n,uint64_t value) {
    const struct ailig_word_region_v1 grants[]={{s->slots,s->used*sizeof(*s->slots),1,0},
        {name,n,1,0},{NULL,0,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={s->used,s->capacity,value,n},
        .regions=grants,.region_count=4,.fuel=4096+(s->used+1)*(2048+64*(uint64_t)s->capacity),
        .program_action=187,.step=scope_growth_step};
    struct ailig_region_v1 owners[4]={{0}};
    struct ailig_native_result_v1 got=ailig_word_machine_v6(&plan,12,ailig_temp_resize,owners);
    if (got.status || !got.value) {
        if (ailig_region_resize_v1(&owners[2],0,0,ailig_temp_resize) ||
            ailig_region_resize_v1(&owners[3],0,0,ailig_temp_resize)) __builtin_trap();
        return -1;
    }
    temp_release(s->slots,s->capacity*sizeof(*s->slots));
    temp_release(s->buckets,2*s->capacity*sizeof(*s->buckets));
    s->slots=owners[2].base;s->buckets=owners[3].base;
    s->capacity=got.value;
    ailig_cell_add(&s->used,1);
    return 1;
}
#endif

int scope_put(struct scope *s, const char *name, size_t n, uint64_t value) {
    if (!s || !name || !n || n>NAME_LIMIT || value==UINT64_MAX) return -1;
#ifdef AILIG_NATIVE_TEMP
    uint64_t location=s->capacity ? scope_lookup(s,name,n) : 0;
    if (location>>32) return 0;
#else
    if (find(s,name,n)) return 0;
#endif
    if (s->used==MAX_ITEMS) return -1;
#ifdef AILIG_NATIVE_TEMP
    if (s->used==s->capacity) return scope_grow_insert(s,name,n,value);
#else
    if (s->used==s->capacity) {
        size_t cap=grown(s->capacity,s->used+1);
        uint32_t *index=table_new(2*cap,sizeof(*index));
        if (!index) return -1;
        struct slot *slots=table_grow(s->slots,s->capacity,cap,sizeof(*slots));
        if (!slots) { temp_release(index,2*cap*sizeof(*index)); return -1; }
        temp_release(s->buckets,2*s->capacity*sizeof(*index));
        s->capacity=cap;
        s->slots=slots;
        s->buckets=index;
        for (size_t i=0;i<s->used;i++)
            ailig_cell32_write(bucket(s,slots[i].name,ailig_cell8_read(&slots[i].length,0)),(uint32_t)i+1);
    }
#endif
#ifdef AILIG_NATIVE_TEMP
    if (location>>32 || !(uint32_t)location) __builtin_trap();
    return scope_insert(s,name,n,value,(uint32_t)location-1);
#else
    uint32_t *entry=bucket(s,name,n);
    struct slot *p=&s->slots[s->used];
    memcpy(p->name,name,n);
    ailig_cell8_write(&p->length,(uint8_t)n);
    ailig_cell_write(&p->value,value);
    ailig_cell32_write(entry,(uint32_t)ailig_cell_add(&s->used,1));
    return 1;
#endif
}

uint64_t scope_get(struct scope *s, const char *name, size_t n) {
    if (!s || !name || !n || n>NAME_LIMIT) return UINT64_MAX;
    struct slot *p=find(s,name,n);
    return p ? ailig_cell_read(&p->value,0) : UINT64_MAX;
}

extern uint64_t ailig_graph_main(uint64_t, uint64_t, uint64_t, uint64_t);
#ifdef AILIG_NATIVE_TEMP
/* The pure AILIG graph plan owns CSR materialization, validation, root
   scheduling and DFS. C provides grants; v2 owns dynamic scratch. The
   machine cannot index outside grants. */
static int graph_walk_mode(size_t n, const uint32_t *offsets, size_t m, const uint32_t *edges,
                           size_t count, const uint32_t *roots,int all_roots) {
    if (!n || n>MAX_ITEMS || m>MAX_ITEMS || count>MAX_ITEMS) return -1;
    const struct ailig_word_region_v1 regions[5]={
        {offsets,n+1,4,0},{edges,m,4,0},{roots,all_roots ? 0 : count,4,0},
        {NULL,0,8,1},{NULL,0,8,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={n,m,count},.regions=regions,.region_count=5,
        .fuel=80*(n+m+count+1)+64,.entry=0,.program_action=all_roots ? 22 : 17,.step=ailig_graph_main
    };
    /* Plan validates CSR first, allocates colors, grows DFS frames
       on demand and releases its two owned grants on every exit. */
    struct ailig_native_result_v1 walked=ailig_word_machine_v2(&plan,24,ailig_temp_resize);
    if (walked.status==3) return -2;
    return walked.status || (walked.value!=0 && walked.value!=3 && walked.value!=4)
        ? -1 : (int)walked.value;
}

int graph_walk(size_t n, const uint32_t *offsets, size_t m, const uint32_t *edges,
               size_t count, const uint32_t *roots) {
    return graph_walk_mode(n,offsets,m,edges,count,roots,0);
}

#else
/* Packed two-bit colors and u64 frames use only genuine u64 cells. The
   external CSR interface remains uint32_t and retains its original checks. */
static uint64_t graph_color(uint64_t *colors,size_t n,uint32_t node) {
    uint64_t location=ailig_graph_main(11,node,n,0);
    if (location==UINT64_MAX) return UINT64_MAX;
    return ailig_graph_main(12,ailig_cell_read(colors+(uint32_t)location,0),location>>32,0);
}
static int graph_set_color(uint64_t *colors,size_t n,uint32_t node,uint64_t value) {
    uint64_t location=ailig_graph_main(11,node,n,0);
    if (location==UINT64_MAX) return 0;
    uint64_t *cell=colors+(uint32_t)location;
    uint64_t next=ailig_graph_main(13,ailig_cell_read(cell,0),location>>32,value);
    if (next==UINT64_MAX) return 0;
    ailig_cell_write(cell,next);
    return 1;
}

/* Adjacency offsets contain n+1 entries. Only active nodes need frames. */
int graph_walk(size_t n, const uint32_t *offsets, size_t m, const uint32_t *edges,
               size_t count, const uint32_t *roots) {
    if (!n || n > MAX_ITEMS || m > MAX_ITEMS || count > MAX_ITEMS ||
        !offsets || (m && !edges) || (count && !roots) ||
        ailig_cell32_read(offsets+(0),0) || ailig_cell32_read(offsets+(n),0) != m) return -1;
    for (size_t i = 0; i < n; ++i)
        if (ailig_cell32_read(offsets+(i),0) > ailig_cell32_read(offsets+(i+1),0)) return -1;
    for (size_t i = 0; i < m; ++i) if (ailig_cell32_read(edges+(i),0) >= n) return -1;
    for (size_t i = 0; i < count; ++i) if (ailig_cell32_read(roots+(i),0) >= n) return -1;

    size_t color_words=(n+31)/32;
    uint64_t *colors=table_new(color_words,sizeof(*colors));
    uint64_t *stack=table_new(n,sizeof(*stack));
    int result = -2;
    if (!colors || !stack) goto done;
    size_t seen = 0, depth = 0, root = 0;
    result = -1;
    enum { NEXT_ROOT = 5, NEXT_EDGE, POP_FRAME, FINISH_WALK };
    /* At most one request per root, edge and completed node, plus finish. */
    size_t budget = count + m + n + 1;
    for (;;) {
        if (!budget--) goto done;
        uint64_t *top=depth ? &stack[depth-1] : NULL;
        uint64_t frame=top ? ailig_cell_read(top,0) : 0;
        uint32_t parent=(uint32_t)frame;
        if (top && parent>=n) goto done;
        size_t index=top ? frame>>32 : root;
        size_t limit=top ? ailig_cell32_read(offsets+(parent+1),0) : count;
        uint64_t request = ailig_graph_main(3, depth, index, limit);
        uint32_t node;
        switch (request) {
        case NEXT_ROOT:
            if (top || root >= count) goto done;
            node = ailig_cell32_read(roots+(root++),0);
            break;
        case NEXT_EDGE:
            if (!top || index >= limit) goto done;
            node=ailig_cell32_read(edges+(index),0);
            uint64_t next=ailig_graph_main(15,frame,limit,n);
            if (next==UINT64_MAX) goto done;
            ailig_cell_write(top,next);
            break;
        case POP_FRAME:
            if (!top || index != limit) goto done;
            if (ailig_graph_main(1,graph_color(colors,n,parent),n,seen)!=2 ||
                !graph_set_color(colors,n,parent,2)) goto done;
            --depth;
            continue;
        case FINISH_WALK:
            if (top || root != count) goto done;
            result = (int)ailig_graph_main(2, 0, n, seen);
            goto done;
        default:
            goto done;
        }
        uint64_t state = ailig_graph_main(0,graph_color(colors,n,node),n,seen);
        if (state == 3) { result = 3; goto done; }
        if (state == 2) continue;
        if (state != 1 || depth >= n) goto done;
        if (!graph_set_color(colors,n,node,1)) goto done;
        uint64_t packed=ailig_graph_main(14,node,ailig_cell32_read(offsets+(node),0),n);
        if (packed==UINT64_MAX) goto done;
        ++seen;
        ailig_cell_write(stack+depth++,packed);
    }
done:
    temp_release(stack,n*sizeof(*stack));
    temp_release(colors,color_words*sizeof(*colors));
    return result;
}

#endif

/* All graph identities are indices, not bits in a machine word. The
   output is a forward topological order; reversing it gives callee-first
   order. In CFG mode, a unique zero-degree root at index 0 plus complete
   acyclic order proves entry reachability. Duplicate edges are counted
   and consumed individually. */
static int graph_schedule(size_t n,const uint32_t *offsets,size_t m,
                          const uint32_t *edges,int all_roots,uint32_t *order) {
    if (!n || n>MAX_ITEMS || m>MAX_ITEMS || !offsets || (m && !edges) || !order)
        return -1;
    uint32_t *degrees=table_new(n,sizeof(*degrees));
    if (!degrees) return -2;
    int rc=-1;
#ifdef AILIG_NATIVE_TEMP
    const struct ailig_word_region_v1 regions[4]={
        {offsets,n+1,4,0},{edges,m,4,0},{degrees,n,4,1},{order,n,4,1}
    };
    const struct ailig_word_plan_v1 plan={
        .initial={n,m,(unsigned)!!all_roots},.regions=regions,.region_count=4,
        .fuel=64*(n+m+1),.program_action=72,.step=ailig_graph_main
    };
    struct ailig_native_result_v1 r=ailig_word_machine_v1(&plan);
    if (!r.status && r.value==1) rc=0;
#else
    if (offsets[0] || offsets[n]!=m) goto done;
    for (size_t i=0;i<n;i++) {
        if (offsets[i]>offsets[i+1] || offsets[i+1]>m) goto done;
        for (size_t j=offsets[i];j<offsets[i+1];j++) {
            if (edges[j]>=n) goto done;
            degrees[edges[j]]++;
        }
    }
    size_t head=0,tail=0;
    for (size_t i=0;i<n;i++) if (!degrees[i]) {
        if (!all_roots && i) goto done;
        order[tail++]=(uint32_t)i;
    }
    while (head<tail) {
        uint32_t i=order[head++];
        for (size_t j=offsets[i];j<offsets[i+1];j++) {
            uint32_t target=edges[j];
            if (!degrees[target]) goto done;
            if (!--degrees[target]) {
                if (tail==n) goto done;
                order[tail++]=target;
            }
        }
    }
    if (tail==n) rc=0;
done:
#endif
    temp_release(degrees,n*sizeof(*degrees));
    return rc;
}

/* Declarations and edges arrive in source order. Store parameter and edge
   slices by offset so realloc never invalidates a stored reference. */
struct parameter {
    uint64_t type;
    uint32_t length;
    char name[NAME_LIMIT];
};
struct signature { uint64_t result, range; };
/* Decoded value, never an alias of the table's storage. */
struct signature_view { uint64_t result; uint32_t first, count; };
static struct signature_view signature_at(const struct signature *item) {
    uint64_t range=ailig_cell_read(&item->range,0);
    return (struct signature_view){ailig_cell_read(&item->result,0),(uint32_t)range,range>>32};
}
static uint64_t parameter_type(const struct parameter *item) {
    return ailig_cell_read(&item->type,0);
}
struct records {
    struct scope *ids;
    struct signature *items;
    struct parameter *params;
    uint32_t *offsets, *edges;
    size_t capacity, params_capacity, edge_capacity;
    size_t params_used, edge_count, row;
    int sealed;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 edge_owner, parameter_owner, signature_owner;
#endif
};

void *records_new(void) {
    struct records *r = table_new(1, sizeof(*r));
    if (!r) return NULL;
    r->ids = scope_new();
    if (!r->ids) { temp_release(r,sizeof(*r)); return NULL; }
    return r;
}

void records_free(struct records *r) {
    if (!r) return;
#ifdef AILIG_NATIVE_TEMP
    r->items=NULL;r->params=NULL;
    if (ailig_region_resize_v1(&r->signature_owner,0,0,ailig_temp_resize) ||
        ailig_region_resize_v1(&r->parameter_owner,0,0,ailig_temp_resize)) __builtin_trap();
#else
    temp_release(r->items,r->capacity*sizeof(*r->items));
    temp_release(r->params,r->params_capacity*sizeof(*r->params));
#endif
    temp_release(r->offsets,(r->ids->used+1)*sizeof(*r->offsets));
    scope_free(r->ids);
#ifdef AILIG_NATIVE_TEMP
    r->edges=NULL;
    if (ailig_region_resize_v1(&r->edge_owner,0,0,ailig_temp_resize)) __builtin_trap();
#else
    temp_release(r->edges,r->edge_capacity*sizeof(*r->edges));
#endif
    temp_release(r,sizeof(*r));
}

#ifdef AILIG_NATIVE_TEMP
_Static_assert(sizeof(struct signature)==16 && sizeof(struct parameter)==112 &&
               offsetof(struct parameter,length)==8,"declaration arena ABI");
static uint64_t records_arena_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==271 || action==535) return ailig_module_main(action,a,b);
    return ailig_graph_main(action,a,b,c);
}

/* Each arena is staged beyond its logical prefix. Only a successful
   name insertion publishes the row; a provider failure leaves existing
   signatures visible and permits retry with either owner already grown. */
static int records_native_put(struct records *r,const char *name,size_t len,uint64_t result,
                              const struct parameter *params,size_t count) {
    size_t n=r->ids->used;
    if (n==MAX_ITEMS) return -1;
    /* Support a borrowed existing parameter slice without granting an
       overlapping raw alias or dereferencing it after the owner moves. */
    size_t inside=0,source=0;
    if (count && r->params && (uintptr_t)params>=(uintptr_t)r->params &&
        (uintptr_t)params-(uintptr_t)r->params<r->parameter_owner.bytes) {
        size_t offset=(uintptr_t)params-(uintptr_t)r->params;
        if (offset%sizeof(*params)) return -1;
        inside=1;source=offset/sizeof(*params);
    }
    struct scope *ids=r->ids;
    struct { uint64_t words[6]; char key[NAME_LIMIT]; } meta={
        .words={n,r->capacity,result,ids->capacity,len,0}};
    memcpy(meta.key,name,len);
    const struct ailig_word_region_v1 grants[]={{count&&!inside?params:NULL,inside?0:count*sizeof(*params),1,0},
        {NULL,0,1,1},{NULL,0,1,1},{&meta,48+len,1,1},
        {ids->slots,ids->capacity*sizeof(*ids->slots),1,1},
        {ids->buckets,2*ids->capacity*sizeof(*ids->buckets),1,0},
        {NULL,0,1,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 append={.initial={r->params_used,count,r->params_capacity,inside,source},
        .regions=grants,.region_count=8,
        .fuel=8192+160*(uint64_t)count+(n==ids->capacity?(n+1)*(2048+64*(uint64_t)n):128*(uint64_t)ids->capacity),
        .program_action=188,.step=records_arena_step};
    struct ailig_region_v1 owners[8]={{0},r->parameter_owner,r->signature_owner};
    r->params=NULL;r->items=NULL;
    r->parameter_owner=(struct ailig_region_v1){0};
    r->signature_owner=(struct ailig_region_v1){0};
    struct ailig_native_result_v1 end=ailig_word_machine_v6(&append,198,ailig_temp_resize,owners);
    r->parameter_owner=owners[1];r->signature_owner=owners[2];
    r->params=r->parameter_owner.base;r->items=r->signature_owner.base;
    r->params_capacity=r->parameter_owner.bytes/sizeof(*r->params);
    r->capacity=r->signature_owner.bytes/sizeof(*r->items);
    if (end.status || !end.value) {
        if (ailig_region_resize_v1(&owners[6],0,0,ailig_temp_resize) ||
            ailig_region_resize_v1(&owners[7],0,0,ailig_temp_resize)) __builtin_trap();
        return -1;
    }
    /* The plan has staged all writes and selected the publication effect:
       either swap both fresh symbol owners or publish exactly one bucket.
       No further allocation, lookup or fallible semantic operation. */
    size_t newcap=(uint32_t)end.value,bucket=end.value>>32;
    if (newcap) {
        if (bucket || owners[6].bytes!=newcap*sizeof(*ids->slots) ||
            owners[7].bytes!=2*newcap*sizeof(*ids->buckets)) __builtin_trap();
        temp_release(ids->slots,ids->capacity*sizeof(*ids->slots));
        temp_release(ids->buckets,2*ids->capacity*sizeof(*ids->buckets));
        ids->slots=owners[6].base;ids->buckets=owners[7].base;ids->capacity=newcap;
    } else {
        if (!bucket || bucket>2*ids->capacity || owners[6].base || owners[7].base) __builtin_trap();
        ailig_cell32_write(ids->buckets+bucket-1,(uint32_t)n+1);
    }
    ids->used=n+1;
    r->params_used=meta.words[5];
    return 1;
}
#endif

int records_put(struct records *r, const char *name, size_t len, uint64_t result,
                const struct parameter *params, size_t count) {
    if (!r || r->sealed || !name || !len || len > NAME_LIMIT ||
        (count && !params) || count > MAX_ITEMS - r->params_used) return -1;
    uint64_t range=ailig_module_main(535,r->params_used,count);
    if (range==UINT64_MAX) return -1;
    if (scope_get(r->ids, name, len) != UINT64_MAX) return 0;
#ifdef AILIG_NATIVE_TEMP
    return records_native_put(r,name,len,result,params,count);
#else
    for (size_t i = 0; i < count; ++i)
        if (params[i].length > NAME_LIMIT) return -1;
    size_t n = r->ids->used;
    if (n == MAX_ITEMS) return -1;
    if (n == r->capacity) {
        size_t cap = grown(n, n + 1);
        struct signature *p = table_grow(r->items,r->capacity,cap,sizeof(*p));
        if (!p) return -1;
        r->items = p;
        r->capacity = cap;
    }
    if (r->params_used + count > r->params_capacity) {
        size_t cap = grown(r->params_capacity, r->params_used + count);
        struct parameter *p = table_grow(r->params,r->params_capacity,cap,sizeof(*p));
        if (!p) return -1;
        r->params = p;
        r->params_capacity = cap;
    }
    if (scope_put(r->ids, name, len, n) != 1) return -1;
    if (count) memcpy(r->params + r->params_used, params, count * sizeof(*params));
    struct signature *item=&r->items[n];
    ailig_cell_write(&item->result,result);
    ailig_cell_write(&item->range,range);
    ailig_cell_add(&r->params_used,count);
    return 1;
#endif
}

size_t records_count(struct records *r) { return r->ids->used; }

int records_get(struct records *r, const char *name, size_t len, uint64_t *result,
                const struct parameter **params) {
    uint64_t id = scope_get(r->ids, name, len);
    if (id == UINT64_MAX) return -1;
    struct signature_view s=signature_at(&r->items[id]);
    *result=s.result;
    *params=s.count ? r->params+s.first : NULL;
    return (int)s.count;
}

/* Once all declarations are known, stream each row directly into CSR.
   Native AILIG owns the offset allocation, validated append, growth and
   cursor transition. C supplies disjoint region grants and owns lifetime. */
#ifdef AILIG_NATIVE_TEMP
static uint64_t records_csr_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==271) return ailig_module_main(action,a,b);
    return ailig_graph_main(action,a,b,c);
}

static int records_native_offsets(size_t count,struct ailig_region_v1 *owner) {
    const struct ailig_word_region_v1 grant={NULL,0,4,1};
    const struct ailig_word_plan_v1 plan={.initial={count},.regions=&grant,.region_count=1,
        .fuel=64,.program_action=180,.step=records_csr_step};
    struct ailig_native_result_v1 got=ailig_word_machine_v3(&plan,1,ailig_temp_resize,owner,0);
    if (got.status==3) return -2;
    return !got.status && got.value==1 ? 0 : -1;
}

static int records_native_update(struct records *r,size_t from,
                                  const uint32_t *ids,size_t n,unsigned mode) {
    if (!r || (n && !ids)) return -1;
    size_t vertices=r->ids->used;
    struct ailig_region_v1 new_offsets={0};
    uint32_t *offsets=r->offsets;
    if (!r->sealed) {
        int rc=records_native_offsets(vertices,&new_offsets);
        if (rc) return rc;
        offsets=new_offsets.base;
    }
    uint64_t state[]={r->edge_count,r->row};
    const struct ailig_word_region_v1 grants[]={{ids,n,4,0},{offsets,vertices+1,4,1},
        {state,2,8,1},{NULL,0,1,1}};
    const struct ailig_word_plan_v1 plan={.initial={vertices,from,mode},.regions=grants,.region_count=4,
        .fuel=512+16*(uint64_t)vertices+32*(uint64_t)n,.program_action=179,.step=records_csr_step};
    /* V5 adopts the live edge owner. Do not retain a raw alias over growth. */
    r->edges=NULL;
    struct ailig_native_result_v1 got=ailig_word_machine_v5(&plan,8,ailig_temp_resize,&r->edge_owner,3);
    r->edges=r->edge_owner.base;
    r->edge_capacity=r->edge_owner.bytes/sizeof(*r->edges);
    if (got.status || got.value!=1) {
        if (new_offsets.base && ailig_region_resize_v1(&new_offsets,0,0,ailig_temp_resize)) __builtin_trap();
        return got.status==3 ? -2 : -1;
    }
    r->edge_count=state[0];r->row=state[1];
    if (!r->sealed) {
        r->offsets=offsets;r->sealed=1;
        /* Offset allocation transferred once to the records lifetime. */
        new_offsets=(struct ailig_region_v1){0};
    }
    return 0;
}

static int advance_row(struct records *r,size_t row) {
    return records_native_update(r,row,NULL,0,1);
}

static int append_edges(struct records *r,size_t from,const uint32_t *ids,size_t n) {
    return records_native_update(r,from,ids,n,0);
}
#else
static int advance_row(struct records *r, size_t row) {
    if (row < r->row || row > r->ids->used) return -1;
    if (!r->sealed) {
        r->offsets = table_new(r->ids->used + 1, sizeof(*r->offsets));
        if (!r->offsets) return -2;
        r->sealed = 1;
    }
    while (r->row < row) ailig_cell32_write(r->offsets+(++r->row),(uint32_t)r->edge_count);
    return 0;
}

static int append_edges(struct records *r, size_t from, const uint32_t *ids, size_t n) {
    if (from >= r->ids->used || n > MAX_ITEMS - r->edge_count) return -1;
    if (r->edge_count + n > r->edge_capacity) {
        size_t cap = grown(r->edge_capacity, r->edge_count + n);
        uint32_t *p = table_grow(r->edges,r->edge_capacity,cap,sizeof(*p));
        if (!p) return -2;
        r->edges = p;
        r->edge_capacity = cap;
    }
    int status = advance_row(r, from);
    if (status) return status;
    memcpy(r->edges + r->edge_count, ids, n * sizeof(*ids));
    ailig_cell_add(&r->edge_count,n);
    return 0;
}

#endif

int records_edge(struct records *r, const char *src, size_t slen,
                 const char *dst, size_t dlen) {
    uint64_t from = scope_get(r->ids, src, slen), to = scope_get(r->ids, dst, dlen);
    if (to == UINT64_MAX) return -1;
    uint32_t id = to;
    return append_edges(r, from, &id, 1);
}

/* NULL names means all functions. Otherwise resolve the requested roots. */
int records_walk(struct records *r, const char *const *names, const size_t *lengths,
                 size_t count) {
    size_t n = r->ids->used;
    if (!n || count > MAX_ITEMS || (names && !lengths)) return -1;
    int status = advance_row(r, n);
    if (status) return status;
#ifdef AILIG_NATIVE_TEMP
    /* The AILIG plan derives all roots by index; no temporary array. */
    if (!names) return graph_walk_mode(n,r->offsets,r->edge_count,r->edges,n,NULL,1);
#endif
    if (!names) count = n;
    uint32_t *roots = count ? table_new(count,sizeof(*roots)) : NULL;
    if (count && !roots) return -2;
    for (size_t i = 0; i < count; ++i)
        ailig_cell32_write(roots+i,names ? scope_get(r->ids, names[i], lengths[i]) : i);
    status = graph_walk(n, r->offsets, r->edge_count, r->edges, count, roots);
    temp_release(roots,count*sizeof(*roots));
    return status;
}

/* Token rows are owned by the layout. Function headers link to their end
   row, block headers to the following block or end. No interior pointers
   survive growth of the row array. */
struct input_token { uint32_t event, length; const char *text; };
struct token_row {
    struct input_token *tokens;
    uint32_t count, next;
};
_Static_assert(sizeof(struct input_token)==16 && _Alignof(struct input_token)==8,
               "AILIG token row extent ABI");
_Static_assert(sizeof(struct token_row)==16, "AILIG row layout ABI");
static uint32_t token_event(const struct input_token *t) { return ailig_cell32_read(&t->event,0); }
static uint32_t token_length(const struct input_token *t) { return ailig_cell32_read(&t->length,0); }
static uint32_t row_count(const struct token_row *r) { return ailig_cell32_read(&r->count,0); }
static uint32_t row_next(const struct token_row *r) { return ailig_cell32_read(&r->next,0); }
static void row_link(struct token_row *r,uint32_t next) { ailig_cell32_write(&r->next,next); }
static void token_set(struct input_token *t,uint32_t event,uint32_t length,const char *text) {
    ailig_cell32_write(&t->event,event);
    ailig_cell32_write(&t->length,length);
    t->text=text;
}
static void row_set(struct token_row *r,struct input_token *tokens,uint32_t count,uint32_t next) {
    r->tokens=tokens;
    ailig_cell32_write(&r->count,count);
    row_link(r,next);
}
/* Rows keep stable addresses while the row index grows. Share pages
   between small rows instead of mapping each token line separately. */
struct token_chunk {
    struct token_chunk *previous;
    size_t used, capacity;
    struct input_token data[];
};
_Static_assert(sizeof(struct token_chunk)==24, "AILIG token chunk header ABI");
struct layout {
    struct token_chunk *chunks;
#ifdef AILIG_NATIVE_TEMP
    /* Borrowed-source pointer views backed by a transferred plan owner.
       Only the synchronous static validation route uses this member. */
    struct ailig_region_v1 token_owner;
    uint64_t *row_meta; /* 3-word immutable offset metadata per body row */
    const unsigned char *native_source, *native_records;
    size_t native_size, native_count;
#endif
    struct token_row *rows;
    struct input_token *events;
    size_t event_capacity;
    size_t used, capacity, bytes, tokens, function, block;
    int open, validated;
};

void *layout_new(void) { return table_new(1, sizeof(struct layout)); }

void layout_free(struct layout *l) {
    if (!l) return;
    while (l->chunks) {
        struct token_chunk *chunk=l->chunks;
        l->chunks=chunk->previous;
        temp_release(chunk,sizeof(*chunk)+chunk->capacity);
    }
#ifdef AILIG_NATIVE_TEMP
    temp_release(l->row_meta,l->capacity*3*sizeof(uint64_t));
    if (l->token_owner.base &&
        ailig_region_resize_v1(&l->token_owner,0,0,ailig_temp_resize))
        __builtin_trap();
#endif
    temp_release(l->events,l->event_capacity*sizeof(*l->events));
    temp_release(l->rows,l->capacity*sizeof(*l->rows));
    temp_release(l,sizeof(*l));
}

static int keyword(const struct input_token *t, const char *word) {
    return token_event(t) == 1 && token_length(t) == strlen(word) && !memcmp(t->text, word, token_length(t));
}

/* The caller has reserved the row table and supplied stable token views. */
static void append_row(struct layout *l,struct input_token *copy,size_t count,size_t bytes) {
    l->validated = 0;
    size_t row = ailig_cell_add(&l->used,1)-1;
    row_set(l->rows+row,copy,(uint32_t)count,0);
    ailig_cell_add(&l->bytes,bytes);
    ailig_cell_add(&l->tokens,count);
    unsigned flags=(count==1 && keyword(copy,"end")) | (keyword(copy,"block") ? 2u : 0u);
    uint64_t link=ailig_module_main(615,flags,l->open);
    if (link==1) {
        ailig_cell_start(&l->block,&l->function,row);
        l->open = 1;
    } else if (link==2) {
        row_link(l->rows+l->function,row);
        row_link(l->rows+l->block,row);
        l->open = 0;
    } else if (link==3) {
        if (l->block != l->function) row_link(l->rows+l->block,row);
        l->block = row;
    }
}


int layout_add(struct layout *l, const struct input_token *tokens, size_t count) {
    if (!l || !count || !tokens || count > MAX_ITEMS - l->tokens) return -1;
    size_t bytes = 0;
    for (size_t i = 0; i < count; ++i) {
        if (!tokens[i].text || !token_length(tokens+(i)) ||
            token_length(tokens+(i)) > MAX_ITEMS - l->bytes - bytes) return -1;
        bytes += token_length(tokens+(i));
    }
    if (l->used == l->capacity) {
        size_t cap = grown(l->capacity, l->used + 1);
        struct token_row *p = table_grow(l->rows,l->capacity,cap,sizeof(*p));
        if (!p) return -2;
        l->rows = p;
        l->capacity = cap;
    }
    size_t extent=ailig_module_main(583,count,bytes);
    if (!extent) return -1;
    struct token_chunk *chunk=l->chunks;
    uint64_t state=chunk ? (ailig_cell_read(&chunk->capacity,0)<<32) |
                           ailig_cell_read(&chunk->used,0) : 0;
    uint64_t plan=ailig_module_main(575,extent,state);
    if (plan==UINT64_MAX) return -1;
    size_t offset=(uint32_t)plan, capacity=plan>>32;
    if (capacity) {
        chunk=table_new(1,sizeof(*chunk)+capacity);
        if (!chunk) return -2;
        ailig_cell_write(&chunk->capacity,capacity);
        chunk->previous=l->chunks;
        l->chunks=chunk;
    }
    if (!chunk) return -1;
    struct input_token *copy=(struct input_token *)((char *)chunk->data+offset);
    ailig_cell_add(&chunk->used,extent);
    char *cursor = (char *)(copy + count);
    for (size_t i = 0; i < count; ++i) {
        token_set(copy+i,token_event(tokens+i),token_length(tokens+i),cursor);
        memcpy(cursor, tokens[i].text, token_length(tokens+(i)));
        cursor += token_length(tokens+(i));
    }
    append_row(l,copy,count,bytes);
    return 0;
}

int layout_size(const struct layout *l) { return l->open ? -1 : (int)l->used; }

const struct token_row *layout_row(const struct layout *l, size_t i) {
    return i < l->used ? l->rows + i : NULL;
}

/* AILTOK01 records follow a variable-length byte string, so their fields
   may be unaligned. Decode little-endian words without casting pointers. */
static uint32_t read_word(const unsigned char *p) {
    return (uint32_t)ailig_word_read(p,0);
}


static int decode_rows(struct layout *l, const unsigned char *source, uint32_t size,
                       const unsigned char *record, uint32_t count, struct input_token *name) {
    struct input_token *row = NULL;
    size_t capacity = 0, used = 0, lines = 0;
    uint32_t previous = 0, end = 0;
    int status = 1;
    for (uint32_t i = 0; i < count; ++i, record += 16) {
        uint32_t line = read_word(record), event = read_word(record + 4);
        uint32_t offset = read_word(record + 8), n = read_word(record + 12);
        uint64_t stop=ailig_module_main(599,((uint64_t)n<<32)|offset,((uint64_t)event<<32)|size);
        if (stop==UINT64_MAX ||
            !ailig_module_main(607,((uint64_t)offset<<32)|line,((uint64_t)end<<32)|previous)) {
            status = -1;
            break;
        }
        if (used == capacity) {
            size_t cap = grown(capacity, used + 1);
            struct input_token *p = table_grow(row,capacity,cap,sizeof(*p));
            if (!p) { status = -2; break; }
            row = p;
            capacity = cap;
        }
        token_set(row+used++,event,n,(const char *)source+offset);
        previous = line;
        end = (uint32_t)stop;
        if (i + 1 < count && read_word(record + 16) == line) continue;

        if (lines == 0) {
            if (used != 1 || token_event(row+(0)) != 7 || token_length(row+(0)) != 9 ||
                memcmp(row[0].text, "ailig 0.3", 9)) status = 0;
        } else if (lines == 1) {
            if (used != 2 || !keyword(row, "module") || token_event(row+(1)) != 1) status = 0;
            else *name = row[1];
        } else if (lines == 2) {
            if (used != 2 || !keyword(row, "profile") || !keyword(row + 1, "pure"))
                status = 0;
        } else if (status == 1) {
            int rc = layout_add(l, row, used);
            if (rc) { status = rc; break; }
        }
        ++lines;
        used = 0;
    }
    temp_release(row,capacity*sizeof(*row));
    return status == 1 && lines < 3 ? 0 : status;
}


#ifdef AILIG_NATIVE_TEMP
/* Dispatch shares exactly the scalar validation rules used by the portable
   decoder. All iteration, line grouping and offset writes are in AILIG. */
extern uint64_t ailig_declaration_body(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);
extern uint64_t ailig_declaration_signature(uint64_t, uint64_t, uint64_t);
extern uint64_t ailig_value_main(uint64_t, uint64_t, uint64_t, uint64_t);
extern uint64_t ailig_flow_main(uint64_t, uint64_t, uint64_t, uint64_t);
/* Only scalar packing/dispatch, no table access or semantic iteration. */
static uint64_t body_reference(uint64_t packed) {
    uint32_t ref=(uint32_t)(packed>>4);
    return ref==UINT32_MAX ? UINT64_MAX : ref;
}
static uint64_t token_plan_step(uint64_t action,uint64_t a,uint64_t b,uint64_t c) {
    if (action==55) {
        if (a>15 || (b>UINT32_MAX && b!=UINT64_MAX) || c>0xfffffff) return UINT64_MAX;
        return (c<<36)|((uint64_t)(uint32_t)b<<4)|a;
    }
    if (action==56) return ailig_declaration_body(a&15,body_reference(a),a>>36,b,c);
    if (action==58) return ailig_declaration_body(34,a,b,c,0);
    if (action==59) return ailig_declaration_body(33,a,b,c,0);
    if (action==63) return ailig_flow_main(32,a,b,0);
    if (action==64) return ailig_flow_main(a&15,body_reference(a),b,c);
    if (action==68) return ailig_module_main(0,a,b);
    if (action==69) return ailig_module_main(503,a,b);
    if (action==70) return ailig_module_main(663,a,b);
    if (action==71) return ailig_module_main(719,a,b);
    if (action==50) return ailig_declaration_signature(a,b,c);
    if (action==54) return ailig_value_main(a,b>>4,b&15,c);
    if (action==45) return ailig_module_main(a,b,c);
    if (action==48) return ailig_declaration_body(32,(uint32_t)a,a>>32,b,c);
    if (action==599 || action==607 || action==615) return ailig_module_main(action,a,b);
    return ailig_graph_main(action,a,b,c);
}

/* Native static validation borrows the source for the lifetime of l.
   Transfer the offset index as a single owner. Convert each offset
   to a pointer view in place for legacy consumers, not a text copy.
   The externally callable layout_decode retains the copying contract. */
static int decode_rows_native(struct layout *l,const unsigned char *source,uint32_t size,
                              const unsigned char *record,uint32_t count,struct input_token *name) {
    struct ailig_word_region_v1 grants[2]={{record,(uint64_t)count*16,1,0},{NULL,0,4,1}};
    struct ailig_word_plan_v1 plan={.initial={0,count,size},.regions=grants,.region_count=2,
        .fuel=64+(uint64_t)count*48,.program_action=23,.step=token_plan_step};
    struct ailig_native_result_v1 result=ailig_word_machine_v3(&plan,2,ailig_temp_resize,
                                                                &l->token_owner,1);
    if (result.status) return result.status==3 ? -2 : -1;
    if (!result.value) return -1;
    if (!l->token_owner.base || l->token_owner.bytes!=(uint64_t)count*16 ||
        result.value>count) return -1;
    size_t lines=result.value;
    if (lines<3) return 0;
    size_t body_rows=lines-3;
    if (body_rows) {
        l->rows=table_new(body_rows,sizeof(*l->rows));
        if (!l->rows) return -2;
        l->capacity=body_rows;
    }
    unsigned char *index=l->token_owner.base;
    const struct ailig_word_region_v1 rows_grants[]={
        {index,(uint64_t)count*4,4,0},{source,size,1,0},
        {l->rows,body_rows*4,4,1},{NULL,0,4,1}};
    struct ailig_region_v1 unused={0};
    const struct ailig_word_plan_v1 row_plan={.initial={count,lines},
        .regions=rows_grants,.region_count=4,.fuel=256+(uint64_t)lines*96,
        .program_action=39,.step=token_plan_step};
    result=ailig_word_machine_v3(&row_plan,8,ailig_temp_resize,&unused,3);
    if (result.status || result.value>2) return -1;
    if (!result.value) return 0;
    l->open=(int)result.value-1;
    if (body_rows) {
        l->row_meta=table_new(body_rows,3*sizeof(uint64_t));
        if (!l->row_meta) return -2;
        const struct ailig_word_region_v1 metadata_grants[]={
            {index,(uint64_t)count*4,4,0},{source,size,1,0},
            {l->rows,body_rows*4,4,0},{l->row_meta,body_rows*3,8,1},{NULL,0,4,1}};
        const struct ailig_word_plan_v1 metadata_plan={.initial={body_rows},
            .regions=metadata_grants,.region_count=5,.fuel=64+body_rows*128+(uint64_t)size*8,
            .program_action=40,.step=token_plan_step};
        result=ailig_word_machine_v3(&metadata_plan,16,ailig_temp_resize,&unused,4);
        if (result.status || result.value!=1) return -1;
    }
    l->used=body_rows;
    /* Confirm extent and install borrowed source views only. Prologue,
       row counts and links are already determined by the AILIG plan. */
    for (size_t i=0;i<count;i++) {
        uint32_t fields[4];
        memcpy(fields,index+i*16,sizeof fields);
        if (!fields[1] || fields[2]>size || fields[1]>size-fields[2]) return -1;
        struct input_token view={fields[0],fields[1],(const char *)source+fields[2]};
        memcpy(index+i*16,&view,sizeof view);
        if (i==2) *name=view;
        if (i>=5) l->bytes+=fields[1];
    }
    l->tokens=count-5;
    size_t start=5;
    for (size_t line=0;line<body_rows;line++) {
        uint32_t fields[4];
        struct token_row *r=l->rows+line;
        memcpy(fields,r,sizeof fields);
        if (fields[0]!=start || fields[1] || !fields[2] ||
            fields[2]>count-start || fields[3]>=body_rows) return -1;
        r->tokens=(struct input_token *)(index+start*16);
        start+=fields[2];
    }
    if (start!=count) return -1;
    l->native_source=source; l->native_records=record;
    l->native_size=size; l->native_count=count;
    return 1;
}
#endif


/* On success the module name borrows the input buffer. Body rows are owned
   by the fresh layout. Discard the layout on any failure.
   1 = valid framing, 0 = bad prologue, -1 = bad protocol, -2 = allocation. */
int layout_decode(struct layout *l, const unsigned char *data, size_t length,
                  struct input_token *name) {
    if (!l || l->used || !name || !data || length < 16 ||
        memcmp(data, "AILTOK01", 8)) return -1;
    uint32_t size = read_word(data + 8), count = read_word(data + 12);
    if (ailig_module_main(591,size,count)!=length) return -1;

    return decode_rows(l, data + 16, size, data + 16 + size, count, name);
}

static uint64_t token_word(const struct input_token *t);
extern uint64_t ailig_declaration_body(uint64_t, uint64_t, uint64_t, uint64_t, uint64_t);

#ifdef AILIG_NATIVE_TEMP
static int native_layout_events(struct layout *l,size_t start,struct token_row *body,
                                struct token_row *edge) {
    size_t stop=row_next(l->rows+start);
    const struct ailig_word_region_v1 size_grants[]={
        {l->row_meta,3*l->used,8,0},{NULL,0,4,1}};
    struct ailig_region_v1 unused={0};
    const struct ailig_word_plan_v1 size_plan={.initial={start,stop,l->used},
        .regions=size_grants,.region_count=2,.fuel=64+64*(stop>start ? stop-start : 0),
        .program_action=41,.step=token_plan_step};
    struct ailig_native_result_v1 result=ailig_word_machine_v3(&size_plan,2,ailig_temp_resize,&unused,1);
    if (result.status || !result.value) return 0;
    size_t count=(uint32_t)result.value;
    unsigned returns=(result.value>>32)==2;
    if (!count || result.value>>32<1 || result.value>>32>2 || count>2*MAX_ITEMS+2) return 0;
    if (count>l->event_capacity) {
        struct input_token *out=table_grow(l->events,l->event_capacity,count,sizeof(*out));
        if (!out) return -2;
        l->events=out;l->event_capacity=count;
    }
    const struct ailig_word_region_v1 fill_grants[]={
        {l->row_meta,3*l->used,8,0},{l->events,4*count,4,1},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 fill_plan={.initial={start,returns ? stop : stop-1,count,returns},
        .regions=fill_grants,.region_count=3,.fuel=64+count*24,.program_action=42,.step=token_plan_step};
    result=ailig_word_machine_v3(&fill_plan,4,ailig_temp_resize,&unused,2);
    if (result.status || result.value!=count) return 0;
    const struct input_token *source=l->token_owner.base;
    size_t source_count=l->token_owner.bytes/sizeof(*source);
    for (size_t i=0;i<count;i++) {
        uint32_t selector=token_event(l->events+i);
        if (selector==UINT32_MAX) token_set(l->events+i,10,0,"");
        else if (selector==UINT32_MAX-1) token_set(l->events+i,1,5,"entry");
        else if (selector==UINT32_MAX-2) token_set(l->events+i,1,3,"end");
        else {
            if (selector>=source_count) return 0;
            l->events[i]=source[selector];
        }
    }
    row_set(body,l->events,(uint32_t)count,0);
    *edge=returns ? (struct token_row){0} : l->rows[stop-1];
    return 1;
}
#endif

/* Normalize a block for the AILIG body recognizer. The flow recognizer
   consumes jump/branch separately after local bindings have been checked.
   Both outputs borrow layout storage until the next call or layout_free. */
int layout_events(struct layout *l, size_t start, struct token_row *body,
                  struct token_row *edge) {
    if (!l || !body || !edge || start >= l->used) return 0;
#ifdef AILIG_NATIVE_TEMP
    if (l->row_meta) return native_layout_events(l,start,body,edge);
#endif
    const struct token_row *header = &l->rows[start];
    size_t stop = row_next(header);
    if (stop <= start + 1 || stop >= l->used) return 0;
    size_t index = 0, count = 0, total = stop - start;
    int returns;
    for (;;) {
        const struct token_row *row = &l->rows[start + index];
        if (!row_count(row) || token_event(row->tokens) != 1 ||
            memchr(row->tokens->text, 0, token_length(row->tokens))) return 0;
        uint64_t next = ailig_declaration_body(32, index, total, row_count(row),
                                               token_word(row->tokens));
        if (next == UINT64_MAX) return 0;
        if (!next || next == UINT64_MAX - 1) {
            if (index + 1 != total) return 0;
            returns = !next;
            if (returns) count += row_count(row) + 2; /* separator and end */
            break;
        }
        if (next != index + 1 || next >= total) return 0;
        count += row_count(row) + 1;
        index = next;
    }
    size_t last = returns ? stop : stop - 1;
    const struct token_row *term = &l->rows[stop - 1];
    if (count > l->event_capacity) {
        struct input_token *p = table_grow(l->events,l->event_capacity,count,sizeof(*p));
        if (!p) return -2;
        l->events = p;
        l->event_capacity = count;
    }
    struct input_token *out = l->events;
    for (size_t i = start; i < last; ++i) {
        const struct token_row *row = &l->rows[i];
        memcpy(out, row->tokens, row_count(row) * sizeof(*out));
        out += row_count(row);
        token_set(out++,10,0,"");
    }
    token_set(l->events+1,1,5,"entry");
    if (returns) token_set(out,1,3,"end");
    row_set(body,l->events,(uint32_t)count,0);
    *edge = returns ? (struct token_row){0} : *term;
    return 1;
}


/* Only borrow extents known to be present: short tokens never read beyond
   their actual extent, and unaligned input is an array of bytes. */
static uint64_t packed_word(const char *text,size_t length) {
    const uint8_t *p=(const uint8_t *)text;
    if (length>8) return 0;
    if (length==8) return ailig_word_read8(p,0);
    uint64_t word=0;
    size_t i=0;
    if (length>=4) {word=ailig_word_read(p,0);i=4;}
    for (;i<length;i++) word|=ailig_span_read(p,length,i)<<(8*i);
    return word;
}

static uint64_t token_word(const struct input_token *t) {
    return packed_word(t->text,token_length(t));
}

extern uint64_t ailig_flow_main(uint64_t, uint64_t, uint64_t, uint64_t);

#ifdef AILIG_NATIVE_TEMP
/* Continuation fields, matching flow_plan. The host services only
   name lookups; AILIG interprets signatures, type ranges, edges and EOF. */
enum { SEM_LOOKUP=1, SEM_TARGET, SEM_BIND, SEM_PAYLOAD, SEM_OPERATION,
       SEM_ACCEPT, SEM_ADVANCE };
static int native_flow(const struct token_row *term,struct scope *symbols,
                       struct records *targets,uint64_t from) {
    uint64_t ctx[11]={[2]=UINT64_MAX};
    size_t count=row_count(term);
    for (size_t budget=3*count+2;budget;--budget) {
        if (ctx[0]>count) return 0;
        const struct input_token *t=ctx[0]<count ? term->tokens+ctx[0] : NULL;
        const struct ailig_word_region_v1 grants[]={
            {t?t->text:NULL,t?token_length(t):0,1,0},
            {targets->items,2*targets->ids->used,8,0},
            {targets->params,14*targets->params_used,8,0},
            {ctx,11,8,1},{NULL,0,8,1}};
        const struct ailig_word_plan_v1 plan={.initial={t?token_event(t):5,t?token_length(t):0,count},
            .regions=grants,.region_count=5,.fuel=256,.program_action=62,.step=token_plan_step};
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,16,ailig_temp_resize,&unused,4);
        if (r.status || !r.value) return 0;
        if (r.value==SEM_ACCEPT) {
            if (!ctx[5] || ctx[5]>2) return 0;
            uint32_t destinations[2]={(uint32_t)ctx[6],(uint32_t)ctx[7]};
            int status=append_edges(targets,from,destinations,ctx[5]);
            return status ? status : 1;
        }
        if (r.value==SEM_ADVANCE) continue;
        if ((r.value!=SEM_LOOKUP && r.value!=SEM_TARGET) || ctx[9]>=count) return 0;
        const struct input_token *query=term->tokens+ctx[9];
        ctx[10]=scope_get(r.value==SEM_LOOKUP?symbols:targets->ids,query->text,token_length(query));
    }
    return 0;
}
#endif

/* Resolve operands against the current block scope. Only commit destinations
   after the AILIG recognizer accepts the entire terminator, including EOF. */
int layout_flow(const struct layout *l, size_t start, struct scope *symbols,
                struct records *targets) {
    if (!l || !symbols || !targets || start >= l->used) return 0;
    const struct token_row *header = &l->rows[start];
    if (row_count(header) < 4 || !keyword(header->tokens, "block") ||
        row_next(header) <= start + 1 || row_next(header) >= l->used) return 0;
    const struct input_token *src = header->tokens + 1;
    uint64_t from = scope_get(targets->ids, src->text, token_length(src));
    if (from == UINT64_MAX) return 0;
    const struct token_row *term = &l->rows[row_next(header) - 1];
#ifdef AILIG_NATIVE_TEMP
    if (l->row_meta) return native_flow(term,symbols,targets,from);
#endif
    uint32_t destinations[2], count = 0, next = 0, end = 0;
    uint64_t state = 0, expected = UINT64_MAX;
    for (size_t i = 0; i < row_count(term); ++i) {
        const struct input_token *t = &term->tokens[i];
        uint64_t plan = ailig_flow_main(32, token_event(t), state, 0);
        if (plan > 3) return 0;
        uint64_t reference = expected, word = token_word(t);
        if (plan == 1) {
            reference = scope_get(symbols, t->text, token_length(t));
        } else if (plan == 2) {
            uint64_t id = scope_get(targets->ids, t->text, token_length(t));
            if (id == UINT64_MAX || count == 2) return 0;
            destinations[count++] = id;
            struct signature_view sig=signature_at(&targets->items[id]);
            reference = sig.result;
            next = sig.first;
            end = next + sig.count;
            expected = next < end ? parameter_type(&targets->params[next++]) : UINT64_MAX;
        } else if (plan == 3) {
            word = scope_get(symbols, t->text, token_length(t));
            expected = next < end ? parameter_type(&targets->params[next++]) : UINT64_MAX;
        }
        state = ailig_flow_main(token_event(t), reference, state, word);
        if (state == UINT64_MAX) return 0;
    }
    if (!count || ailig_flow_main(5, UINT64_MAX, state, 0) != 0) return 0;
    int status = append_edges(targets, from, destinations, count);
    return status ? status : 1;
}

extern uint64_t ailig_declaration_signature(uint64_t, uint64_t, uint64_t);

#ifdef AILIG_NATIVE_TEMP
_Static_assert(sizeof(struct parameter)==112 && offsetof(struct parameter,name)==12,
               "AILIG parameter record ABI");
static void signature_release(struct ailig_region_v1 *owner) {
    if (owner->base && ailig_region_resize_v1(owner,0,0,ailig_temp_resize)) __builtin_trap();
}
static int native_declare(const struct layout *l,size_t row,struct records *table,int block) {
    const uint64_t meta=l->row_meta[row*3];
    size_t start=(uint32_t)meta,count=meta>>32;
    size_t name_index=(l->row_meta[row*3+1]>>32 & 2) ? 2 : 1;
    if (count<4 || start>l->native_count || count>l->native_count-start) return 0;
    const unsigned char *raw=l->native_records+16*start;
    struct ailig_region_v1 descriptors={0},params={0};
    const struct ailig_word_region_v1 grants[]={
        {raw,count*16,1,0},{l->native_source,l->native_size,1,0},{NULL,0,8,1}};
    const struct ailig_word_plan_v1 plan={.initial={[0]=count,[1]=block!=0,
        [2]=MAX_ITEMS-table->params_used,[13]=16*name_index},
        .regions=grants,.region_count=3,.fuel=256+count*64+l->native_size*32,
        .program_action=51,.step=token_plan_step};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&descriptors,2);
    int status=0;
    if (r.status) { status=r.status==3 ? -2 : 0; goto done; }
    if (!r.value || descriptors.bytes<16 || !descriptors.base) goto done;
    const uint64_t *desc=descriptors.base;
    size_t used=desc[1];
    if (used>MAX_ITEMS-table->params_used || used>(descriptors.bytes-16)/16) goto done;
    if (used) {
        const struct ailig_word_region_v1 material[]={
            {desc,descriptors.bytes/8,8,0},{raw,count*16,1,0},
            {l->native_source,l->native_size,1,0},{NULL,0,8,1}};
        const struct ailig_word_plan_v1 fill={.initial={used},.regions=material,
            .region_count=4,.fuel=64+used*256,.program_action=52,.step=token_plan_step};
        r=ailig_word_machine_v3(&fill,8,ailig_temp_resize,&params,3);
        if (r.status) { status=r.status==3 ? -2 : 0; goto done; }
        if (r.value!=used || params.bytes!=used*sizeof(struct parameter)) goto done;
    }
    const struct input_token *name=&l->rows[row].tokens[name_index];
    status=records_put(table,name->text,token_length(name),
                       block ? table->ids->used+1 : desc[0],params.base,used);
done:
    signature_release(&params); signature_release(&descriptors);
    return status;
}
#endif

/* Feed a function or block header to declaration.signature. A block uses
   the same parameter grammar with a synthetic fn prefix and bool result.
   Publish the record only after the recognizer accepts the final event. */
int layout_declare(const struct layout *l, size_t row, struct records *table, int block) {
    if (!l || row >= l->used || !table || table->sealed) return 0;
#ifdef AILIG_NATIVE_TEMP
    if (l->row_meta && l->native_records) return native_declare(l,row,table,block);
#endif
    const struct token_row *h = &l->rows[row];
    if (row_count(h) < 4 || (block && !keyword(h->tokens, "block"))) return 0;
    const struct input_token *name = &h->tokens[keyword(h->tokens, "export") ? 2 : 1];
    if (token_event(name) != 1 || token_length(name) > NAME_LIMIT) return 0;
    const struct input_token fn = {1, 2, "fn"}, suffix[] = {{4, 2, "->"}, {1, 4, "bool"}};
    const struct input_token *previous = NULL;
    struct parameter *params = NULL;
    size_t used = 0, capacity = 0;
    uint64_t state = 0;
    int status = 0;
    for (size_t i = 0; i < row_count(h) + (block ? 2 : 0); ++i) {
        const struct input_token *t;
        if (block && !i) t = &fn;
        else if (i >= row_count(h)) t = &suffix[i - row_count(h)];
        else t = &h->tokens[i];
        uint64_t phase = state & 15;
        if (token_event(t) == 1 && (phase == 4 || phase == 5)) {
            if (token_length(t) > NAME_LIMIT) goto done;
            if (previous) {
                for (size_t j = 0; j < token_length(previous) || j < token_length(t); ++j) {
                    unsigned a = j < token_length(previous) ? (unsigned char)previous->text[j] : 0;
                    unsigned b = j < token_length(t) ? (unsigned char)t->text[j] : 0;
                    state = ailig_declaration_signature(9, state, a * 256 + b);
                    if (state == UINT64_MAX) goto done;
                }
            }
            previous = t;
        }
        /* Decimal capacities arrive one digit per transition. */
        size_t steps = token_event(t) == 2 ? token_length(t) : 1;
        for (size_t j = 0; j < steps; ++j) {
            uint64_t word = token_event(t) == 2 ? (unsigned char)t->text[j] : token_word(t);
            state = ailig_declaration_signature(j ? 8 : token_event(t), state, word);
            if (state == UINT64_MAX) goto done;
            if ((state & 15) != 8) continue;
            if (!previous || used >= MAX_ITEMS - table->params_used) goto done;
            if (used == capacity) {
                size_t cap = grown(capacity, used + 1);
                struct parameter *p = table_grow(params,capacity,cap,sizeof(*p));
                if (!p) { status = -2; goto done; }
                params = p;
                capacity = cap;
            }
            struct parameter *p = &params[used++];
            *p = (struct parameter){.length = token_length(previous)};
            ailig_cell_write(&p->type,state>>8);
            memcpy(p->name, previous->text, token_length(previous));
        }
    }
    state = ailig_declaration_signature(5, state, 0);
    if (state != UINT64_MAX)
        status = records_put(table, name->text, token_length(name),
                             block ? table->ids->used + 1 : state, params, used);
done:
    temp_release(params,capacity*sizeof(*params));
    return status;
}

extern uint64_t ailig_value_main(uint64_t, uint64_t, uint64_t, uint64_t);

struct type_cursor {
    const struct records *table;
    uint32_t next, end;
};

static struct type_cursor parameter_types(const struct records *table, size_t id) {
    struct signature_view s=signature_at(&table->items[id]);
    return (struct type_cursor){table, s.first, s.first + s.count};
}

static uint64_t next_type(struct type_cursor *cursor) {
    if (cursor->next == cursor->end) return UINT64_MAX;
    return parameter_type(&cursor->table->params[cursor->next++]);
}

static int valid_payload(uint64_t tag, const struct input_token *payload) {
    uint64_t kind = tag & 15;
#ifndef AILIG_NATIVE_TEMP
    uint64_t capacity = tag >> 4, state = 0;
#endif
    if (kind >= 3) return !payload;
    if (!payload || token_length(payload) < 2) return 0;
#ifdef AILIG_NATIVE_TEMP
    const struct ailig_word_region_v1 grants[]={{payload->text,token_length(payload),1,0},{NULL,0,8,1}};
    const struct ailig_word_plan_v1 plan={.initial={tag,token_length(payload)},
        .regions=grants,.region_count=2,.fuel=64+8*(uint64_t)token_length(payload),
        .program_action=53,.step=token_plan_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,2,ailig_temp_resize,&unused,1);
    return !r.status && r.value==1;
#else
    for (size_t i = 1; i + 1 < token_length(payload); ++i) {
        state = ailig_value_main((unsigned char)payload->text[i], capacity, kind, state);
        if (state == UINT64_MAX) return 0;
    }
    return ailig_value_main(256, capacity, kind, state) != UINT64_MAX;
#endif
}

/* Dotted operation names use events 11..13. The final component may
   occupy two extra bytes in the reference argument (e.g. saturating). */
static uint64_t operation_steps(const struct input_token *t, uint64_t output, uint64_t state) {
#ifdef AILIG_NATIVE_TEMP
    const struct ailig_word_region_v1 grants[]={{t->text,token_length(t),1,0},{NULL,0,8,1}};
    const struct ailig_word_plan_v1 plan={.initial={token_length(t),output,state},
        .regions=grants,.region_count=2,.fuel=128+32*(uint64_t)token_length(t),
        .program_action=57,.step=token_plan_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,2,ailig_temp_resize,&unused,1);
    return r.status ? UINT64_MAX : r.value;
#else
    uint64_t stage = 11, low = 0, high = 0;
    size_t index = 0;
    for (size_t i = 0; i <= token_length(t); ++i) {
        uint64_t byte = i == token_length(t) ? 256 : (unsigned char)t->text[i];
        uint64_t action = ailig_declaration_body(34, byte, index, stage, 0);
        if (action == 1 && index < 8) {
            low |= byte << (8 * index++);
        } else if (action == 2 && index >= 8 && index < 10) {
            high |= byte << (8 * (index++ - 8));
        } else if (action == stage && stage <= 13) {
            state = ailig_declaration_body(action, high, output, state, low);
            if (state == UINT64_MAX) return state;
            ++stage;
            index = low = high = 0;
        } else return UINT64_MAX;
    }
    return state;
#endif
}

struct pending_calls {
    uint32_t *ids;
    size_t count, capacity;
};

#ifdef AILIG_NATIVE_TEMP
/* AILIG owns the cursor and all phase/type transitions. Host effects
   are selected by a bounded continuation, never by token grammar. */
enum body_context { BODY_I,BODY_STATE,BODY_CURRENT,BODY_OUTPUT,BODY_PREV,
    BODY_LOCAL,BODY_PAYLOAD,BODY_ENEXT,BODY_EEND,BODY_ANEXT,BODY_AEND,
    BODY_PHASE,BODY_REQ,BODY_VALUE,BODY_REPLY,BODY_DIGIT,BODY_REF,BODY_WORDS };
static int native_block(const struct token_row *body,const struct token_row *edge,
                        struct scope *symbols,struct records *functions,
                        struct type_cursor expected,size_t function,struct pending_calls *calls) {
    uint64_t ctx[BODY_WORDS]={[BODY_CURRENT]=next_type(&expected),
        [BODY_OUTPUT]=ailig_cell_read(&functions->items[function].result,0),
        [BODY_PREV]=UINT64_MAX,[BODY_LOCAL]=UINT64_MAX,[BODY_PAYLOAD]=UINT64_MAX,
        [BODY_ENEXT]=expected.next,[BODY_EEND]=expected.end};
    size_t count=row_count(body);
    for (size_t budget=6*count+2;budget;--budget) {
        if (ctx[BODY_I]>count) return 0;
        const struct input_token *t=ctx[BODY_I]<count?body->tokens+ctx[BODY_I]:NULL;
        const struct input_token *prev=NULL;
        if (ctx[BODY_PREV]!=UINT64_MAX) {
            if (ctx[BODY_PREV]>=count) return 0;
            prev=body->tokens+ctx[BODY_PREV];
        }
        const struct ailig_word_region_v1 grants[]={
            {t?t->text:NULL,t?token_length(t):0,1,0},
            {prev?prev->text:NULL,prev?token_length(prev):0,1,0},
            {expected.table->params,14*expected.table->params_used,8,0},
            {functions->items,2*functions->ids->used,8,0},
            {functions->params,14*functions->params_used,8,0},
            {ctx,BODY_WORDS,8,1},{NULL,0,8,1}};
        const struct ailig_word_plan_v1 plan={
            .initial={t?token_event(t):5,t?token_length(t):0,count,row_count(edge)!=0},
            .regions=grants,.region_count=7,
            .fuel=512+48*(uint64_t)(t?token_length(t):0)+32*(uint64_t)(prev?token_length(prev):0),
            .program_action=60,.step=token_plan_step};
        struct ailig_region_v1 unused={0};
        struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,64,ailig_temp_resize,&unused,6);
        if (r.status || !r.value) return 0;
        if (r.value==SEM_ACCEPT) return 1;
        if (r.value==SEM_ADVANCE) continue;
        const struct input_token *query=NULL;
        if (ctx[BODY_REQ]!=UINT64_MAX) {
            if (ctx[BODY_REQ]>=count) return 0;
            query=body->tokens+ctx[BODY_REQ];
        }
        if (r.value==SEM_PAYLOAD) {
            ctx[BODY_REPLY]=valid_payload(ctx[BODY_VALUE],query);
            continue;
        }
        if (!query) return 0;
        switch (r.value) {
        case SEM_LOOKUP:
            ctx[BODY_REPLY]=scope_get(symbols,query->text,token_length(query));
            break;
        case SEM_TARGET: {
            uint64_t callee=scope_get(functions->ids,query->text,token_length(query));
            ctx[BODY_REPLY]=callee;
            if (callee==UINT64_MAX) break;
            if (calls->count==calls->capacity) {
                size_t cap=grown(calls->capacity,calls->count+1);
                uint32_t *p=table_grow(calls->ids,calls->capacity,cap,sizeof(*p));
                if (!p) return -2;
                calls->ids=p;calls->capacity=cap;
            }
            calls->ids[calls->count++]=(uint32_t)callee;
            break;
        }
        case SEM_BIND: {
            int status=scope_put(symbols,query->text,token_length(query),ctx[BODY_VALUE]);
            if (status<0) return -2;
            ctx[BODY_REPLY]=(uint64_t)status;
            break;
        }
        case SEM_OPERATION:
            ctx[BODY_REPLY]=operation_steps(query,ctx[BODY_OUTPUT],ctx[BODY_STATE]);
            break;
        default: return 0;
        }
    }
    return 0;
}
#endif

static int validate_block(struct layout *l, size_t start, struct scope *symbols,
                          struct records *targets, struct records *functions,
                          size_t function, struct pending_calls *calls) {
    struct token_row body, edge;
    int status = layout_events(l, start, &body, &edge);
    if (status != 1) return status;
    const struct input_token *name = l->rows[start].tokens + 1;
    uint64_t id = scope_get(targets->ids, name->text, token_length(name));
    if (id == UINT64_MAX) return 0;
    struct type_cursor expected = keyword(name, "entry") ?
        parameter_types(functions, function) : parameter_types(targets, id);
#ifdef AILIG_NATIVE_TEMP
    if (l->row_meta) {
        int rc=native_block(&body,&edge,symbols,functions,expected,function,calls);
        return rc==1 && row_count(&edge) ? layout_flow(l,start,symbols,targets) : rc;
    }
#endif
    struct type_cursor arguments = {0};
    uint64_t current = next_type(&expected), output = ailig_cell_read(&functions->items[function].result,0);
    uint64_t state = 0;
    const struct input_token *previous = NULL, *local = NULL, *payload = NULL;
    for (size_t i = 0; i < row_count(&body); ++i) {
        const struct input_token *t = &body.tokens[i];
        enum { PLAIN, LOOKUP, LOCAL, PAYLOAD, PAYLOAD_LOOKUP, PARAMETER,
               OPERATION, CALLEE, ARGUMENT, SKIP, END_LOCAL, END_CALLEE, END_ARGS };
        int dotted = token_event(t) == 1 && memchr(t->text, '.', token_length(t));
        uint64_t plan = ailig_declaration_body(33, token_event(t), dotted, state, 0);
        if (plan > END_ARGS) return 0;
        if (plan == SKIP) continue;
        if (plan >= END_LOCAL) {
            uint64_t arg = plan == END_ARGS ? next_type(&arguments) : UINT64_MAX;
            state = ailig_declaration_body(10, arg, output, state, 0);
            if (state == UINT64_MAX || !local ||
                (plan == END_LOCAL && !valid_payload(state >> 4, payload))) return 0;
            status = scope_put(symbols, local->text, token_length(local), state >> 4);
            if (status != 1) return status < 0 ? -2 : 0;
            local = payload = NULL;
            continue;
        }
        if (plan == CALLEE || plan == ARGUMENT) {
            uint64_t reference, word = 0;
            if (plan == CALLEE) {
                uint64_t callee = scope_get(functions->ids, t->text, token_length(t));
                if (callee == UINT64_MAX) return 0;
                arguments = parameter_types(functions, callee);
                reference = ailig_cell_read(&functions->items[callee].result,0);
                if (calls->count == calls->capacity) {
                    size_t cap = grown(calls->capacity, calls->count + 1);
                    uint32_t *p = table_grow(calls->ids,calls->capacity,cap,sizeof(*p));
                    if (!p) return -2;
                    calls->ids = p;
                    calls->capacity = cap;
                }
                calls->ids[calls->count++] = callee;
            } else {
                reference = next_type(&arguments);
                word = scope_get(symbols, t->text, token_length(t));
            }
            state = ailig_declaration_body(token_event(t), reference, output, state, word);
            if (state == UINT64_MAX) return 0;
            continue;
        }
        if (plan == LOCAL) local = t;
        if (plan == PAYLOAD || plan == PAYLOAD_LOOKUP) payload = t;
        if (plan == PARAMETER) {
            if (previous) {
                for (size_t j = 0; j < token_length(previous) || j < token_length(t); ++j) {
                    unsigned a = j < token_length(previous) ? (unsigned char)previous->text[j] : 0;
                    unsigned b = j < token_length(t) ? (unsigned char)t->text[j] : 0;
                    state = ailig_declaration_body(9, current, output, state, a * 256 + b);
                    if (state == UINT64_MAX) return 0;
                }
            }
            previous = t;
        }
        if (plan == OPERATION) {
            state = operation_steps(t, output, state);
            if (state == UINT64_MAX) return 0;
            continue;
        }
        uint64_t reference = plan == LOOKUP || plan == LOCAL || plan == PAYLOAD_LOOKUP ?
            scope_get(symbols, t->text, token_length(t)) : current;
        size_t steps = token_event(t) == 2 ? token_length(t) : 1;
        for (size_t j = 0; j < steps; ++j) {
            uint64_t word = token_event(t) == 2 ? (unsigned char)t->text[j] : token_word(t);
            state = ailig_declaration_body(j ? 8 : token_event(t), reference, output, state, word);
            if (state == UINT64_MAX) return 0;
            if ((state & 15) == 8) {
                if (!previous) return 0;
                status = scope_put(symbols, previous->text, token_length(previous), state >> 8);
                if (status != 1) return status < 0 ? -2 : 0;
                current = next_type(&expected);
            }
        }
    }
    if (!row_count(&edge)) return ailig_declaration_body(5, current, output, state, 0) == 0;
    if ((state & 15) != 9 || current != UINT64_MAX) return 0;
    return layout_flow(l, start, symbols, targets);
}

/* Shared AILIG cursor. The required declaration is an export for a
   module and the entry block for a function. */
enum pass_request { DECLARE = 2, DECLARE_SEEN, CHECK_BODY, CHECK_GRAPH };

#ifdef AILIG_NATIVE_TEMP
static int layout_schedule(const struct layout *l,size_t base,size_t count,unsigned function,
                           struct ailig_region_v1 *owner,size_t *requests) {
    const struct ailig_word_region_v1 grants[]={
        {l->row_meta,3*l->used,8,0},{NULL,0,4,1}};
    const struct ailig_word_plan_v1 plan={.initial={base,count,function},
        .regions=grants,.region_count=2,.fuel=64+count*64,.program_action=44,.step=token_plan_step};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,2,ailig_temp_resize,owner,1);
    if (r.status) return r.status==3 ? -2 : -1;
    if (!r.value || r.value>count+1 || owner->bytes!=(count+1)*4) return -1;
    *requests=(size_t)r.value;
    return 0;
}
static void schedule_release(struct ailig_region_v1 *owner) {
    if (owner->base && ailig_region_resize_v1(owner,0,0,ailig_temp_resize)) __builtin_trap();
}
#endif

/* Validate each function against the complete signature table. Calls become
   visible to the module graph only after the entire function succeeds. */
int layout_function(struct layout *l, size_t start, struct records *functions) {
    if (!l || !functions || start >= l->used) return -1;
    const struct token_row *header = &l->rows[start];
    size_t stop = row_next(header);
    if (row_count(header) < 4 || stop < start + 3 || stop >= l->used) return -1;
    const struct input_token *name = header->tokens + (keyword(header->tokens, "export") ? 2 : 1);
    uint64_t id = scope_get(functions->ids, name->text, token_length(name));
    if (id == UINT64_MAX) return -1;
    struct records *targets = records_new();
    if (!targets) return -2;
    struct pending_calls calls = {0};
    int result = -1;
    const char *roots[] = {"entry"};
    size_t lengths[] = {5};
    /* Use function-relative rows, excluding the fn and end lines.
       Each block spans at least its header and a terminator. */
    size_t base = start + 1, count = stop - base, budget = count;
    uint64_t state = DECLARE;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 schedule={0};
    size_t requests=0,cursor=0;
    if (l->row_meta) {
        result=layout_schedule(l,base,count,1,&schedule,&requests);
        if (result) goto done;
        result=-1;
    }
#endif
    for (;;) {
        size_t i;
        unsigned phase;
#ifdef AILIG_NATIVE_TEMP
        if (schedule.base) {
            if (cursor==requests) break;
            uint32_t request=ailig_cell32_read((uint32_t *)schedule.base+cursor++,0);
            if (request==UINT32_MAX) goto done;
            i=request>>3;phase=request&7;
        } else
#endif
        {
            if (state==CHECK_GRAPH) break;
            size_t offset=state>>3;
            phase=state&7;
            if (!budget-- || offset>=count) goto done;
            i=base+offset;
            const struct token_row *header_row=l->rows+i;
            if (row_next(header_row)<=i+1 || row_next(header_row)>stop) goto done;
        }
        const struct token_row *block=l->rows+i;
        if (phase == DECLARE || phase == DECLARE_SEEN) {
            int rc = layout_declare(l, i, targets, 1);
            if (rc != 1) { result = rc < 0 ? -2 : -1; goto done; }
        } else if (phase == CHECK_BODY) {
            struct scope *symbols = scope_new();
            if (!symbols) { result = -2; goto done; }
            int rc = validate_block(l, i, symbols, targets, functions, id, &calls);
            scope_free(symbols);
            if (rc != 1) { result = rc == -2 ? -2 : -1; goto done; }
        } else goto done;
#ifdef AILIG_NATIVE_TEMP
        if (schedule.base) continue;
#endif
        uint64_t last = row_next(block) - base - 1;
        uint64_t event = (last << 1) | keyword(block->tokens + 1, roots[0]);
        state = ailig_module_main(state, event, count);
        if (state == UINT64_MAX) goto done;
    }
    result = records_walk(targets, roots, lengths, 1);
    if (!result && calls.count) result = append_edges(functions, id, calls.ids, calls.count);
done:
#ifdef AILIG_NATIVE_TEMP
    schedule_release(&schedule);
#endif
    temp_release(calls.ids,calls.capacity*sizeof(*calls.ids));
    records_free(targets);
    return result;
}

static int ordered_names(const struct input_token *prev, const struct input_token *name) {
#ifdef AILIG_NATIVE_TEMP
    const struct ailig_word_region_v1 grants[]={
        {prev?prev->text:NULL,prev?token_length(prev):0,1,0},
        {name->text,token_length(name),1,0},{NULL,0,8,1}};
    const struct ailig_word_plan_v1 plan={.regions=grants,.region_count=3,
        .fuel=64+32*(uint64_t)(token_length(name)+(prev?token_length(prev):0)),
        .program_action=67,.step=token_plan_step};
    struct ailig_region_v1 unused={0};
    struct ailig_native_result_v1 r=ailig_word_machine_v3(&plan,4,ailig_temp_resize,&unused,2);
    return !r.status && r.value==1;
#else
    size_t n = prev ? token_length(prev) : 0;
    for (size_t i = 0; i < n || i < token_length(name); ++i) {
        unsigned a = i < n ? (unsigned char)prev->text[i] : 0;
        unsigned b = i < token_length(name) ? (unsigned char)name->text[i] : 0;
        uint64_t result = ailig_module_main(0, a, b);
        if (result) return result == 1;
    }
    return 0;
#endif
}

int layout_module(struct layout *l) {
    if (!l || l->open || !l->used) return -1;
    l->validated = 0;
    struct records *functions = records_new();
    if (!functions) return -2;
    const struct input_token *prev = NULL;
    uint64_t state = DECLARE;
    int result = -1;
    /* A well-formed module visits each header twice, at most once per row
       on average because every function has a separate end row. */
    size_t budget = l->used;
#ifdef AILIG_NATIVE_TEMP
    struct ailig_region_v1 schedule={0};
    size_t requests=0,cursor=0;
    if (l->row_meta) {
        result=layout_schedule(l,0,l->used,0,&schedule,&requests);
        if (result) goto done;
        result=-1;
    }
#endif
    for (;;) {
        size_t i;
        unsigned phase;
#ifdef AILIG_NATIVE_TEMP
        if (schedule.base) {
            if (cursor==requests) break;
            uint32_t request=ailig_cell32_read((uint32_t *)schedule.base+cursor++,0);
            if (request==UINT32_MAX) goto done;
            i=request>>3;phase=request&7;
        } else
#endif
        {
            if (state==CHECK_GRAPH) break;
            i=state>>3;phase=state&7;
            if (!budget-- || i>=l->used) goto done;
        }
        const struct token_row *header = l->rows + i;
        int exported = keyword(header->tokens, "export");
        if (phase == DECLARE || phase == DECLARE_SEEN) {
            int rc = layout_declare(l, i, functions, 0);
            if (rc != 1) { result = rc < 0 ? -2 : -1; goto done; }
            const struct input_token *name = header->tokens + (exported ? 2 : 1);
            if (!ordered_names(prev, name)) goto done;
            prev = name;
        } else if (phase == CHECK_BODY) {
            int rc = layout_function(l, i, functions);
            if (rc) { result = rc; goto done; }
        } else goto done;
#ifdef AILIG_NATIVE_TEMP
        if (schedule.base) continue;
#endif
        uint64_t event = ((uint64_t)row_next(header) << 1) | exported;
        state = ailig_module_main(state, event, l->used);
        if (state == UINT64_MAX) goto done;
    }
    result = records_walk(functions, NULL, NULL, 0);
    l->validated = result == 0;
done:
#ifdef AILIG_NATIVE_TEMP
    schedule_release(&schedule);
#endif
    records_free(functions);
    return result;
}

#include "cir.inc"
#include "check_cir.inc"

/* The static reader already owns both arrays. Avoid serializing a second
   copy of the source and token records for an in-process validation. */
int layout_validate_tokens(const unsigned char *source, uint32_t size,
                           const unsigned char *records, uint32_t count, struct layout_output *cir) {
    if (!output_ready(cir)) return -1;
    if (!source || !records || !ailig_module_main(591,size,count)) return -2;
    struct layout *l = layout_new();
    if (!l) return -2;
    struct input_token name={0};
#ifdef AILIG_NATIVE_TEMP
    int result=-1,response=0;
    uint64_t phase=0;
    /* The AILIG continuation owns successor selection, error mapping
       and whether a published output must be revoked. Host effects
       remain typed entry points; cleanup always runs below. */
    for (unsigned budget=0;budget<5;budget++) {
        const struct ailig_word_plan_v1 plan={.initial={phase,cir!=NULL,(uint64_t)(int64_t)response},
            .fuel=64,.program_action=190,.step=ailig_graph_main};
        struct ailig_native_result_v1 got=ailig_word_machine_v1(&plan);
        if (got.status || !got.value) break;
        phase=(uint32_t)got.value;
        switch (phase) {
        case 1: response=decode_rows_native(l,source,size,records,count,&name);break;
        case 2: response=layout_module(l);break;
        case 3: response=layout_cir(l,name.text,token_length(&name),cir);break;
        case 4: response=layout_check_cir(cir->data,cir->length);break;
        case 6:
            if (cir->capacity) cir->length=0;
            else layout_output_release(cir);
            /* fall through */
        case 5: result=(int32_t)(got.value>>32);goto done;
        default: goto done;
        }
    }
done:
#else
    int rc = decode_rows(l, source, size, records, count, &name);
    int result = rc == 1 ? layout_module(l) : (rc == 0 ? -1 : -2);
    if (!result && cir) {
        result = layout_cir(l, name.text, token_length(&name), cir);
        if (!result) {
            result = layout_check_cir(cir->data, cir->length);
            if (result) {
                if (cir->capacity) cir->length=0;
                else layout_output_release(cir);
            }
        }
    }
#endif
    layout_free(l);
    return result;
}
