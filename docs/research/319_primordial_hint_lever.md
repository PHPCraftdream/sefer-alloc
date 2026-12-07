# 319 — Primordial-hint lever (LEVER319 MADV_HUGEPAGE at bootstrap): research note

Status: research/design note for issue #319. No product source change is
committed; the lever exists only as `docs/perf/p319/lever_g.patch`, applied
runner-side by `.github/workflows/p319-slot.yml.txt`. This note combines the
user-supplied P318 field facts with source evidence read from the tree at
`docs/perf/p319/*` review time. File:line references were verified against the
checkout; the P318 measurement numbers in §9–§11 are carried over as reported
(not re-measured — no measurement was run while writing this note).

## 1. The lever, in one paragraph

LEVER319 adds a single `MADV_HUGEPAGE` advice call on the primordial segment
mapping, issued immediately after the successful 4 MiB reservation and BEFORE
the first header write (`docs/perf/p319/lever_g.patch`, bootstrap.rs hunk; the
patch contains exactly one `LEVER319` marker and exactly one
`segment.advise_huge_pages()` call — both asserted by the workflow). The
advice is gated to Linux/Android and non-`numa-aware`, mirroring the ordinary
small-segment advice path, and is suppressed entirely when the effective
threshold resolves to `0` ("never"). No config knob is added and no existing
config is modified; the only product-code delta is the advice call plus the
plumbing of the candidate threshold into `bootstrap::primordial` and
`AllocCore::new_inner`.

## 2. Patch-internals correctness note (why the re-export cfg matters)

The helper `effective_huge_page_after_candidate` is defined in
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/reserve.rs`
(patch adds it under `#[cfg(not(feature = "numa-aware"))]`, next to
`THP_AFTER` at reserve.rs:37–43). The bootstrap advice call uses it in ORDINARY
PRODUCTION builds (Linux/Android, non-NUMA), not only under
`bench-internals`. The re-export in
`crates/core/sefer-alloc-core/src/alloc_core/small/alloc_core_small/mod.rs`
must therefore be gated `#[cfg(not(feature = "numa-aware"))]` — NOT the
bench-internals group at mod.rs:32 (`huge_page_after`,
`SMALL_SEGMENTS_RESERVED`, `THP_HINTED_SMALL_SEGMENTS`, which genuinely are
bench-internals-only: `THP_HINTED_SMALL_SEGMENTS` exists only under
bench-internals, reserve.rs:31–33). The current patch does exactly this: a
separate `pub(crate) use reserve::effective_huge_page_after_candidate;` under
`not(numa-aware)`, with the bench-internals group left untouched.

## 3. The primordial reservation: exact 4 MiB / 4 MiB alignment

Source evidence:

- `crates/platform/sefer-platform/src/os.rs:80` —
  `pub const SEGMENT: usize = 1 << 22;` (4 MiB). Line 88: `PAGE` comes from
  `aligned_vmem::PAGE` (4 KiB).
- `crates/platform/sefer-platform/src/os.rs:261` —
  `vmem::try_reserve_aligned(usable, SEGMENT)`: the usable span is
  `SEGMENT` bytes and the alignment argument is `SEGMENT`, i.e. the primordial
  is reserved as **4 MiB of usable memory at a 4 MiB-aligned address** (the
  lazy-commit twin is `try_reserve_aligned_lazy(raw_len, SEGMENT, page)` at
  os.rs:202). This is the ONLY OS allocation primitive on the bootstrap path
  (bootstrap.rs comment, near `primordial()`).

A 4 MiB-aligned 4 MiB mapping is exactly two aligned 2 MiB huge-page slots:
`[base, base+2 MiB)` and `[base+2 MiB, base+4 MiB)`. This is what makes a
single `MADV_HUGEPAGE` over the whole mapping meaningful — both halves are
2 MiB-aligned, so the kernel can back either half with a huge page
independently (cf. `advise_huge_pages`, `crates/platform/aligned-vmem/src/api/reserve.rs:105–128`:
`madvise(MADV_HUGEPAGE)` over the usable span; advisory only — contents and
mapping unchanged, kernel may still use ordinary pages).

## 4. Primordial metadata layout and offsets

All offsets from `crates/core/sefer-segment/src/segment/segment_header/segment_header_layout.rs`
(functions cited by line) and the footprint constants from
`crates/core/sefer-segment/src/segment/segment_table/impl_group/table_constants.rs`
and `crates/core/sefer-segment/src/segment/bitmap/state_byte.rs`:

| region | function | line | footprint |
|---|---|---|---|
| header | `SegmentHeader` (page-aligned) | page_map_off, :18–20 | **144 B** pinned ≤ 1 page (segment_header_impl.rs:526,608; layout_asserts.rs:58) |
| page map | `page_map_off` → `bin_table_off` | :18–25 | `PAGES_PER_SEGMENT × 1 B = 1024 B` (descriptors.rs:62) |
| bin table | `state_byte_off` | :32–34 | `BinTable::FOOTPRINT × 2 = 2 × SMALL_CLASS_COUNT × 4 B` (descriptors.rs:173; SMALL_CLASS_COUNT = 49 fine classes, size_classes.rs:21) |
| state bytes | `owner_metadata_end` | :37–40 | `StateByte::FOOTPRINT = SEGMENT / MIN_BLOCK = 4 MiB / 16 = 262144 B` (state_byte.rs:91; MIN_BLOCK = 16, size_classes) |
| registry | `primordial_registry_off = small_meta_end` | :75–77 | `REGISTRY_FOOTPRINT = 4096 × 8 = 32768 B` (table_constants.rs:21,25) |
| hash table | `primordial_hash_off` | :81–86 | `HASH_FOOTPRINT = 8192 × 8 = 65536 B` (table_constants.rs:30,34) |
| own bank | `primordial_bank_off` | :90–95 | `OWN_BANK_FOOTPRINT = 512 × 16 = 8192 B` (table_constants.rs:109,112) |
| free list | `primordial_free_list_off` | :100–105 | `FREE_LIST_FOOTPRINT = 4096 × 4 = 16384 B` (table_constants.rs:40,45) |
| free top | `primordial_free_top_off` | :109–111 | 4 B |
| active-kind index | `primordial_active_kind_off/_end` | :114–121 | 1040 B (`ActiveKindIndex::FOOTPRINT = size_of::<Self>() = 1040`, compile-time assert at active_kind_index.rs:21,25) |

## 5. `primordial_meta_end` arithmetic — exactly 397312 bytes

`Layout::primordial_meta_end()` = page-aligned end of the active-kind index
(segment_header_layout.rs:140–142; `primordial_meta_pages()` = end / PAGE at
:285–287). With PAGE = 4096:

```
page_map_off            = align_page(size_of::<SegmentHeader>)  = 4096
bin_table_off           = 4096 + 1024                           = 5120
state_byte_off          = align8(5120 + 2*196)                  = 5512
owner_metadata_end      = 5512 + 262144                         = 267656
registry_off (small_meta_end, page-aligned)
                        = align_page(267656) = 66*4096          = 270336
hash_off                = align8(270336 + 32768)                = 303104
bank_off                = align8(303104 + 65536)                = 368640
free_list_off           = align4(368640 + 8192)                 = 376832
free_top_off            = 376832 + 16384                        = 393216
active_kind_off         = align8(393216 + 4)                    = 393224
active_kind_end         = 393224 + 1040                         = 394264
primordial_meta_end     = align_page(394264) = 97*4096          = 397312
```

`primordial_meta_end() = 397312` bytes (97 pages; `primordial_meta_pages() =
97`). Payload carving begins at bump = meta_end (bootstrap.rs "Fix up the
header: kind = Primordial, bump = meta_end" near line 298–303 of the file).

Note on the lazy-commit comment: the bootstrap comment block (bootstrap.rs:38–98,
`primordial_meta_end() + ...lazy chunk` language) describes the
`primordial-lazy-commit` INITIAL COMMIT size — `Layout::lazy_initial_commit(
Layout::primordial_meta_end(), page)` at bootstrap.rs:98, i.e. meta_end plus a
first-chunk prefix. That comment refers to the lazy-commit commit window, NOT
to an "alternate meta_end"; `primordial_meta_end` itself is the tight 97-page
value above in every configuration (segment_header_layout.rs:122–142 doc).

## 6. The route sidecar is a SEPARATE reservation

The cross-thread route sidecar (`SegmentDirectory` sidecar under non-NUMA
builds) is not carved from the primordial mapping: it is reserved through the
accounted sidecar primitive — `crates/core/sefer-alloc-core/src/alloc_core/platform/sidecar.rs`
(`AccountedSidecar::reserve(kind, sidecar_size::<T>())`, with the process-wide
`SIDECARS_*` reservation accounting; see also platform/os.rs module doc lines
25–48 and sidecar_stats.rs). Consequence for the lever: the sidecar's pages
are NOT covered by the primordial MADV_HUGEPAGE hint. The sidecar is a
SEPARATE mapping — it is neither optimised nor measured by the hint — but
process RSS as a whole still includes the runtime, the sidecars and every
other mapping in the address space; only the EXPECTED MARGINAL RSS of the
primordial mapping itself (extra resident pages on the primordial region
attributable to the hint) is the lever's own footprint signal, and that is
the quantity the empty-process floor comparison isolates.

## 7. Payload starts inside the FIRST 2 MiB — and so does the whole x1.25 64 B chain

Payload begins at offset 397312 (§5), well inside the first 2 MiB
(2097152 B) of the mapping. The P313-style x1.25 realloc chain starting at
64 B ends at its cap of **96256 B** — with 397312 + 96256 = 493568 B ≪
2097152 B, the entire metadata (397312 B) plus the entire x1.25 chain payload
(96256 B) lives inside the FIRST 2 MiB huge page. The second 2 MiB
(`[base+2 MiB, base+4 MiB)`) is never touched at startup by such a workload;
the lever can therefore raise residency only within the first huge page, and
cannot cause a full 4 MiB claim (§10).

The x1.25 chain shape itself is defined by `examples/p313_fault_probe.rs`
(cell `realloc-x1p25-1mib-copied`, `X1P25_MAX_STEPS = 32` at line 117; the
chain "does NOT reach its 1 MiB target (64 × 1.25^32 ≈ 80 KiB): it stops at
the cap", lines 41–42 — the exact stopped-at size is 96256 B).

## 8. Ordinary paths, counters, and why `ThpAdvice` is a separate large path

- Ordinary small-segment advice: `reserve.rs:289–301` — every ordinary small
  segment from the `huge_page_after()`-th one gets `segment.advise_huge_pages()`
  (`THP_AFTER_SMALL_SEGMENTS = 1`, reserve.rs:37: "the 1st ORDINARY segment …
  the primordial mapping is not an ordinary reservation"). The lever's
  primordial call is a separate, one-shot, mapping-wide decision and does not
  interact with this counter path except through the shared process-wide
  `THP_AFTER` static (first-config-wins, publish at
  lifecycle_parts/lifecycle.rs:217–219, gated `alloc-decommit` at :209).
- Counters: `SMALL_SEGMENTS_RESERVED` (reserve.rs:29) and
  `THP_HINTED_SMALL_SEGMENTS` (reserve.rs:31–33, bench-internals);
  `AllocCore::dbg_huge_page_after_segments()` reads the resolved threshold
  (`alloc_core_core_diag/totals.rs:115–116`). The judge exposes
  `thp_req` (build constant `WJ_THP`, default 1 —
  `examples/g1_wild_judge/enabled.rs:38–44`) and `thp_res`/`thp_hinted`
  (enabled.rs:804–815, bench-internals-gated; real only on the `sefer_pool`
  arm, whose config sets `huge_page_after_segments(THP_N)` at enabled.rs:76).
- `ThpAdvice` is a SEPARATE LARGE path: `advise_fresh_large.rs:169`
  (`ThpAdvice::classify(segment.try_advise_huge_pages_range(0, given))`) with
  eligibility/shares in `crates/core/sefer-policy/src/policy/large_thp_runtime/thp_runtime.rs`
  and the observation/planning modules under `large_thp_observation/`. This is
  the fresh-large-mapping THP machinery, distinct from both the ordinary
  small-segment hint and the primordial one-shot. It matters for the O1
  scoping (§12): g1 `large`-family cells can get huge pages through this path
  INDEPENDENT of the lever, so their AnonHugePages is not a primordial
  activation signal.

## 9. Advice ordering: before the first read/write, zero config, platform scope

The lever's advice sits between "reservation succeeded" and "first header
access" (patch, bootstrap.rs hunk: "issued immediately after the SUCCESSFUL
reservation and BEFORE the first header access (step 2 below writes the header
at offset 0)"). Issuing MADV_HUGEPAGE before any fault in the mapping means
the kernel considers huge backing from the very first touch of the header —
no page is ever faulted in as a 4 KiB page first and later split-merged. The
gate is `any(target_os = "linux", target_os = "android") && not(numa-aware)`
and `effective_huge_page_after_candidate(thp_candidate) != 0`; zero
configuration is required from the user (with no config path the default
`THP_AFTER_SMALL_SEGMENTS = 1` enables it; `SEFER_POOL`-style configs can
disable it with `huge_page_after_segments(0)` — the count-based "from the N-th
segment" semantics collapse to this enable bit because the primordial is not
an ordinary reservation). `Segment::advise_huge_pages` itself is a no-op
outside Linux/Android (`crates/platform/sefer-platform/src/os.rs:567–572`
delegating to `aligned_vmem::Reservation::advise_huge_pages`,
aligned-vmem/src/api/reserve.rs:105–128, where non-Linux/Android returns
false).

### 9.1 Platform scope: why Linux+Android, not Linux-only

The patch gates the advice with
`any(target_os = "linux", target_os = "android") && not(numa-aware)`. This
EXACTLY mirrors the layers it sits on: `aligned_vmem::Reservation::
advise_huge_pages` (reserve.rs:105–128) is compiled for Linux AND Android and
is a `false`-returning no-op elsewhere, and the ORDINARY small-segment advice
call site (`reserve.rs:289–301`) carries NO OS `cfg` of its own — it relies
on that platform-level no-op. The ordinary path is therefore NOT
Linux-only, so restricting the primordial hint to Linux alone would be
INCONSISTENT with it; Linux+Android is the correct, consistent scope (the
workflow measures Linux; Android behaviour is simply the same no-op
boundary).

### 9.2 Concurrency: best-effort semantics under racing first bootstraps

The effective threshold is the value READ AT RESERVATION TIME
(`effective_huge_page_after_candidate`, reserve.rs patch hunk: the
process-wide `THP_AFTER` static governs once published, otherwise the
candidate of the config materialising THIS core, otherwise the default 1).
First-config-wins is preserved for the PUBLISHED process-wide state
(lifecycle.rs publishes the first config's threshold and later configs
conflict), but under CONCURRENT first bootstraps with DIFFERENT configs the
static publication itself can race: the published value comes from whichever
bootstrap publishes first, and the primordial hint on a racing bootstrap may
reflect THAT bootstrap's own candidate rather than the eventually published
value. This is deliberate BEST-EFFORT semantics; the note does NOT claim
strong first-config-wins advice for the hint under racing first bootstraps.
In one line: the candidate is read ONCE, at reservation time, as a plain
best-effort snapshot — so racing initializers have NO first-config-wins
guarantee for the primordial hint itself, only for the eventual published
process-wide threshold.

### 9.3 No product THP-mode precheck

No syscall-global THP-mode check is added to the product: `MADV_HUGEPAGE` is
advisory and never guarantees a huge page (the kernel may stay on 4 KiB
pages under `never`, misalignment, or memory pressure). Activation is
therefore asserted OBSERVATIONALLY in the measurement, not pre-checked:
CI reads and requires the global `always [madvise] never` mode (workflow
step, read-only), and the O1 oracle requires observed `AnonHugePages > 0`
on the lever arm (§12). The product code path contains no THP-mode probe.

## 10. Startup residency bound for a 100 KiB heap (and why the second 2 MiB stays untouched)

Take the P318-style minimal heap (100 KiB live). IMPORTANT scope correction:
the primordial mapping's `[base, base+4 MiB)` is the VIRTUAL reservation size
(§3) — it is NOT a statement about bytes or pages actually touched. What the
bootstrap actually writes at startup, OUTSIDE `miri`, is bounded and PARTIAL:
the metadata byte init is skipped (bootstrap.rs:167–181, `cfg(miri)`), the
full-hash zero fill is skipped (bootstrap.rs:192–224), and the free-list zero
fill is skipped (bootstrap.rs:254–289); only the header plus the small
metadata structures actually accessed are written, followed by the 100 KiB
payload pages — still inside the first 2 MiB (§7). The metadata ADDRESS
interval ends at 397312 (§5); that interval length is an address bound, NOT a
count of written bytes — it must NOT be read as "all metadata bytes were
written" or "~500 KiB actually written"; outside miri most of those bytes are
never stored.

Under the lever, MADV_HUGEPAGE is ADVISORY (§9.3): it does not guarantee a
2 MiB backing page. IF the kernel grants a huge page (THP mode `madvise`,
alignment, no memory pressure), the first touch faults in the WHOLE first
huge page `[base, base+2 MiB)`, so up to 2 MiB could become RESIDENT even
though far fewer bytes were actually written — this is the RSS-floor cost the
C5 criterion (≤ 2.1 MiB median difference) bounds. If no huge page is
granted, residency is just the touched 4 KiB pages; no 2 MiB backing is
guaranteed by the lever. The SECOND half of the 4 MiB virtual range,
`[base+2 MiB, base+4 MiB)`, stays untouched by a 100 KiB heap in the small
case, so the process does NOT pay a full 4 MiB claim; where a huge page IS
granted, AnonHugePages for the lever empty cell is expected to read 2048 KiB
(one huge page), not 4096 KiB. (The 2048/4096 split is a structural
consequence of §3 + §5; the measured values live in the P319 run artifacts,
not in this note.)

## 11. P318 evidence carried into the decision thresholds

User-supplied P318 facts (AMD = 3× AMD 7763 hosts, 9V74/9V45 runners; Intel =
8573C):

- 4 runs total; the 3 AMD runs SATISFY the pre-fixed acceptance criterion;
  the Intel 8573C run REJECTS the Intel condition: b − c = 95158 ns is LESS
  than a − c = 202858 ns, so the predicate "b − c is not less than a − c"
  (the condition that would excuse a lever win only on hosts where the
  huge-page path is comparatively expensive) does NOT hold there. That is
  exactly why the Intel line is rejected: the lever's relative advantage
  (b − c) is smaller than the mimalloc gap (a − c) on this host, so the
  shortfall is not attributable to a slow huge-page path and the Intel
  acceptance condition fails.
- Sefer is faster than mimalloc by ~48 us/chain (P313 chains) — this figure is
  specifically from the Intel 8573C run.
- mimalloc x1.25 ratio ~1.25×: ~289 us/chain on Intel vs ~114 us on AMD 9V45
  (consistent with the AMD/Intel split in the C1/C2 thresholds:
  X125_AMD = 0.80 vs X125_INTEL = 1.03 — see `p319_reducer.py`).
- **Mechanism unresolved**: P318 established the effect and the host split,
  but not WHY the Intel host behaves differently. P319's paired schedule and
  the raw-recorded `ru_minflt`/`ru_majflt` are designed to keep fault-count
  evidence on the table, but the mechanism question stays open until the P319
  artifacts exist.
- P318 fault accounting: 143 faults = 231923 ns for the baseline path; ONE
  fresh advised 2 MiB touch = 52849 ns; the measured fault-vs-hugepage gap
  is **112121 ns** (supplied directly as a measured x1.25 gap, not derived
  here). These are three SEPARATELY reported P318 quantities; they are NOT
  arithmetically equated in this note, and no subtraction such as
  231923 − 52849 is asserted to reproduce 112121. This is the single number that motivates the
  whole lever: if the primordial advice converts 4 KiB faults into one huge
  backing at startup and in the x1.25 chain, the expected win is on this
  order, and the Intel rejection above is exactly what an insufficient win on
  a slower-hugepage host looks like.
- P313/P315 AnonHugePages findings (carried as expectations, gated as O1):
  the advised arm shows nonzero AnonHugePages where the huge path is actually
  exercised, and the unadvised arm reads 0 on the primordial-only workload —
  which is why O1 is asserted STRICTLY only for the x1.25 p313 cells and the
  empty primordial cell (§12).
- Explicitly UNMEASURED, and not claimed anywhere: THP `always` (there is
  deliberately no always arm — the workflow refuses to run on any global mode
  other than `[madvise]`), the global-allocator route beyond the tested
  judge arms, and other hosts (only AMD 7763 / Intel 8573C classes are
  covered by the P318 runs; the P319 workflow classifies the host
  case-insensitively from the model name — `p319_reducer.py --vendor auto` —
  and applies the matching threshold, never hardcoding "amd").

## 12. O1 scoping: assert activation ONLY where the source establishes it

The lever can only cause a primordial-mapping residency change. Cells where
AnonHugePages is a LEVER signal:

- p313 `realloc-x1p25-1mib-copied` / `-warm`: the whole chain is primordial
  payload (§7) → strict lever > 0, base == 0.
- empty primordial one-small-allocation: primordial only → strict lever > 0,
  base == 0.

Cells where it is NOT a lever signal (median reported, never gated):

- g1 `wild/phase/grow64/growmix/large` and p313 z1m/x2 cells: ordinary
  small segments get their own hints from the FIRST ordinary segment on
  (threshold 1, reserve.rs:37,289–301) in BOTH trees, and `large` cells can
  additionally take the `ThpAdvice` fresh-large path (§8) — either can
  independently collapse or raise AnonHugePages regardless of the lever.
  Asserting `base == 0` there would falsely fail on ordinary-path hints.
- x2-4MiB: routed through the large machinery, not the primordial; nothing in
  the source establishes primordial activation for it, so it is not included
  in O1 (it may be added only if a future source analysis establishes it).

The reducer implements exactly this split (`O1_STRICT` in `p319_reducer.py`;
all other cells appear in the report's AnonHugePages-medians section).

## 13. Contract enforcement summary (driver/reducer/workflow alignment)

### 13.1 Acceptance criteria — numbers EXACTLY as the reducer implements them

| # | criterion | metric | threshold / condition |
|---|---|---|---|
| C1/C2 | p313 x1.25 cold+warm, lever/base ns/op ratio | paired per-rep log ratio, mean with 95% Student-t CI | point AND 95% UPPER CI <= 0.80 (AMD) / <= 1.03 (Intel); >= 9 reps; NO_DATA unless every rep 1..9 × 6 permutations has a positive finite ns/op on BOTH arms (fail-closed) |
| C3 | g1 wild/phase/grow64/growmix/large, lever/base ns_per_op | paired per-rep log ratio | point AND 95% upper CI <= 1.03; >= 9 reps; same fail-closed NO_DATA completeness rule as C1/C2 |
| C4 | peak RSS, every timed cell (p313: wait4 `ru_maxrss_kb`; g1: judge-reported `peak_rss`) | lever/base median of per-rep ratios | median <= 1.10; NO_DATA unless all 9 reps present AND every per-rep lever AND base peak RSS > 0 |
| C5 | empty RSS floor | paired per-ORDINAL lever−base ru_maxrss diff | median <= 2.1 MiB |
| C6 | empty startup wall time | paired per-ordinal lever−base wall_ns diff (E6 treats wall_ns absent on ANY record as a violation, so a partial set can never silently reduce the median) | median <= 100 us |
| O1 | activation, STRICT cells only (p313 x1.25 cold/warm + empty primordial) | AnonHugePages medians | lever median > 0 AND base median == 0; all other cells reported, never gated |
| O2 | config oracle | config family, sefer_pool arm | thp_req == thp_res == 1 for BOTH base and lever, identical across trees |

(`X125_AMD = 0.80`, `X125_INTEL = 1.03`, `TIME_RATIO = 1.03`,
`RSS_RATIO = 1.10`, `EMPTY_RSS_DIFF_MIB = 2.1`, `EMPTY_START_DIFF_US = 100.0`,
`EXPECTED_THP = 1` in `p319_reducer.py`; any number in this table drifts
from the reducer, the reducer is wrong or this table is stale — they were
checked equal at review time.)

### 13.2 Build/contract alignment

- The workflow builds NINE comparison binaries — judge_base/judge_lever,
  probe_base/probe_lever, empty_base/empty_lever, empty_mi,
  config_base/config_lever — each base binary FIRST from the untouched
  checkout, each into its OWN isolated `CARGO_TARGET_DIR`, copied and hashed
  immediately; the tree is verified byte-identical to the checkout before
  the lever build (no source/target overlap), and all nine hashes are
  validated PAIRWISE DISTINCT (base/lever differ by the LEVER319 line;
  config binaries differ additionally by features). A per-build
  `bin_manifest.txt` records the ACTUAL sha256 AND mtime of every copied
  binary; `bin.sha256` (sha256sum format) stays the driver/reducer contract.
  The g1/p313 `mi` arm launches the BASE comparison binary with the runtime
  arm token `mi`; config binaries are never used as timing data.
- The config family uses dedicated `config_base`/`config_lever` binaries
  built with `production,internals,bench-internals,alloc-decommit` so
  `thp_req`/`thp_res` are real counters (§8); the plain `sefer` judge's
  literal zeros are never accepted as config proof; the empty family carries
  no config counters and none are required. The driver preserves the
  config judge's actual stdout (RESULT diagnostics plus the single JSON
  line) verbatim in the record but parses the JSON line specifically for
  `thp_req`/`thp_res`.
- mimalloc routing: g1/p313 `mi` arm = BASE binary with runtime token `mi`;
  empty `mi` arm = dedicated `empty_mi` twin (separate hash, `mi-empty`
  expectation key in the reducer).
- Child stdout schema: g1, p313 and empty stdout must be EXACTLY ONE
  nonempty JSON line (source schemas: `examples/g1_wild_judge/enabled.rs`
  ~985; `examples/p313_fault_probe.rs` emit() — `thp_config` is JSON null in
  the production probe build, `realloc` exactly six fields with
  `copied_bytes` always null, `sefer_stats` object-or-null;
  `docs/perf/p319/p319_first_alloc.rs.txt` — including `vsize_kb`, the
  /proc/self/statm FIRST field, which is VIRTUAL size, NOT resident RSS:
  the C5 RSS evidence is wait4 `ru_maxrss`). The shared
  `p319_records.validate_stdout` enforces this in BOTH the driver (before a
  record is written) and the reducer (E6), which also requires nonzero
  `ru_maxrss_kb` on every record; negative selftest controls cover a
  non-null `thp_config` string, a zero `ru_maxrss`, and an extra stdout
  line.
- THP verifier accepts the current `[madvise]` token inside
  `always [madvise] never`; nothing ever writes THP sysfs.
- The workflow generates the report with `--report-only` (always exit 0),
  uploads with `if: always()`, and only then gates: `--check` (reads the
  EXISTING report bytes BEFORE any write and never overwrites; byte-identity
  against the regenerated decision) followed by `--gate` (hard fail on any
  criterion violation, enforcement problem or missing evidence). No
  `|| true`; no green false pass on missing evidence.
- The performance grid stays 6 permutations × 9 reps × 3 arms per family cell;
  the empty schedule stays 50 triples per arm (48 full permutation cycles +
  2 remainder triples using permutation indices 0 and 3, so every arm lands
  in two DISTINCT positions across the extras and the per-arm position
  counts are exactly 16/17/17 — no arm-position pair repeats within the
  extras); duplicate slots are hard errors in
  the driver and flagged (never silently overwritten) in the reducer; the
  reducer aggregates per-rep means over ALL six permutations (no perm-0
  preference) before the paired log ratios; checksum equality and grid
  completeness are enforced; the reducer's positive selftest fixture is built
  with the same `p319_records.build_record` the driver uses, and negative
  controls cover checksum mismatch, missing permutation, missing arm,
  duplicate slot, bad binary hash, config drift/oracle failure and a bad
  decision.
- The empty-cell template `docs/perf/p319/p319_first_alloc.rs.txt` is NOT
  autonomous: it does `use sefer_alloc::SeferAlloc;`, so a standalone
  `rustc`-against-prebuilt-metadata compile check is NOT applicable to it —
  it is only ever compiled by the workflow as a workspace example
  (`cargo build --release --example p319_first_alloc --features
  alloc-global`) and removed again runner-side.

## 14. Open items

- The Intel mechanism question (§11) remains the blocking unknown for a
  one-threshold-ships-everywhere decision; P319's Intel-class run (via
  `--vendor auto`) is the instrument for it.
- The up-to-2 MiB startup residency bound (§10) is structural, but the actual
  empty-cell RSS delta distribution is a P319 measurement (C5), not a claim
  of this note.
- Whether x2-4MiB should join O1 strict (§12) is deliberately deferred until
  a source-level argument exists.

## 15. Ghost-checks G0 coverage: the patch ADDS an atomic site — run the inventory on the MEASUREMENT branch

`lever_g.patch` introduces a NEW atomic operation site that does not exist on
the clean tree: `THP_AFTER.load(Ordering::Relaxed)` inside the new
`effective_huge_page_after_candidate` (reserve.rs hunk; the bootstrap hunk
calls that helper, so the load is reachable from the primordial advice
decision). Consequences, stated precisely:

- `node scripts/ghost_inventory.mjs --check` MUST be run on the measurement
  branch AFTER applying `lever_g.patch`. A local run against the clean tree
  does NOT cover the new site and therefore does NOT evidence that the
  patched code passes G0; this note must NOT be read as claiming a passing
  ghost check for patched code.
- The site is expected to be claimed by the `counter/statics` scope
  (`docs/verification/ghost-rules.json`, scope `id: "counter/statics"`,
  lines 1346+): class `counter`, files `crates/**/src/**`, Relaxed
  orderings, receiver `^(.*::)?[A-Z][A-Z0-9_]*(\[.*\])?$` — `THP_AFTER`
  matches this selector MECHANICALLY. IMPORTANT caveat, stated plainly:
  `THP_AFTER` is NOT a statistics counter — it is a publish-once
  CONFIGURATION static (the resolved huge-page threshold sentinel). The
  scope's stated reason is `counter`/diagnostics, so the semantic fit is
  QUESTIONABLE even though the selector matches. The parent MUST inspect
  the patched-branch inventory output (`scripts/ghost_inventory.mjs`
  report) and update the scope classification if the reviewer rules that a
  configuration static does not belong under `counter/statics`; this note
  does NOT pre-decide that classification.
- MANDATORY instruction: on the measurement branch, AFTER applying
  `lever_g.patch`, run `node scripts/ghost_inventory.mjs --check`. A run
  on a CLEAN checkout (including any run performed while authoring this
  note) does NOT cover the new site and covers ONLY the unpatched
  baseline; it is NOT evidence that the patched code passes G0.
- Limitations of any clean-tree ghost run, classified explicitly: (1) it
  validates the pre-patch baseline only — the new
  `THP_AFTER.load(Ordering::Relaxed)` site does not exist in its input;
  (2) this task does not modify any product source in tree, so a patched
  in-tree run is impossible here and the patched-branch check remains a
  runner-side obligation; (3) therefore NO pass/fail claim about the
  patched tree is made or implied anywhere in this note.
- The commit that carries the patch must carry a concrete invariant trailer
  naming that scope, in the established form (docs/GHOST_CHECKS_PLAN.md §5.1)
  — NOTE the trailer is conditional on the parent confirming the scope
  classification above:

    Invariant-Check: counter/statics
      Change: new Relaxed load of the THP_AFTER static in
        effective_huge_page_after_candidate (reserve.rs), read once by the
        primordial MADV_HUGEPAGE decision in bootstrap.rs; no write path is
        added.
      Why: THP_AFTER is a publish-once CONFIGURATION static (UNSET sentinel,
        then a single publish of huge_page_after_segments), not a statistics
        counter; the counter/statics scope matches it mechanically, and the
        semantic fit is subject to parent review of the patched-branch
        inventory. The primordial hint decision only needs a best-effort
        snapshot of the enable bit at reservation time — no protocol
        publication depends on this load, so Relaxed is sufficient and
        matches every existing THP_AFTER site under the same scope.
      Covered-by: ghost:counter/statics,
        scripts/ghost_inventory.mjs --check run on the PATCHED measurement
        branch (mandatory; a clean-checkout run covers only the baseline),
        existing reducer selftest O2/thp
        default-assertions (docs/perf/p319/p319_reducer.py).

- The clean-tree inventory was NOT rerun as part of writing this note; if it
  is rerun, its output documents ONLY the unpatched tree and must be kept
  clearly separate from any claim about the patched tree.
