# P405 — Realloc-time slot design (docs-only preregistration)

Status: **executed preregistration** — the P405 slot ran. Run 1
(`48441308927`, slot commit `2da4f1c03feabd9469e3111f725aec6182978d56`) was
defective and produced no preserved artifacts (capture defect; see the
defect log in the results report). Run 2 (`48442638932`, slot commit
`0377bfb91e4cb9b2dbbb7e6f6e766ca0d23fbcc8`, main base
`b44038df9c647745af34aedd2d73b398cd998c4e`, manual dispatch on a temporary
branch as supplied) is the completed run; its results are reported in
`docs/perf/P405_REALLOC_TIME_SLOT_RESULTS.md` (the current result report).
The design text below is the preregistered content and is kept as-written.
**Reading rule: every pre-run status statement below ("no P405 measurements
yet", "no P405 slot run exists", "preregisters procedures and criteria
only", "DRAFT", and similar) is FROZEN HISTORICAL PREREGISTRATION LANGUAGE
— the state as of dispatch — and is NOT the current state.** The slot has
since run (run 2, `48442638932`); the current state is the results report
`docs/perf/P405_REALLOC_TIME_SLOT_RESULTS.md` and card 161 of
`docs/perf/OPEN_ITEMS.md`. The text below also carries the design's
schema note naming a nonexistent root `elapsed_ns` — that was an
ERRONEOUS preregistration schema requirement (the executed records carry
no such field); the slot validator was fixed post-run (see the results
report's defect log), and the preregistered embedded reducer, extracted
verbatim and run unchanged, passes on the real records. For historical
context, before the slot was
dispatched this document read: **DRAFT preregistration; no P405 measurements
yet.** The P366 raw
records (5 per cell, 9 cells) are merged and support the planning power
estimate in §2b, but no P405 slot run exists. This document and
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

**Measured, host-independent (deterministic counter oracle; the raw P366
records are NOW MERGED in this checkout under
`docs/perf/p366/results/<scenario>-<arm>/` — `records.jsonl`, `smoke.json`,
`machine.txt` per cell — see the P366 report
`docs/perf/P366_REALLOC_MOVE_COUNTERS_RESULTS.md` and its digest
`docs/perf/p366/p366_results_digest.py`; the counter expectations below are
confirmed against those merged raw records, not taken on trust):**

- x2 chain (64 B → 4 MiB, 16 steps): 16 `realloc_calls`, 3 in-place (steps
  13–15), 13 moves total (11 `realloc_move_dest_small`, 2
  `realloc_move_dest_large_realloc_move`), 2,359,232 bytes copied.
- x1.25 chain (64 B → 96,256 B, 32 steps): 32 `realloc_calls`, 0 in-place,
  32 moves (all `realloc_move_dest_small`), 384,352 bytes copied.
- These counters are deterministic and host-independent.
- `sefer_rm1` x2: exactly 1 advice attempt expected per run (the chain's
  Large ReallocMove-origin step); `realloc_advice_applicable` true. x1.25 is
  below the 1 MiB advice minimum: advice not applicable; the merged P366
  records show `realloc_advice_applicable == false` with
  `realloc_advice_attempts == 0` (a number, NOT null) for every `sefer_rm1`
  x1.25 record — the expected, non-evidential value.
- Old P337-era timings were taken on different hosts and cannot be compared
  with anything measured in this slot.

**Raw records now merged (P366):** the 9 P366 raw evidence cells (5 JSON
records per cell, 9 cells = three scenarios × three arms) are merged under
`docs/perf/p366/results/<scenario>-<arm>/records.jsonl`. They support a rough
PLANNING power estimate (below), but NOT any per-cell time comparison: each
cell ran on a **different host**, so the per-cell means are reported per arm
per host and cross-cell time means and ratios are **never pooled**. The
counts above are host-independent and remain authoritative.

## 2b. Planning power estimate from the P366 raw records (n = 40 chosen)

A reproducible generator `docs/perf/p405/p405_power_estimate.py` (Python
stdlib only, invoked `python -B -I`, `--results-dir docs/perf/p366/results`)
validates exactly five `{`-first JSON rows per each of the nine cells (reps
exactly 1..5, per-scenario expected ops 18/18/34) and generates the block
below: per-cell sample SD of `log(realloc_wall_ns)` and of `log(ns_per_op)`
(computed and reported separately: `ns_per_op` is a SEPARATE judge metric,
not `realloc_wall_ns/ops` — the judge reports that quotient as
`ns_per_op_raw` — so the two log SDs need NOT be equal even when `ops` is
constant within a cell, which it is: 18 for the x2 cells, 34 for x1.25) with
chi-square 95% CIs at df = 4 (stdlib: regularized incomplete gamma +
bisection on the CDF; the conventional chi-square SD interval assumes normal
log measurements, and with df 4 the exact multipliers 0.5991 to 2.8736 make
the CI span a factor of about 4.80 — very wide uncertainty); paired log SD
`sqrt(sd_a² + sd_b²)` for the pairs `(sefer,mi)`, `(sefer_rm1,mi)`,
`(sefer_rm1,sefer)` — an exact decomposition only under independence, i.e. a
planning proxy that upper-bounds the paired SD under positive arm
correlation but is NOT guaranteed conservative under negative covariance;
and 95% half-widths for n = 30/40/50 using the exact two-sided
critical values `tcrit(30) = 2.045230` (df 29), `tcrit(40) = 2.022691`
(df 39), `tcrit(50) = 2.009575` (df 49), asserted verbatim in the script.
The generated block below is inserted verbatim; byte identity is verified by
`--check-report docs/perf/P405_REALLOC_TIME_SLOT_DESIGN.md`.

<!-- BEGIN GENERATED P405 POWER ESTIMATE (docs/perf/p405/p405_power_estimate.py, verbatim) -->
### P405 planning power estimate from the merged P366 raw records

Generated by `docs/perf/p405/p405_power_estimate.py` (Python stdlib only, `python -B -I`, `--results-dir docs/perf/p366/results`). Rough PLANNING estimate from 5 records per cell on nine cells (three scenarios x three arms). Every cell ran on a different host: the SDs below are within-cell same-host SDs, and cross-cell time means and ratios are NEVER pooled (hosts differ, so cross-host mean or ratio comparison is invalid). Because the arms were not paired across these cells, the paired log SD for a pair (a, b) is estimated as sqrt(sd_a^2 + sd_b^2), which is an exact decomposition ONLY under INDEPENDENCE: with unknown covariance this sqrt-of-sum-of-variances is a planning PROXY, conservative (upper-bounding the paired SD) when the arm correlation is positive, but NOT guaranteed conservative under negative covariance, where it can UNDERestimate the paired SD. Actual same-host paired data (the slot's own n=40 records) decides; the n=40 slot evaluation is authoritative and this estimate guarantees nothing.

ns_per_op is a SEPARATE judge metric, not realloc_wall_ns divided by ops (in the raw P366 records ns_per_op differs from realloc_wall_ns/ops, which the judge reports as ns_per_op_raw), so log sd(ns_per_op) and log sd(realloc_wall_ns) NEED NOT be equal even when ops is constant within a cell (ops is constant here: 18 in both x2 cells, 34 in x1.25). They are computed and reported separately.

**Table 1 -- per-cell sample SD of log(realloc_wall_ns) and of log(ns_per_op), with chi-square 95% CI (df = 4, five records per cell; the conventional chi-square SD interval ASSUMES the log measurements are normal). The intervals are very wide: with df 4 the exact 95% chi-square multipliers are sqrt(4/11.1432868) = 0.5991 to sqrt(4/0.4844186) = 2.8736, so the CI spans a factor of about 4.80 -- the SD is known only to within roughly a factor of 3 in either direction, and all derived half-widths inherit this uncertainty):**

| cell | sd log(wall) | 95% CI | sd log(ns/op) | 95% CI |
|---|---:|---|---:|---|
| realloc_x2_cold-sefer | 0.0263 | [0.0157; 0.0755] | 0.0312 | [0.0187; 0.0896] |
| realloc_x2_cold-sefer_rm1 | 0.1368 | [0.0820; 0.3932] | 0.1390 | [0.0833; 0.3995] |
| realloc_x2_cold-mi | 0.2506 | [0.1502; 0.7202] | 0.2580 | [0.1546; 0.7415] |
| realloc_x2_warm-sefer | 0.0676 | [0.0405; 0.1942] | 0.0692 | [0.0415; 0.1989] |
| realloc_x2_warm-sefer_rm1 | 0.1559 | [0.0934; 0.4480] | 0.1656 | [0.0992; 0.4757] |
| realloc_x2_warm-mi | 0.2605 | [0.1561; 0.7485] | 0.2700 | [0.1618; 0.7758] |
| realloc_x1p25-sefer | 0.0296 | [0.0178; 0.0852] | 0.0393 | [0.0235; 0.1128] |
| realloc_x1p25-sefer_rm1 | 0.0901 | [0.0540; 0.2588] | 0.0891 | [0.0534; 0.2561] |
| realloc_x1p25-mi | 0.0728 | [0.0436; 0.2091] | 0.0872 | [0.0522; 0.2505] |

**Table 2 -- paired planning table for ALL THREE scenarios (cold x2 is informational for time but is included as requested planning data): paired log SD sqrt(sd_a^2+sd_b^2) (independence proxy), 95% half-width h(n) = tcrit x sd_pair / sqrt(n) with the exact two-sided 95% Student-t critical values tcrit(30)=2.045230 (df 29), tcrit(40)=2.022691 (df 39), tcrit(50)=2.009575 (df 49); the largest observed point ratio that could still meet the owner criterion (upper bound <= 1.10), i.e. 1.10/exp(h40); and the upper bound exp(h) for assumed point ratios 1.00/1.05/1.10/1.30. The criterion applies ONLY to realloc_x2_warm and realloc_x1p25 sefer/mi; cold x2 rows are informational:**

| scenario | pair | sd_pair | h30 | h40 | h50 | max point meeting upper<=1.10 (h40) | upper@1.00 (h40) | upper@1.05 (h40) | upper@1.10 (h40) | upper@1.30 (h40) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| realloc_x2_cold | sefer/mi | 0.2520 | 0.0941 | 0.0806 | 0.0716 | 1.0148 | 1.0839 | 1.1381 | 1.1923 | 1.4091 |
| realloc_x2_cold | sefer_rm1/mi | 0.2855 | 0.1066 | 0.0913 | 0.0812 | 1.0040 | 1.0956 | 1.1504 | 1.2052 | 1.4243 |
| realloc_x2_cold | sefer_rm1/sefer | 0.1393 | 0.0520 | 0.0446 | 0.0396 | 1.0521 | 1.0456 | 1.0978 | 1.1501 | 1.3592 |
| realloc_x2_warm | sefer/mi | 0.2691 | 0.1005 | 0.0861 | 0.0765 | 1.0093 | 1.0899 | 1.1444 | 1.1989 | 1.4168 |
| realloc_x2_warm | sefer_rm1/mi | 0.3036 | 0.1134 | 0.0971 | 0.0863 | 0.9982 | 1.1020 | 1.1571 | 1.2122 | 1.4325 |
| realloc_x2_warm | sefer_rm1/sefer | 0.1699 | 0.0635 | 0.0543 | 0.0483 | 1.0418 | 1.0558 | 1.1086 | 1.1614 | 1.3726 |
| realloc_x1p25 | sefer/mi | 0.0786 | 0.0293 | 0.0251 | 0.0223 | 1.0727 | 1.0254 | 1.0767 | 1.1280 | 1.3331 |
| realloc_x1p25 | sefer_rm1/mi | 0.1158 | 0.0432 | 0.0370 | 0.0329 | 1.0600 | 1.0377 | 1.0896 | 1.1415 | 1.3490 |
| realloc_x1p25 | sefer_rm1/sefer | 0.0948 | 0.0354 | 0.0303 | 0.0269 | 1.0671 | 1.0308 | 1.0823 | 1.1339 | 1.3400 |

**Table 3 -- workload-timer aggregate for the retimed slot (resource estimate only, NOT an effect estimate): per scenario, the sum of the three arms' per-cell mean `realloc_wall_ns` (three different hosts; summed ONLY as a timed-work resource estimate, never pooled as a mean comparison), the n=40 timed-work total 40 x that sum, plus three smoke timed chains (one per arm). This covers the TIMED REGION only: it excludes process startup/telemetry, checkout, toolchain and build; P366 does not record per-launch process startup duration, so the full job runtime cannot be accurately predicted from the records. The slot's 120-minute timeout is retained as generous for exactly this reason:**

| scenario | sum of arm mean realloc_wall_ns (s) | n=40 timed chains (s) | + 3 smokes (s) | timed-work total (s) |
|---|---:|---:|---:|---:|
| realloc_x2_cold | 0.004 | 0.154 | 0.004 | 0.158 |
| realloc_x2_warm | 0.003 | 0.102 | 0.003 | 0.104 |
| realloc_x1p25 | 0.001 | 0.039 | 0.001 | 0.040 |

**Slot choice: n = 40 paired repetitions (df = 39, tcrit = 2.022691 (df 39)).** Justification: on the decision-critical `realloc_x2_warm` `sefer`/`mi` pair, h30 = 0.1005 exceeds ln(1.10) = 0.0953, while h40 = 0.0861 falls below it (assuming an observed point ratio of 1.0, the upper bound would then be ~1.0899). This is NOT enough to assure the criterion when the true point ratio is around 1.05 (upper ~1.05 x exp(h40)), and n=50 still does not guarantee it: the criterion is upper CI <= 1.10, decided by the slot's own data.

All figures above are a rough planning estimate based on only 5 records per cell, each cell on a different host; actual same-host paired variability may be lower or higher. The n=40 slot evaluation is authoritative. Owner criteria are unchanged.
<!-- END GENERATED P405 POWER ESTIMATE -->
This estimate is rough planning evidence only, not a measurement of the
slot's own variability; see the uncertainty caveats at the top of the
verbatim block above. The n=40 slot evaluation remains authoritative.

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
- 40 paired repetitions: each rep launches all three arms in rotating order
  `(rep + scenario_index + k) % 3` for k = 0..2, where scenario_index is
  fixed 0/1/2 for `realloc_x2_cold` / `realloc_x2_warm` / `realloc_x1p25`
  respectively, and rep runs 1..40.
- Plus one smoke launch per arm (3 smokes) before the series → 120 measured
  records + 3 smoke records per job.
- Launch count per job: 3 smoke launches + 40 reps x 3 arms = **123 judged
  launches** (120 measured records). Duration estimate: the timed work is
  n = 40 x the sum of the three arms' per-cell mean `realloc_wall_ns` (from
  the P366 records; a workload-timer aggregate on three different hosts, a
  resource estimate only, NOT an effect estimate), plus three smoke timed
  chains — Table 3 in §2b gives the per-scenario timed-work totals (tens of
  milliseconds to ~0.16 s per job). This covers the TIMED REGION only: it
  excludes process startup/telemetry, checkout, toolchain and build; P366
  does not record per-launch process startup duration, so the full job
  runtime cannot be accurately predicted from the records. The slot's
  generous 120-minute timeout is retained.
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
only if `raw.jsonl` has **exactly 120 records** and every rep carries all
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
nonnegative numbers; `realloc_advice_attempts` is **nullable on ordinary
`sefer` and on `mi`** — the judge emits null there — but on `sefer_rm1` over
`realloc_x1p25` the merged P366 records show the KEY with the NUMBER `0`
(advice not applicable, zero attempts, non-evidential), which the slot
validates as exactly `0`, not null; when present on any Sefer record it must
be a nonnegative number; `realloc_advice_applicable` is validated as a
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
  `realloc_advice_attempts == 1`. Every other Sefer-arm record must show
  `realloc_advice_applicable == false`; ordinary `sefer` (all scenarios) must
  show `realloc_advice_attempts == null`, while `sefer_rm1` on `realloc_x1p25`
  must show `realloc_advice_attempts == 0` exactly (the merged P366 value;
  not activation evidence either way).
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
  Student-t 95% interval, df = 39 (n = 40 pairs), `tcrit = 2.022691`:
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

1. **Escalation on a passing ratio with a memory breach.** If the timing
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
- power-estimate generator self-test and byte-identity check:
  `python -B -I docs/perf/p405/p405_power_estimate.py --results-dir docs/perf/p366/results --check-report docs/perf/P405_REALLOC_TIME_SLOT_DESIGN.md`;
- `node scripts/verify-gate-report.mjs docs/perf/P405_REALLOC_TIME_SLOT_DESIGN.md`
- `node scripts/verify-structure-limits.mjs`
- `node scripts/verify-doc-inventories.mjs`
- `node scripts/ghost_inventory.mjs --check`

No cargo/test/bench/prohibited commands were run; no git writes; no
`.github/` changes.
