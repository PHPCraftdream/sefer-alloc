# P663 results: 64 KiB pages behind the density gate

Measurement, 2026-12-23, task #595. Preregistration `docs/perf/P663_PREREG.md`; generated tables
`docs/perf/P663_ALONE_DIGEST.md` (first form), `docs/perf/P663_ALONE2_DIGEST.md` (changed form); raw records `docs/perf/p663/alone/`. Run 51414753809, six Windows hosts, all valid;
entry point `sefer_default`; both sides at `a8822abfe9c2446b334fd2948cb23740fe875885`, base `production-fast`, head the
same plus `windows-large-64k-pages`.

**Verdict by the preregistered rule: NO-GO.** `large` head/base is 1.0182 [0.9981; 1.0387]; a point above 1.015 is a
NO-GO.

- **The target is met:** `large_dense` takes 0.8830 [0.8096; 0.9631] of the time of mimalloc and 0.7521 [0.6967; 0.8121] of
  the base (predicted 0.82 to 0.87 of mimalloc).
- The other six scenarios are between 0.9968 and 1.0045 of the base. Memory is that of the base.
- **Activation as registered:** 182 Large reservations with 64 KiB pages in `large_dense`, 0 elsewhere; the gate opened
  only there.

## Why `large` may be slower

`large` never opens the gate, but the gate judges 7 of its blocks, and each judgement asks Windows about every page of
the block, up to 16 calls. The median cycles rise from 66.9 to 67.4 million. That the queries are the cause is an
inference, not measured separately. In this run the interval includes 1 and one host (1.0546 [0.9569; 1.1622]) carries
much of the excess, but the second run below, on six other jobs, shows the same slowdown with an interval above 1.

## With `windows-large-spans` on both sides (reported only)

Run 51414777468, six Windows hosts, all valid; `docs/perf/P663_WITH_SPANS_DIGEST.md`, raw records
`docs/perf/p663/with_spans/`. It would decide only if `windows-large-spans` joined `production-fast`.

- Verdict of the same rule: NO-GO. `large` head/base 1.0213 [1.0083; 1.0344]; the upper bounds of `grow64` (1.0185),
  `grow1k` (1.0151) and `wild` (1.0164) are also above 1.015, with points at 0.9986, 1.0063 and 1.0044.
- `large_dense` takes 0.7931 [0.7415; 0.8483] of the time of mimalloc (predicted 0.74 to 0.79) and 0.7287 of the base; its
  peak working set is 1775 MiB against 1768 for mimalloc.
- Activation as registered: 214 Large reservations with 64 KiB pages in `large_dense`, 0 elsewhere.

## The changed form (one-call density check)

A block that is clearly sparse is now recognised by one call. Run 51428314999, six Windows hosts, all valid, both sides at
`5202f7b66` (tag `measured-20261223/p663b`); records `docs/perf/p663/alone2/`. The first form stays a NO-GO; its runs are
not pooled with this one.

| pooled [95 % CI] | first form | changed form | rule | met |
|---|---|---|---|---|
| `large_dense` head/mi | 0.8830 [0.8096; 0.9631] | **0.8465** [0.7913; 0.9055] | upper bound 1.00 | yes |
| `large` head/base | 1.0182 [0.9981; 1.0387] | 1.0069 [1.0027; 1.0111] | upper bound 1.015 | yes |
| the other six head/base | 0.9968 to 1.0045 | 0.9980 to 1.0026, upper bounds up to 1.0119 | upper bound 1.015 | yes |
| `large_dense` peak working set | 1962.1 MiB | 1962.1 MiB, the same in every job | 1.10 of mimalloc (1767.7) or the base's (1957.2) | **no, by 4.9 MiB** |

- **Time: GO** (the tool's verdict; it checks the bounds and the memory guard).
- **The peak condition of the preregistration, which the tool does not check, is missed in every job:** 1.110 of
  mimalloc and 0.25 % above the base. The preregistration named the 1962 MiB beforehand and meant to accept it, but as
  written the condition fails, so the feature does not join `production-fast` without the owner's decision.
- `large` still costs 0.7 %, a little more than the predicted 0.5 %; the interval excludes 1.
- **Activation as registered:** 182 Large reservations with 64 KiB pages in `large_dense`, 0 elsewhere.

## The changed form with `windows-large-spans` on both sides: GO

Runs 51434451199 and 51440392913, twelve Windows hosts, all valid, both counted; `docs/perf/P663_WITH_SPANS2_DIGEST.md`,
records `docs/perf/p663/with_spans2/`; both sides at `5202f7b66`. The first run alone was undecided by one bound (`grow1k`
1.0163), so the preregistered second run was made.

| pooled [95 % CI] | value | rule | met |
|---|---|---|---|
| `large_dense` head/mi | **0.7531** [0.7285; 0.7785] | upper bound 1.00 | yes |
| `large_dense` head/base | 0.6976 [0.6741; 0.7220] | reported | |
| `large` head/base | 1.0004 [0.9966; 1.0041] | upper bound 1.015 | yes |
| the other six head/base | 0.9985 to 1.0057, upper bounds up to 1.0117 | upper bound 1.015 | yes |
| `large_dense` peak working set, every job | 1775.2 MiB, 1.0043 of mimalloc | 1.10 of mimalloc | yes |

- **Verdict: GO, including the peak condition.** It is the verdict if `windows-large-spans` joins `production-fast`.
- Activation as registered: 214 Large reservations with 64 KiB pages in `large_dense`, 0 elsewhere.
- `large_dense` head/mi by processor: Xeon 0.725 to 0.757, EPYC 9V45 0.745, 7763 0.835 and 9V74 0.842 (one host each).

## Owner decision, 2026-12-24

`windows-large-spans` joins `production-fast`, and with it `windows-large-64k-pages`, by the rule.
