# P404 job summary: scenario `large_dense` (10 repetitions, one hosted runner; G1_TAIL_DIAG=1 on every run)

Medians only; nothing here is a GO/NO-GO or a mechanism claim. Phase semantics: `replacement_{k}` is the interval between consecutive marks (at scale 1 the marks are 1000..4000; there is NO k=5000 sampler); `live_peak` is the free_all sample (all replacements done, before any free; its delta covers the FINAL replacement chunk — up to the last 1000 replacements — plus the probe overhead, so it is NOT empty); `final_frees` spans the teardown frees AND the post-timer wall_ns/timer-stop bookkeeping plus the immediately placed existing P316 sample at that boundary — that sample's probe work is part of the boundary's possible minflt contribution, while the stat read's own self-effects are not separable, and no uniformity claim is made. The D1 census and D5 rollup are taken ONLY at `live_peak` (the peak live set); no smaps/rollup reads exist at any replacement mark. Preregistered rule: a mechanism is identified only if, under one single hypothesis, the phase split plus the census together reproduce the full `minflt` within +/-25%; otherwise this slot makes NO declaration.

## Arm `b` (sefer): median D3 minor-fault phase deltas

| phase | median minflt_delta |
|---|---:|
| initial_wave | 73006 |
| replacement_1000 | 68849 |
| replacement_2000 | 29799 |
| replacement_3000 | 13556 |
| replacement_4000 | 13375 |
| live_peak | 5278 |
| final_frees | 0 |

### Arm `b` D1 census at `live_peak` (peak live set, taken before any free; medians over 10 reps)

| bin | mappings | rss_kib | anon_huge_kib | vmflags_hg | vmflags_nh |
|---|---:|---:|---:|---:|---:|
| 2_4mib | 27 | 24 | 0 | 1 | 0 |
| 4_8mib | 242 | 425670 | 18432 | 5 | 91 |
| 8_16mib | 85 | 585044 | 266240 | 26 | 25 |
| ge_16mib | 41 | 976896 | 976896 | 41 | 0 |
| lt_2mib | 9 | 418 | 0 | 0 | 2 |

D5 rollup at `live_peak` (medians): rss_kib 1991040, anon_huge_kib 1261568.
Excluded mapping categories at `live_peak` (medians over 10 reps): named_special mappings 6, rss_kib 124; file_backed mappings 24, rss_kib 3020.
RSS consistency: median rss_gap_pct 0.008 (abs(census_total_rss - rollup_rss)*100/rollup_rss; 0.0 when both are zero, 100.0 when the rollup is zero and the census is not). rss_gap_over_5pct true in >=1 of 10 reps: False. A gap above 5% is REPORTED and is NOT a failure: smaps Rss is a point-in-time sample while the rollup read is a separate instant, so small non-atomicity gaps are expected.

### Arm `b` host THP (begin of run 1 / end of run 10)

- begin: enabled='madvise' defrag='madvise' khugepaged={'pages_collapsed': 0, 'full_scans': 0, 'pages_to_scan': 4096, 'collapse_failed': None}
- end: enabled='madvise' defrag='madvise' khugepaged={'pages_collapsed': 0, 'full_scans': 0, 'pages_to_scan': 4096, 'collapse_failed': None}

## Arm `cache2g` (sefer_cache2g): median D3 minor-fault phase deltas

| phase | median minflt_delta |
|---|---:|
| initial_wave | 73006 |
| replacement_1000 | 66546 |
| replacement_2000 | 23200 |
| replacement_3000 | 8837 |
| replacement_4000 | 10944 |
| live_peak | 7504 |
| final_frees | 0 |

### Arm `cache2g` D1 census at `live_peak` (peak live set, taken before any free; medians over 10 reps)

| bin | mappings | rss_kib | anon_huge_kib | vmflags_hg | vmflags_nh |
|---|---:|---:|---:|---:|---:|
| 2_4mib | 3 | 24 | 0 | 1 | 0 |
| 4_8mib | 256 | 427888 | 18432 | 5 | 95 |
| 8_16mib | 91 | 621080 | 282624 | 28 | 25 |
| ge_16mib | 40 | 956416 | 956416 | 40 | 0 |
| lt_2mib | 9 | 404 | 0 | 0 | 2 |

D5 rollup at `live_peak` (medians): rss_kib 2008806, anon_huge_kib 1257472.
Excluded mapping categories at `live_peak` (medians over 10 reps): named_special mappings 6, rss_kib 132; file_backed mappings 24, rss_kib 3008.
RSS consistency: median rss_gap_pct 0.007 (abs(census_total_rss - rollup_rss)*100/rollup_rss; 0.0 when both are zero, 100.0 when the rollup is zero and the census is not). rss_gap_over_5pct true in >=1 of 10 reps: False. A gap above 5% is REPORTED and is NOT a failure: smaps Rss is a point-in-time sample while the rollup read is a separate instant, so small non-atomicity gaps are expected.

### Arm `cache2g` host THP (begin of run 1 / end of run 10)

- begin: enabled='madvise' defrag='madvise' khugepaged={'pages_collapsed': 0, 'full_scans': 0, 'pages_to_scan': 4096, 'collapse_failed': None}
- end: enabled='madvise' defrag='madvise' khugepaged={'pages_collapsed': 0, 'full_scans': 0, 'pages_to_scan': 4096, 'collapse_failed': None}

## Arm `mi` (mi): median D3 minor-fault phase deltas

| phase | median minflt_delta |
|---|---:|
| initial_wave | 595 |
| replacement_1000 | 258 |
| replacement_2000 | 4 |
| replacement_3000 | 43 |
| replacement_4000 | 70 |
| live_peak | 9 |
| final_frees | 0 |

### Arm `mi` D1 census at `live_peak` (peak live set, taken before any free; medians over 10 reps)

| bin | mappings | rss_kib | anon_huge_kib | vmflags_hg | vmflags_nh |
|---|---:|---:|---:|---:|---:|
| 2_4mib | 1 | 8 | 0 | 0 | 0 |
| 4_8mib | 1 | 24 | 0 | 0 | 0 |
| 8_16mib | 0 | 0 | 0 | 0 | 0 |
| ge_16mib | 2 | 1849344 | 1849344 | 2 | 0 |
| lt_2mib | 7 | 280 | 0 | 0 | 2 |

D5 rollup at `live_peak` (medians): rss_kib 1853738, anon_huge_kib 1849344.
Excluded mapping categories at `live_peak` (medians over 10 reps): named_special mappings 6, rss_kib 58; file_backed mappings 24, rss_kib 3998.
RSS consistency: median rss_gap_pct 0.001 (abs(census_total_rss - rollup_rss)*100/rollup_rss; 0.0 when both are zero, 100.0 when the rollup is zero and the census is not). rss_gap_over_5pct true in >=1 of 10 reps: False. A gap above 5% is REPORTED and is NOT a failure: smaps Rss is a point-in-time sample while the rollup read is a separate instant, so small non-atomicity gaps are expected.

### Arm `mi` host THP (begin of run 1 / end of run 10)

- begin: enabled='madvise' defrag='madvise' khugepaged={'pages_collapsed': 0, 'full_scans': 0, 'pages_to_scan': 4096, 'collapse_failed': None}
- end: enabled='madvise' defrag='madvise' khugepaged={'pages_collapsed': 0, 'full_scans': 0, 'pages_to_scan': 4096, 'collapse_failed': None}

Declaration: **none** — nothing is identified from this slot's evidence. P404 implements only the P400 D1/D5 subset at the single `live_peak` point; it omits D2/D4 (no allocator advice-ledger or cache counters), so the P400 prerequisite of an exact-policy cache trajectory with oracle-matched hits/releases is NOT available here, and the whole-process minflt comparator is not established; therefore no H1/H2/H3 hypothesis may be declared identified from this slot's reduced evidence, regardless of any +/-25% arithmetic the owner may compute on the raw records. The +/-25% rule is evaluated by the owner against the raw records; this reducer does not declare a mechanism.
