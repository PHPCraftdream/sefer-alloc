# P624 synthetic fixture results package (NOT measured data)

**SYNTHETIC FIXTURE — NOT DATA.** Nothing in this directory is a measurement, a
dispatch record from a real host, or evidence for any P624 letter. These files are
deterministic synthetic fixtures built to exercise the P624 packer, results digest
and coverage planner. Never cite these numbers as measurement results.

## Contents

- `manifest.sha256.json` — verified schema `p624-results-manifest.v2` manifest for
  14 synthetic task archives (7 dispatches x 2 jobs: `warm` W and `repeat` R). It
  carries per-archive summaries only (**no top-level per-member map**); per-member
  sha256 values live inside each archive's generated `members.sha256`. The committed
  manifest is 37,929 bytes, well inside the enforced bound of strictly < 200 KiB
  (`204,800` bytes) per unique `run_id` dispatch and < 2 MiB total. Tasks and
  archives are in chronological order `(run_id, run_attempt, job warm=0 repeat=1,
  task_id)` (numeric); every fixture task has `run_attempt = 1`; duplicate
  `(run_id, job)` and any other manifest task order fail closed. It uses the
  synthetic provenance `source_commit = d...d`, `carrier_commit = 0...0` (zero
  `git HEAD` in every synthetic `machine.txt`),
  `carrier_archive_tag = archive/p624-fixture-synthetic`,
  `carrier_branch = p624-fixture-synthetic`, `runner = ubuntu-latest`. The manifest
  host fields carry the shared host mask marker and each archive's synthetic
  `host.txt` member sha256; the synthetic host string appears only inside each
  archive's `host.txt` member. Per-archive summaries record `file`, archive
  `sha256`/`bytes`, `members_file = "members.sha256"`, `members_sha256` (for
  example `p624-fx1-warm.tar.gz` has
  `48d52eac78809fb6005b7de37e9a0c3d4da83de64417d3b56d9a753d330b6a7b`),
  `member_count` (all members incl. `members.sha256`), `data_member_count`,
  `uncompressed_bytes` (data members only), `max_member`/
  `max_member_uncompressed_bytes` (over all archive members), and data tier
  counts/bytes.
- `p624-fx1-warm.tar.gz` ... `p624-fx7-repeat.tar.gz` — 14 deterministic tar.gz
  archives (PAX tar + gzip mtime 0, fixed ownership/modes; identical members give
  byte-identical archives and manifest). Each task has 5 arms x 80 paired reps =
  400 synthetic records (`p617-global-allocator-record` v2) plus 5 data members:
  `raw.jsonl` (tier 2: 200 KiB..2 MiB uncompressed; per-archive `raw.jsonl` is
  937,570..955,938 bytes; 14 tier-2 members totaling `13,255,420` bytes),
  `machine.txt`, `host.txt`, `bin.sha256` and `order.txt` (ABBA order from
  `core.expected_block`; tier 1: < 200 KiB uncompressed; 56 tier-1 data members
  totaling `138,775` bytes), and the generated metadata member `members.sha256`
  (one per archive, 14 total; lists exactly the 5 data member sha256 lines as
  `<64hex>  <relpath>`, sorted, LF, never lists itself). Every archive therefore
  has 6 members (5 data + `members.sha256`), 84 members total including 70 data
  members; `members.sha256` is counted in `member_count` and `max_member*` but
  excluded from data tier counts/bytes and `uncompressed_bytes`. No member is
  excluded in this fixture (`oversize_excluded = 0`); the largest data member is
  `raw.jsonl` at 955,938 bytes. Job R synthetic records use R = 1024 chains per
  window.
- `report.md` — the digest report with six `GENERATED:P624:*` blocks
  (`identity`, `tasks`, `classes`, `oracles`, `outcomes`, `csv`) plus hand-written
  fixture prose containing the exact prose needles checked by `--check`.
- `summary.csv` — one row per class row (target classes in frozen `TARGET_CLASSES`
  order then any other observed class), every cell computed from the raw records.
- `plan.txt` — deterministic coverage plan output from `p624_coverage_plan.py`.

The fixture package is deterministic: re-running the packer on the same synthetic
task directories reproduces the same archive bytes and manifest; the digest and
planner outputs (`report.md` blocks, `summary.csv`, `plan.txt`) are reproducible
byte-for-byte from this package.

## Synthetic dispatches and tasks

Seven synthetic dispatches: run ids `910001`..`910007`, labels `fx1`..`fx7`, two
tasks each (Job W warm + Job R repeat) = 14 tasks, each with 400 synthetic records
(5 arms x 80 reps). Shape names refer to the deterministic synthetic series used in
`p624_slot_fixtures.py` (`pass` = default ns / `kt_const(16)`; `y-shape` =
`kt_const(6)`; `d_ii_other` = `ns_mult` `sefer_hpbmin1 = 0.6`; `observer_zero` =
knob fresh-advice count zero, an O2 activation oracle failure).

| dispatch | run_id | task_id | side | synthetic shape | class_key | status / role |
|---|---:|---|---|---|---|---|
| fx1 | 910001 | fx1-warm | W | pass | AMD EPYC 9V74 80-Core Processor | VALID / primary W |
| fx1 | 910001 | fx1-repeat | R | pass | AMD EPYC 9V74 80-Core Processor | VALID / primary R |
| fx2 | 910002 | fx2-warm | W | pass | AMD EPYC 9V74 80-Core Processor | VALID / repeat W |
| fx2 | 910002 | fx2-repeat | R | pass | AMD EPYC 9V74 80-Core Processor | VALID / repeat R |
| fx3 | 910003 | fx3-warm | W | y-shape (`kt_const(6)`) | INTEL(R) XEON(R) PLATINUM 8573C | VALID / primary W |
| fx3 | 910003 | fx3-repeat | R | y-shape (`kt_const(6)`) | INTEL(R) XEON(R) PLATINUM 8573C | VALID / primary R |
| fx4 | 910004 | fx4-warm | W | y-shape (`kt_const(6)`) | INTEL(R) XEON(R) PLATINUM 8573C | VALID / repeat W |
| fx4 | 910004 | fx4-repeat | R | pass | Intel(R) Xeon(R) 6973P-C | VALID / primary R |
| fx5 | 910005 | fx5-warm | W | d_ii_other (`ns_mult` hpbmin1=0.6) | AMD EPYC 7763 64-Core Processor | VALID / primary W |
| fx5 | 910005 | fx5-repeat | R | pass | AMD EPYC 7763 64-Core Processor | VALID / primary R |
| fx6 | 910006 | fx6-warm | W | pass | AMD EPYC 9V45 96-Core Processor | VALID / primary W |
| fx6 | 910006 | fx6-repeat | R | pass | AMD EPYC 7763 64-Core Processor | VALID / repeat R |
| fx7 | 910007 | fx7-warm | W | observer_zero (O2 failure) | AMD EPYC 7763 64-Core Processor | VOID (O2 activation oracle) |
| fx7 | 910007 | fx7-repeat | R | pass | Intel(R) Xeon(R) 6973P-C | VALID / repeat R |

## Expected class results (synthetic fixture)

| class | target | seen | valid | void | W valid | R valid | status / letter |
|---|---|---:|---:|---:|---:|---:|---|
| INTEL(R) XEON(R) PLATINUM 8573C | yes | 3 | 3 | 0 | 2 | 1 | letter=Y |
| AMD EPYC 7763 64-Core Processor | yes | 4 | 3 | 1 | 1 | 2 | letter=X (D(ii) descriptive-only, observed, not a trigger) |
| AMD EPYC 9V74 80-Core Processor | yes | 4 | 4 | 0 | 2 | 2 | letter=X (D(ii) active; no trigger fires) |
| Intel(R) Xeon(R) 6973P-C | yes | 2 | 2 | 0 | 0 | 2 | insufficient data (no valid Job W task) |
| Intel(R) Xeon(R) 6975P-C | yes | 0 | 0 | 0 | 0 | 0 | not observed |
| AMD EPYC 9V45 96-Core Processor | yes | 1 | 1 | 0 | 1 | 0 | insufficient data (no valid Job R task) |

Coverage planner expectation: dispatches used = 7/60, remaining = 53, target
classes reached `n_min=3`: 3/6, final line `CONTINUE: dispatch more;
remaining=53`. Classes are never pooled; divergent letters across classes are the
result `depends on class`, not a contradiction.

## Verification commands

Run from the repository root:

```
python -B -I -X utf8 docs/perf/p624/p624_pack_results.py --check --results docs/perf/p624/fixtures/results
python -B -I -X utf8 docs/perf/p624/p624_results_digest.py --check --results docs/perf/p624/fixtures/results
python -B -I -X utf8 docs/perf/p624/p624_coverage_plan.py --check --results docs/perf/p624/fixtures/results
python -B -I -X utf8 docs/perf/p624/p624_results_digest.py --selftest
python -B -I -X utf8 docs/perf/p624/p624_coverage_plan.py --selftest
```

All five commands must exit 0. This fixture package is also used read-only by the
digest and planner selftests; no command above dispatches, measures or runs a real
binary.
