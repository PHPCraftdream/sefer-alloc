# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: AMD (from machine.txt cpu `AMD EPYC 9V74 80-Core Processor (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `d078c499fc2a682049df0978896e9b7f91776a2a`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux, binary sha256 `3eff93565456ea733299ff9dc6d022e8e5120a59b0e11c0ba0d1f7fe0de7b9a1`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.7676 | 0.7210; 0.8190 | candidate | 5: 0.9652 | 0 | 0 | 1.1242 | 1.4249 | 1.1152 | 1.0079 | 1.3130 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.7646 | 0.7127; 0.8162 | candidate | 5: 0.8537 | 0 | 0 | 0.1908 | 0.2155 | 0.1900 | 1.0012 | 1.3094 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.7330 | 0.6887; 0.7781 | candidate | 29: 0.8420 | 0 | 0 | 0.2095 | 0.2535 | 0.2080 | 1.0044 | 1.3702 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.9313 | 0.8898; 0.9681 | candidate | 9: 1.0253 | 2 | 0 | 1.1250 | 1.1297 | 1.1089 | 0.9941 | 1.0674 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.9781 | 0.9610; 0.9894 | candidate | 9: 0.9970 | 0 | 0 | 0.1900 | 0.1909 | 0.1890 | 1.0047 | 1.0272 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.9685 | 0.9497; 0.9841 | candidate | 27: 1.0043 | 2 | 0 | 0.2095 | 0.2112 | 0.2072 | 1.0081 | 1.0408 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.7037 | 0.6433; 0.7664 | candidate | 31: 0.8011 | 0 | 0 | 0.5970 | 0.8354 | 0.5701 | 1.0341 | 1.4696 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.7026 | 0.6754; 0.7332 | candidate | 13: 0.7938 | 0 | 0 | 0.0975 | 0.1405 | 0.0957 | 1.0064 | 1.4325 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.6529 | 0.6126; 0.6973 | candidate | 17: 0.7847 | 0 | 0 | 0.1093 | 0.1758 | 0.1062 | 1.0203 | 1.5628 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.7786 | 0.7355; 0.8235 | candidate | 3: 0.9133 | 0 | 0 | 1.1262 | 1.3960 | 1.1123 | 1.0377 | 1.3328 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.7751 | 0.7185; 0.8314 | candidate | 15: 0.9300 | 0 | 0 | 0.1919 | 0.2189 | 0.1908 | 1.0067 | 1.2988 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.7392 | 0.6973; 0.7826 | candidate | 1: 0.8524 | 0 | 0 | 0.2100 | 0.2506 | 0.2087 | 1.0032 | 1.3571 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.9248 | 0.8925; 0.9528 | candidate | 9: 0.9875 | 0 | 0 | 1.1282 | 1.1648 | 1.1159 | 0.9940 | 1.0748 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.9766 | 0.9598; 0.9887 | candidate | 25: 1.0013 | 1 | 0 | 0.1910 | 0.1926 | 0.1896 | 1.0069 | 1.0310 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.9523 | 0.9295; 0.9718 | candidate | 3: 1.0151 | 1 | 0 | 0.2096 | 0.2120 | 0.2070 | 1.0110 | 1.0616 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.7256 | 0.6600; 0.7953 | candidate | 27: 0.9306 | 0 | 0 | 0.5952 | 0.7986 | 0.5694 | 1.0247 | 1.4123 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.7005 | 0.6703; 0.7344 | candidate | 15: 0.7646 | 0 | 0 | 0.0974 | 0.1473 | 0.0957 | 1.0311 | 1.4720 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.6765 | 0.6277; 0.7296 | candidate | 13: 0.7508 | 0 | 0 | 0.1099 | 0.1791 | 0.1062 | 1.0148 | 1.5002 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.6756 | 0.6474; 0.7048 | candidate | 1: 0.7688 | 0 | 0 | 1.1272 | 1.6632 | 1.1138 | 1.0084 | 1.4927 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.7579 | 0.7094; 0.8031 | candidate | 7: 0.8614 | 0 | 0 | 0.1907 | 0.2285 | 0.1898 | 1.0060 | 1.3274 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.7009 | 0.6633; 0.7338 | candidate | 19: 0.7667 | 0 | 0 | 0.2099 | 0.2839 | 0.2078 | 1.0087 | 1.4392 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.8877 | 0.8620; 0.9116 | candidate | 11: 0.9429 | 0 | 0 | 1.1321 | 1.2008 | 1.1080 | 1.0178 | 1.1465 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.9637 | 0.9560; 0.9707 | candidate | 3: 0.9760 | 0 | 0 | 0.1907 | 0.1961 | 0.1893 | 1.0079 | 1.0459 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.9298 | 0.9014; 0.9539 | candidate | 9: 0.9900 | 0 | 0 | 0.2113 | 0.2208 | 0.2084 | 1.0174 | 1.0942 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.5882 | 0.5420; 0.6430 | candidate | 3: 0.7705 | 0 | 0 | 0.6054 | 1.1188 | 0.5768 | 1.0345 | 1.7589 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.6704 | 0.6381; 0.7046 | candidate | 11: 0.7747 | 0 | 0 | 0.0990 | 0.1595 | 0.0971 | 1.0154 | 1.5145 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6482 | 0.6093; 0.6941 | candidate | 3: 0.7858 | 0 | 0 | 0.1113 | 0.1814 | 0.1081 | 0.9730 | 1.5011 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.6835 | 0.6559; 0.7117 | candidate | 11: 0.7795 | 0 | 0 | 1.1308 | 1.6651 | 1.1179 | 1.0115 | 1.4800 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.7268 | 0.6859; 0.7668 | candidate | 19: 0.8413 | 0 | 0 | 0.1909 | 0.2322 | 0.1900 | 1.0071 | 1.3857 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.6796 | 0.6427; 0.7135 | candidate | 25: 0.7557 | 0 | 0 | 0.2100 | 0.2878 | 0.2080 | 1.0082 | 1.4835 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.8830 | 0.8496; 0.9158 | candidate | 29: 0.9942 | 0 | 0 | 1.1315 | 1.1975 | 1.1081 | 1.0190 | 1.1539 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.9545 | 0.9382; 0.9671 | candidate | 15: 0.9831 | 0 | 0 | 0.1908 | 0.1957 | 0.1894 | 1.0096 | 1.0578 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.9455 | 0.9298; 0.9602 | candidate | 11: 0.9816 | 0 | 0 | 0.2107 | 0.2194 | 0.2071 | 1.0102 | 1.0685 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.5984 | 0.5607; 0.6385 | candidate | 27: 0.6955 | 0 | 0 | 0.6024 | 1.0886 | 0.5721 | 1.0042 | 1.6782 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.6584 | 0.6368; 0.6823 | candidate | 25: 0.7116 | 0 | 0 | 0.0979 | 0.1589 | 0.0980 | 0.9521 | 1.4460 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6545 | 0.6142; 0.7005 | candidate | 7: 0.7795 | 0 | 0 | 0.1110 | 0.1856 | 0.1062 | 0.9965 | 1.5225 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.7787 | 0.7435; 0.8135 | candidate | 1: 0.8966 | 0 | 0 | 29.4993 | 35.4106 | 42.8786 | 0.6885 | 0.8842 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.8475 | 0.7934; 0.8964 | candidate | 27: 0.9440 | 0 | 0 | 59.3649 | 64.6886 | 79.2375 | 0.7468 | 0.8811 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.5422 | 0.5252; 0.5593 | candidate | 25: 0.5933 | 0 | 0 | 37.4252 | 67.4921 | 62.1963 | 0.6009 | 1.1083 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.7180 | 0.6919; 0.7439 | candidate | 11: 0.7866 | 0 | 0 | 45.5561 | 59.3167 | 59.4342 | 0.7656 | 1.0663 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.7674 | 0.7266; 0.8043 | candidate | 27: 0.8511 | 0 | 0 | 85.4597 | 102.9113 | 100.9414 | 0.8446 | 1.1007 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.5850 | 0.5727; 0.5975 | candidate | 31: 0.6186 | 0 | 0 | 45.4062 | 77.9396 | 66.7478 | 0.6775 | 1.1581 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 1.0006 | 0.9964; 1.0049 | candidate | 5: 1.0155 | 8 | 0 | 8.8333 | 8.8246 | 8.8355 | 1.0006 | 0.9999 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 0.9982 | 0.9905; 1.0031 | candidate | 29: 1.0068 | 9 | 0 | 22.1310 | 22.1399 | 22.1329 | 0.9983 | 1.0001 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 0.9970 | 0.9703; 1.0176 | candidate | 3: 1.0096 | 8 | 0 | 11.4639 | 11.4430 | 11.4777 | 0.9978 | 1.0008 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 0.9992 | 0.9870; 1.0123 | candidate | 9: 1.0481 | 7 | 1 | 11.7210 | 11.7300 | 11.7256 | 1.0015 | 1.0023 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 1.0019 | 0.9949; 1.0086 | candidate | 3: 1.0288 | 9 | 0 | 26.3283 | 26.2017 | 26.3200 | 0.9996 | 0.9978 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 0.9954 | 0.9772; 1.0058 | candidate | 27: 1.0149 | 11 | 0 | 14.4600 | 14.4472 | 14.4195 | 1.0032 | 1.0078 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.8988 | 0.8347; 0.9583 | candidate | 7: 1.0493 | 2 | 2 | 55.5314 | 55.7361 | 226.3777 | 0.2405 | 0.2676 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.6659 | 0.6394; 0.6937 | candidate | 5: 0.7387 | 0 | 0 | 34.8863 | 52.8938 | 201.8684 | 0.1757 | 0.2639 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.8307 | 0.7809; 0.8784 | candidate | 13: 0.9467 | 0 | 0 | 90.5458 | 100.0424 | 301.0986 | 0.3025 | 0.3641 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.6246 | 0.6113; 0.6375 | candidate | 19: 0.6732 | 0 | 0 | 47.9586 | 76.1963 | 236.1078 | 0.2028 | 0.3247 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- `xmalloc:queue:mixed:2` seed 3: exp(L_s)=1.0288 [1.0121; 1.0457] — per-seed CI lower > 1
- `xmalloc:queue:mixed:4` seed 21: exp(L_s)=1.0083 [1.0025; 1.0141] — per-seed CI lower > 1
- `xmalloc:remote:fixed64:2` seed 7: exp(L_s)=1.0493 [1.0132; 1.0868] — per-seed CI lower > 1
- `xmalloc:remote:fixed64:2` seed 31: exp(L_s)=1.0314 [1.0100; 1.0531] — per-seed CI lower > 1

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
