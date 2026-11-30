"""Analysis for 'Where the Time Goes'. Reads data/*.csv, writes data/results.json and figures/*.png.
Implements exactly the statistics fixed in PROTOCOL.md."""
import json, math
import numpy as np, pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

rng = np.random.default_rng(20261130)
D = "data/"
R = {}

def boot_ci(x, stat=np.median, n=10000):
    x = np.asarray(x, float)
    idx = rng.integers(0, len(x), (n, len(x)))
    s = stat(x[idx], axis=1)
    return float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5))

def fmt_size(b):
    if b >= 2**20: return f"{b/2**20:g} MiB"
    return f"{b/2**10:g} KiB"

# ---------------- meta ----------------
meta = pd.read_csv(D + "meta.csv")
freqs = meta[meta.key.str.startswith("freq")].value.astype(float)
R["freq_ghz_median"] = float(freqs.median()); R["freq_ghz_min"] = float(freqs.min()); R["freq_ghz_max"] = float(freqs.max())
R["timer_overhead_ns"] = float(meta[meta.key == "timer_call_overhead_ns"].value.iloc[0])
GHZ = R["freq_ghz_median"]

# ---------------- E1 ----------------
def e1_table(path):
    d = pd.read_csv(path)
    out = []
    for s, g in d.groupby("size_bytes"):
        lo, hi = boot_ci(g.ns_per_access)
        out.append(dict(size=int(s), med=float(g.ns_per_access.median()), lo=lo, hi=hi,
                        cycle_ok=bool(g.cycle_ok.all()), huge_kb=float(g.anon_huge_kb.median())))
    return d, pd.DataFrame(out).sort_values("size").reset_index(drop=True)

def boundaries(t, factor=1.3):
    sizes = t["size"].tolist(); med = t["med"].tolist()
    res = []; start = 0
    plateau = float(np.median(med[:3]))
    plats = [plateau]
    i = 0
    while i < len(sizes):
        nxt = None
        for j in range(max(i, 0), len(sizes)):
            if j >= start + 3 or j > i:      # first three sizes of a plateau define it, boundary search after that
                pass
            if med[j] > factor * plateau and j >= start + 1:
                nxt = j; break
        if nxt is None: break
        res.append(sizes[nxt])
        start = nxt
        plateau = float(np.median(med[nxt:nxt + 3]))
        plats.append(plateau)
        i = nxt + 1
        if i >= len(sizes): break
    return res, plats

d1a, t1a = e1_table(D + "e1a_small_pages.csv")
d1b, t1b = e1_table(D + "e1b_huge_pages.csv")
b1a, p1a = boundaries(t1a); b1b, p1b = boundaries(t1b)
R["e1a_boundaries"] = [fmt_size(b) for b in b1a]; R["e1a_plateaus_ns"] = p1a
R["e1b_boundaries"] = [fmt_size(b) for b in b1b]; R["e1b_plateaus_ns"] = p1b
R["e1_cycle_ok_all"] = bool(t1a.cycle_ok.all() and t1b.cycle_ok.all())
R["e1_huge_kb_by_variant"] = {"small_max_kb": float(t1a.huge_kb.max()), "huge_median_kb_over_ge64MiB": float(t1b[t1b["size"] >= 2**26].huge_kb.median())}
def med_at(t, size): return float(t[t["size"] == size].med.iloc[0])
def ci_at(t, size): r = t[t["size"] == size].iloc[0]; return [float(r.lo), float(r.hi)]
R["e1a_at"] = {fmt_size(s): [med_at(t1a, s)] + ci_at(t1a, s) for s in [2**12, 2**14, 2**15, 2**16, 2**18, 2**20, 2**21, 2**22, 2**24, 2**26, 2**28]}
R["e1b_at"] = {fmt_size(s): [med_at(t1b, s)] + ci_at(t1b, s) for s in [2**12, 2**14, 2**15, 2**16, 2**18, 2**20, 2**21, 2**22, 2**24, 2**26, 2**28]}
R["h1c_ratio_256M_over_4M"] = med_at(t1a, 2**28) / med_at(t1a, 2**22)
R["h1d_reduction_at_64MiB_pct"] = 100 * (1 - med_at(t1b, 2**26) / med_at(t1a, 2**26))
# paired Wilcoxon small vs huge per size
pv = []
for s in t1a["size"]:
    a = d1a[d1a.size_bytes == s].sort_values("rep").ns_per_access.values
    b = d1b[d1b.size_bytes == s].sort_values("rep").ns_per_access.values
    try: p = stats.wilcoxon(a, b, method="exact").pvalue
    except Exception: p = 1.0
    pv.append((int(s), float(p), float(np.median(a)), float(np.median(b))))
R["e1_wilcoxon_by_size"] = {fmt_size(s): [p, ma, mb] for s, p, ma, mb in pv}
R["e1_sizes_huge_faster_p05"] = [fmt_size(s) for s, p, ma, mb in pv if p < 0.05 and mb < ma]
R["e1_sizes_huge_slower_p05"] = [fmt_size(s) for s, p, ma, mb in pv if p < 0.05 and mb > ma]


# V4: huge pages really used in E1b, and not used in E1a
big = d1b[d1b.size_bytes >= 2**21]
R["v4_huge_rows_ok"] = [int((big.anon_huge_kb * 1024 >= 0.95 * big.size_bytes).sum()), int(len(big))]
R["v4_small_rows_zero"] = [int((d1a.anon_huge_kb == 0).sum()), int(len(d1a))]
R["e1_n_sizes"] = int(len(t1a)); R["e1_n_huge_faster"] = len(R["e1_sizes_huge_faster_p05"])
R["e1_pmin_sizes"] = int(sum(1 for s_, p, ma, mb in pv if p < 0.001))

# fig 1
fig, ax = plt.subplots(figsize=(7.2, 3.6))
for t, lab, c in [(t1a, "4 KiB pages", "#c0392b"), (t1b, "2 MiB huge pages", "#1f6fb2")]:
    ax.plot(t["size"], t["med"], "-o", ms=3, lw=1.4, label=lab, color=c)
    ax.fill_between(t["size"], t["lo"], t["hi"], alpha=.25, color=c, lw=0)
for x, name in [(48*2**10, "L1d 48 KiB"), (2*2**20, "L2 2 MiB")]:
    ax.axvline(x, color="gray", ls="--", lw=.8); ax.text(x*0.93, 0.5, name + " (reported)", transform=ax.get_xaxis_transform(), fontsize=7, color="dimgray", rotation=90, va="center", ha="right")
ax.set_xscale("log", base=2); ax.set_yscale("log")
ax.set_xlabel("working-set size (bytes)"); ax.set_ylabel("latency per dependent load (ns)")
ax.set_xticks([2**k for k in range(12, 29, 2)]); ax.set_xticklabels([fmt_size(2**k) for k in range(12, 29, 2)], fontsize=7)
ax.grid(alpha=.3, which="both", lw=.4); ax.legend(fontsize=8, frameon=False)
fig.tight_layout(); fig.savefig("figures/fig1_latency.png", dpi=200); plt.close(fig)

# ---------------- E2 ----------------
d2 = pd.read_csv(D + "e2_matrix.csv")
R["e2_checksum_ok"] = bool(d2.checksum_ok.all())
rows = []
for n, g in d2.groupby("N"):
    piv = g.pivot(index="rep", columns="variant", values="ns_per_element")
    ratio = (piv.col_scalar / piv.row_scalar).values
    vec = (piv.row_scalar / piv.row_vec).values
    try: pw = stats.wilcoxon(piv.col_scalar.values, piv.row_scalar.values, method="exact").pvalue
    except Exception: pw = 1.0
    rows.append(dict(N=int(n), row_vec=float(piv.row_vec.median()), row_scalar=float(piv.row_scalar.median()),
                     col_scalar=float(piv.col_scalar.median()),
                     ratio=float(np.median(ratio)), ratio_lo=boot_ci(ratio)[0], ratio_hi=boot_ci(ratio)[1],
                     vec_speedup=float(np.median(vec)), vec_lo=boot_ci(vec)[0], vec_hi=boot_ci(vec)[1], p_col_vs_row=float(pw),
                     bytes=int(n)*int(n)*4,
                     row_vec_lo=boot_ci(piv.row_vec)[0], row_vec_hi=boot_ci(piv.row_vec)[1],
                     row_lo=boot_ci(piv.row_scalar)[0], row_hi=boot_ci(piv.row_scalar)[1],
                     col_lo=boot_ci(piv.col_scalar)[0], col_hi=boot_ci(piv.col_scalar)[1]))
t2 = pd.DataFrame(rows); R["e2"] = rows

fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.1))
ax = axs[0]
for col, lab, c, lo, hi in [("row_vec", "row-major, vectorised", "#2e8b57", "row_vec_lo", "row_vec_hi"),
                            ("row_scalar", "row-major, scalar", "#1f6fb2", "row_lo", "row_hi"),
                            ("col_scalar", "column-major, scalar", "#c0392b", "col_lo", "col_hi")]:
    ax.plot(t2.N, t2[col], "-o", ms=3, label=lab, color=c); ax.fill_between(t2.N, t2[lo], t2[hi], color=c, alpha=.25, lw=0)
ax.set_xscale("log", base=2); ax.set_yscale("log"); ax.set_xticks(t2.N); ax.set_xticklabels(t2.N, fontsize=7, rotation=45)
ax.set_xlabel("matrix side N"); ax.set_ylabel("ns per element"); ax.grid(alpha=.3, which="both", lw=.4); ax.legend(fontsize=7, frameon=False)
ax = axs[1]
ax.errorbar(t2.N, t2.ratio, yerr=[t2.ratio - t2.ratio_lo, t2.ratio_hi - t2.ratio], fmt="-o", ms=3, color="#7d3c98", capsize=2)
ax.axhline(1, color="gray", ls="--", lw=.8)
ax.set_xscale("log", base=2); ax.set_yscale("log"); ax.set_xticks(t2.N); ax.set_xticklabels(t2.N, fontsize=7, rotation=45)
ax.set_xlabel("matrix side N"); ax.set_ylabel("column / row time ratio (scalar)"); ax.grid(alpha=.3, which="both", lw=.4)
fig.tight_layout(); fig.savefig("figures/fig2_matrix.png", dpi=200); plt.close(fig)


# ---------------- E2b (exploratory) ----------------
d2b = pd.read_csv(D + "e2b_padding.csv")
rows = []
for n in sorted(d2b.N.unique()):
    entry = dict(N=int(n))
    col = {}
    for ld, g in d2b[d2b.N == n].groupby("ld"):
        piv = g.pivot(index="rep", columns="variant", values="ns_per_element")
        key = "pad" if ld != n else "plain"
        col[key] = piv.col_scalar.values
        entry[key + "_col"] = float(piv.col_scalar.median()); entry[key + "_row"] = float(piv.row_scalar.median())
        r = piv.col_scalar.values / piv.row_scalar.values
        entry[key + "_ratio"] = float(np.median(r)); entry[key + "_ratio_ci"] = list(boot_ci(r))
    entry["speedup_col_by_padding"] = float(np.median(col["plain"] / col["pad"]))
    entry["speedup_ci"] = list(boot_ci(col["plain"] / col["pad"]))
    entry["wilcoxon_p"] = float(stats.wilcoxon(col["plain"], col["pad"], method="exact").pvalue)
    rows.append(entry)
R["e2b"] = rows

# ---------------- E3 ----------------
d3 = pd.read_csv(D + "e3_branch.csv")
R["e3_checksum_ok"] = bool(d3.checksum_ok.all()); R["e3_state_ok"] = bool(d3.state_ok.all())
fr = pd.read_csv("data/first_run/e3_branch_FIRST_RUN_buggy.csv")
R["e3_first_run_branchy_unsorted_by_p"] = {f"{p:.2f}": float(g.ns_per_element.median()) for p, g in fr[fr.variant == "branchy_unsorted"].groupby("p_taken")}
rows = []
for (p, v), g in d3.groupby(["p_taken", "variant"]):
    lo, hi = boot_ci(g.ns_per_element)
    rows.append(dict(p=float(p), variant=v, med=float(g.ns_per_element.median()), lo=lo, hi=hi))
t3 = pd.DataFrame(rows); R["e3"] = rows
bu = t3[t3.variant == "branchy_unsorted"].sort_values("p"); bl = t3[t3.variant == "branchless_unsorted"].sort_values("p")
R["h3a_branchy_max_p"] = float(bu.loc[bu.med.idxmax(), "p"]); R["h3a_branchy_max_ns"] = float(bu.med.max())
R["h3a_branchy_min_ns"] = float(bu.med.min()); R["h3a_branchy_p0_ns"] = float(bu[bu.p == 0].med.iloc[0]); R["h3a_branchy_p1_ns"] = float(bu[bu.p == 1].med.iloc[0])
R["h3b_branchless_max_over_min"] = float(bl.med.max() / bl.med.min()); R["h3b_branchless_min_ns"] = float(bl.med.min()); R["h3b_branchless_max_ns"] = float(bl.med.max())
def pick(p, v): return d3[(np.isclose(d3.p_taken, p)) & (d3.variant == v)].sort_values("rep").ns_per_element.values
bus, bss, bls, blss = pick(.5, "branchy_unsorted"), pick(.5, "branchy_sorted"), pick(.5, "branchless_unsorted"), pick(.5, "branchless_sorted")
R["h3c_branchy_ratio"] = float(np.median(bus) / np.median(bss)); R["h3c_branchless_ratio"] = float(np.median(bls) / np.median(blss))
R["h3c_branchy_ratio_ci"] = list(boot_ci(bus / bss)); R["h3c_branchless_ratio_ci"] = list(boot_ci(bls / blss))
R["h3c_branchy_mwu_p"] = float(stats.mannwhitneyu(bus, bss, method="exact").pvalue)
R["h3c_branchless_mwu_p"] = float(stats.mannwhitneyu(bls, blss, method="exact").pvalue)
R["e3_at_half"] = {"branchy_unsorted": float(np.median(bus)), "branchy_sorted": float(np.median(bss)),
                   "branchless_unsorted": float(np.median(bls)), "branchless_sorted": float(np.median(blss))}
pen = (bus - bss) / 0.5
R["h3d_penalty_ns"] = float(np.median(pen)); R["h3d_penalty_ci"] = list(boot_ci(pen)); R["h3d_penalty_cycles"] = float(np.median(pen) * GHZ)
R["h3d_penalty_cycles_ci"] = [boot_ci(pen)[0] * GHZ, boot_ci(pen)[1] * GHZ]
# secondary penalty estimate from the sweep: (branchy(p) - branchy at p=0) / min(p, 1-p) for 0 < p < 1 at p in {.05,.1,.2,.3,.4,.5}
sec = []
for p in [.05, .1, .2, .3, .4, .5]:
    base = float(np.median(pick(0.0, "branchy_unsorted")))
    sec.append((p, float((np.median(pick(p, "branchy_unsorted")) - base) / min(p, 1 - p))))
R["penalty_sweep_ns"] = sec

fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.1), gridspec_kw={"width_ratios": [1.5, 1]})
ax = axs[0]
for t, lab, c in [(bu, "branchy", "#c0392b"), (bl, "branch-free", "#1f6fb2")]:
    ax.plot(t.p, t.med, "-o", ms=3, label=lab, color=c); ax.fill_between(t.p, t.lo, t.hi, color=c, alpha=.25, lw=0)
ax.set_xlabel("fraction p of elements passing the test"); ax.set_ylabel("ns per element"); ax.grid(alpha=.3, lw=.4); ax.legend(fontsize=8, frameon=False)
ax.set_ylim(bottom=0)
ax = axs[1]
vals = [np.median(bus), np.median(bss), np.median(bls), np.median(blss)]
errs = [boot_ci(x) for x in (bus, bss, bls, blss)]
cols = ["#c0392b", "#e6a09a", "#1f6fb2", "#9dc3e6"]
ax.bar(range(4), vals, color=cols, yerr=[[v - e[0] for v, e in zip(vals, errs)], [e[1] - v for v, e in zip(vals, errs)]], capsize=2)
ax.set_xticks(range(4)); ax.set_xticklabels(["branchy\nunsorted", "branchy\nsorted", "free\nunsorted", "free\nsorted"], fontsize=7)
ax.set_ylabel("ns per element (p = 0.5)"); ax.grid(alpha=.3, axis="y", lw=.4)
fig.tight_layout(); fig.savefig("figures/fig3_branch.png", dpi=200); plt.close(fig)

json.dump(R, open(D + "results.json", "w"), indent=1, default=float)
print(json.dumps(R, indent=1, default=float)[:6000])
