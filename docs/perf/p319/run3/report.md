# P319 lever decision report (generated)

vendor: intel; violations: 5; enforcement problems: 154

## Criteria

- C1/C2 realloc-x1p25-1mib-copied lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=0.1123 ci95=[0.1076, 0.1173] threshold=1.0300 status=PASS
- C1/C2 realloc-x1p25-1mib-copied-warm lever/base ns/op ratio (AMD<=0.8, Intel<=1.03): point=1.0534 ci95=[0.9751, 1.1379] threshold=1.0300 status=FAIL
- C3 wild lever/base ns_per_op <= 1.03: point=1.0081 ci95=[1.0046, 1.0115] threshold=1.0300 status=PASS
- C3 phase lever/base ns_per_op <= 1.03: point=0.9907 ci95=[0.9850, 0.9965] threshold=1.0300 status=PASS
- C3 grow64 lever/base ns_per_op <= 1.03: point=0.9976 ci95=[0.9897, 1.0055] threshold=1.0300 status=PASS
- C3 growmix lever/base ns_per_op <= 1.03: point=1.0423 ci95=[1.0402, 1.0444] threshold=1.0300 status=FAIL
- C3 large lever/base ns_per_op <= 1.03: point=0.9995 ci95=[0.9963, 1.0027] threshold=1.0300 status=PASS
- C4 wild peak RSS lever/base median ratio <= 1.1 (lever_median_kb=127836842.66666667, base_median_kb=125054293.33333333): point=1.0223 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 phase peak RSS lever/base median ratio <= 1.1 (lever_median_kb=330326698.6666667, base_median_kb=329274026.6666667): point=1.0032 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 grow64 peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1367510357.3333333, base_median_kb=1367188821.3333333): point=1.0002 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 growmix peak RSS lever/base median ratio <= 1.1 (lever_median_kb=1368823808.0, base_median_kb=1368474282.6666667): point=1.0003 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 large peak RSS lever/base median ratio <= 1.1 (lever_median_kb=557057365.3333334, base_median_kb=553578496.0): point=1.0063 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=70521.33333333333, base_median_kb=68542.66666666667): point=1.0289 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 z1m-fresh peak RSS lever/base median ratio <= 1.1 (lever_median_kb=136392.66666666666, base_median_kb=134362.0): point=1.0151 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22480.0, base_median_kb=22480.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x1p25-1mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22480.0, base_median_kb=22480.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22480.0, base_median_kb=22480.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C4 realloc-x2-4mib-copied-warm peak RSS lever/base median ratio <= 1.1 (lever_median_kb=22480.0, base_median_kb=22480.0): point=1.0000 ci95=[n/a, n/a] threshold=1.1000 status=PASS
- C5 empty RSS floor paired per-ordinal diff median <= 2.1 MiB (lever_median_kb=None, base_median_kb=None, mi_median_kb=None): point=n/a ci95=[n/a, n/a] threshold=2.1000 status=NO_DATA
- C6 empty start-time paired per-ordinal diff median <= 100.0 us: point=n/a ci95=[n/a, n/a] threshold=100.0000 status=NO_DATA
- O1 activation oracle (strict cells only: p313 x1.25 cold/warm + empty primordial): lever AnonHugePages median > 0, base == 0; other cells reported, not gated: point=n/a ci95=[n/a, n/a] threshold=n/a status=FAIL
- O2 config oracle: config family thp_req==thp_res==1 for base+lever (sefer_pool arm; WJ_THP default; empty family carries no config and is not required; mi excluded — mimalloc exposes no Sefer counter): point=n/a ci95=[n/a, n/a] threshold=n/a status=PASS

## All-arm medians per cell (peak RSS kb; AnonHugePages kb) — descriptive, all three arms (p313 RSS = ru_maxrss process peak; g1 RSS = peak_rss; acceptance ratio remains lever/base)

- g1 wild: base=(rss=125059072.0, ahp=92274688.0) lever=(rss=127856640.0, ahp=96468992.0) mi=(rss=441204736.0, ahp=436207616.0)
- g1 phase: base=(rss=329277440.0, ahp=310378496.0) lever=(rss=330336256.0, ahp=314572800.0) mi=(rss=573259776.0, ahp=568328192.0)
- g1 grow64: base=(rss=1367189504.0, ahp=201326592.0) lever=(rss=1367502848.0, ahp=205520896.0) mi=(rss=1218371584.0, ahp=1080033280.0)
- g1 growmix: base=(rss=1368479744.0, ahp=1331691520.0) lever=(rss=1368838144.0, ahp=1335885824.0) mi=(rss=1218902016.0, ahp=1191182336.0)
- g1 large: base=(rss=553590784.0, ahp=148897792.0) lever=(rss=557056000.0, ahp=153092096.0) mi=(rss=1287849984.0, ahp=1283457024.0)
- p313 z1m-warm: base=(rss=68544.0, ahp=0.0) lever=(rss=70532.0, ahp=2048.0) mi=(rss=101512.0, ahp=98304.0)
- p313 z1m-fresh: base=(rss=134380.0, ahp=0.0) lever=(rss=136404.0, ahp=2048.0) mi=(rss=146576.0, ahp=143360.0)
- p313 realloc-x1p25-1mib-copied [O1-strict]: base=(rss=22480.0, ahp=0.0) lever=(rss=22480.0, ahp=2048.0) mi=(rss=22480.0, ahp=6144.0)
- p313 realloc-x1p25-1mib-copied-warm [O1-strict]: base=(rss=22480.0, ahp=0.0) lever=(rss=22480.0, ahp=4096.0) mi=(rss=22480.0, ahp=14336.0)
- p313 realloc-x2-4mib-copied: base=(rss=22480.0, ahp=0.0) lever=(rss=22480.0, ahp=2048.0) mi=(rss=22480.0, ahp=18432.0)
- p313 realloc-x2-4mib-copied-warm: base=(rss=22480.0, ahp=0.0) lever=(rss=22480.0, ahp=2048.0) mi=(rss=22480.0, ahp=18432.0)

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

decision: FAIL (5 violations)
