"""Builds the manuscript PDF. Usage: python3 paper/build_paper.py [REPOSITORY_URL]
All numbers are read from data/results.json (written by analysis/analyze.py)."""
import json, sys
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY, TA_CENTER, TA_LEFT
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
                                Image, KeepTogether)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

REPO = sys.argv[1] if len(sys.argv) > 1 else "https://github.com/<your-username>/<repository-name>"
REPO = REPO.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
R = json.load(open("data/results.json"))
L = "/usr/share/fonts/truetype/liberation/"
pdfmetrics.registerFont(TTFont("Serif", L + "LiberationSerif-Regular.ttf"))
pdfmetrics.registerFont(TTFont("Serif-B", L + "LiberationSerif-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Serif-I", L + "LiberationSerif-Italic.ttf"))
pdfmetrics.registerFont(TTFont("Serif-BI", L + "LiberationSerif-BoldItalic.ttf"))
pdfmetrics.registerFont(TTFont("Mono", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"))
pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-B", italic="Serif-I", boldItalic="Serif-BI")

TITLE = "Where the Time Goes: Cache Hierarchy, Traversal Order and Branch Prediction Measured on a Virtualised Intel Xeon"
SHORT = "Where the Time Goes"
body = ParagraphStyle("body", fontName="Serif", fontSize=10.3, leading=13.2, alignment=TA_JUSTIFY, spaceAfter=5)
h1 = ParagraphStyle("h1", fontName="Serif-B", fontSize=12.5, leading=15, spaceBefore=9, spaceAfter=4, keepWithNext=1)
h2 = ParagraphStyle("h2", fontName="Serif-BI", fontSize=10.8, leading=13, spaceBefore=6, spaceAfter=3, keepWithNext=1)
title_s = ParagraphStyle("t", fontName="Serif-B", fontSize=17, leading=21, alignment=TA_CENTER, spaceAfter=6)
auth_s = ParagraphStyle("a", fontName="Serif", fontSize=10.5, leading=13, alignment=TA_CENTER, spaceAfter=2)
abs_s = ParagraphStyle("abs", parent=body, fontSize=9.6, leading=12.2, leftIndent=8, rightIndent=8)
cap = ParagraphStyle("cap", fontName="Serif", fontSize=8.8, leading=10.8, alignment=TA_JUSTIFY, spaceBefore=3, spaceAfter=8)
cell = ParagraphStyle("cell", fontName="Serif", fontSize=8.3, leading=9.8, alignment=TA_LEFT)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Serif-B")
ref_s = ParagraphStyle("ref", fontName="Serif", fontSize=8.8, leading=10.8, leftIndent=14, firstLineIndent=-14, alignment=TA_LEFT, spaceAfter=2)
M = lambda t: f'<font name="Mono" size="8.6">{t}</font>'
def P(t, st=body): return Paragraph(t, st)
f1 = lambda x: f"{x:.1f}"; f2 = lambda x: f"{x:.2f}"; f0 = lambda x: f"{x:.0f}"
GHZ = R["freq_ghz_median"]
cyc = lambda ns: ns * GHZ

e1a, e1b, w = R["e1a_at"], R["e1b_at"], R["e1_wilcoxon_by_size"]
e2 = {r["N"]: r for r in R["e2"]}; e2b = {r["N"]: r for r in R["e2b"]}
e3 = R["e3_at_half"]
FLAT = ["4 KiB", "6 KiB", "8 KiB", "12 KiB", "16 KiB", "24 KiB", "32 KiB", "48 KiB"]
VS = [e2[n]['vec_speedup'] for n in (128, 256, 512)]
def red(a, b): return 100 * (1 - b / a)


story = []
MX = max(r["ratio"] for r in R["e2"])
story += [P(TITLE, title_s),
          P("Maksym Nikulin", ParagraphStyle("n", parent=auth_s, fontName="Serif-B", fontSize=12)),
          P("Student ID: 77459 · Vistula University, Warsaw · Architecture of Computers · Student Research Challenge", auth_s),
          P(f"Research paper · Code and data: {REPO}", ParagraphStyle("c", parent=auth_s, fontSize=9.5, spaceAfter=8))]

abstract = (f"<b>Abstract.</b> Textbooks describe the memory hierarchy and the branch predictor with round numbers, but programs often run in "
 f"virtual machines whose reported hardware may not match what they can use. I measured three classic effects on a one-vCPU KVM guest with an "
 f"Intel Xeon core: load latency against working-set size, the penalty of column-major against row-major matrix traversal, and the cost of "
 f"branch misprediction. Protocol and numeric predictions were committed before measuring, and each cell was measured 11 times. Latency rose "
 f"from {f1(e1a['32 KiB'][0])} ns (L1) to {f1(e1a['256 KiB'][0])} ns (L2), about {f0(e1a['4 MiB'][0])} ns (L3) and about {f0(e1a['64 MiB'][0])} ns (memory), but the last step "
 f"came between 24 and 32 MiB, far below the 260 MiB of L3 the guest reports. Column-major traversal was {f1(e2[128]['ratio'])} to {f1(MX)} times slower than "
 f"row-major, already for matrices that fit in L2; an exploratory padding test showed that power-of-two strides explain part of this at some sizes only. "
 f"Unsorted branchy code cost {f1(R['h3c_branchy_ratio'])} times more than sorted, implying a penalty of {f1(R['h3d_penalty_ns'])} ns (about {f0(R['h3d_penalty_cycles'])} cycles), "
 f"while branch-free code did not depend on the data. Eight of ten predictions held, one failed narrowly and one partly. A harness bug caught by a sanity check is documented.")
story += [P(abstract, abs_s),
          P("<b>Keywords:</b> cache hierarchy, pointer chasing, memory access patterns, branch prediction, virtual machines, performance measurement",
            ParagraphStyle("kw", parent=abs_s, spaceAfter=6))]

story += [P("1. Introduction", h1),
 P("Architecture courses teach that memory is a hierarchy and that a mispredicted branch is expensive [1]. Few students check this on a real "
   "machine, and fewer on a cloud virtual machine, where much code runs today. A guest reports cache sizes, but the host may share the "
   "last-level cache between tenants, so the reported figure need not be usable [2]. Compilers add doubt: a branch may become a conditional "
   "move and a scalar loop may be vectorised, so a measurement can test something other than what its author intends."),
 P("This paper measures three effects with small C programs. The research questions were:"),
 P("<b>RQ1.</b> Can cache sizes be recovered from software-only latency measurements inside a virtual machine, and do they match what the guest reports?<br/>"
   "<b>RQ2.</b> How large is the penalty of column-major compared with row-major traversal of a square matrix, and how does it depend on its size?<br/>"
   "<b>RQ3.</b> How large is the cost of branch misprediction, and does branch-free code remove the dependence of run time on the data?"),
 P("The contribution is modest but concrete: ten numeric hypotheses fixed before measuring, a harness validated by inspecting machine code and "
   "by control experiments, and a full report of two failed predictions and one instrument bug.")]

story += [P("2. Related Work", h1),
 P("<b>Measuring memory.</b> Pointer chasing, where each load depends on the previous one so that latencies cannot overlap, is the standard way to expose "
   "cache levels. It underlies the memory-latency test of lmbench [3] and the parameter-detection methods of Yotov et al. [4]; Molka et al. used similar "
   "tests to study cache-state effects [5]. Drepper explains the hardware behind such curves, including the translation look-aside buffer (TLB) [2]."),
 P("<b>Measurement quality.</b> Mytkowicz et al. showed that harmless-looking choices can reverse performance conclusions [6]. Georges et al. and "
   "Hoefler and Belli call for repeated runs, confidence intervals and a fully stated setup [7], [8], which this study follows."),
 P("<b>Prediction and access order.</b> The two-level adaptive predictor of Yeh and Patt [9] is the ancestor of current designs. Lam et al. showed that "
   "conflict misses, not only capacity misses, limit matrix code [10]. That matters here because power-of-two matrix sizes cause such conflicts. "
   "Unlike tools that report one curve per machine, this study tests predictions fixed in advance, and each experiment has a control that separates two possible causes.")]

story += [P("3. Method", h1), P("3.1 Platform and tools", h2),
 P(f"All measurements ran in one session on a Linux 6.18 KVM guest with one vCPU, 4 GB of memory and an Intel Xeon core (family 6, model 207) that the guest "
   f"reports as 2.10 GHz with 48 KiB L1d, 2 MiB L2 and 260 MiB L3. Pages are 4 KiB; transparent huge pages are in {M('madvise')} mode. GCC 13.3 compiled the code "
   f"and timing used {M('clock_gettime')} (overhead {f0(R['timer_overhead_ns'])} ns, negligible for runs of 0.1 s or more). The real core frequency, estimated with dependent "
   f"{M('imul')} instructions of three-cycle latency [11], had a median of {f2(GHZ)} GHz, well above nominal, so cycle counts below are approximate."),
 P("3.2 Experiments", h2),
 P(f"<b>E1, pointer chasing.</b> A buffer holds one index per 64-byte line; the indices form a random cyclic permutation (Sattolo's algorithm [12]). Working sets "
   f"run from 4 KiB to 256 MiB (33 sizes). E1a uses 4 KiB pages; E1b differs only in requesting 2 MiB pages with {M('MADV_HUGEPAGE')} [13], which separates cache capacity "
   f"from TLB reach."),
 P("<b>E2, matrix traversal.</b> An N×N matrix of 32-bit integers is summed for N = 128 to 8192 in three ways: row-major vectorised (-O3), row-major scalar and "
   "column-major scalar (both -O1, no vectorisation), so the scalar variants differ only in loop order. <b>E2b</b> (exploratory, added after E2) repeats the scalar "
   "variants for N = 512 to 4096 with row stride N or N + 16 elements (64 bytes of padding)."),
 P("<b>E3, branch cost.</b> An array of 65,536 random integers in [0, 999] (256 KiB, resident in L2) is summed over elements passing a threshold, with the passing "
   "fraction p from 0 to 1 in 13 steps. The branchy kernel is compiled without if-conversion; the branch-free kernel uses mask arithmetic. At p = 0.5 both also "
   "run on a sorted copy, which keeps the work equal but makes the branch predictable."),
 P("3.3 Pre-registration", h2),
 P("The protocol (PROTOCOL.md, git commit eb29a21) was committed before any measurement [14]. It fixed the experiments, a rule for capacity boundaries (the "
   "smallest size whose median latency exceeds 1.3 times the current plateau), the statistics and ten predictions, shown with outcomes in Table 4."),
 P("3.4 Measurement and statistics", h2),
 P("Each cell has 11 independent repetitions with new random data after one discarded warm-up; variant order is shuffled within each repetition. Summaries are "
   "medians with 95% bootstrap intervals (10,000 resamples) [15]. Paired comparisons use the exact two-sided Wilcoxon signed-rank test [16], independent groups "
   "the exact Mann–Whitney U test [17]. With 11 pairs the smallest possible p is 0.001. P-values across many sizes are uncorrected and descriptive."),
 P("3.5 Validation of the harness", h2),
 P(f"<b>V1</b>: every permutation is one full cycle (all {R['e1_n_sizes']*22} runs passed). <b>V2</b>: all variants of a kernel return the same sum (passed). "
   f"<b>V3</b>: disassembly shows a data-dependent jump in the branchy kernel and none in the branch-free one, which compiled to one conditional move (the stated check was "
   f"too strict, see D1). <b>V4</b>: huge pages were used in {R['v4_huge_rows_ok'][0]} of {R['v4_huge_rows_ok'][1]} E1b runs and in none of {R['v4_small_rows_zero'][1]} E1a runs. "
   f"<b>V5/V6</b>: the timer overhead was measured and the vectorised sum contains packed instructions while the other kernels are scalar. <b>V8</b> was added after the "
   f"bug below: each E3 run checks that sorted data has no descents and unsorted data has many."),
 P("3.6 Deviations from the protocol", h2),
 P("<b>D1</b>: the branch-free kernel became a conditional move (see V3). <b>D2</b>: a first frequency probe with dependent {0} instructions returned 11.5 GHz, which is "
   "impossible (probably because the core folds small immediates), so it was replaced by the {1} chain. <b>D3</b>: the first E3 run gave branchy time at p = 0.5 of 0.50 ns per element "
   "against 4.04 and 3.85 ns at p = 0.4 and 0.6, a dip that cannot be real. The sorted variants had sorted the shared array in place, so unsorted variants run later "
   "were measured on sorted data. Checksums cannot detect this because a sum ignores order. A separate sorted copy and check V8 fixed it; only E3 was re-run and the "
   "first output is kept. <b>D4</b>: E2b was added after seeing E2.".format(M("add"), M("imul")))]

def tbl(data, widths, align_right_from=1):
    t = Table(data, colWidths=widths, hAlign="CENTER")
    t.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), "Serif"), ("FONTSIZE", (0, 0), (-1, -1), 8.3),
          ("LINEABOVE", (0, 0), (-1, 0), 0.9, colors.black), ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.black),
          ("LINEBELOW", (0, -1), (-1, -1), 0.9, colors.black), ("TOPPADDING", (0, 0), (-1, -1), 2.2),
          ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("ALIGN", (align_right_from, 0), (-1, -1), "CENTER")]))
    return t

story += [P("4. Results", h1), P("4.1 E1: cache levels and the effective L3", h2)]
b_a = ", ".join(R["e1a_boundaries"]); b_b = ", ".join(R["e1b_boundaries"])
story += [P(f"Latency was flat at {f1(min(w[k][1] for k in FLAT))}–{f1(max(w[k][1] for k in FLAT))} ns up to 48 KiB, the reported L1 size, and jumped to {f1(e1a['64 KiB'][0])} ns at 64 KiB (Fig. 1, Table 1): "
            f"about {f0(cyc(e1a['32 KiB'][0]))} cycles for L1 and {f0(cyc(e1a['256 KiB'][0]))} for L2. The next step came at the reported L2 size, {f1(e1a['2 MiB'][0])} ns at 2 MiB "
            f"(transitional) and {f1(e1a['4 MiB'][0])} ns at 4 MiB. A third step came between 24 and 32 MiB, from {f1(w['24 MiB'][1])} to {f1(w['32 MiB'][1])} ns, and latency stayed near "
            f"{f0(e1a['64 MiB'][0])} ns up to 256 MiB. The pre-registered boundary rule gave {b_a} for E1a and {b_b} for E1b."),
          P(f"The page-size control matters. With 4 KiB pages latency rose from {f1(w['384 KiB'][1])} ns at 384 KiB to {f1(w['1.5 MiB'][1])} ns at 1.5 MiB, although the data still fit in L2; "
            f"with huge pages it stayed at {f1(w['384 KiB'][2])}–{f1(w['1.5 MiB'][2])} ns. This is consistent with TLB cost, and it made the rule report a false boundary at 1.5 MiB in E1a, while E1b "
            f"found the true L2 size of 2 MiB. Huge pages were faster at {R['e1_n_huge_faster']} of {R['e1_n_sizes']} sizes (p &lt; 0.05, uncorrected) and slower at none, by "
            f"{f0(red(w['1 MiB'][1], w['1 MiB'][2]))}% at 1 MiB, {f0(red(w['16 MiB'][1], w['16 MiB'][2]))}% at 16 MiB and {f1(R['h1d_reduction_at_64MiB_pct'])}% at 64 MiB.")]
t1 = [[P("Working set", cellb), P("4 KiB pages, ns [95% CI]", cellb), P("2 MiB pages, ns [95% CI]", cellb), P("Change", cellb)]]
for k, lab in [("32 KiB", "32 KiB (L1)"), ("64 KiB", "64 KiB"), ("256 KiB", "256 KiB (L2)"), ("1 MiB", "1 MiB (L2)"), ("2 MiB", "2 MiB"), ("4 MiB", "4 MiB (L3)"),
               ("16 MiB", "16 MiB (L3)"), ("64 MiB", "64 MiB"), ("256 MiB", "256 MiB")]:
    a, b = e1a[k], e1b[k]
    t1.append([lab, f"{f1(a[0])} [{f1(a[1])}, {f1(a[2])}]", f"{f1(b[0])} [{f1(b[1])}, {f1(b[2])}]", f"{f0(-red(a[0], b[0]))}%"])
story += [KeepTogether([P("<b>Table 1.</b> Latency per dependent load (median of 11 repetitions). Change = huge pages relative to 4 KiB pages.", cap), tbl(t1, [32*mm, 46*mm, 46*mm, 20*mm]), Spacer(1, 6)]),
         KeepTogether([Image("figures/fig1_latency.png", width=145*mm, height=72.5*mm),
                       P("<b>Fig. 1.</b> Latency of dependent loads against working-set size (median, 95% bootstrap interval). Dashed lines: cache sizes reported by the guest.", cap)])]

story += [P("4.2 E2: matrix traversal and an exploratory padding test", h2),
 P(f"Column-major traversal was slower at every size (p = 0.001 in all seven exact paired tests; Table 2, Fig. 2). The ratio was {f1(e2[128]['ratio'])} at N = 128, where the "
   f"64 KiB matrix just exceeds L1, and {f1(e2[512]['ratio'])} at N = 512. It jumped to {f1(e2[1024]['ratio'])} at N = 1024, where the 4 MiB matrix leaves L2, and peaked at "
   f"{f1(e2[4096]['ratio'])} at N = 4096. The vectorised sum was {f1(min(VS))}–{f1(max(VS))} times faster than the scalar one for N ≤ 512 but only "
   f"{f2(e2[8192]['vec_speedup'])} times at N = 8192, near the memory-bandwidth limit.")]
t2 = [[P(h, cellb) for h in ["N", "Matrix, MiB", "Row, vector (ns/elem)", "Row, scalar (ns/elem)", "Column, scalar (ns/elem)", "Column / row [95% CI]"]]]
for n in [128, 256, 512, 1024, 2048, 4096, 8192]:
    r = e2[n]
    t2.append([str(n), f"{r['bytes']/2**20:g}", f2(r["row_vec"]), f2(r["row_scalar"]), f2(r["col_scalar"]), f"{f1(r['ratio'])} [{f1(r['ratio_lo'])}, {f1(r['ratio_hi'])}]"])
story += [KeepTogether([P("<b>Table 2.</b> Median time per element and paired column/row ratio (11 repetitions).", cap), tbl(t2, [14*mm, 22*mm, 30*mm, 28*mm, 32*mm, 36*mm]), Spacer(1, 6)]),
          KeepTogether([Image("figures/fig2_matrix.png", width=145*mm, height=62.5*mm),
                        P("<b>Fig. 2.</b> Left: time per element for the three variants. Right: column/row ratio of the scalar variants (paired, 95% interval).", cap)])]
story += [P(f"In the exploratory test (Table 3), 64 bytes of padding per row cut column-major time by a factor of {f1(e2b[512]['speedup_col_by_padding'])} at N = 512 and "
            f"{f1(e2b[1024]['speedup_col_by_padding'])} at N = 1024, reducing the ratio at N = 1024 from {f1(e2b[1024]['plain_ratio'])} to {f1(e2b[1024]['pad_ratio'])}. At N = 2048 padding made "
            f"it slower (factor {f2(e2b[2048]['speedup_col_by_padding'])}) and at N = 4096 it changed little ({f2(e2b[4096]['speedup_col_by_padding'])}).")]
t3 = [[P(h, cellb) for h in ["N", "Ratio, stride N", "Ratio, stride N + 16", "Speed-up of column-major from padding [95% CI]"]]]
for n in [512, 1024, 2048, 4096]:
    r = e2b[n]
    t3.append([str(n), f1(r["plain_ratio"]), f1(r["pad_ratio"]), f"{f2(r['speedup_col_by_padding'])} [{f2(r['speedup_ci'][0])}, {f2(r['speedup_ci'][1])}]"])
story += [KeepTogether([P("<b>Table 3.</b> Exploratory padding test (all Wilcoxon p ≤ 0.001). Ratio = column/row time; speed-up above 1 means padding helped.", cap), tbl(t3, [16*mm, 34*mm, 38*mm, 62*mm]), Spacer(1, 6)])]

story += [P("4.3 E3: branch misprediction", h2),
 P(f"Branchy code showed the predicted tent shape (Fig. 3): {f2(R['h3a_branchy_p0_ns'])} ns per element at p = 0, a maximum of {f2(R['h3a_branchy_max_ns'])} ns at "
   f"p = {R['h3a_branchy_max_p']:.1f} and {f2(R['h3a_branchy_p1_ns'])} ns at p = 1. Branch-free code stayed between {f2(R['h3b_branchless_min_ns'])} and {f2(R['h3b_branchless_max_ns'])} ns "
   f"for all p. At p = 0.5 the unsorted branchy loop took {f2(e3['branchy_unsorted'])} ns and the sorted one {f2(e3['branchy_sorted'])} ns, a ratio of {f1(R['h3c_branchy_ratio'])} "
   f"[95% CI {f1(R['h3c_branchy_ratio_ci'][0])}, {f1(R['h3c_branchy_ratio_ci'][1])}], Mann–Whitney p = {R['h3c_branchy_mwu_p']:.1e}; the branch-free loop took {f2(e3['branchless_unsorted'])} "
   f"and {f2(e3['branchless_sorted'])} ns (ratio {f2(R['h3c_branchless_ratio'])}, p = {R['h3c_branchless_mwu_p']:.2f}). Sorting leaves the work unchanged and a random branch with p = 0.5 is "
   f"mispredicted about half the time, so the implied penalty is (unsorted − sorted)/0.5 = {f1(R['h3d_penalty_ns'])} ns [{f1(R['h3d_penalty_ci'][0])}, {f1(R['h3d_penalty_ci'][1])}], about "
   f"{f0(R['h3d_penalty_cycles'])} cycles. Branch-free code was faster at every p except p = 0.")]
story += [KeepTogether([Image("figures/fig3_branch.png", width=145*mm, height=62.5*mm),
                        P("<b>Fig. 3.</b> Left: time per element against the passing fraction p. Right: the four variants at p = 0.5.", cap)])]

story += [P("4.4 Outcome of the predictions", h2)]
H = [
 ["H1a", "L1 boundary 32–64 KiB; L2 boundary 1–4 MiB", "64 KiB; 1.5 MiB (2 MiB with huge pages)", "Held"],
 ["H1b", "L1 ≤ 2.5 ns; L2 3–8 ns", f"{f2(R['e1a_plateaus_ns'][0])} ns; {f2(R['e1a_plateaus_ns'][1])} ns", "Held"],
 ["H1c", "256 MiB at least 3× slower than 4 MiB", f"{f2(R['h1c_ratio_256M_over_4M'])}×", "Held"],
 ["H1d", "Huge pages ≥ 10% faster at 64 MiB", f"{f1(R['h1d_reduction_at_64MiB_pct'])}%", "Failed narrowly"],
 ["H2a", "Column/row within 20% of 1 for N ≤ 256; above 2 for N ≥ 2048", f"{f1(e2[128]['ratio'])}, {f1(e2[256]['ratio'])}; {f1(e2[2048]['ratio'])}–{f1(e2[4096]['ratio'])}", "First part failed"],
 ["H2b", "Vectorised ≥ 1.5× faster for N ≤ 512", f"{f1(min(VS))}–{f1(max(VS))}×", "Held"],
 ["H3a", "Tent shape, maximum near p = 0.5", f"maximum at p = {R['h3a_branchy_max_p']:.1f}", "Held"],
 ["H3b", "Branch-free max/min < 1.15", f2(R["h3b_branchless_max_over_min"]), "Held"],
 ["H3c", "Branchy ratio ≥ 1.5; branch-free 0.9–1.1", f"{f1(R['h3c_branchy_ratio'])}; {f2(R['h3c_branchless_ratio'])}", "Held"],
 ["H3d", "Penalty 5–15 ns", f"{f1(R['h3d_penalty_ns'])} ns", "Held"],
]
t4 = [[P(h, cellb) for h in ["ID", "Prediction", "Observed", "Verdict"]]] + [[P(a, cell), P(b, cell), P(c, cell), P(d, cell)] for a, b, c, d in H]
story += [KeepTogether([P("<b>Table 4.</b> Pre-registered predictions and outcomes: 8 held, 1 failed narrowly (H1d), 1 failed in its first part (H2a).", cap),
                        tbl(t4, [12*mm, 70*mm, 52*mm, 28*mm], align_right_from=9), Spacer(1, 4)])]

story += [P("5. Discussion", h1),
 P(f"<b>The reported L3 is not the usable L3 (RQ1).</b> L1 and L2 sizes were recovered exactly, but the guest reported 260 MiB of L3 and latency stepped up between "
   f"24 and 32 MiB. The data cannot say why: the host may partition the cache, other tenants may fill it, or latency in a large distributed cache may grow with distance. "
   f"The practical rule is the same in each case: cache sizes shown inside a VM are not a promise. The page-size control also showed that with 4 KiB pages the TLB "
   f"probably inflated latency inside L2 by {f0(100*(w['1.5 MiB'][1]/w['384 KiB'][1]-1))}% and produced a false boundary. H1d failed narrowly at 64 MiB, but the effect was larger at other "
   f"sizes, so my prediction was placed where the mechanism is weaker; I have not changed it."),
 P(f"<b>Column-major cost is not only capacity (RQ2).</b> The penalty was already {f1(e2[128]['ratio'])}–{f1(e2[512]['ratio'])} times for matrices of 64 KiB to 1 MiB that fit in L2, "
   f"so the first part of H2a failed. Row-major traversal uses every byte of each fetched line and is easy to prefetch; column-major touches one element per line per pass. "
   f"The jump at N = 1024 coincides with the matrix leaving L2, yet padding cut the ratio there from {f1(e2b[1024]['plain_ratio'])} to {f1(e2b[1024]['pad_ratio'])}, so much of the "
   f"jump came from power-of-two strides mapping many rows to the same cache sets [10]. Padding did not help at N = 2048 or 4096. I did not test why; TLB misses and set "
   f"mapping in larger caches are candidates, but without hardware counters this is speculation."),
 P(f"<b>Branches (RQ3).</b> A misprediction cost about {f1(R['h3d_penalty_ns'])} ns, roughly {f0(R['h3d_penalty_cycles'])} cycles, consistent in magnitude with the pipeline-flush "
   f"cost described in textbooks [1]. With unpredictable data the branch-free version was about {f0(R['h3c_branchy_ratio'])} times faster and data-independent. This holds for a simple "
   f"loop and one compiler; a branch-free version can lose when it lengthens a dependency chain."),
 P("<b>Limitations.</b> (1) One machine, one session and 11 repetitions per cell: other hosts or days can give other numbers, and only the shapes should be expected to "
   "transfer. (2) The guest cannot pin the core frequency, so nanoseconds are the primary results and cycles are approximate. (3) No hardware counters were available, so "
   "mechanisms are inferred from controlled variants, not observed. (4) Only 32-bit integers, one compiler and mostly power-of-two sizes were tested. (5) E2b is exploratory. "
   "(6) The pre-registration is a git commit by the author of the code, not an independent registry: it shows the order of events but cannot prove it.")]

story += [P("6. Conclusion", h1),
 P(f"On a virtualised Xeon core, software-only latency measurements recovered the L1 and L2 sizes exactly, but the usable L3 was about 24–32 MiB, not 260 MiB. Column-major "
   f"traversal cost {f1(e2[128]['ratio'])} to {f1(MX)} times more than row-major, partly through power-of-two strides that 64 bytes of padding removed at some sizes. A mispredicted "
   f"branch cost about {f0(R['h3d_penalty_cycles'])} cycles and branch-free code removed the data dependence. Controls that isolate one cause at a time, and sanity checks on the shape "
   f"of results, were essential. Future work should repeat the study on several machines with hardware counters, add non-power-of-two sizes and blocked traversal, and use an independent registry.")]

story += [P("Data and code availability", h1),
 P(f"All material is available at {REPO}: the protocol (PROTOCOL.md, commit eb29a21), deviation log, C sources, raw CSV files, the buggy first E3 output, the disassembly, "
   f"the analysis script, figures and the source of this paper. Running {M('./run_all.sh')} repeats all measurements (about 15 minutes), {M('python3 analysis/analyze.py')} "
   f"recomputes tables and figures, and {M('python3 paper/build_paper.py')} rebuilds this PDF.")]

story += [P("Declaration of Generative AI and AI-Assisted Technologies", h1),
 P("Generative AI was used as an assistant. Claude (Anthropic, Claude Sonnet 5.5, used in the Claude chat application with code execution) proposed the research design, wrote the "
   "C benchmarks, the analysis script and the manuscript builder, ran the measurements in its own execution environment, produced the figures and drafted this text, including "
   "the disassembly checks, the deviation log and the discovery of the E3 bug. No AI model is the object of study. All numbers were computed by the analysis script from the "
   "raw files in the repository, and the hardware described is that of the AI's execution environment, not of the author's computer. The author submitted the paper under his own "
   "name and takes responsibility for its content.")]

refs = [
 "J. L. Hennessy and D. A. Patterson, <i>Computer Architecture: A Quantitative Approach</i>, 6th ed. Cambridge, MA, USA: Morgan Kaufmann, 2019.",
 "U. Drepper, “What every programmer should know about memory,” Red Hat, Inc., Nov. 2007.",
 "L. McVoy and C. Staelin, “lmbench: Portable tools for performance analysis,” in <i>Proc. USENIX Annual Technical Conf.</i>, San Diego, CA, USA, 1996, pp. 279–294.",
 "K. Yotov, K. Pingali, and P. Stodghill, “Automatic measurement of memory hierarchy parameters,” <i>ACM SIGMETRICS Perform. Eval. Rev.</i>, vol. 33, no. 1, pp. 181–192, 2005.",
 "D. Molka, D. Hackenberg, R. Schöne, and M. S. Müller, “Memory performance and cache coherency effects on an Intel Nehalem multiprocessor system,” in <i>Proc. PACT</i>, 2009, pp. 261–270.",
 "T. Mytkowicz, A. Diwan, M. Hauswirth, and P. F. Sweeney, “Producing wrong data without doing anything obviously wrong!,” in <i>Proc. ASPLOS</i>, 2009, pp. 265–276.",
 "A. Georges, D. Buytaert, and L. Eeckhout, “Statistically rigorous Java performance evaluation,” in <i>Proc. OOPSLA</i>, 2007, pp. 57–76.",
 "T. Hoefler and R. Belli, “Scientific benchmarking of parallel computing systems: Twelve ways to tell the masses when reporting performance results,” in <i>Proc. SC '15</i>, 2015, Art. no. 73.",
 "T.-Y. Yeh and Y. N. Patt, “Two-level adaptive training branch prediction,” in <i>Proc. MICRO-24</i>, 1991, pp. 51–61.",
 "M. S. Lam, E. E. Rothberg, and M. E. Wolf, “The cache performance and optimizations of blocked algorithms,” in <i>Proc. ASPLOS-IV</i>, 1991, pp. 63–74.",
 "A. Fog, “Instruction tables: Lists of instruction latencies, throughputs and micro-operation breakdowns,” Technical University of Denmark. [Online]. Available: https://www.agner.org/optimize/",
 "S. Sattolo, “An algorithm to generate a random cyclic permutation,” <i>Inf. Process. Lett.</i>, vol. 22, no. 6, pp. 315–317, 1986.",
 "Linux kernel documentation, “Transparent Hugepage Support.” [Online]. Available: https://www.kernel.org/doc/html/latest/admin-guide/mm/transhuge.html",
 "B. A. Nosek, C. R. Ebersole, A. C. DeHaven, and D. T. Mellor, “The preregistration revolution,” <i>Proc. Natl. Acad. Sci. USA</i>, vol. 115, no. 11, pp. 2600–2606, 2018.",
 "B. Efron, “Bootstrap methods: Another look at the jackknife,” <i>Ann. Statist.</i>, vol. 7, no. 1, pp. 1–26, 1979.",
 "F. Wilcoxon, “Individual comparisons by ranking methods,” <i>Biometrics Bulletin</i>, vol. 1, no. 6, pp. 80–83, 1945.",
 "H. B. Mann and D. R. Whitney, “On a test of whether one of two random variables is stochastically larger than the other,” <i>Ann. Math. Statist.</i>, vol. 18, no. 1, pp. 50–60, 1947.",
]
story += [P("References", h1)] + [P(f"{i}. {r}", ref_s) for i, r in enumerate(refs, 1)]

class NumberedCanvas(canvas.Canvas):
    def __init__(self, *a, **k):
        super().__init__(*a, **k); self._saved = []
    def showPage(self):
        self._saved.append(dict(self.__dict__)); self._startPage()
    def save(self):
        n = len(self._saved)
        for st in self._saved:
            self.__dict__.update(st); self.setFont("Serif", 8); self.setFillColor(colors.HexColor("#555555"))
            self.drawCentredString(A4[0] / 2, 10 * mm, f"{SHORT} · {self._pageNumber} / {n}")
            super().showPage()
        super().save()

doc = BaseDocTemplate("paper/Maksym_Nikulin_77459.pdf", pagesize=A4, leftMargin=20*mm, rightMargin=20*mm, topMargin=18*mm, bottomMargin=20*mm,
                      title=TITLE, author="Maksym Nikulin (ID 77459)", subject="Student Research Challenge")
doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")])])
doc.build(story, canvasmaker=NumberedCanvas)
print("built", REPO)
