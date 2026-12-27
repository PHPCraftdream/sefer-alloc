# P693: one short thread on Linux, first attribution run

Task #693. Fork run 52086965366 (`p669-churn`, `p693: true`), one hosted Ubuntu
host, commit `eb7dae7a7`. One scoped worker takes and frees 1024 blocks of
1-2 KiB (the P669 `short` cell, stream 0). Files: `p693_run_52086965366/`.

## Observed

| | `production` | mimalloc |
|---|---:|---:|
| instructions, worker (Callgrind, clean builds) | 208,090 | 532,606 |
| minor faults, `vec` phase | 13 | 2 |
| minor faults, `alloc` phase | **427** | **1** |
| minor faults, `free` phase | 4 | 0 |
| worker `mmap` / `mprotect` / `madvise` / `munmap` | 4 / 2 / 1 / 3 | 2 / 2 / 1 / 3 |

The diagnostic build counts 1024 primordial blocks with 1024 own-bank hits, 65
refill events, no Large Keep pass and no Large slot inspection.

## What follows

- The gap is not instruction count: Sefer runs fewer instructions than mimalloc
  in this cell, with a similar number of VM calls.
- Sefer takes one minor fault per touched base page; mimalloc takes one for the
  whole phase, which is what a huge page under `MADV_HUGEPAGE` gives. The page
  size mimalloc got was not read in this run, so that part is an inference.
- Both suspects merged from #674 are out: the primordial blocks use the own
  bank, and nothing rescans foreign Large frees.

## Not shown

One host, one run, one thread: no time was measured here, so the share of the
P669 wall gap that the faults explain is not established. P669 runs many threads
one after another; whether a recycled heap slot faults the same pages again
(after the exit path gives them back) was not measured.
