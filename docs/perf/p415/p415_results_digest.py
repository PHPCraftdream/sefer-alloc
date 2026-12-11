#!/usr/bin/env python3
"""P415 digest: every table derived from the committed raw records (raw.jsonl.gz or raw.jsonl). Usage: python -B -I docs/perf/p415/p415_results_digest.py docs/perf/p415/results docs/perf/p415/digest"""
import csv, glob, gzip, json, math, os, statistics, sys
from collections import defaultdict

T975 = {4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145,
        15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064}
ARMS = ['sefer', 'sefer_thp4', 'sefer_thp2', 'mi']
res_dir, out_dir = sys.argv[1], sys.argv[2]
os.makedirs(out_dir, exist_ok=True)

def geo_ci(xs):
    logs = [math.log(x) for x in xs]
    n = len(logs)
    m = statistics.mean(logs)
    h = T975[n - 1] * statistics.stdev(logs) / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)

def f(x):
    return f'{x:.4f}'

lines = ['### Generated P415 measurement digest (recomputed from committed raw records)', '',
         'Paired geometric means of root ns_per_op with 95% Student-t intervals over per-rep log ratios (20 pairs per scenario, one host per scenario job; hosts are NOT pooled).',
         'Memory: medians of root peak_rss against `sefer`; violation iff ratio > 1.10 AND delta > 64 MiB.', '']
csv_rows = []
for path in sorted(glob.glob(os.path.join(res_dir, '*', 'raw.jsonl.gz')) + glob.glob(os.path.join(res_dir, '*', 'raw.jsonl'))):
    opener = gzip.open if path.endswith('.gz') else open
    rows = [json.loads(l) for l in opener(path, 'rt', encoding='utf-8') if l.strip()]
    scenario = rows[0]['scenario']
    machine = open(os.path.join(os.path.dirname(path), 'machine.txt'), encoding='utf-8').read()
    cpu = [l for l in machine.splitlines() if l.startswith('cpu:')][0]
    kernel = [l for l in machine.splitlines() if l.startswith('kernel:')][0]
    by = defaultdict(dict)
    for r in rows:
        assert r['scenario'] == scenario
        by[r['rep']][r['arm']] = r
    reps = sorted(r for r, d in by.items() if all(a in d for a in ARMS))
    assert len(reps) == 20, (scenario, len(reps))
    assert len({r['checksum'] for r in rows}) == 1 and len({r['ops'] for r in rows}) == 1
    lines += [f'#### {scenario}', f'{cpu}; {kernel}; pairs: {len(reps)}', '',
              '| arm | time / sefer [95% CI] | time / mi [95% CI] | peak RSS median MiB | RSS / sefer | delta MiB | memory rule | faults median | anon huge peak median MiB |',
              '|---|---|---|---:|---:|---:|---|---:|---:|']
    base_rss = statistics.median(by[r]['sefer']['peak_rss'] for r in reps)
    for arm in ARMS:
        gs = geo_ci([by[r][arm]['ns_per_op'] / by[r]['sefer']['ns_per_op'] for r in reps])
        gm = geo_ci([by[r][arm]['ns_per_op'] / by[r]['mi']['ns_per_op'] for r in reps])
        rss = statistics.median(by[r][arm]['peak_rss'] for r in reps)
        ratio = rss / base_rss
        delta = (rss - base_rss) / (1 << 20)
        breach = ratio > 1.10 and delta > 64
        flt = statistics.median(by[r][arm].get('faults', 0) for r in reps)
        ahp = statistics.median(by[r][arm].get('anon_huge_peak', 0) for r in reps) / (1 << 20)
        lines.append(f'| {arm} | {f(gs[0])} [{f(gs[1])}; {f(gs[2])}] | {f(gm[0])} [{f(gm[1])}; {f(gm[2])}] | {rss / (1 << 20):.1f} | {f(ratio)} | {delta:.1f} | {"VIOLATION" if breach else "ok"} | {flt:.0f} | {ahp:.1f} |')
        csv_rows.append({'scenario': scenario, 'arm': arm, 'time_over_sefer': gs[0], 'lo_sefer': gs[1], 'hi_sefer': gs[2],
                         'time_over_mi': gm[0], 'lo_mi': gm[1], 'hi_mi': gm[2], 'peak_rss_median_bytes': rss, 'rss_ratio': ratio,
                         'rss_delta_mib': delta, 'memory_violation': breach, 'faults_median': flt, 'anon_huge_peak_median_mib': ahp})
    lines.append('')
open(os.path.join(out_dir, 'summary.md'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
with open(os.path.join(out_dir, 'summary.csv'), 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(csv_rows[0]))
    w.writeheader()
    w.writerows(csv_rows)
print('\n'.join(lines))
