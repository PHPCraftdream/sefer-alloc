# Linux guard zones under `hardened` (#655) — design and price only

Design only; coordinator decision pending. Scope: Small segments on Linux
with 4 KiB pages and `hardened` enabled. Large and primordial segments and
builds without `hardened` are excluded.

## 1. Design

In each new hardened Small segment (4 MiB = 1024 pages of 4 KiB;
`PAGES_PER_SEGMENT = SEGMENT / PAGE` = 1024,
`crates/core/sefer-segment/src/segment/segment_header/segment_header_impl/segment_header_impl.rs:145-147`),
page index 512 (offset 2 MiB) is permanently excluded from allocation:

- One `mprotect` on that page range with `PROT_NONE`, issued before the
  segment header is published and the route slot becomes visible.
- The page index is excluded from every path that hands out or touches
  payload pages: fresh run issue, bump/carve, free-list reuse, page-map
  reuse after reset, lazy commit, decommit/recommit, and the whole pool
  lifecycle (recycled segments keep the split; the guard is never
  re-enabled once set).
- Fail closed: if `mprotect` fails, segment creation fails with the
  ordinary OOM-style error; a segment is never published unguarded.
- Not a probabilistic defense: one fixed tripwire per segment, mid-payload.

Rejected alternatives (recorded, not revisited): reservation slack — the
existing slack does NOT double VA, but its guard would be boundary-only;
checked canaries — hot-path cost plus forgeable, detect-at-free.

## 2. Payload loss — symbolic

Let `H` = header/heads pages (`H < 512`, symbolic), `k` = run size in
pages. Runs are page-granular, so a run either fits fully below or above
the guard:

- Today: `floor((1024 − H) / k)` k-page runs per segment.
- With guard: `floor((512 − H) / k) + floor(511 / k)`.
- Loss is `0` or `1` run per segment, worst case `k` pages.

Numeric hypotheticals (illustrative only, not measured geometry):
`H = 16, k = 1`: 496 + 511 = 1007 vs 1008 → loss 1 page (4 KiB).
`H = 16, k = 16`: 31 + 31 = 62 vs 63 → loss 1 run (16 pages = 64 KiB).
Actual `H`/`k` per class must be read from the real layout constants
before publication of any numbers.

## 3. VA, RSS, VMAs, THP

- VA: no extra VA per segment, but the loss can force more segments for
  the same payload demand — VA growth is possible and gated below.
- RSS: `PROT_NONE` does not discard resident pages; the guard is safe only
  because it is never committed or touched — exclusion must precede any
  commit, and no path may depend on protection dropping RSS.
- VMAs: the split yields +2 VMA per guarded segment (RW | NONE | RW),
  permanent for the segment's life, including pool recycle.
- THP: the guard blocks huge-page formation across 2 MiB; the lower half
  can still form a huge page, the upper half cannot. Large segments are
  out of scope, so today's Large-THP default is unaffected.

## 4. Speed

Cost: one `mprotect` per segment creation; the target is no added
instructions on the alloc/free fast path — a target to be verified, not a
fact — and this is NOT zero-cost — the §2 run loss and the
mapping split are real prices. Ideal example only, 16-byte class: one
segment can serve ~4 MiB/16 B ≈ 2^18 allocations, so ≈ 1 creation syscall
per ~262k ideal 16-byte allocations. Sparsity caveat: sparse or mixed-size
demand carves segments faster, so the amortization degrades toward one
syscall per far fewer allocations; only the paired gate can price it.

## 5. Catches and misses

Catches: a linear access walking across the page-512 boundary from either
side faults immediately at the violating instruction; stray allocator
bookkeeping writes into the excluded page also fault.
Misses: everything that stops short of the boundary (within-page and
short walks), far jumps that land elsewhere, all header/metadata
corruption (unmodified), all non-Small segments, non-4K-Linux, and all
builds without `hardened`. No exploitation details are recorded here.

## 6. Coverage metric (preregistered)

Enumerate every adjacent payload page boundary `H→H+1` through
`1022→1023` equally; one forward one-page crossing per boundary; exactly
the `511→512` crossing becomes entry into the guard. Coverage is therefore
`1 / (1023 − H)` ≤ `1/512` ≈ 0.1954 % for `H < 512` — this is a crossing
coverage fraction, not an incident probability — far below the proposed
minimum of 5 % (one in twenty). Recommendation: **NO-GO now**.

## 7. Gate — NO-GO unless all pass (preregistered before the first run)

1. Correctness: hardened-Linux tests green; counterfactual tests red
   without the change: (a) guard `PROT_NONE` before route publication,
   (b) no issue/bump/reuse/commit path can yield page 512, (c) injected
   `mprotect` failure fails closed, (d) pool recycle keeps the split and
   never re-enables the page, (e) fault observed in a child process, not
   by corrupting the parent.
2. Speed and memory: 30 fresh process pairs — 15 AB, 15 BA — hardened vs
   hardened-with-guard, fixed work, per the standing perf-gate rules; two
   workloads (dense 16-byte fill, sparse mixed-class churn); verify both
   halves of guarded segments are exercised and count guard hits; pin
   source SHAs. Median paired B/A ≤ 1.02 for BOTH full-round and
   sub-window timing and for peak RSS and VA per workload; VMA delta
   ≤ +2 per retained guard (RW | NONE | RW split) vs the uniform-RW
   baseline, no accumulation across lifecycle churn. Report BOTH the
   sub-window metric and the full-round mean for the same harness, raw
   logs + summary CSV.
3. Coverage: §6's ≥ 5 % computed from the real layout constants.
Any missed or unregistered threshold = NO-GO, recorded in the
correctness index in the same commit.
