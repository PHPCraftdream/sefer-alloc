# P287 — hot-row mirror S1: the perf-gate is red, NO-GO as implemented

`bench` — measurement only. The measured change (draft PR 386, head `56db44fb`, never merged, closed after this report) is stage S1 of
`docs/research/279_hot_segment_state_design.md`: a write-once `{kind, slot}` mirror in primordial metadata, read by the own-free lane and by the
discovery candidate checks, with the segment header kept as the authority and the fallback. This report changes no code; it records what the
perf-gate measured and what follows from it.

## 0. Verdict

1. **The per-operation instruction gate is red in both rows.** In each row 76 of the 106 benches change; 11 (thin-LTO) and 9 (no-LTO) exceed the
   +10% limit; the largest increase is `oscillating_live_set_16b` at +19.63% (thin-LTO) and +19.62% (no-LTO) (§2).
2. **The increase is on the free side, not on the allocation hit.** The largest increases are on free-path benches (`oscillating_live_set_16b`,
   `small_churn_16b_2n`, `recycle_alloc_free_*`, `cold_alloc_free_*`, `dealloc_free_only_1088_16b_n1024`: +10.2% to +19.6%); `growth16_n` and
   `growth16_2n` rise by 8.84% and 8.85% (thin-LTO) and 8.77% and 8.78% (no-LTO) (§2). The allocation hit path does not move:
   `alloc_magazine_hit_only_16b` minus `alloc_magazine_prefill_only_16b` is 148 Ir in the base and in the head, in both rows (thin-LTO 8936 − 8788
   and 9816 − 9668; no-LTO 8541 − 8393 and 9376 − 9228). The alloc-only benches rise by a constant, +880 Ir in thin-LTO (+904 for the zeroed
   prefill bench) and +835 Ir in no-LTO, which reads as the cost of building the mirror when the heap is created (a reading, not a counter).
3. **Why this is a NO-GO and not a tuning round.** The acceptance of the stage is a per-operation Ir delta of exactly zero on the hot path, because
   the expected gain (fewer cache-conflict misses on the segment header line in the growth scenarios) is a simulated one and a wall-time effect of
   such placement changes has been NULL before (P221). A mirror lookup with slot and kind validation costs instructions that a single header load
   did not; the author of the change had estimated +3–6 Ir per memo-hit free by reading the code. The gate does not isolate a per-free figure,
   but the free-path benches rise by 10% to 20%.
4. **Not measured.** The paired cache simulation of G1 and `g1-wild-judge` were not run: the acceptance order puts the Ir gate first and it failed.
   The two `production allocator comparison` jobs of the same run also failed; their logs are not part of this report.
5. **What this does not close.** The placement of the hot per-segment state is still the open lever of item 160. A variant that carries the kind
   (or its validity) inside a structure the free lane already reads, the memo entry, would add a register compare and no load; it is not
   implemented and not measured.

## 1. What was measured

Perf-gate (`perf-gate.yml`, manual dispatch) run `47269878951` on branch `p287-hot-row-mirror-20261203`, head `56db44fb`, against the baseline
the workflow builds from `main` (`16887217` at the time). The two instruction-count rows are the jobs `instruction-count regression gate`
(thin-LTO, job `144829602438`) and `instruction-count regression gate (no-LTO, user-default codegen)` (job `144829603546`); each reports 106
benches with `Instructions: <head>|<base>` from iai-callgrind. Raw job logs (gzip, home paths replaced): `docs/perf/p287/perfgate_thin.log.gz`,
`docs/perf/p287/perfgate_nolto.log.gz`. One run, one head: iai-callgrind counts are deterministic, so there are no repetitions.

## 2. Instruction counts

**thin-LTO: benches that changed (76 of 106), sorted by relative change; over the +10% limit are marked**

| bench | base Ir | head Ir | delta Ir | delta % (delta / base) | over limit |
|---|---:|---:|---:|---:|---|
| oscillating_live_set_16b | 20284 | 24265 | +3981 | +19.63% | **yes** |
| small_churn_16b_2n | 10734 | 12333 | +1599 | +14.90% | **yes** |
| recycle_alloc_free_256x16b | 43968 | 50248 | +6280 | +14.28% | **yes** |
| recycle_alloc_free_256x64b | 44283 | 50563 | +6280 | +14.18% | **yes** |
| dealloc_free_only_1088_16b_n1024 | 110570 | 123329 | +12759 | +11.54% | **yes** |
| cold_alloc_free_256x16b_4n | 112736 | 125402 | +12666 | +11.24% | **yes** |
| cold_alloc_free_256x16b_2n | 59384 | 65746 | +6362 | +10.71% | **yes** |
| cold_alloc_free_256x16b | 30872 | 34080 | +3208 | +10.39% | **yes** |
| alloc_zeroed_magazine_prefill_only_16b | 8776 | 9680 | +904 | +10.30% | **yes** |
| cold_alloc_free_256x64b | 31187 | 34395 | +3208 | +10.29% | **yes** |
| alloc_magazine_prefill_only_16b | 8788 | 9668 | +880 | +10.01% | **yes** |
| small_churn_16b | 8430 | 9261 | +831 | +9.86% | no |
| churn_256b | 8430 | 9261 | +831 | +9.86% | no |
| alloc_magazine_hit_only_16b | 8936 | 9816 | +880 | +9.85% | no |
| medium_class_dealloc_churn_16b | 8442 | 9273 | +831 | +9.84% | no |
| alloc_zeroed_magazine_hit_only_16b | 9034 | 9914 | +880 | +9.74% | no |
| churn_write_256b | 8558 | 9389 | +831 | +9.71% | no |
| recycle_alloc_only_256x16b | 35678 | 38886 | +3208 | +8.99% | no |
| growth16_2n | 9119865 | 9926856 | +806991 | +8.85% | no |
| growth16_n | 4563727 | 4967262 | +403535 | +8.84% | no |

**no-LTO: benches that changed (76 of 106), sorted by relative change; over the +10% limit are marked**

| bench | base Ir | head Ir | delta Ir | delta % (delta / base) | over limit |
|---|---:|---:|---:|---:|---|
| oscillating_live_set_16b | 19944 | 23857 | +3913 | +19.62% | **yes** |
| small_churn_16b_2n | 10698 | 12301 | +1603 | +14.98% | **yes** |
| recycle_alloc_free_256x16b | 44479 | 50780 | +6301 | +14.17% | **yes** |
| recycle_alloc_free_256x64b | 44757 | 51058 | +6301 | +14.08% | **yes** |
| dealloc_free_only_1088_16b_n1024 | 112331 | 125088 | +12757 | +11.36% | **yes** |
| cold_alloc_free_256x16b_4n | 114697 | 127430 | +12733 | +11.10% | **yes** |
| cold_alloc_free_256x16b_2n | 60353 | 66750 | +6397 | +10.60% | **yes** |
| cold_alloc_free_256x16b | 31356 | 34585 | +3229 | +10.30% | **yes** |
| cold_alloc_free_256x64b | 31634 | 34863 | +3229 | +10.21% | **yes** |
| medium_class_dealloc_churn_16b | 8382 | 9217 | +835 | +9.96% | no |
| alloc_magazine_prefill_only_16b | 8393 | 9228 | +835 | +9.95% | no |
| small_churn_16b | 8394 | 9229 | +835 | +9.95% | no |
| churn_256b | 8394 | 9229 | +835 | +9.95% | no |
| alloc_zeroed_magazine_prefill_only_16b | 8405 | 9240 | +835 | +9.93% | no |
| churn_write_256b | 8522 | 9357 | +835 | +9.80% | no |
| alloc_magazine_hit_only_16b | 8541 | 9376 | +835 | +9.78% | no |
| alloc_zeroed_magazine_hit_only_16b | 8639 | 9474 | +835 | +9.67% | no |
| recycle_alloc_only_256x16b | 36162 | 39391 | +3229 | +8.93% | no |
| growth16_2n | 9243124 | 10054216 | +811092 | +8.78% | no |
| growth16_n | 4625374 | 5030962 | +405588 | +8.77% | no |

| row | benches | changed (head Ir differs from base) | over the +10% limit | largest increase |
|---|---:|---:|---:|---|
| thin-LTO | 106 | 76 | 11 | oscillating_live_set_16b (+19.63%) |
| no-LTO | 106 | 76 | 9 | oscillating_live_set_16b (+19.62%) |

## 3. What is not claimed

- No wall-time or cache-miss figure: nothing here measures time, and the simulated miss reduction that motivated the stage was not re-measured.
- No per-free instruction figure: the benches mix allocation, free and heap creation; only the differences stated in §0.2 isolate a path.
- The result is about this implementation. It does not show that no placement of the hot state can pay for itself.

## 4. Reproduction

```text
node docs/perf/p287/iai_gate_report.mjs --csv <out.csv>                                  # prints the tables, writes the per-bench CSV
node docs/perf/p287/iai_gate_report.mjs --check docs/perf/P287_HOT_ROW_MIRROR_S1_IAI_NOGO.md   # every table row of this report, verbatim
```

Summary CSV: `docs/perf/P287_HOT_ROW_MIRROR_S1_IAI_NOGO_summary.csv` (all 106 benches of both rows).
