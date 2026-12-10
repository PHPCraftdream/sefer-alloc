#!/usr/bin/env python3
"""P400 stage 2: machine-independent model of the g1_wild_judge `large_dense`
scenario (seed 1, scale 1) under the sefer allocator Large-THP machinery and
under mimalloc, compared against P381 whole-run judge counters, plus a
companion CSV + generated-report-block writer.

Everything here is derived from repository source and from MEASURED NUMBERS
TRANSCRIBED INTO THIS FILE (embedded constants with explicit provenance); no
external file is read at runtime and no machine-specific path appears.

Source derivation (verified against the current tree before writing):

- Scenario & RNG: examples/g1_wild_judge/scenarios.rs
    `large_dense` (scenarios.rs:253-275): initial wave allocates
    log_size(64 KiB, 32 MiB) blocks while live payload < GiB * scale; then
    5000 replacements (one free + one alloc each, r.below(v.len()) victim);
    each fresh block's 4 KiB pages are touched once (touch_pages,
    scenarios.rs:30-42, PAGE = 4 << 10), writing payload[0 .. size) in
    ASCENDING page order.
  - Rng (scenarios.rs:44-64): xorshift64 with multiplier 0x2545F4914F6CDD1D;
    seed is `seed | 1` (enabled.rs:306); `below(n)` = ((next>>32)*n)>>32;
    `log_size` = exp-interpolated, clamped. Draw order in large_dense:
    wave log_size draws, then per replacement: below(v.len()), log_size.
  - ops = N_wave_allocs + 5000 frees + 5000 allocs + N final frees
    = 2N + 10000 (enabled.rs:225-257 Run::alloc/Run::free both bump ops).
    The replay below produces N = 187, hence ops = 10374, matching every
    P381 judge record for the scenario.
- sefer Large geometry: crates/core/sefer-alloc-core/src/alloc_core/large/alloc_core_large.rs
  - SEGMENT = 1 << 22 (4 MiB) (crates/platform/sefer-platform/src/os.rs:80);
    without `exact-span-large` (NOT enabled by the p381 slot build features
    "production internals bench-internals alloc-decommit",
    docs/perf/p381/p381_slot.yml build step) the usable span is
    ceil((payload_offset + size) / SEGMENT) * SEGMENT
    (alloc_core_large.rs alloc_large, not(exact-span-large) arm).
  - Span ROOT is 2 MiB aligned; payload_offset = size_of::<SegmentHeader>()
    (= 136 bytes) rounded up to the runtime page (4 KiB) -> 4096
    (alloc_core_large.rs::large_payload_offset for align < SEGMENT; the
    payload offset is EXACTLY the aligned header size, alignment padding is
    zero for align <= page). Payload STARTS at root + 4096, i.e. one 4 KiB
    page INTO the first 2 MiB granule; this script computes EXACT aligned
    intersections per block and never assumes pieces*2MiB of overlap.
- sefer Large cache (production features: `production` = ... + large-cache-adaptive
  + small-pool-adaptive, Cargo.toml:479; large-cache-adaptive -> large-cache-extended):
  - LARGE_CACHE_SIZE_FACTOR = 2 (alloc_core_impl.rs:138): a cache HIT accepts
    a slot with usable_size in [usable, 2*usable], best-fit SMALLEST
    (alloc_core_large.rs:349-390). This is the "fixed reuse factor 2".
  - Slots: 8 base (LARGE_CACHE_SLOTS) + 248 extension slots under
    `large-cache-adaptive` (256 in total; LARGE_CACHE_EXTENDED_SLOTS,
    large_cache_extended.rs:120-138). The extension's ADDRESSABLE capacity
    (`active`) starts at 0 under the adaptive policy
    (large_cache_extended.rs:194-200) and grows/closes dynamically from the
    AdaptiveState learned extra and wall-clock decay intervals
    (large_cache_adaptive.rs:239-260, 277-307) — INCLUDING in the explicit-budget
    arms: `large_cache_try_grow_slots` is not disabled by an explicit budget.
    The active-capacity trajectory, eviction order (seq-based, not index FIFO)
    and release points therefore depend on wall-clock state that source reading
    cannot reconstruct. **No cache-affected variant below is claimed to be the
    exact production policy; all cache variants are idealized bounds.**
  - Budget: for the production default arm `b` the effective admission budget is
    **null** — `large_cache_effective_budget` returns None while the adaptive
    policy is on and the caller set no explicit budget
    (large_cache_adaptive.rs:266-274). A null effective budget means ADAPTIVE
    admission, NOT a 256 MiB hard cap (P381 design section 1.1 states this
    explicitly; the 256 MiB saved-budget readback is not an admission cap).
  - Arms with an explicit cap (cache1g/cache2g) set budget_bytes AND headroom to
    the cap; their ADMISSION TESTS are source-readable (deposit needs a free
    addressable slot AND used + usable <= budget, else the oldest slot is evicted
    in a loop, alloc_core_large.rs:929-963; decay releases above the headroom
    target), but the dynamic `active` capacity and the adaptive release behavior
    are still NOT reconstructed, so even these arms are idealized bounds here.
  - Decommit: a DEPOSIT and a cache HIT both KEEP the reservation committed;
    bytes leave the cache only via eviction, refusal or decay release
    (`release_large_mapping` = munmap).
  - Physical geometry is carried, never recomputed: a cache HIT reuses the slot's
    own `usable_size` (alloc_core_large.rs:421-427, bug #134; `span_usable` is
    carried forward from the CACHED slot, NOT recomputed from the new size), and
    a deposit reads `hdr.span_usable` (mem_impl.rs:507) — the physical span of
    the ORIGINAL reservation, which can exceed `sefer_usable_span(new_size)`
    when the hit window admitted a larger span.
- Fresh Large reservations only get THP advice:
    advise_fresh_large.rs:81-88, 118-121 (never for a cache hit or in-place
    growth).
- Default resolved tuple (thp_tuple.rs / large_thp_mode.rs / thp_extent.rs):
    mode = Always on supported Linux, min_bytes = 8 MiB (thp_tuple.rs:68
    "Default minimum block: 8 MiB"), extent = PayloadPrefix (default,
    thp_extent.rs:27), origins = Both, share = 1 for Always (thp_advice.rs:63).
- Eligibility: ThpAdvice::eligible = request_size >= min_bytes for Always
    (thp_advice.rs:52-57). Below-minimum (<8 MiB) requests get NO positive
    THP advice and are LEFT ALONE (no advice, no NOHUGEPAGE pin) whenever a
    minimum eligible span (12 MiB rounded) can be served; the reserved
    capacity can always serve it here (advise_fresh_large.rs:169-183), so
    nothing is done for those mappings. What the KERNEL then does with an
    unadvised mapping is NOT decidable from allocator source; the two
    predeclared hypotheses H1 and H2 below are exactly the two poles.
- CACHE-HIT ADVICE PERSISTENCE (rev E, zero-trust fix): `advise_fresh_large`
    runs ONLY on the fresh slow path (alloc_core_large.rs:745); the cache-hit
    branch (alloc_core_large.rs:331-546) rewrites size/align/bump/payload
    fields but NEVER touches advice or `thp_charge` (debug-asserted at
    alloc_core_large.rs:471-477). The VMA's madvise state — the MADV_NOHUGEPAGE
    pin of a sub-minimum mapping, or the MADV_HUGEPAGE range of an eligible
    one — therefore PERSISTS on the cached reservation and is carried into
    every reuse, regardless of the new request's size or eligibility. A hit's
    mapping policy is the ORIGINAL reservation's, possibly aliased to a
    different logical size (span rounding means the original request size can
    be << or > the reused request's size within one segment). The model now
    stores `pinned` + `adv_windows` per CacheSlot (mapping-specific state) and
    derives a hit's residency from that state; no advice is (re)issued on hit,
    and the slot's advised extent is never extended beyond the original range.
  - PINNED HIT RESIDENCY (rev F): a pinned mapping has NO huge resident
    windows, so on reuse every NEWLY touched page faults as an individual
    4 KiB page — including pages that fall inside fully-touched 2 MiB windows
    (those windows are not huge-resident for a pinned mapping; representing
    them window-wise would under-count the re-faults). Previously touched
    pages of the pinned mapping stay resident and do not re-fault.
- Advised range: extent PayloadPrefix -> advised_span = min(payload_end,
    usable_span); then 2 MiB granule floor (GRANULE = 2 MiB, thp_advice.rs:19-20;
    advise_fresh_large.rs:201-213). The advised range starts at the span root
    (offset 0), not at the payload.
- Small/Large ROUTING (rev D): the workload sizes 64 KiB..32 MiB straddle the
  small-path boundary. SMALL_MAX = SIZE_CLASS_TABLE[TABLE_LEN-1] with
  MIN_BLOCK=16, growth 5/4, GEO_COUNT=40, nine extras up to 16 KiB and NO
  medium-classes in `production` (size_classes.rs:100-165, 248; the doc example
  in crates/primitives/size-classes/src/lib.rs:157-162 states max_class =
  258752 for exactly this configuration). SMALL_ALIGN_MAX = 16
  (size_classes.rs:99). The judge allocates with align 16, so requests
  <= 258752 go to the SMALL free-list path: they NEVER take alloc_large, THP
  advice or the Large cache. The script replays the RNG, classifies every
  request, models ONLY the Large route, and reports the Small-route request
  count and touched bytes explicitly as an unmodeled contribution.
- Fresh Large below the 8 MiB advice threshold are NOT "left alone": with
  `large-reserved-capacity` OFF (not in `production`, Cargo.toml:479),
  reserved_capacity == usable (alloc_core_large.rs:616-630, not(feature) arm),
  so advise_fresh_large.rs:169-183's can_serve_minimum test
  (minimum_eligible_span = ceil((4096 + 8 MiB) / 4 MiB) * 4 MiB = 12 MiB vs
  usable <= 8 MiB) FAILS for every sub-8 MiB fresh Large mapping -> the mapping
  gets `MADV_NOHUGEPAGE` (disable_thp_best_effort). A pinned mapping cannot be
  promoted by the kernel in ANY THP mode (kernel VMA flag; model assumption
  from kernel source, not from this repository). This is SOURCE-DERIVED, not
  hypothesis: sub-8 MiB fresh Large mappings fault per touched 4 KiB page
  under EVERY hypothesis below, and cache reuse keeps the pin (madvise state
  persists on the VMA; see CACHE-HIT ADVICE PERSISTENCE above). Conversely an
  eligible ORIGINAL mapping (>= 8 MiB) that later serves a smaller sub-8 MiB
  hit keeps its advised range: the reused mapping is NOT pinned retroactively.
  Which aliasing actually occurs is HISTORY-DEPENDENT: the best-fit window
  (usable <= slot.usable <= 2*usable) can admit a slot whose original advice
  policy and advised extent differ from what the new request would receive
  fresh. The model tracks these `policy_divergent_hits` explicitly and treats
  them as the dominant remaining uncertainty; no exact adaptive policy or
  full-minflt comparator exists, so all cache-affected fault counts are
  EXCLUDED from the +/-25% comparative below (delimiting ratios only).
- HYPOTHESES (system-THP-mode poles for the ADVISED mappings; each kernel
  behavior below is a labeled model assumption, cited where possible):
    H1 "madvise-like": only ADVISED windows fault as one huge event; every
        touched page outside the advised range faults as 4 KiB — including
        pages of FULLY-touched unadvised windows (no huge event there).
    H2 "always-like": every touched 2 MiB window fully inside the mapping's
        anon VMA faults as one huge event (fault-time THP maps the whole PMD
        window when it fits the VMA — kernel behavior assumption); sub-8 MiB
        pinned mappings stay per-page. NO partial-window huge events.
    H3 "idealized geometry": H2 accounting with payload assumed AT the span
        root (windows = ceil(size / 2 MiB), root-relative ideal window ids
        0..count-1, ascending first-touch order ignored). Never mixed with
        H2's exact root coordinates.
  All three are CONDITIONAL BOUNDS; none is confirmed or refuted by the
  comparison because the measured counter is process-wide (see metrics
  below) and the cache policy is not reconstructed.
- The measured `faults` counter is WHOLE-PROCESS minor faults:
  metrics.rs:97-113 reads /proc/self/stat field 10 (minflt) on Linux —
  a LIFETIME cumulative count including binary/libc/stack/heap startup, the
  Small free-list path, and the final frees. Comparing Large-route model
  events to it is therefore INCOMPLETE/INVALID as a full-run identity; the
  comparison below only delimits the model poles against the counter.
- mimalloc (read-only cargo-registry sources, libmimalloc-sys 0.1.49 +
  mimalloc 0.1.52): build.rs:8-12 selects the v3 source tree unless the
  `v2` cargo feature is set; the P381 build sets no such feature, so the
  artifact is mimalloc v3 (the earlier v2 description applied to the wrong
  tree). v3 layout (v3/include/mimalloc/types.h): arena slices 64 KiB
  (MI_ARENA_SLICE_SHIFT 17 fallback 13+MI_SIZE_SHIFT), small pages 64 KiB,
  medium 512 KiB, MI_LARGE_PAGE_SIZE 4 MiB; huge blocks are served from
  arenas, not dedicated segments. THP: prim/unix/prim.c:414-425 calls
  madvise(MADV_HUGEPAGE) at mmap time only when mi_option_allow_thp is
  enabled (default 1, options.c:177) AND _mi_os_canuse_large_page(size,
  alignment) holds — v3 os.c:80-84 requires size AND alignment to be exact
  multiples of the large-page size (2 MiB on Linux). try_alignment comes
  from _mi_os_good_alloc_size (os.c:88-97: >=2 MiB -> 1 MiB/4 MiB steps),
  so fresh OS mappings of multi-MiB reservations can get MADV_HUGEPAGE;
  sub-2 MiB mappings cannot. No per-block counter model of v3 is attempted:
  placements, purging (minimal_purge_size) and arena reuse are not
  reconstructible from source alone, so the mi arm stays measurement-only.
  Measured mi: faults 1127/1130.0/1133; anon_huge_peak 1893728256 B /
  peak_rss median 1898166272.0 B = 1893728256/1898166272 = 99.77%.
- P380 perf-SAMPLED profile events (P380, quoted in
  docs/perf/P381_DENSE_LARGE_PARITY_DESIGN.md:11, "[Owner-provided main
  evidence; not locally verified]"): sefer b 1266 vs mi 289 sampled faults.
  These are SAMPLED profile events of unknown sampling period; kept ONLY as
  labeled context, never multiplied by 4 KiB, never used as a comparator.

MEASURED evidence embedded below (provenance, no external path):
  P381 raw.jsonl per-run judge records for scenario `large_dense`, run id
  48385401982, ten repetitions per arm. Whole-run counters (full judge
  record): `faults`, `ops`, `anon_huge_peak`, `peak_rss`, `anon_huge_end`.
  ops = 10374 in every record, matching the model's 2N + 10000 with N = 187.

PREDECLARED HYPOTHESES (fixed BEFORE comparing to the measured counts;
tolerance +/-25% relative on the median measured count, predeclared, no
tuning of any model constant to force a match). Definitions (rev D, lossless
geometry): `windows` = the 2 MiB windows that cause ONE huge fault under the
hypothesis; `pages` = touched pages whose window is NOT represented as a huge
event (they fault as individual 4 KiB pages). A window and its pages are
never both counted. Only FULLY ALIGNED 2 MiB windows can host one huge event;
a window partially covering the payload's end stays 4 KiB under H1:

  H1 "madvise-mode pole": advised windows (2 MiB granule floor of
      payload_end, from the root) that intersect the touched range fault as
      ONE huge event each; every touched page outside the advised range
      faults as 4 KiB, including pages of FULLY-touched unadvised windows.
      Sub-8 MiB fresh Large mappings are MADV_NOHUGEPAGE-pinned (source-
      derived, see header) and fault per 4 KiB page under every hypothesis.
  H2 "always-mode pole": every touched 2 MiB window fully inside the
      mapping's anon VMA faults as one huge event (fault-time THP maps the
      whole PMD window; kernel behavior assumption); pinned sub-8 MiB stays
      per-page. NO huge event for a window the pin excludes.
  H3 "idealized geometry pole": H2 accounting with the payload assumed AT
      the span root (windows = ceil(size / 2 MiB), root-relative ideal ids
      0..count-1, ascending first-touch order ignored). Its resident window
      ids are kept in the SAME ideal coordinate space, never mixed with H2's
      exact root coordinates. The known touch pattern is ascending; H3 does
      NOT vary it — it only removes the root+4096 offset and exact-window
      arithmetic from the count.

Cache budgeting is modeled as follows: ALL cache variants are IDEALIZED BOUNDS,
never the exact production policy (see the header: dynamic `active` extension
capacity, seq-based eviction order and wall-clock adaptive releases are not
reconstructed, including in the explicit-budget arms). Each cache variant runs
the fixed-geometry idealization: 8 base + 248 extension slots ALL addressable
(real `active` starts at 0 and grows dynamically), factor-2 best-fit hit window,
byte cap where the arm sets one (None for the `b` ceiling), oldest-slot eviction
idealized as lowest-index FIFO (real order is seq-based), deposits/hits keep
residency, per-slot 2 MiB-window/4 KiB-page residency tracked so a cache hit
faults only for pages not already resident. The `b` ceiling variant is a
HYPOTHETICAL retention upper bound and is NOT proven to be a mathematical
maximum. Consequently the H1/H2/H3 fault comparisons below are CONDITIONAL
BOUNDS / NOT DECIDABLE, never confirmations or refutations.

Comparator honesty: the model counts fault EVENTS with MIXED weights (one
event per huge-page fault resolving 2 MiB, one per 4 KiB page fault); the
measured `faults` is a whole-run fault COUNT from the judge record. Both are
fault counts; no byte multiplication is done on either side. Absolute
agreement is checked at the predeclared +/-25% tolerance and, when it fails,
the script says so and reports the hypothesis UNCONFIRMED. Unknowns are never
tuned to force a match. If a hypothesis fails, the deliverable STOPS at
diagnostics: no prototype is proposed on an unconfirmed mechanism.

Run:  python -B -I docs/perf/p400/p400_model.py
Writes: docs/perf/P400_LARGE_DENSE_THP_TAIL_RESEARCH_summary.csv
        docs/perf/p400/p400_generated_block.md
"""

import csv
import math
import os
import sys

# ---------------------------------------------------------------- constants
KIIB = 1024
MIB = 1024 * KIIB
GIB = 1024 * MIB
PAGE = 4 * KIIB            # scenarios.rs:22
GRANULE = 2 * MIB          # thp_advice.rs:20
SEGMENT = 4 * MIB          # sefer-platform/src/os.rs:80
HDR_SIZE = 136             # SegmentHeader layout (segment_header_impl.rs:275 ff.)
PAYLOAD_OFFSET = (HDR_SIZE + PAGE - 1) // PAGE * PAGE   # = 4096
LO, HI = 64 * KIIB, 32 * MIB  # scenarios.rs:256/269 log_size bounds
REPL = 5000                # scenarios.rs:262
DEFAULT_MIN_BYTES = 8 * MIB  # thp_tuple.rs:68 default minimum block
PAGES_PER_GRANULE = GRANULE // PAGE  # 512
# Large cache (alloc_core_impl.rs:138, large_cache_extended.rs:120-138/194-200,
# large_cache_adaptive.rs:239-260/266-274/277-307)
CACHE_SIZE_FACTOR = 2
CACHE_BASE_SLOTS = 8
CACHE_EXT_SLOTS_ADAPTIVE = 248          # LARGE_CACHE_EXTENDED_SLOTS under large-cache-adaptive
CACHE_SLOTS = CACHE_BASE_SLOTS + CACHE_EXT_SLOTS_ADAPTIVE   # 256 total
# NOTE: the real extension's ADDRESSABLE capacity (`active`) starts at 0 and
# grows/closes dynamically from AdaptiveState + wall-clock decay intervals,
# also in the explicit-budget arms. The model runs ALL extension slots
# addressable as an idealized bound; it is NOT the production policy.
# Explicit-cap arms (P381 cache1g/cache2g set budget_bytes AND headroom to the
# cap). The default arm `b` has a NULL effective budget under the adaptive
# policy (large_cache_adaptive.rs:266-274) — no byte cap is imposed here.

MI_SEGMENT = 32 * MIB      # mimalloc v3 types.h (see header: v3, not v2)
MI_SLICE = 64 * KIIB       # MI_ARENA_SLICE_SIZE (v3 types.h:183)

# Small/Large route boundary (rev D): verbatim port of the size-class table
# build for the P381 `production` build (no `medium-classes`):
# MIN_BLOCK=16, growth 5/4, GEO_COUNT=40, nine extras up to 16 KiB
# (size_classes.rs:100-165, 248; SMALL_ALIGN_MAX = 16, size_classes.rs:99).
def _build_small_class_table():
    tbl = []
    c = 16  # MIN_BLOCK
    for _ in range(40):  # GEO_COUNT geometric classes
        tbl.append(c)
        c = -(-((c * 5) // 4) // 16) * 16  # round_up(ceil(c*5/4), 16)
    for e in (256, 512, 1024, 2048, 4096, 6144, 8192, 12288, 16384):
        tbl.append(e)
    return sorted(tbl)

_SMALL_TABLE = _build_small_class_table()
SMALL_MAX = _SMALL_TABLE[-1]               # = 258752 (doc example, size-classes lib.rs:162)
SMALL_ALIGN_MAX = 16
assert SMALL_MAX == 258752, SMALL_MAX
assert _SMALL_TABLE == sorted(_SMALL_TABLE) and len(_SMALL_TABLE) == 49

# Fresh-Large sub-8MiB NOHUGEPAGE pin (source-derived, rev D): with
# `large-reserved-capacity` OFF, reserved_capacity == usable
# (alloc_core_large.rs:616-630); minimum_eligible_span = 12 MiB; a sub-8 MiB
# request's usable span is <= 8 MiB < 12 MiB -> can_serve_minimum false ->
# disable_thp_best_effort (advise_fresh_large.rs:169-183).
NH_PIN_MAX_BYTES = DEFAULT_MIN_BYTES  # every fresh Large request < 8 MiB is pinned


def is_small_route(size, align=16):
    """True iff the request takes the SMALL free-list path (never alloc_large,
    THP advice, or the Large cache)."""
    return size <= SMALL_MAX and align <= SMALL_ALIGN_MAX

# Predeclared comparator tolerance (BEFORE any comparison): +/-25%.
FAULT_TOLERANCE = 0.25

# P380 perf-SAMPLED profile events (context only; unknown sampling period;
# quoted in docs/perf/P381_DENSE_LARGE_PARITY_DESIGN.md:11, not re-measured).
P380_SAMPLED_FAULTS_SEFER = 1266
P380_SAMPLED_FAULTS_MI = 289

# ------------------------------------------------------------------- RNG
class Rng:
    """Verbatim port of scenarios.rs:44-64 (u64 xorshift64*)."""

    MASK = (1 << 64) - 1

    def __init__(self, seed):
        self.v = seed | 1

    def next(self):
        x = self.v
        x ^= (x >> 12) & self.MASK
        x ^= (x << 25) & self.MASK
        x ^= (x >> 27) & self.MASK
        self.v = x & self.MASK
        return (x * 0x2545F4914F6CDD1D) & self.MASK

    def below(self, n):
        return ((self.next() >> 32) * n) >> 32

    def log_size(self, lo, hi):
        a, b = math.log(lo), math.log(hi)
        u = (self.next() >> 11) / float(1 << 53)
        return max(lo, min(hi, int(math.exp(a + (b - a) * u))))


# ------------------------------------------------------- geometry helpers
def sefer_usable_span(size):
    """SEGMENT-rounded usable span (no exact-span-large)."""
    return -(-(PAYLOAD_OFFSET + size) // SEGMENT) * SEGMENT


def sefer_payload_end(size):
    """Payload end offset measured from the 2 MiB-aligned span root."""
    return PAYLOAD_OFFSET + size


def advised_len(size):
    """Length advised from the span root: PayloadPrefix, 2 MiB floor."""
    span = min(sefer_payload_end(size), sefer_usable_span(size))
    return span // GRANULE * GRANULE


def eligible(size, mode="always", min_bytes=DEFAULT_MIN_BYTES):
    """ThpAdvice::eligible (thp_advice.rs:52-57): request >= min_bytes."""
    if mode == "off":
        return False
    return size >= min_bytes


def touch_pages_count(size):
    """touch_pages (scenarios.rs:30-42): payload bytes [0, size), ascending."""
    return (size + PAGE - 1) // PAGE


def h1_faults(size):
    """H1 per-fresh-reservation fault events: advised chunks + 4 KiB tails;
    sub-8 MiB (left alone) faults once per touched 4 KiB page."""
    return _h1_faults_extent(size, "payload")


def h1_faults_usable(size):
    """H1 under ThpExtent::UsablePrefix (lever ceiling variant): the advised
    range is the whole usable span, so eligible tails disappear."""
    return _h1_faults_extent(size, "usable")


def _h1_faults_extent(size, extent):
    t = touch_pages_count(size)
    if not eligible(size):
        return t
    if extent == "usable":
        adv = sefer_usable_span(size)
    else:
        adv = advised_len(size)
    advised_pages = adv // PAGE
    lo = PAYLOAD_OFFSET // PAGE          # first touched root page = 1
    hi = min(lo + t, advised_pages)      # first advised-uncovered touched page
    inside = max(0, hi - lo)
    if inside:
        first = lo // PAGES_PER_GRANULE
        last = (hi - 1) // PAGES_PER_GRANULE
        chunks = last - first + 1
    else:
        chunks = 0
    return chunks + (t - inside)


def h2_windows_exact(size):
    """H2 exact (always-mode pole): one huge fault per 2 MiB window that
    intersects the touched range AND lies fully inside the mapping's anon VMA
    (kernel fault-time THP maps the whole PMD window only when it fits the
    VMA — model assumption, kernel behavior). Every window here satisfies the
    VMA fit: mappings are >= 4 MiB SEGMENT multiples, so every touched window
    is fully inside. Sub-8 MiB mappings are NOHUGEPAGE-pinned (source-derived;
    see fresh_residency) and fault per touched 4 KiB page under EVERY
    hypothesis, including this one."""
    if not eligible(size):
        return touch_pages_count(size)
    t = touch_pages_count(size)
    if t == 0:
        return 0
    lo = PAYLOAD_OFFSET // PAGE
    hi = lo + t - 1
    return hi // PAGES_PER_GRANULE - lo // PAGES_PER_GRANULE + 1


def h3_windows_idealized(size):
    """H3 idealized geometry: payload assumed AT the span root, windows
    counted as ceil(size / 2 MiB); the root+4096 offset and the ascending
    first-touch asymmetry are ignored. The ideal geometry applies ONLY to
    advice-eligible (>= 8 MiB) mappings: sub-8 MiB mappings are
    NOHUGEPAGE-pinned (source-derived) and fault per touched 4 KiB page under
    EVERY hypothesis, including this one (exact root coordinates)."""
    if not eligible(size):
        return touch_pages_count(size)
    return max(1, -(-size // GRANULE))


# ------------------------------------------------- cache simulation
class CacheSlot:
    # Mapping-specific VMA advice state (rev E): `pinned` = the ORIGINAL fresh
    # reservation got MADV_NOHUGEPAGE (sub-minimum-unservable); `adv_windows` =
    # the ORIGINAL advised extent in root coords (2 MiB window indices, empty
    # when pinned or unadvised). Both persist while cached and across reuse
    # (alloc_core_large.rs hit branch never re-advises); they are carried,
    # never recomputed from a later request's size.
    __slots__ = ("usable", "resident_windows", "resident_pages",
                 "pinned", "adv_windows")

    def __init__(self, usable, windows, pages, pinned=False, adv_windows=()):
        self.usable = usable                  # PHYSICAL span of the reservation
        self.resident_windows = set(windows)  # 2 MiB window indices (root coords)
        self.resident_pages = set(pages)      # 4 KiB root-page indices outside windows
        self.pinned = bool(pinned)
        self.adv_windows = frozenset(adv_windows)


def mapping_policy(hypothesis, size):
    """Mapping-level VMA advice state a FRESH reservation of `size` carries
    (source-derived): (pinned, advised-window set in root coords).
    H1: advised windows = 0 .. advised_len//GRANULE (PayloadPrefix extent).
    H1U: advised windows cover the whole usable span (UsablePrefix extent).
    H2 "always" pole: fault-time THP ignores madvise ranges, so the policy is
    only the NH pin (empty advised set; H2 residency logic never consults it).
    H3 shares H2's policy logic (pin only)."""
    if hypothesis in ("H2", "H3"):
        return not eligible(size), frozenset()
    if not eligible(size):
        return True, frozenset()              # MADV_NOHUGEPAGE pin
    adv = (sefer_usable_span(size) if hypothesis == "H1U"
           else advised_len(size))
    return False, frozenset(range(0, adv // GRANULE)) if adv else frozenset()


class LargeCacheSim:
    """Large cache idealization (bounds only, NOT the exact production
    policy): 8 base + 248 extension slots all addressable, factor-2 best-fit
    hit window, optional byte cap, oldest-slot eviction idealized as
    lowest-index FIFO (real order is seq-based), deposits/hits keep residency;
    eviction/refusal releases (residency discarded). Physical span geometry is
    CARRIED, never recomputed: a hit reuses the slot's own usable_size
    (alloc_core_large.rs:421-427) and a deposit stores the physical usable of
    the block being freed (hdr.span_usable, mem_impl.rs:507) — which may exceed
    sefer_usable_span(logical size) after a hit admitted a larger span."""

    def __init__(self, enabled, budget=None, hypothesis="H1"):
        self.enabled = enabled
        self.budget = budget                  # None = uncapped (idealized ceiling)
        self.hypothesis = hypothesis
        self.slots = [None] * CACHE_SLOTS     # FIFO order = age order
        self.used = 0
        self.used_peak = 0
        self.hits = 0
        self.deposits = 0
        self.evictions = 0
        self.refusals = 0
        self.reuse_faults = 0
        # rev E: hits where the cached mapping's carried policy differs from
        # what the new request would get fresh (pinned vs advised mismatch, or
        # a touched window outside the ORIGINAL advised extent). These are the
        # history-dependent uncertainty the pole model cannot resolve.
        self.policy_divergent_hits = 0
        self.extent_limited_hits = 0

    def _release(self, idx):
        self.used -= self.slots[idx].usable
        self.slots[idx] = None

    def on_free(self, phys_usable, windows, pages, policy=(False, ())):
        """Own-thread dealloc Large branch: deposit or release. `policy` is the
        live block's carried mapping state (pinned, adv_windows) — the VMA's
        madvise state, not a function of the logical size. Budget and
        slot pressure both evict the OLDEST slot in a loop (mirrors the
        `admitted` search in alloc_core_large.rs:929-963); an empty cache
        cannot satisfy the request -> deposit refused -> release."""
        if not self.enabled:
            return None
        usable = phys_usable                  # hdr.span_usable, never recomputed
        if self.budget is not None and usable > self.budget:
            self.refusals += 1
            return None                      # deposit_budget_infeasible -> release
        while True:
            idx = next((i for i in range(CACHE_SLOTS) if self.slots[i] is None), None)
            if idx is not None and (self.budget is None
                                    or self.used + usable <= self.budget):
                break
            if not any(s is not None for s in self.slots):
                self.refusals += 1
                return None                  # nothing to evict -> release
            self.evictions += 1
            victim = next(i for i, s in enumerate(self.slots) if s is not None)
            self._release(victim)            # evict_oldest (lowest index = oldest)
        slot = CacheSlot(usable, windows, pages, policy[0], policy[1])
        self.slots[idx] = slot
        self.used += usable
        self.used_peak = max(self.used_peak, self.used)
        self.deposits += 1
        return slot

    def on_alloc(self, size, fault_fn):
        """alloc_large: scan cache; hit -> reuse the slot's PHYSICAL span,
        residency AND carried VMA advice policy; miss -> fresh reservation
        (fresh policy + fresh residency, asserted == fault_fn(size)).
        Rev E: on a HIT the effective mapping policy comes from the SLOT's
        carried state (advise_fresh_large never runs on the hit path), while
        the touch set comes from the NEW request; there is no re-advice and no
        extent extension beyond the original advised range.
        Returns (fault_events, windows, pages, is_fresh, phys_usable)."""
        usable = sefer_usable_span(size)
        fresh_rw, fresh_rp = fresh_residency(self.hypothesis, size)
        fresh_faults = len(fresh_rw) + len(fresh_rp)
        assert fresh_faults == fault_fn(size), (self.hypothesis, size)
        fresh_policy = mapping_policy(self.hypothesis, size)
        if self.enabled:
            best, best_usable = None, None
            for i, s in enumerate(self.slots):
                if s is not None and usable <= s.usable <= usable * CACHE_SIZE_FACTOR:
                    if best_usable is None or s.usable < best_usable:
                        best, best_usable = i, s.usable
            if best is not None:
                self.hits += 1
                slot = self.slots[best]
                self.slots[best] = None      # slot leaves the cache
                self.used -= slot.usable
                rw, rp, divergent, extent_limited = self._slot_residency(slot, size)
                if divergent:
                    self.policy_divergent_hits += 1
                if extent_limited:
                    self.extent_limited_hits += 1
                faults, uw, up = self._touch(slot, rw, rp)
                # the live block's physical span IS the slot's carried span;
                # its residency is the UPDATED slot residency and its policy is
                # the SLOT's carried policy (mapping state, not request state)
                return faults, uw, up, False, slot.usable, (slot.pinned,
                                                             slot.adv_windows)
        # fresh reservation: full hypothesis faults under the FRESH policy
        return (fresh_faults, fresh_rw, fresh_rp, True, usable, fresh_policy)

    @staticmethod
    def touched_ranges(size):
        """EXACT touched sets in root coordinates:
        windows = 2 MiB windows intersecting the touched root-page range;
        pages   = touched root pages whose window is NOT fully covered by the
        touched range (partial first/last windows only). Every touched page is
        therefore represented exactly once: either by its fully-covered window
        or by an explicit page entry. For a block confined to one window,
        `pages` holds ALL touched pages and `windows` holds that one window."""
        t = touch_pages_count(size)
        lo = PAYLOAD_OFFSET // PAGE
        hi = lo + t  # exclusive
        w0 = lo // PAGES_PER_GRANULE
        w1 = (hi - 1) // PAGES_PER_GRANULE
        windows = set(range(w0, w1 + 1))
        pages = set()
        for k in windows:
            a = max(lo, k * PAGES_PER_GRANULE)
            b = min(hi, (k + 1) * PAGES_PER_GRANULE)
            if a != k * PAGES_PER_GRANULE or b != (k + 1) * PAGES_PER_GRANULE:
                # partial window: enumerate its touched pages exactly
                pages.update(range(a, b))
        # invariant: every touched page is covered by a full window or listed
        for k in windows:
            if k * PAGES_PER_GRANULE >= lo and (k + 1) * PAGES_PER_GRANULE <= hi:
                pass  # fully covered
        assert all(
            p // PAGES_PER_GRANULE in windows for p in pages
        ), "touched pages outside enumerated windows"
        return windows, pages

    def _slot_residency(self, slot, size):
        """Effective residency a hit produces: SLOT's carried VMA policy
        applied to the NEW request's touch set (rev E). No advice is issued
        for the new size and the advised extent is never extended: only
        windows inside the ORIGINAL advised extent can host huge events.
        Returns (windows, pages, policy_divergent, extent_limited).
        policy_divergent: the slot's carried policy differs from the fresh
        policy of `size` (pin mismatch, or H1/H1U advised extent mismatch).
        extent_limited: a touched window that WOULD be advised fresh is
        outside the slot's original advised extent (falls back to 4 KiB)."""
        tw, tp = LargeCacheSim.touched_ranges(size)
        fresh_pinned, fresh_adv = mapping_policy(self.hypothesis, size)
        if slot.pinned:
            # original mapping is MADV_NOHUGEPAGE-pinned: everything 4 KiB,
            # under EVERY hypothesis (pin beats fault-time THP poles). A pinned
            # mapping has NO huge resident windows, so a full-window `tw`
            # entry is NOT a 4 KiB-absorbing representation here: EVERY
            # touched root page must be enumerated as an explicit 4 KiB page
            # (rev F fix — `tp` alone omitted the pages of fully-touched
            # windows, under-counting newly faulted pages on reuse).
            divergent = not fresh_pinned
            lo = PAYLOAD_OFFSET // PAGE
            return set(), set(range(lo, lo + touch_pages_count(size))), \
                divergent, False
        if self.hypothesis == "H3":
            # idealized coords: hit windows = ceil(size/GRANULE) idealized ids
            # intersected with the slot's carried idealized residency
            count = max(1, -(-size // GRANULE))
            rw = set(range(count)) & set(slot.resident_windows)
            divergent = bool(fresh_adv) or (rw != set(range(count)))
            return rw, set(), divergent, False
        if self.hypothesis == "H2":
            # always pole: every touched window, pin absent
            divergent = bool(fresh_pinned)
            return set(tw), set(), divergent, False
        # H1 / H1U: advised windows = slot's ORIGINAL advised extent ∩ touched;
        # touched pages outside that intersection fault as 4 KiB
        rw = slot.adv_windows & tw
        lo = PAYLOAD_OFFSET // PAGE
        hi = lo + touch_pages_count(size)
        rp = {p for p in range(lo, hi)
              if p // PAGES_PER_GRANULE not in rw}
        divergent = bool((fresh_adv ^ slot.adv_windows) & tw)
        extent_limited = bool((fresh_adv & tw) - rw)
        return rw, rp, divergent, extent_limited

    def _touch(self, slot, rw, rp):
        """Fault the touched range against a slot's residency under the
        hypothesis: only previously-not-resident windows/pages fault; newly
        resident windows absorb their pages. Returns (faults, UPDATED
        windows, UPDATED pages) — the updated residency is the live block's
        carried state and is what a later deposit stores (rev D fix: the
        request's fresh residency no longer overwrites the slot's accumulated
        residency)."""
        faults = len(rw - slot.resident_windows)
        new_pages = {p for p in rp
                     if p // PAGES_PER_GRANULE not in slot.resident_windows
                     and p not in slot.resident_pages}
        faults += len(new_pages)
        slot.resident_windows |= rw
        slot.resident_pages |= new_pages
        # a fully-resident window absorbs its pages (they are no longer
        # independent 4 KiB residents)
        slot.resident_pages = {p for p in slot.resident_pages
                               if p // PAGES_PER_GRANULE not in slot.resident_windows}
        self.reuse_faults += faults
        return faults, set(slot.resident_windows), set(slot.resident_pages)


def _fresh_fault_counter(hypothesis):
    if hypothesis == "H1":
        return h1_faults
    if hypothesis == "H1U":
        return h1_faults_usable
    if hypothesis == "H2":
        return h2_windows_exact
    if hypothesis == "H3":
        return h3_windows_idealized
    raise ValueError(hypothesis)


def fresh_residency(hypothesis, size):
    """Residency created by a fresh reservation under one hypothesis.
    H1/H1U: advised windows intersecting the touched range resolve WHOLE huge
    pages; every touched page OUTSIDE such advised windows is base-page
    resident. H2/H3 eligible mappings: every intersecting window resolves
    whole; no base pages. H2/H3 sub-8 MiB mappings are pinned (see below):
    A window with no touched page is never faulted and never resident.
    H2/H3 sub-8 MiB mappings are MADV_NOHUGEPAGE-pinned (source-derived, see
    header): no huge windows, every touched page 4 KiB resident — like H1."""
    if hypothesis in ("H2", "H3") and not eligible(size):
        return set(), set(range(PAYLOAD_OFFSET // PAGE,
                                PAYLOAD_OFFSET // PAGE + touch_pages_count(size)))
    windows, pages = LargeCacheSim.touched_ranges(size)
    if hypothesis == "H3":
        # idealized geometry: windows counted as ceil(size / 2 MiB) from the
        # payload start (root+4096 offset ignored); idealized window indices.
        count = max(1, -(-size // GRANULE))
        return set(range(count)), set()
    if hypothesis == "H1":
        if not eligible(size):
            # sub-8 MiB: left alone -> every touched page faults as 4 KiB
            return set(), set(range(PAYLOAD_OFFSET // PAGE,
                                    PAYLOAD_OFFSET // PAGE + touch_pages_count(size)))
        adv = advised_len(size)
        advised_windows = set(range(0, adv // GRANULE)) if adv else set()
        resident_windows = advised_windows & windows  # only TOUCHED advised windows fault
        lo = PAYLOAD_OFFSET // PAGE
        hi = lo + touch_pages_count(size)
        tail = {p for p in range(lo, hi)
                if p // PAGES_PER_GRANULE not in resident_windows}
        return resident_windows, tail
    if hypothesis == "H1U":
        if not eligible(size):
            # below-minimum blocks are left alone under EVERY extent setting
            return set(), set(range(PAYLOAD_OFFSET // PAGE,
                                    PAYLOAD_OFFSET // PAGE + touch_pages_count(size)))
        adv = sefer_usable_span(size)
        advised_windows = set(range(0, adv // GRANULE)) if adv else set()
        resident_windows = advised_windows & windows
        lo = PAYLOAD_OFFSET // PAGE
        hi = lo + touch_pages_count(size)
        tail = {p for p in range(lo, hi)
                if p // PAGES_PER_GRANULE not in resident_windows}
        return resident_windows, tail
    return windows, set()  # H2


def simulate(hypothesis, cache_enabled, budget=None):
    """Replay scenarios.rs:253-275 seed 1 scale 1 under one hypothesis.

    Every RNG request is routed exactly as the allocator would: Small
    (<= SMALL_MAX, align 16) takes the small free-list path — NOT modeled as
    Large, never advised, never cached; its counts are reported separately.
    Only Large-route requests enter the Large model. Cache variants are
    IDEALIZED BOUNDS (not the exact production policy). `fresh_faults`
    counts only fresh-reservation events; cache-hit re-faults are separate."""
    fault_fn = _fresh_fault_counter(hypothesis)
    cache = LargeCacheSim(cache_enabled, budget, hypothesis)

    r = Rng(1)
    wave = []
    live = []            # Large live blocks: (logical_size, phys_usable,
                         # (windows, pages), mapping_policy)
    small_live = 0
    live_bytes = 0
    fresh = 0            # Large-route fresh reservations (advice-eligible path runs here)
    small_requests = 0
    small_touched_bytes = 0
    total_faults = 0
    fresh_faults = 0
    span_total = 0
    advised_total = 0
    touched_bytes = 0
    while live_bytes < GIB:
        s = r.log_size(LO, HI)
        wave.append(s)
        live_bytes += s
        touched_bytes += touch_pages_count(s) * PAGE
        if is_small_route(s):
            small_requests += 1
            small_live += 1
            small_touched_bytes += touch_pages_count(s) * PAGE
            live.append(None)               # Small route: not modeled as Large
            continue
        f, w, p, is_fresh, phys, pol = cache.on_alloc(s, fault_fn)
        live.append((s, phys, (w, p), pol))
        fresh += 1
        total_faults += f
        if is_fresh:
            fresh_faults += f
            span_total += sefer_usable_span(s)
            advised_total += advised_len(s) if eligible(s) else 0
    for _ in range(REPL):
        k2 = r.below(len(live))
        entry = live[k2]
        if entry is None:
            # Small-route victim: small free-list path, no Large-cache deposit
            small_live -= 1
        else:
            old, old_phys, (ow, op), old_pol = entry
            cache.on_free(old_phys, ow, op, old_pol)  # deposit PHYSICAL span+policy
        s = r.log_size(LO, HI)
        touched_bytes += touch_pages_count(s) * PAGE
        if is_small_route(s):
            small_requests += 1
            small_live += 1
            small_touched_bytes += touch_pages_count(s) * PAGE
            live[k2] = None
            continue
        f, w, p, is_fresh, phys, pol = cache.on_alloc(s, fault_fn)
        live[k2] = (s, phys, (w, p), pol)
        fresh += 1
        total_faults += f
        if is_fresh:
            fresh_faults += f
            span_total += sefer_usable_span(s)
            advised_total += advised_len(s) if eligible(s) else 0
    # free_all(run, v): the final frees take the same deposit path (Large only)
    for entry in list(live):
        if entry is None:
            continue
        _s, phys, (w, p), pol = entry
        cache.on_free(phys, w, p, pol)
    return {
        "hypothesis": hypothesis,
        "cache_enabled": cache_enabled,
        "large_allocations_modeled": fresh,
        "small_requests_unmodeled": small_requests,
        "small_touched_bytes_unmodeled": small_touched_bytes,
        "wave_blocks_N": len(wave),
        "ops": 2 * len(wave) + 2 * REPL,
        "total_fault_events_large_route": total_faults,
        "fresh_reservation_faults": fresh_faults,
        "cache_hits": cache.hits,
        "cache_deposits": cache.deposits,
        "cache_evictions": cache.evictions,
        "cache_budget_refusals": cache.refusals,
        "cache_used_bytes_final": cache.used,
        "cache_used_bytes_peak": cache.used_peak,
        "cache_reuse_faults": cache.reuse_faults,
        "cache_policy_divergent_hits": cache.policy_divergent_hits,
        "cache_extent_limited_hits": cache.extent_limited_hits,
        "usable_span_bytes_fresh": span_total,
        "advised_bytes_fresh_only": advised_total,
        "touched_bytes_all_routes": touched_bytes,
    }


# ------------------------------------------- measured evidence (embedded)
# Provenance: P381 raw.jsonl judge records, scenario large_dense, run
# 48385401982, 10 reps/arm, whole-run counters (not perf-sampled);
# transcribed, no external file is read at runtime. Every record has
# ops = 10374.
P381_PROVENANCE = ("P381 raw.jsonl judge records, scenario large_dense, "
                   "run 48385401982, 10 reps/arm, whole-run counters "
                   "(not perf-sampled); transcribed, no external path")
P381_MEASURED = {
    "sefer": {
        "faults": [203916, 203913, 203913, 203915, 203913,
                   203909, 203912, 203911, 203909, 203913],
        "anon_huge_peak": [1291845632] * 10,
        "peak_rss": [2038603776, 2038673408, 2038611968, 2038571008,
                     2038616064, 2038554624, 2038575104, 2038607872,
                     2038624256, 2038624256],
        "ops": [10374] * 10,
    },
    "mi": {
        "faults": [1131, 1127, 1130, 1129, 1130,
                   1132, 1133, 1129, 1129, 1132],
        "anon_huge_peak": [1893728256] * 10,
        "peak_rss": [1898139648, 1898168320, 1898168320, 1898123264,
                     1898160128, 1898172416, 1898131456, 1898168320,
                     1898164224, 1898180608],
        "ops": [10374] * 10,
    },
    # Context arm (Large cache budget 1 GiB): shows reserve-reuse effects.
    "sefer_cache1g": {
        "faults": [190087, 190087, 190088, 190086, 190084,
                   190083, 190089, 190089, 190084, 190085],
        "anon_huge_peak": [1287651328] * 10,
        "peak_rss": [2056781824, 2056830976, 2056777728, 2056814592,
                     2056851456, 2056830976, 2056744960, 2056720384,
                     2056835072, 2056749056],
        "ops": [10374] * 10,
    },
}


# P381 oracle values (arm-level observed fields from the same raw records;
# transcribed): per-arm cache hits, releases, cached_used_bytes_post and
# advised-byte deltas. The model's cache outputs are COMPARED against these
# but no tolerance pass/fail is claimed: the adaptive `b` learner is not
# reconstructed, and even the explicit-cap arms do not reproduce these values
# (see the comparator output).
P381_ORACLE = {
    "sefer":        {"cache_hits": 3819, "releases": 165,
                     "cached_used_bytes_post": 591396864,
                     "advice_delta_bytes": 1841299456,
                     "effective_budget": None},
    "sefer_cache1g": {"cache_hits": 3847, "releases": 94,
                      "cached_used_bytes_post": 1069547520,
                      "advice_delta_bytes": 1348468736,
                      "effective_budget": GIB},
    "sefer_cache2g": {"cache_hits": 3847, "releases": 5,
                      "cached_used_bytes_post": 2097152000,
                      "advice_delta_bytes": 1348468736,
                      "effective_budget": 2 * GIB},
}


def robust(values):
    vs = sorted(values)
    n = len(vs)
    med = vs[n // 2] if n % 2 else (vs[n // 2 - 1] + vs[n // 2]) / 2
    return {"min": vs[0], "median": med, "max": vs[-1], "n": n}


def within_tolerance(model_value, measured):
    return abs(model_value - measured) <= measured * FAULT_TOLERANCE


# ------------------------------------------------------------------- main
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print("== P400 stage-2 model: large_dense seed=1 scale=1 ==")

    # --- sanity: RNG replay reproduces N=187 / ops=10374 ---
    r = Rng(1)
    n = 0
    live = 0
    while live < GIB:
        live += r.log_size(LO, HI)
        n += 1
    assert n == 187, n
    assert 2 * n + 2 * REPL == 10374
    print("sanity: wave N=%d, ops=%d (measured records: 10374)" % (n, 2 * n + 2 * REPL))

    # --- synthetic assertions (independent arithmetic, before any comparison) ---
    # (1) 1 MiB block (advice-ineligible): single window, ALL touched pages
    #     explicit; H1 residency = no windows, every touched page base-resident;
    #     reuse of an empty-residency slot preserves ALL page faults.
    s = 1 * MIB
    w, p = LargeCacheSim.touched_ranges(s)
    assert w == {0} and len(p) == touch_pages_count(s) == 256, (w, len(p))
    rw, rp = fresh_residency("H1", s)
    assert rw == set() and rp == set(range(1, 1 + touch_pages_count(s)))
    assert mapping_policy("H1", s) == (True, frozenset())      # pinned
    c1 = LargeCacheSim(True, None, "H1")
    c1.on_free(sefer_usable_span(s), set(), set(),
               mapping_policy("H1", s))            # deposit pinned empty-residency slot
    f, _w, _p, is_fresh, phys, pol = c1.on_alloc(s, h1_faults)
    assert not is_fresh and f == touch_pages_count(s) == 256
    assert phys == sefer_usable_span(s)                # physical span carried
    assert pol[0]                                      # pin carried across reuse
    # (2) H1 3 MiB block: sub-8 MiB (advice-ineligible) -> ALL 768 touched
    #     pages fault as 4 KiB; residency = no windows, 768 base pages.
    assert h1_faults(3 * MIB) == touch_pages_count(3 * MIB) == 768
    rw, rp = fresh_residency("H1", 3 * MIB)
    assert rw == set() and rp == set(range(1, 769))
    # (2b) H1 12 MiB block (eligible): 6 advised chunks + 1 tail page;
    #      residency windows {0..5}, tail page 3072 inside window 6.
    assert h1_faults(12 * MIB) == 6 + 1, h1_faults(12 * MIB)
    rw, rp = fresh_residency("H1", 12 * MIB)
    assert rw == set(range(6)) and rp == {3072}
    # (3) H2/H3 3 MiB: sub-8 MiB -> NOHUGEPAGE-pinned (source-derived), so
    #     NO huge windows and ALL 768 touched pages fault/reside as 4 KiB
    #     pages under EVERY hypothesis.
    assert h2_windows_exact(3 * MIB) == 768
    assert h3_windows_idealized(3 * MIB) == 768
    rw, rp = fresh_residency("H2", 3 * MIB)
    assert rw == set() and rp == set(range(1, 769))
    rw, rp = fresh_residency("H3", 3 * MIB)
    assert rw == set() and rp == set(range(1, 769))
    # (4) no de-advise / idempotent re-touch: identical eligible block freed
    #     and re-allocated through the cache faults ZERO new events.
    c2 = LargeCacheSim(True, None, "H1")
    f1, _w1, _p1, fr1, ph1, po1 = c2.on_alloc(12 * MIB, h1_faults)
    assert fr1 and f1 == h1_faults(12 * MIB)
    frw, frp = fresh_residency("H1", 12 * MIB)
    c2.on_free(ph1, frw, frp, po1)
    f2, _w2, _p2, fr2, _ph2, _po2 = c2.on_alloc(12 * MIB, h1_faults)
    assert not fr2 and f2 == 0
    # (4b) rev E core flaw fix: an eligible 12 MiB mapping (advised windows
    #      {0..5}) reused by a smaller 8 MiB request keeps the ORIGINAL
    #      advice; the untouched tail is NOT re-advised and pin state comes
    #      from the SLOT, not the request. The 8 MiB fresh residency would
    #      advise 4 windows; the carried extent also covers them -> 0 diverge.
    c3 = LargeCacheSim(True, None, "H1")
    _f, _w, _p, fr, ph, pp = c3.on_alloc(12 * MIB, h1_faults)
    assert fr
    c3.on_free(ph, _w, _p, pp)
    f3, _w3, _p3, fr3, _ph3, po3 = c3.on_alloc(8 * MIB, h1_faults)
    assert not fr3 and f3 == 0 and not po3[0]
    # (4c) rev E structural note: a PINNED slot (usable <= 8 MiB) can never
    #      serve an advice-eligible request (usable >= 12 MiB), so the pin
    #      persists only across sub-8 MiB -> sub-8 MiB reuse: a 6 MiB mapping
    #      reused by a 5 MiB request faults only the newly touched pages,
    #      all 4 KiB (pin carried, H1 and H2 alike).
    for hyp, ffn in (("H1", h1_faults), ("H2", h2_windows_exact)):
        c4 = LargeCacheSim(True, None, hyp)
        _f, _w, _p, _fr, _ph, _po = c4.on_alloc(6 * MIB, ffn)   # fresh, pinned
        c4.on_free(_ph, _w, _p, _po)
        f4, _w4, _p4, fr4, _ph4, po4 = c4.on_alloc(5 * MIB, ffn)  # hit, also pinned
        assert not fr4 and po4[0], hyp                          # pin carried
        assert f4 == 0, (hyp, f4)   # 5 MiB touch set fully inside the 6 MiB residency
        assert po4[0], hyp                                      # pin carried
    # (4d) rev E structural qualification: a hit requires slot.usable >=
    #      usable(new), and the advised extent is monotone in usable, so the
    #      ORIGINAL advised extent always COVERS the new request's fresh extent
    #      -> extent-LIMITED hits (window advised fresh but outside the carried
    #      extent) are UNREACHABLE: advice is never extended, never shrunk.
    #      But the carried extent can be STRICTLY LARGER over touched windows:
    #      a 12 MiB mapping (advised {0..5}) reused by an 8 MiB request (fresh
    #      advice {0..3}) makes touched window 4 HUGE (it was advised by the
    #      original) where a fresh 8 MiB mapping would page it — a genuine
    #      HISTORY-DEPENDENT divergence (behavior differs from fresh, even
    #      though the event total happens to coincide at this size).
    c5 = LargeCacheSim(True, None, "H1")
    _f, _w, _p, _fr, _ph, _po = c5.on_alloc(12 * MIB, h1_faults)
    c5.on_free(_ph, _w, _p, _po)
    f5, _w5, _p5, fr5, _ph5, _po5 = c5.on_alloc(8 * MIB, h1_faults)
    assert not fr5 and f5 == 0, f5   # window 4 already resident from the 12 MiB stay
    assert c5.extent_limited_hits == 0 and c5.policy_divergent_hits == 1
    # (4e) rev F pinned-reuse fix: a PINNED 6 MiB mapping (usable 8 MiB) can
    #      serve a pinned 7 MiB request in the SAME span (factor-2 window, hit
    #      valid). The pinned slot has NO huge resident windows, so the pages
    #      of fully-touched 2 MiB windows must fault as 4 KiB on first reuse:
    #      expected new faults = touch_pages_count(7 MiB) -
    #      touch_pages_count(6 MiB) = 1792 - 1536 = 256, and the previously
    #      resident pages [1..1536) must NOT re-fault. (The shrinking case
    #      6 MiB -> 5 MiB has an empty new-page set and does not expose the
    #      bug — see (4c) — so only the GROWING case is asserted here.)
    for hyp, ffn in (("H1", h1_faults), ("H2", h2_windows_exact)):
        c6 = LargeCacheSim(True, None, hyp)
        _f, _w, _p, _fr, ph6, po6 = c6.on_alloc(6 * MIB, ffn)   # fresh, pinned
        assert po6[0] and sefer_usable_span(6 * MIB) == 8 * MIB
        c6.on_free(ph6, _w, _p, po6)
        f6, _w6, _p6, fr6, ph7, po7 = c6.on_alloc(7 * MIB, ffn)  # hit, pinned
        assert not fr6 and po7[0], hyp                           # pin carried
        assert ph7 == 8 * MIB, ph7          # usable = 8 MiB, same physical span
        exp = touch_pages_count(7 * MIB) - touch_pages_count(6 * MIB)
        assert exp == 256, exp
        assert f6 == exp, (hyp, f6, exp)    # only newly touched inner pages fault
    # (5) touched_ranges exactness across sizes: pages + fully-covered windows
    #     tile the touched range with no overlap or gap.
    for sz in (64 * KIIB, 1 * MIB, 3 * MIB, 8 * MIB, 12 * MIB, 32 * MIB):
        t = touch_pages_count(sz)
        lo = PAYLOAD_OFFSET // PAGE
        hi = lo + t
        w, p = LargeCacheSim.touched_ranges(sz)
        covered = set()
        for k in w:
            if k * PAGES_PER_GRANULE >= lo and (k + 1) * PAGES_PER_GRANULE <= hi:
                covered.update(range(k * PAGES_PER_GRANULE, (k + 1) * PAGES_PER_GRANULE))
        assert covered | p == set(range(lo, hi))
        assert not (covered & p), "page listed twice (full window AND explicit)"
    # (6) NH-pin proof (source-derived): every sub-8 MiB fresh Large request's
    #     usable span is < the 12 MiB minimum eligible span, so with
    #     reserved_capacity == usable the can_serve_minimum gate fails and the
    #     mapping is MADV_NOHUGEPAGE-pinned (advise_fresh_large.rs:169-183).
    min_span = -(-(PAYLOAD_OFFSET + DEFAULT_MIN_BYTES) // SEGMENT) * SEGMENT
    assert min_span == 12 * MIB
    for sz in (64 * KIIB, 1 * MIB, 3 * MIB, 4 * MIB, 7 * MIB + 999 * KIIB):
        assert sefer_usable_span(sz) < min_span, sz
    assert sefer_usable_span(8 * MIB) >= min_span  # eligible sizes can serve it
    # (7) losslessness / no double count (H1): resident windows and tail pages
    #     are disjoint by window membership, and fresh_residency totals equal
    #     the h1 fault count (also asserted per request inside simulate).
    for sz in (3 * MIB, 12 * MIB, 26 * MIB, 32 * MIB):
        rw, rp = fresh_residency("H1", sz)
        assert all(p // PAGES_PER_GRANULE not in rw for p in rp), sz
        assert len(rw) + len(rp) == h1_faults(sz), sz
    print("synthetic assertions: all passed")

    # --- predeclared hypotheses; cache variants ---
    #   fresh:    no reuse (policy-exact for a hypothetical no-reuse run)
    #   bceiling: IDEALIZED adaptive-retention ceiling for arm `b` (null
    #             effective budget, 40 slots, residency retained). NOT the
    #             production policy: the real adaptive learner (mistake
    #             histogram + learned extra + wall-clock decay ticks) is not
    #             reconstructed; the measured arm releases 165 spans.
    #   cache1g / cache2g: explicit-cap arms, IDEALIZED bounds (admission tests
    #             source-readable, but dynamic active capacity and adaptive
    #             releases are still not reconstructed).
    hyp_results = {}
    variants = (("fresh", False, None),
                ("bceiling", True, None),
                ("cache1g", True, GIB),
                ("cache2g", True, 2 * GIB))
    for hyp in ("H1", "H1U", "H2", "H3"):
        for vname, cen, bud in variants:
            res = simulate(hyp, cen, budget=bud)
            key = "%s_%s" % (hyp, vname)
            hyp_results[key] = res
            print("  %s: large_allocs=%d small_unmodeled=%d ops=%d N=%d "
                  "fault_events_large_route=%d hits=%d deposits=%d evictions=%d "
                  "refusals=%d used_final=%d reuse_faults=%d "
                  "policy_divergent_hits=%d extent_limited_hits=%d"
                  % (key, res["large_allocations_modeled"],
                     res["small_requests_unmodeled"], res["ops"],
                     res["wave_blocks_N"], res["total_fault_events_large_route"],
                     res["cache_hits"], res["cache_deposits"],
                     res["cache_evictions"], res["cache_budget_refusals"],
                     res["cache_used_bytes_final"], res["cache_reuse_faults"],
                     res["cache_policy_divergent_hits"],
                     res["cache_extent_limited_hits"]))

    # --- fault-count comparator: DELIMITING ONLY, and cache-affected counts
    #     EXCLUDED from the +/-25% arithmetic (rev E, conservative alternative):
    #     no exact adaptive cache policy or full-run minflt comparator exists,
    #     and every measured sefer arm runs the Large cache (P381_ORACLE shows
    #     cache_hits > 0 even in the `sefer` arm), so EVERY Large-route fault
    #     comparison is cache-affected and none is admitted as pass/fail.
    #     Ratios are reported delimiting-only; no tolerance verdict is formed.
    print("-- fault-count comparison (DELIMITING ONLY; cache-affected counts "
          "EXCLUDED from tolerance arithmetic per rev E; no causal claim) --")
    comparisons = []
    for arm, variant in (("sefer", "bceiling"), ("sefer_cache1g", "cache1g")):
        stats = robust(P381_MEASURED[arm]["faults"])
        med = stats["median"]
        print("  %s: measured faults min/med/max = %d/%s/%d (n=%d), ops=10374"
              % (arm, stats["min"], med, stats["max"], stats["n"]))
        for hyp in ("H1", "H2", "H3"):
            m = hyp_results["%s_%s" % (hyp, variant)]
            mv = m["total_fault_events_large_route"]
            ok = None   # EXCLUDED: cache-affected, no full minflt comparator
            comparisons.append((arm, hyp, variant, mv, med, ok))
            print("    %s[%s] vs %s median: model=%d measured=%s ratio=%.3f "
                  "within+/-25%%=EXCLUDED (cache-affected; "
                  "policy_divergent_hits=%d extent_limited_hits=%d)"
                  % (hyp, variant, arm, mv, med, mv / med,
                     m["cache_policy_divergent_hits"],
                     m["cache_extent_limited_hits"]))

    # --- oracle comparison (cache outputs vs observed arm-level fields) ---
    # No pass/fail: the model's cache dynamics are idealized bounds; the
    # numbers document the gap, they do not validate or refute anything.
    print("-- oracle comparison (no pass/fail; model cache outputs are "
          "idealized bounds) --")
    oracle_rows = []
    for arm, variant in (("sefer", "bceiling"),
                         ("sefer_cache1g", "cache1g"),
                         ("sefer_cache2g", "cache2g")):
        o = P381_ORACLE[arm]
        m = hyp_results["H1_%s" % variant]
        row = (arm, variant,
               o["cache_hits"], m["cache_hits"],
               o["releases"], m["cache_evictions"] + m["cache_budget_refusals"],
               o["cached_used_bytes_post"], m["cache_used_bytes_final"],
               o["effective_budget"])
        oracle_rows.append(row)
        print("  %s[%s]: hits oracle=%d model=%d; releases oracle=%d "
              "model=%d; used_post oracle=%d model_final=%d; "
              "effective_budget=%s"
              % (row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7],
                 row[8]))
    print("  NOTE: model cache outputs do NOT reproduce the oracle; the exact "
          "adaptive b policy is NOT reconstructed. Fault-event conclusions are "
          "conditional bounds only.")

    # lever ceiling: UsablePrefix under H1 (tail elimination on eligible spans)
    lever_usable = 1.0 - (hyp_results["H1U_fresh"]["total_fault_events_large_route"] /
                          hyp_results["H1_fresh"]["total_fault_events_large_route"])
    print("  lever ceiling UsablePrefix vs PayloadPrefix (H1 fresh): %.1f%% fewer events "
          "(%d/%d events; reduction = 1 - H1U/H1, denominator = H1)"
          % (lever_usable * 100,
             hyp_results["H1_fresh"]["total_fault_events_large_route"]
             - hyp_results["H1U_fresh"]["total_fault_events_large_route"],
             hyp_results["H1_fresh"]["total_fault_events_large_route"]))

    # H3 delta vs H2 (alignment/payload-offset/first-touch contribution)
    d = hyp_results["H3_fresh"]["total_fault_events_large_route"] - hyp_results["H2_fresh"]["total_fault_events_large_route"]
    print("  H3 - H2 (exact minus idealized geometry, fresh-only): %+d events" % d)

    print("VERDICT: hypotheses NOT DECIDABLE from this model (exact adaptive b "
          "cache not reconstructed; cached VMA advice state makes hit behavior "
          "HISTORY-DEPENDENT and no full-minflt comparator exists; "
          "cache-affected fault counts EXCLUDED from the comparative). "
          "H1/H2/H3 stand as CONDITIONAL BOUNDS only; diagnostics required.")

    # ---------------------------------------------------------------- CSV
    out_csv = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "P400_LARGE_DENSE_THP_TAIL_RESEARCH_summary.csv")
    cols = ["metric"] + ["%s_%s" % (h, c) for h in ("H1", "H1U", "H2", "H3")
                         for c in ("fresh", "bceiling", "cache1g", "cache2g")]
    table = hyp_results
    metric_rows = [
        ("large_allocations_modeled", lambda r: r["large_allocations_modeled"]),
        ("small_requests_unmodeled", lambda r: r["small_requests_unmodeled"]),
        ("small_touched_bytes_unmodeled", lambda r: r["small_touched_bytes_unmodeled"]),
        ("wave_blocks_N", lambda r: r["wave_blocks_N"]),
        ("ops", lambda r: r["ops"]),
        ("fault_events_idealized_large_route", lambda r: r["total_fault_events_large_route"]),
        ("fresh_reservation_faults", lambda r: r["fresh_reservation_faults"]),
        ("cache_hits", lambda r: r["cache_hits"]),
        ("cache_deposits", lambda r: r["cache_deposits"]),
        ("cache_evictions", lambda r: r["cache_evictions"]),
        ("cache_budget_refusals", lambda r: r["cache_budget_refusals"]),
        ("cache_used_bytes_final", lambda r: r["cache_used_bytes_final"]),
        ("cache_used_bytes_peak", lambda r: r["cache_used_bytes_peak"]),
        ("cache_reuse_faults", lambda r: r["cache_reuse_faults"]),
        ("cache_policy_divergent_hits", lambda r: r["cache_policy_divergent_hits"]),
        ("cache_extent_limited_hits", lambda r: r["cache_extent_limited_hits"]),
        ("advised_bytes_fresh_only", lambda r: r["advised_bytes_fresh_only"]),
        ("usable_span_bytes_fresh", lambda r: r["usable_span_bytes_fresh"]),
        ("touched_bytes_all_routes", lambda r: r["touched_bytes_all_routes"]),
    ]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for name, fn in metric_rows:
            w.writerow([name] + [fn(table["%s_%s" % (h, c)]) for h in ("H1", "H1U", "H2", "H3")
                                 for c in ("fresh", "bceiling", "cache1g", "cache2g")])
        w.writerow(["measured_provenance", P381_PROVENANCE] + [""] * 7)
        for arm in ("sefer", "mi", "sefer_cache1g"):
            st = robust(P381_MEASURED[arm]["faults"])
            rss = robust(P381_MEASURED[arm]["peak_rss"])
            huge = P381_MEASURED[arm]["anon_huge_peak"][0]
            w.writerow(["measured_%s_faults_min_median_max" % arm,
                        "%d/%s/%d" % (st["min"], st["median"], st["max"])] + [""] * 7)
            w.writerow(["measured_%s_anon_huge_peak" % arm, huge] + [""] * 7)
            w.writerow(["measured_%s_peak_rss_median" % arm, rss["median"]] + [""] * 7)
            w.writerow(["measured_%s_anon_huge_peak_fraction" % arm,
                        "%d/%s" % (huge, rss["median"])] + [""] * 7)
        for arm, o in P381_ORACLE.items():
            w.writerow(["oracle_%s_cache_hits_releases_used_post_advice_delta"
                        % arm,
                        "%d/%d/%d/%d" % (o["cache_hits"], o["releases"],
                                         o["cached_used_bytes_post"],
                                         o["advice_delta_bytes"])] + [""] * 7)
        for arm, variant, oh, mh, orl, mr, ou, mu, _b in oracle_rows:
            w.writerow(["oracle_compare_%s_%s_hits_releases_usedfinal" % (arm, variant),
                        "%d/%d/%d/%d/%d/%d" % (oh, mh, orl, mr, ou, mu),
                        "no pass/fail (idealized bounds)"] + [""] * 4)
        for arm, hyp, variant, mv, med, ok in comparisons:
            w.writerow(["comparator_%s_%s_%s_model_vs_median" % (arm, hyp, variant),
                        "%d/%s" % (mv, med),
                        "excluded_cache_affected_no_full_minflt_comparator"]
                       + [""] * 4)
        w.writerow(["comparator_mi_context_no_model",
                    "%d/%s/%d" % (min(P381_MEASURED["mi"]["faults"]),
                                  robust(P381_MEASURED["mi"]["faults"])["median"],
                                  max(P381_MEASURED["mi"]["faults"])),
                    "context only"] + [""] * 4)
        w.writerow(["p380_sampled_faults_context_not_comparator",
                    P380_SAMPLED_FAULTS_SEFER, "", "", P380_SAMPLED_FAULTS_MI, "", ""])
        w.writerow(["lever_ceiling_usable_prefix_events_delta_frac", "%.4f" % lever_usable]
                   + [""] * 7)
        w.writerow(["fault_tolerance_predeclared", FAULT_TOLERANCE] + [""] * 7)
        w.writerow(["hypotheses_verdict",
                    "NOT_DECIDABLE_conditional_bounds_only"] + [""] * 7)
    print("wrote %s" % out_csv)

    # --------------------------------------------------- generated block
    lines = ["<!-- BEGIN GENERATED P400 BLOCK (script: docs/perf/p400/p400_model.py) -->",
             ""]
    lines.append("| metric | " + " | ".join(cols[1:]) + " |")
    lines.append("|" + "---|" * len(cols))
    with open(out_csv, encoding="utf-8") as f:
        rd = list(csv.reader(f))
    for row in rd[1:1 + len(metric_rows)]:
        lines.append("| " + " | ".join(row) + " |")
    lines.append("")
    lines.append("Measured (P381 whole-run counters, %s; `faults` is the "
                 "WHOLE-PROCESS minor-fault count, /proc/self/stat field 10 "
                 "minflt per metrics.rs:97-113 — broader than the Large-route "
                 "model, which excludes Small-route, startup and final-free "
                 "faults):" % P381_PROVENANCE.split(",")[0])
    for arm in ("sefer", "mi", "sefer_cache1g"):
        st = robust(P381_MEASURED[arm]["faults"])
        lines.append("- `%s`: faults min/median/max = %d/%s/%d, ops = 10374, "
                     "anon_huge_peak/peak_rss_median = %d/%s"
                     % (arm, st["min"], st["median"], st["max"],
                        P381_MEASURED[arm]["anon_huge_peak"][0],
                        robust(P381_MEASURED[arm]["peak_rss"])["median"]))
    lines.append("")
    lines.append("Fault-count comparison (DELIMITING ONLY; ratios reported, "
                 "no causal claim; the counter is process-wide "
                 "minflt and the model covers the Large route only. Rev E: "
                 "ALL comparisons are cache-affected — the cached VMA advice "
                 "state persists across reuse and no exact adaptive policy or "
                 "full-minflt comparator exists — so they are EXCLUDED from "
                 "the +/-25%% arithmetic entirely):")
    for arm, hyp, variant, mv, med, ok in comparisons:
        lines.append("- %s[%s] vs %s median: model %d vs measured median %s "
                     "(ratio %.3f) within +/-25%% arithmetic: **EXCLUDED** "
                     "(cache-affected)"
                     % (hyp, variant, arm, mv, med, mv / med))
    lines.append("")
    lines.append("P381 oracle (arm-level observed fields; model outputs are "
                 "idealized bounds, no pass/fail claimed):")
    for arm, variant, oh, mh, orl, mr, ou, mu, _b in oracle_rows:
        lines.append("- oracle `%s`[%s]: hits %d (model %d), releases %d "
                     "(model %d), cached_used_post %d (model final %d)"
                     % (arm, variant, oh, mh, orl, mr, ou, mu))
    lines.append("- the exact adaptive `b` cache policy is NOT reconstructed "
                 "(null effective budget, wall-clock learner); cached VMA "
                 "advice state (NH pin / advised extent) persists across cache "
                 "reuse, so hit behavior is HISTORY-DEPENDENT; fault-event "
                 "comparisons are CONDITIONAL BOUNDS, not confirmations or "
                 "refutations")
    lines.append("- H3 - H2 (exact vs idealized geometry, fresh-only): %d events" % d)
    lines.append("- lever ceiling UsablePrefix vs PayloadPrefix (H1 fresh): "
                 "%.1f%% fewer idealized events "
                 "(%d/%d events; numerator = H1 fresh %s minus H1U fresh %s, "
                 "reduction = 1 - H1U/H1, denominator = H1)"
                 % (lever_usable * 100,
                    hyp_results["H1_fresh"]["total_fault_events_large_route"]
                    - hyp_results["H1U_fresh"]["total_fault_events_large_route"],
                    hyp_results["H1_fresh"]["total_fault_events_large_route"],
                    format(hyp_results["H1_fresh"]["total_fault_events_large_route"], ",d"),
                    format(hyp_results["H1U_fresh"]["total_fault_events_large_route"], ",d")))
    lines.append("- predeclared tolerance +/-25%; verdict: **NOT DECIDABLE "
                 "from this model - conditional bounds only, diagnostics "
                 "required**")
    lines.append("")
    lines.append("<!-- END GENERATED P400 BLOCK -->")
    block_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "p400_generated_block.md")
    block_text = "\n".join(lines) + "\n"
    with open(block_path, "w", newline="\n", encoding="utf-8") as f:
        f.write(block_text)
    print("wrote %s" % block_path)
    # embedded identity assertion: if the report is present, its generated
    # block must match the freshly produced block byte-for-byte (after trim)
    report_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               "P400_LARGE_DENSE_THP_TAIL_RESEARCH.md")
    if os.path.exists(report_path):
        import re
        with open(report_path, encoding="utf-8") as f:
            rep = f.read()
        m = re.search(r"<!-- BEGIN GENERATED P400 BLOCK[\s\S]*?<!-- END GENERATED P400 BLOCK -->\n?",
                      rep)
        if m is None or m.group(0).strip() != block_text.strip():
            print("BLOCK IDENTITY: FAIL - report block differs from generated block")
            return 2
        print("BLOCK IDENTITY: PASS (report block == generated block, %d bytes)"
              % len(block_text.strip()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
