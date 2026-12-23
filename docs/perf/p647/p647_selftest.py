"""Selftest of the P647 tools: every rule has a case that fails when the rule is
broken. All jobs here are SYNTHETIC (not measured data) and live in a temporary
directory. Run as `p647_tools.py selftest`.
"""
import json
import math
import pathlib
import shutil
import tempfile

SHA, OTHER = '6' * 40, '5' * 40
AMD_A, AMD_B = 'AMD EPYC 7763 64-Core Processor', 'AMD EPYC 9V74 80-Core Processor'
INTEL = 'Intel(R) Xeon(R) 6975P-C'
NS = {'f': 100.0, 'fr': 96.0, 'ctl': 100.0, 'production': 110.0, 'mi': 105.0}


def expect(exc, fn, needle=''):
    try:
        fn()
    except exc as e:
        assert needle in str(e), (needle, str(e))
        return
    raise AssertionError('expected %s %r' % (exc.__name__, needle))


def put(d, name, text):
    (d / name).write_text(text, encoding='utf-8', newline='\n')


def dumps(rows):
    return ''.join(json.dumps(r, separators=(',', ':')) + '\n' for r in rows)


def records(P, judge, ns):
    out = []
    for case, rd, k, pos, arm in P.grid(judge):
        label = P.case_label(case)
        # the last round is slow: the minimum of the rounds must ignore it
        value = ns.get(arm, NS[arm]) * (3.0 if rd == 5 and arm == 'fr' else 1.0)
        value *= 1 + 0.001 * rd
        r = {'arm': arm, 'case': label, 'round': rd, 'layout': k, 'position': pos,
             'binary': P.binary_name(judge, arm, k)}
        if judge == 'g1':
            r.update(judge_arm='sefer_default', scenario=case, seed=1, scale=1,
                     ops=P.T.OPS[case], checksum=P.T.CHECKSUMS[case],
                     ns_per_op=value, smaps_errors=0, binary_mode='feature_off',
                     peak_rss=200 << 20, end_rss=150 << 20, user_ms=80,
                     kernel_ms=20, compact_prefix=dict(P.T.COMPACT_EXPECTED))
            if arm == 'fr' and case in ('grow64', 'growmix'):
                r['peak_rss'] = 130 << 20
        else:
            r.update(judge_arm='mi' if arm == 'mi' else 'sefer', shape=case[0],
                     T=case[1], mode='time', variant='remote', timed_ns=int(value * 1e5),
                     checksum='1', trace_hash='fnv64:%016x' % case[1],
                     counts={'remote_free': P.PAYLOADS}, maxrss_kb=23000,
                     user_s=0.03, sys_s=0.01)
        out.append(r)
    return out


def synthetic(P, d, cls=AMD_A, run=1, job=1, attempt=1, trial=False, commit=SHA,
              rustc='rustc (synthetic)', ns=None, mt_ns=None):
    d.mkdir(parents=True)
    put(d, 'machine.txt', 'cpu_model: %s\nrun_id: %d\njob: %d\nrun_attempt: %d\n'
        'trial: %s\nsynthetic: NOT measured data\n'
        % (cls, run, job, attempt, 'true' if trial else 'false'))
    put(d, 'commit.txt', commit + '\n')
    put(d, 'tree.txt', '7' * 40 + '\n')
    put(d, 'cargo-lock.sha256', 'a' * 64 + '  Cargo.lock\n')
    put(d, 'rustc.txt', rustc + '\n')
    put(d, 'cargo-feature-lines.txt',
        'class-run-records = ["alloc-global", "sefer-segment?/class-run-records"]\n'
        'production = ["alloc-global"]\n'
        'production-fast = ["production", "small-lane-batch", "peak-retention"]\n')
    art, binaries, n = [], [], 0
    for judge, builds in P.JUDGE_BUILDS.items():
        for b in builds:
            for seed in range(1, P.LAYOUTS + 1):
                feats = {'f': 'production,production-fast',
                         'fr': 'class-run-records,production,production-fast',
                         'p': 'production'}[b]
                art.append('%s %s %d sefer_alloc %s\n' % (judge, b, seed, feats))
                art.append('%s %s %d sefer_segment %s\n' % (
                    judge, b, seed, 'class-run-records' if b == 'fr' else '-'))
                n += 1
                binaries.append('%s %s %d %064x\n' % (judge, b, seed, n))
    put(d, 'artifacts.txt', ''.join(art))
    put(d, 'binaries.txt', ''.join(binaries))
    base = {'ops': P.T.OPS['grow64'], 'checksum': P.T.CHECKSUMS['grow64']}
    put(d, 'activation.json', json.dumps({
        'f': dict(base, promote_calls=262144, refill_ir=180_000_000, total_ir=4_000_000_000),
        'fr': dict(base, promote_calls=0, refill_ir=117_000_000, total_ir=3_900_000_000)}))
    put(d, 'oracle.jsonl', dumps(
        {'case': P.CASE_NAME[c], 'arm': a, 'oracle': {
            'foreign_free_observed': P.PAYLOADS, 'foreign_free_consistent': True}}
        for c in P.CELLS for a in ('f', 'fr', 'production', 'mi')))
    put(d, 'g1.jsonl', dumps(records(P, 'g1', ns or {})))
    put(d, 'mt.jsonl', dumps(records(P, 'mt', mt_ns or {})))
    return d


def check_order(P):
    assert len(P.grid('g1')) == 1260 and len(P.grid('mt')) == 1200
    for judge in ('g1', 'mt'):
        arms, seen, first = P.JUDGE_ARMS[judge], {}, {}
        for case, rd, k, pos, arm in P.grid(judge):
            seen.setdefault((case, rd, k), []).append(arm)
            first[arm] = first.get(arm, 0) + (pos == 1)
        assert all(sorted(v) == sorted(arms) for v in seen.values())
        assert min(first.values()) > 0, first
    assert P.binary_name('g1', 'ctl', 3) == P.binary_name('g1', 'f', 3)
    assert P.binary_name('mt', 'mi', 3) == 'mt-p-3'


def check_job(P, td):
    good = synthetic(P, td / 'good')
    h, _ = P.load_job(good)
    for s in P.SCENARIOS:
        assert abs(h['ratio'][s, 'fr', 'f'] - math.log(0.96)) < 1e-12, s
        assert h['ratio'][s, 'ctl', 'f'] == 0.0
    c = P.CASE_NAME[P.CELLS[0]]
    assert abs(math.exp(h['ratio'][c, 'f', 'mi']) - 100 / 105) < 1e-6
    assert h['peak']['grow64', 'f'] - h['peak']['grow64', 'fr'] == 70 << 20

    def edit(name, old, new, count=1):
        def mutate(d):
            text = (d / name).read_text(encoding='utf-8')
            assert old in text, (name, old)
            put(d, name, text.replace(old, new, count))
        return mutate

    def drop(name, i=0):
        def mutate(d):
            lines = (d / name).read_text(encoding='utf-8').splitlines(True)
            del lines[i]
            put(d, name, ''.join(lines))
        return mutate

    cases = (
        (edit('cargo-feature-lines.txt', '"peak-retention"]', '"peak-retention", "class-run-records"]'),
         P.Void, 'already holds'),
        (edit('artifacts.txt', 'g1 f 1 sefer_segment -', 'g1 f 1 sefer_segment class-run-records'),
         P.Void, 'class-run-records wrong'),
        (edit('artifacts.txt', 'mt fr 2 sefer_segment class-run-records', 'mt fr 2 sefer_segment -'),
         P.Void, 'class-run-records wrong'),
        (edit('artifacts.txt', 'mt p 1 sefer_alloc production', 'mt p 1 sefer_alloc production,production-fast'),
         P.Void, 'feature set'),
        (drop('artifacts.txt'), P.Invalid, 'full build'),
        (edit('binaries.txt', '%064x' % 2, '%064x' % 1), P.Void, 'same binary'),
        (drop('binaries.txt'), P.Invalid, '60-row'),
        (edit('activation.json', '"promote_calls": 262144', '"promote_calls": 262143'),
         P.Void, 'promotions in f'),
        (edit('activation.json', '"promote_calls": 0', '"promote_calls": 1'), P.Void, 'in fr: 1'),
        # 2.4 instructions per block: below the bound of 2.5
        (edit('activation.json', '117000000', str(180_000_000 - int(2.4 * P.GROW64_BLOCKS))),
         P.Void, 'instructions per block'),
        (edit('oracle.jsonl', '"foreign_free_observed":262144', '"foreign_free_observed":1'),
         P.Void, 'another thread'),
        (drop('oracle.jsonl'), P.Invalid, 'oracle'),
        (drop('g1.jsonl', 7), P.Void, 'expected 1260'),
        (drop('mt.jsonl', 7), P.Void, 'expected 1200'),
        (edit('g1.jsonl', '"binary":"g1-f', '"binary":"g1-fr'), P.Void, 'ran binary'),
        (edit('g1.jsonl', '"judge_arm":"sefer_default"', '"judge_arm":"sefer"'),
         P.Invalid, 'wrong scenario'),
        (edit('g1.jsonl', '"checksum":', '"checksum":1'), P.Void, 'oracle failed'),
        (edit('g1.jsonl', '"round":1', '"round":2'), P.Invalid, 'out of order'),
        (edit('mt.jsonl', '"checksum":"1"', '"checksum":"2"'), P.Void, 'differs between'),
        (edit('mt.jsonl', '"remote_free":262144', '"remote_free":0'), P.Void, 'remote free'),
        (edit('mt.jsonl', '"maxrss_kb":23000', '"maxrss_kb":0'), P.Invalid, 'positive'),
    )
    for i, (mutate, exc, needle) in enumerate(cases):
        d = td / ('bad%d' % i)
        shutil.copytree(good, d)
        mutate(d)
        expect(exc, lambda: P.load_job(d), needle)
        shutil.rmtree(d)


def host(P, cls, ratio=0.96, ctl=None, over=None, peak=None, end=None):
    """A host summary; `over` sets single ratios {(case, num, den): value}."""
    h = {'class': cls, 'vendor': P.vendor(cls), 'ratio': {}, 'peak': {}, 'end': {},
         'cpu': {}}
    for c in list(P.SCENARIOS) + [P.CASE_NAME[x] for x in P.CELLS]:
        h['ratio'][c, 'fr', 'f'] = math.log(ratio)
        h['ratio'][c, 'ctl', 'f'] = math.log((ctl or {}).get(c, 1.0))
    for key, value in (over or {}).items():
        h['ratio'][key] = math.log(value)
    for s in P.SCENARIOS:
        drop = {'grow64': 66, 'growmix': 21}.get(s, 0)
        for key, extra in (('peak', peak), ('end', end)):
            h[key][s, 'f'] = 500 << 20
            h[key][s, 'fr'] = (500 - drop + (extra or {}).get(s, 0)) << 20
    return h


def hosts_of(P, amd=8, intel=2, **kw):
    return [host(P, AMD_A if i % 2 else AMD_B, **kw) for i in range(amd)] \
        + [host(P, INTEL, **kw) for _ in range(intel)]


def check_rules(P, R):
    ev = R.evaluate
    one = P.CASE_NAME[P.CELLS[0]]
    assert ev(hosts_of(P)) == 'GO'

    def with_ratio(case, value, vendor=None):
        hs = hosts_of(P)
        for h in hs:
            if vendor in (None, h['vendor']):
                h['ratio'][case, 'fr', 'f'] = math.log(value)
        return ev(hs)

    for case, go, nogo in (('grow64', 0.975, 0.985), ('growmix', 0.985, 0.995),
                           ('wild', 1.015, 1.015), ('large', 1.015, 1.015),
                           (one, 1.03, 1.03)):
        assert with_ratio(case, go - 1e-4, 'AMD') == 'GO', case
        assert with_ratio(case, nogo + 1e-4, 'AMD') == 'NO-GO', case
        if nogo > go:
            assert with_ratio(case, go + 1e-4, 'AMD') == 'UNDECIDED', case
    # Intel: point above 1.010 stops GO, never gives NO-GO
    assert with_ratio('phase', 1.0101, 'Intel') == 'UNDECIDED'
    assert with_ratio('phase', 1.0099, 'Intel') == 'GO'
    assert with_ratio('phase', 1.2, 'Intel') == 'UNDECIDED'
    assert with_ratio('grow64', 1.2, 'Intel') == 'GO'          # no Intel rule
    # an interval above the bound with the point below it is undecided
    hs = hosts_of(P)
    for i, h in enumerate(x for x in hs if x['vendor'] == 'AMD'):
        h['ratio']['grow64', 'fr', 'f'] = math.log(0.96 if i % 2 else 0.99)
    assert ev(hs) == 'UNDECIDED'
    # memory, every host: one bad host is enough
    for key, s, extra in (('peak', 'grow64', 12), ('peak', 'growmix', 10),
                          ('peak', 'wild', 2), ('end', 'large', 2)):
        hs = hosts_of(P)
        hs[0] = host(P, AMD_B, **{key: {s: extra}})
        assert ev(hs) == 'NO-GO', (key, s)
    hs = hosts_of(P)
    hs[0] = host(P, AMD_B, peak={'grow64': 11, 'growmix': 9, 'wild': 1},
                 end={'grow64': 500, 'large': 1})     # end of grow64 has no rule
    assert ev(hs) == 'GO'
    # the sidecar allowance follows the base's RSS: 1 GiB gives 1 + 2 MiB, no more
    for extra, want in ((2.9, 'GO'), (3.1, 'NO-GO')):
        hs = hosts_of(P)
        hs[0]['peak']['grow1k', 'f'] = 1024 << 20
        hs[0]['peak']['grow1k', 'fr'] = int((1024 + extra) * 2 ** 20)
        assert ev(hs) == want, extra
    # ctl/f: per pool, only where the pool has a time rule
    for vendor, case, value, want in (
            ('AMD', 'grow64', 1.011, 'UNDECIDED'), ('AMD', 'large', 0.989, 'UNDECIDED'),
            ('Intel', 'large', 1.011, 'UNDECIDED'), ('Intel', 'grow64', 1.05, 'GO'),
            ('AMD', one, 1.019, 'GO'), ('AMD', one, 1.021, 'UNDECIDED'),
            ('Intel', one, 1.05, 'GO')):
        hs = hosts_of(P)
        for h in hs:
            if h['vendor'] == vendor:
                h['ratio'][case, 'ctl', 'f'] = math.log(value)
        assert ev(hs) == want, (vendor, case, value)
    # one noisy host of eight does not move the pool
    hs = hosts_of(P)
    hs[0]['ratio']['large', 'ctl', 'f'] = math.log(1.017)
    assert ev(hs) == 'GO'
    assert R.shortfall(hosts_of(P)) == []
    assert R.shortfall(hosts_of(P, amd=7)) and R.shortfall(hosts_of(P, intel=1))
    assert R.shortfall([host(P, AMD_A) for _ in range(8)] + hosts_of(P, amd=0))


def check_decide(P, R):
    go = hosts_of(P)
    mid = hosts_of(P, ratio=0.98)          # grow64 above 0.975, not NO-GO
    nogo = hosts_of(P, ratio=1.05)
    few = hosts_of(P, amd=4, intel=1)
    d = lambda *b: R.decide(list(b))[:2]   # noqa: E731
    assert d(go) == ('GO', 1) and d(go, nogo) == ('GO', 1)
    assert d(nogo) == ('NO-GO', 1)
    assert d(mid)[0].startswith('PENDING') and 'undecided' in d(mid)[0]
    assert d(mid, mid) == ('UNDECIDED (final): stays opt-in', 2)
    assert d(mid, mid, go) == ('UNDECIDED (final): stays opt-in', 2)   # one extension
    assert d(mid, go * 3) == ('GO', 2)
    assert d(few)[0] == 'PENDING: dispatch one more batch (hosts)'
    assert d(few, few) == ('GO', 2)
    assert d(few, [], few) == ('GO', 3)
    assert d([], [], [])[0].startswith('UNDECIDED (final): host minimum')
    assert d([], [], few + few) == ('GO', 3)
    assert d([], [], mid)[0].startswith('PENDING')      # the 4th is the extension
    assert d([], [], mid, mid) == ('UNDECIDED (final): stays opt-in', 4)
    assert d([], [], [], go)[0].startswith('UNDECIDED (final): host minimum')


def check_series(P, R, td):
    """pack + digest: what counts and what is void."""
    art = td / 'art'
    plan = [(10, 1, dict(trial=True))]
    plan += [(20, i, dict(cls=AMD_A if i % 2 else AMD_B)) for i in range(1, 9)]
    plan += [(20, 9, dict(cls=INTEL)), (20, 10, dict(cls=INTEL)),
             (20, 11, dict(attempt=2)), (20, 12, dict(commit=OTHER)),
             (20, 13, dict(rustc='rustc other')), (20, 14, dict(ns={'fr': 300.0}))]
    # four more series dispatches: the fifth is beyond the cap
    plan += [(run, 1, {}) for run in (30, 40, 50, 60)]
    for run, job, kw in plan:
        d = art / ('p647-%d-%d-%d' % (run, job, kw.get('attempt', 1)))
        synthetic(P, d, run=run, job=job, **kw)
    lock = (art / 'p647-20-14-1' / 'activation.json')
    put(lock.parent, lock.name, lock.read_text().replace('"promote_calls": 0',
                                                         '"promote_calls": 5'))
    put(td, 'ledger.tsv', '10\t%s\tcompleted\tp647 trial x\n' % SHA + ''.join(
        '%d\t%s\tcompleted\tp647 series\n' % (r, SHA) for r in (20, 30, 40, 50, 60)))
    res = td / 'results'
    assert P.pack(art, td / 'ledger.tsv', res) == len(plan)
    pkg = R.load_package(res)
    why = {(j['run'], j['job']): j['reason'] for j in pkg['jobs'] if j['reason']}
    assert why[10, 1] == 'trial dispatch'
    assert why[20, 11].startswith('re-run attempt')
    assert why[20, 12].startswith('not the series commit')
    assert why[20, 13].startswith('tree, lock file or rustc')
    assert 'promotions in fr' in why[20, 14]
    assert why[60, 1].startswith('beyond the cap')
    assert len(why) == 6 and sum(1 for j in pkg['jobs'] if j['host']) == 13
    text = R.render(pkg)
    assert '## Decision\n\nGO\n' in text, text
    assert R.render(R.load_package(res)) == text
    assert len(R.csv(pkg).splitlines()) > 100
    put(res, 'dispatches.tsv', (res / 'dispatches.tsv').read_text() + '\n')
    expect(P.Invalid, lambda: R.load_package(res), 'manifest')


def check_parsers(P, td):
    """activation and artifacts read real tool formats."""
    cg = ('events: Ir\npositions: line\nfn=(1) main\n1 5\n'
          'cfn=(2) sefer_registry::x::refill_magazine_miss\ncalls=4 7\n+1 90\n'
          'fn=(2)\n9 60\ncfn=(3) a::leaf_classes::ClassLeaves::promote\ncalls=3 7\n'
          '+1 30\nfn=(3)\n9 30\ntotals: 95\n')
    got = P.callgrind_counts(cg, 'x\n{"ops": 8, "checksum": 9}\n')
    assert got == {'promote_calls': 3, 'refill_ir': 90, 'total_ir': 95, 'ops': 8,
                   'checksum': 9}, got

    def message(name, features):
        return json.dumps({'reason': 'compiler-artifact', 'features': features,
                           'target': {'name': name, 'kind': ['lib']}})
    put(td, 'msg.json', '\n'.join((message('sefer_alloc', ['production']),
                                   message('sefer_segment', []))) + '\n')
    P.artifacts('g1', 'p', 3, td / 'msg.json', td / 'art.txt')
    assert (td / 'art.txt').read_text() == \
        'g1 p 3 sefer_alloc production\ng1 p 3 sefer_segment -\n'
    put(td, 'msg.json', message('sefer_alloc', []) + '\n')
    expect(P.Invalid, lambda: P.artifacts('g1', 'p', 3, td / 'msg.json', td / 'a2'),
           'lack')
    assert len(P.cell_id(P.CELLS[0])) == 64
    assert len({P.cell_id(c) for c in P.CELLS}) == 4


def run(P):
    import p647_rules
    R = p647_rules.bind(P)
    with tempfile.TemporaryDirectory() as tmp:
        td = pathlib.Path(tmp)
        check_order(P)
        check_job(P, td)
        check_rules(P, R)
        check_decide(P, R)
        check_series(P, R, td / 'series')
        check_parsers(P, td)
    print('p647 selftest ok')
    return 0
