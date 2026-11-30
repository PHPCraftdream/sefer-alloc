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

## Addendum — #236 result, #231 item 1, #237 Linux G1 attribution (2026-11-30)

Commits landed after the range above, derived from exactly `git log --reverse --format="%H|%cI|%s|%P" 2c35b21a99b4ea9bef4f3ce456b7e2cdc3eaa201..3446e168cbaeee57bfab998fc48c10df711a6df6` (15 commits: the #236 result PR #325, the #231 `IssueTransaction::commit` contract PR #327 with its EV-1 rows, and the four #237 workflow PRs #328 to #331). The report of this addendum, `P237_G1_LINUX_ATTRIBUTION.md`, lands in the pull request that follows this range.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `27c238f0b9bf9b0db1c5b8b5fcfd46d227cec64a` | 2026-11-30T02:37:23+01:00 | `bench(perf)` | paired G1 regrow result for small-pool-adaptive is NULL — the mechanism is not exercised (#236) |
| 2 | `050c01ff719890c6ed6feafce559a09f34b59fb8` | 2026-11-30T02:43:33+01:00 | merge | Merge pull request #325 from PHPCraftdream/p236b-p222-result-20261130 |
| 3 | `d729c8e062db8afeea805607dcedd31c622dadbb` | 2026-11-30T03:23:12+01:00 | `fix(perf)` | IssueTransaction::commit is an unsafe fn with a mapping-lifetime contract (#231) |
| 4 | `4e6f7ac8a905a3f522e94b91da7b548402936210` | 2026-11-30T03:23:13+01:00 | `ci(evidence)` | EV-1 reverify request for the 15 rows the unsafe commit contract made stale (#231) |
| 5 | `05cf138d0e080b1bd266fd5ef237ce2dda85f24e` | 2026-11-30T04:08:17+01:00 | `ci(evidence)` | refresh the 15 rows the unsafe commit contract made stale; the temporary reverify config is removed (#231) |
| 6 | `2b258832d522559bfbee3013277ebaf70e0e20de` | 2026-11-30T04:45:03+01:00 | merge | Merge pull request #327 from PHPCraftdream/p231c-issue-commit-20261130 |
| 7 | `97fd57d5b2ccfca944fbf89871449ad08962bbc1` | 2026-11-30T04:53:52+01:00 | `bench(perf)` | manual workflow that runs the G1 wild judge, sefer vs mimalloc, on a hosted Linux runner (#237) |
| 8 | `093c922b7ca0af7852c77e6542e80e4f1b60e981` | 2026-11-30T05:00:04+01:00 | merge | Merge pull request #328 from PHPCraftdream/p237-g1-judge-workflow-20261130 |
| 9 | `fbed94d79e706eabc91c98b4fcfd5d416e892ca1` | 2026-11-30T05:08:24+01:00 | `bench(perf)` | manual workflow that attributes the G1 judge's page faults, sefer vs mimalloc (#237) |
| 10 | `124752446b90953c8008eed0ee8769c5a53a942f` | 2026-11-30T05:20:35+01:00 | `build(scripts)` | regenerate the test-target classification for the g1-fault-profile workflow (#237) |
| 11 | `438b32b02ad5e1191c2ad8652998999c5f6368a3` | 2026-11-30T05:26:23+01:00 | merge | Merge pull request #329 from PHPCraftdream/p238-g1-fault-profile-20261130 |
| 12 | `61c7534fdac5f87a93d7ab0736b48659caad0eb0` | 2026-11-30T05:35:36+01:00 | `bench(perf)` | g1-fault-profile finds perf on the runner and traces which code issues each memory syscall (#237) |
| 13 | `2322512bebeadbd757fbe32fd90df9a19e2808bd` | 2026-11-30T05:42:55+01:00 | merge | Merge pull request #330 from PHPCraftdream/p239-fault-profile-v2-20261130 |
| 14 | `e7695b64a5f6aa5e2a6499a8cac35db5ae010301` | 2026-11-30T05:47:44+01:00 | `bench(perf)` | g1-fault-profile adds THP counters, fault addresses and a cpu-clock profile per arm (#237) |
| 15 | `3446e168cbaeee57bfab998fc48c10df711a6df6` | 2026-11-30T05:56:24+01:00 | merge | Merge pull request #331 from PHPCraftdream/p240-fault-profile-v3-20261130 |

- The one `fix(perf)` commit (PR #327) turns `IssueTransaction::commit` into an `unsafe fn` with a `# Safety` contract. No runtime algorithm or default changed; the perf-gate of that pull request showed exactly 0 Ir on every gate bench of both rows and on the production rows, and `ghost-zero-cost` was green. No speedup is claimed.
- Every other commit is `bench(perf)` (manual workflows and the #236 result), `ci(evidence)` (EV-1 rows) or `build(scripts)` (derived inventory). No `perf(runtime)` or `perf(opt-in)` commit in this addendum; default-feature composition is unchanged.
- Measured result: `P237_G1_LINUX_ATTRIBUTION.md`, derived by `scripts/p237_g1_linux_report.mjs` from the committed judge JSON lines and the reduced profile data. Verdict: attribution only; no product change. Item outcome: new `OPEN_ITEMS.md` item 160.
- Evidence inventory and byte policy: one gzip-compressed judge raw file (about 4 KB), one reduced JSON (about 57 KB, with the SHA-256 of all 180 files of the profile artifact), two summary CSVs, the report and the script, all below the 200 KiB per-file ceiling. The 12 fault dumps are tens of megabytes each uncompressed and are not committed (tier 3 of the artifact policy); the artifact `g1-fault-profile-46355520419` is retained by GitHub for 30 days.

## Addendum — #237 report, #238 paired workflow and threshold result (2026-11-30)

Commits landed after the previous addendum, derived from exactly `git log --reverse --format="%H|%cI|%s|%P" 3446e168cbaeee57bfab998fc48c10df711a6df6..07ab417a0823ce9e098dfe5b07cbd5ac5e25a461` (4 commits: the #237 attribution report PR #332 and the #238 paired-workflow PR #333). The report of this addendum, `P238_G1_THP_THRESHOLD_LINUX.md`, lands in the pull request that follows this range.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `82ae46040bd4cbd85be9588b12cc765738774bca` | 2026-11-30T06:10:01+01:00 | `bench(perf)` | Linux G1 attribution - two named sources of sefer's extra page faults, derived report (#237) |
| 2 | `cf581df192a7c7d7fb92374f6800bb634b61290c` | 2026-11-30T06:16:41+01:00 | merge | Merge pull request #332 from PHPCraftdream/p241-g1-linux-attribution-20261130 |
| 3 | `ceee7514c4eb5d1a294d7a1bb7a36d495ad62515` | 2026-11-30T06:19:15+01:00 | `bench(perf)` | manual paired rotation of the huge-page threshold (TH-1) on a hosted Linux runner (#238) |
| 4 | `07ab417a0823ce9e098dfe5b07cbd5ac5e25a461` | 2026-11-30T06:25:50+01:00 | merge | Merge pull request #333 from PHPCraftdream/p242-g1-thp-paired-20261130 |

- Every commit in this range is `bench(perf)` or a merge: a derived report and a manual workflow. No `perf(runtime)` or `perf(opt-in)` commit; default-feature composition is unchanged.
- Measured result: `P238_G1_THP_THRESHOLD_LINUX.md`, derived by `scripts/p238_thp_paired_report.mjs` from the committed raw rotation data. It supports a default change of `huge_page_after_segments` from 16 to 4, which is a separate `perf(runtime)` pull request. Item outcome: `OPEN_ITEMS.md` item 160 updated.
- Evidence inventory and byte policy: two gzip-compressed raw files (rotation and counters run, each a few kilobytes), the machine record, the binary hashes, one summary CSV, the report and the script, all below the 200 KiB per-file ceiling.

## Addendum — #229 own_cache workflow and result, #238 report merge (2026-11-30)

Commits landed after the previous addendum, derived from exactly `git log --reverse --format="%H|%cI|%s|%P" 07ab417a0823ce9e098dfe5b07cbd5ac5e25a461..ab9ce543a3bb6fb203de4cfd958332a2bc1bd3b8` (6 commits: the #238 threshold report PR #334, the #229 own_cache workflow PR #336 and its fix PR #337). The report of this addendum, `P239_G1_OWNCACHE_SIZE_LINUX.md`, lands in the pull request that follows this range. The `perf(runtime)` pull request that changes the huge-page threshold default (#335) is not in this range; it is recorded by the manifest addendum that follows its merge.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `86d57688717ee2ee311ada6ab18110eb143e9ff3` | 2026-11-30T06:39:27+01:00 | `bench(perf)` | paired rotation of the huge-page threshold on a hosted Linux runner, derived report (#238) |
| 2 | `7a2b0b060a6ce372745deac37c6101d7c980caec` | 2026-11-30T06:46:08+01:00 | merge | Merge pull request #334 from PHPCraftdream/p243-thp-report-20261130 |
| 3 | `60a4273e3efcf78e269d1616c48e5dd1d160b4c2` | 2026-11-30T07:23:25+01:00 | `bench(perf)` | manual paired rotation of the segment table's own_cache size on a hosted Linux runner (#229) |
| 4 | `948de7656e9db5394f53cbb766190fa5395e9e46` | 2026-11-30T07:30:01+01:00 | merge | Merge pull request #336 from PHPCraftdream/p245-owncache-paired-20261130 |
| 5 | `b8bf36284fb263646a64fced3bdefbf0dc471e2f` | 2026-11-30T07:38:36+01:00 | `bench(perf)` | own_cache size rotation uses 16, 32 and 64 entries; 256 does not fit the HeapCore pin (#229) |
| 6 | `ab9ce543a3bb6fb203de4cfd958332a2bc1bd3b8` | 2026-11-30T07:40:33+01:00 | merge | Merge pull request #337 from PHPCraftdream/p246-owncache-v2-20261130 |

- Every commit in this range is `bench(perf)` or a merge: a derived report and manual workflows. No `perf(runtime)` or `perf(opt-in)` commit; default-feature composition is unchanged.
- Measured result: `P239_G1_OWNCACHE_SIZE_LINUX.md`, derived by `scripts/p239_owncache_report.mjs` from the committed raw rotation data. It supports raising `OWN_CACHE_SIZE` from 16 to 32, which is a separate `perf(runtime)` pull request. Item outcome: `OPEN_ITEMS.md` item 160 updated.
- Evidence inventory and byte policy: two gzip-compressed raw files (rotation and counters run, each a few kilobytes), the machine record, the size lines, the binary hashes, one summary CSV, the report and the script, all below the 200 KiB per-file ceiling.

## Addendum — #238 default threshold, #239 in-place HeapCore, #229 own_cache 32 (2026-11-30)

Commits landed after the previous addendum, derived from exactly `git log --reverse --format="%H|%cI|%s|%P" ab9ce543a3bb6fb203de4cfd958332a2bc1bd3b8..f46310f561fda308eb6ed0ee2d581d7f37ec30d7` (17 commits: the `perf(runtime)` pull requests #335, #340 and #341 with their evidence commits, and the #229 report pull request #338).

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `ecf7579e557eed5b2c23bb30c978473874fa45e2` | 2026-11-30T07:14:06+01:00 | `perf(runtime)` | huge-page threshold default 16 -> 4 small segments (#238) |
| 2 | `bcb9a6f12c8d76d182cc279f418e43cf919f5543` | 2026-11-30T07:48:04+01:00 | `ci(evidence)` | EV-1 reverify request for the 17 rows the huge-page threshold constants made stale (#238) |
| 3 | `74242dd0d4e19e66acb2a90bc1b4008f29c3e608` | 2026-11-30T07:53:01+01:00 | `bench(perf)` | paired rotation of the free path's tier-1 cache size on a hosted Linux runner, derived report (#229) |
| 4 | `36ad1810478b9f040bda9410898ec02b3217b9ae` | 2026-11-30T08:09:46+01:00 | merge | Merge pull request #338 from PHPCraftdream/p247-owncache-report-20261130 |
| 5 | `7da2d17fc3d625a1a2139b1f0ff77efad3649157` | 2026-11-30T08:23:47+01:00 | `ci(evidence)` | refresh the 17 rows the huge-page threshold constants made stale; the temporary reverify config is removed (#238) |
| 6 | `fbb86e3b13aa2d9d307beb3e51b0158c91bb7b9b` | 2026-11-30T08:25:14+01:00 | merge | Merge remote-tracking branch 'origin/main' into p244-thp-default4-20261130 |
| 7 | `551fae4d6303bcd297c57377b2288ba61eebce77` | 2026-11-30T09:17:59+01:00 | merge | Merge pull request #335 from PHPCraftdream/p244-thp-default4-20261130 |
| 8 | `952d9b7139fae26463b46b068978e8f64ea2fa19` | 2026-11-30T10:55:21+01:00 | `perf(runtime)` | build HeapCore in place in the registry slot (#239) |
| 9 | `3b38867e02e2db20f4ac25e8d81321226f331b96` | 2026-11-30T11:23:42+01:00 | `ci(evidence)` | EV-1 reverify request for the 31 rows the in-place HeapCore edit made stale (#239) |
| 10 | `d74c0e503f1bd5aa71b26bc6b16ccc2a3fe6664d` | 2026-11-30T11:41:23+01:00 | `bench(perf)` | perf-gate and Callgrind data of the in-place HeapCore construction, derived report (#239) |
| 11 | `91f5aaac9a0a74da93c108458157a18f8584ebcf` | 2026-11-30T12:03:44+01:00 | `ci(evidence)` | refresh the 31 rows the in-place HeapCore edit made stale; the temporary reverify config is removed (#239) |
| 12 | `b9dc07ddf3aa68356ebcce0ceee73fa2b6dd7adc` | 2026-11-30T12:50:15+01:00 | merge | Merge pull request #340 from PHPCraftdream/p250-heapcore-inplace-20261130 |
| 13 | `e6ee5036d8256e5252ff26b95e729dc541760c03` | 2026-11-30T12:51:26+01:00 | `perf(runtime)` | free-path tier-1 cache 16 -> 32 entries, HeapCore size pin 9216 -> 9472 (#229) |
| 14 | `49e2f1ec937906e18769c511761cc8174b4209df` | 2026-11-30T12:53:36+01:00 | `ci(evidence)` | EV-1 reverify request for the 8 rows the own_cache 32 edit made stale (#229) |
| 15 | `5029eb1fe157932c5221ffc9642f2fe53d9eda1a` | 2026-11-30T13:08:00+01:00 | `bench(perf)` | perf-gate and Callgrind data of the 32-entry free-path cache, derived report (#229) |
| 16 | `d620274efcd15ec3d2ad993ea29e921817e88e1c` | 2026-11-30T13:23:53+01:00 | `ci(evidence)` | refresh the 8 rows the own_cache 32 edit made stale; the temporary reverify config is removed (#229) |
| 17 | `f46310f561fda308eb6ed0ee2d581d7f37ec30d7` | 2026-11-30T14:02:30+01:00 | merge | Merge pull request #341 from PHPCraftdream/p251-owncache32-20261130 |

- Three `perf(runtime)` commits, one per pull request. Default-feature composition is unchanged (no feature added or removed); three shipping defaults changed: `DEFAULT_HUGE_PAGE_AFTER_SEGMENTS` 16 -> 4 (#335), the heap built in place by `claim_impl` (#340, no default value), and `OWN_CACHE_SIZE` 16 -> 32 with the `HeapCore` size pin 9216 -> 9472 B (#341). None adds a check, branch, counter, atomic or TLS access to a hot path.
- Measured, #335: perf-gate 105 of 106 gate benches identical in both rows, `decomp_full_cycle_8x` +121 / +198 Ir (5 of its 8 segments now get the huge-page advice); wall-clock `P238_G1_THP_THRESHOLD_LINUX.md` (0.85 to 0.95 of the threshold-16 time in the growth scenarios).
- Measured, #340: `P250_HEAPCORE_IN_PLACE.md`: 22 gate benches that start the heap through `SeferAlloc` -777 Ir (no-LTO) and -155 Ir (thin LTO), production `cold_alloc_free_256x16b` 30,580 -> 29,779 and 29,562 -> 29,400; 21 benches (no-LTO) obtain their heap through a bench-support helper and get 8 to 48 Ir dearer once per heap start; no per-operation path moves.
- Measured, #341: `P251_OWNCACHE32_IR.md`: production cold row +202 Ir (no-LTO) and +125 Ir (thin LTO), +32 Ir per released segment, no per-operation path moves; time effect `P239_G1_OWNCACHE_SIZE_LINUX.md` (G1 `wild` 0.93 of the 16-entry time). Follow-up filed as task #240 (constructor copies that grow with the cache).
- Item outcomes: `OPEN_ITEMS.md` item 160 updated for #238, #229 and #239. Verdicts: #238 source B SHIPPED, #239 SHIPPED, #229 SHIPPED (free-path tier-1 cache); #238 source A and the remaining #229 leads stay open.
- Evidence inventory and byte policy: P250 adds two gzip-compressed perf-gate logs and six gzip-compressed Callgrind files, P251 one log and five Callgrind files; each reports its summary CSV, script and report; all files are below the 200 KiB per-file ceiling (the logs are about 100 KiB compressed).

## Addendum — #238 source A, the leaf-chunk pool (2026-11-30)

Commits landed after the previous addendum, derived from exactly `git log --reverse --format="%H|%cI|%s|%P" f46310f561fda308eb6ed0ee2d581d7f37ec30d7..adffb5a1da95972065de36a47eda11091c05d4b7` (8 commits: the previous addendum's pull request #342 and the `perf(runtime)` pull request #347 with its evidence commits; pull requests #343, #344, #345 and #346 were closed unmerged and replayed, no force-push).

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `9c0dde74695d0f6be01fa383a6edd1875dd658af` | 2026-11-30T14:05:55+01:00 | `bench(perf)` | R36 manifest addendum for the three perf(runtime) pull requests (#238, #239, #229) |
| 2 | `25336ac78cd8939fbfa9aebd85a66e9a7f7c960c` | 2026-11-30T14:17:21+01:00 | merge | Merge pull request #342 from PHPCraftdream/p252-r36-addendum-20261130 |
| 3 | `23a92df5bee9bf71aa9ccad72152b67fc12832be` | 2026-11-30T16:24:33+01:00 | `perf(runtime)` | sidecar leaf chunks from index 4 on come from a huge-page-eligible pool on Linux (#238) |
| 4 | `519503f4eec46588aeeeab8040a09a908a74cce8` | 2026-11-30T16:25:05+01:00 | `bench(perf)` | leaf-pool paired rotation on a hosted Linux runner, derived report and workflow (#238) |
| 5 | `1dcedecaffe00e045203df42e5cbf7b859f40445` | 2026-11-30T16:53:58+01:00 | `ci(evidence)` | EV-1 reverify request for the 18 rows the leaf-pool edit made stale (#238) |
| 6 | `30559f2556bc7814fda5f820b2e0aabc4f157113` | 2026-11-30T17:02:13+01:00 | `bench(perf)` | instruction cost of the leaf pool from the pull request's own perf-gate run, derived report (#238) |
| 7 | `fba6d32e210324e06b6af22aefbd761ef7968922` | 2026-11-30T17:31:37+01:00 | `ci(evidence)` | refresh the 18 rows the leaf-pool edit made stale; the temporary reverify config is removed (#238) |
| 8 | `adffb5a1da95972065de36a47eda11091c05d4b7` | 2026-11-30T18:13:15+01:00 | merge | Merge pull request #347 from PHPCraftdream/p258-leafpool-20261130 |

- One `perf(runtime)` commit. Default-feature composition is unchanged (no feature added or removed); one shipping behavior changed on Linux: the chunks of a segment's class-code table with index 4 and up (`POOL_FROM_CHUNK`, from a segment's 64th promoted leaf on) come from a process-wide pool of 2 MiB slabs advised `MADV_HUGEPAGE` (`support/facade/leaf_slab.rs`) instead of glibc `malloc`; the first four chunks and every non-Linux build keep `System`. No check, branch or counter on any per-operation path.
- Measured, time: `P253_G1_LEAFPOOL_LINUX.md` (paired rotation, nine repetitions, same-binary control within 1%): faster than without the pool in every repetition in `grow64`, `grow1k`, `growmix` and `regrow` (0.926, 0.933, 0.965 and 0.953 of the time), `grow1k` page faults 24,997 -> 9,643, `wild` and `phase` unchanged, peak and end RSS within 2 MiB.
- Measured, Ir: `P254_LEAFPOOL_IR.md` (perf-gate run of the pull request itself, job-exact against the own_cache 32 baseline): production cold row +7 Ir (thin LTO) and +1 Ir (no-LTO), gate rows +5 / +1 Ir on benches that start a heap, no per-operation path moves, `growth16_*` -83, -699 and -2,065 Ir without LTO. A control run of the identical source differs in one of 216 values, the mimalloc-only `mimalloc_bootstrap_proxy` (named in the report).
- Why four closed pull requests: #343 began with a non-conventional commit and lacked a scan allowlist entry and two pinned counts; #344 and #343 kept words in changed `src/`/`crates/` lines that withdraw the `ghost-zero-cost` declared-runtime exception; #345 lacked the pool stand-in in eight of the ten test harnesses that source-include `leaf_classes.rs`; #346 had a classification generated before the report docs were in the tree.
- Item outcomes: `OPEN_ITEMS.md` item 160 updated. Verdict: #238 source A SHIPPED; the remaining page faults of the growth scenarios (the first four chunks of each table, the first small segments, other metadata) and the #229 leads stay open. The measured source of P253 is commit `31a6dfb3` of the kept branch `p253-leafpool-20261130`.
- Evidence inventory and byte policy: P253 raw rotation data, values, binary hashes and machine record; P254 two gzip-compressed perf-gate logs and nine gzip-compressed Callgrind files (the no-LTO `small_churn_16b` before-file is the P251 one); each report has its summary CSV, script and report; all files are below the 200 KiB per-file ceiling.
