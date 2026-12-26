# P694 design: Windows Large regions, task #637

**Recommend closing card 174 as NO-GO.** No candidate has a credible case on all six rules from the committed evidence. This is not proof of impossibility. Keep the conditional protocol in `P694_WINDOWS_REGION_TIME_4_PREREG.md` dormant. No new measurements, fourth slice size or change to the 1000 us limit.

## What the clock saw

P692 returned up to 16 MiB per region free; five cells missed (1038–1665.5 us, `P692_WINDOWS_REGION_TIME_2.md:16`). P693 allowed 8 MiB; `four256t8` and `four256t12` still missed at 1077 and 1131 us. In contrast `four256t0` was 66 us and `one256` 28 us (`P693_WINDOWS_REGION_TIME_3.md:17`). These are nested medians of maxima across workers, not syscall timings.

Under `crates/core/sefer-alloc-core/src/alloc_core/large/region/`, `region_block.rs:418-425` unregisters, consumes the generation, gives back slots, ticks and enforces the limit. `region_retention.rs:40-60,152-155,235-284` can spend one slice on decay, catch-up or excess idle pages. Oldest-page searches and multiple disjoint `try_decommit` stretches can fit one slice; refusals need not reduce idle bytes. Synchronous Windows MEM_DECOMMIT of written pages under contention is a plausible large cost given the slice contrast. Neither the number of stretches in the slowest call nor its kernel, bookkeeping or preemption time is known. Ordinary mappings can still release separately. No attribution by subtraction.

## Conditional candidate: only allocating calls service region debt

Windows regions only. Keep route removal and lifecycle completion before `give`. Replace free-side servicing with accounting, including decay bookkeeping. Pass permission from the outer operation, not the helper name. No region decommit or unmap in any free, including remote processing and nested frees inside allocation. Unknown context denies service. In particular small `dealloc.rs:210-211` reaches `alloc_core_small_pool_impl.rs:229-230`, `large_cache_adaptive.rs:572-574` and `region_retention.rs:448-455`: suppress the region part of that tick on free, not unrelated pool work. Only an allocating small cold edge or owner Large allocation may spend one shared allowance, after nested frees and reuse, even on a gate bypass. No extra allowance for retries, fallback or gate close. Ordinary mapping and small segment returns are outside this promise and inside the timer.

Count distinct dirty idle 2 MiB pages I per heap. Add each last-live transition, subtract reuse, confirmed decommit and remaining idle pages unmapped exactly once (`large_region_set.rs:157-184`). With base B and held share H = min(peak, grant) in bytes (both zero for a closed gate), excess is max(0, I − floor((B+H)/2 MiB)). For decay also target the oldest eligible pages up to the excess over B alone. Debt is the union of those targets, not their sum; recompute after each transition, grant change and decay. Preserve share acquisition and refusal policy; never credit a pending purge as returned memory. Release surplus grant only against actual remaining idle bytes as in `region_retention.rs:335-349`.

Attempt oldest first, at most four pages total including refusals per eligible call. Stop on refusal, retain debt and retry on a later eligible call. Gate closure sets a zero target for retention, not an immediate flush: bypass the `region_trim_slice` fallthrough to full trim (`region_retention.rs:370-388`). Only explicit trim and teardown may perform unbounded region cleanup. Recommit before use, retaining the 64-request commit backoff and ordinary fallback. With fixed targets, no arrivals and successful calls, D pages take ceil(D/4) eligible calls. A 34 MiB newly idle span can add 17 pages; sustained arrivals above four per opportunity outrun service.

A live heap with no more eligible calls can retain dirty pages and tie up grants indefinitely. Default region capacity is 4 GiB per heap (`crates/core/sefer-policy/src/large_cache_config/large_region/builder.rs:10,48-49`): up to 2048 pages, 512 full slices at zero retention, multiplied across heaps. This is capacity, not observed RSS or a bound on other mappings. Pages can remain committed and potentially resident; no guarantee of parity with base. Peak sampling need not reveal duration.

## Costs and decision

Trim-only avoids allocation-side purge latency but can retain that capacity even during continued allocations. A background worker could drain quiet heaps but can lag by the same capacity, needs exclusive page ownership through completion and teardown, and may stall allocation on reuse or force fresh mappings. No committed throughput or contention bound supports it. Allocation-only avoids that handoff but can put four fragmented decommit calls alongside up to 34 MiB of recommit and later faults. Reuse may cancel work; final debt may simply remain unpaid.

P693 comparisons below are context, not transferable budgets (`P693_WINDOWS_REGION_TIME_3.md:13-17`, digest lines 44–47, 489, 563).

- Rule 1: four-thread head/mi 0.9221, upper 0.9619 overall and at worst 1.0053 among judged classes versus 1.10. Less drain work could help, but synchronized allocation stalls can consume that margin.
- Rule 2: one256 upper 0.8574; one1024 point 0.9821, upper 0.9937 leaves only 0.0263 to 1.02. Its drain phase time ratio 2.5653 suggests potential savings, not a single-call ratio or a wall-time credit. There is no parallel worker to hide added serial service.
- Rule 3: large_dense point/upper 0.9285/0.9455; wild 1.0039/1.0072 leaves just 0.0061 at the 1.010 point limit despite the 1.03 upper limit. Even infrequent small cold-edge work could erase it. No allocation-tail distribution bounds that cost.
- Rule 4: A peak RSS ratios 0.7659–0.8666, peak commit 0.8311–0.9781. B RSS 0.8234 dense and 1.0000 wild: just 0.0200 to 1.02 in wild. Delayed service can overlap the next fill; four256warm recorded 222667 head warm faults, not a fault-free phase.
- Rules 5–6: removing region returns directly targets the failed maximum but cannot bound fallback or scheduling. The decision table still applies. Neither the narrow time margins nor quiet retention are resolved by moving work outside the last free.
