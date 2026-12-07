# P319 lever decision report (generated)

vendor: amd; violations: 0; enforcement problems: 0

## Criteria

- C1/C2 realloc-x1p25-1mib-copied lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=0.1061 ci95=[0.0932, 0.1208] threshold=0.8000 status=PASS
- C1/C2 realloc-x1p25-1mib-copied-warm lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=0.6063 ci95=[0.5680, 0.6472] threshold=0.8000 status=PASS
- C3 wild lever/base ns_per_op <= 1.03: point=0.9946 ci95=[0.9820, 1.0074] threshold=1.0300 status=PASS
- C3 phase lever/base ns_per_op <= 1.03: point=1.0060 ci95=[0.9998, 1.0123] threshold=1.0300 status=PASS
- C3 grow64 lever/base ns_per_op <= 1.03: point=0.9994 ci95=[0.9950, 1.0038] threshold=1.0300 status=PASS
- C3 growmix lever/base ns_per_op <= 1.03: point=0.9975 ci95=[0.9928, 1.0022] threshold=1.0300 status=PASS
- C3 large lever/base ns_per_op <= 1.03: point=0.9924 ci95=[0.9797, 1.0054] threshold=1.0300 status=PASS
- C4 wild peak RSS lever/base median ratio <= 1.1 (lever_median_kb=127635456.0, base_median_kb=124844032.0): point=1.0224 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 phase peak RSS lever/base median ratio <= 1.1 (lever_median_kb=330125312.0, base_median_kb=329082880.0): point=1.0032 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 grow64 peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1367509674.6666667, base_median_kb=1367169706.6666667): point=1.0002 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 growmix peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1368647680.0, base_median_kb=1368289962.6666667): point=1.0003 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 large peak RSS lever/base median ratio <= 1.1 (lever_median_kb=556883285.3333334, base_median_kb=553411242.6666666): point=1.0063 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=70520.66666666667, base_median_kb=68522.66666666667): point=1.0291 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-fresh peak RSS lever/base median ratio <= 1.1 (lever_median_kb=136383.33333333334, base_median_kb=134376.66666666666): point=1.0150 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22592.0, base_median_kb=22592.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22592.0, base_median_kb=22592.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22592.0, base_median_kb=22592.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22592.0, base_median_kb=22592.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C5 empty RSS floor paired per-ordinal diff median <= 2.1 MiB (lever_median_kb=22616.0, base_median_kb=22616.0, mi_median_kb=22616.0): point=0.0000 ci95=[n/a, n/a] threshold=2.1000 status=PASS
- C6 empty start-time paired per-ordinal diff median <= 100.0 us: point=80.0720 ci95=[n/a, n/a] threshold=100.0000 status=PASS
- O1 activation oracle (strict cells only: p313 x1.25 cold/warm + empty primordial): lever AnonHugePages median > 0, base == 0; other cells reported, not gated: point=n/a ci95=[n/a, n/a] threshold=n/a status=PASS
- O2 config oracle: config family thp_req==thp_res==1 for base+lever (sefer_pool arm; WJ_THP default; empty family carries no config and is not required; mi excluded — mimalloc exposes no Sefer counter): point=n/a ci95=[n/a, n/a] threshold=n/a status=PASS

## All-arm medians per cell (peak RSS kb; AnonHugePages kb) — descriptive, all three arms (p313 RSS = ru_maxrss process peak; g1 RSS = peak_rss; acceptance ratio remains lever/base)

- g1 wild: base=(rss=124850176.0, ahp=92274688.0) lever=(rss=127637504.0, ahp=96468992.0) mi=(rss=441192448.0, ahp=436207616.0)
- g1 phase: base=(rss=329076736.0, ahp=310378496.0) lever=(rss=330127360.0, ahp=314572800.0) mi=(rss=573333504.0, ahp=568328192.0)
- g1 grow64: base=(rss=1367164928.0, ahp=201326592.0) lever=(rss=1367511040.0, ahp=205520896.0) mi=(rss=1218336768.0, ahp=1080033280.0)
- g1 growmix: base=(rss=1368289280.0, ahp=1331691520.0) lever=(rss=1368637440.0, ahp=1335885824.0) mi=(rss=1218850816.0, ahp=1191182336.0)
- g1 large: base=(rss=553408512.0, ahp=148897792.0) lever=(rss=556877824.0, ahp=153092096.0) mi=(rss=1287827456.0, ahp=1283457024.0)
- p313 z1m-warm: base=(rss=68544.0, ahp=0.0) lever=(rss=70530.0, ahp=2048.0) mi=(rss=101512.0, ahp=98304.0)
- p313 z1m-fresh: base=(rss=134380.0, ahp=0.0) lever=(rss=136404.0, ahp=2048.0) mi=(rss=146572.0, ahp=143360.0)
- p313 realloc-x1p25-1mib-copied [O1-strict]: base=(rss=22592.0, ahp=0.0) lever=(rss=22592.0, ahp=2048.0) mi=(rss=22592.0, ahp=6144.0)
- p313 realloc-x1p25-1mib-copied-warm [O1-strict]: base=(rss=22592.0, ahp=0.0) lever=(rss=22592.0, ahp=4096.0) mi=(rss=22592.0, ahp=14336.0)
- p313 realloc-x2-4mib-copied: base=(rss=22592.0, ahp=0.0) lever=(rss=22592.0, ahp=2048.0) mi=(rss=22592.0, ahp=18432.0)
- p313 realloc-x2-4mib-copied-warm: base=(rss=22592.0, ahp=0.0) lever=(rss=22592.0, ahp=2048.0) mi=(rss=22592.0, ahp=18432.0)
- empty empty [O1-strict]: base=(rss=22616.0, ahp=0.0) lever=(rss=22616.0, ahp=2048.0) mi=(rss=22616.0, ahp=4096.0)

decision: PASS (0 violations)
