# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: AMD (from machine.txt cpu `AMD EPYC 7763 64-Core Processor (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `d078c499fc2a682049df0978896e9b7f91776a2a`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux, binary sha256 `87d9867510b64fef5f35fab8d88b3e020a720efe847fd58490a972dea38a4113`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.6791 | 0.6261; 0.7350 | candidate | 25: 0.8278 | 0 | 0 | 0.9802 | 1.4563 | 0.9992 | 0.9681 | 1.4256 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.7682 | 0.7178; 0.8194 | candidate | 1: 0.8986 | 0 | 0 | 0.2185 | 0.2515 | 0.2177 | 1.0024 | 1.3049 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.7076 | 0.6545; 0.7639 | candidate | 11: 0.9057 | 0 | 0 | 0.2435 | 0.3024 | 0.2409 | 1.0104 | 1.4279 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.9471 | 0.9100; 0.9827 | candidate | 31: 1.0785 | 2 | 1 | 1.0842 | 1.1107 | 1.0735 | 1.0111 | 1.0675 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.9763 | 0.9625; 0.9878 | candidate | 29: 1.0048 | 2 | 0 | 0.2314 | 0.2332 | 0.2306 | 1.0055 | 1.0299 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.9417 | 0.9177; 0.9625 | candidate | 15: 0.9920 | 0 | 0 | 0.2407 | 0.2495 | 0.2401 | 1.0057 | 1.0680 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.7657 | 0.6903; 0.8457 | candidate | 31: 0.9691 | 0 | 0 | 0.6015 | 0.7814 | 0.5649 | 1.0625 | 1.3877 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.6984 | 0.6696; 0.7302 | candidate | 27: 0.7714 | 0 | 0 | 0.1194 | 0.1785 | 0.1171 | 1.0264 | 1.4695 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.6728 | 0.6169; 0.7392 | candidate | 13: 0.8591 | 0 | 0 | 0.1296 | 0.2170 | 0.1263 | 1.0266 | 1.5259 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.7187 | 0.6719; 0.7686 | candidate | 31: 0.8727 | 0 | 0 | 1.0400 | 1.4290 | 1.0453 | 0.9997 | 1.3910 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.7150 | 0.6598; 0.7729 | candidate | 19: 0.9042 | 0 | 0 | 0.2190 | 0.2608 | 0.2179 | 1.0036 | 1.4037 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.6800 | 0.6278; 0.7351 | candidate | 31: 0.8294 | 0 | 0 | 0.2427 | 0.3097 | 0.2402 | 0.9997 | 1.4702 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.9023 | 0.8621; 0.9385 | candidate | 29: 0.9799 | 0 | 0 | 1.0664 | 1.1276 | 1.0562 | 1.0003 | 1.1086 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.9812 | 0.9695; 0.9920 | candidate | 11: 1.0099 | 4 | 0 | 0.2320 | 0.2336 | 0.2302 | 1.0070 | 1.0263 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.9540 | 0.9244; 0.9775 | candidate | 23: 1.0122 | 1 | 0 | 0.2406 | 0.2451 | 0.2401 | 1.0092 | 1.0579 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.7697 | 0.6973; 0.8480 | candidate | 17: 1.0293 | 1 | 0 | 0.5902 | 0.7307 | 0.5578 | 1.0718 | 1.3926 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.7410 | 0.7072; 0.7790 | candidate | 19: 0.8778 | 0 | 0 | 0.1197 | 0.1786 | 0.1184 | 1.0234 | 1.3811 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.7136 | 0.6745; 0.7570 | candidate | 25: 0.8595 | 0 | 0 | 0.1295 | 0.1940 | 0.1246 | 0.9828 | 1.3773 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.5715 | 0.5376; 0.6147 | candidate | 3: 0.8472 | 0 | 0 | 0.9914 | 1.8387 | 1.0006 | 0.9711 | 1.6990 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.6392 | 0.5952; 0.6869 | candidate | 31: 0.8031 | 0 | 0 | 0.2185 | 0.2970 | 0.2168 | 1.0056 | 1.5733 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.6241 | 0.6000; 0.6475 | candidate | 7: 0.6909 | 0 | 0 | 0.2431 | 0.3682 | 0.2401 | 1.0108 | 1.6195 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.8545 | 0.8200; 0.8914 | candidate | 27: 0.9782 | 0 | 0 | 1.0940 | 1.2425 | 1.0788 | 1.0001 | 1.1704 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.9653 | 0.9569; 0.9732 | candidate | 11: 0.9929 | 0 | 0 | 0.2327 | 0.2381 | 0.2308 | 1.0081 | 1.0444 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.9150 | 0.8898; 0.9351 | candidate | 27: 0.9598 | 0 | 0 | 0.2422 | 0.2577 | 0.2397 | 1.0130 | 1.1071 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.6782 | 0.6251; 0.7355 | candidate | 9: 0.8119 | 0 | 0 | 0.6156 | 1.0486 | 0.5864 | 1.0488 | 1.5463 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.7068 | 0.6708; 0.7474 | candidate | 23: 0.8272 | 0 | 0 | 0.1203 | 0.1857 | 0.1182 | 1.0278 | 1.4541 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6617 | 0.6260; 0.6983 | candidate | 27: 0.7347 | 0 | 0 | 0.1308 | 0.2143 | 0.1246 | 1.0615 | 1.6041 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.6171 | 0.5775; 0.6606 | candidate | 23: 0.7014 | 0 | 0 | 0.9808 | 1.6063 | 0.9677 | 1.0135 | 1.6424 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.6913 | 0.6502; 0.7322 | candidate | 3: 0.8331 | 0 | 0 | 0.2187 | 0.2818 | 0.2175 | 1.0033 | 1.4513 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.6535 | 0.6123; 0.6977 | candidate | 29: 0.8398 | 0 | 0 | 0.2444 | 0.3777 | 0.2409 | 1.0379 | 1.5882 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.8601 | 0.8265; 0.8937 | candidate | 9: 0.9479 | 0 | 0 | 1.0743 | 1.1944 | 1.0556 | 1.0194 | 1.1852 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.9671 | 0.9569; 0.9765 | candidate | 9: 0.9912 | 0 | 0 | 0.2320 | 0.2380 | 0.2308 | 1.0080 | 1.0422 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.9169 | 0.8970; 0.9326 | candidate | 3: 0.9488 | 0 | 0 | 0.2429 | 0.2595 | 0.2405 | 1.0055 | 1.0966 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.5764 | 0.5306; 0.6297 | candidate | 7: 0.7602 | 0 | 0 | 0.5892 | 1.1447 | 0.5522 | 1.0460 | 1.8148 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.6915 | 0.6595; 0.7267 | candidate | 13: 0.7600 | 0 | 0 | 0.1210 | 0.1899 | 0.1185 | 1.0063 | 1.4553 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6449 | 0.6124; 0.6795 | candidate | 5: 0.7217 | 0 | 0 | 0.1304 | 0.2110 | 0.1248 | 1.0009 | 1.5520 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.7385 | 0.7137; 0.7627 | candidate | 21: 0.7971 | 0 | 0 | 37.3423 | 48.7513 | 55.3332 | 0.6743 | 0.9131 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.8617 | 0.8145; 0.9036 | candidate | 11: 0.9541 | 0 | 0 | 77.2803 | 84.4690 | 102.0677 | 0.7590 | 0.8808 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.5934 | 0.5688; 0.6197 | candidate | 19: 0.6999 | 0 | 0 | 37.6497 | 64.9526 | 70.6462 | 0.5447 | 0.9179 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.6855 | 0.6544; 0.7207 | candidate | 1: 0.8307 | 0 | 0 | 55.1662 | 79.3682 | 71.0850 | 0.7817 | 1.1405 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.8166 | 0.7919; 0.8374 | candidate | 27: 0.8634 | 0 | 0 | 105.2854 | 125.5358 | 125.4437 | 0.8413 | 1.0302 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.5864 | 0.5743; 0.5988 | candidate | 3: 0.6112 | 0 | 0 | 52.2228 | 89.7038 | 76.6729 | 0.6815 | 1.1623 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 1.0005 | 0.9939; 1.0069 | candidate | 19: 1.0202 | 11 | 0 | 10.7916 | 10.7726 | 10.7695 | 1.0046 | 1.0042 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 0.9972 | 0.9873; 1.0043 | candidate | 5: 1.0151 | 8 | 0 | 25.9393 | 25.8992 | 25.8836 | 1.0006 | 1.0034 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 1.0033 | 0.9925; 1.0168 | candidate | 31: 1.0549 | 7 | 2 | 12.8869 | 12.8720 | 12.8989 | 0.9940 | 0.9907 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 0.9996 | 0.9978; 1.0016 | candidate | 15: 1.0040 | 7 | 0 | 13.8500 | 13.8650 | 13.8709 | 0.9998 | 1.0002 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 1.0015 | 0.9973; 1.0054 | candidate | 17: 1.0078 | 10 | 0 | 30.4443 | 30.2872 | 30.3359 | 1.0021 | 1.0006 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 1.0011 | 0.9921; 1.0120 | candidate | 3: 1.0477 | 8 | 1 | 15.6004 | 15.6197 | 15.5774 | 0.9954 | 0.9944 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.9351 | 0.8837; 0.9791 | candidate | 25: 1.0293 | 4 | 0 | 70.1705 | 70.4654 | 318.8907 | 0.2199 | 0.2352 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.5798 | 0.5578; 0.6037 | candidate | 15: 0.6634 | 0 | 0 | 36.5345 | 64.1583 | 217.9680 | 0.1709 | 0.2948 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.7894 | 0.7508; 0.8283 | candidate | 31: 0.8739 | 0 | 0 | 111.4822 | 130.3036 | 360.3492 | 0.3080 | 0.3901 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.6053 | 0.5936; 0.6168 | candidate | 3: 0.6294 | 0 | 0 | 54.9563 | 91.4067 | 255.2782 | 0.2154 | 0.3558 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- `xmalloc:queue:fixed64:1` seed 21: exp(L_s)=1.0056 [1.0012; 1.0099] — per-seed CI lower > 1
- `xmalloc:queue:fixed64:2` seed 5: exp(L_s)=1.0151 [1.0003; 1.0302] — per-seed CI lower > 1
- `xmalloc:queue:fixed64:4` seed 11: exp(L_s)=1.0114 [1.0017; 1.0211] — per-seed CI lower > 1
- `xmalloc:queue:fixed64:4` seed 19: exp(L_s)=1.0123 [1.0050; 1.0198] — per-seed CI lower > 1

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
