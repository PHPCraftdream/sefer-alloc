# P312: design report — `alloc_zeroed(Layout 1 MiB)` in the Sefer Alloc production path

Type: research/design; no prototype was executed. No commands, tests, builds, or benchmarks were run within this task.
Fact sources: P311 CI 47614303900 (production, hosted AMD EPYC 9V74, system THP madvise) and source reading in the repository. Evidence labels: [MEASURED P311], [SOURCE repo], [INFERRED], [HYPOTHESIS].

## 0. Open question to settle first

Data/source fact [MEASURED P311]: mimalloc shows 171–172 minor faults across 5120 `alloc_zeroed(Layout 1 MiB) + dealloc` pairs, while the judge reads only two pages per block (first and tail u64). Yet mimalloc's user CPU is 0.1560 s / 5120 ≈ 30.47 us/pair warm, and 0.1755 s / 5120 ≈ 34.28 us/pair fresh — a scale consistent with memset of 1 MiB per operation.

Inference marker (this is an unresolved question, not a resolved explanation) [INFERRED]: that CPU cost is difficult to reconcile with the "fresh skips, dirty reuse memsets" model if every such memset first touches nonresident pages — in that model low minflt would be expected only if the pages were already resident, or if some other mechanism applies. The aggregate numbers do not tell us which.

Plausible mechanism [HYPOTHESIS, not proven]: mimalloc may memset dirty reused payload while the arena pages backing it remain resident, so the memset costs CPU but causes no new page faults; huge-page/THP backing can also reduce the counted fault count (one fault covers 2 MiB instead of 4 KiB). The bundled sources contain a conditional memset (`alloc.c:87-94`) and initial-zero plumbing that make this hypothesis consistent, but nothing here proves residency or THP backing in the P311 run.

Exact local source citations (Cargo registry bundled `libmimalloc-sys-0.1.49/c_src/mimalloc/v3`):
- `v3/src/alloc.c:87-94` — `mi_page_malloc_zero` performs the full `_mi_memzero_aligned` conditionally (when `page->free_is_zero` is false).
- `v3/src/arena.c:925` — copies `memid.initially_zero` into `free_is_zero`.
- `v3/src/page.c:949-954` — objects > 64 KiB become huge singleton pages.
- `v3/src/arena.c:1244-1287` — deferred cleanup on free (no immediate unmap).
- `v3/src/arena.c:2020-2082` — purge scheduling.
- `v3/src/options.c:140,149` — purge delay 1000 ms, multiplier 1.

Limitation: the source alone cannot attribute the actual faults observed in P311. The THP/resident-reuse explanation is a HYPOTHESIS, not a proven claim. This must be settled (e.g. by the Stage 0 probe) before attributing Sefer's fault counts to any mechanism.

## 1. Context and measured data

Methodology [MEASURED P311]: production build, 9 ABBA/BAAB repetitions, direct GlobalAlloc `alloc_zeroed(Layout::from_size_align(1 MiB, 1)) + dealloc`, 5120 pairs per run. The judge reads only the first and tail u64 (2 pages out of 256); the remaining faults are produced by the allocator.

Warm (preheated cache):
- Sefer/mimalloc time ratio = 0.859 [0.831; 0.888]; 25.59 vs 29.80 us/op — Sefer is faster.
- wait4 medians (Sefer/mimalloc): minflt 21056/171, stime .0345/.0070 s, utime .135/.156 s, maxrss 68534/144496 KiB.

Fresh (each batch of 128 is "fresh"):
- time ratio = 1.139 [1.111; 1.169]; 38.67 vs 33.94 us/op — Sefer is slower.
- wait4 medians: Sefer 37632/.0630/.155/134294; mimalloc 172/.0075/.1755/146548.

Derived quantities [INFERRED, approximate]:
- minflt delta: (21056−171)·4 KiB ≈ 81.58 MiB warm; (37632−172)·4 KiB ≈ 146.33 MiB fresh. This is an estimate of "reachable" pages, not physical bytes; only the aggregate fault count is available, with no causal breakdown.
- excess stime over mimalloc: warm .0275 s / 5120 ≈ 5.37 us per pair; fresh .0555 s / 5120 ≈ 10.84 us per pair. This is a ceiling of potential savings, not an attributed benefit.
- driver RSS floor ~21.5 MiB.

### 1.1 Arithmetic callout: expected vs observed fault counts (computed, labeled)

Labeled computation [INFERRED, arithmetic only]:
- Warm: 64 live 1 MiB blocks × 256 4 KiB pages = 16,384 pages that could fault. Observed: 21,056. Residual: 21,056 − 16,384 = 4,672 faults unexplained by this count.
- Fresh: 128 fresh blocks × 256 = 32,768 pages. Observed: 37,632. Residual: 37,632 − 32,768 = 4,864 faults unexplained by this count.

Critical caveat [INFERRED]: the fresh observations near 128×256 are NOT explained by the inspected documented fresh skip (`mem_impl.rs:303-315`, `alloc_core_large.rs:549-555,819-823`) plus the judge's two pages alone. The source plus the aggregate P311 data do not establish where these faults occur. This is an unresolved source/measurement mismatch; do not attribute those residual faults to memset, decommit, or THP without the #313 probe.

Note on residency [SOURCE repo] + [INFERRED]: the warm large-cache keeps pages committed (`mem_impl.rs:584-594`), but "committed" is not observed residency; kernel reclaim may still evict and cause faults on later access. Committed ≠ resident.

Key non-attribution [INFERRED]: P311 provides only the aggregate wait4 minflt; splitting it between allocator memset touches, refaults, kernel reclaim, and commit/THP is impossible from the available data. The local kernel may reclaim committed pages without allocator-side decommit — plausible but not proven.

## 2. Verified state of the Sefer production code

- `Cargo.toml:373-379,479`: production does not enable the features exact-span-large, medium-classes, virgin-zero-skip. [SOURCE repo]
- `crates/core/sefer-segment/src/support/size_classes.rs:21-35,111-139`: top of small classes ~253 KiB without medium-classes; the middle class up to 1 MiB is opt-in. 1 MiB is therefore Large. [SOURCE repo]
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/mem_impl.rs:277-317`: 1 MiB is classified Large → alloc_large; fresh (`is_fresh=true`) skips Node::zero; cache-hit (false) performs a full Node::zero for the requested size. [SOURCE repo]
- `alloc_core_large.rs:279-322`: production rounds header+size up to a 4 MiB SEGMENT. [SOURCE repo]
- `mem_impl.rs:554-594`: the large cache admits align<SEGMENT, holds committed pages, and does not decommit when returning to the cache; `:659-682` — release on cache-miss. [SOURCE repo]
- `LARGE_CACHE_SIZE_FACTOR=2` — `alloc_core_impl.rs:131-138`; default headroom 256 MiB — `crates/core/sefer-policy/src/large_cache_config.rs:48-56`; decay/adaptive policy — `alloc_core/large/alloc_core_large_cache.rs:550-660`. This is NOT the small-segment pool. [SOURCE repo]
- `crates/core/sefer-registry/src/registry/heap_core/alloc/hot.rs:720-748`: `HeapCore::alloc_zeroed`, Large branch — explicit zeroing on nonfresh; GlobalAlloc entry — `src/global/sefer_alloc/global_alloc.rs:159-171`. [SOURCE repo]
- `virgin-zero-skip` — small only and not in production (`mem_impl.rs:284-315`, `hot.rs:634-679`); `SMALL_ZERO_PASS_CALLS` does not apply to 1 MiB; `LARGE_ZERO_PASS_CALLS` is incremented only with alloc-stats and counts the explicit nonfresh zero (`counters.rs:248-278`). [SOURCE repo]
- Fresh large OS-zero guarantee / miri exception — `alloc_core_large.rs:195-208,549-555,819-823`; THP fresh advice — `mem/advise_fresh_large.rs:76-135`, conditional. [SOURCE repo]

Direct candidate cause of the slow fresh path/faults: the full explicit 1 MiB memset on cache-hit (nonfresh) in `mem_impl.rs:277-317` / `hot.rs:720-748`, given that the judge touches two words. But the wait4 aggregate between this memset, THP, and reclaim is not attributed [INFERRED].

## 3. What mimalloc does (bundled v3.3.2)

Sources — Cargo registry `libmimalloc-sys-0.1.49/c_src/mimalloc/v3`; wrapper `build.rs:8-12` selects v3 without the v2 feature. These sources explain policy mechanisms, but NOT the exact OS interactions and the fault contribution in P311; there is no evidence that mimalloc never zeroes a reusable page — it zeroes when `free_is_zero` is false. [SOURCE repo]

- `v3/src/alloc.c:281-283` mi_zalloc; `alloc.c:87-94` `mi_page_malloc_zero` performs the full `_mi_memzero_aligned` if `page->free_is_zero` is false.
- `page.c:949-954` (types.h:426-429): object > 64 KiB → huge singleton page.
- `arena.c:925` copies `memid.initially_zero` into `free_is_zero`; `arena.c:228-250` — OS-zero/commit signal. I.e. fresh OS memory is treated as zeroed and memset is skipped — this explains mimalloc's fast fresh path [INFERRED].
- On an ordinary reused page, collecting free cells invalidates `free_is_zero` (`page.c:206-230`) → memset returns.
- A huge singleton is taken from an arena when possible; free goes via `page.c:401-419` → `arena.c:1032-1107` / `_mi_arenas_free`: mark free + deferred cleanup (`arena.c:1244-1287`), without immediate unmap.
- `options.c:140,149`: purge delay 1000 ms, multiplier 1; `arena.c:2020-2082`; purge execution `arena.c:2133-2158,2162-2203`.
- `mi_page_retire` deliberately does not leave the huge queue when the element is the only one (`page.c:432-466`); general collection threshold `page.c:994-1008`. From this, larger RSS/fewer faults for mimalloc warm is a plausible mechanism, but not a measured cause [HYPOTHESIS].

## 4. Recommendation: a single lever for the minimal experiment

Lever: **decommit/reset cache-hit payload pages only when the native backend confirms zero-on-next-access; mark the cache entry zero-guaranteed and skip the 1 MiB memset on reuse.**

Single-lever protocol [INFERRED, tightened]:

- Only mappings whose payload decommit completed with **confirmed success** enter the cache. If decommit is unsupported or rejected by the platform, the mapping is **released to the system (release), not cached**.
- Windows: reuse requires a **successful recommit** (`MEM_COMMIT`) before bytes are handed out; only after that may the zero-pass be skipped.
- Linux: `MADV_DONTNEED` is not a separate commit-syscall — pages remain accessible and refault as zeroed; madvise success by itself provides the zero-guarantee on next access.
- If the recommit/zero guarantee is not established on any branch — **skip is prohibited**; bytes may be given to the caller only after a full explicit `Node::zero`. If that explicit zero cannot safely and fully happen, the **allocation must fail and no bytes are returned**. A mere decommit request must not be claimed as a byte-zero guarantee.

- Linux: `MADV_DONTNEED`; Windows: `MEM_DECOMMIT`/`MEM_COMMIT`.
- Fallback — explicit zero wherever the guarantee is absent/denied (Darwin/BSD — caveat in `crates/platform/aligned-vmem/src/reservation.rs:303-361`). [SOURCE repo]

### 4.1 Implementation gate: why NO-GO for code now

- The `alloc_large` freshness-bool in `mem_impl.rs:277-317` is documented as the **freshness of the segment reservation**, and its cache-hit value is currently `false`. Changing the meaning of this bit or introducing per-entry state is a semantic change to an existing contract and requires separate review.
- Adding fields to large-cache entries may change the `HeapCore` layout (hard 9472-byte bound; with all-features only 8 bytes of margin) — the layout must be measured in CI before merge.
- Outcome: the mechanism is unconfirmed, there is no counter-evidence either; this is grounds for **NO-GO** until instrumented evidence exists (Stage 0), without asserting any specific cause of the faults.

Rationale [HYPOTHESIS]: the lever targets the direct candidate cause (the current explicit 1 MiB zero path on cache-hit); the judge touches two words, so faults could drop. But the benefit is unproven and may simply trade faults for syscall cost; no prototype was executed.

Verdict: **NO-GO for code now; DESIGN-ONLY for research.** Before any prototype, instrumented CI evidence is required (hits + zero pass + faults) and an A/B on P311.

## 5. Risks and limitations

- RSS: decommit will reduce RSS, but shifts the warm/fresh zeroing balance; Sefer's RSS is already below mimalloc's [MEASURED P311].
- THP madvise (system setting on CI): recommit/fault behavior may differ; THP fresh advice is conditional (`mem/advise_fresh_large.rs:76-135`).
- Per-heap large-cache and 256 MiB headroom (`large_cache_config.rs:48-56`), `LARGE_CACHE_SIZE_FACTOR=2` — decommit must respect the decay/adaptive policy (`alloc_core_large_cache.rs:550-660`).
- Ledger P25: `docs/verification/ghost-rules.json`, entry id P25 (~lines 676-697) — the charge persists until unmap; do not give it back on decommit. Modifying large release/ledger P25 or the `P9/segment-magic` atomics is a potential ghost touch; the chosen scheme can avoid new atomics via ordinary owner-only cache-entry state, but source scopes must be confirmed before coding. In this task, ghost rules and atomics were not changed.
- NUMA: page locality changes on recommit.
- Windows: MEM_DECOMMIT/MEM_COMMIT semantics (commit cost, repeated zero-guarantee).
- Non-Linux/macOS/BSD: no zero guarantee after decommit — mandatory fallback (aligned-vmem reservation caveat).
- Races/ownership of the page range: owner-only cache-entry state, no shared atomics.

## 6. Existing tests and future CI

Existing anchor points [SOURCE repo], no tests were added:
- `tests/alloc_zeroed_fresh_large_skip.rs` — fresh skip, cache-hit poison/zero; gates alloc-core+alloc-decommit+internals (a 1 MiB variant could be added — currently 2 MiB).
- `tests/regression_merged/regression_alloc_zeroed_fresh.rs` — fresh/reuse correctness across sizes; global allocator/internals.
- `tests/large_cache_decay.rs` — cache retention/decay; alloc-core+alloc-decommit+internals.

Future CI (plan only, do not run locally):
1. Production correctness on Linux and Windows; platform capability positive/negative/failure-injection.
2. Diagnostic build production+alloc-stats+internals+bench-internals.
3. Paired P311 benchmark: the same 9 ABBA/BAAB repetitions, exact sizes z1048576 warm/fresh + small controls 16B–4KiB; comparison of rate and stime.
4. Counter report: explicit zero passes, cached payload decommit/recommit successes/failures, absence of false skip after poison.

## 7. Staged criteria

- Stage 0 (mandatory before code): executed by a separate judge/probe task #313 — a per-phase fault probe (separate task) — with getrusage taken separately for the setup, timed, and teardown phases, plus counters for large-cache hit/miss, zero-pass, and reservation. Its purpose: instrumented evidence on the production path — count of cache-hit large alloc_zeroed, count of explicit 1 MiB zeros, aggregate minflt/stime per phase; confirmation of whether faults are dominantly caused by memset touches rather than kernel reclaim/THP. No further #313 details are assumed here.
- Stage 1: A/B on the P311 methodology with the decommit lever against baseline; continuation criterion — statistically significant reduction of warm/fresh time and/or stime while preserving correctness (poison test) and acceptable RSS.
- Stage 2: extension of the platform matrix (Linux madvise, Windows decommit, fallback branches) and the final GO/NO-GO decision.

If Stage 0 does not show a causal memset→faults link — we remain NO-GO. The P311 paired gate and the small controls remain future CI work.
