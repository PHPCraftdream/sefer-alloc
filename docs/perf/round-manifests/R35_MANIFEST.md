# Round 35 manifest — Task #224 combined #223/#225 measurement

## Commit derivation

The commit table below is derived from exactly `git log --reverse --format="%H|%cI|%s" e6811f733ebd207d228fbd5bdd428130a7e96f6b..be2d854e92069c8f16f448e7bafe2a31d013b539`. This range contains 10 actual commits (including the #223/#225 runtime commits and their merges); taxonomy is classified from each actual subject/prefix.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `a5e3f96f6017d7714fdc5bfa1d315bae5daaa690` | 2026-11-27T06:01:54+01:00 | `perf(runtime)` | back the SmallSidecar with an OS-zeroed span, drop the 40 KiB registration zero-fill (#223) |
| 2 | `b3a0d140b4ad9bfba3f99878d117617e3c0a07f2` | 2026-11-27T08:22:21+01:00 | `test(segment)` | verify the OS-zeroed SmallSidecar backing, wire its miri/loom paths (#223) |
| 3 | `5113a7a413d65065d045d932bd28dda3f57437c0` | 2026-11-27T08:22:21+01:00 | `ci(evidence)` | EV-1 reverify request for the 22 rows the #223 sidecar backing made stale |
| 4 | `7cc1b21af7fc98a1b604fabfde27e67143da6068` | 2026-11-27T09:24:37+01:00 | `ci(evidence)` | refresh the 22 rows the #223 sidecar backing made stale; the temporary reverify config is removed |
| 5 | `d9a18b44c9cec83716aa1690bd81fe0d3d5b0692` | 2026-11-27T10:16:25+01:00 | merge | Merge pull request #306 from PHPCraftdream/p223s-sidecar-split-20261127 |
| 6 | `581963c62ae1a3de5537d514188368aa5ef64067` | 2026-11-29T01:53:53+01:00 | `perf(runtime)` | carve a Small batch leaf by leaf, one Release class store per block (#225) |
| 7 | `fa149d5fa77e928da381d5ccd2b3c0d54016abcc` | 2026-11-29T01:53:53+01:00 | `test(segment)` | cover leaf-grouped batch carve, guard the issue_local Release store (#225) |
| 8 | `84ce3b159718235bbd72042eeb96dcfe3730d9eb` | 2026-11-29T01:53:54+01:00 | `ci(evidence)` | EV-1 reverify request for the 22 rows the #225 leaf-grouped carve made stale |
| 9 | `d55db540f7123e45255ac711e4b3420831e318b0` | 2026-11-29T02:29:01+01:00 | `ci(evidence)` | refresh the 22 rows the #225 leaf-grouped carve made stale; the temporary reverify config is removed |
| 10 | `be2d854e92069c8f16f448e7bafe2a31d013b539` | 2026-11-29T03:18:26+01:00 | merge | Merge pull request #309 from PHPCraftdream/p225c-cold-carve-20261129 |

## Source-scope comparison

The exact checks were `git diff --name-only d55db540f7123e45255ac711e4b3420831e318b0..be2d854e92069c8f16f448e7bafe2a31d013b539` (no paths: PR #309 head and merge have identical trees) and, separately, `git diff --name-only 7d15f472efeac98468a99d403b6fb41e736052c0..be2d854e92069c8f16f448e7bafe2a31d013b539` (the dispatch-run head differs from merge). The latter's exact changed paths are `.github/evidence-reverify.json`, `.github/gate-run.json`, `docs/evidence/REGISTRY.md`, and the 22 raw reverify logs `_raw_reverify_{R-Ph3a-native,R0-16,R0-17,R0-19,R0-20,R0-21,R0-22,R4a-03,R4b-01,R4c-05,R4c-06,R4c-07,R5b-10,R5b-12,R5b-13,R5b-14,R6a-A10,R6a-E1,R6a-E2,R6a-E3,R6a-EX2,R6a-EX4}.log` under `docs/evidence/`. Thus the merge adds evidence/CI metadata relative to run head, not source or benchmark inputs; no claim is made that dispatch SHA equals PR head or merge SHA.

## Round verdict

- #223 and #225 are merged runtime changes; this task measures their combined base→d9a18b44→be2d854e effect and does not attribute a combined-window delta to either commit individually.
- The round includes `perf(runtime)` commits. Default-feature composition is unchanged; default behavior changes via merged runtime changes.
- Designated final #225 measurement is Actions run `46203528838`, checked-out dispatch head `7d15f472efeac98468a99d403b6fb41e736052c0`; merged PR #309 head `d55db540f7123e45255ac711e4b3420831e318b0`, merge `be2d854e92069c8f16f448e7bafe2a31d013b539`.
- No new wall-clock run; README wall-clock tables were not refreshed.

## Evidence inventory and byte policy

Full perf-gate logs are compressed under `docs/perf/P223_full_perfgate_base.gz` (59,055 bytes), `P223_full_perfgate_main1.gz` (70,845 bytes), `P223_full_perfgate_main2.gz` (58,891 bytes), `P223_full_perfgate_pr305.gz` (52,527 bytes), and `P225_full_perfgate_dispatch.log.gz` (69,061 bytes). These five gzip files are the full raw-log inventory: **5 raw-log files, 310,379 bytes total**. Compact log excerpts are derivative evidence, not raw logs; there are five, each below 200 KiB and ending `# TRUNCATED`. The script asserts exact job labels, IDs, SHAs, 106 Ir occurrences and 106 distinct names per profile, repeated-name equality, same-SHA repeat equality, PR #305 control equality, focus Ir inputs, exact sorted name-and-value anomaly lists, and arithmetic headline and mimalloc-gap percentages. It generates the full 212-data-row CSV (plus header). The P225 dispatch excerpt is `docs/perf/P225_perfgate_dispatch_excerpt.log`. It does not execute benches or artifacts.

Evidence retention outcome: 5 compressed full logs (310,379 bytes total), 5 compact excerpts, 1 CSV and 1 combined report. Check file count/bytes after generation with `node -e "const fs=require('node:fs');const p='docs/perf/';const a=['P223_full_perfgate_base.gz','P223_full_perfgate_main1.gz','P223_full_perfgate_main2.gz','P223_full_perfgate_pr305.gz','P225_full_perfgate_dispatch.log.gz'];console.log(a.length, a.reduce((n,f)=>n+fs.statSync(p+f).size,0))"`.

## Item outcomes

- #223/#225 combined measurement: recorded in `P224_COMBINED_MEASUREMENT_REPORT.md`, with per-profile baseline reference in `IAI_BASELINE.md`.
- Residual cold gap vs mimalloc remains OPEN as item 158 in `OPEN_ITEMS.md`; profile-supported next step is a falsifiable refill-miss path attribution.
- No independent CPU A/B verdict is included in this combined IAI report.
