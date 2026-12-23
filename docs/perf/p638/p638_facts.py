#!/usr/bin/env python3
"""Numbered facts of the P638 report, computed from the packed raw records.

  python -B -I -X utf8 docs/perf/p638/p638_facts.py            print the block
  python -B -I -X utf8 docs/perf/p638/p638_facts.py --write    put it into the report
  python -B -I -X utf8 docs/perf/p638/p638_facts.py --check    fail if the report differs
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p638_tools as P  # noqa: E402

REPORT = HERE.parent / 'P638_G1_PRODUCTION_FAST_CONFIRMATION_RESULTS.md'
BEGIN, END = '<!-- BEGIN p638:facts -->', '<!-- END p638:facts -->'
FAST, PROD = ('fast', 'mi'), ('prod', 'mi')
BOUND = 1.10
MIB = 1048576


def short(c):
    for k in ('7763', '9V74', '9V45', '6975P-C', '6973P-C', '8573C', '8370C'):
        if k in c:
            return k
    return c


def span(v, f='%.3f'):
    return (f + '..' + f) % (min(v), max(v))


def facts():
    pkg = P.load_package(HERE / 'results')
    ev = P.H.evaluate(pkg['jobs'], P.CANDIDATE)
    valid = [j for j in pkg['jobs'] if j['direct'] is not None]
    direct = {j['cells'][P.CANDIDATE]['run_id']: j['direct'] for j in valid}
    mem = {j['cells'][P.CANDIDATE]['run_id']: j['cells'][P.CANDIDATE]['cells']
           for j in valid}
    group = {}
    for j in valid:
        c = j['cells'][P.CANDIDATE]
        group.setdefault(c['class_key'], []).append(c['run_id'])

    def sel(c, s):
        return ev['by_class'][c]['scenarios'][s]['time']['selected']

    def pool(c, s, pair):
        return P.pooled([direct[r] for r in group[c]], s, pair)

    def mark(c, s):
        return P.H._verdict(ev, c, s, 'time')

    classes = [c for c in ev['classes'] if c in group]
    out = ['| class | valid jobs | stop class | time cells F, of 7 '
           '| `production-fast`: pooled upper bound above 1.10, of 7 '
           '| `production`: same |', '|---|---|---|---|---|---|']
    for c in classes:
        # an interval over jobs needs at least three of them
        many = len(group[c]) >= 3
        hi = [str(sum(pool(c, s, p)[0][2] > BOUND for s in P.SCENARIOS))
              if many else 'fewer than 3 jobs' for p in (FAST, PROD)]
        out.append('| %s | %d | %s | %s | %s |' % (
            short(c), len(group[c]), 'yes' if c in P.STOP_CLASSES else 'no',
            sum(mark(c, s) == 'FAIL' for s in P.SCENARIOS) if many else 'ID',
            ' | '.join(hi)))
    out += ['', 'Time cells that fail. Selected: range of the three job ratios to '
            'mimalloc, then the largest upper bound. "Above 1.10" counts the jobs whose '
            'upper bound is above it. Pooled: geometric mean over all '
            'valid jobs of the class with the 95 % t interval over jobs.', '',
            '| class | scenario | selected jobs above 1.10 | `production-fast`, selected '
            '| all jobs above 1.10 | `production-fast`, pooled | `production`, pooled |',
            '|---|---|---|---|---|---|---|']
    for c in classes:
        for s in P.SCENARIOS:
            if mark(c, s) != 'FAIL':
                continue
            rows = sel(c, s)
            n = sum(r['time_high'] > BOUND for r in rows)
            assert n > 0
            every = [direct[r][s] for r in group[c] if direct[r][s]['anchor_ok']]
            out.append('| %s | `%s` | %d of %d | %s, %.3f | %d of %d | %s |' % (
                short(c), s, n, len(rows), span([r['time_gm'] for r in rows]),
                max(r['time_high'] for r in rows),
                sum(x['ratio'][FAST][2] > BOUND for x in every), len(every),
                ' | '.join('%.3f [%.3f; %.3f]' % tuple(pool(c, s, p)[0])
                           for p in (FAST, PROD))))
    out += ['', '`production`, pooled upper bound above 1.10 (reported, not judged): '
            + '; '.join('%s %s' % (short(c), ', '.join('`%s`' % s for s in P.SCENARIOS
                                                       if pool(c, s, PROD)[0][2] > BOUND))
                        for c in classes if len(group[c]) >= 3
                        and any(pool(c, s, PROD)[0][2] > BOUND for s in P.SCENARIOS))
            + '.']
    out += ['', 'All %d valid jobs: `production-fast` over `production`, and memory '
            'against mimalloc.' % len(valid), '',
            '| scenario | time, AMD | time, Intel | peak RSS / mi (delta MiB) '
            '| peak RSS - `production`, MiB | end RSS - `production`, MiB |',
            '|---|---|---|---|---|---|']
    amd = [r for c in classes if c.startswith('AMD') for r in group[c]]
    intel = [r for c in classes if not c.startswith('AMD') for r in group[c]]
    for s in P.SCENARIOS:
        t = [span([direct[r][s]['ratio']['fast', 'prod'][0] for r in g])
             for g in (amd, intel)]
        m = [mem[r][s] for r in amd + intel]
        d = [[(direct[r][s][k]['fast'] - direct[r][s][k]['prod']) / MIB
              for r in amd + intel] for k in ('peak', 'end')]
        out.append('| `%s` | %s | %s | %s (%s) | %s | %s |' % (
            s, t[0], t[1], span([x['memory_ratio'] for x in m]),
            span([x['memory_delta_bytes'] / MIB for x in m], '%+.1f'),
            span(d[0], '%+.1f'), span(d[1], '%+.1f')))
    return '\n'.join(out)


def main():
    block = BEGIN + '\n' + facts() + '\n' + END
    if '--write' in sys.argv or '--check' in sys.argv:
        text = REPORT.read_bytes().decode('utf-8')
        i, j = text.index(BEGIN), text.index(END) + len(END)
        if '--check' in sys.argv:
            ok = text[i:j] == block
            print('p638 facts --check: ' + ('PASS' if ok else 'FAIL'))
            return 0 if ok else 1
        REPORT.write_bytes((text[:i] + block + text[j:]).encode('utf-8'))
    else:
        print(block)
    return 0


if __name__ == '__main__':
    sys.exit(main())
