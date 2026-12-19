# P451 — sharded-region recovery cost results: measurement-only; runtime and defaults unchanged; `perf(runtime)` is not used

Task #501. Measurement-only report for the P451 slot run: **runtime code, defaults, APIs and shipped behavior are unchanged; no default change is authorized or recommended by this report** — `perf(runtime)` was not used. No allocator code was executed locally; the measurement binary is NOT committed and was never run from the artifact.

Every table and every number below is reproduced verbatim from the fail-closed digest `docs/perf/p451/p451_results_digest.py` (default mode, `python -B -I -X utf8`), which reads ONLY the committed archive `docs/perf/p451/results/p451-50537950090.tar.gz` (verified against `manifest.sha256.json`), extracts it into a temp dir, runs the FROZEN reducer imported from `docs/perf/p451/p451_slot_tools.py` (never copied), and requires the recomputed reduction JSON to match the archived `p451-reduction.json` (the reducer's output on the runner) BYTE FOR BYTE before any number is printed. No table is hand-written. Companion CSV: `docs/perf/P451_SHARDED_REGION_RECOVERY_COST_RESULTS_summary.csv` (written by the same digest run). Archive layout and reproduction commands: `docs/perf/p451/results/README.md`.

## Scope

One CI job, one runner VM (manual `workflow_dispatch` of the slot `docs/perf/p451/p451_slot.yml`), the live-region counts named by the design (eight, nine, sixteen live regions on one worker thread), each scenario sampled once per rotation cycle for the full twelve-cycle schedule the example emits, with the raw rows split into the three per-count JSONL artifacts the slot uploads. All figures are within-run only; hosts are never pooled and no cross-run or cross-host figure is derived. This report records the preregistered decision outcome (paired per-cycle deltas, their medians, the comparison against the receipt-fixed threshold), the preregistration receipt, the oracle rows re-derived from the raw data, and descriptive per-region statistics — observations and conclusions are kept separate.

## Allocator layer under test

Allocator layer under test: direct `ShardedRegion` API calls through `examples/p451_sharded_region_recovery/main.rs` — specifically the substrate `ShardedRegion::insert -> claim_or_get_shard` recovery-entry layer of the `sefer-concurrent` router (reached via the `SeferAlloc` facade re-export `sefer_alloc::ShardedRegion`). NOT the installed `#[global_allocator]`: the example installs no global allocator and never touches the facade's allocation path — it constructs `ShardedRegion<u64>` instances directly and measures insert/remove pairs against them. Every conclusion here applies to that direct-API substrate path only; behavior of a real application that installs Sefer as its `#[global_allocator]` is NOT measured here and NOT claimed.

## Identity

<!-- GENERATED:P451:identity BEGIN -->
### P451 slot run identity (GENERATED; one CI job, one runner VM; never merged)

- run id: 50537950090 (workflow_dispatch of the manual slot docs/perf/p451/p451_slot.yml; one job on ubuntu-24.04; CI status success)
- slot commit: 9d0871a44be4688698e6f311db7d643bb9e70fd1; slot tree: fd78f8d5e11df83c1d0fb3a7ad0cbb9c3f6a21bb (`git rev-parse 9d0871a44be4688698e6f311db7d643bb9e70fd1^{tree}`)
- source commit (origin/main): 98afd14011ced000d2d3f21fa8a6245a84040d30; source tree: cd0beecef5ae8b8df6636cc613cc7a706918e1e5 (`git rev-parse 98afd14011ced000d2d3f21fa8a6245a84040d30^{tree}`)
- the TWO trees are DISTINCT and are recorded as distinct; `git diff --stat` between the source and the carrier commit shows the carrier differs from the source ONLY in .github/workflows/g1-leafpool-paired.yml -- no source code, examples, crates or Cargo.toml change
- carrier: p720-p451-slot-run1-20261219; archive tag: archive/p720-p451-slot-run1-20261219 (branch deleted after the run)
- HOST IDENTITY GAP: the P451 slot collects NO host identity (no lscpu, kernel, THP mode, rustc/cargo version files exist in the artifact); the only host facts are the runner label `ubuntu-24.04` from the slot yml and the `stable` Rust toolchain (dtolnay/rust-toolchain@stable). No CPU model is claimed anywhere in this report.
- one VM, one host; all figures are within-run only
<!-- GENERATED:P451:identity END -->

The carrier `p720-p451-slot-run1-20261219` (archived tag `archive/p720-p451-slot-run1-20261219`, commit and both trees recorded in the GENERATED identity block) differs from its source, the PR merge recorded in the same block as the origin/main base, ONLY in the slot workflow `.github/workflows/g1-leafpool-paired.yml` (`git diff --stat` between the two commits shows that single-file change and nothing else — no source code, examples, crates or `Cargo.toml` change). The slot tree and the source tree are DIFFERENT trees and are recorded as distinct. The slot collects no host identity — see the HOST IDENTITY GAP line of the GENERATED identity block; no CPU model is claimed or guessed anywhere in this report.

## Preregistration receipt

<!-- GENERATED:P451:receipt BEGIN -->
### Preregistration receipt (GENERATED; written by the slot BEFORE build/run/reduction, uploaded as artifact p451-budget-run-50537950090-attempt-1)

- max_extra_ns_per_pair: 50
- source: default
- the receipt budget passes the frozen `parse_budget` validator and equals the digest budget 50.0 (source default); the source label `source=default` is consistent with the literal `50` per the slot yml convention
<!-- GENERATED:P451:receipt END -->

The threshold value and its source were fixed in the receipt BEFORE build, run and reduction, per the design's preregistration rule (amendment 2026-12-19); the threshold is a proposed default, not a measured quantity, and it was not changed after the data existed.

## Reduction cross-check

<!-- GENERATED:P451:reduction_check BEGIN -->
### Reduction cross-check (GENERATED; frozen reducer re-run on the archived raw JSONL vs the archived reducer output)

- recomputed reduction JSON matches the archived p451-reduction.json BYTE FOR BYTE: yes
- status: VALID
- complete_cycles: 12
- decision: linear_scan_acceptable_for_these_workloads
- max_extra_ns_per_pair: 50.0 (source: default)
<!-- GENERATED:P451:reduction_check END -->

## Preregistered criteria vs outcome

The preregistered criterion (design "Decision criteria" plus the amendment 2026-12-19, frozen before data): the reducer computes the per-cycle paired ns/pair delta of the nine- and sixteen-region scenarios over the eight-region baseline of the same cycle, takes the median of each paired series, and compares BOTH medians against the receipt-fixed threshold `max_extra_ns_per_pair`; both medians at or below the threshold yield `linear_scan_acceptable_for_these_workloads`, either median above it (with the activation oracle valid) yields `indexing_warranted_for_evaluation`. The threshold passed the strict validator and was recorded `source=default` in the receipt before measurement. The outcome below is computed by the frozen reducer and re-verified by the digest.

<!-- GENERATED:P451:scenario_table BEGIN -->
### Per-region ns/pair (GENERATED; ns_per_pair = elapsed_ns / 2304 per sample; medians/min/max over the 12 samples of each scenario; the recovery share is the schedule-derived EXPECTATION, numerator = expected recovery events, denominator = timed pairs per sample -- not an observed count)

| live regions | samples | median ns/pair | min ns/pair | max ns/pair | expected recovery share (num/den) |
|---:|---:|---:|---:|---:|---|
| 8 | 12 | 78.5640 | 74.8051 | 84.4193 | 0 / 2304 |
| 9 | 12 | 76.2376 | 73.9089 | 78.3789 | 72 / 2304 |
| 16 | 12 | 82.4622 | 76.4701 | 90.6419 | 128 / 2304 |
<!-- GENERATED:P451:scenario_table END -->

<!-- GENERATED:P451:decision BEGIN -->
### Paired per-cycle deltas and margin to the preregistered threshold (GENERATED; per cycle: (elapsed_ns/2304)[scenario] - (elapsed_ns/2304)[8]; median over the paired deltas; margin = threshold - median; threshold max_extra_ns_per_pair = 50.0 ns/pair, source default, a PROPOSED default, NOT a measured quantity)

| scenario | median paired delta (ns/pair) | min paired delta | max paired delta | margin = 50.0 - median (ns/pair) |
|---:|---:|---:|---:|---:|
| 9 | -2.0631510416666643 | -10.470920138888886 | 3.53515625 | 52.063151041666664 |
| 16 | 3.6178385416666643 | -2.03515625 | 12.019097222222214 | 46.382161458333336 |

decision: linear_scan_acceptable_for_these_workloads
margin(9) = 50.0 - (-2.0631510416666643) = 52.063151041666664 ns/pair
margin(16) = 50.0 - (3.6178385416666643) = 46.382161458333336 ns/pair
both medians <= threshold, so the frozen decision rule yields linear_scan_acceptable_for_these_workloads; the arithmetic (margin = threshold - median, exact float identity) is asserted by this digest before printing.
<!-- GENERATED:P451:decision END -->

<!-- GENERATED:P451:oracles BEGIN -->
### Slot oracles re-derived from the raw rows (GENERATED; frozen `parse_line` oracles hold for every row; numbers re-counted by this digest, not quoted)

- schema: every row carries schema p451.sample.v1 (the frozen parser accepted all 36 rows)
- records: 36 = 12 complete cycles x 3 scenarios
- regions 8: 12 rows, distinct cycles 12; expected_recovery_count = 0 in every row (identity probes 0/0 matching in each of the 0 probe rows); claims_before == claims_after == 8 in every row
- regions 9: 12 rows, distinct cycles 12; expected_recovery_count = 72 in every row (identity probes 72/72 matching in each of the 12 probe rows); claims_before == claims_after == 9 in every row
- regions 16: 12 rows, distinct cycles 12; expected_recovery_count = 128 in every row (identity probes 128/128 matching in each of the 12 probe rows); claims_before == claims_after == 16 in every row
- identity-probe oracle: probe count == match count in every probe row (no mismatched shard identity)
- held-claim oracle: the held-claim count is unchanged across the timed window in every row
<!-- GENERATED:P451:oracles END -->

## Descriptive observations (separate from conclusions)

- The per-region medians and their ranges sit close together across all three scenarios (GENERATED `scenario_table` block); the sixteen-region median lies above the eight-region median, the nine-region median lies below it, and the paired per-cycle deltas (GENERATED `decision` block) are the correct within-cycle comparison for these observations.
- Both paired medians are far from the threshold, but the per-cycle deltas swing widely relative to the medians (GENERATED `decision` block min/max columns) — ns-scale noise between cycles is real and the medians rest on twelve paired deltas from a single run on a single host.
- The recovery shares in the GENERATED `scenario_table` block are schedule-derived EXPECTATIONS (the design's activation oracle), not observed recovery counts; the slot has no in-window recovery counter (design "Activation oracle and limits").

## Confounds and limits

- ONE job, ONE runner VM; the host is NOT identified by the slot (HOST IDENTITY GAP in the GENERATED identity block): only the runner label and the `stable` toolchain are known. Nothing here generalizes beyond that machine.
- Twelve complete cycles per scenario; every median rests on that single sample set from that single host.
- The threshold is a proposed default chosen before any data existed (design amendment 2026-12-19); the large margins do not validate the threshold value itself.
- ns-scale noise: the min/max spread of ns/pair between cycles within one scenario (GENERATED `scenario_table`) and of paired deltas between cycles (GENERATED `decision`) is of the same order as several published allocator effects; a single host-job cannot separate signal from that noise floor.
- The activation oracle is schedule-derived inference (predicted miss positions, identity probes, unchanged held-claim count), not direct instrumentation of recovery calls (design "Activation oracle and limits").
- This is one measurement, not a series; no replicate, no second host, no cross-host claim is derived.

## What is NOT established

- Behavior on any other host, runner image, or toolchain version.
- Multi-thread contention, cross-host behavior, cold first-use cost, region construction/destruction, cache-capacity alternatives, allocator-wide effects, or production workload representativeness (design "Exclusions").
- A direct count of calls into the recovery path (the design's own limitation).
- Whether the proposed threshold value is the right acceptance level — the threshold was never measured; this run only applies it.
- Any causal claim about the observed ns/pair differences.

## Next steps (hypotheses only — no default recommendation)

- HYPOTHESIS (not measured): if the ShardedRegion recovery path ever changes, or the cache eviction policy changes, a fresh dispatch of the slot under a fresh receipt would re-run this question; until then the result stands as recorded.
- HYPOTHESIS (not measured): a second-host replicate (with a slot version that first COLLECTS host identity) before any statement stronger than "on the measured runner".
- HYPOTHESIS (not measured): the identity-collection gap could be closed by a slot revision that records lscpu/kernel/THP/rustc files like the other slots do; that is a slot-tooling change, not a runtime change.

## Do not repeat / revisit trigger

- Do NOT re-run the same slot on the same configuration: this run answers the design's question on one runner VM, and the decision rule is workload-specific, not universal (design "Decision criteria").
- Do NOT pool hosts or derive cross-host figures from this archive.
- **Revisit trigger:** a change to the `ShardedRegion` recovery path (`claim_or_get_shard`) or to the per-thread region-binding cache in `crates/containers/sefer-concurrent`; a change of the threshold default or a differently preregistered threshold; a different set of live-region counts. Any of these re-opens the question; none exists at the time of this report.
