# Round 38 manifest - fifth and sixth audit waves (27 December)

## Commit derivation

The table is derived from exactly `git log --reverse --format="%H|%cI|%s" 90b776c79445515f9727c94bde14b989aef09fab..66700e356d0614905ccc7972a5160fd1ea8533e8` (42 commits: `bench` 16, `ci` 1, `docs` 15, `fix` 1, `fix(perf)` 1, `merge` 1, `perf(opt-in)` 2, `perf(runtime)` 1, `test` 4). Both waves land in one pull request. The manifest's own commit and any later fix are outside the range.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `8d16ba65d11d` | 2026-12-27T09:03:24+01:00 | `bench` | bench: collect seven more runs of T668, T670, T671 and T692b, tasks #668 #670 #671 #692 |
| 2 | `5b1a16eaf66f` | 2026-12-27T09:49:18+01:00 | `bench` | bench: collect the second T692 round and two more T670 runs, tasks #670 #692 |
| 3 | `e44bbe9fa4b6` | 2026-12-27T09:51:18+01:00 | `docs` | docs: preregister the aligned 64 KiB run of production-fast on Windows, task #698 |
| 4 | `5a6a3782cad4` | 2026-12-27T10:32:08+01:00 | `docs` | docs: record the first short-thread attribution run, task #693 |
| 5 | `18e0d5529a78` | 2026-12-27T10:33:06+01:00 | `perf(opt-in)` | perf(opt-in): refill one block for a moving realloc under small-lane-batch, tasks #692 #697 |
| 6 | `00cae7fea6c6` | 2026-12-27T10:33:06+01:00 | `test` | test: regenerate the test classification after the one-block refill tests, task #692 |
| 7 | `4aae58cf8e18` | 2026-12-27T10:34:34+01:00 | `test` | test: regenerate the test classification for the fifth wave |
| 8 | `9225cfba30ab` | 2026-12-27T10:51:11+01:00 | `bench` | bench: collect the owed top-up runs and the first fresh Windows run, tasks #668 #670 #671 #696 |
| 9 | `1a6128ae426a` | 2026-12-27T10:52:11+01:00 | `docs` | docs: record that the class record is not adopted into production, task #668 |
| 10 | `82f2c28a4ca5` | 2026-12-27T11:06:15+01:00 | `perf(opt-in)` | perf(opt-in): let the primordial segment ask for a huge page, task #693 |
| 11 | `76a14a8e771d` | 2026-12-27T11:06:15+01:00 | `docs` | docs: refresh the ordering-site inventory for the primordial hint, task #693 |
| 12 | `15e6267ce3df` | 2026-12-27T11:06:45+01:00 | `docs` | docs: count the three primordial huge page tests, task #693 |
| 13 | `78244e38fbd7` | 2026-12-27T11:07:08+01:00 | `test` | test: regenerate the test classification after the primordial hint tests, task #693 |
| 14 | `ddb3e2b64284` | 2026-12-27T11:19:27+01:00 | `docs` | docs: keep the primordial hint comments free of verification tokens, task #693 |
| 15 | `4e32ffab5eb7` | 2026-12-27T11:47:50+01:00 | `bench` | bench: collect the two Linux top-up runs of T671, tasks #671 #696 |
| 16 | `c06cdc8b2c06` | 2026-12-27T11:57:24+01:00 | `merge` | Merge remote-tracking branch 'origin/main' into wave-j-20261227 |
| 17 | `c0bc0c5ca0fb` | 2026-12-27T11:57:24+01:00 | `docs` | docs: record the primordial hint and the one-block refill, tasks #692 #693 |
| 18 | `6cfee1f1d083` | 2026-12-27T12:04:36+01:00 | `fix` | fix: keep the primordial hint state in the bootstrap module, task #693 |
| 19 | `045575e5518d` | 2026-12-27T13:50:42+01:00 | `fix(perf)` | fix(perf): let a first config with the option off win the primordial hint, task #693 |
| 20 | `367a0ca0414f` | 2026-12-27T14:16:53+01:00 | `perf(runtime)` | perf(runtime): reserve aligned Windows spans with one VirtualAlloc2 call, task #698 |
| 21 | `3aaab2237041` | 2026-12-27T14:16:53+01:00 | `bench` | bench: the aligned reservation probe and the follow-up series, preregistered, task #698 |
| 22 | `8965ea73a2a5` | 2026-12-27T14:16:53+01:00 | `bench` | bench: timing harness for the opt-in primordial hint, preregistered, task #693 |
| 23 | `dc02d41e866c` | 2026-12-27T14:16:54+01:00 | `bench` | bench: scenarios for 8 and 16 threads and for fragmentation, preregistered, task #671 |
| 24 | `d0c81a916e7e` | 2026-12-27T14:16:54+01:00 | `docs` | docs: preregister the one-feature large handoff series, task #670 |
| 25 | `885a7bc1b59f` | 2026-12-27T14:16:54+01:00 | `docs` | docs: record the deferred code-structure findings, task #662 |
| 26 | `86996367f596` | 2026-12-27T14:16:54+01:00 | `docs` | docs: preregister the series for the one-block refill, tasks #692 #697 |
| 27 | `e71fa84bbc06` | 2026-12-27T14:16:55+01:00 | `bench` | bench: collect the aligned 64k series and the Windows large handoff top-ups, tasks #698 #696 |
| 28 | `b9bc181a3fe7` | 2026-12-27T14:16:55+01:00 | `docs` | docs: close the slab reserve card, task #664 |
| 29 | `a1100357d2b0` | 2026-12-27T14:16:55+01:00 | `bench` | bench: results of the unmeasured loads against mimalloc, tasks #671 #696 |
| 30 | `38ca267bb882` | 2026-12-27T14:17:59+01:00 | `bench` | bench: refresh the CI digest and the test inventory of the sixth wave |
| 31 | `d586f44b7966` | 2026-12-27T14:26:23+01:00 | `bench` | bench: collect the one-feature large handoff series, task #670 |
| 32 | `d3bf94bd32dc` | 2026-12-27T15:04:25+01:00 | `bench` | bench: results of the short thread with the primordial hint, task #693 |
| 33 | `df229ecab93c` | 2026-12-27T15:48:36+01:00 | `bench` | bench: collect two series and preregister the realloc x2 one-feature ones, tasks #697 #698 |
| 34 | `7b4ae96de0ec` | 2026-12-27T16:17:41+01:00 | `bench` | bench: collect four series of the large handoff, aligned and realloc studies, tasks #670 #692 #698 |
| 35 | `a9a7ee3e9bf2` | 2026-12-27T16:22:42+01:00 | `ci` | ci: expect the eleven small_lane_batch cases under Miri, tasks #692 #697 |
| 36 | `3c9fa1d11b0c` | 2026-12-27T16:22:42+01:00 | `docs` | docs: record the one-call aligned reservation in the changelog, task #698 |
| 37 | `596f72bc3a50` | 2026-12-27T16:49:13+01:00 | `bench` | bench: results of the large handoff and realloc x2 studies and two cards, tasks #670 #697 #698 |
| 38 | `a614cd8f8669` | 2026-12-27T16:56:38+01:00 | `docs` | docs: refresh the test inventory after the new reports, task #670 |
| 39 | `2e608a229dac` | 2026-12-27T17:03:54+01:00 | `test` | test: review the second last_os_error site of the Windows reservation, task #698 |
| 40 | `2f1e45a29279` | 2026-12-27T17:27:05+01:00 | `bench` | bench: final verdicts of the realloc x1p25 and aligned_64k series, tasks #692 #696 #698 |
| 41 | `e5a1638b9a92` | 2026-12-27T17:35:06+01:00 | `docs` | docs: record the revert proof of the one-call aligned reservation, tasks #691 #698 |
| 42 | `66700e356d06` | 2026-12-27T17:35:51+01:00 | `docs` | docs: refresh the test inventory after the realloc report, task #692 |

## Default-feature impact

The `production` feature list is unchanged over the range. One commit changes shipping behaviour under it: `perf(runtime)` `367a0ca04` (an aligned reservation on 64-bit Windows is one `VirtualAlloc2` call). `perf(opt-in)` changes are the primordial huge page option (off by default) and the one-block refill under `small-lane-batch`. The canonical comparison table and the Linux instruction baseline were not refreshed: the composition did not change, and the `perf(runtime)` path is Windows only.

## Measured deltas

| what | result | evidence |
|---|---|---|
| fresh 256 KiB block at 64 KiB alignment, Windows, `production` | 8.3-10.2 us to 6.8-7.6 us (timing probe, different hosts) | `docs/perf/P698_ALIGNED_64K_WINDOWS.md` |
| the same, `production-fast` | 16.5-19.1 us to 6.1-6.9 us | the same report |
| `aligned_64k`, `production-fast` against mimalloc | 4.35 before, 2.06 after (pooled) | `docs/perf/t698b/vs_mimalloc/digest.md` |

## Verdicts

| item | verdict | evidence |
|---|---|---|
| one `VirtualAlloc2` for an aligned reservation (#698) | SHIPPED, proven by switching it off (fork run 52137296350) | upstream pull request of this wave |
| `aligned_64k` against mimalloc (#698) | NO-GO against 1.10 | `docs/perf/t698b/vs_mimalloc/digest.md` |
| `aligned_64k` with against without the call, `production` (#698) | UNDECIDED after the one top-up | `docs/perf/t698b/vs_before/digest.md` |
| primordial huge page option (#693) | SHIPPED off by default; preregistered premise not reproduced | `docs/perf/P693B_RESULTS.md` |
| one-block refill (#692) | SHIPPED; `realloc_x1p25` still NO-GO against 1.05 | `docs/perf/T692_REALLOC_X1P25_RESULTS.md` |
| `realloc` doubling chain (#697) | NO-GO against mimalloc; no single feature carries the loss to `production` | `docs/perf/T697_REALLOC_X2_RESULTS.md` |
| large hand-off (#670) | NO-GO; `dense-large-huge` carries most of it | `docs/perf/T670_LARGE_HANDOFF_RESULTS.md` |
| unmeasured loads against mimalloc (#671) | NO-GO on `large_dense` and `aligned_64k` | `docs/perf/T671_UNMEASURED_LOADS_RESULTS.md` |
| class record over production (#668) | NO-GO, not adopted | `docs/perf/t668/*/digest.md` |
| 8 and 16 threads and fragmentation (#671) | INFRASTRUCTURE, not yet dispatched | `docs/perf/T671B_PREREG.md` |

## Evidence inventory and byte policy

422 raw-evidence files added under `docs/`, 14951376 bytes in total. Over the 200 KiB ceiling: none.
