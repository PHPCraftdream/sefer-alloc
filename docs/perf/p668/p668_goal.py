#!/usr/bin/env python3
"""P668 goal check against mimalloc (docs/perf/P668_PREREG.md), written before
the data. After it: the --csv output, and #699, which made every job keep its own
memory peaks.
usage: python -B -I p668_goal.py [--csv] <results package>..."""
import importlib.util
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1] / 'p651'
BOUND, PEAK_RATIO, PEAK_EXCESS, MIN_JOBS = 1.10, 1.10, 64 * 1024 * 1024, 3


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + '.py'))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


B, R = module('p651_tools'), module('p651_report')


def peaks_of(jobs, scenario):
    """(head, mi) median peak RSS of every job, in job order."""
    out = []
    for j in jobs:
        peak = j['direct'][scenario]['median']['peak_rss']
        out.append((peak['head'], peak['mi']))
    return out


def check(results):
    pkg = R.load_package(B, results)
    jobs, names = pkg['jobs'], pkg['spec']['scenarios']
    groups = {'all CPU classes': jobs}
    for j in jobs:
        groups.setdefault(j['cls'], []).append(j)
    fails, out = [], ['## %s' % pkg['spec']['os'], '',
                      '%d valid jobs, %d void. head/mi, 95 %% interval over jobs.'
                      % (len(jobs), len(pkg['voids'])), '',
                      '| CPU class | jobs | ' + ' | '.join(names) + ' |',
                      '|---|---|' + '---|' * len(names)]
    for cls, mine in groups.items():
        judged = len(mine) >= MIN_JOBS
        cells = []
        for s in names:
            ci, n = R.pooled(B, mine, s, 'head/mi')
            text = '-' if not n else B.P._ci(ci) if n > 1 else '%.4f' % ci[0]
            if judged and n < MIN_JOBS:
                fails.append('%s, %s: only %d anchor-valid jobs' % (cls, s, n))
            elif judged and ci[2] > BOUND:
                text = '**%s**' % text
                fails.append('%s, %s: upper bound %.4f above %.2f'
                             % (cls, s, ci[2], BOUND))
            cells.append(text)
        out.append('| %s%s | %d | %s |' % (
            cls, '' if judged else ' (not judged)', len(mine), ' | '.join(cells)))
    out += ['', '| scenario | median head/mi peak | worst job head/mi peak '
            '| worst job excess, MiB | jobs in breach |', '|---|---|---|---|---|']
    for s in names:
        peaks = peaks_of(jobs, s)
        n = sum(h / m > PEAK_RATIO and h - m > PEAK_EXCESS for h, m in peaks)
        out.append('| %s | %.3f | %.3f | %+.1f | %d |' % (
            s, statistics.median(h / m for h, m in peaks),
            max(h / m for h, m in peaks),
            max(h - m for h, m in peaks) / 1048576, n))
        if n:
            fails.append('memory, %s: %d jobs in breach' % (s, n))
    return out + ['', 'Goal: ' + ('NOT MET' if fails else 'MET'), ''] \
        + ['- ' + f for f in fails] + ['']


def table(results):
    """One CSV row per CPU class, scenario and pair."""
    pkg = R.load_package(B, results)
    spec, groups = pkg['spec'], {'all': pkg['jobs']}
    for j in pkg['jobs']:
        groups.setdefault(j['cls'], []).append(j)
    out = []
    for cls, mine in groups.items():
        for s in spec['scenarios']:
            for pair in ('head/mi', 'head/base', 'base/mi'):
                ci, n = R.pooled(B, mine, s, pair)
                num = ['%.4f' % x for x in ci] if n > 1 else \
                    ['%.4f' % ci[0], '', ''] if n else ['', '', '']
                out.append(','.join([spec['os'], spec['head_sha'][:9],
                                     spec['base_sha'][:9], cls, str(n), s,
                                     pair] + num))
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8', newline='\n')
    csv = sys.argv[1] == '--csv'
    if csv:
        print('os,head,base,cpu,jobs,scenario,pair,ratio,low,high')
    for path in sys.argv[1 + csv:]:
        print('\n'.join((table if csv else check)(path)))
