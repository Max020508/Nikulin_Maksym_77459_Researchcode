/* Vectorised row-major sum. Compiled with: -O3 (SSE2 baseline, no -march=native, for reproducibility). */
#include <stdint.h>
#include <stddef.h>

int64_t sum_row_vec(const int32_t *m, size_t n) {
    int64_t s = 0;
    size_t total = n * n;
    for (size_t k = 0; k < total; k++)
        s += m[k];
    return s;
}
