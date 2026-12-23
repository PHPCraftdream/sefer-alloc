# P663: 64 KiB pages for Large blocks behind the density gate (64-bit Windows)

Design, 2026-12-23, task #595. Feature `windows-large-64k-pages` (implies `windows-64k-pages` and
`dense-large-huge`; in no bundle). The first form, without the
one-call check, is measured in `P663_RESULTS.md`; the present one is not. The reason to build it is the ungated probe
`P659_PROBE_RESULTS.md`.

## Behaviour

- The gate is that of `dense-large-huge` (two dense blocks open it, checks with back-off, more than half of the
  last eight check samples sparse close it). Judged are fresh blocks below 8 MiB.
- Eligible: 4 KiB base pages and the 64 KiB path not refused. Off under an explicit huge-page setting, a published
  runtime huge-page policy, `windows_64k_pages_after_segments(0)`, `numa-aware`, `large-reserved-capacity`, miri.
  No switch of its own.
- The page size is fixed by the reservation, so the gate is asked before it. While open, a fresh Large mapping
  with alignment below 4 MiB is reserved with `try_reserve_aligned_prefer_64k_pages`.
- A check, and every mapping of a closed gate, stays on 4 KiB pages: on 64 KiB pages one touched byte would read
  as sixteen resident pages.
- A refusal latches the path off for the process (as for small segments); the gate then changes nothing.
- A span that is not a multiple of 64 KiB (`exact-span-large`) takes the plain path.
- Large cache hits keep their pages and are not judged. `large-region` stays off on Windows.

## Residency query

`K32QueryWorkingSetEx`, 128 pages a call (2 KiB of stack, no allocation). The first call asks about 128 pages spread
over the block; fewer than a quarter resident means sparse. Otherwise every base page is counted, at most 16 more
calls for the largest judged block (8 MiB), so a program that writes one page in every stride does not read as dense. A page trimmed from the working set counts as absent, so the gate errs towards
"sparse".

The gate asks twice to open, then once per check (every 64 to 1024 Large allocations); while closed and sparse,
once per 32 fresh blocks at most after the first five samples.

## Memory calls on such a span

| path | call | on 64 KiB pages |
|---|---|---|
| terminal release (free, eviction, decay, trim, idle release, heap drop) | `VirtualFree(MEM_RELEASE)` of the one region | as for any reservation |
| cache deposit under `CachedPayloadDecommit::Release` | `MEM_DECOMMIT` from the payload, 4 KiB into the first large page | partial decommit is not documented; a refusal leaves the pages committed, and no caller assumes zero after a cache hit |
| cache hit after that | `MEM_COMMIT` of the same range | idempotent |
| in-place `realloc` | none (within the committed span) | |
| `large-reserved-capacity` commit | not reachable: the gate is off | |

## Counters

`win64k_reservations` counts every 64 KiB reservation; `win64k_large_reservations` the Large ones. The gate's
record on Windows: `advised_bytes` is the bytes of Large mappings reserved with 64 KiB pages.

## Open

A program that turns sparse keeps cached 64 KiB spans until they are released. Time, peak memory and the cost of
the query have to be measured (`OPEN_ITEMS.md` item 178).
