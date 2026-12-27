"""P687 (task #637): the measured numbers of the research report, derived from
the committed raw logs of P678 and P680.

  python -B -I -X utf8 docs/perf/p687/p687_logs.py
"""
import gzip
import json
import math
import pathlib
import re
import statistics as st

PERF = pathlib.Path(__file__).resolve().parent.parent
PHASES = ('fill', 'warm', 'churn', 'drain')
US, USER, KERNEL, FAULTS = range(4)    # fields of a phase
HOSTS = ('1', '2', '3')
CELLS = ('one256', 'four256', 'proc4', 'one256warm', 'four256warm', 'proc4warm',
         'one1024')


def load_p678():
    """{(system, cell, build, host): {round: [process records]}}"""
    runs, host = {}, None
    text = gzip.decompress((PERF / '_raw_p678_large_dense_threads.log.gz').read_bytes())
    for line in text.decode('utf-8').splitlines():
        if line.startswith('# job'):
            host = re.search(r'(\d)\)', line).group(1)
        m = re.match(r'P678 (\w+) (\d+) (\S+) (\S+) \d+ (\{.*\})', line)
        record = json.loads(m[5]) if m else {}
        if 'churn' in record:
            runs.setdefault((m[1], m[4], m[3], host), {}) \
                .setdefault(m[2], []).append(record)
    return runs


def load_p680():
    """{(system, threads, build, host): [records]}, `large_dense` only."""
    runs = {}
    text = (PERF / '_raw_p680_retention_budget.log').read_text(encoding='utf-8')
    for line in text.splitlines():
        m = re.match(r'P680 (\w+) (\d) \d (\S+) (\{.*\})', line)
        record = json.loads(m[4]) if m else {}
        if record.get('mode') == 'large_dense':
            runs.setdefault((m[1], record['threads'], m[3], m[2]), []).append(record)
    return runs


P678, P680 = load_p678(), load_p680()


def rounds(system, cell, build, hosts=HOSTS):
    """The process lists of all rounds."""
    return [r for h in hosts for r in P678[system, cell, build, h].values()]


def middle(system, cell, build, phase, field, how=st.mean, hosts=HOSTS):
    """Median over the rounds; `how` joins the processes of one round."""
    return st.median(how([p[phase][field] for p in r])
                     for r in rounds(system, cell, build, hosts))


def touched_mib(record):
    return sum(record[p][FAULTS] for p in PHASES[:3]) * 4096 / 2 ** 20


def gmean(values):
    return math.exp(st.mean(map(math.log, values)))


def fault_table():
    names = {'mi': 'mimalloc', 'production-fast': 'fast', 'budget': 'fast, 3 GiB'}
    print('Report 1.2, Windows churn faults')
    for build, name in names.items():
        four = [r[0] for r in rounds('Windows', 'four256', build)]
        churn = [r['churn'][FAULTS] for r in four]
        # Sum over the four streams of the median of each stream.
        by_stream = zip(*rounds('Windows', 'proc4', build))
        apart = sum(st.median(p['churn'][FAULTS] for p in s) for s in by_stream)
        print(f'  {name:12} four processes {apart:.0f}, four threads '
              f'{st.median(churn):.0f} [{min(churn)}, {max(churn)}], all faults '
              f'{st.median(map(touched_mib, four)):.0f} MiB, peak '
              f'{st.median(r["peak_mib"] for r in four):.0f} MiB')
    one = [r[0]['churn'][FAULTS] for r in rounds('Windows', 'one256', 'mi')]
    big = [r[0]['churn'][FAULTS] for r in rounds('Windows', 'one1024', 'mi')]
    print(f'  mimalloc, one thread: 256 MiB [{min(one)}, {max(one)}], '
          f'1 GiB [{min(big)}, {max(big)}]')
    longest = max(p['wall_us'] for k, v in P678.items() if k[2] == 'mi'
                  for r in v.values() for p in r)
    print(f'  longest mimalloc run {longest / 1000:.0f} ms')
    print('Report 1.3, Linux')
    for build in ('mi', 'production-fast'):
        four = [r[0]['churn'][FAULTS] for r in rounds('Linux', 'four256', build)]
        mid = [middle('Linux', 'four256', build, 'churn', FAULTS, hosts=h) for h in HOSTS]
        apart = 4 * middle('Linux', 'proc4', build, 'churn', FAULTS)
        peak4 = st.median(sum(p['peak_mib'] for p in r)
                          for r in rounds('Linux', 'proc4', build))
        peak = gmean([st.median(r[0]['peak_mib'] for r in rounds('Linux', 'four256', build, h))
                      for h in HOSTS])
        print(f'  {names[build]:12} churn faults: processes {apart:.0f}, threads '
              f'{min(mid):.0f} to {max(mid):.0f} (runs {min(four)} to {max(four)}); '
              f'peak MiB: processes {peak4:.0f}, threads {peak:.0f}')


def against_processes():
    print('Report 1.4, churn of four threads against the slowest of four processes, %')
    for system in ('Windows', 'Linux'):
        for build in ('budget', 'mi'):
            row = [100 * middle(system, 'four256', build, 'churn', US, hosts=h)
                   / middle(system, 'proc4', build, 'churn', US, max, h) - 100
                   for h in HOSTS]
            print(f'  {system:8}{build:7}', ' '.join(f'{x:+.0f}' for x in row))
    print('Report 1.5, `proc4warm` on Windows, churn, ours / mimalloc')
    for host in HOSTS:
        v = [middle('Windows', 'proc4warm', b, 'churn', f, hosts=host)
             for f in (US, USER, KERNEL) for b in ('production-fast', 'mi')]
        print(f'  machine {host}: time {v[0] / v[1]:.2f}, user ms {v[2]:.1f} / {v[3]:.1f}, '
              f'kernel ms {v[4]:.1f} / {v[5]:.1f}')


def page_price(cold, warm, build, host):
    """churn time = operations * u + faults per thread * p, from a cold (1250
    operations) and a warm (5000) cell. Returns p and u in microseconds."""
    share = 4 if cold == 'four256' else 1
    t1, f1, t2, f2 = (middle('Windows', c, build, 'churn', f, hosts=host)
                      for c in (cold, warm) for f in (US, FAULTS))
    p = (4 * t1 - t2) / ((4 * f1 - f2) / share)
    return p, (t2 - f2 / share * p) / 5000


def prices():
    print('Report 1.4 and 4, fitted price of a first touch, us per page, machines 1 to 3')
    for cold in ('one256', 'four256', 'proc4'):
        for build in ('production-fast', 'mi'):
            fit = [page_price(cold, cold + 'warm', build, h) for h in HOSTS]
            print(f'  {cold:8}{build:16}', ' '.join(f'{p:.2f}' for p, _ in fit))


def gap():
    """Gap to mimalloc by phase, in % of mimalloc's wall time: means per
    machine, then the mean over the machines."""
    print('Report 2, time gap in % of mimalloc\'s wall time')
    for system, cell, threads in (('Windows', 'four256', 4), ('Linux', 'four256', 4),
                                  ('Windows', 'one1024', 1)):
        pairs = [[[p for r in P678[system, cell, b, h].values() for p in r]
                  for b in ('production-fast', 'mi')] for h in HOSTS]
        pairs += [[P680[system, threads, b, k[3]] for b in ('768', 'mi')]
                  for k in sorted(P680) if k[:3] == (system, threads, 'mi')]
        table = []
        for ours, theirs in pairs:
            wall = st.mean(r['wall_us'] for r in theirs)
            row = [100 * (st.mean(r[p][US] for r in ours)
                          - st.mean(r[p][US] for r in theirs)) / wall
                   for p in ('fill', 'churn', 'drain')]
            total = 100 * (st.mean(r['wall_us'] for r in ours) / wall - 1)
            table.append([*row, total - sum(row), total])
        print(f'  {system:8}{cell:8}{len(table)} machines: fill, churn, final frees, rest, sum:',
              ' '.join(f'{st.mean(c):+.1f}' for c in zip(*table)),
              '| sums', ' '.join(f'{r[-1]:+.1f}' for r in table))


def main():
    fault_table()
    against_processes()
    prices()
    gap()


if __name__ == '__main__':
    main()
