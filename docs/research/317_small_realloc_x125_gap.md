<!-- Task #317 — 2026-12-06 -->
# 317 — Small-block realloc chain x1.25 (64 B to 96256 B): why Sefer is 1.35–1.55× slower than mimalloc on AMD hosts and faster on Intel hosts

Type: research / analysis. Reading of source and of committed data only; nothing was built, run or measured for this note. No product change.

Evidence levels: **meas** = read from committed raw records or reports; **src** = stated by source code; **calc** = computed from a formula without a runtime oracle; **hyp** = hypothesis.

## 0. Verdict

1. **No code lever is justified yet (DESIGN-ONLY).** Growth inside the current slot is not available: every step of the chain crosses a size class (calc), and the in-place fast path requires equal classes (src). The cross-class tail extension (OPT-H) is diagnostic only today.
2. **The strongest lead is not the copy but the first touch of memory.** Sefer's timed phase takes 143 minor faults (cold) or 128 (warm) in 4 KiB pages against 1 for mimalloc, whose timed phase gains one 2 MiB huge page (meas, §3). The whole gap on the AMD host of P315 run 1 (47 µs per chain) equals the cost of 143 faults at about 0.33 µs each (calc, §4). The sign inversion on Intel would follow if clearing one huge page is dearer there than 143 small faults (hyp). This is testable without touching the allocator (§6).
3. **An open product question comes out of it:** the default setting `huge_page_after_segments = 1` advises the first small segment with `MADV_HUGEPAGE` (README), yet `AnonHugePages` of the Sefer arms is 0 in every phase of the x1.25 cells (meas). Why the hint does not produce a huge page in this probe is not established here.
4. THP advice for Large blocks does not apply (advised bytes 0, `sefer-thp` / `sefer` between 0.965 and 1.010 with intervals containing 1).

## 1. The chain and the copy volume

1. The probe (`examples/p313_fault_probe.rs`, cell `realloc-x1p25-1mib-copied`) starts at 64 B and grows by `ceil(old * 5 / 4)` rounded up to 8 B for at most 32 steps; it ends at 96256 B (about 94 KiB), not at 1 MiB as the historical cell name says (calc; Σ old requests = 384352 B, Σ new requests = 480544 B).
2. The last five steps copy 258840 B of the 384352 B (67.3%: 31536 + 39424 + 49280 + 61600 + 77000); steps 1–27 copy 125512 B. This is a share of bytes, not a speed-up forecast.
3. Sefer copies `min(old, new) = old` per step, so 384352 B in total (calc). mimalloc copies `min(newsize, usable_size_of_old_block)` (`mi_realloc` in the v3 sources bundled with `libmimalloc-sys` 0.1.49), so its volume depends on bin capacities; a model of the bundled bins gives about 417 kB. **That figure is a model, not a measurement** (`copied_bytes` is `null` by the probe's contract), so the two volumes are not shown to differ by more than a few percent.
4. Both allocators move the pointer on all 32 steps: `moved` is 32 in all 54 records per arm, cell and run, for `sefer`, `sefer-thp` and `mi`, in all three P315 runs (meas, recomputed from `docs/perf/p315/run*/data/raw.jsonl.gz`). The explanation "mimalloc stays in place more often" is therefore excluded by data.

## 2. Mechanism

1. Sefer: `HeapCore::realloc` tries the in-place fast path (OPT-F), which returns the same pointer only when the old and new size classes are equal (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs:289-304`; the comment at `:211-239` explains why equality and not "fits" is required for shrink). The class table (`crates/core/sefer-segment/src/support/size_classes.rs`) is geometric with ratio 5/4, so each x1.25 step crosses a class boundary; the chain stays far below the small-class maximum (about 253 KiB per the documentation), so no Large block is involved. Every step is alloc, copy `old` bytes, free.
2. OPT-H (cross-class tail growth) only observes today (`realloc_fastpath.rs:305-413`); its earlier hit rates of 0 of 320 and 0 of 20 (`docs/perf/R21_2_OPT_H_STAGE1_HIT_RATE.md`) come from another workload shape and are not transferred to this chain.
3. Fast-path declines: 32 per timed chain in P313 and 44 in the warm P314/P315 records (32 timed plus 12 from the warm-up chain, calc); `moved` stays 32.

## 3. Data

Ratios of time per operation, geometric mean with 95% interval; below 1 Sefer is faster. The P315 rows are **`sefer-thp` / `mi`**; the `sefer-thp` arm took no advice for these cells (advised bytes 0) and its ratio to `sefer` is 0.991 [0.956; 1.027], 1.003 [0.951; 1.057], 0.965 [0.922; 1.010] (cold) and 0.999, 0.971, 1.010 (warm), all intervals containing 1, so it stands for default Sefer here. The P313 row is `sefer` / `mi`.

| run | host | cold | warm | source |
|---|---|---:|---:|---|
| P315 run 1 | AMD EPYC 9V45 | 1.388 [1.306; 1.475] | 1.348 [1.285; 1.415] | `docs/perf/p315/p315_summary.md` |
| P315 run 2 | Intel Xeon 6975P-C | 0.735 [0.680; 0.793] | 0.627 [0.599; 0.656] | same |
| P315 run 3 | AMD EPYC 7763 | 1.543 [1.458; 1.632] | 1.527 [1.465; 1.591] | same |
| P313 | Intel Xeon 8370C | 0.684 [0.528; 0.886] | 0.653 [0.572; 0.747] | `docs/perf/p313/p313_report.md` |

Timed phase per launch, medians over 54 launches (P315, committed reports and raw records): minor faults 143 (cold) and 128 (warm) for both Sefer arms against 1 for mimalloc on all three hosts; major faults 0; resident-set delta 536 KiB (cold) and 492 KiB (warm) for Sefer against 2048 KiB for mimalloc; `AnonHugePages` delta 0 for Sefer and 2048 KiB for mimalloc. Median `stime_us` of the timed phase (raw records; `getrusage` integer microseconds, coarse):

| run | arm: sefer / sefer-thp / mi | cold | warm |
|---|---|---:|---:|
| 1 (AMD 9V45) | stime_us | 232 / 229 / 183 | 233.5 / 231.5 / 191.5 |
| 2 (Intel 6975P-C) | stime_us | 0 / 164 / 240.5 | 157.5 / 157 / 263 |
| 3 (AMD 7763) | stime_us | 323 / 329.5 / 240.5 | 334 / 322.5 / 254.5 |

The system-time medians are of the size of the whole timed phase and quantised (the run-2 cold median of `sefer` is 0 while `sefer-thp`, the same code, shows 164), so they are read only for sign: Sefer above mimalloc on both AMD hosts, below on the Intel host, the same sign as the time ratio. The P313 and P314 reports show the same sign (`docs/perf/p313/p313_report.md`, `docs/perf/p314/run*/p314_report.md`).

## 4. What the data establish and what they do not

1. Established (meas): the sign of the gap follows the host type (AMD slower, Intel faster) in P313 and in all three P315 runs (two AMD and two Intel processor models); the number of moves is equal for all arms; the fault counts are equal across hosts and differ from mimalloc's by two orders of magnitude; THP advice for these cells is zero.
2. Arithmetic (calc), P315 run 1, cold: `sefer` 5195 ns per op and `mi` 3715 ns per op over 32 steps give 166 µs and 119 µs per timed chain, a gap of 47 µs. 143 faults would explain it at 0.33 µs each. The cost of a 4 KiB anonymous minor fault including the page clearing is commonly of the order of a few tenths of a microsecond; that was **not measured here**. Equal fault counts on AMD and Intel exclude "more faults on AMD", but not "a fault or a huge-page clear costs differently on the two hosts"; the data do not separate the two.
3. The warm cell still takes 128 faults although the warm-up chain has just touched larger blocks: freed small-segment memory is evidently not reused without a fault in the timed chain (reason not established; candidates are the release or decommit policy of empty small segments and the per-class carve of fresh pages).
4. Not separated by any committed run: processor and cache model, kernel and virtualisation, host load, microcode; the runs are different jobs on different hosts.
5. In the P308/P314 gate the copied-versus-untouched split (3.8× against 0.33×) shows that the canary accesses of the copied variant matter, but the gate aggregates patterns with a warm-up and is not comparable with this probe; the canary also writes the new tail and so changes page state before the next copy.

## 5. Hypotheses by strength of evidence

| # | Hypothesis | Evidence | Test | New data |
|---|---|---|---|---|
| 1 | The gap is the first-touch cost: 143 four-KiB faults of Sefer against one 2 MiB huge-page fault of mimalloc, and their relative cost differs between AMD and Intel hosts | fits equal counts, the sign inversion and the system-time sign; arithmetic of §4 item 2; no direct measurement | fault-cost microprobe (§6 item 1) on both host types; a Sefer arm whose pages are already resident | yes, small |
| 2 | Copy and cache behaviour differ by microarchitecture (memcpy path, L2/L3, frequency) | possible; no counters | cycle and LLC counters on identical binaries, or a copy-only loop of 64–96 KiB blocks | yes, if CI permits PMU access |
| 3 | Host and environment confounding | real (different jobs, hosts, runs) | same-host paired run of both arms on one AMD and one Intel host | yes |
| 4 | Different copy volumes | at most a few percent by the model (§1 item 3); cannot invert the sign | per-step usable-size oracle for mimalloc | optional |
| 5 | THP advice | refuted for Sefer (advised bytes 0, ratio 0.97–1.01) | done in P315 | no |

## 6. Minimal probe (plan, no code)

1. **Fault-cost microprobe, no allocator:** one process per measurement; time (a) first touch of 143 distinct 4 KiB pages in a fresh anonymous mapping, (b) first touch of one 2 MiB region advised `MADV_HUGEPAGE` under system mode `madvise`, (c) the same regions already resident; one AMD and one Intel host, nine repetitions each, observed `AnonHugePages` as the activation oracle. Decision rule fixed beforehand: hypothesis 1 holds if (a) minus (c) is at least 70% of the Sefer-minus-mimalloc gap on the AMD hosts and (b) minus (c) exceeds (a) minus (c) on the Intel host.
2. **Why the default hint gives no huge page here:** read the `huge_page_after_segments` handling and the small-segment reservation path for the reason `AnonHugePages` stays 0 (first segment skipped, hint applied after the first touch, alignment of the hinted range, or the sidecar prefix); `dbg_thp_hinted_small_segments` (internals) is the oracle.
3. Per-step records (class, pointer moved, bytes copied, minor faults) belong in a second, untimed launch of the same chain: reading `getrusage` between steps perturbs the timed run. The three-arm launch order of `docs/perf/p313/p313_driver.py` (six permutations) already covers two timed arms plus an instrumented one.

## 7. Levers, if hypothesis 1 holds (not measured, not proposed for implementation here)

1. Make the first small segment of a process reliably huge-page backed (the hint of §6 item 2) or pre-fault the carve area on reservation.
2. Retain freed small-segment pages across free in the chain's size range (the retention policy of lever F).

Each has a resident-set cost (up to 2 MiB per hinted segment, README) that the wild and phase judges (#316) must price first.

## 8. Sources

`examples/p313_fault_probe.rs`; `docs/perf/p313/p313_report.md`; `docs/perf/p314/run{1,2,3}/p314_report.md`; `docs/perf/p315/p315_summary.md`, `docs/perf/p315/run{1,2,3}/p315_report.md` and `data/raw.jsonl.gz`; `docs/perf/P308_NONG1_STANDING.md`; `docs/perf/R21_2_OPT_H_STAGE1_HIT_RATE.md`; `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/realloc_fastpath.rs`; `crates/core/sefer-segment/src/support/size_classes.rs`; `crates/core/sefer-registry/src/registry/heap_core/free/realloc.rs`; README, the small-segment huge-page hint; mimalloc v3 sources (`alloc.c`, `init.c`, `page-queue.c`) of `libmimalloc-sys` 0.1.49 from the local registry cache.
