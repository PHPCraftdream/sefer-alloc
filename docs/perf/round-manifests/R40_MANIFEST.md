# Round 40 manifest - the three opt-ins inside `production-fast` and the bundle `production-max` (28-29 December)

## Commit derivation

The table is derived from exactly `git log --reverse --no-merges --format="%H|%cI|%s" e37f57586..727c0532f22525135793a26b8c983711bdcc192e` (33 commits: `bench` 21, `build` 2, `docs` 3, `feat` 1, `perf(opt-in)` 1, `test` 5). The category is the subject prefix. 17 merge commits in the range are left out by `--no-merges`.

`e37f57586` is the last commit that landed with the R39 manifest; that manifest ends at `099d26ff6`, and the commits between are its own document commits.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `824ea754c6b9` | 2026-12-28T18:38:16+01:00 | `bench` | bench: preregister T715 and build its harness, the longest call inside production-fast, task #710 |
| 2 | `f4736840b8bb` | 2026-12-28T18:47:15+01:00 | `test` | test: record the T715 contract step in the CI decomposition baseline, task #710 |
| 3 | `85c2e8c49f03` | 2026-12-28T19:17:41+01:00 | `bench` | bench: raw data of the first T714 exchange series, task #710 |
| 4 | `894b003fa65a` | 2026-12-28T19:36:13+01:00 | `bench` | bench: raw data of the first T714 single-thread series, task #710 |
| 5 | `1fb322472e1f` | 2026-12-28T20:09:51+01:00 | `build` | build: run globalalloc-model once per pull request, and log the Anneal check of round 40, task #710 |
| 6 | `0f4ee98267b5` | 2026-12-28T20:10:08+01:00 | `build` | build: keep globalalloc-model running for its release tags, task #710 |
| 7 | `fe0922c95243` | 2026-12-28T20:18:56+01:00 | `bench` | bench: raw data of the T714 exchange top-ups, task #710 |
| 8 | `6e6cb241de60` | 2026-12-28T20:46:52+01:00 | `bench` | bench: preregister T716, the realloc doubling chain in production-fast, task #714 |
| 9 | `dbbec169233c` | 2026-12-28T20:51:47+01:00 | `perf(opt-in)` | perf(opt-in): aligned-medium-classes acts on Windows only, task #713 |
| 10 | `77d3bdaf337a` | 2026-12-28T20:52:40+01:00 | `test` | test: record the Windows test step and refresh the inventory, task #713 |
| 11 | `4e618ee4dbbe` | 2026-12-28T21:08:29+01:00 | `bench` | bench: report T714, no visible cost of the bounded sweep inside production-fast, task #710 |
| 12 | `5a06510aafc0` | 2026-12-28T21:21:08+01:00 | `bench` | bench: keep the block list of T715 mapped until the timed drain ends, task #711 |
| 13 | `130fda7da357` | 2026-12-28T21:21:40+01:00 | `bench` | bench: raw data of the first T715 run, task #711 |
| 14 | `d3357005359f` | 2026-12-28T21:47:00+01:00 | `bench` | bench: table script of the T715 report, task #711 |
| 15 | `769826320205` | 2026-12-28T22:02:31+01:00 | `bench` | bench: report T715, the longest call inside production-fast stays under 0.6 ms, task #711 |
| 16 | `129873f7e806` | 2026-12-28T22:02:32+01:00 | `docs` | docs: record T715 in card 313, README and the changelog, task #711 |
| 17 | `78bea12bf00b` | 2026-12-28T22:30:25+01:00 | `bench` | bench: raw data of the first T716 chain series, task #714 |
| 18 | `4126966be6aa` | 2026-12-28T22:40:46+01:00 | `bench` | bench: raw data of the first T716 growth-room series, task #714 |
| 19 | `5be24ccb213b` | 2026-12-28T23:41:32+01:00 | `bench` | bench: raw data of the T716 chain top-up, task #714 |
| 20 | `0dbd69042cac` | 2026-12-29T00:12:28+01:00 | `bench` | bench: report T716, production-fast loses on the realloc chain and growth-room wins it back, task #714 |
| 21 | `3207dd4dc88b` | 2026-12-29T03:07:28+01:00 | `bench` | bench: preregister T717, production-max against production-fast, task #717 |
| 22 | `35969512bd80` | 2026-12-29T04:24:00+01:00 | `feat` | feat(features): add the opt-in bundle production-max, task #716 |
| 23 | `78f4ab7007e0` | 2026-12-29T04:34:25+01:00 | `test` | test: make three fixtures hold under production-max, task #716 |
| 24 | `3197a3ee2b1c` | 2026-12-29T05:13:05+01:00 | `test` | test: prove the pooled-slot republication by window, not by a count, task #716 |
| 25 | `3a75ef864f55` | 2026-12-29T05:16:46+01:00 | `test` | test: keep the seed of the growth-room test sparse, task #716 |
| 26 | `828f01ce2380` | 2026-12-29T06:29:32+01:00 | `bench` | bench: name the measured commit of T717, task #717 |
| 27 | `1261a9475f5d` | 2026-12-29T06:48:04+01:00 | `bench` | bench: replace a T717 dispatch that GitHub never planned, task #717 |
| 28 | `ca57587fb9cc` | 2026-12-29T08:04:31+01:00 | `bench` | bench: raw data of six T717 series, task #717 |
| 29 | `ce00265fa988` | 2026-12-29T08:16:57+01:00 | `bench` | bench: raw data of the seventh T717 series, task #717 |
| 30 | `8ca3098ab79e` | 2026-12-29T08:41:57+01:00 | `docs` | docs: plan of the pre-release review findings, cards 315 and 316, draft of the round 40 manifest, tasks #718 to #725 |
| 31 | `132a54e92739` | 2026-12-29T08:48:47+01:00 | `docs` | docs: promises in README and CHANGELOG say what the evidence shows, task #720 |
| 32 | `fbdca7389b71` | 2026-12-29T08:53:51+01:00 | `bench` | bench: raw data of the last T717 series, task #717 |
| 33 | `727c0532f225` | 2026-12-29T08:53:51+01:00 | `bench` | bench: report T717, production-max is nowhere slower than allowed and keeps its gains, task #717 |

## Default-feature impact

The `production` and `production-fast` feature lists and the default are unchanged; since this round `tests/no_stale_doc_references.rs` pins the three bundle lists. There is no `perf(runtime)` commit. `docs/perf/IAI_BASELINE.md` is not in the diff of the range.

New opt-in feature of the root crate, in no default, `production` or `production-fast` (the root `[features]` table goes from 45 keys to 46):

| feature | task | commit | what it does |
|---|---|---|---|
| `production-max` | #716 | `35969512b` | `production-fast` + `bounded-ingress-sweep` + `large-realloc-growth-room` + `aligned-medium-classes`; no allocator code of its own |

Changed opt-in feature: `aligned-medium-classes` acts on Windows only since `dbbec1692` (#713); elsewhere its layout and paths equal a build without it.

## Measured results

| report | what | result as reported |
|---|---|---|
| `docs/perf/T714_RESULTS.md` | `bounded-ingress-sweep` in `production-fast`, ordinary loads | UNDECIDED in all four series. Pooled 0.992 to 1.005 in nine single scenarios, 0.952 to 1.009 in the exchange cells; no memory breach |
| `docs/perf/T715_RESULTS.md` | the same, longest call after remote frees | GO for this load (second run): worst cell median 0.340 ms Linux, 0.538 ms Windows, against up to 79 and 106 ms; total time of the same calls 0.982 to 1.008. The first run is void, see below |
| `docs/perf/T716_RESULTS.md`, `chain` | `production-fast` over `production`, doubling `realloc` chain, Linux | NO-GO: 1.12 cold, 1.14 warm |
| the same, `room` | `large-realloc-growth-room` in `production-fast`, Linux | UNDECIDED (9V74 GO, EPYC 7763 lacks valid cold jobs): warm 0.021, cold 0.156 of `production-fast`; G1 scenarios at most 1.0037 pooled |
| `docs/perf/T717_RESULTS.md` | `production-max` over `production-fast`, both systems | every preregistered condition holds: highest pooled point 1.0092, highest upper bound 1.0145; `realloc_x2` 0.161 and 0.021 (Linux), `aligned_64k` 0.491 (Windows), `vecgrow` 0.643 (Linux) |

## Verdicts by task and card

| item | verdict | evidence |
|---|---|---|
| `bounded-ingress-sweep` in `production-fast` (#710, #711, card 313) | SHIPPED in `production-max` only | `T714_RESULTS.md`, `T715_RESULTS.md` |
| `large-realloc-growth-room` in `production-fast` (#714, card 314) | SHIPPED in `production-max` only | `T716_RESULTS.md` |
| `aligned-medium-classes` (#713, card 311) | SHIPPED, Windows only; in `production-max` | `T712_RESULTS.md` (round 39) |
| `production-max` (#716) | SHIPPED opt-in, owner decision of 2026-12-29: a separate bundle, `production-fast` stays as it is | `Cargo.toml`, `README.md` |
| merge of `production-max` into `production-fast` (#717) | NO-GO, owner decision of 2026-12-29: speedups with a trade-off stay behind their own flag. T717 recommends it, T724 (after the range above) breaks its rule 1, T721 breaks in 2 and leaves open 3 of 28 cells | `T717_RESULTS.md`, `T721_RESULTS.md`, `T724_RESULTS.md` |
| `globalalloc-model` ran twice per pull request (#710) | INFRASTRUCTURE, fixed in `1fb322472` and `0f4ee9826` | `.github/workflows/` |

## Corrections and void data

1. T715, first run: the harness unmapped a list of 2 MiB per segment while the timed call ran, and read 11 ms on Linux. Fixed in `5a06510aa`; the amendment was written before the single repeat (`T715_RESULTS.md`).
2. T716, `room`: a top-up run was dispatched without a right to it. The tool refused it; it is kept, marked void, and enters no number (`T716_RESULTS.md`).
3. T717: the first dispatch of `single_linux_b` was not started by GitHub for over half an hour. The replacement rule was published before any result was read; the first run was cancelled before it measured (`T717_PREREG.md`, amendment).
4. The first full test run under `production-max` (#716) found fixtures that held only without one of the three options, and no allocator defect. They are corrected in `35969512b`, `78f4ab700`, `3197a3ee2` and `3a75ef864`.
5. The rule "three valid jobs per processor class" ended UNDECIDED in T712, T714 and T716, because hosted runners hand out processor classes at random. T717 decides on all valid jobs of two series together, fixed before the data. The earlier verdicts are not changed by it.

Report paths without a directory are under `docs/perf/`.

## Evidence inventory and byte policy

268 raw-evidence files added under `docs/`, 22230239 bytes in total (`.gz` 222, `.json` 25, `.tsv` 15, `.csv` 4, `.txt` 2). Largest file: 223923 bytes. Over the 200 KiB ceiling: 20 files, all gzip archives in `docs/perf/t717/single_windows_a`, `docs/perf/t717/single_windows_b`, which the policy allows up to 2 MiB. Counted as files added in the range other than `.md`, `.py` and `.js`; the list comes from `git diff --no-renames --diff-filter=A --name-only e37f57586..727c0532f22525135793a26b8c983711bdcc192e -- docs/` and the sizes from `git ls-tree -r -l 727c0532f22525135793a26b8c983711bdcc192e -- docs/`.
