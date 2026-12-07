# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: Intel (from machine.txt cpu `Intel(R) Xeon(R) 6975P-C (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `e5e6933d61bc596d13c6814d27e33f5e0b753355`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1018-aws x86_64 GNU/Linux, binary sha256 `bb720af69faeddbfc8388ea23ee40df5790fd86888e16a9bf38f63fad7c37de9`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.6841 | 0.6438; 0.7242 | candidate | 27: 0.7770 | 0 | 0 | 0.8196 | 1.1563 | 0.8147 | 1.0030 | 1.4662 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.7979 | 0.7321; 0.8646 | candidate | 23: 0.9749 | 0 | 0 | 0.1410 | 0.1478 | 0.1326 | 1.0597 | 1.3282 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.6731 | 0.6202; 0.7314 | candidate | 3: 0.9282 | 0 | 0 | 0.1573 | 0.1942 | 0.1565 | 0.9945 | 1.4775 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.5080 | 0.4737; 0.5483 | candidate | 11: 0.6402 | 0 | 0 | 0.4374 | 0.8919 | 0.4259 | 1.0335 | 2.0346 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.5265 | 0.5062; 0.5486 | candidate | 3: 0.5696 | 0 | 0 | 0.0723 | 0.1428 | 0.0674 | 1.0688 | 2.0299 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.4831 | 0.4568; 0.5132 | candidate | 17: 0.5590 | 0 | 0 | 0.0821 | 0.1813 | 0.0808 | 1.0043 | 2.0788 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.5344 | 0.4941; 0.5833 | candidate | 19: 0.7182 | 0 | 0 | 0.4403 | 0.8945 | 0.4212 | 0.9880 | 1.8489 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.5956 | 0.5675; 0.6317 | candidate | 19: 0.7178 | 0 | 0 | 0.0685 | 0.1221 | 0.0673 | 1.0045 | 1.6867 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.6355 | 0.5910; 0.6829 | candidate | 27: 0.7294 | 0 | 0 | 0.0876 | 0.1490 | 0.0857 | 1.0059 | 1.5828 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.7016 | 0.6546; 0.7515 | candidate | 23: 0.8342 | 0 | 0 | 0.8185 | 1.1101 | 0.8130 | 0.9951 | 1.4184 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.6758 | 0.6101; 0.7490 | candidate | 23: 0.8377 | 0 | 0 | 0.1331 | 0.1655 | 0.1325 | 1.0040 | 1.4856 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.7274 | 0.6745; 0.7815 | candidate | 15: 0.8744 | 0 | 0 | 0.1569 | 0.1862 | 0.1561 | 1.0028 | 1.3786 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.5454 | 0.5043; 0.5921 | candidate | 19: 0.6442 | 0 | 0 | 0.4387 | 0.8404 | 0.4275 | 1.0258 | 1.8809 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.4952 | 0.4755; 0.5195 | candidate | 17: 0.5844 | 0 | 0 | 0.0685 | 0.1419 | 0.0677 | 1.0197 | 2.0594 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.4973 | 0.4690; 0.5277 | candidate | 23: 0.5676 | 0 | 0 | 0.0824 | 0.1778 | 0.0810 | 1.0074 | 2.0258 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.5773 | 0.5372; 0.6208 | candidate | 5: 0.6585 | 0 | 0 | 0.4454 | 0.8694 | 0.4296 | 0.9932 | 1.7203 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.6067 | 0.5790; 0.6383 | candidate | 27: 0.7118 | 0 | 0 | 0.0687 | 0.1189 | 0.0676 | 0.9888 | 1.6297 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.6156 | 0.5733; 0.6594 | candidate | 19: 0.7510 | 0 | 0 | 0.0885 | 0.1555 | 0.0862 | 0.9548 | 1.5510 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.6561 | 0.6314; 0.6809 | candidate | 13: 0.7112 | 0 | 0 | 0.8234 | 1.3020 | 0.8147 | 1.0033 | 1.5291 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.7356 | 0.6848; 0.7878 | candidate | 11: 0.8968 | 0 | 0 | 0.1411 | 0.1685 | 0.1324 | 1.0648 | 1.4475 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.6584 | 0.6217; 0.6959 | candidate | 13: 0.7711 | 0 | 0 | 0.1579 | 0.2368 | 0.1571 | 0.9935 | 1.5090 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.5512 | 0.5187; 0.5917 | candidate | 15: 0.7449 | 0 | 0 | 0.4375 | 0.8596 | 0.4267 | 0.9938 | 1.8030 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.5651 | 0.5402; 0.5966 | candidate | 31: 0.6669 | 0 | 0 | 0.0726 | 0.1368 | 0.0676 | 1.0233 | 1.8107 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.5441 | 0.5148; 0.5777 | candidate | 25: 0.6235 | 0 | 0 | 0.0827 | 0.1740 | 0.0812 | 0.9237 | 1.6976 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.6200 | 0.5573; 0.6901 | candidate | 1: 0.7869 | 0 | 0 | 0.4503 | 0.8305 | 0.4240 | 1.0581 | 1.7067 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.6941 | 0.6561; 0.7354 | candidate | 27: 0.7692 | 0 | 0 | 0.0694 | 0.1135 | 0.0678 | 1.0209 | 1.4708 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6541 | 0.6057; 0.7068 | candidate | 29: 0.7919 | 0 | 0 | 0.0892 | 0.1570 | 0.0865 | 0.9960 | 1.5228 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.6517 | 0.6261; 0.6802 | candidate | 31: 0.7677 | 0 | 0 | 0.8189 | 1.2881 | 0.8091 | 0.9863 | 1.5135 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.7485 | 0.7156; 0.7787 | candidate | 1: 0.8171 | 0 | 0 | 0.1342 | 0.1666 | 0.1332 | 1.0075 | 1.3461 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.6637 | 0.6311; 0.6978 | candidate | 29: 0.7829 | 0 | 0 | 0.1579 | 0.2326 | 0.1565 | 0.9969 | 1.5020 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.5463 | 0.5161; 0.5792 | candidate | 25: 0.6155 | 0 | 0 | 0.4392 | 0.8615 | 0.4270 | 0.9869 | 1.8066 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.5771 | 0.5450; 0.6162 | candidate | 3: 0.6923 | 0 | 0 | 0.0692 | 0.1313 | 0.0683 | 0.9928 | 1.7203 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.5257 | 0.4978; 0.5603 | candidate | 31: 0.6335 | 0 | 0 | 0.0827 | 0.1735 | 0.0816 | 0.9082 | 1.7277 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.6230 | 0.5664; 0.6885 | candidate | 25: 0.8154 | 0 | 0 | 0.4503 | 0.8206 | 0.4258 | 1.0617 | 1.7041 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.7102 | 0.6697; 0.7567 | candidate | 23: 0.9143 | 0 | 0 | 0.0700 | 0.1123 | 0.0701 | 1.0025 | 1.4116 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6271 | 0.5864; 0.6715 | candidate | 7: 0.7533 | 0 | 0 | 0.0897 | 0.1588 | 0.0867 | 0.9581 | 1.5280 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.8504 | 0.8045; 0.8964 | candidate | 23: 0.9444 | 0 | 0 | 33.3685 | 35.6297 | 50.9275 | 0.6524 | 0.7672 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.8096 | 0.7798; 0.8398 | candidate | 1: 0.8794 | 0 | 0 | 47.8398 | 57.8211 | 120.4845 | 0.3975 | 0.4909 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.3267 | 0.2967; 0.3620 | candidate | 17: 0.4414 | 0 | 0 | 21.4816 | 75.8094 | 32.6475 | 0.6547 | 2.0042 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.7345 | 0.6979; 0.7712 | candidate | 5: 0.8339 | 0 | 0 | 47.8196 | 59.7094 | 62.0925 | 0.7679 | 1.0455 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.6081 | 0.5813; 0.6356 | candidate | 15: 0.6972 | 0 | 0 | 64.1771 | 102.5128 | 148.8859 | 0.4306 | 0.7082 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.3421 | 0.3248; 0.3604 | candidate | 9: 0.3853 | 0 | 0 | 30.9725 | 92.2710 | 38.4326 | 0.8054 | 2.3541 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 1.0000 | 0.9974; 1.0026 | candidate | 17: 1.0073 | 6 | 0 | 8.7877 | 8.7853 | 8.7995 | 0.9993 | 0.9993 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 0.9967 | 0.9904; 1.0027 | candidate | 13: 1.0072 | 5 | 0 | 13.7749 | 13.8078 | 13.8461 | 0.9954 | 0.9987 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 0.9894 | 0.9748; 1.0008 | candidate | 15: 1.0107 | 3 | 0 | 6.9017 | 6.9500 | 6.9140 | 0.9958 | 1.0065 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 0.9983 | 0.9947; 1.0013 | candidate | 9: 1.0036 | 7 | 0 | 10.9386 | 10.9365 | 10.9332 | 0.9997 | 1.0014 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 1.0012 | 0.9956; 1.0069 | candidate | 3: 1.0176 | 9 | 0 | 16.7091 | 16.6791 | 16.5859 | 1.0052 | 1.0040 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 1.0008 | 0.9852; 1.0224 | candidate | 9: 1.0842 | 8 | 2 | 8.1893 | 8.1991 | 8.1954 | 1.0060 | 1.0052 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.3552 | 0.3428; 0.3673 | candidate | 7: 0.3803 | 0 | 0 | 42.8287 | 119.2991 | 236.0076 | 0.1783 | 0.5020 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.4948 | 0.4360; 0.5638 | candidate | 1: 0.7171 | 0 | 0 | 21.1834 | 39.1112 | 77.6352 | 0.2823 | 0.5706 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.5182 | 0.5022; 0.5336 | candidate | 1: 0.5619 | 0 | 0 | 76.5203 | 143.6905 | 432.8280 | 0.1766 | 0.3409 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.3851 | 0.3640; 0.4089 | candidate | 17: 0.4419 | 0 | 0 | 32.0810 | 88.3045 | 93.1091 | 0.3358 | 0.8719 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- `xmalloc:queue:fixed64:1` seed 17: exp(L_s)=1.0073 [1.0005; 1.0142] — per-seed CI lower > 1

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
