# Deviations from the pre-registered protocol (chronological)

D1 (before data collection, 2026-11-30). Validity check V3 said the branch-free kernel would contain neither a conditional
jump nor a cmov. The disassembly (data/validation/disassembly.txt) shows that GCC compiled the mask arithmetic into one
`cmovl`. This is a data-dependent conditional move, not a data-dependent branch; the only jump left in the loop is the
loop-closing `jne`, which is almost always taken. The kernel is therefore still "branch-free" in the sense the hypothesis
needs (no data-dependent branch to mispredict). The wording of V3 was too strict; the kernel and the hypotheses are unchanged.

D2 (before data collection, 2026-11-30). The first core-frequency probe (chain of dependent `add reg, imm`) returned about
11.5 GHz, which is physically impossible: recent Intel cores can fold small immediates in the register renamer, so the chain
is shorter than one cycle per add. The probe was replaced by a chain of dependent `imul` (3-cycle latency). This is a
meta-measurement used only to convert nanoseconds to cycles; no hypothesis depends on it except the cycle conversion in H3d.

D3 (after the first full run, 2026-11-30). HARNESS BUG in E3. The first E3 output (kept unchanged in
data/first_run/e3_branch_FIRST_RUN_buggy.csv) showed branchy time at p = 0.5 of 0.50 ns/element, while p = 0.4 and p = 0.6
gave 4.04 and 3.85 ns/element, a non-monotonic dip that contradicts the physics of the experiment. Cause: at p = 0.5 the four
variants run in random order, and the "sorted" variants sorted the shared array in place, so "unsorted" variants that ran
afterwards were measured on sorted data. The checksum check (V2) could not detect this because a sum does not depend on order.
Fix: the sorted variants now use a separate sorted copy, and a new check V8 verifies in every run that "sorted" data has no
descents and "unsorted" data has many. Only E3 was re-run; E1 and E2 are not affected (they never reorder data).
D4 (after seeing the E2 results, 2026-11-30). Exploratory experiment E2b was added: the column/row ratio was larger than
predicted for small N, and powers of two are known to cause cache-set conflicts, so row stride N was compared with N+16
(64 bytes of padding) for N = 512 ... 4096. E2b is exploratory: it was defined after the main E2 results were known.
