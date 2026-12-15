# P454 — P410 realloc-move THP minimum through the installed `#[global_allocator]` (design; task #454)

Status: **design + judge/tooling deliverable; NOT measured and NOT dispatched.**
No slot run exists, no binary was built or run for this deliverable, and no
result table below contains data. The slot
`docs/perf/p454/p454_slot.yml` is manual-dispatch only (`workflow_dispatch`),
is not referenced from `.github/workflows`, and makes no measurements by
itself. No file under `src/` or `crates/` is changed. Paths are
repository-relative.

## 1. Entry point under test and why this is the shipping one

P410 (`docs/perf/P410_REALLOC_MOVE_THP_MIN_DESIGN.md`) added the opt-in knob
`LargeCacheConfig::huge_page_realloc_min_bytes` (`Option<usize>`, default
`None`) and a judge arm `sefer_rmmin1` that sets it to 1 MiB. The P410 judge
(`examples/g1_wild_judge.rs`) proves config and path activation, but its
workload calls `SeferAlloc`/allocator handles **directly** (the process
global allocator stays `System`). A user who enables the knob gets it through
the normal installed `#[global_allocator]` entry point: `Vec`, `Box`,
`String`, `std::alloc::{alloc, realloc, dealloc}` and `__rust_alloc` /
`__rust_realloc` / `__rust_dealloc` route to the process-wide static. An
adoption decision for a shipped knob therefore applies to the installed
global-allocator layer, not to a direct-call handle.

P454 measures exactly that layer: each example installs its allocator with
`#[global_allocator]`, and every workload allocation goes through
`std::alloc` (the shared `examples/p454_global_allocator_shared/workload.rs`
module calls `std::alloc::{alloc, realloc, dealloc}`). No workload calls
`SeferAlloc::alloc` / `SeferAlloc::realloc` or a `GlobalAlloc` method on a
named handle. The only explicit `System` use is the guard scenario's harness
slot table, allocated before the timer starts so bookkeeping never feeds the
arm.

Three structurally separate process binaries are required:

| arm | binary (example target) | installed `#[global_allocator]` | config |
|---|---|---|---|
| `sefer` | `p454_global_allocator_sefer` | `SeferAlloc::with_config(LargeCacheConfig::new())` | shipped defaults (`huge_page_realloc_min_bytes = None`) |
| `sefer_rmmin1` | `p454_global_allocator_sefer_rmmin1` | `SeferAlloc::with_config(LargeCacheConfig::new().huge_page_realloc_min_bytes(1 << 20))` | P410 knob set to 1 MiB; every other setting shipped default |
| `mi` | `p454_global_allocator_mimalloc` | `mimalloc::MiMalloc` | n/a (separate allocator) |

The knob is part of the compile-time `CONFIG` passed to
`SeferAlloc::with_config` in the `#[global_allocator]` static initializer, so
the configured global static is fixed **before all process allocations**,
including pre-`main`/std startup and CLI-argument allocation. CLI argument
collection can itself allocate through the configured static; the judge's
explicit conflict baselines are passive atomic reads taken at the start of
`run_main` before its own CLI parsing/workload, so pre-main allocations
precede those baselines while the static config itself precedes them all.
The arm argument on the CLI must equal the binary's compile-time arm; a
wrong binary or arm label exits 2 before any workload or JSON.

### Why process isolation, and why `mi` is a separate global-allocator process

- A Rust process has exactly one `#[global_allocator]` static, selected at
  compile/link time; it cannot be swapped at runtime. Putting `SeferAlloc`
  and `MiMalloc` in one process would require either a dispatch wrapper (which
  is not the installed shipping entry point for either allocator) or
  selecting only one of them per process.
- Sefer has process-wide first-config-wins state (the THP tuple, registry
  slots, pool/cache state); reusing a process across arms would contaminate
  the next arm. Every measured record is therefore one fresh OS process
  running exactly one arm and one sample. The slot launches the selected
  binary as a child process per `(rep, arm)`; the record carries its own
  `process.pid` and the validator rejects duplicate pids in the same job.
- `mi` is its own binary/process with `mimalloc::MiMalloc` as the real
  `#[global_allocator]`, running the identical shared workload. It has no
  Sefer observers: its config, path-observer and realloc-counter fields are
  JSON `null` (never fabricated zeros).

## 2. Observed repo mechanism reused (no `src/` or `crates/` change)

- `LargeCacheConfig::huge_page_realloc_min_bytes(usize)` (existing P410
  builder) and `SeferAlloc::with_config(config)` (existing const
  constructor) fix the knob in the global static before all process
  allocations (the static initializer runs before any allocation; CLI
  parsing/startup allocations later use that fixed static).
- `LargeCacheConfig::dbg_resolved_thp_tuple()` and
  `ThpRuntime::current()` / `ThpRuntime::conflicts()` provide the strict
  resolved/process tuple and tuple-conflict readback. These observers already
  exist; `dbg_resolved_thp_tuple` is already in
  `scripts/dbg-hook-reviewed-surface.mjs`'s `PURE_OBSERVERS`, so this task
  does not touch that script.
- `sefer_alloc::registry::config_conflicts_total()` provides the R26-4
  config-conflict delta counter.
- `SeferAlloc::dbg_realloc_counters()` provides the eight process-wide
  realloc counters (bench-internals gated).
- `ThpRuntime::dbg_fresh_advice_telemetry()` provides per-origin fresh-advice
  attempts; index `[1][0]` is the `ReallocMove` attempt count used by the
  rmmin1 path oracle.

## 3. Config evidence (R26-4) in every Sefer record

Each Sefer record embeds a `config` object with:

- `requested`: an **independently constructed** `ThpTuple` literal (all
  defaults written out explicitly; only `huge_page_realloc_min_bytes` differs
  per arm) — not derived from the resolver;
- `resolved`: `config.dbg_resolved_thp_tuple()`;
- `process`: `ThpRuntime::current()` (the process/runtime tuple);
- `config_conflicts_delta` and `tuple_conflicts_delta`: checked-subtraction
  deltas from passive pre-workload reads (taken at `run_main` entry before
  its own CLI parsing/workload; pre-`main`/startup allocations precede those
  baselines, while the static config precedes all allocations), both
  required to be `0`;
- `requested_realloc_min_bytes`: `null` for plain `sefer`, `1048576` for
  `sefer_rmmin1`;
- `configured_at`: `"global_allocator_static_init_before_first_allocation"`.

The judge fails closed (exit 2 before JSON) unless
`requested == resolved == process` and both conflict deltas are zero. The
tool re-validates the same contract independently from the raw JSON. For
`mi`, the `config` object has `applicable: false` and all fields `null`; the
process identity (`pid`, `os`, isolation, binary, global allocator) is still
present, satisfying the R26-4 process-boundary requirement.

## 4. Workloads (shared module; all allocations via installed global allocator)

- `realloc_x2_cold`: one timed P337 x2 geometric realloc chain, 16 steps from
  64 B to 4 MiB, 8-byte geometric rounding; 1 alloc + 16 realloc + 1 free =
  18 ops; no warm-up.
- `realloc_x2_warm`: the same timed chain, preceded by ONE FULL untimed x2
  warm-up chain 64 B -> 1 MiB (each step realloc, final block freed), run
  before the timed region and before every counter/advice baseline.
- `realloc_x1p25`: one timed P337 x1.25 chain, at most 32 steps from 64 B;
  ends at 96,256 B, below the 1 MiB realloc-move minimum; 1 alloc + 32 realloc
  + 1 free = 34 ops.
- `phase` (guard): 50,000-slot phased mixed workload, 1,000,000 operations at
  scale 1; size family switches every 100,000 operations through tiny
  8..64 B, medium 1 KiB..16 KiB, big 64 KiB..1 MiB; replace/alloc/free/
  realloc/LIFO-burst mix; 256 MiB live cap at scale 1; teardown frees are
  timed; no smaps or other sampling happens inside the timed region. The
  slot table is allocated from `std::alloc::System` (harness only) before
  the timer starts.

Writes/reads use deterministic byte patterns folded into `checksum`; every
arm of the same rep must produce the same `ops` (where applicable) and
`checksum`, and the tool rejects mismatches. The timed metric is root
`ns_per_op = wall_ns / ops`; `peak_rss` is the process peak-RSS snapshot
taken after the timer stops.

## 5. Path evidence (R30-8)

Both Sefer binaries require `bench-internals`, so
`ThpRuntime::dbg_fresh_advice_telemetry()` is compiled and read for BOTH
Sefer arms over the same timed window. Every Sefer record therefore carries
`path_oracle.observer_name = "fresh_advice_realloc_move_attempts"`,
`observer_present = true`, and a numeric `observer_count` equal to the
checked delta of `ThpRuntime::dbg_fresh_advice_telemetry()[1][0]`; the root
`realloc_advice_attempts` mirrors that numeric delta.

For `sefer_rmmin1` the workload-specific activation oracle is hard
fail-closed:

- `realloc_x2_cold` / `realloc_x2_warm`: **count > 0** (the x2 chain carries
  its 4 MiB ReallocMove destination above the 1 MiB knob);
- `realloc_x1p25`: **count == 0** (the whole chain stays below 1 MiB);
- `phase`: observer present and numeric, no positive threshold asserted.

Plain `sefer` reports its numeric delta with `observer_present = true` and
`advice_applicable = false` (no independently justified plain-sefer count
oracle exists in the requirements, so the validator accepts any nonnegative
numeric delta for it — including 0 — and does not assert a value).

For `mi` there is no Sefer observer: `observer_name = null`,
`observer_present = false`, `observer_count = null`, root
`realloc_advice_attempts = null`, `realloc_advice_applicable = false`. A
zero is never substituted for an absent observer. The same rule applies to
`mi` realloc counters: all eight are JSON `null`, not zero.

## 6. Repetitions and CI-width motivation (relative to P410)

P410's recheck CI widths (committed `docs/perf/p410/recheck/` numbers):
warm x2 `sefer_rmmin1/sefer` = `0.5535 [0.5400; 0.5673]` at 40 reps
(width 0.0273, 4.93% of the point); warm x2 `sefer_rmmin1/mi` =
`1.1110 [1.0788; 1.1442]` (width 0.0654, 5.89%); guard `phase` upper bound
`1.1143` at 10 reps with interval `[0.9869; 1.1143]` (width 0.1274, 12.15%
of the point). A paired 95% Student-t interval width scales approximately as
`tcrit(n-1) / sqrt(n)` times the per-rep log-ratio standard deviation.

P454 raises both slot kinds to **80 paired repetitions**:

- timing 40 -> 80: if the per-rep log-ratio standard deviation stayed at
  P410's level, `sqrt(40/80) = 0.707` and `tcrit` moving from 2.023 (df 39)
  to about 1.990 (df 79) would suggest warm-x2 relative widths near 3.5%
  (`sefer_rmmin1/sefer`) and 4.2% (`sefer_rmmin1/mi`) of the point;
- guard 10 -> 80: similarly, `sqrt(10/80) = 0.354` and `tcrit` from 2.262
  (df 9) to about 1.990 would suggest the `phase` relative width moving from
  12.15% toward about 3.8%.

These are **planning heuristics only** derived from P410's committed widths,
not predictions and not a promise of precision. P410's phase used a SINGLE
fixed seed, whereas P454 changes the seed across paired reps
(`seed = rep * 7 + 3`), adding seed-to-seed variance to the per-rep log
ratios; the per-rep standard deviation can therefore be larger than P410's,
so the P454 interval widths may not shrink as the simple n-scaling estimate
suggests. No P454 numbers exist; the slot is a placeholder table only.

## 7. Slot structure (`docs/perf/p454/p454_slot.yml`)

- Manual-only `workflow_dispatch`, not linked from `.github/workflows`.
- KIND `timing`: one matrix job per scenario (`realloc_x2_cold`,
  `realloc_x2_warm`, `realloc_x1p25`), 80 paired reps x 3 arms (`sefer`,
  `sefer_rmmin1`, `mi`) = 240 measured fresh processes per job, rotated
  order, one host per job, never pooled.
- KIND `guard`: one matrix job `phase`, 80 paired reps x 3 arms = 240
  measured fresh processes.
- Per job: three example binaries built once and archived as executables
  in the artifact (`bin/sefer`, `bin/sefer_rmmin1`, `bin/mimalloc`) together
  with their `bin.sha256` hashes (runtime binaries are moderate; artifacts
  retain for 30 days, so the hashes are auditable); strict one-JSON-object
  smoke per arm; capture injects `"rep":N` as the first key and appends the
  record itself (never a `jq` verdict); validation/reduction via
  `python3 -B -I docs/perf/p454/p454_slot_tools.py`; unique artifact name
  `p454-<kind>-<scenario>-<run_id>-<run_attempt>` identifies both the run
  and its attempt.
- Owner criterion shape (numbers/flags only): `sefer_rmmin1/sefer` paired
  95% upper bound <= 1.00 on warm x2 and on guard `phase`; cold/x1p25 and
  `sefer_rmmin1/mi` are informational; dual RSS rule breach iff median
  peak-RSS ratio vs `sefer` > 1.10 AND median delta > 64 MiB.
- The slot contains only the empty placeholder result table; the committed
  `docs/perf/p454/results/README.md` is an empty results placeholder.

## 8. Tooling and selftest (`docs/perf/p454/p454_slot_tools.py`)

`--selftest` runs synthetic positive fixtures (warm x2, x1p25, guard phase,
a strict-JSON finite-number positive control, and an unconstrained numeric
plain-sefer observer value) through validation and reduction, and fail-closed
negative cases for: non-finite JSON literals (`NaN`, `Infinity`,
`-Infinity`), non-finite timed fields (`NaN`/`Infinity` in `ns_per_op`,
`scale`, and `wall_ns`, plus non-finite `wall_ns/ops` overflow), missing
activation (0 and null rmmin1 attempts on x2), config conflict (nonzero
`config_conflicts_delta`), config requested/resolved disagreement, permuted
arm (arm/binary/global-allocator mismatch), truncated series, plain-sefer
missing observer (null/false instead of numeric observer present), and
nonzero x1p25 advice attempts.

## 9. Scope guards

- No `src/` or `crates/` changes; no feature-definition changes; no `.github`
  changes; no `scripts/dbg-hook-reviewed-surface.mjs` change (no new hook);
  only docs under `docs/perf/P454*` and `docs/perf/p454/*`, the new examples
  under `examples/p454_global_allocator*/`, and the three `[[example]]`
  declarations in the root `Cargo.toml`.
- Sefer examples compile only under
  `alloc-global + alloc-decommit + internals + bench-internals` and
  `not(numa-aware)`; every other row, including `--all-features`
  (`numa-aware` on), compiles a fail-closed exit-2 `main`, so
  `clippy --all-targets --all-features` stays compatible without the
  runtime THP observers under `numa-aware`.
- No measurements, no builds, no dispatches, no commits belong to this
  deliverable.
