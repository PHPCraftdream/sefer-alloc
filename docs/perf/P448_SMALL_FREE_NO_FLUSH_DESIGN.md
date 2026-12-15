# P448 — small free with no in-window flush: pre-registered design

Status: **design / pre-registration ONLY — nothing measured, nothing dispatched.**
This document, the G1 judge mode `examples/g1_wild_judge/p448_no_flush.rs`, the
manual-only slot `docs/perf/p448/p448_slot.yml`, the strict reducer/validator
`docs/perf/p448/p448_slot_tools.py`, the offline Callgrind table generator
`docs/perf/p448/p448_callgrind_function_table.py`, and the two empty result
documents (`docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS.md` and
`docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md`) are the
deliverables of task #448. No measurement was run; no workflow was dispatched;
no `src/` or `crates/` file was changed; no production `.text` or default
changed. P496/#436 files were read only for the root-marker precedent and were
not edited or reused.

## 1. Question

P428 moved the magazine flush out of the free marker window by diverting it
(`WJ_FLUSH_ABLATE=1`) and replaying it after the timer; the diverted write and
the diversion control remain inside the window. P432 left the residual free
path unexplained. P448 asks a narrower, structural question:

> In a **free-only small-free window where the magazine cannot overflow**, so
> that **zero real flushes and zero diverted flushes** can occur in the window,
> what is Sefer's free-window time relative to mimalloc, and what is the
> same-run full-round time of that same bounded workload?

This isolates the per-free lane / acceptance / magazine-push path from the
flush route without an ablation buffer or any in-window diversion branch. It is
a bounded diagnostic window, not a full-scenario workload and not a product
proposal.

## 2. Exact entry point under test (named before any data)

- **Judge entry point:** the Cargo example `g1_wild_judge`, built with
  `--example g1_wild_judge --features production,internals,bench-internals,alloc-decommit`
  under the build-time diagnostic gate `WJ_PHASE_DIAG=1`
  (`examples/g1_wild_judge/enabled.rs`; `examples/g1_wild_judge/phase_diag.rs`).
- **Allocator entry point:** the existing non-inlined shims
  `a_alloc`/`a_dealloc` (`examples/g1_wild_judge/dispatch.rs`) call
  `SeferAlloc::alloc` / `SeferAlloc::dealloc` for `sefer`, `MiMalloc` for `mi`,
  and `System` for `sys`. The process global allocator stays `System`; this is
  **not** a `#[global_allocator]` test and no assertion is made about a global
  allocator deployment.
- **Mode opt-in:** `WJ_P448_NO_FLUSH_DIAG`. Absent or exact `0` = OFF; exact
  `1` = ON; any other value (including non-Unicode) fails closed with exit 2
  before the workload. Only `grow64` and `growmix` are accepted and the mode
  requires `scale == 1`. `WJ_FLUSH_ABLATE` must resolve to OFF (`0` or absent);
  the mode never arms the ablation window. `WJ_SPLIT` and `WJ_SEGMODEL` must be
  ABSENT (any present value, including empty, fails closed) because each adds
  its own timing/model work inside the measured round. An unsupported build
  (missing build-time `WJ_PHASE_DIAG`, `internals`, `bench-internals`,
  `alloc-global` or `fastbin`, or `exact-object-proto` enabled) fails closed
  when the env selects the mode: under `exact-object-proto` the 16 B class
  grows through `System`, so the bounded Sefer-only window would not exist.
- **Test/tool entry points:** the validator selftest is
  `python -B -I docs/perf/p448/p448_slot_tools.py --selftest`; the offline
  Callgrind table selftest is
  `python -B -I docs/perf/p448/p448_callgrind_function_table.py --selftest`.
  No new Rust test target is added (the mode is a judge-only diagnostic; no
  allocator code changed).
- **Timed marker symbols:** `callgrind_free_grow64_interval` and
  `callgrind_free_growmix_interval` in
  `examples/g1_wild_judge/p448_no_flush.rs`, each `#[inline(never)]` and
  containing ONLY the free loop over the bounded batch. The existing
  `--toggle-collect='*callgrind_free_<scenario>_interval*'` discipline selects
  them; the ordinary P428 marker is not entered in this mode. The timed-window
  boundary is identical for both scenarios: `oracle_begin` runs OUTSIDE the
  timer; then `t0 = Instant::now()`; then `ops_before = run.ops`; then the
  marker free loop; then `ops_after = run.ops`; then the read-only per-window
  flush/divert snapshot via `dbg_flush_ablation_diag_window_state` (Sefer
  only, raw values, no validation yet); then
  `free_window_ns = t0.elapsed().as_nanos()` is the LAST action inside the
  timed window; then `dbg_flush_ablation_diag_window_end` and strict oracle
  validation happen after elapsed. No free operation occurs between the two
  `run.ops` snapshots and their timer endpoints. The executed free count is
  the independent `run.ops` delta before/after the marker (never the source
  vector length), published explicitly as `p448_no_flush.ops_in_window` and
  also used as `p448_no_flush.free_count`; the reducer fails closed unless it
  equals the expected formula. Because the counter snapshot sits inside the
  timed window, it is additional Sefer-only diagnostic work included in the
  Sefer `free_window_ns`; the free-window timer is therefore not a measurement
  of only bare free calls, and `mi`/`sys` never read these counters.

## 3. Scenario design (based on grow64/growmix; existing size classes only)

The bounded batch uses only existing classes from
`crates/core/sefer-segment/src/support/size_classes.rs`
(`SIZE_CLASS_TABLE`, line 210; `MIN_BLOCK = 16`, line 84; `EXTRAS`, lines
121/123/141):

- **`grow64`:** the existing 64 B class (`GROW64_SIZE = 64`), exactly
  **16 blocks** (`MAG_CAP = 16`), freed in allocation order. Expected free
  count = **16**.
- **`growmix`:** every existing `SIZE_CLASS_TABLE` entry with
  `block_size <= 4096` — the 26 classes reachable by growmix's
  `Rng::log_size(16, 4096)` (`examples/g1_wild_judge/scenarios.rs:65,317`):
  `16, 32, 48, 64, 80, 112, 144, 192, 240, 256, 304, 384, 480, 512, 608, 768,
  960, 1024, 1200, 1504, 1888, 2048, 2368, 2960, 3712, 4096` — exactly
  **16 blocks per class** (416 blocks total). The 416 blocks are allocated
  interleaved across classes (16 rounds over the 26 classes), then shuffled
  with `scenarios::shuffle` using the run RNG **outside** the timed window,
  then freed in the shuffled order inside the marker. Expected free count =
  **416**.
- **No other size class, no realloc, no allocation inside the marker.**
  For `growmix` the allocation loop is outside the marker; its fill/shuffle
  work is part of the same-run full round but never part of `free_window_ns`.
- **Root checksum:** `Run::alloc` adds `size` and writes the first byte to
  `size as u8`; `Run::free` adds that first byte. The independently expected
  checksum is `16 * (64 + 64) = 2048` for `grow64`, and
  `16 * sum_s(s + (s as u8)) = 455168` for `growmix`. Root `ops` is
  `2 * expected_free_count` (16 allocs + 16 frees = 32; 416 + 416 = 832).

## 4. Why the magazine cannot overflow (source proof)

Source citations are from this worktree:

1. `TCACHE_CAP = 16` (`crates/core/sefer-registry/src/registry/heap_core/state/tcache.rs:65`);
   `REFILL_BYTE_BUDGET = 64 * 1024` (`:118`);
   `refill_n_for_class(block_size) = clamp(REFILL_BYTE_BUDGET / block_size, 1, TCACHE_CAP)`
   (`:136`). For every targeted class `block_size <= 4096`,
   `65536 / block_size >= 16`, so the clamp returns **16**.
2. `FREE_PARK_CAP[c] = refill_n_for_class(SizeClasses::block_size(c))` (`tcache.rs:185`),
   so every targeted class has `FREE_PARK_CAP[c] == 16 == TCACHE_CAP`.
3. The allocation refill tail sets `count = n - 1` after popping the issued
   block (`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:77,84-85`).
   In a fresh judge process, each targeted class starts with an empty magazine;
   after its first refill (`n = 16`) and pop the count is 15, and the next 15
   allocations of that class each pop one slot, so after **exactly 16
   allocations of the class the count is 0**. The interleaving of classes in
   `growmix` does not couple the per-class counts.
4. On the free path the fast lane checks
   `cnt >= FREE_PARK_CAP[c]` before the push
   (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:90`;
   the generic path has the same condition at
   `dealloc_own_base.rs:558-559`). Freeing the 16 blocks of a class sees the
   successive pre-push counts `0, 1, ..., 15`; every one satisfies
   `cnt < 16`, so every free takes the fast push and increments the count to at
   most 16. No free ever sees `cnt >= FREE_PARK_CAP[c]`; therefore
   `free_magazine_park` (`dealloc_own_base.rs:630`), `free_magazine_full_fast`
   (`:700`) and the magazine overflow half-flush (`:709`, `flush_class_internal`)
   are never called, and the ablation intercept sites (`divert` /
   `record_real_flush`) are never reached.
5. After the bounded allocation batch (and the growmix shuffle) and BEFORE the
   marker, the judge confirms through existing read-only `dbg` accessors that
   this thread's own Sefer heap has an EMPTY magazine for every targeted
   class: `sefer_alloc::global::tls_heap::current_for_trim()` resolves the
   already-bound `HeapCore`, then `HeapCore::dbg_class_for(layout)` and
   `HeapCore::dbg_tcache_count(class)` read each class count and fail closed
   unless it is 0. No new observer, atomic or counter is introduced.
   Consequently a real flush and a diverted flush are both structurally
   impossible inside this window. The judge **also** captures the existing
   per-window flush-ablation diagnostic around the marker: `window_begin`
   strictly before `t0`, the read-only raw counter snapshot (`window_state`)
   after the marker free loop and `ops_after` but BEFORE `t0.elapsed()`, and
   the window close (`window_end`) plus strict validation strictly after
   elapsed. It fails closed unless `real_flush_calls == 0`,
   `real_flush_blocks == 0`, `diverted_calls == 0`, `diverted_blocks == 0`
   and `flush_events == 0`. The snapshot is diagnostic work included in the
   Sefer `free_window_ns` timer (not a bare-free-calls timer); `mi`/`sys`
   never read the Sefer counters and publish `p448_oracle: null`.

The oracle uses existing read-only `dbg` hooks only:
`SeferAlloc::dbg_flush_ablation_diag_window_begin/_state/_end`
(`src/global/exact_object/flush_ablate_diag.rs:110,120,129`) backed by
`crates/core/sefer-registry/src/registry/heap_core/diag/flush_ablate.rs:473,494,509`.
The pre-marker magazine-empty confirmation uses only existing read-only access:
`sefer_alloc::global::tls_heap::current_for_trim()` plus
`HeapCore::dbg_class_for` / `HeapCore::dbg_tcache_count`
(`crates/core/sefer-registry/src/registry/heap_core/diag/queries.rs:384,453`).
No new hook, observer, atomic, write or `src/`/`crates/` edit was needed.

## 5. Output schema (strict, fail-closed)

Every active record carries:

- root marker `"p448_diagnostic_only": true` (exact boolean true on every
  arm; presence with any other value fails closed in the reducer);
- root `"p448_no_flush"`: object with EXACT keys
  `{mode, scenario, exact_object_proto, free_window_ns, full_round_outer_ns,
  oracle_overhead_subtracted_ns, full_round_ns, ops_in_window, free_count,
  expected_free_count}`:
  - `mode` == `"bounded_free_only_no_flush"`;
  - `scenario` == root scenario (`grow64`/`growmix`);
  - `exact_object_proto` == boolean `false` (route identity; the build rejects
    the feature and the reducer requires the exact false value, so a
    valid-looking fake record with `true` or a missing key is rejected);
  - `full_round_outer_ns` is the raw same-run outer `wall_ns` (fill +
    shuffle + free window) positive integer ns; `free_window_ns` and
    `full_round_ns` are positive integer ns with
    `free_window_ns <= full_round_ns` (a full-round underflow fails closed);
  - `oracle_overhead_subtracted_ns` is a nonnegative integer for Sefer and
    JSON `null` for `mi`/`sys`. For Sefer it must be strictly less than the
    adjusted `full_round_ns`, and `full_round_outer_ns -
    oracle_overhead_subtracted_ns == full_round_ns` (exact arithmetic). For
    `mi`/`sys` `full_round_ns == full_round_outer_ns`. This makes the
    one-sided adjustment auditable: the subtracted overhead is ONLY the
    separately measured pre-marker empty-magazine observer check plus
    pre/post window oracle bookkeeping (`oracle_begin` before `t0` and
    `oracle_end` close after elapsed), all sit inside the outer timer; the
    per-window counter snapshot captured inside the free-window interval is
    NOT subtracted (it is additional Sefer-only diagnostic work included in
    `free_window_ns`), and marker/free time or unrelated work is not
    subtracted;
  - `free_window_ns` is the timed window from `t0 = Instant::now()` through
    the marker free loop, the `ops_after` snapshot and (Sefer only) the
    read-only per-window counter snapshot to `t0.elapsed()` as the last
    action inside the window; it therefore includes that Sefer-only snapshot
    diagnostic work and is not a timer of bare free calls only;
  - `ops_in_window` is a nonnegative integer equal to the executed `run.ops`
    delta across the marker (not the source vector length) and exactly equal
    to the independent expected free count formula (16 for `grow64`, 416 for
    `growmix`); `free_count` uses this delta, equals `ops_in_window`, equals
    `expected_free_count`, and root `ops` remains `2 * expected_free_count`;
- root `"p448_oracle"`: required on every arm:
  - **Sefer:** object with EXACT keys
    `{applicable, counter_scope, real_flush_calls, real_flush_blocks,
    diverted_calls, diverted_blocks, flush_events, free_count,
    expected_free_count}`: `applicable == true`,
    `counter_scope == "per_marker_window"`, all five flush/divert counters
    exactly `0`, and both counts equal the root expected free count;
  - **`mi`/`sys`:** explicit JSON `null` (not applicable, never fabricated
    zeros). The key itself is mandatory on every arm: a missing
    `p448_oracle` key fails closed.

The judge itself exits 2 before printing JSON on any oracle/count/duration
violation. The reducer re-derives all of this from raw JSON and rejects any
deviation. While the mode is active the P428 diagnostic fragments
(`free_interval_counters`, `flush_ablation`, `phase_deltas`) are suppressed,
the P389 phase diagnostic is not armed at all (no baseline or `window_end`
getrusage boundary read), and the P371 slow-path activation oracle is skipped
(the bounded batch has no P371 refill/discovery population); ordinary mode-off
runs keep their original path. The ordinary timing driver
`scripts/g1_wild_judge.mjs` fails closed on the `WJ_P448_NO_FLUSH_DIAG` env and
on any record carrying `p448_diagnostic_only`, `p448_no_flush` or
`p448_oracle` (the P496 root-marker precedent).

## 6. Measurements, statistics, and the EXACT preregistered rule

Per scenario job on ONE host, never pooled:

- **Records:** matrix `scenario ∈ {growmix, grow64}`, one job per scenario;
  `arm ∈ {sefer, mi, sys}`; 20 reps per arm; seed `1001` in every call;
  scale `1`. Records are written as
  `rec_p448_<scenario>_<arm>_rep<N>.json` with injected root keys `slot_arm`
  (`== arm`) and `rep` (`1..20`). The invocation order is recorded in
  `p448_win_order.txt` as one complete cyclic rotation line per rep:
  `rep arm1 arm2 arm3`, expected `arms[(rep - 1 + k) % 3]`,
  `arms = (sefer, mi, sys)`. The reducer rejects missing/extra/duplicate
  records and any journal token/arity/order deviation (including swapped arm
  order).
- **Workload identity:** every rep's three records must agree on `checksum`,
  `ops` and `free_count`; root `seed == 1001`, root `scale == 1`; exact
  expected checksum and ops (section 3) are required. Sefer must satisfy the
  zero-flush/zero-divert/expected-count oracle; `mi`/`sys` must carry
  `p448_oracle: null`.
- **Primary metric (free-window axis):** paired per-rep ratio
  `free_window_ns(sefer) / free_window_ns(mi)` for each scenario, geometric
  mean, two-sided Student t 95% CI on the log ratios with
  `df = 19` (`tcrit` computed from scratch). The parity reference is
  **1.10** (unitless), the same reference used by the prior free-window
  diagnostics: lower CI bound > 1.10, CI crossing 1.10, upper CI <= 1.10.
- **Second axis (CLAUDE dual-axis rule):** the SAME-RUN full-round time
  `full_round_ns` (same-run outer wall_ns published raw as
  `full_round_outer_ns`, adjusted ONCE ONLY for Sefer: for Sefer,
  `full_round_ns = full_round_outer_ns - oracle_overhead_subtracted_ns`,
  where the subtracted overhead is precisely the measured pre-marker
  empty-magazine observer check plus pre/post window oracle bookkeeping
  (`oracle_begin` before the timer and the `oracle_end` close after elapsed);
  for `mi`/`sys`, `oracle_overhead_subtracted_ns` is JSON `null` and
  `full_round_ns == full_round_outer_ns` with no subtraction. The per-window
  counter snapshot captured inside the timed free window is NOT subtracted; it
  is additional Sefer-only diagnostic work included in `free_window_ns`.
  Marker/free time and unrelated work are not subtracted; it still includes
  the fill, the growmix shuffle and the free window) is reported with its own
  paired `sefer/mi` ratios, geometric mean and 95% CI; the reducer validates
  the exact arithmetic and positivity/sub-full bounds and its Results table
  shows `oracle_overhead_subtracted_ns` (Sefer value, `mi`/`sys` null). No
  threshold
  is attached to the full-round axis here, but it is always reported beside
  the free-window axis; any material gap between the two axes must be
  explained, and the free-window figure must never be presented as the
  full-round effect.
- **Descriptive families (no threshold):** `sefer/sys` and `mi/sys` pairs on
  both `free_window_ns` and `full_round_ns` for each scenario; per-rep values
  printed with numerator and denominator and explicit units (ns for time,
  UNITLESS for ratios).
- **EXACT preregistered decision rule (free-window axis, Sefer/mi ONLY, per
  scenario per host):**
  - valid records (all oracles above hold) AND **lower 95% CI bound > 1.10**
    → **INSUFFICIENT**: even with zero in-window flush/divert, the bounded
    free-only window does not reach parity with mimalloc (>10% residual on
    the free-window axis);
  - **CI crosses 1.10** → **UNKNOWN** (measurements kept, not discarded);
  - **upper 95% CI bound <= 1.10** → **PARITY IN THE BOUNDED NO-FLUSH WINDOW
    ONLY**: this is not a product win, not full-scenario parity, and says
    nothing about flush-dominated workloads.
- **Offline Callgrind per-function Ir (P433 style):** the slot also records
  Callgrind profiles for the two markers (sefer/mi, rep1/rep2) at scale 1;
  the offline generator `docs/perf/p448/p448_callgrind_function_table.py`
  reads them, runs the marker-window containment/accounting oracle, asserts
  the per-free denominator (explicit calls to
  `<g1_wild_judge::enabled::run::Run>::free` under the marker) equals the
  expected free count, and renders self Ir, incoming calls, share and Ir/free
  by object/function. **Ir is an instruction count, not time**; the table is
  informational and carries no threshold.

## 7. Stop / refutation conditions

- If the free-window Sefer/mi rule lands in **INSUFFICIENT**, the hypothesis
  that the magazine flush route explains the residual inside this bounded
  free-only window is refuted for this window; no product change follows.
- If the rule lands in **PARITY IN THE BOUNDED NO-FLUSH WINDOW ONLY**, the
  conclusion is limited to this bounded free-only window; a full-scenario
  claim would require a separate preregistered protocol.
- If the CI is **UNKNOWN**, no verdict is claimed.
- Any oracle/schema/rotation/order/count failure rejects the data set before a
  verdict (fail closed), never as UNKNOWN.

## 8. Non-goals / what is not established

- No allocator source, hook, atomic, layout, default or production `.text`
  change; no new `dbg_*` surface; no #436/P496 file edit or observer reuse.
- No product claim, no default change, no full-scenario parity claim.
- No per-function nanosecond attribution from Callgrind (`Ir` only).
- No cross-host or cross-job pooling; one host per scenario job.
- No slot dispatch in this task: `docs/perf/p448/p448_slot.yml` is a
  docs-tree `workflow_dispatch`-only draft, intentionally NOT under
  `.github/workflows`; it must not be dispatched by task #448. An owner may
  later copy it to a one-shot branch and dispatch manually (never merge),
  with globally unique artifact names that include the scenario, matrix and
  run id/attempt.

## 9. Files and verification entry points

- `docs/perf/P448_SMALL_FREE_NO_FLUSH_DESIGN.md` (this preregistration)
- `examples/g1_wild_judge/p448_no_flush.rs` + minimal `enabled.rs` wiring
- `docs/perf/p448/p448_slot.yml` (manual-only draft, not dispatched)
- `docs/perf/p448/p448_slot_tools.py` (`--selftest` synthetic fixtures and
  negative controls)
- `docs/perf/p448/p448_callgrind_function_table.py` (offline P433-style
  per-function Ir table)
- `docs/perf/P448_SMALL_FREE_NO_FLUSH_RESULTS.md` (empty generated table)
- `docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md` (empty
  P433-style generated block)
- `scripts/g1_wild_judge.mjs` (ordinary timing driver rejects the P448 marker)

Re-verify the offline table block byte-exactly with
`python -B -I docs/perf/p448/p448_callgrind_function_table.py --check-report docs/perf/P448_SMALL_FREE_NO_FLUSH_CALLGRIND_FUNCTION_TABLE.md`.
