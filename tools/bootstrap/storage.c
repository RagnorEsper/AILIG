/* Linux x86-64 host for the AILIG byte scanner. No input is executed. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern uint64_t ailig_lexeme_scan(uint64_t byte, uint64_t pos, uint64_t state);

enum { LIMIT = 1024 * 1024 };
struct token { uint32_t line, event, offset, length; };
_Static_assert(sizeof(struct token) == 16, "unexpected token layout");

struct arena {
    unsigned char *source;
    struct token *tokens;
    size_t used, capacity;
};

static int append(struct arena *a, struct token token) {
    if (a->used == a->capacity) {
        if (a->capacity >= LIMIT) return 2;
        size_t next = a->capacity ? 2 * a->capacity : 256;
        void *p = realloc(a->tokens, next * sizeof(struct token));
        if (!p) return 2;
        a->tokens = p;
        a->capacity = next;
    }
    a->tokens[a->used++] = token;
    return 0;
}

static int scan(struct arena *a, size_t begin, size_t end, uint32_t line, int header) {
    size_t start = begin, pos = begin;
    uint64_t state = header ? 120 : 0;
    for (size_t remaining = 2 * (end - begin) + 2; remaining; --remaining) {
        uint64_t byte = pos == end ? 256 : a->source[pos];
        uint64_t out = ailig_lexeme_scan(byte, pos - begin, state);
        if ((out >> 16) != pos - begin) return 2;
        unsigned event = (out >> 8) & 255;
        state = out & 255;
        if (state > 98 && state != 104 && !(state >= 110 && state <= 115)
                && !(state >= 120 && state <= 129)) {
            fprintf(stderr, "line %u byte %zu scanner %u\n", line, pos, (unsigned)state);
            return 1;
        }
        if (event == 5) return 0;
        if (event) {
            pos += event == 3 || event == 4 || event == 6;
            if (pos > end || pos <= start || event > 7) return 2;
            if (append(a, (struct token){line, event, start, pos - start})) return 2;
            start = pos;
        } else {
            if (pos == end) return 2;
            ++pos;
            if (!state) start = pos;
        }
    }
    return 2;
}

static int space(unsigned char c) {
    return c == ' ' || (c >= 9 && c <= 13);
}

extern int layout_validate_tokens(const unsigned char *, uint32_t,
                                  const unsigned char *, uint32_t, char **);
extern void layout_cir_free(char *);
extern int layout_process_cir(const char *, size_t, char **);

static int write_assembly(const char *data, size_t length) {
    char *text = NULL;
    int rc = layout_process_cir(data, length, &text);
    if (rc == -2) return 2;
    if (rc) { fputs("invalid CIR or unsupported bootstrap ABI/operation\n", stderr); return 1; }
    int failed = fputs(text, stdout) == EOF || fflush(stdout);
    free(text);
    return failed ? 2 : 0;
}

static int process_cir_file(FILE *in, int assembly) {
    size_t capacity = 4096, used = 0;
    const size_t limit = 64 * 1024 * 1024;
    char *data = malloc(capacity);
    if (!data) return 2;
    int status = 2;
    for (;;) {
        used += fread(data + used, 1, capacity - used, in);
        if (ferror(in) || used > limit) break;
        if (feof(in)) {
            if (assembly) { status = write_assembly(data, used); break; }
            int result = layout_process_cir(data, used, NULL);
            if (result != -2 && puts(result ? "invalid" : "ok") != EOF && !fflush(stdout))
                status = result != 0;
            break;
        }
        capacity = capacity < limit ? capacity * 2 : limit + 1;
        char *p = realloc(data, capacity);
        if (!p) break;
        data = p;
    }
    free(data);
    return status;
}

static int validate(const struct arena *a, uint32_t size, int emit_cir) {
    char *cir = NULL;
    int result = layout_validate_tokens(a->source, size, (const unsigned char *)a->tokens,
                                        a->used, emit_cir ? &cir : NULL);
    if (result == -2) return 2;
    const char *message = result == 0 ? "ok" : result == 3 ? "cycle" :
                          result == 4 ? "unreachable" : "invalid";
    if (emit_cir) {
        if (result) { fprintf(stderr, "%s\n", message); return 1; }
        int rc = emit_cir == 4 ? write_assembly(cir, strlen(cir)) :
                 (fputs(cir, stdout) == EOF || fflush(stdout) ? 2 : 0);
        layout_cir_free(cir);
        return rc;
    }
    if (puts(message) == EOF || fflush(stdout)) return 2;
    return result != 0;
}

static int process(struct arena *a, FILE *in, int check) {
    size_t n = fread(a->source, 1, LIMIT + 1, in);
    if (ferror(in)) return 2;
    if (n > LIMIT) {
        fputs("source exceeds 1 MiB\n", stderr);
        return 2;
    }
    if (check && ((n >= 16 && !memcmp(a->source,"ailig memory 0.4",16)) ||
                  (n >= 9 && !memcmp(a->source,"ailig 0.4",9)))) {
        extern int layout_freestanding_source(const char *, size_t, char **);
        char *cir = NULL;
        int status = layout_freestanding_source((const char *)a->source,n,check==1 ? NULL : &cir);
        if (status == -2) return 2;
        if (check == 1) {
            if (puts(status ? "invalid" : "ok") == EOF || fflush(stdout)) return 2;
            return status != 0;
        }
        if (status) { fputs("invalid freestanding source\n",stderr); return 1; }
        int result = check==4 ? write_assembly(cir,strlen(cir)) :
                     (fputs(cir,stdout)==EOF || fflush(stdout) ? 2 : 0);
        free(cir);
        return result;
    }
    uint32_t line = 0;
    for (size_t cursor = 0; cursor < n;) {
        size_t begin = cursor;
        ++line;
        while (cursor < n && a->source[cursor] != '\n') ++cursor;
        size_t end = cursor++;
        while (begin < end && space(a->source[begin])) ++begin;
        while (end > begin && space(a->source[end-1])) --end;
        if (begin == end || a->source[begin] == '#') continue;
        int result = scan(a, begin, end, line, a->used == 0);
        if (result) return result;
    }
    if (!a->used) return 1;
    uint32_t header[] = {n, a->used};
    if (check) return validate(a, n, check == 1 ? 0 : check);
    if (fwrite("AILTOK01", 1, 8, stdout) != 8 ||
        fwrite(header, sizeof(header), 1, stdout) != 1 ||
        fwrite(a->source, 1, n, stdout) != n ||
        fwrite(a->tokens, sizeof(struct token), a->used, stdout) != a->used ||
        fflush(stdout)) return 2;
    return 0;
}

extern uint64_t ailig_module_main(uint64_t, uint64_t, uint64_t);

/* Pass two little-endian words to the bootstrap command recognizer.
   Unrecognized options retain the original input-path semantics. */
static int command(const char *arg) {
    uint64_t words[2] = {0};
    for (size_t i = 0; arg[i]; ++i) {
        if (i == 16) return 0;
        words[i / 8] |= (uint64_t)(unsigned char)arg[i] << (8 * (i % 8));
    }
    uint64_t result = ailig_module_main(7, words[0], words[1]);
    return result <= 5 ? (int)result : -1;
}

int main(int argc, char **argv) {
    int check = argc > 1 ? command(argv[1]) : 0;
    if (check < 0) return 2;
    if (check) { ++argv; --argc; }
    if (argc > 2) return 2;
    FILE *in = argc == 2 && strcmp(argv[1], "-") ? fopen(argv[1], "rb") : stdin;
    if (!in) { perror("source"); return 2; }
    if (check == 3 || check == 5) {
        int rc = process_cir_file(in, check == 5);
        if (in != stdin) fclose(in);
        return rc;
    }
    struct arena a = {.source = malloc(LIMIT + 1)};
    int status = a.source ? process(&a, in, check) : 2;
    if (in != stdin) fclose(in);
    free(a.tokens);
    free(a.source);
    return status;
}
