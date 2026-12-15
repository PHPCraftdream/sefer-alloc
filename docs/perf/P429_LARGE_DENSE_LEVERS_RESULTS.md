# P429 Large-Dense Levers: Results

## Scope and provenance

Measurement-only report for the single P429 slot; no allocator data was altered or executed locally, and no product source/default was changed. CI run `49462310726`, runner label `ubuntu-latest`, seed base `1001`, slot commit `59078dbce8e16150ac5801effc35340ce34e7049`, base `a47cdfcec2bb29f7d888015c78455c161d23f330`. The slot configured one independent job per scenario and one runner per job; records are not pooled. Runner label and job layout do not identify a unique physical machine. No `machine*` metadata file was present among allowed artifacts; record fields do not establish CPU, kernel, or physical-host uniqueness.

**Allocator layer under test:** `SeferAlloc` direct `GlobalAlloc` entry-point calls; not `#[global_allocator]`. Each scenario has 20 clean and 5 separate diagnostic repetitions over six labels; scale is 1 and the slot uses base seed + repetition. `large_dense` is dense; `large` is sparse control. Strict reducer validates workload identity and activation/window contract.

## Measurement and interpretation

Clean paired two-sided Student-t log-ratio CIs use 20 pairs, df 19. ON/OFF compares each lever with `sefer`; ON/mi is the only parity comparator, target upper CI <= 1.10. The duplicate OFF control validity CI must lie within [0.98, 1.02]. Diagnostic windows use five pairs (df 4); zero-write `large` windows are N/A for log ratios. Peak RSS is stored in integer bytes. The exact dual block test is evaluated only for ON versus `sefer`: 10*ON_median2 > 11*OFF_median2 AND ON_median2-OFF_median2 > 2*64*1048576, where median2 sums the two middle values for even n=20. RSS ratios versus `mi` and `sys` are descriptive only.

P429 covers alloc/write/free windows **only in the instrumented diagnostic builds**; window `alloc.bytes`/`free.bytes` are requested payload totals, `write.bytes` is actual one-byte page stores (and `large` write is zero); window count and bytes are not general write volumes. Clean `full_round` is root `ns_per_op`. The clean and diagnostic record `faults` is root process-wide cumulative faults captured at end of run. `examples/g1_wild_judge/metrics.rs` reads Linux `/proc/self/stat` field 10 (minor faults) and, on Windows, `page_fault_count` (a different counter), and returns zero on other platforms; the diagnostic records of this slot carry `supported_kernel=true`, which the judge reports only for native Linux with kernel release >= 5.14, so the slot's `faults` are cumulative process-wide minor faults of a Linux runner and are not phase-attributed. The report keeps the label `root faults`. Peak RSS is present in clean records; generated table applies exact integer-byte gate only ON vs `sefer`. Prefix hit/deviation counts and the independent P381 cache-hit oracle are available; number of cache slots examined is not measured.

Dense `large_dense`: prefault ON/OFF is 0.936286661 [0.928300723, 0.944341299] and meets the preregistered >=5% wall-clock-win criterion (`win_5pct`); prefer-prefix is 1.002021557 [0.989155794, 1.015054662], `reject_5pct_win` (CI spans 1). Neither establishes parity against `mi` (upper CI > 1.10; ON/mi ratios 1.544796366 and 1.653253564). Sparse `large`: prefault ON/OFF is 3.545084204 [3.378962074, 3.719373506], `reject_5pct_win` with `sparse_harm=true`, and the strict dual peak-RSS gate blocks sparse `large` prefault (both the ratio and >64 MiB median-delta terms hold); prefer-prefix is 1.003085612 [0.984423751, 1.022101248], `reject_5pct_win`, with reducer `sparse_harm=true` because upper CI > 1.00: the formal no-harm criterion (upper CI <= 1.00) fails, but the CI spans 1 and therefore does not exclude no effect. Activation counters pass their structural checks (`on_ok`), but `activation_go` is blocked because populate-byte volume cannot be cross-checked. This is distinct from wall-clock `usable_for_decision`: both scenarios are usable, with no unusable reasons. No default change follows.

## Coverage and limitations

Covered: clean full-round `ns_per_op`; instrumented diagnostic-window alloc/write/free ns and window medians of ns/count/bytes; root whole-process faults (Linux minor faults where applicable, not phase-minor-fault series); clean peak RSS; activation counts per slot arm (eligible, accepted, refusals, prefix hits/deviations, independent P381 hits, supported-kernel states). No count of cache slots scanned is recorded; P429 reports prefix hits/deviations and independent P381 cache hits only. If requirement means slots examined, add that counter to the judge. If requirement means phase-attributed minor faults, add phase attribution rather than interpreting root cumulative faults.

Historical context: the approximately 1.78x reference is specifically `sefer_rmmin1/mi` in `docs/perf/P410_REALLOC_MOVE_THP_MIN_RESULTS.md:53`, from a distinct past run (whether it ran on the same physical host is unknown), not P502 or this P429 baseline. P429's dense within-run ratios (`sefer`/`mi` about 1.650 and prefault/`mi` about 1.545) do not establish historical gap reduction across hosts. Runner label `ubuntu-latest` and one runner per job are known; physical host identity, same/different-host relationship, CPU and kernel are unknown. No causality, multi-host/general workload behavior, production/global-allocator behavior, or populate-byte verification is established. No default change follows. Follow up under P455/P502 research and a separate diagnostic/owner decision; require a supported gap-closing test before any default discussion. Item 162 remains OPEN.

Raw artifacts and reproduction: `docs/perf/p429/results/manifest.json`, two scenario gzip archives, digest `docs/perf/p429/p429_results_digest.py`, and generated summary CSV `docs/perf/P429_LARGE_DENSE_LEVERS_RESULTS_summary.csv`. Digest validates archive/member hashes and sizes and runs the existing reducer in private temporary directories. Regenerate idempotently with `python -B -I docs/perf/p429/p429_results_digest.py --write`; verify with `--check-report docs/perf/P429_LARGE_DENSE_LEVERS_RESULTS.md`. `--print`, `--selftest`, and `--check-report` are read-only.

<!-- BEGIN P429 GENERATED: do not edit -->
## Generated measurement results

### Clean full-round paired log-ratio Student-t 95% CIs (n=20, df=19)

| Scenario | Numerator arm | Denominator arm | Geomean ratio | CI95 | Median ratio | n | df | tcrit |
|---|---|---|---:|---:|---:|---:|---:|---:|
| large_dense | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| large_dense | sefer | mi | 1.649918161 | [1.614702683, 1.685901662] | 1.671385319 | 20 | 19 | 2.093024054 |
| large_dense | sefer | sys | 0.507232294 | [0.495628447, 0.519107816] | 0.508056962 | 20 | 19 | 2.093024054 |
| large_dense | sefer_off_control | sefer | 1.005945852 | [0.996041580, 1.015948609] | 1.005603464 | 20 | 19 | 2.093024054 |
| large_dense | sefer_off_control | mi | 1.659728331 | [1.618899829, 1.701586524] | 1.668735866 | 20 | 19 | 2.093024054 |
| large_dense | sefer_off_control | sys | 0.510248223 | [0.496208107, 0.524685601] | 0.505477890 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefault | sefer | 0.936286661 | [0.928300723, 0.944341299] | 0.937786726 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefault | mi | 1.544796366 | [1.511726041, 1.578590132] | 1.553272815 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefault | sys | 0.474914831 | [0.462982352, 0.487154847] | 0.472858175 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefer_prefix | sefer | 1.002021557 | [0.989155794, 1.015054662] | 0.996438039 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefer_prefix | mi | 1.653253564 | [1.620193834, 1.686987872] | 1.654569691 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefer_prefix | sys | 0.508257693 | [0.494723206, 0.522162454] | 0.506842112 | 20 | 19 | 2.093024054 |
| large_dense | mi | sefer | 0.606090668 | [0.593154407, 0.619309059] | 0.598306151 | 20 | 19 | 2.093024054 |
| large_dense | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| large_dense | mi | sys | 0.307428760 | [0.300946683, 0.314050454] | 0.307043388 | 20 | 19 | 2.093024054 |
| large_dense | sys | sefer | 1.971483305 | [1.926382091, 2.017640446] | 1.968403664 | 20 | 19 | 2.093024054 |
| large_dense | sys | mi | 3.252786108 | [3.184201734, 3.322847718] | 3.256892121 | 20 | 19 | 2.093024054 |
| large_dense | sys | sys | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| large | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| large | sefer | mi | 0.513373519 | [0.498455787, 0.528737709] | 0.518905879 | 20 | 19 | 2.093024054 |
| large | sefer | sys | 8.455608168 | [8.179209289, 8.741347356] | 8.501796374 | 20 | 19 | 2.093024054 |
| large | sefer_off_control | sefer | 0.991031914 | [0.985393276, 0.996702818] | 0.994982640 | 20 | 19 | 2.093024054 |
| large | sefer_off_control | mi | 0.508769542 | [0.494555608, 0.523391995] | 0.515795253 | 20 | 19 | 2.093024054 |
| large | sefer_off_control | sys | 8.379777550 | [8.115005626, 8.653188306] | 8.524685940 | 20 | 19 | 2.093024054 |
| large | sefer_prefault | sefer | 3.545084204 | [3.378962074, 3.719373506] | 3.518274361 | 20 | 19 | 2.093024054 |
| large | sefer_prefault | mi | 1.819952355 | [1.767913778, 1.873522687] | 1.819688190 | 20 | 19 | 2.093024054 |
| large | sefer_prefault | sys | 29.975842953 | [28.842362019, 31.153868749] | 29.973848593 | 20 | 19 | 2.093024054 |
| large | sefer_prefer_prefix | sefer | 1.003085612 | [0.984423751, 1.022101248] | 1.004416777 | 20 | 19 | 2.093024054 |
| large | sefer_prefer_prefix | mi | 0.514957591 | [0.499480350, 0.530914421] | 0.517343305 | 20 | 19 | 2.093024054 |
| large | sefer_prefer_prefix | sys | 8.481698895 | [8.167240233, 8.808264983] | 8.615930841 | 20 | 19 | 2.093024054 |
| large | mi | sefer | 1.947899457 | [1.891296921, 2.006195989] | 1.927131800 | 20 | 19 | 2.093024054 |
| large | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |
| large | mi | sys | 16.470674563 | [16.143304546, 16.804683314] | 16.420950908 | 20 | 19 | 2.093024054 |
| large | sys | sefer | 0.118264704 | [0.114398840, 0.122261207] | 0.117623842 | 20 | 19 | 2.093024054 |
| large | sys | mi | 0.060713967 | [0.059507221, 0.061945186] | 0.060897818 | 20 | 19 | 2.093024054 |
| large | sys | sys | 1.000000000 | [1.000000000, 1.000000000] | 1.000000000 | 20 | 19 | 2.093024054 |

### Diagnostic window paired log-ratio Student-t 95% CIs; instrumented, not official clean timing (n=5, df=4)

| Scenario | Phase ns | Numerator arm | Denominator arm | Geomean ratio | CI95 | n | df | tcrit |
|---|---|---|---|---:|---:|---:|---:|---:|
| large_dense | alloc | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer | mi | 0.395991422 | [0.368254846, 0.425817089] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer | sys | 6.197012569 | [5.854266334, 6.559825363] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer | mi | 1.907354687 | [1.838225346, 1.979083745] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer | sys | 0.514264850 | [0.484383516, 0.545989545] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer | mi | 4.455486897 | [4.078874367, 4.866872991] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer | sys | 0.382454736 | [0.267811989, 0.546172805] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_off_control | sefer | 1.005052964 | [0.976655091, 1.034276552] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_off_control | mi | 0.397992353 | [0.360552612, 0.439319831] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_off_control | sys | 6.228325848 | [5.773080344, 6.719470466] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_off_control | sefer | 0.998316160 | [0.970380643, 1.027055891] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_off_control | mi | 1.904143008 | [1.810004180, 2.003178023] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_off_control | sys | 0.513398910 | [0.473614798, 0.556524927] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_off_control | sefer | 0.992817557 | [0.961646095, 1.024999433] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_off_control | mi | 4.423485618 | [4.114382518, 4.755810848] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_off_control | sys | 0.379707777 | [0.264744250, 0.544593491] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_prefault | sefer | 10.533455014 | [10.318751516, 10.752625873] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_prefault | mi | 4.171157834 | [3.955308990, 4.398785966] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_prefault | sys | 65.275953115 | [61.948919199, 68.781668997] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_prefault | sefer | 0.525957230 | [0.479071838, 0.577431161] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_prefault | mi | 1.003186987 | [0.944299997, 1.065746197] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_prefault | sys | 0.270481316 | [0.253560642, 0.288531144] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_prefault | sefer | 0.999835463 | [0.904284813, 1.105482409] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_prefault | mi | 4.454753806 | [3.983152190, 4.982192627] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_prefault | sys | 0.382391808 | [0.292284565, 0.500277853] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_prefer_prefix | sefer | 1.008844261 | [0.982478904, 1.035917146] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_prefer_prefix | mi | 0.399493674 | [0.364497125, 0.437850355] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sefer_prefer_prefix | sys | 6.251820563 | [5.922099190, 6.599899647] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_prefer_prefix | sefer | 0.992082662 | [0.965837359, 1.019041144] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_prefer_prefix | mi | 1.892253515 | [1.817910769, 1.969636477] | 5 | 4 | 2.776445105 |
| large_dense | write | sefer_prefer_prefix | sys | 0.510193241 | [0.482919622, 0.539007179] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_prefer_prefix | sefer | 0.966743511 | [0.920591842, 1.015208884] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_prefer_prefix | mi | 4.307313047 | [3.987212161, 4.653112234] | 5 | 4 | 2.776445105 |
| large_dense | free | sefer_prefer_prefix | sys | 0.369735634 | [0.262755565, 0.520272288] | 5 | 4 | 2.776445105 |
| large_dense | alloc | mi | sefer | 2.525307225 | [2.348426181, 2.715510767] | 5 | 4 | 2.776445105 |
| large_dense | alloc | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large_dense | alloc | mi | sys | 15.649360612 | [14.641301237, 16.726825272] | 5 | 4 | 2.776445105 |
| large_dense | write | mi | sefer | 0.524286336 | [0.505284328, 0.544002944] | 5 | 4 | 2.776445105 |
| large_dense | write | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large_dense | write | mi | sys | 0.269622034 | [0.260116661, 0.279474759] | 5 | 4 | 2.776445105 |
| large_dense | free | mi | sefer | 0.224442361 | [0.205470741, 0.245165678] | 5 | 4 | 2.776445105 |
| large_dense | free | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large_dense | free | mi | sys | 0.085839044 | [0.060060528, 0.122681929] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sys | sefer | 0.161368077 | [0.152443083, 0.170815597] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sys | mi | 0.063900374 | [0.059784208, 0.068299940] | 5 | 4 | 2.776445105 |
| large_dense | alloc | sys | sys | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large_dense | write | sys | sefer | 1.944523334 | [1.831536903, 2.064479831] | 5 | 4 | 2.776445105 |
| large_dense | write | sys | mi | 3.708895695 | [3.578140664, 3.844428871] | 5 | 4 | 2.776445105 |
| large_dense | write | sys | sys | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large_dense | free | sys | sefer | 2.614688501 | [1.830922359, 3.733962787] | 5 | 4 | 2.776445105 |
| large_dense | free | sys | mi | 11.649710355 | [8.151159745, 16.649870152] | 5 | 4 | 2.776445105 |
| large_dense | free | sys | sys | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large | alloc | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large | alloc | sefer | mi | 0.491296287 | [0.456467133, 0.528782959] | 5 | 4 | 2.776445105 |
| large | alloc | sefer | sys | 9.115011554 | [8.907743825, 9.327102042] | 5 | 4 | 2.776445105 |
| large | write | sefer | sefer | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sefer | mi | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sefer | sys | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | free | sefer | sefer | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large | free | sefer | mi | 2.329622960 | [2.219439378, 2.445276583] | 5 | 4 | 2.776445105 |
| large | free | sefer | sys | 3.242812034 | [2.595483740, 4.051587658] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_off_control | sefer | 0.987172485 | [0.952566385, 1.023035802] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_off_control | mi | 0.484994176 | [0.457232077, 0.514441927] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_off_control | sys | 8.998088610 | [8.764309684, 9.238103347] | 5 | 4 | 2.776445105 |
| large | write | sefer_off_control | sefer | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sefer_off_control | mi | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sefer_off_control | sys | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | free | sefer_off_control | sefer | 0.991187208 | [0.931167591, 1.055075467] | 5 | 4 | 2.776445105 |
| large | free | sefer_off_control | mi | 2.309092477 | [2.173585391, 2.453047435] | 5 | 4 | 2.776445105 |
| large | free | sefer_off_control | sys | 3.214233805 | [2.602129379, 3.970324856] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_prefault | sefer | 3.563473087 | [3.159518528, 4.019074529] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_prefault | mi | 1.750721096 | [1.641457739, 1.867257548] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_prefault | sys | 32.481098358 | [29.234894636, 36.087756214] | 5 | 4 | 2.776445105 |
| large | write | sefer_prefault | sefer | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sefer_prefault | mi | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sefer_prefault | sys | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | free | sefer_prefault | sefer | 3.352367290 | [2.942314322, 3.819566917] | 5 | 4 | 2.776445105 |
| large | free | sefer_prefault | mi | 7.809751809 | [7.048462438, 8.653266419] | 5 | 4 | 2.776445105 |
| large | free | sefer_prefault | sys | 10.871096988 | [8.937138288, 13.223556124] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_prefer_prefix | sefer | 1.021884248 | [1.007954642, 1.036006356] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_prefer_prefix | mi | 0.502047936 | [0.471671843, 0.534380278] | 5 | 4 | 2.776445105 |
| large | alloc | sefer_prefer_prefix | sys | 9.314486723 | [9.105744674, 9.528014018] | 5 | 4 | 2.776445105 |
| large | write | sefer_prefer_prefix | sefer | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sefer_prefer_prefix | mi | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sefer_prefer_prefix | sys | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | free | sefer_prefer_prefix | sefer | 1.038887287 | [0.955054381, 1.130078890] | 5 | 4 | 2.776445105 |
| large | free | sefer_prefer_prefix | mi | 2.420215678 | [2.227612461, 2.629471701] | 5 | 4 | 2.776445105 |
| large | free | sefer_prefer_prefix | sys | 3.368916197 | [2.631322140, 4.313267527] | 5 | 4 | 2.776445105 |
| large | alloc | mi | sefer | 2.035431626 | [1.891135073, 2.190738232] | 5 | 4 | 2.776445105 |
| large | alloc | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large | alloc | mi | sys | 18.552982792 | [17.341763800, 19.848798222] | 5 | 4 | 2.776445105 |
| large | write | mi | sefer | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | mi | mi | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | mi | sys | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | free | mi | sefer | 0.429254011 | [0.408951694, 0.450564233] | 5 | 4 | 2.776445105 |
| large | free | mi | mi | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large | free | mi | sys | 1.391990073 | [1.160466406, 1.669704829] | 5 | 4 | 2.776445105 |
| large | alloc | sys | sefer | 0.109709131 | [0.107214438, 0.112261872] | 5 | 4 | 2.776445105 |
| large | alloc | sys | mi | 0.053899689 | [0.050380884, 0.057664261] | 5 | 4 | 2.776445105 |
| large | alloc | sys | sys | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |
| large | write | sys | sefer | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sys | mi | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | write | sys | sys | N/A | [N/A, N/A] | 0 | N/A | N/A |
| large | free | sys | sefer | 0.308374334 | [0.246816824, 0.385284633] | 5 | 4 | 2.776445105 |
| large | free | sys | mi | 0.718395928 | [0.598908252, 0.861722489] | 5 | 4 | 2.776445105 |
| large | free | sys | sys | 1.000000000 | [1.000000000, 1.000000000] | 5 | 4 | 2.776445105 |

### Root faults and peak RSS / activation

See generated CSV for all arms and exact denominators. `faults` means root whole-process cumulative faults, not a phase count; paired log-ratios are included only where all values are positive. Peak RSS ON-vs-sefer gate uses exact integer-byte medians (median2 is the sum of the two middle observations): 10*ON_median2 > 11*OFF_median2 AND ON_median2-OFF_median2 > 2*64*1048576. ON-vs-mi/sys RSS ratios are descriptive only; no threshold applies. Prefix slots scanned: NO FIELD.

| Scenario | ON numerator | Denominator | RSS geomean | CI95 | Median | n | df | tcrit |
|---|---|---|---:|---:|---:|---:|---:|---:|
| large_dense | sefer_prefault | sefer | 0.999990898 | [0.999973995, 1.000007802] | 0.999991623 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefault | mi | 1.053045253 | [1.038715966, 1.067572214] | 1.063639552 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefault | sys | 1.265653778 | [1.253632222, 1.277790614] | 1.262439467 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefer_prefix | sefer | 0.998337478 | [0.993595726, 1.003101858] | 0.997956383 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefer_prefix | mi | 1.051304110 | [1.039981445, 1.062750048] | 1.052068790 | 20 | 19 | 2.093024054 |
| large_dense | sefer_prefer_prefix | sys | 1.263561101 | [1.251054203, 1.276193031] | 1.256333836 | 20 | 19 | 2.093024054 |
| large | sefer_prefault | sefer | 3.013053000 | [2.871299213, 3.161805061] | 2.974218308 | 20 | 19 | 2.093024054 |
| large | sefer_prefault | mi | 1.231039511 | [1.216440185, 1.245814054] | 1.228043418 | 20 | 19 | 2.093024054 |
| large | sefer_prefault | sys | 77.461022328 | [75.134736803, 79.859333185] | 77.448171339 | 20 | 19 | 2.093024054 |
| large | sefer_prefer_prefix | sefer | 0.977623515 | [0.962937636, 0.992533370] | 0.990557763 | 20 | 19 | 2.093024054 |
| large | sefer_prefer_prefix | mi | 0.399426487 | [0.380893267, 0.418861482] | 0.393647338 | 20 | 19 | 2.093024054 |
| large | sefer_prefer_prefix | sys | 25.133217678 | [23.780750569, 26.562602766] | 25.193682074 | 20 | 19 | 2.093024054 |

| Scenario | ON arm | OFF denominator | ON median bytes | OFF median bytes | Ratio strict test (10*ON_median2 > 11*OFF_median2) | Delta strict test (ON_median2-OFF_median2 > 2*64*1048576) | Gate blocks |
| large_dense | sefer_prefault | sefer | 2093234176.000000000 | 2093234176.000000000 | False | False | False |
| large_dense | sefer_prefer_prefix | sefer | 2106871808.000000000 | 2093234176.000000000 | False | False | False |
| large | sefer_prefault | sefer | 1699991552.000000000 | 559183872.000000000 | True | True | True |
| large | sefer_prefer_prefix | sefer | 545603584.000000000 | 559183872.000000000 | False | False | False |

### Root faults paired log-ratios (numerator lever / named denominator; descriptive only)

| Scenario | Metric scope | Numerator | Denominator | Geomean ratio | CI95 | Median ratio | n | df | tcrit |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| large_dense | clean_root_faults_log_ratio | sefer_prefault | sefer | 1.000004170 | [0.999996175, 1.000012165] | 1.000000000 | 20 | 19 | 2.093024054 |
| large_dense | clean_root_faults_log_ratio | sefer_prefault | mi | 126.641480027 | [123.746044838, 129.604663199] | 126.798060391 | 20 | 19 | 2.093024054 |
| large_dense | clean_root_faults_log_ratio | sefer_prefault | sys | 0.264589671 | [0.258645295, 0.270670665] | 0.262059614 | 20 | 19 | 2.093024054 |
| large_dense | clean_root_faults_log_ratio | sefer_prefer_prefix | sefer | 0.994524542 | [0.989156749, 0.999921465] | 0.997112763 | 20 | 19 | 2.093024054 |
| large_dense | clean_root_faults_log_ratio | sefer_prefer_prefix | mi | 125.947534778 | [123.176627016, 128.780775224] | 125.679531700 | 20 | 19 | 2.093024054 |
| large_dense | clean_root_faults_log_ratio | sefer_prefer_prefix | sys | 0.263139824 | [0.257129746, 0.269290381] | 0.263303838 | 20 | 19 | 2.093024054 |
| large_dense | diag_root_faults_log_ratio | sefer_prefault | sefer | 0.999988060 | [0.999959166, 1.000016955] | 0.999980104 | 5 | 4 | 2.776445105 |
| large_dense | diag_root_faults_log_ratio | sefer_prefault | mi | 126.091237695 | [125.591310252, 126.593155143] | 125.927957700 | 5 | 4 | 2.776445105 |
| large_dense | diag_root_faults_log_ratio | sefer_prefault | sys | 0.269291901 | [0.258825180, 0.280181889] | 0.268332000 | 5 | 4 | 2.776445105 |
| large_dense | diag_root_faults_log_ratio | sefer_prefer_prefix | sefer | 0.997403481 | [0.991179858, 1.003666183] | 0.997135268 | 5 | 4 | 2.776445105 |
| large_dense | diag_root_faults_log_ratio | sefer_prefer_prefix | mi | 125.765341115 | [125.014407882, 126.520785034] | 125.497082847 | 5 | 4 | 2.776445105 |
| large_dense | diag_root_faults_log_ratio | sefer_prefer_prefix | sys | 0.268595887 | [0.256545096, 0.281212743] | 0.267560821 | 5 | 4 | 2.776445105 |
| large | clean_root_faults_log_ratio | sefer_prefault | sefer | 21.440182351 | [20.817859704, 22.081108518] | 21.371761862 | 20 | 19 | 2.093024054 |
| large | clean_root_faults_log_ratio | sefer_prefault | mi | 77.914478922 | [75.898116374, 79.984409571] | 77.940617855 | 20 | 19 | 2.093024054 |
| large | clean_root_faults_log_ratio | sefer_prefault | sys | 18.323745302 | [17.750460853, 18.915545047] | 18.232190635 | 20 | 19 | 2.093024054 |
| large | clean_root_faults_log_ratio | sefer_prefer_prefix | sefer | 1.001622670 | [1.000153890, 1.003093607] | 1.002910090 | 20 | 19 | 2.093024054 |
| large | clean_root_faults_log_ratio | sefer_prefer_prefix | mi | 3.639936786 | [3.590134697, 3.690429725] | 3.641963023 | 20 | 19 | 2.093024054 |
| large | clean_root_faults_log_ratio | sefer_prefer_prefix | sys | 0.856031838 | [0.849024721, 0.863096785] | 0.858052656 | 20 | 19 | 2.093024054 |
| large | diag_root_faults_log_ratio | sefer_prefault | sefer | 21.464170948 | [20.517692260, 22.454310584] | 21.897106109 | 5 | 4 | 2.776445105 |
| large | diag_root_faults_log_ratio | sefer_prefault | mi | 78.470392790 | [75.604139093, 81.445309984] | 78.785249458 | 5 | 4 | 2.776445105 |
| large | diag_root_faults_log_ratio | sefer_prefault | sys | 18.395997573 | [17.261355240, 19.605223460] | 18.979663394 | 5 | 4 | 2.776445105 |
| large | diag_root_faults_log_ratio | sefer_prefer_prefix | sefer | 1.000132551 | [0.995509197, 1.004777377] | 1.002304630 | 5 | 4 | 2.776445105 |
| large | diag_root_faults_log_ratio | sefer_prefer_prefix | mi | 3.656362704 | [3.577228980, 3.737246986] | 3.695981804 | 5 | 4 | 2.776445105 |
| large | diag_root_faults_log_ratio | sefer_prefer_prefix | sys | 0.857169654 | [0.840894531, 0.873759774] | 0.854663394 | 5 | 4 | 2.776445105 |

Root-fault medians by scenario, phase and arm; these are whole-process root counts, not phase counts:

| Scenario | Phase | Arm | n | Median root faults |
|---|---|---|---:|---:|
| large_dense | clean | sefer | 20 | 200691.000000000 |
| large_dense | clean | sefer_off_control | 20 | 200690.500000000 |
| large_dense | clean | sefer_prefault | 20 | 200692.000000000 |
| large_dense | clean | sefer_prefer_prefix | 20 | 198612.500000000 |
| large_dense | clean | mi | 20 | 1634.000000000 |
| large_dense | clean | sys | 20 | 784621.000000000 |
| large_dense | diag | sefer | 5 | 201046.000000000 |
| large_dense | diag | sefer_off_control | 5 | 201045.000000000 |
| large_dense | diag | sefer_prefault | 5 | 201042.000000000 |
| large_dense | diag | sefer_prefer_prefix | 5 | 198919.000000000 |
| large_dense | diag | mi | 5 | 1588.000000000 |
| large_dense | diag | sys | 5 | 784425.000000000 |
| large | clean | sefer | 20 | 4860.000000000 |
| large | clean | sefer_off_control | 20 | 4859.000000000 |
| large | clean | sefer_prefault | 20 | 103756.000000000 |
| large | clean | sefer_prefer_prefix | 20 | 4870.000000000 |
| large | clean | mi | 20 | 1347.500000000 |
| large | clean | sys | 20 | 5681.500000000 |
| large | diag | sefer | 5 | 4858.000000000 |
| large | diag | sefer_off_control | 5 | 4858.000000000 |
| large | diag | sefer_prefault | 5 | 108260.000000000 |
| large | diag | sefer_prefer_prefix | 5 | 4875.000000000 |
| large | diag | mi | 5 | 1319.000000000 |
| large | diag | sys | 5 | 5685.000000000 |

### Diagnostic window medians (instrumented ns, count, bytes)

| Scenario | Window | Arm | n | Median ns | Median count | Median bytes |
|---|---|---|---:|---:|---:|---:|
| large_dense | alloc | sefer | 5 | 24204486.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | alloc | sefer_off_control | 5 | 25277577.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | alloc | sefer_prefault | 5 | 250965941.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | alloc | sefer_prefer_prefix | 5 | 24692256.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | alloc | mi | 5 | 59904426.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | alloc | sys | 5 | 4007363.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | write | sefer | 5 | 561835755.000000000 | 6946776.000000000 | 6946776.000000000 |
| large_dense | write | sefer_off_control | 5 | 580044755.000000000 | 6946776.000000000 | 6946776.000000000 |
| large_dense | write | sefer_prefault | 5 | 306082231.000000000 | 6946776.000000000 | 6946776.000000000 |
| large_dense | write | sefer_prefer_prefix | 5 | 548159427.000000000 | 6946776.000000000 | 6946776.000000000 |
| large_dense | write | mi | 5 | 303510621.000000000 | 6946776.000000000 | 6946776.000000000 |
| large_dense | write | sys | 5 | 1153678761.000000000 | 6946776.000000000 | 6946776.000000000 |
| large_dense | free | sefer | 5 | 21480700.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | free | sefer_off_control | 5 | 21842158.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | free | sefer_prefault | 5 | 21753296.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | free | sefer_prefer_prefix | 5 | 19893553.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | free | mi | 5 | 4880455.000000000 | 5196.000000000 | 28443277335.000000000 |
| large_dense | free | sys | 5 | 68303468.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | alloc | sefer | 5 | 66372258.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | alloc | sefer_off_control | 5 | 66194489.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | alloc | sefer_prefault | 5 | 227376552.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | alloc | sefer_prefer_prefix | 5 | 68788155.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | alloc | mi | 5 | 135111301.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | alloc | sys | 5 | 7336247.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | write | sefer | 5 | 0.000000000 | 0.000000000 | 0.000000000 |
| large | write | sefer_off_control | 5 | 0.000000000 | 0.000000000 | 0.000000000 |
| large | write | sefer_prefault | 5 | 0.000000000 | 0.000000000 | 0.000000000 |
| large | write | sefer_prefer_prefix | 5 | 0.000000000 | 0.000000000 | 0.000000000 |
| large | write | mi | 5 | 0.000000000 | 0.000000000 | 0.000000000 |
| large | write | sys | 5 | 0.000000000 | 0.000000000 | 0.000000000 |
| large | free | sefer | 5 | 3567994.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | free | sefer_off_control | 5 | 3549295.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | free | sefer_prefault | 5 | 11208087.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | free | sefer_prefer_prefix | 5 | 3696826.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | free | mi | 5 | 1515884.000000000 | 5196.000000000 | 28443277335.000000000 |
| large | free | sys | 5 | 1144320.000000000 | 5196.000000000 | 28443277335.000000000 |

### Diagnostic activation counters and kernel support (per arm, summed across five repetitions)

| Scenario | Metric | Arm | n | Value |
|---|---|---|---:|---:|
| large_dense | diag_activation_counter_sum_prefault_eligible_calls | sefer | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefault_kernel_accepted | sefer | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefault_refusals | sefer | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefix_hits | sefer | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefix_deviations | sefer | 5 | 0.000000000 |
| large_dense | diag_independent_P381_hits_sum | sefer | 5 | 19348.000000000 |
| large_dense | diag_supported_kernel_status | sefer | 5 | True |
| large_dense | diag_activation_counter_sum_prefault_eligible_calls | sefer_off_control | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefault_kernel_accepted | sefer_off_control | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefault_refusals | sefer_off_control | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefix_hits | sefer_off_control | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefix_deviations | sefer_off_control | 5 | 0.000000000 |
| large_dense | diag_independent_P381_hits_sum | sefer_off_control | 5 | 19348.000000000 |
| large_dense | diag_supported_kernel_status | sefer_off_control | 5 | True |
| large_dense | diag_activation_counter_sum_prefault_eligible_calls | sefer_prefault | 5 | 1062.000000000 |
| large_dense | diag_activation_counter_sum_prefault_kernel_accepted | sefer_prefault | 5 | 1062.000000000 |
| large_dense | diag_activation_counter_sum_prefault_refusals | sefer_prefault | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefix_hits | sefer_prefault | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefix_deviations | sefer_prefault | 5 | 0.000000000 |
| large_dense | diag_independent_P381_hits_sum | sefer_prefault | 5 | 19348.000000000 |
| large_dense | diag_supported_kernel_status | sefer_prefault | 5 | True |
| large_dense | diag_activation_counter_sum_prefault_eligible_calls | sefer_prefer_prefix | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefault_kernel_accepted | sefer_prefer_prefix | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefault_refusals | sefer_prefer_prefix | 5 | 0.000000000 |
| large_dense | diag_activation_counter_sum_prefix_hits | sefer_prefer_prefix | 5 | 19347.000000000 |
| large_dense | diag_activation_counter_sum_prefix_deviations | sefer_prefer_prefix | 5 | 12974.000000000 |
| large_dense | diag_independent_P381_hits_sum | sefer_prefer_prefix | 5 | 19347.000000000 |
| large_dense | diag_supported_kernel_status | sefer_prefer_prefix | 5 | True |
| large | diag_activation_counter_sum_prefault_eligible_calls | sefer | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefault_kernel_accepted | sefer | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefault_refusals | sefer | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefix_hits | sefer | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefix_deviations | sefer | 5 | 0.000000000 |
| large | diag_independent_P381_hits_sum | sefer | 5 | 19348.000000000 |
| large | diag_supported_kernel_status | sefer | 5 | True |
| large | diag_activation_counter_sum_prefault_eligible_calls | sefer_off_control | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefault_kernel_accepted | sefer_off_control | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefault_refusals | sefer_off_control | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefix_hits | sefer_off_control | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefix_deviations | sefer_off_control | 5 | 0.000000000 |
| large | diag_independent_P381_hits_sum | sefer_off_control | 5 | 19348.000000000 |
| large | diag_supported_kernel_status | sefer_off_control | 5 | True |
| large | diag_activation_counter_sum_prefault_eligible_calls | sefer_prefault | 5 | 1062.000000000 |
| large | diag_activation_counter_sum_prefault_kernel_accepted | sefer_prefault | 5 | 1062.000000000 |
| large | diag_activation_counter_sum_prefault_refusals | sefer_prefault | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefix_hits | sefer_prefault | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefix_deviations | sefer_prefault | 5 | 0.000000000 |
| large | diag_independent_P381_hits_sum | sefer_prefault | 5 | 19348.000000000 |
| large | diag_supported_kernel_status | sefer_prefault | 5 | True |
| large | diag_activation_counter_sum_prefault_eligible_calls | sefer_prefer_prefix | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefault_kernel_accepted | sefer_prefer_prefix | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefault_refusals | sefer_prefer_prefix | 5 | 0.000000000 |
| large | diag_activation_counter_sum_prefix_hits | sefer_prefer_prefix | 5 | 19347.000000000 |
| large | diag_activation_counter_sum_prefix_deviations | sefer_prefer_prefix | 5 | 12974.000000000 |
| large | diag_independent_P381_hits_sum | sefer_prefer_prefix | 5 | 19347.000000000 |
| large | diag_supported_kernel_status | sefer_prefer_prefix | 5 | True |

#### large_dense: OFF-control and preregistered decisions

OFF-control/OFF CI: [0.996041580, 1.015948609], valid=True; usable_for_decision=True; activation_go=False.

#### large: OFF-control and preregistered decisions

OFF-control/OFF CI: [0.985393276, 0.996702818], valid=True; usable_for_decision=True; activation_go=False.

### Existing P429 reducer stdout (UTF-8 text with LF-normalized newlines; commands and return codes)

#### `python -B -I docs/perf/p429/p429_slot_tools.py reduce large_dense <private-tempdir>` - rc=0
```json
{
  "scenario": "large_dense",
  "families": {
    "sefer_prefault": {
      "stats": {
        "geomean": 0.9362866608855639,
        "ci_lo": 0.9283007234684142,
        "ci_hi": 0.9443412993117922,
        "median": 0.9377867256481757
      },
      "verdict_5pct": "win_5pct",
      "parity_vs_mi": null,
      "sparse_harm": null,
      "activation": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      },
      "wall_clock_stats_separate": true
    },
    "sefer_prefer_prefix": {
      "stats": {
        "geomean": 1.0020215568986555,
        "ci_lo": 0.9891557938989639,
        "ci_hi": 1.0150546624530639,
        "median": 0.9964380392946972
      },
      "verdict_5pct": "reject_5pct_win",
      "parity_vs_mi": null,
      "sparse_harm": null,
      "activation": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      },
      "wall_clock_stats_separate": true
    }
  },
  "off_control": {
    "ci_lo": 0.9960415801814976,
    "ci_hi": 1.0159486092176895,
    "valid": true
  },
  "memory": {
    "sefer_prefault": {
      "median_rss_mib": 1996.263671875,
      "blocks_recommendation": false
    },
    "sefer_prefer_prefix": {
      "median_rss_mib": 2009.26953125,
      "blocks_recommendation": false
    }
  },
  "activation": {
    "sefer_prefault": {
      "prefault": "on_ok",
      "prefix": "off_ok"
    },
    "sefer_prefer_prefix": {
      "prefault": "off_ok",
      "prefix": "on_ok"
    },
    "_unsupported_prefault_reps": []
  },
  "blockers": [
    "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
  ],
  "activation_qualification": {
    "global": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
    "activation_go": false,
    "families": {
      "sefer_prefault": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      },
      "sefer_prefer_prefix": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      }
    },
    "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f",
    "wall_clock_stats_separate": true
  },
  "activation_go": false,
  "activation_go_blockers": [
    "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
  ],
  "usable_for_decision": true,
  "unusable_reasons": []
}

```

#### `python -B -I docs/perf/p429/p429_slot_tools.py oracle large_dense <private-tempdir>` - rc=0
```json
{
  "scenario": "large_dense",
  "activation": {
    "sefer_prefault": {
      "prefault": "on_ok",
      "prefix": "off_ok"
    },
    "sefer_prefer_prefix": {
      "prefault": "off_ok",
      "prefix": "on_ok"
    },
    "_unsupported_prefault_reps": []
  },
  "activation_qualification": {
    "global": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
    "activation_go": false,
    "families": {
      "sefer_prefault": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      },
      "sefer_prefer_prefix": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      }
    },
    "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f",
    "wall_clock_stats_separate": true
  },
  "activation_go": false,
  "blockers": [
    "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
  ],
  "records": [
    {
      "rep": 1,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 24204486,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 561835755,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 21480700,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 25277577,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 580044755,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 21842158,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 201,
          "prefault_kernel_accepted": 201,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 250965941,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 286217257,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 19162881,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3814,
          "prefix_deviations": 2457
        },
        "independent_p381_large_cache_hits_delta": 3814
      },
      "windows": {
        "alloc": {
          "ns": 24692256,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 544686740,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 19624365,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 56606807,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 285940185,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 4764892,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 3706491,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 1029284401,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 39699469,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 23845422,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 538872680,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 19730866,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 23995412,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 543405352,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 19450443,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 201,
          "prefault_kernel_accepted": 201,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 246274389,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 283081554,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 19279227,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3814,
          "prefix_deviations": 2457
        },
        "independent_p381_large_cache_hits_delta": 3814
      },
      "windows": {
        "alloc": {
          "ns": 24396497,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 543359656,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 19893553,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 57396490,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 285320280,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 4651548,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 3837171,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 1028654673,
          "count": 6946776,
          "bytes": 6946776
        },
        "free": {
          "ns": 40507019,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 26020096,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 617240910,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 23488294,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 25572931,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 600812563,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 22529379,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 228,
          "prefault_kernel_accepted": 228,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 276903989,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 306082231,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 24894216,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3895,
          "prefix_deviations": 2696
        },
        "independent_p381_large_cache_hits_delta": 3895
      },
      "windows": {
        "alloc": {
          "ns": 25576687,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 628647528,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 22211820,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 68752008,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 318325986,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 4975422,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 4177997,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 1219330142,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 70108145,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 25831204,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 611123496,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 23446228,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 25677850,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 601419235,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 23057389,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 228,
          "prefault_kernel_accepted": 228,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 276779568,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 309636322,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 23067721,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3895,
          "prefix_deviations": 2696
        },
        "independent_p381_large_cache_hits_delta": 3895
      },
      "windows": {
        "alloc": {
          "ns": 25546924,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 594575808,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 22933510,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 68682135,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 317106469,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 4887866,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 4112048,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 1177798023,
          "count": 6898694,
          "bytes": 6898694
        },
        "free": {
          "ns": 68303468,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3930
      },
      "windows": {
        "alloc": {
          "ns": 23068351,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 552506006,
          "count": 7008146,
          "bytes": 7008146
        },
        "free": {
          "ns": 19788684,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3930
      },
      "windows": {
        "alloc": {
          "ns": 23041614,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 549357427,
          "count": 7008146,
          "bytes": 7008146
        },
        "free": {
          "ns": 20188256,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 204,
          "prefault_kernel_accepted": 204,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3930
      },
      "windows": {
        "alloc": {
          "ns": 244978471,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 330728003,
          "count": 7008146,
          "bytes": 7008146
        },
        "free": {
          "ns": 21753296,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3929,
          "prefix_deviations": 2668
        },
        "independent_p381_large_cache_hits_delta": 3929
      },
      "windows": {
        "alloc": {
          "ns": 23758579,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 548159427,
          "count": 7008146,
          "bytes": 7008146
        },
        "free": {
          "ns": 19612350,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 59904426,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 303510621,
          "count": 7008146,
          "bytes": 7008146
        },
        "free": {
          "ns": 4880455,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 4007363,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 1153678761,
          "count": 7008146,
          "bytes": 7008146
        },
        "free": {
          "ns": 73300936,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    }
  ],
  "valid": true
}

```

#### `python -B -I docs/perf/p429/p429_slot_tools.py reduce large <private-tempdir>` - rc=0
```json
{
  "scenario": "large",
  "families": {
    "sefer_prefault": {
      "stats": {
        "geomean": 3.545084204192125,
        "ci_lo": 3.378962073999325,
        "ci_hi": 3.7193735057042328,
        "median": 3.518274360598186
      },
      "verdict_5pct": "reject_5pct_win",
      "parity_vs_mi": null,
      "sparse_harm": true,
      "activation": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      },
      "wall_clock_stats_separate": true
    },
    "sefer_prefer_prefix": {
      "stats": {
        "geomean": 1.003085612128032,
        "ci_lo": 0.984423751434403,
        "ci_hi": 1.0221012483619618,
        "median": 1.0044167771525503
      },
      "verdict_5pct": "reject_5pct_win",
      "parity_vs_mi": true,
      "sparse_harm": true,
      "activation": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      },
      "wall_clock_stats_separate": true
    }
  },
  "off_control": {
    "ci_lo": 0.985393276208013,
    "ci_hi": 0.9967028180435042,
    "valid": true
  },
  "memory": {
    "sefer_prefault": {
      "median_rss_mib": 1621.23828125,
      "blocks_recommendation": true
    },
    "sefer_prefer_prefix": {
      "median_rss_mib": 520.328125,
      "blocks_recommendation": false
    }
  },
  "activation": {
    "sefer_prefault": {
      "prefault": "on_ok",
      "prefix": "off_ok"
    },
    "sefer_prefer_prefix": {
      "prefault": "off_ok",
      "prefix": "on_ok"
    },
    "_unsupported_prefault_reps": []
  },
  "blockers": [
    "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
  ],
  "activation_qualification": {
    "global": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
    "activation_go": false,
    "families": {
      "sefer_prefault": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      },
      "sefer_prefer_prefix": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      }
    },
    "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f",
    "wall_clock_stats_separate": true
  },
  "activation_go": false,
  "activation_go_blockers": [
    "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
  ],
  "usable_for_decision": true,
  "unusable_reasons": []
}

```

#### `python -B -I docs/perf/p429/p429_slot_tools.py oracle large <private-tempdir>` - rc=0
```json
{
  "scenario": "large",
  "activation": {
    "sefer_prefault": {
      "prefault": "on_ok",
      "prefix": "off_ok"
    },
    "sefer_prefer_prefix": {
      "prefault": "off_ok",
      "prefix": "on_ok"
    },
    "_unsupported_prefault_reps": []
  },
  "activation_qualification": {
    "global": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
    "activation_go": false,
    "families": {
      "sefer_prefault": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      },
      "sefer_prefer_prefix": {
        "verdict": "PLAUSIBLE/INSUFFICIENT \u043f\u043e \u0431\u0430\u0439\u0442\u0430\u043c",
        "activation_go": false,
        "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
      }
    },
    "blocker": "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f",
    "wall_clock_stats_separate": true
  },
  "activation_go": false,
  "blockers": [
    "\u0431\u0430\u0439\u0442\u044b populate \u043d\u0435 \u0441\u0432\u0435\u0440\u044f\u044e\u0442\u0441\u044f: \u043d\u0443\u0436\u0435\u043d \u0441\u0447\u0451\u0442\u0447\u0438\u043a \u0431\u0430\u0439\u0442\u043e\u0432 \u0432 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u0435 \u0438\u043b\u0438 \u0441\u043e\u0433\u043b\u0430\u0441\u043e\u0432\u0430\u043d\u043d\u043e\u0435 \u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\u0435 \u043a\u0440\u0438\u0442\u0435\u0440\u0438\u044f"
  ],
  "records": [
    {
      "rep": 1,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 64916248,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3403074,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 64583293,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3133045,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 201,
          "prefault_kernel_accepted": 201,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 227376552,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 10721712,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3814,
          "prefix_deviations": 2457
        },
        "independent_p381_large_cache_hits_delta": 3814
      },
      "windows": {
        "alloc": {
          "ns": 65959217,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3775411,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 125510135,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 1439624,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 1,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 7254559,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 928019,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 69443058,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3635167,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 65207965,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3603941,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 201,
          "prefault_kernel_accepted": 201,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3817
      },
      "windows": {
        "alloc": {
          "ns": 226227828,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 10804364,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3814,
          "prefix_deviations": 2457
        },
        "independent_p381_large_cache_hits_delta": 3814
      },
      "windows": {
        "alloc": {
          "ns": 69891228,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3696826,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 133809744,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 1480926,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 2,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 7461192,
          "count": 5186,
          "bytes": 28443277335
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 906340,
          "count": 5186,
          "bytes": 28443277335
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 66372258,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3613535,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 66194489,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3834655,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 228,
          "prefault_kernel_accepted": 228,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 269664770,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 14156963,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3895,
          "prefix_deviations": 2696
        },
        "independent_p381_large_cache_hits_delta": 3895
      },
      "windows": {
        "alloc": {
          "ns": 68788155,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3952176,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 145481553,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 1603273,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 3,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 7336247,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 1144320,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 66166899,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3567994,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 66898656,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3549295,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 228,
          "prefault_kernel_accepted": 228,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3892
      },
      "windows": {
        "alloc": {
          "ns": 251473376,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 12419130,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3895,
          "prefix_deviations": 2696
        },
        "independent_p381_large_cache_hits_delta": 3895
      },
      "windows": {
        "alloc": {
          "ns": 67770781,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3339585,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 141663519,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 1515884,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 4,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 7359391,
          "count": 5204,
          "bytes": 28246308219
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 1162105,
          "count": 5204,
          "bytes": 28246308219
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sefer",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3930
      },
      "windows": {
        "alloc": {
          "ns": 67613272,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3380228,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sefer_off_control",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3930
      },
      "windows": {
        "alloc": {
          "ns": 67289411,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3356324,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sefer_prefault",
      "activation": {
        "applicable": true,
        "prefault": "on_ok",
        "prefix": "off_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 204,
          "prefault_kernel_accepted": 204,
          "prefault_refusals": 0,
          "prefix_hits": 0,
          "prefix_deviations": 0
        },
        "independent_p381_large_cache_hits_delta": 3930
      },
      "windows": {
        "alloc": {
          "ns": 220496177,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 11208087,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sefer_prefer_prefix",
      "activation": {
        "applicable": true,
        "prefault": "off_ok",
        "prefix": "on_ok",
        "supported_kernel": true,
        "counters": {
          "prefault_eligible_calls": 0,
          "prefault_kernel_accepted": 0,
          "prefault_refusals": 0,
          "prefix_hits": 3929,
          "prefix_deviations": 2668
        },
        "independent_p381_large_cache_hits_delta": 3929
      },
      "windows": {
        "alloc": {
          "ns": 69405803,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 3541753,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "mi",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 135111301,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 1516401,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    },
    {
      "rep": 5,
      "slot_arm": "sys",
      "activation": {
        "applicable": false,
        "prefault": null,
        "prefix": null,
        "supported_kernel": null,
        "counters": null,
        "independent_p381_large_cache_hits_delta": null
      },
      "windows": {
        "alloc": {
          "ns": 7279816,
          "count": 5196,
          "bytes": 28694691700
        },
        "write": {
          "ns": 0,
          "count": 0,
          "bytes": 0
        },
        "free": {
          "ns": 1344152,
          "count": 5196,
          "bytes": 28694691700
        }
      }
    }
  ],
  "valid": true
}

```

<!-- END P429 GENERATED -->
