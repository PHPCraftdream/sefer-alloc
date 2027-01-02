# Round 41 manifest - over-aligned small frees, and the release of 0.3.0 made ready (29-31 December)

## Commit derivation

The table is derived from exactly `git log --reverse --no-merges --format="%H|%cI|%s" 727c0532f22525135793a26b8c983711bdcc192e..50202b53c9940fe5276957d7446b6f0d65bc6fa5` (162 commits: `bench` 9, `build` 7, `build(ghost-lint)` 1, `build(scripts)` 1, `ci(evidence)` 30, `ci(release)` 1, `docs` 44, `docs(changelog)` 6, `docs(config)` 3, `docs(evidence)` 5, `docs(perf)` 2, `docs(plans)` 5, `docs(research)` 1, `fix` 1, `fix(perf)` 2, `perf(runtime)` 2, `style` 2, `test` 39, `test(api)` 1). The category is the subject prefix; `ci(evidence)` is used for requests, recipes and receipts of the evidence registry and changes no shipped code. 44 merge commits in the range are left out by `--no-merges`.

Eleven commits of 31 December appear twice with the same subject: their order was changed so that the change of the allocator core comes first, and the first copy stays in the history as the parent of the evidence requests. Both orders end in the same tree.

The range starts where the R40 manifest ends. It ends at the last commit before this manifest.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `82313277adc8` | 2026-12-29T08:42:59+01:00 | `docs` | docs: fix the sefer-concurrent README example and keep it as a test, task #719 |
| 2 | `428173d8d255` | 2026-12-29T08:50:51+01:00 | `bench` | bench: T723 probe, free of over-aligned blocks (scratch branch) |
| 3 | `43597c36339a` | 2026-12-29T08:53:52+01:00 | `docs` | docs: round 40 manifest, task #718 |
| 4 | `5620d402da34` | 2026-12-29T09:01:48+01:00 | `docs` | docs: refresh the test inventory after the T717 report, task #717 |
| 5 | `3f78d00f7100` | 2026-12-29T09:04:22+01:00 | `bench` | bench: T723 probe, a case with equal classes (scratch branch) |
| 6 | `5f3418fff35c` | 2026-12-29T09:05:59+01:00 | `bench` | bench: preregister T721 and build its harness, the owner's cost after the timed calls, task #721 |
| 7 | `8f29ede149d4` | 2026-12-29T09:13:10+01:00 | `test` | test: close the gaps found by the pre-release review, task #722 |
| 8 | `731f835a7987` | 2026-12-29T09:16:23+01:00 | `bench` | bench: preregister T724 and build its probe, side effects of the growth reserve, task #724 |
| 9 | `424531e5febb` | 2026-12-29T09:17:25+01:00 | `bench` | bench: raw data of T723, pairs at alignment above 16 cost 45 to 52 more instructions, task #723 |
| 10 | `1f1681649a57` | 2026-12-29T09:31:23+01:00 | `bench` | bench: report T721 and T724, the bounded sweep adds no visible work, growth room slows later Large blocks, tasks #721 and #724 |
| 11 | `3cbacb577071` | 2026-12-29T09:38:37+01:00 | `docs` | docs: record the owner's decision, production-max stays a separate flag, task #717 |
| 12 | `fdb6328ec4b5` | 2026-12-29T10:04:11+01:00 | `test` | test: the region conflict test needs internals, found by the bundle row without test features, task #722 |
| 13 | `10a2b9b05216` | 2026-12-29T10:08:29+01:00 | `docs` | docs: refresh the test inventory, task #722 |
| 14 | `1f4432cb89d8` | 2026-12-29T10:24:51+01:00 | `build` | build: t724_room needs production-fast, task #724 |
| 15 | `9d7b0b23220d` | 2026-12-29T10:47:22+01:00 | `build` | build: t723_align_free needs production, refresh the example count, task #723 |
| 16 | `595ef2132d64` | 2026-12-29T15:21:18+01:00 | `perf(runtime)` | perf(runtime): over-aligned small frees take the short path, task #723 |
| 17 | `d65c1abd5020` | 2026-12-29T15:21:18+01:00 | `bench` | bench: probe sizes, time rules and table script of T723, task #723 |
| 18 | `d245d2048f9b` | 2026-12-29T15:21:48+01:00 | `bench` | bench: gate the T723 probe in its source, task #723 |
| 19 | `281351e93041` | 2026-12-29T15:22:30+01:00 | `docs` | docs: refresh the test inventory for T723, task #723 |
| 20 | `dc4fbc3f2d1c` | 2026-12-29T15:29:23+01:00 | `perf(runtime)` | perf(runtime): drop the allowance dealloc_fast no longer needs, task #723 |
| 21 | `8153666df105` | 2026-12-29T15:29:24+01:00 | `docs` | docs: report T723, over-aligned small pairs take 0.85 to 0.95 of the time, task #723 |
| 22 | `f82608c7e2d6` | 2026-12-29T15:32:19+01:00 | `test` | test: one more test target spawns a process, task #723 |
| 23 | `ca2a187533f2` | 2026-12-29T15:44:13+01:00 | `test` | test: start the double-free child through the cross runner, task #723 |
| 24 | `5106f0baf632` | 2026-12-29T15:44:42+01:00 | `docs` | docs: refresh the test inventory for T723, task #723 |
| 25 | `5546b57042dc` | 2026-12-29T16:12:22+01:00 | `build` | build: version numbers and lower bounds for the 0.3.0 release, task #725 |
| 26 | `6e91c1f2550d` | 2026-12-29T16:40:08+01:00 | `bench` | bench: README speed table of the current build, task #725 |
| 27 | `4a7523834610` | 2026-12-30T06:23:53+01:00 | `ci(evidence)` | ci(evidence): follow the moved code in the mutants of R4b-11, R5b-14 and R5b-19, task #534 |
| 28 | `90b4408063a9` | 2026-12-30T06:31:10+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the stale rows, group miri, task #534 |
| 29 | `00cdbdb08715` | 2026-12-30T06:31:14+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the stale rows, group mut, task #534 |
| 30 | `3d07a3e12a8c` | 2026-12-30T07:12:22+01:00 | `docs(config)` | docs(config): a plain reference for every feature and setting, task #727 |
| 31 | `360848ad534f` | 2026-12-30T07:12:23+01:00 | `docs(config)` | docs(config): clear up what fresh readers still misread, task #727 |
| 32 | `b4c2be61fcd8` | 2026-12-30T07:13:17+01:00 | `test` | test: cover the three checks of the configuration reference, task #727 |
| 33 | `740789fdddda` | 2026-12-30T07:14:01+01:00 | `docs` | docs: refresh the test inventory, task #727 |
| 34 | `73f07b4d0f95` | 2026-12-30T07:20:08+01:00 | `ci(evidence)` | ci(evidence): re-check recipes for the 45 stale rows without one, task #534 |
| 35 | `316709bd7aa6` | 2026-12-30T07:20:14+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the miri-a group, task #534 |
| 36 | `e54d29891b11` | 2026-12-30T07:20:20+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the miri-b group, task #534 |
| 37 | `6ecb2b1dce19` | 2026-12-30T07:20:25+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the miri-c group, task #534 |
| 38 | `e2727c70437f` | 2026-12-30T07:20:28+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the base group, task #534 |
| 39 | `32dbc9482f46` | 2026-12-30T07:20:30+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the mut group, task #534 |
| 40 | `74f4461ffb8c` | 2026-12-30T07:27:55+01:00 | `ci(evidence)` | ci(evidence): follow the added loom tests in recipes R0-21 and R0-22, task #534 |
| 41 | `bbfb38f17454` | 2026-12-30T07:27:56+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the loom group, task #534 |
| 42 | `1edc5b1bef27` | 2026-12-30T07:29:05+01:00 | `ci(evidence)` | ci(evidence): keep the R6a-EX3 receipt under the size limit, task #534 |
| 43 | `1bb262a2709e` | 2026-12-30T07:33:29+01:00 | `ci(evidence)` | ci(evidence): receipts for 40 re-checked rows, task #534 |
| 44 | `7390d15ef50e` | 2026-12-30T07:33:54+01:00 | `ci(evidence)` | ci(evidence): receipts for the 18 loom rows, task #534 |
| 45 | `45ec164d4735` | 2026-12-30T07:35:04+01:00 | `ci(evidence)` | ci(evidence): receipts for the 14 native rows, task #534 |
| 46 | `2fa962fa2499` | 2026-12-30T07:42:48+01:00 | `build(ghost-lint)` | build(ghost-lint): a crate of its own: library, program, README, package gates, task #728 |
| 47 | `12e400041c4a` | 2026-12-30T07:46:19+01:00 | `ci(evidence)` | ci(evidence): R4b-08 is held by ghost-lint, R5c-13 fails in its own test, task #534 |
| 48 | `d635431a14a4` | 2026-12-30T07:49:11+01:00 | `docs` | docs: refresh the CI reports for the ghost-lint job, task #728 |
| 49 | `61916ffb1b6f` | 2026-12-30T08:12:12+01:00 | `test` | test: name the first changed byte instead of printing the whole block, task #534 |
| 50 | `d74aed24e361` | 2026-12-30T08:13:29+01:00 | `ci(evidence)` | ci(evidence): the mutant group plus R5b-16, whose test changed, task #534 |
| 51 | `0b0fc1396b38` | 2026-12-30T08:29:04+01:00 | `docs` | docs: restore the blank line between two changelog entries, task #728 |
| 52 | `9a0cf6b84cc3` | 2026-12-30T08:30:10+01:00 | `docs` | docs: release statements of 0.3.0 and the record of the skipped two-socket NUMA run, task #725 |
| 53 | `b95c171077b3` | 2026-12-30T08:33:56+01:00 | `test` | test: a changelog edit no longer ages evidence rows, task #534 |
| 54 | `e0ff1363c10a` | 2026-12-30T08:34:24+01:00 | `docs` | docs: refresh the test inventory, task #534 |
| 55 | `a20a47a28a27` | 2026-12-30T08:34:47+01:00 | `ci(evidence)` | ci(evidence): receipts for the 18 mutant rows and R5b-16, task #534 |
| 56 | `4ef299d136be` | 2026-12-30T08:35:28+01:00 | `docs` | docs: restore the blank line between two changelog entries, task #534 |
| 57 | `01b637c51dca` | 2026-12-30T08:35:29+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the broad group on the release tree, task #534 |
| 58 | `fc0699223bae` | 2026-12-30T08:37:58+01:00 | `docs` | docs: log the Anneal check of round 41, task #534 |
| 59 | `e140ce9140d1` | 2026-12-30T09:12:15+01:00 | `ci(evidence)` | ci(evidence): receipts for the last 12 rows, task #534 |
| 60 | `65d6af5a86fc` | 2026-12-30T09:12:43+01:00 | `docs` | docs: round 41 manifest, task #534 |
| 61 | `94a2e62f20a1` | 2026-12-30T09:22:36+01:00 | `test` | test: keep the registry judge at its size limit, task #534 |
| 62 | `8b111e744528` | 2026-12-30T09:23:11+01:00 | `docs` | docs: refresh the test inventory, task #534 |
| 63 | `72872f1f3d0d` | 2026-12-30T09:23:14+01:00 | `docs` | docs: round 41 manifest up to the last commit, task #534 |
| 64 | `335dc5566164` | 2026-12-30T09:57:51+01:00 | `ci(evidence)` | ci(evidence): name the sources that 44 re-checked rows protect, task #534 |
| 65 | `1fbee55bcc11` | 2026-12-30T09:58:25+01:00 | `docs` | docs: plan for the findings of the pre-release reports of 2026-12-30, tasks #729 to #739 |
| 66 | `5e219cb2f501` | 2026-12-30T10:09:28+01:00 | `docs(config)` | docs(config): correct promises of the configuration reference, task #729 |
| 67 | `8761be97c7ad` | 2026-12-30T10:12:43+01:00 | `test` | test: the configuration reference follows the real feature links and the behaviour it describes, task #730 |
| 68 | `9a67ac911e05` | 2026-12-30T10:13:19+01:00 | `docs` | docs: one more integration test file, task #730 |
| 69 | `119e68e709b6` | 2026-12-30T10:13:51+01:00 | `docs` | docs: refresh the test inventory, task #730 |
| 70 | `79ed0efd0ef7` | 2026-12-30T10:15:23+01:00 | `docs` | docs: say what the comparison tables show, and check the README table in CI, task #733 |
| 71 | `1811d209fa6c` | 2026-12-30T10:19:07+01:00 | `docs` | docs: exact container documentation, all region types at the root, task #731 |
| 72 | `2e326243e7c9` | 2026-12-30T10:23:16+01:00 | `build` | build: CI tests the bundles as users build them, ARM64 for aligned-vmem, Rust 1.88 for four crates, tasks #732 and #734 |
| 73 | `e45da7051bc6` | 2026-12-30T10:24:59+01:00 | `build` | build: use the packed crates from a foreign project in CI, task #735 |
| 74 | `d3edce2b6d6c` | 2026-12-30T10:25:24+01:00 | `docs` | docs: refresh the test inventory, tasks #729 to #735 |
| 75 | `fec7b9678e55` | 2026-12-30T10:26:22+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the 8 rows aged by the pre-release wave, task #739 |
| 76 | `bd6424aa2b96` | 2026-12-30T10:33:13+01:00 | `test` | test: pin the inventory counts of the wave, tasks #729 to #735 |
| 77 | `74e85c2e8e0d` | 2026-12-30T11:03:57+01:00 | `ci(evidence)` | ci(evidence): receipts of the 8 rows aged by the pre-release wave, task #739 |
| 78 | `b5bf67cbac8a` | 2026-12-30T11:03:58+01:00 | `docs(perf)` | docs(perf): round 41 manifest with the pre-release wave, task #739 |
| 79 | `1e0b22f0690c` | 2026-12-30T11:08:15+01:00 | `build(scripts)` | build(scripts): record commit 1811d20 in the prefix lint, its docs: hides a re-export, task #739 |
| 80 | `1ec0edef4af5` | 2026-12-30T11:12:01+01:00 | `test` | test: keep the temporary folders of two contract tests out of the repository root, task #739 |
| 81 | `b37ab5f93bf9` | 2026-12-30T11:12:44+01:00 | `docs(perf)` | docs(perf): refresh the round 41 manifest and the test inventory, task #739 |
| 82 | `9a24925a6744` | 2026-12-30T17:29:08+01:00 | `docs(research)` | docs(research): add the audit reports and session checkpoints of 13 to 30 December |
| 83 | `0d781e86990e` | 2026-12-30T17:55:49+01:00 | `fix` | fix: findings of the second review before the release, tasks #740 to #745 |
| 84 | `686dd329ee1e` | 2026-12-30T18:08:07+01:00 | `test` | test: refresh the CI receipts and inventories, tasks #740 to #745 |
| 85 | `a1357ead1f13` | 2026-12-30T18:10:09+01:00 | `ci(evidence)` | ci(evidence): EV-1 request for the 8 rows aged by the second release review, task #746 |
| 86 | `da5d06f23bc6` | 2026-12-30T18:48:59+01:00 | `docs(evidence)` | docs(evidence): receipts of the 8 rows aged by the second release review, task #746 |
| 87 | `e6a8e8358d8e` | 2026-12-30T18:49:54+01:00 | `docs` | docs: round 41 manifest and test inventory, tasks #740 to #746 |
| 88 | `e9f4f6395e50` | 2026-12-31T04:04:56+01:00 | `test` | test: README imports, reason of an R1 violation, fixture directory, growth from size 0 |
| 89 | `4920ff106e56` | 2026-12-31T04:48:42+01:00 | `test` | test: zero bytes only where the platform promises them, NUMA refusal falls back |
| 90 | `e6a788e3ac91` | 2026-12-31T04:52:33+01:00 | `docs` | docs: test file and unsafe counts after the new tests |
| 91 | `c63e5de5ad23` | 2026-12-31T05:17:12+01:00 | `test` | test: sefer-concurrent removals that must remove, two threads with one handle |
| 92 | `7341d7505f5f` | 2026-12-31T05:21:23+01:00 | `docs(plans)` | docs(plans): plan of the third release review, card for two unmeasured costs, Anneal check |
| 93 | `9d253f8a54ec` | 2026-12-31T05:42:12+01:00 | `test` | test: Windows runs the lazy commit tests, a refused commit must be seen |
| 94 | `f6b644c1aa30` | 2026-12-31T05:42:25+01:00 | `test` | test: CI receipt for the NUMA fallback row |
| 95 | `4ec85bc5447f` | 2026-12-31T06:35:53+01:00 | `test` | test: the second refused commit, the retry and the released segment are required; sefer-policy tests run |
| 96 | `9033d1985861` | 2026-12-31T06:36:13+01:00 | `style` | style: keep the length of the sentinel check |
| 97 | `785c8e5c579b` | 2026-12-31T06:47:54+01:00 | `fix(perf)` | fix(perf): the Large cache counts every live block it can hold exactly once |
| 98 | `41f91590a0d0` | 2026-12-31T06:48:08+01:00 | `docs(changelog)` | docs(changelog): third review before the release, tasks #748 to #752 |
| 99 | `910841bf8215` | 2026-12-31T06:49:35+01:00 | `ci(evidence)` | ci(evidence): EV-1 request, group miri-a of the rows aged by the third release review, task #753 |
| 100 | `21f3901bddf7` | 2026-12-31T06:49:50+01:00 | `ci(evidence)` | ci(evidence): EV-1 request, group miri-b of the rows aged by the third release review, task #753 |
| 101 | `2f8b3efd4a13` | 2026-12-31T06:50:05+01:00 | `ci(evidence)` | ci(evidence): EV-1 request, group rest of the rows aged by the third release review, task #753 |
| 102 | `7eff876a9b2a` | 2026-12-31T06:57:08+01:00 | `fix(perf)` | fix(perf): the Large cache counts every live block it can hold exactly once |
| 103 | `abf50374e471` | 2026-12-31T06:57:08+01:00 | `test` | test: README imports, reason of an R1 violation, fixture directory, growth from size 0 |
| 104 | `b78f343e9a45` | 2026-12-31T06:57:08+01:00 | `test` | test: zero bytes only where the platform promises them, NUMA refusal falls back |
| 105 | `64da0b4e307f` | 2026-12-31T06:57:08+01:00 | `docs` | docs: test file and unsafe counts after the new tests |
| 106 | `920e30037da3` | 2026-12-31T06:57:08+01:00 | `test` | test: sefer-concurrent removals that must remove, two threads with one handle |
| 107 | `d4fd3dc56fdb` | 2026-12-31T06:57:08+01:00 | `docs(plans)` | docs(plans): plan of the third release review, card for two unmeasured costs, Anneal check |
| 108 | `8ad10620914c` | 2026-12-31T06:57:09+01:00 | `test` | test: Windows runs the lazy commit tests, a refused commit must be seen |
| 109 | `e29540401510` | 2026-12-31T06:57:09+01:00 | `test` | test: CI receipt for the NUMA fallback row |
| 110 | `4234061fdf60` | 2026-12-31T06:57:09+01:00 | `test` | test: the second refused commit, the retry and the released segment are required; sefer-policy tests run |
| 111 | `8e5a6ffa48bb` | 2026-12-31T06:57:09+01:00 | `style` | style: keep the length of the sentinel check |
| 112 | `a2818e7a2745` | 2026-12-31T06:57:09+01:00 | `docs(changelog)` | docs(changelog): third review before the release, tasks #748 to #752 |
| 113 | `b0c66e54410a` | 2026-12-31T07:21:34+01:00 | `docs(evidence)` | docs(evidence): receipts of 10 rows re-checked on the third release review, task #753 |
| 114 | `87556a2aae1c` | 2026-12-31T07:27:00+01:00 | `docs(evidence)` | docs(evidence): receipts of the other 15 rows re-checked on the third release review, task #753 |
| 115 | `b0a5f607756e` | 2026-12-31T07:29:24+01:00 | `docs` | docs: round 41 manifest and test inventory, tasks #748 to #753 |
| 116 | `2d8d10f10063` | 2026-12-31T07:39:21+01:00 | `docs` | docs: the generated long-jobs report and the last pinned count of the test inventory, task #753 |
| 117 | `a40e5a0b7eef` | 2026-12-31T09:09:55+01:00 | `docs(plans)` | docs(plans): plan of the fourth release review |
| 118 | `c966049b2044` | 2026-12-31T09:09:55+01:00 | `test` | test: the recount of live Large bytes must happen, a region block is never counted, task #755 |
| 119 | `ee188f4134cf` | 2026-12-31T09:09:55+01:00 | `test` | test: one lock per binary for the lazy commit tests, exactly one commit per batch, task #756 |
| 120 | `958ed06d01cc` | 2026-12-31T09:09:56+01:00 | `test` | test: every ShardedRegion handle is removed, no other NUMA node is tried, moved bytes and the exact violation are seen, task #757 |
| 121 | `5e0928c252b2` | 2026-12-31T09:11:27+01:00 | `docs(changelog)` | docs(changelog): fourth review before the release, tasks #755 to #757 |
| 122 | `e2cb74a9face` | 2026-12-31T09:11:28+01:00 | `ci(evidence)` | ci(evidence): EV-1 request, the rows aged by the fourth release review, task #758 |
| 123 | `bbbae8e87d26` | 2026-12-31T09:12:20+01:00 | `docs` | docs: round 41 manifest and test inventory, tasks #755 to #757 |
| 124 | `56110f96fa31` | 2026-12-31T09:25:33+01:00 | `docs` | docs: counts of unsafe sites and test support files, task #757 |
| 125 | `037b7a210b77` | 2026-12-31T09:34:05+01:00 | `docs(evidence)` | docs(evidence): receipts of the three rows re-checked on the fourth release review, task #758 |
| 126 | `3f01e07cad1f` | 2026-12-31T09:34:55+01:00 | `docs` | docs: round 41 manifest and test inventory, tasks #755 to #758 |
| 127 | `60d3c23e8389` | 2026-12-31T10:39:44+01:00 | `docs(plans)` | docs(plans): plan of the fifth release review |
| 128 | `21cb70fbc879` | 2026-12-31T10:39:44+01:00 | `test` | test: models of the size classes know which classes a small alignment may use, Windows runs them, task #759 |
| 129 | `f96442aa6be3` | 2026-12-31T10:39:44+01:00 | `test` | test: growth in place and growth to a larger alignment over dirty bytes, task #760 |
| 130 | `220941ca368b` | 2026-12-31T10:39:45+01:00 | `test` | test: without a free thread key the fallback serves the thread and the slot goes back, task #761 |
| 131 | `e0c0632f4b08` | 2026-12-31T10:39:45+01:00 | `docs(changelog)` | docs(changelog): fifth review before the release, tasks #759 to #761 |
| 132 | `ef0a5fff4c5d` | 2026-12-31T10:40:28+01:00 | `docs` | docs: round 41 manifest and test inventory, tasks #759 to #761 |
| 133 | `c8679391e200` | 2026-12-31T10:52:09+01:00 | `docs` | docs: test file count and the changed Windows step, tasks #759 and #761 |
| 134 | `7c605f626d8f` | 2026-12-31T11:14:00+01:00 | `test` | test: the largest small size depends on the alignment on Windows, found by the new CI row, task #759 |
| 135 | `13f4ea0ea764` | 2026-12-31T11:14:00+01:00 | `docs(plans)` | docs(plans): the third wrong check, task #759 |
| 136 | `548a9c7ff63d` | 2026-12-31T11:14:42+01:00 | `docs` | docs: round 41 manifest and test inventory, tasks #759 to #762 |
| 137 | `193846aeea27` | 2026-12-31T23:28:35+01:00 | `test(api)` | test(api): use only the pointer grow_zeroed returned, check the tail after a refusal, task #764 |
| 138 | `e52cd60d4fc3` | 2026-12-31T23:28:35+01:00 | `test` | test: the last heap slot comes back without a thread key; one drop per value in the sharded region, task #765 |
| 139 | `35aeea04363e` | 2026-12-31T23:28:35+01:00 | `test` | test: lazy commit tests require the growth and the refusal they describe, task #766 |
| 140 | `ccb219bd35ee` | 2026-12-31T23:28:35+01:00 | `test` | test: the density gate of Large regions with medium-classes, task #767 |
| 141 | `b0282d69c859` | 2026-12-31T23:28:35+01:00 | `test` | test: return when the child process exits instead of sleeping the whole limit, task #769 |
| 142 | `54f0e52f70f5` | 2026-12-31T23:28:36+01:00 | `docs` | docs: plan and changelog of the sixth review before the release, tasks #764 to #769 |
| 143 | `6c12e99e0552` | 2026-12-31T23:37:12+01:00 | `ci(evidence)` | ci(evidence): EV-1 request, the rows aged by the sixth release review, task #768 |
| 144 | `af9b2d6efd88` | 2026-12-31T23:37:12+01:00 | `docs` | docs: round 41 manifest and test inventory, tasks #764 to #769 |
| 145 | `f7e37137eb11` | 2026-12-31T23:43:36+01:00 | `ci(evidence)` | ci(evidence): name the three rows of the EV-1 request, task #768 |
| 146 | `15a98c8f3fba` | 2027-01-01T00:13:08+01:00 | `docs(evidence)` | docs(evidence): receipts of the three rows re-checked on the sixth release review, task #768 |
| 147 | `929dbd456370` | 2027-01-01T00:14:01+01:00 | `docs` | docs: round 41 manifest, task #768 |
| 148 | `e7f6a532bafe` | 2027-01-01T00:41:14+01:00 | `test` | test: the p693 contract fixture looks at file names, not at the random directory, task #770 |
| 149 | `410987c914d0` | 2027-01-01T00:42:00+01:00 | `docs` | docs: round 41 manifest, task #770 |
| 150 | `5c3d028f7e0b` | 2027-01-01T10:33:26+01:00 | `test` | test: a new size for every short-lived Large block must not collect segments (issue 1), task #771 |
| 151 | `55b0f477052f` | 2027-01-01T10:33:26+01:00 | `ci(release)` | ci(release): crates never published carry no date, and a stale date is refused, task #772 |
| 152 | `7516d02b9367` | 2027-01-01T10:33:26+01:00 | `docs(changelog)` | docs(changelog): issue 1 and the release dates, tasks #771 and #772 |
| 153 | `e71626286a08` | 2027-01-01T10:34:13+01:00 | `docs` | docs: round 41 manifest and test inventory, tasks #771 and #772 |
| 154 | `abfbd9d91ba6` | 2027-01-01T10:41:52+01:00 | `docs` | docs: what 0.2.1 did with the frames of issue 1, task #771 |
| 155 | `cd9259191e56` | 2027-01-01T10:42:37+01:00 | `docs` | docs: round 41 manifest, task #771 |
| 156 | `d603769b6d10` | 2027-01-01T10:44:57+01:00 | `test` | test: pinned counts of the test inventory, task #771 |
| 157 | `f5fa0606e10c` | 2027-01-01T10:46:17+01:00 | `docs` | docs: round 41 manifest, task #771 |
| 158 | `6cf14394b38c` | 2027-01-01T10:58:38+01:00 | `docs(changelog)` | docs(changelog): 0.2.2, released from its own tag, task #773 |
| 159 | `bfb7875ded6c` | 2027-01-01T12:35:37+01:00 | `test` | test: the segment limit of the issue 1 test counts all places of the Large cache, task #771 |
| 160 | `89b0b0788981` | 2027-01-01T12:35:39+01:00 | `build` | build: crates.io uploads use trusted publishing instead of a stored token, task #774 |
| 161 | `d998c2ded713` | 2027-01-01T12:40:38+01:00 | `docs` | docs: round 41 manifest, tasks #771 and #774 |
| 162 | `50202b53c994` | 2027-01-01T12:54:34+01:00 | `build` | build: the release downloads test dependencies first and its checks refuse more, task #774 |

## Default-feature impact

The composition of `production`, `production-fast`, `production-max` and `default` is unchanged, and no feature was added or removed. `production` code changed twice: once in two commits with the prefix `perf(runtime)`, once in one with `fix(perf)`:

| commit | task | what changed |
|---|---|---|
| `595ef2132` | #723 | a thread that frees its own small block aligned above 16 takes the short free lane; not with `hardened` |
| `dc4fbc3f2` | #723 | removes a lint allowance that this no longer needs; no change of behaviour |
| `7eff876a9` | #748 | the Large cache counts every live block it can hold exactly once; a heap may keep more freed memory than before, at most its recent peak. No speed is claimed and none was measured |

`docs/perf/IAI_BASELINE.md` is not in the diff of the range. Its scenarios use alignments up to 16, which keep their instruction counts in `T723_RESULTS.md`.

## Measured results

| report | what | result as reported |
|---|---|---|
| `T723_RESULTS.md` | the change above, against its parent | 64 bytes at alignment 64: 114 instead of 132 instructions per pair in `production`, 123 instead of 148 in `production-fast`. Time of over-aligned pairs 0.846 to 0.948, below 1 in 24 of 24 cells. Alignment up to 16: instructions equal; in time 21 of 24 cells hold, two are open, one breaks the limit of 1.03 (1.034, from one host). Large blocks: at most 1.4 % more instructions, time not measured |
| `T721_RESULTS.md` | `bounded-ingress-sweep`, cost after the timed calls | no visible added work (0.928 to 1.008 over 25 cells); the rule is broken in 2 of 28 cells by the interval, 3 are open |
| `T724_RESULTS.md` | `large-realloc-growth-room`, side effects, Linux | rule 1 broken: Large blocks written after the growing buffers take 1.069 [1.023; 1.117] of the time; the buffers themselves 0.824 |
| README, table of 2026-12-29 | `production` against mimalloc, six hosts, small blocks, one thread | slower in 7 of 96 host cells, all at 16 or 64 bytes |

## Verdicts by task

| item | verdict | evidence |
|---|---|---|
| over-aligned small frees (#723) | SHIPPED in `production` | `T723_RESULTS.md` |
| `production-max` into `production-fast` (#717, #721, #724) | NO-GO, stays a separate bundle | `T721_RESULTS.md`, `T724_RESULTS.md` |
| gaps found by the pre-release review (#718, #719, #720, #722) | SHIPPED: tests and texts | commits above |
| versions and lower bounds of 0.3.0 (#725) | SHIPPED in the manifests; nothing is uploaded | `5546b5704` |
| reference of every feature and setting (#727) | SHIPPED | `docs/CONFIGURATION.md` |
| `ghost-lint` as a crate of its own (#728) | SHIPPED in the repository; nothing is uploaded | `crates/verify/ghost-lint` |
| configuration reference: wrong promises corrected, inheritance of feature sets and recipes tested (#729, #730) | CORRECTION, tests | `docs/CONFIGURATION.md`, `scripts/verify-doc-inventories.mjs` |
| `sefer-region`, `sefer-concurrent`: documentation corrected; the facade re-exports four more types (#731) | CORRECTION, additive API | `src/lib.rs`, `tests/region_creation_allocates.rs` |
| `aligned-vmem` on ARM64, optimized `production-max` on Windows, Rust 1.88 for four crates (#732, #734) | INFRASTRUCTURE | `.github/actions/ci-test-arm-native`, `ci-test-windows`, `ci-msrv` |
| caption of the README comparison table (#733) | CORRECTION | `scripts/t725_table.py`, `tests/t725_table_contract.py` |
| packed crates used from a foreign project (#735) | INFRASTRUCTURE | `scripts/foreign-consumer.mjs` |
| second release review: Rust for `sefer-alloc-api` in the release workflow, origin of crates in the foreign project, README numbers, `ghost-lint` paths, Windows and MSRV rows (#740 to #745) | CORRECTION, INFRASTRUCTURE | `docs/plans/2026-12-30-release-review-2-plan.md` |
| live bytes of the Large cache (#748) | CORRECTION in `production` | `tests/large_cache_live.rs`, `tests/large_reserved_capacity.rs` |
| incremental and refused commits on Windows, tests that ran nowhere (#749) | INFRASTRUCTURE; no allocator defect found | `.github/actions/ci-test-windows`, `tests/lazy_commit_b4_matrix.rs` |
| exact tests: concurrent removal, README imports, rule reasons, growth from size 0, zero bytes on BSD, NUMA fallback (#750, #751, #752) | tests | `docs/plans/2026-12-31-release-review-3-plan.md` |
| evidence registry (#534) | INFRASTRUCTURE: 102 stale rows re-checked on the current code | `docs/evidence/REGISTRY.md` |

## Corrections

1. R4b-08: the mutant "trim after the slot is released" survived its native test on Linux. That test sees the broken order only when two threads race. The rule `teardown/trim-before-release` of `ghost-lint` now holds the row; the test stays as its baseline.
2. R5c-13: the mutant broke libtest before the test ran. It is limited to alignments above 16 and fails in the test it names.
3. `tests/r11_ph5b_c6_realloc_oom_old_alive.rs` printed two slices of 2 MiB on failure, about 17 MB of text. It names the first changed byte now.
4. The judge of the evidence registry counted an edit of a crate's `CHANGELOG.md` as a change of its sources. It no longer does; every other file still counts.
5. The memory-limit example in `docs/INTEGRATION.md` did not keep its own limit. It does now.
6. Not run for this release: the check on a machine with two processor sockets (`docs/NUMA_GATE_2026-12-30_0.3.0_two_socket_waiver.md`).

Report paths without a directory are under `docs/perf/`.

## Evidence inventory and byte policy

141 evidence files added under `docs/`, 3796754 bytes in total (`.gz` 63, `.log` 45, `.csv` 17, `.json` 12, `.txt` 4). Largest file: 119014 bytes. Over the 200 KiB ceiling: none. Counted as files added in the range other than `.md`, `.py`, `.js` and re-check recipes; receipts that were rewritten in place are not counted.
