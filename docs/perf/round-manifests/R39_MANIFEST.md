Draft: open pull requests of the round are not included yet.

# Round 39 manifest - opt-in follow-ups, ingress sweep and card closures (27-28 December)

## Commit derivation

The table is derived from exactly `git log --reverse --no-merges --format="%H|%cI|%s" 9a6d497fc..0c9b082e364487a4e4092248058de0627053394a` (34 commits: `bench` 16, `docs` 11, `fix` 1, `fix(perf)` 1, `perf(opt-in)` 3, `test` 2). The end commit is `origin/main` when this draft was written. The category is the subject prefix. 13 merge commits in the range are left out by `--no-merges`.

`9a6d497fc` added the R38 manifest, whose own range ends at `66700e356`; it lists none of the commits below.

| # | commit | committed at | taxonomy | subject |
|---:|---|---|---|---|
| 1 | `3e0e7d4039fe` | 2026-12-27T17:42:21+01:00 | `docs` | docs: refresh the test inventory after the manifest, task #695 |
| 2 | `65876a6d6866` | 2026-12-27T19:39:07+01:00 | `bench` | bench: preregister the medium-classes run on the aligned 64 KiB load, task #698 |
| 3 | `1362e49df8b8` | 2026-12-27T19:39:37+01:00 | `docs` | docs: correct two readings of the aligned 64 KiB report and card, task #698 |
| 4 | `0aca207ee21f` | 2026-12-27T19:47:20+01:00 | `bench` | bench: many short threads with the primordial hint, the old gap does not reproduce, task #693 |
| 5 | `37efb6b1a315` | 2026-12-27T20:57:51+01:00 | `bench` | bench: first runs of the T671B series and of the medium-classes series, tasks #671 #698 |
| 6 | `4436eb036591` | 2026-12-27T21:33:09+01:00 | `perf(opt-in)` | perf(opt-in): medium classes for over-aligned requests only, task #698 |
| 7 | `792a2a1b8d4e` | 2026-12-27T21:33:09+01:00 | `test` | test: aligned-medium-classes selection, round trips and segment use, task #698 |
| 8 | `9c3a327d034d` | 2026-12-27T21:33:09+01:00 | `docs` | docs: aligned-medium-classes feature row, changelog and test counts, task #698 |
| 9 | `e6793efeb030` | 2026-12-27T21:33:09+01:00 | `bench` | bench: preregister the aligned-only medium classes run, task #698 |
| 10 | `007f647faf8d` | 2026-12-27T21:39:54+01:00 | `test` | test: count the aligned-medium-classes test target, task #698 |
| 11 | `6a04afaac9e5` | 2026-12-27T21:40:25+01:00 | `docs` | docs: refresh the test inventory for the new test target, task #698 |
| 12 | `8091f84e2da4` | 2026-12-27T22:30:48+01:00 | `bench` | bench: T671B results and the top-up data of the medium-classes series, tasks #671 #698 |
| 13 | `081b54fd0bde` | 2026-12-27T23:02:25+01:00 | `bench` | bench: medium-classes results on the aligned load, tasks #698 |
| 14 | `e9c812343d96` | 2026-12-27T23:18:59+01:00 | `fix` | fix: judge every job's own memory peaks in the P668 goal check, task #699 |
| 15 | `486bafa5bfcd` | 2026-12-27T23:19:00+01:00 | `docs` | docs: refresh the test inventory for the P668 contract test, task #699 |
| 16 | `2ba6d7c6ac91` | 2026-12-28T01:27:52+01:00 | `bench` | bench: measure the owner's longest call after remote frees when the class is absent, task #703 |
| 17 | `97b92121bc05` | 2026-12-28T01:27:52+01:00 | `bench` | bench: the 32-block magazine candidate is rejected by model, task #702 |
| 18 | `16bdfd950d48` | 2026-12-28T01:28:28+01:00 | `docs` | docs: refresh the test inventory for the ingress contract test, task #703 |
| 19 | `e733fc04f7ec` | 2026-12-28T01:32:31+01:00 | `docs` | docs: refresh the ordering-site inventory for the two ingress counters, task #703 |
| 20 | `3138d9a93c46` | 2026-12-28T01:50:49+01:00 | `bench` | bench: one owner call takes milliseconds after remote frees, task #703 |
| 21 | `52fa5f0640a6` | 2026-12-28T02:06:35+01:00 | `docs` | docs: the ingress harness frees never-written blocks, sizes overstate the sweep, task #703 |
| 22 | `8a726ba9c448` | 2026-12-28T03:27:56+01:00 | `perf(opt-in)` | perf(opt-in): room for the next doubling when realloc moves a block into Large on Linux, task #701 |
| 23 | `775b84e032ea` | 2026-12-28T04:55:07+01:00 | `fix(perf)` | fix(perf): leave the build without large-realloc-growth-room machine-identical, task #701 |
| 24 | `34473be9addc` | 2026-12-28T04:55:07+01:00 | `bench` | bench: results of the growth-room series, task #701 |
| 25 | `5aa0448fc865` | 2026-12-28T04:55:39+01:00 | `docs` | docs: record the growth-room results in the changelog, README and open items, task #701 |
| 26 | `368a54822fa7` | 2026-12-28T05:01:13+01:00 | `docs` | docs: refresh the long CI jobs report for the changed mock row, task #701 |
| 27 | `674ae0d99346` | 2026-12-28T06:57:21+01:00 | `perf(opt-in)` | perf(opt-in): bound the ingress sweep of one allocation call, and measure it on written blocks, task #704 |
| 28 | `fa596bbf45ef` | 2026-12-28T08:11:44+01:00 | `bench` | bench: report the staggered-store series of the 1 MiB hand-off, task #700 |
| 29 | `797c5262cf45` | 2026-12-28T09:26:13+01:00 | `bench` | bench: preregister T705 for the bounded ingress sweep and build its harness, task #704 |
| 30 | `6a9535b8f8f2` | 2026-12-28T10:19:02+01:00 | `bench` | bench: report T705, the bounded sweep misses only the 1 ms goal on 16-byte segments, task #704 |
| 31 | `ebd1146707b3` | 2026-12-28T11:34:00+01:00 | `docs` | docs: close cards 660 and 312, and qualify the Linux ratios behind 307, 310 and 314 |
| 32 | `3945946e941d` | 2026-12-28T12:17:03+01:00 | `bench` | bench: balance the arm order of the P651 slot and give each arm its own executable, task #705 |
| 33 | `dcfa2872d95e` | 2026-12-28T12:33:15+01:00 | `bench` | bench: preregister T707, two opt-ins on the processor class they lack, task #707 |
| 34 | `91458c09ccef` | 2026-12-28T12:34:02+01:00 | `bench` | bench: report T707, both opt-ins GO on the processor class they lacked, task #707 |

## Default-feature impact

The `production` and `production-fast` feature lists are unchanged: the diff of `Cargo.toml` over the range does not touch them. There is no `perf(runtime)` commit. `docs/perf/IAI_BASELINE.md` is not in the diff of the range.

New opt-in features of the root crate, in no default, `production` or `production-fast` (the root `[features]` table goes from 42 keys to 45):

| feature | task | commit | what it does |
|---|---|---|---|
| `aligned-medium-classes` | #698 | `4436eb036` | medium classes only for requests with alignment above 16 |
| `large-realloc-growth-room` | #701 | `8a726ba9c` | Linux: a growing `realloc` that moves into Large reserves the next doubling |
| `bounded-ingress-sweep` | #704 | `674ae0d99` | at most one notified segment per ordinary Small discovery; retries, rescue and teardown are exempt |

Also added: leaf features of the same names in the workspace crates (including `large-realloc-growth-room` in `aligned-vmem`), the examples `t703_ingress` and `t705_ingress`, the test target `t701_large_realloc_growth_room`, and the `t703_mimalloc` cfg. The ingress counters of `2ba6d7c6a` are gated on `bench-internals`.

## Measured results

| report | what | result as reported |
|---|---|---|
| `docs/perf/T698_MEDIUM_CLASSES_RESULTS.md` (T698C) | `medium-classes` over `production-fast`, Windows | GO for the target (`aligned_64k` 0.98 of mimalloc); `realloc` chains 1.12 and 1.21 times the base |
| the same (T698D) | `aligned-medium-classes`, Windows | `aligned_64k` 1.01 of mimalloc pooled (2.06 without), `realloc` chains 1.00. UNDECIDED: GO on EPYC 7763, 9V45 has 1 anchor-valid job of 3 |
| `docs/perf/T700_STAGGERED_STORE_RESULTS.md` | `dense-large-huge`, 1 MiB hand-off with a staggered store, Linux | UNDECIDED, memory rule broken on every class. Staggered head/base 0.87 to 0.94 on AMD, 1.65 to 4.61 on Intel; see the correction below |
| `docs/perf/T701_RESULTS.md` | `large-realloc-growth-room`, Linux | UNDECIDED: `realloc_x2_warm` GO on EPYC 7763, 9V74 has 2 of 3 jobs. Pooled 0.024 of `production`, 0.050 of mimalloc; `realloc_x1p25` 1.07 of `production` |
| `docs/perf/T702_MODEL_RESULTS.md` | model of a 32-block magazine | Do not proceed: parks and reloads at 0.796 of current, the rule needed at most 0.75 |
| `docs/perf/T703_RESULTS.md` | owner's longest call after remote frees, `production` | PROBLEM against the 1 ms limit (up to 11.43 ms Linux, 41.96 ms Windows, medians). The report says these overstate the sweep: blocks were never written before the free |
| `docs/perf/T704_RESULTS.md` | `bounded-ingress-sweep`, written blocks | FAIL: 3 of 4 goals missed (longest call 2 breaches, growth 12, drain time 77 of 288 cells; reservation none). At 64 dense segments the longest call is about 0.15 ms against about 7 ms |
| `docs/perf/T705_RESULTS.md` | `bounded-ingress-sweep`, equal call counts | FAIL, on the longest call only: 1.002 to 1.060 ms in the cells over the limit (16-byte blocks, dense, never written, third host of each system) |
| `docs/perf/T707_RESULTS.md` | the two opt-ins on the CPU class each lacked | GO for both. `aligned-medium-classes`, 9V45: `aligned_64k` 0.99 of mimalloc, 0.49 of `production-fast`. `large-realloc-growth-room`, 9V74: `realloc_x2_warm` 0.075 of mimalloc, 0.023 of `production`; `realloc_x1p25` 1.07 |
| `docs/perf/T671B_RESULTS.md` | `production` against mimalloc, 8 and 16 threads, fragmentation | exchange Linux UNDECIDED (0.77 to 0.84 of mimalloc pooled); exchange Windows NO-GO against 1.10 (`exchange_fixed64` up to 1.19); `frag_mix` GO on both (1.02 Linux, 0.95 Windows) |
| `docs/perf/P693C_RESULTS.md` | many short threads, primordial huge page hint | no closing claim: `production` 1.18, 0.91 and 1.01 of mimalloc on `short` on three hosts. With the option, wall time 0.28 to 0.53 of `production` on `short` |

## Verdicts by task and card

| item | verdict | evidence |
|---|---|---|
| medium classes for over-aligned requests (#698, card 311) | SHIPPED opt-in; GO on both CPU classes, each from its own series (7763: T698D, 9V45: T707). Card 311 stays open: closed by an opt-in only | `T707_RESULTS.md`, `docs/perf/OPEN_ITEMS.md` |
| growth room for `realloc` (#701, card 314, filed) | SHIPPED opt-in; GO on both CPU classes (7763: T701, 9V74: T707). Card 314 open: closed by an opt-in only | the same |
| bundle question for both opt-ins (#709) | not measured; neither joins `production-fast` by these verdicts | `T707_RESULTS.md` |
| long owner call after remote frees (#703, #704, card 313, filed) | INFRASTRUCTURE (measurement) and SHIPPED opt-in with verdict FAIL; card 313 open, next step is a bound inside one segment | `T705_RESULTS.md` |
| 32-block magazine (#702) | NO-GO by model | `T702_MODEL_RESULTS.md` |
| 1 MiB hand-off (#700, card 310) | UNDECIDED, no allocator change | `T700_STAGGERED_STORE_RESULTS.md` |
| 8 and 16 threads, fragmentation (#671) | as in the T671B row above | `T671B_RESULTS.md` |
| P668 memory check (#699) | CORRECTION; recomputed, the published verdict holds | `docs/perf/P668_GOAL.md`, `CHANGELOG.md` |
| card 660, idle worker memory (#706) | CLOSED, NO-GO for a default trim; the README states the price of `trim_current_thread()` | `docs/perf/OPEN_ITEMS_ARCHIVE.md`, "A660" |
| card 312, `wild` and `phase` on EPYC 7763 (#705) | CLOSED, accepted cost; the lever is in `production-fast` | the same, "L312" |
| card 308, short-lived threads (#693) | CLOSED, the 2.3 to 3.1 gap does not reproduce; cause of the old gap not established | the same, "A308"; `P693C_RESULTS.md` |
| P651 pair slot, arm order (#705) | CORRECTION (first fix, `3945946e9`): transition-balanced order and one executable copy per arm | `docs/perf/P651_PAIR_SLOT_USAGE.md` |

## Corrections of earlier claims

1. T700 reading (#705): the staggered offset still puts a huge page's lines into 64 cache sets, so "the store pattern is not the cause" on Intel does not follow. The set arithmetic is exact; that it explains the Intel numbers is not measured (`T700_STAGGERED_STORE_RESULTS.md`, "Correction").
2. P651 slot order: in earlier Linux series `head` ran right after `mi` in 45 of 96 launches per scenario, `base` and `base_again` in 24 each; short Linux `head/base` ratios lean against `head`. No fixed correction is to be applied (`P651_PAIR_SLOT_USAGE.md`). Cards 307, 310 and 314 carry a caution; T707 ran on the old order and says a GO reached under it is not weakened.
3. T698C and T698D preregistrations: they hold every non-target scenario to `head/base` at most 1.015, but the digest tool judges only the target of an opt-in series. By the preregistered text `medium-classes` fails that guard; under `aligned-medium-classes` the only pooled point above it is `aligned_128` (1.031) (`T698_MEDIUM_CLASSES_RESULTS.md`).
4. P698 report: `production-fast` closes the memory gap only, not the time gap; "process cycles near parity" is not a sound reading; `large-region` would not avoid the call (`docs/perf/P698_ALIGNED_64K_WINDOWS.md`).
5. T703: its sizes overstate the sweep (`T703_RESULTS.md`, "Limitation found after the run"; T704 measured written blocks).
6. T704: timing-plausibility checks of the validator were dropped after the run; thresholds, verdict and breach counts are unchanged (`T704_RESULTS.md`).
7. P668: memory peaks were taken from the last job for every job; numbers move by at most 0.001 and 0.1 MiB (`CHANGELOG.md`). `P668_RESULTS.md` now says the entry point is direct `GlobalAlloc` calls on a named static, not an installed global allocator.

Report paths without a directory are under `docs/perf/`.

## Evidence inventory and byte policy

261 raw-evidence files added under `docs/`, 17450996 bytes in total (`.gz` 206, `.csv` 25, `.json` 16, `.tsv` 10, `.meta` 3, `.txt` 1). Largest file: 191423 bytes. Over the 200 KiB ceiling: none. Counted as files added in the range other than `.md`, `.py` and `.js`; the list comes from `git diff --no-renames --diff-filter=A --name-only 9a6d497fc..0c9b082e364487a4e4092248058de0627053394a -- docs/` and the sizes from `git ls-tree -r -l 0c9b082e364487a4e4092248058de0627053394a -- docs/`.
