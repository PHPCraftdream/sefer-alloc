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

## Addendum — #222 / #236 (2026-11-30)

Commits landed after the range above, derived from exactly `git log --reverse --format="%H|%cI|%s|%P" 0f864af71cb81b52a496423ecfe1635c87598d57..2c35b21a99b4ea9bef4f3ce456b7e2cdc3eaa201` (12 commits: the #235 report PR #323, the adaptive-pool PR #321 with its fixes, EV-1 receipts and a merge of main, and the manual measurement workflow PR #324):

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `b9971e995353a75a97515168d8f07b1f237b564e` | 2026-11-29T22:44:29+01:00 | `perf(opt-in)` | adaptive retention of empty Small segments behind `small-pool-adaptive` (#222) |
| 2 | `4f4ca6458afd6d2e99af41ff444d48a3880516cb` | 2026-11-29T22:46:13+01:00 | `ci(evidence)` | EV-1 reverify request for the 14 rows the adaptive small-pool change made stale (#222) |
| 3 | `785204ff5a5e99f9ea305da7aacf6ceedaa891de` | 2026-11-29T23:16:31+01:00 | `fix(perf)` | keep the non-adaptive pool decay path identical to main; adapt the tests that assume a fixed-pool fill (#222) |
| 4 | `0bde385406b82fee1919712b115fbc8484212406` | 2026-11-29T23:17:14+01:00 | `test(fmt)` | rustfmt the adapted pool tests and regenerate the target classification (#222) |
| 5 | `5ff9c9e9435a7dc71a8d789b337ae0cb9bbb58b6` | 2026-11-29T23:58:25+01:00 | `fix(perf)` | gate the adaptive pool config fields on small-pool-adaptive so SmallSegmentPoolConfig keeps its size (#222) |
| 6 | `bf5fe094e7401a247ddbb91508341d02c4ace9bb` | 2026-11-30T00:45:04+01:00 | merge | Merge origin/main (#322) into p222b: const tables; EV-1 re-verifies the 14 rows on the merged tree (#222) |
| 7 | `2cfc7cf950320956df0447f45dcb3d679f81c97b` | 2026-11-30T01:20:24+01:00 | `ci(evidence)` | refresh the 14 rows the adaptive small-pool change made stale; the temporary reverify config is removed (#222) |
| 8 | `a6050d1f9630df8d5b29d39cb05f9f81c6b8ec14` | 2026-11-30T01:24:46+01:00 | `bench(perf)` | no-LTO hot path after the SIZE2TAG / FREE_PARK_CAP const tables, derived report (#235) |
| 9 | `042b530844da2ef8fb8444472efa07b78a55f3e3` | 2026-11-30T01:30:53+01:00 | merge | Merge pull request #323 from PHPCraftdream/p235d-report-20261130 |
| 10 | `58a4f34383f3186e3ee8f0420801b369581552f2` | 2026-11-30T02:17:14+01:00 | merge | Merge pull request #321 from PHPCraftdream/p222b-small-pool-adaptive-20261129 |
| 11 | `c364b8f3bf0df70db239638a589b62e99e2cd4fe` | 2026-11-30T02:20:56+01:00 | `bench(perf)` | manual workflow that runs the #222 paired G1 regrow measurement on a hosted Linux runner (#236) |
| 12 | `2c35b21a99b4ea9bef4f3ce456b7e2cdc3eaa201` | 2026-11-30T02:27:05+01:00 | merge | Merge pull request #324 from PHPCraftdream/p236-p222-workflow-20261130 |

- The `perf(opt-in)` commit adds the opt-in feature `small-pool-adaptive`. Default-feature composition is unchanged and the production machine code is identical with the feature off (ghost-zero-cost green). No speedup is claimed.
- Measured result: `P222_PAIRED_RESULT.md`, derived by `scripts/p222_paired_report.mjs` from the committed raw report. Verdict NULL for `regrow`; the numbers are in that report.
- Item outcome: new `OPEN_ITEMS.md` item 159 (regrow kernel-time gap not explained).
