<!-- BEGIN GENERATED P400 BLOCK (script: docs/perf/p400/p400_model.py) -->

| metric | H1_fresh | H1_bceiling | H1_cache1g | H1_cache2g | H1U_fresh | H1U_bceiling | H1U_cache1g | H1U_cache2g | H2_fresh | H2_bceiling | H2_cache1g | H2_cache2g | H3_fresh | H3_bceiling | H3_cache1g | H3_cache2g |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| large_allocations_modeled | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 | 4040 |
| small_requests_unmodeled | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 | 1147 |
| small_touched_bytes_unmodeled | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 | 163213312 |
| wave_blocks_N | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 | 187 |
| ops | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 | 10374 |
| fault_events_idealized_large_route | 1931939 | 182475 | 182475 | 182475 | 1643317 | 136564 | 136564 | 136564 | 1643317 | 136564 | 136564 | 136564 | 1643313 | 136528 | 136528 | 136528 |
| fresh_reservation_faults | 1931939 | 87383 | 87383 | 87383 | 1643317 | 71982 | 71982 | 71982 | 1643317 | 71982 | 71982 | 71982 | 1643313 | 71981 | 71981 | 71981 |
| cache_hits | 0 | 3852 | 3852 | 3852 | 0 | 3852 | 3852 | 3852 | 0 | 3852 | 3852 | 3852 | 0 | 3852 | 3852 | 3852 |
| cache_deposits | 0 | 4040 | 4040 | 4040 | 0 | 4040 | 4040 | 4040 | 0 | 4040 | 4040 | 4040 | 0 | 4040 | 4040 | 4040 |
| cache_evictions | 0 | 0 | 87 | 0 | 0 | 0 | 87 | 0 | 0 | 0 | 87 | 0 | 0 | 0 | 87 | 0 |
| cache_budget_refusals | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| cache_used_bytes_final | 0 | 2109734912 | 1069547520 | 2109734912 | 0 | 2109734912 | 1069547520 | 2109734912 | 0 | 2109734912 | 1069547520 | 2109734912 | 0 | 2109734912 | 1069547520 | 2109734912 |
| cache_used_bytes_peak | 0 | 2109734912 | 1073741824 | 2109734912 | 0 | 2109734912 | 1073741824 | 2109734912 | 0 | 2109734912 | 1073741824 | 2109734912 | 0 | 2109734912 | 1073741824 | 2109734912 |
| cache_reuse_faults | 0 | 95092 | 95092 | 95092 | 0 | 64582 | 64582 | 64582 | 0 | 64582 | 64582 | 64582 | 0 | 64547 | 64547 | 64547 |
| cache_policy_divergent_hits | 0 | 707 | 707 | 707 | 0 | 53 | 53 | 53 | 0 | 53 | 53 | 53 | 0 | 220 | 220 | 220 |
| cache_extent_limited_hits | 0 | 215 | 215 | 215 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| advised_bytes_fresh_only | 19769851904 | 1287651328 | 1287651328 | 1287651328 | 19769851904 | 1287651328 | 1287651328 | 1287651328 | 19769851904 | 1287651328 | 1287651328 | 1287651328 | 19769851904 | 1287651328 | 1287651328 | 1287651328 |
| usable_span_bytes_fresh | 37954256896 | 2109734912 | 2109734912 | 2109734912 | 37954256896 | 2109734912 | 2109734912 | 2109734912 | 37954256896 | 2109734912 | 2109734912 | 2109734912 | 37954256896 | 2109734912 | 2109734912 | 2109734912 |
| touched_bytes_all_routes | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 | 27802947584 |

Measured (P381 whole-run counters, P381 raw.jsonl judge records; `faults` is the WHOLE-PROCESS minor-fault count, /proc/self/stat field 10 minflt per metrics.rs:97-113 — broader than the Large-route model, which excludes Small-route, startup and final-free faults):
- `sefer`: faults min/median/max = 203909/203913.0/203916, ops = 10374, anon_huge_peak/peak_rss_median = 1291845632/2038609920.0
- `mi`: faults min/median/max = 1127/1130.0/1133, ops = 10374, anon_huge_peak/peak_rss_median = 1893728256/1898166272.0
- `sefer_cache1g`: faults min/median/max = 190083/190086.5/190089, ops = 10374, anon_huge_peak/peak_rss_median = 1287651328/2056798208.0

Fault-count comparison (DELIMITING ONLY; ratios reported, no causal claim; the counter is process-wide minflt and the model covers the Large route only. Rev E: ALL comparisons are cache-affected — the cached VMA advice state persists across reuse and no exact adaptive policy or full-minflt comparator exists — so they are EXCLUDED from the +/-25%% arithmetic entirely):
- H1[bceiling] vs sefer median: model 182475 vs measured median 203913.0 (ratio 0.895) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H2[bceiling] vs sefer median: model 136564 vs measured median 203913.0 (ratio 0.670) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H3[bceiling] vs sefer median: model 136528 vs measured median 203913.0 (ratio 0.670) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H1[cache1g] vs sefer_cache1g median: model 182475 vs measured median 190086.5 (ratio 0.960) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H2[cache1g] vs sefer_cache1g median: model 136564 vs measured median 190086.5 (ratio 0.718) within +/-25% arithmetic: **EXCLUDED** (cache-affected)
- H3[cache1g] vs sefer_cache1g median: model 136528 vs measured median 190086.5 (ratio 0.718) within +/-25% arithmetic: **EXCLUDED** (cache-affected)

P381 oracle (arm-level observed fields; model outputs are idealized bounds, no pass/fail claimed):
- oracle `sefer`[bceiling]: hits 3819 (model 3852), releases 165 (model 0), cached_used_post 591396864 (model final 2109734912)
- oracle `sefer_cache1g`[cache1g]: hits 3847 (model 3852), releases 94 (model 87), cached_used_post 1069547520 (model final 1069547520)
- oracle `sefer_cache2g`[cache2g]: hits 3847 (model 3852), releases 5 (model 0), cached_used_post 2097152000 (model final 2109734912)
- the exact adaptive `b` cache policy is NOT reconstructed (null effective budget, wall-clock learner); cached VMA advice state (NH pin / advised extent) persists across cache reuse, so hit behavior is HISTORY-DEPENDENT; fault-event comparisons are CONDITIONAL BOUNDS, not confirmations or refutations
- H3 - H2 (exact vs idealized geometry, fresh-only): -4 events
- lever ceiling UsablePrefix vs PayloadPrefix (H1 fresh): 14.9% fewer idealized events (288622/1931939 events; numerator = H1 fresh 1,931,939 minus H1U fresh 1,643,317, reduction = 1 - H1U/H1, denominator = H1)
- predeclared tolerance +/-25%; verdict: **NOT DECIDABLE from this model - conditional bounds only, diagnostics required**

<!-- END GENERATED P400 BLOCK -->
