#!/usr/bin/env python3
"""Run the P651 reducer on the packed P638 records as if `prod` were base and
`fast` head, and compare with the P638 digest code. A check, not evidence.

  python -B -I -X utf8 docs/perf/p651/p651_replay.py
"""
import importlib.util
import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('p651_replay_tools',
                                              HERE / 'p651_tools.py')
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)
R = B._instance('p651_replay_report', HERE / 'p651_report.py')
NAME = {'prod': 'base', 'prod_control': 'base_again', 'fast': 'head', 'mi': 'mi'}


def main():
    old = B._instance('p651_replay_p638', HERE.parent / 'p638' / 'p638_tools.py')
    results = HERE.parent / 'p638' / 'results'
    pkg = old.load_package(results)
    theirs = {j['cells']['fast']['run_id']: j for j in pkg['jobs']}
    jobs, worst, count = [], 0.0, 0
    with tempfile.TemporaryDirectory() as td:
        for t in old.PACK.load_package(results, pathlib.Path(td))['tasks']:
            other = theirs[t['run_id']]
            if other['direct'] is None:
                continue
            path = pathlib.Path(t['extract_dir']) / 'raw.jsonl'
            rows = [json.loads(l)
                    for l in path.read_text(encoding='utf-8').splitlines()]
            for r in rows:
                r['arm'] = NAME[r['arm']]
            direct = B.reduce_rows(rows, B.SCENARIOS)
            for s in B.SCENARIOS:
                x, y = direct[s], other['direct'][s]
                for mine, their in ((('head/base'), ('fast', 'prod')),
                                    ('head/mi', ('fast', 'mi')),
                                    ('base/mi', ('prod', 'mi'))):
                    worst = max(worst, *(abs(a - b) for a, b in zip(
                        x['ratio'][mine], y['ratio'][their])))
                    count += 1
                assert x['anchor_ok'] == y['anchor_ok'], (t['run_id'], s)
            jobs.append({'direct': direct, 'cls': t['class_key']})
    print('P638 records: %d valid jobs; %d job ratios compared with intervals, '
          'largest difference %.2g' % (len(jobs), count, worst))
    print('head/base (fast/prod) pooled, all jobs:')
    top = 0.0
    for s in B.SCENARIOS:
        ci, n = R.pooled(B, jobs, s, 'head/base')
        other = old.pooled([j['direct'] for j in pkg['jobs'] if j['direct']],
                           s, ('fast', 'prod'))
        top = max(top, *(abs(a - b) for a, b in zip(ci, other[0])))
        assert n == other[1]
        print('  %-8s %.4f [%.4f; %.4f] over %d jobs' % ((s,) + tuple(ci) + (n,)))
    print('pooled difference from the P638 code: %.2g' % top)
    return 0 if worst < 1e-12 and top < 1e-12 else 1


if __name__ == '__main__':
    sys.exit(main())
