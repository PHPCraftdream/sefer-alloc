# sefer-alloc fuzz targets

libFuzzer harnesses for `sefer-alloc` — Phase 5 hardening. Five structure-aware
targets, from the lowest layer to the flagship face:

| Target | Under test | Layer / features | Covers |
|---|---|---|---|
| `region_ops` | `Region<u64>` | default (single-threaded core) | slotmap membrane invariants I1–I5 |
| `global_alloc_ops` | `AllocCore` | `alloc-core` | segment substrate M1–M4; align corridor `1 .. <SEGMENT` (2^0..2^21) exercising the #130-hardened `align_up` / `alloc_large` large-align math |
| `heap_core_ops` | `SeferAlloc` (`GlobalAlloc` face) | `production` | the **fastbin magazine** (tcache) fill / flush / refill + M2 oracles over mixed small size-classes; same M1–M4 + zeroed/realloc invariants |
| `safe_global_alloc_ops` | `SeferAlloc` installed as `#[global_allocator]` | `production` | safe std collections and cross-thread moves; content of every block is verified |
| `large_realloc_ops` | `SeferAlloc` installed as `#[global_allocator]` | `production` | `alloc` / `alloc_zeroed` / `realloc` and foreign frees up to 12 MiB |

These are **CI / Linux-only**: libFuzzer requires the nightly toolchain and does
not run on Windows. The main `cargo build` / `cargo test` in the repository root
are completely unaffected by this crate (it is its own workspace root). The
targets are BUILD-checked per-push by the `fuzz-build` CI job; the CPU-hour
running campaigns are scheduled/manual, not per-PR.
One target on demand, for a chosen time and any ref (mutant evidence): `gh workflow run fuzz-target.yml --ref <branch> -f target=<name> -f seconds=<n>` (`.github/workflows/fuzz-target.yml`; the workflow file must exist on the default branch).

## The target: `region_ops`

Interprets the fuzz input as a bounded sequence of ops (`insert` / `get` /
`remove` / `get_mut` / `clear`) against a `Region<u64>`, checked against the
**same reference-model invariants** as [`tests/differential.rs`](../tests/differential.rs)
(I1–I5 from [`docs/INVARIANTS.md`](../docs/INVARIANTS.md)):

- **I1** a fresh handle resolves to its value until removed.
- **I2** a removed handle is `None` for roughly `2^31` reuse cycles of that slot;
  a second remove is a no-op.
- **I3** a stale handle (slot reused) does not resolve to a live value for roughly
  `2^31` reuse cycles of that slot. After wrap it may alias a later value.
- **I4** `len()` tracks the live count exactly.
- **I5** drop-once — at run end, `drops == inserts` (no double-free, no leak).

`arbitrary::Arbitrary` derives a structured op stream from the raw fuzzer bytes
(structure-aware feedback), and the run length is capped at 4096 ops so a single
input cannot OOM the fuzzer. Any invariant violation panics, which libFuzzer
reports as a finding.

## The target: `global_alloc_ops`

Fuzzes the Phase 8–11 allocator descent. Interprets the input as a bounded
stream of `alloc` / `alloc_zeroed` / `dealloc` / `realloc` ops of random sizes
(1 B .. ~2 MiB, spanning the small free-list classes and the large
dedicated-segment path) and random power-of-two alignments (`1 .. 2 MiB`, i.e.
`2^0 .. 2^21` — up to but NOT including `SEGMENT = 4 MiB`; alignments above 4096
route to `alloc_large`, exercising the #130-hardened over-reserve/trim large-align
arithmetic, while `align >= SEGMENT` is the rejected corridor covered by unit
tests) against
[`sefer_alloc::AllocCore`](../crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mod.rs) — the single-threaded
segment substrate the `SeferAlloc` / `GlobalAlloc` face is built on. It checks
the **M-invariants** from [`docs/INVARIANTS.md`](../docs/INVARIANTS.md):

- **M1** every returned pointer is non-null, aligned, and writable for its size
  (pattern write + read-back).
- **M2** double-free / use-after-free never corrupts the allocator (a second
  `dealloc` is a no-op).
- **M3** two live allocations never share a byte (overlap check + per-block fill
  so contamination is detected at run end).
- **M4** the chosen size class always satisfies the requested size and align.
- `alloc_zeroed` returns all-zero memory; `realloc` preserves the
  `min(old, new)` prefix.

It targets `AllocCore` (owned, single-threaded, drops cleanly per input) rather
than the installed `SeferAlloc` `#[global_allocator]`: routing libFuzzer's own
harness allocations through the process-wide allocator is out of scope for
op-stream invariant fuzzing (the installed path is proven separately by
`tests/global_alloc_installed.rs` and `examples/tokio_burn_in.rs`). The
cross-thread
ordering path is covered instead by the TSan + aarch64 CI gates and the loom
harnesses. The run length is capped at 2048 ops; any invariant violation panics
and is reported as a finding.

## The target: `heap_core_ops`

Fuzzes the **fastbin magazine** (tcache) path — the 0.3.0 churn hot path that
`global_alloc_ops` does NOT reach (`AllocCore` sits *below* the magazine). It
drives [`sefer_alloc::SeferAlloc`](../src/global/sefer_alloc/mod.rs), the flagship
`production` `GlobalAlloc` face, with a bounded stream of `alloc` /
`alloc_zeroed` / `dealloc` / `realloc` ops of MIXED SMALL size-classes
(1 B .. 8 KiB, so allocations stay on the magazine-managed classes) and small
power-of-two alignments (1 .. 4096, keeping routing on the magazine rather than
the large path). The magazine's fill / flush / refill machinery and its M2
oracles get random coverage this way.

`SeferAlloc`'s `GlobalAlloc` methods are called **directly** — it is NOT
installed as the process `#[global_allocator]`, so the harness's own allocations
still flow through the system allocator; a fuzz input maps to a clean owned op
stream against one thread's magazine + heap. It checks the same **M-invariants**
as `global_alloc_ops` (M1 validity, M2 no double-free, M3 no overlap, M4
size/align fidelity, `alloc_zeroed` all-zero, `realloc` prefix preserved).
Single-threaded on purpose: the cross-thread ordering path is covered by the
TSan + aarch64 CI gates and the loom harnesses. Run length capped at 2048 ops.

## Prerequisites

```sh
rustup toolchain install nightly
cargo +nightly install cargo-fuzz
```

## Running

From this `fuzz/` directory:

```sh
# Quick smoke run (pick a target: region_ops / global_alloc_ops / heap_core_ops).
cargo +nightly fuzz run region_ops
cargo +nightly fuzz run global_alloc_ops
cargo +nightly fuzz run heap_core_ops

# Build ALL targets without running (what the `fuzz-build` CI job does).
cargo +nightly fuzz build

# Long overnight run (wall-clock bounded, libFuzzer picks the time budget).
cargo +nightly fuzz run region_ops -- -max_total_time=3600

# Reproduce / minimize a crash from a saved artifact.
cargo +nightly fuzz run region_ops -- artifact.bin
cargo +nightly fuzz tmin region_ops -- artifact.bin
```

Corpora and crash artifacts are written under `fuzz/artifacts/region_ops/` and
`fuzz/corpus/region_ops/`.

## LeakSanitizer: registry route metadata

The weekly `fuzz-run` job enables symbolization job-wide for all targets, and applies
[`lsan.supp`](lsan.supp) to **`heap_core_ops` and `safe_global_alloc_ops`**. Leak
detection and exit-time checks remain enabled. The suppression `*ensure_capacity*`
matches the specific method. The namespace-qualified pattern
`route_slots::RouteSlots*::ensure_capacity` originally shipped here did NOT
match under CI: scheduled run 38260710015 (2026-10-12, job 114850160710)
symbolized the allocation frame's function as the bare, namespace-free
`ensure_capacity` (`route_slots.rs:70:37`), so the qualified regex missed it and
the job still went red on the documented process-lifetime array. Wildcards on
both ends match the bare and qualified renderings; `ensure_capacity` is unique
to this call site in the tree. The actual addr2line frame remains evidence:
`<sefer_alloc::alloc_core::segment::segment_table::route_slots::RouteSlots>::ensure_capacity`.

Lifecycle: [`RouteSlots::ensure_capacity` and `Drop`](../crates/core/sefer-segment/src/segment/segment_table/impl_group/routing/route_slots.rs)
allocate the array through `System`, free the previous array on growth, and free
the final array on drop. [`SegmentTable::attach_owner`](../crates/core/sefer-segment/src/segment/segment_table/impl_group/segment_table_impl.rs)
retains an existing routes array rather than replacing it on reattachment.
[`AllocCore`'s lifecycle documentation](../crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/lifecycle.rs)
explains that registry heaps retain their cores for process lifetime;
[`registry bootstrap`](../crates/core/sefer-registry/src/registry/bootstrap/mod.rs) uses mmap-backed chunks
on Unix. The working explanation is that LSan cannot see the retained array's
root in that mmap memory. **This root-visibility diagnosis remains a hypothesis**:
the local observation establishes the allocation site, not LSan's root traversal.

**Leaf chunks (second site, `*next_leaf_slot$`).** The weekly run of 2026-11-30 (run `46479759936`, commit `81832d47`,
`heap_core_ops`) reported 16384 B in 4 allocations of 4096 B, all allocated through `System` by
`ClassLeaves::next_leaf_slot` (`crates/core/sefer-segment/src/segment/remote_bitmap/sidecar_bitmap/leaf_classes.rs`): chunks 0 to 3
of a segment's class-code table (chunks from index 4 on come from the leaf pool's mmap slabs, which LSan does not track). The last green
weekly run (2026-11-23, commit `784b40f9`) predates #223, which moved the `SmallSidecar` that holds the chunk pointers into an
OS-zeroed span; since then the only roots of these System chunks are in mmap memory, the same root-visibility limit as the route array
above. The chunks are returned by `ClassLeaves::free_chunks` when the table is dropped, and a registry heap keeps its cores for the
process lifetime, so the exit-time state still holds them. `lsan.supp` therefore names this allocation frame and nothing else.
**This is a diagnosis from the allocation site and the history, not a replay**, and the report does not identify a table (four chunks of
several tables would give the same total): it is consistent with one retained table that promoted at least 49 leaves. The suppression also
hides a genuine leak from this site, and a green suppressed run cannot tell the two apart. What backs it: an independent read of the
unlink, recycle, drop and failure paths found no table that is forgotten and no chunk pointer that is overwritten, and
`tests/r6_b4_class_leaves_drop_frees_promoted_leaves.rs` asserts that the last pin's drop frees every System chunk, including the fourth
(49 promotions). The decisive check, not yet run, is a replay of a deterministic `heap_core_ops` workload with the suppression off that
matches the reported addresses against the chunk slots of the live sidecars, and a second arm that registers only those sidecar ranges as
LSan roots and requires the reports to disappear. If a later weekly run reports a leaf chunk outside this site, or the chunk allocation
and free counters of a test diverge, the suppression must be revisited. The job prints the suppression hit count and bytes.

Evidence: [solution research §2.B](../docs/reviews/2026-10-11-solution-research-ci-api02.md)
records scheduled run `37315754670`, job `111781954504`: exit-time 128 B / one
allocation, with an **unsymbolized** historical stack. A local WSL nightly
ASan/libFuzzer corpus-init replay subsequently reproduced 128 B / one allocation
at `route_slots.rs:48`, symbolized through `/usr/bin/addr2line`. The same binary
and three committed seeds passed with this suppression: audit output was
`count 1`, `bytes 128`. This does not symbolize or identify the historical binary.
A single-file seed replay passed without an exit-time report; it is not equivalent
to libFuzzer corpus-loop shutdown.

### Short, read-only corpus audit

Run from the repository root on Linux/WSL. Cargo-fuzz 0.13.2 rejects `--locked`;
for a locked local replay, build its existing harness directly (no target changes):

```sh
RUSTC_WRAPPER= CARGO_BUILD_JOBS=3 CARGO_TARGET_DIR=/tmp/r19-ci-fuzz-target \
CARGO_PROFILE_RELEASE_DEBUG=2 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=1 \
RUSTFLAGS='--cfg fuzzing -C debuginfo=2 -Zsanitizer=address -C llvm-args=-sanitizer-coverage-level=4 -C llvm-args=-sanitizer-coverage-inline-8bit-counters -C llvm-args=-sanitizer-coverage-pc-table -C llvm-args=-sanitizer-coverage-trace-compares' \
cargo +nightly build --locked --release --manifest-path fuzz/Cargo.toml \
  --bin heap_core_ops --target x86_64-unknown-linux-gnu

# Prefer an executable llvm-symbolizer; addr2line was verified locally.
export ASAN_SYMBOLIZER_PATH=/usr/bin/addr2line
export ASAN_OPTIONS=symbolize=1:allow_addr2line=1
bin=/tmp/r19-ci-fuzz-target/x86_64-unknown-linux-gnu/release/heap_core_ops
# Without suppression: expect the exit-time report.
LSAN_OPTIONS=print_suppressions=1 "$bin" fuzz/corpus/heap_core_ops \
  -runs=1 -max_total_time=5 -timeout=5 -artifact_prefix=/tmp/r19-ci-fuzz-target/
# With suppression: audit its count and bytes, not just exit status.
LSAN_OPTIONS="suppressions=$PWD/fuzz/lsan.supp:print_suppressions=1" \
  "$bin" fuzz/corpus/heap_core_ops \
  -runs=1 -max_total_time=5 -timeout=5 -artifact_prefix=/tmp/r19-ci-fuzz-target/
```

`-runs=1` stops after corpus initialization (observed: five runs for three seeds),
without mutation or new corpus entries. This is a shutdown replay, **not a coverage
campaign**; the direct build emitted a no-interesting-inputs/coverage warning.
CI first checks the rustup LLVM tools path, then executable system/versioned
llvm-symbolizers, finally addr2line; missing tools fail setup rather than silently
losing symbols. Some llvm-tools-preview distributions omit llvm-symbolizer.

The suppression can hide genuine leaks of arrays allocated at this same site,
including a missing free on growth. The single-test integration target
[`route_slots_bounded_per_slot`](../tests/route_slots_bounded_per_slot.rs) uses
`bench-internals` cumulative RouteSlots array/byte alloc/free totals at quiescent
checkpoints: real registry claims grow past eight routes, reuse the same observed
slot without any new array allocation, and retain one bounded array after each
completed operation. During growth, the old and fresh arrays transiently coexist
(two arrays); the retained bound applies at completed-operation checkpoints, not
to this transient peak. An owned
routed core checks final drop returns its array/bytes to zero. A real SegmentTable
address-only registration fixture additionally checks growth through MAX_SEGMENTS,
repeated attachment rejection, full-table rejection, and final array drop without
reserving thousands of physical Large spans. Requested System bytes are not RSS;
the observers are not coherent concurrent snapshots. Run `cargo test --locked
--features "production internals bench-internals" --test route_slots_bounded_per_slot`.
Reconsider/remove the suppression when registry teardown changes, or when audit
count/bytes unexpectedly grow.
Disabling leak detection is an emergency fallback only, **not configured here**.

## Status

This target is part of Phase 5's hardening gate (see
[`docs/PLAN.md`](../docs/PLAN.md)). It must run clean for a release; the heavy
CPU-hour fuzzing campaigns live here, not in the everyday dev loop.
