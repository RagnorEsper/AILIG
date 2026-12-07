#define _DEFAULT_SOURCE
#define _POSIX_C_SOURCE 200809L
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

static _Alignas(8) _Atomic uint64_t counter, published, consumed, payload;

extern uint64_t ailig_load_acquire(const _Atomic uint64_t *);
extern void ailig_store_release(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_fetch_add_seq_cst(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_fetch_sub_seq_cst(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_fetch_and_seq_cst(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_fetch_or_seq_cst(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_fetch_xor_seq_cst(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_fetch_mask_sequence(_Atomic uint64_t *, uint64_t);
extern void ailig_fence_seq_cst(void);
extern uint64_t ailig_load_relaxed(const _Atomic uint64_t *);
extern void ailig_store_relaxed(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_fetch_add_acq_rel(_Atomic uint64_t *, uint64_t);
extern void ailig_fence_release(void);
extern void ailig_fence_acquire(void);
extern void ailig_fence_acq_rel(void);
extern uint64_t ailig_load_seq_cst(const _Atomic uint64_t *);
extern void ailig_store_seq_cst(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_exchange_seq_cst(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_compare_exchange_seq_cst(_Atomic uint64_t *, uint64_t, uint64_t);
extern uint64_t ailig_cas_acq_rel(_Atomic uint64_t *, uint64_t, uint64_t);
extern uint64_t ailig_cas_sequence_acq_rel(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_cas_sequence(_Atomic uint64_t *, uint64_t);
extern uint64_t ailig_publish_pair_guarded(void *, void *, uint64_t);
extern uint64_t ailig_publish_pair(_Atomic uint64_t *, _Atomic uint64_t *, uint64_t);
extern uint64_t ailig_atomic_sequence(_Atomic uint64_t *, uint64_t);

enum { workers = 4, increments = 20000, rounds = 2000 };
static uint64_t results[workers][increments];

static void *increment(void *arg) {
    unsigned worker = *(const unsigned *)arg;
    for (unsigned i = 0; i < increments; ++i) {
        results[worker][i] = ailig_fetch_add_seq_cst(&counter, 1);
    }
    return NULL;
}

static void wait_for(const _Atomic uint64_t *cell, uint64_t value) {
    while (ailig_load_acquire(cell) != value) {
        sched_yield();
    }
}

static void *produce(void *unused) {
    (void)unused;
    for (uint64_t i = 1; i <= rounds; ++i) {
        wait_for(&consumed, i - 1);
        if (ailig_publish_pair(&payload, &published, i * 7) != i * 7) {
            abort();
        }
    }
    return NULL;
}

static void *consume(void *unused) {
    (void)unused;
    for (uint64_t i = 1; i <= rounds; ++i) {
        wait_for(&published, i * 7);
        if (atomic_load_explicit(&payload, memory_order_relaxed) != i * 7) {
            abort();
        }
        ailig_store_release(&consumed, i);
    }
    return NULL;
}

static pthread_barrier_t turn;
static _Alignas(8) _Atomic uint64_t cells[2];
static uint64_t observations[2][rounds];

static void synchronize(void) {
    int status = pthread_barrier_wait(&turn);
    if (status != 0 && status != PTHREAD_BARRIER_SERIAL_THREAD) {
        abort();
    }
}

struct store_buffering_role {
    unsigned worker;
    bool use_fence;
};

static void *store_then_load(void *arg) {
    const struct store_buffering_role *role = arg;
    unsigned worker = role->worker;
    for (unsigned i = 0; i < rounds; ++i) {
        atomic_store_explicit(&cells[worker], 0, memory_order_relaxed);
        synchronize();
        if (role->use_fence) {
            ailig_store_relaxed(&cells[worker], 1);
            ailig_fence_seq_cst();
            observations[worker][i] = ailig_load_relaxed(&cells[1 - worker]);
        } else {
            ailig_store_seq_cst(&cells[worker], 1);
            observations[worker][i] = ailig_load_seq_cst(&cells[1 - worker]);
        }
        synchronize();
    }
    return NULL;
}

static int check_sequential_consistency(bool use_fence) {
    pthread_t pair[2];
    struct store_buffering_role roles[2] = {
        { .worker = 0, .use_fence = use_fence },
        { .worker = 1, .use_fence = use_fence },
    };
    if (pthread_barrier_init(&turn, NULL, 2) != 0) {
        return EXIT_FAILURE;
    }
    if (pthread_create(&pair[0], NULL, store_then_load, &roles[0]) != 0 ||
        pthread_create(&pair[1], NULL, store_then_load, &roles[1]) != 0) {
        abort();
    }
    if (pthread_join(pair[0], NULL) != 0 || pthread_join(pair[1], NULL) != 0 ||
        pthread_barrier_destroy(&turn) != 0) {
        return EXIT_FAILURE;
    }
    for (unsigned i = 0; i < rounds; ++i) {
        uint64_t left = observations[0][i];
        uint64_t right = observations[1][i];
        if (left > 1 || right > 1 || (left == 0 && right == 0)) {
            return EXIT_FAILURE;
        }
    }
    return EXIT_SUCCESS;
}

static int check_address_guards(void) {
    _Atomic uint64_t *shared = mmap(NULL, 2 * sizeof(*shared), PROT_READ | PROT_WRITE,
                                  MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    if (shared == MAP_FAILED) {
        return EXIT_FAILURE;
    }
    atomic_init(&shared[0], 11);
    atomic_init(&shared[1], 22);
    void *misaligned = (unsigned char *)&shared[1] + 1;
    int result = EXIT_FAILURE;
    for (unsigned i = 0; i < 3; ++i) {
        pid_t pid = fork();
        if (pid == 0) {
            _Atomic uint64_t *first = i == 0 ? NULL : &shared[0];
            void *second = i == 1 ? NULL : i == 2 ? misaligned : &shared[1];
            ailig_publish_pair_guarded(first, second, 42);
            _exit(EXIT_SUCCESS);
        }
        int status;
        if (pid < 0 || waitpid(pid, &status, 0) != pid ||
            !WIFSIGNALED(status) || WTERMSIG(status) != SIGILL ||
            atomic_load_explicit(&shared[0], memory_order_relaxed) != 11 ||
            atomic_load_explicit(&shared[1], memory_order_relaxed) != 22) {
            goto cleanup;
        }
    }
    if (ailig_publish_pair_guarded(&shared[0], &shared[1], 42) == 42 &&
        atomic_load_explicit(&shared[0], memory_order_relaxed) == 42 &&
        atomic_load_explicit(&shared[1], memory_order_relaxed) == 42) {
        result = EXIT_SUCCESS;
    }
cleanup:
    if (munmap(shared, 2 * sizeof(*shared)) != 0) {
        return EXIT_FAILURE;
    }
    return result;
}

static _Alignas(8) _Atomic uint64_t mask;
static uint64_t prior_masks[workers];

static void *set_worker_bit(void *arg) {
    unsigned worker = *(const unsigned *)arg;
    synchronize();
    prior_masks[worker] = ailig_fetch_or_seq_cst(&mask, UINT64_C(1) << worker);
    return NULL;
}

static int check_fetch_masks(void) {
    pthread_t pair[workers];
    unsigned roles[workers];
    if (pthread_barrier_init(&turn, NULL, workers) != 0) {
        return EXIT_FAILURE;
    }
    unsigned seen_ranks = 0;
    for (unsigned i = 0; i < workers; ++i) {
        roles[i] = i;
        if (pthread_create(&pair[i], NULL, set_worker_bit, &roles[i]) != 0) {
            abort();
        }
    }
    for (unsigned i = 0; i < workers; ++i) {
        if (pthread_join(pair[i], NULL) != 0) {
            abort();
        }
        uint64_t prior = prior_masks[i];
        unsigned rank = (unsigned)__builtin_popcountll(prior);
        if (rank >= workers || (prior & (UINT64_C(1) << i)) || (seen_ranks & (1u << rank))) {
            return EXIT_FAILURE;
        }
        seen_ranks |= 1u << rank;
    }
    if (pthread_barrier_destroy(&turn) != 0) {
        return EXIT_FAILURE;
    }
    return ailig_load_seq_cst(&mask) == (UINT64_C(1) << workers) - 1 ? EXIT_SUCCESS : EXIT_FAILURE;
}

static _Alignas(8) _Atomic uint64_t cas_counter;
static uint64_t cas_observed[workers][rounds];

static void *race_compare_exchange(void *arg) {
    unsigned worker = *(const unsigned *)arg;
    for (uint64_t expected = 0; expected < rounds; ++expected) {
        synchronize();
        cas_observed[worker][expected] =
            ailig_cas_acq_rel(&cas_counter, expected, expected + 1);
    }
    return NULL;
}

static int check_compare_exchange_contention(void) {
    pthread_t threads[workers];
    unsigned roles[workers];
    if (pthread_barrier_init(&turn, NULL, workers) != 0) {
        return EXIT_FAILURE;
    }
    for (unsigned worker = 0; worker < workers; ++worker) {
        roles[worker] = worker;
        if (pthread_create(&threads[worker], NULL, race_compare_exchange, &roles[worker]) != 0) {
            abort();
        }
    }
    for (unsigned worker = 0; worker < workers; ++worker) {
        if (pthread_join(threads[worker], NULL) != 0) {
            abort();
        }
    }
    if (pthread_barrier_destroy(&turn) != 0 || ailig_load_acquire(&cas_counter) != rounds) {
        return EXIT_FAILURE;
    }
    for (uint64_t expected = 0; expected < rounds; ++expected) {
        unsigned winners = 0;
        for (unsigned worker = 0; worker < workers; ++worker) {
            uint64_t observed = cas_observed[worker][expected];
            if (observed == expected) {
                ++winners;
            } else if (observed != expected + 1) {
                return EXIT_FAILURE;
            }
        }
        if (winners != 1) {
            return EXIT_FAILURE;
        }
    }
    return EXIT_SUCCESS;
}

int main(void) {
    pthread_t threads[workers], producer, consumer;
    unsigned indices[workers];
    for (unsigned i = 0; i < workers; ++i) {
        indices[i] = i;
        if (pthread_create(&threads[i], NULL, increment, &indices[i]) != 0) {
            return EXIT_FAILURE;
        }
    }
    static unsigned char seen[workers * increments];
    const uint64_t count = workers * increments;
    for (unsigned i = 0; i < workers; ++i) {
        if (pthread_join(threads[i], NULL) != 0) {
            return EXIT_FAILURE;
        }
        for (unsigned j = 0; j < increments; ++j) {
            uint64_t previous = results[i][j];
            if (previous >= count || seen[previous]) {
                return EXIT_FAILURE;
            }
            seen[previous] = 1;
        }
    }
    if (ailig_load_acquire(&counter) != count) {
        return EXIT_FAILURE;
    }
    ailig_store_release(&counter, UINT64_MAX);
    if (ailig_fetch_add_seq_cst(&counter, 2) != UINT64_MAX) {
        return EXIT_FAILURE;
    }
    ailig_fence_seq_cst();
    if (ailig_load_acquire(&counter) != 1) {
        return EXIT_FAILURE;
    }
    if (ailig_atomic_sequence(&counter, 7) != 14 ||
        ailig_load_acquire(&counter) != 28 ||
        ailig_atomic_sequence(&counter, UINT64_MAX) != UINT64_MAX - 1 ||
        ailig_load_acquire(&counter) != UINT64_MAX - 3) {
        return EXIT_FAILURE;
    }
    ailig_store_seq_cst(&counter, 41);
    if (ailig_exchange_seq_cst(&counter, 42) != 41 || ailig_load_seq_cst(&counter) != 42) {
        return EXIT_FAILURE;
    }
    if (ailig_compare_exchange_seq_cst(&counter, 41, 9) != 42 ||
        ailig_load_seq_cst(&counter) != 42 ||
        ailig_compare_exchange_seq_cst(&counter, 42, UINT64_MAX) != 42 ||
        ailig_load_seq_cst(&counter) != UINT64_MAX ||
        ailig_cas_sequence(&counter, 7) != UINT64_MAX ||
        ailig_load_seq_cst(&counter) != 7) {
        return EXIT_FAILURE;
    }
    ailig_store_seq_cst(&counter, 0);
    if (ailig_fetch_sub_seq_cst(&counter, 1) != 0 ||
        ailig_fetch_and_seq_cst(&counter, 0xf0) != UINT64_MAX ||
        ailig_fetch_or_seq_cst(&counter, 0x0f) != 0xf0 ||
        ailig_fetch_xor_seq_cst(&counter, 0x55) != 0xff ||
        ailig_load_seq_cst(&counter) != 0xaa ||
        ailig_fetch_mask_sequence(&counter, 0x05) != 0xaf ||
        ailig_load_seq_cst(&counter) != 0x05 ||
        check_fetch_masks() != EXIT_SUCCESS) {
        return EXIT_FAILURE;
    }
    if (ailig_cas_acq_rel(&counter, 8, 9) != 5 ||
        ailig_cas_acq_rel(&counter, 5, 19) != 5 ||
        ailig_cas_sequence_acq_rel(&counter, 42) != 19 ||
        ailig_load_acquire(&counter) != 42) {
        return EXIT_FAILURE;
    }
    ailig_store_relaxed(&counter, 13);
    ailig_fence_release();
    if (ailig_fetch_add_acq_rel(&counter, 29) != 13) {
        return EXIT_FAILURE;
    }
    ailig_fence_acq_rel();
    if (ailig_load_relaxed(&counter) != 42) {
        return EXIT_FAILURE;
    }
    ailig_fence_acquire();
    if (pthread_create(&producer, NULL, produce, NULL) != 0 ||
        pthread_create(&consumer, NULL, consume, NULL) != 0 ||
        pthread_join(producer, NULL) != 0 || pthread_join(consumer, NULL) != 0) {
        return EXIT_FAILURE;
    }
    if (check_address_guards() != EXIT_SUCCESS ||
        check_compare_exchange_contention() != EXIT_SUCCESS) {
        return EXIT_FAILURE;
    }
    if (check_sequential_consistency(false) != EXIT_SUCCESS) {
        return EXIT_FAILURE;
    }
    return check_sequential_consistency(true);
}
