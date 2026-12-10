#!/usr/bin/env python3
"""P421 digest: every table is derived from the committed per-run records (no hand transcription).
Usage: python -B -I docs/perf/p421/p421_results_digest.py <results_dir> <out.md> <out.csv>
<results_dir>/<scenario>-<run_id>/ holds machine.txt, raw_clean.jsonl.gz (one record per clean run, rep injected first) and raw_diag.jsonl.gz (diagnostic runs)."""
import csv, glob, gzip, json, math, os, statistics, sys

T975 = {19: 2.093}
res_dir, md_path, csv_path = sys.argv[1:4]
ORDER = ['grow64', 'growmix', 'regrow', 'wild', 'phase']

def load(path):
    return [json.loads(l) for l in gzip.open(path, 'rt', encoding='utf-8') if l.strip()]

def geo_ci(xs):
    logs = [math.log(x) for x in xs]
    n = len(logs)
    m = statistics.mean(logs)
    h = T975[n - 1] * statistics.stdev(logs) / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)

lines = ['### Generated P421 measurement digest (recomputed from committed per-run records)', '',
         '**Clean series** (only source of paired time): per-repetition ratio sefer / mi of root `ns_per_op`, geometric mean, 95% Student-t interval over 20 pairs; one job and host per scenario, hosts are NOT pooled.',
         '**Diagnostic series** (never a timing source): process counters from `getrusage` between phase boundaries, two repetitions per arm (arms rotated so each leads once); values in ms (user, system) and minor faults; both repetitions are shown, there is no interval.', '']
csv_rows = []
jobs = {}
for d in sorted(glob.glob(os.path.join(res_dir, '*'))):
    sc = os.path.basename(d).split('-')[0]
    jobs[sc] = d
lines += ['#### Clean series: sefer / mi', '', '| scenario | host CPU | pairs | sefer/mi time [95% CI] | sefer/mi peak RSS | faults sefer / mi (median) |', '|---|---|---:|---|---:|---|']
diag_blocks = []
for sc in ORDER:
    d = jobs[sc]
    machine = open(os.path.join(d, 'machine.txt'), encoding='utf-8').read()
    cpu = [l for l in machine.splitlines() if l.startswith('cpu:')][0][5:].strip()
    clean = load(os.path.join(d, 'raw_clean.jsonl.gz'))
    by = {}
    for r in clean:
        by.setdefault(r['rep'], {})[r['arm']] = r
    reps = sorted(k for k, v in by.items() if 'sefer' in v and 'mi' in v)
    assert len(reps) == 20, (sc, len(reps))
    assert len({r['checksum'] for r in clean}) == 1, sc
    g = geo_ci([by[k]['sefer']['ns_per_op'] / by[k]['mi']['ns_per_op'] for k in reps])
    rss = statistics.median(by[k]['sefer']['peak_rss'] / by[k]['mi']['peak_rss'] for k in reps)
    fl = (statistics.median(by[k]['sefer']['faults'] for k in reps), statistics.median(by[k]['mi']['faults'] for k in reps))
    lines.append(f'| {sc} | {cpu} | {len(reps)} | {g[0]:.4f} [{g[1]:.4f}; {g[2]:.4f}] | {rss:.3f} | {fl[0]:.0f} / {fl[1]:.0f} |')
    csv_rows.append({'scenario': sc, 'cpu': cpu, 'pairs': len(reps), 'sefer_over_mi': g[0], 'lo': g[1], 'hi': g[2], 'rss_ratio_median': rss,
                     'faults_sefer_median': fl[0], 'faults_mi_median': fl[1]})
    diag = load(os.path.join(d, 'raw_diag.jsonl.gz'))
    blk = [f'#### Diagnostic phases: {sc} ({cpu})', '', '| phase | rep | sefer minflt | mi minflt | sefer user ms | mi user ms | sefer sys ms | mi sys ms | gap user ms | gap sys ms |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    drec = {}
    for r in diag:
        assert 'phase_deltas' in r and r['phase_deltas']['scenario'] == sc
        drec[(r['arm'], r['rep'])] = {p['label']: p for p in r['phase_deltas']['phases']}
    for rep in (1, 2):
        s, m = drec[('sefer', rep)], drec[('mi', rep)]
        for label in s:
            ps, pm = s[label], m.get(label)
            if ps['deltas'] is None or pm is None or pm['deltas'] is None:
                continue
            a, b = ps['deltas'], pm['deltas']
            blk.append(f"| {label} | {rep} | {a['minflt']} | {b['minflt']} | {a['utime_us'] / 1000:.1f} | {b['utime_us'] / 1000:.1f} | {a['stime_us'] / 1000:.1f} | {b['stime_us'] / 1000:.1f} | {(a['utime_us'] - b['utime_us']) / 1000:+.1f} | {(a['stime_us'] - b['stime_us']) / 1000:+.1f} |")
    nulls = sorted({p['label'] for p in drec[('sefer', 1)].values() if p['deltas'] is None})
    if nulls:
        blk.append('')
        blk.append(f'Null intervals (no contiguous phase exists in this mixed stream; reason recorded in the records): {", ".join(nulls)}.')
    diag_blocks.append('\n'.join(blk))
lines += [''] + [b + '\n' for b in diag_blocks]
open(md_path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
with open(csv_path, 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(csv_rows[0]))
    w.writeheader()
    w.writerows(csv_rows)
