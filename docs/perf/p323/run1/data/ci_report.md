# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: AMD (from machine.txt cpu `AMD EPYC 7763 64-Core Processor (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `e5e6933d61bc596d13c6814d27e33f5e0b753355`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux, binary sha256 `572d71d22c1c4a229d6b23d32812a6b2b07800046ef3f8f4326b120a7b0ac6a4`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.6228 | 0.5700; 0.6781 | candidate | 27: 0.8051 | 0 | 0 | 0.9916 | 1.5079 | 0.9831 | 1.0090 | 1.6202 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.7595 | 0.7106; 0.8094 | candidate | 5: 0.8892 | 0 | 0 | 0.2195 | 0.2511 | 0.2183 | 1.0040 | 1.3219 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.6955 | 0.6488; 0.7419 | candidate | 15: 0.8126 | 0 | 0 | 0.2423 | 0.3087 | 0.2402 | 1.0117 | 1.4547 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.8626 | 0.8200; 0.9076 | candidate | 5: 0.9869 | 0 | 0 | 1.1542 | 1.3136 | 1.1297 | 1.0161 | 1.1780 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.9219 | 0.8993; 0.9425 | candidate | 29: 0.9643 | 0 | 0 | 0.2184 | 0.2325 | 0.2169 | 1.0071 | 1.0924 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.8770 | 0.8445; 0.9082 | candidate | 3: 0.9788 | 0 | 0 | 0.2420 | 0.2687 | 0.2387 | 1.0156 | 1.1580 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.5983 | 0.5547; 0.6514 | candidate | 13: 0.7562 | 0 | 0 | 0.6313 | 1.2011 | 0.6039 | 0.9924 | 1.6587 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.6695 | 0.6361; 0.7060 | candidate | 13: 0.7737 | 0 | 0 | 0.1130 | 0.1848 | 0.1177 | 0.9989 | 1.4922 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.6220 | 0.5787; 0.6708 | candidate | 7: 0.7461 | 0 | 0 | 0.1303 | 0.2304 | 0.1257 | 1.0321 | 1.6593 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.6332 | 0.5999; 0.6683 | candidate | 29: 0.7063 | 0 | 0 | 0.9970 | 1.5334 | 1.0097 | 0.9822 | 1.5513 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.7443 | 0.7001; 0.7898 | candidate | 17: 0.8790 | 0 | 0 | 0.2192 | 0.2589 | 0.2185 | 1.0014 | 1.3454 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.6485 | 0.6016; 0.6975 | candidate | 27: 0.7571 | 0 | 0 | 0.2414 | 0.3451 | 0.2397 | 1.0103 | 1.5578 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.8550 | 0.8072; 0.9039 | candidate | 3: 0.9977 | 0 | 0 | 1.1524 | 1.3049 | 1.1335 | 1.0229 | 1.1963 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.9236 | 0.8976; 0.9473 | candidate | 7: 0.9911 | 0 | 0 | 0.2188 | 0.2327 | 0.2169 | 1.0104 | 1.0940 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.8768 | 0.8429; 0.9091 | candidate | 3: 0.9777 | 0 | 0 | 0.2416 | 0.2718 | 0.2384 | 1.0112 | 1.1533 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.5882 | 0.5446; 0.6370 | candidate | 29: 0.7206 | 0 | 0 | 0.6303 | 1.2085 | 0.6094 | 1.0059 | 1.7101 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.6494 | 0.6217; 0.6798 | candidate | 7: 0.7207 | 0 | 0 | 0.1127 | 0.1819 | 0.1108 | 1.0154 | 1.5637 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.6216 | 0.5757; 0.6767 | candidate | 1: 0.8359 | 0 | 0 | 0.1296 | 0.2301 | 0.1256 | 1.0198 | 1.6405 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.5562 | 0.5217; 0.5959 | candidate | 1: 0.6819 | 0 | 0 | 0.9950 | 1.9103 | 0.9831 | 0.9907 | 1.7813 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.7091 | 0.6669; 0.7532 | candidate | 13: 0.8237 | 0 | 0 | 0.2192 | 0.2766 | 0.2180 | 1.0072 | 1.4203 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.6534 | 0.6185; 0.6958 | candidate | 13: 0.8256 | 0 | 0 | 0.2434 | 0.3969 | 0.2413 | 1.0165 | 1.5557 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.8968 | 0.8635; 0.9346 | candidate | 5: 1.0560 | 1 | 1 | 1.1625 | 1.2680 | 1.1303 | 1.0365 | 1.1558 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.9548 | 0.9395; 0.9666 | candidate | 21: 0.9763 | 0 | 0 | 0.2192 | 0.2254 | 0.2170 | 1.0106 | 1.0584 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.9188 | 0.8994; 0.9370 | candidate | 27: 0.9598 | 0 | 0 | 0.2433 | 0.2602 | 0.2392 | 1.0128 | 1.1023 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.6684 | 0.6133; 0.7319 | candidate | 23: 0.9314 | 0 | 0 | 0.6429 | 1.1947 | 0.6122 | 0.9971 | 1.4917 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.7154 | 0.6793; 0.7558 | candidate | 27: 0.8209 | 0 | 0 | 0.1140 | 0.1787 | 0.1111 | 1.0145 | 1.4181 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6919 | 0.6533; 0.7340 | candidate | 11: 0.7859 | 0 | 0 | 0.1316 | 0.2094 | 0.1261 | 1.0146 | 1.4664 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.6025 | 0.5610; 0.6462 | candidate | 19: 0.7722 | 0 | 0 | 1.0047 | 1.6650 | 0.9858 | 0.9983 | 1.6570 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.7014 | 0.6664; 0.7360 | candidate | 27: 0.7737 | 0 | 0 | 0.2192 | 0.2781 | 0.2181 | 1.0073 | 1.4361 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.6558 | 0.6308; 0.6803 | candidate | 3: 0.7424 | 0 | 0 | 0.2424 | 0.3568 | 0.2400 | 1.0065 | 1.5349 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.8954 | 0.8662; 0.9201 | candidate | 13: 0.9374 | 0 | 0 | 1.1582 | 1.2658 | 1.1292 | 1.0218 | 1.1411 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.9555 | 0.9340; 0.9709 | candidate | 5: 0.9820 | 0 | 0 | 0.2189 | 0.2250 | 0.2169 | 1.0074 | 1.0544 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.9350 | 0.9119; 0.9550 | candidate | 7: 0.9722 | 0 | 0 | 0.2426 | 0.2559 | 0.2388 | 1.0168 | 1.0875 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.6880 | 0.6243; 0.7633 | candidate | 31: 0.9605 | 0 | 0 | 0.6419 | 1.2242 | 0.6183 | 1.0366 | 1.5068 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.7123 | 0.6806; 0.7476 | candidate | 9: 0.7895 | 0 | 0 | 0.1140 | 0.1774 | 0.1111 | 1.0117 | 1.4204 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6758 | 0.6362; 0.7231 | candidate | 7: 0.8046 | 0 | 0 | 0.1313 | 0.2152 | 0.1254 | 1.0429 | 1.5432 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.7107 | 0.6796; 0.7424 | candidate | 9: 0.7909 | 0 | 0 | 44.8468 | 60.3845 | 66.0795 | 0.6787 | 0.9549 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.8705 | 0.8228; 0.9130 | candidate | 31: 0.9781 | 0 | 0 | 80.4745 | 87.2507 | 103.0292 | 0.7801 | 0.8961 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.5946 | 0.5740; 0.6148 | candidate | 1: 0.6416 | 0 | 0 | 38.6549 | 65.6433 | 70.6761 | 0.5414 | 0.9104 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.6835 | 0.6554; 0.7117 | candidate | 17: 0.7732 | 0 | 0 | 65.9835 | 90.6900 | 83.0071 | 0.7998 | 1.1701 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.7657 | 0.7343; 0.7950 | candidate | 29: 0.8420 | 0 | 0 | 105.4875 | 128.6524 | 124.5608 | 0.8438 | 1.1020 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.5754 | 0.5531; 0.5949 | candidate | 3: 0.6294 | 0 | 0 | 52.4074 | 90.6946 | 76.7082 | 0.6786 | 1.1792 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 1.0024 | 0.9884; 1.0270 | candidate | 11: 1.1035 | 8 | 1 | 11.1980 | 11.2020 | 11.2183 | 0.9935 | 0.9911 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 0.9976 | 0.9919; 1.0025 | candidate | 23: 1.0075 | 6 | 0 | 26.3266 | 26.3237 | 26.3057 | 1.0009 | 1.0033 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 0.9987 | 0.9578; 1.0384 | candidate | 11: 1.1211 | 10 | 5 | 12.9449 | 12.9122 | 12.9157 | 1.0019 | 1.0032 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 0.9944 | 0.9850; 1.0015 | candidate | 13: 1.0159 | 7 | 0 | 14.4698 | 14.4639 | 14.4578 | 1.0004 | 1.0061 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 1.0010 | 0.9967; 1.0052 | candidate | 27: 1.0099 | 10 | 0 | 31.1593 | 31.1351 | 31.1821 | 1.0006 | 0.9996 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 0.9859 | 0.9382; 1.0163 | candidate | 1: 1.0647 | 9 | 2 | 15.6723 | 15.6465 | 15.6500 | 1.0011 | 1.0155 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.9205 | 0.8445; 0.9924 | candidate | 3: 1.0992 | 5 | 4 | 76.5999 | 73.9617 | 306.0526 | 0.2485 | 0.2699 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.6019 | 0.5776; 0.6272 | candidate | 21: 0.6760 | 0 | 0 | 38.2184 | 65.0341 | 217.9654 | 0.1781 | 0.2959 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.8529 | 0.8177; 0.8850 | candidate | 27: 0.9235 | 0 | 0 | 111.5136 | 126.5509 | 339.6673 | 0.3239 | 0.3798 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.6150 | 0.6033; 0.6265 | candidate | 21: 0.6504 | 0 | 0 | 56.0216 | 90.6729 | 251.5194 | 0.2236 | 0.3636 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- `xmalloc:remote:fixed64:2` seed 3: exp(L_s)=1.0992 [1.0500; 1.1508] — per-seed CI lower > 1
- `xmalloc:remote:fixed64:2` seed 7: exp(L_s)=1.0838 [1.0220; 1.1493] — per-seed CI lower > 1

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
