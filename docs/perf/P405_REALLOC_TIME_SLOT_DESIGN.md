# P405 — Realloc-time slot design (docs-only preregistration)

Status: **DRAFT preregistration, no measurements yet.** This document and
`docs/perf/p405/p405_slot.yml` preregister procedures and criteria only; the
slot YAML is a draft living under `docs/perf/` (NOT `.github/`), intended for
manual dispatch only, not for merging as-is.

Related: card 161 in `docs/perf/OPEN_ITEMS.md` (P337 realloc-copy owner
decision). Task #364.

## 1. Objective and owner criteria

Owner target: the **default `sefer` configuration** (no flag) on the P337
realloc chains, against mimalloc, on one host, one binary, direct judge calls
as the explicit chain entry path.

Scenarios (exact judge scenario names from `examples/g1_wild_judge/`):

| scenario | chain | role |
|---|---|---|
| `realloc_x2_cold` | x2, 16 steps, 64 B → 4 MiB, no warm-up | informational |
| `realloc_x2_warm` | same chain, ONE full untimed warm-up before the timer | owner decision-relevant |
| `realloc_x1p25` | x1.25, 32 steps, 64 B → 96,256 B | owner decision-relevant |

Arms (exact judge arm names): `sefer` (default config), `sefer_rm1` (rm1
advice config), `mi` (mimalloc).

**Owner timing criterion:** the upper bound of the paired 95% interval of the
ratio sefer/mi is ≤ 1.10 on `realloc_x2_warm` and on `realloc_x1p25`.
Cold x2 is informational and carries no criterion.

**`sefer_rm1/sefer` is separate row/flag-choice evidence only.** It is
reported for completeness; it is not a substitute for the sefer/mi criterion
and does not by itself justify any default or advertising change.

**Owner memory rule (applied exactly):** a memory violation exists iff BOTH
( median peak-RSS ratio vs current `sefer` > 1.10 ) AND ( median peak-RSS
delta vs current `sefer` > 64 MiB ) in a reported scenario. The rule is
applied per scenario to every scenario the slot reports — including cold x2,
whose TIME is informational but whose RSS evidence is reported and judged by
the same rule. Any performance
win that comes with a memory breach is escalated to the owner as an owner
question; it is not a GO here.

## 2. What is known (measured facts from prior work) vs unknown

**Measured, host-independent (deterministic counter oracle, task #366
results reported by the user; the raw P366 records are NOT present in this
checkout — the documented paths `docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS.md`
and `docs/perf/p366/` were referenced but the current checkout contains only
`docs/perf/p366/p366_slot.yml`; the numeric results below come from the task
description and are treated as preregistered expectations, not re-derived
here):**

- x2 chain (64 B → 4 MiB, 16 steps): 16 `realloc_calls`, 3 in-place (steps
  13–15), 13 moves total (11 `realloc_move_dest_small`, 2
  `realloc_move_dest_large_realloc_move`), 2,359,232 bytes copied.
- x1.25 chain (64 B → 96,256 B, 32 steps): 32 `realloc_calls`, 0 in-place,
  32 moves (all `realloc_move_dest_small`), 384,352 bytes copied.
- These counters are deterministic and host-independent.
- `sefer_rm1` x2: exactly 1 advice attempt expected per run (the chain's
  Large ReallocMove-origin step); `realloc_advice_applicable` true. x1.25 is
  below the 1 MiB advice minimum: advice not applicable, zero attempts is the
  expected, non-evidential value.
- Old P337-era timings were taken on different hosts and cannot be compared
  with anything measured in this slot.

**Unknown (must not be fabricated):** the per-cell raw wall-time records —
the 5 records per cell that P366 collected — are **not available in this
checkout**. Therefore:

- the per-cell standard deviation of log wall-time over those 5 values,
- the honest statistical power evaluation for 30 paired samples, and
- any derived power calculation

are **UNAVAILABLE** and are not reported. The repeat count of 30 per
scenario×arm is preregistered here as a decision-oriented repeat count; it is
**not claimed to be validated as powered**. If the P366 raw records are later
recovered from artifacts, the power evaluation may be added as a separate
addendum; it is not part of this preregistration.

## 3. Benchmark instrumentation (explicit statement)

Each job builds the judge binary **once**, with the same feature set for all
three arms:

```
cargo build --release --example g1_wild_judge --features "production internals bench-internals"
```

`bench-internals` is required for the realloc counters; therefore **all
reported times include the instrumentation overhead**. Nothing in this slot
is, or may be reported as, uninstrumented performance. The JSON record itself
carries `realloc_instrumentation:"bench_internals_on_times_include_overhead"`
on Sefer arms.

## 4. Entry point and decision scope

Entry point: **direct judge calls** (`g1_wild_judge <scenario> <arm> <seed>
<scale>`), the explicit chain entry path. Direct calls are decision-relevant
for this specific chain workload, but a pass here is **insufficient alone to
change the default**: no application-level mix has been measured, there is no
uninstrumented confirmation, other regressions are not covered, and the
broader G1 guard is not exercised. Any default change requires separate
evidence beyond this slot.

## 5. Slot structure (three jobs, one per scenario)

- Matrix of exactly **three jobs**, one per scenario (`realloc_x2_cold`,
  `realloc_x2_warm`, `realloc_x1p25`). Each job runs on one runner/host and
  nothing is pooled across jobs or hosts.
- Per job: ONE build, ONE binary used for all three arms in rotation
  (same host, same binary, same process identity per launch).
- 30 paired repetitions: each rep launches all three arms in rotating order
  `(rep + scenario_index + k) % 3` for k = 0..2, where scenario_index is
  fixed 0/1/2 for `realloc_x2_cold` / `realloc_x2_warm` / `realloc_x1p25`
  respectively, and rep runs 1..30.
- Plus one smoke launch per arm (3 smokes) before the series → 90 measured
  records + 3 smoke records per job.
- Machine identity recorded per job: CPU model and core count, rustc version,
  kernel, MemTotal, THP enabled/defrag, git HEAD (source SHA), `Cargo.lock`
  SHA-256, judge binary SHA-256. No machine-specific paths are recorded or
  hard-coded anywhere.
- Fail closed: any smoke failure, any launch failure, any record count
  mismatch, any JSON schema violation, any oracle mismatch fails the job.
  Artifacts upload with `if: always()`.

### Raw record capture

The judge prints `RESULT ...` lines and then one JSON record per run. Only
lines starting with `{` are captured to `raw.jsonl` (`grep '^{'`), so
exactly one JSON object per launch lands in the file. The series is accepted
only if `raw.jsonl` has **exactly 90 records** and every rep carries all
three arms exactly once.

### JSON record schema (strict validation, per record)

Root: `scenario`, `arm`, `elapsed_ns`, `peak_rss`, `ops`, and nested
`realloc_counters` containing `realloc_calls`, `realloc_inplace`,
`realloc_move_dest_small`, `realloc_move_dest_large_realloc_move`,
`realloc_move_dest_large_alloc`, `realloc_move_bytes`,
`realloc_move_origin_realloc_move`, `realloc_move_origin_alloc`,
`realloc_advice_attempts`, `realloc_advice_applicable`, `realloc_wall_ns`.
For `mi` the Sefer-specific counter/advice fields are `null` because mimalloc
carries no Sefer telemetry — NOT because of a separate off build: the slot
builds one binary WITH `bench-internals`, and with that feature the compiled
record template (realloc_diag.rs line 227) applies
`realloc_instrumentation:"bench_internals_on_times_include_overhead"` to
every arm including `mi` (the `bench_internals_off` template is only compiled
when the feature is absent, which never happens in this slot).
`realloc_wall_ns` is present for every arm. The instrumentation warning in §3
therefore applies to the binary itself; it does not claim that `mi` pays the
Sefer counter-increment overhead, only that all arms are measured on the same
instrumented build and nothing here is an uninstrumented perf measurement.
For the Sefer arms, the eight call/move counters are validated as
nonnegative numbers; `realloc_advice_attempts` is **nullable** — the judge
emits it as null when advice is not applicable/unavailable (ordinary `sefer`
in every scenario, and `sefer_rm1` on `realloc_x1p25`) — and when present it
must be a nonnegative number; `realloc_advice_applicable` is validated as a
boolean on every record.

**Time-source statement (do not misstate):** `realloc_wall_ns` is the judge's
own measured timer around the timed region, present for all arms, and is the
time used for the ratios; `elapsed_ns` is the process-level timer and is
recorded but not used for the criterion.

### Deterministic oracle (fail closed, per rep, Sefer arms)

For every `sefer` and `sefer_rm1` record:

- `realloc_x2_cold` and `realloc_x2_warm`: `realloc_calls == 16`,
  `realloc_inplace == 3`, total moves
  (`realloc_move_dest_small + realloc_move_dest_large_realloc_move +
  realloc_move_dest_large_alloc`) `== 13`,
  `realloc_move_dest_small == 11`,
  `realloc_move_dest_large_realloc_move == 2`,
  `realloc_move_bytes == 2359232`.
- `realloc_x1p25`: `realloc_calls == 32`, `realloc_inplace == 0`, total
  moves `== 32`, `realloc_move_dest_small == 32`, `realloc_move_bytes ==
  384352`.
- `sefer_rm1` x2 (cold and warm): `realloc_advice_applicable == true` and
  `realloc_advice_attempts == 1`. Every other Sefer-arm record (ordinary
  `sefer` in all scenarios and `sefer_rm1` on `realloc_x1p25`) must show
  `realloc_advice_applicable == false`; there its `realloc_advice_attempts`
  may be null and is not activation evidence either way.
- Any mismatch fails the slot before any summary is produced.

### Cold vs warmed semantics (per P366 slot)

`realloc_x2_cold`: the timed chain runs with no warm-up; counter/advice
baselines are taken before the timed region. `realloc_x2_warm`: ONE FULL
untimed warm-up chain runs first (geometric x2, no canary writes, final block
freed); it sits OUTSIDE the timed interval and OUTSIDE the counter/advice
delta window — the counter baseline and fresh-advice baseline are taken after
the warm-up, immediately before the timer. This matches the P366 slot's
documented warm semantics.

## 6. Reducer (embedded in the workflow)

The workflow embeds a Python 3 reducer (run `python3 -B -I`) that reads
`raw.jsonl` and, after all fail-closed validations pass, writes and prints a
markdown table to `$GITHUB_STEP_SUMMARY` with, per scenario:

- per-arm medians of `realloc_wall_ns` and of `ns_per_op`
  (`realloc_wall_ns / ops`);
- paired ratios as **geometric means of within-repetition ratios** with a
  Student-t 95% interval, df = 29 (n = 30 pairs), `tcrit = 2.045230`:
  `sefer/mi`, `sefer_rm1/mi`, and `sefer_rm1/sefer`;
- criterion flags: owner criterion met iff upper bound of the sefer/mi
  interval ≤ 1.10 on `realloc_x2_warm` and `realloc_x1p25`;
- median peak RSS per arm, median peak-RSS ratio vs `sefer`, median delta
  (MiB) vs `sefer`, and the owner memory-breach flag applied exactly as
  defined in §1 (breach iff ratio > 1.10 AND delta > 64 MiB).

The reducer prints numbers and flags only; the GO/NO-GO decision is the
owner's. A reducer self-test with synthetic records (constructed to satisfy
the schema and the oracle) is part of the slot's validation approach; the
synthetic test validates the arithmetic, never substitutes for real records.

## 8. Questions for the owner

These are decision questions for the owner, not questions this slot can
answer by measurement. They are asked in plain language and are preregistered
alongside the criteria above.

1. **Repeat count vs. power evidence.** Should the slot proceed with the
   preregistered 30 paired repetitions per scenario even though the baseline
   log-standard-deviation and power evaluation are unavailable (the P366
   per-cell raw records are not in this checkout), or should the P366 records
   be recovered from artifacts first so the power of 30 pairs can be assessed
   honestly before any run?
2. **Escalation on a passing ratio with a memory breach.** If the timing
   criterion (sefer/mi upper bound ≤ 1.10 on the warmed x2 and x1.25 chains)
   passes but the owner memory rule is breached (median peak-RSS ratio > 1.10
   AND median delta > 64 MiB vs current `sefer`), the preregistered outcome is
   escalation to the owner — the slot itself makes no decision. Can the owner
   confirm that any such decision (including whether the performance win is
   acceptable despite the breach) belongs to the owner alone, outside this
   slot?

## 9. Verification of this docs-only preregistration

Only the permitted checks were run on this change:

- strict YAML parse of `docs/perf/p405/p405_slot.yml` with `python -B -I`
  (`yaml.safe_load`; the Actions `on:` key parses — YAML 1.1 parsers may
  resolve it to the boolean `True`, which is syntactically valid and
  accepted);
- reducer synthetic-data self-test under `python -B -I`;
- `node scripts/verify-gate-report.mjs docs/perf/P405_REALLOC_TIME_SLOT_DESIGN.md`
- `node scripts/verify-structure-limits.mjs`
- `node scripts/verify-doc-inventories.mjs`
- `node scripts/ghost_inventory.mjs --check`

No cargo/test/bench/prohibited commands were run; no git writes; no
`.github/` changes.
