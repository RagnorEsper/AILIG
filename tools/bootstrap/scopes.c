/* Native tables and DFS workspace for the pure bootstrap. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum { MAX_ITEMS = 1048576, NAME_LIMIT = 96 };
struct slot {
    uint64_t value;
    unsigned char length;
    char name[NAME_LIMIT];
};
struct scope {
    size_t used, capacity;
    struct slot *slots;
};

void *scope_new(void) { return calloc(1, sizeof(struct scope)); }

void scope_free(struct scope *s) {
    if (s) free(s->slots);
    free(s);
}

static struct slot *find(struct scope *s, const char *name, size_t n) {
    uint64_t hash = UINT64_C(14695981039346656037);
    for (size_t i = 0; i < n; ++i)
        hash = (hash ^ (unsigned char)name[i]) * UINT64_C(1099511628211);
    size_t index = hash & (s->capacity - 1);
    for (;;) {
        struct slot *p = s->slots + index;
        if (!p->length || (p->length == n && !memcmp(p->name, name, n))) return p;
        index = (index + 1) & (s->capacity - 1);
    }
}

int scope_put(struct scope *s, const char *name, size_t n, uint64_t value) {
    if (!s || !name || !n || n > NAME_LIMIT || value == UINT64_MAX) return -1;
    if (s->capacity && find(s, name, n)->length) return 0;
    if (s->used == MAX_ITEMS) return -1;
    if (2*s->used == s->capacity) {
        size_t old_count = s->capacity;
        struct slot *old = s->slots;
        size_t count = old_count ? 2*old_count : 8;
        struct slot *slots = calloc(count, sizeof(*slots));
        if (!slots) return -1;
        s->slots = slots;
        s->capacity = count;
        for (size_t i = 0; i < old_count; ++i)
            if (old[i].length) *find(s, old[i].name, old[i].length) = old[i];
        free(old);
    }
    struct slot *p = find(s, name, n);
    memcpy(p->name, name, n);
    p->length = n;
    p->value = value;
    ++s->used;
    return 1;
}

uint64_t scope_get(struct scope *s, const char *name, size_t n) {
    if (!s || !s->used || !name || !n || n > NAME_LIMIT) return UINT64_MAX;
    struct slot *p = find(s, name, n);
    return p->length ? p->value : UINT64_MAX;
}

extern uint64_t ailig_graph_main(uint64_t, uint64_t, uint64_t, uint64_t);
struct frame { uint32_t node, next; };

/* Adjacency offsets contain n+1 entries. Only active nodes need frames. */
int graph_walk(size_t n, const uint32_t *offsets, size_t m, const uint32_t *edges,
               size_t count, const uint32_t *roots) {
    if (!n || n > MAX_ITEMS || m > MAX_ITEMS || count > MAX_ITEMS ||
        !offsets || (m && !edges) || (count && !roots) ||
        offsets[0] || offsets[n] != m) return -1;
    for (size_t i = 0; i < n; ++i)
        if (offsets[i] > offsets[i+1]) return -1;
    for (size_t i = 0; i < m; ++i) if (edges[i] >= n) return -1;
    for (size_t i = 0; i < count; ++i) if (roots[i] >= n) return -1;

    unsigned char *colors = calloc(n, 1);
    struct frame *stack = calloc(n, sizeof(*stack));
    int result = -2;
    if (!colors || !stack) goto done;
    size_t seen = 0, depth = 0, root = 0;
    result = -1;
    while (depth || root < count) {
        uint32_t node;
        if (depth) {
            struct frame *top = &stack[depth-1];
            if (top->next == offsets[top->node+1]) {
                if (ailig_graph_main(1, colors[top->node], n, seen) != 2) goto done;
                colors[top->node] = 2;
                --depth;
                continue;
            }
            node = edges[top->next++];
        } else {
            node = roots[root++];
        }
        uint64_t state = ailig_graph_main(0, colors[node], n, seen);
        if (state == 3) { result = 3; goto done; }
        if (state == 2) continue;
        if (state != 1 || depth >= n) goto done;
        colors[node] = 1;
        ++seen;
        stack[depth++] = (struct frame){node, offsets[node]};
    }
    result = (int)ailig_graph_main(2, 0, n, seen);
done:
    free(stack);
    free(colors);
    return result;
}
