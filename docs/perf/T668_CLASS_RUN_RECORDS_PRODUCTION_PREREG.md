# T668 — `class-run-records` in `production`: P651 slot preregistration

Task #668. Preregistered before any dispatch; no data taken. No shipping
allocator change and no `Cargo.toml` feature composition change. Distinct
from the older task #594 files under `docs/perf/p668/`, which are untouched.

## Question

Does `class-run-records` belong in `production`? Source: research doc
`docs/research/20261225-115214-sefer-perf-gaps-vs-mimalloc-untried-levers.md`
§4 lever 1 and card 172 of `docs/perf/OPEN_ITEMS.md` ("a request for it in
`production`, it needs its own series over `production`"). Measured basis:
P647 over `production-fast` (`docs/perf/P647_CLASS_RUN_RECORDS_GATE_RESULTS.md`;
30 Linux hosts, 17 of them AMD): `grow64` 0.9677, `growmix` 0.9737,
`regrow` 0.9796 on the AMD pool; other G1 scenarios 0.9971–1.0015; threaded
exchange 1.0028–1.0159. Never measured on Windows over `production`; this
series does both systems.

## Setup (P651 pair slot reuse)

Seeded pair slot: `docs/perf/P651_PAIR_SLOT_USAGE.md`,
`.github/workflows/p651_pair.yml`, `docs/perf/p651/` tools, seeded rules per
`docs/perf/T659_PAIRED_SERIES_PREREG.md` and the comparable setup in
`docs/perf/P670_LARGE_HANDOFF_PREREG.md`. G1 and the threaded exchange cells
are judged in SEPARATE P651 dispatches, each reusing the same seeded slot.

- Arms: base `production`, head `production class-run-records`, same full
  `<SHA>` on both (`base_ref` = `head_ref` = `<SHA>`, `same: true`).
- Refs: the workflow must exist on the default branch before
  `gh workflow run` can see it (P651 usage, Commands section); both commits
  must be pushed to that repository. The dispatch ref must be a branch or
  tag, not a raw SHA: the coordinator makes the immutable tag
  `t668-class-run-records` pointing at `<SHA>` and every dispatch uses
  `--ref t668-class-run-records`.
- Seeds `1,3,5,7,9,11,13,15` (the standard 8 odd seeds through 15);
  `max_runs: 1`; `hosts=10`; memory `reported` (listed only, no memory
  threshold, no memory NO-GO). Linux peak RSS; Windows peak working set.
  Linux thread affinity is best effort; Windows threads are unpinned.
- CPU classes, exact strings (as in `docs/perf/t670/`):
  - Linux: `"AMD EPYC 7763 64-Core Processor"`,
    `"AMD EPYC 9V74 80-Core Processor"`.
  - Windows: `"AMD EPYC 7763 64-Core Processor"`,
    `"AMD EPYC 9V45 96-Core Processor"`.

## Scenarios and thresholds (kind opt-in, `target_ratio: head/base`)

Seven default G1 scenarios, named explicitly: `wild`, `phase`, `grow64`,
`growmix`, `regrow`, `grow1k`, `large`. Only the growth targets must gain;
the others are reported.

- G1 preregs (`docs/perf/t668/{linux,windows}/prereg.json`): target
  `["grow64", "growmix", "regrow"]`, `target_bound: 0.99`.
- Exchange preregs (`docs/perf/t668/{linux_exchange,windows_exchange}/prereg.json`):
  target `["exchange_fixed64_t2", "exchange_fixed64_t4",
  "exchange_mixed_t2", "exchange_mixed_t4"]`, `target_bound: 1.03`.

## Exchange cells

The exchange adapter uses the interface already
documented: the cells reuse the unmodified P321 `xmalloc --variant remote`
judge with shape `fixed64|mixed` and threads 2|4, run by the same P651
relink, launch order and runner as every other scenario. Timed planned free
counts are distinct from untimed observed frees; both are recorded. The
P321 validity rule below applies unchanged.

## P321 validity

P321 `xmalloc` `remote` cells must verify exactly **262144** frees on another
thread, and the checksum and trace must be identical across arms; a violation
voids the job (slot void rules).

## Estimator and decision rule

Estimator (seeded slot): per job and scenario, the geometric mean of the
within-round (round, seed) cell ratios of `head/base` across the eight
seeds, then a 95 % t interval over the twelve per-round values. Per class:
geometric mean (point) and 95 % t interval over the anchor-valid job points.

DECISION on the point: per preregistered class, over ANCHOR-VALID jobs
(per-seed `base_again/base` in [0.985, 1.015] inclusive; a scenario's anchor
holds only when every seed's gate passes), using the UNROUNDED class points
as pooled by the report module (the `pooled`/`verdict` helpers of
`docs/perf/p651/p651_report.py`, never their four-decimal renderings):
fewer than 3 anchor-valid jobs per scenario/class → UNDECIDED; no valid job
→ UNDECIDED; a target's point above `target_bound` (0.99 for the G1 growth
targets, 1.03 for every exchange cell) → NO-GO; otherwise GO per target.
Adoption requires BOTH systems to pass ALL target cells (G1 and exchange
separately, each on both Linux and Windows), with valid activation and work
evidence. NO top-up dispatches. Memory is reported only and never decides.

Slot CI verdict, reported separately — not a second threshold on top of the
point rule: the report module additionally prints its own CI-based verdict
label (CI upper above the bound → UNDECIDED) per the seeded rules. Both the
95 % interval and that label appear in the results report; the point rule
above decides adoption.

Activation evidence (diag `internals bench-internals` builds): for every
anchor-valid host/seed pair of BOTH arms on the G1 `grow64` scenario,
`diag.jsonl` must show the portable logical class-leaf promotion counter
`leaf_promotions` — the checked delta of the combined process-lifetime
promotion counter (`SmallSidecar::system_totals_for_test().3`, which
counts class-leaf promotions AND the full-struct zero-fill `System`
allocation of every heap-fallback sidecar) minus the heap-backed sidecar
allocation delta (`sidecar_backing_counts_for_test().2`, the HEAP
registrations pair of the task-#223 oracle) — the residual is the logical
class-leaf promotions alone (`leaf_promo_diag.rs`, checked arithmetic) —
positive in base, zero in head. P321 oracle-workload evidence is
distinct and required by the slot itself.

## Void rules (seeded slot)

Re-run attempt; note starting `trial`; another note; run beyond `max_runs`;
other system than preregistered; refs, commits, features, scenarios, lock
files or compiler differing from the first valid job; arms doing different
work; a missing file; two equal link orders. Every counted run without job
data is listed. A job that did not finish uploads partial files and is void.
A job whose seeds differ from the preregistered ones is void.

## What the prereg enforces vs what is checked manually

`prereg.json` enforces: `note` (all runs of the decision must use exactly
it), `os`, `kind`, `target`, bounds, `memory`, `max_runs`, `seeds`,
`cpu_classes`. The schema does NOT lock refs, SHAs, feature sets or the full
scenario grid; those are verified manually against:

1. the four `prereg.json` files under `docs/perf/t668/`;
2. this document (`docs/perf/T668_CLASS_RUN_RECORDS_PRODUCTION_PREREG.md`);
3. each dispatch's `spec.json` — `base_ref` and `head_ref` both the frozen
   full `<SHA>`, `base_features=production`,
   `head_features="production class-run-records"`, the scenarios as listed;
4. the workflow ledger `dispatches.tsv` (unedited `gh run list` output) —
   each counted run's commit SHA equals `<SHA>` and the note matches.

## Dispatch commands

`<SHA>` is the frozen full commit; the coordinator's tag
`t668-class-run-records` points at it.

G1 dispatches:

```sh
gh workflow run p651_pair.yml --ref t668-class-run-records \
  -f note="t668 class-run-records g1, linux" -f os=linux -f hosts=10 \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features="production class-run-records" \
  -f scenarios="wild phase grow64 growmix regrow grow1k large" \
  -f seeds="1,3,5,7,9,11,13,15"

gh workflow run p651_pair.yml --ref t668-class-run-records \
  -f note="t668 class-run-records g1, windows" -f os=windows -f hosts=10 \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features="production class-run-records" \
  -f scenarios="wild phase grow64 growmix regrow grow1k large" \
  -f seeds="1,3,5,7,9,11,13,15"
```

Exchange dispatches (separate notes, separate preregs):

```sh
gh workflow run p651_pair.yml --ref t668-class-run-records \
  -f note="t668 class-run-records exchange, linux" -f os=linux -f hosts=10 \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features="production class-run-records" \
  -f scenarios="exchange_fixed64_t2 exchange_fixed64_t4 exchange_mixed_t2 exchange_mixed_t4" \
  -f seeds="1,3,5,7,9,11,13,15"

gh workflow run p651_pair.yml --ref t668-class-run-records \
  -f note="t668 class-run-records exchange, windows" -f os=windows -f hosts=10 \
  -f base_ref='<SHA>' -f head_ref='<SHA>' \
  -f base_features=production -f head_features="production class-run-records" \
  -f scenarios="exchange_fixed64_t2 exchange_fixed64_t4 exchange_mixed_t2 exchange_mixed_t4" \
  -f seeds="1,3,5,7,9,11,13,15"
```

## Results directories and tooling check

One decision directory per system per dispatch pair:
`docs/perf/t668/linux/`, `docs/perf/t668/windows/`,
`docs/perf/t668/linux_exchange/`, `docs/perf/t668/windows_exchange/`, each
with its `prereg.json`.

Checked before freezing (2026-12-27): `python -B -I -X utf8` loading
`docs/perf/p651/p651_tools.py` then
`p651_report.load_prereg(B, pathlib.Path('docs/perf/t668')/<dir>)` parses
all four dirs to the expected merged dicts — the G1 preregs with
`target: ["grow64", "growmix", "regrow"]`, `target_bound: 0.99`, and the
exchange preregs with the four exchange names, `target_bound: 1.03`.

The exchange support is real end to end in the shipped P651 tools,
workflow and report packer (task #668). Selection:
`p651_tools.py` adds the four cells to `ALLOWED_SCENARIOS`
(`EXCHANGE_CELLS`: `exchange_fixed64_t2`/`_t4` -> (`fixed64`, 2/4),
`exchange_mixed_t2`/`_t4` -> (`mixed`, 2/4)); `check_scenarios` refuses a
dispatch mixing exchange cells with G1 scenarios, and `plan()` selects
`p321_mt_judge` as the `EXAMPLE` for an all-exchange dispatch
(`p651_selftest.py` `exchange_inputs`/`exchange_plan` lock this).
Build/runs: the workflow's link-order steps build `--example "$EXAMPLE"`,
so an exchange dispatch builds `p321_mt_judge` in all twelve orders per
build; `run()` launches each cell with `mt_argv` via `launch_mt` (Linux
GNU time `%M %U %S`; Windows the P645 runner counters), and the per-binary
untimed warm-up doubles as the remote-free oracle
(`foreign_free_observed`/`counts.remote_free` = 262144, the P647
convention), while every exchange `diag.jsonl` row carries `record: null`
(`skipped: an exchange dispatch has no g1 activation launch`).

Report packing/revalidation: after the timed grid, one untimed launch per
cell for every (build, judge arm) pair the timed grid actually runs
(`MT_ORACLE_ARMS`: A/sefer, B/sefer, A/mi) on the first-seed layout-1
binary is written to `oracle.jsonl`; `p651_report.py` packs
`EXTRA_JOB_FILES` (`oracle.jsonl`) beside the G1 job files, and
`load_job` refuses an exchange job without it and validates the
build x cell x arm grid, the observed remote frees, and that each oracle
row's checksum/trace_hash equal the timed first-seed record of the same
cell and judge arm (`check_oracle_rows`). The historical P647 workflow
alone cannot serve this pair: it runs only on `ubuntu-latest` (Linux, no
Windows leg) and its arm features are hard-coded to the `production-fast`
pair (`f` -> `production-fast`, `fr` -> `production-fast class-run-records`
in `p647_slot.yml`), so it cannot run `production` base/head on either
system, let alone Windows.
