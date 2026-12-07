# P319 lever decision report (generated)

vendor: intel; violations: 3; enforcement problems: 0

## Criteria

- C1/C2 realloc-x1p25-1mib-copied lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=0.1067 ci95=[0.1035, 0.1101] threshold=1.0300 status=PASS
- C1/C2 realloc-x1p25-1mib-copied-warm lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=1.1140 ci95=[1.0295, 1.2055] threshold=1.0300 status=FAIL
- C3 wild lever/base ns_per_op <= 1.03: point=1.0123 ci95=[1.0082, 1.0164] threshold=1.0300 status=PASS
- C3 phase lever/base ns_per_op <= 1.03: point=1.0001 ci95=[0.9978, 1.0025] threshold=1.0300 status=PASS
- C3 grow64 lever/base ns_per_op <= 1.03: point=0.9991 ci95=[0.9958, 1.0025] threshold=1.0300 status=PASS
- C3 growmix lever/base ns_per_op <= 1.03: point=1.0417 ci95=[1.0377, 1.0458] threshold=1.0300 status=FAIL
- C3 large lever/base ns_per_op <= 1.03: point=1.0008 ci95=[0.9974, 1.0042] threshold=1.0300 status=PASS
- C4 wild peak RSS lever/base median ratio <= 1.1 (lever_median_kb=127842304.0, base_median_kb=125050197.33333333): point=1.0224 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 phase peak RSS lever/base median ratio <= 1.1 (lever_median_kb=330307584.0, base_median_kb=329274709.3333333): point=1.0032 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 grow64 peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1367524693.3333333, base_median_kb=1367175168.0): point=1.0003 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 growmix peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1368828586.6666667, base_median_kb=1368468821.3333333): point=1.0003 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 large peak RSS lever/base median ratio <= 1.1 (lever_median_kb=557065557.3333334, base_median_kb=553592149.3333334): point=1.0063 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=70522.66666666667, base_median_kb=68529.33333333333): point=1.0291 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-fresh peak RSS lever/base median ratio <= 1.1 (lever_median_kb=136384.66666666666, base_median_kb=134368.66666666666): point=1.0150 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22532.0, base_median_kb=22532.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22532.0, base_median_kb=22532.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22532.0, base_median_kb=22532.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22532.0, base_median_kb=22532.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C5 empty RSS floor paired per-ordinal diff median <= 2.1 MiB (lever_median_kb=22700.0, base_median_kb=22700.0, mi_median_kb=22700.0): point=0.0000 ci95=[n/a, n/a] threshold=2.1000 status=PASS
- C6 empty start-time paired per-ordinal diff median <= 100.0 us: point=133.3020 ci95=[n/a, n/a] threshold=100.0000 status=FAIL
- O1 activation oracle (strict cells only: p313 x1.25 cold/warm + empty primordial): lever AnonHugePages median > 0, base == 0; other cells reported, not gated: point=n/a ci95=[n/a, n/a] threshold=n/a status=PASS
- O2 config oracle: config family thp_req==thp_res==1 for base+lever (sefer_pool arm; WJ_THP default; empty family carries no config and is not required; mi excluded — mimalloc exposes no Sefer counter): point=n/a ci95=[n/a, n/a] threshold=n/a status=PASS

## All-arm medians per cell (peak RSS kb; AnonHugePages kb) — descriptive, all three arms (p313 RSS = ru_maxrss process peak; g1 RSS = peak_rss; acceptance ratio remains lever/base)

- g1 wild: base=(rss=125075456.0, ahp=92274688.0) lever=(rss=127864832.0, ahp=96468992.0) mi=(rss=441200640.0, ahp=436207616.0)
- g1 phase: base=(rss=329277440.0, ahp=310378496.0) lever=(rss=330336256.0, ahp=314572800.0) mi=(rss=573313024.0, ahp=568328192.0)
- g1 grow64: base=(rss=1367187456.0, ahp=201326592.0) lever=(rss=1367517184.0, ahp=205520896.0) mi=(rss=1218371584.0, ahp=1080033280.0)
- g1 growmix: base=(rss=1368481792.0, ahp=1331691520.0) lever=(rss=1368838144.0, ahp=1335885824.0) mi=(rss=1218891776.0, ahp=1191182336.0)
- g1 large: base=(rss=553611264.0, ahp=148897792.0) lever=(rss=557064192.0, ahp=153092096.0) mi=(rss=1287909376.0, ahp=1283457024.0)
- p313 z1m-warm: base=(rss=68544.0, ahp=0.0) lever=(rss=70532.0, ahp=2048.0) mi=(rss=101512.0, ahp=98304.0)
- p313 z1m-fresh: base=(rss=134380.0, ahp=0.0) lever=(rss=136400.0, ahp=2048.0) mi=(rss=146576.0, ahp=143360.0)
- p313 realloc-x1p25-1mib-copied [O1-strict]: base=(rss=22532.0, ahp=0.0) lever=(rss=22532.0, ahp=2048.0) mi=(rss=22532.0, ahp=6144.0)
- p313 realloc-x1p25-1mib-copied-warm [O1-strict]: base=(rss=22532.0, ahp=0.0) lever=(rss=22532.0, ahp=4096.0) mi=(rss=22532.0, ahp=14336.0)
- p313 realloc-x2-4mib-copied: base=(rss=22532.0, ahp=0.0) lever=(rss=22532.0, ahp=2048.0) mi=(rss=22532.0, ahp=18432.0)
- p313 realloc-x2-4mib-copied-warm: base=(rss=22532.0, ahp=0.0) lever=(rss=22532.0, ahp=2048.0) mi=(rss=22532.0, ahp=18432.0)
- empty empty [O1-strict]: base=(rss=22700.0, ahp=0.0) lever=(rss=22700.0, ahp=2048.0) mi=(rss=22700.0, ahp=4096.0)

decision: FAIL (3 violations)
