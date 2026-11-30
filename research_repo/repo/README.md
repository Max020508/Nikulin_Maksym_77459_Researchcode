# Where the Time Goes — cache hierarchy, traversal order and branch prediction on a virtualised Intel Xeon

Student Research Challenge, Architecture of Computers. Author: Maksym Nikulin (ID 77459).

- `PROTOCOL.md` — pre-registered protocol (git commit eb29a21), written before any measurement
- `DEVIATIONS.md` — every deviation, including the E3 harness bug (D3)
- `src/` — C sources (`bench.c`, `kernels.c`, `kernels_vec.c`), `Makefile`
- `data/` — raw CSV of every experiment, `first_run/` (buggy first E3 output, kept unchanged), `validation/disassembly.txt`, `results.json`
- `analysis/analyze.py` — all statistics and figures; `figures/` — PNG figures
- `paper/build_paper.py` — builds the PDF; `paper/Maksym_Nikulin_77459.pdf` — the manuscript

## Reproduce
```
./run_all.sh                          # all measurements, ~15 min on one vCPU (needs gcc)
python3 analysis/analyze.py           # tables, figures, data/results.json (numpy, scipy, pandas, matplotlib)
python3 paper/build_paper.py <REPO_URL>   # rebuilds the PDF (reportlab, pypdf optional)
```
Numbers depend on the machine; the measured platform is described in the paper (Section 3.1).
