# P651 pair slot: is the build with a change faster than without it?

Task #590. One tool for single-change decisions on Linux and Windows. Workflow
`.github/workflows/p651_pair.yml`, tools `docs/perf/p651/`.

## What one host job does

- Builds `base` and `head`, each at its own commit with its own features, in
  twelve link orders (Linux: lld section shuffle; Windows: the P645 relinker).
- Runs four arms in a balanced order: base, base again (anchor), head, mimalloc;
  12 link orders x 8 launches per arm and scenario, one process per launch.
- Takes one untimed run per scenario of an `internals bench-internals` build of
  both sides (activation counters).
- Each arm runs the judge of its own commit. If `ops` or `checksum` differ
  between arms in any scenario, the job is void.

The tools come from the dispatched ref, so base and head need no copy of them.
Both commits need the judge arm `sefer_default` (main since P637). `large_dense`
and the growth scenarios `vecgrow`, `realloc_x2_cold`, `realloc_x2_warm` are
allowed beside the seven G1 scenarios.

## Pair order and executable copies

In earlier Linux series, `head` ran immediately after `mi` in 45 of its 96 launches per scenario, versus 24 each for `base` and `base_again`. Short scenarios often ran slower after `mi`, so their `head/base` ratios lean against `head`. Both controls shared that exposure and the same executable file with `mi` (three times the launches of the `head` file), so `base_again/base` could miss the bias. Do not apply a fixed correction.

The schedule of new jobs is `order_schema: role-rotated`: the slowdown after
`mi` lasts several launches (about 15 to 20 % on the first, 2 to 5 % on the
second in the T710 records), so `base`, `base_again` and `head` trade places
over the twelve rounds and meet the same places and the same distances from the
last `mi`. `transition-balanced` (T710 to T712 only) balanced neighbours but kept
the places fixed, and its control failed on short scenarios.

Both schedules have 383 pairs per scenario,
including block and round boundaries: 24 of each pair except `mi -> mi`, which
has 23. A missing `order_schema` denotes a legacy job; do not interpret its
orders using these counts.

Each round uses four fresh executable copies, made by exclusive byte copy.
These are separate inodes on Linux and separate `.exe` file identities on
Windows. This is an identity/isolation measure, not a promise of cold caches.

For an ordinary reproducibility/control run, use a null pair: identical `base`
and `head` refs and identical features. Read the ordinary `head/base` ratio
and interval in the digest: departures from 1 measure run-to-run variation and
any remaining bias, not a code change.

## Preregister
Commit `docs/perf/<decision>/prereg.json` before the first dispatch, plus a few
lines of text: question, refs, features, scenarios, hosts, threshold, activation
evidence, void rules (the ones below).

```json
{"note": "p648 outlined cold path, linux", "os": "linux", "kind": "runtime",
 "target": ["wild"]}
```

For a seeded prereg add `seeds`, `cpu_classes` and, for the amended control
gate of task #694, `seeded_control: job-geomean`:

```json
{"note": "p648 outlined cold path, linux", "os": "linux", "kind": "runtime",
 "target": ["wild"], "seeds": [1, 3, 5, 7, 9, 11, 13, 15], "cpu_classes": ["..."],
 "seeded_control": "job-geomean"}
```

| key | meaning | default |
|---|---|---|
| `note` | the dispatch note; all runs of the decision use exactly it | required |
| `os` | `linux` or `windows`; one results directory per system | required |
| `kind` | `runtime` or `opt-in` | `runtime` |
| `target` | scenarios that must gain; `[]` on a platform that only guards | `[]` |
| `target_ratio` | `head/base` or `head/mi` | `head/base` |
| `target_bound` | upper bound the target must reach; required for `opt-in` | 1.00 |
| `others_bound` | limit for every other scenario (`runtime`) | 1.015 |
| `memory` | `guard`: a memory breach is NO-GO; `reported`: listed only | `guard` |
| `max_runs` | counted dispatches, in order of run id; a run beyond the limit is refused. LEGACY: default 2 counted runs of the same note. SEEDED (`seeds` set): exactly 1 counted run. Only with `seeded_control: job-geomean` one top-up run with the same note and inputs is counted, when a preregistered CPU class has fewer than 3 valid first-run jobs; the job count per class alone decides it, and the two runs are judged together, once. Otherwise a second run is refused | 2 (legacy); 1 (seeded) |
| `seeded_control` | seeded preregs only (optional): `job-geomean` selects the amended control gate of task #694 — instead of requiring every seed's base-again/base in [0.985, 1.015], the job's base-again/base geometric mean over all seeds and rounds must be in [0.985, 1.015]; per-seed values are still printed and decide nothing | per-seed gates (every seed must pass) |
| `seeds` | workload seeds 1..999999, distinct ascending, count divides 8, no two colliding under the judge fold `seed bitwise-or 1` (`Rng(seed \| 1)`, `examples/g1_wild_judge/enabled.rs:277` — e.g. 2 and 3 are the SAME workload and are refused together; noncolliding evens are allowed); with `cpu_classes`, switches to the seeded series rules below; a prereg that omits `seeds` is a LEGACY prereg (the workflow dispatch default is the odd set, but a legacy prereg stays legacy) | none for the prereg (dispatch default 1,3,5,7,9,11,13,15) |
| `cpu_classes` | exact CPU-class strings judged (normalized `cpu_model`, case preserved); required together with `seeds`, nonempty, distinct | none (legacy) |

The digest prints, for every seeded prereg, the outcome of each run: **counted**
(the jobs it judges), **refused** (jobs void under the rules above, including a
top-up run refused because no preregistered class had fewer than 3 valid
first-run jobs), and **eligible** (the set combined into the verdict; the two
eligible runs of a granted top-up are combined exactly once). For
`seeded_control: job-geomean` it also prints the top-up decision. That decision
uses the number of valid jobs per class and nothing else: no time, control
value, memory figure or verdict.

### Seeded vs legacy void rules at a glance

- **Seeded:** one run; a job whose seeds differ from the preregistered
  ones is void, and jobs of seeds other than the first valid job's are void.
  Second runs are void unless the `max_runs` top-up exception applies (too few
  valid first-run jobs in a preregistered class, by count alone). Per-scenario
  anchor exclusion is by the seeded control gate (per-seed, or job geomean with
  `seeded_control: job-geomean`), not the legacy 0.94..1.06 window.
- **Legacy:** up to `max_runs` (default 2) counted runs of the same note; jobs
  beyond `max_runs` are void. Per scenario, a job whose base-again/base point
  is outside 0.94..1.06 is left out of that scenario only.
- Shared by both: re-run attempt; note starting `trial`; another note; other
  system than preregistered; refs, commits, features, scenarios, lock files or
  compiler differing from the first valid job; arms doing different work; a
  missing file; two equal link orders; a job that did not finish (uploads
  partial files and is void). Every counted run without job data is listed.

Two prereg shapes exist (task #659):

- **Legacy (no `seeds`):** everything below under "Default rules" — pooled
  over all valid jobs of all CPU classes, `max_runs` 2. Unchanged.
- **Seeded series (`seeds` + `cpu_classes`, CURRENT for new series):** see
  "Seeded series rules". A legacy prereg may not judge seeded jobs and a
  seeded prereg requires the jobs' seeds to match its own; the two shapes
  never mix.

Preregister full commit ids and dispatch with them: a branch such as `main`
moves between batches, and jobs on another commit are void. `base` is the commit
the change is built on (`git merge-base main <head>`), so that only the change
differs.

## Seeded series rules (current; `seeds` + `cpu_classes` in the prereg)

- Exactly one run (`max_runs` defaults to 1 and must be 1); a job whose
  seeds differ from the preregistered ones is void, and jobs of different
  seeds than the first valid job are void.
- Each arm runs every seed equally often in every round (blocks rotated by
  round), so a (round, seed) cell pairs the arms on identical work; the
  published ratio is the geometric mean of the within-round cell ratios
  across seeds, then a 95 % t interval over the 12 per-round values; each
  seed also gets its own interval and its own control gate:
  base_again/base point in [0.985, 1.015] inclusive. With seeds, a
  scenario's anchor holds only when every seed's gate passes (tighter than
  the legacy job window 0.94..1.06) — unless the prereg sets
  `seeded_control: job-geomean` (task #694 amendment): then the scenario's
  control holds when the job's base-again/base geometric mean over all seeds
  and rounds is in [0.985, 1.015]; per-seed values are printed and decide
  nothing. Targets, bounds, classes, memory rule and verdict words do not
  change under this amendment.
- Verdict per preregistered `cpu_classes` entry, exactly like the legacy
  rule but with memory only reported there: NO-GO on a point above the
  bound, UNDECIDED below 3 anchor-valid jobs or a CI above the bound, else
  GO; a preregistered class with no valid job is UNDECIDED. The memory
  guard is applied once across all classes (a breach is an immediate
  NO-GO). Any class NO-GO → NO-GO, else any UNDECIDED → UNDECIDED, GO only
  when every preregistered class passes. All class outcomes are printed
  even after the word is fixed; the all-classes pool is descriptive only.
  Non-preregistered classes are descriptive TIMING only and are still
  included in the memory guard. A deterministic holdout (a scenario the
  judge runs on identical work for every seed) is allowed; its per-seed
  TIMINGS may still vary — only the work is identical.

Example prereg and dispatch: `docs/perf/T659_PAIRED_SERIES_PREREG.md`.

## Default rules (LEGACY: preregs without `seeds`)

All ratios are pooled over the valid jobs of all CPU classes (geometric mean of
job ratios, 95 % t interval over jobs). Per-class tables are printed; read them
before acting. A scenario needs 3 anchor-valid jobs.

`perf(runtime)`, no memory cost expected:

- GO: upper bound at most 1.00 in the target scenario(s) and at most 1.015 in
  every other one.
- NO-GO: point above 1.015 in any scenario, or a memory breach.
- Else UNDECIDED: dispatch one more batch with the same note. Still undecided
  after that: not adopted.

`opt-in` feature (default build unchanged, so only the target decides):

- GO: every target's upper bound at most `target_bound` (0.97 is a reasonable
  floor for "worth a feature"; for a parity goal use `head/mi` and 1.10).
- NO-GO: a target's point above `target_bound`, or a memory breach under
  `guard`. Else UNDECIDED, one more batch.
- Other scenarios and memory are reported and must appear in the report.

Memory breach (P608): median peak of head over base above 1.10 **and** by more
than 64 MiB, in any valid job. Peak is RSS on Linux, working set on Windows.

## Void rules (applied by the digest, never by looking at times)

Legacy (see above for how the seeded rules differ):

Re-run attempt; note starting `trial`; another note; run beyond `max_runs`;
other system than preregistered; refs, commits, features, scenarios, lock files
or compiler differing from the first valid job; arms doing different work; a
missing file; two equal link orders. Per scenario: a job whose base-again/base
point is outside 0.94..1.06 is left out of that scenario only. Every counted run
without job data is listed. A job that did not finish uploads partial files and
is void.

## Activation evidence to name

A time ratio alone is not a decision. Name in the preregistration what must show
that the change acted; the digest prints the counters that differ between the
two diagnostic builds.

| change | evidence |
|---|---|
| outlined cold path of alloc | no run-time counter: cite the CI disassembly or instruction counts of the two commits showing the cold code out of the hot function, and that the target scenario reaches it |
| `windows-64k-pages` | page faults (head lower) in the timed arms, plus the segment and commit counters of the diagnostic builds; peak commit |
| `dense-large-huge` | Linux: `anon_huge_peak` (head higher) and faults (head lower); Windows: state the feature's own counter, THP numbers do not exist there |
| any other | a counter that only the new path moves; if none exists, add one before dispatch |

A diagnostic build that fails to compile is shown in the digest; the decision
then lacks its evidence.

## Commands

The workflow must be on the default branch before `gh workflow run` can see it,
and both commits must be pushed to that repository. `<base>` and `<head>` are
full commit ids.

The examples below are LEGACY preregs (no `seeds`), kept for their shape
only — NOT current for a new series; a new series follows
`docs/perf/T659_PAIRED_SERIES_PREREG.md` (adds `-f seeds=...` and a seeded
`prereg.json`, one run).

Outlined cold path (two commits):

```sh
gh workflow run p651_pair.yml -f note="p648 cold path, linux" \
  -f base_ref=<base> -f head_ref=<head of p648-alloc-frame> \
  -f base_features=production -f head_features=production \
  -f os=linux -f hosts=6
```

`windows-64k-pages`:

```sh
gh workflow run p651_pair.yml -f note="p649 64k pages, windows" \
  -f base_ref=<head of p649-windows-64k-pages> \
  -f head_ref=<head of p649-windows-64k-pages> \
  -f base_features=production -f head_features="production windows-64k-pages" \
  -f os=windows -f hosts=6
```

`dense-large-huge`:

```sh
gh workflow run p651_pair.yml -f note="p650 dense large huge, linux" \
  -f base_ref=<head of p650-dense-large-gate> \
  -f head_ref=<head of p650-dense-large-gate> \
  -f base_features=production -f head_features="production dense-large-huge" \
  -f scenarios="large_dense large wild phase" -f os=linux -f hosts=6
```

After the runs finish (artifacts are kept 30 days), per decision and system:

```sh
D=docs/perf/<decision>
T="python -B -I -X utf8 docs/perf/p651/p651_tools.py"
gh run download <run id> --dir <new empty dir>
$T pack --art-root <that dir> --out-dir $D
gh run list --workflow p651_pair.yml -L 200 \
  --json databaseId,headSha,status,displayTitle \
  --jq '.[] | [.databaseId, .headSha, .status, .displayTitle] | @tsv' > $D/dispatches.tsv
$T digest --results $D --write docs/perf/<DECISION>_DIGEST.md
$T digest --results $D --check docs/perf/<DECISION>_DIGEST.md
```

## Job length (estimates, not measured)

| system | seven scenarios | plus `large_dense` | `large_dense large wild phase` |
|---|---|---|---|
| Linux | 18 to 30 min | 25 to 38 min | 17 to 27 min |
| Windows | 35 to 55 min | 45 to 70 min | 30 to 50 min |

## Checks of the tool

`p651_tools.py selftest` (synthetic data, with counterfactuals) and
`p651_replay.py`: the P638 records read as base = `production`, head =
`production-fast` give the P638 code's `fast/prod`, `fast/mi` and `prod/mi`
ratios exactly, per job and pooled.
