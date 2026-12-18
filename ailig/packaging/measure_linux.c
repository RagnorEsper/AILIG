// Run one command from a small parent so Python's RSS does not pollute wait4.
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static long long ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t)) exit(125);
    return t.tv_sec * 1000000000LL + t.tv_nsec;
}

int main(int argc, char **argv) {
    if (argc < 2) return 125;
    long long start = ns();
    pid_t child = fork();
    if (child < 0) return 125;
    if (!child) {
        execv(argv[1], argv + 1);
        _exit(127);
    }
    struct rusage usage;
    int status;
    while (wait4(child, &status, 0, &usage) < 0)
        if (errno != EINTR) return 125;
    if (!WIFEXITED(status)) return 125;
    long long cpu = (usage.ru_utime.tv_sec + usage.ru_stime.tv_sec) * 1000000LL
                  + usage.ru_utime.tv_usec + usage.ru_stime.tv_usec;
    fprintf(stderr, "{\"wall_ns\":%lld,\"cpu_us\":%lld,\"peak_rss_kib\":%ld}\n",
           ns() - start, cpu, usage.ru_maxrss);
    return WEXITSTATUS(status);
}
