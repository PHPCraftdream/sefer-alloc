# P322 — G1 seed sweep over 16 odd seeds (`g1_wild_judge`, `sefer`/`mi`/`sys`)

Task #322. Measures the G1 judge scenarios (`wild`, `phase`, `growmix`,
`regrow`, `grow64`, `grow1k`, `large`) over the 16 odd seeds `1,3,…,31`
(legacy seed 1 included) at scales `0.25` and `1`, three arms
(`sefer`, `mi`, `sys`), on hosted Linux CI, with the §7 decision rule of
`docs/research/321_standard_benchmark_coverage.md` applied per host class.
Files:

- `.github/workflows/p322-slot.yml.txt` — replacement CONTENT for
  `.github/workflows/g1-leafpool-paired.yml` (workflow name and
  `workflow_dispatch` unchanged; dispatched manually on a measurement
  branch, never committed as a live `.yml` on `main`);
- `p322_driver.py` — cargo-free stdlib driver (one fresh process per arm,
  strictly sequential, no warmup, no parallelism);
- `p322_reducer.py` — strict reducer with `--selftest` and `--check`.

## Dispatch

One Linux job, manual `workflow_dispatch`, inputs:

- `scenarios` — comma-separated subset of
  `wild,phase,growmix,regrow,grow64,grow1k,large` (no duplicates, no
  unknown names; default `wild`). Planned launches
  `N = len(scenarios) * 2 scales * 16 seeds * 6 reps * 3 arms = len(scenarios) * 576`;
  the driver prints `N` and the reducer demands exactly `N` for any score.
- `max_minutes` — driver time cap (default 300). The cap is checked ONLY
  between whole `(seed x rep)` triplets: a stopped run keeps complete
  triplets, marks itself `incomplete`, and the reducer accepts it with an
  explicit `INCOMPLETE` report — NO ratio, NO score, NO LOSS. Leftover
  half-blocks are never pooled and "fast" seeds are never selected (§7.3).
  Re-dispatch the same `scenarios` on the same host class at the same HEAD
  and concatenate/replace nothing: only a full run scores.

Job timeout is 360 min (GitHub's job ceiling). Budget: the judge takes
"about a second" at scale 1; budgeted pessimistically at 10 s per launch.
`wild` (576 launches) ≈ 96 min → 2× margin 192 min, well inside 360. A
2-scenario dispatch (1152 launches) already needs ≈ 384 min at 2×, above
the ceiling, and the full 7-scenario matrix (4032 launches ≈ 11 h) cannot
satisfy the ≥2× margin in one job at all — shard it across several
dispatches via `scenarios`.

The job builds the judge ONCE
(`cargo build --release --example g1_wild_judge --features production`),
records its sha256 into `binary.sha256` (and as a `binary sha256:` line in
the passport — the reducer cross-checks it against the raw manifest hash),
writes a read-only machine passport `machine.txt` (git HEAD, rustc, CPU
model, `nproc`, `lscpu`, `uname`, THP `enabled`/`defrag` AS READ — sysfs is
never written; duplicate `Key: value` lines are accepted only if
identical), then runs, in order: a PREFLIGHT — one real judge launch
(first requested scenario, `sefer`, seed 1, scale 0.25) validated by the
driver's `validate_record` and saved to `probe.jsonl` even on failure; on
any probe error the job fails immediately — followed by the full driver,
the reducer `--selftest`, the reduction and a `--check` byte-comparison,
and always uploads `raw.jsonl.gz, probe.jsonl, report.md, summary.csv,
losses.jsonl, machine.txt, binary.sha256`. The probe record is NOT part of
N and is never scored (the reducer reads only the driver's raw.jsonl).

## Getting both CPU classes

The hosted pool assigns a random host per dispatch (AMD EPYC or Intel
Xeon). A result is only valid **per host class**: the reducer classifies
the host from the machine CPU model (AMD/Intel, case-insensitive) and
AMD and Intel are NEVER pooled or averaged. To claim anything about both
classes you need **at least one AMD receipt and one Intel receipt at the
same HEAD**, each a complete 16-seed run of the same `scenarios`, THP
`madvise` read back (the reducer hard-rejects any other active token), and
the same binary build recipe. Do not pair across VMs, CPU models or THP
settings; if the pool keeps giving one vendor, re-dispatch (the report
simply stays single-host until the other class arrives).

## Reading the outputs

- `report.md` — per `scenario x scale`, the primary `sefer/mi` table:
  ensemble `exp(mean L_s)` with the 95% seed-cluster bootstrap, per-seed
  min/median/max, worst seed, fractions of seeds >1 and >1.03, and the
  LOSS flag; System relations (`sefer/sys`, `mi/sys`) in a separate table
  showing the same quantities — ensemble CI, seed min/median/max, worst
  seed, frac>1 / frac>1.03 — that is never scored (no LOSS column), per
  host class; seed losses listed individually.
- `summary.csv` — the same numbers, deterministic.
- `losses.jsonl` — one JSON object per LOSS (primary `sefer/mi` only),
  with a deterministic `loss_id`, the rule (`point > 1.03 AND lower 95%
  bound > 1`), the CI and its kind (seed-cluster bootstrap for an ensemble,
  Student-t df=5 for a single seed), the ABSOLUTE mean paired ns/op gap
  (`abs_gap_ns_per_op`, `abs(mean paired (num - den))` over the seed's 6
  matched repetitions, at the median-nearest and worst seeds) and the
  binary sha256. `raw_pairs` carries the REAL raw pair IDs (`raw_index`,
  arm, seed, rep, scale) for the seeds §8 of document #321 requires: for
  an ensemble BOTH the median-nearest and the worst seed — each entry
  tagged `selection: median | worst` (deduplicated to `median==worst` when
  the two coincide) — and for a seed loss that seed with
  `selection: seed`.

Statistics (fixed before data, §7 of
`docs/research/321_standard_benchmark_coverage.md`): `r = ns_per_op ratio`
per matched repetition; within seed `L_s = mean(log r)` over the 6 paired
repetitions with a 95% Student-t interval (df=5); over the 16 seeds
min/median/max, worst seed, fractions >1 / >1.03; ensemble
`exp(mean_s L_s)` with a 10000-iteration seed-cluster bootstrap
(`random.Random(321)`, resample the 16 seeds with replacement, then the 6
repetitions within each selected seed with replacement, percentile
2.5/97.5). LOSS iff point > 1.03 AND lower bound > 1; a single seed is
marked a seed loss on the same rule with its own t interval even when the
ensemble is inconclusive.

## From each LOSS to #320

For every LOSS in `losses.jsonl`, hand the object to the #320 profiling
packet per **§8** of `docs/research/321_standard_benchmark_coverage.md`:
the packet carries the raw pair IDs (reproduce the clean pair first), the
absolute gap, the CI and the binary hash; add `perf record -e cpu-clock -g`
flamegraphs for both arms, the signed differential flamegraph normalized to
the same work, `perf annotate`, Callgrind and `objdump` of the top symbols,
and keep the original scenario/scale/seed budget (never profile a
substitute). A LOSS on one host class must be confirmed on a fresh run and,
for a change proposal, re-measured on both vendors over the original
16 seeds.

## Local checks (no cargo, no judge launch)

```
python3 -I docs/perf/p322/p322_reducer.py --selftest
python3 -I docs/perf/p322/p322_driver.py --selftest
py -3 -I -m py_compile docs/perf/p322/p322_driver.py docs/perf/p322/p322_reducer.py
node scripts/verify-structure-limits.mjs
```

The reducer `--selftest` builds its positive fixture with the SAME
`make_record` the driver launches with (plausible `always [madvise] never`,
`INTEL(R) XEON(R)` model, absolute `argv[0]`) and proves rejection of:
wrong checksum across arms, duplicate launch, missing record in a complete
run, order/pos imbalance, foreign or unparseable THP token, unknown host
class, alias seed collision (even seed under `seed|1`), zero denominator,
non-finite ratio AND a ratio overflowing to inf from two FINITE positive
`ns_per_op` values (the quotient itself is re-checked finite positive per
cell/seed/rep/pair), failed judge launch, relative `argv[0]`, unknown extra
wrapper keys and missing required wrapper keys including the status
`family` (exact record schemas), and a checksum differing in ANOTHER
repetition of the same cell (cross-rep same-stream oracle); it also checks
the decision rule: all ratios 1 → no LOSS; 1.10 on all seeds → ensemble
LOSS; one bad seed → ensemble not LOSS, seed marked; point 1.05 with a t
interval containing 1 → not LOSS.
