#!/usr/bin/env python3
"""Selftest of p627_tools.py: one case per rule that fails when the rule is
broken. Every job here is SYNTHETIC (not measured data) and lives in a temporary
directory. Run as `p627_tools.py --selftest`.
"""
import json
import pathlib
import tempfile

# synthetic ns/op multipliers and peak RSS (MiB) per arm
NS = {'sefer': 1.02, 'sefer_fast': 0.98, 'sefer_fast_carve1': 0.95, 'mi': 1.0}
RSS = {'sefer': 100, 'sefer_fast': 100, 'sefer_fast_carve1': 100, 'mi': 100}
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


def record(P, arm, scenario, rd, ns, control, rss):
    name = 'sefer' if arm == 'sefer_control' else arm
    factor = ns.get(name, NS[name]) * (control if arm == 'sefer_control' else 1.0)
    return {'scenario': scenario, 'arm': arm, 'seed': 1, 'scale': 1,
            'ops': P.T.OPS[scenario], 'checksum': P.T.CHECKSUMS[scenario],
            'ns_per_op': 100.0 * factor, 'end_rss': 1, 'smaps_errors': 0,
            'peak_rss': rss.get(name, RSS[name]) * P.T.MIB,
            'binary_mode': 'feature_on' if P.ARM_BUILD[arm] == 'C' else 'feature_off',
            'compact_prefix': dict(P.T.COMPACT_EXPECTED)}


def synthetic(P, d, cls=None, ns=None, rss=None, control=1.0, run=1, attempt=1,
              note='', commit=SHA, rustc='rustc (synthetic)\n'):
    """A collected job directory."""
    d.mkdir(parents=True)
    put(d, 'order.txt', '\n'.join(P.T.order_lines()) + '\n')
    lines = []
    for s, r, p, a in P.T.expected_grid():
        rec = record(P, a, s, r, ns or {}, control, rss or {})
        rec.update(round=r, position=p, binary=P.binary_label(a, r))
        lines.append(json.dumps(rec, separators=(',', ':')))
    put(d, 'raw.jsonl', '\n'.join(lines) + '\n')
    put(d, 'features.txt', 'production\n')
    put(d, 'features_b.txt', 'production-fast\n')
    put(d, 'features_c.txt', 'production-fast carve-first\n')
    put(d, 'cargo-production-line.txt', 'production = ["compact-segment-prefix"]\n')
    put(d, 'cargo-fast-lines.txt',
        'small-lane-batch = ["free-lane-own-bank"]\n'
        'production-fast = ["production", "small-lane-batch"]\n')
    put(d, 'commit.txt', commit + '\n')
    put(d, 'tree.txt', '7' * 40 + '\n')
    put(d, 'cargo-lock.sha256', 'a' * 64 + '  Cargo.lock\n')
    put(d, 'machine.txt', 'cpu_model: %s\nrun_id: %d\nrun_attempt: %d\n'
        'dispatch_note: %s\nsynthetic: NOT measured data\n'
        % (cls or P.STOP_CLASSES[0], run, attempt, note))
    put(d, 'rustc.txt', rustc)
    put(d, 'layouts.txt', ''.join(
        '%s %d %064x %d\n' % (b, i, i + 100 * k, 0 if b == 'A' else 2)
        for k, b in enumerate('ABC') for i in range(1, 13)))
    put(d, 'exec.txt', 'B 2 1000\nC 2 1000\n')
    put(d, 'activation.jsonl', ''.join(json.dumps({
        'scenario': s, 'arm': 'sefer_carve1', 'carve_first_resolved': True,
        'carve_first_counters': {'carve_first_blocks_before_first_discovery': 5}})
        + '\n' for s in P.ACTIVATION))
    return d


def check_order(P):
    grid = P.T.expected_grid()
    assert len(grid) == 2100 == len(P.T.order_lines())
    n = len(P.ARMS)
    for r in range(1, P.ROUNDS + 1):
        o = P.T.order_for_round(r)
        assert len(o) == n * n
        assert all(sorted(o[i:i + n]) == sorted(P.ARMS) for i in range(0, n * n, n))
        # every round is balanced by itself, so linear drift cancels in it
        means = {sum(i for i, x in enumerate(o) if x == a) for a in P.ARMS}
        assert len(means) == 1, means
    for a in P.ARMS:
        for p in range(n):
            got = sum(1 for s, _r, pos, x in grid
                      if x == a and s == 'wild' and (pos - 1) % n == p)
            assert got == P.ROUNDS, (a, p, got)


def check_prefetch_parser(P):
    disasm = ('    1000:\tprefetchw (%rax)\n    1008:\tmov    %rax,%rbx\n'
              '    1010:\tprefetchw 0x3f(%rax)\n    1020:\tprefetchw (%rdx)\n'
              '    1030:\tprefetcht0 (%rdx)\n')
    trace = ('positions: instr\nevents: Ir\nob=/lib/other.so\n0x1020 9\n'
             'ob=/tmp/bin/B1\nfl=x\nfn=f\n0x1000 4\n0x1008 7\n0x1000 1\n'
             '0x1010\ncalls=1 0x2000\n0x1020 500\n0x1030 3\n')
    assert P.prefetch_executed(disasm, trace, 'B1') == (1, 5)
    assert P.prefetch_executed(disasm, trace, 'C1') == (0, 0)


def check_collect(P, td):
    d = synthetic(P, td / 'col')
    want = [json.loads(x) for x in (d / 'raw.jsonl').read_text().splitlines()]
    (d / 'raw.jsonl').unlink()
    for (s, r, p, a), rec in zip(P.T.expected_grid(), want):
        base = P.T.TIMING_NAME % (s, r, p, a)
        judge = dict(rec, arm=P.JUDGE_ARM.get(a, a),
                     slow_path_counters=['x' * 200] * 10)
        for key in ('round', 'position', 'binary'):
            del judge[key]
        put(d, base + '.stdout', json.dumps(judge) + '\n')
        put(d, base + '.status', '0\n')
        put(d, base + '.bin', rec['binary'] + '\n')
    assert P.collect_dir(d) == 2100
    got = [json.loads(x) for x in (d / 'raw.jsonl').read_text().splitlines()]
    assert got == want, 'collect changed or kept the wrong fields'
    P.load_job(d)
    limit = P.PACK.MAX_UNCOMPRESSED
    P.PACK.MAX_UNCOMPRESSED = 64
    try:
        expect(P.Invalid, lambda: P.collect_dir(d), 'packer limit')
    finally:
        P.PACK.MAX_UNCOMPRESSED = limit
    first = {a: P.T.TIMING_NAME % next((s, r, p, x) for s, r, p, x
                                       in P.T.expected_grid() if x == a)
             for a in ('sefer', 'sefer_fast')}
    # a sefer_fast launch of the plain build must not pass as sefer_fast
    put(d, first['sefer_fast'] + '.bin', 'A1\n')
    expect(P.Void, lambda: P.collect_dir(d), "ran binary 'A1'")
    put(d, first['sefer_fast'] + '.bin', 'B1\n')
    path = d / (first['sefer_fast'] + '.stdout')
    put(d, path.name, path.read_text().replace('"arm": "sefer"', '"arm": "mi"'))
    expect(P.Invalid, lambda: P.collect_dir(d), 'scenario/arm mismatch')


def check_job(P, td):
    j = P.load_job(synthetic(P, td / 'ok', ns={
        'sefer': 1.2, 'sefer_fast': 1.1, 'sefer_fast_carve1': 1.05},
        rss={'sefer_fast': 110, 'sefer_fast_carve1': 143}))
    for s in P.SCENARIOS:
        for arm, gm in (('sefer', 1.2), ('sefer_fast', 1.1),
                        ('sefer_fast_carve1', 1.05)):
            assert abs(j['results'][arm][s]['time']['gm'] - gm) < 1e-9, arm
        assert abs(j['direct']['sefer_fast', s][0][0] - 1.1 / 1.2) < 1e-9
        assert abs(j['direct']['sefer_fast_carve1', s][0][0] - 1.05 / 1.1) < 1e-9
        assert abs(j['direct']['sefer_fast_carve1', s][1] - 1.3) < 1e-9

    def edit(name, old, new):
        def mutate(d):
            text = (d / name).read_text(encoding='utf-8')
            assert old in text, (name, old)
            put(d, name, text.replace(old, new, 1))
        return mutate

    for i, (mutate, exc, needle) in enumerate((
            (edit('activation.jsonl', 'discovery": 5', 'discovery": 0'),
             P.Void, 'carve-first did not run'),
            (edit('layouts.txt', '%064x' % 101, '%064x' % 1), P.Void, 'same binary'),
            (edit('layouts.txt', '%064x 0' % 3, '%064x 1' % 3), P.Void, 'A3 holds 1'),
            (edit('layouts.txt', '%064x 2' % 104, '%064x 0' % 104),
             P.Void, 'B4 holds 0'),
            (edit('layouts.txt', 'C 12 %064x 2\n' % 212, ''), P.Invalid, '36-row'),
            (edit('exec.txt', 'B 2 1000', 'B 0 0'), P.Void, 'did not run in build B'),
            (edit('exec.txt', 'C 2 1000\n', ''), P.Invalid, 'one row each'),
            (edit('features_b.txt', 'production-fast', 'production'),
             P.Void, 'build B features'),
            (edit('features_c.txt', ' carve-first', ''), P.Void, 'build C features'),
            (edit('cargo-fast-lines.txt', ', "small-lane-batch"]', ']'),
             P.Void, 'production-fast is not'),
            (edit('cargo-production-line.txt', 'prefix"]',
                  'prefix", "small-lane-batch"]'), P.Void, 'candidate feature'),
            (edit('raw.jsonl', 'feature_off', 'feature_on'), P.Void, 'ran in binary'),
            (edit('raw.jsonl', '"binary":"A1"', '"binary":"A2"'),
             P.Void, 'ran binary'))):
        d = synthetic(P, td / ('bad%d' % i))
        mutate(d)
        expect(exc, lambda: P.load_job(d), needle)


def fake_ev(P, marks):
    """marks[(class index, scenario, axis)] overrides an all-PASS evaluation."""
    by = {c: {'scenarios': {s: {x: {'verdict': marks.get((i, s, x), 'PASS')}
                                for x in ('time', 'memory')}
                            for s in P.SCENARIOS}}
          for i, c in enumerate(P.STOP_CLASSES)}
    return {'classes': list(P.STOP_CLASSES), 'by_class': by}


def check_decisions(P):
    fail, idle = 'FAIL', 'insufficient data'
    good = fake_ev(P, {})
    assert P.goal_verdict(good) == 'MET'
    assert P.goal_verdict(fake_ev(P, {(3, 'phase', 'memory'): fail})) == 'NOT MET'
    assert P.goal_verdict(fake_ev(P, {(3, 'phase', 'time'): idle})) == 'NOT SHOWN'
    extra = fake_ev(P, {})      # an F outside the stop classes counts too
    extra['classes'].append('Other CPU')
    extra['by_class']['Other CPU'] = fake_ev(
        P, {(0, 'wild', 'time'): fail})['by_class'][P.STOP_CLASSES[0]]
    assert P.goal_verdict(extra) == 'NOT MET'
    slow = fake_ev(P, {(2, 'grow64', 'time'): fail})
    assert P.carve_rule(slow, good, True)[0] is True
    assert P.carve_rule(slow, good, False)[0] is False, 'uncovered classes'
    assert P.carve_rule(good, good, True)[0] is False, 'no gain'
    harm = fake_ev(P, {(0, 'wild', 'memory'): fail})
    joins, gain, harmed = P.carve_rule(slow, harm, True)
    assert not joins and len(gain) == 1 and len(harmed) == 1, 'memory harm'
    assert not P.carve_rule(slow, fake_ev(P, {(1, 'large', 'time'): fail}), True)[0]
    assert P.carve_work_closed(good)
    assert not P.carve_work_closed(slow)
    assert not P.carve_work_closed(fake_ev(P, {(0, 'grow64', 'time'): idle}))
    assert P.carve_work_closed(fake_ev(P, {(0, 'grow64', 'memory'): fail}))
    text = '\n'.join(P.answers({'sefer_fast': slow, 'sefer': good,
                                'sefer_fast_carve1': good}, True))
    assert 'production-fast against mimalloc (primary): NOT MET' in text
    assert 'production against mimalloc (reported): MET' in text
    assert 'joins production-fast: YES' in text and 'stays OPEN' in text


def row(run, sha=SHA, status='completed', title='p627 '):
    return '%d\t%s\t%s\t%s\n' % (run, sha, status, title)


def check_package(P, td):
    art, tasks = td / 'art', []
    slow = {'sefer': 1.2, 'sefer_fast': 1.2, 'sefer_fast_carve1': 1.0}
    specs = [dict(ns=slow, rss={'sefer_fast_carve1': 200})] * 3 + [
        dict()] + [dict(cls=P.STOP_CLASSES[1], control=1.2)] * 3 + [
        dict(attempt=2), dict(note='trial tooling'), dict(commit=OTHER_SHA),
        dict(rustc='rustc (another)\n'), dict()]
    for run, kw in enumerate(specs, 1):
        d = synthetic(P, art / ('j%d' % run), run=run, **kw)
        tasks.append({'task_id': 'j%d' % run, 'dir': d.name, 'run_id': run,
                      'run_attempt': kw.get('attempt', 1), 'job': 'p627-slot',
                      'artifact_name': d.name})
    put(art / 'j12', 'exec.txt', 'B 0 0\nC 0 0\n')
    put(td, 'tasks.json', json.dumps(tasks))
    results = td / 'results'
    P.PACK.build_package(art, td / 'tasks.json', results)
    assert sorted(p.name[:5] for p in results.glob('*.tar.gz')) == ['p627-'] * 12
    expect(P.Invalid, lambda: P.load_package(results), 'missing dispatches.tsv')
    base = [row(r, title='p627 trial tooling' if r == 9 else 'p627 ')
            for r in range(1, 14)] + [row(P.TRIAL_RUNS[0], OTHER_SHA)]

    def ledger(lines):
        put(results, P.LEDGER, ''.join(lines))
        return P.load_package(results)

    pkg = ledger(base)
    assert pkg['commit'] == SHA and pkg['used'] == 12 and pkg['no_data'] == [13]
    assert pkg['trials'] == [9, P.TRIAL_RUNS[0]]
    reasons = {j['cells']['sefer']['run_id']: j['cells']['sefer']['reason']
               for j in pkg['jobs'] if j['direct'] is None}
    assert sorted(reasons) == [8, 9, 10, 11, 12], reasons
    for run, needle in ((8, 're-run attempt 2'), (9, 'trial dispatch'),
                        (10, 'not the series commit'), (11, 'rustc differ'),
                        (12, 'did not run')):
        assert needle in reasons[run], reasons[run]
    text = P.render(pkg)

    def line(section, cls):
        sec = text.split('## %s\n' % section)[1].split('\n## ')[0]
        return [l for l in sec.splitlines() if l.startswith('| ' + cls)][0]

    c0, c1 = P.STOP_CLASSES[0], P.STOP_CLASSES[1]
    assert line('sefer_fast against mi: time', c0).count('| F') == 7
    assert line('sefer_fast against mi: memory', c0).count('| P') == 7
    assert line('sefer_fast_carve1 against mi: time', c0).count('| P') == 7
    assert line('sefer_fast_carve1 against mi: memory', c0).count('| F') == 7
    for a in P.CANDIDATES:  # a failed anchor removes time, not memory
        assert line(a + ' against mi: time', c1).count('| ID') == 7
        assert line(a + ' against mi: memory', c1).count('| P') == 7
    assert 'stop rule: CONTINUE' in text and 'pending: the stop rule' in text
    assert 'joins production-fast' not in text
    assert P.csv(pkg['jobs']).count('\n') == 1 + 7 * 7 * 3
    text = P.render(ledger(base + [row(r) for r in range(14, 50)]))
    assert 'Series dispatches 40 of 40' in text and 'stop rule: STOP' in text
    assert '(primary): NOT MET' in text and 'joins production-fast: NO' in text
    stops = P.STOP_CLASSES          # coverage alone also ends the series
    P.STOP_CLASSES = stops[:1]
    try:
        text = P.render(ledger(base))
    finally:
        P.STOP_CLASSES = stops
    assert 'stop rule: STOP' in text and 'joins production-fast: NO' in text
    assert 'P lost: %s grow64 memory' % c0 in text and 'stays OPEN' in text
    cap = P.M_MAX
    P.M_MAX = 2
    try:
        over = ledger(base)
    finally:
        P.M_MAX = cap
    assert over['used'] == 2
    assert 'beyond the cap' in over['jobs'][2]['cells']['sefer']['reason']
    expect(P.Invalid, lambda: ledger(base[1:]), 'is not in dispatches.tsv')
    expect(P.Invalid, lambda: ledger(base[:-1] + [row(20, status='in_progress')]),
           'not completed')
    expect(P.Invalid, lambda: ledger(base + [row(1)]), 'twice')
    expect(P.Invalid, lambda: ledger([row(1, title='p627 trial x')] + base[1:]),
           'disagree')
    put(art / 'j1', 'machine.txt', (art / 'j1' / 'machine.txt').read_text()
        .replace('run_attempt: 1', 'run_attempt: 2'))
    P.PACK.build_package(art, td / 'tasks.json', results)
    expect(P.Invalid, lambda: ledger(base), 'identity mismatch')


def run(P):
    check_order(P)
    check_prefetch_parser(P)
    check_decisions(P)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        check_job(P, td / 'job')
        check_collect(P, td / 'collect')
        check_package(P, td / 'package')
    print('P627 tools selftest OK')
    return 0
