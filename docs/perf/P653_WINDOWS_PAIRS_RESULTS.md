# P653 results: `alloc` alone brings nothing; 64 KiB pages from the 33rd segment on join `production-fast`

Measurement, 2026-12-23, task #590. Preregistration `docs/perf/P653_WINDOWS_PAIRS_PREREG.md`; generated
tables `docs/perf/P653_WINDOWS_PAIRS_DIGEST_ALLOC.md`, `docs/perf/P653_WINDOWS_PAIRS_DIGEST_PAGES64K.md` and
`docs/perf/P653_WINDOWS_PAIRS_DIGEST_PAGES64K_V2.md`;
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

## C. `windows-64k-pages` from the 33rd small segment on (run 51345773189): GO

| scenario | head/base, pooled [95 % CI] | head over mimalloc, pooled | peak working set, base to head, MiB |
|---|---|---|---|
| `growmix` | 0.5753 [0.5650; 0.5858] | 0.5526 | 1212.2 to 1212.5 |
| `regrow` | 0.6444 [0.6360; 0.6528] | 0.5838 | 614.5 to 614.7 |
| `grow1k` | 0.7120 [0.6841; 0.7411] | 0.5464 | 1043.0 to 1043.0 |
| `grow64` | 0.8554 [0.8232; 0.8889] | 0.8862 | 1229.5 to 1229.5 |
| `phase` | 0.9858 [0.9799; 0.9917] | 1.0207 | 179.7 to **236.0** |
| `wild` | 0.9992 [0.9919; 1.0065] | 1.1275 | 56.1 to 56.1 |
| `large` | 1.0002 [0.9890; 1.0115] | 0.9019 | 24.5 to 24.5 |

- Every bound of the preregistration holds, so the feature joins `production-fast`.
- **The memory price of `phase` is not gone, only smaller:** 1.31 of the base and 56 MiB more. The rule calls
  a breach what is above 1.10 *and* more than 64 MiB; this passes by the second half only. Against mimalloc
  `phase` now peaks at 1.15 (205.3 MiB); it was below it before.
- **Activation:** segments with 64 KiB pages in the diagnostic build: `growmix` 257, `grow64` and `grow1k` 224,
  `regrow` 113, `phase` 37, `wild` and `large` 0.
- **Against the prediction:** compared with part B (another run), `growmix` keeps about 86 % of its gain
  (a tenth was expected to go) and `regrow` about 76 % (a quarter). `phase` stayed inside the rule, as
  predicted, but close to it.
- `wild` stays the losing scenario on Windows against mimalloc; these pages do nothing for it.
