#!/usr/bin/env python3
"""Run the frozen P647 rules on older packed records, to see that they do not
block themselves. A check of the rules, not evidence.

  python -B -I -X utf8 docs/perf/p647/p647_replay.py

P631 stage 2 (judge arm sefer): ctl and fs are one binary, so ctl/fs stands for
ctl/f; the prototype qr against q stands for fr/f (not the shipped design; no
threaded data). P638 (judge arm sefer_default): prod_control/prod and two halves
of the fast launches as same-binary pairs. P323/P323B: two halves of the sefer
launches as a same-binary pair of the threaded cells (minimum of 3, not 5).
"""
import gzip
import json
import math
import pathlib
import random
import statistics
import sys
import tarfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p647_rules  # noqa: E402
import p647_tools as P  # noqa: E402

R = p647_rules.bind(P)
S, KS, MIB = P.SCENARIOS, range(1, 13), p647_rules.MIB
CELLS = [P.CASE_NAME[c] for c in P.CELLS]
DRAWS = 20000


def rows_of(path):
    with tarfile.open(path) as tar:
        def text(name):
            return tar.extractfile(name).read().decode('utf-8')
        names = tar.getnames()
        machine = text('machine.txt') if 'machine.txt' in names else ''
        cpu = text('class.txt').strip() if 'class.txt' in names else \
            P.T.parse_machine_class(machine)
        return cpu, machine, [json.loads(l) for l in text('raw.jsonl').splitlines()]


def value(x, s, num, den, a=slice(None), b=slice(None)):
    """The P647 host value: mean over link orders of log(min num / min den)."""
    return statistics.fmean(math.log(
        min(q['ns_per_op'] for q in x[s, num, k][a])
        / min(q['ns_per_op'] for q in x[s, den, k][b])) for k in KS)


def noise(title, hosts, windows=(0.99, 1.01), cases=S):
    """hosts: [(vendor, {case: log ratio})]. Per host and per pool."""
    lo, hi = (math.log(v) for v in windows)
    bad = [(v, [c for c in cases if not lo <= h[c] <= hi]) for v, h in hosts]
    cells = sum(len(b) for _v, b in bad)
    print('%s: %d hosts; host-case cells outside [%.2f, %.2f]: %d of %d; hosts with '
          'any: %d' % (title, len(hosts), *windows, cells, len(hosts) * len(cases),
                       sum(bool(b) for _v, b in bad)))
    for vendor in ('AMD', 'Intel'):
        pool = [h for v, h in hosts if v == vendor]
        g = {c: math.exp(statistics.fmean(h[c] for h in pool)) for c in cases}
        print('  %-5s pooled over %d hosts: %.4f..%.4f, %s' % (
            vendor, len(pool), min(g.values()), max(g.values()),
            'inside' if all(windows[0] <= v <= windows[1] for v in g.values())
            else 'OUTSIDE'))
    random.seed(647)
    for vendor, sizes in (('AMD', (8, 16)), ('Intel', (2, 4))):
        pool = [h for v, h in hosts if v == vendor]
        for n in sizes:
            out = sum(any(not lo <= statistics.fmean(h[c] for h in draw) <= hi
                          for c in cases)
                      for draw in (random.choices(pool, k=n) for _ in range(DRAWS)))
            print('  resample %-5s %2d hosts: P(pool outside) = %.4f'
                  % (vendor, n, out / DRAWS))


def p631():
    hosts = []
    for path in sorted((HERE.parent / 'p631' / 'raw' / 'stage2').glob('*-time-*')):
        cpu, _machine, rows = rows_of(path)
        if len(rows) != 4620:
            continue
        x = {}
        for r in rows:
            x.setdefault((r['rec']['scenario'], r['v'], r['layout']), []).append(r['rec'])
        hosts.append((P.vendor(cpu), cpu, x))
    noise('P631 ctl/fs', [(v, {s: value(x, s, 'ctl', 'fs') for s in S})
                          for v, _c, x in hosts])
    proxy = []
    for v, cpu, x in hosts:
        h = {'class': cpu, 'vendor': v, 'ratio': {}, 'peak': {}, 'end': {}}
        for s in S:
            h['ratio'][s, 'fr', 'f'] = value(x, s, 'qr', 'q')
            h['ratio'][s, 'ctl', 'f'] = value(x, s, 'ctl', 'fs')
            for arm, old in (('f', 'q'), ('fr', 'qr')):
                for key, field in (('peak', 'peak_rss'), ('end', 'end_rss')):
                    h[key][s, arm] = statistics.median(
                        q[field] for k in KS for q in x[s, old, k])
        for c in CELLS:     # no threaded data: no effect, no noise
            h['ratio'][c, 'fr', 'f'] = h['ratio'][c, 'ctl', 'f'] = 0.0
        proxy.append(h)
    print('P631 qr/q as fr/f, frozen table (threaded cells set to 1, no data):')
    print('  host minimum missing: %s; decision: %s'
          % (', '.join(R.shortfall(proxy)) or 'nothing', R.evaluate(proxy)))
    for label, r, go, nogo in R.time_rules(proxy):
        if '-t' not in label:
            print('  %-14s %.4f [%.4f; %.4f] GO %s%s' % (
                label, *r, 'met' if go else 'not met', ', NO-GO hit' if nogo else ''))
    for s, key, worst, limit, ok in R.memory(proxy):
        print('  memory %-7s %-4s worst %+7.2f MiB, limit %+d: %s'
              % (s, key, worst, limit, 'ok' if ok else 'MISS'))


def p638():
    pairs, halves, rss = [], [], {}
    for path in sorted((HERE.parent / 'p638' / 'results').glob('*.tar.gz')):
        cpu, machine, rows = rows_of(path)
        if 'dispatch_note: trial' in machine:
            continue
        x = {}
        for r in rows:
            x.setdefault((r['scenario'], r['arm'], r['round']), []).append(r)
        for v in x.values():
            v.sort(key=lambda r: r['position'])
        v = P.vendor(cpu)
        first, second = slice(0, 4), slice(4, 8)
        pairs.append((v, {s: value(x, s, 'prod_control', 'prod', slice(0, 5),
                                   slice(0, 5)) for s in S}))
        halves.append((v, {s: value(x, s, 'fast', 'fast', first, second) for s in S}))
        for key in ('peak_rss', 'end_rss'):
            for s in S:
                a, b = (statistics.median(q[key] for k in KS for q in x[s, 'fast', k][h])
                        for h in (first, second))
                rss.setdefault(key, []).append(abs(a - b) / MIB)
    noise('P638 prod_control/prod (min of 5)', pairs)
    noise('P638 fast halves (min of 4)', halves)
    print('P638 same-binary RSS medians of fast, largest difference: peak %.3f MiB, '
          'end %.3f MiB (limit of the other scenarios: +1)'
          % (max(rss['peak_rss']), max(rss['end_rss'])))


def p323():
    hosts = []
    for folder in ('p323', 'p323b'):
        for path in sorted((HERE.parent / folder).glob('run*/data/raw.jsonl.gz')):
            x = {}
            with gzip.open(path, 'rt', encoding='utf-8') as f:
                for line in f:
                    r = json.loads(line)
                    w = r.get('data') or {}
                    if (w.get('case'), w.get('variant'), w.get('mode'), w.get('arm')) \
                            == ('xmalloc', 'remote', 'time', 'sefer'):
                        cell = P.CASE_NAME[w['shape'], w['T']]
                        x.setdefault(cell, {}).setdefault(int(w['seed']), []).append(
                            (r['rep'], w['timed_ns']))
            h = {}
            for c, seeds in x.items():
                logs = []
                for seed in sorted(seeds)[:12]:
                    t = [ns for _rep, ns in sorted(seeds[seed])]
                    logs.append(math.log(min(t[0::2]) / min(t[1::2])))
                h[c] = statistics.fmean(logs)
            cpu = (path.parent / 'machine.txt').read_text(encoding='utf-8')
            hosts.append(('AMD' if 'AMD' in cpu else 'Intel', h))
    noise('P323 threaded sefer halves (min of 3)', hosts, (0.98, 1.02), CELLS)


if __name__ == '__main__':
    p631()
    p638()
    p323()
