# Round 37 manifest - audit waves of 25-27 December

## Commit derivation

The table is derived from exactly `git log --reverse --format="%H|%cI|%s" f7893eb320d5a572da7dde645625aa125b4b638a..5fdea6b8a49c9158d43f5ecc083b83d512d7b9f9` (60 commits): the two landed audit waves (upstream pull requests 699 and 700) and the third and fourth waves, which land together.
Pull requests landed on 24 and 25 December before `f7893eb32` have no manifest either; this one does not cover them.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `6569d027f5ff` | 2026-12-26T20:54:25+01:00 | `fix(perf)` | fix(perf): product fixes of the audit wave, tasks #651-#653 #673 #675 #678 #680 #685 #686 |
| 2 | `6ba33b04e9b0` | 2026-12-26T20:54:26+01:00 | `test` | test: miri configuration and crate tests of the wave's product changes |
| 3 | `b0e2b9a95167` | 2026-12-26T20:54:26+01:00 | `ci` | ci: the CI, script and inventory changes of the wave, tasks #681 #684 #689 |
| 4 | `a26b7d2a5930` | 2026-12-26T20:54:27+01:00 | `docs` | docs: documents, reports and plan of the audit wave, tasks #654 #666 #687 |
| 5 | `db9a9b51ee97` | 2026-12-26T20:54:28+01:00 | `build` | build: correct the feature comments in Cargo.toml, task #666 |
| 6 | `4d41bbf22319` | 2026-12-26T20:54:28+01:00 | `fix` | fix: drop an import left by the offset move; the own realloc in the refusal test always moves |
| 7 | `07b45171b271` | 2026-12-26T20:54:29+01:00 | `fix` | fix: keep the Large payload offset import ungated, task #651 |
| 8 | `4da2b8cd6131` | 2026-12-26T20:55:52+01:00 | `test` | test: refresh the test classification of the wave |
| 9 | `3056b0555299` | 2026-12-26T22:25:07+01:00 | `merge` | Merge pull request #699 from rmyva/wave-d-20261226 |
| 10 | `0f742460f3a6` | 2026-12-26T22:31:55+01:00 | `fix(perf)` | fix(perf): runtime changes of the second audit wave, tasks #656 #663 #665 |
| 11 | `c282ec39483d` | 2026-12-26T22:33:23+01:00 | `test` | test: tests, test configuration and diagnostics of the second audit wave, tasks #650 #656 #657 #659 #663 #665 #669 #670 #676 #679 #682 #683 |
| 12 | `4f58715b8c57` | 2026-12-26T22:33:24+01:00 | `ci` | ci: CI rows, measurement workflows and scripts of the second audit wave, tasks #650 #659 #667 #669 #679 #682 #683 |
| 13 | `b09c3f7d9b02` | 2026-12-26T22:33:25+01:00 | `docs` | docs: documents, preregistrations and open items of the second audit wave, tasks #637 #655 #657 #660 #661 #669 #670 #679 |
| 14 | `3778fc8446b9` | 2026-12-26T22:43:14+01:00 | `docs` | docs: refresh the generated ghost inventory |
| 15 | `dd635da59962` | 2026-12-26T22:47:54+01:00 | `test` | test: satisfy the lint in the large handoff scenario, task #670 |
| 16 | `5de0b19ae71e` | 2026-12-26T23:20:39+01:00 | `bench` | bench: measure long allocator calls in the shared churn example, task #664 |
| 17 | `5690cf9a62b5` | 2026-12-26T23:20:39+01:00 | `test` | test: refresh counts and inventories for the latency probes, task #664 |
| 18 | `f5f467dd9f1a` | 2026-12-26T23:20:39+01:00 | `test` | test: re-pin the core layout with the diagnostic counters, task #669 |
| 19 | `b5ad6a3f42a9` | 2026-12-26T23:21:11+01:00 | `test` | test: refresh the test classification after the layout pin |
| 20 | `2eb81c14544e` | 2026-12-27T00:14:42+01:00 | `fix` | fix: repair three docs-consistency failures of the second wave |
| 21 | `5ac88e506144` | 2026-12-27T00:51:28+01:00 | `ci` | ci: give the planner selftest a portable alloc-core fixture |
| 22 | `3da98addb375` | 2026-12-27T01:26:10+01:00 | `fix` | fix: silence the pool hook geometry re-export in path-included test builds |
| 23 | `968cd49bfa2a` | 2026-12-27T02:29:54+01:00 | `test` | test: skip the core layout pin in virgin-zero-skip builds, task #657 |
| 24 | `dd0f120178f7` | 2026-12-27T04:42:10+01:00 | `test` | test: refresh the test classification after the layout pin condition, task #657 |
| 25 | `08d72b956aad` | 2026-12-27T05:56:57+01:00 | `merge` | Merge pull request #700 from rmyva/wave-f-20261226 |
| 26 | `04bb575a4a8e` | 2026-12-27T08:59:00+01:00 | `fix(perf)` | fix(perf): reserve Linux pool slabs outside the pool lock, task #664 |
| 27 | `4b1ad18efb9e` | 2026-12-27T08:59:00+01:00 | `refactor` | refactor: give the recent-peak budget share one type, task #662 |
| 28 | `7dd3cf454efa` | 2026-12-27T08:59:00+01:00 | `refactor` | refactor: keep the cache eviction reasons in the allocator, not in the OS crate, task #662 |
| 29 | `59636823ee82` | 2026-12-27T08:59:00+01:00 | `bench` | bench: measure idle retention with three trim arms, task #660 |
| 30 | `8b954069461f` | 2026-12-27T08:59:00+01:00 | `test` | test: refresh counts and inventories for the idle retention judge, task #660 |
| 31 | `4d5a2f78878f` | 2026-12-27T08:59:00+01:00 | `test` | test: allow the constant arm checks in the idle retention judge, task #660 |
| 32 | `5979e46f47b4` | 2026-12-27T08:59:00+01:00 | `docs` | docs: preregister the large handoff series, task #670 |
| 33 | `637a093797d9` | 2026-12-27T08:59:00+01:00 | `fix` | fix: place the idle retention counters in the core layer, task #660 |
| 34 | `31721b318687` | 2026-12-27T08:59:01+01:00 | `bench` | bench: read proc files in bounded chunks in the mapping census, task #679 |
| 35 | `17fa6fc180ea` | 2026-12-27T08:59:01+01:00 | `docs` | docs: record the Linux reservation VMA census, task #679 |
| 36 | `2dc14129268a` | 2026-12-27T08:59:01+01:00 | `bench` | bench: prepare the class-run-records series over production, task #668 |
| 37 | `bd210a2ff945` | 2026-12-27T08:59:01+01:00 | `test` | test: refresh the test classification for the promotion diagnostic test, task #668 |
| 38 | `3d46344ce1b2` | 2026-12-27T08:59:01+01:00 | `bench` | bench: prepare measurements of the unmeasured loads, task #671 |
| 39 | `c340c3d5278d` | 2026-12-27T08:59:01+01:00 | `test` | test: refresh the test classification for the judge contract test, task #671 |
| 40 | `ff1b6efc45ae` | 2026-12-27T08:59:01+01:00 | `docs` | docs: record the paired feature series and the idle retention pilot, tasks #659 #660 |
| 41 | `d9f77813b094` | 2026-12-27T08:59:01+01:00 | `test` | test: count the judge contract test target, task #671 |
| 42 | `8a4248740fab` | 2026-12-27T08:59:01+01:00 | `test` | test: refresh the test classification and counts for the judge contract test, task #671 |
| 43 | `bb8c9ed1afae` | 2026-12-27T08:59:01+01:00 | `docs` | docs: preregister the realloc x1.25 attribution series, task #692 |
| 44 | `e96da0eb1495` | 2026-12-27T08:59:01+01:00 | `docs` | docs: update the integration test count in the README table, task #671 |
| 45 | `53196e5db675` | 2026-12-27T08:59:01+01:00 | `docs` | docs: record the first realloc x1.25 attribution round and preregister the second, task #692 |
| 46 | `10a24f21faa7` | 2026-12-27T08:59:02+01:00 | `test` | test: regenerate the test classification after the rebase |
| 47 | `ca6317da4f3c` | 2026-12-27T08:59:02+01:00 | `docs` | docs: cap the second attribution round at ten hosts before dispatch, task #692 |
| 48 | `1a8a92c1b486` | 2026-12-27T08:59:02+01:00 | `refactor` | refactor: move the idle retention judge to the shared share type, task #662 |
| 49 | `d37de69cea71` | 2026-12-27T08:59:02+01:00 | `docs` | docs: record the thread churn and long call measurements, tasks #664 #669 |
| 50 | `8c52275bfd00` | 2026-12-27T08:59:02+01:00 | `docs` | docs: amend the seeded control rule before opening the series data, task #694 |
| 51 | `b03f7cfa8293` | 2026-12-27T08:59:02+01:00 | `docs` | docs: state the Linux mapping limit and update the idle memory card, tasks #660 #679 |
| 52 | `67d42f3f3671` | 2026-12-27T08:59:02+01:00 | `test` | test: refresh the test classification after the two refactorings, task #662 |
| 53 | `5d072d004a79` | 2026-12-27T08:59:02+01:00 | `test` | test: scope the page constant of the idle retention test to large-region, task #660 |
| 54 | `dc023c64dfb9` | 2026-12-27T08:59:02+01:00 | `docs` | docs: log the Anneal release check, task #695 |
| 55 | `5b4dec4e8936` | 2026-12-27T08:59:02+01:00 | `bench` | bench: apply the job-level seeded control in the series digest, task #694 |
| 56 | `b084f75bdc93` | 2026-12-27T08:59:02+01:00 | `bench` | bench: collect the first Linux runs of T668, T670 and T671, tasks #668 #670 #671 |
| 57 | `52b710644e03` | 2026-12-27T08:59:02+01:00 | `bench` | bench: prepare the short-thread attribution probe, task #693 |
| 58 | `b2ee132074be` | 2026-12-27T08:59:02+01:00 | `docs` | docs: record the out-of-lock slab reserve, task #664 |
| 59 | `d3b366277f10` | 2026-12-27T08:59:03+01:00 | `test` | test: regenerate the test classification for the fourth wave |
| 60 | `5fdea6b8a49c` | 2026-12-27T08:59:03+01:00 | `test` | test: register the slab reserve hooks and the new test count, task #664 |

## Default-feature impact

The `production` feature list is unchanged over the range. The `fix(perf)` commits change shipping code; none of them measured or claims a speedup. The last of them moves the Linux slab reserves out of the pool locks, and its contention measurement is still owed (`docs/perf/OPEN_ITEMS.md` item 309).
There is no `perf(runtime)` or `perf(opt-in)` commit, so no canonical table or instruction baseline was refreshed.

## Verdicts

| item | verdict | evidence |
|---|---|---|
| product fixes of the first audit wave | SHIPPED | upstream pull request 699 |
| remote zero-class records, Windows and Linux thread start-up fixes, low-memory preset (#656 #663 #665) | SHIPPED, each proven by reverting it (fork run 52071143928) | upstream pull request 700 |
| class record over production, T668 g1 Linux | NO-GO on EPYC 7763, UNDECIDED on 9V74 (first run) | `docs/perf/t668/linux/digest.md` |
| class record over production, T668 exchange Linux | GO on EPYC 9V74, UNDECIDED on 7763 | `docs/perf/t668/linux_exchange/digest.md` |
| large handoff, T670 Linux | UNDECIDED (first run) | `docs/perf/t670/linux/digest.md` |
| unmeasured loads, T671 Linux (four series) | UNDECIDED (first runs) | `docs/perf/t671/*_linux/digest.md` |
| seeded control rule (#694) | CORRECTION, written before the data was opened | `docs/perf/T694_SEEDED_CONTROL_AMENDMENT.md` |
| idle-thread retention trim (#660) | NULL: deferred, no default change | `docs/perf/P660_IDLE_RETENTION.md` |
| short-thread slowness probe (#693) | INFRASTRUCTURE, no result yet | `docs/perf/P693_SHORT_THREAD_ATTRIBUTION.md` |
| shared recent-peak share type, eviction causes (#662) | INFRASTRUCTURE, behaviour unchanged | upstream pull request of this wave |

The other Linux and all Windows runs of T668, T670 and T671, the owed top-up runs and the second T692 round are not in this range.

## Evidence inventory and byte policy

233 raw-evidence files added under `docs/`, 20133408 bytes in total. Over the 200 KiB ceiling: `docs/perf/t679/raw.tar.gz` (432216 bytes, compressed).
