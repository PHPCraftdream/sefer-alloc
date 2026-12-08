# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: AMD (from machine.txt cpu `AMD EPYC 7763 64-Core Processor (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `d078c499fc2a682049df0978896e9b7f91776a2a`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux, binary sha256 `bd563de4440e1b3f736678d9c7d7bad461bcc8f514db853aa4bffc9303bc8a32`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.6712 | 0.6241; 0.7241 | candidate | 3: 0.8277 | 0 | 0 | 0.9722 | 1.4262 | 0.9939 | 0.9651 | 1.4379 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.7367 | 0.6699; 0.8018 | candidate | 19: 0.9029 | 0 | 0 | 0.2185 | 0.2589 | 0.2177 | 1.0089 | 1.3695 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.7301 | 0.6862; 0.7763 | candidate | 21: 0.8085 | 0 | 0 | 0.2423 | 0.3011 | 0.2408 | 1.0050 | 1.3765 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.9268 | 0.8864; 0.9677 | candidate | 17: 1.0375 | 1 | 1 | 1.0776 | 1.1172 | 1.0687 | 1.0176 | 1.0979 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.9740 | 0.9639; 0.9831 | candidate | 27: 1.0015 | 1 | 0 | 0.2314 | 0.2343 | 0.2308 | 1.0023 | 1.0291 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.9516 | 0.9253; 0.9727 | candidate | 5: 0.9967 | 0 | 0 | 0.2401 | 0.2461 | 0.2391 | 1.0077 | 1.0589 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.7815 | 0.7088; 0.8588 | candidate | 27: 1.0283 | 1 | 0 | 0.5855 | 0.6906 | 0.5532 | 1.0434 | 1.3351 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.7120 | 0.6780; 0.7488 | candidate | 29: 0.8198 | 0 | 0 | 0.1196 | 0.1769 | 0.1174 | 1.0162 | 1.4272 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.6909 | 0.6396; 0.7498 | candidate | 9: 0.8285 | 0 | 0 | 0.1283 | 0.2021 | 0.1244 | 1.0364 | 1.5001 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.6670 | 0.6175; 0.7222 | candidate | 9: 0.8550 | 0 | 0 | 0.9726 | 1.4241 | 0.9603 | 0.9939 | 1.4902 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.7147 | 0.6630; 0.7672 | candidate | 1: 0.8553 | 0 | 0 | 0.2177 | 0.2604 | 0.2170 | 1.0034 | 1.4040 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.6879 | 0.6287; 0.7500 | candidate | 11: 0.9009 | 0 | 0 | 0.2418 | 0.3020 | 0.2410 | 0.9983 | 1.4512 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.9399 | 0.9121; 0.9699 | candidate | 13: 1.0337 | 1 | 1 | 1.0610 | 1.1015 | 1.0557 | 1.0071 | 1.0715 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.9728 | 0.9579; 0.9849 | candidate | 1: 1.0064 | 1 | 0 | 0.2316 | 0.2351 | 0.2299 | 1.0096 | 1.0379 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.9553 | 0.9352; 0.9739 | candidate | 5: 1.0131 | 1 | 0 | 0.2397 | 0.2455 | 0.2394 | 1.0099 | 1.0572 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.7422 | 0.6633; 0.8265 | candidate | 25: 0.9893 | 0 | 0 | 0.5785 | 0.7850 | 0.5469 | 1.0422 | 1.4041 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.6888 | 0.6631; 0.7157 | candidate | 11: 0.7797 | 0 | 0 | 0.1191 | 0.1766 | 0.1164 | 1.0243 | 1.4871 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.7310 | 0.6847; 0.7821 | candidate | 5: 0.9108 | 0 | 0 | 0.1294 | 0.1962 | 0.1250 | 1.0273 | 1.4054 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.6198 | 0.5778; 0.6647 | candidate | 19: 0.7584 | 0 | 0 | 0.9764 | 1.5775 | 0.9926 | 0.9845 | 1.5883 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.6716 | 0.6146; 0.7304 | candidate | 7: 0.8300 | 0 | 0 | 0.2183 | 0.3100 | 0.2172 | 1.0110 | 1.5054 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.6644 | 0.6257; 0.7021 | candidate | 1: 0.7908 | 0 | 0 | 0.2424 | 0.3418 | 0.2405 | 1.0103 | 1.5206 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.8754 | 0.8389; 0.9080 | candidate | 13: 0.9452 | 0 | 0 | 1.0868 | 1.1907 | 1.0722 | 1.0206 | 1.1658 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.9668 | 0.9506; 0.9778 | candidate | 1: 0.9879 | 0 | 0 | 0.2322 | 0.2378 | 0.2306 | 1.0072 | 1.0418 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.9309 | 0.9073; 0.9490 | candidate | 19: 0.9679 | 0 | 0 | 0.2412 | 0.2545 | 0.2406 | 1.0078 | 1.0826 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.6344 | 0.5767; 0.7021 | candidate | 7: 0.8248 | 0 | 0 | 0.5935 | 1.0557 | 0.5550 | 1.0301 | 1.6238 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.6831 | 0.6601; 0.7088 | candidate | 5: 0.7651 | 0 | 0 | 0.1201 | 0.1863 | 0.1178 | 1.0128 | 1.4827 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6318 | 0.6007; 0.6664 | candidate | 25: 0.7406 | 0 | 0 | 0.1299 | 0.2133 | 0.1249 | 0.9956 | 1.5757 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.6214 | 0.5756; 0.6736 | candidate | 17: 0.8135 | 0 | 0 | 0.9894 | 1.7501 | 0.9709 | 0.9850 | 1.5852 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.7265 | 0.6851; 0.7666 | candidate | 13: 0.8239 | 0 | 0 | 0.2179 | 0.2764 | 0.2169 | 1.0094 | 1.3894 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.6778 | 0.6388; 0.7167 | candidate | 1: 0.7828 | 0 | 0 | 0.2426 | 0.3450 | 0.2403 | 1.0096 | 1.4894 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.8466 | 0.8086; 0.8801 | candidate | 15: 0.9182 | 0 | 0 | 1.0706 | 1.1837 | 1.0567 | 1.0072 | 1.1897 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.9630 | 0.9435; 0.9773 | candidate | 5: 0.9931 | 0 | 0 | 0.2330 | 0.2387 | 0.2308 | 1.0122 | 1.0510 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.9351 | 0.9197; 0.9524 | candidate | 7: 0.9924 | 0 | 0 | 0.2413 | 0.2574 | 0.2395 | 1.0172 | 1.0878 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.5997 | 0.5616; 0.6399 | candidate | 7: 0.6801 | 0 | 0 | 0.5871 | 1.0713 | 0.5474 | 1.0499 | 1.7507 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.6850 | 0.6575; 0.7156 | candidate | 13: 0.7771 | 0 | 0 | 0.1203 | 0.1846 | 0.1174 | 0.9931 | 1.4498 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6364 | 0.6006; 0.6744 | candidate | 17: 0.6995 | 0 | 0 | 0.1288 | 0.2176 | 0.1250 | 1.0261 | 1.6124 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.7321 | 0.7064; 0.7586 | candidate | 31: 0.8079 | 0 | 0 | 37.1185 | 49.4366 | 54.4780 | 0.6818 | 0.9312 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.7999 | 0.7365; 0.8590 | candidate | 3: 0.9623 | 0 | 0 | 77.0100 | 87.3366 | 102.7063 | 0.7488 | 0.9362 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.6268 | 0.5967; 0.6582 | candidate | 25: 0.7204 | 0 | 0 | 37.6842 | 61.5153 | 70.6447 | 0.5444 | 0.8686 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.6949 | 0.6699; 0.7197 | candidate | 1: 0.7583 | 0 | 0 | 54.5921 | 75.1774 | 70.3386 | 0.7749 | 1.1151 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.7215 | 0.6893; 0.7515 | candidate | 25: 0.7920 | 0 | 0 | 105.0988 | 136.6332 | 125.2593 | 0.8370 | 1.1600 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.6082 | 0.5852; 0.6324 | candidate | 27: 0.6805 | 0 | 0 | 51.9415 | 86.0686 | 76.0376 | 0.6922 | 1.1381 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 0.9940 | 0.9813; 1.0025 | candidate | 1: 1.0070 | 7 | 0 | 10.7424 | 10.7628 | 10.7508 | 0.9986 | 1.0047 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 0.9979 | 0.9916; 1.0024 | candidate | 19: 1.0071 | 7 | 0 | 25.6275 | 25.6880 | 25.6135 | 1.0017 | 1.0038 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 0.9952 | 0.9843; 1.0026 | candidate | 7: 1.0106 | 7 | 0 | 12.8741 | 12.8487 | 12.8587 | 0.9950 | 0.9998 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 1.0008 | 0.9982; 1.0047 | candidate | 1: 1.0190 | 8 | 0 | 13.8871 | 13.8854 | 13.8793 | 1.0000 | 0.9992 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 1.0130 | 0.9967; 1.0487 | candidate | 7: 1.2299 | 8 | 1 | 30.5248 | 30.5104 | 30.5658 | 1.0108 | 0.9979 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 0.9956 | 0.9819; 1.0019 | candidate | 25: 1.0057 | 7 | 0 | 15.4456 | 15.4637 | 15.4430 | 0.9912 | 0.9956 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.9367 | 0.8868; 0.9799 | candidate | 7: 1.0241 | 4 | 0 | 69.4279 | 69.7089 | 306.1523 | 0.2259 | 0.2412 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.6416 | 0.6087; 0.6765 | candidate | 9: 0.7143 | 0 | 0 | 36.5151 | 59.4729 | 219.3704 | 0.1760 | 0.2743 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.8697 | 0.8325; 0.9048 | candidate | 1: 0.9432 | 0 | 0 | 111.6563 | 122.2513 | 356.3252 | 0.3131 | 0.3601 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.6188 | 0.6046; 0.6333 | candidate | 11: 0.6596 | 0 | 0 | 54.5093 | 87.5683 | 253.7765 | 0.2157 | 0.3485 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- `xmalloc:queue:fixed64:4` seed 11: exp(L_s)=1.0084 [1.0006; 1.0163] — per-seed CI lower > 1

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
