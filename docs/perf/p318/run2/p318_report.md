# P318 first-touch probe — huge-page first-touch cost (paired vs resident controls)

Derived only from the p318 raw JSONL, the same-job p313 raw JSONL and
machine.txt (one child process per cell run, ONE p318 binary; sha256
`ac3987c2a20501b4399e01c320db247bebbebc6f865504db6a4da0addb7ed804`; p313 binary sha256 `946fcba685cc08417f062b2eaefec3aedd69f76b4645712edee0aa8e45921202`).

HEAD `f8faad5e847d53a630b4561d9593cb95cacc795b`, rustc 1.100.1 (20ddd0171 2026-11-25), CPU: AMD EPYC 9V74 80-Core Processor (4 logical cores), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux,
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; probe thp_mode_raw must equal this raw line exactly).
9 repetitions x 4 cells (small143 / huge1 / resident143 /
resident_huge1), 36 records: manifest order rotated by rep index,
every cell once per rep at every launch position. Decision inputs
use data.ns_total — elapsed ns for ONE FULL TIMED CYCLE — per-cell
medians and paired differences vs the control; ns_per_cycle is
descriptive only (page denominators differ, 143 vs 512). Per-cell
ratio vs its resident control: per-rep PAIRED log ratios of
ns_total, geometric mean with a 95% two-sided Student-t interval,
t chosen for the ACTUAL df (full n_pairs = 9 -> df 8, t = 2.306; df 1..8 -> t = 1:12.706, 2:4.303, 3:3.182, 4:2.776, 5:2.571, 6:2.447, 7:2.365, 8:2.306); a single surviving pair (n=1) has no interval.

Huge-activation rule: a huge-cell sample is accepted only if
`huge_not_obtained` is false AND `huge_activation_kb_delta`
(pre-pretouch window) is exactly +2048 KiB AND the timed minflt is
in [0, 8]; huge1 additionally requires the timed AnonHugePages
delta >= +2048 KiB. resident_huge1 has a pre-pretouch activation
(+2048) and its TIMED delta may be 0; a timed delta >= +2048 means
activation was observed ONLY during the timer -> REJECTED (pre-
touch disproved). Rejected huge samples are counted separately and
NEVER mixed into the statistics or the decision. Touch asymmetry:
small143/resident143 do 143 timed writes; huge1/resident_huge1 do
EXACTLY ONE timed write each (controls pre-touch 512 pages BEFORE
the timer); ns_total compares one full timed cycle per cell.
Minflt oracle: small143 [100, 200]; huge1, resident143,
resident_huge1 [0, 8].

| cell | pages | touches | accepted | rejected | median ns (full cycle, ns_total) | median ns/cycle (normalized, descriptive) | minflt med | majflt med | ratio vs control gm [95% CI] |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| small143 | 143 | 143 | 9 | 0 | 229946 | 1608 | 145 | 0 | 206.727 [193.443; 220.923] (n=9, df=8, t=2.306) |
| huge1 | 512 | 1 | 9 | 0 | 73330 | 73330 | 3 | 0 | 711.280 [654.080; 773.482] (n=9, df=8, t=2.306) |
| resident143 | 143 | 143 | 9 | 0 | 1132 | 7 | 2 | 0 | — |
| resident_huge1 | 512 | 1 | 9 | 0 | 100 | 100 | 2 | 0 | — |

Separately counted rejected huge samples (excluded from ALL statistics above and from the decision):

- none

P313 preregistered gap source (same job, cells
`realloc-x1p25-1mib-copied` and `realloc-x1p25-1mib-copied-warm`, exactly 9 sefer + 9 mi each):
per-rep paired mean difference of ns_per_op x 32. Cold and warm are
reported separately (never averaged): cold gap 183889.9 ns, warm gap 155198.9 ns.

Decision:
- Host class: AMD. PREREGISTERED rule (cold comparator): a_minus_c = 228814.0 ns (median small143 full-cycle ns_total - median resident143 full-cycle ns_total) vs threshold 0.7 x p313 cold gap (ns_per_op x 32 steps, per chain) = 128722.9 ns -> rule MET: hypothesis 1 confirmed on this host. Warm-gap corroboration (descriptive only): threshold would be 108639.2 ns -> met on the warm cell.

a_minus_c = 228814 ns (median small143 ns_total - median resident143 ns_total; one full timed cycle each, 143 vs 143 touches), b_minus_c = 73230 ns (median huge1 ns_total - median resident_huge1 ns_total; one full timed cycle each, EXPLICITLY ASYMMETRIC touches: exactly 1 vs 1 timed write). ns_per_cycle medians above feed no decision.

Notes: the missing-comparator rejection does NOT imply a physical
huge-page price; smaps nulls mean unavailable, never 0; the warm
p313 gap is descriptive only — the threshold uses the cold cell.
