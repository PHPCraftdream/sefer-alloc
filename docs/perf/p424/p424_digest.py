#!/usr/bin/env python3
"""P424 digest: every table is derived from the committed raw records (no hand transcription).
Usage: python -B -I docs/perf/p424/p424_digest.py <raw.jsonl.gz> <summary.md> <summary.csv> "<title>" [<smoke.json>]
Labels: t1 / t4 are the judge binaries built with WJ_THP=1 / WJ_THP=4, mi is the mimalloc arm; all runs of one repetition and scenario are paired."""
import csv, gzip, json, math, statistics, sys
from collections import defaultdict

T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201,
        12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086, 21: 2.080,
        22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045, 30: 2.042, 39: 2.023}
EXPECT_THP = {'t1': 1, 't4': 4}
raw_path, md_path, csv_path, title = sys.argv[1:5]
smoke_path = sys.argv[5] if len(sys.argv) > 5 else None
opener = gzip.open if raw_path.endswith('.gz') else open
rows = [json.loads(l) for l in opener(raw_path, 'rt', encoding='utf-8') if l.strip()]
by = defaultdict(dict)  # scenario -> rep -> label -> record
for r in rows:
    by[r['scenario']].setdefault(r['rep'], {})[r['label']] = r

def geo_ci(ratios):
    logs = [math.log(x) for x in ratios]
    n = len(logs)
    m = statistics.mean(logs)
    h = T975[n - 1] * statistics.stdev(logs) / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)

def f(x):
    return f'{x:.4f}'

order = ['grow64', 'growmix', 'regrow', 'wild', 'phase', 'vecgrow', 'large', 'large_dense']
lines = [f'### {title}', '',
         'Paired geometric means of root `ns_per_op` with 95% Student-t intervals over per-repetition log ratios; memory uses medians of root `peak_rss`; faults and huge-page-backed peak are medians over all runs of the label.',
         'Memory rule: violation iff peak RSS ratio > 1.10 AND delta > 64 MiB.', '',
         '| scenario | pairs | t4/t1 time [95% CI] | t1/mi time [95% CI] | t4/mi time [95% CI] | t4/t1 peak RSS | t4-t1 delta MiB | memory rule | t4/t1 faults | t1 faults | t4 faults | t4-t1 anon huge peak MiB | thp_req readback t1 / t4 |',
         '|---|---:|---|---|---|---:|---:|---|---:|---:|---:|---:|---|']
csv_rows = []
for sc in order:
    if sc not in by:
        continue
    reps = [rep for rep, d in sorted(by[sc].items()) if all(k in d for k in ('t1', 't4', 'mi'))]
    n = len(reps)
    def ratios(a, b):
        return [by[sc][r][a]['ns_per_op'] / by[sc][r][b]['ns_per_op'] for r in reps]
    g41, g1m, g4m = geo_ci(ratios('t4', 't1')), geo_ci(ratios('t1', 'mi')), geo_ci(ratios('t4', 'mi'))
    rss = {k: statistics.median(by[sc][r][k]['peak_rss'] for r in reps) for k in ('t1', 't4')}
    rss_ratio = rss['t4'] / rss['t1']
    delta = (rss['t4'] - rss['t1']) / (1 << 20)
    breach = rss_ratio > 1.10 and delta > 64
    fl = {k: statistics.median(by[sc][r][k]['faults'] for r in reps) for k in ('t1', 't4')}
    ahp = {k: statistics.median(by[sc][r][k].get('anon_huge_peak', 0) for r in reps) / (1 << 20) for k in ('t1', 't4')}
    def is_nonneg_int(v):
        return isinstance(v, int) and not isinstance(v, bool) and v >= 0

    for k in ('t1', 't4'):
        for r in reps:
            rec = by[sc][r][k]
            if 'thp_req_applies' in rec:
                assert rec['thp_req_applies'] is True, f'{sc} {k}: thp_req_applies must be true'
                assert is_nonneg_int(rec['thp_req']), f'{sc} {k}: thp_req must be a nonnegative integer'
                assert rec['thp_req'] == EXPECT_THP[k], f'{sc} {k}: thp_req differs from the label'
                # Fail closed: the readback field itself must be explicitly
                # present (missing key is distinct from JSON null). It MAY
                # be null when this timing binary has no bench-internals
                # readback even though the request applies (explicit source
                # code does this for sefer_pool on cfg paths without
                # readback). If numeric, it must be a non-negative integer
                # exactly equal to thp_req.
                assert 'thp_res' in rec, f'{sc} {k}: thp_res key must be present when thp_req_applies'
                res = rec['thp_res']
                if res is not None:
                    assert is_nonneg_int(res), f'{sc} {k}: thp_res must be null or a nonnegative integer, got {res!r}'
                    assert res == rec['thp_req'], f'{sc} {k}: thp_res differs from thp_req'
            else:
                assert rec.get('thp_req') == EXPECT_THP[k], f'{sc} {k}: thp_req differs from the label'
    assert len({by[sc][r][k]['checksum'] for r in reps for k in ('t1', 't4', 'mi')}) == 1, f'{sc}: checksum differs between arms'
    lines.append(f'| {sc} | {n} | {f(g41[0])} [{f(g41[1])}; {f(g41[2])}] | {f(g1m[0])} [{f(g1m[1])}; {f(g1m[2])}] | {f(g4m[0])} [{f(g4m[1])}; {f(g4m[2])}] | {f(rss_ratio)} | {delta:.1f} | {"VIOLATION" if breach else "ok"} | {fl["t4"] / fl["t1"]:.4f} | {fl["t1"]:.0f} | {fl["t4"]:.0f} | {ahp["t4"] - ahp["t1"]:.1f} | 1 / 4 |')
    csv_rows.append({'scenario': sc, 'pairs': n, 't4_over_t1': g41[0], 't4_over_t1_lo': g41[1], 't4_over_t1_hi': g41[2],
                     't1_over_mi': g1m[0], 't1_over_mi_lo': g1m[1], 't1_over_mi_hi': g1m[2],
                     't4_over_mi': g4m[0], 't4_over_mi_lo': g4m[1], 't4_over_mi_hi': g4m[2],
                     'rss_t1_median': rss['t1'], 'rss_t4_median': rss['t4'], 'rss_ratio': rss_ratio, 'rss_delta_mib': delta,
                     'memory_violation': breach, 'faults_t1_median': fl['t1'], 'faults_t4_median': fl['t4']})
if smoke_path:
    smoke = json.load(open(smoke_path, encoding='utf-8'))
    lines += ['', '#### Configuration and mechanism evidence (diagnostic build, one run per label and scenario)', '',
              '| scenario | label | thp_req | thp_res (resolved read-back) | hinted small segments | config conflicts | faults | huge-page-backed peak MiB |',
              '|---|---|---:|---:|---:|---:|---:|---:|']
    for r in smoke:
        # Diagnostic/smoke evidence: readback is REQUIRED (fail closed).
        if 'thp_req_applies' in r:
            assert r['thp_req_applies'] is True, 'thp_req_applies must be true'
            assert is_nonneg_int(r['thp_req']), 'thp_req must be a nonnegative integer'
            assert is_nonneg_int(r['thp_res']), 'thp_res must be a nonnegative integer'
            assert r['thp_res'] == r['thp_req'], 'resolved value differs from the requested one'
        else:
            assert r['thp_res'] == r['thp_req'], 'resolved value differs from the requested one'
        label = 't1' if r['thp_req'] == 1 else 't4'
        lines.append(f"| {r['scenario']} | {label} | {r['thp_req']} | {r['thp_res']} | {r['thp_hinted']} | {r['config_conflicts']} | {r['faults']} | {r['anon_huge_peak'] / (1 << 20):.1f} |")
open(md_path, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
with open(csv_path, 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=list(csv_rows[0]))
    w.writeheader()
    w.writerows(csv_rows)
