/* Standalone smoke test linked with the AILIG graph recognizer. */
#include "scopes.c"

int main(void) {
    struct scope *s = scope_new();
    if (!s) return 1;
    int valid = scope_put(s, "a", 1, 0) == 1 &&
                scope_put(s, "i", 1, 7) == 1 &&
                scope_put(s, "a", 1, 8) == 0 &&
                scope_get(s, "a", 1) == 0 &&
                scope_get(s, "i", 1) == 7 &&
                scope_get(s, "b", 1) == UINT64_MAX;
    scope_free(s);
    if (!valid) return 2;

    uint32_t offsets[] = {0, 2, 3, 4, 4};
    uint32_t edges[] = {1, 2, 3, 3};
    uint32_t roots[] = {0};
    if (graph_walk(4, offsets, 4, edges, 1, roots) != 0) return 3;
    roots[0] = 2;
    if (graph_walk(4, offsets, 4, edges, 1, roots) != 4) return 4;
    roots[0] = 0;
    edges[3] = 0;
    if (graph_walk(4, offsets, 4, edges, 1, roots) != 3) return 5;
    edges[3] = 4;
    if (graph_walk(4, offsets, 4, edges, 1, roots) != -1) return 6;
    offsets[1] = 5;
    if (graph_walk(4, offsets, 4, edges, 1, roots) != -1) return 7;
    return 0;
}
