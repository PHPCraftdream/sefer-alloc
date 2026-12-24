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

## Second version, four times the room: NO-GO, no better in one scenario and worse in two, taken out

- **Run B** (51344492254, `docs/perf/P652_WINDOWS_LARGE_SPANS_DIGEST_GROWTH_V2.md`): `realloc_x2_cold` 1.0842 [1.0004; 1.1751],
  `realloc_x2_warm` 1.1187 [0.9967; 1.2555], `vecgrow` 1.0253 [1.0190; 1.0317].
- **Run A** (51344481658, `docs/perf/P652_WINDOWS_LARGE_SPANS_DIGEST_G1_V2.md`): GO by itself, `large` 0.9230
  [0.9178; 0.9282], the others at most 1.0068; peak commit `wild` 434.6 and `phase` 601.8 MiB, more than
  the first version's 431.5 and 542.7. It does not change the decision: run B failed.
- The idea was wrong: an extra copy was not the main cost. The slowdown depends on the processor (EPYC 9V45
  and Xeon 8573C 1.15 to 1.27, EPYC 9V74 and 7763 about 1.0), and page faults of the process rise with the
  room (2405 without the feature, 2536 with twice, 2663 with four times the room).
- **Likely, not proven:** with the 4 MiB rounding every step of the chain reuses the same cached span, whose
  pages are already resident; finer spans are too different in size to stand in for one another.
- By the preregistration this was the last attempt on these scenarios. The tree keeps the first version.

## Retest of the first version on the per-arm judge, growth scenarios: NO-GO again

- Run 51390852137, six Windows hosts, `docs/perf/P652_WINDOWS_LARGE_SPANS_DIGEST_GROWTH_RETEST.md`: `realloc_x2_cold` 1.0789
  [1.0457; 1.1130] against 1.05, `realloc_x2_warm` 0.9090, `vecgrow` 1.0062. The old judge had 1.0869, 0.9112 and
  1.0079, so the first verdict was not an artefact.
- The loss is on Xeon 8573C (1.0995); EPYC 7763 and 9V74 have 1.03 and 1.05 (one host each).
- Against mimalloc the losing scenario is at 0.8247 with the feature and 0.7644 without it.

## Retest, the seven G1 scenarios: GO, and the verdict of the retest

- Run 51390877355, six Windows hosts, `docs/perf/P652_WINDOWS_LARGE_SPANS_DIGEST_G1_RETEST.md`: `large` 0.9186 [0.8833; 0.9552],
  the other six 0.9978 to 1.0034, no memory breach. Peak commit `wild` 1214.2 to 431.5 MiB, `phase` 1730.3 to
  542.8, `large` 2041.9 to 1799.1, the others unchanged: the commit rule holds.
- **Verdict of the retest: NO-GO**, by `realloc_x2_cold` alone, exactly as with the old judge. As preregistered there
  is no fourth measurement; an exception is up to the owner.

## Where this leaves the feature

It solves what it was built for (commit equal to mimalloc, `large` 7 % faster) and stays opt-in. Against
mimalloc the losing scenario is still ahead: `realloc_x2_cold` 0.8510 with the first version. Whether that is
worth the exception for `production-fast` is the owner's decision.

## Owner decision, 2026-12-24

`windows-large-spans` joins `production-fast` as an exception to the growth bound. The verdict above stands as
measured.
