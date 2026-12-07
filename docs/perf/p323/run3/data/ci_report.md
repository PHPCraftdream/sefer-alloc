# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: AMD (from machine.txt cpu `AMD EPYC 9V45 96-Core Processor (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `e5e6933d61bc596d13c6814d27e33f5e0b753355`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux, binary sha256 `5029541c2f2fb7147e720a09f66ffe4004270cc112e0fc7791285dd0a67cce58`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.6395 | 0.5980; 0.6818 | candidate | 7: 0.7540 | 0 | 0 | 0.6013 | 0.8758 | 0.5999 | 1.0190 | 1.5934 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.8740 | 0.8417; 0.9056 | candidate | 19: 0.9550 | 0 | 0 | 0.1628 | 0.1792 | 0.1622 | 1.0093 | 1.1548 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.8332 | 0.8018; 0.8640 | candidate | 15: 0.9535 | 0 | 0 | 0.1804 | 0.2075 | 0.1802 | 1.0034 | 1.2043 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.8042 | 0.7505; 0.8579 | candidate | 15: 0.9264 | 0 | 0 | 0.6123 | 0.7286 | 0.5988 | 1.0175 | 1.2651 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.9524 | 0.9325; 0.9677 | candidate | 9: 0.9804 | 0 | 0 | 0.1594 | 0.1662 | 0.1587 | 1.0058 | 1.0561 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.9337 | 0.9060; 0.9579 | candidate | 25: 0.9909 | 0 | 0 | 0.1723 | 0.1781 | 0.1709 | 1.0051 | 1.0765 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.4711 | 0.4219; 0.5307 | candidate | 11: 0.6787 | 0 | 0 | 0.3298 | 0.7595 | 0.3089 | 1.0613 | 2.2525 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.6680 | 0.6425; 0.6939 | candidate | 11: 0.7347 | 0 | 0 | 0.0815 | 0.1238 | 0.0802 | 1.0142 | 1.5181 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.5770 | 0.5481; 0.6067 | candidate | 29: 0.6612 | 0 | 0 | 0.0898 | 0.1509 | 0.0871 | 1.0199 | 1.7676 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.6499 | 0.6064; 0.6931 | candidate | 7: 0.7470 | 0 | 0 | 0.6211 | 0.8863 | 0.6145 | 1.0173 | 1.5653 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.8703 | 0.8459; 0.8942 | candidate | 17: 0.9373 | 0 | 0 | 0.1703 | 0.1871 | 0.1701 | 0.9883 | 1.1356 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.8446 | 0.8118; 0.8760 | candidate | 17: 0.9397 | 0 | 0 | 0.1888 | 0.2099 | 0.1876 | 1.0085 | 1.1941 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.8093 | 0.7574; 0.8599 | candidate | 3: 0.9307 | 0 | 0 | 0.6063 | 0.7573 | 0.5981 | 1.0278 | 1.2700 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.9562 | 0.9334; 0.9747 | candidate | 11: 0.9992 | 0 | 0 | 0.1594 | 0.1631 | 0.1585 | 1.0067 | 1.0528 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.9300 | 0.9038; 0.9540 | candidate | 29: 0.9710 | 0 | 0 | 0.1726 | 0.1788 | 0.1715 | 1.0076 | 1.0835 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.4969 | 0.4503; 0.5526 | candidate | 13: 0.6324 | 0 | 0 | 0.3473 | 0.7346 | 0.3281 | 1.0195 | 2.0516 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.6698 | 0.6454; 0.6938 | candidate | 17: 0.7218 | 0 | 0 | 0.0817 | 0.1220 | 0.0801 | 1.0216 | 1.5253 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.5733 | 0.5388; 0.6089 | candidate | 7: 0.6918 | 0 | 0 | 0.0954 | 0.1616 | 0.0928 | 1.0266 | 1.7908 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.5658 | 0.5332; 0.6033 | candidate | 21: 0.6873 | 0 | 0 | 0.5964 | 1.0900 | 0.5859 | 1.0089 | 1.7831 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.8829 | 0.8639; 0.9038 | candidate | 31: 0.9730 | 0 | 0 | 0.1635 | 0.1797 | 0.1625 | 1.0053 | 1.1386 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.8496 | 0.8368; 0.8641 | candidate | 11: 0.9143 | 0 | 0 | 0.1809 | 0.2167 | 0.1795 | 1.0016 | 1.1790 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.8341 | 0.7738; 0.8940 | candidate | 1: 0.9621 | 0 | 0 | 0.6169 | 0.6742 | 0.5967 | 1.0372 | 1.2435 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.9654 | 0.9550; 0.9739 | candidate | 15: 0.9820 | 0 | 0 | 0.1604 | 0.1646 | 0.1593 | 1.0060 | 1.0421 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.9240 | 0.8965; 0.9490 | candidate | 15: 0.9922 | 0 | 0 | 0.1744 | 0.1819 | 0.1717 | 1.0154 | 1.0989 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.4663 | 0.4118; 0.5333 | candidate | 13: 0.6955 | 0 | 0 | 0.3381 | 0.8664 | 0.3120 | 1.0150 | 2.1766 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.7544 | 0.7098; 0.8023 | candidate | 3: 0.8437 | 0 | 0 | 0.0834 | 0.1186 | 0.0815 | 1.0336 | 1.3701 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6554 | 0.6095; 0.7072 | candidate | 25: 0.7624 | 0 | 0 | 0.0915 | 0.1623 | 0.0888 | 1.0433 | 1.5919 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.5734 | 0.5522; 0.5989 | candidate | 29: 0.6365 | 0 | 0 | 0.5925 | 1.0829 | 0.5840 | 1.0114 | 1.7639 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.8772 | 0.8534; 0.8979 | candidate | 9: 0.9160 | 0 | 0 | 0.1628 | 0.1810 | 0.1619 | 1.0070 | 1.1480 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.8399 | 0.8292; 0.8504 | candidate | 11: 0.8673 | 0 | 0 | 0.1797 | 0.2121 | 0.1778 | 1.0040 | 1.1954 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.7973 | 0.7477; 0.8474 | candidate | 5: 0.9517 | 0 | 0 | 0.6013 | 0.7006 | 0.5875 | 0.9945 | 1.2474 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.9566 | 0.9402; 0.9708 | candidate | 5: 0.9853 | 0 | 0 | 0.1601 | 0.1645 | 0.1588 | 1.0059 | 1.0515 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.9350 | 0.9169; 0.9521 | candidate | 7: 0.9727 | 0 | 0 | 0.1736 | 0.1831 | 0.1712 | 1.0139 | 1.0843 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.4754 | 0.4178; 0.5444 | candidate | 11: 0.6497 | 0 | 0 | 0.3358 | 0.8654 | 0.3130 | 1.0280 | 2.1623 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.7135 | 0.6752; 0.7592 | candidate | 9: 0.8838 | 0 | 0 | 0.0830 | 0.1231 | 0.0841 | 0.9580 | 1.3427 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6080 | 0.5701; 0.6529 | candidate | 11: 0.7257 | 0 | 0 | 0.0907 | 0.1602 | 0.0886 | 0.9466 | 1.5570 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.8659 | 0.8359; 0.8971 | candidate | 23: 0.9488 | 0 | 0 | 28.3752 | 31.4696 | 50.5729 | 0.5635 | 0.6507 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.8443 | 0.7800; 0.9054 | candidate | 29: 0.9810 | 0 | 0 | 42.8904 | 45.6839 | 67.0025 | 0.6351 | 0.7521 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.6485 | 0.6095; 0.6882 | candidate | 7: 0.7411 | 0 | 0 | 25.1811 | 39.2648 | 41.5720 | 0.6115 | 0.9429 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.7021 | 0.6775; 0.7291 | candidate | 1: 0.8018 | 0 | 0 | 39.8944 | 54.6002 | 60.9702 | 0.6556 | 0.9338 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.7350 | 0.7010; 0.7666 | candidate | 11: 0.8118 | 0 | 0 | 62.9902 | 80.1192 | 80.0636 | 0.7877 | 1.0717 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.5557 | 0.5396; 0.5712 | candidate | 17: 0.5921 | 0 | 0 | 33.4370 | 58.7995 | 52.0818 | 0.6373 | 1.1469 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 0.9952 | 0.9856; 1.0001 | candidate | 21: 1.0038 | 4 | 0 | 6.8531 | 6.8827 | 6.8843 | 0.9891 | 0.9938 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 1.0002 | 0.9952; 1.0051 | candidate | 19: 1.0131 | 8 | 0 | 14.0592 | 14.0493 | 14.0346 | 0.9976 | 0.9974 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 1.0057 | 0.9876; 1.0326 | candidate | 29: 1.1214 | 8 | 1 | 7.9490 | 7.9827 | 7.9755 | 1.0097 | 1.0040 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 0.9974 | 0.9822; 1.0074 | candidate | 3: 1.0262 | 9 | 0 | 9.1422 | 9.1413 | 9.1330 | 0.9997 | 1.0023 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 0.9994 | 0.9948; 1.0043 | candidate | 5: 1.0173 | 8 | 0 | 18.4183 | 18.4237 | 18.4246 | 0.9993 | 0.9999 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 1.0078 | 0.9978; 1.0305 | candidate | 25: 1.1114 | 10 | 1 | 9.9571 | 9.9641 | 9.9521 | 0.9991 | 0.9914 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.8303 | 0.7561; 0.9016 | candidate | 1: 1.0564 | 1 | 1 | 37.5804 | 41.3447 | 168.8334 | 0.2259 | 0.2721 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.5957 | 0.5669; 0.6253 | candidate | 29: 0.6716 | 0 | 0 | 23.3096 | 38.2994 | 145.6429 | 0.1618 | 0.2716 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.8983 | 0.8527; 0.9392 | candidate | 19: 0.9812 | 0 | 0 | 64.4356 | 66.6233 | 218.4623 | 0.2960 | 0.3295 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.5768 | 0.5589; 0.5948 | candidate | 23: 0.6429 | 0 | 0 | 35.6314 | 60.6085 | 176.3016 | 0.2021 | 0.3505 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- `xmalloc:queue:fixed64:2` seed 19: exp(L_s)=1.0131 [1.0048; 1.0215] — per-seed CI lower > 1
- `xmalloc:queue:mixed:2` seed 5: exp(L_s)=1.0173 [1.0002; 1.0347] — per-seed CI lower > 1
- `xmalloc:queue:mixed:2` seed 7: exp(L_s)=1.0091 [1.0023; 1.0159] — per-seed CI lower > 1

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
