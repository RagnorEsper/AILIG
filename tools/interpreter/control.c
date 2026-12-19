#include <inttypes.h>
#include <stdio.h>
#include <string.h>

static int var(char c) { return c >= 'a' && c <= 'd'; }
static int term(char c, const int *env) {
    if (var(c)) return env[c-'a'];
    return c >= '0' && c <= '9' ? c-'0' : -2;
}
static int assign(const char *s, int *env) {
    size_t n = strlen(s);
    if ((n != 3 && n != 5) || !var(s[0]) || s[1] != '=') return 1;
    char op = n == 5 ? s[3] : '+';
    int a = term(s[2], env), b = n == 5 ? term(s[4], env) : 0;
    if (!strchr("+-*/", op) || a == -2 || b == -2) return 1;
    if (a < 0 || b < 0) return 2;
    if (op == '/' && b == 0) return 3;
    int v = op == '+' ? a+b : op == '-' ? a-b : op == '*' ? a*b : a/b;
    if (v < 0 || v > 4095) return 4;
    env[s[0]-'a'] = v;
    return 0;
}
int main(void) {
    int env[4] = {-1,-1,-1,-1};
    char line[16];
    while (fgets(line,sizeof line,stdin)) {
        line[strcspn(line,"\n")] = 0;
        uint64_t word = (uint64_t)assign(line,env) << 56;
        for (int i = 0; i < 4; i++) {
            if (env[i] < 0) continue;
            word |= UINT64_C(1) << (48+i);
            word |= (uint64_t)env[i] << (12*i);
        }
        printf("%" PRIu64 "\n",word);
    }
    return ferror(stdin);
}
