<!-- Task #260 — 2026-12-02 -->
# 260 — THP `always` sparse-heap regression: step-1 evidence + step-2 plan

OBSERVED = read directly in source or raw evidence; INFERENCE = interpretation,
not proven. Evidence cited by filename only. The caller-supplied P402 helper and raw evidence were bundled in sibling `.rush/stdin` scratch: `p402-thp-analyze.mjs`, `p402/g1-thp-46708691727/raw.jsonl`, and `p402/g1-thp-46708691727/mode-log.txt`. A source-only helper copy is packaged at [`_artifacts/p402/p402-thp-analyze.mjs`](_artifacts/p402/p402-thp-analyze.mjs); the raw inputs remain external and are not present in this worktree. `docs/research/253E_phase_wild_time_gap.md` is the local 253E report. The historical invocation `node p402-thp-analyze.mjs raw.jsonl` exited successfully; §7 figures below are reported/verified from that output and the mode log. The packaged copy is not claimed to reproduce those figures without the external raw input.

## 1. Layout and size classes — OBSERVED

- `crates/platform/sefer-platform/src/os.rs`: `pub const SEGMENT: usize = 1 << 22`
  — SEGMENT is 4 MiB; all segment reservations are SEGMENT-aligned spans.
- `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs`:
  metadata at offset 0 (`small_meta_end()` tight page-aligned;
  `primordial_meta_end()` for bootstrap); payload bump starts after `meta_end`.
  The `SegmentHeader` layout documentation states the header is 144 bytes. On
  the P402 host, `machine.txt` reports page size 4096 (page row 4) and
  `hpage_pmd_size` = 2097152. Therefore, DERIVED (source + host fact, assuming
  a 4 KiB base page): `large_payload_offset(8) = align_up(144, 4096) = 4096`.
  This is not an unresolved unknown — the 144-byte source figure plus the
  host page size prove the 4 KiB offset on this host; the only assumption is
  the 4 KiB base page.
- `crates/core/sefer-segment/src/support/size_classes.rs`:
  default geometric 40 entries from 16 B with ceil 1.25 growth rounded to 16
  gives `SMALL_MAX` = 258752 B (= 252.6875 KiB); extras' max is 16384 B so it
  does not raise the cutoff. `medium-classes` (opt-in, NOT in `production`)
  adds 256 KiB…1 MiB; `medium-classes-wide` adds 1.25/1.5/1.75 MiB.
- RESOLVED — OBSERVED: the judge binary builds with `--features production`
  (per-machine facts/workflow): NO medium classes, effective `SMALL_MAX` =
  258752 B. `class_for` returns Small only if `block_size >= max(size, align)`
  AND block size divisible by align; judge align = 8, so the effective cutoff
  is 258752 B. Judge `wild_size` 1% sizes 1–4 MiB are therefore Large; phase
  phase 3 requests 64 KiB–1 MiB, so sizes > 258752 B are also Large.
- Do NOT assume the whole payload region of every class is touched: only the
  judge's first/last-byte writes and free's first-byte read are observed; the
  page-fault region scope per segment remains unknown.

## 2. Ordinary small-segment reserve and the THP threshold — OBSERVED

- `crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs`:
  `reserve_small_segment` / `reserve_small_segment_impl` reserve a FRESH small
  segment (register + init header + publish as `small_cur`); eager or lazy per
  feature gates; `small-segment-lazy-commit` on Unix falls back to eager inside
  `aligned_vmem::reserve_aligned_lazy`.
- `reserve.rs`: `THP_AFTER_SMALL_SEGMENTS = 4` default (4th segment on;
  first 3 unhinted). `THP_AFTER` is one process-wide atomic; first
  `publish_huge_page_after` wins (0 = never hint). `publish_huge_page_after`
  itself is gated `alloc-decommit && !numa-aware`.
- Increment and hint (within `reserve_small_segment_impl`): `SMALL_SEGMENTS_RESERVED.fetch_add`
  and `advise_huge_pages()` happen ONLY inside the non-NUMA branch;
  `THP_HINTED_SMALL_SEGMENTS` increments only under `bench-internals`. The
  primordial is NOT included in `SMALL_SEGMENTS_RESERVED`.
- Advice ordering: in `reserve_small_segment_impl` the advice is issued on the
  NEW ordinary segment BEFORE metadata-header initialization / first payload
  touch (fresh-premise, cf. `advise_fresh_large.rs`).
- `crates/platform/aligned-vmem/src/api/reserve.rs`: whole-map `MADV_HUGEPAGE`
  over the full usable span; advisory only.
- Consequence: default threshold 4 → first three ordinary segments are not
  advised; segment 4+ advised across the whole usable span. INFERENCE: under
  system THP `always` those three (and the primordial) can pick up huge
  backing — the P402 `always` RSS blow-up surface.

## 3. Bootstrap primordial — OBSERVED

- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/lifecycle_parts/bootstrap.rs`:
  `primordial()` reserves a separate fresh 4 MiB mapping (eager `Segment::reserve`
  default, or `primordial-lazy-commit` fallback); it hosts the registry and IS
  the first small-allocation arena (`small_cur = primordial_base`) — but it is
  NOT counted by `reserve_small_segment` / `SMALL_SEGMENTS_RESERVED`.
- No huge-page advice on this path today (always unhinted).

## 4. Large-cache fresh Large advice — OBSERVED (must not be disturbed)

- `advise_fresh_large.rs`: fresh Large mappings go through a separate
  `ThpRuntime` policy path; advised range starts at usable root, 2 MiB floor of
  `payload_end`; runs before header write (fresh-premise).
- `crates/core/sefer-policy/src/policy/large_thp_runtime/thp_tuple.rs`:
  `ThpTuple::DEFAULT` = mode `Always` on supported Linux (Off elsewhere),
  `DEFAULT_MIN_BYTES = 8 MiB`; `thp_advice.rs`: eligibility
  `request_size >= min_bytes` for Always/Auto. Under `Auto` selected controls
  apply NOHUGEPAGE; failures yield UNKNOWN tokens never sampled.
- CORRECTED ORDERING — OBSERVED in `alloc_large_slow`: `advise_fresh_large`
  runs BEFORE `Segment::forget` / the header write, i.e. before all metadata
  first touches. An earlier line in this document claiming large advice
  follows metadata first-touch was FALSE. The Large policy is size/request
  based: Always is eligible only for requests ≥ `DEFAULT_MIN_BYTES` (8 MiB);
  under Auto only eligible requests get the selected NOHUGEPAGE control;
  below-min requests return BEFORE any policy no-THP call.
- INFERENCE: any step-2 change must touch only the Large reserve site for
  below-min fresh mappings, never the eligible path. Large-cache Auto
  selected-control remains separate.

## 5. Empty pool, sidecars, leaf slabs — OBSERVED

- `alloc_core_small_pool_impl.rs`: pooled REUSE goes via free lists, no OS
  reserve round-trip; a fully-carved pooled segment is never re-inserted, so
  `reserve_small_segment` is always genuinely fresh. INFERENCE:
  NOHUGEPAGE-on-fresh-reserve never fires for pooled reuse.
- `small_sidecar_backing.rs`: sidecar is a separate per-segment mapping;
  ≥4 live VM-backed sidecars → new sidecars from a 2 MiB `MADV_HUGEPAGE` slab;
  refused advice turns the pool off. `huge_page_after_segments(0)` does not
  disable the slab. `leaf_slab.rs`: leaf chunks carved from process-lifetime
  2 MiB `MADV_HUGEPAGE` slabs. INFERENCE: separate mappings; leave alone.

## 6. The relevant judge (`examples/g1_wild_judge/enabled.rs`) — OBSERVED

- `wild`/phased runs: 50,000 slots, random slot index with replacement
  (`r.below(slots)`), 1,000,000 ops × `scale`, live cap 256 MiB × `scale`
  (`WILD_CAP`); op mix 45% alloc, 20% alloc-if-null, 20% free, 10% realloc,
  5% burst; phase = `i / 100_000`, `phase_size` tops at 1 MiB; `wild_size`:
  70% 8–256 B, 20% 256 B–32 KiB, 9% 32 KiB–1 MiB, 1% 1–4 MiB (that top 1%
  exceeds even the widest `SMALL_MAX` → dedicated Large).
- Byte-touch scope: allocation writes first and last bytes, realloc writes
  the last byte of the new block, free reads first byte. Nothing else is
  observed to be touched by the JUDGE itself; however the allocator's
  move-realloc path internally copies the preserved payload prefix
  (`mem_impl.rs`), so a moved realloc can touch intermediate bytes/PMDs
  beyond the judge's own writes.

## 7. Raw evidence (P402) — REPORTED/VERIFIED (analysis re-derived via cargo-free Node)

- 432 rows = 12 reps × 3 modes × 6 scenarios × 2 arms (`raw.jsonl`).
- The P402 helper script's output (verified from the run): wild GM sefer/mimalloc madvise
  1.007 (0.988–1.025), always 1.837 (1.811–1.862), never 1.206 (1.157–1.257);
  phase madvise 1.040 (1.031–1.049), always 1.397 (1.378–1.416), never
  1.040 (1.026–1.054). Median peak RSS MiB — wild sefer/mimalloc madvise
  113/421, always 1129/421, never 49/48; phase madvise 310/547, always
  1021/547, never 173/202. Median `anon_huge_peak` MiB — wild madvise 80/416,
  always 1110/416.
- `mode-log.txt` confirms readback and +6209 vmstat THP faults per `always`
  rep, +4687 madvise, 0 never.
- Interpretation caveat — INFERENCE, NOT proven: raw `anon_huge_peak` comes
  from global smaps_rollup, not per-VMA; vmstat THP faults are also global.
  They show 1110/80 ≈ 13.9× wild (always vs madvise), but they do NOT prove
  all incremental bytes come from unhinted small segments. The evidence
  supports the proposed mechanism (an unhinted fresh anonymous segment picks
  up the kernel default THP policy; a 4 MiB aligned segment contains two
  2 MiB regions; the sparse byte-touch fault pattern can instantiate that
  backing), but precise per-VMA attribution and fault class is INFERENCE.
- Touch classes — OBSERVED: `reserve.rs` writes metadata/header/terminal
  marker and later carves payload; the judge writes the first and last alloc
  byte, the last realloc byte, and reads the first free byte; the allocator's
  move-realloc path additionally copies the preserved payload prefix
  (`mem_impl.rs`) and can touch intermediate bytes/PMDs. Sidecars are
  separate private mappings, not advised; only dense ≥4-sidecar routes use
  the advised 2 MiB sidecar slab; the separate leaf slab is also advised and
  likely not dominant in sparse wild/phase — but there is no direct per-VMA
  evidence.
- `thp_hinted=0` in raw rows is UNAVAILABLE for plain `sefer` arms (counter
  only for `sefer_pool` via `huge_page_after_segments`, default 4) — NOT
  evidence that no small hints were used.
- Historical-only caveat: the `253E_phase_wild_time_gap.md` section-2
  profile-class counts are explicitly HISTORICAL ONLY, from ONE differently
  instrumented run — not the current paired totals; do not use them for
  current fault origins. Timing/fault correlation ≠ causality; no
  performance-restoration claim yet.

## 8. Quantitative check — cargo-free Node deterministic simulation (REVISED; prior §8 was WRONG)

ERROR CORRECTION: the previous §8.1/§8.2 sampled the Large population
incorrectly — it treated every Large live block as > 2 MiB. In reality only
part of the Large population exceeds 2 MiB (judge `wild_size` top 1 % spans
1–4 MiB; phase-3 spans 64 KiB–1 MiB, mostly ≤ 2 MiB), so the earlier
"E[pmds] = 1.669" applied only to the 1–4 MiB tail, not the whole Large
population, and the "measured" column compared the sampling-instant endpoint
against true-peak figures ambiguously. A FURTHER error in the latest prior
revision: it treated the first/last endpoint PMDs of ONE allocation as the
maximum physical backing retained by a MAPPING over its full cached/reuse
lifetime. That is not necessarily true — `alloc_core_large.rs` caches and
reuses mapping spans, and different requests reusing the same mapping can
touch different endpoint PMDs across the mapping's reuse history (§8.2).
This section supersedes both.

Methodology — cargo-free Node deterministic simulation of `enabled.rs`
(seed 1): 50,000 slots, 1,000,000 outer ops, exact `below`/`log_size`/
`wild_size`/`phase_size` draws, 45/20/20/10/5 op mix, live-cap forced
free-only op when requested block sizes summed over the run exceed 256 MiB
(as in `run.live`), free chooses a random slot with replacement. Size
distributions are exact in code. `Run::alloc` writes first/last payload
bytes; `Run::realloc` writes the last byte of the new block and the allocator
may internally copy the preserved payload prefix (see the realloc caveat
below); free reads first. IMPORTANT: `Run::alloc` writes ONLY the first and
last payload bytes — not every byte in between — so for an ORDINARY
`Run::alloc` only the endpoint PMDs (the distinct PMDs containing the first
and the last byte) are touched, not all PMDs spanned by the block. This
endpoint-only statement is narrowly about ordinary `Run::alloc` writes.
REALLOC CAVEAT — OBSERVED in source (`examples/g1_wild_judge/enabled.rs`,
`mem_impl.rs`), no execution: `Run::realloc` calls `a_realloc` and writes the
last new byte, and the allocator's move-realloc path performs
`Node::copy_nonoverlapping(block, new_ptr, copy)` with
`copy = min(old_layout.size(), new_size)`. A MOVED realloc therefore
reads/writes the FULL preserved payload prefix and can touch intermediate
PMDs, unlike ordinary `Run::alloc`'s first/last-byte writes. The size/action
simulation did NOT model actual allocator mapping residency, the copy
call, or an exact touched-PMD/fault history; all touched-PMD figures below
are geometry ceilings, not simulated touch counts. `large_payload_offset`
page-aligns `size_of::<SegmentHeader>()` — DERIVED as exactly 4096 on the
P402 host (144-byte header aligned up to the 4 KiB page, §1; assumption: 4 KiB
base page per `machine.txt`),
and default `Segment::reserve` rounds `needed = offset + size` to a 4 MiB
multiple, so mapping size is the ordinary ≥ 4 MiB.

### 8.1 Sampling distinction — essential

- `AnonHugePages` is sampled via `fetch_max` ONLY in `grow_fixed` (for
  other growth scenarios) and `free_all` (wild/phase). Thus wild/phase
  measure the live-slot-table endpoint just before final frees, and the
  ENDPOINT is the correct comparison against the recorded
  `anon_huge_peak`; the true maximum live instant is NOT sampled. Raw
  `anon_huge_peak` is a global smaps_rollup maximum including every
  process mapping, not category-attributed. Block counts and live bytes
  are from the previous deterministic size/action simulation of the judge
  slot stream — they model request sizes and liveness, NOT allocator
  residency. The previous simulation's byte/block counts are the ONLY
  retained simulation outputs; its old PMD totals were withdrawn and the
  upper bounds below are DERIVED from source geometry/reuse semantics
  (§8.2/§8.3), not from a simulated touched-PMD history:

| view | live bytes | live MiB | op | occupied slots | Large blocks | Large payload | loose lifetime mapping-residency PMD upper bound |
|---|---:|---:|---:|---:|---:|---:|---:|
| wild TRUE MAX live | 272,480,458 | 259.86 | 916,206 | 5,104 | 236 | 236,618,012 B = 225.66 MiB | ≤ 708 PMDs (236 × 3) → ≤ 1416 MiB (not sampled) |
| wild ENDPOINT (sample instant) | 268,607,024 | 256.16 | 1,000,000 | 5,457 | 246 | 230,325,769 B = 219.66 MiB | ≤ 738 PMDs (246 × 3) → ≤ 1476 MiB |
| phase TRUE MAX live | 269,476,411 | 256.99 | 863,895 | 11,219 | 319 | 174,291,508 B = 166.22 MiB | ≤ 319 PMDs (319 × 1) → ≤ 638 MiB (CONDITIONAL: isolated, ≤ 4 MiB mappings) |
| phase ENDPOINT (sample instant) | 57,761,576 | 55.09 | 1,000,000 | 32,372 | 77 | 41,800,811 B = 39.86 MiB | ≤ 77 PMDs (77 × 1) → ≤ 154 MiB (CONDITIONAL: isolated, ≤ 4 MiB mappings; sim output, NOT map-residency evidence) |

Phase endpoint has only 55 MiB live versus 257 MiB at true peak because
sampling is after the final small-request phase.

### 8.2 Touched-PMD method — WITHDRAWN TOTALS, REPLACED BY LOOSE UPPER BOUNDS

WITHDRAWAL: the previously stated per-block PMD formula and totals
(265/271/319 PMDs and 542/530/638 MiB) are INVALID and are withdrawn; they
counted intermediate PMDs merely spanned by each block as touched. They are
NOT retained as measured results.

Two touch models must be distinguished:

(a) PER-ALLOCATION endpoint pair — ORDINARY `Run::alloc` ONLY — `Run::alloc`
writes only the first and
last payload bytes, so with the 4 KiB payload offset (§1) and 2 MiB PMDs a
single ordinary allocation touches one or two distinct payload endpoint PMDs (the
PMDs containing the first and last byte; one of them is often PMD0 given
the 4 KiB offset), never all PMDs spanned by the block. This is a
per-allocation fact ONLY — NOT a mapping-residency upper bound. It does NOT
cover realloc: a MOVED realloc copies the full preserved payload prefix
(`Node::copy_nonoverlapping` with `copy = min(old_layout.size(), new_size)`,
`mem_impl.rs`) and can touch intermediate PMDs; the simulation did not model
allocator mapping residency or exact fault history, so no exact touched-PMD
total is claimed.

(b) LIFETIME MAPPING CACHE RESIDENCY — `alloc_core_large.rs` caches and
reuses mapping spans. Its best-fit accepts a cached span when
`usable_size >= request_usable && usable_size <= request_usable *
LARGE_CACHE_SIZE_FACTOR` (factor 2). Ordinary production Large requests up
to 4 MiB can have `request_usable` = 4 MiB, so an 8 MiB cached mapping can
be reused by 4 MiB-usable requests, including much smaller requests in the
same rounding bucket. The P402 judge writes the first and last payload
byte at every allocation/reallocation, and moved reallocs can additionally
copy the full preserved payload prefix (touching intermediate PMDs); that
backing REMAINS in the
mapping after free/cache reuse unless the mapping is released. The
three-PMD ceiling is grounded in MAXIMUM ADDRESS GEOMETRY, not in a claim
that only endpoint PMDs are touched: a mapping is at most 8 MiB, the
payload range begins at the 4 KiB offset, and each request/copy span is at
most 4 MiB, so every byte the judge or a moved-realloc copy can touch lies
within PMD0..PMD2. Concretely, with
align = 8, the payload offset is 4096 and the first endpoint lands in
PMD0; the last endpoint lands in PMD1 for requests of roughly 2–4 MiB
span; and in PMD2 for requests whose last payload byte lies beyond the 4 MiB
boundary (individual request/copy spans never exceed 4 MiB, so the last
byte itself
never exceeds 4 MiB of span, but it can fall just past the boundary once the
4 KiB offset is added). Over the
whole reuse history of the 8 MiB-mapping class, a sequence of Large
allocations and moved-realloc copies can therefore touch PMD0
(header/first endpoint), PMD1, and
PMD2 — a wild Large mapping's lifetime-resident upper bound is THREE
touched PMDs, not two. No PMD3 can be touched via the payload because
each request/copy span is ≤ 4 MiB plus the 4 KiB offset. This is a
geometry ceiling over all bytes addressable by the request/copy spans,
NOT a measured or simulated touched-PMD count; intermediate PMDs may be
touched by moved-realloc copies, and which PMDs are actually huge-backed
is unobserved.

No per-block touched-PMD count is recorded in P402, so the following are
LOOSE MAPPING-RESIDENCY MAXIMA — GEOMETRY CEILINGS, NOT MEASURED OR
SIMULATED TOUCHED-PMD COUNTS (assume every mapping retains the maximum
touched PMDs of its reuse history and every touched PMD is huge-backed;
assume mapping count tracks live Large blocks in the current simulated
slot stream; cache-held mappings are counted separately in §8.3), not
actual touched counts and not causal measurements:

- Endpoint (sampled) upper bound from block counts: wild 246 Large
  mappings → ≤ 738 lifetime-resident PMDs (246 × 3) = 1476 MiB; phase 77 →
  ≤ 77 PMDs (77 × 1) = 154 MiB.
- True-max (NOT sampled) upper bound: wild 236 → ≤ 708 PMDs (236 × 3) =
  1416 MiB; phase 319 → ≤ 319 PMDs (319 × 1) = 638 MiB.

Scenario-isolation assumption, stated explicitly: for the phase stream
every request is ≤ 1 MiB and every moved-realloc copy span is likewise
≤ 1 MiB, so Large mappings are at most 4 MiB and all request/copy spans,
starting at the 4 KiB payload offset, remain within PMD0; the per
live/cached phase mapping upper
bound is one PMD — a geometry ceiling, not a measured or simulated
touched-PMD count. This assumes the scenario starts with an empty
allocator/cache; NO P402 per-VMA or cross-scenario cache-isolation proof
exists. Consequently ALL phase endpoint/ceiling figures below are
CONDITIONAL on that isolation assumption; see §8.3 for the unconditional
source-level ceiling that applies if an inherited larger cached span
exists.

P402 median `anon_huge_peak` always−madvise deltas are wild 1110−80 =
**1030 MiB** and phase 964−282 = **682 MiB**. These deltas are global
smaps_rollup figures, not per-VMA; the upper bounds above cannot be compared
to them as a fit test. Measured peak RSS: wild 1128.5 always vs 113.1 madvise
MiB (delta 1015.4); phase 1021.2 vs 310.4 MiB (delta 710.8). The
`anon_huge_end` readbacks are wild 332 vs 80 MiB, phase 760 vs 232 MiB
(always vs madvise), distinct from the peak samples.

### 8.3 Large cache under production features — source-grounded ceilings only

CORRECTION of the earlier FALSE claim that production has an 8-slot cache
with 64 MiB / 48 MiB bounds: actual production wiring is as follows.

- Root `Cargo.toml`: the `production` feature includes `large-cache-adaptive`,
  and `large-cache-adaptive` implies `large-cache-extended`.
- `large_cache_extended.rs`: under adaptive there are 248 extension slots,
  i.e. a maximum of 256 combined slots (8 base + 248).
- `large_cache_adaptive.rs`: the learned extra is capped by the recent peak
  live Large usable bytes minus headroom; `large_cache_try_grow_slots` opens
  extension capacity only when `used + usable <= headroom + extra`;
  `large_cache_effective_budget` returns `None` for the default
  adaptive-budget config. `lifecycle.rs` sets `adaptive_budget = true` when
  `cfg.budget_bytes.is_none()`, and `LargeCacheConfig`'s default budget is
  `None`, so by default there is NO hard byte budget.

IMPORTANT NUANCE — the adaptive headroom/learned target is NOT a hard
total-retention bound: the first available base slots admit deposits under
the ordinary budget path, and once extension slots are active, free active
slots can admit deposits WITHOUT a target check. The adaptive target is
checked only when growing slot capacity. There is no hard byte budget by
default. The earlier 8-slot-only / 64 MiB / 48 MiB cache bound is withdrawn.

Three distinct quantities must not be conflated (all assuming a single
relevant allocator heap; process-wide totals could also depend on heap
count). CONDITIONALITY: the per-scenario (phase ≤ 4 MiB mapping / PMD0
only) ceilings below are CONDITIONAL on scenario-isolated empty
allocator/cache with only phase-created Large mappings; the unconditional
source-level slot bound is separate:

1. UNCONDITIONAL source-level cache slot/reservation bound per heap: up
   to 256 cached mappings (8 base + 248 extension), each potentially 8
   MiB if larger wild-span entries can be present in the cache — the
   slot count and per-slot reservation upper bound follow from wild
   request maxima (≤ 4 MiB + 4 KiB offset → ≤ 8 MiB), NOT from sampled
   occupancy. Address space ≤ 2048 MiB; huge-backed physical ceiling ≤ 3
   lifetime-resident PMDs each → 256 × 3 × 2 MiB = ≤ 1536 MiB, IF
   cross-scenario reuse/cache history is allowed (any mapping's
   historical backing can include 3 PMDs). No sampled occupancy evidence
   supports or contradicts this; it is a source-geometry maximum.
   CONDITIONAL phase ceiling (scenario-isolated empty allocator/cache,
   only phase-created Large mappings, all requests ≤ 1 MiB): cached
   mappings at most 4 MiB each and PMD0 only → ≤ 1024 MiB address space,
   ≤ 512 MiB huge-backed (256 × 1 × 2 MiB).
2. ACTUAL occupancy/residency/cache residency and THP backing at the
   P402 sample are UNOBSERVED. Active slot count, occupancy and heap
   count are not in P402. Cross-scenario cache persistence (whether
   scenarios share one allocator/heap so a wild-era 8 MiB cached entry
   can survive into a phase scenario) is UNVERIFIED; both regimes above
   are stated distinctly and neither is confirmed.

Also CONDITIONAL: the phase live endpoint upper bounds in §8.1/§8.2
(≤ 77 × 1 PMD endpoint; ≤ 319 × 1 true-max) assume scenario-isolated
simulation AND no inherited cached span larger than 4 MiB. If an
inherited 8 MiB cached mapping can be reused by phase requests (usable =
4 MiB fits the 2× cache factor), a phase live mapping's lifetime
history could include up to 3 PMDs, giving an unconditional phase live
endpoint bound of ≤ 77 × 3 × 2 MiB = ≤ 462 MiB. The 77 live Large count
is simulation output, NOT map-residency evidence in either regime.

### 8.4 Large-allocation operation counts and fresh-mapping rate — UNKNOWN

Large allocation OPERATIONS in the simulated slot stream (including
reallocs that resolve to Large; NOT actual fresh reservations, since
cache hits may reuse): wild 4900 allocations / 4654 frees; phase 2747 /
2670. P402 has NO `seg_reserved` readback (raw `raw.jsonl` keys prove
its absence), so the actual fresh-mapping rate is UNKNOWN. Wall-time
estimate via source ops and analyzer averages: per run ~0.14–0.26 s
(wild). If every Large request were a fresh map, that would put a CEILING
of ≈ 34k Large allocation requests/sec using the fastest ~140 ms — but
do NOT present the simulated allocation count/sec as a measured fresh
maps/sec rate; an strace or kernel-counter measurement is required.

### 8.5 Residual candidates

- Large cache — see §8.3: UNCONDITIONAL source-level slot bound 256 max
  (8 base + 248 extension under `large-cache-adaptive`, which production
  enables) per heap, each potentially 8 MiB → address space ≤ 2048 MiB,
  huge-backed ≤ 256 × 3 PMDs × 2 MiB = ≤ 1536 MiB under the
  one-THP-per-touched-PMD model, IF cross-scenario reuse/history is
  allowed. CONDITIONAL on scenario-isolated empty cache and only
  phase-created Large mappings: ≤ 1024 MiB phase cached address space
  and ≤ 512 MiB phase huge-backed. (Loose theoretical ceilings, not data
  or likely actual occupancy; no sampled occupancy evidence.) Cross-
  scenario cache persistence is UNVERIFIED. No hard byte budget by default;
  the adaptive target is checked only when growing slot capacity. Actual
  occupancy, active slot count, cache residency and THP backing at the P402
  sample are UNOBSERVED; heap count is also unknown.
- Small segments — the 16 MiB small-pool capacity is NOT a differential
  bound: four empty segments total, but segments 4+ receive MADV_HUGEPAGE
  (threshold 4); only the first 3 ordinary + primordial (16 MiB) are
  definitely unhinted under `madvise`. The HINTED Small-segment behavior
  under system `always` vs `madvise` is UNMEASURED and is a STRONG
  remaining residual-source candidate. See §8.6.
- Sidecars / leaf slabs / other process VMAs — private ≈ 40 KiB mappings
  until ≥ 4 live sidecars, then a 2 MiB advised slab; leaf slabs advised.
  These plus system/library/judge anonymous mappings are UNCLASSIFIED — do
  not claim they explain the gap.

### 8.6 Conclusion — reasoned NO-GO; no quantitative Large-only rejection

The earlier assertion that Large-only quantitatively fails the factor-1.5
rule is WITHDRAWN. The model cannot establish actual VMA or cache
attribution: touched-PMD counts, cache occupancy/residency and heap count
are all unobserved in P402 (§8.2/§8.3).

Combining the loose live endpoint bounds with the cache ceilings ONLY as
a POSSIBILITY ENVELOPE, not a predicted total, and CONDITIONALLY: wild
≤ 3012 MiB (1476 Large endpoint + 1536 cache) vs the 1030 MiB observed
delta. The phase 666 MiB figure (154 + 512) is CONDITIONAL on
scenario-isolated empty allocator/cache with only phase-created ≤ 4 MiB
mappings and is NOT an unconditional envelope. If inherited larger
cached spans exist (cross-scenario persistence, UNVERIFIED), the phase
envelope becomes ≤ 1998 MiB (≤ 462 live with 3-PMD lifetime history +
1536 cache). Which regime holds is unknown; do not use 666 MiB
unconditionally. The earlier 2008 MiB wild envelope is INVALID:
it assumed only two lifetime-resident PMDs per cached mapping, but cache
reuse can retain PMD1 and PMD2 in addition to PMD0 (§8.2b). These
envelopes do NOT establish attribution or a fit; they are only broad
maximums. Do NOT infer that Large cache explains the deltas. The
envelope is too loose to reject the Large/cache hypothesis, and it
does NOT establish that Large/cache explain the observed change. In
particular, the previously claimed residual lower bound of 440/480 MiB is
INVALID and withdrawn; no residual lower-bound claims remain.

DECISION: reasoned NO-GO for a code change now. The decision is NO-GO
because attribution cannot be established, NOT because a model disproves
Large/cache; no Large-only fix is implemented. Additionally the phase
cache/live state at the sample (whether any inherited > 4 MiB cached span
exists, whether scenarios share an allocator) is UNVERIFIED, so even the
conditional phase envelope cannot be selected (§8.3/§8.6 envelopes). The endpoint is the correct
comparison instant because `AnonHugePages` is sampled via `fetch_max` ONLY
in `grow_fixed` and `free_all`; wild/phase's only sample is the `free_all`
call before the final frees. Raw `anon_huge_peak` itself is global
smaps_rollup and includes every process mapping — NOT category-attributed.
Hinted Small segments and other VMAs (sidecars, leaf slabs, system/library/
judge mappings) remain UNMEASURED candidates, not conclusions. A per-VMA
mapping census is REQUIRED before any performance or attribution claim.

## 9. Step-2 path — reasoned NO-GO; NO code change, NOTHING implemented

CURRENT WORKTREE STATE (directly observed): only `docs/research/` is
untracked; there are NO tracked code modifications and no test file is
present. The earlier Small-only patch is NOT currently present; no code fix
has been implemented and NO test has been executed for this investigation.
The Large candidate is NOT implemented.

One possible interaction to keep on record: a future below-min Large
NOHUGEPAGE call via `try_disable_transparent_huge_pages` could consume the
J13b one-shot `arm_fail_next_advise_range` fault in principle; the current
J13b test allocates 2 MiB with min 1 MiB (eligible), so a below-min-only
call would not consume the armed fault there — but any future Large
implementation would require an explicit J13b regression proof. No such
implementation is justified now.

Investigation path remains MEASUREMENT
ONLY (Large-only must NOT be claimed as sufficient; the Small hinted-
segment differential is an unmeasured residual, see §8.5/§8.6):

- Workflow should add read-only per-VMA `smaps` address classification for
  Sefer Large / Small / primordial / sidecar / leaf VMAs.
- Capture reservation counts and large-cache slot sizes just at the sample
  point (the existing raw evidence lacks these).
- Then measure the mode's `anon_huge_peak` per category.
- Candidate Large NOHUGE remains PROVISIONAL: implement only if a next
  experiment confirms category attribution AND VMA attribution exists.
- Do NOT disturb the eligible Always/Auto selected paths.

Candidate code route IF a confirming experiment with VMA attribution
justifies it: emit the
fresh below-min Large NOHUGEPAGE call (`request_size <
tuple.min_bytes`) just before the `ThpAdvice::eligible` return in
`advise_fresh_large`, via `try_disable_transparent_huge_pages`. Caveat:
that function consults the same fault-injection hook
(`arm_fail_next_advise_range`). J13b `advice-pre` arms before the first
allocation, but the current test allocates 2 MiB with min 1 MiB
(eligible), so a below-min-only call would not consume the armed fault
there. HOWEVER, the user requires that the existing J13b test still
pass — an explicit regression proof is required; do not assume the
test's non-interaction. As of now, NO code changes are justified on current
evidence (see §8.6).

### 9.1 Previous small/primordial design — ABSENT; measurement still required

The Small/primordial patch is NOT present in the current worktree; no Small-
specific test file exists here and no test has been executed. The earlier
claim that Small "cannot contribute because its source count bound is
≤ 16 MiB" is withdrawn: the total pool is 16 MiB but only the first 3
ordinary + primordial are definitely unhinted; segments 4+ are hinted and
their `always` vs `madvise` behavior is unmeasured (§8.5/§8.6).

## 10. Test/CI status — nothing exists in this worktree

No test file and no CI step related to this investigation exist in the
current worktree (only `docs/research/` is untracked); no test has been
run here. Any earlier Small-specific test/CI artifacts were from the prior
Small patch, which is absent.

## 11. Next-step CI sweep — PLANNED (no actual sweep run)

Original parent sweep: 12 reps × 3 modes × 6 scenarios × 2 arms = 432
rows. For the change, use base and head binaries plus mimalloc as the 3
primary arm slots per cell, and add a repeated-base noise control for
madvise and never only:

- Primary grid: 12 × 3 modes × 6 scenarios × 3 arms (base, head,
  mimalloc) = 648 process rows.
- Repeated-base control, madvise + never only: 12 × 2 × 6 = 144 rows.
- Total: 648 + 144 = 792 process rows.

Acceptance criteria:

- `always` time ratio near 1.0–1.05 for wild/phase; RSS tracks madvise.
- No regression, paired head/base, madvise/never.
- Perf gate: 0 Ir/op; strace / no-advice counter.
- System-mode readbacks and per-VMA attribution.

## 12. Open questions

- Per-VMA attribution of `always` RSS/fault growth — unproven; unknown VMA
  count is the key missing datum.
- Sidecar/leaf slabs, other process VMAs, and System allocator as residual
  candidates — need smaps VMA classification; all UNCLASSIFIED.
- `SegmentHeader` size / `large_payload_offset` — RESOLVED BY DERIVATION on
  the P402 host: 144 bytes (layout doc) aligned to the 4 KiB page
  (`machine.txt` page row 4) gives offset 4096; assumption is the 4 KiB
  base page. `hpage_pmd_size` = 2097152 per `machine.txt`.
- Hinted Small-segment `always` vs `madvise` behavior — unmeasured;
  strong remaining residual-source candidate (§8.5/§8.6).
- Small/primordial patch is ABSENT from this worktree; no Small-specific
  test/CI exists here; no test executed.
- The p402 evidence lives only in the sibling `.rush/stdin` evidence area,
  not in this worktree; §7 figures are verified from that run's analyzer
  output and mode log. No perf results exist in this worktree.
- Judge feature composition is RESOLVED: `--features production`,
  `SMALL_MAX` = 258752 B (see §1).
- Cross-scenario Large-cache persistence — whether scenarios share one
  allocator heap and a wild-era 8 MiB cached mapping can survive into a
  phase scenario — UNVERIFIED; determines whether the phase cache/live
  ceilings are the conditional ≤ 512 MiB / ≤ 154 MiB figures or the
  unconditional ≤ 1536 MiB / ≤ 462 MiB class (§8.3/§8.5/§8.6).
- Cache occupancy at the P402 sample instant (active slots, cached span
  sizes, heap count) — UNOBSERVED; needed before any envelope regime can
  be selected.

## 13. Command ledger — HISTORICAL ONLY; no commands run in the latest
notes-only edit

The checks below are HISTORICAL checks performed against the EARLIER Small
patch, which is absent from the current worktree. They are NOT validation of
the current tree (which contains no code changes and no test file). The
history below is incomplete: exact invocation context for some rows was not
preserved; only the details shown were recorded. In the latest notes-only
edit NO commands were run (no tests, builds, Cargo, rustfmt, or scripts).

- `capc 10 cargo check --all-targets --features "production internals
  bench-internals" --test thp_small_reservation_policy`: FIRST observed run
  failed exit 1 with three empty match-arm errors; another invocation of the
  same command through an async wrapper reported exit 101 with the same
  syntax errors; after a `_ => None` correction it passed exit 0 (x86_64
  Windows via capc, `Finished dev profile [unoptimized + debuginfo]
  target(s) in 4m 59s`). A later ledger entry listed the same command as a
  "latest" success — this was a DUPLICATE report of the passing run, not
  necessarily a fresh invocation; the command history is incomplete, so the
  exact number of check invocations is uncertain and should not be inflated.
- `RUSTFLAGS="--cfg aligned_vmem_mock" capc 10 cargo check --all-targets
  --features "production internals bench-internals" --test
  thp_small_reservation_policy`: exit 0, 15m08; a later ledger entry
  duplicated this result — command history incomplete, exact invocation
  count uncertain.
- `capc 10 cargo clippy --all-targets --features "production internals
  bench-internals" -- -D warnings`: exit 0, 8m07; a later ledger entry
  duplicated this result — command history incomplete, exact invocation
  count uncertain.
- `capc 10 cargo clippy -p sefer-alloc-core --all-targets --features
  alloc-core -- -D warnings`: exit 0; repeated successful outputs included
  0.47s and 7.58s, and an earlier async result reported ~18.39s; exact
  invocation count uncertain (command history incomplete).
- `capc 10 cargo check -p sefer-alloc-core --all-targets --features
  alloc-core`: exit 0; successful outputs included 16.79s and 18.39s; an
  earlier/latest listing may duplicate these, exact invocation count
  uncertain (command history incomplete).
- `node scripts/ghost_inventory.mjs --check`: exit 0; passed repeatedly with
  output 813 ordering sites / 105 files, 29 protocols, 61 scopes, 0 gaps,
  0 duplicate claims, 0 dead scopes, 0 protocol errors.
- `node scripts/verify-structure-limits.mjs`: exit 0; passed repeatedly with
  output 21 self-test cases; no new or grown structure violations.
- `rustfmt --check --edition 2021`: first exit 1 for formatting; the
  formatting command then passed exit 0; the final `rustfmt --check
  --edition 2021` passed exit 0, and was later repeated after test edits
  and passed again.
- Caller-supplied P402 helper command; helper copy is packaged at `_artifacts/p402/p402-thp-analyze.mjs`, but raw inputs remain external:
  `node p402-thp-analyze.mjs raw.jsonl` — historical invocation, exit 0, `self-check ok` (raw inputs
  are not in this worktree; §7 figures verified from its output — §8
  block-count/live-byte simulation figures are from the same earlier
  session; the simulation's touched-PMD totals are withdrawn and current
  upper bounds are derived from source geometry/reuse semantics, not
  simulated touched-PMD history — §8.1/§8.2). This is a historical
  cargo-free Node analysis that evaluates code — NOT read-only
  verification.
- Node deterministic simulation: the corrected cargo-free Node seed-1
  simulation passed and yielded the retained §8.1 byte/block figures.
  Earlier inline `node -e` attempts failed with syntax errors (exit 1); the
  exact failed command strings and count are not available (command history
  incomplete). These are NOT allocator tests.
- No cargo test/build/bench/run/doc/Miri/binary/test was ever run in this
  investigation; no Git writes, staging, commit, push, CI sweep, or THP mode
  sweep was run. In the latest notes-only edit NO tests, builds, Cargo,
  rustfmt, or scripts were run.
