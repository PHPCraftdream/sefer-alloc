# P504 — Compact small-segment prefix: design, measurement slot and reducer

Status: **design + implementation + prepared slot; NOT measured, NOT dispatched.**
Task: #444. Source report: external #443/P503 (`p503_final.txt`).
Runtime default: **unchanged**; the feature is OFF by default and not in `production`. The actual compact layout is opt-in; no claim is made that the default production machine code is unchanged. The relevant feature-off zero-cost comparison is outside this change and must be established by the strict ghost-zero-cost CI gate (normalized .text and Ir), not inferred from the suffix.

## Review-requested commit A/B split

The change is intentionally separable into two commits. **A is solely the `dealloc.rs` import-cfg narrowing under unchanged full geometry; B is the opt-in compact-prefix feature and all of its StateByte-related behavior changes and validation/measurement machinery.** A retains the original StateByte footprint (262144 bytes; 264 KiB payload start). The split boundary follows the actual diff: A changes only which configurations import `SegLayout`/`SegmentKind`; this cfg-only import cleanup is not behavior and does not change any StateByte deallocation reader, access, or layout behavior.

- **A — `dealloc.rs` import cfg narrowing (unchanged full geometry: 262144-byte StateByte region; 264 KiB payload start):** in `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/dealloc.rs`, narrow the `SegLayout`/`SegmentKind` import from including `alloc-segment-directory` to only `misuse-checks` or `debug_assertions`, matching its uses. This is the sole A change: cfg-only import cleanup, not behavior. Despite not changing behavior, A still requires the same release-probe comparisons documented in § proof: exact base→A and base→A+B comparisons.
- **B — compact-prefix feature and full supporting change:** explicitly comprises feature declaration/forwarding/wiring (`Cargo.toml` and owning crate manifests); the effective feature predicate; all StateByte read/write behavior changes, including decommit clear-range behavior and diagnostics; geometry/layout assertions; geometry-dependent initialization/reserve behavior; tests and capacity support; judge diagnostic/configuration changes (compact on/off/fallback); measurement slot workflow, reducer/judge wiring; and this design/measurement documentation. These feature-gated and supporting changes belong to B unless an actual diff establishes otherwise. B alone is the change that can move the payload start from 264 KiB to 8 KiB.

This split matters to the ghost-zero-cost proof. Any such proof must use the same release production probe and make exact comparisons for **base→A** and **base→A+B**; the latter is required to establish the whole A+B change, not merely an A-prefix or B-suffix claim. No ghost script was run for this task (prohibited by the task constraints), so neither comparison has been run or is claimed as established. The admitted-runtime-prefix policy in `scripts/ghost_zero_cost.mjs` around line 445 can scope a proof to a suffix, but that cannot substitute for the required whole-range base→A+B comparison.

The lifecycle sentinel in `tests/p504_compact_prefix_on.rs` is **not run locally; runs in CI**. It writes into the initial retained lazy chunk and detects the counterfactual old unconditional clear; it does not claim survival for decommitted pages.

## 1. What changes and why

The #443 report ranks the ordinary Small segment's owner `StateByte` region as
the largest structural memory article in `grow64` (~68.5 MiB of segment
geometry, 4.28 B per live 64 B block) and second in `growmix` (~77.75 MiB).
The region is 256 KiB per 4 MiB segment (`SEGMENT / MIN_BLOCK`), so the payload
starts at 264 KiB even in a build whose release path writes **no** StateByte at
all (writes are `cfg`-elided without `misuse-checks`/`debug_assertions`).

The lever is therefore geometric, not a protocol change: in a build that
provably never reads or writes the byte, omit the region from the layout.

- default (feature off): `state_byte_off = 5512`, `FOOTPRINT = 262144`,
  `small_meta_end = 270336` (264 KiB).
- compact (`compact-segment-prefix` on): `state_byte_off = 5512` (zero-length
  region), `FOOTPRINT = 0`, `small_meta_end = align_up(4096 + 1024 + 2*196,
  4096) = 8192` (8 KiB), pinned by a compile-time assert that also ties
  `FOOTPRINT == 0` to the 8 KiB payload start (and the default 264 KiB start to
  the nonzero footprint).

No alloc/free branch, free-list protocol, sidecar contract, magazine, pool or
Large path changes. `allocate`/`free` keep their instruction path; only the
`bump` start (and therefore the number of segments) moves; production machine code is expected unchanged; to be verified by the ghost-zero-cost CI job (normalized .text and Ir) (the feature is off by default and not in `production`).

## 2. A real Cargo feature, off by default

`compact-segment-prefix` is declared in the root `Cargo.toml` and forwarded to
every owning crate that evaluates the layout:

```text
root       compact-segment-prefix = ["alloc-core",
             "sefer-segment?/compact-segment-prefix",
             "sefer-alloc-core?/compact-segment-prefix",
             "sefer-registry?/compact-segment-prefix"]
segment    compact-segment-prefix = []
alloc-core compact-segment-prefix = ["alloc-core",
             "sefer-segment/compact-segment-prefix"]
registry   compact-segment-prefix = ["alloc-core",
             "sefer-alloc-core?/compact-segment-prefix"]
```

It is **not** part of `production`. The feature is accepted in every profile,
but the compact geometry is **effective only** when the feature is present AND
none of the StateByte-reading exclusions is present:

| configuration | effect when the feature is requested |
|---|---|
| `misuse-checks` | fallback: original 264 KiB StateByte layout (guards compare the byte) |
| `hardened` | fallback: implies `misuse-checks`; node validation reads the byte |
| `debug_assertions` | fallback: debug `debug_assert!` reads the byte |
| `miri` | fallback: debug assertions on; aperture not zero-guaranteed |
| `kani` | fallback: proof harness must model the original geometry |

There is no `compile_error!` for these combinations. `sefer-segment` owns the
single source of truth: `StateByte::EFFECTIVE_COMPACT` is
`cfg!(all(feature = "compact-segment-prefix", not(any(misuse-checks, hardened,
debug_assertions, miri, kani))))` and `StateByte::FOOTPRINT` is 0 exactly when
it is true (otherwise `SEGMENT / MIN_BLOCK`). Geometry (`Layout::small_meta_end`)
and every state-byte presence/clear/read decision in `sefer-alloc-core` and the
judge derive from `StateByte::FOOTPRINT` (core branches on
`StateByte::FOOTPRINT != 0` at runtime instead of a local crate feature cfg),
so enabling the feature graph on `sefer-segment` alone can never make the
geometry compact while core still clears or reads the old StateByte range. This
keeps the required CI rows green: normal dev profile, `--all-features` (which
combines `misuse-checks`/`hardened`) and the `cargo hack --feature-powerset`
singleton all compile on the fallback. The **actual** compact layout is
release-only:
`cargo build --release --features "production internals,compact-segment-prefix"`.

## 3. Dependent paths and their handling

- **Layout**: `StateByte::FOOTPRINT` is 0 under the effective feature;
  `owner_metadata_end`, `small_meta_end`, `primordial_registry_off` (which
  starts at `small_meta_end`) and `state_byte_off` derive from it. The header,
  page map and both bin tables keep their offsets. A `const _` assert pins
  0 / 8192 (compact) and `SEGMENT / MIN_BLOCK` (default).
- **Bitmap / live-tag**: `LiveTag` is `class + 1` and layout-independent; the
  sidecar begins its scans at `SMALL_PAYLOAD_START_WORD`, now 512 instead of
  16896 — the payload genuinely starts there, so those words are valid.
- **Reserve/bootstrap**: metadata init is offset-driven. Fresh normal
  effective compact builds (release, with no `misuse-checks`, `hardened`,
  debug assertions, Miri or Kani) do not compile the Miri-only explicit
  StateByte zero-init. An incompatible Miri build instead keeps the full
  StateByte layout, and its explicit init zeroes that full default
  `FOOTPRINT` region. The comments that quote 270336 are marked as
  default-layout values.
- **Decommit/recommit/page size**: `small_decommit_start` rounds the (smaller)
  tight end to the runtime page; `lazy_initial_commit` and the retained
  frontier follow. The decommit reset's **state-byte range clear is gated by
  `StateByte::FOOTPRINT != 0`** (the same single source used by geometry, not a
  local crate cfg), so it is skipped in the effective compact layout and the
  original expressions/constants run unchanged in the default layout. Without
  that gate it would zero payload at `state_byte_off()` for
  `bump/16 - payload_start/16` bytes. On a >4 KiB-page host the first real
  page still contains metadata + the first payload bytes; that is a
  granularity cost, not a safety issue.
- **Diagnostics/debug hooks**: `dbg_state_bytes_for` accepts only an empty
  slice; `dbg_is_free_for` returns `false` and `dbg_state_byte_state_for`
  returns `None` ("no record"); `StateByte::read`/`read_granule` answer 0
  instead of forming a payload pointer. The read-only
  `AllocCore::dbg_small_payload_start` (internals + bench-internals, pure
  associated geometry with no `&self` or construction) is used by the target
  tests and the judge oracle; judge builds without those gates derive the same
  geometry directly because the example's required-features do not include
  them.
- **Capacity/bump/recommit**: all derive from `small_meta_end()`; no hardcoded
  264 KiB remains in a live path (remaining literals are comments and
  default-layout test expectations).

## 4. Judge: two binaries, existing `sefer` arm (no arm/dispatch edits)

**Allocator layer under test:** the G1 judge calls the selected `SeferAlloc`
directly through its `GlobalAlloc` methods. It does **not** install it as
`#[global_allocator]` and does **not** measure downstream application
integration. No result or claim exists yet.

One binary cannot contain both layouts, so the A/B is two builds of the SAME
judge, both using the EXISTING `sefer` arm. `arm.rs` and `dispatch.rs` are
deliberately untouched (PR 534 / p496 / p497).

| group | binary | arm | `compact_prefix.binary_mode` |
|---|---|---|---|
| b | without the feature | `sefer` | `compact-off` |
| b2 (A/A on b) | without the feature | `sefer`, relabelled `sefer_b2` in the captured JSON | `compact-off` |
| on | with `compact-segment-prefix` (effective) | `sefer` | `compact-on` |
| fallback | feature requested but incompatible | `sefer` | `compact-fallback` |
| mi | either | `mi` | either |

`compact_prefix_diag::activate` reads the binary's ACTUAL payload start
(`SegmentLayout::SMALL_PAYLOAD_START_WORD × 256`) before the workload and
hard-fails (exit 2) unless it equals the effective layout: 8 KiB when the
feature is effective, 264 KiB otherwise. The telemetry also carries
`feature_enabled` and `effective_compact`, and a requested-but-incompatible
binary reports `binary_mode: compact-fallback` with the 264 KiB/262144-byte
full StateByte layout. Every record gains
`compact_prefix.{binary_mode, feature_enabled, effective_compact,
payload_start_bytes, expected_payload_start_bytes, state_byte_region_bytes,
seg_reserved_at_fill, thp}`. `seg_reserved_at_fill` is a first-call-wins snapshot of the process's
cumulative segment-reservation counter at the scenario's fill/peak boundary:
for `regrow` it is taken immediately after the first fill (the lifetime
`seg_reserved` also counts the second phase), and for the other scenarios it
is taken after the fill/free phase, where the cumulative counter has already
reached its peak. The existing judge already emits the other required per-arm
metrics: `seg_reserved`, `peak_rss`, `end_rss`, `anon_huge_peak`,
`anon_huge_end`, `thp_res`, `thp_hinted`, `thp_req_applies`. Each arm report
prints all of them, so the missing-metric gate is visible per hand.

## 5. Predeclared measurement plan (NOT dispatched)

One slot, manual `workflow_dispatch` only (`docs/perf/p504/p504_slot.yml`,
never referenced by `.github/`). One job per scenario; one host per job; jobs
never pooled. Each job builds the two binaries and runs, per rep, the four
groups above (10 paired reps by default). The per-rep order is a deterministic
cyclic rotation, not a fixed order:

```text
rep%4=0 -> b, b2, on, mi
rep%4=1 -> b2, on, mi, b
rep%4=2 -> on, mi, b, b2
rep%4=3 -> mi, b, b2, on
```

This balances first-position/order effects across the paired reps. `b2` always
uses the same baseline binary as `b` and differs only by the captured-JSON arm
label. **All arms and all repetitions use the fixed seed 10.** The #443
mixed/regrow segment counts are model outputs for that specific seed (P419
`rep=1`, `seed=10`), not a universal expectation over random size sequences.
This is therefore a fixed-workload repeated-process design: seed, checksum and
ops are identical across arms and repetitions; only process-level variance
repeats. A job's per-scenario cell is a valid cell verdict on its own; the
OVERALL `GO` is emitted only from a combined NDJSON containing all eight
scenarios (concatenate the per-job artifacts).

- **targets**: `grow64`, `growmix`, `regrow`;
- **controls**: `wild`, `phase`, `large`, `large_dense`, `grow1k`.

Each arm record must carry the activation fields and all cell metrics above;
the reducer rejects the cell (`INVALID`) when any is missing or inconsistent.

### 5.1 Predeclared criteria (constants in the reducer)

Only the user-stated rules are pass/fail. Any further criterion must be
supplied explicitly; the reducer invents no tolerance.

0. **C0 activation/metrics/workload (hard gate, every row).** b/b2:
   `compact-off`, 264 KiB, 262144-byte StateByte region; on: `compact-on`,
   8 KiB, 0-byte region. `ns_per_op`, `seg_reserved`, `peak_rss`, `end_rss`,
   `anon_huge_peak`, `anon_huge_end`, `thp_hinted` numeric;
   `thp_req_applies` boolean and `thp_res` numeric iff it is true (otherwise
   exactly null); `compact_prefix.thp` present with explicit boolean
   `applies` and numeric `after_segments`/`hinted_small_segments` iff true
   (otherwise explicit false + nulls). For every rep, `seed`, `ops` and
   `checksum` must be numeric, use the fixed `seed` 10, and be exactly equal
   across b/b2/on/mi **and across repetitions**, so no A/B claim can compare
   different work or a different mixed-size sequence. Missing/inconsistent ->
   `INVALID`.
1. **C1 segment-count oracle (targets only, fail-closed).** The #443 MODEL
   expectations are `grow64` b/on = 274/257, `growmix` = 311/292, `regrow`
   = 156/146, checked on `compact_prefix.seg_reserved_at_fill` for every b,
   b2 and on row (b2 is the same baseline build/arm, so it shares b's
   expectation). These are model expectations to verify in the slot, not
   measured facts; because every repetition uses the fixed seed 10, the same
   seed-specific count is applicable to every repetition. `regrow` uses the
   first-fill count. Controls have no #443
   expected count and their segment counts are diagnostic only. A mismatch
   or missing field -> `INVALID`.
2. **C2 time (every target and control cell).** Paired 95% upper bound of
   `on/b` on full-round `ns_per_op` <= 1.00. Failure -> `NO-GO`.
3. **C3 memory (every target and control cell).** NOT (`on/mi` peak-RSS
   median ratio > 1.10 AND `on - mi` median delta > 64 MiB), using unrounded
   median bytes. Failure -> `NO-GO`.
4. **A/A on b** (`b2/b`) is DIAGNOSTIC ONLY: printed, never a pass/fail
   tolerance. No +/-2% (or other invented) band is applied.
5. **EXACT REPETITIONS (hard gate, every hand/scenario).** Each scenario cell
   must contain EXACTLY 10 repetitions per hand (`b`, `b2`, `on`, `mi`), with
   rep ids exactly `0..9`. Any truncated, extra, missing-hand or mislabeled
   dataset -> `INVALID` (never `GO` or `INSUFFICIENT`).
6. **OVERALL**: `GO` only if all eight scenario artifacts are present, every
   cell has the exact 10 repetitions and passes C0/C1 and C2/C3. A required
   scenario artifact is missing -> `INSUFFICIENT`; C0/C1 or exact-repetition
   violation -> `INVALID`; a C2/C3 failure -> `NO-GO`. The prepared slot has a
   final `aggregate` job over all eight artifacts that fails on
   missing/`INVALID`/`INSUFFICIENT` and treats a measured `NO-GO` as a valid
   collected-data result (does not fail the slot). CLI exit codes are
   documented and distinct: `0` GO, `1` NO-GO (valid data), `2` INVALID,
   `3` INSUFFICIENT, `64` usage. No `GO` is claimed before a dispatched run;
   the default stays off.

## 6. Known limits

- Only the ordinary Small prefix is compact; the primordial segment's registry
  placement moves down with `small_meta_end`, which is intended but not
  separately measured.
- On hosts with >4 KiB pages the first real page cannot be decommitted
  separately from metadata (granularity, not correctness).
- The model from #443 predicts segment-count reductions (274->257, 311->292,
  156->146), not the RSS gain; the slot measures RSS and segments. The
  reducer treats those target counts as fail-closed model expectations; it
  has no expected control counts and does not invent any.
- No time claim is made: the change adds no branch to alloc/free, but the
  smaller prefix changes segment count and first-touch locality.
- **THP-coverage risk:** fewer/other segments can change which mappings receive
  THP, so compact-on may show lower `anon_huge_peak`/`anon_huge_end` or changed
  `thp_res`/`thp_hinted`/`compact_prefix.thp` coverage than the baseline. The
  slot collects those fields and the reducer validates their presence and
  internal consistency; they are evidence for assessing this risk, not an
  invented pass/fail threshold. A coverage decrease must be reported alongside
  the RSS/time results, not hidden or converted into a made-up rule.
