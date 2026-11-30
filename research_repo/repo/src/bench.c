/* Measurement program for the study "Where the Time Goes". Usage: ./bench meta | e1 small|huge | e2 | e3
   Output: CSV on stdout. Protocol: see PROTOCOL.md. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <time.h>
#include <sys/mman.h>

int64_t sum_row_scalar(const int32_t *, size_t);
int64_t sum_col_scalar(const int32_t *, size_t);
int64_t sum_row_vec(const int32_t *, size_t);
int64_t sum_row_ld(const int32_t *, size_t, size_t);
int64_t sum_col_ld(const int32_t *, size_t, size_t);
int64_t sum_branchy(const int32_t *, size_t, int32_t);
int64_t sum_branchless(const int32_t *, size_t, int32_t);

#define REPS 11
static volatile uint64_t g_sink;

static double now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1e9 + ts.tv_nsec;
}
static uint64_t rng_state;
static void rng_seed(uint64_t s) { rng_state = s * 0x9E3779B97F4A7C15ULL + 0x1234567ULL; if (!rng_state) rng_state = 1; }
static uint64_t rng(void) { uint64_t x = rng_state; x ^= x << 13; x ^= x >> 7; x ^= x << 17; return rng_state = x; }

static long anon_huge_kb(void) {
    FILE *f = fopen("/proc/self/smaps_rollup", "r");
    if (!f) return -1;
    char line[256]; long kb = -1;
    while (fgets(line, sizeof line, f))
        if (sscanf(line, "AnonHugePages: %ld kB", &kb) == 1) break;
    fclose(f);
    return kb;
}

/* mmap a region aligned to 2 MiB; huge=1 -> MADV_HUGEPAGE, huge=0 -> MADV_NOHUGEPAGE */
static void *alloc_region(size_t bytes, int huge, void **base, size_t *maplen) {
    size_t two_mb = 2u << 20;
    size_t len = ((bytes + two_mb - 1) / two_mb) * two_mb + two_mb;
    void *p = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) { perror("mmap"); exit(1); }
    uintptr_t a = ((uintptr_t)p + two_mb - 1) & ~(uintptr_t)(two_mb - 1);
    madvise((void *)a, len - two_mb, huge ? MADV_HUGEPAGE : MADV_NOHUGEPAGE);
    *base = p; *maplen = len;
    return (void *)a;
}

static void shuffle_idx(int *v, int n) {
    for (int i = n - 1; i > 0; i--) { int j = rng() % (i + 1); int t = v[i]; v[i] = v[j]; v[j] = t; }
}

/* ---------- meta ---------- */
static void run_meta(void) {
    struct timespec res; clock_getres(CLOCK_MONOTONIC, &res);
    printf("key,value\nclock_resolution_ns,%ld\n", res.tv_nsec);
    double t0 = now_ns(); double last = t0; long n = 2000000;
    for (long i = 0; i < n; i++) last = now_ns();
    printf("timer_call_overhead_ns,%.2f\n", (last - t0) / n);
    for (int rep = 0; rep < 5; rep++) {            /* core frequency from a chain of dependent imul (latency 3 cycles) */
        uint64_t x = 3, k = 5; long iters = 50000000;
        double a = now_ns();
        for (long i = 0; i < iters; i++) {
            __asm__ volatile("imul %1,%0\n\timul %1,%0\n\timul %1,%0\n\timul %1,%0\n\timul %1,%0\n\timul %1,%0\n\timul %1,%0\n\timul %1,%0" : "+r"(x) : "r"(k));
        }
        double b = now_ns();
        g_sink = x;
        printf("freq_estimate_ghz_rep%d,%.3f\n", rep, (3.0 * 8.0 * iters) / (b - a));
    }
}

/* ---------- E1 pointer chasing ---------- */
static uint64_t chase(const uint64_t *a, uint64_t start, long iters) {
    uint64_t p = start;
    for (long i = 0; i < iters; i++) p = a[p * 8];
    return p;
}

static void run_e1(int huge) {
    printf("variant,size_bytes,rep,ns_per_access,cycle_ok,anon_huge_kb\n");
    const char *vn = huge ? "huge" : "small";
    for (int k = 12; k <= 28; k++) {
        for (int half = 0; half < 2; half++) {
            size_t bytes = (size_t)1 << k;
            if (half) { if (k == 28) continue; bytes += bytes / 2; }
            size_t nodes = bytes / 64;
            for (int rep = -1; rep < REPS; rep++) {
                rng_seed(1000003ULL * (k * 2 + half) + (rep + 2));
                void *base; size_t maplen;
                uint64_t *a = alloc_region(bytes, huge, &base, &maplen);
                int *perm = malloc(nodes * sizeof(int));
                for (size_t i = 0; i < nodes; i++) perm[i] = (int)i;
                for (size_t i = nodes - 1; i > 0; i--) { size_t j = rng() % i; int t = perm[i]; perm[i] = perm[j]; perm[j] = t; } /* Sattolo */
                for (size_t i = 0; i < nodes; i++) a[(size_t)i * 8] = (uint64_t)perm[i];
                free(perm);
                /* V1: single cycle of full length */
                size_t len = 0; uint64_t p = 0;
                do { p = a[p * 8]; len++; } while (p != 0 && len <= nodes);
                int cycle_ok = (len == nodes);
                long iters = bytes <= (4u << 20) ? 20000000L : (bytes <= (32u << 20) ? 8000000L : 4000000L);
                g_sink = chase(a, 0, iters);                     /* warm-up (not recorded) */
                double t0 = now_ns();
                uint64_t r = chase(a, 0, iters);
                double t1 = now_ns();
                g_sink = r;
                long ah = anon_huge_kb();
                if (rep >= 0) printf("%s,%zu,%d,%.4f,%d,%ld\n", vn, bytes, rep, (t1 - t0) / iters, cycle_ok, ah);
                munmap(base, maplen);
            }
            fflush(stdout);
        }
    }
}

/* ---------- E2 matrix traversal ---------- */
static void run_e2(void) {
    printf("N,rep,variant,ns_per_element,checksum_ok\n");
    int sizes[] = {128, 256, 512, 1024, 2048, 4096, 8192};
    for (int si = 0; si < 7; si++) {
        size_t n = sizes[si];
        size_t elems = n * n;
        long passes = (long)((1UL << 27) / elems); if (passes < 1) passes = 1;
        void *base; size_t maplen;
        int32_t *m = alloc_region(elems * 4, 0, &base, &maplen);
        for (int rep = -1; rep < REPS; rep++) {
            rng_seed(4242 + si * 100 + rep + 2);
            for (size_t i = 0; i < elems; i++) m[i] = (int32_t)(rng() & 0xFF);
            int order[3] = {0, 1, 2};
            shuffle_idx(order, 3);
            int64_t ref = -1; int ok = 1;
            double res[3];
            for (int oi = 0; oi < 3; oi++) {
                int v = order[oi];
                int64_t s = 0;
                double t0 = now_ns();
                for (long ps = 0; ps < passes; ps++) {
                    int64_t r = v == 0 ? sum_row_vec(m, n) : (v == 1 ? sum_row_scalar(m, n) : sum_col_scalar(m, n));
                    s = r;
                    g_sink = (uint64_t)r;
                }
                double t1 = now_ns();
                if (ref < 0) ref = s; else if (s != ref) ok = 0;
                res[v] = (t1 - t0) / ((double)passes * elems);
            }
            if (rep >= 0) {
                printf("%zu,%d,row_vec,%.5f,%d\n", n, rep, res[0], ok);
                printf("%zu,%d,row_scalar,%.5f,%d\n", n, rep, res[1], ok);
                printf("%zu,%d,col_scalar,%.5f,%d\n", n, rep, res[2], ok);
            }
        }
        munmap(base, maplen);
        fflush(stdout);
    }
}


/* ---------- E2b (exploratory): leading-dimension padding ---------- */
static void run_e2b(void) {
    printf("N,ld,rep,variant,ns_per_element\n");
    int sizes[] = {512, 1024, 2048, 4096};
    for (int si = 0; si < 4; si++) {
        for (int pad = 0; pad < 2; pad++) {
            size_t n = sizes[si], ld = n + (pad ? 16 : 0);
            size_t elems = n * n;
            long passes = (long)((1UL << 27) / elems); if (passes < 1) passes = 1;
            void *base; size_t maplen;
            int32_t *m = alloc_region(n * ld * 4, 0, &base, &maplen);
            for (int rep = -1; rep < REPS; rep++) {
                rng_seed(9090 + si * 100 + pad * 10 + rep + 2);
                for (size_t i = 0; i < n * ld; i++) m[i] = (int32_t)(rng() & 0xFF);
                int order[2] = {0, 1}; shuffle_idx(order, 2);
                double res[2];
                for (int oi = 0; oi < 2; oi++) {
                    int v = order[oi];
                    double t0 = now_ns();
                    for (long ps = 0; ps < passes; ps++) g_sink = (uint64_t)(v == 0 ? sum_row_ld(m, n, ld) : sum_col_ld(m, n, ld));
                    double t1 = now_ns();
                    res[v] = (t1 - t0) / ((double)passes * elems);
                }
                if (rep >= 0) { printf("%zu,%zu,%d,row_scalar,%.5f\n", n, ld, rep, res[0]); printf("%zu,%zu,%d,col_scalar,%.5f\n", n, ld, rep, res[1]); }
            }
            munmap(base, maplen);
            fflush(stdout);
        }
    }
}

/* ---------- E3 branch prediction ---------- */
static int cmp_i32(const void *a, const void *b) { int32_t x = *(const int32_t *)a, y = *(const int32_t *)b; return (x > y) - (x < y); }

static void run_e3(void) {
    printf("p_taken,rep,variant,ns_per_element,checksum_ok,state_ok\n");
    const size_t N = 65536; const int PASSES = 2000;
    double ps[] = {0, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, 1};
    int32_t *a = aligned_alloc(64, N * 4);
    int32_t *b = aligned_alloc(64, N * 4);   /* sorted copy: never touches the unsorted buffer a */
    for (int pi = 0; pi < 13; pi++) {
        int32_t T = (int32_t)(1000 - (int)(ps[pi] * 1000 + 0.5));
        for (int rep = -1; rep < REPS; rep++) {
            rng_seed(777 + pi * 100 + rep + 2);
            for (size_t i = 0; i < N; i++) a[i] = (int32_t)(rng() % 1000);
            int nvar = (pi == 6) ? 4 : 2;
            if (nvar == 4) { memcpy(b, a, N * 4); qsort(b, N, 4, cmp_i32); }
            int order[4] = {0, 1, 2, 3};
            shuffle_idx(order, nvar);
            double res[4]; int64_t refs[4]; int64_t refu = -1; int ok = 1; int state_ok = 1;
            for (int oi = 0; oi < nvar; oi++) {
                int v = order[oi];
                const int32_t *buf = (v >= 2) ? b : a;
                size_t desc = 0;                         /* V8: check that the data really is (un)sorted */
                for (size_t i = 1; i < N; i++) desc += buf[i] < buf[i - 1];
                if (v >= 2 ? desc != 0 : desc < N / 4) state_ok = 0;
                int64_t s = 0;
                double t0 = now_ns();
                for (int ps2 = 0; ps2 < PASSES; ps2++) {
                    s = (v % 2 == 0) ? sum_branchy(buf, N, T) : sum_branchless(buf, N, T);
                    g_sink = (uint64_t)s;
                }
                double t1 = now_ns();
                res[v] = (t1 - t0) / ((double)PASSES * N);
                refs[v] = s;
            }
            /* checksums: the sum does not depend on order or variant */
            refu = refs[order[0]];
            for (int oi = 1; oi < nvar; oi++) if (refs[order[oi]] != refu) ok = 0;
            if (rep >= 0) {
                printf("%.2f,%d,branchy_unsorted,%.5f,%d,%d\n", ps[pi], rep, res[0], ok, state_ok);
                printf("%.2f,%d,branchless_unsorted,%.5f,%d,%d\n", ps[pi], rep, res[1], ok, state_ok);
                if (nvar == 4) {
                    printf("%.2f,%d,branchy_sorted,%.5f,%d,%d\n", ps[pi], rep, res[2], ok, state_ok);
                    printf("%.2f,%d,branchless_sorted,%.5f,%d,%d\n", ps[pi], rep, res[3], ok, state_ok);
                }
            }
        }
        fflush(stdout);
    }
    free(a); free(b);
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: bench meta|e1 small|huge|e2|e3\n"); return 1; }
    if (!strcmp(argv[1], "meta")) run_meta();
    else if (!strcmp(argv[1], "e1")) run_e1(argc > 2 && !strcmp(argv[2], "huge"));
    else if (!strcmp(argv[1], "e2")) run_e2();
    else if (!strcmp(argv[1], "e2b")) run_e2b();
    else if (!strcmp(argv[1], "e3")) run_e3();
    else return 1;
    return 0;
}
