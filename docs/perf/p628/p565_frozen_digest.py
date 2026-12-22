"""Task #565: which phase carries the sefer - mi gap (WJ_PROF=1, one link order per round).

REFUTATION RULES, committed before any data (research report 2026-12-22, section 4):
 1 zeroing       : refuted if (Intel - AMD) of mi-minus-sefer time in `large blocks + rest` of wild < 10 ms
 2 other segment : refuted for a class if burst_free carries < 1/3 of the wild gap on AMD,
                   or if the burst_free ratio in wild <= the burst_free ratio in `burst`
 3 per-free cost : refuted if the burst_free ratio is <= 1.03 in `burst` and the burst (alloc+free) ratio is > 1.10 in phase
 4 placement     : refuted if teardown carries < 1/4 of the regrow gap on 9V45/9V74
Instrumented time: only phase shares and ratios are used, never the 1.10 goal.
"""
import json, math, pathlib, statistics as st, sys
SC = ('wild', 'phase', 'regrow', 'burst')
B = ('burst_alloc', 'burst_free', 'large_alloc', 'large_free', 'large_realloc', 'small_realloc', 'teardown')
for d in sorted(pathlib.Path(sys.argv[1]).glob('p565-*')):
    print('=====', d.name, (d / 'class.txt').read_text().strip())
    x = {}
    for l in (d / 'raw.jsonl').read_text().splitlines():
        r = json.loads(l); q = r['rec']
        ms = {b: q['prof'][b][0] / 1e6 for b in B}
        ms['wall'] = q['wall_ns'] / 1e6
        ms['rest'] = ms['wall'] - sum(ms[b] for b in B)
        x.setdefault((q['scenario'], q['arm'], r['round']), []).append(ms)
    for s in SC:
        print(s, '(ms: sefer, mi, diff | ratio GM [95%] over 12 link orders)')
        gap = None
        for b in ('wall',) + B + ('rest',):
            se = [st.mean(m[b] for m in x[(s, 'sefer', r)]) for r in range(12)]
            mi = [st.mean(m[b] for m in x[(s, 'mi', r)]) for r in range(12)]
            a, c = st.mean(se), st.mean(mi)
            if b == 'wall': gap = a - c
            if max(a, c) < 0.05: continue
            t = ''
            if min(min(se), min(mi)) > 0:
                v = [math.log(p / q) for p, q in zip(se, mi)]; m = st.mean(v); h = 2.200985 * st.stdev(v) / math.sqrt(12)
                t = '%.3f [%.3f; %.3f]' % (math.exp(m), math.exp(m - h), math.exp(m + h))
            print('  %-13s %8.2f %8.2f %+8.2f | %-22s | share of gap %+.2f' % (b, a, c, a - c, t, (a - c) / gap))
