# Pre-registered protocol (written BEFORE any measurement was run)

Title: Where the Time Goes: Cache Hierarchy, Traversal Order and Branch Prediction on a Virtualised Intel Xeon
Author: Maksym Nikulin (student ID 77459)
Date written: 2026-11-30 (UTC)

## Research questions
RQ1. Can the sizes of the cache levels be recovered from software-only latency measurements inside a virtual machine, and do they match the sizes the guest operating system reports?
RQ2. How large is the penalty of column-major compared with row-major traversal of a square matrix, and how does it depend on matrix size?
RQ3. How large is the cost of branch misprediction, and does branch-free code remove the dependence of run time on the data?

## Platform (reported by the guest OS, not verified)
1 vCPU, Intel Xeon @ 2.10 GHz (family 6, model 207), L1d 48 KiB, L2 2 MiB, L3 260 MiB (as reported), 64-byte cache line,
4 KiB pages, transparent huge pages = madvise, GCC 13.3, Linux 6.18, KVM guest.

## Experiments
E1 Pointer chasing. Working set 4 KiB ... 256 MiB (sizes 2^k and 1.5*2^k), one node per 64-byte line, random single-cycle
   permutation (Sattolo), dependent loads. Two variants: 4 KiB pages (E1a) and madvise(MADV_HUGEPAGE) 2 MiB pages (E1b).
E2 Matrix sum, int32, N = 128, 256, 512, 1024, 2048, 4096, 8192. Variants: row-major vectorised (-O2), row-major scalar,
   column-major scalar (-O1, no vectorisation, so row/column differ only in access order).
E3 Branch cost. 65536 int32 values (256 KiB), uniform in [0, 999]; sum of values >= T, T chosen so that the taken
   probability p is 0, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, 1. Branchy version (compiled without if-conversion) and
   branch-free version (mask arithmetic). Also sorted vs unsorted data at p = .5.
Repetitions: R = 11 independent repetitions per cell (new random permutation / new random data each time), one discarded
warm-up. Timer: clock_gettime(CLOCK_MONOTONIC). Summary statistic: median with 95 % bootstrap CI of the median (10,000 resamples).

## Operational definition of a capacity boundary (E1)
plateau_0 = median latency of the first three sizes. Boundary_k = smallest size whose median latency exceeds 1.3 * plateau_k.
plateau_(k+1) = median latency of the three sizes starting at boundary_k. Repeat until sizes run out.

## Hypotheses and predictions (fixed before data collection)
H1a. First boundary in E1a lies between 32 KiB and 64 KiB; second boundary between 1 MiB and 4 MiB.
H1b. Latency plateaus: L1 <= 2.5 ns, L2 between 3 and 8 ns.
H1c. The reported 260 MiB L3 will NOT appear as one flat plateau: latency at 256 MiB will be at least 3x latency at 4 MiB.
H1d. Huge pages (E1b) lower latency for working sets above 1 MiB (median at 64 MiB at least 10 % lower than E1a).
H2a. Column/row ratio (scalar) is about 1 for N <= 256 (within 20 %) and above 2 for N >= 2048.
H2b. Row-major vectorised is at least 1.5x faster than row-major scalar when the matrix fits in L2 (N <= 512).
H3a. Branchy time per element is largest near p = .5 and smallest at p = 0 and p = 1 (tent shape).
H3b. Branch-free time is independent of p (max/min of medians < 1.15).
H3c. At p = .5, unsorted/sorted ratio of the branchy code is at least 1.5; for branch-free code between .9 and 1.1.
H3d. Implied misprediction penalty (see analysis) between 10 and 30 ns-cycles at the TSC rate (2.1 GHz): 5-15 ns.

## Statistics
Paired Wilcoxon signed-rank test over the R repetitions for E1a vs E1b and column vs row; Mann-Whitney U for sorted vs unsorted.
alpha = 0.05; exact p where possible. With R = 11 the smallest possible two-sided exact Wilcoxon p is 0.00098.

## Validity checks planned
V1 The permutation is one cycle of the full length. V2 All variants of a kernel return the same checksum.
V3 Disassembly: branchy kernel contains a conditional jump and no cmov; branch-free kernel contains neither.
V4 Hugepage use verified in /proc/self/smaps (AnonHugePages). V5 Timer overhead measured.
Any change after data collection is listed as a deviation in the paper.
