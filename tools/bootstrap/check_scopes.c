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
    struct records *r = records_new();
    if (!r) return 8;
    struct parameter args[] = {{17, 1, "a"}, {65, 1, "b"}};
    if (records_put(r, "entry", 5, 129, args, 2) != 1 ||
        records_put(r, "entry", 5, 0, NULL, 0) != 0 ||
        records_put(r, "tail", 4, 65, NULL, 0) != 1 ||
        records_put(r, "other", 5, 65, NULL, 0) != 1) return 9;
    args[0].type = 0;
    const struct parameter *saved;
    uint64_t result;
    if (records_get(r, "entry", 5, &result, &saved) != 2 || result != 129 ||
        saved[0].type != 17 || saved[1].type != 65 || saved[1].name[0] != 'b' ||
        records_get(r, "tail", 4, &result, &saved) != 0 || saved || result != 65)
        return 10;
    const char *names[] = {"entry"};
    size_t lengths[] = {5};
    if (records_edge(r, "entry", 5, "unknown", 7) != -1 ||
        records_edge(r, "entry", 5, "tail", 4) ||
        records_edge(r, "other", 5, "other", 5) ||
        records_edge(r, "tail", 4, "entry", 5) != -1 ||
        records_put(r, "late", 4, 0, NULL, 0) != -1 ||
        records_walk(r, names, lengths, 1) != 4 ||
        records_walk(r, NULL, NULL, 0) != 3) return 11;
    records_free(r);
    return 0;
}
