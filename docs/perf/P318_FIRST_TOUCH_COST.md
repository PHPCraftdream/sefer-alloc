# P318 — the first touch of 4 KiB pages is 79 to 90% of the Sefer x1.25 realloc chain on every host; on AMD it is more than the whole gap to mimalloc

`bench` — measurement only. This report changes no code, no default and no feature. Research note 317 (`docs/research/317_small_realloc_x125_gap.md`) named the first touch of fresh memory as the strongest unmeasured lead for the x1.25 realloc chain (64 B to 96256 B, small segments): Sefer takes 143 minor faults in 4 KiB pages against 1 for mimalloc, whose timed phase gains one 2 MiB huge page. The probe `examples/p318_first_touch_probe.rs` measures the price of exactly those first touches without any allocator, in the same CI job as the P313 probe that measures the gap. The decision rule was fixed in the reducer before any data: the lead holds on an AMD host if the first touch of 143 small pages costs at least 70% of the same-job `sefer - mi` gap of the chain, and on an Intel host if one huge-page first touch costs more than the 143 small ones. Four runs on four hosts, system THP `madvise` on all (read, never changed). The decision about any default stays with the owner.

## 0. Verdict

1. **On all three AMD hosts the lead is confirmed.** The first touch of 143 fresh 4 KiB pages (`a-c`: the 143-touch cell minus its resident control) costs 1.24, 2.07 and 3.03 times the cold gap of the chain in the same job, so the rule of at least 0.7 is met three times (section 2, host table). One touch costs 1 138 to 1 622 ns on these hosted virtual machines.
2. **The Intel part of the rule is rejected.** On the Intel Xeon 8573C one huge-page first touch (`b-c`) costs 95 158 ns and the 143 small touches 202 858 ns, so the huge-page price is not the higher one; the rule's Intel clause is not met. The sign inversion on Intel hosts (Sefer faster than mimalloc, P314 and P315) is therefore **not** explained by the relative price of the first touch. In this run the Sefer chain is not the odd one out: the mimalloc cold chain takes 288 804 ns here against 113 622 to 156 361 ns on the AMD hosts, while Sefer's takes 246 185 ns. Why mimalloc's chain is slower on this host is not established here.
3. **The first touch is the bulk of the Sefer chain everywhere, Intel included.** `a-c` is 0.79 to 0.90 of the Sefer cold chain on all four hosts. Everything else in the Sefer chain, the copies included, is the remaining 0.10 to 0.21 of it.
4. **A calculation, not a measurement:** if the 143 small first touches were replaced by one huge-page first touch, the Sefer cold chain would be 0.58, 1.05, 0.48 and 0.90 of the mimalloc cold chain on the four hosts (section 2, last two columns of the chain table): faster on three, at about par on the fourth. The calculation assumes that the two measured prices carry over to the allocator's own pages and ignores the resident-set price of a huge page; it is the hypothesis the lever experiment (#319) is built to test.
5. **The cause of the missing huge pages, from source reading (not measured):** `AnonHugePages` of Sefer is 0 in the x1.25 cells because the chain lives entirely in the primordial small segment, which `bootstrap::primordial()` reserves without any advice and which serves as the first small segment, while `huge_page_after_segments` (default 1) advises only ordinary small segments reserved later (`docs/research/318_small_segment_thp_hint.md`).
6. **Limits.** Hosted 4-vCPU virtual machines (nested paging makes a fault dearer than on bare metal); the chain of the P313 probe, not a production workload; one probe process per launch, nine repetitions per cell; the per-touch cost of section 2 is a median difference, not a fault-by-fault trace. **Not measured:** the lever itself, system THP `always`, the installed `#[global_allocator]` path, hosts beyond these four, and why mimalloc's chain is slower on the Intel host.

## 1. What was measured

Measurement branch `p318-measure2-20261206` (workflow slot `g1-leafpool-paired.yml`, manual dispatch; head `f8faad5e847d53a630b4561d9593cb95cacc795b`; the slot as it ran is `docs/perf/p318/measurement_branch.patch`), four dispatches of the same head: runs `47692743365`, `47693326019`, `47693330691`, `47693336499`. One job per run builds the P313 fault probe and the P318 probe in release mode (`production,alloc-stats,internals`), runs the P313 x1.25 cells (`realloc-x1p25-1mib-copied` cold and warm, arms `sefer` and `mi`, nine repetitions) and the four P318 cells in the same job on the same host, reduces and re-checks both with `docs/perf/p318/p318_reducer.py`.

1. **Cells of the probe** (one process per launch, no allocator, direct `mmap`, `madvise`, `munmap`): `small143` 143 first touches of fresh 4 KiB pages advised `MADV_NOHUGEPAGE`; `huge1` one write into a fresh 2 MiB-aligned region advised `MADV_HUGEPAGE`; `resident143` and `resident_huge1` the same writes on pages touched before the timer (huge backing confirmed before the timer). Timed minor faults are checked in the reducer (143 touches: 100 to 200; the others 0 to 8); a huge cell whose backing was not obtained is rejected and counted, none was rejected in these runs.
2. **Statistics.** Per cell the median of the full timed cycle `ns_total` over nine launches; `a-c` and `b-c` are differences of medians; the chain gap is the per-repetition paired difference of `ns_per_op` times 32, averaged over nine. Recomputed independently from the raw records of run 1 and checked equal to the reducer's figure before this report was written.
3. **A defect found by these runs, fixed here.** The reducer of the CI jobs matched the host class case-sensitively and printed "undetermined" for the Intel host, whose model reads `INTEL(R) XEON(R)`; it also worded the threshold as "gap x 32" although the gap already is per 32-step chain. Both are fixed in `docs/perf/p318/p318_reducer.py`; the committed per-run reports are regenerated from the committed raw records with the fixed reducer (`--check` byte-identical), and the unmodified CI reports are kept beside them as `data/ci_report.md`. The numbers do not differ.
4. **Entry point under test:** raw memory mappings in the probe; the allocators run through direct `GlobalAlloc` calls in the P313 probe (no `#[global_allocator]`), as in P311 to P315.

## 2. Tables

The tables follow (`docs/perf/p318/p318_summary.md`, byte-identical to the output of `p318_summary.mjs`; CSV `p318_summary.csv`; per-run reports `run1/` to `run4/`).

All figures are derived by `p318_summary.mjs` from the committed per-run records; times are medians in ns, gaps are `sefer - mi` per 32-step chain (paired per repetition, mean over nine).

Host table:

| run | CI run | host | cold gap sefer-mi (ns) | warm gap (ns) | a-c: 143 first touches (ns) | a-c per touch (ns) | b-c: one huge-page first touch (ns) | a-c / cold gap | rule outcome |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| run1 | 47692743365 | AMD EPYC 7763 64-Core Processor | 112 121 | 105 866 | 231 923 | 1 622 | 52 849 | 2.07 | AMD: MET (a-c >= 0.7 x gap = 78 484) |
| run2 | 47693326019 | AMD EPYC 9V74 80-Core Processor | 183 890 | 155 199 | 228 814 | 1 600 | 73 230 | 1.24 | AMD: MET (a-c >= 0.7 x gap = 128 723) |
| run3 | 47693330691 | INTEL(R) XEON(R) PLATINUM 8573C | -47 785 | -110 404 | 202 858 | 1 419 | 95 158 | n/a (gap below 0) | Intel: NOT met (b-c > a-c) |
| run4 | 47693336499 | AMD EPYC 9V45 96-Core Processor | 53 668 | 44 977 | 162 717 | 1 138 | 83 587 | 3.03 | AMD: MET (a-c >= 0.7 x gap = 37 568) |

Chain time of the two arms in the same job (x1.25 chain, 32 steps, median of 9 launches, ns per chain):

| run | host | sefer cold | mi cold | sefer warm | mi warm | a-c as share of the sefer cold chain | calc: sefer cold chain with one huge-page first touch instead of the 143 small ones (cold - a-c + b-c) | calc ratio to mi cold |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| run1 | AMD EPYC 7763 64-Core Processor | 269 001 | 156 361 | 266 055 | 156 932 | 0.86 | 89 927 | 0.58 |
| run2 | AMD EPYC 9V74 80-Core Processor | 291 167 | 128 834 | 277 768 | 130 376 | 0.79 | 135 583 | 1.05 |
| run3 | INTEL(R) XEON(R) PLATINUM 8573C | 246 185 | 288 804 | 212 315 | 307 077 | 0.82 | 138 485 | 0.48 |
| run4 | AMD EPYC 9V45 96-Core Processor | 181 795 | 113 622 | 162 867 | 133 342 | 0.90 | 102 665 | 0.90 |

Probe cells, median full timed cycle (ns) and minor faults (median), nine repetitions each:

| run | small143 ns / faults | huge1 ns / faults | resident143 ns / faults | resident_huge1 ns / faults |
|---|---|---|---|---|
| run1 | 233 014 / 145 | 52 939 / 3 | 1 091 / 2 | 90 / 2 |
| run2 | 229 946 / 145 | 73 330 / 3 | 1 132 / 2 | 100 / 2 |
| run3 | 203 160 / 145 | 95 300 / 3 | 302 / 2 | 142 / 2 |
| run4 | 163 708 / 145 | 83 687 / 3 | 991 / 2 | 100 / 2 |


## 3. Reproduction

1. `gh workflow run g1-leafpool-paired.yml --ref p318-measure2-20261206` (the branch is deleted after this report; re-create it by applying `docs/perf/p318/measurement_branch.patch` to the probe tree of this repository and dispatch). A dispatch lands on whichever host type the hosted pool gives; the host class is read from `machine.txt`.
2. Per run: `py -3 -I docs/perf/p318/p318_reducer.py <run>/data/p318_raw.jsonl.gz --p313 <run>/data/p313_raw.jsonl.gz --report <run>/p318_report.md --csv <run>/p318_summary.csv` (add `--check` to compare), and `node docs/perf/p318/p318_summary.mjs --dir docs/perf/p318 --check docs/perf/p318` for the cross-run tables.
