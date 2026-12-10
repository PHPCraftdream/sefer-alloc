# P415 — Large-THP request-size thresholds and an upper-bound API

Status: documentation review plus manual-only slot draft. No P415 measurements have been run; `docs/perf/p415/p415_slot.yml` is outside `.github` and undispatched. This review uses committed source, P353/P381/P404 evidence, and the separate P410 realloc-minimum results.

## Decision

**Defer a maximum/range API.** Existing controls include the global requested-size minimum, a separate minimum for fresh `ReallocMove` destinations, mode, origin filter, and an outstanding advised-byte budget. P353 shows that lowering the minimum can improve dense `large_dense` time while exceeding both sparse-`large` RSS guard thresholds. Neither P353 nor P404 shows that an upper bound would remove that sparse cost while preserving the dense gain: there is no size-resolved advice/RSS evidence and no max-bound arm. The advised-byte budget is not an RSS cap.

## Semantics checked in source

`LargeCacheConfig::huge_page_block_min_bytes(usize)` is stored without validation or threshold rounding and is compared with the **requested size** of a fresh Large reservation. Default: 8 MiB; zero admits every supported fresh request. `huge_page_realloc_min_bytes(usize)` is an optional minimum only for fresh `ReallocMove` destinations: `None` inherits the global minimum, `Some(0)` is valid, and ordinary `Alloc` destinations keep the global minimum. The origin filter runs first and can make the realloc setting inactive; `Off` suppresses positive advice. The advised extent is a separate length rounded down to the 2 MiB granule.

The first config explicitly setting any THP knob publishes its whole tuple once. `SeferAlloc::set_huge_page_policy(HugePagePolicy)` publishes a whole versioned runtime policy that supersedes that tuple for subsequent fresh reservations; later runtime publications update the runtime policy. Existing mappings are not revisited. `ThpTuple` is six `u64` words: `usize` values cast to `u64` on pack and decode with saturation. Stored values are exact without rounding on targets where `usize` is at most 64 bits; a hypothetical wider `usize` cannot round-trip a value above `u64::MAX`. Linux is the measured platform; the policy is limited to the supported fresh ordinary non-NUMA path.

## Evidence and upper-bound assessment

- **P353:** dense `large_dense` time ratios vs `b`: `thp2/b` 0.8870–0.9206; `thp4/b` 0.9266–0.9476. Sparse `large` peak-RSS ratio/delta: thp2 1.2896–1.2898 / +152.93–152.94 MiB; thp4 1.1874–1.1876 / +98.96–99.02 MiB. The guard breaches iff **both** ratio > 1.10 and delta > 64 MiB, so both sparse cells breach.
- **The tested size range is shared:** `large` and `large_dense` request log-uniform sizes from 64 KiB through 32 MiB; `large_dense` adds one byte touched per 4 KiB page. Their contrast is touch density, not different size ranges.
- **P404 is not request-size evidence:** its size bins count live VMAs by mapping length, not requested allocation size. At `large_dense` `live_peak`, baseline 4–8 and 8–16 MiB mapping bins contained non-THP residency, while >=16 MiB VMAs were fully huge-backed. Fault deltas occurred in initial/replacement phases and median `final_frees` was zero. The census is only at `live_peak`, may include the final replacement chunk and probe overhead, and there is no per-replacement census or causal attribution. These observations cannot show which requested sizes account for sparse RSS or whether a max would help.
- **P381 retention context:** on dense `large_dense`, `cache2g` released 5 segments versus 165 for baseline `b` and had +1393.900 MiB end-RSS delta. This is consistent with retaining reusable mappings limiting OS returns, but does not prove that mechanism; end RSS is not the peak-RSS guard.

The VMA mapping bins cannot substitute for requested-size histograms. A maximum might affect a subset of requests, but the current evidence cannot establish a sparse-memory benefit. Keep the no-max API until a preregistered experiment varies an upper bound and demonstrates lower sparse RSS without losing dense benefit.

**Separate realloc-minimum evidence (P410):** the [P410 result report](P410_REALLOC_MOVE_THP_MIN_RESULTS.md) summarizes an instrumented synthetic direct-call G1 judge of the realloc-specific minimum, not a global minimum or upper-bound/range knob. Its timing arms are paired within jobs and the jobs use different hosts; these results change neither the recommendation to defer a global maximum/range nor P415's evidence gap. Only the 1 MiB candidate was tested, so it cannot establish an upper bound or global threshold. The default remains `None`.

## Manual slot draft contract

The draft uses only existing `sefer`, `sefer_thp4`, `sefer_thp2`, and `mi` arms; one job per scenario (`large_dense`, `large`), one binary/host, 20 paired reps, rotated arms: **80 records per job**. It is not a max-bound experiment. The judge's actual keys are `scenario`, `arm`, `seed`, `scale`, `ops`, `ns_per_op`, `peak_rss`, and `checksum`; capture adds `rep`. Validate positive `ns_per_op` and `peak_rss`, supported scenario/arm, every unique `(rep, arm)`, and a common checksum and ops value per job. Send jq verdicts to `/dev/null` and append the raw JSON record, never `true`/`false`. Report paired geometric-mean time ratios against both `sefer` and `mi`, plus median peak-RSS ratio/delta against `sefer`; breach iff both ratio > 1.10 and delta > 64 MiB. No custom validator, invented keys, or internal telemetry is used. The draft has not run.

## Source and report pointers

- `crates/core/sefer-policy/src/large_cache_config/thp.rs:47–64,118–135` — config builders.
- `crates/core/sefer-policy/src/policy/large_thp_runtime/state/runtime_policy/huge_page_policy.rs:19–58,92–101,129–139` — coherent tuple semantics and minimum builders.
- `crates/core/sefer-policy/src/policy/large_thp_runtime/thp_tuple.rs:217–321` — six-word pack/unpack, cast and saturating decode.
- `crates/core/sefer-alloc-core/src/alloc_core/alloc_core/mem/advise_fresh_large.rs:131–192,217–228` — origin filter, requested-size gate and separate advice extent.
- `examples/g1_wild_judge/scenarios.rs:215–290` — shared request-size range and differing touch density.
- `docs/perf/P353_G1_HUGE_PAGE_CONTROLS.md:56–82,125–141` — P353 time/RSS and dual guard.
- `docs/perf/P404_LARGE_DENSE_TAIL_DIAGNOSTIC_RESULTS.md:19–44,104–142` — mapping bins, fault phases and caveats.
- `docs/perf/P381_DENSE_LARGE_PARITY_RESULTS.md:194–219` — peak/end RSS separation and non-causal cache observations.
