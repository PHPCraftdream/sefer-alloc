# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: AMD (from machine.txt cpu `AMD EPYC 9V45 96-Core Processor (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `d078c499fc2a682049df0978896e9b7f91776a2a`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux, binary sha256 `9cf987ed6435486723dfbd0b5edbe7a46aef343a90710cbcda359561ed4ae132`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.7104 | 0.6604; 0.7608 | candidate | 25: 0.8542 | 0 | 0 | 0.7150 | 0.9292 | 0.7079 | 1.0067 | 1.4171 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.9113 | 0.8823; 0.9380 | candidate | 13: 0.9744 | 0 | 0 | 0.1690 | 0.1757 | 0.1688 | 1.0002 | 1.0975 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.8661 | 0.8350; 0.8969 | candidate | 19: 0.9468 | 0 | 0 | 0.1836 | 0.1996 | 0.1826 | 1.0016 | 1.1564 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.9152 | 0.8765; 0.9494 | candidate | 27: 1.0014 | 1 | 0 | 0.6954 | 0.7232 | 0.6847 | 1.0144 | 1.1084 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.9771 | 0.9633; 0.9878 | candidate | 19: 0.9954 | 0 | 0 | 0.1589 | 0.1599 | 0.1581 | 1.0054 | 1.0289 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.9589 | 0.9361; 0.9760 | candidate | 29: 0.9919 | 0 | 0 | 0.1710 | 0.1752 | 0.1672 | 1.0201 | 1.0638 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.6733 | 0.6101; 0.7375 | candidate | 13: 0.8713 | 0 | 0 | 0.3748 | 0.5179 | 0.3544 | 1.0336 | 1.5351 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.7189 | 0.6947; 0.7446 | candidate | 3: 0.7987 | 0 | 0 | 0.0811 | 0.1147 | 0.0798 | 1.0177 | 1.4157 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.7214 | 0.6736; 0.7689 | candidate | 1: 0.8338 | 0 | 0 | 0.0884 | 0.1202 | 0.0856 | 1.0297 | 1.4273 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.7032 | 0.6565; 0.7507 | candidate | 31: 0.8505 | 0 | 0 | 0.7224 | 0.9753 | 0.7148 | 1.0166 | 1.4457 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.9000 | 0.8731; 0.9269 | candidate | 9: 0.9635 | 0 | 0 | 0.1702 | 0.1802 | 0.1694 | 1.0020 | 1.1134 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.8373 | 0.8053; 0.8701 | candidate | 13: 0.9306 | 0 | 0 | 0.1853 | 0.2188 | 0.1845 | 1.0062 | 1.2016 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.8945 | 0.8464; 0.9426 | candidate | 11: 1.0725 | 1 | 1 | 0.7156 | 0.7470 | 0.7022 | 1.0235 | 1.1442 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.9808 | 0.9644; 0.9933 | candidate | 27: 1.0034 | 3 | 0 | 0.1652 | 0.1659 | 0.1643 | 1.0079 | 1.0277 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.9619 | 0.9372; 0.9814 | candidate | 13: 0.9973 | 0 | 0 | 0.1747 | 0.1777 | 0.1715 | 1.0181 | 1.0584 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.7116 | 0.6451; 0.7830 | candidate | 21: 0.8956 | 0 | 0 | 0.3873 | 0.4943 | 0.3672 | 1.0425 | 1.4649 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.7120 | 0.6857; 0.7394 | candidate | 23: 0.7738 | 0 | 0 | 0.0837 | 0.1149 | 0.0825 | 1.0111 | 1.4201 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.7030 | 0.6543; 0.7517 | candidate | 11: 0.8366 | 0 | 0 | 0.0921 | 0.1221 | 0.0892 | 1.0274 | 1.4615 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.6527 | 0.6262; 0.6856 | candidate | 3: 0.8089 | 0 | 0 | 0.7253 | 1.1268 | 0.7137 | 1.0140 | 1.5535 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.8641 | 0.8415; 0.8869 | candidate | 13: 0.9312 | 0 | 0 | 0.1705 | 0.1886 | 0.1696 | 1.0065 | 1.1648 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.8490 | 0.8361; 0.8620 | candidate | 21: 0.8738 | 0 | 0 | 0.1860 | 0.2178 | 0.1844 | 1.0032 | 1.1817 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.8672 | 0.8291; 0.9030 | candidate | 15: 0.9541 | 0 | 0 | 0.7338 | 0.7887 | 0.7153 | 1.0272 | 1.1846 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.9587 | 0.9479; 0.9678 | candidate | 3: 0.9844 | 0 | 0 | 0.1677 | 0.1735 | 0.1664 | 1.0078 | 1.0512 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.9362 | 0.9205; 0.9494 | candidate | 3: 0.9665 | 0 | 0 | 0.1796 | 0.1888 | 0.1757 | 1.0203 | 1.0899 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.5208 | 0.4787; 0.5680 | candidate | 31: 0.6304 | 0 | 0 | 0.3997 | 0.8704 | 0.3717 | 1.0500 | 2.0160 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.7445 | 0.7217; 0.7677 | candidate | 3: 0.8168 | 0 | 0 | 0.0856 | 0.1137 | 0.0841 | 0.9940 | 1.3351 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6321 | 0.6027; 0.6621 | candidate | 15: 0.7316 | 0 | 0 | 0.0941 | 0.1464 | 0.0898 | 1.0481 | 1.6583 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.6245 | 0.6030; 0.6469 | candidate | 23: 0.7117 | 0 | 0 | 0.6940 | 1.1043 | 0.6852 | 1.0117 | 1.6201 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.8826 | 0.8414; 0.9307 | candidate | 25: 1.0812 | 2 | 2 | 0.1630 | 0.2026 | 0.1626 | 0.9593 | 1.0869 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.8274 | 0.8118; 0.8409 | candidate | 11: 0.8649 | 0 | 0 | 0.1772 | 0.2122 | 0.1759 | 1.0085 | 1.2188 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.8356 | 0.7901; 0.8773 | candidate | 3: 0.9512 | 0 | 0 | 0.7311 | 0.7914 | 0.7116 | 1.0214 | 1.2224 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.9659 | 0.9554; 0.9745 | candidate | 3: 0.9829 | 0 | 0 | 0.1662 | 0.1711 | 0.1646 | 1.0069 | 1.0424 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.9333 | 0.9158; 0.9487 | candidate | 29: 0.9734 | 0 | 0 | 0.1807 | 0.1892 | 0.1772 | 1.0239 | 1.0970 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.6206 | 0.5621; 0.6848 | candidate | 29: 0.8549 | 0 | 0 | 0.3934 | 0.5809 | 0.3672 | 1.0768 | 1.7349 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.7527 | 0.7325; 0.7731 | candidate | 5: 0.8191 | 0 | 0 | 0.0854 | 0.1152 | 0.0838 | 1.0156 | 1.3493 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6465 | 0.6062; 0.6927 | candidate | 15: 0.8475 | 0 | 0 | 0.0934 | 0.1543 | 0.0896 | 1.0546 | 1.6312 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.8305 | 0.8020; 0.8591 | candidate | 27: 0.8927 | 0 | 0 | 23.5982 | 27.9650 | 44.5447 | 0.5315 | 0.6400 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.8012 | 0.7088; 0.8957 | candidate | 3: 1.0939 | 1 | 1 | 44.2335 | 48.7990 | 69.8587 | 0.6412 | 0.8003 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.6471 | 0.6133; 0.6812 | candidate | 5: 0.7393 | 0 | 0 | 25.4201 | 38.9744 | 42.6330 | 0.5945 | 0.9187 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.7107 | 0.6881; 0.7311 | candidate | 7: 0.7554 | 0 | 0 | 33.1433 | 44.9176 | 47.4404 | 0.6981 | 0.9823 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.7475 | 0.6992; 0.7921 | candidate | 15: 0.8710 | 0 | 0 | 67.8232 | 88.8905 | 85.4741 | 0.8065 | 1.0789 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.5596 | 0.5396; 0.5791 | candidate | 15: 0.6033 | 0 | 0 | 33.4094 | 59.7694 | 51.2278 | 0.6524 | 1.1658 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 1.0017 | 0.9975; 1.0074 | candidate | 7: 1.0241 | 8 | 0 | 6.9739 | 6.9743 | 6.9732 | 0.9996 | 0.9979 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 1.0061 | 0.9932; 1.0288 | candidate | 7: 1.1064 | 10 | 1 | 14.5787 | 14.6289 | 14.6122 | 1.0070 | 1.0008 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 1.0122 | 0.9885; 1.0431 | candidate | 31: 1.1125 | 9 | 4 | 7.9923 | 8.0243 | 8.0049 | 1.0222 | 1.0099 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 0.9996 | 0.9974; 1.0018 | candidate | 17: 1.0032 | 7 | 0 | 8.9431 | 8.9381 | 8.9536 | 0.9983 | 0.9987 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 1.0009 | 0.9167; 1.0927 | candidate | 1: 1.2428 | 7 | 6 | 19.6136 | 19.7239 | 19.5899 | 0.9898 | 0.9889 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 0.9965 | 0.9789; 1.0053 | candidate | 5: 1.0118 | 11 | 0 | 9.7576 | 9.7281 | 9.7374 | 0.9829 | 0.9863 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.8404 | 0.7845; 0.8926 | candidate | 29: 0.9698 | 0 | 0 | 38.3387 | 40.8625 | 181.2516 | 0.2123 | 0.2526 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.6080 | 0.5756; 0.6406 | candidate | 3: 0.6768 | 0 | 0 | 23.2157 | 37.6120 | 145.2768 | 0.1632 | 0.2684 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.8947 | 0.8452; 0.9423 | candidate | 17: 1.0110 | 2 | 0 | 71.9806 | 74.7188 | 242.4433 | 0.2939 | 0.3284 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.6040 | 0.5455; 0.6735 | candidate | 3: 1.0662 | 1 | 1 | 40.2882 | 76.2447 | 189.1658 | 0.2413 | 0.3995 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- `xmalloc:queue:fixed64:1` seed 31: exp(L_s)=1.0095 [1.0006; 1.0186] — per-seed CI lower > 1
- `xmalloc:queue:mixed:4` seed 11: exp(L_s)=1.0110 [1.0027; 1.0194] — per-seed CI lower > 1
- `xmalloc:queue:mixed:4` seed 19: exp(L_s)=1.0050 [1.0004; 1.0096] — per-seed CI lower > 1

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
