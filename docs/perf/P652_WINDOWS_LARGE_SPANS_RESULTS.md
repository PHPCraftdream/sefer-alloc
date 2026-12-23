# P652 results: finer Large spans on Windows

2026-12-23, task #591. Preregistration `docs/perf/P652_WINDOWS_LARGE_SPANS_PREREG.md`; generated tables
`docs/perf/P652_WINDOWS_LARGE_SPANS_DIGEST_G1.md` and `docs/perf/P652_WINDOWS_LARGE_SPANS_DIGEST_GROWTH.md`;
raw records `docs/perf/p652/`. Six Windows hosts per run, all valid; `production-fast` with the feature
over without it; entry point `sefer_default`.

## First version, twice the room for a realloc destination: NO-GO by one growth scenario

| peak commit, MiB | base | head | mimalloc |
|---|---|---|---|
| `wild` | 1214.2 | 431.5 | 427.8 |
| `phase` | 1730.2 | 542.7 | 545.6 |
| `large` | 2041.9 | 1799.0 | 1838.6 |

- **Run A** (51334132211): GO. `large` 0.9265 [0.9116; 0.9416]; the other six between 0.9998 and 1.0043,
  highest upper bound 1.0136 against 1.015. The commit rule holds: 0.36 and 0.31 of the base, and no
  scenario above it. The replay had predicted 0.36, 0.31 and 0.89 (`large`: 0.88).
- **Run B** (51334140694): NO-GO. `realloc_x2_cold` 1.0869 [1.0360; 1.1403] against 1.05;
  `realloc_x2_warm` 0.9112, `vecgrow` 1.0079.
- By the rule the feature does not join `production-fast` in this version.

## Second version, four times the room

- **Why:** a chain that doubles from 512 KiB moved once more than before, because twice the room ends at
  1 MiB. With four times the room it moves exactly as often as with the 4 MiB rounding.
- **Price, by replay:** peak commit `phase` about 587 MiB (1.075 of mimalloc instead of 0.975), `wild` 435 (1.02).
- Judged by the preregistration's second part, on its own runs.
