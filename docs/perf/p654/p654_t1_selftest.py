#!/usr/bin/env python3
"""Selftest of p654_t1_tools.py: one case per rule and per void reason that
fails when the check is removed. Every job is SYNTHETIC (not measured data) in
a temporary directory. Run as `p654_t1_tools.py selftest`.
"""
import json
import pathlib
import tempfile

TIME = {'r64': 0.93, 'product': 0.94, 'prod': 1.2, 'prod_control': 1.2, 'mi': 1.0}
PEAK = {'r64': 0.87, 'product': 0.88}
SHA = '6' * 40
AMD, INTEL = 'AMD EPYC 9V45 96-Core Processor', 'Intel(R) Xeon(R) 6975P-C'


def expect(exc, fn, needle):
    try:
        fn()
    except exc as e:
        assert needle in str(e), (needle, str(e))
        return
    raise AssertionError('expected %s %r' % (exc.__name__, needle))


def put(d, name, text):
    (d / name).write_text(text, encoding='utf-8', newline='\n')


def in_force(P):
    return {'config': P.RESOLVED, 'regions_created': 6, 'runs_carved': 100,
            'map_refused': 0, 'purge_refused': 0, 'share_refused': 1,
            'advice_refused': False}


def record(P, arm, scenario, rd, times, peaks, huge):
    frozen = P.M.FROZEN.get(scenario) if rd == 1 else None
    ops, checksum = frozen or (1000 + rd, 2000 + rd)
    peak = int(1000 * peaks.get(arm, PEAK.get(arm, 1.0))) * P.T.MIB
    rec = {'scenario': scenario, 'arm': arm, 'seed': P.seed_of(rd), 'scale': 1,
           'ops': ops, 'checksum': checksum,
           'ns_per_op': 100.0 * times.get(arm, TIME[arm]), 'smaps_errors': 0,
           'end_rss': peak, 'peak_rss': peak,
           'anon_huge_peak': int(peak * huge.get(arm, 0.99)), 'faults': 100,
           'kernel_ms': 5, 'user_ms': 10, 'binary_mode': 'feature_off',
           'compact_prefix': dict(P.T.COMPACT_EXPECTED)}
    if arm == 'r64':
        rec['region'] = {
            'unit': P.M.UNIT['r64'], 'region_bytes': 256 << 20,
            'large_min': P.M.LARGE_MIN, 'idle_base': 256 << 20,
            'share_cap': 768 << 20, 'regions_created': 6, 'regions_advised': 6,
            'runs_carved': 100, 'runs_merged': 40, 'refused': 0, 'gate': None}
    if arm == 'product':
        rec['large_region'] = {'requested': P.REQUESTED, 'resolved': P.RESOLVED,
                               'in_force': None}
    return rec


def synthetic(P, d, cpu=AMD, times=None, peaks=None, huge=None, run=1, note='',
              thp='always [madvise] never', control=1.0, commit=SHA, attempt=1):
    d.mkdir(parents=True)
    put(d, 'order.txt', '\n'.join(P.T.order_lines()) + '\n')
    lines = []
    for s, r, p, a in P.expected_grid():
        rec = record(P, a, s, r, times or {}, peaks or {}, huge or {})
        if a == 'prod_control':
            rec['ns_per_op'] *= control
        rec.update(round=r, position=p, binary=P.binary_label(a, r))
        lines.append(json.dumps(rec, separators=(',', ':')))
    put(d, 'raw.jsonl', '\n'.join(lines) + '\n')
    put(d, 'features.txt', 'production\n')
    put(d, 'features_b.txt', 'production-fast large-region\n')
    put(d, 'cargo-production-line.txt', 'production = ["compact-segment-prefix"]\n')
    put(d, 'commit.txt', commit + '\n')
    put(d, 'tree.txt', '7' * 40 + '\n')
    put(d, 'cargo-lock.sha256', 'a' * 64 + '  Cargo.lock\n')
    put(d, 'machine.txt', 'cpu_model: %s\nTHP enabled: %s\nrun_id: %d\n'
        'run_attempt: %d\ndispatch_note: %s\nsynthetic: NOT measured data\n'
        % (cpu, thp, run, attempt, note))
    put(d, 'rustc.txt', 'rustc (synthetic)\n')
    put(d, 'layouts.txt', ''.join('B %d %064x\n' % (i, i) for i in range(1, 13)))
    put(d, 'mimalloc.txt', ''.join('%s\t{"mimalloc":[]}\n' % f
                                   for f in P.MIMALLOC_BUILDS))
    diag = {'scenario': P.PRIMARY, 'config_conflicts': 0}
    put(d, 'activation.jsonl', ''.join(json.dumps(x) + '\n' for x in (
        dict(diag, arm='sefer_region_always', large_region={
            'requested': P.REQUESTED, 'resolved': P.RESOLVED,
            'in_force': in_force(P)}),
        dict(diag, arm='sefer_default', p637={'on': True}))))
    return d


def check_order(P):
    grid = P.expected_grid()
    assert len(grid) == 600 == len(P.T.order_lines()) == P.T.N_RECORDS
    for s, copies in (('large_dense', 4), ('large', 2), ('wild', 2), ('phase', 2)):
        for r in range(1, P.ROUNDS + 1):
            o = P.order_for(s, r)
            assert sorted(o) == sorted(P.ARMS * copies), (s, o)
            assert [g[3] for g in grid if g[:2] == (s, r)] == list(o)
    assert [P.seed_of(r) for r in (1, 2, 12)] == [1, 3, 23]
    assert {P.binary_label(a, 3) for a in P.ARMS} == {'B3'}


def check_jobs(P, td):
    P.load_job(synthetic(P, td / 'ok'))      # share_refused 1 is not void

    def edit(name, old, new, last=False):
        def mutate(d):
            text = (d / name).read_text(encoding='utf-8')
            assert old in text, (name, old)
            a, _, b = text.rpartition(old) if last else text.partition(old)
            put(d, name, a + new + b)
        return mutate

    def diag(old, new):
        return edit('activation.jsonl', old, new)

    def raw(old, new):
        return edit('raw.jsonl', old, new)

    def drop(d):
        (d / 'mimalloc.txt').unlink()

    cases = (
        (raw('"binary":"B1"', '"binary":"B2"'), P.Void, 'ran binary'),
        (raw('"seed":1,', '"seed":2,'), P.Invalid, 'seed'),
        (raw('"checksum":2002', '"checksum":2999'), P.Void, 'disagree'),
        (raw('"checksum":%d' % P.M.FROZEN['large'][1], '"checksum":1'),
         P.Void, 'oracle'),
        (raw('"payload_start_bytes":8192', '"payload_start_bytes":270336'),
         P.Void, 'compact layout oracle'),
        (raw('"binary_mode":"feature_off"', '"binary_mode":"x"'), P.Void, 'ran in'),
        (raw('"refused":0', '"refused":1'), P.Void, 'refused'),
        (raw('"regions_advised":6', '"regions_advised":5'), P.Void, 'advice'),
        (raw('"runs_merged":40', '"runs_merged":0'), P.Void, 'merged'),
        (raw('"unit":65536', '"unit":4096'), P.Void, 'settings'),
        (raw('mode: Some(Always)', 'mode: None'), P.Void, 'requested or resolved'),
        (raw('max_regions: 16', 'max_regions: 1'), P.Void, 'requested or resolved'),
        (raw('"in_force":null', '"in_force":{}'), P.Void, 'diagnostic counters'),
        (raw('"arm":"mi"', '"arm":"mi","large_region":{}'),
         P.Void, 'non-product'),
        (edit('layouts.txt', '%064x' % 2, '%064x' % 1), P.Void, 'same binary'),
        (diag('"config_conflicts": 0', '"config_conflicts": 1'), P.Void, 'conflicts'),
        (diag('mode: Some(Always)', 'mode: None'), P.Void, 'in-force'),
        (edit('activation.jsonl', '"config": "%s"' % P.RESOLVED, '"config": "Off"'),
         P.Void, 'in-force'),
        (diag('"regions_created": 6', '"regions_created": 0'), P.Void, 'no regions'),
        (diag('"runs_carved": 100', '"runs_carved": 0'), P.Void, 'runs carved'),
        (diag('"map_refused": 0', '"map_refused": 1'), P.Void, 'refused'),
        (diag('"purge_refused": 0', '"purge_refused": 1'), P.Void, 'refused'),
        (diag('"advice_refused": false', '"advice_refused": true'),
         P.Void, 'refused'),
        (diag('"on": true', '"on": false'), P.Void, 'retention'),
        (edit('mimalloc.txt', '[]', '["secure"]', last=True), P.Void, 'mimalloc'),
        (edit('features_b.txt', ' large-region', ''), P.Void, 'build features'),
        (drop, P.Invalid, 'missing run file'))
    for i, (mutate, exc, needle) in enumerate(cases):
        d = synthetic(P, td / ('bad%d' % i))
        mutate(d)
        expect(exc, lambda: P.load_job(d), needle)
    for name, kw, needle in (
            ('thp', {'thp': 'always madvise [never]'}, 'THP'),
            ('huge', {'huge': {'product': 0.94}}, 'share of sefer_region_always'),
            ('huge64', {'huge': {'r64': 0.94}}, 'share of region_r64'),
            ('anchor', {'control': 1.07}, 'anchor'),
            ('cpu', {'cpu': 'Neoverse-N2'}, 'neither')):
        expect(P.Void, lambda: P.load_job(synthetic(P, td / name, **kw)), needle)


def check_collect(P, td):
    d = synthetic(P, td / 'col')
    want = [json.loads(x) for x in (d / 'raw.jsonl').read_text().splitlines()]
    (d / 'raw.jsonl').unlink()
    for (s, r, p, a), rec in zip(P.expected_grid(), want):
        base = P.T.TIMING_NAME % (s, r, p, a)
        judge = dict(rec, arm=P.JUDGE_ARM[a], extra=1)
        for key in ('round', 'position', 'binary'):
            del judge[key]
        put(d, base + '.stdout', json.dumps(judge) + '\n')
        put(d, base + '.status', '0\n')
        put(d, base + '.bin', rec['binary'] + '\n')
    assert P.M.collect_dir(d) == 600
    got = [json.loads(x) for x in (d / 'raw.jsonl').read_text().splitlines()]
    assert got == want, 'collect changed or kept the wrong fields'
    first = P.T.TIMING_NAME % P.expected_grid()[0]
    put(d, first + '.status', '1\n')
    expect(P.Invalid, lambda: P.M.collect_dir(d), 'status')


def check_rules(P, td):
    cache = {}

    def job(ratio=1.0, peak=0.88):
        key = (ratio, peak)
        if key not in cache:
            d = synthetic(P, td / ('v%d' % len(cache)),
                          times={'product': 0.93 * ratio}, peaks={'product': peak})
            cache[key] = P.load_job(d)
        return cache[key]

    def judge(jobs, repeat=False):
        return P.verdict(jobs, repeat)[1].split(':')[0]

    assert judge([job(1.01)] * 6) == 'GO'
    assert judge([job(1.0249)] * 6) == 'GO'
    assert judge([job(1.0251)] * 6) == 'STOP'
    # point inside the bound, interval not
    wide = [job(r) for r in (0.99, 1.0, 1.02, 1.03, 1.04, 1.05)]
    f = P.verdict(wide)[0]
    assert f['point'] <= 1.025 < f['high'], f
    assert judge(wide) == 'UNDECIDED' and judge(wide, repeat=True) == 'STOP'
    # the pooled point decides, not one job
    assert judge([job(1.0)] * 5 + [job(1.04)]) != 'STOP'
    # one job above the peak bound is enough; 0.95 itself is allowed
    assert judge([job()] * 5 + [job(1.0, 0.96)]) == 'STOP'
    assert judge([job(1.0, 0.95)] * 6) == 'GO'
    meta = {'packages': [{'id': 'a', 'name': 'mimalloc'},
                         {'id': 'b', 'name': 'libmimalloc-sys'}],
            'resolve': {'nodes': [{'id': 'a', 'features': []},
                                  {'id': 'b', 'features': ['z', 'a']}]}}
    assert P.mimalloc_features(meta) == '{"libmimalloc-sys":["a","z"],"mimalloc":[]}'
    meta['resolve']['nodes'].pop()
    expect(P.Invalid, lambda: P.mimalloc_features(meta), 'lacks')


def check_package(P, td):
    art = td / 'art'
    for run in range(1, 17):
        kw = {'cpu': (AMD, INTEL)[run % 2], 'run': run}
        if run == 8:
            kw['note'] = 'trial'
        if run == 9:
            kw['attempt'] = 2
        if run == 10:
            kw['commit'] = '5' * 40
        synthetic(P, art / ('j%02d' % run), **kw)
    (art / 'broken').mkdir()
    put(art / 'broken', 'machine.txt', 'cpu_model: x\n')
    results = td / 'results'
    assert P.pack(art, results) == (16, ['broken'])
    rows = ['%d\t%s\tcompleted\tp654-t1 %s\n'
            % (r, SHA, 'trial' if r == 8 else 'series') for r in range(1, 18)]
    put(results, P.M.LEDGER, ''.join(rows))
    pkg = P.load_package(results)
    why = dict(pkg['void'])
    assert pkg['trials'] == [8] and pkg['no_data'] == [17] and pkg['used'] == 12, pkg
    assert 're-run' in why[9] and 'differ' in why[10] and 'beyond the cap' in why[16], why
    text = P.render(pkg)
    assert 'GO: the product' in text and 'valid Intel jobs: 3 of 3' in text, text[:900]
    assert [j['run'] for j in pkg['selected']['AMD']] == [2, 4, 6]
    put(results, P.M.LEDGER, ''.join(rows[:-2]))
    expect(P.Invalid, lambda: P.load_package(results), 'is not in dispatches.tsv')
    put(results, P.M.LEDGER,
        ''.join(rows).replace('p654-t1 series', 'p654-t1 trial', 1))
    expect(P.Invalid, lambda: P.load_package(results), 'disagree')
    put(results, P.M.LEDGER, ''.join(rows[:4]))
    expect(P.Invalid, lambda: P.load_package(results), 'is not in dispatches.tsv')


def run(P):
    check_order(P)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        for name, check in (('jobs', check_jobs), ('collect', check_collect),
                            ('rules', check_rules), ('package', check_package)):
            (td / name).mkdir()
            check(P, td / name)
    print('P654 T1 tools selftest OK')
    return 0
