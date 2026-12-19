# P451: Sharded-region recovery-cost design

## Allocator layer under test

Allocator layer under test: `ShardedRegionRouter` (`sefer-concurrent` router API via the SeferAlloc facade re-export), specifically the substrate `ShardedRegion::insert` entry layer (not `GlobalAlloc`).
Entry point under test: `ShardedRegion::insert -> claim_or_get_shard`.

## Question and scope

P451 measures the cost associated with recovering an already-held shard claim after the per-thread region-binding cache evicts a region. It is a measurement design only: this change does not alter `ShardedRegion` or any production behavior. The experiment targets the existing `ShardedRegion::insert -> claim_or_get_shard` entry path and compares live-region counts 8, 9, and 16 on one worker thread.

The existing cache has capacity 8 and evicts its oldest binding FIFO. With 8 live regions, priming followed by repeated traversals keeps each region binding resident. At 9 and 16, region-major traversal evicts earlier bindings. The next insertion to an evicted region enters `claim_or_get_shard`'s recovery scan over held claims and restores the original binding. No new measured values are reported here.

## Measurement layer and workload

The measured operation is one insert/remove pair against a region, beginning at `ShardedRegion::insert` and including `claim_or_get_shard`, shard insertion, and removal. Each scenario has 288 insert/remove pairs in region-major order, 8 timed traversals, and 2 shards per region; there is one worker thread. Each region receives 288/N pairs per traversal, an exact division for N in {8, 9, 16}. A sample constructs its regions, primes every region on the same worker with a full 288-pair region-major traversal, then starts its monotonic timer. The timer covers only the eight timed insert/remove traversals; setup, priming, correctness checks, activation probes, output, and aggregation are outside it. `elapsed_ns` is the elapsed time for 2,304 pairs; reducer-derived `ns_per_pair` is `elapsed_ns / pair_count`.

Each output row records cycle and global sample position, scenario count, elapsed nanoseconds, pair count, deterministic expected recovery count/share, recovery identity probe counts, and before/after held-claim counts. The complete raw rows are emitted in schedule order on stdout, then split into the three per-count JSONL artifact files. The reducer reassembles these files by global sample position and rejects any position or cycle order inconsistent with the specified rotation.

## Activation oracle and limits

For the documented deterministic schedule, N=8 has zero cache-miss recoveries after priming. For N=9 and N=16, each full region-major traversal has N recovery misses: the first operation in each region block is a miss after FIFO churn; the remaining operations in that block are hits. Across eight timed traversals the expected counts are therefore 0, 72, and 128 respectively, out of 2,304 timed pairs. These are schedule-derived expectations, not measurements and not direct instrumentation.

Outside the timed interval, the example replays the region-major schedule for eight traversals. At each schedule-predicted miss position it inserts and removes a value and checks that the returned handle's shard identity equals that region's identity recorded during priming. It also verifies that `_tls_claim_count_for_tests()` remains exactly N before and after the window. The claim count reports held exclusive shard claims, not recovery calls. The combination of schedule-derived miss positions, identity probes, and unchanged held-claim count supports activation inference without adding an in-window counter. It cannot observe internal function invocation directly, nor prove per-operation routing independent of the modeled FIFO schedule; these limitations must accompany any interpretation.

Any insert/remove failure, identity mismatch, unexpected claim count, malformed output path, or failed output write is an error and prevents successful completion.

## Why the existing Criterion bench is not the slot

`benches/sharded_write.rs` already includes the 8/9/16 router scenarios and closely related traversal logic. Its Criterion result is aggregated, however, and its stderr diagnostics aggregate insert errors and false removals; it provides neither raw per-sample JSON nor a per-sample recovery activation oracle. It therefore cannot satisfy the P451 evidence schema or strict reducer's inputs. Its existing manual command is `cargo bench --bench sharded_write --features experimental -- ShardedRegionRouter`; do not replace or modify that bench for this slot.

The dedicated manual slot builds and runs the minimal example (a nested target, `examples/p451_sharded_region_recovery/main.rs`) using `cargo build --release --example p451_sharded_region_recovery --features experimental,internals` followed by `./target/release/examples/p451_sharded_region_recovery --output-dir <artifact-dir>`. The example is registered with `required-features = ["experimental", "internals"]`, so ordinary default target selection skips it.

## Manual measurement slot and reducer

`docs/perf/p451/p451_slot.yml` is intentionally not installed under `.github/workflows`; it is not a dispatchable repository workflow. It declares only `workflow_dispatch`, selects one Linux runner/job for the full set of scenarios, builds the release example, then runs it. The workflow requires the owner-supplied `max_extra_ns_per_pair` input (positive finite representable number, no default); it validates and records it in a receipt before build/run, and passes the same value to the reducer. The reducer's final aggregate includes paired per-cycle deltas and the rule-based decision.

Raw output rows are emitted first on stdout, without an aggregate preamble, and split into per-count JSONL files for artifact upload. Artifact names include the scenario label and both `github.run_id` and `github.run_attempt`. No workflow dispatch or measurement is part of this change.

`p451_slot_tools.py` uses only the Python standard library. Reduction accepts one mixed JSONL file or the three per-count files. A valid truncated prefix, including an incomplete final cycle assembled from per-count files, is `INSUFFICIENT`; interior holes, reordered labels/positions, malformed data, missing oracle fields, or duplicate JSON keys are `INVALID`. It rejects NaN, Infinity, and -Infinity. Both statuses return nonzero. `--selftest` writes a complete 12-cycle synthetic data set in the three per-region JSONL files emitted by the example and invokes the reducer CLI, checking paired-delta medians and the decision; it also compares the preflight and reducer budget parser for numeric notation and invalid values, and checks truncated `INSUFFICIENT` and malformed `INVALID` nonzero CLI exits plus negative data cases. No measured data is included here.

## Decision criteria

> **Superseded 2026-12-19:** the "no default" rule in this section is replaced
> by the amendment below. The rest of the decision rule (paired deltas, medians,
> comparisons) is unchanged.

Before measurement, the owner supplies `max_extra_ns_per_pair`, a positive finite representable number in ns/pair with no default. It is the maximum allowed additional latency per insert/remove pair relative to the 8-region baseline; it is not supplied by this design. The reducer pairs samples by cycle and computes the ns/pair delta for 9 minus 8 and 16 minus 8 within each cycle, then reports each set of paired deltas and its median. If both median deltas are less than or equal to the supplied budget, linear scan is acceptable for these workloads. If either median exceeds the budget and the activation oracle is valid, indexing is warranted for evaluation. Invalid or insufficient data yields no decision. This is a workload-specific decision rule, not a universal threshold. The reducer's aggregate result records the input budget, paired deltas, medians, and decision.

### Amendment 2026-12-19: configurable threshold with a default (owner decision)

**What the threshold means.** `max_extra_ns_per_pair` is the maximum allowed
additional latency, in nanoseconds, of one insert/remove pair against 9 or 16
live regions relative to the 8-region baseline measured in the same cycle. The
reducer computes it per cycle as `elapsed_ns / pair_count` of the scenario
minus the same quantity for the 8-region scenario of that cycle
(`docs/perf/p451/p451_slot_tools.py:177-179`), pairs the deltas by cycle, and
compares the **median** of the paired deltas for 9-8 and for 16-8 against the
threshold (`docs/perf/p451/p451_slot_tools.py:180-181`). Both medians must be
less than or equal to the threshold for `linear_scan_acceptable_for_these_workloads`;
if either median exceeds it (and the activation oracle holds), the decision is
`indexing_warranted_for_evaluation`. Units: ns/pair. It is a workload-specific
decision rule, not a universal latency threshold.

**Default value: 50 ns/pair.** Owner decision 2026-12-19: the threshold is
configurable with a default of **50** ns/pair (`DEFAULT_MAX_EXTRA_NS_PER_PAIR`
in `docs/perf/p451/p451_slot_tools.py`). The 50 figure was **proposed by the
parent round and accepted as the default; it is NOT a measured quantity** — no
P451 measurement existed when it was chosen, and it is selected before any
data, exactly so the decision rule stays preregistered.

**How to override.** Either (a) the `max_extra_ns_per_pair` workflow_dispatch
input of `docs/perf/p451/p451_slot.yml` (default `'50'`), or (b) the explicit
`--max-extra-ns-per-pair` CLI flag of `p451_slot_tools.py` when reducing
locally. The default passes through the same strict validator
(`--validate-budget` / `parse_budget`: positive, finite, float-representable)
as any override.

**Preregistration and the receipt.** The workflow validates the value and
writes it to `p451-budget-receipt.txt` **before** build, run, and reduction.
The receipt records both the value and its source: `source=default` when the
input equals the default literal `'50'`, `source=override` otherwise (GitHub
Actions makes an explicit dispatch indistinguishable from the default when the
entered value happens to equal the default literal; recording such a dispatch
as `source=default` is harmless because the identical value is enforced either
way). The reducer mirrors the same convention: omitting
`--max-extra-ns-per-pair` yields `max_extra_ns_per_pair_source: "default"`;
an explicit flag — even one equal to the default — yields `"override"`
(`p451_slot_tools.py:main`). **The threshold must be fixed in the receipt
before the result is computed** and must not be changed after inspecting the
data: choosing the acceptance criterion after seeing the medians would make the
PASS/FAIL line arbitrary post-hoc rather than a preregistered decision
(p-hacking in miniature). A reduction JSON whose threshold was altered after a
peek is not evidence.

**Interpreting PASS/FAIL under a different value.** An override is legitimate
only when declared before measurement (in the dispatch input or receipt). A
PASS at a larger override is a weaker claim (the data tolerate a bigger
recovery surcharge); a FAIL at a smaller override is a stronger call for
indexing. Comparisons across runs with different thresholds must always quote
the medians themselves and each run's receipt, never bare verdicts.

## Exclusions

This design does not measure multi-thread contention, cross-host behavior, cold first-use cost, region construction/destruction, cache-capacity alternatives, allocator-wide effects, or production workload representativeness. It does not establish a direct count of calls into recovery, does not set a universal latency threshold, and does not authorize changes to `crates/containers/sefer-concurrent`.

## Results

| Live regions | Samples | Pair count/sample | ns/pair | Expected recovery share | Interpretation |
|---:|---:|---:|---:|---:|---|
| 8 |  | 2,304 |  | 0 |  |
| 9 |  | 2,304 |  | 72 / 2,304 |  |
| 16 |  | 2,304 |  | 128 / 2,304 |  |
