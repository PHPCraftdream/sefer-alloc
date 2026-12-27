# Linux reservation VMAs and strict overcommit, task #679 (2026-12-26)

## Code analysis, not a measurement

The ordinary Linux path maps `size + align` private anonymous writable bytes once and retains the whole region for release (`crates/platform/aligned-vmem/src/os/unix.rs:202-321`). One mapping request need not add a VMA: Linux can merge compatible neighbors.

Under `crates/core/sefer-alloc-core/src/alloc_core/`, `small/alloc_core_small/reserve.rs:373-386` requests `MADV_HUGEPAGE` from the first ordinary small segment by default. Advice covers the usable span, not alignment slack. For fresh Large spans, `alloc_core/mem/advise_fresh_large.rs` can request `MADV_NOHUGEPAGE` below threshold or `MADV_HUGEPAGE` for a budgeted prefix. Do not assume advice was issued or accepted.

An isolated plain mapping starts as one VMA. A distinct advice flag on an interior range gives three runs: plain, advised, plain. Starting at the raw base leaves two if a plain tail remains. With compatible touching slack and both outer margins present, N such contiguous mappings give 2N+1 runs. Thus roughly two per reservation is plausible, not guaranteed. At an illustrative `vm.max_map_count` of 65,530, dividing by two gives 32,765 before other mappings. This is not an observed failure point. A split can be refused independently of `mmap`; `ENOMEM` alone does not identify the limit.

Linux overcommit accounting (`Documentation/admin-guide/mm/overcommit-accounting.rst`) ignores `MAP_NORESERVE` in mode 2. A 4 MiB request with 4 MiB alignment initially charges 8 MiB, independently of RSS. Starting with `PROT_NONE` and enabling writes only on usable pages avoids charging slack but retains protection boundaries and the full `RLIMIT_AS` footprint. Removing write access later cannot prevent initial refusal.

No behavior-neutral shortcut established:

- Trimming whole slack pages after one mapping reduces retained address space and commit, not initial demand. It changes raw ownership and release, requires cleanup after partial failure, and cannot remove an advice boundary inside the usable span.
- [P344](P344_VMA_UNIFORM_ADVICE_NO_GO.md) measured fewer total VMAs with uniform advice, not a reservation limit. Extending advice can exceed the intended prefix; omitting negative advice changes explicit THP policy. Neither addresses strict commit accounting.

## Preregistered Linux census (not run)

Use direct `SeferAlloc` calls with production defaults in a future instrumented judge. Separate ordinary small segments (exact request layout `(size, alignment) = (64, 16)` bytes), fresh Large requests with exact request layouts `(size, alignment) = (1_048_576, 16)` and `(16_777_216, 16)` bytes. The 16-byte request alignment is the allocator API argument only — it is not the reservation alignment; `align < SEGMENT` avoids biased reservation but does not rule out NUMA. Require the ordinary, non-NUMA, unbiased fresh Large route (`alloc_core_large.rs:761-835`: only `align >= SEGMENT` takes `reserve_biased`), and the judge must verify this route per allocation (assert no biased-reservation or NUMA path was taken) before any count is attributed. For each population run five fresh processes each at N = 16, 64, 256 live target reservations. Hold allocations until census; count actual new target reservations, not calls or cache hits. Record revision, kernel, page size, THP policy, advice thresholds and budget, map limit, overcommit mode, commit headroom and address-space limit.

Preallocate observation buffers before baseline. Instrument raw and usable intervals, requested advice ranges and syscall outcomes (accepted, refused, skipped). Capture `/proc/self/maps` and `smaps` before allocation and at N. Check interval coverage and `hg`/`nh` flags; count shared rows once across target intervals. Report other mappings separately, including sidecars. Stop before exceeding runner memory budgets or within 1,024 rows of the map limit. Report stops, allocation failures and incomplete coverage separately; never substitute a smaller N.

For each process let `T` be the union of raw target intervals. Count each live maps row intersecting `T` once. Subtract each distinct baseline row absorbed into those rows once: extending one baseline row costs zero net rows, and bridging two with one costs minus one. Verify that the absorbed baseline intervals survive in full outside `T` with matching permissions and backing; their boundaries may change. Every byte outside `T` in a counted row must come from these intervals. Treat ambiguous churn, partial absorption or sharing with a newly created non-target mapping as incomplete evidence. Ignore unrelated rows for attribution.

Publish each valid net count divided by N, its population median and range at each N, and advice outcomes. Whole-process deltas are diagnostic only. Call the two-VMA estimate consistent for a population only if all five repetitions are valid at every N and every median is in [1.8, 2.2]. Report missing or invalid repetitions as incomplete evidence and complete results outside the band as divergence. Preserve raw samples and derive tables and summary CSV by checked script. Do not infer a measured ceiling or approve a policy change from this census.

## Pre-data amendment: observation and guardrails

The [workflow runner](../../.github/workflows/p679.yml) builds the
[census judge](../../examples/p679_census.rs) for Linux x86_64 GNU with
`production` + `bench-internals`, without `numa-aware` or `exact-span-large`.
It observes successful `mmap` calls and THP `madvise` attempts during direct
allocation calls via executable link wrappers, not via `reservation_hooks.rs`:
that file provides the Large reserve helper and test injections, not a census
observation seam. Keep one small allocation live from before baseline so the
primordial segment is baseline, not a target.

Infer the usable span from the fresh ordinary mapped interval and configured
segment geometry: round the raw base up to a segment boundary, use one segment
for small or round the combined Large header and payload up to a whole number
of segments. Check raw length (usable span plus one segment) and payload containment.
The wrappers do not track `munmap`; a temporary mapping gone by the live
snapshot cannot reliably be identified as such, and sidecar addresses alone
are not proof of liveness.

The judge enforces map-count headroom and address-space, RSS, available-memory,
strict-commit and cgroup guards (where applicable), plus a call budget. The
[reconciler](../../scripts/p679_census.mjs) treats missing or incompatible
evidence as incomplete at the requested N, not as a smaller sample. Stops and
allocation failures retain their distinct statuses. The sweep and verdict
criteria are unchanged.
