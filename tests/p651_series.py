#!/usr/bin/env python3
"""P651 seeded-series selftest on synthetic data (task #659, finding O-8);
loaded by docs/perf/p651/p651_selftest.py with the shared check context.
Nothing here is measured data. Every check has a counterfactual mutant named
in its assertion message."""
import hashlib
import json
import pathlib

NOTE = 'seed pair'
SCEN = ['wild', 'realloc_x1p25']


def sjob(B, d, run=1, host=1, attempt=1, note=NOTE, cpu='Test CPU',
         seeds=(1, 2), speed=None, anchor=None, head_mem=100, scen=SCEN,
         edit=None, order_schema=None, same_commit=False):
    """A seeded job directory as the workflow leaves it, via `collect`.
    `speed`/`anchor` map seed -> head/base and base_again/base factor
    (default 0.9 and 1.0; float factors are fine — every recorded timing
    is a float, every count stays an integer); `seeds=None` builds a
    legacy job without seeds, and its diag rows carry no seed key."""
    speed, anchor = speed or {}, anchor or {}
    d.mkdir(parents=True)
    spec = {'note': note, 'os': 'linux', 'base_ref': 'main',
            'head_ref': 'change', 'base_sha': 'a' * 40, 'head_sha': 'b' * 40,
            'base_features': 'production', 'head_features': 'production',
            'scenarios': list(scen), 'lock_a': 'c' * 64, 'lock_b': 'c' * 64,
            'rustc': 'rustc 1\n'}
    if same_commit:
        spec['head_sha'] = spec['base_sha']
    if seeds:
        spec['seeds'] = list(seeds)
    if order_schema is not None:
        spec['order_schema'] = order_schema
    B.write(d / 'spec.json', json.dumps(spec))
    B.write(d / 'machine.txt', 'cpu_model: %s\nrun_id: %d\nrun_attempt: '
            '%d\nhost: %d\ndispatch_note: %s\n' % (cpu, run, attempt, host,
                                                   note))
    rows = []
    for b in B.BUILDS:
        for s in range(1, B.ROUNDS + 1):
            sha = hashlib.sha256(('%s%d' % (b, s)).encode()).hexdigest()
            rows.append('%s %d %s' % (b, s, sha))
    B.write(d / 'layouts.txt', '\n'.join(rows) + '\n')
    diag = []
    for b, n in (('A', 1), ('B', 2)):
        for s in scen:
            for seed in (seeds or [None]):
                row = {'build': b, 'scenario': s,
                       'record': {'seg_reserved': n, 'ns_per_op': n * 7}}
                if seeds:
                    row['seed'] = seed
                diag.append(row)
    B.write(d / 'diag.jsonl', ''.join(
        json.dumps(r, sort_keys=True) + '\n' for r in diag))
    grid = B.grid(scen, order_schema or B.LEGACY_ORDER_SCHEMA)
    B.write(d / 'order.txt', ''.join('%s\t%d\t%d\t%s\n' % r for r in grid))
    order_schema = order_schema or B.LEGACY_ORDER_SCHEMA
    out = []
    for scenario, rd, pos, arm in grid:
        seed = B.seed_schedule(
            seeds, rd, B.arm_occurrence(rd, order_schema)[pos - 1]) \
            if seeds else 1
        factor = {'base': 1.0, 'base_again': anchor.get(seed, 1.0),
                  'head': speed.get(seed, 0.9), 'mi': 0.8}[arm]
        mem = (head_mem if arm == 'head' else 100) * (1 << 20)
        rec = {'scenario': scenario, 'arm': B.JUDGE_ARM[arm], 'seed': seed,
               'scale': 1, 'ops': 1000, 'checksum': seed, 'peak_rss': mem,
               'end_rss': mem, 'smaps_errors': 0, 'faults': 5, 'user_ms': 1,
               'kernel_ms': 1, 'anon_huge_peak': 0,
               'ns_per_op': 10 * factor,
               'compact_prefix': {'payload_start_bytes': 8192}}
        x = {'scenario': scenario, 'round': rd, 'position': pos, 'arm': arm,
             'binary': B.binary_label(
                 arm, rd, order_schema or B.LEGACY_ORDER_SCHEMA)}
        if edit:
            edit(x, rec, seed)
        x['stdout'] = 'RESULT x=1\n' + json.dumps(rec) + '\n'
        out.append(json.dumps(x))
    B.write(d / 'launches.jsonl', '\n'.join(out) + '\n')
    B.collect_dir(d)
    (d / 'launches.jsonl').unlink()


def spackage(B, R, td, name, jobs, prereg=None):
    """Pack seeded jobs into a results dir with a ledger and an optional
    seeded prereg (note/os/target prefilled, max_runs defaults to 1)."""
    art, res = td / name / 'art', td / name / 'res'
    titles = {}
    for i, kw in enumerate(jobs):
        sjob(B, art / ('j%d' % i), **kw)
        titles[kw.get('run', 1)] = 'p651 ' + kw.get('note', NOTE)
    R.pack(B, art, res)
    B.write(res / R.LEDGER, ''.join(
        '%d\t%s\tcompleted\t%s\n' % (r, 'd' * 40, t)
        for r, t in sorted(titles.items())))
    if prereg is not None:
        B.write(res / R.PREREG, json.dumps(dict(
            {'note': NOTE, 'os': 'linux', 'target': ['wild']}, **prereg)))
    return res


def word(R, B, res):
    pkg = R.load_package(B, res)
    return R.verdict(B, pkg)[0], pkg


def schedule(ctx):
    """`check_seeds` defaults to the eight odd seeds 1,3,...,15 (distinct
    under seed | 1) and refuses a
    count that does not divide PER_ROUND or duplicates; the block schedule
    then matches an independent recomputation and gives every arm every seed
    equally often."""
    B, need, refused = ctx['B'], ctx['need'], ctx['refused']
    seeds = B.check_seeds('')
    need(seeds == [1, 3, 5, 7, 9, 11, 13, 15], 'odd default seeds')
    refused(B.check_seeds, '1 2 3', text='divide')
    refused(B.check_seeds, '2 2', text='distinct')
    refused(B.check_seeds, '2 3', text='collide under seed | 1')
    refused(B.spec_seeds, [2, 3], text='collide under seed | 1')
    need(B.check_seeds('2 4') == [2, 4], 'noncolliding evens accepted')
    need(B.spec_seeds([2, 4]) == [2, 4], 'noncolliding evens in spec')
    counts = {}
    for rd in range(1, B.ROUNDS + 1):
        order = B.order_for_round(rd)
        seen = {}
        occ_i = []
        for arm in order:
            seen[arm] = seen.get(arm, 0) + 1
            occ_i.append(seen[arm])
        for pos, arm in enumerate(order, 1):
            want = seeds[((occ_i[pos - 1] - 1) * len(seeds) // B.PER_ROUND
                          + rd - 1) % len(seeds)]
            got = B.seed_schedule(seeds, rd, B.arm_occurrence(rd)[pos - 1])
            need(want == got, 'schedule match %d %s' % (rd, arm))
            counts[(arm, got)] = counts.get((arm, got), 0) + 1
    need(all(v == B.ROUNDS * B.PER_ROUND // len(seeds)
             for v in counts.values()) and len(counts) == len(B.ARMS)
         * len(seeds), 'equal arm-seed representation')


def weighting(ctx):
    """Each (round, seed) cell counts with equal weight: with head factors
    0.5 and 2.0 the equal-weight pooled point is the geometric mean 1.0, not
    the launch-pooled arithmetic 1.25; each seed's own point is its factor."""
    B, R, need = ctx['B'], ctx['R'], ctx['need']
    d = ctx['td'] / 'weight'
    sjob(B, d, seeds=(1, 2), speed={1: 0.5, 2: 2.0})
    j = B.load_job(d)['direct']['wild']
    need(abs(j['ratio']['head/base'][0] - 1.0) < 1e-6, 'equal weight')
    need(abs(j['ratio']['head/base'][0] - 1.25) > 0.1, 'not launch-pooled')
    need(abs(j['per_seed']['1']['head/base'][0] - 0.5) < 1e-6, 'seed 1')
    need(abs(j['per_seed']['2']['head/base'][0] - 2.0) < 1e-6, 'seed 2')


def control(ctx):
    """The per-seed control gate is tight per seed: 1.02 is inside the wider
    legacy and pooled windows but outside SEED_CONTROL_WINDOW, so one seed
    at 1.02 fails that seed and the anchor while the other passes."""
    B, R, need = ctx['B'], ctx['R'], ctx['need']
    d = ctx['td'] / 'control'
    sjob(B, d, seeds=(1, 2), anchor={2: 1.02})
    x = B.load_job(d)['direct']['wild']
    need(not x['anchor_ok'] and not x['seed_anchor_ok']['2']
         and x['seed_anchor_ok']['1'], 'per-seed gate')


def drift(ctx):
    """Seed and arm work drift is caught per (scenario, seed): a checksum
    change on one arm of one seed voids that seed's work only, an ops drift
    is caught too, and a launch on a seed the schedule never names is
    refused outright."""
    B, refused = ctx['B'], ctx['refused']

    def sum_drift(x, rec, seed):
        if x['arm'] == 'head' and seed == 2:
            rec['checksum'] = 8

    def arm_drift(x, rec, seed):
        if x['arm'] == 'head':
            rec['ops'] = 1001

    def wrong_seed(x, rec, seed):
        if x['arm'] == 'head':
            rec['seed'] = 99

    for name, edit, text in (('drift1', sum_drift, 'wild seed 2'),
                             ('drift2', arm_drift, 'different work'),
                             ('drift3', wrong_seed, 'seed, checksum, scale')):
        sjob(B, ctx['td'] / name, edit=edit)
        refused(B.load_job, ctx['td'] / name, text=text)


def holdout(ctx):
    """`realloc_x1p25` is an allowed holdout scenario, kept in ALLOWED
    order; an unknown name is still refused."""
    B, need, refused = ctx['B'], ctx['need'], ctx['refused']
    need(B.check_scenarios('realloc_x1p25') == ['realloc_x1p25'], 'holdout')
    need(B.check_scenarios('wild,realloc_x1p25')
         == ['wild', 'realloc_x1p25'], 'holdout order')
    refused(B.check_scenarios, 'realloc_x1p25_x')


def classes(ctx):
    """Per-class judging: a failing class is not masked by the pool (NO-GO
    with every class outcome printed), an absent preregistered class is
    UNDECIDED, an empty or duplicate class list is refused, and the memory
    guard is global once with all class outcomes retained."""
    B, R, need, refused = ctx['B'], ctx['R'], ctx['need'], ctx['refused']
    td = ctx['td']
    pre = {'seeds': [1, 2], 'cpu_classes': ['Fast CPU', 'Slow CPU']}
    masked = [dict(host=h, cpu='Fast CPU', speed={1: 0.85, 2: 0.85})
              for h in range(1, 7)] \
        + [dict(host=h, cpu='Slow CPU', speed={1: 1.05, 2: 1.05})
           for h in (7, 8, 9)]
    w, pkg = word(R, B, spackage(B, R, td, 'masked', masked, prereg=dict(pre)))
    why = R.verdict(B, pkg)[1]
    need(w == 'NO-GO', 'failing class is not masked')
    need(any(r.startswith('Slow CPU: NO-GO') for r in why)
         and any('head/base point' in r for r in why),
         'failing class reason')
    need('Fast CPU: GO' in why, 'passing class still printed')
    absent = [dict(host=h, cpu='Fast CPU', speed={1: 0.85, 2: 0.85})
              for h in (1, 2, 3)]
    w, pkg = word(R, B, spackage(B, R, td, 'absent', absent,
                                 prereg=dict(pre)))
    need(w == 'UNDECIDED', 'absent class undecided')
    need(any(r.startswith('Slow CPU: UNDECIDED')
             for r in R.verdict(B, pkg)[1]), 'absent class reason')
    w, pkg = word(R, B, spackage(B, R, td, 'guard',
                                 [dict(host=1, cpu='Fast CPU', head_mem=300),
                                  dict(host=2, cpu='Fast CPU'),
                                  dict(host=3, cpu='Fast CPU'),
                                  dict(host=4, cpu='Slow CPU', head_mem=300),
                                  dict(host=5, cpu='Slow CPU'),
                                  dict(host=6, cpu='Slow CPU')],
                                 prereg=dict(pre, memory='guard')))
    why = R.verdict(B, pkg)[1]
    need(w == 'NO-GO' and why[0].startswith('memory rule broken in wild'),
         'global guard')
    need(why[0].count('memory rule broken') == 1 and 'Fast CPU: GO' in why,
         'guard once, classes retained')
    for name, given in (('empty', []), ('dup', ['Fast CPU', 'Fast CPU']),
                        ('type', [1])):
        refused(R.load_prereg, B, spackage(B, R, td, 'cls-' + name,
                 [dict(host=h) for h in (1, 2, 3)],
                 prereg=dict(pre, cpu_classes=given)),
                text='cpu_classes')


def runs_and_mismatch(ctx):
    """A seeded prereg counts its first run only (the default max_runs=1)
    and voids jobs whose seeds disagree with the preregistered ones."""
    B, R, need, refused = ctx['B'], ctx['R'], ctx['need'], ctx['refused']
    td = ctx['td']
    pre = {'seeds': [1, 2], 'cpu_classes': ['Fast CPU']}
    two = [dict(run=1, host=1, cpu='Fast CPU'),
           dict(run=2, host=1, cpu='Fast CPU')]
    pkg = R.load_package(B, spackage(B, R, td, 'cap1', two, prereg=dict(pre)))
    need(pkg['runs'] == [1] and len(pkg['jobs']) == 1
         and 'number of runs' in pkg['voids'][0], 'first run only')
    refused(R.load_prereg, B, spackage(B, R, td, 'cap2', two,
                                       prereg=dict(pre, max_runs=2)),
            text='max_runs')
    off = [dict(host=h, cpu='Fast CPU', seeds=(2, 4)) for h in (1, 2, 3)]
    pkg = R.load_package(B, spackage(B, R, td, 'mismatch', off,
                                     prereg=dict(pre)))
    need(not pkg['jobs'] and 'not the preregistered workload seeds'
         in pkg['voids'][0], 'seed mismatch')
    w, why = R.verdict(B, pkg)
    need(w == 'UNDECIDED' and any(r.startswith('Fast CPU: UNDECIDED')
                                  for r in why), 'no valid jobs undecided')
    none = [dict(host=h, cpu='Fast CPU', seeds=None) for h in (1, 2, 3)]
    pkg = R.load_package(B, spackage(B, R, td, 'noseeds', none,
                                     prereg=dict(pre)))
    need(not pkg['jobs'] and 'seeds are missing' in pkg['voids'][0],
         'seeded prereg needs seeded jobs')


def activation(ctx):
    """The activation table has one row per (build, scenario, seed) cell:
    five columns with int seeds for a seeded spec, four for a legacy spec."""
    B, R, need = ctx['B'], ctx['R'], ctx['need']
    td = ctx['td']
    pkg = R.load_package(B, spackage(B, R, td, 'act_seed',
                                     [dict(host=h) for h in (1, 2, 3)]))
    text = R.render(B, pkg)
    need('| scenario | seed | counter | base | head |' in text
         and '|---|---|---|---|---|' in text, 'seeded activation header')
    need('| wild | 1 | seg_reserved | 1 | 2 |' in text
         and '| wild | 2 | seg_reserved | 1 | 2 |' in text,
         'seeded activation rows')
    pkg = R.load_package(B, spackage(B, R, td, 'act_old',
                                     [dict(host=h, seeds=None)
                                      for h in (1, 2, 3)]))
    text = R.render(B, pkg)
    need('| scenario | counter | base | head |' in text
         and '| wild | seg_reserved | 1 | 2 |' in text
         and '| scenario | seed |' not in text, 'legacy activation header')


def reported(ctx):
    """Memory `reported` on a seeded prereg lists EVERY breach once per
    scenario — including jobs of classes that are not preregistered — and
    never changes the timing word, for GO, NO-GO and UNDECIDED alike."""
    B, R, need = ctx['B'], ctx['R'], ctx['need']
    pre = {'note': NOTE, 'os': 'linux', 'target': ['wild'],
           'seeds': [1, 2], 'cpu_classes': ['Fast CPU'], 'memory': 'reported'}
    jobs = [dict(host=h, cpu='Fast CPU') for h in (1, 2, 3)] \
        + [dict(host=4, cpu='Other CPU', head_mem=300)]
    res = spackage(B, R, ctx['td'], 'reported', jobs, prereg=dict(pre))

    def with_pre(over):
        B.write(res / R.PREREG, json.dumps(dict(pre, **over)))
        pkg = R.load_package(B, res)
        return R.verdict(B, pkg)[0], R.verdict(B, pkg)[1]

    w, why = with_pre({})
    breaches = [r for r in why if r.startswith('memory rule broken')]
    need(w == 'GO' and len(breaches) == 2
         and any('in wild ' in r for r in breaches)
         and any('in realloc_x1p25 ' in r for r in breaches)
         and any(r.startswith('Fast CPU: GO') for r in why),
         'reported: GO, exactly two breach messages')
    w, why = with_pre({'others_bound': 0.85})
    breaches = [r for r in why if r.startswith('memory rule broken')]
    need(w == 'NO-GO' and len(breaches) == 2
         and any(r.startswith('Fast CPU: NO-GO') for r in why),
         'reported: NO-GO keeps the breaches')
    w, why = with_pre({'cpu_classes': ['Fast CPU', 'Ghost CPU']})
    breaches = [r for r in why if r.startswith('memory rule broken')]
    need(w == 'UNDECIDED' and len(breaches) == 2
         and any(r.startswith('Ghost CPU: UNDECIDED') for r in why),
         'reported: UNDECIDED keeps the breaches')


def order_schema_contract(ctx):
    """Transition balance and schema-marker compatibility use real grids/jobs."""
    B, need, refused = ctx['B'], ctx['need'], ctx['refused']
    schema = B.ORDER_SCHEMA
    grid = B.grid(SCEN, schema)
    need(len(grid) == len(SCEN) * B.ROUNDS * B.PER_ROUND * 4,
         'transition grid size')
    stream = [arm for scenario, rd, pos, arm in B.grid(['wild'], schema)]
    pairs = {(a, b): 0 for a in B.ARMS for b in B.ARMS}
    for a, b in zip(stream, stream[1:]):
        pairs[a, b] += 1
    need(all(pairs[a, b] == (23 if (a, b) == ('mi', 'mi') else 24)
             for a in B.ARMS for b in B.ARMS),
         'transition coverage: 24 each, mi->mi 23')
    # The slowdown after `mi` outlasts one launch: the compared arms must meet
    # the same places and the same distances from the last `mi`.
    def exposure(order_schema):
        out = {a: ([], []) for a in B.ARMS[:3]}
        since = 0
        for _s, _r, pos, arm in B.grid(['wild'], order_schema):
            if arm == 'mi':
                since = 0
                continue
            since += 1
            out[arm][0].append(pos)
            out[arm][1].append(since)
        return [tuple(map(sorted, out[a])) for a in B.ARMS[:3]]
    now = exposure(schema)
    need(now[0] == now[1] == now[2], 'equal places and distances from mi')
    fixed = exposure(B.PAIR_ORDER_SCHEMA)
    need(fixed[0] != fixed[1] and fixed[0] != fixed[2],
         'the exposure check rejects the fixed-place order')
    labels = {B.binary_label(arm, rd, schema)
              for rd in range(1, B.ROUNDS + 1) for arm in B.ARMS}
    old_labels = {B.binary_label(arm, rd, B.LEGACY_ORDER_SCHEMA)
                  for rd in range(1, B.ROUNDS + 1) for arm in B.ARMS}
    need(len(labels) == len(B.ARMS) * B.ROUNDS
         and labels.isdisjoint(old_labels), 'distinct transition binary labels')

    import sys

    td = ctx['td']
    out = td / 'transition-run'
    bins = out / 'bin'
    bins.mkdir(parents=True)
    B.write(out / 'spec.json', json.dumps({'scenarios': SCEN,
                                           'order_schema': schema}))
    suffix = '.exe' if sys.platform == 'win32' else ''
    files = []
    for build in 'AB':
        for rd in range(1, B.ROUNDS + 1):
            name = build + str(rd)
            src = bins / (name + suffix)
            src.write_bytes(name.encode())
            src.chmod(0o755)
            files.append(src)

    timed = []

    def fake_launch(cmd):
        if cmd[-1] == '1':
            timed.append((pathlib.Path(cmd[0]), cmd[1], cmd[2]))
        return 0, b'', b'', None

    original = B.launch
    try:
        B.launch = fake_launch
        B.run(bins, out)
    finally:
        B.launch = original
    need(timed == [(bins / (B.binary_label(arm, rd, schema) + suffix),
                    scenario, B.JUDGE_ARM[arm])
                   for scenario, rd, pos, arm in grid],
         'timed command paths and judge modes match grid')
    for rd in range(1, B.ROUNDS + 1):
        for arm in B.ARMS:
            path = bins / (B.binary_label(arm, rd, schema) + suffix)
            name = ('B' if arm == 'head' else 'A') + str(rd)
            src = bins / (name + suffix)
            need(not any(path.samefile(other) for other in files),
                 'arm copy aliases source or another arm')
            files.append(path)
            need(path.read_bytes() == name.encode()
                 and path.stat().st_mode == src.stat().st_mode,
                 'arm copy preserves build bytes and mode')
            for scenario in SCEN:
                need(timed.count((path, scenario, B.JUDGE_ARM[arm]))
                     == B.PER_ROUND, 'per-round timed arm count')

    new = td / 'transition'
    sjob(B, new, order_schema=schema, same_commit=True,
         speed={1: 1.0, 2: 1.0})
    loaded = B.load_job(new)
    need(all(loaded['direct'][s]['ratio']['head/base'][0] == 1.0
             for s in SCEN), 'synthetic null pair has unit head/base ratio')
    need(loaded['spec']['order_schema'] == schema
         and loaded['spec']['base_sha'] == loaded['spec']['head_sha']
         and loaded['spec']['base_features'] == loaded['spec']['head_features'],
         'seeded transition null pair loads')
    stripped = td / 'transition-stripped'
    sjob(B, stripped, order_schema=schema)
    spec_path = stripped / 'spec.json'
    spec = json.loads(spec_path.read_text(encoding='utf-8'))
    spec.pop('order_schema')
    B.write(spec_path, json.dumps(spec))
    refused(B.load_job, stripped, text='record out of order')

    legacy = td / 'legacy'
    sjob(B, legacy)
    need(B.load_job(legacy)['spec'].get('order_schema') is None,
         'missing marker is legacy')
    spec_path = legacy / 'spec.json'
    spec = json.loads(spec_path.read_text(encoding='utf-8'))
    spec['order_schema'] = 'unknown-schema'
    B.write(spec_path, json.dumps(spec))
    refused(B.load_job, legacy, text='unsupported order schema')

    marked_new = td / 'legacy-marked-new'
    sjob(B, marked_new)
    spec_path = marked_new / 'spec.json'
    spec = json.loads(spec_path.read_text(encoding='utf-8'))
    spec['order_schema'] = schema
    B.write(spec_path, json.dumps(spec))
    refused(B.load_job, marked_new, text='record out of order')


def source_contract(ctx):
    """`pathlib.Path(__file__)` locates the repo (tests/..); the judge source
    must still implement the P673 large_handoff contract: the P673 load
    constants, timer boundaries around only the hand-off loop, the joined
    free count checked against the step count, and non-idle arm dispatch."""
    need = ctx['need']
    ex = pathlib.Path(__file__).resolve().parents[1] / 'examples' \
        / 'g1_wild_judge'
    scn = (ex / 'scenarios.rs').read_text(encoding='utf-8')
    body = scn[scn.index('fn large_handoff'):
               scn.index('fn large_handoff') + 4000]
    need('const LIVE: usize = 1000' in body
         and 'const HANDOFF_SIZE: usize = 1 << 20' in body
         and '20_000.0 * scale' in body, 'P673 load constants')
    need(body.index('sync_channel') < body.index('Instant::now()')
         < body.index('for _ in 0..steps')
         < body.index('t.elapsed().as_nanos()')
         < body.index('consumer.join()'), 'timer covers only the loop')
    need('freed, steps' in body and 'assert_eq!' in body
         and 'joined free count' in body, 'joined free count')
    wkl = (ex / 'workloads.rs').read_text(encoding='utf-8')
    need('"large_handoff" => {' in wkl
         and 'scenarios::large_handoff::<A>' in wkl
         and 'idle_wall_ns = Some(loop_ns)' in wkl,
         'dispatches large_handoff')
    ent = (ex / 'arm_entry.rs').read_text(encoding='utf-8')
    need('a[1] != "large_handoff"' in ent and 'NOT an idle row' in ent,
         'large_handoff is not an idle row')


def run_diag(ctx):
    """B.run and B.diag with a synthetic B.launch (restored in finally): the
    actual command seed arguments match an independent recomputation of the
    schedule per arm and round for `wild` and the opt-in `large_handoff`, and
    the diagnostic rows carry every spec seed for BOTH diagnostic builds; no
    real binary is ever launched. The warm-up stays `wild`."""
    B, need = ctx['B'], ctx['need']
    out = ctx['td'] / 'rund'
    out.mkdir()
    seeds = [1, 3]
    scen = ['wild', 'large_handoff']
    spec = {'note': 'run diag', 'os': 'linux', 'base_ref': 'main',
            'head_ref': 'change', 'base_sha': 'a' * 40, 'head_sha': 'b' * 40,
            'base_features': 'production', 'head_features': 'production',
            'scenarios': scen, 'seeds': seeds, 'lock_a': 'c' * 64,
            'lock_b': 'c' * 64, 'rustc': 'rustc 1\n'}
    B.write(out / 'spec.json', json.dumps(spec))
    real = B.launch
    cmds, dcms = [], []

    def fake_run(command):
        cmds.append([str(c) for c in command])
        return 0, b'', b'', None

    def fake_diag(command):
        dcms.append([str(c) for c in command])
        return 0, b'{"seg_reserved": 1}\n', b'', None

    B.launch = fake_run
    try:
        B.run('unused-bin-dir', out)
    finally:
        B.launch = real
    want = B.grid(scen)
    need(len(cmds) == len(B.BUILDS) * B.ROUNDS + len(want),
         'warm-up plus timed launches')
    warm = cmds[:len(B.BUILDS) * B.ROUNDS]
    need(all(c[1] == 'wild' and c[2] == 'sefer_default' and c[3] == '1'
             and c[4] == '0.001' for c in warm), 'warm-up commands')
    timed = cmds[len(B.BUILDS) * B.ROUNDS:]
    need(len(timed) == len(want), 'one command per grid cell')
    for cmd, (scenario, rd, pos, arm) in zip(timed, want):
        # independent recomputation of the arm occurrence within the round
        order = B.order_for_round(rd)
        seen = {}
        occ_i = []
        for a in order:
            seen[a] = seen.get(a, 0) + 1
            occ_i.append(seen[a])
        want_seed = seeds[((occ_i[pos - 1] - 1) * len(seeds) // B.PER_ROUND
                           + rd - 1) % len(seeds)]
        need(cmd[1] == scenario and cmd[2] == B.JUDGE_ARM[arm]
             and cmd[3] == str(want_seed) and cmd[4] == '1',
             'seed argument %s %s r%d' % (scenario, arm, rd))
    B.launch = fake_diag
    try:
        for build in B.BUILDS:
            B.diag(out, build, 'unused-bin')
    finally:
        B.launch = real
    rows = [json.loads(l) for l in
            (out / 'diag.jsonl').read_text(encoding='utf-8').splitlines()]
    cells = [(b, s, seed) for b in B.BUILDS for s in scen for seed in seeds]
    need(sorted((r['build'], r['scenario'], r['seed']) for r in rows)
         == sorted(cells), 'diag rows per build x scenario x seed')
    per_build = len(scen) * len(seeds)
    need(len(dcms) == len(cells)
         and sorted((d[1], d[3]) for d in dcms)
         == sorted((s, str(seed)) for _b in B.BUILDS
                   for s in scen for seed in seeds)
         and len(dcms) == 2 * per_build
         and all(d[2] == 'sefer_default' and d[4] == '1' for d in dcms),
         'diag command seed arguments')


def run(ctx):
    td = ctx['td'] / 'series'
    td.mkdir()
    ctx = dict(ctx, td=td)
    schedule(ctx)
    order_schema_contract(ctx)
    weighting(ctx)
    control(ctx)
    drift(ctx)
    holdout(ctx)
    classes(ctx)
    reported(ctx)
    runs_and_mismatch(ctx)
    activation(ctx)
    run_diag(ctx)
    source_contract(ctx)
    return 0
