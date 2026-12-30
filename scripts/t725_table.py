#!/usr/bin/env python3
"""README speed table of T725 (`production` against mimalloc and the system allocator).

Recomputes every cell from the raw samples in docs/perf/t725 (per process the minimum
ns/pair over rounds, per host the median of the three processes), checks it against the
CSV of the run, and writes the table between the T725 markers of README.md.
A ratio is mimalloc time / SeferAlloc time; its range is the lowest and highest of three hosts.

Usage: python -I scripts/t725_table.py [--check]
"""
import csv, gzip, hashlib, json, math, re, statistics, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'docs/perf/t725'
SUMMARY = ROOT / 'docs/perf/T725_README_TABLE_summary.csv'
ROWS = [('steady', 'direct', 'Bulk: 1024 allocations, then 1024 frees'),
        ('steady', 'churn', 'Replace one block at a time'),
        ('steady', 'churn_write', 'Replace and write 16 bytes'),
        ('fresh', 'churn_write', 'Replace and write, new working sets')]
SIZES = [16, 64, 256, 1024]
ARMS = ['sefer', 'mimalloc', 'system']
REGIME = {'steady': 'steady', 'fresh': 'fresh:16'}
ROUNDS, CALLS = 200, 2
GROUPS = ['direct', 'churn', 'churn_write']
CELLS = [(g, s, a) for g in GROUPS for s in SIZES for a in ARMS]
OPS = 1024
# Order of the arms: cell (group, size) of round r uses PERMS[(r + cell) % 6], as in scripts/bench-table-paired.mjs.
PERMS = [(0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)]
FIELDS = ['round', 'group', 'size', 'arm', 'order', 'calls', 'regime', 'pairs', 'ns_per_pair']


def check_sample(s, regime, where):
    """One raw sample is what the harness writes for its cell and round. `direct` is the same work in both regimes."""
    k = (s.get('group'), s.get('size'), s.get('arm'))
    assert list(s) == FIELDS and k in CELLS, (where, 'fields', s)
    assert s['calls'] == CALLS, (where, 'calls', s)
    direct = k[0] == 'direct'
    assert s['regime'] == ('direct' if direct else regime), (where, 'sample regime', s)
    assert s['pairs'] == OPS * (16 if regime == 'fresh:16' and not direct else CALLS), (where, 'pairs', s)
    cell = GROUPS.index(k[0]) * len(SIZES) + SIZES.index(k[1])
    assert s['order'] == PERMS[(s['round'] + cell) % 6].index(ARMS.index(k[2])), (where, 'order', s)
    assert math.isfinite(s['ns_per_pair']) and s['ns_per_pair'] > 0, (where, 'time', s)
    return k


def load(name):
    """Cells of one host and regime: {(group, size, arm): ns}, and the CPU name."""
    man = json.loads((DATA / f'{name}.manifest.json').read_text('utf-8'))
    assert man['features'] == 'production' and not man['dirty'] and man['processes'] == 3, name
    assert (man['regime'], man['rounds'], man['calls']) == (REGIME[name.rsplit('-', 1)[1]], ROUNDS, CALLS), (name, 'regime')
    assert name.split('-')[0] == ('windows' if 'Windows' in man['os'] else 'linux' if 'Ubuntu' in man['os'] else None), (name, 'system')
    mins = {}
    for p in range(3):
        raw = gzip.decompress((DATA / f'{name}.p{p + 1}.jsonl.gz').read_bytes())
        assert hashlib.sha256(raw).hexdigest() == man['raw_sha256'][p], (name, p)
        best = {}
        rounds = {}
        for line in raw.decode().splitlines():
            s = json.loads(line)
            k = check_sample(s, man['regime'], (name, p))
            best[k] = min(best.get(k, float('inf')), s['ns_per_pair'])
            rounds.setdefault(k, []).append(s['round'])
        assert set(rounds) == set(CELLS), (name, p, 'cells')
        assert all(sorted(r) == list(range(ROUNDS)) for r in rounds.values()), (name, p, 'rounds')
        for k, v in best.items():
            mins.setdefault(k, []).append(v)
    cells = {k: statistics.median(v) for k, v in mins.items()}
    with open(DATA / f'{name}.csv', encoding='utf-8', newline='') as f:
        listed = list(csv.DictReader(f))
        assert sorted((r['group'], int(r['size']), r['arm']) for r in listed) == sorted(CELLS), (name, 'csv rows')
        for r in listed:
            k = (r['group'], int(r['size']), r['arm'])
            assert abs(cells[k] - float(r['median_of_process_min_ns'])) < 0.001, (name, k)
    return cells, re.sub(r'\s*(\d+-Core Processor|CPU @.*| x\d+$).*', '', man['cpu']), man['commit']


def main():
    hosts = {(o, i, r): load(f'{o}-{i}-{r}') for o in ('linux', 'windows') for i in (1, 2, 3) for r in ('steady', 'fresh')}
    commits = {h[2] for h in hosts.values()}
    assert len(commits) == 1, commits
    out = ['| Work | Size | SeferAlloc, Linux | mimalloc, Linux | Speed-up, Linux | SeferAlloc, Windows | mimalloc, Windows | Speed-up, Windows |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    summary = [['regime', 'group', 'size', 'os', 'sefer_ns_median', 'mimalloc_ns_median', 'system_ns_median',
                'mimalloc_over_sefer_low', 'mimalloc_over_sefer_high', 'hosts', 'commit', 'features']]
    slower, equal = [], 0
    for reg, grp, title in ROWS:
        for size in SIZES:
            line = [title, f'{size} B']
            for o in ('linux', 'windows'):
                c = [hosts[o, i, reg][0] for i in (1, 2, 3)]
                med = {a: statistics.median(x[grp, size, a] for x in c) for a in ARMS}
                rat = sorted(x[grp, size, 'mimalloc'] / x[grp, size, 'sefer'] for x in c)
                slower += [(o, reg, grp, size, r) for r in rat if r < 1]
                equal += rat.count(1)
                line += [f"{med['sefer']:.1f}", f"{med['mimalloc']:.1f}", f'{rat[0]:.2f}–{rat[-1]:.2f}']
                summary.append([reg, grp, size, o] + [f'{med[a]:.3f}' for a in ARMS] + [f'{rat[0]:.4f}', f'{rat[-1]:.4f}', 3, commits.copy().pop(), 'production'])
            out.append('| ' + ' | '.join(line) + ' |')
    total = len(ROWS) * len(SIZES) * 6
    cpus = {o: ', '.join(sorted({hosts[o, i, 'steady'][1] for i in (1, 2, 3)})) for o in ('linux', 'windows')}
    groups = {}
    for o, reg, grp, size, r in slower:
        title = next(t for g, h, t in ROWS if (g, h) == (reg, grp))
        groups.setdefault(f'{o.capitalize()}, "{title}", {size} B', []).append(f'{r:.2f}')
    out += ['', f'Of the {total} host cells SeferAlloc is faster than mimalloc in {total - len(slower) - equal}, equal in {equal} and slower in {len(slower)}: ' +
            '; '.join(f"{k}: {', '.join(v)}" for k, v in groups.items()) + '.',
            '', f"Hosts: Linux on {cpus['linux']}; Windows on {cpus['windows']}. Commit `{commits.pop()[:9]}`."]
    readme = ROOT / 'README.md'
    text = readme.read_bytes().decode('utf-8')
    nl = '\r\n' if '\r\n' in text else '\n'
    a, b = '<!-- T725-TABLE:BEGIN -->', '<!-- T725-TABLE:END -->'
    assert text.count(a) == text.count(b) == 1
    new = text[:text.index(a) + len(a)] + nl + nl.join(out) + nl + text[text.index(b):]
    s = '\n'.join(','.join(map(str, r)) for r in summary) + '\n'
    if '--check' in sys.argv:
        assert new == text, 'README table differs from the raw data'
        assert SUMMARY.read_text('utf-8') == s, 'summary CSV differs from the raw data'
        print('t725_table: ok')
    else:
        readme.write_bytes(new.encode('utf-8'))
        SUMMARY.write_bytes(s.encode('utf-8'))
        print('\n'.join(out))


if __name__ == '__main__':
    main()
