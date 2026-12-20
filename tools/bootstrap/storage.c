/* Linux x86-64 host for the AILIG byte scanner. No input is executed. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

extern uint64_t ailig_lexeme_scan(uint64_t byte, uint64_t pos, uint64_t state);

extern uint64_t ailig_module_main(uint64_t, uint64_t, uint64_t);

enum { LIMIT = 1024 * 1024, MAX_CIR = 64 * LIMIT };
enum verdict { OK, INVALID, TOO_LARGE, CYCLE, UNREACHABLE, UNSUPPORTED, FREESTANDING, SCANNER };

#ifdef AILIG_NATIVE_HOST
extern int reader_write(int, const void *, size_t);
#else
static int reader_write(int fd, const void *data, size_t n) {
    FILE *out = fd == 2 ? stderr : stdout;
    return fwrite(data, 1, n, out) == n && !fflush(out) ? 0 : 2;
}
#endif

/* Action 71 returns up to eight little-endian ASCII chunks and a zero
   terminator. Stage the whole message before writing to either stream. */
static int report(uint64_t descriptor, unsigned mode) {
    uint64_t route = ailig_module_main(79, descriptor & 255, mode);
    if (route > 6 || (route & 3) == 3) return 2;
    int fd = (route & 4) ? 2 : 1;
    int status = (int)(route & 3);
    unsigned char bytes[64];
    size_t used = 0;
    for (unsigned i = 0; i <= 8; ++i) {
        uint64_t chunk = ailig_module_main(71, descriptor, i);
        if (!chunk) {
            if (!used || bytes[used-1] != '\n') return 2;
            return reader_write(fd, bytes, used) ? 2 : status;
        }
        if (chunk == UINT64_MAX || i == 8) return 2;
        while (chunk) {
            bytes[used++] = (unsigned char)chunk;
            chunk >>= 8;
        }
    }
    return 2;
}

#ifndef AILIG_NATIVE_HOST
/* module.main receives lengths only. The host retains the allocation and
   checks the returned extent before doing pointer arithmetic. */
static int read_buffer(FILE *in, unsigned char **out, size_t *length, int source) {
    size_t used = 0, limit = source ? LIMIT : MAX_CIR;
    for (;;) {
        uint64_t plan = ailig_module_main(source ? 15 : 23, used, 1);
        if (plan == UINT64_MAX && used == limit) {
            int extra = fgetc(in);
            if (extra != EOF || ferror(in)) {
                if (source && extra != EOF) return report(TOO_LARGE, 0);
                return 2;
            }
            break;
        }
        if (plan <= used || plan > limit) return 2;
        unsigned char *next = realloc(*out, (size_t)plan);
        if (!next) return 2;
        *out = next;
        size_t room = (size_t)plan - used;
        size_t n = fread(next + used, 1, room, in);
        if (ferror(in)) return 2;
        used += n;
        if (feof(in)) break;
        if (n != room) return 2;
    }
    *length = used;
    return 0;
}
#endif
struct token { uint32_t line, event, offset, length; };
_Static_assert(sizeof(struct token) == 16, "unexpected token layout");

struct arena {
    unsigned char *source;
    struct token *tokens;
    size_t used, capacity;
};

static int append(struct arena *a, struct token token) {
    if (a->used == a->capacity) {
        uint64_t next = ailig_module_main(31, a->used, 1);
        if (next <= a->used || next > LIMIT) return 2;
#ifdef AILIG_NATIVE_HOST
        if (!a->tokens) return 2;
#else
        void *p = realloc(a->tokens, next * sizeof(struct token));
        if (!p) return 2;
        a->tokens = p;
#endif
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
        enum { KEEP, RESET, EMIT, COMPLETE, DIAGNOSTIC };
        uint64_t step = ailig_module_main(63, out, end - begin);
        if (step == DIAGNOSTIC) {
            uint64_t location = SCANNER | ((uint64_t)line << 8) |
                                ((uint64_t)pos << 29) | (state << 50);
            return report(location, 0);
        }
        if (step == COMPLETE) return 0;
        size_t next = step >> 3;
        unsigned action = step & 7;
        if (action > EMIT || next > end - begin ||
            next < pos - begin || next > pos - begin + 1) return 2;
        pos = begin + next;
        if (action == EMIT) {
            if (pos <= start || !event || event > 7) return 2;
            if (append(a, (struct token){line, event, start, pos - start})) return 2;
        }
        if (action != KEEP) start = pos;
    }
    return 2;
}

/* The returned action is also the next line state. Only non-blank
   bytes extend the span, preserving interior spaces and physical offsets. */
static int source_lines(struct arena *a, size_t size) {
    enum { LEADING, FIRST, COMMENT, CONTENT, TRAILING, SKIP_LINE, SEND_LINE };
    uint64_t state = LEADING;
    size_t begin = 0, end = 0;
    uint32_t line = 1;
    for (size_t i = 0; i <= size; ++i) {
        uint64_t byte = i == size ? 256 : a->source[i];
        state = ailig_module_main(55, byte, state);
        switch (state) {
        case LEADING: case COMMENT: case TRAILING:
            break;
        case FIRST:
            begin = i;
            end = i + 1;
            break;
        case CONTENT:
            end = i + 1;
            break;
        case SEND_LINE: case SKIP_LINE:
            if (state == SEND_LINE) {
                if (begin >= end || end > i) return 2;
                int result = scan(a, begin, end, line, a->used == 0);
                if (result) return result;
            }
            state = LEADING;
            ++line;
            break;
        default:
            return 2;
        }
    }
    return 0;
}

extern int layout_validate_tokens(const unsigned char *, uint32_t,
                                  const unsigned char *, uint32_t, char **);
extern void layout_cir_free(char *);
extern int layout_process_cir(const char *, size_t, char **);

static int write_assembly(const char *data, size_t length) {
    char *text = NULL;
    int rc = layout_process_cir(data, length, &text);
    if (rc == -2) return 2;
    if (rc) return report(UNSUPPORTED, 5);
    int failed = reader_write(1, text, strlen(text));
    free(text);
    return failed ? 2 : 0;
}

static int process_cir(const unsigned char *data, size_t used, int assembly) {
    int status;
    if (assembly) status = write_assembly((const char *)data, used);
    else {
        int result = layout_process_cir((const char *)data, used, NULL);
        status = result == -2 ? 2 : report(result ? INVALID : OK, 3);
    }
    return status;
}

static int validate(const struct arena *a, uint32_t size, int emit_cir) {
    char *cir = NULL;
    int result = layout_validate_tokens(a->source, size, (const unsigned char *)a->tokens,
                                        a->used, emit_cir ? &cir : NULL);
    if (result == -2) return 2;
    enum verdict message = result == 0 ? OK : result == 3 ? CYCLE :
                           result == 4 ? UNREACHABLE : INVALID;
    if (emit_cir) {
        if (result) return report(message, emit_cir);
        int rc = emit_cir == 4 ? write_assembly(cir, strlen(cir)) :
                 (reader_write(1, cir, strlen(cir)) ? 2 : 0);
        layout_cir_free(cir);
        return rc;
    }
    return report(message, 1);
}

static int process(struct arena *a, size_t n, int check) {
    if (check && ((n >= 16 && !memcmp(a->source,"ailig memory 0.4",16)) ||
                  (n >= 9 && !memcmp(a->source,"ailig 0.4",9)))) {
        extern int layout_freestanding_source(const char *, size_t, char **);
        char *cir = NULL;
        int status = layout_freestanding_source((const char *)a->source,n,check==1 ? NULL : &cir);
        if (status == -2) return 2;
        if (check == 1) return report(status ? INVALID : OK, check);
        if (status) return report(FREESTANDING, check);
        int result = check==4 ? write_assembly(cir,strlen(cir)) :
                     (reader_write(1, cir, strlen(cir)) ? 2 : 0);
        free(cir);
        return result;
    }
    int result = source_lines(a, n);
    if (result) return result;
    if (!a->used) return 1;
    uint32_t header[] = {n, a->used};
    if (check) return validate(a, n, check == 1 ? 0 : check);
    if (reader_write(1, "AILTOK01", 8) || reader_write(1, header, sizeof(header)) ||
        reader_write(1, a->source, n) ||
        reader_write(1, a->tokens, sizeof(struct token) * a->used)) return 2;
    return 0;
}

#ifndef AILIG_NATIVE_HOST
/* Pass two little-endian words to the bootstrap command recognizer.
   Unrecognized options retain the original input-path semantics. */
static int reader_command(const char *arg) {
    uint64_t words[2] = {0};
    for (size_t i = 0; arg[i]; ++i) {
        if (i == 16) return 0;
        words[i / 8] |= (uint64_t)(unsigned char)arg[i] << (8 * (i % 8));
    }
    uint64_t result = ailig_module_main(7, words[0], words[1]);
    return result <= 5 ? (int)result : -1;
}

#endif

int reader_process(unsigned char *data, size_t n, int check, struct token *tokens) {
    if (check == 3 || check == 5)
        return n > MAX_CIR ? 2 : process_cir(data, n, check == 5);
    if (n > LIMIT) return report(TOO_LARGE, 0);
    struct arena a = {.source = data, .tokens = tokens};
    int status = process(&a, n, check);
#ifndef AILIG_NATIVE_HOST
    free(a.tokens);
#endif
    return status;
}

#ifndef AILIG_NATIVE_HOST
int main(int argc, char **argv) {
    int check = argc > 1 ? reader_command(argv[1]) : 0;
    if (check < 0) return 2;
    if (check) { ++argv; --argc; }
    if (argc > 2) return 2;
    FILE *in = argc == 2 && strcmp(argv[1], "-") ? fopen(argv[1], "rb") : stdin;
    if (!in) { perror("source"); return 2; }
    unsigned char *data = NULL;
    size_t n = 0;
    int status = read_buffer(in, &data, &n, check != 3 && check != 5);
    if (in != stdin) fclose(in);
    if (!status) status = reader_process(data, n, check, NULL);
    free(data);
    return status;
}
#endif
