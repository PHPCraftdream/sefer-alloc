#!/usr/bin/env python3
"""Selftest of p646_tools.py: one case per rule that fails when the rule is
broken. Every job is SYNTHETIC (not measured data) in a temporary directory.
Also checks the replay against the judge's seed-1 oracle. Run as
`p646_tools.py selftest`.
"""
import copy
import json
import pathlib
import tempfile

TIME = {'prod': 2.9, 'prod_control': 2.9, 'fast': 2.6, 'fast_adv': 1.1,
        'r64': 0.93, 'r64g': 0.96, 'r4m': 1.01, 'mi': 1.0}
PEAK = {'r64': 0.87, 'r64g': 0.87, 'r4m': 1.02}
SHA = '6' * 40


def expect(exc, fn, needle=''):
    try:
        fn()
    except exc as e:
        assert needle in str(e), (needle, str(e))
        return
    raise AssertionError('expected %s %r' % (exc.__name__, needle))


def put(d, name, text):
    (d / name).write_text(text, encoding='utf-8', newline='\n')


def region(P, arm, scenario, opened):
    gate = None
    if arm == 'r64g':
        o = int(scenario == P.PRIMARY) if opened is None else opened.get(scenario, 0)
        gate = {'open_end': bool(o), 'opened': o, 'closed': 0, 'samples': 3,
                'dense_samples': 2}
    return {'unit': P.UNIT[arm], 'region_bytes': 256 << 20, 'large_min': P.LARGE_MIN,
            'idle_base': 256 << 20, 'share_cap': 768 << 20, 'regions_created': 6,
            'regions_advised': 6, 'runs_carved': 100, 'runs_merged': 40,
            'refused': 0, 'gate': gate}


def record(P, arm, scenario, rd, times, peaks, opened, huge):
    frozen = P.FROZEN.get(scenario) if rd == 1 else None
    ops, checksum = frozen or (1000 + rd, 2000 + rd)
    peak = int(1000 * peaks.get(arm, PEAK.get(arm, 1.0))) * P.T.MIB
    rec = {'scenario': scenario, 'arm': arm, 'seed': P.seed_of(rd), 'scale': 1,
           'ops': ops, 'checksum': checksum,
           'ns_per_op': 100.0 * times.get(arm, TIME[arm]), 'smaps_errors': 0,
           'end_rss': peak, 'peak_rss': peak,
           'anon_huge_peak': int(peak * huge), 'faults': 100, 'kernel_ms': 5,
           'user_ms': 10, 'binary_mode': 'feature_off',
           'compact_prefix': dict(P.T.COMPACT_EXPECTED)}
    if arm in P.REGION_ARMS:
        rec['region'] = region(P, arm, scenario, opened)
    return rec


def synthetic(P, d, cpu='AMD EPYC 9V45 96-Core Processor', times=None, peaks=None,
              opened=None, huge=0.99, run=1, note='', thp='always [madvise] never',
              control=1.0):
    d.mkdir(parents=True)
    put(d, 'order.txt', '\n'.join(P.T.order_lines()) + '\n')
    lines = []
    for s, r, p, a in P.T.expected_grid():
        rec = record(P, a, s, r, times or {}, peaks or {}, opened, huge)
        if a == 'prod_control':
            rec['ns_per_op'] *= control
        rec.update(round=r, position=p, binary=P.binary_label(a, r))
        lines.append(json.dumps(rec, separators=(',', ':')))
    put(d, 'raw.jsonl', '\n'.join(lines) + '\n')
    put(d, 'features.txt', 'production\n')
    put(d, 'features_b.txt', 'production-fast\n')
    put(d, 'cargo-production-line.txt', 'production = ["compact-segment-prefix"]\n')
    put(d, 'commit.txt', SHA + '\n')
    put(d, 'tree.txt', '7' * 40 + '\n')
    put(d, 'cargo-lock.sha256', 'a' * 64 + '  Cargo.lock\n')
    put(d, 'machine.txt', 'cpu_model: %s\nTHP enabled: %s\nrun_id: %d\n'
        'run_attempt: 1\ndispatch_note: %s\nsynthetic: NOT measured data\n'
        % (cpu, thp, run, note))
    put(d, 'rustc.txt', 'rustc (synthetic)\n')
    put(d, 'layouts.txt', ''.join('%s %d %064x\n' % (b, i, i + 100 * k)
                                  for k, b in enumerate('AB') for i in range(1, 13)))
    diag = {'scenario': P.PRIMARY, 'config_conflicts': 0}
    put(d, 'activation.jsonl', ''.join(json.dumps(x) + '\n' for x in (
        dict(diag, arm='sefer_default', p637={'on': True}),
        dict(diag, arm='sefer_fast_adv', fast_adv={
            'mode': 'Always', 'min_bytes': P.LARGE_MIN + 1, 'extent': 'UsablePrefix',
            'process_matches': True, 'tuple_conflicts': 0, 'advised_bytes': 1}))))
    return d


def check_order(P):
    grid = P.T.expected_grid()
    assert len(grid) == 960 == len(P.T.order_lines()) == P.T.N_RECORDS
    for s, copies in (('large_dense', 4), ('large', 2), ('wild', 2), ('phase', 2)):
        for r in range(1, P.ROUNDS + 1):
            o = P.order_for(s, r)
            assert sorted(o) == sorted(P.ARMS * copies), (s, o)
            assert [g[3] for g in grid if g[:2] == (s, r)] == list(o)
    assert [P.seed_of(r) for r in (1, 2, 12)] == [1, 3, 23]


def check_jobs(P, td):
    P.load_job(synthetic(P, td / 'ok'))

    def edit(name, old, new):
        def mutate(d):
            text = (d / name).read_text(encoding='utf-8')
            assert old in text, (name, old)
            put(d, name, text.replace(old, new, 1))
        return mutate

    cases = (
        (edit('raw.jsonl', '"binary":"A1"', '"binary":"B1"'), P.Void, 'ran binary'),
        (edit('raw.jsonl', '"seed":1,', '"seed":2,'), P.Invalid, 'seed'),
        (edit('raw.jsonl', '"checksum":2002', '"checksum":2999'), P.Void, 'disagree'),
        (edit('raw.jsonl', '"refused":0', '"refused":1'), P.Void, 'refused'),
        (edit('raw.jsonl', '"regions_advised":6', '"regions_advised":5'),
         P.Void, 'advice'),
        (edit('raw.jsonl', '"runs_merged":40', '"runs_merged":0'), P.Void, 'merged'),
        (edit('raw.jsonl', '"unit":65536', '"unit":4096'), P.Void, 'settings'),
        (edit('layouts.txt', '%064x' % 101, '%064x' % 1), P.Void, 'same binary'),
        (edit('activation.jsonl', '"advised_bytes": 1', '"advised_bytes": 0'),
         P.Void, 'no advice'),
        (edit('activation.jsonl', '"on": true', '"on": false'), P.Void, 'retention'),
        (edit('activation.jsonl', '"config_conflicts": 0', '"config_conflicts": 1'),
         P.Void, 'conflicts'),
        (edit('features_b.txt', 'production-fast', 'production'), P.Void, 'build B'))
    for i, (mutate, exc, needle) in enumerate(cases):
        d = synthetic(P, td / ('bad%d' % i))
        mutate(d)
        expect(exc, lambda: P.load_job(d), needle)
    for name, kw, needle in (('thp', {'thp': 'always madvise [never]'}, 'THP'),
                             ('huge', {'huge': 0.94}, 'huge-page share'),
                             ('anchor', {'control': 1.07}, 'anchor'),
                             ('cpu', {'cpu': 'Neoverse-N2'}, 'neither')):
        expect(P.Void, lambda: P.load_job(synthetic(P, td / name, **kw)), needle)


def check_collect(P, td):
    d = synthetic(P, td / 'col')
    want = [json.loads(x) for x in (d / 'raw.jsonl').read_text().splitlines()]
    (d / 'raw.jsonl').unlink()
    for (s, r, p, a), rec in zip(P.T.expected_grid(), want):
        base = P.T.TIMING_NAME % (s, r, p, a)
        judge = dict(rec, arm=P.JUDGE_ARM[a], extra=1)
        for key in ('round', 'position', 'binary'):
            del judge[key]
        put(d, base + '.stdout', json.dumps(judge) + '\n')
        put(d, base + '.status', '0\n')
        put(d, base + '.bin', rec['binary'] + '\n')
    assert P.collect_dir(d) == 960
    got = [json.loads(x) for x in (d / 'raw.jsonl').read_text().splitlines()]
    assert got == want, 'collect changed or kept the wrong fields'
    first = P.T.TIMING_NAME % next((s, r, p, a) for s, r, p, a
                                   in P.T.expected_grid() if a == 'r64')
    put(d, first + '.bin', 'A1\n')
    expect(P.Void, lambda: P.collect_dir(d), 'ran binary')


def check_rules(P, td):
    def six(**kw):
        d = synthetic(P, td / ('v%d' % len(list(td.glob('v*')))), **kw)
        return [P.load_job(d)] * 6

    flags, text = P.verdict(six())
    assert flags['go'] and not flags['r4m'] and flags['gate_shut'], flags
    assert text.startswith('GO: take r64 (64') and 'density gate' in text, text
    wide = copy.deepcopy(six()[:1]) * 6        # point inside, upper bound above 0.98
    wide[0]['res'][P.PRIMARY]['ratio']['r64'] = (0.96, 0.92, 0.981)
    assert P.verdict(wide)[1].startswith('NO-GO')
    assert P.verdict(six(peaks={'r64': 0.96}))[1].startswith('NO-GO')
    assert P.verdict(six(times={'r64': 0.84}))[1].startswith('STOP')
    assert P.verdict(six(times={'r64': 0.975}))[1].startswith('STOP')
    assert 'take r4m' in P.verdict(six(times={'r4m': 0.975}))[1]
    for kw in ({'opened': {'large_dense': 1, 'wild': 1}}, {'opened': {}},
               {'times': {'r64g': 1.01}}):
        assert 'separate switch' in P.verdict(six(**kw))[1], kw


def check_package(P, td):
    art, tasks = td / 'art', []
    cpus = ('AMD EPYC 9V45 96-Core Processor', 'Intel(R) Xeon(R) 6975P-C')
    for run in range(1, 9):
        kw = {'cpu': cpus[run % 2], 'run': run}
        if run == 8:
            kw['note'] = 'trial'
        d = synthetic(P, art / ('j%d' % run), **kw)
        tasks.append({'task_id': 'j%d' % run, 'dir': d.name, 'run_id': run,
                      'run_attempt': 1, 'job': 'p646-slot', 'artifact_name': d.name})
    put(td, 'tasks.json', json.dumps(tasks))
    results = td / 'results'
    P.PACK.build_package(art, td / 'tasks.json', results)
    rows = ['%d\t%s\tcompleted\tp646 %s\n' % (r, SHA, 'trial' if r == 8 else 'series')
            for r in range(1, 9)]
    put(results, P.LEDGER, ''.join(rows))
    pkg = P.load_package(results)
    assert pkg['used'] == 7 and pkg['trials'] == [8] and not pkg['void'], pkg['void']
    text = P.render(pkg)
    assert 'GO: take r64' in text and 'valid AMD jobs: 3 of 3' in text, text[:600]
    put(results, P.LEDGER, ''.join(rows[:-1]))
    expect(P.Invalid, lambda: P.load_package(results), 'is not in dispatches.tsv')
    put(results, P.LEDGER, ''.join(rows).replace('p646 series', 'p646 trial', 1))
    expect(P.Invalid, lambda: P.load_package(results), 'disagree')


def check_replay(P):
    """The replay reproduces the judge's stream: frozen `large` seed-1 oracle."""
    R = P._instance('p646_replay', P.HERE / 'p646_replay.py')
    run = R.replay('large', 1, {})
    assert (run.ops, run.sum) == (P.T.OPS['large'], P.T.CHECKSUMS['large'])
    # a free region merges back into one run
    m = R.Regions()
    for i in range(3):
        m.alloc(i, 1 << 20, True)
    for i in (0, 2, 1):
        m.free(i)
    assert list(m.runs(m.maps[0][0])) == [(0, m.n)] and m.live == 0


def run(P):
    check_order(P)
    check_replay(P)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for name, check in (('jobs', check_jobs), ('collect', check_collect),
                            ('rules', check_rules), ('package', check_package)):
            (td / name).mkdir()
            check(P, td / name)
    print('P646 tools selftest OK')
    return 0
