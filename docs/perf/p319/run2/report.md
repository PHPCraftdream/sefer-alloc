# P319 lever decision report (generated)

vendor: amd; violations: 3; enforcement problems: 154

## Criteria

- C1/C2 realloc-x1p25-1mib-copied lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=0.0824 ci95=[0.0790, 0.0858] threshold=0.8000 status=PASS
- C1/C2 realloc-x1p25-1mib-copied-warm lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=0.4118 ci95=[0.4005, 0.4234] threshold=0.8000 status=PASS
- C3 wild lever/base ns_per_op <= 1.03: point=0.9963 ci95=[0.9907, 1.0020] threshold=1.0300 status=PASS
- C3 phase lever/base ns_per_op <= 1.03: point=1.0062 ci95=[0.9982, 1.0142] threshold=1.0300 status=PASS
- C3 grow64 lever/base ns_per_op <= 1.03: point=1.0048 ci95=[0.9980, 1.0117] threshold=1.0300 status=PASS
- C3 growmix lever/base ns_per_op <= 1.03: point=0.9964 ci95=[0.9910, 1.0018] threshold=1.0300 status=PASS
- C3 large lever/base ns_per_op <= 1.03: point=0.9961 ci95=[0.9881, 1.0042] threshold=1.0300 status=PASS
- C4 wild peak RSS lever/base median ratio <= 1.1 (lever_median_kb=127652522.66666667, base_median_kb=124859050.66666667): point=1.0223 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 phase peak RSS lever/base median ratio <= 1.1 (lever_median_kb=330149205.3333333, base_median_kb=329076053.3333333): point=1.0032 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 grow64 peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1367513770.6666667, base_median_kb=1367166976.0): point=1.0003 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 growmix peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1368650410.6666667, base_median_kb=1368282453.3333333): point=1.0003 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 large peak RSS lever/base median ratio <= 1.1 (lever_median_kb=556887381.3333334, base_median_kb=553428309.3333334): point=1.0063 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=70513.33333333333, base_median_kb=68531.33333333333): point=1.0290 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-fresh peak RSS lever/base median ratio <= 1.1 (lever_median_kb=136394.66666666666, base_median_kb=134369.33333333334): point=1.0151 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22488.0, base_median_kb=22488.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22488.0, base_median_kb=22488.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22488.0, base_median_kb=22488.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22488.0, base_median_kb=22488.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C5 empty RSS floor paired per-ordinal diff median <= 2.1 MiB (lever_median_kb=None, base_median_kb=None, mi_median_kb=None): point=n/a ci95=[n/a, n/a] threshold=2.1000 status=NO_DATA
- C6 empty start-time paired per-ordinal diff median <= 100.0 us: point=n/a ci95=[n/a, n/a] threshold=100.0000 status=NO_DATA
- O1 activation oracle (strict cells only: p313 x1.25 cold/warm + empty primordial): lever AnonHugePages median > 0, base == 0; other cells reported, not gated: point=n/a ci95=[n/a, n/a] threshold=n/a status=FAIL
- O2 config oracle: config family thp_req==thp_res==1 for base+lever (sefer_pool arm; WJ_THP default; empty family carries no config and is not required; mi excluded — mimalloc exposes no Sefer counter): point=n/a ci95=[n/a, n/a] threshold=n/a status=PASS

## All-arm medians per cell (peak RSS kb; AnonHugePages kb) — descriptive, all three arms (p313 RSS = ru_maxrss process peak; g1 RSS = peak_rss; acceptance ratio remains lever/base)

- g1 wild: base=(rss=124860416.0, ahp=92274688.0) lever=(rss=127651840.0, ahp=96468992.0) mi=(rss=441200640.0, ahp=436207616.0)
- g1 phase: base=(rss=329072640.0, ahp=310378496.0) lever=(rss=330133504.0, ahp=314572800.0) mi=(rss=573292544.0, ahp=568328192.0)
- g1 grow64: base=(rss=1367181312.0, ahp=201326592.0) lever=(rss=1367506944.0, ahp=205520896.0) mi=(rss=1218312192.0, ahp=1080033280.0)
- g1 growmix: base=(rss=1368276992.0, ahp=1331691520.0) lever=(rss=1368649728.0, ahp=1335885824.0) mi=(rss=1218846720.0, ahp=1191182336.0)
- g1 large: base=(rss=553435136.0, ahp=148897792.0) lever=(rss=556875776.0, ahp=153092096.0) mi=(rss=1287815168.0, ahp=1283457024.0)
- p313 z1m-warm: base=(rss=68544.0, ahp=0.0) lever=(rss=70530.0, ahp=2048.0) mi=(rss=101512.0, ahp=98304.0)
- p313 z1m-fresh: base=(rss=134380.0, ahp=0.0) lever=(rss=136404.0, ahp=2048.0) mi=(rss=146572.0, ahp=143360.0)
- p313 realloc-x1p25-1mib-copied [O1-strict]: base=(rss=22488.0, ahp=0.0) lever=(rss=22488.0, ahp=2048.0) mi=(rss=22488.0, ahp=6144.0)
- p313 realloc-x1p25-1mib-copied-warm [O1-strict]: base=(rss=22488.0, ahp=0.0) lever=(rss=22488.0, ahp=4096.0) mi=(rss=22488.0, ahp=14336.0)
- p313 realloc-x2-4mib-copied: base=(rss=22488.0, ahp=0.0) lever=(rss=22488.0, ahp=2048.0) mi=(rss=22488.0, ahp=18432.0)
- p313 realloc-x2-4mib-copied-warm: base=(rss=22488.0, ahp=0.0) lever=(rss=22488.0, ahp=2048.0) mi=(rss=22488.0, ahp=18432.0)

## O1 notes
- empty empty: missing activation data (lever=None base=None)

## Enforcement problems
- ('record-count-mismatch', 1784, 1934)
- ('missing-arm', 'empty', 'empty', 0, 0, 'base')
- ('missing-arm', 'empty', 'empty', 0, 0, 'lever')
- ('missing-arm', 'empty', 'empty', 0, 0, 'mi')
- ('missing-arm', 'empty', 'empty', 1, 1, 'base')
- ('missing-arm', 'empty', 'empty', 1, 1, 'lever')
- ('missing-arm', 'empty', 'empty', 1, 1, 'mi')
- ('missing-arm', 'empty', 'empty', 2, 2, 'base')
- ('missing-arm', 'empty', 'empty', 2, 2, 'lever')
- ('missing-arm', 'empty', 'empty', 2, 2, 'mi')
- ('missing-arm', 'empty', 'empty', 3, 3, 'base')
- ('missing-arm', 'empty', 'empty', 3, 3, 'lever')
- ('missing-arm', 'empty', 'empty', 3, 3, 'mi')
- ('missing-arm', 'empty', 'empty', 4, 4, 'base')
- ('missing-arm', 'empty', 'empty', 4, 4, 'lever')
- ('missing-arm', 'empty', 'empty', 4, 4, 'mi')
- ('missing-arm', 'empty', 'empty', 5, 5, 'base')
- ('missing-arm', 'empty', 'empty', 5, 5, 'lever')
- ('missing-arm', 'empty', 'empty', 5, 5, 'mi')
- ('missing-arm', 'empty', 'empty', 6, 0, 'base')
- ('missing-arm', 'empty', 'empty', 6, 0, 'lever')
- ('missing-arm', 'empty', 'empty', 6, 0, 'mi')
- ('missing-arm', 'empty', 'empty', 7, 1, 'base')
- ('missing-arm', 'empty', 'empty', 7, 1, 'lever')
- ('missing-arm', 'empty', 'empty', 7, 1, 'mi')
- ('missing-arm', 'empty', 'empty', 8, 2, 'base')
- ('missing-arm', 'empty', 'empty', 8, 2, 'lever')
- ('missing-arm', 'empty', 'empty', 8, 2, 'mi')
- ('missing-arm', 'empty', 'empty', 9, 3, 'base')
- ('missing-arm', 'empty', 'empty', 9, 3, 'lever')
- ('missing-arm', 'empty', 'empty', 9, 3, 'mi')
- ('missing-arm', 'empty', 'empty', 10, 4, 'base')
- ('missing-arm', 'empty', 'empty', 10, 4, 'lever')
- ('missing-arm', 'empty', 'empty', 10, 4, 'mi')
- ('missing-arm', 'empty', 'empty', 11, 5, 'base')
- ('missing-arm', 'empty', 'empty', 11, 5, 'lever')
- ('missing-arm', 'empty', 'empty', 11, 5, 'mi')
- ('missing-arm', 'empty', 'empty', 12, 0, 'base')
- ('missing-arm', 'empty', 'empty', 12, 0, 'lever')
- ('missing-arm', 'empty', 'empty', 12, 0, 'mi')
- ('missing-arm', 'empty', 'empty', 13, 1, 'base')
- ('missing-arm', 'empty', 'empty', 13, 1, 'lever')
- ('missing-arm', 'empty', 'empty', 13, 1, 'mi')
- ('missing-arm', 'empty', 'empty', 14, 2, 'base')
- ('missing-arm', 'empty', 'empty', 14, 2, 'lever')
- ('missing-arm', 'empty', 'empty', 14, 2, 'mi')
- ('missing-arm', 'empty', 'empty', 15, 3, 'base')
- ('missing-arm', 'empty', 'empty', 15, 3, 'lever')
- ('missing-arm', 'empty', 'empty', 15, 3, 'mi')
- ('missing-arm', 'empty', 'empty', 16, 4, 'base')

decision: FAIL (3 violations)
