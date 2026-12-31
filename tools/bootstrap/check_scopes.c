/* Standalone smoke test linked with the AILIG graph recognizer. */
#include "scopes.c"

int main(void) {
    char digest[65];
    sha256_hex("abc", 3, digest);
    if (strcmp(digest, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"))
        return 22;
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
    /* Cross packed-color word boundaries and exercise the frame stack. */
    uint32_t chain_offsets[71], chain_edges[70], chain_root[]={0};
    for (uint32_t i=0;i<70;i++) {
        chain_offsets[i]=i;
        chain_edges[i]=(i+1)%70;
    }
    chain_offsets[70]=69; chain_offsets[69]=69;
    if (graph_walk(70,chain_offsets,69,chain_edges,1,chain_root)!=0) return 71;
    chain_offsets[70]=70;
    if (graph_walk(70,chain_offsets,70,chain_edges,1,chain_root)!=3) return 72;
    chain_edges[31]=33;
    chain_offsets[70]=69;
    if (graph_walk(70,chain_offsets,69,chain_edges,1,chain_root)!=4) return 73;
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

    struct layout *layout = layout_new();
    char name[] = "fn";
    struct input_token header = {1, 2, name}, block = {1, 5, "block"};
    struct input_token literal = {6, 3, "end"}, end = {1, 3, "end"};
    if (!layout || layout_add(layout, &header, 1) || layout_size(layout) != -1 ||
        layout_add(layout, &block, 1) || layout_add(layout, &literal, 1) ||
        layout_add(layout, &block, 1) || layout_add(layout, &end, 1)) return 12;
    name[0] = 'x';
    if (layout_size(layout) != 5 || layout_row(layout, 0)->next != 4 ||
        layout_row(layout, 1)->next != 3 || layout_row(layout, 3)->next != 4 ||
        layout_row(layout, 5) || !keyword(layout_row(layout, 0)->tokens, "fn")) return 13;
    layout_free(layout);

    /* Deliberately unaligned records following 38 bytes of source. */
    const char source[] = "ailig 0.3\nmodule m\nprofile pure\nfn\nend";
    uint32_t records[][4] = {
        {1, 7, 0, 9}, {2, 1, 10, 6}, {2, 1, 17, 1}, {3, 1, 19, 7},
        {3, 1, 27, 4}, {4, 1, 32, 2}, {5, 1, 35, 3}
    };
    uint32_t fields[] = {sizeof(source) - 1, 7};
    unsigned char stream[16 + sizeof(source) - 1 + sizeof(records)] = "AILTOK01";
    memcpy(stream + 8, fields, sizeof(fields));
    memcpy(stream + 16, source, sizeof(source) - 1);
    memcpy(stream + 16 + fields[0], records, sizeof(records));
    layout = layout_new();
    struct input_token module;
    if (!layout || layout_decode(layout, stream, sizeof(stream) - 1, &module) != -1 ||
        layout_decode(layout, stream, sizeof(stream), &module) != 1 ||
        !keyword(&module, "m") || layout_size(layout) != 2 ||
        layout_row(layout, 0)->next != 1) return 14;
    layout_free(layout);
    name[0] = 'f';
    layout = layout_new();
    struct input_token head[] = {{1, 5, "block"}, {1, 4, "tail"},
                                 {3, 1, "("}, {3, 1, ")"}};
    struct input_token jump[] = {{1, 4, "jump"}, {1, 4, "tail"}};
    struct input_token ret[] = {{1, 6, "return"}, {1, 1, "x"}};
    struct token_row body, edge;
    if (!layout || layout_add(layout, &header, 1) || layout_add(layout, head, 4) ||
        layout_add(layout, jump, 2) || layout_add(layout, head, 4) ||
        layout_add(layout, ret, 2) || layout_add(layout, &end, 1)) return 15;
    if (layout_events(layout, 1, &body, &edge) != 1 || body.count != 5 ||
        !keyword(body.tokens + 1, "entry") || body.tokens[4].event != 10 ||
        edge.count != 2 || !keyword(edge.tokens, "jump")) return 16;
    if (layout_events(layout, 3, &body, &edge) != 1 || body.count != 9 ||
        !keyword(body.tokens + 5, "return") || body.tokens[7].event != 10 ||
        !keyword(body.tokens + 8, "end") || edge.count ||
        layout_events(layout, 6, &body, &edge)) return 17;
    layout_free(layout);
    layout = layout_new();
    s = scope_new();
    r = records_new();
    struct input_token branch[] = {
        {1, 6, "branch"}, {1, 1, "b"}, {1, 4, "then"},
        {1, 1, "x"}, {3, 1, "("}, {3, 1, ")"}, {1, 4, "else"},
        {1, 1, "y"}, {3, 1, "("}, {3, 1, ")"}
    };
    if (!layout || !s || !r || scope_put(s, "b", 1, 3) != 1 ||
        records_put(r, "tail", 4, 1, NULL, 0) != 1 ||
        records_put(r, "x", 1, 2, NULL, 0) != 1 ||
        records_put(r, "y", 1, 3, NULL, 0) != 1 ||
        layout_add(layout, &header, 1) || layout_add(layout, head, 4) ||
        layout_add(layout, branch, 9) || layout_add(layout, head, 4) ||
        layout_add(layout, branch, 10) || layout_add(layout, &end, 1)) return 18;
    if (layout_flow(layout, 1, s, r) || r->edge_count ||
        layout_flow(layout, 3, s, r) != 1 || r->edge_count != 2 ||
        r->edges[0] != 1 || r->edges[1] != 2) return 19;
    layout_free(layout);
    scope_free(s);
    records_free(r);
    layout = layout_new();
    r = records_new();
    struct records *blocks = records_new();
    struct input_token decl[] = {
        {1, 2, "fn"}, {1, 1, "f"}, {3, 1, "("}, {1, 1, "a"}, {3, 1, ":"},
        {1, 2, "u8"}, {3, 1, ")"}, {4, 2, "->"}, {1, 4, "bool"}
    };
    if (!layout || !r || !blocks || layout_add(layout, decl, 9) ||
        layout_add(layout, head, 4) || layout_add(layout, decl, 8) ||
        layout_declare(layout, 2, r, 0) || records_count(r) ||
        layout_declare(layout, 0, r, 0) != 1 || layout_declare(layout, 0, r, 0) ||
        records_get(r, "f", 1, &result, &saved) != 1 || result != 3 ||
        saved[0].type != 132 || saved[0].name[0] != 'a' ||
        layout_declare(layout, 1, blocks, 1) != 1 ||
        records_get(blocks, "tail", 4, &result, &saved) != 0 || result != 1) return 20;
    layout_free(layout);
    records_free(r);
    records_free(blocks);
    struct input_token fn[] = {
        {1, 2, "fn"}, {1, 1, "f"}, {3, 1, "("}, {3, 1, ")"},
        {4, 2, "->"}, {1, 2, "u8"}
    };
    struct input_token local[] = {
        {1, 3, "let"}, {1, 1, "n"}, {3, 1, ":"}, {1, 2, "u8"},
        {3, 1, "="}, {2, 1, "7"}
    };
    head[1] = (struct input_token){1, 5, "entry"};
    for (int valid = 0; valid <= 1; ++valid) {
        layout = layout_new();
        r = records_new();
        ret[1].text = valid ? "n" : "x";
        if (!layout || !r || layout_add(layout, fn, 6) || layout_add(layout, head, 4) ||
            layout_add(layout, local, 6) || layout_add(layout, ret, 2) ||
            layout_add(layout, &end, 1) || layout_declare(layout, 0, r, 0) != 1 ||
            layout_function(layout, 0, r) != (valid ? 0 : -1)) return 21;
        layout_free(layout);
        records_free(r);
    }
    return 0;
}
