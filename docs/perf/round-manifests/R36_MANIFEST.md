# Round 36 manifest — Task #235 no-LTO hot path

## Commit derivation

The commit table below is derived from exactly `git log --reverse --format="%H|%cI|%s|%P" 7610ed2f9eeeb1dc51aacf03ca4c8b04fd19f654..0f864af71cb81b52a496423ecfe1635c87598d57`. The range contains 4 commits: PR #322 (the perf commit, its EV-1 request and receipts, and the merge). PR #320, which carried the first, array-form attempt, was closed unmerged; its measurement and the stack-overflow finding are in `P235_NOLTO_CONST_TABLES.md`.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `8fa85f484d1d27418626b5477ff9f3ccb88e09bf` | 2026-11-29T22:52:00+01:00 | `perf(runtime)` | make the SIZE2TAG and FREE_PARK_CAP tables visible to the inlining crate (#235) |
| 2 | `9fd9a912dc2466f81d218b56764ecb648274d6c7` | 2026-11-29T22:52:00+01:00 | `ci(evidence)` | EV-1 reverify request for the 8 rows the const tables made stale (#235) |
| 3 | `62be095c14e3bc3e9bd5a695a3671c44d0687e25` | 2026-11-29T23:25:46+01:00 | `ci(evidence)` | refresh the 8 rows the const tables made stale; the temporary reverify config is removed (#235) |
| 4 | `0f864af71cb81b52a496423ecfe1635c87598d57` | 2026-11-30T00:23:14+01:00 | merge | Merge pull request #322 from PHPCraftdream/p235c-const-tables-20261129 |

## Round verdict

- One `perf(runtime)` commit. Default-feature composition is unchanged; the change is to code generation of the existing hot path, with no new check, branch, counter, atomic or TLS access.
- Measured on CI perf-gate by Ir only; the report and both CSVs are derived by `scripts/p235_nolto_report.mjs` from the committed logs. The numbers are in the report, not repeated here.
- No wall-clock run; README wall-clock tables were not refreshed. No default or feature composition changed, so `IAI_BASELINE.md` is not refreshed by this round.
- Verdict: SHIPPED (no-LTO hot path equals thin-LTO in the bench function). Residual no-LTO bootstrap surplus is recorded on `OPEN_ITEMS.md` item 158.

## Evidence inventory and byte policy

Two compressed perf-gate logs (about 97 and 100 KB), four compressed Callgrind files (about 11-13 KB each), two CSVs and one report, all under `docs/perf/` with the `P235_` prefix. Every file is below the 200 KiB per-file ceiling.
