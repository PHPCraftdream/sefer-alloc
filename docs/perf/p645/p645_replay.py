#!/usr/bin/env python3
"""Run the P645 reducer and rules on the packed P638 records (Linux), to see
that they do not block themselves. A check of the rules, not evidence. The
census stand-in is the CPU classes of the first ten P638 series runs; Linux has
no commit or cycle counter, so peak RSS and 1 stand in for them.

  python -B -I -X utf8 docs/perf/p645/p645_replay.py
"""
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p645_tools as Q  # noqa: E402


def main():
    old = Q._instance('p645_replay_p638', HERE.parent / 'p638' / 'p638_tools.py')
    results = HERE.parent / 'p638' / 'results'
    pkg = old.load_package(results)
    theirs = {j['cells']['fast']['run_id']: j['cells']['fast']
              for j in pkg['jobs']}
    jobs, worst, excluded = [], 0.0, 0
    with tempfile.TemporaryDirectory() as td:
        for t in old.PACK.load_package(results, pathlib.Path(td))['tasks']:
            run = t['run_id']
            if theirs[run]['status'] != 'VALID':
                continue
            path = pathlib.Path(t['extract_dir']) / 'raw.jsonl'
            rows = [dict(json.loads(l), peak_commit=None, cycles=1)
                    for l in path.read_text(encoding='utf-8').splitlines()]
            for r in rows:
                r['peak_commit'] = r['peak_rss']
            res, stats = Q.reduce_rows(rows)
            cells = {a: Q.CELLS.job_cell_row(t['task_id'], t['class_key'],
                                             res[a], run, 1, t['job'])
                     for a in Q.CANDIDATES}
            for s in Q.SCENARIOS:
                excluded += not res['fast'][s]['anchor_ok']
                worst = max(worst, abs(cells['fast']['cells'][s]['time_gm']
                                       - theirs[run]['cells'][s]['time_gm']))
            jobs.append({'cells': cells, 'direct': stats})
    jobs.sort(key=lambda j: j['cells']['fast']['run_id'])
    census = [j['cells']['fast']['class_key'] for j in jobs[:Q.CENSUS_JOBS]]
    stop = tuple(sorted({c for c in census
                         if census.count(c) >= Q.CENSUS_SHARE * Q.CENSUS_JOBS}))
    print('P638 records: %d valid jobs; anchor excludes %d job-scenario cells; '
          'fast/mi differs from the P638 digest by at most %.2g'
          % (len(jobs), excluded, worst))
    print('census stand-in: %s' % ', '.join(
        '%s %d/%d' % (c, census.count(c), len(census)) for c in sorted(set(census))))
    for n in range(1, len(jobs) + 1):
        part = {'jobs': jobs[:n], 'used': n, 'stop_classes': stop, 'commit': '-',
                'trials': [], 'no_data': []}
        if Q.stopped(part):
            break
    covered = all(Q.CELLS.class_coverage(
        [j['cells']['fast'] for j in part['jobs']], c)['covered'] for c in stop)
    print('stop rule fires after %d dispatches (%s)'
          % (n, 'stop classes covered' if covered else 'cap'))
    text = Q.render(part)
    for line in text.splitlines():
        if line.startswith(('- prod', '  - ')):
            print(line)
    print('reduced report: %d lines' % len(text.splitlines()))


if __name__ == '__main__':
    main()
