"""P631: apply the frozen rules of .github/workflows/p631-levers2.yml to the time artifacts.

python -B -I -X utf8 docs/perf/p631/p631_an.py <dir holding the p631-time-* directories>
python -B -I -X utf8 docs/perf/p631/p631_an.py --selftest
"""
import json
import math
import pathlib
import statistics as st
import sys
import tempfile

S = ('wild', 'growmix', 'phase', 'regrow', 'grow64', 'grow1k', 'large')
ARMS = ('p', 'pn', 'f', 'ctl', 'fs', 'fsq', 'fsx', 'fsqn', 'mi')
CLASSES = ('7763', '9V74', '9V45')
LAYOUTS = tuple(range(1, 13))
MIB = 1 << 20
# lever arm, reference arm, target scenarios
LEVERS = (('pn', 'p', ('grow64',)), ('fs', 'f', ('grow64',)),
          ('fsq', 'fs', ('wild', 'phase')), ('fsx', 'fs', ('wild', 'phase')))


def ci(logs):
    """Geometric mean and 95 % interval, as docs/perf/p630/frozen/an2.py."""
    n = len(logs)
    t = 2.201 if n == 12 else 1.96 + 2.4 / (n - 1)
    m = st.mean(logs)
    h = t * st.stdev(logs) / math.sqrt(n)
    return math.exp(m), math.exp(m - h), math.exp(m + h)


def fmt(r):
    return '%.4f [%.4f; %.4f]' % r


def host_from_records(cpu, records):
    """One host, or None if the run is incomplete."""
    x = {}
    for r in records:
        q = r['rec']
        x.setdefault((q['scenario'], r['v'], r['layout']), []).append(
            (r['round'], q['ns_per_op'], q['peak_rss'], q['checksum'], q['ops']))
    want = {(s, a, k) for s in S for a in ARMS for k in LAYOUTS}
    if set(x) != want or any(sorted(t[0] for t in v) != [0, 1, 2] for v in x.values()):
        return None
    for s in S:
        if len({t[3:] for (sc, _, _), v in x.items() if sc == s for t in v}) != 1:
            raise SystemExit('workload differs between arms: %s, %s' % (cpu, s))
    return {
        'cpu': cpu,
        'ns': {q: math.log(st.median(t[1] for t in v)) for q, v in x.items()},
        'rss': {(s, a): st.median(t[2] for k in LAYOUTS for t in x[s, a, k])
                for s in S for a in ARMS},
    }


def load(root):
    """Read every p631-time-* directory; returns (hosts, excluded names)."""
    hosts, excluded, identity = {}, [], {}
    for d in sorted(pathlib.Path(root).glob('p631-time-*-a1')):
        try:
            text = (d / 'raw.jsonl').read_text()
            records = [json.loads(line) for line in text.splitlines()]
            cpu = (d / 'class.txt').read_text().strip()
            host = host_from_records(cpu, records)
        except (OSError, ValueError, KeyError):
            host = None
        if host is None:
            excluded.append(d.name)
            continue
        for name in ('commit.txt', 'tree.txt', 'rustc.txt'):
            identity.setdefault(name, set()).add((d / name).read_text().strip())
        if (d / 'status.txt').read_text().strip():
            raise SystemExit('dirty tree on ' + d.name)
        hosts[d.name] = host
    for name, values in identity.items():
        if len(values) != 1:
            raise SystemExit('hosts differ in ' + name)
    return hosts, excluded


def pools(hosts):
    amd = [h for h in hosts.values() if 'AMD' in h['cpu']]
    intel = [h for h in hosts.values() if 'intel' in h['cpu'].lower()]
    cls = {c: [h for h in amd if c in h['cpu']] for c in CLASSES}
    return amd, intel, cls


def ratio(hs, s, a, b):
    return ci([h['ns'][s, a, k] - h['ns'][s, b, k] for h in hs for k in LAYOUTS])


def guard(hosts, a, b, targets):
    """Rule 2: the list of failed conditions of lever a against b."""
    amd, intel, _ = pools(hosts)
    others = [s for s in S if s not in targets]
    why = []
    for name, pool in (('AMD', amd), ('Intel', intel)):
        for s in others if pool else ():
            hi = ratio(pool, s, a, b)[2]
            if hi > 1.015:
                why.append('%s %s upper %.4f' % (name, s, hi))
    for host, h in sorted(hosts.items()):
        for s in others:
            r = h['rss'][s, a] / h['rss'][s, b]
            if r > 1.005:
                why.append('rss %s@%s %.4f' % (s, host, r))
    return why


def decide(hosts):
    """Rules 1 and 3 to 6: {rule key: verdict}."""
    amd, intel, cls = pools(hosts)
    missing = [c for c in CLASSES if not cls[c]]
    if missing:
        return {'decision': 'NO DECISION: no host of class ' + ', '.join(missing)}
    noisy = ['%s %s %.4f' % (name, s, ratio(pool, s, 'ctl', 'f')[0])
             for name, pool in (('AMD', amd), ('Intel', intel)) if pool
             for s in S if not 0.99 <= ratio(pool, s, 'ctl', 'f')[0] <= 1.01]
    if noisy:
        return {'decision': 'NO DECISION: ctl/f out of [0.99, 1.01]: ' + ', '.join(noisy)}
    out = {'decision': 'OK'}
    ok = {a: not guard(hosts, a, b, t) for a, b, t in LEVERS}

    point, _, hi = ratio(amd, 'grow64', 'fs', 'f')
    if point > 0.995:
        out['fs'] = 'CLOSE'
    elif point <= 0.990 and hi < 1:
        out['fs'] = 'TAKE' if ok['fs'] else 'NOT TAKEN: guard fails'
    else:
        out['fs'] = 'UNDECIDED'

    targets = ('wild', 'phase')
    take = (all(ratio(cls['9V45'], s, 'fsq', 'fs')[0] <= 0.985 for s in targets)
            and all(ratio(cls[c], s, 'fsq', 'fs')[2] <= 1.015
                    for c in ('7763', '9V74') for s in targets))
    by_cpu = all(ratio(cls['9V45'], s, 'fsx', 'fs')[0] <= 0.975 for s in targets)
    if take and ok['fsq']:
        out['q'] = 'TAKE fsq'
    elif by_cpu and ok['fsx']:
        out['q'] = 'choose the prefetch by CPU'
    elif by_cpu:
        out['q'] = 'NOT TAKEN: by-CPU condition met, fsx guard fails'
    else:
        out['q'] = 'NOT TAKEN: guard fails' if take else 'NOT TAKEN'

    point, _, hi = ratio(amd, 'grow64', 'pn', 'p')
    drop = min(h['rss']['grow64', 'p'] - h['rss']['grow64', 'pn'] for h in amd)
    if point > 0.990:
        out['pn'] = 'CLOSE'
    elif point <= 0.980 and hi < 0.99 and drop >= 50 * MIB:
        out['pn'] = 'DESIGN the real change' if ok['pn'] else 'NOT TAKEN: guard fails'
    else:
        out['pn'] = 'UNDECIDED'

    top = {c: ratio(cls[c], 'grow64', 'fsqn', 'mi')[2] for c in CLASSES}
    if all(v <= 1.10 for v in top.values()):
        out['fsqn'] = 'IMPLEMENT BOTH'
    elif top['7763'] <= 1.10 and top['9V74'] <= 1.10 and top['9V45'] <= 1.12:
        out['fsqn'] = 'ADD MORE ARMS'
    else:
        out['fsqn'] = 'BACK TO THE OWNER'
    return out


def report(hosts, excluded):
    amd, intel, cls = pools(hosts)
    models = sorted({h['cpu'] for h in hosts.values()})
    groups = [('AMD pool', amd), ('Intel pool', intel)]
    groups += [(m, [h for h in hosts.values() if h['cpu'] == m]) for m in models]
    groups = [(n, hs) for n, hs in groups if hs]
    print('hosts:')
    for name, h in sorted(hosts.items()):
        print('  %s: %s' % (name, h['cpu']))
    print('excluded (incomplete):', ', '.join(excluded) or 'none')
    print('hosts per class:', ', '.join('%s=%d' % (c, len(cls[c])) for c in CLASSES),
          '| AMD=%d Intel=%d' % (len(amd), len(intel)))
    if not intel:
        print('NOTE: no Intel host; the Intel half of rules 1 and 2 is not checked')
    for a, b in [('ctl', 'f')] + [(a, b) for a, b, _ in LEVERS] + [('fsqn', 'fsq')]:
        print('--- %s/%s' % (a, b))
        for name, hs in groups:
            print('  %-40s' % name,
                  ' | '.join('%s %s' % (s, fmt(ratio(hs, s, a, b))) for s in S))
    print('--- median peak RSS per host, MiB (grow64 p, pn) and worst lever/reference ratio')
    for name, h in sorted(hosts.items()):
        worst = ' '.join('%s/%s %.4f' % (a, b, max(h['rss'][s, a] / h['rss'][s, b]
                                                   for s in S if s not in t))
                         for a, b, t in LEVERS)
        print('  %s grow64 p %.1f pn %.1f | %s' % (
            name, h['rss']['grow64', 'p'] / MIB, h['rss']['grow64', 'pn'] / MIB, worst))
    print('--- every arm against mi: ratio/upper bound')
    for a in ARMS[:-1]:
        for name, hs in groups:
            cells = (ratio(hs, s, a, 'mi') for s in S)
            print('  %-4s %-40s' % (a, name),
                  ' '.join('%s %.3f/%.3f' % (s, r[0], r[2]) for s, r in zip(S, cells)))
    verdicts = decide(hosts)
    print('=== frozen rules')
    print('rule 1:', verdicts['decision'])
    if verdicts['decision'] != 'OK':
        return
    for a, b, t in LEVERS:
        why = guard(hosts, a, b, t)
        print('rule 2: guard %s/%s:' % (a, b), 'ok' if not why else 'FAIL ' + '; '.join(why))
    print('rule 3 (fs/f):', verdicts['fs'])
    print('rule 4 (fsq/fs, fsx/fs):', verdicts['q'])
    print('rule 5 (pn/p):', verdicts['pn'])
    print('rule 6 (fsqn/mi grow64):', verdicts['fsqn'],
          '| upper bounds', ', '.join('%s %.4f' % (c, ratio(cls[c], 'grow64', 'fsqn', 'mi')[2])
                                      for c in CLASSES))
    print('rule 7: candidates only; the verdict comes from a new P627-type series')


# --- selftest -------------------------------------------------------------

CPUS = {'h7763': 'AMD EPYC 7763 64-Core Processor', 'h9V74': 'AMD EPYC 9V74 80-Core Processor',
        'h9V45': 'AMD EPYC 9V45 96-Core Processor', 'intel': 'INTEL(R) XEON(R) PLATINUM 8573C'}


def synth_records(factors=(), noise=(), rss=()):
    """factors/noise/rss: {(scenario, arm): value}; defaults 1.0, 0, 1 GiB."""
    factors, noise, rss = dict(factors), dict(noise), dict(rss)
    out = []
    for s in S:
        for a in ARMS:
            for k in LAYOUTS:
                for r in range(3):
                    ns = 10 * factors.get((s, a), 1.0) * math.exp(
                        noise.get((s, a), 0) * (1 if k % 2 else -1))
                    out.append({'v': a, 'layout': k, 'round': r, 'rec': {
                        'scenario': s, 'ns_per_op': ns, 'peak_rss': rss.get((s, a), 1024 * MIB),
                        'checksum': 1, 'ops': 1}})
    return out


def synth(changes=None):
    """Four hosts; changes: {host name: synth_records keywords}; '*' is every host."""
    changes = changes or {}
    hosts = {}
    for name, cpu in CPUS.items():
        kw = {}
        for key in ('*', name):
            for field, value in changes.get(key, {}).items():
                kw.setdefault(field, {}).update(value)
        hosts[name] = host_from_records(cpu, synth_records(**kw))
    return hosts


def expect(rule, want, changes=None, drop=()):
    hosts = synth(changes)
    for name in drop:
        del hosts[name]
    got = decide(hosts)[rule]
    assert got == want if want == 'NOT TAKEN' else got.startswith(want), '%s: want %r, got %r (%r %r)' % (rule, want, got, changes, drop)


def expect_guard(a, b, targets, passes, changes=None):
    why = guard(synth(changes), a, b, targets)
    assert (not why) == passes, 'guard %s/%s: %r (%r)' % (a, b, why, changes)


def every(arm, value, scenarios=('grow64',), field='factors'):
    return {field: {(s, arm): value for s in scenarios}}


def selftest_rules():
    wp = ('wild', 'phase')
    # rule 1
    expect('decision', 'OK')
    expect('decision', 'NO DECISION: no host of class 9V45', drop=('h9V45',))
    expect('decision', 'OK', drop=('intel',))
    for where in ('*', 'intel'):
        expect('decision', 'NO DECISION: ctl/f', {where: every('ctl', 1.02, ('large',))})
    expect('decision', 'NO DECISION: ctl/f', {'*': every('ctl', 0.98, ('large',))})
    expect('decision', 'OK', {'*': every('ctl', 1.005, ('large',))})
    # rule 2
    for a, b, t in LEVERS:
        expect_guard(a, b, t, True)
    fs = ('fs', 'f', ('grow64',))
    expect_guard(*fs, True, {'*': every('fs', 1.05)})
    expect_guard(*fs, True, {'*': every('fs', 1.01, ('large',))})
    for where in ('*', 'intel'):
        expect_guard(*fs, False, {where: every('fs', 1.02, ('large',))})
    expect_guard(*fs, False, {'h9V74': every('fs', 1030 * MIB, ('large',), 'rss')})
    expect_guard(*fs, True, {'h9V74': every('fs', 1027 * MIB, ('large',), 'rss')})
    # rule 3
    expect('fs', 'TAKE', {'*': every('fs', 0.98)})
    expect('fs', 'CLOSE')
    expect('fs', 'CLOSE', {'*': every('fs', 0.997)})
    expect('fs', 'UNDECIDED', {'*': every('fs', 0.993)})
    expect('fs', 'UNDECIDED', {'*': dict(every('fs', 0.989), **every('fs', 0.1, field='noise'))})
    bad = {'factors': {('grow64', 'fs'): 0.98, ('large', 'fs'): 1.05}}
    expect('fs', 'NOT TAKEN: guard', {'*': bad})
    # rule 4
    good = {'h9V45': every('fsq', 0.97, wp)}
    expect('q', 'TAKE fsq', good)
    expect('q', 'NOT TAKEN', {'h9V45': every('fsq', 0.97, ('wild',))})
    expect('q', 'NOT TAKEN', {'h9V45': every('fsq', 0.99, wp)})
    expect('q', 'NOT TAKEN', dict(good, h7763=every('fsq', 1.02, ('wild',))))
    expect('q', 'NOT TAKEN: guard', dict(good, intel=every('fsq', 1.05, ('grow64',))))
    expect('q', 'choose the prefetch by CPU', {'h9V45': every('fsx', 0.97, wp)})
    expect('q', 'NOT TAKEN', {'h9V45': every('fsx', 0.97, ('wild',))})
    expect('q', 'NOT TAKEN', {'h9V45': every('fsx', 0.98, wp)})
    expect('q', 'NOT TAKEN: by-CPU', {'h9V45': every('fsx', 0.97, wp),
                                      'intel': every('fsx', 1.05, ('large',))})
    # rule 5
    smaller = every('pn', 964 * MIB, field='rss')
    expect('pn', 'DESIGN', {'*': dict(every('pn', 0.97), **smaller)})
    expect('pn', 'CLOSE', {'*': smaller})
    expect('pn', 'CLOSE', {'*': dict(every('pn', 0.993), **smaller)})
    expect('pn', 'UNDECIDED', {'*': dict(every('pn', 0.985), **smaller)})
    expect('pn', 'UNDECIDED', {'*': dict(every('pn', 0.97), **every('pn', 984 * MIB, field='rss'))})
    wide = dict(every('pn', 0.978), **every('pn', 0.1, field='noise'), **smaller)
    expect('pn', 'UNDECIDED', {'*': wide})
    expect('pn', 'NOT TAKEN: guard',
           {'*': {'factors': {('grow64', 'pn'): 0.97, ('large', 'pn'): 1.05},
                  'rss': smaller['rss']}})
    # rule 6
    expect('fsqn', 'IMPLEMENT BOTH', {'*': every('fsqn', 1.09)})
    expect('fsqn', 'ADD MORE ARMS', {'h9V45': every('fsqn', 1.11)})
    expect('fsqn', 'BACK TO THE OWNER', {'h9V45': every('fsqn', 1.13)})
    expect('fsqn', 'BACK TO THE OWNER', {'h7763': every('fsqn', 1.11)})


def selftest_load():
    with tempfile.TemporaryDirectory() as tmp:
        records = synth_records()
        for name, body in (('p631-time-1-a1', records), ('p631-time-2-a1', records[:-1])):
            d = pathlib.Path(tmp) / name
            d.mkdir()
            (d / 'raw.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in body))
            for f, text in (('class.txt', CPUS['h7763']), ('commit.txt', 'c'), ('tree.txt', 't'),
                            ('rustc.txt', 'r'), ('status.txt', '')):
                (d / f).write_text(text)
        hosts, excluded = load(tmp)
        assert list(hosts) == ['p631-time-1-a1'] and excluded == ['p631-time-2-a1']
    records[0]['rec']['checksum'] = 2
    try:
        host_from_records('x', records)
    except SystemExit:
        return
    raise AssertionError('a differing checksum passed')


def main():
    if sys.argv[1:] == ['--selftest']:
        selftest_rules()
        selftest_load()
        print('selftest ok')
        return
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    hosts, excluded = load(sys.argv[1])
    if not hosts:
        raise SystemExit('no complete host under ' + sys.argv[1])
    report(hosts, excluded)


if __name__ == '__main__':
    main()
