"""P631 stage 2: apply the frozen rules of .github/workflows/p631-levers2.yml.

python -B -I -X utf8 docs/perf/p631/p631_an.py <dir with p631b-time-*> [one more dir per push]
python -B -I -X utf8 docs/perf/p631/p631_an.py --selftest
"""
import contextlib
import json
import math
import pathlib
import re
import statistics as st
import sys
import tempfile

S = ('wild', 'growmix', 'phase', 'regrow', 'grow64', 'grow1k', 'large')
ARMS = ('p', 'fs', 'ctl', 'q', 'qr', 'qm', 'qz', 'q2', 'qc', 'all', 'mi')
SEFER = ARMS[:-1]
REQUIRED = (('9V74', 4), ('9V45', 4), ('7763', 3), ('Intel', 3))
LAYOUTS = tuple(range(1, 13))
ROUNDS = 5
MIB = 1 << 20
# arm: target scenarios of rule 5
TARGETS = {'q': ('grow64', 'wild', 'phase'), 'qr': ('grow64',), 'qm': ('grow64', 'wild'),
           'qz': ('wild',), 'q2': ('grow64', 'wild', 'phase'), 'qc': ('grow64', 'wild'),
           'all': ('grow64', 'wild', 'phase')}
# lever comparisons printed, and the reference for new memory violations
COMPARE = (('q', 'fs'), ('qr', 'q'), ('qm', 'q'), ('qz', 'q'), ('q2', 'q'), ('q2', 'fs'),
           ('qc', 'q'), ('all', 'q'))


def ci(logs):
    """Geometric mean and 95 % interval, as docs/perf/p630/frozen/an2.py."""
    n = len(logs)
    t = 2.201 if n == 12 else 1.96 + 2.4 / (n - 1)
    m = st.mean(logs)
    h = t * st.stdev(logs) / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)


def fisher(a, b, c, d):
    """Two-sided Fisher exact test of the table [[a, b], [c, d]] (exact integers)."""
    r1, r2, k = a + b, c + d, a + c
    weights = {x: math.comb(r1, x) * math.comb(r2, k - x)
               for x in range(max(0, k - r2), min(k, r1) + 1)}
    return sum(w for w in weights.values() if w <= weights[a]) / math.comb(r1 + r2, k)


def fmt(r):
    return '%.4f [%.4f; %.4f]' % r


def cls_of(cpu):
    if 'AMD' in cpu:
        for c in ('7763', '9V74', '9V45'):
            if c in cpu:
                return c
    if '6975P-C' in cpu:
        return '6975P-C'
    return 'Intel' if 'intel' in cpu.lower() else cpu


def host_from_records(cpu, records):
    """One host, or None if the run is incomplete."""
    x = {}
    for r in records:
        x.setdefault((r['rec']['scenario'], r['v'], r['layout']), []).append(
            (r['round'], r['rec']))
    want = {(s, a, k) for s in S for a in ARMS for k in LAYOUTS}
    if set(x) != want or any(sorted(t[0] for t in v) != list(range(ROUNDS))
                             for v in x.values()):
        return None
    for s in S:
        seen = {(q['checksum'], q['ops'])
                for (sc, _, _), v in x.items() if sc == s for _, q in v}
        if len(seen) != 1:
            raise SystemExit('workload differs between arms: %s, %s' % (cpu, s))
    host = {'cpu': cpu,
            'min': {q: math.log(min(t[1]['ns_per_op'] for t in v)) for q, v in x.items()},
            'mean': {q: math.log(st.fmean(t[1]['ns_per_op'] for t in v)) for q, v in x.items()},
            'slow': {}, 'rss': {}, 'end': {}, 'cpu_ms': {}}
    for s in S:
        for a in ARMS:
            recs = [q for k in LAYOUTS for _, q in x[s, a, k]]
            ns = [q['ns_per_op'] for q in recs]
            limit = 1.12 * st.median(ns)
            host['slow'][s, a] = (sum(v > limit for v in ns), len(ns))
            host['rss'][s, a] = st.median(q['peak_rss'] for q in recs)
            host['end'][s, a] = st.median(q['end_rss'] for q in recs)
            host['cpu_ms'][s, a] = st.median(q['user_ms'] + q['kernel_ms'] for q in recs)
    return host


def load(roots):
    """Every attempt-1 p631b-time-* directory of every push."""
    hosts, excluded, ignored, identity, commits = {}, [], [], {}, set()
    for i, root in enumerate(roots, 1):
        for d in sorted(pathlib.Path(root).glob('p631b-time-*')):
            name = '%d:%s' % (i, d.name) if len(roots) > 1 else d.name
            if not re.search(r'-a1$', d.name):
                ignored.append(name)
                continue
            try:
                records = [json.loads(line)
                           for line in (d / 'raw.jsonl').read_text().splitlines()]
                host = host_from_records((d / 'class.txt').read_text().strip(), records)
            except (OSError, ValueError, KeyError):
                host = None
            if host is None:
                excluded.append(name)
                continue
            for f in ('tree.txt', 'rustc.txt'):
                identity.setdefault(f, set()).add((d / f).read_text().strip())
            commits.add((d / 'commit.txt').read_text().strip())
            if (d / 'status.txt').read_text().strip():
                raise SystemExit('dirty tree on ' + name)
            hosts[name] = host
    for f, values in identity.items():
        if len(values) != 1:
            raise SystemExit('hosts differ in ' + f)
    return hosts, excluded, ignored, sorted(commits)


def classes(hosts):
    out = {}
    for _, h in sorted(hosts.items()):
        out.setdefault(cls_of(h['cpu']), []).append(h)
    return dict(sorted(out.items()))


def pools(hosts):
    amd = [h for h in hosts.values() if 'AMD' in h['cpu']]
    intel = [h for h in hosts.values() if cls_of(h['cpu']) == 'Intel']
    return (('AMD pool', amd), ('Intel pool', intel))


def ratio(hs, s, a, b, measure='min'):
    m = measure
    return ci([h[m][s, a, k] - h[m][s, b, k] for h in hs for k in LAYOUTS])


def slow_rejections(hosts):
    """Rule 3: {arm: [reasons]}."""
    out = {}
    for arm in SEFER:
        for c, hs in classes(hosts).items():
            for s in ('wild', 'phase'):
                sa, na = (sum(h['slow'][s, arm][i] for h in hs) for i in (0, 1))
                sf, nf = (sum(h['slow'][s, 'fs'][i] for h in hs) for i in (0, 1))
                if sa / na - sf / nf > 0.05 and fisher(sa, na - sa, sf, nf - sf) < 0.01:
                    out.setdefault(arm, []).append(
                        '%s %s %d/%d vs %d/%d' % (c, s, sa, na, sf, nf))
    return out


def failing(hosts, arm):
    """Rule 4: cells with arm/mi above 1.10 by the mean; True marks 'slow mode' cells."""
    out = []
    for c, hs in classes(hosts).items():
        for s in S:
            hi = ratio(hs, s, arm, 'mi', 'mean')[2]
            if hi > 1.10:
                out.append((c, s, hi, ratio(hs, s, arm, 'mi')[2] <= 1.10))
    return out


def guard(hosts, arm):
    """Rule 5: the failed cells of arm against production."""
    why = []
    for name, pool in pools(hosts):
        for s in S if pool else ():
            if s not in TARGETS[arm]:
                hi = ratio(pool, s, arm, 'p')[2]
                if hi > 1.015:
                    why.append('%s %s upper %.4f' % (name, s, hi))
    return why


def memory(hosts, arm):
    """Rule 6: {(class, scenario): (worst ratio, worst delta in MiB)}."""
    out = {}
    for h in hosts.values():
        for s in S:
            r = h['rss'][s, arm] / h['rss'][s, 'mi']
            d = h['rss'][s, arm] - h['rss'][s, 'mi']
            if r > 1.10 and d > 64 * MIB:
                key = (cls_of(h['cpu']), s)
                old = out.get(key, (0, 0))
                out[key] = (max(old[0], r), max(old[1], d / MIB))
    return out


def blocked(hosts, arm, ref):
    why = []
    if guard(hosts, arm):
        why.append('guard')
    if arm in slow_rejections(hosts):
        why.append('slow mode')
    if set(memory(hosts, arm)) - set(memory(hosts, ref)):
        why.append('new memory violation')
    return ', '.join(why)


def verdict(hosts, arm, ref, take, close):
    if close:
        return 'CLOSE'
    if not take:
        return 'UNDECIDED'
    why = blocked(hosts, arm, ref)
    return 'NOT TAKEN: ' + why if why else 'TAKE'


def decide(hosts):
    """Rules 1, 2, 7 and 8: {key: verdict}."""
    cls = classes(hosts)
    short = ['%s=%d (need %d)' % (c, len(cls.get(c, ())), n)
             for c, n in REQUIRED if len(cls.get(c, ())) < n]
    if short:
        return {'decision': 'NO DECISION: hosts ' + ', '.join(short)}
    noisy = ['%s %s %.4f' % (name, s, ratio(pool, s, 'ctl', 'fs')[0])
             for name, pool in pools(hosts) if pool
             for s in S if not 0.99 <= ratio(pool, s, 'ctl', 'fs')[0] <= 1.01]
    if noisy:
        return {'decision': 'NO DECISION: ctl/fs out of [0.99, 1.01]: ' + ', '.join(noisy)}
    out = {'decision': 'OK'}
    amd, intel = (pool for _, pool in pools(hosts))
    milan, genoa, turin = cls['7763'], cls['9V74'], cls['9V45']

    def taken(r, limit):
        return r[0] <= limit and r[2] < 1

    rs = [ratio(turin, s, 'q', 'fs') for s in ('grow64', 'wild', 'phase')]
    out['q'] = verdict(hosts, 'q', 'fs', all(taken(r, 0.985) for r in rs),
                       any(r[0] > 0.995 for r in rs))

    r = ratio(turin, 'grow64', 'qr', 'q')
    drop = min(h['rss']['grow64', 'q'] - h['rss']['grow64', 'qr'] for h in turin)
    out['qr'] = verdict(hosts, 'qr', 'q', taken(r, 0.975) and drop >= 50 * MIB, r[0] > 0.985)

    a = ratio(amd, 'grow64', 'qm', 'q')
    w = ratio(genoa, 'wild', 'qm', 'q')
    out['qm'] = verdict(hosts, 'qm', 'q', taken(a, 0.990) or taken(w, 0.985),
                        a[0] > 0.995 and w[0] > 0.995)

    w = ratio(genoa, 'wild', 'qz', 'q')
    out['qz'] = verdict(hosts, 'qz', 'q', taken(w, 0.992), w[0] > 0.997)

    holds = (all(ratio(intel, s, 'q2', 'fs')[2] <= 1.015 for s in ('grow1k', 'regrow'))
             and all(ratio(turin, s, 'q2', 'q')[2] <= 1.01 for s in ('grow64', 'wild', 'phase')))
    why = blocked(hosts, 'q2', 'fs') if holds else ''
    out['q2'] = ('q2 replaces q' if holds and not why
                 else 'q stays: q2 ' + why if why else 'q stays')

    out['qc'] = ('CONSIDERED: qr is closed' if out['qr'] == 'CLOSE'
                 else 'NOT CONSIDERED: qr is not closed')
    out['all'] = ('IMPLEMENT the taken levers, then a new P627-type series'
                  if not failing(hosts, 'all') else 'FAILING CELLS')
    return out


def report(hosts, excluded=(), ignored=(), commits=()):
    cls = classes(hosts)
    groups = [(n, hs) for n, hs in pools(hosts) if hs]
    groups += list(cls.items())
    print('hosts:')
    for name, h in sorted(hosts.items()):
        print('  %s: %s' % (name, h['cpu']))
    print('commits:', ', '.join(commits) or '-')
    print('excluded (incomplete):', ', '.join(excluded) or 'none')
    print('ignored (not attempt 1):', ', '.join(ignored) or 'none')
    print('hosts per class:', ', '.join('%s=%d' % (c, len(hs)) for c, hs in cls.items()))
    print('6975P-C (its own class, not in the Intel pool): %d' % len(cls.get('6975P-C', ())))

    def table(a, b, measure='min'):
        print('--- %s/%s by the %s of five rounds' % (a, b, measure))
        for name, hs in groups:
            print('  %-10s' % name, ' | '.join(
                '%s %s' % (s, fmt(ratio(hs, s, a, b, measure))) for s in S))

    for a, b in (('ctl', 'fs'),) + COMPARE:
        table(a, b)
    print('=== rule 9: fs was chosen as the base after seeing stage 1')
    table('fs', 'p')
    table('q', 'p')
    print('--- arm/mi, mean of all rounds: ratio/upper (upper by the minimum)')
    for a in SEFER:
        for name, hs in groups:
            cells = []
            for s in S:
                r = ratio(hs, s, a, 'mi', 'mean')
                cells.append('%s %.3f/%.3f(%.3f)' % (s, r[0], r[2], ratio(hs, s, a, 'mi')[2]))
            print('  %-4s %-8s' % (a, name), ' '.join(cells))
    print('--- slow records (above 1.12 x median) in wild and phase')
    for a in SEFER:
        print('  %-4s' % a, ' | '.join(
            '%s %s %d/%d' % (c, s, sum(h['slow'][s, a][0] for h in hs),
                             sum(h['slow'][s, a][1] for h in hs))
            for c, hs in cls.items() for s in ('wild', 'phase')))
    print('--- memory violations (arm/mi RSS > 1.10 and delta > 64 MiB): worst per cell')
    for a in SEFER:
        cells = memory(hosts, a)
        print('  %-4s' % a, ', '.join('%s %s %.2f +%.0f MiB' % (c, s, r, d)
                                      for (c, s), (r, d) in sorted(cells.items())) or 'none')
    print('--- qm and q: median RSS at the end (MiB) and process CPU time (ms)')
    for c, hs in cls.items():
        for a in ('q', 'qm'):
            print('  %-8s %-3s' % (c, a), ' | '.join(
                '%s end %.1f cpu %.0f' % (s, st.median(h['end'][s, a] for h in hs) / MIB,
                                          st.median(h['cpu_ms'][s, a] for h in hs))
                for s in S))
    verdicts = decide(hosts)
    print('=== frozen rules')
    print('rules 1 and 2:', verdicts['decision'])
    if verdicts['decision'] != 'OK':
        return
    for arm, why in sorted(slow_rejections(hosts).items()):
        print('rule 3: %s REJECTED:' % arm, '; '.join(why))
    for arm in ('fs',) + tuple(TARGETS):
        cells = failing(hosts, arm)
        print('rule 4: %s above 1.10 against mi:' % arm, ', '.join(
            '%s %s %.3f%s' % (c, s, hi, ' (fails because of the slow mode)' if slow else '')
            for c, s, hi, slow in cells) or 'none')
    for arm, targets in TARGETS.items():
        why = guard(hosts, arm)
        print('rule 5: guard %s/p (targets %s):' % (arm, ' '.join(targets)),
              'ok' if not why else 'FAIL ' + '; '.join(why))
        print('  information, upper of %s/fs:' % arm, ' | '.join(
            '%s %s %.4f' % (name, s, ratio(pool, s, arm, 'fs')[2])
            for name, pool in pools(hosts) if pool for s in S if s not in targets))
    for key in ('q', 'qr', 'qm', 'qz', 'q2', 'qc'):
        print('rule 7: %s:' % key, verdicts[key])
    print('rule 8: all:', verdicts['all'])


# --- selftest -------------------------------------------------------------

CPUS = {'9V74': 'AMD EPYC 9V74 80-Core Processor', '9V45': 'AMD EPYC 9V45 96-Core Processor',
        '7763': 'AMD EPYC 7763 64-Core Processor', 'Intel': 'INTEL(R) XEON(R) PLATINUM 8573C',
        '6975P-C': 'INTEL(R) XEON(R) 6975P-C'}
DEFAULT_HOSTS = dict(REQUIRED)
CACHE = {}


def synth_records(factors=(), noise=(), slow=(), rss=()):
    """{(scenario, arm): value}; slow is the number of 1.3x records, at most 48 per host."""
    factors, noise, slow, rss = dict(factors), dict(noise), dict(slow), dict(rss)
    out = []
    for s in S:
        for a in ARMS:
            for k in LAYOUTS:
                for r in range(ROUNDS):
                    ns = 10 * factors.get((s, a), 1.0) * math.exp(
                        noise.get((s, a), 0) * (1 if k % 2 else -1))
                    if r * 12 + k - 1 < slow.get((s, a), 0):
                        ns *= 1.3
                    size = rss.get((s, a), 1024 * MIB)
                    out.append({'v': a, 'layout': k, 'round': r, 'rec': {
                        'scenario': s, 'ns_per_op': ns, 'peak_rss': size, 'end_rss': size,
                        'user_ms': 100, 'kernel_ms': 10, 'checksum': 1, 'ops': 1}})
    return out


def synth(changes=None, counts=None):
    """changes: {class or '*': synth_records keywords}; counts: {class: hosts}."""
    changes = changes or {}
    hosts = {}
    for c, n in (counts or DEFAULT_HOSTS).items():
        kw = {}
        for key in ('*', c):
            for field, value in changes.get(key, {}).items():
                kw.setdefault(field, {}).update(value)
        sig = repr(sorted((f, sorted(v.items())) for f, v in kw.items()))
        if sig not in CACHE:
            CACHE[sig] = host_from_records('', synth_records(**kw))
        for i in range(n):
            hosts['%s-%d' % (c, i)] = dict(CACHE[sig], cpu=CPUS[c])
    return hosts


def expect(key, want, changes=None, counts=None):
    got = decide(synth(changes, counts))[key]
    exact = want in ('TAKE', 'CLOSE', 'UNDECIDED', 'q stays')
    assert got == want if exact else got.startswith(want), \
        '%s: want %r, got %r (%r %r)' % (key, want, got, changes, counts)


def cells(arm, value, scenarios=('grow64',), field='factors'):
    return {field: {(s, arm): value for s in scenarios}}


def merge(*parts):
    out = {}
    for part in parts:
        for field, value in part.items():
            out.setdefault(field, {}).update(value)
    return out


def selftest_gates():
    assert abs(fisher(1, 9, 11, 3) - 0.0027594561) < 1e-9 and fisher(2, 2, 2, 2) == 1.0
    # rule 1
    expect('decision', 'OK')
    for c, n in (('9V74', 3), ('9V45', 3), ('7763', 2), ('Intel', 2)):
        expect('decision', 'NO DECISION: hosts %s=%d' % (c, n), counts=dict(DEFAULT_HOSTS, **{c: n}))
    expect('decision', 'NO DECISION: hosts Intel',
           counts=dict(DEFAULT_HOSTS, **{'Intel': 2, '6975P-C': 3}))
    # rule 2: by the minimum, so a slow record does not count
    for where, value in (('*', 1.02), ('Intel', 1.02), ('*', 0.98)):
        expect('decision', 'NO DECISION: ctl/fs', {where: cells('ctl', value, ('large',))})
    expect('decision', 'OK', {'*': cells('ctl', 1.005, ('large',))})
    expect('decision', 'OK', {'*': cells('ctl', 30, ('large',), 'slow')})
    # rule 3
    base = {'*': cells('fs', 2, ('wild',), 'slow')}
    assert not slow_rejections(synth(base))
    bad = {'*': merge(base['*'], cells('qm', 20, ('wild',), 'slow'))}
    assert list(slow_rejections(synth(bad))) == ['qm']
    assert list(slow_rejections(synth({'9V45': cells('qz', 6, ('phase',), 'slow')}))) == ['qz']
    other = {'*': cells('qm', 20, ('grow64',), 'slow')}
    assert not slow_rejections(synth(other))
    near = {'*': cells('qm', 3, ('wild',), 'slow')}
    assert not slow_rejections(synth(near)), 'share difference of 5 points or less'
    lone = dict(DEFAULT_HOSTS, **{'6975P-C': 1})
    weak = {'6975P-C': cells('qm', 4, ('wild',), 'slow')}
    assert not slow_rejections(synth(weak, lone)), 'p >= 0.01'
    # rule 4
    assert not failing(synth(), 'all')
    over = failing(synth({'9V45': cells('all', 1.11)}), 'all')
    assert [(c, s, slow) for c, s, _, slow in over] == [('9V45', 'grow64', False)]
    only_slow = failing(synth({'9V45': cells('all', 25, ('wild',), 'slow')}), 'all')
    assert [(c, s, slow) for c, s, _, slow in only_slow] == [('9V45', 'wild', True)]
    assert not failing(synth({'*': cells('all', 1.09)}), 'all')
    # rule 5
    for arm in TARGETS:
        assert not guard(synth(), arm)
        for where in ('*', 'Intel'):
            assert guard(synth({where: cells(arm, 1.02, ('large',))}), arm)
        assert not guard(synth({'*': cells(arm, 1.01, ('large',))}), arm)
        assert not guard(synth({'*': cells(arm, 1.05, TARGETS[arm])}), arm)
    against_p = {'*': merge(cells('p', 1.05, ('large',)), cells('qm', 1.02, ('large',)))}
    assert not guard(synth(against_p), 'qm'), 'the reference is production, not fs'
    # rule 6
    small = {(s, a): 500 * MIB for s in S for a in ARMS}
    big = {key: 2000 * MIB for key in small}
    for every, size, violates in ((small, 600, True), (small, 560, False),
                                  (big, 2100, False), (big, 2300, True)):
        world = synth({'*': {'rss': every | {('grow64', 'qm'): size * MIB}}})
        assert bool(memory(world, 'qm')) == violates, (size, memory(world, 'qm'))


def selftest_verdicts():
    three = ('grow64', 'wild', 'phase')
    # q/fs on 9V45
    expect('q', 'TAKE', {'9V45': cells('q', 0.98, three)})
    expect('q', 'CLOSE')
    expect('q', 'CLOSE', {'9V45': cells('q', 0.98, ('grow64', 'wild'))})
    expect('q', 'CLOSE', {'9V45': cells('q', 0.997, three)})
    expect('q', 'UNDECIDED', {'9V45': cells('q', 0.99, three)})
    wide = merge(cells('q', 0.984, three), cells('q', 0.2, three, 'noise'))
    expect('q', 'UNDECIDED', {'9V45': wide})
    expect('q', 'NOT TAKEN: guard', {'9V45': cells('q', 0.98, three),
                                      'Intel': cells('q', 1.05, ('large',))})
    expect('q', 'NOT TAKEN: slow mode', {'9V45': merge(cells('q', 0.98, three),
                                                        cells('q', 20, ('wild',), 'slow'))})
    # qr/q: grow64 on 9V45 and the RSS drop
    less = cells('qr', 964 * MIB, field='rss')
    expect('qr', 'TAKE', {'9V45': merge(cells('qr', 0.97), less)})
    expect('qr', 'UNDECIDED', {'9V45': merge(cells('qr', 0.98), less)})
    expect('qr', 'UNDECIDED', {'9V45': merge(cells('qr', 0.97),
                                             cells('qr', 984 * MIB, field='rss'))})
    expect('qr', 'CLOSE', {'9V45': merge(cells('qr', 0.99), less)})
    expect('qr', 'CLOSE')
    # qm/q: either target
    expect('qm', 'TAKE', {'*': cells('qm', 0.988)})
    expect('qm', 'TAKE', {'9V74': cells('qm', 0.984, ('wild',))})
    expect('qm', 'CLOSE')
    expect('qm', 'CLOSE', {'*': cells('qm', 0.997, ('grow64', 'wild'))})
    expect('qm', 'UNDECIDED', {'*': cells('qm', 0.993)})
    expect('qm', 'UNDECIDED', {'9V74': cells('qm', 0.99, ('wild',))})
    more = {(s, a): 500 * MIB for s in S for a in ARMS}
    expect('qm', 'NOT TAKEN: new memory', {'*': merge(
        cells('qm', 0.98), {'rss': more | {('grow64', 'qm'): 700 * MIB}})})
    expect('qm', 'TAKE', {'*': merge(cells('qm', 0.98), {'rss': more | {
        ('grow64', 'qm'): 700 * MIB, ('grow64', 'q'): 700 * MIB}})})
    # qz/q: wild on 9V74
    expect('qz', 'TAKE', {'9V74': cells('qz', 0.99, ('wild',))})
    expect('qz', 'UNDECIDED', {'9V74': cells('qz', 0.995, ('wild',))})
    expect('qz', 'CLOSE', {'9V74': cells('qz', 0.998, ('wild',))})
    expect('qz', 'CLOSE', {'9V45': cells('qz', 0.9, ('wild',))})
    # q2
    expect('q2', 'q2 replaces q')
    expect('q2', 'q stays', {'Intel': cells('q2', 1.02, ('grow1k',))})
    expect('q2', 'q stays', {'Intel': cells('q2', 1.02, ('regrow',))})
    expect('q2', 'q stays', {'9V45': cells('q2', 1.012, ('phase',))})
    expect('q2', 'q stays: q2 guard', {'Intel': cells('q2', 1.02, ('large',))})
    expect('q2', 'q2 replaces q', {'9V74': cells('q2', 1.012, ('phase',))})
    # qc and all
    expect('qc', 'CONSIDERED')
    expect('qc', 'NOT CONSIDERED', {'9V45': merge(cells('qr', 0.97), less)})
    expect('all', 'IMPLEMENT', {'*': cells('all', 1.09)})
    expect('all', 'FAILING', {'7763': cells('all', 1.11, ('regrow',))})


def selftest_load():
    records = synth_records()

    def write(root, name, body, tree='t'):
        d = pathlib.Path(root) / name
        d.mkdir()
        (d / 'raw.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in body))
        for f, text in (('class.txt', CPUS['7763']), ('commit.txt', 'c'), ('tree.txt', tree),
                        ('rustc.txt', 'r'), ('status.txt', '')):
            (d / f).write_text(text)

    with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
        write(one, 'p631b-time-1-a1', records)
        write(one, 'p631b-time-2-a1', records[:-1])
        write(one, 'p631b-time-3-a2', records)
        write(two, 'p631b-time-1-a1', records)
        hosts, excluded, ignored, _ = load([one, two])
        assert sorted(hosts) == ['1:p631b-time-1-a1', '2:p631b-time-1-a1']
        assert excluded == ['1:p631b-time-2-a1'] and ignored == ['1:p631b-time-3-a2']
        write(two, 'p631b-time-2-a1', records, tree='other')
        try:
            load([one, two])
        except SystemExit:
            pass
        else:
            raise AssertionError('two trees were pooled')
    records[0]['rec']['checksum'] = 2
    try:
        host_from_records('x', records)
    except SystemExit:
        return
    raise AssertionError('a differing checksum passed')


def main():
    if sys.argv[1:] == ['--selftest']:
        selftest_gates()
        selftest_verdicts()
        selftest_load()
        with tempfile.TemporaryFile('w') as sink, contextlib.redirect_stdout(sink):
            report(synth())
        print('selftest ok')
        return
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    hosts, excluded, ignored, commits = load(sys.argv[1:])
    if not hosts:
        raise SystemExit('no complete attempt-1 host under ' + ' '.join(sys.argv[1:]))
    report(hosts, excluded, ignored, commits)


if __name__ == '__main__':
    main()
