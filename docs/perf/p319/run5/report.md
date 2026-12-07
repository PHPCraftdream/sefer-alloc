# P319 lever decision report (generated)

vendor: amd; violations: 0; enforcement problems: 0

## Criteria

- C1/C2 realloc-x1p25-1mib-copied lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=0.0737 ci95=[0.0667, 0.0814] threshold=0.8000 status=PASS
- C1/C2 realloc-x1p25-1mib-copied-warm lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=0.5496 ci95=[0.5227, 0.5779] threshold=0.8000 status=PASS
- C3 wild lever/base ns_per_op <= 1.03: point=0.9956 ci95=[0.9745, 1.0172] threshold=1.0300 status=PASS
- C3 phase lever/base ns_per_op <= 1.03: point=0.9809 ci95=[0.9685, 0.9934] threshold=1.0300 status=PASS
- C3 grow64 lever/base ns_per_op <= 1.03: point=0.9985 ci95=[0.9880, 1.0091] threshold=1.0300 status=PASS
- C3 growmix lever/base ns_per_op <= 1.03: point=0.9958 ci95=[0.9909, 1.0008] threshold=1.0300 status=PASS
- C3 large lever/base ns_per_op <= 1.03: point=0.9983 ci95=[0.9919, 1.0048] threshold=1.0300 status=PASS
- C4 wild peak RSS lever/base median ratio <= 1.1 (lever_median_kb=127653888.0, base_median_kb=124853589.33333333): point=1.0224 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 phase peak RSS lever/base median ratio <= 1.1 (lever_median_kb=330138965.3333333, base_median_kb=329075370.6666667): point=1.0032 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 grow64 peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1367532202.6666667, base_median_kb=1367171754.6666667): point=1.0003 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 growmix peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1368644266.6666667, base_median_kb=1368298837.3333333): point=1.0003 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 large peak RSS lever/base median ratio <= 1.1 (lever_median_kb=556869632.0, base_median_kb=553419434.6666666): point=1.0062 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=70521.33333333333, base_median_kb=68538.0): point=1.0289 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-fresh peak RSS lever/base median ratio <= 1.1 (lever_median_kb=136393.33333333334, base_median_kb=134362.66666666666): point=1.0151 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22492.0, base_median_kb=22492.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22492.0, base_median_kb=22492.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22492.0, base_median_kb=22492.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22492.0, base_median_kb=22492.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C5 empty RSS floor paired per-ordinal diff median <= 2.1 MiB (lever_median_kb=22492.0, base_median_kb=22492.0, mi_median_kb=22492.0): point=0.0000 ci95=[n/a, n/a] threshold=2.1000 status=PASS
- C6 empty start-time paired per-ordinal diff median <= 100.0 us: point=45.2625 ci95=[n/a, n/a] threshold=100.0000 status=PASS
- O1 activation oracle (strict cells only: p313 x1.25 cold/warm + empty primordial): lever AnonHugePages median > 0, base == 0; other cells reported, not gated: point=n/a ci95=[n/a, n/a] threshold=n/a status=PASS
- O2 config oracle: config family thp_req==thp_res==1 for base+lever (sefer_pool arm; WJ_THP default; empty family carries no config and is not required; mi excluded — mimalloc exposes no Sefer counter): point=n/a ci95=[n/a, n/a] threshold=n/a status=PASS

## All-arm medians per cell (peak RSS kb; AnonHugePages kb) — descriptive, all three arms (p313 RSS = ru_maxrss process peak; g1 RSS = peak_rss; acceptance ratio remains lever/base)

- g1 wild: base=(rss=124858368.0, ahp=92274688.0) lever=(rss=127639552.0, ahp=96468992.0) mi=(rss=441182208.0, ahp=436207616.0)
- g1 phase: base=(rss=329068544.0, ahp=310378496.0) lever=(rss=330133504.0, ahp=314572800.0) mi=(rss=573308928.0, ahp=568328192.0)
- g1 grow64: base=(rss=1367175168.0, ahp=201326592.0) lever=(rss=1367523328.0, ahp=205520896.0) mi=(rss=1218334720.0, ahp=1080033280.0)
- g1 growmix: base=(rss=1368305664.0, ahp=1331691520.0) lever=(rss=1368633344.0, ahp=1335885824.0) mi=(rss=1218856960.0, ahp=1191182336.0)
- g1 large: base=(rss=553410560.0, ahp=148897792.0) lever=(rss=556855296.0, ahp=153092096.0) mi=(rss=1287831552.0, ahp=1283457024.0)
- p313 z1m-warm: base=(rss=68544.0, ahp=0.0) lever=(rss=70528.0, ahp=2048.0) mi=(rss=101516.0, ahp=98304.0)
- p313 z1m-fresh: base=(rss=134380.0, ahp=0.0) lever=(rss=136404.0, ahp=2048.0) mi=(rss=146572.0, ahp=143360.0)
- p313 realloc-x1p25-1mib-copied [O1-strict]: base=(rss=22492.0, ahp=0.0) lever=(rss=22492.0, ahp=2048.0) mi=(rss=22492.0, ahp=6144.0)
- p313 realloc-x1p25-1mib-copied-warm [O1-strict]: base=(rss=22492.0, ahp=0.0) lever=(rss=22492.0, ahp=4096.0) mi=(rss=22492.0, ahp=14336.0)
- p313 realloc-x2-4mib-copied: base=(rss=22492.0, ahp=0.0) lever=(rss=22492.0, ahp=2048.0) mi=(rss=22492.0, ahp=18432.0)
- p313 realloc-x2-4mib-copied-warm: base=(rss=22492.0, ahp=0.0) lever=(rss=22492.0, ahp=2048.0) mi=(rss=22492.0, ahp=18432.0)
- empty empty [O1-strict]: base=(rss=22492.0, ahp=0.0) lever=(rss=22492.0, ahp=2048.0) mi=(rss=22492.0, ahp=4096.0)

decision: PASS (0 violations)
