#define _POSIX_C_SOURCE 200809L
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>

static _Alignas(8) _Atomic uint64_t cells[2];
static pthread_barrier_t phase;
static uint64_t result[2];
extern uint64_t ailig_task0(_Atomic uint64_t *, _Atomic uint64_t *, uint64_t);
extern uint64_t ailig_task1(_Atomic uint64_t *, _Atomic uint64_t *, uint64_t);
#ifndef TASK0_VALUE
#define TASK0_VALUE 1
#endif
#ifndef TASK1_VALUE
#define TASK1_VALUE 1
#endif
static const uint64_t arguments[] = {TASK0_VALUE, TASK1_VALUE};
enum { rounds = 2000 };

static void sync_phase(void) {
    int status = pthread_barrier_wait(&phase);
    if (status != 0 && status != PTHREAD_BARRIER_SERIAL_THREAD) abort();
}

static void *worker(void *arg) {
    unsigned id = *(unsigned *)arg;
    for (int i = 0; i < rounds; ++i) {
        sync_phase();
        result[id] = (id ? ailig_task1 : ailig_task0)(&cells[0], &cells[1], arguments[id]);
        sync_phase();
    }
    return NULL;
}

int main(void) {
    pthread_t threads[2];
    unsigned ids[] = {0, 1};
    if (pthread_barrier_init(&phase, NULL, 3)) return 1;
    for (int j = 0; j < 2; ++j)
        if (pthread_create(&threads[j], NULL, worker, &ids[j])) return 2;
    for (int i = 0; i < rounds; ++i) {
        atomic_store(&cells[0], 0);
        atomic_store(&cells[1], 0);
        sync_phase();
        sync_phase();
        if (atomic_load(&cells[0]) != arguments[0] ||
            atomic_load(&cells[1]) != arguments[1]) return 3;
        printf("%" PRIu64 " %" PRIu64 "\n", result[0], result[1]);
    }
    for (int j = 0; j < 2; ++j)
        if (pthread_join(threads[j], NULL)) return 4;
    return pthread_barrier_destroy(&phase);
}
