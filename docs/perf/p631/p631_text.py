#!/usr/bin/env python3
"""Text of the P631 report; every number is computed from the unpacked data."""
import statistics as st

MIB = 1 << 20
POST_HOC = (('9V74', 4), ('9V45', 4), ('7763', 3), ('Intel', 2))
CLASS = {'7763': 'EPYC 7763', '9V74': 'EPYC 9V74', '9V45': 'EPYC 9V45',
         '6975P-C': 'Xeon 6975P-C', 'Intel': 'other Intel'}


def table(head, rows):
    return '\n'.join(['| %s |' % ' | '.join(head), '|' + '---|' * len(head)]
                     + ['| %s |' % ' | '.join(r) for r in rows])


def interval(r):
    return '%.4f [%.4f; %.4f]' % r


def span(values, fmt='%.1f'):
    low, high = fmt % min(values), fmt % max(values)
    return low if low == high else '%s..%s' % (low, high)


def stage1(data):
    d = data['stage1']
    an, hosts = d['an'], d['hosts']
    amd, intel, cls = an.pools(hosts)
    decision = an.decide(hosts)['decision']
    assert decision.startswith('NO DECISION: ctl/f') and 'Intel phase' in decision, decision
    rows = []
    for a, b, what in (('ctl', 'f', 'same binaries twice (noise)'), ('fs', 'f', 'lever `s`'),
                       ('fsq', 'fs', 'lever `q`'), ('fsx', 'fs', 'no issue prefetch'),
                       ('pn', 'p', 'probe `n` on `production`'),
                       ('fsqn', 'fsq', 'probe `n` on `fsq`')):
        for s in ('grow64', 'wild', 'phase'):
            rows.append(['`%s/%s`' % (a, b), what, '`%s`' % s,
                         interval(an.ratio(amd, s, a, b)), interval(an.ratio(intel, s, a, b))])
    noise = an.ratio(intel, 'phase', 'ctl', 'f')[0]
    failed = [x for x in d['activation'].splitlines() if x.startswith('FAIL')]
    assert not failed and d['passed'], failed
    checks = len([x for x in d['activation'].splitlines() if x.startswith('PASS')])
    ir = {a: _total(d, 'grow64', a, 'Ir') for a in ('p', 'pn')}
    assert ir['pn'] > ir['p']
    count = ', '.join('%s %d' % (CLASS[c], len(v)) for c, v in cls.items())
    return '''## 2. Stage 1: NO DECISION

Run 51145960456 (fork `<fork>`), commit `%s`, tag `archive/p631-levers2-stage1`. %d time hosts: %s, Intel %d. 12 link orders, 3 rounds.

**Frozen rule 1 answers: %s.** The two arms `ctl` and `f` are the same binaries; on the Intel pool `phase` their ratio is %.4f, outside [0.99, 1.01]. No lever is taken or closed by stage 1.

Time of the first arm over the second, geometric mean over hosts and link orders with the 95 %% interval. Descriptive only.

%s

- **The base of stage 2, `fs` = `production-fast` with lever `s`, was chosen after seeing these numbers.** No rule of stage 1 chose it.
- **The probe `n` (arm `pn`) was a bad upper bound.** It was meant to show what is gained if the per-block class record costs nothing. It made every class tile-coded, so the refill still wrote one class entry per block; in the Callgrind run of `grow64` it executed %d instructions against %d of `production`. It says nothing about the value of removing that record. Stage 2 lever `r` writes it once per 4 KiB.
- Activation job: %d of %d checks passed.
''' % (d['identity']['commit.txt'][0][:9], len(hosts), count, len(intel), decision, noise,
       table(['Ratio', 'What it compares', 'Scenario', 'AMD pool', 'Intel pool'], rows),
       ir['pn'], ir['p'], checks, checks)


def _total(d, scenario, arm, event):
    path = next(d['root'].glob('*sim-a1')) / ('%s-%s.out' % (scenario, arm))
    return d['sim'].parse(path.read_text(encoding='utf-8').splitlines())['total'][event]


def stage2_runs(data, jobs):
    d = data['stage2']
    an, hosts = d['an'], d['hosts']
    cls = an.classes(hosts)
    assert len(d['excluded']) == 1
    bad = d['excluded'][0]
    number = bad.split('-')[2]
    job = next(j for j in jobs('stage2') if j['job'] == 'time (%s)' % number)
    minutes = _minutes(job['started_at'], job['completed_at'])
    assert job['conclusion'] == 'cancelled' and minutes >= 120
    cpu = (d['root'] / bad / 'class.txt').read_text(encoding='utf-8').strip()
    done = len((d['root'] / bad / 'raw.jsonl').read_text(encoding='utf-8').splitlines())
    total = len(an.S) * len(an.ARMS) * len(an.LAYOUTS) * an.ROUNDS
    intel = sorted(h['cpu'] for h in cls['Intel'])
    rows = [[CLASS[c], str(len(v)), str(dict(an.REQUIRED).get(c, '-'))] for c, v in cls.items()]
    return '''## 3. Stage 2: NO DECISION

Run 51163442026 (fork `<fork>`), commit `%s`, tag `archive/p631-levers2-stage2`. 30 time jobs, 12 link orders, 5 rounds, %d launches per complete host.

%s

The Intel minimum counts Intel other than 6975P-C (%s); by the frozen rules 6975P-C is a class of its own.

**Frozen rule 1 answers: %s.** Job `%s` (%s) was cancelled after %d minutes by the 120 minute limit with %d of %d records; it is excluded as incomplete.
''' % (d['identity']['commit.txt'][0][:9], total,
       table(['CPU class', 'complete hosts', 'required'], rows), '; '.join(intel),
       an.decide(hosts)['decision'], job['job'], cpu, minutes, done, total)


def _minutes(start, end):
    def seconds(t):
        h, m, s = t[11:19].split(':')
        return int(h) * 3600 + int(m) * 60 + int(s)
    return (seconds(end) - seconds(start)) % 86400 // 60


def activation(data):
    d = data['stage2']
    lines = d['activation'].splitlines()
    fails = [x for x in lines if x.startswith('FAIL')]
    checks = [x for x in lines if x.startswith(('PASS', 'FAIL'))]
    assert len(fails) == 1 and 'wild all' in fails[0] and not d['passed'], fails
    n = {a: int(_evictions(d, a)) for a in ('q', 'qm', 'all')}
    limit = d['sim'].EVICTIONS_AT_MOST
    assert n['all'] > limit >= n['qm']
    qrows = [x.split(' | ') for x in checks]
    shown = table(['Check', 'Result', 'Observed'],
                  [[c[0][5:].replace('|', '/'), c[0][:4], c[1].replace('|', '/')]
                   for c in qrows if 'one workload' not in c[0]])
    return '''## 4. Activation evidence of stage 2

The `sim` job runs shipping binaries under Callgrind and disassembly, and diagnostic builds; no timing. %d of %d checks passed. The job is therefore red.

%s

**The failed check.** Arm `all` had %d evictions under pressure in `wild`, the frozen limit is %d; without lever `m` (arm `q`) there were %d. The limit was chosen by eye before the data. The check asks whether lever `m` acted in the arm: it did (%d of the %d evictions of `q` are gone, %d remain), and arm `qm`, which carries the same lever alone, passed with %d. The timing data is used all the same. This is a judgement made after the data: the frozen rules do not say what a failed check does to the timing data. It does not change the conclusion of stage 2, which is NO DECISION for lack of Intel hosts whatever this check says.
''' % (len(checks) - len(fails), len(checks), shown, n['all'], limit, n['q'],
       n['q'] - n['all'], n['q'], n['all'], n['qm'])


def _evictions(d, arm):
    path = next(d['root'].glob('*sim-a1')) / ('wild-%s.out' % arm)
    prof = d['sim'].parse(path.read_text(encoding='utf-8').splitlines())
    return d['sim'].called(prof, d['sim'].IS_EVICT)


def post_hoc(data):
    d = data['stage2']
    an, hosts = d['an'], d['hosts']
    frozen = an.REQUIRED
    an.REQUIRED = POST_HOC
    try:
        verdicts = an.decide(hosts)
    finally:
        an.REQUIRED = frozen
    assert verdicts['decision'] == 'OK', verdicts
    assert (verdicts['q'], verdicts['qr'], verdicts['qm'], verdicts['qz']) == (
        'TAKE', 'TAKE', 'TAKE', 'CLOSE'), verdicts
    assert verdicts['q2'] == 'q stays' and verdicts['qc'].startswith('NOT CONSIDERED')
    assert not an.failing(hosts, 'all') and not an.failing(hosts, 'qm')
    assert not an.slow_rejections(hosts)
    cells = an.classes(hosts)
    total = len(cells) * len(an.S)
    rows = []
    for arm in an.SEFER:
        if arm == 'ctl':
            continue
        over = an.failing(hosts, arm)
        worst = max((an.ratio(hs, s, arm, 'mi', 'mean')[2], c, s)
                    for c, hs in cells.items() for s in an.S)
        rows.append(['`%s`' % arm, '%d of %d' % (len(over), total),
                     ', '.join('%s `%s` %.3f' % (CLASS[c], s, hi) for c, s, hi, _ in over) or '-',
                     '%.3f (%s `%s`)' % (worst[0], CLASS[worst[1]], worst[2])])
    ruled = table(['Arm', 'What the rules of stage 2 would answer'], [
        ['`q`', verdicts['q']], ['`qr`', verdicts['qr']], ['`qm`', verdicts['qm']],
        ['`qz`', verdicts['qz']], ['`q2`', 'does not replace `q`'], ['`qc`', 'not considered'],
        ['`all`', verdicts['all']]])
    ratios = []
    amd, intel = (pool for _, pool in an.pools(hosts))
    for a, b, s, where, hs in (
            ('q', 'fs', 'grow64', 'EPYC 9V45', cells['9V45']),
            ('q', 'fs', 'wild', 'EPYC 9V45', cells['9V45']),
            ('q', 'fs', 'phase', 'EPYC 9V45', cells['9V45']),
            ('qr', 'q', 'grow64', 'EPYC 9V45', cells['9V45']),
            ('qm', 'q', 'grow64', 'AMD pool', amd),
            ('qm', 'q', 'wild', 'EPYC 9V74', cells['9V74']),
            ('qz', 'q', 'wild', 'EPYC 9V74', cells['9V74'])):
        ratios.append(['`%s/%s`' % (a, b), '`%s`' % s, where, interval(an.ratio(hs, s, a, b))])
    return '''## 5. POST HOC: the same rules with the Intel minimum lowered to the hosts present

**Not a decision.** It is what the frozen script answers when only the required number of Intel hosts is changed from %d to %d, after the data was seen. Nothing else is changed.

%s

The ratios those answers rest on (minimum of the five rounds per link order):

%s

Cells above 1.10 against mimalloc per arm (upper bound of the 95 %% interval, mean of all rounds; %d classes x %d scenarios):

%s

`all` and also `qm` alone have no cell above 1.10. `all` contains `qr`, which is **not implementable as measured**: its class records do not name block starts, so it is wrong for a free from another thread. No arm is rejected by the slow-mode rule.
''' % (dict(frozen)['Intel'], dict(POST_HOC)['Intel'], ruled,
       table(['Ratio', 'Scenario', 'Hosts', 'Ratio and 95 % interval'], ratios),
       len(cells), len(an.S), table(['Arm', 'cells above 1.10', 'which', 'largest upper bound'], rows))


def memory(data):
    d = data['stage2']
    an, hosts = d['an'], d['hosts']
    cells = an.classes(hosts)
    arms = ('p', 'q', 'qm', 'mi')

    def values(key, s, a, scale):
        return [st.median(h[key][s, a] for h in hs) / scale for hs in cells.values()]

    def block(key, scale, fmt):
        return table(['Scenario'] + ['`%s`' % a for a in arms],
                     [['`%s`' % s] + [span(values(key, s, a, scale), fmt) for a in arms]
                      for s in an.S])

    delta = []
    for s in an.S:
        end = {a: st.median(values('end', s, a, MIB)) for a in arms}
        delta.append(['`%s`' % s, '%+.1f' % (end['qm'] - end['q']),
                      '%+.1f' % (end['qm'] - end['mi']), '%.3f' % (end['qm'] / end['mi'])])
    grow = {a: st.median(values('end', 'grow64', a, MIB)) for a in arms}
    assert grow['qm'] - grow['q'] > 500
    violations = {a: an.memory(hosts, a) for a in an.SEFER}
    assert not any(violations.values())
    return '''## 6. Memory of lever `m`: it keeps memory after the peak

Each entry is the range over the %d CPU classes of the median of the class. All values are absolute.

End RSS of the process, MiB:

%s

Peak RSS, MiB:

%s

Process CPU time (user + kernel), ms:

%s

End RSS of `qm`, medians over the classes:

%s

(Second and third column: differences in MiB. Fourth: `qm` end RSS over `mi` end RSS.) The frozen memory rule looks at peak RSS only and reports no violation for any arm; it does not see this cost. The difference `qm` - `q` is memory the process still holds after the peak. By the owner's decision a speedup with a memory cost does not go into `production`.
''' % (len(cells), block('end', MIB, '%.1f'), block('rss', MIB, '%.1f'),
       block('cpu_ms', 1, '%.0f'),
       table(['Scenario', '`qm` - `q`', '`qm` - `mi`', '`qm` / `mi`'], delta))


def render(data, jobs):
    one, two = data['stage1'], data['stage2']
    rustc = sorted(set(one['identity']['rustc.txt'] + two['identity']['rustc.txt']))
    assert len(rustc) == 1
    head = '''# P631: levers on top of `production-fast` (measurement-only)

Tasks #576, #580. `bench`: no runtime code, default or feature of the shipped crates changed. Both stages decided **nothing** by their frozen rules. No speedup is claimed for shipped code and nothing here is a G1 verdict. Written by `docs/perf/p631/p631_report.py`; data and commands in `docs/perf/p631/README.md`, all ratios in `docs/perf/P631_PRODUCTION_FAST_LEVERS_RESULTS_summary.csv`.

## 1. What was measured

- Entry point: the `GlobalAlloc` methods of a static `SeferAlloc` called by `examples/g1_wild_judge`, not an installed `#[global_allocator]`. That is the layer the G1 goal is judged at.
- Seven single-threaded scenarios on GitHub-hosted Linux x86_64, %s; base of the throwaway builds: main `c4ef09314`.
- Every arm is a build with the levers as Cargo features; `mi` is mimalloc run from the `production` binary. A ratio is time per operation of the first arm over the second; below 1 is faster.

| Arm | Build |
|---|---|
| `p` | `production` |
| `f` | `production-fast` |
| `fs` | `f` + `s`: no grouped free-list links for a contiguous flush run |
| `fsq` / `q` | `fs` + `q`: prefetch one line of the next block instead of two |
| `fsx` | `fs` + no issue prefetch |
| `pn`, `fsqn` | `p`, `fsq` + probe `n`: every class tile-coded (single thread only) |
| `qr` | `q` + `r`: a carve run records its class once per 4 KiB (single thread only) |
| `qm` | `q` + `m`: all 248 Large-cache extension slots at once, small pool 256 (the pool size is set by the judge) |
| `qz` | `q` + `z`: populate both ends of a realloc copy of 64 KiB or more |
| `q2` | `q` + the last line of the next block, from a per-class offset |
| `qc` | `q` + `carve-first` |
| `all` | `q` + `r` + `m` + `z` |
''' % rustc[0].splitlines()[0]
    tail = '''## 7. Not covered

- Multi-threaded loads, frees from another thread (`qr` and `n` are wrong there), Windows, macOS, ARM, hosts other than GitHub-hosted runners.
- Stage 2 has two Intel hosts outside 6975P-C; the classes drawn are not under our control.
- Implementation of any lever is not part of this report. The levers in the builds are throwaway code; a real implementation needs its own series.
'''
    return '\n'.join([head, stage1(data), stage2_runs(data, jobs), activation(data),
                      post_hoc(data), memory(data), tail])
