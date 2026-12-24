# P654 T3 result: parity with mimalloc on dense Large blocks, but undecided; the feature stays separate

Measurement, 2026-12-23, task #589. Preregistration `docs/perf/P654_T3_PREREG.md`; generated tables
`docs/perf/P654_T3_DIGEST_LINUX.md` and `docs/perf/P654_T3_DIGEST_WINDOWS.md`; raw records `docs/perf/p654/`. Linux: runs
51387050067 and 51387078006, twelve hosts, both counted; Windows: run 51387105918, six hosts. All jobs valid;
entry point `sefer_default`; base `production-fast`, head the same plus `large-region`.

| Linux, pooled [95 % CI] | value | rule | met |
|---|---|---|---|
| `large_dense` head/mi | 0.9970 [0.9899; 1.0042] | upper bound 1.00 | no, by 0.0042 |
| `large_dense` peak over mimalloc, every job | 0.928 | 1.10 | yes |
| `phase` head/base | 1.0103 [1.0003; 1.0205] | upper bound 1.015 | no |
| `wild` head/base | 1.0074 [0.9989; 1.0160] | upper bound 1.015 | no, by 0.0010 |
| the other five G1 scenarios head/base | 0.9966 to 1.0013 | upper bound 1.015 | yes |

- **Verdict: undecided.** No NO-GO line is hit, and both dispatches are used. By the rule the feature stays a
  separate switch.
- **What it does:** `large_dense` takes 0.8758 [0.8624; 0.8895] of the time of `production-fast` (which is at
  1.1384 of mimalloc here), with a peak of 1680 instead of 2029 MiB.
- **Windows**, where the feature is inert: no point above 1.0054, so nothing stops it; three upper bounds
  are above 1.015 (up to 1.0208), so equality is not shown either.
- **Activation:** on every Linux host the gate opened in `large_dense` and seven regions were created; none in the
  other seven scenarios; huge-page share 0.996.

## Post hoc: the loss is on Intel only

Read after the verdict, so not evidence for a decision. Head over base by processor:

| CPU | `wild` | `phase` |
|---|---|---|
| EPYC 9V45, 4 hosts | 0.9956 | 1.0015 |
| EPYC 9V74, 4 hosts | 1.0033 | 0.9996 |
| Xeon 6975P-C, 2 hosts | 1.0302 | 1.0351 |
| Xeon 6973P-C, 1 host | 1.0233 | 1.0202 |
| Xeon 8573C, 1 host | 1.0104 | 1.0302 |

No region exists in these scenarios, so the cost belongs to the closed gate: the added compares, or the 80
bytes that move the fields of `HeapCore`. Which one is open. The next version has to remove it and then gets
its own preregistered run.

## Second series, T3b (2026-12-23): the loss is gone, parity stays, still undecided

Runs 51404387160 and 51404412006, twelve Linux hosts, all valid, both counted; generated table
`docs/perf/P654_T3B_DIGEST_LINUX.md`; records `docs/perf/p654/t3b_linux/`; code in which the feature moves no heap field.

| pooled [95 % CI] | T3b | rule | met |
|---|---|---|---|
| `large_dense` head/mi | 1.0044 [0.9897; 1.0193] | upper bound 1.00 | no |
| `large_dense` head/base | 0.8853 [0.8739; 0.8969] | reported | |
| `wild` head/base | 1.0004 [0.9975; 1.0033] | upper bound 1.015 | yes |
| `phase` head/base | 0.9969 [0.9942; 0.9997] | upper bound 1.015 | yes |
| the other five head/base | 0.9981 to 1.0037 | upper bound 1.015 | yes |

- **Verdict: undecided** (`large_dense` alone), so the feature stays a separate switch. The point is also above 1.00,
  which the preregistration lists as NO-GO; the tool reports the open bound. Either way it does not join.
- **The layout was the cause of the loss** in `wild` and `phase` on Intel: with unmoved fields all seven G1
  scenarios are equal to the base.
- `large_dense` by processor: Xeon 8573C 0.9809, 8370C 0.9736; EPYC 9V45 1.0111, 7763 1.0276, 9V74 1.0256.
- Peak as before, 1680 against 1811 MiB.

## Owner decision, 2026-12-24

`large-region` joins `production-fast` as an exception: level with mimalloc is accepted instead of an upper bound of 1.00.
The verdicts above stand as measured.
