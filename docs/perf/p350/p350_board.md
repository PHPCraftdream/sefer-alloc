# P350 cross-run board

All ratios name numerator / denominator. Time ratios are paired geometric means and two-sided 95% Student-t confidence intervals from 12 paired repetition log ratios (t=2.201); `<1` means faster. RSS ratios use paired peak RSS bytes. `ns_per_op` is nanoseconds/operation; `peak_rss` and `anon_huge_peak` are bytes; `faults` are counts; `kernel_ms` is milliseconds. Every fraction states its numerator and denominator.

The positional label rotation is `labels[(rep + scenario_index + k) % 5]`, labels=(b rm1 rm4 ctl mi), rep=1..12 and k=0..4. Since 12 is not divisible by 5, positions are not exactly balanced.

P350 raw fields include `rep` and `label`. Label mapping: `b`/`ctl`=sefer, `rm1`/`rm4`=named RM arms, `mi`=mimalloc. Source facts: exact BASE_CONFIG in `thp.rs` matches the Sefer static config in `enabled.rs`; `large` is allocation/replacement/free only.

## Run provenance

| Run | Host | Measured HEAD | Run ID (fixed expected CI identity) | Binary SHA-256 | Decompressed raw SHA-256 | Decompressed raw bytes | Compressed raw gzip bytes |
|---|---|---|---:|---|---|---:|---:|
| run1 | Intel(R) Xeon(R) 6975P-C (4 logical cores; Linux THP `always [madvise] never`) | `696fefcd28a094a859274240f11bd7684c5f9e4d` | 48108321851 | `64bb2f6c0b63c2cdf56ad259d0b99def499191a10b09a8251bc34efc6224b3af` | `8cc8e3ecd3727e83f2b2b072bc88d468e628114888c2e04e182765086b9a4b03` | 695832 | 37130 |
| run2 | AMD EPYC 7763 64-Core Processor (4 logical cores; Linux THP `always [madvise] never`) | `696fefcd28a094a859274240f11bd7684c5f9e4d` | 48108381686 | `c868046e5441a03a16fe166ca28387b2cdd27644bb566accbeb1d71047a05e46` | `85aeeebef1bbb7e74ac18f884c308981c86b19c92dcfe41f8e38c994ccbd2940` | 696036 | 37647 |
| run3 | AMD EPYC 7763 64-Core Processor (4 logical cores; Linux THP `always [madvise] never`) | `696fefcd28a094a859274240f11bd7684c5f9e4d` | 48108397130 | `6c8519ce8c395d637b0831d4391416f8c2c34794374d909612e9ec1927c83b21` | `1d87dc8b9ce52da2a3654a2fd2b3014f9183b70e500e790b680cd0d942ac04aa` | 695982 | 37144 |

## Paired timing ratios

Each entry: geometric mean [95% CI]; numerator and denominator appear in the column heading.

### grow64

| Run | rm1/b | rm4/b | ctl/b | b/mi | rm1/mi | rm4/mi | RSS rm1/b | RSS rm4/b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0097 [1.0027; 1.0167] | 1.0104 [1.0022; 1.0187] | 1.0131 [0.9954; 1.0312] | 1.1874 [1.1750; 1.2000] | 1.1989 [1.1870; 1.2110] | 1.1998 [1.1903; 1.2094] | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] |
| run2 | 1.0010 [0.9917; 1.0104] | 1.0033 [0.9852; 1.0218] | 1.0061 [0.9924; 1.0199] | 1.1841 [1.1707; 1.1977] | 1.1853 [1.1703; 1.2005] | 1.1881 [1.1668; 1.2097] | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] |
| run3 | 0.9980 [0.9941; 1.0020] | 1.0047 [0.9969; 1.0125] | 1.0027 [0.9929; 1.0127] | 1.1864 [1.1691; 1.2040] | 1.1841 [1.1686; 1.1999] | 1.1920 [1.1749; 1.2094] | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] |

### grow1k

| Run | rm1/b | rm4/b | ctl/b | b/mi | rm1/mi | rm4/mi | RSS rm1/b | RSS rm4/b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0017 [0.9930; 1.0105] | 1.0061 [0.9944; 1.0179] | 0.9996 [0.9904; 1.0089] | 1.0291 [1.0112; 1.0472] | 1.0309 [1.0155; 1.0464] | 1.0353 [1.0215; 1.0494] | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] |
| run2 | 0.9934 [0.9575; 1.0307] | 0.9831 [0.9531; 1.0141] | 1.0084 [0.9795; 1.0381] | 1.0077 [0.9906; 1.0250] | 1.0010 [0.9665; 1.0368] | 0.9907 [0.9598; 1.0225] | 1.0000 [0.9999; 1.0000] | 1.0000 [1.0000; 1.0000] |
| run3 | 0.9938 [0.9797; 1.0081] | 0.9968 [0.9778; 1.0162] | 0.9992 [0.9758; 1.0232] | 1.0017 [0.9725; 1.0318] | 0.9955 [0.9716; 1.0200] | 0.9985 [0.9790; 1.0185] | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] |

### growmix

| Run | rm1/b | rm4/b | ctl/b | b/mi | rm1/mi | rm4/mi | RSS rm1/b | RSS rm4/b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0043 [0.9971; 1.0117] | 1.0045 [0.9965; 1.0125] | 1.0071 [0.9969; 1.0174] | 1.1354 [1.1243; 1.1466] | 1.1403 [1.1280; 1.1528] | 1.1405 [1.1300; 1.1511] | 1.0000 [1.0000; 1.0001] | 1.0000 [1.0000; 1.0001] |
| run2 | 0.9907 [0.9622; 1.0201] | 0.9819 [0.9451; 1.0201] | 1.0009 [0.9742; 1.0283] | 1.1788 [1.1472; 1.2112] | 1.1679 [1.1316; 1.2052] | 1.1574 [1.1234; 1.1925] | 1.0000 [1.0000; 1.0001] | 1.0000 [1.0000; 1.0000] |
| run3 | 0.9947 [0.9833; 1.0062] | 0.9948 [0.9859; 1.0036] | 1.0091 [0.9938; 1.0246] | 1.1780 [1.1672; 1.1889] | 1.1717 [1.1629; 1.1806] | 1.1718 [1.1612; 1.1824] | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] |

### regrow

| Run | rm1/b | rm4/b | ctl/b | b/mi | rm1/mi | rm4/mi | RSS rm1/b | RSS rm4/b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 0.9960 [0.9870; 1.0051] | 0.9935 [0.9842; 1.0029] | 0.9982 [0.9851; 1.0115] | 1.0920 [1.0758; 1.1084] | 1.0876 [1.0677; 1.1079] | 1.0849 [1.0643; 1.1059] | 1.0000 [0.9999; 1.0001] | 1.0000 [0.9999; 1.0001] |
| run2 | 0.9773 [0.9547; 1.0004] | 1.0090 [0.9890; 1.0294] | 1.0075 [0.9698; 1.0467] | 1.1301 [1.0927; 1.1688] | 1.1045 [1.0694; 1.1407] | 1.1403 [1.1045; 1.1772] | 1.0000 [1.0000; 1.0001] | 1.0000 [1.0000; 1.0000] |
| run3 | 0.9945 [0.9844; 1.0047] | 1.0030 [0.9837; 1.0228] | 0.9985 [0.9841; 1.0131] | 1.0960 [1.0726; 1.1200] | 1.0900 [1.0683; 1.1122] | 1.0994 [1.0672; 1.1325] | 1.0000 [1.0000; 1.0001] | 1.0000 [0.9999; 1.0000] |

### wild

| Run | rm1/b | rm4/b | ctl/b | b/mi | rm1/mi | rm4/mi | RSS rm1/b | RSS rm4/b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 0.9758 [0.9451; 1.0075] | 0.9762 [0.9446; 1.0089] | 0.9983 [0.9533; 1.0455] | 1.0537 [1.0205; 1.0879] | 1.0282 [1.0194; 1.0370] | 1.0286 [1.0240; 1.0333] | 1.0006 [1.0001; 1.0010] | 1.0005 [0.9997; 1.0012] |
| run2 | 0.9912 [0.9773; 1.0053] | 0.9965 [0.9748; 1.0186] | 1.0003 [0.9778; 1.0234] | 1.2157 [1.2012; 1.2303] | 1.2049 [1.1871; 1.2230] | 1.2114 [1.1848; 1.2385] | 1.0003 [1.0000; 1.0007] | 1.0003 [0.9999; 1.0006] |
| run3 | 0.9843 [0.9634; 1.0056] | 0.9910 [0.9572; 1.0261] | 0.9889 [0.9667; 1.0117] | 1.2267 [1.1963; 1.2579] | 1.2074 [1.1963; 1.2187] | 1.2157 [1.1780; 1.2546] | 1.0003 [1.0000; 1.0006] | 1.0003 [1.0000; 1.0006] |

### phase

| Run | rm1/b | rm4/b | ctl/b | b/mi | rm1/mi | rm4/mi | RSS rm1/b | RSS rm4/b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 0.9950 [0.9790; 1.0113] | 0.9931 [0.9761; 1.0103] | 0.9996 [0.9855; 1.0139] | 1.0405 [1.0158; 1.0658] | 1.0353 [1.0090; 1.0622] | 1.0333 [1.0117; 1.0553] | 1.0000 [0.9998; 1.0002] | 1.0000 [0.9998; 1.0001] |
| run2 | 0.9968 [0.9762; 1.0179] | 0.9924 [0.9775; 1.0075] | 0.9996 [0.9742; 1.0256] | 1.0937 [1.0548; 1.1341] | 1.0902 [1.0600; 1.1214] | 1.0854 [1.0516; 1.1204] | 1.0001 [1.0000; 1.0002] | 1.0001 [1.0001; 1.0002] |
| run3 | 0.9959 [0.9820; 1.0101] | 0.9855 [0.9712; 1.0000] | 0.9921 [0.9805; 1.0039] | 1.1313 [1.1182; 1.1446] | 1.1267 [1.1166; 1.1370] | 1.1149 [1.1013; 1.1287] | 1.0000 [0.9998; 1.0002] | 1.0000 [0.9999; 1.0002] |

### large

| Run | rm1/b | rm4/b | ctl/b | b/mi | rm1/mi | rm4/mi | RSS rm1/b | RSS rm4/b |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 0.1473 [0.1456; 0.1490] | 0.1453 [0.1395; 0.1513] | 0.9898 [0.9834; 0.9963] | 0.5583 [0.5524; 0.5643] | 0.0822 [0.0810; 0.0835] | 0.0811 [0.0781; 0.0842] | 0.0723 [0.0722; 0.0724] | 0.0724 [0.0723; 0.0725] |
| run2 | 0.2749 [0.2659; 0.2841] | 0.2785 [0.2708; 0.2864] | 0.9965 [0.9830; 1.0102] | 0.6474 [0.6338; 0.6613] | 0.1779 [0.1703; 0.1859] | 0.1803 [0.1740; 0.1868] | 0.0721 [0.0720; 0.0721] | 0.0720 [0.0720; 0.0721] |
| run3 | 0.2943 [0.2854; 0.3034] | 0.2939 [0.2869; 0.3012] | 1.0044 [0.9884; 1.0206] | 0.6581 [0.6465; 0.6700] | 0.1937 [0.1869; 0.2007] | 0.1935 [0.1881; 0.1990] | 0.0721 [0.0720; 0.0721] | 0.0721 [0.0720; 0.0721] |

## `large` per-run medians

Median over 12 repetitions per run and label; RSS and anon huge are bytes, not KiB.

| Run | Label | ns_per_op (ns/op) | peak_rss (bytes) | anon_huge_peak (bytes) | faults (count) | kernel_ms (ms) |
|---|---|---:|---:|---:|---:|---:|
| run1 | b | 6936.32 | 553664512 | 534773760 | 4409 | 70 |
| run1 | rm1 | 1014.94 | 40022016 | 18874368 | 4792 | 10 |
| run1 | rm4 | 1004.29 | 40089600 | 18874368 | 4791 | 10 |
| run1 | mi | 12388.9 | 1287936000 | 1283457024 | 836 | 120 |
| run2 | b | 5396.01 | 553426944 | 534773760 | 4411.5 | 70 |
| run2 | rm1 | 1462.94 | 39872512 | 18874368 | 4794 | 30 |
| run2 | rm4 | 1487.32 | 39864320 | 18874368 | 4792 | 30 |
| run2 | mi | 8302.46 | 1287833600 | 1283457024 | 837.5 | 80 |
| run3 | b | 5051.09 | 553435136 | 534773760 | 4410 | 60 |
| run3 | rm1 | 1483.11 | 39870464 | 18874368 | 4792.5 | 30 |
| run3 | rm4 | 1479.72 | 39874560 | 18874368 | 4790 | 40 |
| run3 | mi | 7824.79 | 1287862272 | 1283457024 | 836 | 70 |

## Fresh-advice activation totals

Telemetry counts fresh-advice attempts (calls) and submitted bytes. Zero attempts establish only that the advice wrapper was not attempted; these records do not measure actual moved-realloc counts or sizes. In particular, zero realloc_move advice attempts do not prove that no realloc moves of at least 1 MiB occurred.

| rm arm | Records | alloc attempts | alloc submitted bytes | realloc_move attempts | realloc_move submitted bytes |
|---|---:|---:|---:|---:|---:|
| rm1 | 252 | 0 | 0 | 0 | 0 |
| rm4 | 252 | 0 | 0 | 0 | 0 |

## Checked verdict facts

Fresh-advice attempts are zero in all 504 RM records: 0 of 504 overall, 0 of 252 rm1 records, and 0 of 252 rm4 records; alloc and realloc_move submitted bytes are also zero. This is an advice-activation count only: actual moved-realloc counts and sizes are not measured by these records, so it cannot establish whether any realloc moves of at least 1 MiB occurred.

All 3 of 3 runs have `large` rm1/b and rm4/b time intervals wholly below 1.

Across 18 of 18 run×scenario cells except `large`, rm1/b classifications are 1 of 18 wholly above, 0 of 18 wholly below, 17 of 18 containing 1; rm4/b are 1 of 18 wholly above, 1 of 18 wholly below, 16 of 18 containing 1; ctl/b are 0 of 18 wholly above, 0 of 18 wholly below, 18 of 18 containing 1.

Across 21 of 21 run×scenario b/mi cells, 16 of 21 intervals are wholly above 1, 2 of 21 contain 1, and 3 of 21 are wholly below 1.
