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

## Preregister

Commit `docs/perf/<decision>/prereg.json` before the first dispatch, plus a few
lines of text: question, refs, features, scenarios, hosts, threshold, activation
evidence, void rules (the ones below).

```json
{"note": "p648 outlined cold path, linux", "os": "linux", "kind": "runtime",
 "target": ["wild"]}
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
| `max_runs` | counted dispatches, in order of run id | 2 |

Preregister full commit ids and dispatch with them: a branch such as `main`
moves between batches, and jobs on another commit are void. `base` is the commit
the change is built on (`git merge-base main <head>`), so that only the change
differs.

## Default rules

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
