# T717 — `production-max` against `production-fast`: results (task #717)

Measurement only. Rules fixed before the runs: `T717_PREREG.md`; commit
`0f327542dc0560a0af6493e9c030c82568aea627` on both sides. Entry point: the P651 judge's
named allocator statics through `GlobalAlloc`, ten hosts per run, two runs per pair. Runs:
single Linux 52456894162 and 52459261521, single Windows 52456921507 and 52456933761,
exchange Linux 52456946912 and 52456960244, exchange Windows 52456972530 and 52456984763.

## Decision by the preregistered rule: every condition holds

- **No scenario is slower than the rule allows.** 36 cells: 14 single and 4 exchange
  scenarios on two systems, 9 to 20 valid jobs each. The highest pooled point is 1.0092
  (`grow1k` on Linux, limit 1.015), the highest upper bound 1.0145 (`aligned_64k` on Linux,
  limit 1.05). No processor class with three or more valid jobs reads above 1.05, and
  there is no memory breach.
- **The three gains survive together.** `realloc_x2` on Linux takes 0.161 (cold) and 0.021
  (warm) of the time of `production-fast`, `aligned_64k` on Windows 0.491.
- **One gain more.** `vecgrow` on Linux takes 0.643 [0.630; 0.655], with a peak of 280
  instead of 324 MiB. In the counters of seed 1 the buffers grow in place 640 times instead
  of 15, and 37 % fewer bytes are copied (2.71 against 4.28 GB).
- **Memory.** Peak RSS on Linux is equal or lower in every single scenario and at most
  0.2 MiB higher in the exchange. On Windows the peak working set differs by at most
  0.2 MiB and the peak commit by at most 0.7 MiB.

The rule says: recommend the merge into `production-fast` to the owner.

## What this does not show

1. **Work after the window.** The exchange judge stops its clock before the threads are
   joined, and the slot drops the full time. `bounded-ingress-sweep` postpones work, so its
   price can lie there. T721 (task #721, card 315) measures it, and the merge is proposed
   only after that.
2. **The density gate stays closed after growth in place.** In `vecgrow` `production-fast`
   opens it after six dense samples, `production-max` takes one sample and does not. That
   costs nothing here, since the load is much faster. A load that grows buffers and then
   writes other large blocks is not measured (task #724).
3. **The longest single call.** Measured for `bounded-ingress-sweep` alone in T715.
4. **Exchange activation.** The exchange runs carry no activation counters; that the sweep
   works in slices is shown by its tests and by T715.
5. The tool's own verdict per series, below, is UNDECIDED: it needs three valid jobs in
   each of two processor classes. The preregistration replaced that rule for this study.

The first dispatch of `single_linux_b` (52456907201) was not started by GitHub for over half
an hour and was cancelled before it measured; the replacement was fixed in the
preregistration before any result was read. The digest of that series therefore calls the
counted run a top-up.

## The pooled decision

Output of `python -I t717/decide.py p651
realloc_x2_cold:linux,realloc_x2_warm:linux,aligned_64k:windows
t717/single_linux_a,t717/single_linux_b t717/single_windows_a,t717/single_windows_b
t717/exchange_linux_a,t717/exchange_linux_b
t717/exchange_windows_a,t717/exchange_windows_b`, run in `docs/perf`; time of
`production-max` over `production-fast`:

```text
## single_linux_a + single_linux_b: linux, 20 jobs, production-fast -> production-max
grow64               1.0010 [0.9961; 1.0060]    n=20  HOLDS
grow1k               1.0092 [1.0043; 1.0141]    n=20  HOLDS
growmix              1.0015 [1.0000; 1.0031]    n=20  HOLDS
regrow               1.0021 [0.9997; 1.0044]    n=19  HOLDS
large                0.9992 [0.9976; 1.0007]    n=19  HOLDS
wild                 0.9993 [0.9971; 1.0015]    n=20  HOLDS
phase                1.0023 [0.9996; 1.0050]    n=20  HOLDS
large_dense          1.0039 [1.0021; 1.0057]    n=20  HOLDS
vecgrow              0.6426 [0.6302; 0.6552]    n=20  HOLDS
realloc_x2_cold      0.1607 [0.1579; 0.1636]    n=18  HOLDS
realloc_x2_warm      0.0210 [0.0201; 0.0219]    n=18  HOLDS
aligned_64k          1.0085 [1.0026; 1.0145]    n=15  HOLDS
small_handoff        0.9919 [0.9871; 0.9966]    n=13  HOLDS
frag_mix             0.9983 [0.9948; 1.0019]    n=16  HOLDS
## single_windows_a + single_windows_b: windows, 20 jobs, production-fast -> production-max
grow64               1.0028 [0.9990; 1.0065]    n=15  HOLDS
grow1k               1.0027 [0.9997; 1.0057]    n=19  HOLDS
growmix              1.0062 [1.0039; 1.0085]    n=20  HOLDS
regrow               1.0018 [0.9998; 1.0038]    n=19  HOLDS
large                1.0033 [0.9974; 1.0094]    n=18  HOLDS
wild                 0.9995 [0.9966; 1.0023]    n=18  HOLDS
phase                1.0002 [0.9975; 1.0029]    n=19  HOLDS
large_dense          1.0005 [0.9991; 1.0019]    n=19  HOLDS
vecgrow              0.9985 [0.9964; 1.0007]    n=20  HOLDS
realloc_x2_cold      1.0046 [1.0021; 1.0070]    n=19  HOLDS
realloc_x2_warm      0.9952 [0.9920; 0.9985]    n=19  HOLDS
aligned_64k          0.4911 [0.4861; 0.4962]    n=16  HOLDS
small_handoff        0.9770 [0.9635; 0.9908]    n=10  HOLDS
frag_mix             1.0028 [0.9981; 1.0075]    n=15  HOLDS
## exchange_linux_a + exchange_linux_b: linux, 20 jobs, production-fast -> production-max
exchange_fixed64_t4  1.0020 [0.9963; 1.0077]    n=14  HOLDS
exchange_fixed64_t8  0.9992 [0.9935; 1.0050]    n=14  HOLDS
exchange_mixed_t4    0.9481 [0.9332; 0.9633]    n=19  HOLDS
exchange_mixed_t8    1.0006 [0.9958; 1.0055]    n=18  HOLDS
## exchange_windows_a + exchange_windows_b: windows, 20 jobs, production-fast -> production-max
exchange_fixed64_t4  0.9940 [0.9805; 1.0077]    n=9   HOLDS
exchange_fixed64_t8  0.9951 [0.9878; 1.0024]    n=15  HOLDS
exchange_mixed_t4    0.9512 [0.9447; 0.9578]    n=15  HOLDS
exchange_mixed_t8    0.9953 [0.9888; 1.0019]    n=11  HOLDS
outcome: MERGE RECOMMENDED
```

## Tables

Generated by `python -I docs/perf/p651/series_summary.py docs/perf/T717` and the eight
series directories (add `--check` to verify); numbers: `T717_summary.csv`. The pooled values
cover only the valid jobs of one series.

| series | verdict | per CPU class |
|---|---|---|
| `single_linux_a` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: aligned_64k: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: UNDECIDED<br>AMD EPYC 9V74 80-Core Processor: aligned_64k head/base upper bound 1.0516 above 1.050 |
| `single_linux_b` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: aligned_64k: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: UNDECIDED<br>AMD EPYC 9V74 80-Core Processor: grow64: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: grow1k: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: growmix: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: regrow: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: large: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: wild: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: phase: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: large_dense: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: vecgrow: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: realloc_x2_cold: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: realloc_x2_warm: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: aligned_64k: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: small_handoff: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: frag_mix: 2 anchor-valid jobs, 3 needed |
| `single_windows_a` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: aligned_64k: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: UNDECIDED<br>AMD EPYC 9V45 96-Core Processor: grow64: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: grow1k: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: growmix: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: regrow: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: large: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: wild: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: phase: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: large_dense: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: vecgrow: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: realloc_x2_cold: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: realloc_x2_warm: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: aligned_64k: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: small_handoff: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: frag_mix: 0 anchor-valid jobs, 3 needed |
| `single_windows_b` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: small_handoff: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: UNDECIDED<br>AMD EPYC 9V45 96-Core Processor: grow64: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: grow1k: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: growmix: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: regrow: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: large: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: wild: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: phase: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: large_dense: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: vecgrow: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: realloc_x2_cold: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: realloc_x2_warm: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: aligned_64k: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: small_handoff: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: frag_mix: 1 anchor-valid jobs, 3 needed |
| `exchange_linux_a` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: exchange_fixed64_t4: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 7763 64-Core Processor: exchange_fixed64_t8: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: UNDECIDED<br>AMD EPYC 9V74 80-Core Processor: exchange_fixed64_t4: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: exchange_fixed64_t8: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: exchange_mixed_t4: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: exchange_mixed_t8: 2 anchor-valid jobs, 3 needed |
| `exchange_linux_b` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: exchange_fixed64_t4: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 7763 64-Core Processor: exchange_fixed64_t8: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 7763 64-Core Processor: exchange_mixed_t4: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 7763 64-Core Processor: exchange_mixed_t8: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: UNDECIDED<br>AMD EPYC 9V74 80-Core Processor: exchange_fixed64_t4: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: exchange_fixed64_t8: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: exchange_mixed_t4: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V74 80-Core Processor: exchange_mixed_t8: 2 anchor-valid jobs, 3 needed |
| `exchange_windows_a` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: exchange_fixed64_t8: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 7763 64-Core Processor: exchange_mixed_t8: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: UNDECIDED<br>AMD EPYC 9V45 96-Core Processor: exchange_fixed64_t4: 0 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: exchange_fixed64_t8: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: exchange_mixed_t4: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: exchange_mixed_t8: 2 anchor-valid jobs, 3 needed |
| `exchange_windows_b` | UNDECIDED | AMD EPYC 7763 64-Core Processor: UNDECIDED<br>AMD EPYC 7763 64-Core Processor: exchange_fixed64_t4: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 7763 64-Core Processor: exchange_fixed64_t8: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 7763 64-Core Processor: exchange_mixed_t4: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 7763 64-Core Processor: exchange_mixed_t8: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: UNDECIDED<br>AMD EPYC 9V45 96-Core Processor: exchange_fixed64_t4: 1 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: exchange_fixed64_t8: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: exchange_mixed_t4: 2 anchor-valid jobs, 3 needed<br>AMD EPYC 9V45 96-Core Processor: exchange_mixed_t8: 2 anchor-valid jobs, 3 needed |

| series | scenario | ratio | pooled (descriptive) |
|---|---|---|---|
| `single_linux_a` | grow64 | head/base | 1.0031 [0.9964; 1.0099] |
| `single_linux_a` | grow64 | head/mi | 0.9985 [0.9655; 1.0326] |
| `single_linux_a` | grow1k | head/base | 1.0095 [1.0022; 1.0168] |
| `single_linux_a` | grow1k | head/mi | 0.8930 [0.8738; 0.9126] |
| `single_linux_a` | growmix | head/base | 1.0008 [0.9988; 1.0029] |
| `single_linux_a` | growmix | head/mi | 0.9559 [0.9401; 0.9720] |
| `single_linux_a` | regrow | head/base | 1.0001 [0.9975; 1.0027] |
| `single_linux_a` | regrow | head/mi | 0.8579 [0.8451; 0.8709] |
| `single_linux_a` | large | head/base | 1.0005 [0.9982; 1.0028] |
| `single_linux_a` | large | head/mi | 0.5843 [0.5456; 0.6257] |
| `single_linux_a` | wild | head/base | 0.9973 [0.9941; 1.0004] |
| `single_linux_a` | wild | head/mi | 0.9725 [0.9160; 1.0324] |
| `single_linux_a` | phase | head/base | 1.0019 [0.9980; 1.0059] |
| `single_linux_a` | phase | head/mi | 0.9930 [0.9780; 1.0082] |
| `single_linux_a` | large_dense | head/base | 1.0030 [1.0009; 1.0052] |
| `single_linux_a` | large_dense | head/mi | 0.9880 [0.9722; 1.0041] |
| `single_linux_a` | vecgrow | head/base | 0.6392 [0.6207; 0.6582] |
| `single_linux_a` | vecgrow | head/mi | 0.6923 [0.6663; 0.7194] |
| `single_linux_a` | realloc_x2_cold | head/base | 0.1605 [0.1558; 0.1654] |
| `single_linux_a` | realloc_x2_cold | head/mi | 0.1967 [0.1397; 0.2771] |
| `single_linux_a` | realloc_x2_warm | head/base | 0.0209 [0.0195; 0.0225] |
| `single_linux_a` | realloc_x2_warm | head/mi | 0.0599 [0.0444; 0.0807] |
| `single_linux_a` | aligned_64k | head/base | 1.0135 [1.0048; 1.0222] |
| `single_linux_a` | aligned_64k | head/mi | 0.4202 [0.2475; 0.7132] |
| `single_linux_a` | small_handoff | head/base | 0.9896 [0.9814; 0.9979] |
| `single_linux_a` | small_handoff | head/mi | 0.7092 [0.6491; 0.7750] |
| `single_linux_a` | frag_mix | head/base | 0.9993 [0.9943; 1.0043] |
| `single_linux_a` | frag_mix | head/mi | 1.0553 [1.0019; 1.1117] |
| `single_linux_b` | grow64 | head/base | 0.9990 [0.9905; 1.0075] |
| `single_linux_b` | grow64 | head/mi | 1.0056 [0.9733; 1.0391] |
| `single_linux_b` | grow1k | head/base | 1.0088 [1.0008; 1.0169] |
| `single_linux_b` | grow1k | head/mi | 0.9092 [0.8870; 0.9319] |
| `single_linux_b` | growmix | head/base | 1.0022 [0.9996; 1.0049] |
| `single_linux_b` | growmix | head/mi | 0.9622 [0.9523; 0.9723] |
| `single_linux_b` | regrow | head/base | 1.0043 [1.0002; 1.0083] |
| `single_linux_b` | regrow | head/mi | 0.8694 [0.8583; 0.8806] |
| `single_linux_b` | large | head/base | 0.9980 [0.9957; 1.0003] |
| `single_linux_b` | large | head/mi | 0.5490 [0.5075; 0.5939] |
| `single_linux_b` | wild | head/base | 1.0013 [0.9983; 1.0043] |
| `single_linux_b` | wild | head/mi | 0.9423 [0.8711; 1.0192] |
| `single_linux_b` | phase | head/base | 1.0027 [0.9983; 1.0071] |
| `single_linux_b` | phase | head/mi | 0.9847 [0.9639; 1.0060] |
| `single_linux_b` | large_dense | head/base | 1.0047 [1.0014; 1.0080] |
| `single_linux_b` | large_dense | head/mi | 0.9827 [0.9642; 1.0015] |
| `single_linux_b` | vecgrow | head/base | 0.6460 [0.6262; 0.6664] |
| `single_linux_b` | vecgrow | head/mi | 0.7112 [0.6828; 0.7408] |
| `single_linux_b` | realloc_x2_cold | head/base | 0.1609 [0.1566; 0.1653] |
| `single_linux_b` | realloc_x2_cold | head/mi | 0.1847 [0.1341; 0.2543] |
| `single_linux_b` | realloc_x2_warm | head/base | 0.0210 [0.0197; 0.0224] |
| `single_linux_b` | realloc_x2_warm | head/mi | 0.0506 [0.0367; 0.0698] |
| `single_linux_b` | aligned_64k | head/base | 1.0028 [0.9949; 1.0108] |
| `single_linux_b` | aligned_64k | head/mi | 0.3660 [0.2000; 0.6699] |
| `single_linux_b` | small_handoff | head/base | 0.9945 [0.9882; 1.0008] |
| `single_linux_b` | small_handoff | head/mi | 0.7244 [0.6347; 0.8268] |
| `single_linux_b` | frag_mix | head/base | 0.9971 [0.9904; 1.0039] |
| `single_linux_b` | frag_mix | head/mi | 1.0318 [0.9566; 1.1129] |
| `single_windows_a` | grow64 | head/base | 1.0047 [0.9967; 1.0127] |
| `single_windows_a` | grow64 | head/mi | 0.8172 [0.8062; 0.8284] |
| `single_windows_a` | grow1k | head/base | 1.0041 [0.9986; 1.0095] |
| `single_windows_a` | grow1k | head/mi | 0.5630 [0.5196; 0.6100] |
| `single_windows_a` | growmix | head/base | 1.0064 [1.0035; 1.0092] |
| `single_windows_a` | growmix | head/mi | 0.5219 [0.5083; 0.5359] |
| `single_windows_a` | regrow | head/base | 1.0003 [0.9973; 1.0033] |
| `single_windows_a` | regrow | head/mi | 0.5573 [0.5443; 0.5706] |
| `single_windows_a` | large | head/base | 1.0012 [0.9940; 1.0084] |
| `single_windows_a` | large | head/mi | 0.8228 [0.8081; 0.8377] |
| `single_windows_a` | wild | head/base | 1.0002 [0.9954; 1.0050] |
| `single_windows_a` | wild | head/mi | 1.0312 [1.0271; 1.0352] |
| `single_windows_a` | phase | head/base | 0.9993 [0.9944; 1.0043] |
| `single_windows_a` | phase | head/mi | 0.9604 [0.9566; 0.9642] |
| `single_windows_a` | large_dense | head/base | 1.0001 [0.9974; 1.0028] |
| `single_windows_a` | large_dense | head/mi | 0.8122 [0.7776; 0.8484] |
| `single_windows_a` | vecgrow | head/base | 0.9990 [0.9970; 1.0010] |
| `single_windows_a` | vecgrow | head/mi | 0.8177 [0.7700; 0.8683] |
| `single_windows_a` | realloc_x2_cold | head/base | 1.0058 [1.0027; 1.0089] |
| `single_windows_a` | realloc_x2_cold | head/mi | 0.6820 [0.6437; 0.7224] |
| `single_windows_a` | realloc_x2_warm | head/base | 0.9972 [0.9918; 1.0027] |
| `single_windows_a` | realloc_x2_warm | head/mi | 0.5837 [0.5542; 0.6149] |
| `single_windows_a` | aligned_64k | head/base | 0.4918 [0.4845; 0.4992] |
| `single_windows_a` | aligned_64k | head/mi | 0.9942 [0.9599; 1.0296] |
| `single_windows_a` | small_handoff | head/base | 0.9763 [0.9595; 0.9934] |
| `single_windows_a` | small_handoff | head/mi | 0.7850 [0.5875; 1.0488] |
| `single_windows_a` | frag_mix | head/base | 1.0061 [0.9950; 1.0173] |
| `single_windows_a` | frag_mix | head/mi | 0.9357 [0.9267; 0.9448] |
| `single_windows_b` | grow64 | head/base | 1.0015 [0.9967; 1.0063] |
| `single_windows_b` | grow64 | head/mi | 0.8133 [0.8051; 0.8216] |
| `single_windows_b` | grow1k | head/base | 1.0011 [0.9979; 1.0044] |
| `single_windows_b` | grow1k | head/mi | 0.5649 [0.5285; 0.6038] |
| `single_windows_b` | growmix | head/base | 1.0060 [1.0018; 1.0102] |
| `single_windows_b` | growmix | head/mi | 0.5115 [0.5061; 0.5169] |
| `single_windows_b` | regrow | head/base | 1.0032 [1.0002; 1.0061] |
| `single_windows_b` | regrow | head/mi | 0.5532 [0.5471; 0.5594] |
| `single_windows_b` | large | head/base | 1.0055 [0.9944; 1.0167] |
| `single_windows_b` | large | head/mi | 0.8351 [0.8191; 0.8514] |
| `single_windows_b` | wild | head/base | 0.9986 [0.9948; 1.0024] |
| `single_windows_b` | wild | head/mi | 1.0307 [1.0241; 1.0373] |
| `single_windows_b` | phase | head/base | 1.0011 [0.9982; 1.0040] |
| `single_windows_b` | phase | head/mi | 0.9580 [0.9554; 0.9607] |
| `single_windows_b` | large_dense | head/base | 1.0010 [0.9997; 1.0022] |
| `single_windows_b` | large_dense | head/mi | 0.8193 [0.7795; 0.8611] |
| `single_windows_b` | vecgrow | head/base | 0.9980 [0.9937; 1.0024] |
| `single_windows_b` | vecgrow | head/mi | 0.8112 [0.7623; 0.8631] |
| `single_windows_b` | realloc_x2_cold | head/base | 1.0035 [0.9993; 1.0077] |
| `single_windows_b` | realloc_x2_cold | head/mi | 0.6809 [0.6525; 0.7105] |
| `single_windows_b` | realloc_x2_warm | head/base | 0.9934 [0.9890; 0.9978] |
| `single_windows_b` | realloc_x2_warm | head/mi | 0.5904 [0.5655; 0.6163] |
| `single_windows_b` | aligned_64k | head/base | 0.4907 [0.4823; 0.4992] |
| `single_windows_b` | aligned_64k | head/mi | 0.9923 [0.9672; 1.0180] |
| `single_windows_b` | small_handoff | head/base | 0.9782 [0.9384; 1.0196] |
| `single_windows_b` | small_handoff | head/mi | 0.7026 [0.4681; 1.0547] |
| `single_windows_b` | frag_mix | head/base | 1.0006 [0.9955; 1.0057] |
| `single_windows_b` | frag_mix | head/mi | 0.9339 [0.9288; 0.9390] |
| `exchange_linux_a` | exchange_fixed64_t4 | head/base | 1.0030 [0.9940; 1.0121] |
| `exchange_linux_a` | exchange_fixed64_t4 | head/mi | 0.5467 [0.4428; 0.6750] |
| `exchange_linux_a` | exchange_fixed64_t8 | head/base | 0.9949 [0.9867; 1.0032] |
| `exchange_linux_a` | exchange_fixed64_t8 | head/mi | 0.7705 [0.7270; 0.8167] |
| `exchange_linux_a` | exchange_mixed_t4 | head/base | 0.9476 [0.9284; 0.9672] |
| `exchange_linux_a` | exchange_mixed_t4 | head/mi | 0.5772 [0.5432; 0.6134] |
| `exchange_linux_a` | exchange_mixed_t8 | head/base | 0.9987 [0.9908; 1.0067] |
| `exchange_linux_a` | exchange_mixed_t8 | head/mi | 0.7482 [0.7302; 0.7665] |
| `exchange_linux_b` | exchange_fixed64_t4 | head/base | 1.0010 [0.9913; 1.0108] |
| `exchange_linux_b` | exchange_fixed64_t4 | head/mi | 0.5650 [0.4717; 0.6767] |
| `exchange_linux_b` | exchange_fixed64_t8 | head/base | 1.0035 [0.9946; 1.0124] |
| `exchange_linux_b` | exchange_fixed64_t8 | head/mi | 0.7660 [0.7246; 0.8097] |
| `exchange_linux_b` | exchange_mixed_t4 | head/base | 0.9486 [0.9223; 0.9756] |
| `exchange_linux_b` | exchange_mixed_t4 | head/mi | 0.5095 [0.4421; 0.5872] |
| `exchange_linux_b` | exchange_mixed_t8 | head/base | 1.0025 [0.9955; 1.0096] |
| `exchange_linux_b` | exchange_mixed_t8 | head/mi | 0.7317 [0.7049; 0.7595] |
| `exchange_windows_a` | exchange_fixed64_t4 | head/base | 0.9981 [0.9694; 1.0277] |
| `exchange_windows_a` | exchange_fixed64_t4 | head/mi | 0.9688 [0.9474; 0.9906] |
| `exchange_windows_a` | exchange_fixed64_t8 | head/base | 0.9970 [0.9852; 1.0089] |
| `exchange_windows_a` | exchange_fixed64_t8 | head/mi | 1.0523 [0.9691; 1.1426] |
| `exchange_windows_a` | exchange_mixed_t4 | head/base | 0.9502 [0.9421; 0.9584] |
| `exchange_windows_a` | exchange_mixed_t4 | head/mi | 0.8609 [0.8290; 0.8940] |
| `exchange_windows_a` | exchange_mixed_t8 | head/base | 0.9967 [0.9886; 1.0047] |
| `exchange_windows_a` | exchange_mixed_t8 | head/mi | 0.9503 [0.9229; 0.9784] |
| `exchange_windows_b` | exchange_fixed64_t4 | head/base | 0.9907 [0.9679; 1.0140] |
| `exchange_windows_b` | exchange_fixed64_t4 | head/mi | 1.0372 [0.9768; 1.1013] |
| `exchange_windows_b` | exchange_fixed64_t8 | head/base | 0.9929 [0.9813; 1.0047] |
| `exchange_windows_b` | exchange_fixed64_t8 | head/mi | 1.0076 [0.9449; 1.0744] |
| `exchange_windows_b` | exchange_mixed_t4 | head/base | 0.9527 [0.9376; 0.9679] |
| `exchange_windows_b` | exchange_mixed_t4 | head/mi | 0.8743 [0.8371; 0.9132] |
| `exchange_windows_b` | exchange_mixed_t8 | head/base | 0.9942 [0.9813; 1.0073] |
| `exchange_windows_b` | exchange_mixed_t8 | head/mi | 0.9527 [0.9317; 0.9742] |
