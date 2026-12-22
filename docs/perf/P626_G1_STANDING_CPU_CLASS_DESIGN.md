# P626 — G1 standing position of current production sefer vs mimalloc, stratified by CPU class — design and preregistration

**Status:** DESIGN — preregistered before any P626 data; the P626 number is verified free. This change ships the design AND the slot package in `docs/perf/p626/` plus the manual-only workflow `.github/workflows/p626_slot.yml`; it performs no dispatch and no measurement and changes no runtime, default, feature or Cargo configuration. The slot is dispatched manually (the `.github/workflows/p626_slot.yml` `workflow_dispatch` trigger); one dispatch = one CI job = one host = one recorded CPU class; the numbers a run produces are read by the package digest/planner, never hand-entered.

**Style note:** repo style is English; this document follows P608/P624 conventions (`docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_DESIGN.md`, `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md`).

## 1. Question and motivation

Determine, **per CPU class**, per G1 scenario and per axis (time, memory), whether the current `production` sefer meets the owner's G1 goal against mimalloc:

- **Time:** PASS iff the upper bound of the paired 95% interval of `sefer/mi` `ns_per_op` ratio is <= 1.10.
- **Memory:** violation iff median peak-RSS ratio > 1.10 **AND** median delta > 64 MiB (67,108,864 bytes, both conditions); PASS iff no violation.

**Why needed:** P608 measured current production on one host (`Intel(R) Xeon(R) 6975P-C`, run `50292104770`, one job, 392 records): memory showed **no violation** in any G1 scenario vs `mi` (worst ratio 1.0653 grow64, `docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_RESULTS.md` outcome A), but time in `growmix` was 1.0925 [1.0818; 1.1033] — the upper bound above 1.10 (the owner's session-rule view, informationally reported, not P608's preregistered criterion). For `AMD EPYC 9V74` only a pre-compact-segment-prefix (pre-P593) measurement exists. The decision impacts whether P611 (flush-mix) and conditional carve-first (P621) are needed.

## 2. Reuse — nothing new invented

- Judge: `examples/g1_wild_judge.rs` **as-is** — no judge or example edit, no feature change.
- P608 machinery: slot validate/reduce/selftest shape, exact dual-memory rule (ratio > 1.10 AND delta > 64 MiB), compact payload-start oracle, features identity, frozen checksum/ops table, frozen record counts (`docs/perf/p608/p608_slot_tools.py`, `docs/perf/p608/p608_slot.yml`).
- P624 stratification: `machine.txt` O5r recording (first workflow step, before checkout — the P624 lesson that `actions/checkout@v4` `clean: true` deletes workspace files), the exact CPU-model normalization rule imported from `p624_order_audit.normalize_cpu` (trim; strip one trailing ` (\d+ logical cores)`; collapse internal whitespace to one space; trim; case-sensitive; empty/unparsable -> VOID), the coverage-plan pattern, and the deterministic per-file uncompressed packer/archive/manifest pattern (`docs/perf/p624/README.md`).
- The verdict/cell rules of §8 are implemented once in `docs/perf/p626/p626_cells.py` and shared by the digest (`p626_results_digest.py`) and the coverage planner (`p626_coverage_plan.py`) — the same definition is used for verdicts, coverage and stopping. The raw-file contract `timing_<scenario>_r<round>_p<pos>_<arm>.stdout` / `.status` / `.stderr` is built into `raw.jsonl` by `p626_slot_tools.py collect --dir`.

**No new working arms:** `sefer` (production), `sefer_control` (same binary, arm label `sefer_control`), `mi` (mimalloc 0.1.52). **`sys` is NOT run**: the owner's goal names mimalloc; adding `sys` would cost 1/3 more launches for context only (the judge supports it, but collection time is not free in it).

## 3. Scenarios, order, records

- All **7** G1 scenarios: `grow64`, `grow1k`, `growmix`, `regrow`, `large`, `wild`, `phase`.
- **One dispatch = one CI job = one host = one recorded CPU class**; the job runs all 7 scenarios; **12 rounds per scenario**.
- Each round is a **6-launch mirrored ABBA block** with `ARMS=(sefer, sefer_control, mi)`: for round `r = 1..12`, `shift = ((r-1)//2) % 3`, `base = ARMS[shift:] + ARMS[:shift]`; odd `r`: `base + reversed(base)`; even `r`: `reversed(base) + base`. Each round places each arm twice in mirror-symmetric positions; over 12 rounds every arm occupies every position 4/12 and every pair has each relative order half the pairs.
- Seed 1, scale 1. **504 records per job** (7 x 12 x 6), 168 records per arm. One host per job; one fresh process per launch.

## 4. Oracles (fail-closed; any oracle failure -> the job is VOID and its data is not evidence)

- **O1 build features composition:** `features.txt` exactly `production`; the `Cargo.toml` `production = [...]` line recorded verbatim and must include `compact-segment-prefix`; the build line is exactly `cargo build --release --example g1_wild_judge --features production` — no feature added or removed (P608 §3.3 discipline).
- **O2 checksum and operation count:** per scenario every record must carry the frozen expected ops and frozen expected checksum (from P608 raw, same judge workload):

| scenario | ops | checksum |
|---|---:|---:|
| grow64 | 33554432 | 2147483648 |
| grow1k | 2097152 | 1073741824 |
| growmix | 2920386 | 1224398386 |
| regrow | 2191530 | 919196782 |
| large | 10374 | 27792794690 |
| wild | 8573461 | 5661061260 |
| phase | 36626747 | 4190168626 |

- **O3 compact layout:** every record's `compact_prefix` must have `binary_mode=compact-on`, `feature_enabled=true`, `effective_compact=true`, `payload_start_bytes=8192`, `expected_payload_start_bytes=8192` (270336 or any other value -> VOID; P608 payload-start oracle).
- **O4 record integrity:** `smaps_errors == 0`; positive `peak_rss` and `ns_per_op`; all numbers finite; strict JSON parsing rejecting duplicate keys and nonfinite values; exact 504-record grid and order journal.
- **O5r CPU class:** the FIRST workflow step records `machine.txt` into `$RUNNER_TEMP` **before** checkout/build (P624 lesson: checkout clean deletes workspace files), copied to `$OUT` after checkout; missing/unparsed CPU model -> VOID; normalization = the P624 exact rule above; **no frozen class match, no class retry, no class attempt cap**. Artifact-level check: `machine.txt` must exist and parse.

All oracles are **fail-closed**: any oracle failure makes the job VOID and its data is not evidence.

## 5. Time estimator (owner's paired wording)

Per scenario per job: for each round `r`, compute the block mean `ns_per_op` of `sefer`'s 2 records in round `r` divided by the block mean of `mi`'s 2 records in round `r`; take the geometric mean over the 12 per-round log ratios with a two-sided 95% Student-t interval, df = 11 (tcrit = 2.200985...). **PASS iff upper <= 1.10, else FAIL.**

**FAIL on time means "the upper bound is above 1.10", i.e. parity is NOT SHOWN — it is not "proven slower".** The digest prints each selected job's lower bound in its own column and adds a separate `slower-proven` mark for a cell when a selected job's lower bound is above 1.10 (then slower-than-threshold is proven for that job).

**Relation to P608 (must be stated):** P608 used the slot estimator on 7 per-round block-mean ratios with Student-t df=6 on `sefer/mi` (informational there, not the owner's pairwise wording). P626 switches to the paired per-round estimator (df=11) because one symmetric 6-record block per round gives 12 pairs. Same geometric-mean-of-log-ratios family, different rounds/df/arms. **No cross-run numeric comparison; P608 numbers are context only.**

## 6. Memory estimator

Per scenario per job: median `peak_rss` over all 24 `sefer` records vs all 24 `mi` records (12 rounds x 2 records each); ratio and delta compared exactly in rational arithmetic; **violation iff ratio > 1.10 AND delta > 64 MiB (67,108,864 bytes)**; PASS iff no violation, else FAIL. Same frozen rule as P608 (`docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_DESIGN.md` §2.3).

A memory breach is a **FAIL of that cell**; the job remains **memory-valid** — validity never depends on the outcome.

## 7. Control anchor

`sefer_control/sefer` per-round block-mean ratios per scenario, GM point and 95% t interval with df = 11, reported. **The GATE uses the POINT GM only, inclusive window [0.94, 1.06].**

The anchor gate is evaluated **per (job, scenario)**: if a scenario's anchor point leaves the window, that (job, scenario) TIME cell is not valid — it is excluded from the time-valid job count of that scenario in the class, and reported as **anchor-failed**. The job's memory cells and its other six scenario time cells are unaffected. An anchor failure never yields a PASS/FAIL about the allocator; the job may be re-dispatched as a new run id (numeric run id orders the cell, see §8) under the same definition.

**Why [0.94, 1.06] and point-only (from existing data):**
- P608 same-binary pos1-vs-pos4 (two sefer records in the same ABBA block, n=14 pairs, df=13): per-scenario point GM range 0.9875..1.0093.
- P615: 12 jobs anchor full GM range 0.9816..1.0137; after/before order-subset range 0.9486..1.0291; the old [0.98, 1.02] interval window failed 5/12 jobs (`docs/perf/P615_LARGE_DENSE_FAULT_PATH_SLOT_RESULTS.md:61-72`).
- P624: 5 class anchors point range 0.9729..0.9987; 3/5 intervals wider than the old 0.0400 window.

[0.94, 1.06] covers all observed point/subset estimates. Use the point, not the interval, because precision is carried by the `sefer/mi` interval; requiring the anchor CI inside a window conflated precision with bias (P624 lesson). An anchor failure therefore **cannot turn host noise into an allocator verdict**.

## 8. Verdict rules, target classes, coverage

- Classes are **NEVER mixed or pooled**; one job = one host; verdict per (class, scenario, axis) is PASS / FAIL / **insufficient data**.
- **Cell validity is independent of the outcome.** A job that passed the oracles is memory-valid in every scenario; it is time-valid in a scenario iff that scenario's anchor point GM is inside [0.94, 1.06]. Validity is per (job, scenario), not per job.
- **One build:** all jobs of a results package come from one source tree, one `Cargo.lock` and one rustc; the digest fails closed otherwise, so all dispatches of the campaign use one fixed ref.
- **Verdict selection:** for a cell (class, scenario, axis) the valid jobs of that class for that cell/axis are ordered by numeric run id ascending (run_id, then run_attempt, then job name, then task id); the verdict uses EXACTLY the first n_min = 3 valid jobs in that order. PASS iff all three PASS, FAIL iff at least one FAIL. The order and the count are fixed before data and do not depend on outcomes. Further valid jobs are printed descriptively only and never change the verdict (this keeps the verdict independent of how many jobs a class happens to collect; the P624 lesson). Fewer than 3 valid jobs -> `insufficient data`, which is neither PASS nor FAIL.
- **Time FAIL** = parity not shown (see §5); the printed table carries the lower bound and the separate `slower-proven` mark (count of selected jobs whose lower bound is above 1.10).
- **Target classes:** the five mandatory stop classes `INTEL(R) XEON(R) PLATINUM 8573C` (7/21), `AMD EPYC 7763 64-Core Processor` (6/21), `AMD EPYC 9V74 80-Core Processor` (3/21), `Intel(R) Xeon(R) 6973P-C` (2/21), `Intel(R) Xeon(R) 6975P-C` (2/21), plus the optional class `AMD EPYC 9V45 96-Core Processor` (1/21), which is evaluated by the same rules if it reaches 3 valid jobs but NEVER holds the stop condition. Frequencies are from the 21 archived P609/P615/P617 tasks (P624 design §1.4). Any other observed class is reported and evaluated when it reaches n_min but is not a stopping target. Never-observed target classes stay `not observed`.
- **Coverage and stopping (same definition as the verdicts and the planner):** a class is covered when EACH of the 7 scenarios has >= 3 valid jobs on the TIME axis AND >= 3 valid jobs on the MEMORY axis. Early STOP when every one of the five mandatory classes is covered; maximum **M = 80** dispatches; if M is reached, uncovered classes/scenarios stay `insufficient data` / `not observed`, never silently skipped. The stopping rule and the coverage planner use the same definition as the verdict conditions (the P624 lesson: the early stop there did not match the letter conditions and the anchor window was narrower than noise).
- **Coverage model** (`docs/perf/p626/p626_coverage_plan.py --model`, output without the title and the cost lines, which are restated under Cost):

```
Assumptions: all dispatched jobs are valid and i.i.d., one class draw per dispatch from the conditional multinomial over the five stop classes (p_i = k_i/21 from the class frequencies of the 21 archived P609/P615/P617 tasks, P624 design section 1.4); the remaining 1/21 is the optional class AMD EPYC 9V45 96-Core Processor, which is evaluated by the same verdict rules when it reaches n_min but never holds the stop condition and acts as a no-progress outcome; the frequencies are a NONSTATIONARY empirical estimate from 21 archived tasks, not a guarantee; a valid job contributes to all 7 scenarios; invalid (VOID) jobs consume a dispatch and contribute nothing.
M = 80; stop classes = 5; N_MIN = 3; 1 dispatch = 1 job = 1 class draw

per-class table (expected jobs = 80*p_i; shortfall = P(<3 valid jobs in 80), exact binomial sum):
- INTEL(R) XEON(R) PLATINUM 8573C | 7/21 | 26.7 | 0.000000
- AMD EPYC 7763 64-Core Processor | 6/21 | 22.9 | 0.000000
- AMD EPYC 9V74 80-Core Processor | 3/21 | 11.4 | 0.000450
- Intel(R) Xeon(R) 6973P-C | 2/21 | 7.6 | 0.014807
- Intel(R) Xeon(R) 6975P-C | 2/21 | 7.6 | 0.014807

P(all 5 stop classes covered by M=80) = 0.970069
expected dispatches to coverage = 43.1873 (truncated at 400 steps; tail bound P(not covered after 400) = 8.38e-15, negligible)

invalid-job sensitivity (per-dispatch validity q; an invalid dispatch draws a class but adds nothing):
q | P(covered by M=80) | expected dispatches
1.00 | 0.970069 | 43.1873
0.95 | 0.958690 | 45.4603
0.90 | 0.943341 | 47.9859
0.80 | 0.895669 | 53.9842

per-cell anchor-failure sensitivity (APPROXIMATION of the simultaneous-scenario model: each job is memory-valid everywhere and, independently per scenario and per job, time-valid with probability 1 - f; a class is time-covered in a scenario when >= 3 of its jobs are time-valid there; scenario independence within a job is assumed):
f | P(all 7 scenarios x 5 stop classes time+memory covered by M=80)
0.00 | 0.970069
0.05 | 0.913414
0.10 | 0.857382
0.20 | 0.701312

optional class AMD EPYC 9V45 96-Core Processor: not part of the stop condition; probability it reaches >= 3 valid jobs in 80 dispatches = 0.739717
```

In words: all dispatched jobs are assumed valid and i.i.d., one class draw per dispatch from the conditional multinomial over the five stop classes with p = k/21 and the remaining 1/21 as the optional class (a no-progress outcome for the stop condition); the frequencies are a nonstationary empirical estimate from 21 archived tasks, not a guarantee; a valid job contributes to all 7 scenarios; invalid (VOID) jobs consume a dispatch and contribute nothing; the per-cell sensitivity is an approximation assuming independent per-scenario, per-job anchor exclusion.

- **Cost (INFERRED from P608, not measured for P626):** P608 run `50292104770` (one job, 392 records) took 198 s wall (45 s build + 135 s serial collection + ~6 s overhead); linear launch scaling 504/392 = 1.2857 gives collection ~173.6 s and ~224.6 s per dispatch. Expected cost 43.1873 x 224.6 s = **2.7 h**; cap 80 x 224.6 s = **5.0 h**; planning timeout 90 min per manual dispatch. **All cost figures are INFERRED, not measured.**

## 9. Outcome table and action

No letter is needed: the result is a table per (class, scenario, axis) printed by `p626_results_digest.py` (matrix class x scenario per axis): PASS / FAIL / insufficient data. **No outcome changes any default, threshold, Cargo feature or THP knob.** Mapping to owner decisions: a FAIL in `growmix` time motivates **P611 flush-mix**; memory or time FAILs motivate conditional **carve-first P621**; `insufficient data` is neither PASS nor FAIL.

## 10. Package files (all delivered by this change, all present)

- `docs/perf/P626_G1_STANDING_CPU_CLASS_DESIGN.md` — this design.
- `docs/perf/p626/README.md` — package overview (pointer, commands, storage).
- `docs/perf/p626/p626_slot_tools.py` — machine class, collect, validate, reduce, identity, selftest; machine-readable job reduction.
- `docs/perf/p626/p626_cells.py` — the §8 cell validity, first-three-by-run-id selection, class-mixing guard, stop state; selftest.
- `docs/perf/p626/p626_pack_results.py` — deterministic packer/verifier/loader (one tar.gz per job, manifest); selftest.
- `docs/perf/p626/p626_results_digest.py` — digest over a packed results dir: per-class per-scenario time+memory table, descriptive rows, matrices, stop summary; selftest.
- `docs/perf/p626/p626_coverage_plan.py` — coverage model (M = 80, 5 stop classes, sensitivities) and coverage plan over a packed results dir; selftest.
- `docs/perf/p626/p626_slot_shell_emul.py` — cargo-free emulator of the workflow's real shell blocks (temp sandbox only).
- `docs/perf/p626/p626_slot_fixtures.py` + `docs/perf/p626/fixtures/README.md` + `docs/perf/p626/fixtures/cases/` + `docs/perf/p626/fixtures/results/` — synthetic fixtures, **NOT measured data** (PASS, FAIL, insufficient data, anchor out of window in one scenario, a fourth valid job with a different outcome, a VOID job, a class never observed; class mixing is refused by the code); never citable.
- `.github/workflows/p626_slot.yml` — manual `workflow_dispatch` only, retention 30 days (<= 90), timeout 90 min.

**Storage:** per-file uncompressed policy; one deterministic tar.gz per job (mtime = 0, uid/gid = 0, sorted members); the built binary `bin/` is dropped before upload and its sha256 kept in `binary.sha256`; a data file at or above 2 MiB fails the pack closed; manifest `manifest.sha256.json` bounded at 4096 bytes per dispatch; `machine.txt` must exist and parse in every archive (artifact-level O5r) or the pack fails closed. No results docs exist — no P626 data exists.

## 11. Do not repeat / revisit triggers

- **Do not:** pool classes or hosts; run `sys`; re-dispatch the P608 definition as a substitute; compare P626 numbers numerically to P608 numbers; exceed M = 80; change n_min = 3 or the first-three-by-run-id selection after data; hand-enter table numbers (the digest derives them from raw records).
- **Revisit when:** the production bundle (`Cargo.toml` `production` line) changes; the judge workload or checksums change; the owner changes n_min, M, the target classes, or the anchor window; or a class verdict differs (that is a result, not a contradiction to reconcile).

## 12. Preregistered decisions (frozen before data; recorded for reference, not awaiting a signature)

1. **n_min = 3** valid jobs per cell; the verdict comes from exactly the first three valid jobs in numeric run-id order.
2. **M = 80** maximum dispatches and the early-stop rule exactly as §8.
3. Five **mandatory stop classes** plus the optional `AMD EPYC 9V45 96-Core Processor`, which never holds the stop condition.
4. The anchor **point window [0.94, 1.06]** evaluated per (job, scenario) with exclusion-not-verdict behaviour.
5. The owner **paired time estimator** (12 per-round pairs, df = 11, upper <= 1.10; FAIL = parity not shown; a lower bound > 1.10 is marked `slower-proven`).
6. **No `sys`** arm.
7. **One job runs all 7 scenarios, 12 rounds, 504 records.**
8. Two axes (**time, memory**) — not three.
9. **Invalid/VOID data is not evidence** and **classes are never pooled**.
