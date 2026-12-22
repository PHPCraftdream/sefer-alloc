#!/usr/bin/env python3
"""Numbered facts of the P627 report, computed from the packed raw records.

  python -B -I -X utf8 docs/perf/p627/p627_facts.py            print the block
  python -B -I -X utf8 docs/perf/p627/p627_facts.py --write    put it into the report
  python -B -I -X utf8 docs/perf/p627/p627_facts.py --check    fail if the report differs
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p627_tools as T  # noqa: E402

REPORT = HERE.parent / 'P627_G1_LAYOUT_RANDOMIZED_STANDING_RESULTS.md'
BEGIN, END = '<!-- BEGIN p627:facts -->', '<!-- END p627:facts -->'
SHORT = {'AMD EPYC 7763 64-Core Processor': '7763',
         'AMD EPYC 9V74 80-Core Processor': '9V74',
         'AMD EPYC 9V45 96-Core Processor': '9V45',
         'Intel(R) Xeon(R) 6975P-C': '6975P-C',
         'INTEL(R) XEON(R) PLATINUM 8573C': '8573C'}
NAME = {'sefer': 'production', 'sefer_fast': 'production-fast',
        'sefer_fast_carve1': 'production-fast carve-first'}
MIB = 1048576


def span(v, f='%.3f'):
    return (f + '..' + f) % (min(v), max(v))


def facts():
    pkg = T.load_package(HERE / 'results')
    ev = {a: T.evaluate(pkg['jobs'], a) for a in T.CANDIDATES}
    direct = {j['cells'][T.PRIMARY]['run_id']: j['direct'] for j in pkg['jobs']}
    rows = {(j['cells'][a]['run_id'], a): j['cells'][a]['cells']
            for j in pkg['jobs'] for a in T.CANDIDATES
            if j['cells'][a]['status'] == 'VALID'}

    def sel(a, c, s):
        return ev[a]['by_class'][c]['scenarios'][s]['time']['selected']

    def runs(c):
        return [r['run_id'] for r in sel(T.PRIMARY, c, 'grow64')]

    stop = [c for c in ev[T.PRIMARY]['classes'] if c in T.STOP_CLASSES]
    out = ['| arm | time cells not within 1.10, of %d |' % (len(stop) * len(T.SCENARIOS)),
           '|---|---|']
    bad = {}
    for a in T.CANDIDATES:
        bad[a] = [(c, s) for c in stop for s in T.SCENARIOS
                  if T._verdict(ev[a], c, s, 'time') == 'FAIL']
        out.append('| `%s` | %d |' % (NAME[a], len(bad[a])))
    out += ['', 'Cells of `production-fast` that fail. Each entry is the range of the '
            'three job ratios to mimalloc, then the largest upper bound.', '',
            '| class | scenario | jobs above 1.10 | `production-fast` | `production` '
            '| `production-fast carve-first` |', '|---|---|---|---|---|---|']
    for c, s in bad[T.PRIMARY]:
        col = ['%s, %.3f' % (span([r['time_gm'] for r in sel(a, c, s)]),
                             max(r['time_high'] for r in sel(a, c, s)))
               for a in ('sefer_fast', 'sefer', 'sefer_fast_carve1')]
        n = sum(r['time_high'] > 1.10 for r in sel(T.PRIMARY, c, s))
        assert n > 0
        out.append('| %s | `%s` | %d of 3 | %s |' % (SHORT[c], s, n, ' | '.join(col)))
    out += ['', 'Time of one build over the other, range of the job ratios over the three '
            'selected jobs of each class.', '',
            '| scenario | `production-fast` / `production`, AMD | same, Intel '
            '| `carve-first` added, AMD | same, Intel |', '|---|---|---|---|---|']
    amd = [r for c in ev[T.PRIMARY]['classes'] if c.startswith('AMD') for r in runs(c)]
    intel = [r for c in ev[T.PRIMARY]['classes'] if not c.startswith('AMD') for r in runs(c)]
    for s in T.SCENARIOS:
        out.append('| `%s` | %s |' % (s, ' | '.join(
            span([direct[r][n, s][0][0] for r in g])
            for n in ('sefer_fast', 'sefer_fast_carve1') for g in (amd, intel))))
    chosen = amd + intel
    out += ['', 'Memory, all %d selected jobs.' % len(chosen), '',
            '| scenario | `production-fast` / mi peak RSS (delta MiB) '
            '| `production-fast` - `production`, MiB | `carve-first` adds, MiB |',
            '|---|---|---|---|']
    for s in T.SCENARIOS:
        m = [rows[r, T.PRIMARY][s] for r in chosen]
        out.append('| `%s` | %s (%s) | %s | %s |' % (
            s, span([x['memory_ratio'] for x in m]),
            span([x['memory_delta_bytes'] / MIB for x in m], '%+.1f'),
            span([direct[r]['sefer_fast', s][2] for r in chosen], '%+.1f'),
            span([direct[r]['sefer_fast_carve1', s][2] for r in chosen], '%+.1f')))
    return '\n'.join(out)


def main():
    block = BEGIN + '\n' + facts() + '\n' + END
    if '--write' in sys.argv or '--check' in sys.argv:
        text = REPORT.read_bytes().decode('utf-8')
        i, j = text.index(BEGIN), text.index(END) + len(END)
        if '--check' in sys.argv:
            ok = text[i:j] == block
            print('p627 facts --check: ' + ('PASS' if ok else 'FAIL'))
            return 0 if ok else 1
        REPORT.write_bytes((text[:i] + block + text[j:]).encode('utf-8'))
    else:
        print(block)
    return 0


if __name__ == '__main__':
    sys.exit(main())
