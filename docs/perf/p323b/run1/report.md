# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: AMD (from machine.txt cpu `AMD EPYC 7763 64-Core Processor (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `d078c499fc2a682049df0978896e9b7f91776a2a`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux, binary sha256 `76a769b6003b9763e404223e84d8446d6f906bec31c56dd00a25f421dd4fe8c7`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.6600 | 0.6203; 0.7034 | candidate | 29: 0.7822 | 0 | 0 | 0.9722 | 1.4416 | 0.9925 | 0.9497 | 1.4389 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.7473 | 0.6965; 0.7987 | candidate | 17: 0.9034 | 0 | 0 | 0.2184 | 0.2599 | 0.2177 | 1.0052 | 1.3450 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.7098 | 0.6576; 0.7623 | candidate | 31: 0.8574 | 0 | 0 | 0.2430 | 0.2988 | 0.2403 | 0.9977 | 1.4057 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.9267 | 0.8869; 0.9589 | candidate | 23: 1.0047 | 2 | 0 | 1.0776 | 1.0947 | 1.0680 | 0.9942 | 1.0729 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.9726 | 0.9575; 0.9857 | candidate | 15: 1.0042 | 2 | 0 | 0.2315 | 0.2343 | 0.2301 | 1.0061 | 1.0345 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.9516 | 0.9273; 0.9726 | candidate | 19: 1.0006 | 1 | 0 | 0.2418 | 0.2471 | 0.2405 | 1.0053 | 1.0565 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.7591 | 0.6974; 0.8227 | candidate | 25: 0.8958 | 0 | 0 | 0.5851 | 0.7773 | 0.5529 | 1.0363 | 1.3652 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.7139 | 0.6873; 0.7434 | candidate | 7: 0.8014 | 0 | 0 | 0.1194 | 0.1702 | 0.1172 | 1.0190 | 1.4273 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.6908 | 0.6456; 0.7397 | candidate | 7: 0.8352 | 0 | 0 | 0.1298 | 0.2077 | 0.1278 | 0.9839 | 1.4241 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.6695 | 0.6255; 0.7136 | candidate | 11: 0.7968 | 0 | 0 | 0.9722 | 1.4251 | 0.9616 | 0.9739 | 1.4548 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.8085 | 0.7618; 0.8504 | candidate | 19: 0.8980 | 0 | 0 | 0.2186 | 0.2523 | 0.2177 | 1.0063 | 1.2447 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.7132 | 0.6567; 0.7733 | candidate | 23: 0.9441 | 0 | 0 | 0.2437 | 0.2987 | 0.2398 | 1.0132 | 1.4207 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.9296 | 0.8937; 0.9602 | candidate | 11: 1.0043 | 1 | 0 | 1.0611 | 1.0924 | 1.0551 | 1.0068 | 1.0831 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.9702 | 0.9579; 0.9823 | candidate | 13: 1.0109 | 2 | 0 | 0.2308 | 0.2342 | 0.2296 | 1.0087 | 1.0397 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.9305 | 0.9047; 0.9528 | candidate | 7: 0.9869 | 0 | 0 | 0.2414 | 0.2513 | 0.2406 | 0.9997 | 1.0744 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.7506 | 0.6845; 0.8215 | candidate | 11: 0.9268 | 0 | 0 | 0.5763 | 0.7370 | 0.5456 | 1.0288 | 1.3707 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.7066 | 0.6823; 0.7312 | candidate | 5: 0.7684 | 0 | 0 | 0.1191 | 0.1692 | 0.1170 | 1.0096 | 1.4288 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.7086 | 0.6729; 0.7472 | candidate | 13: 0.7731 | 0 | 0 | 0.1293 | 0.1982 | 0.1258 | 1.0002 | 1.4116 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.6671 | 0.6220; 0.7187 | candidate | 1: 0.8196 | 0 | 0 | 0.9833 | 1.5329 | 0.9940 | 0.9990 | 1.4976 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.6651 | 0.6150; 0.7184 | candidate | 9: 0.8164 | 0 | 0 | 0.2184 | 0.2910 | 0.2170 | 1.0062 | 1.5129 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.6734 | 0.6294; 0.7170 | candidate | 3: 0.7799 | 0 | 0 | 0.2435 | 0.3307 | 0.2409 | 1.0039 | 1.4907 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.8646 | 0.8345; 0.8948 | candidate | 29: 0.9641 | 0 | 0 | 1.0869 | 1.2018 | 1.0703 | 1.0251 | 1.1856 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.9667 | 0.9550; 0.9764 | candidate | 7: 0.9876 | 0 | 0 | 0.2320 | 0.2376 | 0.2311 | 1.0043 | 1.0389 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.9241 | 0.9059; 0.9412 | candidate | 23: 0.9604 | 0 | 0 | 0.2412 | 0.2548 | 0.2403 | 1.0063 | 1.0889 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.5881 | 0.5495; 0.6329 | candidate | 25: 0.6972 | 0 | 0 | 0.5929 | 1.1326 | 0.5542 | 1.0646 | 1.8101 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.6856 | 0.6578; 0.7158 | candidate | 29: 0.7436 | 0 | 0 | 0.1201 | 0.1891 | 0.1168 | 1.0420 | 1.5199 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6616 | 0.6255; 0.7011 | candidate | 17: 0.7635 | 0 | 0 | 0.1301 | 0.2059 | 0.1241 | 1.0406 | 1.5729 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.6318 | 0.5822; 0.6864 | candidate | 21: 0.8894 | 0 | 0 | 0.9772 | 1.4766 | 0.9619 | 0.9583 | 1.5170 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.6573 | 0.6092; 0.7073 | candidate | 7: 0.8072 | 0 | 0 | 0.2181 | 0.2892 | 0.2167 | 1.0077 | 1.5331 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.6563 | 0.6230; 0.6906 | candidate | 7: 0.7760 | 0 | 0 | 0.2435 | 0.3582 | 0.2402 | 1.0153 | 1.5470 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.8690 | 0.8425; 0.8940 | candidate | 7: 0.9257 | 0 | 0 | 1.0742 | 1.1849 | 1.0564 | 1.0069 | 1.1587 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.9622 | 0.9508; 0.9724 | candidate | 5: 0.9879 | 0 | 0 | 0.2323 | 0.2388 | 0.2306 | 1.0085 | 1.0481 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.9165 | 0.8946; 0.9353 | candidate | 13: 0.9670 | 0 | 0 | 0.2412 | 0.2585 | 0.2405 | 1.0076 | 1.0994 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.6187 | 0.5729; 0.6717 | candidate | 3: 0.7226 | 0 | 0 | 0.5924 | 1.1204 | 0.5520 | 1.0923 | 1.7654 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.6913 | 0.6666; 0.7192 | candidate | 29: 0.7920 | 0 | 0 | 0.1204 | 0.1881 | 0.1185 | 0.9908 | 1.4333 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6613 | 0.6252; 0.7030 | candidate | 15: 0.7726 | 0 | 0 | 0.1298 | 0.2081 | 0.1247 | 1.0181 | 1.5396 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.7351 | 0.7099; 0.7601 | candidate | 5: 0.8093 | 0 | 0 | 37.3942 | 49.8457 | 55.1953 | 0.6760 | 0.9196 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.8603 | 0.8148; 0.9008 | candidate | 1: 0.9272 | 0 | 0 | 77.5593 | 85.1251 | 102.2886 | 0.7587 | 0.8819 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.6091 | 0.5841; 0.6365 | candidate | 27: 0.6819 | 0 | 0 | 37.6906 | 63.5142 | 70.7337 | 0.5424 | 0.8905 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.6839 | 0.6608; 0.7073 | candidate | 19: 0.7624 | 0 | 0 | 54.9197 | 76.4032 | 70.5976 | 0.7775 | 1.1369 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.7163 | 0.6767; 0.7539 | candidate | 29: 0.8055 | 0 | 0 | 104.5272 | 135.2817 | 124.7265 | 0.8361 | 1.1672 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.5959 | 0.5772; 0.6160 | candidate | 5: 0.6645 | 0 | 0 | 51.9291 | 87.7771 | 76.1934 | 0.6868 | 1.1526 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 1.0047 | 0.9857; 1.0275 | candidate | 13: 1.0897 | 7 | 2 | 10.7661 | 10.7637 | 10.7686 | 1.0029 | 0.9982 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 1.0051 | 0.9995; 1.0138 | candidate | 11: 1.0452 | 12 | 1 | 25.8538 | 25.8558 | 25.8944 | 1.0036 | 0.9986 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 0.9951 | 0.9786; 1.0057 | candidate | 25: 1.0296 | 7 | 0 | 12.8304 | 12.8263 | 12.8504 | 0.9919 | 0.9968 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 0.9920 | 0.9790; 1.0006 | candidate | 13: 1.0079 | 7 | 0 | 13.9135 | 13.9185 | 13.9076 | 1.0000 | 1.0081 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 0.9990 | 0.9954; 1.0025 | candidate | 29: 1.0073 | 8 | 0 | 30.5506 | 30.5563 | 30.5875 | 0.9983 | 0.9994 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 1.0007 | 0.9788; 1.0177 | candidate | 1: 1.0679 | 12 | 1 | 15.5327 | 15.4817 | 15.4920 | 0.9929 | 0.9921 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.9347 | 0.8744; 0.9870 | candidate | 3: 1.0154 | 3 | 0 | 70.2763 | 70.8647 | 309.3398 | 0.2267 | 0.2425 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.6197 | 0.5909; 0.6496 | candidate | 29: 0.7080 | 0 | 0 | 36.7506 | 61.0999 | 215.3171 | 0.1759 | 0.2838 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.8737 | 0.8252; 0.9191 | candidate | 21: 0.9798 | 0 | 0 | 111.5129 | 121.2969 | 359.2291 | 0.3104 | 0.3553 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.6129 | 0.5946; 0.6294 | candidate | 23: 0.6546 | 0 | 0 | 54.6112 | 87.5498 | 248.7284 | 0.2182 | 0.3560 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- none

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
