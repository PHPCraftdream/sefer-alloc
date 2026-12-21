# P624 slot package — P617 v2 balanced-order, CPU-class-stratified oracle slot

Package implementing the **P624 Revision 2** design in
`docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md`
(task #547; parent card 165). This package is tooling, fixtures, the manual slot
workflow and example judge roots only: it performs **no dispatch, no measurement
and no real binary execution**, and it changes **no default, runtime behaviour or
Cargo configuration**. The synthetic fixture result package under
`docs/perf/p624/fixtures/results/` is **not measured data** and must never be
cited as a measurement.

Real pilot run 50802616891 (task #550) was VOID in both jobs and is NOT slot data or a measurement: the pre-checkout O5r snapshot written under `$OUT` was removed by `actions/checkout@v4` `clean: true` (`git clean -ffdx`), the class-check pipeline failure was swallowed without `pipefail`, and `Normalize collect` failed with `p624 collect: O5r machine.txt is missing a CPU model field (cpu_model: or cpu:)`; the workflow now snapshots O5r to `$RUNNER_TEMP/p624_machine_$SCENARIO.txt`, copies it to `$OUT/machine.txt` after checkout, parses the class immediately with pipefail, and uses `cargo tree --color never`.

## What the slot does

- **Arms / binaries** (same 5/5 arms as P617, installed `#[global_allocator]`
  reached through `std::alloc` only): `sefer`, `sefer_control`,
  `sefer_rmmin1`, `sefer_hpbmin1`, `mi` (mimalloc). The `examples/p624_global_allocator_*`
  roots are copies of the P617 v2 judge with `REPEAT_CHAINS = 1024` (P617 v2 used
  512); the record schema stays `p617-global-allocator-record` v2 with the same
  field set, only the Job R window values scale with R = 1024 (`window.repeat_chains
  = 1024`, `window.ops = 18 * 1024 = 18432`, O2 knob fresh-advice = 1024, O3
  `realloc_calls = 16 * 1024 = 16384`, `inplace + move_dest_large_realloc_move =
  5 * 1024 = 5120`). Job R binaries use the P609 configs plus
  `budget_bytes(4 MiB)` (`_b4m`); Job W uses the default 256 MiB budget.
- **Order**: ABBA mirrored cycle from frozen `p601.order_for` (same order for
  both jobs): 80 paired reps x 5 arms = 400 records/job; every arm every block
  position 16/80, every pair 40/80 relative order, anchor immediate adjacency
  32/80 + 32/80 and non-adjacent 16/80.
- **Workflow** `.github/workflows/p624_slot.yml`: **manual `workflow_dispatch`
  only** — no `pull_request`, `push` or `schedule` triggers. Inputs: `runner`
  (required, default `ubuntu-latest`), `seed` (metadata only; pairing stays
  `rep * 7 + 3`), `repeat` (`1` primary, `2`-`3` allowed SS8(a) control-anchor
  repeats of this same slot definition). Two one-host jobs (Job W `realloc_x2_warm`,
  Job R `realloc_x2_warm_repeat`), ABBA order (`order.txt` block-local positions
  1..5), R = 1024, O5r first step writing `machine.txt`, `machine.txt` inside
  the artifact archive, retention warning <= 90 days. The workflow is manual-only
  (`workflow_dispatch` only) and was not dispatched by this package; the owner
  dispatches it manually after merge.
- **Oracles (fail-closed -> VOID)**: O1 config (`requested == resolved == process`
  tuple, zero conflict deltas, budget readback 256 MiB W / 4 MiB R for Sefer arms,
  null for `mi`); O2 activation (knob arms fresh-advice attempts == 1 per Job W
  record and == 1024 per Job R record; plain arms recorded); O3 path census
  derived from `chain_sizes`; O4 v2 field/schema/window/seed/pairing oracles; and
  **O5r** CPU class recording: first workflow step writes `machine.txt` with CPU
  model, vCPU count, flags, microcode if available, kernel, THP, NUMA and runner
  image as data; there is no frozen-class equality check, no class retry and no
  class attempt cap; fail-closed **only** when the class is undefined/unparsed ->
  task VOID, and the artifact-level check requires `machine.txt` present with a
  parseable class. Post-dispatch identity by basename (`bin.sha256` four unique
  64-hex binary digests).
- **Per-class stratification (Revision 2)**: every task records its own class;
  letters are computed **within one class only**, classes are never pooled or
  mixed, and divergent letters across classes are the result "depends on class".
  `n_min = 3` valid tasks per class (with >= 1 valid Job W and >= 1 valid Job R
  task) for a letter; primary = first valid task of the class on each side in
  chronological order; repeats never replace it (R-B not adopted). Chronology
  is independent of caller/input order: every task row carries `run_id`
  (positive int), `run_attempt` (positive int), `job` (`warm`|`repeat`, side
  W=warm, R=repeat) and `order_tasks` sorts numerically by `(run_id,
  run_attempt, job warm=0 repeat=1, task_id)` and fails closed on missing/
  invalid chronology fields or duplicate `(run_id, job)`; primary selection
  in `evaluate_class`/`evaluate_tasks` always uses this chronology. Coverage
  rule: maximum `M = 60` dispatches (1 dispatch = 1 workflow run = 2
  jobs/tasks), early stop when every target class has `n_min = 3` valid tasks;
  an uncovered target class stays "not observed" (never silently skipped).
  Target classes = all 6 classes observed in the 21 archived tasks:
  `INTEL(R) XEON(R) PLATINUM 8573C`, `AMD EPYC 7763 64-Core Processor`,
  `AMD EPYC 9V74 80-Core Processor`, `Intel(R) Xeon(R) 6973P-C`,
  `Intel(R) Xeon(R) 6975P-C`, `AMD EPYC 9V45 96-Core Processor`. Any other
  observed class is reported descriptively but is not a pre-registered
  stopping target. **D(ii) is a trigger ONLY in class `AMD EPYC 9V74
  80-Core Processor`** (same-class P609 reference); on every other class D(ii)
  is descriptive-only and never fires, while D(i), D(iii), D(iv) are active
  in every class.
- **Outcome priority (within a class)**: `VOID (non-letter) > D > Z' > X/Y/Z'`;
  D is evaluated first on the class's primary valid Job W task and suppresses
  X/Y/Z'; Job R prerequisites (control anchor, adequacy wall >= 100 ms, CI width
  <= 0.20, regime-SHAPE, repeated-window residual reproduction) from the class's
  primary valid Job R task; X iff `S_lo >= 0.50`, Y iff `S_hi < 0.50`, Z'
  otherwise; frozen thresholds unchanged from P617.
- **Artifact storage policy**: per-file **uncompressed** byte size; files
  > 2 MiB stay out of the archive with sha256, byte size, exact reproduction
  command and excerpt <= 200 KiB plus a persistent-medium note (full log on a
  persistent medium); GitHub Actions artifacts live <= 90 days and are NOT a
  persistent medium; files 200 KiB..2 MiB are gzip-compressed inside the
  deterministic tar.gz; < 200 KiB verbatim; P613/P617/P619 merged archives are
  NOT redone (non-retroactive). `machine.txt` is a normal data member of every
  task archive and must exist with a parseable class or the packer fails closed.
- **Manifest v2 and in-archive `members.sha256`**: `manifest.sha256.json` is
  schema `p624-results-manifest.v2` with per-archive summaries only (**no
  top-level `members` map**). Every deterministic archive embeds a generated
  metadata member `members.sha256` (LF, no CR, strictly sorted): one line per
  data member (all included files except `members.sha256`), format `<64hex
  lowercase sha256>  <relpath>` (two spaces), never listing itself. Per-archive
  summary fields include `file`, archive `sha256`/`bytes`, `members_file`,
  `members_sha256`, `member_count` (all members incl. `members.sha256`),
  `data_member_count`, `uncompressed_bytes` (data members only), tier counts/
  bytes (data members only), `max_member`/`max_member_uncompressed_bytes`
  (computed over all archive members incl. `members.sha256`) and `run_attempt`;
  `members.sha256` is < 200 KiB generated metadata, excluded from data tier
  counts/bytes but included in `member_count`/`max_member*`. `tasks-json` takes
  optional positive-int `run_attempt` (default 1); duplicate `(run_id, job)`
  fails closed regardless of `run_attempt`/label; tasks and archives are built
  and recorded chronologically by `(run_id, run_attempt, job warm=0 repeat=1,
  task_id)` and `--check` rejects any manual task reorder. Manifest size is
  bounded in both build and `--check`: strictly < 200 KiB (`204,800` bytes) per
  unique `run_id` dispatch and strictly < 2 MiB total
  (`check_manifest_size`); `--check` recomputes archive member tiers/sizes/
  sha256 and verifies `members.sha256` content against the archive itself.

## Files

Design and docs:
- `docs/perf/P624_P617_V2_BALANCED_ORDER_CPU_ORACLE_SLOT_DESIGN.md` — design
  (Revision 2; sections 2.3/2.4/2.6/2.7/4/5/6).
- `docs/perf/p624/README.md` — this package overview.

Slot core/tooling:
- `docs/perf/p624/p624_slot_core.py` — frozen constants, ABBA order, O5r class
  normalization, oracles, validation/collect/identity.
- `docs/perf/p624/p624_slot_analysis.py` — statistics, class-aware D evaluation,
  split/adequacy/regime-SHAPE, reducers.
- `docs/perf/p624/p624_strata.py` — task loading (`load_task` with chronology
  metadata), chronological ordering (`order_tasks`), per-class evaluation
  (`evaluate_class`, `evaluate_tasks`).
- `docs/perf/p624/p624_slot_fixtures.py` — synthetic fixture series and
  `machine.txt`.
- `docs/perf/p624/p624_slot_tools.py` — CLI wrapper/validator, workflow
  contract check, `--selftest`, `--emul`.
- `docs/perf/p624/p624_slot_shell_emul.py` — shell-block emulator against a
  synthetic cargo-free stub (temp only).
- `docs/perf/p624/p624_order_audit.py`, `p624_outcome_fold_check.py`,
  `p624_class_plan_check.py` — archived order/outcome-fold/class-plan checks.

Results package:
- `docs/perf/p624/p624_pack_manifest.py` — manifest v2 format/constants,
  storage policy/notes, deterministic archive builder, in-archive
  `members.sha256`, chronological `load_tasks`, manifest size bound, full
  verification/extraction API.
- `docs/perf/p624/p624_pack_selftest.py` — packer `--selftest` (P617
  read-only fixture, oversize/excerpt, members.sha256, chronology shuffle/
  tamper, manifest size estimate and bound).
- `docs/perf/p624/p624_pack_results.py` — thin CLI (`build`, `--check`,
  `--selftest`) re-exporting the `p624_pack_manifest` API.
- `docs/perf/p624/p624_results_digest.py` — digest over a packed results dir:
  class letters, per-class CSV, oracles recomputed from raw records, GENERATED
  `P624` report blocks; `--build`, `--check`, `--selftest`.
- `docs/perf/p624/p624_coverage_plan.py` — coverage estimator over collected
  artifacts only; `--write-plan`, `--check`, `--selftest`.
- `docs/perf/p624/fixtures/cases/` — small fixture cases for core/slot tests.
- `docs/perf/p624/fixtures/results/` — **synthetic fixture** results package
  (7 dispatches / 14 tasks; manifest v2, 14 archives each with 5 data members
  plus generated `members.sha256`, report, summary CSV, plan, README).
  **NOT measured data**; never cite as results.

Examples / workflow (added by this slot package):
- `.github/workflows/p624_slot.yml` — manual `workflow_dispatch` slot workflow.
- `examples/p624_global_allocator_*` — P617 v2 judge copies with
  `REPEAT_CHAINS = 1024` and schema `p617-global-allocator-record` v2.

## Commands

All commands are stdlib-only and run with `python -B -I -X utf8` from the
repository root:

```
# fast checks / selftests
python -B -I -X utf8 docs/perf/p624/p624_slot_tools.py --selftest
python -B -I -X utf8 docs/perf/p624/p624_pack_results.py --selftest
python -B -I -X utf8 docs/perf/p624/p624_results_digest.py --selftest
python -B -I -X utf8 docs/perf/p624/p624_coverage_plan.py --selftest
python -B -I -X utf8 docs/perf/p624/p624_outcome_fold_check.py --check
python -B -I -X utf8 docs/perf/p624/p624_order_audit.py --check
python -B -I -X utf8 docs/perf/p624/p624_class_plan_check.py --check

# shell emulator (real workflow shell blocks against a synthetic stub; temp only)
python -B -I -X utf8 docs/perf/p624/p624_slot_shell_emul.py
#   or via: python -B -I -X utf8 docs/perf/p624/p624_slot_tools.py --emul

# synthetic fixture package checks (never cite as measurement data)
python -B -I -X utf8 docs/perf/p624/p624_pack_results.py --check --results docs/perf/p624/fixtures/results
python -B -I -X utf8 docs/perf/p624/p624_results_digest.py --check --results docs/perf/p624/fixtures/results
python -B -I -X utf8 docs/perf/p624/p624_coverage_plan.py --check --results docs/perf/p624/fixtures/results
```

No default change, no runtime or `Cargo.toml` change, no edits to `src/`,
`crates/`, existing P617/P609/P454 files or the non-P624 workflow files, and no
real dispatch or measurement is performed by this package; the only workflow
file added is the manual-only `.github/workflows/p624_slot.yml`.
