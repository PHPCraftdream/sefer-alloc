#!/usr/bin/env python3
"""Selftest of p638_tools.py: one case per rule that fails when the rule is
broken. Every job here is SYNTHETIC (not measured data) and lives in a temporary
directory. Run as `p638_tools.py selftest`.
"""
import json
import pathlib
import tempfile

NS = {'prod': 1.02, 'fast': 0.98, 'mi': 1.0}            # ns/op multipliers
RSS = {'prod': 100, 'fast': 100, 'mi': 100}             # peak, MiB
END = {'prod': 300, 'prod_control': 300, 'fast': 1000, 'mi': 500}   # MiB
SHA, OTHER_SHA = '6' * 40, '5' * 40


def expect(exc, fn, needle=''):
    try:
        fn()
    except exc as e:
        assert needle in str(e), (needle, str(e))
        return
    raise AssertionError('expected %s %r' % (exc.__name__, needle))


def put(d, name, text):
    (d / name).write_text(text, encoding='utf-8', newline='\n')


def record(P, arm, scenario, rd, pos, ns, control, rss, end):
    name = 'prod' if arm == 'prod_control' else arm
    factor = ns.get(name, NS[name]) * (control if arm == 'prod_control' else 1.0)
    # the first block of each phase round is slow for fast
    if arm == 'fast' and scenario == 'phase' and pos <= 4:
        factor *= 2.0
    return {'scenario': scenario, 'arm': arm, 'seed': 1, 'scale': 1,
            'ops': P.T.OPS[scenario], 'checksum': P.T.CHECKSUMS[scenario],
            'ns_per_op': 100.0 * factor, 'smaps_errors': 0,
            'end_rss': end.get(arm, END[arm]) * P.T.MIB,
            'peak_rss': rss.get(name, RSS[name]) * P.T.MIB,
            'user_ms': 100, 'kernel_ms': 20, 'binary_mode': 'feature_off',
            'compact_prefix': dict(P.T.COMPACT_EXPECTED)}


def diag(P, scenario, share):
    return {'scenario': scenario, 'arm': 'sefer_default',
            'ops': P.T.OPS[scenario], 'checksum': P.T.CHECKSUMS[scenario],
            'config_conflicts': 0,
            'p637': {'on': True, 'pool_limit_segments': 256,
                     'pool_share_bytes': share, 'large_share_bytes': 0,
                     'large_held_bytes': 0, 'budget_bytes': P.BUDGET,
                     'budget_used_bytes': share}}


def synthetic(P, d, cls=None, ns=None, rss=None, end=None, control=1.0, run=1,
              attempt=1, note='', commit=SHA, rustc='rustc (synthetic)\n'):
    """A collected job directory."""
    d.mkdir(parents=True)
    put(d, 'order.txt', '\n'.join(P.T.order_lines()) + '\n')
    lines = []
    for s, r, p, a in P.T.expected_grid():
        rec = record(P, a, s, r, p, ns or {}, control, rss or {}, end or {})
        rec.update(round=r, position=p, binary=P.binary_label(a, r))
        lines.append(json.dumps(rec, separators=(',', ':')))
    put(d, 'raw.jsonl', '\n'.join(lines) + '\n')
    put(d, 'features.txt', 'production\n')
    put(d, 'features_b.txt', 'production-fast\n')
    put(d, 'cargo-production-line.txt', 'production = ["compact-segment-prefix"]\n')
    put(d, 'cargo-fast-lines.txt',
        'small-lane-batch = ["free-lane-own-bank"]\n'
        'peak-retention = ["large-cache-adaptive"]\n'
        'production-fast = ["production", "small-lane-batch", "peak-retention"]\n')
    put(d, 'commit.txt', commit + '\n')
    put(d, 'tree.txt', '7' * 40 + '\n')
    put(d, 'cargo-lock.sha256', 'a' * 64 + '  Cargo.lock\n')
    put(d, 'machine.txt', 'cpu_model: %s\nrun_id: %d\nrun_attempt: %d\n'
        'dispatch_note: %s\nsynthetic: NOT measured data\n'
        % (cls or P.STOP_CLASSES[0], run, attempt, note))
    put(d, 'rustc.txt', rustc)
    put(d, 'layouts.txt', ''.join(
        '%s %d %064x %d\n' % (b, i, i + 100 * k, 0 if b == 'A' else 2)
        for k, b in enumerate('AB') for i in range(1, 13)))
    put(d, 'exec.txt', 'B 2 1000\n')
    put(d, 'activation.jsonl', ''.join(
        json.dumps(diag(P, s, share)) + '\n'
        for s, share in (('grow64', 32 * P.T.MIB), ('wild', 0))))
    return d


def check_order(P):
    grid = P.T.expected_grid()
    assert len(grid) == 2688 == len(P.T.order_lines())
    n = len(P.ARMS)
    for r in range(1, P.ROUNDS + 1):
        o = P.T.order_for_round(r)
        assert len(o) == 32
        assert all(sorted(o[i:i + n]) == sorted(P.ARMS) for i in range(0, 32, n))
        assert len({sum(i for i, x in enumerate(o) if x == a)
                    for a in P.ARMS}) == 1, 'linear drift does not cancel'
        for a in P.ARMS:
            for p in range(n):
                assert sum(x == a for x in o[p::n]) == 2, (r, a, p)


def check_job(P, td):
    j = P.load_job(synthetic(P, td / 'ok', ns={'prod': 1.2, 'fast': 1.08},
                             rss={'fast': 110}))
    for s in P.SCENARIOS:
        x = j['direct'][s]
        if s != 'phase':
            assert abs(j['results']['fast'][s]['time']['gm'] - 1.08) < 1e-9
            assert abs(x['ratio']['fast', 'prod'][0] - 0.9) < 1e-9
            assert x['slow']['fast'] == (0, 96), x['slow']
        assert abs(j['results']['prod'][s]['time']['gm'] - 1.2) < 1e-9
        assert abs(j['results']['fast'][s]['memory']['ratio'] - 1.1) < 1e-9
        assert x['cpu']['mi'] == 120 and x['end']['fast'] == 1000 * P.T.MIB
    slow = j['direct']['phase']['slow']
    assert slow['fast'][0] == 12 and slow['prod'][0] == 0, slow
    assert 'REACHED' in P.slow_row('x', [j['direct']], 'phase')
    assert 'not reached' in P.slow_row('x', [j['direct']], 'wild')
    assert P.pooled([j['direct']] * 3, 'wild', ('prod', 'mi'))[1] == 3

    def edit(name, old, new):
        def mutate(d):
            text = (d / name).read_text(encoding='utf-8')
            assert old in text, (name, old)
            put(d, name, text.replace(old, new, 1))
        return mutate

    def drop_line(name):
        def mutate(d):
            put(d, name, ''.join((d / name).read_text(encoding='utf-8')
                                 .splitlines(True)[1:]))
        return mutate

    def swap_order(d):
        lines = (d / 'order.txt').read_text(encoding='utf-8').splitlines(True)
        put(d, 'order.txt', ''.join(lines[1:2] + lines[:1] + lines[2:]))

    for i, (mutate, exc, needle) in enumerate((
            (swap_order, P.Invalid, 'expected order'),
            (drop_line('raw.jsonl'), P.Invalid, 'mismatch'),
            (edit('raw.jsonl', '"binary":"A1"', '"binary":"B1"'),
             P.Void, 'ran binary'),
            (edit('raw.jsonl', 'feature_off', 'feature_on'), P.Void, 'ran in binary'),
            (edit('layouts.txt', '%064x 0' % 3, '%064x 1' % 3), P.Void, 'A3 holds 1'),
            (edit('layouts.txt', '%064x 2' % 104, '%064x 0' % 104),
             P.Void, 'B4 holds 0'),
            (edit('layouts.txt', '%064x' % 101, '%064x' % 1), P.Void, 'same binary'),
            (edit('layouts.txt', 'B 12 %064x 2\n' % 112, ''), P.Invalid, '24-row'),
            (edit('exec.txt', 'B 2 1000', 'B 0 0'), P.Void, 'did not run'),
            (edit('activation.jsonl', '"on": true', '"on": false'),
             P.Void, 'not active in grow64'),
            (edit('activation.jsonl', '"pool_share_bytes": 33554432',
                  '"pool_share_bytes": 0'), P.Void, 'no pool share'),
            (edit('activation.jsonl', '"pool_limit_segments": 256',
                  '"pool_limit_segments": 64'), P.Void, 'not active'),
            (edit('activation.jsonl', '"config_conflicts": 0',
                  '"config_conflicts": 1'), P.Void, 'diagnostic record'),
            (drop_line('activation.jsonl'), P.Invalid, 'scenarios'),
            (edit('features_b.txt', 'production-fast', 'production'),
             P.Void, 'build B features'),
            (edit('cargo-fast-lines.txt', ', "peak-retention"]', ']'),
             P.Void, 'production-fast is not'),
            (edit('cargo-production-line.txt', 'prefix"]',
                  'prefix", "peak-retention"]'), P.Void, 'candidate feature'))):
        d = synthetic(P, td / ('bad%d' % i))
        mutate(d)
        expect(exc, lambda: P.load_job(d), needle)
    # end RSS bound: 1.5 x passes, below it voids
    P.load_job(synthetic(P, td / 'edge', end={'fast': 450}))
    expect(P.Void, lambda: P.load_job(synthetic(P, td / 'low', end={'fast': 449})),
           'end RSS')


def check_collect(P, td):
    d = synthetic(P, td / 'col')
    want = [json.loads(x) for x in (d / 'raw.jsonl').read_text().splitlines()]
    (d / 'raw.jsonl').unlink()
    for (s, r, p, a), rec in zip(P.T.expected_grid(), want):
        base = P.T.TIMING_NAME % (s, r, p, a)
        judge = dict(rec, arm=P.JUDGE_ARM[a], faults=1, p637=None)
        judge['compact_prefix'] = dict(rec['compact_prefix'], extra='x' * 200)
        for key in ('round', 'position', 'binary'):
            del judge[key]
        put(d, base + '.stdout', json.dumps(judge) + '\n')
        put(d, base + '.status', '0\n')
        put(d, base + '.bin', rec['binary'] + '\n')
    assert P.collect_dir(d) == 2688
    got = [json.loads(x) for x in (d / 'raw.jsonl').read_text().splitlines()]
    assert got == want, 'collect changed or kept the wrong fields'
    P.load_job(d)
    first = {a: P.T.TIMING_NAME % next((s, r, p, x) for s, r, p, x
                                       in P.T.expected_grid() if x == a)
             for a in P.ARMS}
    put(d, first['fast'] + '.bin', 'A1\n')
    expect(P.Void, lambda: P.collect_dir(d), "ran binary 'A1'")
    put(d, first['fast'] + '.bin', 'B1\n')
    path = d / (first['prod'] + '.stdout')
    text = path.read_text()
    put(d, path.name, text.replace('"arm": "sefer_default"', '"arm": "sefer"'))
    expect(P.Invalid, lambda: P.collect_dir(d), 'scenario/arm mismatch')
    path.unlink()
    expect(P.Invalid, lambda: P.collect_dir(d), 'missing launch')
    put(d, path.name, text)
    lines = (d / 'order.txt').read_text().splitlines(True)
    put(d, 'order.txt', ''.join(lines[1:] + lines[:1]))
    expect(P.Invalid, lambda: P.collect_dir(d), 'order.txt')


def row(run, sha=SHA, status='completed', title='p638 '):
    return '%d\t%s\t%s\t%s\n' % (run, sha, status, title)


def check_package(P, td):
    art, tasks = td / 'art', []
    specs = [dict(ns={'fast': 1.2})] * 3 + [
        dict()] + [dict(cls=P.STOP_CLASSES[1], control=1.2)] * 3 + [
        dict(attempt=2), dict(note='trial tooling'), dict(commit=OTHER_SHA),
        dict(rustc='rustc (another)\n'), dict()]
    for run, kw in enumerate(specs, 1):
        d = synthetic(P, art / ('j%d' % run), run=run, **kw)
        tasks.append({'task_id': 'j%d' % run, 'dir': d.name, 'run_id': run,
                      'run_attempt': kw.get('attempt', 1), 'job': 'p638-slot',
                      'artifact_name': d.name})
    put(art / 'j12', 'exec.txt', 'B 0 0\n')
    put(td, 'tasks.json', json.dumps(tasks))
    results = td / 'results'
    P.PACK.build_package(art, td / 'tasks.json', results)
    assert sorted(p.name[:5] for p in results.glob('*.tar.gz')) == ['p638-'] * 12
    expect(P.Invalid, lambda: P.load_package(results), 'missing dispatches.tsv')
    base = [row(r, title='p638 trial tooling' if r == 9 else 'p638 ')
            for r in range(1, 14)]

    def ledger(lines):
        put(results, P.LEDGER, ''.join(lines))
        return P.load_package(results)

    pkg = ledger(base)
    assert pkg['commit'] == SHA and pkg['used'] == 12 and pkg['no_data'] == [13]
    assert pkg['trials'] == [9]
    reasons = {j['cells']['fast']['run_id']: j['cells']['fast']['reason']
               for j in pkg['jobs'] if j['direct'] is None}
    assert sorted(reasons) == [8, 9, 10, 11, 12], reasons
    for run, needle in ((8, 're-run attempt 2'), (9, 'trial dispatch'),
                        (10, 'not the series commit'), (11, 'rustc differ'),
                        (12, 'did not run')):
        assert needle in reasons[run], reasons[run]
    text = P.render(pkg)
    assert 'stop rule: CONTINUE' in text and 'pending: the stop rule' in text
    assert 'against mimalloc:' not in text and '## End RSS' not in text
    assert P.H.csv(pkg['jobs']).count('\n') == 1 + 7 * 7

    text = P.render(ledger(base + [row(r) for r in range(14, 50)]))

    def line(section, cls):
        sec = text.split('## %s\n' % section)[1].split('\n## ')[0]
        return [l for l in sec.splitlines() if l.startswith('| ' + cls)][0]

    c0, c1 = P.STOP_CLASSES[0], P.STOP_CLASSES[1]
    assert 'Series dispatches 40 of 40' in text and 'stop rule: STOP' in text
    assert 'against mimalloc: NOT MET' in text and 'no new round' in text
    assert line('fast against mi: time', c0).count('| F') == 7
    assert line('fast against mi: memory', c0).count('| P') == 7
    # a failed anchor removes time, not memory
    assert line('fast against mi: time', c1).count('| ID') == 7
    assert line('fast against mi: memory', c1).count('| P') == 7
    for needle in ('## Slow launches', '## End RSS', '| REACHED |',
                   'prod_control'):
        assert needle in text, needle
    stops = P.H.STOP_CLASSES
    try:                                    # coverage alone ends the series
        P.STOP_CLASSES = P.H.STOP_CLASSES = stops[:1]
        assert 'stop rule: STOP' in P.render(ledger(base))
    finally:
        P.STOP_CLASSES = P.H.STOP_CLASSES = stops
    cap = P.M_MAX
    P.M_MAX = 2
    try:
        over = ledger(base)
    finally:
        P.M_MAX = cap
    assert over['used'] == 2
    assert 'beyond the cap' in over['jobs'][2]['cells']['fast']['reason']
    expect(P.Invalid, lambda: ledger(base[1:]), 'is not in dispatches.tsv')
    expect(P.Invalid, lambda: ledger(base[:-1] + [row(20, status='in_progress')]),
           'not completed')
    expect(P.Invalid, lambda: ledger(base + [row(1)]), 'twice')
    expect(P.Invalid, lambda: ledger([row(1, title='p638 trial x')] + base[1:]),
           'disagree')


def check_verdicts(P):
    def ev(marks):
        by = {c: {'scenarios': {s: {x: {'verdict': marks.get((i, s, x), 'PASS')}
                                    for x in ('time', 'memory')}
                                for s in P.SCENARIOS}}
              for i, c in enumerate(P.STOP_CLASSES)}
        return {'classes': list(P.STOP_CLASSES), 'by_class': by}
    assert P.H.goal_verdict(ev({})) == 'MET'
    assert P.H.goal_verdict(ev({(2, 'wild', 'time'): 'FAIL'})) == 'NOT MET'
    assert P.H.goal_verdict(ev({(2, 'wild', 'time'): 'insufficient data'})) \
        == 'NOT SHOWN'


def run(P):
    check_order(P)
    check_verdicts(P)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        check_job(P, td / 'job')
        check_collect(P, td / 'collect')
        check_package(P, td / 'package')
    print('P638 tools selftest OK')
    return 0
