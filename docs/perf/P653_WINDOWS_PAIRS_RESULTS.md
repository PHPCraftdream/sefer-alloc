# P653 results: `alloc` alone brings nothing; 64 KiB pages halve two scenarios and break the memory rule

Measurement, 2026-12-23, task #590. Preregistration `docs/perf/P653_WINDOWS_PAIRS_PREREG.md`; generated
tables `docs/perf/P653_WINDOWS_PAIRS_DIGEST_ALLOC.md` and `docs/perf/P653_WINDOWS_PAIRS_DIGEST_PAGES64K.md`;
raw records `docs/perf/p653/`. Six Windows hosts per run, all valid; both builds `production-fast`;
entry point `sefer_default`.

## A. `alloc` without a frame, alone (run 51324986183): not adopted

- UNDECIDED: `wild` head/base 0.9999 [0.9963; 1.0035] against a bound of 1.00; `grow1k` upper bound
  1.0214 against 1.015. The rule adopts only a GO. The second dispatch is not used: no scenario has a
  point below 0.9997, so there is nothing to win.
- **For P648:** without the `free` half `wild` shows no loss, so the 1.0825 of P648 came from the
  `free` half, the comparison of the segment kind with immediates instead of the table.

## B. `windows-64k-pages` (run 51324992976): NO-GO by the memory rule

| scenario | head/base, pooled [95 % CI] | peak working set, base to head, MiB |
|---|---|---|
| `growmix` | 0.5056 [0.5016; 0.5095] | 1212.2 to 1212.6 |
| `regrow` | 0.5344 [0.5231; 0.5460] | 614.5 to 614.7 |
| `grow1k` | 0.6591 [0.6038; 0.7194] | 1043.0 to 1043.0 |
| `grow64` | 0.8504 [0.8184; 0.8837] | 1229.5 to 1229.5 |
| `phase` | 0.9443 [0.9308; 0.9580] | 179.7 to **262.9** |
| `wild` | 0.9887 [0.9696; 1.0082] | 56.0 to 98.0 |
| `large` | 1.0113 [1.0029; 1.0198] | 24.5 to 31.9 |

- Decided by: the breach in `phase` (1.46 of the base and 83 MiB more) and the upper bound of `large`
  (1.0198 against 1.015).
- The time target is met by far: `grow64` 0.8504 against 0.97, and 0.8715 of mimalloc.
- The number of page faults in the growth scenarios does not change; the time per fault does. So the
  expected evidence "fewer faults" was wrong, and the resident set of the sparse scenarios is the
  evidence that the pages were in use.

## What follows

The memory price falls on programs with few small segments, the gain on programs with many. The next
version switches the pages on only from a settable number of small segments of the process on, and gets
its own preregistered run. This version does not join `production-fast`.
