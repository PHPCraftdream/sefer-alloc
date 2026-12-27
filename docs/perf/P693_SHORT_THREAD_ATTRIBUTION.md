# P693 short-thread attribution (task #693, with #674)

Source trace and hypotheses for the P669 `short` cell, and the
discriminating measurement plan. **No P693 probe result exists yet**;
every number below is committed P669 evidence or a source citation.

## 1. Observed (P669, committed)

- Wall ratio vs mimalloc, cell `short`, gmean over streams:
  **Linux 2.28–3.09**, **Windows 0.80–0.85**
  (`docs/perf/P669_CHURN_RESULTS.md:8–14`).
- Linux-1, stream 0 medians (`docs/perf/t669/digest.md:25,49`):
  Sefer `production` 607608 ns wall / 485355 ns work vs mimalloc
  360297 / 167730. Medians are **not additive** — they are not a time
  decomposition. The work-axis gap (~318 us) is larger than the
  wall-axis gap (~247 us), so an **outside-only** explanation
  (everything before/after the timed loop) is excluded; a **work-only**
  explanation is not excluded, and no per-phase split is derivable.
- Diagnostic (rep-0) short rows: `claims == 1`, `keeps == 0` for every
  stream (`docs/perf/t669/digest.md:91–93,103–105`); `churn` (64
  workers) is FASTER than mimalloc on Linux (`digest.md:69–71`);
  `pending` is the positive control with `keeps == 7` (`digest.md:100`).

## 2. What the `short` cell times

`examples/p669_churn.rs`: the worker's live `Vec` is allocated before
the clock, the loop takes 1024 blocks of 1–2 KiB (each block touched on
its first and last byte, `examples/p669_churn.rs:169–188`), frees them
on the owner inside the clock (`:207–246`, clock at `:231–233`), and
drops the `Vec` after it. TLS teardown is outside the **work** clock but
inside the **wall** clock, which spans spawn through join
(`examples/p669_churn.rs`, the `wall` timer around the scoped waves).

## 3. Cold path — once per thread, mostly OUTSIDE the work clock

- First global alloc resolves TLS (`src/global/sefer_alloc/global_alloc.rs:154`);
  `bind_slow_tagged` claims the lease (`src/global/tls_heap.rs:599`,
  config variant `:618`) and `finish_bind` publishes it and arms the
  exit guard (`:671`). On Linux/glibc this additionally creates one
  process-wide pthread key and calls `pthread_setspecific` per bind
  (`src/global/tls_heap.rs:109–125`); on Windows x64 the pointer lives
  in a TEB slot (`src/global/heap_slot.rs:17–104`; that path is a
  no-op on Linux, `:108–121`).
- The registry claim picks hint / bitmap / bump / scan, and a recycled
  slot is trimmed for reuse before publication
  (`crates/core/sefer-registry/src/registry/heap_registry/claim.rs:300,480,762`).
  A claim does NOT imply a fresh mmap: bootstrap or early std
  allocations may bind the slot before the benchmark's `Vec`.
- A fresh slot bootstraps a 4 MiB Primordial segment with header, bin
  tables and registry
  (`crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs:33,88–113`).
  Page-map maintenance is diagnostic-only — the `page-map-diag` gate
  elides it from production bootstrap (`bootstrap.rs:137–145`). The
  primordial segment is entered into the owner bank at bootstrap
  (`bootstrap.rs:260–271`).
- Backends, both demand-backed: Linux reserves with one ordinary RW
  anonymous `mmap` and keeps the whole over-map as the reservation,
  the aligned sub-range inside it — no edge trimming, no `mprotect` on
  the initial production reserve
  (`crates/platform/aligned-vmem/src/os/unix.rs:202–216,274–279,563–569`);
  first-touch faults and re-access after `MADV_DONTNEED` are implicit.
  Windows' lazy path issues a **separate** `MEM_RESERVE`
  (`windows.rs:312–315`) and then a `VirtualAlloc(MEM_COMMIT)` of the
  committed prefix (`windows.rs:355–359`); the single combined
  `MEM_RESERVE | MEM_COMMIT` call exists only when
  `commit_len == size` (`windows.rs:95–118`), which the lazy prefix
  commit is not. Both OSes fault on first touch of committed-but-
  untouched pages; syscall *counts* differ by construction, per-call
  cost and net effect are unmeasured here, and the two mimalloc
  baselines differ per OS — Windows being faster than mimalloc is a
  baseline fact, not evidence about Sefer's Linux cost.

## 4. Hot path — INSIDE the work clock

Production enables fastbin + `free-lane-own-bank` (`Cargo.toml:548`).

- Alloc hit: per-class magazine pop, no per-alloc bookkeeping
  (`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:146–195`).
- Alloc miss: `refill_magazine_slow` — depot reload, or a segment
  refill into the magazine (`hot.rs:779–819`; refill write `:809`,
  Large rescue `:811`). Small discovery (`find_segment_with_free`,
  `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/scan.rs:107–125`)
  runs on refill misses, with an armed-empty fast path
  (`scan.rs:156–174`) and the full discovery variant (`:370,458`).
- Free: the own-bank lookup resolves the segment in one probe
  (`crates/core/sefer-registry/src/registry/heap_core/free/dealloc_fast.rs:56–64`),
  the granule bound and tag checks exist only under `misuse-checks` or
  debug assertions (`:87–98`), then tcache push or the
  full-magazine path (`:114–121`); a lane miss falls back to the
  unchanged chain. This is the shipping fast lane — `short` frees hit
  it unless the block's segment is absent from the bank.

## 5. Teardown — after the clock

Guard drop stamps TORN, drains sidecar ingress, flushes tcache, drains
the small pool, releases an eligible empty non-primordial Small
segment, evicts the Large cache, retires the directory, then publishes
LIVE→FREE (`src/global/tls_heap.rs:324–369`;
`crates/core/sefer-registry/src/registry/heap_core/state/ownership.rs:28–44,100–115`;
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_pool/alloc_core_small_pool_impl.rs:827–855,899–946`;
`claim.rs:762`). The Primordial segment is retained across release.
Because it sits outside the timed loop, teardown cannot explain the
work-axis gap alone.

## 6. #674 suspect A — primordial blocks outside the own bank

Premise ("primordial blocks never enter the bank, so < 4 MiB threads
always take the slow free") is **refuted at the source**: bootstrap
publishes the primordial segment into the owner bank
(`bootstrap.rs:260–271`), and the committed regression test asserts a
primordial free takes the bank lane with a tier-1 hit
(`tests/free_lane_own_bank.rs:94–126`; source-checked here, not re-run).

Does `short` reach it? Partly decidable from source: every owner free
runs the bank lookup, and primordial-carved blocks are registered.
Not decidable: 1024 blocks of 1–2 KiB can exhaust the primordial free
list and spill into fresh Small segments via the bump refill
(`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small_aux/alloc_core_small_refill_impl.rs:28`),
so the primordial/non-primordial mix per run is unknown.

Probe answer: the diagnostic native run counts, per held block, the
decoded segment kind (Primordial) and the bank route-probe hit
(`dbg_p496_route_observe(addr).2` — **bank lookup membership, NOT
fast-lane completion**) into the `paths` row
(`primordial_blocks, primordial_bank_hits`). Read:
`bank_hits == primordial_blocks` (and `primordial_blocks > 0`) — all
blocks bank-reachable, suspect dead for this cell; `bank_hits <
primordial_blocks` — real bank misses, investigate; `primordial_blocks
== 0` — suspect not exercised, inconclusive. Probe hits may over-count
benign bank collisions; they never under-count a registered segment.

## 7. #674 suspect B — refill misses rescanning foreign Large frees

There are two mechanisms. A **bounded Large-only drain** runs before every
segment refill, not before a depot reload
(`crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs`,
`refill_magazine_slow`); it returns early with no active Large segment and
otherwise probes only notified slots
(`alloc_core/sidecar_drain.rs`, `drain_large_sidecar_ingress_hot_bounded`).
The probe counts those slots as `large_slot_inspections`. Separately, the
Large **Keep** pass runs on discovery, not on every magazine hit or refill: `find_segment_with_free` consults the armed
empty-directory fast path, which runs `process_ingress` over notified
slots (`scan.rs:156–174`;
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/find_segment/ingress_discovery.rs:110–133`;
Large-active slots are KEPT, not drained), and the full discovery does
the same (`scan.rs:370,458`).

Does `short` reach it? **OBSERVED no**: the cell has no foreign Large
producer, and the committed diagnostics show `keeps == 0` for `short`
vs `keeps == 7` for the `pending` positive control
(`docs/perf/t669/digest.md:91–93,100–105`). The probe still measures
it: the diagnostic native run reports `large_slot_inspections` (bounded
drain) and `refills`
(`AllocCore::dbg_s1_refill_events` delta — a bump REFILL EVENT count,
not all tier-1 misses) and `large_keep_passes`
(`dbg_current_ingress_keep_passes` delta) across the alloc+free
window. `large_keep_passes > 0` in a fresh process with no foreign
producer would contradict the committed expectation and flag an
unexpected sweep source.

## 8. Hypothesis ranking for the Linux work-axis gap

1. **In-loop, two rival explanations**: (a) cold refill / free
   bookkeeping costs more instructions than mimalloc's, or (b) Linux
   VM activity (first-touch faults during timed refills) costs more
   wall time. The fault component is **unobserved so far** — neither
   P669 nor any committed artifact counts faults in this cell.
2. **Cold bind/claim/bootstrap** (section 3) — outside the work clock;
   cannot explain the work gap alone.
3. **Teardown trim** (section 5) — outside the clock, same exclusion.

Kept distinct, weaker: Linux-only leaf/sidecar slab reserve under the
pool lock (P664 measured ~204 us cold leaf, ~4.2 us sidecar
(`docs/perf/P664_ACTIVATION_LATENCY_RESULTS.md:9–13`); activation in
`short` is unknown); TLS mechanism differences (pthread key vs TEB
slot); per-OS mimalloc baseline differences. None of these is evidence
of a causal reversal.

## 9. The discriminating measurement (implemented, not yet run)

Manual `p669-churn` dispatch with `p693: true`, single Ubuntu host
(`.github/workflows/p669_churn.yml`, job `p693-probe`), fixed stream 0,
1024 blocks, one scoped worker — the exact `short` workload behind
`#[inline(never)]` phase wrappers (`examples/p669_churn.rs`, `p693_*`).

- **Ir comparison uses CLEAN builds**: `production` Sefer vs
  `production` mimalloc under Callgrind (`--separate-threads=yes`).
  `bench-internals` is deliberately excluded from the compared arms:
  it adds a counter increment on **every fast-lane free**
  (`dealloc_fast.rs:112–113`, `note_tier1_hit`) plus further
  bookkeeping, so diagnostic Ir would conflate diagnostic cost with
  production cost. The diagnostic build (`--diag-sefer`, production +
  internals + bench-internals) is used ONLY as the paths/counters
  oracle below, never for the Sefer-vs-mimalloc Ir comparison — that
  is the "measure without it" bound for finding 4.
- Inclusive annotations list one function on several source-attribution
  rows (as in `docs/perf/j1ch/cg_incl.x1664.txt:16,20,30`); the probe
  SUMS matching rows (`+=`) and reports `source_rows` per phase. The
  sum is an attribution sum, NOT a disjoint partition of the thread
  total. Artifacts: `<arm>/ir.csv`, retained raw + annotated profiles.
- Native strace runs (fresh process each): clean sefer, clean mi, diag
  sefer. Per-thread VM syscall attempts (mmap/mprotect/mremap/madvise/
  munmap) into `native/threads.csv` (worker = `exit(0)`, main =
  `exit_group(0)`, exactly two threads enforced).
- **Page faults** (first touch is a top hypothesis): each native run
  snapshots `getrusage(RUSAGE_THREAD)` inside the worker at the four
  phase boundaries; `native/faults.csv` carries per-phase minor/major
  deltas for `vec,alloc,free,drop`. It captures no thread-exit faults
  and no times.
- Diagnostic-only `native/paths.csv` (`counter,value`): the section-6
  and section-7 counters.

Decision table: excess take/give Ir in the CLEAN arms points at
refill/free bookkeeping (a); worker VM calls far above mi with
comparable Ir points at VM/fault traffic (b), corroborated by the
minflt deltas; comparable syscall counts do NOT rule faults out
(strace cannot see them — only the rusage deltas can). The `paths` row
decides suspect A; `large_slot_inspections` (bounded drain) and
`large_keep_passes` (discovery) decide suspect B, `refills` gives the scale. Vec/startup/teardown excess explains only part of the
wall gap and never the work gap.

Limits: Linux only, one hosted runner, one cell (1024 blocks, stream
0), Ir counts not times, no per-address fault attribution, no Windows
leg of the probe (the Windows-is-faster side would need the same probe
once the Linux attribution lands).
