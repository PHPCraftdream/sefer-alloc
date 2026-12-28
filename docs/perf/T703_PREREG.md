# T703 first-owner-call ingress sweep — preregistration

Fixed before any run is collected or analyzed. Layers under test:
`AllocCore::process_ingress` (`find_segment/ingress_discovery.rs`) — the
owner half of the remote-free notification path — timed by
`examples/t703_ingress.rs`: ONE source, FIVE structurally separate
process binaries selected at compile time (a `#[global_allocator]`
static is fixed per process). Each process runs one full wave: a single
freer thread remotely frees exactly one wave through the installed
allocator, then the owner's FIRST allocating call takes the notified
slots (the ingress sweep) and 4096 consecutive owner allocations are
timed (the first call is sample 0 of that population). `longest_ns` may
fall on any of the 4096 samples, not only sample 0.

## Scope

- Grid per arm-sample: segments {4, 16, 64} x wave {dense, sparse} x
  position {first, last, none} x size {64, 1024} = 36 scenarios; 4096
  consecutive timed owner allocations per scenario (the sweep call is
  sample 0 of the population). SEGMENTS counts freed owner-heap Small
  segments (groups), never threads. Wave shapes: `dense` frees ALL
  blocks of each selected group; `sparse` frees `ceil(4096/SEGMENTS)`
  blocks per selected group at an even stride (injective). `size` is
  the requested block size (its class is the class the sweep looks
  for); decoy groups hold the different 256 B class, so a drained
  decoy slot never matches.
- Fill protocol (sefer arms): the owner is a FRESH thread whose first
  allocator traffic is the fill; no frees happen during the fill. Each
  class first SYNCHRONIZES on the first magazine refill by allocating
  until the process-wide reservation count increases (only this class is
  allocating then) — a refill MARKER
  only, NEVER membership — plus `REFILL_N - 1` further pops
  (`REFILL_N` is 16 under `production`, 64 under `production-fast`);
  those sync allocations are kept live and are not recorded as
  members. The fill then proceeds in COMPLETE `REFILL_N` batches (each
  leaves the magazine empty). The MAG refill fills its slots top-down
  while the issue order stays ascending, so top-first pops issue each
  carve run in ASCENDING address order as issued — a whole batch is
  never reversed. A mixed batch may return to a previous base, so
  membership is tracked by the ACTUAL aligned 4 MiB base of each
  block, grouped GLOBALLY in first-appearance (registration) order,
  revisits COALESCED, addresses never sorted. The FIRST (initial)
  base is skipped, as are mixed/partial bases; the next N FULL
  distinct bases are selected in registration order. FULL = contiguous
  stride-`size` blocks in carve order from the observed first payload
  offset with < `size` bytes left in the segment — exact occupancy
  without hard-coding header geometry.
- Selection and validation happen BEFORE timing, with no
  allocator-under-test allocation: class counts per base, placement by
  REGISTRATION ORDER (fill order — never by comparing virtual
  addresses), FULL bases are fully contiguous, and the exact wave
  occupancy is re-checked (dense/sparse stride, per-base counts). A
  `position` of `first`/`last` is where the requested-class base sits
  in the notified slot order among the selected bases; `none` PRIMES a
  full live requested-class base but the wave frees ZERO requested-
  class blocks (decoys only). Any violation fails the scenario BEFORE
  timing; nothing is timed on an unvalidated wave.
- Threads and handoff: the owner (fill, validation, timed calls) runs
  on a fresh `thread::scope` thread; `main` is the FREER. All handoff
  is `sync_channel(1)` channels — `SystemArray` OWNERSHIP moves
  through them (happens-before), NO barriers, no raw-pointer handoff.
  Senders drop on ALL owner exit paths (Ok / validation Err / panic),
  so failures disconnect instead of hanging. There is NO timeout: the
  owner SPINS on `try_recv` (a parking recv may allocate in the
  owner) and handles disconnect as a failure; `main` waits on the
  channel.
- Metrics: `longest_ns` (max over the population, possibly any of the
  4096 samples), `p99_ns`, `p999_ns` (nearest-rank), `cycle_ns` (whole
  cycle wall time — it starts at the owner's wave-handoff SEND, before
  the freer frees anything, and covers the freer wave PLUS all 4096
  timed allocations including the first). No claim is made that only
  the ingress sweep can serve the timed call — the timed allocation
  can fall through to a fresh carve; the diagnostic arm CONFIRMS the
  sweep happened, not which block is reused. No statistical work
  inside a timed region.
- Hosts and samples: 3 hosts x 3 samples (the workflow's `host` matrix
  1–3 and the shell sample rotation 1–3) for the clean arms; each
  timed OS/arm/scenario cell therefore pools 3 x 3 = 9 measurements.
- OS: `ubuntu-latest` and `windows-latest` (2 OS), via
  `.github/workflows/t703_ingress.yml` (`t703-ingress-contract`,
  branch `t703-run-20261227`, `workflow_dispatch` or push).
- Arms (5 binaries from the one example source):
  `production` (`--features production`), `production-fast`
  (`--features production-fast`), `mimalloc` (`--features production` +
  `RUSTFLAGS="--cfg t703_mimalloc"`), `diagnostic`
  (`--features 'production internals bench-internals'`) and
  `diagnostic-fast` (`--features 'production-fast internals
  bench-internals'`) — the two oracle profiles run sample 1 only, and
  BOTH are mandatory in every host run. Timing comparisons use the
  clean arms only; the observer increments sit on the timed path.

## Diagnostics (oracle-arm assertions)

The `diagnostic` and `diagnostic-fast` arms assert, around the FIRST
timed call only, the sweep observers
`SeferAlloc::dbg_ingress_sweep_counters()`: `processed` must equal 1
(`first`) or SEGMENTS (`last`/`none`), `found` must equal 1
(`first`/`last`) or 0 (`none`); the process fails loudly otherwise.
Clean and mimalloc arms print `processed`/`found` BLANK (never zero
stubs). `scripts/t703_derive.py` re-verifies the same contract per row
and fails closed (exit 1) on any violation, metric-ordering violation
(`0 <= p99 <= p999 <= longest <= cycle`), duplicate or incomplete grid
entry. A run whose raw data does not parse is discarded, never
partially summarized.

## Analysis

Aggregation by `python -B scripts/t703_derive.py raw results`
(standard library only): per OS/arm/scenario cell, the median of
`longest_ns`, `p99_ns`, `p999_ns`, `cycle_ns` over the 9 pooled
measurements, plus `max_longest_ns` (worst sample). Raw volume is 396
rows per host file (36 scenarios x 3 samples x 3 clean arms = 324
timed rows + 72 oracle rows, 36 per diagnostic profile) x 6 host files
= 2376 rows total. Outputs are deterministic byte-for-byte:
`results/summary.csv` (216 cells = 2 OS x 3 clean timing arms x 36
scenarios) and `results/tables.md` (same cells + verdict). The
workflow re-derives with `--check` (byte-for-byte, exit 4 on
mismatch). Derivation and verification use only cargo-free python; no
node, no npm, no binaries are executed at the aggregate stage, and no
`cargo`/`rustc` runs outside the two pinned workflow jobs that only
build and run the harness.

## Preregistered threshold (fixed now)

PROBLEM if and only if any `production`-arm cell's `max_longest_ns` is
strictly greater than 1,000,000 ns (1 ms) on either OS. Strictly
greater: exactly 1 ms is not a problem. The `production-fast`,
`mimalloc`, `diagnostic` and `diagnostic-fast` arms are reported for
context and never trigger the verdict. Verdict is PROBLEM or OK;
outputs are always written either way (exit 0; a performance finding
is not an error).

## Limitations

- Shared CI runners: `ubuntu-latest`/`windows-latest` have uncontrolled
  CPU, load and frequency scaling; absolute ns values are comparable
  only within this run, and the 3 hosts x 3 samples pooling cannot
  separate host from run-to-run variance.
- One wave per process, cold caches: results describe the first owner
  call after a remote-free wave. Nothing in this design makes any
  guarantee about which freed blocks the timed calls REUSE — reuse
  beyond the sweep itself is whatever the allocator happens to do, and
  is not measured or controlled here.
- Selection is by registration (fill) order, not address; the sefer
  arms observe actual carve/batch state, but the mimalloc arm cannot
  observe any of that and only APPROXIMATES the logical groups with
  the RP2 grouping formula `floor(4 MiB x 9/10 / size)` blocks per
  group — its rows are a comparative timing baseline only (observer
  fields blank).
- The `diagnostic`/`diagnostic-fast` arms are slower by construction
  (observers on the timed path) and are excluded from all timing
  comparisons; their 16-vs-64 magazine batch shape also differs
  between the two profiles (`REFILL_N`), which is a fill-protocol
  property, not a timing result.
- `cycle_ns` includes the freer wave (it starts before the handoff
  send) and all 4096 timed calls; it bounds `longest_ns` from above
  but is not an allocation-latency metric.
- The background maintenance worker may drain publications before the
  timed call; the oracle arms detect this via their assertions, the
  clean arms cannot — a clean-arm PROBLEM row should be cross-checked
  against the diagnostic contract before any conclusion.

This document is written before the runs; no results appear here.
