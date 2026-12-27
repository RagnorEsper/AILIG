/* Independent consumer of canonical scalar CIR. The parser keeps exact byte
   spans for identity checks. No source rows or emitter state are consulted. */
struct cj {
    const char *raw, *text;
    uint32_t bytes, span, count;
};
typedef const struct cj *node;
_Static_assert(sizeof(struct cj)==32, "AILIG CIR node stride");
enum { CJ_MAX_NODES=4*MAX_ITEMS };

static uint32_t cj_bytes(node v) { return ailig_cell32_read(&v->bytes,0); }
static uint32_t cj_span(node v) { return ailig_cell32_read(&v->span,0); }
static uint32_t cj_count(node v) { return ailig_cell32_read(&v->count,0); }
static node cj_end(node v) { return v+cj_span(v); }

/* Metadata comes from the checked parser; every sibling step is bounded
   by the containing subtree before a C pointer is formed. */
static node cj_next(node v,node end) {
    uint64_t bytes=ailig_module_main(551,cj_span(v),(size_t)(end-v));
    if (!bytes) __builtin_trap(); /* internal metadata invariant */
    return (node)((const unsigned char *)v+bytes);
}
struct cj_parser {
    const char *src;
    char *strings;
    struct cj *nodes;
    size_t size, pos, used, capacity;
    int limit, has_null;
};

static struct cj *cj_at(struct cj_parser *p,size_t index) {
    uint64_t offset=ailig_module_main(543,index,p->capacity);
    return offset==UINT64_MAX ? NULL : (struct cj *)((unsigned char *)p->nodes+offset);
}

static int cj_take(struct cj_parser *p, char c) {
    if (p->pos == p->size || p->src[p->pos] != c) return 0;
    ++p->pos;
    return 1;
}

/* Only unsigned integers, booleans, unescaped printable ASCII strings,
   sorted objects and arrays occur in the canonical bootstrap subset. */
struct cj_frame {
    uint64_t index, control;
    const char *prev;
};

static int cj_start(struct cj_parser *p, unsigned depth, struct cj_frame *f) {
    if (p->pos == p->size) return 0;
    /* Zero padding cannot complete a truncated literal. */
    size_t left = p->size - p->pos;
    uint64_t word = 0;
    for (size_t i = 0; i < 5 && i < left; ++i)
        word |= (uint64_t)(unsigned char)p->src[p->pos+i] << (8*i);
    enum { OBJECT = 1, ARRAY, STRING, NIL, TRUE_WORD, FALSE_WORD, ZERO, POSITIVE };
    uint64_t kind = ailig_module_main(111, word, depth);
    if (!kind || kind > POSITIVE) return 0;
    if (p->used == p->capacity) {
        size_t cap = ailig_module_main(183, p->used, CJ_MAX_NODES);
        if (cap <= p->used || cap > CJ_MAX_NODES) { p->limit = 1; return 0; }
        struct cj *next = ailig_temp_resize(p->nodes,p->capacity*sizeof(*next),cap*sizeof(*next));
        if (!next) { p->limit = 1; return 0; }
        p->nodes = next;
        p->capacity = cap;
    }
    size_t index = p->used, begin = p->pos;
    struct cj *v=cj_at(p,index);
    if (!v) return 0;
    ++p->used;
    *f = (struct cj_frame){.index=index};
    *v = (struct cj){.raw=p->src + begin};
    const char *text = NULL;
    if (kind == OBJECT || kind == ARRAY) {
        ailig_cell_write(&f->control,kind == OBJECT ? 9 : 2);
        ++p->pos;
    } else if (kind == STRING || kind == POSITIVE) {
        int quoted = kind == STRING;
        ++p->pos;
        if (quoted) text = p->strings + p->pos;
        while (p->pos < p->size) {
            uint64_t step = ailig_module_main(quoted ? 119 : 127,
                (unsigned char)p->src[p->pos], p->pos - begin - quoted);
            if (!step) break;
            if (step != 1) return 0;
            ++p->pos;
        }
        if (quoted) {
            if (!cj_take(p, '"')) return 0;
            p->strings[p->pos-1] = 0;
        }
    } else {
        size_t width = kind == ZERO ? 1 : kind == FALSE_WORD ? 5 : 4;
        if (width > left) return 0;
        if (kind == NIL) p->has_null = 1;
        p->pos += width;
    }
    v->text = text;
    return 1;
}

/* Zero terminates both printable-ASCII keys. Only equal nonzero bytes
   permit another read. */
static int cj_before(const char *a, const char *b) {
    for (;;) {
        uint64_t order = ailig_module_main(151, (unsigned char)*a, (unsigned char)*b);
        if (order != 2) return order == 1;
        ++a;
        ++b;
    }
}

static int cj_parse(struct cj_parser *p, unsigned depth) {
    /* Keep indices, never pointers into the reallocatable node array. */
    struct cj_frame frames[33];
    if (depth || !cj_start(p, 0, frames)) return 0;
    for (;;) {
        struct cj_frame *f = frames + depth;
        uint64_t control=ailig_cell_read(&f->control,0);
        if (control&7) {
            enum { CLOSE = 1, KEY, VALUE, COMMA, COLON };
            if (p->pos == p->size) return 0;
            unsigned char c = p->src[p->pos];
            /* AILIG returns the next packed frame and the action byte. */
            uint64_t step=ailig_module_main(559,c,control);
            unsigned action=step&255;
            if (!action) return 0;
            control=step>>8;
            ailig_cell_write(&f->control,control);
            if (action == KEY || action == VALUE) {
                uint64_t child = ailig_module_main(159, depth, 1);
                if (child >= 33 || child != depth + 1) return 0;
                depth = (unsigned)child;
                if (!cj_start(p, depth, frames + depth)) return 0;
                continue;
            }
            if (action == COMMA || action == COLON) {
                ++p->pos;
                continue;
            }
            if (action != CLOSE) return 0;
            ++p->pos;
        }
        size_t index=ailig_cell_read(&f->index,0);
        struct cj *v=cj_at(p,index);
        if (!v) return 0;
        uint64_t bytes = ailig_module_main(175, v->raw - p->src, p->pos);
        uint64_t span = ailig_module_main(175,index,p->used);
        if (!bytes || bytes > p->pos || !span || span > p->used) return 0;
        ailig_cell32_write(&v->bytes,(uint32_t)bytes);
        ailig_cell32_write(&v->span,(uint32_t)span);
        ailig_cell32_write(&v->count,(uint32_t)(control>>8));
        uint64_t parent = ailig_module_main(159, depth, 0);
        if (!depth) return parent == UINT64_MAX;
        if (parent != depth - 1) return 0;
        depth = (unsigned)parent;
        struct cj_frame *outer = frames + depth;
        if ((ailig_cell_read(&outer->control,0)&7)==7) {
            if (!v->text || (outer->prev && !cj_before(outer->prev, v->text))) return 0;
            outer->prev = v->text;
        }
    }
}

/* The parser guarantees strictly ordered keys. A lookup can stop at
   the first greater key. Schema mode instead consumes a space-separated
   list of nonempty field names in lockstep with the object. */
enum { CJ_SCHEMA = 191, CJ_LOOKUP = 199, CJ_STRIDE = 207 };

static node cj_fields(node v, const char *expected, unsigned mode) {
    if (!v || *v->raw != '{' || !cj_span(v)) return NULL;
    node k = v + 1, end = cj_end(v);
    for (size_t i = 0; i < cj_count(v); ++i) {
        if (end - k < 2 || !k->text) return NULL;
        const char *actual = k->text;
        if (mode == CJ_SCHEMA && (!*actual || !*expected)) return NULL;
        const char *start = expected;
        uint64_t event;
        for (;;) {
            event = ailig_module_main(mode, (unsigned char)*actual, (unsigned char)*expected);
            if (event != 2) break;
            ++actual;
            ++expected;
        }
        if (mode == CJ_LOOKUP && event == 1) return k + 1;
        if (mode == CJ_SCHEMA && event == 1) {
            return i + 1 == cj_count(v) && cj_span(k+1) == (size_t)(end - k - 1) ? v : NULL;
        }
        if (event != 3) return NULL;
        if (mode == CJ_SCHEMA) ++expected;
        else expected = start;
        size_t step = ailig_module_main(CJ_STRIDE, cj_span(k+1), end - k);
        if (!step || step > (size_t)(end - k)) return NULL;
        k += step;
    }
    return mode == CJ_SCHEMA && !cj_count(v) && !*expected && k == end ? v : NULL;
}

static int shape(node v, const char *keys) {
    return cj_fields(v, keys, CJ_SCHEMA) != NULL;
}

static node member(node v, const char *name) {
    return cj_fields(v, name, CJ_LOOKUP);
}

static const char *str_field(node v, const char *name) {
    node field = member(v, name);
    return field && field->text ? field->text : "";
}

static int array_node(node v) { return v && *v->raw == '['; }
static int empty_array(node v) { return array_node(v) && !cj_count(v); }
static int identifier(const char *s) {
    if (!*s) return 0;
    for (size_t i = 0; s[i]; ++i)
        if (ailig_module_main(143, (unsigned char)s[i], i) != 1) return 0;
    return 1;
}

static int identity(node v, const char *field, const char *schema) {
    node hash = member(v, field), ro = member(v, "read_only");
    if (!hash || !hash->text || cj_bytes(hash) != 66 || !ro || *ro->raw != 't' ||
        strcmp(str_field(v, "schema"), schema) || hash == v + 2) return 0;
    /* All four hash fields follow at least one member in canonical order. */
    size_t prefix = (size_t)((hash - 1)->raw - v->raw) - 1;
    const char *tail = hash->raw + cj_bytes(hash);
    size_t suffix = (size_t)(v->raw + cj_bytes(v) - tail);
    char digest[65];
    sha256_parts(v->raw,prefix,tail,suffix,digest);
    return !strcmp(digest, hash->text);
}

enum { T_BOOL = 1, T_U32, T_U64 };
struct cir_check {
    size_t params_capacity;
    const char *hash[4];
    struct scope *signatures;
    struct records *functions, *blocks;
    struct scope *locals, *parameters;
    struct parameter *params;
    node root;
    int limit;
};

/* The parser stores unescaped printable ASCII. Reject oversized words
   before packing so no suffix can alias a supported descriptor. */
static uint64_t cir_word(const char *s, size_t length) {
    uint64_t word = 0;
    for (size_t i = 0; i < length; ++i)
        word |= (uint64_t)(unsigned char)s[i] << (8*i);
    return word;
}

static unsigned primitive_type(node v) {
    if (!shape(v, "kind name")) return 0;
    const char *kind = str_field(v, "kind"), *name = str_field(v, "name");
    size_t n = strlen(name);
    if (strlen(kind) != 9 || n > 8) return 0;
    uint64_t tag = ailig_declaration_body(38, cir_word(kind,8), (unsigned char)kind[8],
                                         0, cir_word(name,n));
    return tag <= T_U64 ? (unsigned)tag : 0;
}

static unsigned port_type(const struct cir_check *c, node v) {
    const char *id = str_field(v, "type_sha256");
    if (strlen(id) != 64) return 0;
    /* Each registered descriptor has passed identity(). Cursor = 8*tag + chunk. */
    uint64_t cursor = 8;
    while (cursor >= 8 && cursor < 32) {
        const char *hash = c->hash[cursor >> 3];
        size_t offset = (cursor & 7) * 8;
        uint64_t next = ailig_declaration_body(39, cir_word(id + offset,8),
            hash ? cir_word(hash + offset,8) : 0, cursor, hash != NULL);
        if (next <= T_U64) return (unsigned)next;
        if (next <= cursor) return 0;
        cursor = next;
    }
    return 0;
}

/* The same semantic events drive validation and AMD64 lowering. */
static uint64_t cir_label(const char *name) {
    size_t n = strlen(name);
    return n <= 8 ? cir_word(name,n) : 0;
}

static unsigned cir_operation(const char *op) {
    size_t n = strlen(op);
    return (unsigned)ailig_declaration_body(46, n == 9 ? cir_word(op,8) : 0,
        n == 9 ? (unsigned char)op[8] : 0, n >= 6 ? cir_word(op,6) : 0, 0);
}

static unsigned cir_terminator(const char *kind) {
    return (unsigned)ailig_declaration_body(48,cir_label(kind),0,0,0);
}

static int check_types(struct cir_check *c, node types) {
    if (!array_node(types)) return 0;
    const char *prev = "";
    for (node t = types + 1; t < cj_end(types); t = cj_next(t,cj_end(types))) {
        if (!shape(t,"profile read_only schema type type_sha256") ||
            !identity(t,"type_sha256","ailig.language-type-descriptor/0.3")) return 0;
        const char *hash = str_field(t,"type_sha256");
        node type = member(t,"type");
        uint64_t kind = ailig_declaration_body(50,primitive_type(type),cj_before(prev,hash),
            !strcmp(str_field(t,"profile"),"pure"),0);
        if (!kind || kind > 4) return 0;
        prev = hash;
        if (kind <= T_U64) { c->hash[kind] = hash; continue; }
        if (!shape(type,"abi effects kind parameters result") ||
            !ailig_declaration_body(40,cir_label(str_field(type,"abi")),
                cir_label(str_field(type,"kind")),empty_array(member(type,"effects")),
                primitive_type(member(type,"result")))) return 0;
        node args = member(type,"parameters");
        if (!array_node(args)) return 0;
        for (node a = args + 1; a < cj_end(args); a = cj_next(a,cj_end(args)))
            if (!primitive_type(a)) return 0;
        if (scope_put(c->signatures,hash,64,type - c->root) != 1) return 0;
    }
    return 1;
}

static int declare_ports(struct cir_check *c, struct records *table, const char *name,
                         node args, unsigned result, int signature) {
    if (!array_node(args) || !ailig_declaration_body(42,table->params_used,cj_count(args),0,0)) return 0;
    if (cj_count(args)>c->params_capacity) {
        struct parameter *p = ailig_temp_resize(c->params,c->params_capacity*sizeof(*p),
                                                cj_count(args)*sizeof(*p));
        if (!p) { c->limit = 1; return 0; }
        c->params = p;
        c->params_capacity=cj_count(args);
    }
    const char *prev = "";
    size_t i = 0;
    for (node a = args + 1; a < cj_end(args); a = cj_next(a,cj_end(args))) {
        unsigned type = signature ? primitive_type(a) : port_type(c,a);
        const char *key = signature ? NULL : str_field(a,"name");
        if (type > T_U64 || !ailig_declaration_body(41,type,c->hash[type] != NULL,
            signature || (shape(a,"name type_sha256") && identifier(key)),
            signature || cj_before(prev,key))) return 0;
        if (!signature) prev = key;
        struct parameter *param=&c->params[i++];
        *param=(struct parameter){0};
        ailig_cell_write(&param->type,type);
    }
    int rc = records_put(table,name,strlen(name),result,c->params,cj_count(args));
    if (rc < 0) c->limit = 1;
    return rc == 1;
}

static int check_interface(struct cir_check *c, node api, node entries) {
    if (!shape(api,"functions module module_sha256 profile read_only schema types") ||
        !identity(api,"module_sha256","ailig.typed-module-interface/0.3") ||
        !identifier(str_field(api,"module")) || strcmp(str_field(api,"profile"),"pure") ||
        !check_types(c,member(api,"types")) || !array_node(entries) || !cj_count(entries)) return 0;
    node functions = member(api,"functions");
    if (!array_node(functions)) return 0;
    node entry = entries + 1;
    const char *prev = "";
    size_t used = 0;
    for (node f = functions + 1; f < cj_end(functions); f = cj_next(f,cj_end(functions))) {
        if (!shape(f,"export name type_sha256")) return 0;
        const char *name = str_field(f,"name"), *key = str_field(f,"type_sha256");
        char flag = *member(f,"export")->raw;
        int selected = entry < cj_end(entries) && entry->text && !strcmp(entry->text,name);
        uint64_t action = ailig_declaration_body(43,flag,selected,
            identifier(name) && cj_before(prev,name),0);
        if (!action) return 0;
        prev = name;
        if (action == 2) entry = cj_next(entry,cj_end(entries));
        if (strlen(key) != 64 || !c->signatures->used) return 0;
        struct slot *slot = find(c->signatures,key,64);
        if (!slot) return 0;
        /* Node indexes fit in 32 bits. Mark referenced function descriptors. */
        uint64_t marked=ailig_cell_read(&slot->value,0);
        node type=c->root+(uint32_t)marked;
        if (!(marked>>32)) {
            ++used;
            ailig_cell_write(&slot->value,marked|(UINT64_C(1)<<32));
        }
        unsigned result = primitive_type(member(type,"result"));
        if (!c->hash[result] || !declare_ports(c,c->functions,name,member(type,"parameters"),result,1))
            return 0;
    }
    return entry == cj_end(entries) && used == c->signatures->used;
}

static uint64_t cir_binding(struct scope *locals, struct scope *params, const char *s) {
    size_t n = strlen(s);
    if (n < 6) return UINT64_MAX;
    uint64_t mode = ailig_declaration_body(45,cir_word(s+n-6,6),cir_word(s,6),n,0);
    uint64_t value = mode & 1 ? scope_get(locals,s,n-6) : UINT64_MAX;
    if (value == UINT64_MAX && (mode & 2)) value = scope_get(params,s+6,n-6);
    return value;
}

static unsigned source_type(struct cir_check *c, node ref, int port) {
    if (!shape(ref,port ? "name source type_sha256" : "source type_sha256")) return 0;
    const char *s = str_field(ref,"source");
    uint64_t type = cir_binding(c->locals,c->parameters,s);
    return type == port_type(c,ref) ? (unsigned)type : 0;
}

static int cir_literal(node v, unsigned type, uint64_t *value) {
    if (!v || !cj_bytes(v)) return 0;
    uint64_t number = 0;
    for (size_t i = 0; i < cj_bytes(v); ++i) {
        unsigned char byte = v->raw[i];
        if (!ailig_declaration_body(47,type,byte,number,0)) return 0;
        if (type == T_BOOL) { number = byte == 't'; break; }
        number = ailig_declaration_body(49,number,byte,0,0);
    }
    if (value) *value = number;
    return 1;
}

/* Pack the three ASCII components without truncation. AILIG event 37
   validates the input and output types and returns the instruction bytes.
   Zero rejects the CIR. One is valid CIR outside this backend's subset. */
static uint64_t scalar_operation(const char *op, unsigned a, unsigned b, unsigned out) {
    uint64_t parts[3] = {0}, signature = 100*a + 10*b + out;
    unsigned part = 0, length = 0;
    for (; *op; ++op) {
        if (*op == '.') {
            if (!length || ++part > 2) return 0;
            length = 0;
        } else {
            uint64_t byte = (unsigned char)*op;
            if (length < 8) parts[part] |= byte << (8*length);
            else if (part == 2 && length < 10) signature |= byte << (16 + 8*(length-8));
            else return 0;
            ++length;
        }
    }
    if (!length || !part) return 0;
    return ailig_declaration_body(37,parts[0],parts[2],parts[1],signature);
}

static int check_args(struct cir_check *c, node args, struct records *table,
                      const char *from, const char *to, unsigned result) {
    uint64_t id = scope_get(table->ids,to,strlen(to));
    if (id == UINT64_MAX || !array_node(args)) return 0;
    struct signature_view sig=signature_at(&table->items[id]);
    if (!ailig_declaration_body(44,cj_count(args),sig.count,result,sig.result)) return 0;
    size_t i = 0;
    for (node a = args + 1; a < cj_end(args); a = cj_next(a,cj_end(args)), ++i) {
        if (result) {
            char port[32];
            render(port,sizeof(port),"arg%04u",(unsigned)i);
            if (strcmp(str_field(a,"name"),port)) return 0;
        }
        if (source_type(c,a,result != 0) != parameter_type(&table->params[sig.first+i])) return 0;
    }
    int rc = records_edge(table,from,strlen(from),to,strlen(to));
    if (rc == -2) c->limit = 1;
    return rc == 0;
}

static int check_op(struct cir_check *c, node v, const char *fn) {
    const char *op = str_field(v,"op"), *id = str_field(v,"id");
    unsigned operation = cir_operation(op);
    int call = operation == 1;
    if (!shape(v,call ? "callee effects id inputs op outputs" : "effects id inputs op outputs") ||
        !identifier(id) || !empty_array(member(v,"effects"))) return 0;
    node in = member(v,"inputs"), outputs = member(v,"outputs");
    if (!array_node(in) || !array_node(outputs) || cj_count(outputs) != 1) return 0;
    node output = outputs + 1;
    unsigned out = port_type(c,output);
    if (!out || !shape(output,"name type_sha256") || strcmp(str_field(output,"name"),"value")) return 0;
    if (call) {
        if (!check_args(c,in,c->functions,fn,str_field(v,"callee"),out)) return 0;
    } else if (operation == 2) {
        const char *kind = out == T_BOOL ? "bool" : out == T_U32 ? "u32" : "u64";
        if (strcmp(op+6,kind) || cj_count(in) != 1 || !shape(in+1,"literal name type_sha256") ||
            strcmp(str_field(in+1,"name"),"literal") || port_type(c,in+1) != out ||
            !cir_literal(member(in+1,"literal"),out,NULL)) return 0;
    } else {
        if (!cj_count(in) || cj_count(in) > 2) return 0;
        node first = in + 1;
        unsigned a = source_type(c,first,1), b = 0;
        if (!a || strcmp(str_field(first,"name"),cj_count(in) == 1 ? "value" : "left")) return 0;
        if (cj_count(in) == 2) {
            node second = cj_end(first);
            b = source_type(c,second,1);
            if (!b || strcmp(str_field(second,"name"),"right")) return 0;
        }
        if (!scalar_operation(op,a,b,out)) return 0;
    }
    if (!strcmp(id,"param") && scope_get(c->parameters,"value",5) != UINT64_MAX) return 0;
    return scope_put(c->locals,id,strlen(id),out) == 1;
}

static int check_block(struct cir_check *c, node v, const char *fn, unsigned result) {
    node params = member(v,"parameters"), ops = member(v,"operations"), term = member(v,"terminator");
    if (!array_node(ops)) return 0;
    for (node p = params + 1; p < cj_end(params); p = cj_next(p,cj_end(params))) {
        const char *key = str_field(p,"name");
        if (scope_put(c->parameters,key,strlen(key),port_type(c,p)) != 1) return 0;
    }
    for (node op = ops + 1; op < cj_end(ops); op = cj_next(op,cj_end(ops)))
        if (!check_op(c,op,fn)) return 0;
    const char *name = str_field(v,"name"), *kind = str_field(term,"kind");
    unsigned action = cir_terminator(kind);
    if (action == 1)
        return shape(term,"kind value") && source_type(c,member(term,"value"),0) == result;
    if (action == 2)
        return shape(term,"arguments kind target") &&
               check_args(c,member(term,"arguments"),c->blocks,name,str_field(term,"target"),0);
    if (action != 3 ||
        !shape(term,"condition false_arguments false_target kind true_arguments true_target") ||
        source_type(c,member(term,"condition"),0) != T_BOOL) return 0;
    const char *yes = str_field(term,"true_target"), *no = str_field(term,"false_target");
    return strcmp(yes,no) && check_args(c,member(term,"true_arguments"),c->blocks,name,yes,0) &&
           check_args(c,member(term,"false_arguments"),c->blocks,name,no,0);
}

static int check_body(struct cir_check *c, node body, node api, size_t index) {
    if (!shape(body,"blocks body_sha256 entry_block function interface read_only schema") ||
        !identity(body,"body_sha256","ailig.structured-function-body/0.3")) return 0;
    node copy = member(body,"interface"), blocks = member(body,"blocks");
    const char *fn = str_field(body,"function"), *entry = str_field(body,"entry_block");
    if (cj_bytes(copy) != cj_bytes(api) || memcmp(copy->raw,api->raw,cj_bytes(api)) ||
        scope_get(c->functions->ids,fn,strlen(fn)) != index || !array_node(blocks)) return 0;
    const char *prev = "";
    for (node b = blocks + 1; b < cj_end(blocks); b = cj_next(b,cj_end(blocks))) {
        const char *name = str_field(b,"name");
        if (!shape(b,"name operations parameters terminator") || !identifier(name) ||
            !cj_before(prev,name) || !declare_ports(c,c->blocks,name,member(b,"parameters"),0,0))
            return 0;
        prev = name;
    }
    size_t length = strlen(entry);
    uint64_t id = scope_get(c->blocks->ids,entry,length);
    if (id == UINT64_MAX) return 0;
    struct signature_view sig=signature_at(&c->functions->items[index]), head=signature_at(&c->blocks->items[id]);
    if (!ailig_declaration_body(44,sig.count,head.count,0,0)) return 0;
    for (size_t j = 0; j < sig.count; ++j)
        if (parameter_type(&c->functions->params[sig.first+j]) != parameter_type(&c->blocks->params[head.first+j])) return 0;
    for (node b = blocks + 1; b < cj_end(blocks); b = cj_next(b,cj_end(blocks))) {
        c->locals = scope_new();
        c->parameters = scope_new();
        if (!c->locals || !c->parameters) c->limit = 1;
        int ok = !c->limit && check_block(c,b,fn,sig.result);
        scope_free(c->locals);
        scope_free(c->parameters);
        if (!ok) return 0;
    }
    int status = records_walk(c->blocks,&entry,&length,1);
    if (status == -2) c->limit = 1;
    return status == 0;
}

static int check_linked(struct cir_check *c) {
    node root = c->root;
    if (!shape(root,"bodies entrypoints interface linked_sha256 read_only schema") ||
        !identity(root,"linked_sha256","ailig.structured-linked-module/0.3")) return 0;
    node api = member(root,"interface"), bodies = member(root,"bodies");
    if (!check_interface(c,api,member(root,"entrypoints")) || !array_node(bodies) ||
        cj_count(bodies) != records_count(c->functions)) return 0;
    size_t i = 0;
    for (node body = bodies + 1; body < cj_end(bodies); body = cj_next(body,cj_end(bodies))) {
        c->blocks = records_new();
        if (!c->blocks) { c->limit = 1; return 0; }
        int ok = check_body(c,body,api,i++);
        records_free(c->blocks);
        if (!ok) return 0;
    }
    int status = records_walk(c->functions,NULL,NULL,0);
    if (status == -2) c->limit = 1;
    return status == 0;
}

#include "amd64.inc"
#include "memory.inc"

/* Zero is valid, -1 is malformed or unsupported, -2 is a resource limit. */
int layout_process_cir(const char *data, size_t length, struct layout_output *assembly) {
    if (!output_ready(assembly)) return -1;
    if (!data || !length) return -1;
    if (length > CIR_LIMIT) return -2;
    struct cj_parser p = {.src=data, .size=length, .strings=ailig_temp_resize(NULL,0,length)};
    if (!p.strings) return -2;
    memcpy(p.strings,data,length);
    int status = -1;
    if (cj_parse(&p,0) && p.pos == length) {
        if (!strcmp(str_field(p.nodes,"schema"),"ailig.structured-memory-module/0.4")) {
            status=freestanding_process(0,data,length,p.nodes,assembly);
            goto finished;
        }
        if (!strcmp(str_field(member(p.nodes,"interface"),"profile"),"freestanding")) {
            status=freestanding_process(1,data,length,p.nodes,assembly);
            goto finished;
        }
        if (p.has_null) goto finished;
        struct cir_check c = {.root=p.nodes,
                              .signatures=scope_new(), .functions=records_new()};
        if (!c.signatures || !c.functions) c.limit = 1;
        if (!c.limit && check_linked(&c)) status = assembly ? assembly_amd64(&c,assembly) : 0;
        if (c.limit) status = -2;
        temp_release(c.params,c.params_capacity*sizeof(*c.params));
        scope_free(c.signatures);
        records_free(c.functions);
    }
finished:
    temp_release(p.nodes,p.capacity*sizeof(*p.nodes));
    temp_release(p.strings,length);
    return p.limit ? -2 : status;
}


int layout_check_cir(const char *data, size_t length) {
    return layout_process_cir(data,length,NULL);
}
