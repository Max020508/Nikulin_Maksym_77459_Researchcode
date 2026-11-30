/* Scalar kernels. Compiled with: -O1 -fno-tree-vectorize -fno-if-conversion -fno-if-conversion2
   so that (a) no auto-vectorisation happens and (b) the branchy kernel really contains a branch. */
#include <stdint.h>
#include <stddef.h>

int64_t sum_row_scalar(const int32_t *m, size_t n) {
    int64_t s = 0;
    for (size_t i = 0; i < n; i++)
        for (size_t j = 0; j < n; j++)
            s += m[i * n + j];
    return s;
}

int64_t sum_col_scalar(const int32_t *m, size_t n) {
    int64_t s = 0;
    for (size_t j = 0; j < n; j++)
        for (size_t i = 0; i < n; i++)
            s += m[i * n + j];
    return s;
}

int64_t sum_branchy(const int32_t *a, size_t n, int32_t t) {
    int64_t s = 0;
    for (size_t i = 0; i < n; i++)
        if (a[i] >= t)
            s += a[i];
    return s;
}

int64_t sum_branchless(const int32_t *a, size_t n, int32_t t) {
    int64_t s = 0;
    for (size_t i = 0; i < n; i++) {
        int32_t x = a[i];
        int32_t mask = -(int32_t)(x >= t);
        s += x & mask;
    }
    return s;
}

/* Exploratory E2b: same traversals on a matrix whose row stride (leading dimension) is ld >= n. */
int64_t sum_row_ld(const int32_t *m, size_t n, size_t ld) {
    int64_t s = 0;
    for (size_t i = 0; i < n; i++)
        for (size_t j = 0; j < n; j++)
            s += m[i * ld + j];
    return s;
}

int64_t sum_col_ld(const int32_t *m, size_t n, size_t ld) {
    int64_t s = 0;
    for (size_t j = 0; j < n; j++)
        for (size_t i = 0; i < n; i++)
            s += m[i * ld + j];
    return s;
}
