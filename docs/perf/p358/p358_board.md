# P358 Auto / UsablePrefix board

All ratios name numerator / denominator. Time ratios are paired geometric means and two-sided 95% Student-t confidence intervals from 12 paired repetition log ratios (t=2.201, df=11); `<1` means the numerator is faster/smaller. RSS tables give BOTH the paired per-repetition geometric mean and the owner-guard ratio of medians. `ns_per_op` is ns/op; `peak_rss` and `anon_huge_peak` are bytes; `faults` are counts; `kernel_ms` is milliseconds. No across-host pooled estimate is made: every row belongs to one run on one host.

The positional label rotation is `labels[(rep + scenario_index + k) % 6]`, rep=1..12 and scenario_index=0..4; 12 is two full cycles of 6 labels, so every label takes every position exactly twice per scenario (verified against the records). The slot inserts `rep`/`label` into each JSON line with `sed`; every non-JSON line validates as `RESULT k=v`.

## Run provenance

| Run | Run ID | Host | Measured HEAD (machine.txt) | rustc | Binary SHA-256 | Decompressed raw SHA-256 | Decompressed raw bytes | Compressed gzip bytes |
|---|---|---|---|---|---|---|---:|---:|
| run1 | 48194212772 | AMD EPYC 7763 64-Core Processor (4 logical cores; Linux THP `always [madvise] never`, defrag `madvise`) | `4241a6f0adc8a4eb884ac0bccaa25a55e7cabad0` | `rustc 1.100.1 (20ddd0171 2026-11-25)` | `4615667739f6df5b3743c9e134a92fb9c3bd1bbf41811fb24f9298f070b2d475` | `ef7f075d521065164a8f28812dcd46e8c4319495f23afca69864e501429fec62` | 745899 | 39889 |
| run2 | 48194225369 | AMD EPYC 9V45 96-Core Processor (4 logical cores; Linux THP `always [madvise] never`, defrag `madvise`) | `4241a6f0adc8a4eb884ac0bccaa25a55e7cabad0` | `rustc 1.100.1 (20ddd0171 2026-11-25)` | `dc8714becb55ab911fed41e90e8239b957c3820be1898db3bff86d0abda1d51a` | `d16c39be148d56590f69144d2f2ea28e4be77df915dce2729ea28dbf8e38a174` | 745687 | 39758 |
| run3 | 48194237523 | INTEL(R) XEON(R) PLATINUM 8573C (4 logical cores; Linux THP `always [madvise] never`, defrag `madvise`) | `4241a6f0adc8a4eb884ac0bccaa25a55e7cabad0` | `rustc 1.100.1 (20ddd0171 2026-11-25)` | `d1b7c28df6e9f0509de693b26296dc939df16285a46af391c851efb0e7c84bf3` | `09df0da4685f5affd295d9477ebef219053602a9a9137507b2f3fe9bfe1aadb4` | 745930 | 40315 |

All three runs decompress to exactly the committed `raw.sha256` digest and `raw.bytes` count; the binary is hashed (`bin.sha256`), not uploaded, by the slot workflow. The slot was built once and the single binary was copied to `OUT/bin/vj`, so every Sefer arm ran the same code.

## Paired timing ratios (ns_per_op)

Each entry: geometric mean [95% CI] over the 12 paired repetitions of one run.

### large

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 0.7795 [0.7683; 0.7908] | 0.8479 [0.8388; 0.8571] | 1.2773 [1.2594; 1.2954] | 1.1622 [1.1492; 1.1753] | 0.6670 [0.6572; 0.6769] | 0.5199 [0.5123; 0.5276] | 0.5655 [0.5583; 0.5728] | 0.8519 [0.8454; 0.8585] | 0.7752 [0.7669; 0.7835] |
| run2 | 0.7710 [0.7602; 0.7820] | 0.8286 [0.8137; 0.8438] | 1.2835 [1.2703; 1.2969] | 1.1537 [1.1419; 1.1655] | 0.6575 [0.6483; 0.6669] | 0.5070 [0.4992; 0.5149] | 0.5449 [0.5342; 0.5557] | 0.8440 [0.8355; 0.8526] | 0.7586 [0.7475; 0.7699] |
| run3 | 0.7214 [0.6963; 0.7474] | 0.7664 [0.7395; 0.7943] | 1.3390 [1.2969; 1.3824] | 1.2237 [1.1822; 1.2667] | 0.5340 [0.5195; 0.5490] | 0.3852 [0.3764; 0.3943] | 0.4093 [0.4005; 0.4182] | 0.7151 [0.6999; 0.7306] | 0.6535 [0.6367; 0.6707] |

### large_dense

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0339 [1.0281; 1.0397] | 1.0150 [1.0081; 1.0220] | 0.8515 [0.8472; 0.8558] | 0.8604 [0.8532; 0.8677] | 2.9769 [2.9541; 2.9998] | 3.0778 [3.0429; 3.1131] | 3.0216 [3.0050; 3.0382] | 2.5348 [2.5203; 2.5493] | 2.5614 [2.5468; 2.5760] |
| run2 | 1.0494 [1.0334; 1.0656] | 1.0456 [1.0224; 1.0694] | 0.9048 [0.8677; 0.9435] | 0.8916 [0.8618; 0.9223] | 2.6754 [2.5002; 2.8629] | 2.8075 [2.6075; 3.0228] | 2.7975 [2.6216; 2.9851] | 2.4208 [2.2003; 2.6634] | 2.3853 [2.2126; 2.5714] |
| run3 | 1.0062 [0.9946; 1.0180] | 1.0123 [0.9787; 1.0471] | 0.9410 [0.9176; 0.9650] | 0.9329 [0.9147; 0.9514] | 1.7958 [1.7793; 1.8124] | 1.8069 [1.7888; 1.8252] | 1.8179 [1.7661; 1.8713] | 1.6899 [1.6467; 1.7341] | 1.6752 [1.6423; 1.7088] |

### wild

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0031 [0.9903; 1.0162] | 0.9998 [0.9955; 1.0042] | 1.0067 [0.9957; 1.0179] | 1.0092 [0.9953; 1.0233] | 1.2484 [1.2245; 1.2728] | 1.2524 [1.2257; 1.2796] | 1.2482 [1.2223; 1.2747] | 1.2569 [1.2343; 1.2799] | 1.2599 [1.2466; 1.2733] |
| run2 | 1.0182 [1.0030; 1.0337] | 1.0035 [0.9934; 1.0138] | 0.9990 [0.9823; 1.0160] | 1.0076 [0.9953; 1.0199] | 1.2266 [1.2087; 1.2447] | 1.2489 [1.2323; 1.2658] | 1.2309 [1.2095; 1.2527] | 1.2253 [1.2087; 1.2422] | 1.2358 [1.2182; 1.2537] |
| run3 | 1.0610 [1.0350; 1.0876] | 0.9993 [0.9877; 1.0109] | 1.0013 [0.9887; 1.0142] | 1.0579 [1.0490; 1.0669] | 0.9618 [0.9476; 0.9762] | 1.0204 [0.9924; 1.0492] | 0.9610 [0.9513; 0.9709] | 0.9631 [0.9475; 0.9788] | 1.0174 [1.0046; 1.0304] |

### phase

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 0.9912 [0.9799; 1.0028] | 1.0006 [0.9764; 1.0255] | 0.9966 [0.9863; 1.0071] | 1.0032 [0.9723; 1.0350] | 1.1665 [1.1539; 1.1792] | 1.1563 [1.1482; 1.1644] | 1.1672 [1.1427; 1.1922] | 1.1626 [1.1546; 1.1706] | 1.1701 [1.1370; 1.2043] |
| run2 | 1.0049 [0.9803; 1.0300] | 1.0114 [1.0010; 1.0219] | 1.0166 [0.9970; 1.0366] | 1.0039 [0.9879; 1.0201] | 1.1140 [1.1012; 1.1269] | 1.1194 [1.0921; 1.1474] | 1.1267 [1.1086; 1.1451] | 1.1325 [1.1058; 1.1598] | 1.1183 [1.1023; 1.1345] |
| run3 | 0.9900 [0.9632; 1.0176] | 0.9982 [0.9721; 1.0249] | 0.9873 [0.9640; 1.0112] | 0.9797 [0.9577; 1.0022] | 1.0441 [1.0140; 1.0751] | 1.0337 [1.0151; 1.0526] | 1.0422 [1.0212; 1.0636] | 1.0309 [1.0216; 1.0402] | 1.0229 [1.0118; 1.0341] |

### vecgrow

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0550 [1.0481; 1.0620] | 1.0540 [1.0439; 1.0642] | 1.0008 [0.9882; 1.0136] | 0.9733 [0.9601; 0.9867] | 0.9627 [0.9550; 0.9704] | 1.0157 [1.0052; 1.0262] | 1.0147 [1.0066; 1.0228] | 0.9634 [0.9524; 0.9746] | 0.9370 [0.9263; 0.9478] |
| run2 | 1.0784 [1.0195; 1.1407] | 1.0400 [1.0158; 1.0649] | 1.0106 [0.9977; 1.0237] | 0.9927 [0.9803; 1.0053] | 0.9362 [0.9189; 0.9539] | 1.0096 [0.9525; 1.0701] | 0.9737 [0.9503; 0.9977] | 0.9462 [0.9267; 0.9661] | 0.9294 [0.9118; 0.9474] |
| run3 | 0.9994 [0.9579; 1.0428] | 1.0054 [0.9574; 1.0557] | 0.9766 [0.9442; 1.0101] | 0.9699 [0.9433; 0.9973] | 0.9838 [0.9523; 1.0164] | 0.9833 [0.9340; 1.0352] | 0.9891 [0.9482; 1.0318] | 0.9608 [0.9173; 1.0064] | 0.9543 [0.9305; 0.9786] |

## Peak-RSS ratios

Each entry: paired per-repetition geometric mean [95% CI] of peak_rss ratios.

### large

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 0.7135 [0.7135; 0.7136] | 0.7428 [0.7428; 0.7429] | 1.3776 [1.3775; 1.3777] | 1.2898 [1.2897; 1.2898] | 0.4297 [0.4297; 0.4297] | 0.3066 [0.3066; 0.3066] | 0.3192 [0.3192; 0.3192] | 0.5920 [0.5920; 0.5920] | 0.5543 [0.5542; 0.5543] |
| run2 | 0.7135 [0.7135; 0.7136] | 0.7428 [0.7428; 0.7429] | 1.3776 [1.3775; 1.3776] | 1.2898 [1.2897; 1.2898] | 0.4297 [0.4297; 0.4298] | 0.3066 [0.3066; 0.3066] | 0.3192 [0.3192; 0.3192] | 0.5920 [0.5920; 0.5920] | 0.5543 [0.5542; 0.5543] |
| run3 | 0.7135 [0.7135; 0.7136] | 0.7428 [0.7428; 0.7429] | 1.3776 [1.3775; 1.3776] | 1.2897 [1.2897; 1.2898] | 0.4297 [0.4297; 0.4298] | 0.3066 [0.3066; 0.3066] | 0.3192 [0.3192; 0.3192] | 0.5920 [0.5920; 0.5920] | 0.5543 [0.5542; 0.5543] |

### large_dense

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] | 1.0113 [1.0113; 1.0113] | 1.0000 [1.0000; 1.0000] | 1.0740 [1.0739; 1.0740] | 1.0740 [1.0739; 1.0740] | 1.0740 [1.0740; 1.0740] | 1.0861 [1.0861; 1.0861] | 1.0740 [1.0740; 1.0740] |
| run2 | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] | 1.0113 [1.0112; 1.0113] | 1.0000 [1.0000; 1.0000] | 1.0740 [1.0739; 1.0740] | 1.0740 [1.0739; 1.0740] | 1.0740 [1.0740; 1.0740] | 1.0861 [1.0860; 1.0861] | 1.0740 [1.0740; 1.0740] |
| run3 | 1.0000 [1.0000; 1.0000] | 1.0000 [1.0000; 1.0000] | 1.0113 [1.0112; 1.0113] | 1.0000 [1.0000; 1.0000] | 1.0740 [1.0740; 1.0740] | 1.0740 [1.0740; 1.0740] | 1.0740 [1.0739; 1.0740] | 1.0861 [1.0861; 1.0861] | 1.0740 [1.0739; 1.0740] |

### wild

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.4388 [1.4386; 1.4391] | 0.9999 [0.9996; 1.0001] | 1.0000 [0.9998; 1.0002] | 1.5406 [1.5403; 1.5409] | 0.2831 [0.2831; 0.2832] | 0.4074 [0.4073; 0.4074] | 0.2831 [0.2830; 0.2832] | 0.2831 [0.2831; 0.2832] | 0.4362 [0.4361; 0.4363] |
| run2 | 1.4387 [1.4383; 1.4391] | 1.0000 [0.9996; 1.0004] | 0.9999 [0.9997; 1.0001] | 1.5411 [1.5406; 1.5416] | 0.2831 [0.2830; 0.2832] | 0.4073 [0.4072; 0.4074] | 0.2831 [0.2830; 0.2832] | 0.2831 [0.2830; 0.2831] | 0.4363 [0.4362; 0.4363] |
| run3 | 1.4387 [1.4384; 1.4390] | 1.0001 [0.9999; 1.0003] | 1.0002 [0.9999; 1.0005] | 1.5407 [1.5403; 1.5410] | 0.2831 [0.2831; 0.2832] | 0.4073 [0.4072; 0.4074] | 0.2832 [0.2831; 0.2832] | 0.2832 [0.2831; 0.2832] | 0.4362 [0.4361; 0.4363] |

### phase

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0000 [0.9999; 1.0001] | 1.0001 [0.9999; 1.0002] | 1.0000 [0.9999; 1.0001] | 0.9999 [0.9998; 1.0000] | 0.5741 [0.5740; 0.5741] | 0.5741 [0.5740; 0.5741] | 0.5741 [0.5740; 0.5742] | 0.5741 [0.5740; 0.5741] | 0.5740 [0.5739; 0.5741] |
| run2 | 1.0000 [1.0000; 1.0001] | 1.0000 [0.9999; 1.0002] | 0.9999 [0.9998; 1.0000] | 1.0000 [0.9999; 1.0001] | 0.5741 [0.5740; 0.5741] | 0.5741 [0.5740; 0.5741] | 0.5741 [0.5740; 0.5742] | 0.5741 [0.5740; 0.5741] | 0.5741 [0.5740; 0.5741] |
| run3 | 1.0000 [0.9999; 1.0002] | 1.0001 [0.9999; 1.0002] | 1.0000 [0.9999; 1.0001] | 1.0000 [0.9999; 1.0001] | 0.5741 [0.5740; 0.5741] | 0.5741 [0.5740; 0.5741] | 0.5741 [0.5740; 0.5742] | 0.5741 [0.5740; 0.5741] | 0.5741 [0.5740; 0.5741] |

### vecgrow

| Run | auto2/b | auto4/b | usable8/b | thp2/b | b/mi | auto2/mi | auto4/mi | usable8/mi | thp2/mi |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | 1.0000 [0.9999; 1.0001] | 1.0001 [1.0000; 1.0002] | 1.0691 [1.0690; 1.0691] | 1.0000 [0.9999; 1.0001] | 0.9575 [0.9575; 0.9576] | 0.9575 [0.9575; 0.9576] | 0.9576 [0.9575; 0.9577] | 1.0236 [1.0236; 1.0237] | 0.9575 [0.9574; 0.9576] |
| run2 | 1.0000 [1.0000; 1.0001] | 1.0000 [0.9999; 1.0001] | 1.0690 [1.0690; 1.0691] | 1.0001 [1.0000; 1.0001] | 0.9575 [0.9575; 0.9576] | 0.9576 [0.9575; 0.9576] | 0.9575 [0.9574; 0.9576] | 1.0236 [1.0236; 1.0237] | 0.9576 [0.9575; 0.9577] |
| run3 | 1.0000 [0.9999; 1.0001] | 1.0000 [0.9999; 1.0001] | 1.0689 [1.0689; 1.0690] | 1.0000 [0.9999; 1.0001] | 0.9576 [0.9575; 0.9576] | 0.9575 [0.9575; 0.9576] | 0.9576 [0.9575; 0.9576] | 1.0236 [1.0235; 1.0236] | 0.9576 [0.9575; 0.9576] |

## Per-cell RSS owner guard relative to `b`

Rule per run×scenario×arm, evaluated only for the 4 numerator arms against the default denominator `b` (the guard is not defined against `mi`): `ratio of median peak_rss <= 1.10 OR median delta <= 64 MiB` (both computed on the 12-repetition median peak RSS of the cell; negative deltas satisfy the delta arm). Status `violates` means both conditions are exceeded. This table covers all 60 guard cells.

| Run | Scenario | Arm/b | median ratio | median delta (MiB) | Status |
|---|---|---|---:|---:|---|
| run1 | large | auto2 | 0.7135 | -151.19 | within |
| run1 | large | auto4 | 0.7428 | -135.74 | within |
| run1 | large | usable8 | 1.3776 | +199.30 | violates |
| run1 | large | thp2 | 1.2898 | +152.94 | violates |
| run1 | large_dense | auto2 | 1.0000 | +0.02 | within |
| run1 | large_dense | auto4 | 1.0000 | -0.00 | within |
| run1 | large_dense | usable8 | 1.0113 | +21.94 | within |
| run1 | large_dense | thp2 | 1.0000 | +0.02 | within |
| run1 | wild | auto2 | 1.4388 | +52.28 | within |
| run1 | wild | auto4 | 0.9999 | -0.02 | within |
| run1 | wild | usable8 | 1.0000 | +0.01 | within |
| run1 | wild | thp2 | 1.5406 | +64.40 | violates |
| run1 | phase | auto2 | 1.0000 | +0.00 | within |
| run1 | phase | auto4 | 1.0000 | +0.01 | within |
| run1 | phase | usable8 | 1.0000 | +0.00 | within |
| run1 | phase | thp2 | 1.0000 | -0.01 | within |
| run1 | vecgrow | auto2 | 1.0000 | +0.00 | within |
| run1 | vecgrow | auto4 | 1.0001 | +0.02 | within |
| run1 | vecgrow | usable8 | 1.0691 | +19.96 | within |
| run1 | vecgrow | thp2 | 1.0000 | -0.01 | within |
| run2 | large | auto2 | 0.7135 | -151.20 | within |
| run2 | large | auto4 | 0.7429 | -135.72 | within |
| run2 | large | usable8 | 1.3776 | +199.29 | violates |
| run2 | large | thp2 | 1.2898 | +152.95 | violates |
| run2 | large_dense | auto2 | 1.0000 | -0.02 | within |
| run2 | large_dense | auto4 | 1.0000 | +0.02 | within |
| run2 | large_dense | usable8 | 1.0113 | +21.90 | within |
| run2 | large_dense | thp2 | 1.0000 | +0.01 | within |
| run2 | wild | auto2 | 1.4386 | +52.25 | within |
| run2 | wild | auto4 | 1.0000 | -0.01 | within |
| run2 | wild | usable8 | 0.9999 | -0.02 | within |
| run2 | wild | thp2 | 1.5408 | +64.43 | violates |
| run2 | phase | auto2 | 1.0000 | -0.00 | within |
| run2 | phase | auto4 | 1.0000 | +0.02 | within |
| run2 | phase | usable8 | 0.9999 | -0.03 | within |
| run2 | phase | thp2 | 0.9999 | -0.02 | within |
| run2 | vecgrow | auto2 | 1.0000 | +0.01 | within |
| run2 | vecgrow | auto4 | 1.0000 | +0.01 | within |
| run2 | vecgrow | usable8 | 1.0691 | +19.97 | within |
| run2 | vecgrow | thp2 | 1.0001 | +0.02 | within |
| run3 | large | auto2 | 0.7135 | -151.21 | within |
| run3 | large | auto4 | 0.7429 | -135.72 | within |
| run3 | large | usable8 | 1.3776 | +199.29 | violates |
| run3 | large | thp2 | 1.2897 | +152.93 | violates |
| run3 | large_dense | auto2 | 1.0000 | -0.02 | within |
| run3 | large_dense | auto4 | 1.0000 | -0.03 | within |
| run3 | large_dense | usable8 | 1.0112 | +21.87 | within |
| run3 | large_dense | thp2 | 1.0000 | -0.02 | within |
| run3 | wild | auto2 | 1.4387 | +52.26 | within |
| run3 | wild | auto4 | 1.0000 | +0.00 | within |
| run3 | wild | usable8 | 1.0001 | +0.01 | within |
| run3 | wild | thp2 | 1.5406 | +64.40 | violates |
| run3 | phase | auto2 | 1.0001 | +0.03 | within |
| run3 | phase | auto4 | 1.0001 | +0.03 | within |
| run3 | phase | usable8 | 1.0000 | +0.01 | within |
| run3 | phase | thp2 | 1.0000 | +0.01 | within |
| run3 | vecgrow | auto2 | 1.0000 | -0.01 | within |
| run3 | vecgrow | auto4 | 1.0000 | -0.00 | within |
| run3 | vecgrow | usable8 | 1.0689 | +19.93 | within |
| run3 | vecgrow | thp2 | 1.0000 | +0.00 | within |

Threshold-boundary cells (median delta within a small margin above the 64 MiB arm, still exceeding it): run1 wild thp2 median delta 67532800.0 bytes (64.40 MiB, ratio of median peak_rss 1.5406); run2 wild thp2 median delta 67559424.0 bytes (64.43 MiB, ratio of median peak_rss 1.5408); run3 wild thp2 median delta 67532800.0 bytes (64.40 MiB, ratio of median peak_rss 1.5406).

## Per-label medians for `large`, `large_dense`, `wild`

Median over 12 repetitions per run and label; RSS and anon-huge are bytes; the anon-huge share is median(anon_huge_peak) / median(peak_rss).

| Run | Scenario | Label | ns_per_op (ns/op) | peak_rss (bytes) | anon_huge_peak (bytes) | anon-huge share of peak_rss | faults (count) | kernel_ms (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| run1 | large | b | 4809.91 | 553439232 | 534773760 | 96.63% | 4414 | 60 |
| run1 | large | auto2 | 3749.62 | 394903552 | 377487360 | 95.59% | 4021.5 | 50 |
| run1 | large | auto4 | 4095.2 | 411109376 | 392167424 | 95.39% | 4414 | 60 |
| run1 | large | usable8 | 6142.33 | 762419200 | 746586112 | 97.92% | 3832 | 70 |
| run1 | large | thp2 | 5596.81 | 713811968 | 698351616 | 97.83% | 3687 | 70 |
| run1 | large | mi | 7195.25 | 1287882752 | 1283457024 | 99.66% | 840.5 | 70 |
| run2 | large | b | 3695.8 | 553437184 | 534773760 | 96.63% | 4411.5 | 40 |
| run2 | large | auto2 | 2826.04 | 394891264 | 377487360 | 95.59% | 4020 | 40 |
| run2 | large | auto4 | 3037.47 | 411121664 | 392167424 | 95.39% | 4414 | 40 |
| run2 | large | usable8 | 4737.75 | 762406912 | 746586112 | 97.92% | 3830 | 60 |
| run2 | large | thp2 | 4259.02 | 713814016 | 698351616 | 97.83% | 3687 | 50 |
| run2 | large | mi | 5594.85 | 1287874560 | 1283457024 | 99.66% | 841 | 50 |
| run3 | large | b | 10214.8 | 553439232 | 534773760 | 96.63% | 4412 | 100 |
| run3 | large | auto2 | 7374.48 | 394883072 | 377487360 | 95.59% | 4019 | 70 |
| run3 | large | auto4 | 7834.19 | 411125760 | 392167424 | 95.39% | 4413.5 | 80 |
| run3 | large | usable8 | 13700.6 | 762406912 | 746586112 | 97.92% | 3830 | 140 |
| run3 | large | thp2 | 12441.3 | 713797632 | 698351616 | 97.84% | 3687 | 125 |
| run3 | large | mi | 19005.9 | 1287858176 | 1283457024 | 99.66% | 839.5 | 190 |
| run1 | large_dense | b | 55697.4 | 2038534144 | 1291845632 | 63.37% | 203913 | 535 |
| run1 | large_dense | auto2 | 57640.9 | 2038550528 | 1354760192 | 66.46% | 213111 | 550 |
| run1 | large_dense | auto4 | 56661 | 2038532096 | 1300234240 | 63.78% | 206978 | 540 |
| run1 | large_dense | usable8 | 47420.3 | 2061537280 | 1503657984 | 72.94% | 149138 | 445 |
| run1 | large_dense | thp2 | 47835.6 | 2038554624 | 1480589312 | 72.63% | 152302 | 440 |
| run1 | large_dense | mi | 18683.1 | 1898147840 | 1893728256 | 99.77% | 1132 | 100 |
| run2 | large_dense | b | 42536.8 | 2038542336 | 1291845632 | 63.37% | 203912 | 400 |
| run2 | large_dense | auto2 | 44283.7 | 2038525952 | 1354760192 | 66.46% | 213110 | 410 |
| run2 | large_dense | auto4 | 44432.1 | 2038566912 | 1300234240 | 63.78% | 206977 | 410 |
| run2 | large_dense | usable8 | 37884.9 | 2061504512 | 1503657984 | 72.94% | 149138 | 330 |
| run2 | large_dense | thp2 | 38229.8 | 2038552576 | 1480589312 | 72.63% | 152300 | 330 |
| run2 | large_dense | mi | 14797.6 | 1898145792 | 1893728256 | 99.77% | 1130 | 80 |
| run3 | large_dense | b | 73743.2 | 2038564864 | 1291845632 | 63.37% | 203911 | 620 |
| run3 | large_dense | auto2 | 74236.1 | 2038548480 | 1354760192 | 66.46% | 213110 | 630 |
| run3 | large_dense | auto4 | 73895.5 | 2038530048 | 1300234240 | 63.78% | 206978 | 630 |
| run3 | large_dense | usable8 | 68657.6 | 2061492224 | 1503657984 | 72.94% | 149136 | 575 |
| run3 | large_dense | thp2 | 68328.8 | 2038540288 | 1480589312 | 72.63% | 152300 | 570 |
| run3 | large_dense | mi | 41231.2 | 1898143744 | 1893728256 | 99.77% | 1130 | 280 |
| run1 | wild | b | 23.524 | 124911616 | 92274688 | 73.87% | 8955 | 60 |
| run1 | wild | auto2 | 23.5965 | 179728384 | 148897792 | 82.85% | 8137 | 60 |
| run1 | wild | auto4 | 23.549 | 124895232 | 92274688 | 73.88% | 8954.5 | 60 |
| run1 | wild | usable8 | 23.7195 | 124917760 | 92274688 | 73.87% | 8952 | 60 |
| run1 | wild | thp2 | 23.652 | 192444416 | 163577856 | 85.00% | 7846 | 60 |
| run1 | wild | mi | 18.7655 | 441210880 | 436207616 | 98.87% | 795 | 30 |
| run2 | wild | b | 13.3205 | 124917760 | 92274688 | 73.87% | 8954 | 40 |
| run2 | wild | auto2 | 13.479 | 179707904 | 148897792 | 82.86% | 8135 | 40 |
| run2 | wild | auto4 | 13.2865 | 124911616 | 92274688 | 73.87% | 8953.5 | 40 |
| run2 | wild | usable8 | 13.1325 | 124899328 | 92274688 | 73.88% | 8952 | 40 |
| run2 | wild | thp2 | 13.427 | 192477184 | 163577856 | 84.99% | 7846 | 40 |
| run2 | wild | mi | 10.8215 | 441188352 | 436207616 | 98.87% | 794 | 20 |
| run3 | wild | b | 18.796 | 124915712 | 92274688 | 73.87% | 8952 | 40 |
| run3 | wild | auto2 | 19.6375 | 179716096 | 148897792 | 82.85% | 8135.5 | 40 |
| run3 | wild | auto4 | 18.7255 | 124917760 | 92274688 | 73.87% | 8952 | 40 |
| run3 | wild | usable8 | 18.707 | 124930048 | 92274688 | 73.86% | 8952.5 | 35 |
| run3 | wild | thp2 | 19.7905 | 192448512 | 163577856 | 85.00% | 7845.5 | 40 |
| run3 | wild | mi | 19.336 | 441194496 | 436207616 | 98.87% | 793 | 60 |

## Auto advice activation and control/learning telemetry

Telemetry counts advice-wrapper attempts and submitted bytes per origin, not allocation operations. Medians are given both over all telemetry records of the arm (denominator = all M records) and over the active records only (denominator = the N of M records with a nonzero attempt count). `resident_pages` / `sampled_pages` are cumulative per-run counter increments collected by `note_group_counter` (`fetch_add`), not gauges; they are reported as raw counts with the telemetry-record count as denominator, without a derived percentage. Learning rows are per-group estimator states: `e`/`m`/`share` are before/after state pairs on the Q31 scale (denominator 2147483648); `applied`/`dropped` are monotone-counter deltas.

| Arm | Records (M) | alloc attempts | alloc submitted bytes | alloc median attempts (all M) | alloc median bytes (all M) | alloc median attempts (active N of M) | alloc median bytes (active N of M) | alloc active records (N of M) | alloc active scenarios | realloc_move attempts | realloc_move submitted bytes | realloc_move median attempts (all M) | realloc_move median bytes (all M) | realloc_move median attempts (active N of M) | realloc_move median bytes (active N of M) | realloc_move active records (N of M) | realloc_move active scenario | advised_bytes_delta total | charged_bytes_delta total |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| auto2 | 180 | 9504 | 101091115008 | 29 | 60817408 | 99 | 943718400 | 108 of 180 | large/large_dense/wild | 360 | 9512681472 | 0 | 0 | 10 | 264241152 | 36 of 180 | vecgrow | 110603796480 | 0 |
| auto4 | 180 | 7272 | 107961384960 | 0 | 0 | 101 | 1499463680 | 72 of 180 | large/large_dense | 360 | 9512681472 | 0 | 0 | 10 | 264241152 | 36 of 180 | vecgrow | 117474066432 | 0 |

| Arm | Request-size group | selections | premise_failures | valid_observations | invalidated_remote_reclaim | invalidated_realloc | errors | resident_pages (cumulative increment) | sampled_pages (cumulative increment) | records with applied_delta > 0 (N of M) | records with share_after < 1.0 (N of M) | records with share_after == 0 (N of M) | share before | share after (min-max) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---|
| auto2 | g1 [1,8) MiB | 468 | 0 | 468 | 0 | 0 | 0 | 129060 | 368640 | 108 of 180 | 72 of 180 | 0 of 180 | 1.0000 | 0.2969-1.0000 |
| auto2 | g2 [8,32) MiB | 828 | 0 | 828 | 0 | 0 | 0 | 2064384 | 4718592 | 72 of 180 | 36 of 180 | 36 of 180 | 1.0000 | 0.0000-1.0000 |
| auto2 | g3 [32,128) MiB | 36 | 0 | 36 | 0 | 0 | 0 | 294912 | 294912 | 36 of 180 | 0 of 180 | 0 of 180 | 1.0000 | 1.0000-1.0000 |
| auto4 | g1 [1,8) MiB | 324 | 0 | 324 | 0 | 0 | 0 | 202752 | 460800 | 72 of 180 | 36 of 180 | 0 of 180 | 1.0000 | 0.2966-1.0000 |
| auto4 | g2 [8,32) MiB | 648 | 0 | 648 | 0 | 0 | 0 | 1179648 | 2820096 | 72 of 180 | 36 of 180 | 36 of 180 | 1.0000 | 0.0000-1.0000 |
| auto4 | g3 [32,128) MiB | 36 | 0 | 36 | 0 | 0 | 0 | 294912 | 294912 | 36 of 180 | 0 of 180 | 0 of 180 | 1.0000 | 1.0000-1.0000 |

## Auto telemetry per run x scenario x arm (30 cells)

Each cell is one run x scenario x Auto arm: records with `auto_telemetry` out of the loaded matrix cell (N of M, M = 12 repetitions), advice attempts and submitted bytes per origin (alloc-origin and realloc_move-origin rows are reported separately; both origins are included, as separate columns), control columns summed over all six request-size groups (exact columns: selections, premise_failures, valid_observations, invalidated_remote_reclaim, invalidated_realloc, errors, resident_pages, sampled_pages), and the share_after minimum-maximum across all six groups on the Q31 scale (denominator 2147483648 = 100 percent). Resident/sampled pages are cumulative counter increments, no percentage is derived. `advice.alloc.attempts` counts attempted positive advice only, not every eligible fresh reservation: a chosen no-THP control returns before the advice counter is reached, and a non-selected path whose rounded advice extent is zero also returns before it (`advise_fresh_large.rs`, control selection precedes the learned-share advice). Control selections are not expressed as a percentage of eligible blocks: controls among the eligibility denominator are not instrumented.

| Run | Scenario | Arm | records with auto_telemetry (N of M) | alloc attempts | alloc submitted bytes | realloc_move attempts | realloc_move submitted bytes | selections | premise_failures | valid_observations | invalidated_remote_reclaim | invalidated_realloc | errors | resident_pages (cumulative) | sampled_pages (cumulative) | share_after min-max (Q31) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| run1 | large | auto2 | 12 of 12 | 1188 | 11324620800 | 0 | 0 | 216 | 0 | 216 | 0 | 0 | 0 | 12 | 940032 | 0-2147483648 |
| run1 | large | auto4 | 12 of 12 | 1152 | 14042529792 | 0 | 0 | 180 | 0 | 180 | 0 | 0 | 0 | 0 | 632832 | 0-2147483648 |
| run1 | large_dense | auto2 | 12 of 12 | 1632 | 21642608640 | 0 | 0 | 168 | 0 | 168 | 0 | 0 | 0 | 731136 | 731136 | 2147483648-2147483648 |
| run1 | large_dense | auto4 | 12 of 12 | 1272 | 21944598528 | 0 | 0 | 144 | 0 | 144 | 0 | 0 | 0 | 460800 | 460800 | 2147483648-2147483648 |
| run1 | wild | auto2 | 12 of 12 | 348 | 729808896 | 0 | 0 | 48 | 0 | 48 | 0 | 0 | 0 | 0 | 24576 | 849346560-2147483648 |
| run1 | wild | auto4 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run1 | phase | auto2 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run1 | phase | auto4 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run1 | vecgrow | auto2 | 12 of 12 | 0 | 0 | 120 | 3170893824 | 12 | 0 | 12 | 0 | 0 | 0 | 98304 | 98304 | 2147483648-2147483648 |
| run1 | vecgrow | auto4 | 12 of 12 | 0 | 0 | 120 | 3170893824 | 12 | 0 | 12 | 0 | 0 | 0 | 98304 | 98304 | 2147483648-2147483648 |
| run2 | large | auto2 | 12 of 12 | 1188 | 11324620800 | 0 | 0 | 216 | 0 | 216 | 0 | 0 | 0 | 12 | 940032 | 0-2147483648 |
| run2 | large | auto4 | 12 of 12 | 1152 | 14042529792 | 0 | 0 | 180 | 0 | 180 | 0 | 0 | 0 | 0 | 632832 | 0-2147483648 |
| run2 | large_dense | auto2 | 12 of 12 | 1632 | 21642608640 | 0 | 0 | 168 | 0 | 168 | 0 | 0 | 0 | 731136 | 731136 | 2147483648-2147483648 |
| run2 | large_dense | auto4 | 12 of 12 | 1272 | 21944598528 | 0 | 0 | 144 | 0 | 144 | 0 | 0 | 0 | 460800 | 460800 | 2147483648-2147483648 |
| run2 | wild | auto2 | 12 of 12 | 348 | 729808896 | 0 | 0 | 48 | 0 | 48 | 0 | 0 | 0 | 0 | 24576 | 849346560-2147483648 |
| run2 | wild | auto4 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run2 | phase | auto2 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run2 | phase | auto4 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run2 | vecgrow | auto2 | 12 of 12 | 0 | 0 | 120 | 3170893824 | 12 | 0 | 12 | 0 | 0 | 0 | 98304 | 98304 | 2147483648-2147483648 |
| run2 | vecgrow | auto4 | 12 of 12 | 0 | 0 | 120 | 3170893824 | 12 | 0 | 12 | 0 | 0 | 0 | 98304 | 98304 | 2147483648-2147483648 |
| run3 | large | auto2 | 12 of 12 | 1188 | 11324620800 | 0 | 0 | 216 | 0 | 216 | 0 | 0 | 0 | 12 | 940032 | 0-2147483648 |
| run3 | large | auto4 | 12 of 12 | 1152 | 14042529792 | 0 | 0 | 180 | 0 | 180 | 0 | 0 | 0 | 0 | 632832 | 0-2147483648 |
| run3 | large_dense | auto2 | 12 of 12 | 1632 | 21642608640 | 0 | 0 | 168 | 0 | 168 | 0 | 0 | 0 | 731136 | 731136 | 2147483648-2147483648 |
| run3 | large_dense | auto4 | 12 of 12 | 1272 | 21944598528 | 0 | 0 | 144 | 0 | 144 | 0 | 0 | 0 | 460800 | 460800 | 2147483648-2147483648 |
| run3 | wild | auto2 | 12 of 12 | 348 | 729808896 | 0 | 0 | 48 | 0 | 48 | 0 | 0 | 0 | 0 | 24576 | 849346560-2147483648 |
| run3 | wild | auto4 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run3 | phase | auto2 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run3 | phase | auto4 | 12 of 12 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2147483648-2147483648 |
| run3 | vecgrow | auto2 | 12 of 12 | 0 | 0 | 120 | 3170893824 | 12 | 0 | 12 | 0 | 0 | 0 | 98304 | 98304 | 2147483648-2147483648 |
| run3 | vecgrow | auto4 | 12 of 12 | 0 | 0 | 120 | 3170893824 | 12 | 0 | 12 | 0 | 0 | 0 | 98304 | 98304 | 2147483648-2147483648 |

Derived per-run Auto telemetry totals (asserted against the loaded matrix): run1 120 records, run2 120 records, run3 120 records; overall 360 Auto telemetry records.


Telemetry is present exactly on the auto2/auto4 records (60 per label per run, 180 per label total) and absent from every b/usable8/thp2/mi record; the b arm has no auto_telemetry, so there is no telemetry baseline for b (its counters are structurally absent, not zero).
