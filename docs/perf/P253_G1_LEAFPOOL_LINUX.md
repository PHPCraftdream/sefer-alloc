# Task #238 — sidecar leaf chunks from a huge-page-eligible pool on a hosted Linux runner

Taxonomy: this report is `bench` (measurement). The code change it measures is the `perf(runtime)` commit of the same
pull request (`POOL_FROM_CHUNK` in `leaf_classes.rs`). Wall-clock rotation on one runner; instruction counts of the
change are in the pull request's perf-gate comparison, not here.

## 1. Question

`P237_G1_LINUX_ATTRIBUTION.md` section 3.1 attributed 17.6 thousand of the 36.5 thousand page faults of SeferAlloc's `grow1k`
scenario to the sidecar class-code tables: each segment's table (256 KiB for a filled 4 MiB segment) is taken from glibc
`malloc` in 4 KiB chunks and first touched at 4 KiB. A reading of the `strace -k` data in the artifact of the
`g1-fault-profile` run `46355520419` (not committed, 1.7 MB) adds that the glibc heap only grows there (501 `brk`
growths in `grow1k`, no shrink): the cost is first touch of retained, growing memory, not churn. Does taking the
chunks from huge-page-advised slabs remove the faults, how much time does that return, and what does it cost in RSS?

## 2. Identity of the measured data

- Source: branch `p253-leafpool-20261130` at commit `31a6dfb3` (a prototype commit; the branch stays on the remote for
  this identity). The shipped code differs in the constant (4, the arm `p4`) and in asking `from_pool(chunk)` instead of
  comparing with the constant directly, which is the same test on Linux. The change adds a process-wide pool of 2 MiB
  aligned slabs advised `MADV_HUGEPAGE`; leaf chunks with index
  `POOL_FROM_CHUNK` or higher come from it, lower ones from `System` as before. Free chunks are linked through their
  first word, so the pool never allocates through the global allocator.
- Run: workflow `g1-owncache-paired` dispatched from that branch (a workflow run uses the workflow file of the ref it is
  dispatched from; the file at that commit is committed here as `.github/workflows/g1-leafpool-paired.yml`, with the
  name, the header comment and the first check of the constant changed to the shipped value, the build and rotation steps
  the same), run `46428072401`, one hosted runner, machine record in `P253_g1_leafpool_paired_46428072401_machine.txt`.
- Arms: `b` (`POOL_FROM_CHUNK` = `usize::MAX`, pool off, the behaviour of `main`), `p16`, `p4`, `ctl` (the `b` binary
  again: the noise floor) and `mi` (mimalloc through the same judge binary). Six G1 scenarios, nine repetitions, one
  process per run, the five arms in a rotated order per scenario and repetition (270 runs). The binaries'
  hashes are in `P253_g1_leafpool_paired_46428072401_bin.sha256`, the rewritten lines in `..._values.txt`.
- Every table below and the CSV are derived by `scripts/p253_leafpool_report.mjs` from the committed raw file
  `P253_g1_leafpool_paired_46428072401_raw.jsonl.gz`. The script asserts the facts section 5 states.
  `node scripts/p253_leafpool_report.mjs --check` fails when a committed output is stale.

## 3. Result

<!-- GENERATED:summary -->
| scenario | p4 time / b time (median of ratios; faster in) | p16 time / b time | page faults b -> p4 | ns/op over mimalloc b -> p4 | peak RSS MiB b / p4 |
|---|---|---|---|---|---|
| grow64 | 0.926 (9/9) | 0.945 (9/9) | 55,747 -> 40,395 | 1.262 -> 1.176 | 1,295 / 1,295 |
| grow1k | 0.933 (9/9) | 0.953 (9/9) | 24,997 -> 9,643 | 1.219 -> 1.128 | 1,174 / 1,174 |
| growmix | 0.965 (9/9) | 0.984 (7/9) | 31,218 -> 13,804 | 1.286 -> 1.229 | 1,344 / 1,344 |
| regrow | 0.953 (9/9) | 0.961 (9/9) | 20,495 -> 11,775 | 1.180 -> 1.127 | 680 / 680 |
| wild | 1.004 (3/9) | 1.005 (2/9) | 9,531 -> 9,496 | 1.003 -> 1.007 | 110 / 111 |
| phase | 1.002 (4/9) | 1.008 (3/9) | 10,961 -> 9,574 | 1.035 -> 1.035 | 307 / 308 |
<!-- /GENERATED:summary -->

Ratios are per-repetition (the arm's time over `b`'s time in the same repetition and scenario); the table gives the
median of the nine and the number of repetitions in which the arm is faster than `b`.

## 4. All measured values

<!-- GENERATED:tables -->
#### `grow64`

| arm | runs | median ns/op | ratio to b (median of per-repetition ratios; min-max; faster in) | ns/op over mimalloc | user ms | kernel ms | page faults | peak RSS MiB | end RSS MiB | AnonHuge peak MiB |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| b (pool off) | 9 | 15.96 | 1.000 (1.00-1.00; 0/9) | 1.262 | 320 | 210 | 55,747 | 1,295 | 90 | 1,080 |
| p16 | 9 | 15.04 | 0.945 (0.92-0.98; 9/9) | 1.189 | 300 | 200 | 43,689 | 1,295 | 91 | 1,128 |
| p4 | 9 | 14.87 | 0.926 (0.90-0.95; 9/9) | 1.176 | 300 | 190 | 40,395 | 1,295 | 90 | 1,140 |
| ctl (b again) | 9 | 16.04 | 1.002 (0.99-1.02; 4/9) | 1.268 | 320 | 210 | 55,748 | 1,295 | 90 | 1,080 |
| mi (mimalloc) | 9 | 12.65 | 0.785 (0.75-0.80; 9/9) | 1.000 | 250 | 160 | 33,469 | 1,162 | 1,034 | 1,030 |

#### `grow1k`

| arm | runs | median ns/op | ratio to b (median of per-repetition ratios; min-max; faster in) | ns/op over mimalloc | user ms | kernel ms | page faults | peak RSS MiB | end RSS MiB | AnonHuge peak MiB |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| b (pool off) | 9 | 97.41 | 1.000 (1.00-1.00; 0/9) | 1.219 | 40 | 160 | 24,997 | 1,174 | 90 | 1,080 |
| p16 | 9 | 91.16 | 0.953 (0.92-0.97; 9/9) | 1.141 | 40 | 140 | 12,939 | 1,175 | 91 | 1,128 |
| p4 | 9 | 90.10 | 0.933 (0.91-0.95; 9/9) | 1.128 | 40 | 140 | 9,643 | 1,174 | 90 | 1,140 |
| ctl (b again) | 9 | 97.26 | 1.004 (0.98-1.04; 4/9) | 1.217 | 40 | 150 | 24,996 | 1,174 | 90 | 1,080 |
| mi (mimalloc) | 9 | 79.90 | 0.844 (0.80-0.87; 9/9) | 1.000 | 40 | 110 | 2,750 | 1,042 | 1,034 | 1,030 |

#### `growmix`

| arm | runs | median ns/op | ratio to b (median of per-repetition ratios; min-max; faster in) | ns/op over mimalloc | user ms | kernel ms | page faults | peak RSS MiB | end RSS MiB | AnonHuge peak MiB |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| b (pool off) | 9 | 110.33 | 1.000 (1.00-1.00; 0/9) | 1.286 | 140 | 180 | 31,218 | 1,344 | 1,322 | 1,226 |
| p16 | 9 | 108.59 | 0.984 (0.97-1.01; 7/9) | 1.266 | 150 | 160 | 17,542 | 1,345 | 1,323 | 1,280 |
| p4 | 9 | 105.41 | 0.965 (0.94-0.97; 9/9) | 1.229 | 140 | 160 | 13,804 | 1,344 | 1,322 | 1,294 |
| ctl (b again) | 9 | 109.95 | 0.995 (0.98-1.02; 7/9) | 1.282 | 150 | 170 | 31,218 | 1,344 | 1,322 | 1,226 |
| mi (mimalloc) | 9 | 85.77 | 0.778 (0.76-0.79; 9/9) | 1.000 | 110 | 130 | 6,494 | 1,162 | 1,140 | 1,136 |

#### `regrow`

| arm | runs | median ns/op | ratio to b (median of per-repetition ratios; min-max; faster in) | ns/op over mimalloc | user ms | kernel ms | page faults | peak RSS MiB | end RSS MiB | AnonHuge peak MiB |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| b (pool off) | 9 | 85.22 | 1.000 (1.00-1.00; 0/9) | 1.180 | 90 | 90 | 20,495 | 680 | 103 | 608 |
| p16 | 9 | 82.04 | 0.961 (0.91-0.99; 9/9) | 1.136 | 80 | 90 | 13,649 | 681 | 104 | 636 |
| p4 | 9 | 81.38 | 0.953 (0.88-0.98; 9/9) | 1.127 | 80 | 90 | 11,775 | 680 | 105 | 644 |
| ctl (b again) | 9 | 85.22 | 1.002 (0.97-1.04; 4/9) | 1.180 | 90 | 100 | 20,495 | 680 | 103 | 608 |
| mi (mimalloc) | 9 | 72.22 | 0.848 (0.83-0.87; 9/9) | 1.000 | 80 | 70 | 6,197 | 589 | 574 | 570 |

#### `wild`

| arm | runs | median ns/op | ratio to b (median of per-repetition ratios; min-max; faster in) | ns/op over mimalloc | user ms | kernel ms | page faults | peak RSS MiB | end RSS MiB | AnonHuge peak MiB |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| b (pool off) | 9 | 16.41 | 1.000 (1.00-1.00; 0/9) | 1.003 | 110 | 20 | 9,531 | 110 | 89 | 76 |
| p16 | 9 | 16.46 | 1.005 (0.98-1.04; 2/9) | 1.006 | 110 | 20 | 9,530 | 110 | 89 | 76 |
| p4 | 9 | 16.47 | 1.004 (0.99-1.05; 3/9) | 1.007 | 110 | 20 | 9,496 | 111 | 91 | 78 |
| ctl (b again) | 9 | 16.58 | 1.008 (1.00-1.03; 0/9) | 1.013 | 110 | 20 | 9,529 | 110 | 89 | 76 |
| mi (mimalloc) | 9 | 16.37 | 0.998 (0.98-1.02; 6/9) | 1.000 | 90 | 40 | 779 | 421 | 420 | 416 |

#### `phase`

| arm | runs | median ns/op | ratio to b (median of per-repetition ratios; min-max; faster in) | ns/op over mimalloc | user ms | kernel ms | page faults | peak RSS MiB | end RSS MiB | AnonHuge peak MiB |
|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| b (pool off) | 9 | 12.90 | 1.000 (1.00-1.00; 0/9) | 1.035 | 420 | 50 | 10,961 | 307 | 256 | 274 |
| p16 | 9 | 13.05 | 1.008 (0.98-1.06; 3/9) | 1.047 | 410 | 50 | 10,203 | 308 | 257 | 278 |
| p4 | 9 | 12.90 | 1.002 (0.98-1.01; 4/9) | 1.035 | 410 | 50 | 9,574 | 308 | 256 | 280 |
| ctl (b again) | 9 | 12.98 | 1.006 (0.97-1.05; 3/9) | 1.041 | 410 | 50 | 10,961 | 307 | 256 | 274 |
| mi (mimalloc) | 9 | 12.47 | 0.965 (0.93-0.98; 9/9) | 1.000 | 390 | 60 | 846 | 547 | 546 | 542 |
<!-- /GENERATED:tables -->

## 5. Reading (each statement is asserted by the script)

1. Noise floor: the control arm (`b` again) is within 1% of `b` in every scenario, so differences above that are not
   noise.
2. `p4` is faster than `b` in all nine repetitions in the four growth scenarios, by at least 3% of the median, and cuts
   their page faults by more than a fifth; `p16` is never faster than `p4`. In `wild` and `phase` `p4` changes the time
   by less than 1%.
3. Mechanism evidence: with the pool, `AnonHugePages` peaks higher in every growth scenario (the tables are now huge-page
   backed) while the fault count falls.
4. RSS: peak RSS and RSS at the end of the run each move by at most 2 MiB in every scenario. Only chunks of index 4 and
   up use the pool, so a segment with fewer than 64 promoted leaves never takes a slab.
5. The pool never returns a slab to the OS. The glibc heap it replaces did not shrink either in the strace reading of
   section 1, and the end-of-run RSS of the measured arms agrees (the script asserts the 2 MiB bound).

## 6. Limits

1. One runner type and one run of nine repetitions per arm; the sizes of the gains (a few percent of the time) are what
   this run shows, not a distribution over machines.
2. A host with transparent huge pages `never` or no free huge page serves the pool's slabs at 4 KiB; that case was not
   measured (no gain and no loss expected from the same reasoning, since the pool then behaves like a chunk allocator).
3. The first four chunks of each table (the first 256 KiB of payload of a segment) still come from `System`, and page
   faults remain in the growth scenarios (for example `grow1k` 9,643 against mimalloc's 2,750).
4. Non-Linux, miri and loom builds keep `System` for every chunk.

## 7. Decision

Ship `POOL_FROM_CHUNK` = 4: the gain is measured in every growth scenario with no RSS change and no effect elsewhere.
`p16` gives less and a smaller threshold was not measured.
