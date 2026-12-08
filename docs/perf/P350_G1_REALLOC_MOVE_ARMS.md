# P350 — G1 realloc-move advice activation not observed; actual moved-realloc activity unmeasured

`bench` — measurement only. This report changes no allocator code, default, feature or user knob. **Verdict: NULL specifically for realloc-move advice activation in G1.** The telemetry records advice-wrapper attempts only. No advice attempt was observed in the RM records; this does not establish whether any actual moving realloc of at least 1 MiB took place, because actual moved-realloc counts and sizes were not measured. The performance measurements remain descriptive and do not close the G1 gap. Any interpretation of `large` is a **code-and-data inference; no control arm isolates this mechanism**. No hint-win or default-regression conclusion is made.

## Allocator layer under test

The harness directly calls `GlobalAlloc` on static allocators through `#[inline(never)]` shims; `#[global_allocator]` is not installed. The verdict is limited to this harness-level layer and does not claim behavior for an allocator installed process-wide.

## What was measured

Five labels: `b` = Sefer base; `ctl` = the same Sefer build; `rm1` and `rm4` = realloc-move arms with 1 MiB and 4 MiB minimums; `mi` = mimalloc. Seven scenarios (`grow64`, `grow1k`, `growmix`, `regrow`, `wild`, `phase`, `large`), seed 1, scale 1, 12 repetitions. Each slot ran in an independent process. Each run built once with `cargo build --release --example g1_wild_judge --features "production internals bench-internals"`.

For each scenario and repetition, the five arms rotate as `labels[(rep + scenario_index + k) % 5]`, where `labels=(b rm1 rm4 ctl mi)`, repetitions are 1-based and `k=0..4`. Since 12 is not divisible by 5, the position schedule is incompletely balanced. The raw JSON records carry `rep` and `label`; other lines are `RESULT key=value` diagnostics. The reducer asserts the checksum matches across all five arms for each `(rep, scenario)`.

The `fresh_advice_telemetry.alloc` and `.realloc_move` fields count advice-wrapper attempts and submitted bytes, not realloc operations or moves. The generated numerical headline below reports the activation telemetry and computed comparisons. Interpret the zero-attempt result only as no advice attempt observed; it cannot establish that no actual moving realloc occurred.

## Hosts and source identity

Measurement branch `p350x-g1rm-measure-20261208`; HEAD `696fefcd28a094a859274240f11bd7684c5f9e4d` in every `machine.txt`. Runs in order: `48108321851` (Intel Xeon 6975P-C), `48108381686` and `48108397130` (AMD EPYC 7763). All are Linux with four logical cores and THP `always [madvise] never`. Binary SHA-256 and raw-file identities are reported in the generated [board](p350/p350_board.md).

The arm code was read from PR #448 (`p354-g1-rm-arms-20261208`, code head `4f37f3fc`) while it was unmerged during measurement. PR #448 has since merged to main via merge `162bcbfb`, with landing CI green. These are distinct statuses at measurement time and now; current main has the arms under `examples/g1_wild_judge/`.

## Tables

The generated headline section immediately below owns the numeric intervals, fractions, and large per-run medians. The generated [board](p350/p350_board.md) and [CSV](p350/p350_board.csv) contain the full per-run tables and raw-data identities; the board is generated from the committed raw records. Timing ratios are paired geometric means with a 95% Student-t interval on log ratios; below 1 the numerator is faster/smaller. No across-host pooled estimate is claimed.

<!-- board:begin -->
### Generated measurement headline

Fresh-advice attempts: 0 of 504 RM records (0 of 252 rm1; 0 of 252 rm4). These count advice-wrapper attempts only; actual moved-realloc counts and sizes are not measured by these records, so this does not establish whether any realloc moves of at least 1 MiB occurred.

Outside `large` (18 of 18 run×scenario cells): paired timing-ratio 95% t-interval classifications, with numerator / denominator named; each interval uses 12 pairs:
- rm1/b: 1 of 18 above 1; 17 of 18 contains 1; 0 of 18 below 1.
- rm4/b: 1 of 18 above 1; 16 of 18 contains 1; 1 of 18 below 1.
- ctl/b: 0 of 18 above 1; 18 of 18 contains 1; 0 of 18 below 1.

Across all 21 of 21 run×scenario cells, b/mi classifications:
- b/mi: 16 of 21 above 1; 2 of 21 contains 1; 3 of 21 below 1.

`large` paired timing ratios (geometric mean [95% CI], numerator / denominator; units are ns/op ratios; two-sided Student-t interval from 12 pairs):

| Run | rm1/b | rm4/b |
|---|---:|---:|
| run1 | 0.1473 [0.1456; 0.1490] | 0.1453 [0.1395; 0.1513] |
| run2 | 0.2749 [0.2659; 0.2841] | 0.2785 [0.2708; 0.2864] |
| run3 | 0.2943 [0.2854; 0.3034] | 0.2939 [0.2869; 0.3012] |

`large` median by run/arm (median of 12 records; units: peak_rss and anon_huge_peak bytes, faults count, kernel_ms milliseconds):

| Run | Arm | peak_rss (bytes) | anon_huge_peak (bytes) | faults (count) | kernel_ms (ms) |
|---|---|---:|---:|---:|---:|
| run1 | b | 553664512 | 534773760 | 4409 | 70 |
| run1 | rm1 | 40022016 | 18874368 | 4792 | 10 |
| run1 | rm4 | 40089600 | 18874368 | 4791 | 10 |
| run1 | mi | 1287936000 | 1283457024 | 836 | 120 |
| run2 | b | 553426944 | 534773760 | 4411.5 | 70 |
| run2 | rm1 | 39872512 | 18874368 | 4794 | 30 |
| run2 | rm4 | 39864320 | 18874368 | 4792 | 30 |
| run2 | mi | 1287833600 | 1283457024 | 837.5 | 80 |
| run3 | b | 553435136 | 534773760 | 4410 | 60 |
| run3 | rm1 | 39870464 | 18874368 | 4792.5 | 30 |
| run3 | rm4 | 39874560 | 18874368 | 4790 | 40 |
| run3 | mi | 1287862272 | 1283457024 | 836 | 70 |
<!-- board:end -->

## Memory and page faults

The generated headline section and [board](p350/p350_board.md) own numerical memory, fault, and kernel-time summaries. The board reports paired peak-RSS ratios and per-arm medians for peak RSS, anonymous huge-page peak, faults, and kernel time. These are descriptive measurements, not a claim that a prospective RSS guard passes across other load shapes.

The `large` explanation is a **code-and-data inference; no control arm isolates this mechanism**. `BASE_CONFIG` matches the Sefer static configuration in both cfg branches. The RM tuple changes are mode `Always`, minimum 1/4 MiB, `PayloadPrefix`, and `ReallocMoveOnly`; the default Linux tuple is `Always`, 8 MiB, `Both`. G1 `large` performs allocations, replacements, and frees only. `advise_fresh_large.rs` rejects `Alloc` origin under `ReallocMoveOnly` before advice. This explains how the advice-origin settings could distinguish the RM arms from the default in this scenario, but does not isolate the mechanism experimentally. No sparse-touch explanation is asserted.

## Limitations

The schedule is incompletely balanced; hosted machines are shared; only the Linux THP setting `madvise` was measured; and the Intel host has one run. The RSS guard (≤ +10% or +64 MiB/cell) was not measured across other load shapes, and no numeric RSS-guard pass is claimed. There is no control isolating the `large` advice-origin mechanism. The telemetry does not measure actual moved-realloc counts or sizes, so actual G1 moving-realloc activity is unknown and the targeted realloc-move advice path is not established as activated. Three runs and one seed do not establish broader behavior.

## Reproduction

Use the exact slot data at `docs/perf/p350/p350_slot_g1rm.yml`. Copy it into a throwaway workflow branch as a temporary workflow for manual dispatch; do not add it to `.github/workflows/` on main. The workflow file is a measurement slot, not a product workflow.

1. Record the machine (CPU model and logical core count, THP state, Rust version, commit) and `git status`.
2. Build once with `cargo build --release --example g1_wild_judge --features "production internals bench-internals"`. Copy the executable to `$OUT/bin/vj` for execution and record its SHA-256. The binary itself is not uploaded.
3. Smoke all four arms (`sefer`, `sefer_rm1`, `sefer_rm4`, `mi`) using `wild`, seed 1, scale 0.03125.
4. Rotate scenarios `(grow64 grow1k growmix regrow wild phase large)` and labels `(b rm1 rm4 ctl mi)` over repetitions 1–12, using the slot's positional selection `labels[(rep + scenario_index + k) % 5]` and run each launch as `vj scenario arm 1 1` in its own process. Record `rep` and `label` with each JSONL record. On a slot failure, count it, append the failure details to `failures.txt`, and continue through all slots; after the full rotation, fail the job if the failure count is nonzero.
5. Upload exactly `raw.jsonl`, `machine.txt`, `bin.sha256`, `status.txt`, `smoke.txt`, and `failures.txt` (the slot stores these under `$OUT`).

Manual negative controls run on temporary copies only: corrupted gzip, mismatched raw.sha256, mismatched raw.bytes, and a record missing a required field each caused --check to fail; original run*/ inputs were not modified.

## Next step

NULL is the verdict only for advice activation: the records show no advice-wrapper attempt, while actual moved-realloc counts and sizes remain unknown. The measurement task is closed; the owner decision remains open in item 161 of [OPEN_ITEMS.md](OPEN_ITEMS.md): decide whether the explicit/manual knob is of interest for the P337 workload and whether to run a filter-only control for `large`. Any proposal must retain the per-cell RSS guard (≤ +10% or +64 MiB/cell) as a requirement. No allocator code or default changed in this measurement.
