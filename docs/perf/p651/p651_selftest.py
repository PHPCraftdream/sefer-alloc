#!/usr/bin/env python3
"""P651 selftest on synthetic data; every check has a counterfactual. Used
through p651_tools.py. Nothing here is measured data."""
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = _load('p651_st_tools', 'p651_tools.py')
R = _load('p651_st_report', 'p651_report.py')
CHECKS = [0]
NOTE = 'selftest pair'
MIB = 1 << 20


def need(cond, what):
    CHECKS[0] += 1
    if not cond:
        raise AssertionError(what)


def refused(fn, *args, text=''):
    try:
        fn(*args)
    except (B.Void, B.Invalid) as e:
        need(text in str(e), 'wrong reason: %s' % e)
        return
    need(False, 'accepted: %r' % (args,))


def job(d, run=1, host=1, speed=0.9, windows=False, note=NOTE, attempt=1,
        head_mem=100, anchor=1.0, edit=None, cpu='Test CPU'):
    """A job directory as the workflow leaves it, built through `collect`."""
    d.mkdir(parents=True)
    scen = ['wild', 'large_dense']
    spec = {'note': note, 'os': 'windows' if windows else 'linux',
            'base_ref': 'main', 'head_ref': 'change', 'base_sha': 'a' * 40,
            'head_sha': 'b' * 40, 'base_features': 'production',
            'head_features': 'production', 'scenarios': scen,
            'lock_a': 'c' * 64, 'lock_b': 'c' * 64, 'rustc': 'rustc 1\n'}
    B.write(d / 'spec.json', json.dumps(spec))
    B.write(d / 'machine.txt', 'cpu_model: %s\nrun_id: %d\nrun_attempt: '
            '%d\nhost: %d\ndispatch_note: %s\n' % (cpu, run, attempt, host, note))
    rows = []
    for b in B.BUILDS:
        for s in range(1, B.ROUNDS + 1):
            sha = hashlib.sha256(('%s%d' % (b, s)).encode()).hexdigest()
            rows.append('%s %d %s' % (b, s, sha)
                        + (' 0 %s 900 800 800' % sha[::-1] if windows else ''))
    B.write(d / 'layouts.txt', '\n'.join(rows) + '\n')
    B.write(d / 'diag.jsonl', ''.join(json.dumps(
        {'build': b, 'scenario': s, 'record': {'seg_reserved': n,
                                               'ns_per_op': n * 7}}) + '\n'
        for b, n in (('A', 1), ('B', 2)) for s in scen))
    grid = B.grid(scen)
    B.write(d / 'order.txt', ''.join('%s\t%d\t%d\t%s\n' % r for r in grid))
    out = []
    for scenario, rd, pos, arm in grid:
        factor = {'base': 1.0, 'base_again': anchor, 'head': speed, 'mi': 0.8}[arm]
        mem = (head_mem if arm == 'head' else 100) * MIB
        rec = {'scenario': scenario, 'arm': B.JUDGE_ARM[arm], 'seed': 1,
               'scale': 1, 'ops': 1000, 'checksum': 7, 'peak_rss': mem,
               'end_rss': mem, 'smaps_errors': 0, 'faults': 5, 'user_ms': 1,
               'kernel_ms': 1, 'anon_huge_peak': 0,
               'ns_per_op': 10 * factor * (1 + rd / 1000 + pos / 100000),
               'compact_prefix': {'payload_start_bytes': 8192}}
        x = {'scenario': scenario, 'round': rd, 'position': pos, 'arm': arm,
             'binary': B.binary_label(arm, rd)}
        if windows:
            x.update(peak_ws=mem, peak_commit=mem, cycles=9, user_100ns=20000,
                     kernel_100ns=30000)
        if edit:
            edit(x, rec)
        x['stdout'] = 'RESULT x=1\n' + json.dumps(rec) + '\n'
        out.append(json.dumps(x))
    B.write(d / 'launches.jsonl', '\n'.join(out) + '\n')
    B.collect_dir(d)
    (d / 'launches.jsonl').unlink()


def package(td, name, jobs, prereg=None, ledger_extra=()):
    art, res = td / name / 'art', td / name / 'res'
    titles = {}
    for i, kw in enumerate(jobs):
        job(art / ('j%d' % i), **kw)
        titles[kw.get('run', 1)] = 'p651 ' + kw.get('note', NOTE)
    R.pack(B, art, res)
    B.write(res / R.LEDGER, ''.join(
        '%d\t%s\tcompleted\t%s\n' % (r, 'd' * 40, t)
        for r, t in list(titles.items()) + list(ledger_extra)))
    if prereg is not None:
        B.write(res / R.PREREG, json.dumps(dict(
            {'note': NOTE, 'os': 'linux', 'target': ['wild']}, **prereg)))
    return res


def word(res):
    pkg = R.load_package(B, res)
    return R.verdict(B, pkg)[0], pkg


def three(**kw):
    return [dict(host=h, **kw) for h in (1, 2, 3)]


def inputs():
    for ref in ('main', 'p648-alloc-frame-20261223', 'refs/x', 'a' * 40):
        need(B.check_ref(ref) == ref, ref)
    for ref in ('', '-x', '--upload-pack=x', 'a;b', 'a b', 'a..b', 'a$(x)',
                'a`x`', 'a/', 'a\nb', 'a.lock'):
        refused(B.check_ref, ref, text='ref')
    need(B.check_features('production, windows-64k-pages')
         == 'production windows-64k-pages', 'features')
    for f in ('', '-Zx', 'a;b', 'a/b', '$(x)', 'production internals', 'a\nb'):
        refused(B.check_features, f)
    need(B.check_scenarios('') == list(B.SCENARIOS), 'default scenarios')
    need('large_handoff' not in B.SCENARIOS
         and B.check_scenarios('') != ['large_handoff'],
         'large_handoff not a default scenario')
    need(B.check_scenarios('large_handoff') == ['large_handoff'], 'opt-in')
    need(B.check_scenarios('large_handoff,wild')
         == ['wild', 'large_handoff'], 'opt-in order')
    need(B.check_scenarios('large_dense,wild') == ['wild', 'large_dense'], 'order')
    refused(B.check_scenarios, 'wild wild')
    refused(B.check_scenarios, 'vec;rm')
    for n in ('', '"x', 'a\nb', '$(x)', 'x '):
        refused(B.check_note, n, text='note')
    for r in range(1, B.ROUNDS + 1):
        order = B.order_for_round(r)
        need(all(order.count(a) == B.PER_ROUND for a in B.ARMS), 'balance')


def plan_in_a_repo(td):
    repo = td / 'repo'
    repo.mkdir()

    def git(*a):
        subprocess.run(('git', '-C', str(repo), '-c', 'user.name=t', '-c',
                        'user.email=t@invalid', '-c', 'commit.gpgsign=false') + a,
                       check=True, capture_output=True)
    git('init', '-q')
    git('commit', '-q', '--allow-empty', '-m', 'x')
    git('update-ref', 'refs/remotes/origin/main', 'HEAD')
    env = {'IN_BASE_REF': 'main', 'IN_HEAD_REF': 'main', 'IN_HOSTS': '10',
           'IN_OS': 'windows', 'IN_NOTE': 'trial', 'IN_BASE_FEATURES':
           'production', 'IN_HEAD_FEATURES': 'production', 'IN_SCENARIOS': ''}
    out = B.plan(env, repo)
    need(out['same'] == 'true' and out['runner'] == 'windows-latest'
         and len(json.loads(out['hosts'])) == 10, 'plan')
    for key, bad in (('IN_HOSTS', '11'), ('IN_HOSTS', '0'), ('IN_OS', 'macos'),
                     ('IN_HEAD_REF', 'nope'), ('IN_NOTE', '')):
        refused(B.plan, dict(env, **{key: bad}), repo)


def jobs_and_voids(td):
    job(td / 'ok')
    j = B.load_job(td / 'ok')
    need(abs(j['direct']['wild']['ratio']['head/base'][0] - 0.9) < 1e-4, 'ratio')
    need(j['direct']['wild']['anchor_ok'], 'anchor')
    job(td / 'win', windows=True)
    w = B.load_job(td / 'win')['direct']['wild']['median']
    need(w['peak_commit']['head'] == 100 * MIB and w['kernel_ms']['mi'] == 3,
         'runner counters')

    def judge_differs(x, rec):
        if x['arm'] == 'head' and x['scenario'] == 'wild':
            rec['checksum'] = 8

    def ops_differ(x, rec):
        if x['arm'] == 'head':
            rec['ops'] = 1001

    def wrong_binary(x, rec):
        if x['arm'] == 'head':
            x['binary'] = 'A1'
    for name, edit, text in (('sum', judge_differs, 'different work'),
                             ('ops', ops_differ, 'different work'),
                             ('bin', wrong_binary, 'ran binary')):
        job(td / name, edit=edit)
        refused(B.load_job, td / name, text=text)
    rows = (td / 'ok' / 'layouts.txt').read_text().splitlines()
    rows[1] = 'A 2 ' + rows[0].split()[2]
    B.write(td / 'ok' / 'layouts.txt', '\n'.join(rows) + '\n')
    refused(B.load_job, td / 'ok', text='link orders')


def digests(td):
    res = package(td, 'go', three(), prereg={})
    need(word(res)[0] == 'GO', 'go')
    text = R.render(B, word(res)[1])
    need('## Verdict: GO' in text and '| wild | seg_reserved | 1 | 2 |' in text
         and '| wild | ns_per_op' not in text, 'digest text')
    need(R.render(B, R.load_package(B, res)) == text, 'deterministic')
    need(word(package(td, 'slow', three(speed=1.05), prereg={}))[0] == 'NO-GO',
         'slower head')
    need(word(package(td, 'flat', three(speed=1.001), prereg={}))[0]
         == 'UNDECIDED', 'target without a gain')
    need(word(package(td, 'few', [dict(host=1)], prereg={}))[0] == 'UNDECIDED',
         'one job')
    need(word(package(td, 'mem', three(head_mem=300), prereg={}))[0] == 'NO-GO',
         'memory guard')
    need(word(package(td, 'opt', three(head_mem=300), prereg={
        'kind': 'opt-in', 'target_bound': 0.97, 'memory': 'reported'}))[0]
        == 'GO', 'reported memory')
    need(word(package(td, 'optmi', three(), prereg={
        'kind': 'opt-in', 'target_bound': 1.10, 'target_ratio': 'head/mi'}))[0]
        == 'NO-GO', 'against mimalloc 1.125')
    w, pkg = word(package(td, 'anchor', three(anchor=1.2), prereg={}))
    need(w == 'UNDECIDED' and len(pkg['jobs']) == 3, 'anchor excluded')
    pkg = R.load_package(B, package(td, 'trial', three(note='trial x')))
    need(not pkg['jobs'] and len(pkg['voids']) == 3, 'trial is not evidence')
    pkg = R.load_package(B, package(td, 'rerun', [dict(attempt=2)]))
    need(not pkg['jobs'] and 'attempt' in pkg['voids'][0], 're-run')
    many = [dict(run=r) for r in (1, 2, 3)]
    pkg = R.load_package(B, package(td, 'cap', many, prereg={}, ledger_extra=[
        (0, 'p651 other')]))
    need(len(pkg['jobs']) == 2 and 'number of runs' in pkg['voids'][0], 'cap')
    pkg = R.load_package(B, package(td, 'nodata', three(), ledger_extra=[
        (9, 'p651 ' + NOTE)]))
    need(pkg['no_data'] == [9], 'run without data is listed')
    refused(R.load_package, B, package(td, 'key', three(),
                                       prereg={'typo': 1}), text='unknown')
    # one CPU class above the limit, the pool of both classes within it
    mixed = [dict(host=h, speed=0.85) for h in range(1, 7)] \
        + [dict(host=h, speed=1.05, cpu='Slow CPU') for h in (7, 8, 9)]
    for name, asked in (('quiet', False), ('warn', True)):
        w, pkg = word(package(td, name, mixed,
                              prereg={'class_warnings': asked}))
        text = R.render(B, pkg)
        need(w == 'GO' and ('- WARNING: ' in text) == asked, name)
    need(text.count('- WARNING: ') == 2
         and 'wild head/base point 1.05' in text, 'warned scenarios')
    refused(R.load_package, B, package(td, 'badflag', three(), prereg={
        'class_warnings': 1}), text='prereg.json')
    archive = next(res.glob('*.tar.gz'))
    archive.write_bytes(archive.read_bytes() + b'x')
    refused(R.load_package, B, res, text='sha256')


def run():
    with tempfile.TemporaryDirectory() as name:
        td = pathlib.Path(name)
        inputs()
        plan_in_a_repo(td)
        jobs_and_voids(td)
        digests(td)
        S = _load('p651_st_series',
                  HERE.parents[2] / 'tests' / 'p651_series.py')
        S.run({'B': B, 'R': R, 'need': need, 'refused': refused, 'td': td})
    print('p651 selftest: PASS (%d checks)' % CHECKS[0])
    return 0
