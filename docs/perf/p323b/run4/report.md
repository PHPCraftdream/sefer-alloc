# P323 MT judge — xmalloc / cache-thrash time+oracle reduction

Host class: Intel (from machine.txt cpu `INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores)`, case-insensitive); AMD and Intel are NEVER pooled.
HEAD `d078c499fc2a682049df0978896e9b7f91776a2a`, rustc 1.100.1 (20ddd0171 2026-11-25), OS: Linux 7.0.0-1020-azure x86_64 GNU/Linux, binary sha256 `c2a0fd4a3bc97cc71bb607d947f19f62130ddc263248a78ab492ba18f3fa11bd`.
THP enabled (raw): always [madvise] never (active token `madvise` by the shared rule docs/perf/p318/thp_mode.py; every record's config.thp must agree). THP is read-only.

Raw: target/p323-slot/raw.jsonl.gz; 17472 launches = 14976 time (N_time = cells*seeds*18, primary clean timing) + 2496 oracle (N_oracle = cells*seeds*3, extra untimed configuration/activation processes, NEVER pooled into clean timing).

Loss rule (README §7 / research §7.7, fixed before reading results): primary normalized time ns/unit (xmalloc: ns per completed payload; cache: ns per written byte via write_ops); per seed the six permutation-paired repetitions give L_s = mean log (sefer/mi); per-seed exp(L_s) with the two-sided 95% Student-t interval (df=5, t=2.570582); ensemble point exp(mean_s L_s); 95% seed-cluster bootstrap, 10,000 resamples, random.Random(321), resampling seeds then repetitions within each selected seed; LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1. At 1 or 4 seeds the cell is a SCREEN/CANDIDATE and can never be LOSS. Seeds whose own CI lower bound > 1 are flagged.
Sefer/sys and mi/sys ensemble points are the System control ratios, reported separately, never a loss axis.

Counts note (fixed worker): `free` counts ALL allocator deallocations and `remote_free` is a subset of free (conservation free == alloc, remote_free <= free, counts == plan); cache-scratch carries exactly T foreign gift frees, cache-thrash zero; xmalloc remote free = remote_free = PAYLOADS, queue makes zero allocator calls.

| cell | case | seeds | point sefer/mi | boot 95% CI | decision | worst seed gm | seeds>1 | seeds>1.03 | med sefer | med mi | med sys | sefer/sys | mi/sys |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| cache-scratch:line-isolated::1:1 | cache-scratch | 16 | 0.7994 | 0.7555; 0.8425 | candidate | 27: 0.8918 | 0 | 0 | 1.2244 | 1.5025 | 1.2203 | 0.9943 | 1.2438 |
| cache-scratch:line-isolated::1:16 | cache-scratch | 16 | 0.8593 | 0.8252; 0.8937 | candidate | 31: 0.9630 | 0 | 0 | 0.2762 | 0.2962 | 0.2822 | 0.9729 | 1.1322 |
| cache-scratch:line-isolated::1:8 | cache-scratch | 16 | 0.8627 | 0.8378; 0.8878 | candidate | 21: 0.9337 | 0 | 0 | 0.3236 | 0.3599 | 0.3225 | 1.0023 | 1.1618 |
| cache-scratch:line-isolated::2:1 | cache-scratch | 16 | 0.9525 | 0.9213; 0.9806 | candidate | 11: 1.0201 | 2 | 0 | 1.2280 | 1.2564 | 1.2106 | 1.0181 | 1.0689 |
| cache-scratch:line-isolated::2:16 | cache-scratch | 16 | 0.9696 | 0.9493; 0.9911 | candidate | 3: 1.0316 | 2 | 2 | 0.2184 | 0.2239 | 0.2182 | 0.9942 | 1.0254 |
| cache-scratch:line-isolated::2:8 | cache-scratch | 16 | 0.9677 | 0.9451; 0.9871 | candidate | 27: 1.0134 | 3 | 0 | 0.2761 | 0.2833 | 0.2772 | 1.0016 | 1.0350 |
| cache-scratch:line-isolated::4:1 | cache-scratch | 16 | 0.7903 | 0.7233; 0.8572 | candidate | 21: 0.9534 | 0 | 0 | 0.6554 | 0.7850 | 0.6294 | 1.0282 | 1.3010 |
| cache-scratch:line-isolated::4:16 | cache-scratch | 16 | 0.7302 | 0.7046; 0.7574 | candidate | 3: 0.7967 | 0 | 0 | 0.1166 | 0.1625 | 0.1172 | 0.9982 | 1.3670 |
| cache-scratch:line-isolated::4:8 | cache-scratch | 16 | 0.7106 | 0.6726; 0.7548 | candidate | 29: 0.8015 | 0 | 0 | 0.1460 | 0.2157 | 0.1431 | 1.0260 | 1.4437 |
| cache-scratch:native-layout::1:1 | cache-scratch | 16 | 0.7508 | 0.6970; 0.8056 | candidate | 13: 0.8892 | 0 | 0 | 1.2286 | 1.5266 | 1.2244 | 1.0019 | 1.3345 |
| cache-scratch:native-layout::1:16 | cache-scratch | 16 | 0.8781 | 0.8473; 0.9056 | candidate | 9: 0.9336 | 0 | 0 | 0.2715 | 0.2957 | 0.2810 | 0.9740 | 1.1092 |
| cache-scratch:native-layout::1:8 | cache-scratch | 16 | 0.8712 | 0.8402; 0.9006 | candidate | 7: 0.9520 | 0 | 0 | 0.3240 | 0.3504 | 0.3224 | 1.0057 | 1.1544 |
| cache-scratch:native-layout::2:1 | cache-scratch | 16 | 0.9488 | 0.9216; 0.9683 | candidate | 29: 0.9811 | 0 | 0 | 1.2204 | 1.2618 | 1.2113 | 1.0067 | 1.0611 |
| cache-scratch:native-layout::2:16 | cache-scratch | 16 | 0.9817 | 0.9617; 1.0020 | candidate | 15: 1.0256 | 4 | 0 | 0.2222 | 0.2270 | 0.2163 | 1.0246 | 1.0437 |
| cache-scratch:native-layout::2:8 | cache-scratch | 16 | 0.9773 | 0.9605; 0.9927 | candidate | 17: 1.0120 | 3 | 0 | 0.2781 | 0.2838 | 0.2715 | 1.0275 | 1.0513 |
| cache-scratch:native-layout::4:1 | cache-scratch | 16 | 0.8205 | 0.7618; 0.8819 | candidate | 17: 0.9536 | 0 | 0 | 0.6537 | 0.7669 | 0.6316 | 1.0137 | 1.2356 |
| cache-scratch:native-layout::4:16 | cache-scratch | 16 | 0.7315 | 0.7005; 0.7629 | candidate | 15: 0.8385 | 0 | 0 | 0.1179 | 0.1618 | 0.1117 | 1.0475 | 1.4321 |
| cache-scratch:native-layout::4:8 | cache-scratch | 16 | 0.7166 | 0.6763; 0.7623 | candidate | 23: 0.8645 | 0 | 0 | 0.1474 | 0.2178 | 0.1404 | 1.0425 | 1.4548 |
| cache-thrash:line-isolated::1:1 | cache-thrash | 16 | 0.6762 | 0.6394; 0.7145 | candidate | 29: 0.7526 | 0 | 0 | 1.2316 | 1.7879 | 1.2186 | 0.9751 | 1.4419 |
| cache-thrash:line-isolated::1:16 | cache-thrash | 16 | 0.8047 | 0.7786; 0.8316 | candidate | 17: 0.9124 | 0 | 0 | 0.2744 | 0.3177 | 0.2814 | 0.9725 | 1.2085 |
| cache-thrash:line-isolated::1:8 | cache-thrash | 16 | 0.7999 | 0.7814; 0.8177 | candidate | 3: 0.8600 | 0 | 0 | 0.3232 | 0.3962 | 0.3216 | 1.0047 | 1.2560 |
| cache-thrash:line-isolated::2:1 | cache-thrash | 16 | 0.8511 | 0.8297; 0.8719 | candidate | 23: 0.9089 | 0 | 0 | 1.2371 | 1.4364 | 1.2113 | 1.0274 | 1.2072 |
| cache-thrash:line-isolated::2:16 | cache-thrash | 16 | 0.9198 | 0.8997; 0.9390 | candidate | 3: 0.9937 | 0 | 0 | 0.2208 | 0.2397 | 0.2201 | 0.9947 | 1.0815 |
| cache-thrash:line-isolated::2:8 | cache-thrash | 16 | 0.8831 | 0.8654; 0.9006 | candidate | 17: 0.9253 | 0 | 0 | 0.2770 | 0.3090 | 0.2755 | 1.0047 | 1.1377 |
| cache-thrash:line-isolated::4:1 | cache-thrash | 16 | 0.6448 | 0.6030; 0.6956 | candidate | 23: 0.8163 | 0 | 0 | 0.6644 | 1.1927 | 0.6298 | 1.0358 | 1.6064 |
| cache-thrash:line-isolated::4:16 | cache-thrash | 16 | 0.6998 | 0.6761; 0.7241 | candidate | 17: 0.7544 | 0 | 0 | 0.1167 | 0.1754 | 0.1153 | 1.0099 | 1.4432 |
| cache-thrash:line-isolated::4:8 | cache-thrash | 16 | 0.6694 | 0.6454; 0.6960 | candidate | 15: 0.7342 | 0 | 0 | 0.1467 | 0.2204 | 0.1424 | 1.0116 | 1.5112 |
| cache-thrash:native-layout::1:1 | cache-thrash | 16 | 0.6311 | 0.6061; 0.6582 | candidate | 1: 0.7072 | 0 | 0 | 1.2299 | 1.9234 | 1.2175 | 0.9670 | 1.5322 |
| cache-thrash:native-layout::1:16 | cache-thrash | 16 | 0.7982 | 0.7731; 0.8224 | candidate | 29: 0.8622 | 0 | 0 | 0.2713 | 0.3206 | 0.2811 | 0.9708 | 1.2163 |
| cache-thrash:native-layout::1:8 | cache-thrash | 16 | 0.8052 | 0.7868; 0.8241 | candidate | 29: 0.8814 | 0 | 0 | 0.3236 | 0.3923 | 0.3214 | 1.0053 | 1.2485 |
| cache-thrash:native-layout::2:1 | cache-thrash | 16 | 0.8323 | 0.8049; 0.8612 | candidate | 23: 0.9252 | 0 | 0 | 1.2364 | 1.4411 | 1.2138 | 1.0236 | 1.2297 |
| cache-thrash:native-layout::2:16 | cache-thrash | 16 | 0.9215 | 0.9012; 0.9412 | candidate | 11: 0.9814 | 0 | 0 | 0.2212 | 0.2433 | 0.2146 | 1.0342 | 1.1224 |
| cache-thrash:native-layout::2:8 | cache-thrash | 16 | 0.9038 | 0.8856; 0.9212 | candidate | 13: 0.9530 | 0 | 0 | 0.2788 | 0.3058 | 0.2715 | 1.0303 | 1.1399 |
| cache-thrash:native-layout::4:1 | cache-thrash | 16 | 0.6360 | 0.5915; 0.6847 | candidate | 21: 0.7638 | 0 | 0 | 0.6607 | 1.2060 | 0.6289 | 1.0320 | 1.6226 |
| cache-thrash:native-layout::4:16 | cache-thrash | 16 | 0.7098 | 0.6831; 0.7403 | candidate | 9: 0.8034 | 0 | 0 | 0.1188 | 0.1717 | 0.1136 | 1.0300 | 1.4511 |
| cache-thrash:native-layout::4:8 | cache-thrash | 16 | 0.6865 | 0.6586; 0.7173 | candidate | 13: 0.7530 | 0 | 0 | 0.1476 | 0.2201 | 0.1397 | 1.0528 | 1.5336 |
| xmalloc:local:fixed64:1 | xmalloc | 16 | 0.7709 | 0.7274; 0.8149 | candidate | 9: 0.8856 | 0 | 0 | 35.9372 | 42.7336 | 63.6441 | 0.5637 | 0.7312 |
| xmalloc:local:fixed64:2 | xmalloc | 16 | 0.7538 | 0.7014; 0.8052 | candidate | 19: 0.9062 | 0 | 0 | 67.1249 | 85.5666 | 98.8605 | 0.6825 | 0.9054 |
| xmalloc:local:fixed64:4 | xmalloc | 16 | 0.5209 | 0.4949; 0.5491 | candidate | 15: 0.5928 | 0 | 0 | 41.1715 | 78.8676 | 74.5826 | 0.5408 | 1.0383 |
| xmalloc:local:mixed:1 | xmalloc | 16 | 0.6767 | 0.6484; 0.7064 | candidate | 21: 0.7878 | 0 | 0 | 53.7231 | 75.6288 | 72.6050 | 0.7409 | 1.0949 |
| xmalloc:local:mixed:2 | xmalloc | 16 | 0.7556 | 0.7112; 0.7992 | candidate | 3: 0.8879 | 0 | 0 | 108.9013 | 132.0250 | 135.0049 | 0.7935 | 1.0501 |
| xmalloc:local:mixed:4 | xmalloc | 16 | 0.4244 | 0.4151; 0.4335 | candidate | 27: 0.4527 | 0 | 0 | 57.2146 | 133.9912 | 127.0772 | 0.4496 | 1.0592 |
| xmalloc:queue:fixed64:1 | xmalloc | 16 | 1.0001 | 0.9971; 1.0030 | candidate | 27: 1.0055 | 12 | 0 | 11.1153 | 11.1262 | 11.1404 | 0.9994 | 0.9993 |
| xmalloc:queue:fixed64:2 | xmalloc | 16 | 1.0018 | 0.9886; 1.0163 | candidate | 1: 1.0589 | 7 | 1 | 26.7076 | 26.5323 | 26.4892 | 1.0005 | 0.9987 |
| xmalloc:queue:fixed64:4 | xmalloc | 16 | 1.0044 | 0.9822; 1.0290 | candidate | 23: 1.0725 | 7 | 4 | 13.1588 | 13.2131 | 13.1714 | 1.0085 | 1.0041 |
| xmalloc:queue:mixed:1 | xmalloc | 16 | 0.9971 | 0.9870; 1.0037 | candidate | 27: 1.0110 | 7 | 0 | 13.7885 | 13.8014 | 13.7596 | 1.0011 | 1.0041 |
| xmalloc:queue:mixed:2 | xmalloc | 16 | 0.9981 | 0.9901; 1.0062 | candidate | 3: 1.0184 | 7 | 0 | 31.1941 | 31.2587 | 31.3277 | 0.9988 | 1.0008 |
| xmalloc:queue:mixed:4 | xmalloc | 16 | 0.9965 | 0.9879; 1.0045 | candidate | 25: 1.0185 | 8 | 0 | 15.6276 | 15.6712 | 15.5926 | 1.0017 | 1.0052 |
| xmalloc:remote:fixed64:2 | xmalloc | 16 | 0.9377 | 0.8902; 0.9797 | candidate | 9: 1.0547 | 2 | 1 | 58.4092 | 58.5794 | 238.5315 | 0.2456 | 0.2619 |
| xmalloc:remote:fixed64:4 | xmalloc | 16 | 0.4237 | 0.4117; 0.4355 | candidate | 1: 0.4553 | 0 | 0 | 36.8249 | 86.9376 | 171.1692 | 0.2130 | 0.5027 |
| xmalloc:remote:mixed:2 | xmalloc | 16 | 0.8729 | 0.8324; 0.9106 | candidate | 9: 0.9604 | 0 | 0 | 94.4277 | 100.4003 | 305.7914 | 0.3084 | 0.3533 |
| xmalloc:remote:mixed:4 | xmalloc | 16 | 0.6171 | 0.6046; 0.6291 | candidate | 27: 0.6360 | 0 | 0 | 71.6047 | 115.5331 | 270.2657 | 0.2642 | 0.4282 |

Per-seed flags (own 95% CI lower bound > 1), even when the cell decision is inconclusive:
- `xmalloc:queue:mixed:2` seed 19: exp(L_s)=1.0153 [1.0006; 1.0302] — per-seed CI lower > 1

Notes: checksum/trace_hash equality across arms is enforced (allocator-independent workload digest); config, queue waits, RSS, placement and returned addresses are never equality-tested across arms; intervals describe these inputs on this host; screen/candidate at <16 seeds is not full-data evidence.
