# P323B summary — corrected-repeat MT judge across six runs, four CPU models

Derived by `p323b_summary.py` (standard library only) from the committed
per-run reducer `summary.csv` (52 cells per run) and `data/machine.txt`,
compared against the old P323 summary `docs/perf/p323/p323_summary_all.csv`.

Ratio definition: every point is **Sefer/mimalloc normalized time** — the
numerator is Sefer's per-unit time (xmalloc: ns per completed payload; cache
cases: ns per written byte via `write_ops`) and the denominator is mimalloc's
same per-unit time, so **below 1.0 = Sefer faster**. Ensemble point =
exp(mean over seeds of per-seed mean log of six permutation-paired rep ratios);
95% interval = seed-cluster bootstrap (10,000 resamples, random.Random(321)).
LOSS iff 16 seeds AND point > 1.03 AND bootstrap lower > 1; `candidate` =
16 seeds and not a loss.

Fixed facts asserted by the script: exactly 52 cells per run with the same
cell set as the old report; **0 LOSS in 312 ensembles** over the six runs;
**no point reaches or exceeds 1.03** in any run.

## Per run: host, ensembles, LOSS, extrema

| run | host | cells | LOSS | points >= 1.03 | points >= 1 | points >= 0.95 | median point | lowest point (cell) | highest point (cell) |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| run1 | AMD EPYC 7763 64-Core Processor | 52 | 0 | 0 | 3 | 11 | 0.7257 | 0.5881 (cache-thrash:line-isolated::4:1) | 1.0051 (xmalloc:queue:fixed64:2) |
| run2 | AMD EPYC 7763 64-Core Processor | 52 | 0 | 0 | 4 | 11 | 0.7398 | 0.5715 (cache-thrash:line-isolated::1:1) | 1.0033 (xmalloc:queue:fixed64:4) |
| run3 | AMD EPYC 9V45 96-Core Processor | 52 | 0 | 0 | 4 | 12 | 0.8365 | 0.5208 (cache-thrash:line-isolated::4:1) | 1.0122 (xmalloc:queue:fixed64:4) |
| run4 | Intel(R) Xeon(R) Platinum 8573C | 52 | 0 | 0 | 3 | 11 | 0.8049 | 0.4237 (xmalloc:remote:fixed64:4) | 1.0044 (xmalloc:queue:fixed64:4) |
| run5 | AMD EPYC 7763 64-Core Processor | 52 | 0 | 0 | 2 | 12 | 0.7305 | 0.5997 (cache-thrash:native-layout::4:1) | 1.0130 (xmalloc:queue:mixed:2) |
| run6 | AMD EPYC 9V74 80-Core Processor | 52 | 0 | 0 | 2 | 12 | 0.7660 | 0.5422 (xmalloc:local:fixed64:4) | 1.0019 (xmalloc:queue:mixed:2) |

Total: 312 ensembles (6 runs x 52 cells), 0 LOSS, 0 points >= 1.03.

Overall extrema and queue-control range (asserted exact): the lowest
point anywhere is 0.4237 (`xmalloc:remote:fixed64:4`, run4) and the highest is 1.0130 (`xmalloc:queue:mixed:2`, run5);
the 36 allocation-free `xmalloc:queue` controls (numerator Sefer
per-unit time, denominator mimalloc per-unit time) span 0.9920 (`xmalloc:queue:mixed:1`,
run1) to 1.0130 (`xmalloc:queue:mixed:2`, run5).

Per-seed flags: 13 `losses.jsonl` lines across the six runs, all
per-seed CI-lower-bound flags (decision != LOSS; no ensemble is
flagged) — asserted by the script.

## Old-to-new comparisons, exact CPU-model matches

Only runs on a CPU model that also appears in the old P323 data are
compared: the three new AMD EPYC 7763 runs (run1, run2, run5) against the
old 7763 run1, and the new AMD EPYC 9V45 run3 against the old 9V45 run3.
Diff = new point − old point (negative = Sefer improved further relative
to mimalloc). The 95% CI shown is the NEW run's bootstrap interval.
The old Intel(R) Xeon(R) 6975P-C (old run2) has no repeat counterpart;
the new Intel(R) Xeon(R) Platinum 8573C (run4) and AMD EPYC 9V74 (run6)
have no old counterpart and get new-point tables only.

### AMD EPYC 7763 64-Core Processor: new run1 vs old run1

| cell | case | T | old point | new point | diff | new 95% CI |
|---|---|---:|---:|---:|---:|---|
| cache-scratch:line-isolated::1:1 | cache-scratch | 1 | 0.6228 | 0.6600 | +0.0372 | [0.6203; 0.7034] |
| cache-scratch:line-isolated::1:16 | cache-scratch | 1 | 0.7595 | 0.7473 | -0.0122 | [0.6965; 0.7987] |
| cache-scratch:line-isolated::1:8 | cache-scratch | 1 | 0.6955 | 0.7098 | +0.0143 | [0.6576; 0.7623] |
| cache-scratch:line-isolated::2:1 | cache-scratch | 2 | 0.8626 | 0.9267 | +0.0641 | [0.8869; 0.9589] |
| cache-scratch:line-isolated::2:16 | cache-scratch | 2 | 0.9219 | 0.9726 | +0.0507 | [0.9575; 0.9857] |
| cache-scratch:line-isolated::2:8 | cache-scratch | 2 | 0.8770 | 0.9516 | +0.0746 | [0.9273; 0.9726] |
| cache-scratch:line-isolated::4:1 | cache-scratch | 4 | 0.5983 | 0.7591 | +0.1608 | [0.6974; 0.8227] |
| cache-scratch:line-isolated::4:16 | cache-scratch | 4 | 0.6695 | 0.7139 | +0.0445 | [0.6873; 0.7434] |
| cache-scratch:line-isolated::4:8 | cache-scratch | 4 | 0.6220 | 0.6908 | +0.0688 | [0.6456; 0.7397] |
| cache-scratch:native-layout::1:1 | cache-scratch | 1 | 0.6332 | 0.6695 | +0.0363 | [0.6255; 0.7136] |
| cache-scratch:native-layout::1:16 | cache-scratch | 1 | 0.7443 | 0.8085 | +0.0642 | [0.7618; 0.8504] |
| cache-scratch:native-layout::1:8 | cache-scratch | 1 | 0.6485 | 0.7132 | +0.0647 | [0.6567; 0.7733] |
| cache-scratch:native-layout::2:1 | cache-scratch | 2 | 0.8550 | 0.9296 | +0.0745 | [0.8937; 0.9602] |
| cache-scratch:native-layout::2:16 | cache-scratch | 2 | 0.9236 | 0.9702 | +0.0466 | [0.9579; 0.9823] |
| cache-scratch:native-layout::2:8 | cache-scratch | 2 | 0.8768 | 0.9304 | +0.0536 | [0.9047; 0.9528] |
| cache-scratch:native-layout::4:1 | cache-scratch | 4 | 0.5882 | 0.7506 | +0.1624 | [0.6845; 0.8215] |
| cache-scratch:native-layout::4:16 | cache-scratch | 4 | 0.6494 | 0.7066 | +0.0572 | [0.6823; 0.7312] |
| cache-scratch:native-layout::4:8 | cache-scratch | 4 | 0.6216 | 0.7086 | +0.0870 | [0.6729; 0.7472] |
| cache-thrash:line-isolated::1:1 | cache-thrash | 1 | 0.5562 | 0.6671 | +0.1109 | [0.6220; 0.7187] |
| cache-thrash:line-isolated::1:16 | cache-thrash | 1 | 0.7091 | 0.6651 | -0.0441 | [0.6150; 0.7184] |
| cache-thrash:line-isolated::1:8 | cache-thrash | 1 | 0.6534 | 0.6734 | +0.0200 | [0.6294; 0.7170] |
| cache-thrash:line-isolated::2:1 | cache-thrash | 2 | 0.8968 | 0.8646 | -0.0322 | [0.8345; 0.8948] |
| cache-thrash:line-isolated::2:16 | cache-thrash | 2 | 0.9548 | 0.9667 | +0.0119 | [0.9550; 0.9764] |
| cache-thrash:line-isolated::2:8 | cache-thrash | 2 | 0.9188 | 0.9241 | +0.0053 | [0.9059; 0.9412] |
| cache-thrash:line-isolated::4:1 | cache-thrash | 4 | 0.6684 | 0.5881 | -0.0803 | [0.5495; 0.6329] |
| cache-thrash:line-isolated::4:16 | cache-thrash | 4 | 0.7154 | 0.6856 | -0.0298 | [0.6578; 0.7158] |
| cache-thrash:line-isolated::4:8 | cache-thrash | 4 | 0.6919 | 0.6616 | -0.0303 | [0.6255; 0.7011] |
| cache-thrash:native-layout::1:1 | cache-thrash | 1 | 0.6025 | 0.6318 | +0.0293 | [0.5822; 0.6864] |
| cache-thrash:native-layout::1:16 | cache-thrash | 1 | 0.7014 | 0.6573 | -0.0440 | [0.6092; 0.7073] |
| cache-thrash:native-layout::1:8 | cache-thrash | 1 | 0.6558 | 0.6563 | +0.0005 | [0.6230; 0.6906] |
| cache-thrash:native-layout::2:1 | cache-thrash | 2 | 0.8954 | 0.8690 | -0.0265 | [0.8425; 0.8940] |
| cache-thrash:native-layout::2:16 | cache-thrash | 2 | 0.9555 | 0.9622 | +0.0068 | [0.9508; 0.9724] |
| cache-thrash:native-layout::2:8 | cache-thrash | 2 | 0.9350 | 0.9165 | -0.0185 | [0.8946; 0.9353] |
| cache-thrash:native-layout::4:1 | cache-thrash | 4 | 0.6880 | 0.6187 | -0.0692 | [0.5729; 0.6717] |
| cache-thrash:native-layout::4:16 | cache-thrash | 4 | 0.7123 | 0.6913 | -0.0210 | [0.6666; 0.7192] |
| cache-thrash:native-layout::4:8 | cache-thrash | 4 | 0.6758 | 0.6613 | -0.0145 | [0.6252; 0.7030] |
| xmalloc:local:fixed64:1 | xmalloc | 1 | 0.7107 | 0.7351 | +0.0244 | [0.7099; 0.7601] |
| xmalloc:local:fixed64:2 | xmalloc | 2 | 0.8705 | 0.8603 | -0.0102 | [0.8148; 0.9008] |
| xmalloc:local:fixed64:4 | xmalloc | 4 | 0.5946 | 0.6091 | +0.0145 | [0.5841; 0.6365] |
| xmalloc:local:mixed:1 | xmalloc | 1 | 0.6835 | 0.6839 | +0.0004 | [0.6608; 0.7073] |
| xmalloc:local:mixed:2 | xmalloc | 2 | 0.7657 | 0.7163 | -0.0494 | [0.6767; 0.7539] |
| xmalloc:local:mixed:4 | xmalloc | 4 | 0.5754 | 0.5959 | +0.0204 | [0.5772; 0.6160] |
| xmalloc:queue:fixed64:1 | xmalloc | 1 | 1.0024 | 1.0047 | +0.0023 | [0.9857; 1.0275] |
| xmalloc:queue:fixed64:2 | xmalloc | 2 | 0.9976 | 1.0051 | +0.0074 | [0.9995; 1.0138] |
| xmalloc:queue:fixed64:4 | xmalloc | 4 | 0.9987 | 0.9951 | -0.0036 | [0.9786; 1.0057] |
| xmalloc:queue:mixed:1 | xmalloc | 1 | 0.9943 | 0.9920 | -0.0024 | [0.9790; 1.0006] |
| xmalloc:queue:mixed:2 | xmalloc | 2 | 1.0010 | 0.9990 | -0.0020 | [0.9954; 1.0025] |
| xmalloc:queue:mixed:4 | xmalloc | 4 | 0.9859 | 1.0007 | +0.0149 | [0.9788; 1.0177] |
| xmalloc:remote:fixed64:2 | xmalloc | 2 | 0.9205 | 0.9347 | +0.0142 | [0.8744; 0.9870] |
| xmalloc:remote:fixed64:4 | xmalloc | 4 | 0.6019 | 0.6197 | +0.0178 | [0.5909; 0.6496] |
| xmalloc:remote:mixed:2 | xmalloc | 2 | 0.8529 | 0.8737 | +0.0207 | [0.8252; 0.9191] |
| xmalloc:remote:mixed:4 | xmalloc | 4 | 0.6150 | 0.6129 | -0.0021 | [0.5946; 0.6294] |

### AMD EPYC 7763 64-Core Processor: new run2 vs old run1

| cell | case | T | old point | new point | diff | new 95% CI |
|---|---|---:|---:|---:|---:|---|
| cache-scratch:line-isolated::1:1 | cache-scratch | 1 | 0.6228 | 0.6791 | +0.0564 | [0.6261; 0.7350] |
| cache-scratch:line-isolated::1:16 | cache-scratch | 1 | 0.7595 | 0.7682 | +0.0087 | [0.7178; 0.8194] |
| cache-scratch:line-isolated::1:8 | cache-scratch | 1 | 0.6955 | 0.7076 | +0.0121 | [0.6545; 0.7639] |
| cache-scratch:line-isolated::2:1 | cache-scratch | 2 | 0.8626 | 0.9471 | +0.0846 | [0.9100; 0.9827] |
| cache-scratch:line-isolated::2:16 | cache-scratch | 2 | 0.9219 | 0.9763 | +0.0544 | [0.9625; 0.9878] |
| cache-scratch:line-isolated::2:8 | cache-scratch | 2 | 0.8770 | 0.9417 | +0.0647 | [0.9177; 0.9625] |
| cache-scratch:line-isolated::4:1 | cache-scratch | 4 | 0.5983 | 0.7657 | +0.1674 | [0.6903; 0.8457] |
| cache-scratch:line-isolated::4:16 | cache-scratch | 4 | 0.6695 | 0.6984 | +0.0290 | [0.6696; 0.7302] |
| cache-scratch:line-isolated::4:8 | cache-scratch | 4 | 0.6220 | 0.6728 | +0.0508 | [0.6169; 0.7392] |
| cache-scratch:native-layout::1:1 | cache-scratch | 1 | 0.6332 | 0.7187 | +0.0855 | [0.6719; 0.7686] |
| cache-scratch:native-layout::1:16 | cache-scratch | 1 | 0.7443 | 0.7150 | -0.0293 | [0.6598; 0.7729] |
| cache-scratch:native-layout::1:8 | cache-scratch | 1 | 0.6485 | 0.6800 | +0.0315 | [0.6278; 0.7351] |
| cache-scratch:native-layout::2:1 | cache-scratch | 2 | 0.8550 | 0.9023 | +0.0473 | [0.8621; 0.9385] |
| cache-scratch:native-layout::2:16 | cache-scratch | 2 | 0.9236 | 0.9812 | +0.0576 | [0.9695; 0.9920] |
| cache-scratch:native-layout::2:8 | cache-scratch | 2 | 0.8768 | 0.9540 | +0.0772 | [0.9244; 0.9775] |
| cache-scratch:native-layout::4:1 | cache-scratch | 4 | 0.5882 | 0.7697 | +0.1815 | [0.6973; 0.8480] |
| cache-scratch:native-layout::4:16 | cache-scratch | 4 | 0.6494 | 0.7410 | +0.0916 | [0.7072; 0.7790] |
| cache-scratch:native-layout::4:8 | cache-scratch | 4 | 0.6216 | 0.7136 | +0.0919 | [0.6745; 0.7570] |
| cache-thrash:line-isolated::1:1 | cache-thrash | 1 | 0.5562 | 0.5715 | +0.0154 | [0.5376; 0.6147] |
| cache-thrash:line-isolated::1:16 | cache-thrash | 1 | 0.7091 | 0.6392 | -0.0700 | [0.5952; 0.6869] |
| cache-thrash:line-isolated::1:8 | cache-thrash | 1 | 0.6534 | 0.6241 | -0.0293 | [0.6000; 0.6475] |
| cache-thrash:line-isolated::2:1 | cache-thrash | 2 | 0.8968 | 0.8545 | -0.0424 | [0.8200; 0.8914] |
| cache-thrash:line-isolated::2:16 | cache-thrash | 2 | 0.9548 | 0.9653 | +0.0105 | [0.9569; 0.9732] |
| cache-thrash:line-isolated::2:8 | cache-thrash | 2 | 0.9188 | 0.9150 | -0.0038 | [0.8898; 0.9351] |
| cache-thrash:line-isolated::4:1 | cache-thrash | 4 | 0.6684 | 0.6782 | +0.0098 | [0.6251; 0.7355] |
| cache-thrash:line-isolated::4:16 | cache-thrash | 4 | 0.7154 | 0.7068 | -0.0086 | [0.6708; 0.7474] |
| cache-thrash:line-isolated::4:8 | cache-thrash | 4 | 0.6919 | 0.6617 | -0.0302 | [0.6260; 0.6983] |
| cache-thrash:native-layout::1:1 | cache-thrash | 1 | 0.6025 | 0.6171 | +0.0146 | [0.5775; 0.6606] |
| cache-thrash:native-layout::1:16 | cache-thrash | 1 | 0.7014 | 0.6913 | -0.0101 | [0.6502; 0.7322] |
| cache-thrash:native-layout::1:8 | cache-thrash | 1 | 0.6558 | 0.6535 | -0.0023 | [0.6123; 0.6977] |
| cache-thrash:native-layout::2:1 | cache-thrash | 2 | 0.8954 | 0.8601 | -0.0353 | [0.8265; 0.8937] |
| cache-thrash:native-layout::2:16 | cache-thrash | 2 | 0.9555 | 0.9671 | +0.0117 | [0.9569; 0.9765] |
| cache-thrash:native-layout::2:8 | cache-thrash | 2 | 0.9350 | 0.9169 | -0.0181 | [0.8970; 0.9326] |
| cache-thrash:native-layout::4:1 | cache-thrash | 4 | 0.6880 | 0.5764 | -0.1116 | [0.5306; 0.6297] |
| cache-thrash:native-layout::4:16 | cache-thrash | 4 | 0.7123 | 0.6915 | -0.0208 | [0.6595; 0.7267] |
| cache-thrash:native-layout::4:8 | cache-thrash | 4 | 0.6758 | 0.6449 | -0.0309 | [0.6124; 0.6795] |
| xmalloc:local:fixed64:1 | xmalloc | 1 | 0.7107 | 0.7385 | +0.0278 | [0.7137; 0.7627] |
| xmalloc:local:fixed64:2 | xmalloc | 2 | 0.8705 | 0.8617 | -0.0088 | [0.8145; 0.9036] |
| xmalloc:local:fixed64:4 | xmalloc | 4 | 0.5946 | 0.5934 | -0.0012 | [0.5688; 0.6197] |
| xmalloc:local:mixed:1 | xmalloc | 1 | 0.6835 | 0.6855 | +0.0020 | [0.6544; 0.7207] |
| xmalloc:local:mixed:2 | xmalloc | 2 | 0.7657 | 0.8166 | +0.0509 | [0.7919; 0.8374] |
| xmalloc:local:mixed:4 | xmalloc | 4 | 0.5754 | 0.5864 | +0.0109 | [0.5743; 0.5988] |
| xmalloc:queue:fixed64:1 | xmalloc | 1 | 1.0024 | 1.0005 | -0.0020 | [0.9939; 1.0069] |
| xmalloc:queue:fixed64:2 | xmalloc | 2 | 0.9976 | 0.9972 | -0.0005 | [0.9873; 1.0043] |
| xmalloc:queue:fixed64:4 | xmalloc | 4 | 0.9987 | 1.0033 | +0.0046 | [0.9925; 1.0168] |
| xmalloc:queue:mixed:1 | xmalloc | 1 | 0.9943 | 0.9996 | +0.0052 | [0.9978; 1.0016] |
| xmalloc:queue:mixed:2 | xmalloc | 2 | 1.0010 | 1.0015 | +0.0005 | [0.9973; 1.0054] |
| xmalloc:queue:mixed:4 | xmalloc | 4 | 0.9859 | 1.0011 | +0.0152 | [0.9921; 1.0120] |
| xmalloc:remote:fixed64:2 | xmalloc | 2 | 0.9205 | 0.9351 | +0.0145 | [0.8837; 0.9791] |
| xmalloc:remote:fixed64:4 | xmalloc | 4 | 0.6019 | 0.5798 | -0.0221 | [0.5578; 0.6037] |
| xmalloc:remote:mixed:2 | xmalloc | 2 | 0.8529 | 0.7894 | -0.0635 | [0.7508; 0.8283] |
| xmalloc:remote:mixed:4 | xmalloc | 4 | 0.6150 | 0.6053 | -0.0097 | [0.5936; 0.6168] |

### AMD EPYC 9V45 96-Core Processor: new run3 vs old run3

| cell | case | T | old point | new point | diff | new 95% CI |
|---|---|---:|---:|---:|---:|---|
| cache-scratch:line-isolated::1:1 | cache-scratch | 1 | 0.6395 | 0.7104 | +0.0709 | [0.6604; 0.7608] |
| cache-scratch:line-isolated::1:16 | cache-scratch | 1 | 0.8740 | 0.9113 | +0.0373 | [0.8823; 0.9380] |
| cache-scratch:line-isolated::1:8 | cache-scratch | 1 | 0.8332 | 0.8661 | +0.0329 | [0.8350; 0.8969] |
| cache-scratch:line-isolated::2:1 | cache-scratch | 2 | 0.8042 | 0.9152 | +0.1110 | [0.8765; 0.9494] |
| cache-scratch:line-isolated::2:16 | cache-scratch | 2 | 0.9524 | 0.9771 | +0.0248 | [0.9633; 0.9878] |
| cache-scratch:line-isolated::2:8 | cache-scratch | 2 | 0.9337 | 0.9589 | +0.0252 | [0.9361; 0.9760] |
| cache-scratch:line-isolated::4:1 | cache-scratch | 4 | 0.4711 | 0.6733 | +0.2022 | [0.6101; 0.7375] |
| cache-scratch:line-isolated::4:16 | cache-scratch | 4 | 0.6680 | 0.7189 | +0.0509 | [0.6947; 0.7446] |
| cache-scratch:line-isolated::4:8 | cache-scratch | 4 | 0.5770 | 0.7214 | +0.1444 | [0.6736; 0.7689] |
| cache-scratch:native-layout::1:1 | cache-scratch | 1 | 0.6499 | 0.7032 | +0.0533 | [0.6565; 0.7507] |
| cache-scratch:native-layout::1:16 | cache-scratch | 1 | 0.8703 | 0.9000 | +0.0297 | [0.8731; 0.9269] |
| cache-scratch:native-layout::1:8 | cache-scratch | 1 | 0.8446 | 0.8373 | -0.0073 | [0.8053; 0.8701] |
| cache-scratch:native-layout::2:1 | cache-scratch | 2 | 0.8093 | 0.8945 | +0.0853 | [0.8464; 0.9426] |
| cache-scratch:native-layout::2:16 | cache-scratch | 2 | 0.9562 | 0.9808 | +0.0246 | [0.9644; 0.9933] |
| cache-scratch:native-layout::2:8 | cache-scratch | 2 | 0.9300 | 0.9619 | +0.0319 | [0.9372; 0.9814] |
| cache-scratch:native-layout::4:1 | cache-scratch | 4 | 0.4969 | 0.7116 | +0.2147 | [0.6451; 0.7830] |
| cache-scratch:native-layout::4:16 | cache-scratch | 4 | 0.6698 | 0.7120 | +0.0422 | [0.6857; 0.7394] |
| cache-scratch:native-layout::4:8 | cache-scratch | 4 | 0.5733 | 0.7030 | +0.1297 | [0.6543; 0.7517] |
| cache-thrash:line-isolated::1:1 | cache-thrash | 1 | 0.5658 | 0.6527 | +0.0869 | [0.6262; 0.6856] |
| cache-thrash:line-isolated::1:16 | cache-thrash | 1 | 0.8829 | 0.8641 | -0.0187 | [0.8415; 0.8869] |
| cache-thrash:line-isolated::1:8 | cache-thrash | 1 | 0.8496 | 0.8490 | -0.0006 | [0.8361; 0.8620] |
| cache-thrash:line-isolated::2:1 | cache-thrash | 2 | 0.8341 | 0.8672 | +0.0331 | [0.8291; 0.9030] |
| cache-thrash:line-isolated::2:16 | cache-thrash | 2 | 0.9654 | 0.9587 | -0.0067 | [0.9479; 0.9678] |
| cache-thrash:line-isolated::2:8 | cache-thrash | 2 | 0.9240 | 0.9362 | +0.0121 | [0.9205; 0.9494] |
| cache-thrash:line-isolated::4:1 | cache-thrash | 4 | 0.4663 | 0.5208 | +0.0545 | [0.4787; 0.5680] |
| cache-thrash:line-isolated::4:16 | cache-thrash | 4 | 0.7544 | 0.7445 | -0.0099 | [0.7217; 0.7677] |
| cache-thrash:line-isolated::4:8 | cache-thrash | 4 | 0.6554 | 0.6321 | -0.0233 | [0.6027; 0.6621] |
| cache-thrash:native-layout::1:1 | cache-thrash | 1 | 0.5734 | 0.6245 | +0.0511 | [0.6030; 0.6469] |
| cache-thrash:native-layout::1:16 | cache-thrash | 1 | 0.8772 | 0.8826 | +0.0054 | [0.8414; 0.9307] |
| cache-thrash:native-layout::1:8 | cache-thrash | 1 | 0.8399 | 0.8274 | -0.0125 | [0.8118; 0.8409] |
| cache-thrash:native-layout::2:1 | cache-thrash | 2 | 0.7973 | 0.8356 | +0.0383 | [0.7901; 0.8773] |
| cache-thrash:native-layout::2:16 | cache-thrash | 2 | 0.9566 | 0.9659 | +0.0093 | [0.9554; 0.9745] |
| cache-thrash:native-layout::2:8 | cache-thrash | 2 | 0.9350 | 0.9333 | -0.0017 | [0.9158; 0.9487] |
| cache-thrash:native-layout::4:1 | cache-thrash | 4 | 0.4754 | 0.6206 | +0.1452 | [0.5621; 0.6848] |
| cache-thrash:native-layout::4:16 | cache-thrash | 4 | 0.7135 | 0.7527 | +0.0392 | [0.7325; 0.7731] |
| cache-thrash:native-layout::4:8 | cache-thrash | 4 | 0.6080 | 0.6465 | +0.0386 | [0.6062; 0.6927] |
| xmalloc:local:fixed64:1 | xmalloc | 1 | 0.8659 | 0.8305 | -0.0355 | [0.8020; 0.8591] |
| xmalloc:local:fixed64:2 | xmalloc | 2 | 0.8443 | 0.8012 | -0.0431 | [0.7088; 0.8957] |
| xmalloc:local:fixed64:4 | xmalloc | 4 | 0.6485 | 0.6471 | -0.0014 | [0.6133; 0.6812] |
| xmalloc:local:mixed:1 | xmalloc | 1 | 0.7021 | 0.7107 | +0.0085 | [0.6881; 0.7311] |
| xmalloc:local:mixed:2 | xmalloc | 2 | 0.7350 | 0.7475 | +0.0125 | [0.6992; 0.7921] |
| xmalloc:local:mixed:4 | xmalloc | 4 | 0.5557 | 0.5596 | +0.0040 | [0.5396; 0.5791] |
| xmalloc:queue:fixed64:1 | xmalloc | 1 | 0.9952 | 1.0017 | +0.0065 | [0.9975; 1.0074] |
| xmalloc:queue:fixed64:2 | xmalloc | 2 | 1.0002 | 1.0061 | +0.0059 | [0.9932; 1.0288] |
| xmalloc:queue:fixed64:4 | xmalloc | 4 | 1.0057 | 1.0122 | +0.0065 | [0.9885; 1.0431] |
| xmalloc:queue:mixed:1 | xmalloc | 1 | 0.9974 | 0.9996 | +0.0022 | [0.9974; 1.0018] |
| xmalloc:queue:mixed:2 | xmalloc | 2 | 0.9994 | 1.0009 | +0.0014 | [0.9167; 1.0927] |
| xmalloc:queue:mixed:4 | xmalloc | 4 | 1.0078 | 0.9965 | -0.0112 | [0.9789; 1.0053] |
| xmalloc:remote:fixed64:2 | xmalloc | 2 | 0.8303 | 0.8404 | +0.0101 | [0.7845; 0.8926] |
| xmalloc:remote:fixed64:4 | xmalloc | 4 | 0.5957 | 0.6080 | +0.0124 | [0.5756; 0.6406] |
| xmalloc:remote:mixed:2 | xmalloc | 2 | 0.8983 | 0.8947 | -0.0035 | [0.8452; 0.9423] |
| xmalloc:remote:mixed:4 | xmalloc | 4 | 0.5768 | 0.6040 | +0.0272 | [0.5455; 0.6735] |

### AMD EPYC 7763 64-Core Processor: new run5 vs old run1

| cell | case | T | old point | new point | diff | new 95% CI |
|---|---|---:|---:|---:|---:|---|
| cache-scratch:line-isolated::1:1 | cache-scratch | 1 | 0.6228 | 0.6712 | +0.0485 | [0.6241; 0.7241] |
| cache-scratch:line-isolated::1:16 | cache-scratch | 1 | 0.7595 | 0.7367 | -0.0228 | [0.6699; 0.8018] |
| cache-scratch:line-isolated::1:8 | cache-scratch | 1 | 0.6955 | 0.7301 | +0.0346 | [0.6862; 0.7763] |
| cache-scratch:line-isolated::2:1 | cache-scratch | 2 | 0.8626 | 0.9268 | +0.0643 | [0.8864; 0.9677] |
| cache-scratch:line-isolated::2:16 | cache-scratch | 2 | 0.9219 | 0.9740 | +0.0520 | [0.9639; 0.9831] |
| cache-scratch:line-isolated::2:8 | cache-scratch | 2 | 0.8770 | 0.9516 | +0.0746 | [0.9253; 0.9727] |
| cache-scratch:line-isolated::4:1 | cache-scratch | 4 | 0.5983 | 0.7815 | +0.1833 | [0.7088; 0.8588] |
| cache-scratch:line-isolated::4:16 | cache-scratch | 4 | 0.6695 | 0.7120 | +0.0425 | [0.6780; 0.7488] |
| cache-scratch:line-isolated::4:8 | cache-scratch | 4 | 0.6220 | 0.6909 | +0.0689 | [0.6396; 0.7498] |
| cache-scratch:native-layout::1:1 | cache-scratch | 1 | 0.6332 | 0.6670 | +0.0338 | [0.6175; 0.7222] |
| cache-scratch:native-layout::1:16 | cache-scratch | 1 | 0.7443 | 0.7147 | -0.0296 | [0.6630; 0.7672] |
| cache-scratch:native-layout::1:8 | cache-scratch | 1 | 0.6485 | 0.6879 | +0.0394 | [0.6287; 0.7500] |
| cache-scratch:native-layout::2:1 | cache-scratch | 2 | 0.8550 | 0.9399 | +0.0848 | [0.9121; 0.9699] |
| cache-scratch:native-layout::2:16 | cache-scratch | 2 | 0.9236 | 0.9728 | +0.0492 | [0.9579; 0.9849] |
| cache-scratch:native-layout::2:8 | cache-scratch | 2 | 0.8768 | 0.9553 | +0.0784 | [0.9352; 0.9739] |
| cache-scratch:native-layout::4:1 | cache-scratch | 4 | 0.5882 | 0.7422 | +0.1541 | [0.6633; 0.8265] |
| cache-scratch:native-layout::4:16 | cache-scratch | 4 | 0.6494 | 0.6888 | +0.0394 | [0.6631; 0.7157] |
| cache-scratch:native-layout::4:8 | cache-scratch | 4 | 0.6216 | 0.7310 | +0.1093 | [0.6847; 0.7821] |
| cache-thrash:line-isolated::1:1 | cache-thrash | 1 | 0.5562 | 0.6198 | +0.0636 | [0.5778; 0.6647] |
| cache-thrash:line-isolated::1:16 | cache-thrash | 1 | 0.7091 | 0.6716 | -0.0375 | [0.6146; 0.7304] |
| cache-thrash:line-isolated::1:8 | cache-thrash | 1 | 0.6534 | 0.6644 | +0.0110 | [0.6257; 0.7021] |
| cache-thrash:line-isolated::2:1 | cache-thrash | 2 | 0.8968 | 0.8754 | -0.0215 | [0.8389; 0.9080] |
| cache-thrash:line-isolated::2:16 | cache-thrash | 2 | 0.9548 | 0.9668 | +0.0120 | [0.9506; 0.9778] |
| cache-thrash:line-isolated::2:8 | cache-thrash | 2 | 0.9188 | 0.9309 | +0.0121 | [0.9073; 0.9490] |
| cache-thrash:line-isolated::4:1 | cache-thrash | 4 | 0.6684 | 0.6344 | -0.0341 | [0.5767; 0.7021] |
| cache-thrash:line-isolated::4:16 | cache-thrash | 4 | 0.7154 | 0.6831 | -0.0323 | [0.6601; 0.7088] |
| cache-thrash:line-isolated::4:8 | cache-thrash | 4 | 0.6919 | 0.6318 | -0.0601 | [0.6007; 0.6664] |
| cache-thrash:native-layout::1:1 | cache-thrash | 1 | 0.6025 | 0.6214 | +0.0189 | [0.5756; 0.6736] |
| cache-thrash:native-layout::1:16 | cache-thrash | 1 | 0.7014 | 0.7265 | +0.0251 | [0.6851; 0.7666] |
| cache-thrash:native-layout::1:8 | cache-thrash | 1 | 0.6558 | 0.6778 | +0.0220 | [0.6388; 0.7167] |
| cache-thrash:native-layout::2:1 | cache-thrash | 2 | 0.8954 | 0.8466 | -0.0489 | [0.8086; 0.8801] |
| cache-thrash:native-layout::2:16 | cache-thrash | 2 | 0.9555 | 0.9630 | +0.0075 | [0.9435; 0.9773] |
| cache-thrash:native-layout::2:8 | cache-thrash | 2 | 0.9350 | 0.9351 | +0.0001 | [0.9197; 0.9524] |
| cache-thrash:native-layout::4:1 | cache-thrash | 4 | 0.6880 | 0.5997 | -0.0882 | [0.5616; 0.6399] |
| cache-thrash:native-layout::4:16 | cache-thrash | 4 | 0.7123 | 0.6850 | -0.0273 | [0.6575; 0.7156] |
| cache-thrash:native-layout::4:8 | cache-thrash | 4 | 0.6758 | 0.6364 | -0.0395 | [0.6006; 0.6744] |
| xmalloc:local:fixed64:1 | xmalloc | 1 | 0.7107 | 0.7321 | +0.0214 | [0.7064; 0.7586] |
| xmalloc:local:fixed64:2 | xmalloc | 2 | 0.8705 | 0.7999 | -0.0707 | [0.7365; 0.8590] |
| xmalloc:local:fixed64:4 | xmalloc | 4 | 0.5946 | 0.6268 | +0.0321 | [0.5967; 0.6582] |
| xmalloc:local:mixed:1 | xmalloc | 1 | 0.6835 | 0.6949 | +0.0114 | [0.6699; 0.7197] |
| xmalloc:local:mixed:2 | xmalloc | 2 | 0.7657 | 0.7215 | -0.0442 | [0.6893; 0.7515] |
| xmalloc:local:mixed:4 | xmalloc | 4 | 0.5754 | 0.6082 | +0.0328 | [0.5852; 0.6324] |
| xmalloc:queue:fixed64:1 | xmalloc | 1 | 1.0024 | 0.9940 | -0.0085 | [0.9813; 1.0025] |
| xmalloc:queue:fixed64:2 | xmalloc | 2 | 0.9976 | 0.9979 | +0.0003 | [0.9916; 1.0024] |
| xmalloc:queue:fixed64:4 | xmalloc | 4 | 0.9987 | 0.9952 | -0.0036 | [0.9843; 1.0026] |
| xmalloc:queue:mixed:1 | xmalloc | 1 | 0.9943 | 1.0008 | +0.0064 | [0.9982; 1.0047] |
| xmalloc:queue:mixed:2 | xmalloc | 2 | 1.0010 | 1.0130 | +0.0120 | [0.9967; 1.0487] |
| xmalloc:queue:mixed:4 | xmalloc | 4 | 0.9859 | 0.9956 | +0.0097 | [0.9819; 1.0019] |
| xmalloc:remote:fixed64:2 | xmalloc | 2 | 0.9205 | 0.9367 | +0.0162 | [0.8868; 0.9799] |
| xmalloc:remote:fixed64:4 | xmalloc | 4 | 0.6019 | 0.6416 | +0.0397 | [0.6087; 0.6765] |
| xmalloc:remote:mixed:2 | xmalloc | 2 | 0.8529 | 0.8697 | +0.0168 | [0.8325; 0.9048] |
| xmalloc:remote:mixed:4 | xmalloc | 4 | 0.6150 | 0.6188 | +0.0038 | [0.6046; 0.6333] |

### T=1 cells only (single-threaded), old vs new on matched hosts

| cell | case | old run | old point | new run | new point | diff | new 95% CI |
|---|---|---|---:|---|---:|---:|---|
| cache-scratch:line-isolated::1:1 | cache-scratch | run1 | 0.6228 | run1 | 0.6600 | +0.0372 | [0.6203; 0.7034] |
| cache-scratch:line-isolated::1:16 | cache-scratch | run1 | 0.7595 | run1 | 0.7473 | -0.0122 | [0.6965; 0.7987] |
| cache-scratch:line-isolated::1:8 | cache-scratch | run1 | 0.6955 | run1 | 0.7098 | +0.0143 | [0.6576; 0.7623] |
| cache-scratch:native-layout::1:1 | cache-scratch | run1 | 0.6332 | run1 | 0.6695 | +0.0363 | [0.6255; 0.7136] |
| cache-scratch:native-layout::1:16 | cache-scratch | run1 | 0.7443 | run1 | 0.8085 | +0.0642 | [0.7618; 0.8504] |
| cache-scratch:native-layout::1:8 | cache-scratch | run1 | 0.6485 | run1 | 0.7132 | +0.0647 | [0.6567; 0.7733] |
| cache-thrash:line-isolated::1:1 | cache-thrash | run1 | 0.5562 | run1 | 0.6671 | +0.1109 | [0.6220; 0.7187] |
| cache-thrash:line-isolated::1:16 | cache-thrash | run1 | 0.7091 | run1 | 0.6651 | -0.0441 | [0.6150; 0.7184] |
| cache-thrash:line-isolated::1:8 | cache-thrash | run1 | 0.6534 | run1 | 0.6734 | +0.0200 | [0.6294; 0.7170] |
| cache-thrash:native-layout::1:1 | cache-thrash | run1 | 0.6025 | run1 | 0.6318 | +0.0293 | [0.5822; 0.6864] |
| cache-thrash:native-layout::1:16 | cache-thrash | run1 | 0.7014 | run1 | 0.6573 | -0.0440 | [0.6092; 0.7073] |
| cache-thrash:native-layout::1:8 | cache-thrash | run1 | 0.6558 | run1 | 0.6563 | +0.0005 | [0.6230; 0.6906] |
| xmalloc:local:fixed64:1 | xmalloc | run1 | 0.7107 | run1 | 0.7351 | +0.0244 | [0.7099; 0.7601] |
| xmalloc:local:mixed:1 | xmalloc | run1 | 0.6835 | run1 | 0.6839 | +0.0004 | [0.6608; 0.7073] |
| xmalloc:queue:fixed64:1 | xmalloc | run1 | 1.0024 | run1 | 1.0047 | +0.0023 | [0.9857; 1.0275] |
| xmalloc:queue:mixed:1 | xmalloc | run1 | 0.9943 | run1 | 0.9920 | -0.0024 | [0.9790; 1.0006] |
| cache-scratch:line-isolated::1:1 | cache-scratch | run1 | 0.6228 | run2 | 0.6791 | +0.0564 | [0.6261; 0.7350] |
| cache-scratch:line-isolated::1:16 | cache-scratch | run1 | 0.7595 | run2 | 0.7682 | +0.0087 | [0.7178; 0.8194] |
| cache-scratch:line-isolated::1:8 | cache-scratch | run1 | 0.6955 | run2 | 0.7076 | +0.0121 | [0.6545; 0.7639] |
| cache-scratch:native-layout::1:1 | cache-scratch | run1 | 0.6332 | run2 | 0.7187 | +0.0855 | [0.6719; 0.7686] |
| cache-scratch:native-layout::1:16 | cache-scratch | run1 | 0.7443 | run2 | 0.7150 | -0.0293 | [0.6598; 0.7729] |
| cache-scratch:native-layout::1:8 | cache-scratch | run1 | 0.6485 | run2 | 0.6800 | +0.0315 | [0.6278; 0.7351] |
| cache-thrash:line-isolated::1:1 | cache-thrash | run1 | 0.5562 | run2 | 0.5715 | +0.0154 | [0.5376; 0.6147] |
| cache-thrash:line-isolated::1:16 | cache-thrash | run1 | 0.7091 | run2 | 0.6392 | -0.0700 | [0.5952; 0.6869] |
| cache-thrash:line-isolated::1:8 | cache-thrash | run1 | 0.6534 | run2 | 0.6241 | -0.0293 | [0.6000; 0.6475] |
| cache-thrash:native-layout::1:1 | cache-thrash | run1 | 0.6025 | run2 | 0.6171 | +0.0146 | [0.5775; 0.6606] |
| cache-thrash:native-layout::1:16 | cache-thrash | run1 | 0.7014 | run2 | 0.6913 | -0.0101 | [0.6502; 0.7322] |
| cache-thrash:native-layout::1:8 | cache-thrash | run1 | 0.6558 | run2 | 0.6535 | -0.0023 | [0.6123; 0.6977] |
| xmalloc:local:fixed64:1 | xmalloc | run1 | 0.7107 | run2 | 0.7385 | +0.0278 | [0.7137; 0.7627] |
| xmalloc:local:mixed:1 | xmalloc | run1 | 0.6835 | run2 | 0.6855 | +0.0020 | [0.6544; 0.7207] |
| xmalloc:queue:fixed64:1 | xmalloc | run1 | 1.0024 | run2 | 1.0005 | -0.0020 | [0.9939; 1.0069] |
| xmalloc:queue:mixed:1 | xmalloc | run1 | 0.9943 | run2 | 0.9996 | +0.0052 | [0.9978; 1.0016] |
| cache-scratch:line-isolated::1:1 | cache-scratch | run3 | 0.6395 | run3 | 0.7104 | +0.0709 | [0.6604; 0.7608] |
| cache-scratch:line-isolated::1:16 | cache-scratch | run3 | 0.8740 | run3 | 0.9113 | +0.0373 | [0.8823; 0.9380] |
| cache-scratch:line-isolated::1:8 | cache-scratch | run3 | 0.8332 | run3 | 0.8661 | +0.0329 | [0.8350; 0.8969] |
| cache-scratch:native-layout::1:1 | cache-scratch | run3 | 0.6499 | run3 | 0.7032 | +0.0533 | [0.6565; 0.7507] |
| cache-scratch:native-layout::1:16 | cache-scratch | run3 | 0.8703 | run3 | 0.9000 | +0.0297 | [0.8731; 0.9269] |
| cache-scratch:native-layout::1:8 | cache-scratch | run3 | 0.8446 | run3 | 0.8373 | -0.0073 | [0.8053; 0.8701] |
| cache-thrash:line-isolated::1:1 | cache-thrash | run3 | 0.5658 | run3 | 0.6527 | +0.0869 | [0.6262; 0.6856] |
| cache-thrash:line-isolated::1:16 | cache-thrash | run3 | 0.8829 | run3 | 0.8641 | -0.0187 | [0.8415; 0.8869] |
| cache-thrash:line-isolated::1:8 | cache-thrash | run3 | 0.8496 | run3 | 0.8490 | -0.0006 | [0.8361; 0.8620] |
| cache-thrash:native-layout::1:1 | cache-thrash | run3 | 0.5734 | run3 | 0.6245 | +0.0511 | [0.6030; 0.6469] |
| cache-thrash:native-layout::1:16 | cache-thrash | run3 | 0.8772 | run3 | 0.8826 | +0.0054 | [0.8414; 0.9307] |
| cache-thrash:native-layout::1:8 | cache-thrash | run3 | 0.8399 | run3 | 0.8274 | -0.0125 | [0.8118; 0.8409] |
| xmalloc:local:fixed64:1 | xmalloc | run3 | 0.8659 | run3 | 0.8305 | -0.0355 | [0.8020; 0.8591] |
| xmalloc:local:mixed:1 | xmalloc | run3 | 0.7021 | run3 | 0.7107 | +0.0085 | [0.6881; 0.7311] |
| xmalloc:queue:fixed64:1 | xmalloc | run3 | 0.9952 | run3 | 1.0017 | +0.0065 | [0.9975; 1.0074] |
| xmalloc:queue:mixed:1 | xmalloc | run3 | 0.9974 | run3 | 0.9996 | +0.0022 | [0.9974; 1.0018] |
| cache-scratch:line-isolated::1:1 | cache-scratch | run1 | 0.6228 | run5 | 0.6712 | +0.0485 | [0.6241; 0.7241] |
| cache-scratch:line-isolated::1:16 | cache-scratch | run1 | 0.7595 | run5 | 0.7367 | -0.0228 | [0.6699; 0.8018] |
| cache-scratch:line-isolated::1:8 | cache-scratch | run1 | 0.6955 | run5 | 0.7301 | +0.0346 | [0.6862; 0.7763] |
| cache-scratch:native-layout::1:1 | cache-scratch | run1 | 0.6332 | run5 | 0.6670 | +0.0338 | [0.6175; 0.7222] |
| cache-scratch:native-layout::1:16 | cache-scratch | run1 | 0.7443 | run5 | 0.7147 | -0.0296 | [0.6630; 0.7672] |
| cache-scratch:native-layout::1:8 | cache-scratch | run1 | 0.6485 | run5 | 0.6879 | +0.0394 | [0.6287; 0.7500] |
| cache-thrash:line-isolated::1:1 | cache-thrash | run1 | 0.5562 | run5 | 0.6198 | +0.0636 | [0.5778; 0.6647] |
| cache-thrash:line-isolated::1:16 | cache-thrash | run1 | 0.7091 | run5 | 0.6716 | -0.0375 | [0.6146; 0.7304] |
| cache-thrash:line-isolated::1:8 | cache-thrash | run1 | 0.6534 | run5 | 0.6644 | +0.0110 | [0.6257; 0.7021] |
| cache-thrash:native-layout::1:1 | cache-thrash | run1 | 0.6025 | run5 | 0.6214 | +0.0189 | [0.5756; 0.6736] |
| cache-thrash:native-layout::1:16 | cache-thrash | run1 | 0.7014 | run5 | 0.7265 | +0.0251 | [0.6851; 0.7666] |
| cache-thrash:native-layout::1:8 | cache-thrash | run1 | 0.6558 | run5 | 0.6778 | +0.0220 | [0.6388; 0.7167] |
| xmalloc:local:fixed64:1 | xmalloc | run1 | 0.7107 | run5 | 0.7321 | +0.0214 | [0.7064; 0.7586] |
| xmalloc:local:mixed:1 | xmalloc | run1 | 0.6835 | run5 | 0.6949 | +0.0114 | [0.6699; 0.7197] |
| xmalloc:queue:fixed64:1 | xmalloc | run1 | 1.0024 | run5 | 0.9940 | -0.0085 | [0.9813; 1.0025] |
| xmalloc:queue:mixed:1 | xmalloc | run1 | 0.9943 | run5 | 1.0008 | +0.0064 | [0.9982; 1.0047] |

### Matched-pair mean diffs (new point minus old point; numerator Sefer per-unit time, denominator mimalloc per-unit time, both sides)

| new run | old run | mean diff, all 52 cells | mean diff, 16 T=1 cells | largest T=1 diff (cell) |
|---|---|---:|---:|---|
| run1 | run1 | +0.0191 | +0.0189 | +0.1109 (`cache-thrash:line-isolated::1:1`) |
| run2 | run1 | +0.0161 | +0.0073 | +0.0855 (`cache-scratch:native-layout::1:1`) |
| run3 | run3 | +0.0336 | +0.0194 | +0.0869 (`cache-thrash:line-isolated::1:1`) |
| run5 | run1 | +0.0185 | +0.0149 | +0.0636 (`cache-thrash:line-isolated::1:1`) |

## Saved cells: point >= 0.95 (weakest Sefer advantages, closest to parity)

| run | host | cells with point >= 0.95 |
|---|---|---|
| run1 | AMD EPYC 7763 64-Core Processor | `xmalloc:queue:fixed64:2` 1.0051; `xmalloc:queue:fixed64:1` 1.0047; `xmalloc:queue:mixed:4` 1.0007; `xmalloc:queue:mixed:2` 0.9990; `xmalloc:queue:fixed64:4` 0.9951; `xmalloc:queue:mixed:1` 0.9920; `cache-scratch:line-isolated::2:16` 0.9726; `cache-scratch:native-layout::2:16` 0.9702; `cache-thrash:line-isolated::2:16` 0.9667; `cache-thrash:native-layout::2:16` 0.9622; `cache-scratch:line-isolated::2:8` 0.9516 |
| run2 | AMD EPYC 7763 64-Core Processor | `xmalloc:queue:fixed64:4` 1.0033; `xmalloc:queue:mixed:2` 1.0015; `xmalloc:queue:mixed:4` 1.0011; `xmalloc:queue:fixed64:1` 1.0005; `xmalloc:queue:mixed:1` 0.9996; `xmalloc:queue:fixed64:2` 0.9972; `cache-scratch:native-layout::2:16` 0.9812; `cache-scratch:line-isolated::2:16` 0.9763; `cache-thrash:native-layout::2:16` 0.9671; `cache-thrash:line-isolated::2:16` 0.9653; `cache-scratch:native-layout::2:8` 0.9540 |
| run3 | AMD EPYC 9V45 96-Core Processor | `xmalloc:queue:fixed64:4` 1.0122; `xmalloc:queue:fixed64:2` 1.0061; `xmalloc:queue:fixed64:1` 1.0017; `xmalloc:queue:mixed:2` 1.0009; `xmalloc:queue:mixed:1` 0.9996; `xmalloc:queue:mixed:4` 0.9965; `cache-scratch:native-layout::2:16` 0.9808; `cache-scratch:line-isolated::2:16` 0.9771; `cache-thrash:native-layout::2:16` 0.9659; `cache-scratch:native-layout::2:8` 0.9619; `cache-scratch:line-isolated::2:8` 0.9589; `cache-thrash:line-isolated::2:16` 0.9587 |
| run4 | Intel(R) Xeon(R) Platinum 8573C | `xmalloc:queue:fixed64:4` 1.0044; `xmalloc:queue:fixed64:2` 1.0018; `xmalloc:queue:fixed64:1` 1.0001; `xmalloc:queue:mixed:2` 0.9981; `xmalloc:queue:mixed:1` 0.9971; `xmalloc:queue:mixed:4` 0.9965; `cache-scratch:native-layout::2:16` 0.9817; `cache-scratch:native-layout::2:8` 0.9773; `cache-scratch:line-isolated::2:16` 0.9696; `cache-scratch:line-isolated::2:8` 0.9677; `cache-scratch:line-isolated::2:1` 0.9525 |
| run5 | AMD EPYC 7763 64-Core Processor | `xmalloc:queue:mixed:2` 1.0130; `xmalloc:queue:mixed:1` 1.0008; `xmalloc:queue:fixed64:2` 0.9979; `xmalloc:queue:mixed:4` 0.9956; `xmalloc:queue:fixed64:4` 0.9952; `xmalloc:queue:fixed64:1` 0.9940; `cache-scratch:line-isolated::2:16` 0.9740; `cache-scratch:native-layout::2:16` 0.9728; `cache-thrash:line-isolated::2:16` 0.9668; `cache-thrash:native-layout::2:16` 0.9630; `cache-scratch:native-layout::2:8` 0.9553; `cache-scratch:line-isolated::2:8` 0.9516 |
| run6 | AMD EPYC 9V74 80-Core Processor | `xmalloc:queue:mixed:2` 1.0019; `xmalloc:queue:fixed64:1` 1.0006; `xmalloc:queue:mixed:1` 0.9992; `xmalloc:queue:fixed64:2` 0.9982; `xmalloc:queue:fixed64:4` 0.9970; `xmalloc:queue:mixed:4` 0.9954; `cache-scratch:line-isolated::2:16` 0.9781; `cache-scratch:native-layout::2:16` 0.9766; `cache-scratch:line-isolated::2:8` 0.9685; `cache-thrash:line-isolated::2:16` 0.9637; `cache-thrash:native-layout::2:16` 0.9545; `cache-scratch:native-layout::2:8` 0.9523 |

## Largest old-to-new shifts (matched hosts, by |diff| over all 52 cells)

| rank | new run | old run | cell | old point | new point | diff |
|---:|---|---|---|---:|---:|---:|
| 1 | run3 | run3 | cache-scratch:native-layout::4:1 | 0.4969 | 0.7116 | +0.2147 |
| 2 | run3 | run3 | cache-scratch:line-isolated::4:1 | 0.4711 | 0.6733 | +0.2022 |
| 3 | run5 | run1 | cache-scratch:line-isolated::4:1 | 0.5983 | 0.7815 | +0.1833 |
| 4 | run2 | run1 | cache-scratch:native-layout::4:1 | 0.5882 | 0.7697 | +0.1815 |
| 5 | run2 | run1 | cache-scratch:line-isolated::4:1 | 0.5983 | 0.7657 | +0.1674 |
| 6 | run1 | run1 | cache-scratch:native-layout::4:1 | 0.5882 | 0.7506 | +0.1624 |
| 7 | run1 | run1 | cache-scratch:line-isolated::4:1 | 0.5983 | 0.7591 | +0.1608 |
| 8 | run5 | run1 | cache-scratch:native-layout::4:1 | 0.5882 | 0.7422 | +0.1541 |
| 9 | run3 | run3 | cache-thrash:native-layout::4:1 | 0.4754 | 0.6206 | +0.1452 |
| 10 | run3 | run3 | cache-scratch:line-isolated::4:8 | 0.5770 | 0.7214 | +0.1444 |

## New CPU models without an old counterpart: new-point tables only

### run4 — Intel(R) Xeon(R) Platinum 8573C (lowest 0.4237 xmalloc:remote:fixed64:4, highest 1.0044 xmalloc:queue:fixed64:4)

| cell | case | T | point | 95% CI |
|---|---|---:|---:|---|
| cache-scratch:line-isolated::1:1 | cache-scratch | 1 | 0.7994 | [0.7555; 0.8425] |
| cache-scratch:line-isolated::1:16 | cache-scratch | 1 | 0.8593 | [0.8252; 0.8937] |
| cache-scratch:line-isolated::1:8 | cache-scratch | 1 | 0.8627 | [0.8378; 0.8878] |
| cache-scratch:line-isolated::2:1 | cache-scratch | 2 | 0.9525 | [0.9213; 0.9806] |
| cache-scratch:line-isolated::2:16 | cache-scratch | 2 | 0.9696 | [0.9493; 0.9911] |
| cache-scratch:line-isolated::2:8 | cache-scratch | 2 | 0.9677 | [0.9451; 0.9871] |
| cache-scratch:line-isolated::4:1 | cache-scratch | 4 | 0.7903 | [0.7233; 0.8572] |
| cache-scratch:line-isolated::4:16 | cache-scratch | 4 | 0.7302 | [0.7046; 0.7574] |
| cache-scratch:line-isolated::4:8 | cache-scratch | 4 | 0.7106 | [0.6726; 0.7548] |
| cache-scratch:native-layout::1:1 | cache-scratch | 1 | 0.7508 | [0.6970; 0.8056] |
| cache-scratch:native-layout::1:16 | cache-scratch | 1 | 0.8781 | [0.8473; 0.9056] |
| cache-scratch:native-layout::1:8 | cache-scratch | 1 | 0.8712 | [0.8402; 0.9006] |
| cache-scratch:native-layout::2:1 | cache-scratch | 2 | 0.9488 | [0.9216; 0.9683] |
| cache-scratch:native-layout::2:16 | cache-scratch | 2 | 0.9817 | [0.9617; 1.0020] |
| cache-scratch:native-layout::2:8 | cache-scratch | 2 | 0.9773 | [0.9605; 0.9927] |
| cache-scratch:native-layout::4:1 | cache-scratch | 4 | 0.8205 | [0.7618; 0.8819] |
| cache-scratch:native-layout::4:16 | cache-scratch | 4 | 0.7315 | [0.7005; 0.7629] |
| cache-scratch:native-layout::4:8 | cache-scratch | 4 | 0.7166 | [0.6763; 0.7623] |
| cache-thrash:line-isolated::1:1 | cache-thrash | 1 | 0.6762 | [0.6394; 0.7145] |
| cache-thrash:line-isolated::1:16 | cache-thrash | 1 | 0.8047 | [0.7786; 0.8316] |
| cache-thrash:line-isolated::1:8 | cache-thrash | 1 | 0.7999 | [0.7814; 0.8177] |
| cache-thrash:line-isolated::2:1 | cache-thrash | 2 | 0.8511 | [0.8297; 0.8719] |
| cache-thrash:line-isolated::2:16 | cache-thrash | 2 | 0.9198 | [0.8997; 0.9390] |
| cache-thrash:line-isolated::2:8 | cache-thrash | 2 | 0.8831 | [0.8654; 0.9006] |
| cache-thrash:line-isolated::4:1 | cache-thrash | 4 | 0.6448 | [0.6030; 0.6956] |
| cache-thrash:line-isolated::4:16 | cache-thrash | 4 | 0.6998 | [0.6761; 0.7241] |
| cache-thrash:line-isolated::4:8 | cache-thrash | 4 | 0.6694 | [0.6454; 0.6960] |
| cache-thrash:native-layout::1:1 | cache-thrash | 1 | 0.6311 | [0.6061; 0.6582] |
| cache-thrash:native-layout::1:16 | cache-thrash | 1 | 0.7982 | [0.7731; 0.8224] |
| cache-thrash:native-layout::1:8 | cache-thrash | 1 | 0.8052 | [0.7868; 0.8241] |
| cache-thrash:native-layout::2:1 | cache-thrash | 2 | 0.8323 | [0.8049; 0.8612] |
| cache-thrash:native-layout::2:16 | cache-thrash | 2 | 0.9215 | [0.9012; 0.9412] |
| cache-thrash:native-layout::2:8 | cache-thrash | 2 | 0.9038 | [0.8856; 0.9212] |
| cache-thrash:native-layout::4:1 | cache-thrash | 4 | 0.6360 | [0.5915; 0.6847] |
| cache-thrash:native-layout::4:16 | cache-thrash | 4 | 0.7098 | [0.6831; 0.7403] |
| cache-thrash:native-layout::4:8 | cache-thrash | 4 | 0.6865 | [0.6586; 0.7173] |
| xmalloc:local:fixed64:1 | xmalloc | 1 | 0.7709 | [0.7274; 0.8149] |
| xmalloc:local:fixed64:2 | xmalloc | 2 | 0.7538 | [0.7014; 0.8052] |
| xmalloc:local:fixed64:4 | xmalloc | 4 | 0.5209 | [0.4949; 0.5491] |
| xmalloc:local:mixed:1 | xmalloc | 1 | 0.6767 | [0.6484; 0.7064] |
| xmalloc:local:mixed:2 | xmalloc | 2 | 0.7556 | [0.7112; 0.7992] |
| xmalloc:local:mixed:4 | xmalloc | 4 | 0.4244 | [0.4151; 0.4335] |
| xmalloc:queue:fixed64:1 | xmalloc | 1 | 1.0001 | [0.9971; 1.0030] |
| xmalloc:queue:fixed64:2 | xmalloc | 2 | 1.0018 | [0.9886; 1.0163] |
| xmalloc:queue:fixed64:4 | xmalloc | 4 | 1.0044 | [0.9822; 1.0290] |
| xmalloc:queue:mixed:1 | xmalloc | 1 | 0.9971 | [0.9870; 1.0037] |
| xmalloc:queue:mixed:2 | xmalloc | 2 | 0.9981 | [0.9901; 1.0062] |
| xmalloc:queue:mixed:4 | xmalloc | 4 | 0.9965 | [0.9879; 1.0045] |
| xmalloc:remote:fixed64:2 | xmalloc | 2 | 0.9377 | [0.8902; 0.9797] |
| xmalloc:remote:fixed64:4 | xmalloc | 4 | 0.4237 | [0.4117; 0.4355] |
| xmalloc:remote:mixed:2 | xmalloc | 2 | 0.8729 | [0.8324; 0.9106] |
| xmalloc:remote:mixed:4 | xmalloc | 4 | 0.6171 | [0.6046; 0.6291] |

### run6 — AMD EPYC 9V74 80-Core Processor (lowest 0.5422 xmalloc:local:fixed64:4, highest 1.0019 xmalloc:queue:mixed:2)

| cell | case | T | point | 95% CI |
|---|---|---:|---:|---|
| cache-scratch:line-isolated::1:1 | cache-scratch | 1 | 0.7676 | [0.7210; 0.8190] |
| cache-scratch:line-isolated::1:16 | cache-scratch | 1 | 0.7646 | [0.7127; 0.8162] |
| cache-scratch:line-isolated::1:8 | cache-scratch | 1 | 0.7330 | [0.6887; 0.7781] |
| cache-scratch:line-isolated::2:1 | cache-scratch | 2 | 0.9313 | [0.8898; 0.9681] |
| cache-scratch:line-isolated::2:16 | cache-scratch | 2 | 0.9781 | [0.9610; 0.9894] |
| cache-scratch:line-isolated::2:8 | cache-scratch | 2 | 0.9685 | [0.9497; 0.9841] |
| cache-scratch:line-isolated::4:1 | cache-scratch | 4 | 0.7037 | [0.6433; 0.7664] |
| cache-scratch:line-isolated::4:16 | cache-scratch | 4 | 0.7026 | [0.6754; 0.7332] |
| cache-scratch:line-isolated::4:8 | cache-scratch | 4 | 0.6529 | [0.6127; 0.6973] |
| cache-scratch:native-layout::1:1 | cache-scratch | 1 | 0.7786 | [0.7355; 0.8235] |
| cache-scratch:native-layout::1:16 | cache-scratch | 1 | 0.7751 | [0.7185; 0.8314] |
| cache-scratch:native-layout::1:8 | cache-scratch | 1 | 0.7392 | [0.6973; 0.7826] |
| cache-scratch:native-layout::2:1 | cache-scratch | 2 | 0.9248 | [0.8925; 0.9528] |
| cache-scratch:native-layout::2:16 | cache-scratch | 2 | 0.9766 | [0.9598; 0.9887] |
| cache-scratch:native-layout::2:8 | cache-scratch | 2 | 0.9523 | [0.9295; 0.9718] |
| cache-scratch:native-layout::4:1 | cache-scratch | 4 | 0.7256 | [0.6600; 0.7953] |
| cache-scratch:native-layout::4:16 | cache-scratch | 4 | 0.7005 | [0.6703; 0.7344] |
| cache-scratch:native-layout::4:8 | cache-scratch | 4 | 0.6765 | [0.6277; 0.7296] |
| cache-thrash:line-isolated::1:1 | cache-thrash | 1 | 0.6756 | [0.6474; 0.7048] |
| cache-thrash:line-isolated::1:16 | cache-thrash | 1 | 0.7579 | [0.7094; 0.8031] |
| cache-thrash:line-isolated::1:8 | cache-thrash | 1 | 0.7009 | [0.6633; 0.7338] |
| cache-thrash:line-isolated::2:1 | cache-thrash | 2 | 0.8877 | [0.8620; 0.9116] |
| cache-thrash:line-isolated::2:16 | cache-thrash | 2 | 0.9637 | [0.9560; 0.9707] |
| cache-thrash:line-isolated::2:8 | cache-thrash | 2 | 0.9298 | [0.9014; 0.9539] |
| cache-thrash:line-isolated::4:1 | cache-thrash | 4 | 0.5882 | [0.5420; 0.6430] |
| cache-thrash:line-isolated::4:16 | cache-thrash | 4 | 0.6704 | [0.6381; 0.7046] |
| cache-thrash:line-isolated::4:8 | cache-thrash | 4 | 0.6482 | [0.6093; 0.6941] |
| cache-thrash:native-layout::1:1 | cache-thrash | 1 | 0.6835 | [0.6559; 0.7117] |
| cache-thrash:native-layout::1:16 | cache-thrash | 1 | 0.7268 | [0.6859; 0.7668] |
| cache-thrash:native-layout::1:8 | cache-thrash | 1 | 0.6796 | [0.6427; 0.7135] |
| cache-thrash:native-layout::2:1 | cache-thrash | 2 | 0.8830 | [0.8496; 0.9158] |
| cache-thrash:native-layout::2:16 | cache-thrash | 2 | 0.9545 | [0.9382; 0.9671] |
| cache-thrash:native-layout::2:8 | cache-thrash | 2 | 0.9455 | [0.9298; 0.9602] |
| cache-thrash:native-layout::4:1 | cache-thrash | 4 | 0.5984 | [0.5607; 0.6385] |
| cache-thrash:native-layout::4:16 | cache-thrash | 4 | 0.6584 | [0.6368; 0.6823] |
| cache-thrash:native-layout::4:8 | cache-thrash | 4 | 0.6545 | [0.6142; 0.7005] |
| xmalloc:local:fixed64:1 | xmalloc | 1 | 0.7787 | [0.7435; 0.8135] |
| xmalloc:local:fixed64:2 | xmalloc | 2 | 0.8475 | [0.7934; 0.8964] |
| xmalloc:local:fixed64:4 | xmalloc | 4 | 0.5422 | [0.5252; 0.5593] |
| xmalloc:local:mixed:1 | xmalloc | 1 | 0.7180 | [0.6919; 0.7439] |
| xmalloc:local:mixed:2 | xmalloc | 2 | 0.7674 | [0.7266; 0.8043] |
| xmalloc:local:mixed:4 | xmalloc | 4 | 0.5850 | [0.5727; 0.5975] |
| xmalloc:queue:fixed64:1 | xmalloc | 1 | 1.0006 | [0.9964; 1.0049] |
| xmalloc:queue:fixed64:2 | xmalloc | 2 | 0.9982 | [0.9905; 1.0031] |
| xmalloc:queue:fixed64:4 | xmalloc | 4 | 0.9970 | [0.9703; 1.0176] |
| xmalloc:queue:mixed:1 | xmalloc | 1 | 0.9992 | [0.9870; 1.0123] |
| xmalloc:queue:mixed:2 | xmalloc | 2 | 1.0019 | [0.9949; 1.0086] |
| xmalloc:queue:mixed:4 | xmalloc | 4 | 0.9954 | [0.9772; 1.0058] |
| xmalloc:remote:fixed64:2 | xmalloc | 2 | 0.8988 | [0.8347; 0.9583] |
| xmalloc:remote:fixed64:4 | xmalloc | 4 | 0.6659 | [0.6394; 0.6937] |
| xmalloc:remote:mixed:2 | xmalloc | 2 | 0.8307 | [0.7809; 0.8784] |
| xmalloc:remote:mixed:4 | xmalloc | 4 | 0.6246 | [0.6113; 0.6375] |

Ensemble count / LOSS count / extrema (asserted): 312 ensembles across
six runs and four CPU models, 0 LOSS ensembles, no point >= 1.03 in
any run, 13 per-seed flag lines and no ensemble LOSS; overall lowest
point 0.4237 (`xmalloc:remote:fixed64:4`, run4), overall highest 1.0130 (`xmalloc:queue:mixed:2`, run5); queue controls
36 of 312, range 0.9920 (`xmalloc:queue:mixed:1`, run1) to 1.0130 (`xmalloc:queue:mixed:2`, run5); per-run lowest points
range 0.4237..0.5997 and highest points range 1.0019..1.0130 (all on xmalloc:queue
cells). Median point per run: run1 0.7257, run2 0.7398, run3 0.8365, run4 0.8049, run5 0.7305, run6 0.7660.

