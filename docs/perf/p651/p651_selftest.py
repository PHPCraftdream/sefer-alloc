#!/usr/bin/env python3
"""P651 selftest on synthetic data; every check has a counterfactual. Used
through p651_tools.py. Nothing here is measured data."""
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest.mock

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
    # task #671: the aligned, hand-off and fragmentation scenarios are
    # opt-in only.
    for name in ('aligned_128', 'aligned_64k', 'small_handoff', 'frag_mix'):
        need(B.check_scenarios(name) == [name], 'task #671 opt-in: %s' % name)
        need(name not in B.check_scenarios(''),
             'task #671 not a default scenario: %s' % name)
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


def exchange_inputs():
    """Task #668 + #671: the eight exchange scenario names are exact, opt-in,
    must not mix with G1 scenarios, and the P647 cell ids match p647_tools
    exactly (also for the task-#671 8/16-thread cells)."""
    need(sorted(B.EXCHANGE) == ['exchange_fixed64_t16', 'exchange_fixed64_t2',
                                'exchange_fixed64_t4', 'exchange_fixed64_t8',
                                'exchange_mixed_t16', 'exchange_mixed_t2',
                                'exchange_mixed_t4', 'exchange_mixed_t8'],
         'exchange names')
    need(B.EXCHANGE['exchange_fixed64_t2'] == ('fixed64', 2)
         and B.EXCHANGE['exchange_mixed_t4'] == ('mixed', 4)
         and B.EXCHANGE['exchange_fixed64_t8'] == ('fixed64', 8)
         and B.EXCHANGE['exchange_fixed64_t16'] == ('fixed64', 16)
         and B.EXCHANGE['exchange_mixed_t8'] == ('mixed', 8)
         and B.EXCHANGE['exchange_mixed_t16'] == ('mixed', 16),
         'exchange cells')
    for name in B.EXCHANGE:
        need(B.check_scenarios(name) == [name], 'exchange opt-in ' + name)
    need(B.check_scenarios(','.join(B.EXCHANGE)) == list(B.EXCHANGE),
         'all eight in ALLOWED order')
    refused(B.check_scenarios, 'wild,exchange_mixed_t2', text='must not be mixed')
    refused(B.check_scenarios, 'large_handoff,exchange_mixed_t2',
            text='must not be mixed')
    refused(B.check_scenarios, 'exchange_fixed64_t8,wild', text='must not be mixed')
    refused(B.check_scenarios, 'exchange_fixed64_t2 exchange_fixed64_t2',
            text='each once')
    need(not B.is_exchange(B.SCENARIOS) and not B.is_exchange([])
         and B.is_exchange(['exchange_mixed_t2']), 'is_exchange')
    p647 = _load('p651_st_p647', HERE.parents[0] / 'p647' / 'p647_tools.py')
    for name, cell in B.EXCHANGE_CELLS:
        need(B.mt_cell_id(name) == p647.cell_id(cell),
             'cell id matches P647 for ' + name)
        need(B.mt_cell_id(name) == B.mt_cell_id(name), 'cell id stable')
    argv = B.mt_argv('exchange_mixed_t4', 'mi', 5, 'time')
    need(argv[:8] == ['--case', 'xmalloc', '--variant', 'remote', '--shape',
                      'mixed', '--threads', '4'], 'argv head')
    need(argv[8:] == ['--arm', 'mi', '--seed', '5', '--mode', 'time',
                      '--cell-id', B.mt_cell_id('exchange_mixed_t4')],
         'argv tail')
    # task #671: the 16-thread cell carries its own shape, thread count and
    # P647 cell id on the same argv conventions.
    argv = B.mt_argv('exchange_fixed64_t16', 'sefer', 31, 'oracle')
    need(argv[:8] == ['--case', 'xmalloc', '--variant', 'remote', '--shape',
                      'fixed64', '--threads', '16'], 'argv head t16')
    need(argv[8:] == ['--arm', 'sefer', '--seed', '31', '--mode', 'oracle',
                      '--cell-id', B.mt_cell_id('exchange_fixed64_t16')],
         'argv tail t16')
    need(B.JUDGE_ARM_MT['mi'] == 'mi' and B.JUDGE_ARM_MT['base'] == 'sefer',
         'exchange judge arms')


def exchange_plan(td):
    """plan() refuses even or >31 seeds on an exchange dispatch (p321_mt_judge
    accepts only the odd seeds 1..31) while the odd defaults pass, and picks
    the p321_mt_judge example; G1 dispatches are untouched. resolve() is
    stubbed (read-only git rule): no repository is created."""
    repo = td / 'repo_ex'
    repo.mkdir()
    sha = 'a' * 40
    base = {'IN_BASE_REF': 'main', 'IN_HEAD_REF': 'main', 'IN_HOSTS': '1',
            'IN_OS': 'linux', 'IN_NOTE': 'trial', 'IN_BASE_FEATURES':
            'production', 'IN_HEAD_FEATURES': 'production'}
    with unittest.mock.patch.object(B, 'resolve', lambda cwd, ref: sha):
        out = B.plan(dict(base, IN_SCENARIOS='exchange_mixed_t2',
                          IN_SEEDS='1,3,5,7,9,11,13,15'), repo)
        need(out['example'] == 'p321_mt_judge', 'exchange example')
        out = B.plan(dict(base, IN_SCENARIOS='', IN_SEEDS=''), repo)
        need(out['example'] == 'g1_wild_judge', 'default example unchanged')
        for seeds in ('2,4', '33', '1,2'):
            refused(B.plan, dict(base, IN_SCENARIOS='exchange_mixed_t2',
                                 IN_SEEDS=seeds), repo, text='odd seeds 1..31')
        need(B.plan(dict(base, IN_SCENARIOS='exchange_fixed64_t2',
                         IN_SEEDS='1,3,5,7,9,11,13,15'), repo)['seeds']
             == '1 3 5 7 9 11 13 15', 'odd exchange seeds pass')


def exjob(d, windows=False, edit=None, head_mem=100, speed=0.9,
          order_schema=B.LEGACY_ORDER_SCHEMA):
    """A Linux or Windows exchange job directory as the workflow leaves it,
    built through `collect_dir` (task #668)."""
    d.mkdir(parents=True)
    scen = list(B.EXCHANGE)
    spec = {'note': NOTE, 'os': 'windows' if windows else 'linux',
            'base_ref': 'main', 'head_ref': 'change', 'base_sha': 'a' * 40,
            'head_sha': 'b' * 40, 'base_features': 'production',
            'head_features': 'production', 'scenarios': scen,
            'lock_a': 'c' * 64, 'lock_b': 'c' * 64, 'rustc': 'rustc 1\n'}
    if order_schema in B.COPY_SCHEMAS:
        spec.update(order_schema=order_schema, seeds=[1, 3, 5, 7, 9, 11, 13, 15])
    B.write(d / 'spec.json', json.dumps(spec))
    B.write(d / 'machine.txt', 'cpu_model: Test CPU\nrun_id: 1\nrun_attempt: '
            '1\nhost: 1\ndispatch_note: %s\n' % NOTE)
    rows = []
    for b in B.BUILDS:
        for s in range(1, B.ROUNDS + 1):
            sha = hashlib.sha256(('%s%d' % (b, s)).encode()).hexdigest()
            rows.append('%s %d %s' % (b, s, sha)
                        + (' 0 %s 900 800 800' % sha[::-1] if windows else ''))
    B.write(d / 'layouts.txt', '\n'.join(rows) + '\n')
    B.write(d / 'diag.jsonl', ''.join(json.dumps(
        {'build': b, 'scenario': s, 'record': None,
         'error': 'exit 2: not a g1 scenario'}) + '\n'
        for b in B.BUILDS for s in scen))
    B.write(d / 'oracle.jsonl', ''.join(json.dumps(
        {'build': b, 'arm': a, 'scenario': s,
         'oracle': {'foreign_free_observed': B.MT_PAYLOADS,
                    'foreign_free_consistent': True},
         'counts': {'remote_free': B.MT_PAYLOADS, 'work_units': 262144},
         'checksum': '7', 'trace_hash': 'fnv64:' + 'a' * 16,
         'cell_id': B.mt_cell_id(s),
         # task #668 round 2: the native record identity run() keeps
         'case': 'xmalloc', 'variant': 'remote', 'shape': B.EXCHANGE[s][0],
         'T': B.EXCHANGE[s][1], 'mode': 'oracle', 'seed': '1'},
        sort_keys=True, separators=(',', ':')) + '\n'
        for b, a in B.MT_ORACLE_ARMS for s in scen))
    grid = B.grid(scen, order_schema)
    B.write(d / 'order.txt', ''.join('%s\t%d\t%d\t%s\n' % r for r in grid))
    out = []
    units = 262144
    for scenario, rd, pos, arm in grid:
        occ = B.arm_occurrence(rd, order_schema)[pos - 1]
        seed = B.seed_schedule(spec['seeds'], rd, occ) if 'seeds' in spec else 1
        factor = {'base': 1.0, 'base_again': 1.0, 'head': speed, 'mi': 0.8}[arm]
        mem = (head_mem if arm == 'head' else 100) * MIB
        rec = {'schema': 'p321/1', 'case': 'xmalloc', 'variant': 'remote',
               'shape': B.EXCHANGE[scenario][0], 'T': B.EXCHANGE[scenario][1],
               'arm': B.JUDGE_ARM_MT[arm], 'seed': str(seed),
               'cell_id': B.mt_cell_id(scenario), 'mode': 'time',
               'counts': {'alloc': units, 'free': units,
                          'remote_free': B.MT_PAYLOADS, 'write_ops': 8,
                          'work_units': units},
               'timed_ns': int(10 * factor * units
                               * (1 + rd / 1000 + pos / 100000)),
               'checksum': '7', 'trace_hash': 'fnv64:' + 'a' * 16}
        x = {'scenario': scenario, 'round': rd, 'position': pos, 'arm': arm,
             'binary': B.binary_label(arm, rd, order_schema)}
        if windows:
            x.update(peak_ws=mem, peak_commit=mem, cycles=9, user_100ns=20000,
                     kernel_100ns=30000)
        else:
            x.update(maxrss_kb=mem // 1024, user_s=0.001, sys_s=0.002)
        if edit:
            edit(x, rec, scenario, arm)
        x['stdout'] = 'RESULT x=1\n' + json.dumps(rec) + '\n'
        out.append(json.dumps(x))
    B.write(d / 'launches.jsonl', '\n'.join(out) + '\n')
    B.collect_dir(d)
    (d / 'launches.jsonl').unlink()


def exchange_jobs(td):
    """The exchange collect/reduce path: ratios, GNU-time peak memory on
    Linux, runner peak memory on Windows, and the fail-closed mutants (work,
    trace, cell, remote-free count, seed)."""
    d = td / 'ex_art' / 'ex_linux'
    exjob(d)
    j = B.load_job(d)
    need(abs(j['direct']['exchange_fixed64_t2']['ratio']['head/base'][0]
             - 0.9) < 1e-4, 'exchange ratio')
    balanced = td / 'ex_balanced'
    exjob(balanced, order_schema=B.ORDER_SCHEMA)
    direct = B.load_job(balanced)['direct']
    for scenario in B.EXCHANGE:
        ratios = direct[scenario]['ratio']
        for pair, expected in (('head/base', 0.9), ('head/mi', 1.125),
                               ('base/mi', 1.25), ('base_again/base', 1.0)):
            need(abs(ratios[pair][0] - expected) < 1e-4, scenario + ' ' + pair)
    # task #668 round 2: the archived oracle rows keep the native identity
    need(all(r['mode'] == 'oracle' and r['seed'] == '1'
             and r['case'] == 'xmalloc' and r['variant'] == 'remote'
             and r['shape'] == B.EXCHANGE[r['scenario']][0]
             and r['T'] == B.EXCHANGE[r['scenario']][1]
             and r['cell_id'] == B.mt_cell_id(r['scenario'])
             and r['arm'] == a
             for r, (b, a, s) in zip(
                 [json.loads(l) for l in
                  (d / 'oracle.jsonl').read_text(encoding='utf-8')
                  .splitlines()],
                 [(b, a, s) for b, a in B.MT_ORACLE_ARMS
                  for s in sorted(B.EXCHANGE)])),
         'archived oracle native identity')
    med = j['direct']['exchange_mixed_t4']['median']
    need(med['peak_rss']['head'] == 100 * MIB
         and med['user_ms']['mi'] == 1 and med['kernel_ms']['mi'] == 2,
         'GNU time counters')
    need(j['work']['exchange_mixed_t2'][1] == (262144, '7'),
         'exchange work identity')
    # the job survives pack + load_package; oracle.jsonl must be archived
    # (load_job refuses an exchange job without it)
    res = td / 'ex_pkg'
    R.pack(B, d.parent, res)
    B.write(res / R.LEDGER, '1\t%s\tcompleted\tp651 %s\n' % ('d' * 40, NOTE))
    pkg = R.load_package(B, res)
    need(pkg['jobs'] and not pkg['voids'] and not pkg['no_data'],
         'exchange package valid; oracle.jsonl archived')
    exjob(td / 'ex_win', windows=True)
    w = B.load_job(td / 'ex_win')['direct']['exchange_fixed64_t2']['median']
    need(w['peak_rss']['head'] == 100 * MIB
         and w['peak_commit']['head'] == 100 * MIB
         and w['cycles']['head'] == 9
         and w['user_ms']['base'] == 2 and w['kernel_ms']['base'] == 3,
         'runner counters, peak commit reported')

    def trace_drift(x, rec, scenario, arm):
        if arm == 'head':
            rec['trace_hash'] = 'fnv64:' + 'b' * 16

    def sum_drift(x, rec, scenario, arm):
        if arm == 'head' and scenario == 'exchange_fixed64_t2':
            rec['checksum'] = '8'

    def cell_drift(x, rec, scenario, arm):
        if arm == 'head':
            rec['mode'] = 'oracle'

    def shape_drift(x, rec, scenario, arm):
        if arm == 'head':
            rec['shape'] = 'fixed64'

    def remote_drift(x, rec, scenario, arm):
        if arm == 'head':
            rec['counts']['remote_free'] = 5

    def seed_drift(x, rec, scenario, arm):
        if arm == 'head':
            rec['seed'] = '2'

    # checksum/trace drift survives collect and fails in load_rows; cell,
    # remote-free and seed drift already fail closed in collect_dir
    for name, edit in (('ex_trace', trace_drift), ('ex_sum', sum_drift)):
        exjob(td / name, edit=edit)
        refused(B.load_job, td / name, text='different work')
    for name, edit, text in (('ex_cell', cell_drift, 'cell, arm or mode'),
                             ('ex_shape', shape_drift, 'cell, arm or mode'),
                             ('ex_remote', remote_drift, 'remote free count'),
                             ('ex_seed', seed_drift, 'judge seed')):
        refused(lambda d, edit=edit: exjob(d, edit=edit), td / name,
                text=text)
    # G1 jobs still need no oracle.jsonl (counterfactual: the required-file
    # set is exchange-only)
    exjob(td / 'ex_orc_missing')
    (td / 'ex_orc_missing' / 'oracle.jsonl').unlink()
    refused(B.load_job, td / 'ex_orc_missing', text='missing run file')
    # task #668 round 2: a timed trace_hash of None (or blank) must be
    # refused at archived load — `None == None` used to pass the
    # work-identity equality. The None case removes the field entirely.
    for name, drop, th in (('ex_trace_none', True, None),
                           ('ex_trace_blank', False, '   ')):
        exjob(td / name)
        rows = [json.loads(l) for l in (td / name / 'raw.jsonl')
                .read_text(encoding='utf-8').splitlines()]
        for r in rows:
            if drop:
                r.pop('trace_hash', None)
            else:
                r['trace_hash'] = th
        B.write(td / name / 'raw.jsonl', ''.join(
            json.dumps(r, sort_keys=True, separators=(',', ':')) + '\n'
            for r in rows))
        refused(B.load_job, td / name, text='timed record cell or trace')
    # the packed oracle evidence is fail-closed (in-memory counterfactuals);
    # round 2 adds the native-identity revalidation (trace, exact cell,
    # mode, seed) alongside the preexisting grid/checksum/remote mutants
    def swap_cell(rows):
        # task #668 round 2: swap JUST the cell_id between the fixed64 t2
        # and t4 rows — every other native field and checksum/trace stays,
        # so the regression fails if validation drops cell_id alone
        ids = {r['scenario']: r['cell_id'] for r in rows
               if r['scenario'] in ('exchange_fixed64_t2',
                                    'exchange_fixed64_t4')}
        for r in rows:
            if r['scenario'] == 'exchange_fixed64_t2':
                r['cell_id'] = ids['exchange_fixed64_t4']
            elif r['scenario'] == 'exchange_fixed64_t4':
                r['cell_id'] = ids['exchange_fixed64_t2']

    for name, edit_o, text in (
            ('ex_orc_grid', lambda rows: rows.pop(0), 'grid'),
            ('ex_orc_sum', lambda rows: rows[0].update(checksum='9'),
             'checksum or trace'),
            ('ex_orc_remote', lambda rows: rows[0]['counts']
             .update(remote_free=5), 'blocks on another'),
            ('ex_orc_trace', lambda rows: rows[0].pop('trace_hash'),
             'exact expected cell'),
            ('ex_orc_cell', swap_cell, 'exact expected cell'),
            ('ex_orc_mode', lambda rows: rows[0].update(mode='time'),
             'exact expected cell'),
            ('ex_orc_seed', lambda rows: rows[0].update(seed='2'),
             'exact expected cell'),
            ('ex_orc_arm', lambda rows: rows[0].update(arm='mi'), 'grid')):
        exjob(td / name)
        rows = [json.loads(l) for l in (td / name / 'oracle.jsonl')
                .read_text(encoding='utf-8').splitlines()]
        edit_o(rows)
        B.write(td / name / 'oracle.jsonl', ''.join(
            json.dumps(r, sort_keys=True, separators=(',', ':')) + '\n'
            for r in rows))
        refused(B.load_job, td / name, text=text)


def exchange_run(td, order_schema):
    """B.run in exchange mode with a synthetic B.launch/B.launch_mt (restored
    in finally): the warm-up is an untimed sefer oracle launch of every binary
    on the first cell, then one oracle launch per cell x judge arm x build is
    validated against the timed seed-1 record and saved to oracle.jsonl; every
    timed command carries the exact P647 argv with the schedule seed."""
    out = td / ('ex_run_' + order_schema)
    out.mkdir()
    seeds = [1, 3]
    scen = ['exchange_fixed64_t2', 'exchange_mixed_t16']
    spec = {'note': 'exchange run', 'os': 'linux', 'base_ref': 'main',
            'head_ref': 'change', 'base_sha': 'a' * 40, 'head_sha': 'b' * 40,
            'base_features': 'production', 'head_features': 'production',
            'scenarios': scen, 'seeds': seeds, 'lock_a': 'c' * 64,
            'lock_b': 'c' * 64, 'rustc': 'rustc 1\n'}
    balanced = order_schema in B.COPY_SCHEMAS
    suffix = '.exe' if sys.platform == 'win32' else ''
    bins = out / 'bins'
    bins.mkdir()
    if balanced:
        spec['order_schema'] = order_schema
        for build in B.BUILDS:
            for rd in range(1, B.ROUNDS + 1):
                (bins / (build + str(rd) + suffix)).write_bytes(build.encode())
    B.write(out / 'spec.json', json.dumps(spec))
    # layouts/machine as the workflow leaves them, so the produced directory
    # goes through collect_dir AND load_job below (the mocks must survive the
    # real validators, not just the launch capture)
    rows = []
    for b in B.BUILDS:
        for s in range(1, B.ROUNDS + 1):
            sha = hashlib.sha256(('%s%d' % (b, s)).encode()).hexdigest()
            rows.append('%s %d %s' % (b, s, sha))
    B.write(out / 'layouts.txt', '\n'.join(rows) + '\n')
    B.write(out / 'machine.txt', 'cpu_model: Test CPU\nrun_id: 7\n'
            'run_attempt: 1\nhost: 1\ndispatch_note: exchange run\n')
    real_launch, real_launch_mt = B.launch, B.launch_mt
    plain, timed = [], []
    inv = {v: k for k, v in B.EXCHANGE.items()}

    def mt_record(cmd, mode):
        get = lambda f: cmd[cmd.index(f) + 1]  # noqa: E731
        shape, threads, arm, seed = (get('--shape'), get('--threads'),
                                     get('--arm'), get('--seed'))
        scenario = inv[(shape, int(threads))]
        h = hashlib.sha256(('%s|%s|%s' % (shape, threads, seed)).encode()) \
            .hexdigest()
        rec = {'schema': 'p321/1', 'case': 'xmalloc', 'variant': 'remote',
               'shape': shape, 'T': int(threads), 'arm': arm, 'seed': seed,
               'cell_id': B.mt_cell_id(scenario), 'mode': mode,
               'counts': {'alloc': 262144, 'free': 262144,
                          'remote_free': B.MT_PAYLOADS, 'write_ops': 8,
                          'work_units': 262144},
               'timed_ns': 2621440, 'checksum': h[:8],
               'trace_hash': 'fnv64:' + h[:16]}
        if mode == 'oracle':
            rec['oracle'] = {'foreign_free_observed': B.MT_PAYLOADS,
                             'foreign_free_consistent': True}
        return rec

    def fake_launch(command):
        plain.append([str(c) for c in command])
        rec = mt_record([str(c) for c in command], 'oracle')
        return 0, (b'note\n' + json.dumps(rec).encode() + b'\n'), b'', None

    def fake_launch_mt(command):
        timed.append([str(c) for c in command])
        rec = mt_record([str(c) for c in command], 'time')
        return 0, (json.dumps(rec).encode() + b'\n'), b'', \
            {'maxrss_kb': 65536, 'user_s': 0.1, 'sys_s': 0.2}

    B.launch, B.launch_mt = fake_launch, fake_launch_mt
    try:
        B.run(bins, out)
    finally:
        B.launch, B.launch_mt = real_launch, real_launch_mt
    warm_n = len(B.ARMS if balanced else B.BUILDS) * B.ROUNDS
    oracle_n = len(B.MT_ORACLE_ARMS) * len(scen)
    need(len(plain) == warm_n + oracle_n, 'warm-up plus oracle launches')
    for cmd in plain[:warm_n]:
        need(cmd[1:] == B.mt_argv(scen[0], 'sefer', 1, 'oracle'),
             'warm-up oracle argv')
    seen_oracle = set()
    for cmd in plain[warm_n:]:
        need(cmd[1] == '--case' and '--mode' in cmd
             and cmd[cmd.index('--mode') + 1] == 'oracle', 'oracle argv')
        get = lambda c, f: c[c.index(f) + 1]  # noqa: E731
        seen_oracle.add((pathlib.Path(cmd[0]).name, get(cmd, '--shape'),
                         get(cmd, '--threads'), get(cmd, '--arm')))
    need(seen_oracle == {(b + '1' + suffix, shape, str(threads), a)
                         for b, a in B.MT_ORACLE_ARMS
                         for shape, threads in map(B.EXCHANGE.get, scen)},
         'oracle covers exactly the timed (build, judge arm) pairs per cell')
    need((out / 'oracle.jsonl').is_file()
         and len((out / 'oracle.jsonl').read_text(encoding='utf-8')
                 .splitlines()) == oracle_n, 'oracle.jsonl rows')
    # task #668 round 2: run() keeps the VALIDATED native identity in the
    # archived rows, not just the labels it launched with
    orc = [json.loads(l) for l in
           (out / 'oracle.jsonl').read_text(encoding='utf-8').splitlines()]
    need(all(r['case'] == 'xmalloc' and r['variant'] == 'remote'
             and r['shape'] == B.EXCHANGE[s][0] and r['T'] == B.EXCHANGE[s][1]
             and r['cell_id'] == B.mt_cell_id(s) and r['arm'] == a
             and r['mode'] == 'oracle' and r['seed'] == '1'
             for r, (b, a, s) in zip(
                 orc, [(b, a, s) for b, a in B.MT_ORACLE_ARMS
                       for s in scen])),
         'archived oracle rows carry the validated native identity')
    want = B.grid(scen, order_schema)
    need(len(timed) == len(want), 'one exchange launch per grid cell')
    occ = {}
    for cmd, (scenario, rd, pos, arm) in zip(timed, want):
        seed = B.seed_schedule(seeds, rd, occ.setdefault(
            rd, B.arm_occurrence(rd, order_schema))[pos - 1])
        label = (arm if balanced else B.ARM_BUILD[arm]) + str(rd)
        need(cmd[0] == str(bins / (label + suffix)), 'timed path ' + label)
        need(cmd[1:] == B.mt_argv(scenario, B.JUDGE_ARM_MT[arm], seed, 'time'),
             'timed argv %s r%d p%d' % (scenario, rd, pos))
    # the produced directory must pass collect AND the fail-closed validators
    need(B.collect_dir(out) == len(want), 'collect of the mocked run')
    # the exchange diag rows carry no record; both builds must be present
    # before the job loads
    B.diag(out, 'A', None)
    B.diag(out, 'B', None)
    j = B.load_job(out)
    need(abs(j['direct']['exchange_fixed64_t2']['ratio']['head/base'][0] - 1.0)
         < 1e-9 and j['direct']['exchange_fixed64_t2']['anchor_ok'],
         'mocked run loads and pairs')
    need(j['direct']['exchange_fixed64_t2']['median']['peak_rss']['base']
         == 65536 * 1024, 'GNU time peak in the mocked run')
    if balanced:
        return
    # counterfactuals (safe in-memory mutants): an oracle that does not
    # observe the remote frees stops the run, and so does an oracle checksum
    # that differs from the timed seed-1 record
    plain.clear()
    timed.clear()

    def fake_bad(command):
        plain.append([str(c) for c in command])
        rec = mt_record([str(c) for c in command], 'oracle')
        rec['oracle']['foreign_free_observed'] = 0
        rec['oracle']['foreign_free_consistent'] = False
        return 0, (json.dumps(rec).encode() + b'\n'), b'', None

    def fake_drift(command):
        plain.append([str(c) for c in command])
        rec = mt_record([str(c) for c in command], 'oracle')
        rec['checksum'] = '8'
        return 0, (json.dumps(rec).encode() + b'\n'), b'', None

    def fake_orc_mode(command):
        plain.append([str(c) for c in command])
        rec = mt_record([str(c) for c in command], 'oracle')
        rec['mode'] = 'time'
        return 0, (json.dumps(rec).encode() + b'\n'), b'', None

    def fake_orc_trace(command):
        plain.append([str(c) for c in command])
        rec = mt_record([str(c) for c in command], 'oracle')
        rec['trace_hash'] = None
        return 0, (json.dumps(rec).encode() + b'\n'), b'', None

    for fake, text in ((fake_bad, 'blocks on another'),
                       (fake_drift, 'checksum or trace'),
                       (fake_orc_mode, 'exact expected cell'),
                       (fake_orc_trace, 'exact expected cell')):
        B.launch, B.launch_mt = fake, fake_launch_mt
        try:
            refused(B.run, 'unused-bin-dir', out, text=text)
        finally:
            B.launch, B.launch_mt = real_launch, real_launch_mt
    # the exchange diag rows are written without any g1 launch; rebuild the
    # diag file from scratch with both builds and check the fresh contents
    plain.clear()
    (out / 'diag.jsonl').unlink()
    B.launch, B.launch_mt = fake_launch, fake_launch_mt
    try:
        B.diag(out, 'A', 'unused-bin')
        B.diag(out, 'B', 'unused-bin')
    finally:
        B.launch, B.launch_mt = real_launch, real_launch_mt
    need(not plain, 'exchange diag launches nothing')
    rows = [json.loads(l) for l in
            (out / 'diag.jsonl').read_text(encoding='utf-8').splitlines()]
    need(len(rows) == len(B.BUILDS) * len(scen) * len(seeds)
         and all(r['record'] is None and r.get('error') == 'skipped: an '
                 'exchange dispatch has no g1 activation launch'
                 for r in rows), 'exchange diag rows skipped')


def exchange_workflow():
    """The p651_pair.yml plumbing takes the judge example from the plan step,
    so an exchange dispatch builds p321_mt_judge and a default dispatch keeps
    g1_wild_judge; the diag (activation) build stays g1_wild_judge."""
    text = (HERE.parents[2] / '.github' / 'workflows' / 'p651_pair.yml') \
        .read_text(encoding='utf-8')
    need('example: ${{ steps.plan.outputs.example }}' in text
         and 'EXAMPLE: ${{ needs.plan.outputs.example }}' in text,
         'workflow example plumbing')
    need(text.count('"$EXAMPLE"') == 2, 'both build steps use the example')
    need(text.count('--example g1_wild_judge') == 1
         and 'internals bench-internals' in text,
         'diag build stays g1_wild_judge')


def seeded_control(td):
    """Task #694 (docs/perf/T694_SEEDED_CONTROL_AMENDMENT.md): with
    `seeded_control: 'job-geomean'` the control is the job base_again/base
    geometric mean over all seeds and rounds in the same window — the
    per-seed points are printed and decide nothing — and one top-up run with
    the same inputs is counted when a preregistered CPU class had fewer than
    three completed jobs in the first run."""
    S = _load('p651_st_series',
              HERE.parents[2] / 'tests' / 'p651_series.py')
    pre = {'seeds': [1, 2], 'cpu_classes': ['Test CPU'],
           'seeded_control': 'job-geomean'}
    # a seed-2 anchor of 1.02 fails that seed's point but sqrt(1.02 * 1) is
    # inside the window, so the amended job-level control holds and the
    # target gain 0.9 is judged: GO
    res = S.spackage(B, R, td, 'seeded_go',
                   [dict(host=h, anchor={2: 1.02}) for h in (1, 2, 3)],
                   prereg=dict(pre))
    w, pkg = S.word(R, B, res)
    j = pkg['jobs'][0]['direct']['wild']
    need(w == 'GO' and not pkg['voids'] and j['anchor_ok']
         and not j['seed_anchor_ok']['2'] and j['seed_anchor_ok']['1'],
         'seeded GO: job geomean decides, seed points do not')
    text = R.render(B, pkg)
    need('Amended control (task #694)' in text
         and 'top-up: refused' in text, 'render: refused top-up')
    # a seed-2 anchor of 1.10 leaves the job geomean above the window, the
    # scenario loses its anchor and the verdict is UNDECIDED
    res = S.spackage(B, R, td, 'seeded_und',
                   [dict(host=h, anchor={2: 1.10}) for h in (1, 2, 3)],
                   prereg=dict(pre))
    w, pkg = S.word(R, B, res)
    j = pkg['jobs'][0]['direct']['wild']
    need(w == 'UNDECIDED' and not j['anchor_ok']
         and not j['seed_anchor_ok']['2'],
         'seeded UNDECIDED: job geomean outside the window')
    need('top-up: refused' in R.render(B, pkg), 'render: refused top-up 2')
    # two jobs in the first run leave the single preregistered class short of
    # three, so a second run with the same note is counted and judged with
    # the first: GO over three jobs
    res = S.spackage(B, R, td, 'seeded_topup',
                   [dict(run=1, host=1), dict(run=1, host=2),
                    dict(run=2, host=1)], prereg=dict(pre))
    w, pkg = S.word(R, B, res)
    need(w == 'GO' and not pkg['voids'] and pkg['runs'] == [1, 2]
         and len(pkg['jobs']) == 3, 'top-up run counted')
    need(pkg['top_up'] and pkg['top_up']['eligible']
         and pkg['top_up']['first'] == 1 and pkg['top_up']['second'] == 2,
         'top-up decision recorded')
    text = R.render(B, pkg)
    need('Counted runs: 1, 2.' in text and 'top-up: counted (run 2)' in text,
         'render: counted top-up')
    # an existing second run is refused, and changes nothing, when the first
    # run already has three jobs - also when those three fail the control,
    # so timing can never buy a second run
    for name, anchor, want in (('refused_go', 1.0, 'GO'),
                               ('refused_und', 1.10, 'UNDECIDED')):
        first = [dict(run=1, host=h, anchor={2: anchor}) for h in (1, 2, 3)]
        res = S.spackage(B, R, td, 'seeded_' + name,
                         first + [dict(run=2, host=1)], prereg=dict(pre))
        w, pkg = S.word(R, B, res)
        need(w == want and pkg['runs'] == [1] and len(pkg['jobs']) == 3
             and not pkg['top_up']['eligible'], name + ': second run ignored')
        need('top-up refused: every preregistered' in R.render(B, pkg),
             name + ': refusal printed')
    # and two jobs that fail the control still get the top-up: count alone
    res = S.spackage(B, R, td, 'seeded_topup_bad',
                     [dict(run=1, host=1, anchor={2: 1.10}),
                      dict(run=1, host=2, anchor={2: 1.10}),
                      dict(run=2, host=1)], prereg=dict(pre))
    w, pkg = S.word(R, B, res)
    need(w == 'UNDECIDED' and pkg['runs'] == [1, 2] and len(pkg['jobs']) == 3
         and pkg['top_up']['eligible'], 'top-up granted by the count alone')


def run():
    with tempfile.TemporaryDirectory() as name:
        td = pathlib.Path(name)
        inputs()
        plan_in_a_repo(td)
        jobs_and_voids(td)
        digests(td)
        exchange_inputs()
        exchange_plan(td)
        exchange_jobs(td)
        exchange_run(td, B.LEGACY_ORDER_SCHEMA)
        exchange_run(td, B.ORDER_SCHEMA)
        exchange_run(td, B.PAIR_ORDER_SCHEMA)
        exchange_workflow()
        S = _load('p651_st_series',
                  HERE.parents[2] / 'tests' / 'p651_series.py')
        S.run({'B': B, 'R': R, 'need': need, 'refused': refused, 'td': td})
        seeded_control(td)
    print('p651 selftest: PASS (%d checks)' % CHECKS[0])
    return 0
