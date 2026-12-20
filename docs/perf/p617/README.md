# P617 — realloc x2 warm kernel/fault split slot package (docs-tree only; task #539)

Implements the preregistered P617 slot of
`docs/perf/P617_REALLOC_X2_WARM_KERNEL_FAULT_SPLIT_SLOT_DESIGN.md`
(parent card 165, task #531; follows the P616 outcome Z,
`docs/perf/P616_REALLOC_X2_WARM_RESIDUAL_GAP_READOUT.md:252-256,318`).
NOTHING here is dispatched, measured or wired into `.github/`; `Cargo.toml`,
the allocator, defaults and the frozen `p454`/`p609`/`p610`/`p615` packages
and existing P609/P454 example files are untouched.

## Run 1 invalid (2026-12-20): judge read-order contamination; run 2 required

Run 1 (GitHub run `50677777549`) of this slot is INVALID — both jobs failed
fail-closed on oracle O3; the O3 oracle remains
`realloc_calls == 16 * repeat_chains` (derived from `chain_sizes`, never
fitted) and the OBSERVED value was `16 * repeat + 4` BEFORE any
statistics were read or computed. Cause: the judge's own post-timer
`proc_stats::sample()` read sat inside the realloc-counter window
(`examples/p617_global_allocator_shared/sefer_judge.rs:314` before the fix);
its
`parse_stat` builds a `Vec<&str>` whose growth (`proc_stats.rs:78`)
performs exactly 4 realloc-move
legs (64 + 128 + 256 + 512 = 960 bytes) once per window, deterministic.
Fix:
the sefer judge now reads the realloc counters immediately after the timed
region and the proc_stats snapshot after them
(`examples/p617_global_allocator_shared/sefer_judge.rs`); the O3 expectation
is derived from code (`chain_sizes`), not fitted to data. Slot constants,
criteria, outcome letters, control anchor, repeat count and arm set are
unchanged. Run 2 dispatch is required after merge.

## Layout

- `p617_slot.yml` — manual-only disposable workflow (docs-tree only;
  `workflow_dispatch` with inputs `runner` and `seed`; two one-host jobs,
  one per scenario: `realloc_x2_warm` (Job W) and
  `realloc_x2_warm_repeat` (Job R); one host per job, hosts and jobs are
  never pooled). An owner copies this exact file to a disposable workflow
  path on a one-shot branch and dispatches it manually; never merge the copy.
- `p617_slot_tools.py` — stdlib-only validate / reduce / collect / identity /
  gen-fixtures / `--selftest` / `--emul`. Imports the FROZEN
  `docs/perf/p609/p609_slot_tools.py` (strict JSON, paired ratio CI, chain
  and size-class derivation) and `docs/perf/p610/p610_slot_tools.py`
  (`parse_raw` raw-file contract) by path; never copies them.
- `p617_slot_shell_emul.py` — extracts the REAL `run: |` blocks from
  `p617_slot.yml` and runs them under bash against a cargo-free stub judge in
  a sandbox outside the repo: both scenarios, the RESULT-preamble + one final
  JSON contract, block-local positions 1..5, `order.txt` block journal,
  identity by basename, `reduce` rc=0, and fail-closed negatives.
- `fixtures/` — deterministic synthetic records (NOT data, NOT measurements)
  for `pass`, `x`, `y`, `zprime`, `d`, `void`, `zprime_coarse`,
  `zprime_transfer`, `control_fail`, `invalid_v1_schema`,
  `invalid_fault_decrease`; see `fixtures/README.md`.
- `p617_results_digest.py` and `results/` are the LATER results task's
  deliverables, not this package.

## Arms (5, exact order; all through the installed `#[global_allocator]`)

| arm | Job W binary | Job R binary | config |
|---|---|---|---|
| `sefer` | `p617_global_allocator_sefer` | `p617_global_allocator_sefer_b4m` | shipped defaults (Job R: + `budget_bytes(4 MiB)`) |
| `sefer_control` | same `sefer` binary, arm arg `sefer_control` | same `_b4m` binary, arm arg `sefer_control` | identical plain defaults |
| `sefer_rmmin1` | `p617_global_allocator_sefer_rmmin1` | `p617_global_allocator_sefer_rmmin1_b4m` | `huge_page_realloc_min_bytes(1 MiB)` |
| `sefer_hpbmin1` | `p617_global_allocator_sefer_hpbmin1` | `p617_global_allocator_sefer_hpbmin1_b4m` | `huge_page_block_min_bytes(1 MiB)` only |
| `mi` | `p617_global_allocator_mimalloc` | `p617_global_allocator_mimalloc` | mimalloc default (rebuilt v2 record) |

Job R sefer-family binaries are the exact P609 configs plus the const
`LargeCacheConfig::budget_bytes(4 MiB)` knob (design section 1.4 item 4);
`mi` has no budget knob. Old P609/P454 example files are NOT edited, so the
old arm binaries' JSON stays byte-identical by construction. New examples are
auto-discovered `examples/p617_global_allocator_*/main.rs` roots with the
P609 cfg-stub fallback; `Cargo.toml` has no new `[[example]]`.

## Record schema v2 (`p617-global-allocator-record`, `schema_version: 2`)

Emitted by the NEW P617 judge copies
(`examples/p617_global_allocator_shared/{sefer_judge,mimalloc_judge,proc_stats}.rs`);
the judge reads the realloc counters immediately after the timed region and
takes the `proc_stats::sample()` snapshot after them, so the snapshot never
sits inside the realloc-counter window.
Existing P609 fields keep their names/semantics; new top-level fields:
`window` (`mode`, `repeat_chains`, `ops`, `cache_budget_bytes`: null on `mi`,
268435456 in Job W Sefer records, 4194304 in Job R Sefer records),
`faults_minor`, `faults_major`, `faults_scope`, `user_ms`, `kernel_ms`,
`user_kernel_source`, `tick_ms` (10), `thread_cpu_ns`, `process_cpu_ns`,
`cpu_clock_source`. v1 schemas (`p609-global-allocator-record`,
`p454-global-allocator-record`) are rejected fail-closed.

## Control anchor procedure (P615 section 3 / P607 section 8(a))

Within each job the `sefer_control`/`sefer` paired 95% interval must lie in
[0.98, 1.02]. If it leaves the window, re-dispatch THIS SAME slot definition
up to two additional repeats (same commit, same arm list) as separate runs;
if the anchor still fails, that job's time verdict is UNKNOWN (Job W) and the
split verdict is Z' (Job R). Arms are never added after dispatch; no host is
pooled.

## Oracles (fail-closed per record before any decision)

- **O1 config (R26-4)**: requested == resolved == process tuple, zero
  conflict deltas for every Sefer arm; `sefer_hpbmin1` resolved
  `min_bytes == 1048576` and `huge_page_realloc_min_bytes == null`;
  `sefer_control` carries the plain `sefer` tuple; budget readback
  `window.cache_budget_bytes` matches the job (Job W 268435456, Job R
  4194304, null on `mi`).
- **O2 activation**: knob arms (`sefer_rmmin1`, `sefer_hpbmin1`) fresh-advice
  attempts == 1 per chain (== 1 per record in Job W, == 512 in Job R); plain
  `sefer`/`sefer_control` recorded, not gated. A zero count VOIDs the job.
- **O3 path census** derived from `chain_sizes` in code (never hardcoded,
  never fitted to data): `realloc_calls == 16 * repeat_chains` (16 / 8192),
  `inplace + move_dest_large_realloc_move == 5 * repeat_chains` (5 / 2560),
  move-destination identity; the counters are read before the judge's own
  `proc_stats` snapshot, so a valid record can never carry the +4/window
  snapshot contamination (run-1 fix, see the Run 1 invalid section).
- **O4 v2 fields**: schema v2 only; window mode/repeat_chains/ops match the
  job; Linux exact `faults_minor`/`faults_major`, `user_ms`/`kernel_ms`
  (multiples of `tick_ms == 10`), `thread_cpu_ns`/`process_cpu_ns`,
  `anon_huge_pages_kib` nonnegative integers (off Linux null);
  deterministic same-rep `seed`/`ops`/`checksum` pairing across all 5 arms;
  `seed == rep * 7 + 3`.
- **Identity (post-dispatch VOID)**: `bin.sha256` names parsed by basename
  (path form or bare names), exactly the four binaries, unique hex digests;
  `machine.txt` carries build string, git HEAD, Cargo.lock sha256, THP state
  and scenario.

## Frozen criteria (design section 3, BEFORE any data)

- Ratios: paired per-rep log-ratio geometric mean with Student-t 95% interval
  (df = 79), within one job only; substantial = conservative UPPER bound
  (ratio <= 0.90 improvement, gap > 1.10, parity with `mi` <= 1.10).
- Job W reprotection: `sefer_hpbmin1/sefer` vs P609 `0.5121 [0.5069; 0.5173]`,
  `sefer_hpbmin1/mi` vs `1.4602 [1.4139; 1.5081]`, `sefer/mi` vs
  `2.8516 [2.7625; 2.9435]`.
- Job W D triggers: (i) `sefer_hpbmin1/sefer` upper > 0.90; (ii)
  `sefer_hpbmin1/mi` upper <= 1.10; (iii) `sefer/mi` upper <= 1.10; (iv)
  control anchor `sefer_control/sefer` outside [0.98, 1.02] after repeats.
  **D is evaluated FIRST and suppresses X/Y/Z'** (still prints all tables).
- Job R split statistic: paired over reps `wt_i = wall_ns(hpbmin1)_i -
  wall_ns(mi)_i`, `kt_i = stime_ticks(hpbmin1)_i - stime_ticks(mi)_i`,
  `S = 10 ms * sum(kt_i) / sum(wt_i)`, deterministic paired bootstrap
  (10,000 resamples, splitmix64 seed 617, linear-interpolated 2.5%/97.5%).
- Job R prerequisites for X or Y (all required): control anchor PASS;
  adequacy (per-arm median repeated-window wall >= 100 ms AND bootstrap CI
  width <= 0.20); regime-SHAPE gate (Job R per-chain medians of
  `realloc_inplace`, `realloc_move_dest_large_realloc_move`,
  `realloc_move_dest_small` equal Job W per-rep medians for every Sefer arm);
  repeated-window residual `sefer_hpbmin1/mi` upper > 1.10.
- Letters: **X** iff prerequisites hold and `S_lo >= 0.50`; **Y** iff
  prerequisites hold and `S_hi < 0.50`; **Z'** iff any prerequisite fails or
  the interval covers 0.50; **D** supersedes X/Y/Z' when it fires. X/Y are
  scoped to the repeated regime only (never a P609 single-window claim). No
  outcome authorizes any default change.

## Commands (no cargo, no measurements)

```bash
# selftest (must stay green):
python -B -I -X utf8 docs/perf/p617/p617_slot_tools.py --selftest
# collection emulator (extracts the REAL yml blocks; cargo-free sandbox):
python -B -I -X utf8 docs/perf/p617/p617_slot_tools.py --emul
# regenerate synthetic fixtures (NEVER into a results dir):
python -B -I -X utf8 docs/perf/p617/p617_slot_tools.py gen-fixtures docs/perf/p617/fixtures
# parse check of the slot yml (PyYAML locally; CI has no yaml dependency):
python -B -I -X utf8 -c "import yaml;yaml.safe_load(open('docs/perf/p617/p617_slot.yml',encoding='utf-8'))"
```

Build string (identical for every binary, recorded in `machine.txt`):
`cargo build --release --example <arm> --features "production internals bench-internals"`.

## Dispatching (owner, manual) and reduction

1. On a ONE-SHOT branch, copy `p617_slot.yml` over a disposable workflow file
   and dispatch with `runner` and `seed` inputs. The two scenarios run as two
   one-host jobs; never pool hosts or compare absolute times across jobs.
2. Download both artifact directories. Per job:
   `python -B -I -X utf8 docs/perf/p617/p617_slot_tools.py validate <dir>/raw.jsonl <scenario> timing 80`
   and `... reduce <dir>/raw.jsonl <scenario> timing 80`, then
   `... identity <dir> <scenario>`.
3. Final D-first verdict (requires both jobs' raw files):
   `python -B -I -X utf8 docs/perf/p617/p617_slot_tools.py reduce --both <warm>/raw.jsonl <repeat>/raw.jsonl 80`.
   Numbers and flags only; the owner decides. NO default change is authorized
   by any outcome; both THP minimum handles stay opt-in.

## Do-not-repeat boundaries (design section 6)

Do NOT re-run P454's exact 3-arm config or P609's 4-arm x 3-scenario matrix as
a standalone question (`docs/perf/P609_REALLOC_X2_WARM_GAP_DIAGNOSIS_RESULTS.md:351-365`);
do NOT rerun `phase`; do NOT pool hosts/jobs; do NOT compare absolute times
across jobs; do NOT add arms after dispatch; do NOT sample smaps or counters
inside the timed region; repeated-window ratios are never compared to P609's.
