# P422 — Idle-release slot results (measurement-only: no runtime code and no default changed)

**Status: measurement-only `bench` evidence.** This report documents CI run
`48713206832` of the manual-dispatch-only P422 slot (`docs/perf/p422/p422_slot.yml`,
not merged, not linked from any workflow). It changes no runtime code and no
shipped default; the opt-in `large-cache-idle-release` feature stays off by
default and out of `production`. No GO/NO-GO decision is made here; every
decision is the owner's. Companion CSV:
`docs/perf/P422_IDLE_RELEASE_RESULTS_summary.csv`;
raw records, host identity and the digest script are under `docs/perf/p422/results/`.

## 1. Question and scope

Task #397 (implementation/measurement ask from the P416 design, #383/#391):
does the opt-in owner-idle release mode (`LargeCacheConfig::new().release_after_idle()`,
feature `large-cache-idle-release`) measurably release cached Large spans after
a quiet interval, at what time cost on the dense phase and on the first
post-pause operation, and without breaching the preregistered memory guard?
The slot's build is explicitly non-production: `production` implies
`large-cache-adaptive`, which is excluded by the idle conjunction. The exact
feature set of every job build (`FEATURES` in `docs/perf/p422/p422_slot.yml`)
is:

`alloc-global alloc-xthread alloc-decommit fastbin alloc-segment-directory primordial-lazy-commit small-pool-adaptive large-cache-extended large-cache-idle-release internals bench-internals`

This is a non-production, non-default feature set (no `production`, no
`large-cache-adaptive`, no `numa-aware`); results describe this build only.

**Entry point under test:** direct allocator entry points from the G1 judge
(`examples/g1_wild_judge`, `idle_diag.rs` protocol) — a synthetic direct-call
workload. There is no `#[global_allocator]` in this slot; this is not a
production-chain measurement. `bench-internals` instrumentation is common to
all arms of a job (one binary per job).

## 2. Run and source identity

- CI run `48713206832`, manual workflow dispatch of the slot on a disposable
  branch. Slot commit `3530994585bdf65a5b61be065bb910f4b741e7ae` (recorded by
  all three jobs' `machine.txt` git HEAD), based on main
  `4de422a44ea328f6e92a7c801269950c8c03fea1`. The branch was not merged.
- Exactly three independent jobs, one host and one judge build per job:
  - `large_dense_idle1` — 7 arms x 10 paired reps = 70 records; AMD EPYC 7763
    64-Core Processor, 4 logical cores, Linux GitHub-hosted runner (THP `madvise`);
    judge binary SHA-256 `5ec06e1c...7171` (full hash in
    `docs/perf/p422/results/large_dense_idle1/bin.sha256`).
  - `large_dense_idle1_nopause` (control C) — same 7 arms, 70 records; AMD
    EPYC 9V74 80-Core Processor, 4 logical cores, Linux; binary
    `3d964c80...5368`.
  - `large_dense` (baseline context) — 4 arms x 10 reps = 40 records; Intel
    Xeon Platinum 8573C, 4 logical cores, Linux; binary `ade8722a...e1b`.
  Each repeat carries each arm exactly once; nothing is pooled across jobs
  (three different hosts), and every comparison below stays inside one job.
- Host identity provenance (direct vs inferred): each job's `machine.txt`
  records the CPU model, THP mode and MemTotal DIRECTLY. The OS attribution
  (Linux, GitHub-hosted ubuntu runner) is INFERRED from the slot workflow
  (`runs-on: ubuntu-latest`) and the slot's `/proc`- and `/sys`-based
  collection — `machine.txt` does NOT record an OS field, and no exact kernel
  or distro version is captured anywhere in the artifacts. The digest's `os`
  label (and the CSV `os` column) therefore states its own source: the slot
  workflow, not `machine.txt`.
- Raw records are stored gzip-compressed per directory
  (`raw.jsonl.gz`, `smoke.jsonl.gz`), with SHA-256 of the uncompressed
  originals alongside (`raw.jsonl.sha256`, `smoke.jsonl.sha256`); source-copy
  and hash audit in `docs/perf/p422/results/README.md`. The in-slot
  `p422_summary.md` was deliberately not copied: every figure in this report
  is recomputed from the raw records by `docs/perf/p422/p422_results_digest.py`.
- Slot-internal validation (fail-closed) passed in CI; the digest re-validates
  the same contracts from the committed records: counts/grids (70/70/40, each
  rep each arm once), scenario/arm vs cell, one binary SHA per job, per-arm
  requested/resolved config identity, `interval_zero_conflicts_delta == 0`,
  and the release oracles (treatments >= 1 confirmed native idle release in
  the single-op window; all Lazy controls, the heap-less `mi` arm and the
  no-pause control C zero idle events over the whole run).

## 3. Method (preregistered, from the slot)

Paired treatment/control, same profile, inside the same job and repetition;
geometric mean of per-rep ratios (log-ratio); two-sided 95% Student-t interval
over the logs, df = n - 1 with n = 10 (critical t = 2.262157, printed by the
digest's constants as `TCRIT_DF9 = 2.262157`). Preregistered criteria:

- dense-phase ns_per_op: 95% interval UPPER <= 1.10 (flag `time_dense_ok`);
- post-pause single-op time: 95% interval UPPER <= 2.00 (flag
  `post_pause_op_ok`; above 2.00 escalates, it is not a GO);
- memory guard, independently doubled: each breach iff median ratio > 1.10 AND
  median delta > 64 MiB versus the same-profile control, separately for root
  `peak_rss` (`peak_rss_breach`) and post-pause RSS `idle_protocol.rss_bytes[1]`
  (`post_pause_rss_breach`);
- release: each treatment >= 1 confirmed native idle release in the single-op
  window (flag `release_ok`); control C (`large_dense_idle1_nopause`) must
  have zero idle releases over the whole control run.

Population discipline: `idle_confirmed_single_op_window` is a confirmed EVENT
COUNT in the one-op window [b2, b3); the `idle_release_usable` arrays are the
whole-run ATTEMPTED-tagged idle events (bytes summed over attempts, including
unconfirmed ones). These are distinct populations and are reported in separate
tables; they are never summed or presented as one number. Guard values are
median treatment vs median same-profile control. The treatment-vs-`sefer`
comparison is context only (different budget); there is no treatment-vs-`sefer`
criterion. Only profiles paired inside a job/rep are compared; scenarios are
never crossed.

## 4. Generated results (tables derived, not hand-transcribed)

The single results table set below is generated verbatim by
`docs/perf/p422/p422_results_digest.py` from the committed records.

<!-- BEGIN GENERATED P422 RESULTS (docs/perf/p422/p422_results_digest.py, verbatim) -->
### large_dense_idle1 (idle job: 10 paired reps x 7 arms, one host, one binary)

- cpu: AMD EPYC 7763 64-Core Processor (4 logical cores); os: Linux (GitHub-hosted ubuntu runner; slot yml runs-on: ubuntu-latest)
- judge binary SHA-256: `5ec06e1ca7bb05fcaa0482421a37d78465c24966aa987deadb754dd579217171`

Paired per-rep log-ratio geometric mean (UNITLESS ratios), two-sided 95% Student-t (df = 9, n = 10; critical t(df=9, two-sided 95%) = 2.262157), treatment vs its SAME-PROFILE Lazy control inside this job. Absolute paired medians are also printed in explicit units (dense ns/op; post-pause op ms/op), treatment vs same-profile control. Preregistered flags: dense ns_per_op upper <= 1.10; post-pause single-op upper <= 2.00 (above 2.00 escalates, not GO).

| treatment | paired control | dense ns_per_op ratio (unitless) [95% CI] | dense upper<=1.10 | treatment median dense (ns/op) | control median dense (ns/op) | post-pause op ratio (unitless) [95% CI] | post-pause upper<=2.00 | treatment median post-pause op (ms/op) | control median post-pause op (ms/op) |
|---|---|---|---|---:|---:|---|---|---:|---:|
| sefer_idle1 | sefer | 0.9992 [0.9926; 1.0059] | yes | 74691 | 74588 | 4.2553 [3.7099; 4.8810] | no | 0.6272 | 0.1421 |
| sefer_cache1g_idle1 | sefer_cache1g | 0.9974 [0.9910; 1.0039] | yes | 46824 | 46903 | 7.4240 [6.6829; 8.2474] | no | 0.9827 | 0.1314 |
| sefer_cache2g_idle1 | sefer_cache2g | 0.9915 [0.9703; 1.0133] | yes | 46783 | 46936 | 6.9569 [6.1562; 7.8618] | no | 0.9630 | 0.1379 |

Independent double memory guard vs SAME-PROFILE control medians; breach iff ratio > 1.10 AND delta > 64 MiB, applied separately to root peak_rss and post-pause RSS (idle_protocol.rss_bytes[1], checkpoint 2). Ratios are median treatment / median control (unitless); both medians are shown in explicit MiB columns. Values are rounded for display and computed from exact byte medians — rounded outputs must not be read as exact memory equality.

| treatment | control | treatment median peak RSS (MiB) | control median peak RSS (MiB) | peak RSS ratio (unitless, median treatment / median control) | peak delta (MiB) | peak_rss_breach | treatment median post-pause RSS (MiB) | control median post-pause RSS (MiB) | post-pause RSS ratio (unitless, median treatment / median control) | post-pause delta (MiB) | post_pause_rss_breach |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---|
| sefer_idle1 | sefer | 1859.0 | 1859.0 | 1.0000 | 0.0 | no | 232.9 | 232.9 | 1.0000 | 0.0 | no |
| sefer_cache1g_idle1 | sefer_cache1g | 1926.7 | 1926.7 | 1.0000 | 0.0 | no | 441.6 | 441.6 | 1.0000 | 0.0 | no |
| sefer_cache2g_idle1 | sefer_cache2g | 1926.7 | 1926.7 | 1.0000 | -0.0 | no | 441.6 | 441.6 | 1.0000 | 0.0 | no |

Paused-job operation RSS comparison from the `large_dense_idle1` job only. Checkpoints are ck1 before pause, ck2 after pause before the first operation, and ck3 after that operation before free. Each RSS checkpoint value is validated within 10 MiB..64 GiB. The paired delta is (ck3 - ck2) treatment minus (ck3 - ck2) control; negative means lower net RSS change in treatment. The ck3 statistic is the treatment ck3 median minus the control ck3 median, not the median of paired ck3 differences. Percentage is 100 x signed median paired delta / control ck2 median RSS (explicit numerator / denominator).

| treatment | control | treatment median ck1 RSS (MiB) | control median ck1 RSS (MiB) | treatment median ck2 RSS (MiB) | control median ck2 RSS (MiB) | treatment median ck3 RSS (MiB) | control median ck3 RSS (MiB) | paired (ck3-ck2) treatment-control median (MiB) | min (MiB) | max (MiB) | negative pairs / 10 | difference of ck3 medians: treatment - control (MiB) | signed median paired delta / control ck2 median (numerator / denominator) = percent |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| sefer_idle1 | sefer | 232.9 | 232.9 | 232.9 | 232.9 | 225.1 | 228.9 | -3.8 | -3.8 | -3.8 | 10 / 10 | -3.8 | -3.80 / 232.93 = -1.63% |
| sefer_cache1g_idle1 | sefer_cache1g | 441.6 | 441.6 | 441.6 | 441.6 | 430.1 | 437.6 | -7.6 | -7.6 | -7.6 | 10 / 10 | -7.6 | -7.56 / 441.62 = -1.71% |
| sefer_cache2g_idle1 | sefer_cache2g | 441.6 | 441.6 | 441.6 | 441.6 | 430.1 | 437.6 | -7.6 | -7.6 | -7.6 | 10 / 10 | -7.5 | -7.56 / 441.62 = -1.71% |

Release oracle, OP-WINDOW population only: confirmed native idle releases in the single-op window [b2, b3) (idle_confirmed_single_op_window), and attempted usable bytes over ALL op-window events INCLUDING unconfirmed ones — each cell is usable bytes / attempted op-window events (idle_release_usable_single_op_window_total / idle_events_single_op_window; denominator retained in the cell). Whole-run ATTEMPTED population (idle_tagged_events / idle_release_usable_whole_run_total) is a DIFFERENT population, reported in its own table, never summed or presented beside the op-window counts as one number.

| treatment | confirmed releases, op window [b2,b3) (total over 10 reps) | attempted usable, op window = bytes / attempted events | attempted op-window events |
|---|---:|---:|---:|
| sefer_idle1 | 10 | 41943040 / 10 | 10 |
| sefer_cache1g_idle1 | 10 | 83886080 / 10 | 10 |
| sefer_cache2g_idle1 | 10 | 83886080 / 10 | 10 |

WHOLE-RUN ATTEMPTED population (separate from the op-window table above; reconciliation only):

| treatment | whole-run attempted idle events | whole-run usable over attempts = bytes / attempted events |
|---|---:|---:|
| sefer_idle1 | 10 | 41943040 / 10 |
| sefer_cache1g_idle1 | 10 | 83886080 / 10 |
| sefer_cache2g_idle1 | 10 | 83886080 / 10 |

### large_dense_idle1_nopause (idle job: 10 paired reps x 7 arms, one host, one binary)

- cpu: AMD EPYC 9V74 80-Core Processor (4 logical cores); os: Linux (GitHub-hosted ubuntu runner; slot yml runs-on: ubuntu-latest)
- judge binary SHA-256: `3d964c80ef39bdb6683d75c1923280c1152feee601d9ea855d945a6e1d975368`

No-pause control C (control C job): same arms, no pause; carries no timing criterion. Judge fail-closed oracle: zero idle-cause releases over the WHOLE control run.

Control C (no-pause job), digest-computed explicit aggregate: whole-run idle-cause release event count across ALL arms of this control job = 0 (judge fail-closed oracle requires 0; the count above is computed here from the records, not asserted).

Context only: treatments vs the general control `sefer` (DIFFERENT budget from the profile pairs; NOT a criterion).

| treatment | dense ns_per_op ratio vs sefer [95% CI] | post-pause op ns ratio vs sefer [95% CI] |
|---|---|---|
| sefer_idle1 | 0.9891 [0.9682; 1.0106] (unitless) | 0.9241 [0.8503; 1.0044] (unitless) |
| sefer_cache1g_idle1 | 0.6309 [0.6160; 0.6461] (unitless) | 0.9832 [0.8823; 1.0957] (unitless) |
| sefer_cache2g_idle1 | 0.6304 [0.6181; 0.6429] (unitless) | 1.0308 [0.9588; 1.1082] (unitless) |

### large_dense (baseline job: 10 paired reps x 4 arms, one host, one binary)

- cpu: INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores); os: Linux (GitHub-hosted ubuntu runner; slot yml runs-on: ubuntu-latest)
- judge binary SHA-256: `ade8722a56fa42f6ca3d6486d40f9a1ab4dd3630a4bc5e66625bbc371de94e1b`

Baseline context job on the SAME non-adaptive idle build (large-cache-adaptive excluded): NOT P381 slot geometry; no causal or cross-build generalization. Paired log-ratio, df = 9. `mi` has no sefer heap and null config fields.

| arm | ns_per_op vs sefer [95% CI] (unitless) | median peak RSS (MiB) | peak ratio vs sefer (unitless) | peak delta (MiB) | breach |
|---|---|---:|---:|---:|---|
| sefer | 1.0000 [1.0000; 1.0000] | 1859.0 | 1.0000 | 0.0 | no |
| sefer_cache1g | 0.6395 [0.6304; 0.6487] | 1926.6 | 1.0364 | 67.6 | no |
| sefer_cache2g | 0.6484 [0.6326; 0.6645] | 1926.7 | 1.0364 | 67.7 | no |
| mi | 0.4112 [0.4023; 0.4204] | 1810.3 | 0.9738 | -48.7 | no |

Config identity (observed idle_protocol fields, validated per record; values constant across all 10 reps per arm):

| arm | raw_requested_budget_bytes | raw_requested_headroom_bytes | requested_mode | resolved_mode_readback | saved_budget_bytes | effective_budget_bytes | headroom_bytes | decay_interval_ms | decay_rate_bp | reuse_factor |
|---|---|---|---|---|---|---|---|---|---|---|
| sefer | None | None | Lazy | Lazy | 268435456 | 268435456 | 268435456 | 1000 | 1000 | 2 |
| sefer_idle1 | None | None | IdleRelease | IdleRelease | 268435456 | 268435456 | 268435456 | 1000 | 1000 | 2 |
| sefer_cache1g | 1073741824 | 1073741824 | Lazy | Lazy | 1073741824 | 1073741824 | 1073741824 | 1000 | 1000 | 2 |
| sefer_cache1g_idle1 | 1073741824 | 1073741824 | IdleRelease | IdleRelease | 1073741824 | 1073741824 | 1073741824 | 1000 | 1000 | 2 |
| sefer_cache2g | 2147483648 | 2147483648 | Lazy | Lazy | 2147483648 | 2147483648 | 2147483648 | 1000 | 1000 | 2 |
| sefer_cache2g_idle1 | 2147483648 | 2147483648 | IdleRelease | IdleRelease | 2147483648 | 2147483648 | 2147483648 | 1000 | 1000 | 2 |
| mi | None | None | None | None | None | None | 0 | 0 | 0 | 0 |

Summary boolean flags (computed above, not inserted by hand):

| job | treatment | time_dense_ok | post_pause_op_ok | peak_rss_breach | post_pause_rss_breach | release_ok |
|---|---|---|---|---|---|---|
| large_dense_idle1 | sefer_cache1g_idle1 | yes | no | no | no | yes |
| large_dense_idle1 | sefer_cache2g_idle1 | yes | no | no | no | yes |
| large_dense_idle1 | sefer_idle1 | yes | no | no | no | yes |
<!-- END GENERATED P422 RESULTS -->

### Interpreting the paused-job RSS comparison

The generated ck1/ck2/ck3 table uses only the paused `large_dense_idle1` job:
ck1 is before pause, ck2 is after pause but before the first operation, and ck3
is after that operation but before free. **ck2 is only the pre-operation pause
boundary; it is not evidence by itself of an IdleRelease memory benefit.** The
operation-change comparison that distinguishes treatment from control is the
paired per-repetition `(ck3 - ck2)_treatment - (ck3 - ck2)_control` value.
Its median is -3.8 MiB for `sefer_idle1` and -7.6 MiB for both cache profiles;
all 10/10 paired differences are negative for every profile. Relative to each
profile's control ck2 median, the generated signed ratios are -3.80 / 232.93 =
-1.63%, -7.56 / 441.62 = -1.71%, and -7.56 / 441.62 = -1.71%. Thus the observed
effect is about 4–8 MiB lower net RSS change per one operation/release event,
or about 1–2% of the control ck2 RSS. It is a paired whole-operation RSS
difference, **not a direct measurement of bytes released**: the operation
itself allocates and writes 8 MiB, so each arm's ck3−ck2 is the net RSS change
of that complete operation. A clean preregistered memory-guard result (no
breach) does not mean there is no memory benefit; the guard and the paired
operation-change estimate answer different questions.

The paused-job comparison has 10 paired repetitions on one host. The oracle
records one confirmed native OS release in each treatment repetition and zero
in controls. Limits remain: one operation per repetition, one host for the
paused job, an instrumented direct-call judge without `#[global_allocator]`,
and a non-production build that excludes `large-cache-adaptive`; this is not
production evidence. The preregistered first-operation timing results remain
4.26x / 7.42x / 6.96x vs same-profile controls; upper <= 2.00 was not passed
for any treatment. No conclusion about defaults is made; the owner decides.
The owner questions are: (1) is paying that first-operation price worth about
4–8 MiB lower net RSS change per event? (2) should IdleRelease stay strictly
opt-in? Pending that owner decision, keeping it strictly opt-in is recommended;
this recommendation is not an owner decision.

## 5. Config identity (observed fields, as the judge records them)

Every record carries `idle_protocol` with the requested and resolved config
identity fields below; the digest validates each field on all 140 idle records
against the judge's request configs (`examples/g1_wild_judge/arm.rs` consts and
the `sefer` static's `LargeCacheConfig::DEFAULT` large-cache knobs under the
slot build, where an unset budget resolves to the finite 256 MiB extension
default). Observed values (all 10 reps identical per arm):

Requested == readback everywhere (`resolved_mode_readback` equals
`requested_mode`), `interval_zero_conflicts_delta == 0` on every record. The
`mi` arm has no sefer heap: all sefer-config fields are null/zero there and no
values are invented for it. `total_slots` is [40, 40, 40] at all three
checkpoints on every sefer arm record.

## 6. Reading of the results (observed, per job)

1. **Dense-phase time: no cost observed.** In the `large_dense_idle1` job all
   three treatments' dense ns_per_op intervals vs their same-profile controls
   have upper bounds at or below 1.10 (point estimates 0.9992 / 0.9974 /
   0.9915) — `time_dense_ok` = yes for all three.
2. **Post-pause single-op time: criterion NOT met — escalated, not a GO.**
   The first post-pause 8 MiB operation after a released span is 4.2553x
   [3.7099; 4.8810] (sefer_idle1 vs sefer), 7.4240x [6.6829; 8.2474]
   (cache1g) and 6.9569x [6.1562; 7.8618] (cache2g) vs their same-profile
   controls — `post_pause_op_ok` = no for all three. In absolute observed
   terms, the digest table above prints the paired medians in explicit units:
   treatments 0.6272 / 0.9827 / 0.9630 ms/op vs their SAME-PROFILE controls
   0.1421 / 0.1314 / 0.1379 ms/op on this host (computed with
   `statistics.median` inside this job; these figures come from the generated
   table, not from hand transcription). No other absolute time figure is
   asserted in this report.
3. **No-pause control C: clean (event-count observation only).**
   `large_dense_idle1_nopause` is a SEPARATE job on a different host; it
   carries no timing criterion and is never compared against the paused job
   (no cross-job timing or causal assertion). Within that job, the digest
   computes and prints an explicit numeric aggregate in the no-pause job
   section: the whole-run idle-cause release event count across ALL arms = 0,
   satisfying the judge's fail-closed oracle. No comparison of times between
   the paused and no-pause jobs is made or supportable.
4. **Memory guard and paired operation RSS are distinct.** No treatment breached
   the preregistered median memory guard. That does not show absence of a memory
   benefit: the paused-job ck2 checkpoint is only the after-pause/pre-operation
   boundary, while the paired treatment-minus-control `(ck3 - ck2)` median is
   -3.8 MiB (default budget), -7.6 MiB (cache1g), and -7.6 MiB (cache2g), with
   10/10 negative paired differences in every profile. The generated table
   prints the explicit signed ratios against control ck2 medians (-3.80 / 232.93
   = -1.63%; -7.56 / 441.62 = -1.71%; -7.56 / 441.62 = -1.71%). The 8 MiB
   allocate/write operation means these are whole-operation net RSS changes,
   not released-byte counts.
5. **Release oracle: path activation confirmed.** Each treatment has exactly
   one confirmed native OS release in the single-op window in each of the
   10 reps (10/10 per treatment). Whole-run attempted populations equal
   the op-window ones here (no idle events outside the window in this
   protocol); the two populations are still reported separately and never
   combined. Attempted usable bytes over op-window attempts: 41,943,040 bytes
   total over 10 attempts for sefer_idle1 (4 MiB per release), 83,886,080 over
   10 for cache1g/cache2g (8 MiB per release) — attempted coverage figures,
   not a released-bytes claim. Post-pause cached usable was below/equal to the
   headroom (e.g. default-budget arm: 239,075,328 bytes usable at checkpoint 2
   vs 268,435,456 headroom).
6. **Baseline context job (same non-adaptive build).** On the Intel host, the
   cache1g/cache2g arms are FASTER than `sefer` on the unchanged dense
   workload (0.6395 [0.6304; 0.6487] and 0.6484 [0.6326; 0.6645]) with peak
   RSS +67.6/+67.7 MiB (ratio 1.0364 — no breach), and `mi` is 0.4112
   [0.4023; 0.4204] of `sefer`. This is the dense-phase context for the idle
   arms' dense phase (same build, different host) — context only, never a
   criterion, and NOT comparable to P381's adaptive-build numbers.

## 7. What is NOT established (limits)

- One host per job, 10 reps, one run; no repetition on other hosts, seeds or
  scales. The three jobs are on three different hosts; no cross-job comparison
  is valid.
- Direct judge entry points, not a `#[global_allocator]` production chain; a
  production-integration measurement is separate evidence.
- The RSS effect is observed after exactly one 1500 ms pause and one post-pause
  op per rep. Sustained repeated idle/release cycling (many pauses, cache
  refill dynamics, THP interactions) is not measured here.
- Slot geometry caveat (recorded, not hidden, in the slot header and in every
  record's `release_oracle.adaptive_slot_caveat`): the idle build EXCLUDES
  `large-cache-adaptive` — 8 base slots plus the `large-cache-extended`
  sidecar's up to 32 additional slots (40 total when materialised), while the
  P381 default baseline was adaptive (248 additional, up to 256 total,
  addressable as the learned activation target opens them). The exact-P381
  cache1g/cache2g arms (budget = headroom = 1/2 GiB, same settings as the P381
  profiles, ONLY + release_after_idle()) are therefore NOT a same-slot-geometry
  reproduction of P381. No causal or cross-build generalization claim is made
  from this slot.
- The post-pause criterion failure is measured only for the FIRST op after one
  release; whether the cost amortizes across subsequent reuse in a live
  workload is unknown.
- The required feature-off zero-Ir proof (`ghost-zero-cost --require-ir`) of
  the P416 §7 obligations remains OUTSTANDING and is not provided by this slot;
  no zero-cost claim is made for default-off builds.
- No pooling anywhere: 3 jobs, 3 hosts, 3 binaries; one host + one build per
  job; never pooled across jobs.

## 8. Consequences and owner options

**No default conclusion is made by this report; the owner decides.** The dense-phase criterion passes, the preregistered memory guard has no breach, and the paired ck3−ck2 operation-change comparison shows about 4–8 MiB lower net RSS change per event (not released-byte counts); the first-op single-op criterion (upper <= 2.00) fails on all three treatments (4.26x / 7.42x / 6.96x), which the preregistration defines as an ESCALATION, not a GO. The owner questions are: whether paying that first-operation price is worth ~4–8 MiB lower net RSS change per event, and whether IdleRelease should stay strictly opt-in. **Recommendation: keep it strictly opt-in pending the owner's decision.** This is a recommendation, not a default decision.

1. The owner decides whether paying the first-operation cost is worth the
   observed ~4–8 MiB lower net RSS change per event.
2. The owner decides whether IdleRelease should stay strictly opt-in. Pending
   that decision, this report recommends keeping it strictly opt-in.
3. The confirmed cost is a whole-operation, judge-scoped time price, and the
   P422 raw fields now characterize the post-pause path: for each of the 10 reps
   in each pair, the treatment `cache_usable_bytes` drops ck2→ck3
   (default-budget 228→212 MiB, with `idle_release_usable_single_op_window_total`
   4 MiB, so the remaining −12 MiB is compatible with the 8 MiB operation
   consuming the cached span — the reserve-rounded usable size is 12 MiB;
   cache1g/cache2g 432→412, idle release 8, remaining −12 MiB) while the
   `Lazy` controls drop 228→216 and 432→420 with idle release 0
   (`total_slots` stays 40 in every arm). The whole-run totals also match
   the pairs: treatment and control `run_seg_reserved_delta` are identical
   (default 348, cache1g/2g 204) and the treatments' `run_seg_released_delta`
   is exactly one greater (324 vs 323, 160 vs 159), so no extra reservation
   appears at run level — but those fields are whole-run totals, not a
   ck2→ck3 boundary delta and not operation-window counters, so a fresh
   reserve during the operation itself is not isolated and is not
   definitively excluded. The 12 MiB gauge decrease that remains after
   subtracting the idle-released usable bytes from each treatment's
   ck2→ck3 decline (treatment: default 228→212 MiB, a 16 MiB drop with
   4 MiB idle release; cache1g/cache2g 432→412, a 20 MiB drop with 8 MiB
   idle release; controls: 228→216 and 432→420, 12 MiB drops with zero
   idle release) is therefore consistent with the operation extracting one cached slot in BOTH
   treatment and control; it does not distinguish a successful cache hit
   from a slot extraction followed by a fresh reservation; the latency
   difference (an instrumented judge — the G1 idle judge without
   `#[global_allocator]`, not a production measurement — shows the first
   post-pause 8 MiB operation at 0.63–0.98 ms/op across the three
   treatments vs 0.13–0.14 ms/op for their same-profile controls, medians
   from the generated table above) is compatible with the synchronous
   whole-span release happening inside the same instrumented
   allocate+touch operation (the Linux release path reaches `munmap`). No syscall share or causal
   time decomposition is asserted, and `p381_large_cache_hits_delta = 0`
   for idle-arm records is NOT hit evidence
   (`examples/g1_wild_judge/diag.rs:396-402` maps the idle arms via
   `_ => 0`; the treatment `sefer_large_cache_used_post/delta` is null).
   The confirmed benefit is 4–8 MiB of
   usable cache bytes returned per confirmed idle release plus a lower net
   RSS change of the whole paired operation (−3.80/−7.56/−7.56 MiB =
   −1.63/−1.71/−1.71%); that delta is the RSS change of the whole
   operation, not a released-byte count. Reducing this cost (e.g.
   partial-span retention, resume-on-next-burst policy) belongs in a
   separate design task; nothing here selects or excludes a design.
4. Close nothing: this slot does not close the P416/P422 item, the #383 card,
   or the feature-off zero-Ir obligation.

Cost-benefit note: the generated paired ck3−ck2 estimate and the first-op
cost are both measured in the SAME arm, SAME job, SAME regime (dense + 1500 ms
pause + one 8 MiB allocate/write operation) as preregistered. ck3−ck2 measures
the net RSS change for the whole operation; neither it nor the oracle's usable
bytes is presented as direct released-byte measurement.

## 9. Whether this closes any part of the `large_dense` gap to mimalloc (#363)

**No.** In the baseline context job on the same non-adaptive build, `mi` is
still 0.4112 of `sefer` on dense ns_per_op (i.e. `sefer` ~2.43x `mi` on that
host). The idle-release mode does not change the dense phase at all
(ratios ~1.00 vs same-profile controls) and only affects post-idle behavior;
the dense gap to mimalloc remains open under item #363's criteria. (P381's
adaptive-build dense figures and this job's non-adaptive context are different
builds and different hosts; they are not comparable.)
