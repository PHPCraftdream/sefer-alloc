# P698: `aligned_64k` on Windows — the whole-SEGMENT Large span

Task #698. Observed in `docs/perf/t671/aligned_windows/digest.md` (branch
`wave-j-20261227`, run 52063154251, features `production` on both arms):
`aligned_64k` (256 KiB payload, 64 KiB alignment, 64 live slots, 256
allocations, `examples/g1_wild_judge/aligned_scenarios.rs`) runs 3.6-4.4x
slower than mimalloc (EPYC 9V45 3.62, EPYC 7763 4.45, pooled 3.98), while
`aligned_128` is at parity (0.93) and Linux `aligned_64k` BEATS mimalloc
(0.57, `docs/perf/t671/aligned_linux/digest.md`). Peak commit 261.9 MiB
against mimalloc's 29.5 MiB at 16 MiB live; page faults about equal (1509
vs 1422); process cycles about equal (19.3M vs 17.3M, 1.11x).

## Mechanism (from source)

1. **Route.** `MemImpl::alloc` classifies the request Large
   (`mem_impl.rs:217`) and calls `alloc_large`
   (`alloc_core/large/alloc_core_large.rs:245`).
2. **Span.** `hdr_aligned = large_payload_offset(64 KiB)` = 64 KiB
   (`large_header_geometry.rs:10-22`), so `needed` = 320 KiB. Under
   `production` (neither `exact-span-large` nor `windows-large-spans`) the
   usable span is `ceil(needed / SEGMENT) x SEGMENT` = **4 MiB**
   (`alloc_core_large.rs:311-324`), `SEGMENT = 4 MiB`,
   `sefer-platform/src/os.rs:80`). `production-fast` computes
   `windows_large_span(320 KiB) = 320 KiB` instead
   (`alloc_core_large.rs:59`).
3. **Reserve + commit.** `alloc_large_slow` ->
   `reserve_large_span` (`config/reservation_hooks.rs`) ->
   `Segment::reserve`, which rounds to a whole SEGMENT again and
   reserves it via `vmem::try_reserve_aligned(4 MiB, 4 MiB)`
   (`sefer-platform/src/os.rs:255-272`). On Windows the 4 MiB alignment
   takes the probe path and commits the WHOLE span in one
   `VirtualAlloc(MEM_RESERVE | MEM_COMMIT)`
   (`aligned-vmem/src/os/windows.rs:214-250`). So every block holds a
   4 MiB reserved AND committed region for a 320 KiB need: **12.8x
   commit amplification**; 64 live blocks = 256 MiB — the digest's 261.9
   MiB (plus ~5.9 MiB process baseline).
4. **Free and reuse.** A free claims the credit, unregisters and calls
   `cache_or_release_large` (`dealloc_large.rs:79-114`; the cacheable check at 106); `large_align <
   SEGMENT` makes the span cacheable, `large_cache_admit` succeeds (the
   base slots have no byte budget by default), and `large_cache_deposit`
   keeps the span — the payload stays committed under the default
   `CachedPayloadDecommit::Keep` (`lifecycle.rs:507`; the judge's
   `SEFER_DEFAULT` static, `examples/g1_wild_judge/enabled.rs:217-218`,
   uses `new(Keep)`). The next alloc takes `large_cache_best_fit`
   (`alloc_core_large_cache.rs:111-155`, size factor 2) and hits the
   just-deposited span: from the first refill onward the churn is served
   from the cache with no OS call. **So the Large cache DOES absorb the
   churn under the digest's config — the task's second hypothesis is
   refuted for `Keep`; the commit inflation is per-block geometry, not
   churn.** (With `CachedPayloadDecommit::Release` the cache instead
   decommits at deposit and recommits at hit — the P619 path,
   `alloc_core_large.rs:426-470`.)

What is still NOT proven from source: which Windows kernel path converts
this geometry into the 3.6-4.4x WALL time while faults and cycles stay
near-parity. Linux carries the SAME 4 MiB geometry under `production` and
beats mimalloc, so the rounding alone is not the time; the Windows
commit-charge and reserve/release surface the geometry drives is what the
finer span removes. G1_WJ1 (`docs/perf/G1_WJ1_WINDOWS_SPAN_RESERVE.md`)
measured this surface before: a separately-committed region costs ~270 us
to release where a one-call region costs ~4 us — commit-shape costs on
Windows are real and large; the residual attribution is measurement work
(see the last section).

## Decision: no default change

`production-fast` already sizes these blocks finely through `windows-large-spans`
(P652). That sizing costs more `realloc` moves and less cache sharing, which is
why it is a feature and not part of `production`; widening it to aligned requests
in `production` would take that trade by default, so it is not done.

What the source does not prove is which kernel cost turns the larger commit into
the measured time ratio: Linux has the same 4 MiB geometry and is faster than
mimalloc there. The measurement below decides whether the existing feature
closes the gap.

## Measurement preregistered before dispatch

`docs/perf/t698/aligned_windows/prereg.json`: `production` against
`production-fast` on the t671 judge (ref `t671-series`), Windows, scenarios
`aligned_128` and `aligned_64k`, target `head/mi` at most 1.10, ten hosts, seeds
1,3,5,7,9,11,13,15, job-level seeded control. If `aligned_64k` still misses the
bound, the span size is not the whole cause and the time has to be attributed on
a native Windows profile.

## Result of that series: the span size was not the cause of the time

Run 52084016785 (`t698/aligned_windows/digest.md`): `production-fast` commits
29 MiB against mimalloc's 31 MiB and is still 4.35 times slower on
`aligned_64k` (pooled, descriptive), and 1.17 times slower than `production`.
The verdict is UNDECIDED per CPU class (too few jobs whose control held). The
statement above that `production-fast` would close the gap was wrong: it closes
the memory gap only.

## The time: three kernel calls for every fresh Large block

A Large root is aligned to 4 MiB, and `aligned-vmem` found that address with a
probe: reserve with slack, release, reserve and commit. A timing probe on
hosted Windows (`examples` of branch tag `measured/p698-probe-before`, runs
52103923763 and, with the change, 52106053264; raw
`t698b/_raw_p698_probe_{before,after}.log`, rows `t698b/probe_summary.csv`)
timed 64 reservations of 320 KiB: about 10-17 us each with the probe, about
3-4 us with one `VirtualAlloc2` that takes the alignment. The allocator now
uses that call where it exists and keeps the probe as the fallback.

Time of a fresh 256 KiB block through the `SeferAlloc` static (entry point:
`GlobalAlloc::alloc` on a named static, not an installed global allocator),
microseconds, range of three hosts' medians:

| features | before | after | mimalloc (after run) |
|---|---|---|---|
| `production` | 8.3-10.2 | 6.8-7.6 | 3.2-3.7 |
| `production-fast` | 16.5-19.1 | 6.1-6.9 | 2.6-2.9 |

The before and after runs are on different hosted machines.

About twice mimalloc remains. One `VirtualAlloc2` is still about 3 us of it, and
mimalloc takes such blocks from memory it reserved earlier. Regions that would
do the same here (`large-region`) were tried on Windows and rejected (card 174).
The judge series that decide this change are preregistered in
`t698b/{vs_mimalloc,vs_before}/prereg.json`.

## Verdicts of the judge series

Windows, scenario `aligned_64k`, commit `a71258242` for the changed code; the
ratios are pooled and descriptive, the verdicts are per CPU class.

| series | compares | pooled | verdict |
|---|---|---|---|
| `t698b/vs_mimalloc` | `production-fast` against mimalloc | 2.06 | NO-GO against 1.10: EPYC 9V45 at 2.02, EPYC 7763 short of jobs |
| `t698b/vs_before` | `production` with the call against without it (`6cfee1f1d`) | 0.90 | UNDECIDED after the one top-up: EPYC 7763 GO, EPYC 9V45 has 1 anchor-valid job of 3 |

Plain `production` stays about 3.5 times mimalloc on this load
(`vs_before/digest.md`, head against mimalloc).

Regression proof: run 52137296350 (fork, Windows). Both `aligned-vmem` tests
(`windows_aligned_single_region`, `windows_aligned_reserve_refused`) pass with
the call and fail with it switched off.

## Corrections and next step

- "Process cycles near parity" above is not a sound reading: process start
  dominates that counter on so short a load.
- `large-region` would not avoid the call here: it exists on 64-bit Linux only
  and refuses alignment above 4096 bytes
  (`large/region/region_block.rs`).
- Next: the existing `medium-classes` feature puts these blocks into shared
  segments; its run is preregistered in `T698C_PREREG.md`.
