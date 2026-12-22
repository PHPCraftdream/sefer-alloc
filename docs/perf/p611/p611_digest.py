#!/usr/bin/env python3
"""P611 C1 `flush-mix` pre-check: rebuild the table from the archived raw data.

  p611_digest.py --write   rewrite the summary CSV
  p611_digest.py --check   fail if the CSV differs or the verdict does not follow

Stdlib only. Criteria frozen before the data: growmix saves >= 20 Ir per
overflow flush event; wild and phase grow by at most 5 basis points.
"""
import gzip
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / 'results'
CSV = HERE.parent / 'P611_FLUSH_MIX_PRECHECK_RESULTS_summary.csv'


def total_ir(scenario, arm):
    text = gzip.decompress((RAW / ('callgrind_%s_%s.out.gz' % (scenario, arm))).read_bytes()).decode()
    [value] = [int(l.split()[1]) for l in text.splitlines() if l.startswith('totals:')]
    return value


def table():
    rows = ['scenario,base_ir,c1_ir,delta_ir,overflow_events,metric,value,limit,met']
    for scenario in ('growmix', 'wild', 'phase'):
        base, c1 = total_ir(scenario, 'base'), total_ir(scenario, 'c1')
        counter = json.loads((RAW / ('judge_%s_counter.json' % scenario)).read_text())
        events = counter['p611_flush_mix']['partition_events']
        checks = {json.loads((RAW / ('judge_%s_%s.json' % (scenario, a))).read_text())['checksum']
                  for a in ('base', 'c1', 'counter')}
        assert len(checks) == 1, (scenario, 'workloads differ')
        if scenario == 'growmix':
            assert events > 0, 'the C1 path did not run'
            metric, value, limit = 'saving_ir_per_event', (base - c1) / events, 20.0
            met = value >= limit
        else:
            metric, value, limit = 'growth_bp', (c1 - base) * 10000 / base, 5.0
            met = value <= limit
        rows.append('%s,%d,%d,%d,%d,%s,%.3f,%.1f,%s' % (
            scenario, base, c1, c1 - base, events, metric, value, limit, 'yes' if met else 'no'))
    return '\n'.join(rows) + '\n'


def main():
    text = table()
    assert all(r.endswith(',no') for r in text.splitlines()[1:]), 'verdict: every criterion fails'
    if sys.argv[1:] == ['--write']:
        CSV.write_bytes(text.encode())
    elif sys.argv[1:] == ['--check']:
        assert CSV.read_bytes() == text.encode(), 'CSV differs from the raw data'
    else:
        sys.exit(__doc__)
    print('p611 digest ok: NO-GO')


if __name__ == '__main__':
    main()
