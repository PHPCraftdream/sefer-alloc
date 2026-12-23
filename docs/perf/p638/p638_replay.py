#!/usr/bin/env python3
"""Run the frozen P638 rules on older data (P627 results, P631 stage 2), to see
that they do not block themselves. A check of the rules, not evidence.

  python -B -I -X utf8 docs/perf/p638/p638_replay.py
"""
import json
import math
import pathlib
import statistics
import sys
import tarfile
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p638_tools as P  # noqa: E402

SHORT = {c: c.split()[-1] if 'Xeon' in c else c.split()[2] for c in P.STOP_CLASSES}


def p627():
    old = P._instance('p638_replay_p627', HERE.parent / 'p627' / 'p627_tools.py')
    results = HERE.parent / 'p627' / 'results'
    pkg = old.load_package(results)
    rows = [j['cells']['sefer'] for j in pkg['jobs']
            if j['cells']['sefer']['status'] == 'VALID']
    out = sum(not r['cells'][s]['time_valid'] for r in rows for s in P.SCENARIOS)
    print('P627: %d valid jobs; anchor excludes %d of %d job-scenario cells'
          % (len(rows), out, len(rows) * len(P.SCENARIOS)))
    for c in P.STOP_CLASSES:
        mine = sorted((r for r in rows if r['class_key'] == c),
                      key=lambda r: r['run_id'])
        need = [next((i + 1 for i in range(len(mine)) if sum(
            r['cells'][s]['time_valid'] for r in mine[:i + 1]) == 3), None)
            for s in P.SCENARIOS]
        print('  %-8s %d jobs, jobs used to reach 3 valid: %s'
              % (SHORT[c], len(mine), 'not reached' if None in need else max(need)))
    # the P638 reducer on the P627 records (5 launches per arm and round)
    name = {'sefer': 'prod', 'sefer_control': 'prod_control',
            'sefer_fast': 'fast', 'mi': 'mi'}
    slow, ratios, worst = {}, 0, 0.0
    with tempfile.TemporaryDirectory() as td:
        for t in old.PACK.load_package(results, pathlib.Path(td))['tasks']:
            d = pathlib.Path(t['extract_dir'])
            recs = [json.loads(l) for l in
                    (d / 'raw.jsonl').read_text(encoding='utf-8').splitlines()]
            res, stats = P.reduce_rows(
                [dict(r, arm=name[r['arm']]) for r in recs if r['arm'] in name], 5)
            theirs = next(j for j in pkg['jobs']
                          if j['cells']['sefer']['run_id'] == t['run_id'])
            for s in P.SCENARIOS:
                for mine, arm in (('fast', 'sefer_fast'), ('prod', 'sefer')):
                    worst = max(worst, abs(res[mine][s]['time']['gm']
                                           - theirs['cells'][arm]['cells'][s]['time_gm']))
                    ratios += 1
            for s in P.SLOW_SCENARIOS:
                for a in ('fast', 'prod'):
                    n = slow.setdefault((s, a), [0, 0])
                    for i in (0, 1):
                        n[i] += stats[s]['slow'][a][i]
    print('  reducer agrees with P627 on %d job ratios, largest difference %.2g'
          % (ratios, worst))
    for s in P.SLOW_SCENARIOS:
        (a, n), (b, m) = slow[s, 'fast'], slow[s, 'prod']
        print('  slow %-5s fast %d/%d, prod %d/%d, difference %+.1f points'
              % (s, a, n, b, m, 100 * (a / n - b / m)))


def p631():
    hosts = []
    with tempfile.TemporaryDirectory() as td:
        paths = sorted((HERE.parent / 'p631' / 'raw' / 'stage2').glob('*-time-*.tar.gz'),
                       key=lambda p: int(p.name.split('-')[2]))
        for path in paths:
            with tarfile.open(path) as tar:
                cpu = tar.extractfile('class.txt').read().decode().strip()
                rows = [json.loads(l) for l in
                        tar.extractfile('raw.jsonl').read().decode().splitlines()]
            x = {}
            for r in rows:
                x.setdefault((r['rec']['scenario'], r['v'], r['layout']),
                             []).append(r['rec'])
            if len(rows) == 4620:
                hosts.append((cpu, x))

    def ratio(x, s, a, b):
        return P.T.geom_ci([
            statistics.mean(q['ns_per_op'] for q in x[s, a, k])
            / statistics.mean(q['ns_per_op'] for q in x[s, b, k])
            for k in range(1, 13)])

    def med(x, s, a, key):
        return statistics.median(q[key] for k in range(1, 13) for q in x[s, a, k])

    gms = [ratio(x, s, 'ctl', 'fs')[0] for _c, x in hosts for s in P.SCENARIOS]
    low, high = P.T.CONTROL_WINDOW
    print('P631 stage 2: %d complete hosts; same-binary pair ctl/fs outside the '
          'anchor window in %d of %d host-scenario cells (range %.4f..%.4f)'
          % (len(hosts), sum(not low <= g <= high for g in gms), len(gms),
             min(gms), max(gms)))
    # qm (all extension slots) is the throwaway arm nearest to the shipped bundle
    for c in P.STOP_CLASSES:
        mine = [x for cpu, x in hosts if P.T.P624A.normalize_cpu(cpu) == c]
        for arm in ('q', 'qm'):
            bad, fail = [], []
            for s in P.SCENARIOS:
                r = [ratio(x, s, arm, 'mi') for x in mine]
                point = sum(v[0] > P.T.TIME_UPPER_MAX for v in r)
                upper = sum(v[2] > P.T.TIME_UPPER_MAX for v in r)
                if upper:
                    bad.append('%s %d/%d (point %d)' % (s, upper, len(mine), point))
                if any(v[2] > P.T.TIME_UPPER_MAX for v in r[:3]):
                    fail.append(s)
            print('  %-8s %-2s upper bound above 1.10: %s; F in the first three: %s'
                  % (SHORT[c], arm, ', '.join(bad) or 'none',
                     ', '.join(fail) or 'none'))
    for arm in ('q', 'qm'):
        mem = sum(P.T.P608.memory(
            [t['peak_rss'] for k in range(1, 13) for t in x[s, arm, k]],
            [t['peak_rss'] for k in range(1, 13) for t in x[s, 'mi', k]])['breach']
            for _c, x in hosts for s in P.SCENARIOS)
        end = [med(x, 'grow64', arm, 'end_rss') / med(x, 'grow64', 'p', 'end_rss')
               for _c, x in hosts]
        print('  %-2s: memory violations %d; grow64 end RSS over p %.2f..%.2f'
              % (arm, mem, min(end), max(end)))


if __name__ == '__main__':
    p627()
    p631()
