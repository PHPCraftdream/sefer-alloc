# P381: Can the existing LargeCacheConfig controls close the dense-large gap?

Status: continuation3 preregistration; results: see `P381_DENSE_LARGE_PARITY_RESULTS.md`. This study tests whether explicit Large-cache budget/headroom policies improve `large_dense` timing without unacceptable RSS cost. All five current judge labels are in scope: `b`, `cache512m`, `cache1g`, `cache2g`, and `mi`.

The factor-16 prototype was rolled back after triggering the `HeapCore` size assertion and is out of scope. The manual slot validates the current emitted `large_cache_config` schema and zero `config_conflicts_delta`. No measurements or run validation are claimed here.

## 1. Motivation and prior evidence

`[Measured, prior study]` P353 found Sefer's default (`b`) slower than mimalloc on `large_dense`; its reported first-row figure was about 45.4 µs/op. See `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md` and `docs/perf/p353/p353_board.md`. Page faults, kernel time, `AnonHugePages`, RSS, and timing are separate observations, not causal explanations.

`[Owner-provided main evidence; not locally verified]` The owner says the P380 profile resides on parent `main` commit `26434a77` and provides T1/T2/T4 evidence: `b/mi` ratio 2.97, lower instructions (Callgrind 0.909), 4.4x more perf-sampled faults (1266/289), and 1.7x more zeroing (450/270). This is not newly measured or verified in this worktree. These facts suggest a coherent mechanism worth testing, but do not establish causality for cache shoulders or this experiment.

`[Code-derived]` `budget_bytes` controls Large-cache admission; `headroom_bytes` is the decay trigger/target, not a hard floor. Decay is 1000 bp per 1000 ms and fixed reuse factor is 2.

### 1.1 Saved budget versus effective admission

The current JSON producer is `examples/g1_wild_judge/diag.rs:96-215`; use only its current keys. It emits `raw_requested_budget_bytes`, `raw_requested_headroom_bytes`, `expected_decay_rate_bp`, `expected_decay_interval_ms`, `fixed_reuse_factor`, `saved_budget_bytes`, `effective_budget_bytes`, `resolved_headroom_bytes`, `resolved_decay_rate_bp`, `resolved_decay_interval_ms`, `resolved_reuse_factor`, `slots.active_extension`, `slots.total`, `cached_used_bytes`, and `config_conflicts_delta`. There is no `expected_headroom_bytes` key. The expected decay fields describe allocator defaults, not raw decay configuration requests.

For `b`, raw budget and raw headroom are null, saved budget is 268435456, effective budget is null, and resolved headroom is 268435456. Decay is 1000 bp/1000 ms and reuse is 2. Each treatment explicitly requests budget and headroom equal to its cap; raw and saved budget, effective budget, and raw and resolved headroom are each that cap, with the same decay and reuse values. A null effective budget means adaptive admission, not a 256 MiB hard cap. Saved budget and effective admission are distinct readbacks; do not conflate either with headroom.

Thus the premise that `b` is limited by a 256 MiB byte cap is invalid: adaptive baseline admission has no byte cap, and its decay target can include headroom plus learned extra. Treatments add explicit caps and matching headroom, so differences cannot isolate those two controls. The design does not claim a causal cache mechanism.

Adaptive baseline slot growth can exceed eight slots. Do not assert or claim an eight-total-slots invariant after a run. Treatment slot values are type-checked only, not required to equal a particular count. Slot capacity is not a byte-budget or RSS bound.

## 2. Hypothesis and boundary

`[Hypothesis]` Explicit budget/headroom treatments might change retention, timing, and memory versus adaptive `b`. This is an empirical question, not a causal conclusion. Each treatment changes budget and headroom together; decay and reuse remain fixed.

## 3. Arms and settings

| Label | Judge arm | Raw budget / raw headroom | Saved budget | Effective budget | Resolved headroom | Decay | Reuse |
|---|---|---|---|---|---|---|---:|
| `b` | `sefer` | null / null | 256 MiB | null (adaptive) | 256 MiB | 1000 bp / 1000 ms | 2 |
| `cache512m` | `sefer_cache512m` | 512 MiB / 512 MiB | 512 MiB | 512 MiB | 512 MiB | 1000 bp / 1000 ms | 2 |
| `cache1g` | `sefer_cache1g` | 1 GiB / 1 GiB | 1 GiB | 1 GiB | 1 GiB | 1000 bp / 1000 ms | 2 |
| `cache2g` | `sefer_cache2g` | 2 GiB / 2 GiB | 2 GiB | 2 GiB | 2 GiB | 1000 bp / 1000 ms | 2 |
| `mi` | `mi` | n/a | n/a | n/a | n/a | n/a | n/a |

Validate every current schema key for every Sefer record, with exact null semantics for `b` and exact explicit-cap values for treatments. Require zero conflicts. Check treatment slot fields by type only. No Sefer configuration object is expected for `mi`.

## 4. Scenarios, repetitions, and pairing

Five scenario jobs: `large`, `large_dense`, `wild`, `phase`, `vecgrow`. Each job runs one scenario, one build, and 10 repetitions of all five labels (50 measured launches). Smoke uses scale 0.03125; measured runs use scale 1 and seed 1. Every `(rep, scenario, label)` occurs exactly once. Pairing and all comparisons are strictly within that scenario job on its host; never pool hosts or pair across jobs. Rotation is `(rep + scenario_index + k) % 5`, where indices are `large=0`, `large_dense=1`, `wild=2`, `phase=3`, `vecgrow=4`, reps 1–10 and k=0–4. Use paired per-run log-ratio Student-t 95% intervals (10 pairs, df=9).

For a duration estimate, use the actual run's recorded `ops` count: the judge record supplies it, and it must not be replaced with an assumed count. In `examples/g1_wild_judge/scenarios.rs:253-274`, the initial wave allocates roughly N blocks and touches them; N depends on sampled sizes (64 KiB–32 MiB) under the 1 GiB target, so it is not a fixed count. Each run executes `ops = 10,000 + 2N` operations at scale 1 (5,000 replacements, each one free and one allocation, plus N initial allocations and N final frees). At the P380 T1 `large_dense` rate of 45.6 microseconds per operation (45,579.7 ns/op; `mi`: 15,348.5 ns/op) the 10,000 replacement operations alone take about 0.456 s per run, and the initial wave and the final release add time in proportion to N. The smoke run (scale 0.03125) records `ops`; the slot summary prints the recorded value so the parent can extrapolate. A job has 50 launches, so its measured part is at least about 22.8 s plus the N-dependent work, the build and the startup; the 60 minute `timeout-minutes` is a kill limit, not an estimate, and the 2 GiB arm is unmeasured. This is not a job-completion guarantee and does not establish a cause for the observed kernel cost.

## 5. Decision criteria and RSS guard

For each treatment separately, using only paired observations from the relevant scenario job/host:

- In the `large_dense` job, the upper treatment/`mi` 95% CI ratio must be ≤1.10 for each cache treatment arm only (not `mi`/`mi`), per job/host.
- In each of the other four jobs separately, the upper treatment/`b` 95% CI ratio must be ≤1.00 for each cache arm.
- For each treatment/scenario versus `b`, always show median peak-RSS ratio **and** median RSS delta. RSS is breached only when ratio > 1.10 AND median delta > +64 MiB; report both values.

Timing GO means the per-job/per-host CI criteria are met. An RSS cell is ACCEPTABLE unless both its ratio is >1.10 and its delta is >64 MiB; it breaches only when both limits are exceeded. Always report both values for every cell. Owner escalation is required only if timing passes and both RSS limits breach: do not issue GO; ask the owner with the exact ratio and delta and await an explicit decision. GO eligibility is not blocked by the prior unit interpretation; it still requires the stated slot CI data and RSS/decision checks. Failed or inconclusive intervals are not GO.

## 6. Diagnostics and limits on mechanism claims

Keep diagnostics outside the timed region. Retain available segment reserved/released deltas, cache-use/hit fields where supported, THP advice-accepted bytes, SMALL payload-decommit wrapper attempts, RSS, and ordinary timing/checksum fields. A missing/placeholder field is not proof of zero use. Do not infer Large decommits from the SMALL wrapper counter, or cache-hit causality from faults, reserve counts, kernel time, `AnonHugePages`, RSS, or timing.

The slot validates the records and then runs an in-slot reducer (paired per-run log-ratio Student-t 95% intervals, df = 9, per scenario job; median peak-RSS ratio and delta against `b`) that prints a Markdown table and per-job flags to the step summary and to `p381_summary.md` in the artifact. The reducer prints numbers and flags only; the GO decision is the parent's and follows section 5. No measured board or expected performance figures are claimed.

## 7. Follow-up and limitations

If the paired treatments do not meet the dense target and RSS guard, mapping retention/pooling or a medium-large THP arena strategy may be follow-up hypotheses only. They are not part of this study. The slot is Linux hosted-runner evidence; each scenario has its own host/job, and cross-job pooling is prohibited. Five scenarios do not represent all workloads, tail latency is not measured, and per-heap policy is not a process RSS cap.
