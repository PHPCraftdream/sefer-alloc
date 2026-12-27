#!/usr/bin/env python3
"""P651 pair slot (task #590): is the `head` build faster than the `base` build?
Usage: docs/perf/P651_PAIR_SLOT_USAGE.md.

  plan                     validate the dispatch inputs (environment only)
  machine  --out DIR       machine.txt
  identity --base D --head D --out DIR      spec.json from clean checkouts
  diag     --build A|B --out DIR [--bin F]  one untimed run per scenario
  run      --bin-dir DIR --out DIR          the launch grid
  collect  --dir DIR       launches.jsonl -> raw.jsonl
  reduce   --dir DIR       validate one job, print its table
  pack     --art-root DIR --out-dir DIR     add job dirs to a results dir
  digest   --results DIR [--write FILE | --check FILE]
  selftest                 (p651_selftest.py)

CPU class, estimators, memory rule and archive format come from P626/P638, the
launch order and the Windows runner from P645, all as private instances.
Standard library only; run with `python -B -I -X utf8`.
"""
import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import statistics
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def _instance(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


P = _instance('p651_p638', HERE.parent / 'p638' / 'p638_tools.py')
Q = _instance('p651_p645', HERE.parent / 'p645' / 'p645_tools.py')
T, Invalid, Void = P.T, P.Invalid, P.Void

ARMS = ('base', 'base_again', 'head', 'mi')
ARM_BUILD = {'base': 'A', 'base_again': 'A', 'head': 'B', 'mi': 'A'}
JUDGE_ARM = {'base': 'sefer_default', 'base_again': 'sefer_default',
             'head': 'sefer_default', 'mi': 'mi'}
BUILDS = ('A', 'B')
ROUNDS, PER_ROUND = 12, 8                   # link orders; launches per arm
# O-8 fix (task #659): workload seeds (not linker seeds). Each arm sees every
# seed equally often in every round, so a (round, seed) cell pairs the arms on
# identical work. The number of seeds must divide PER_ROUND.
DEFAULT_SEEDS = (1, 3, 5, 7, 9, 11, 13, 15)  # odd: distinct under Rng(seed | 1)
SEED_CONTROL_WINDOW = (0.985, 1.015)        # per-seed anchor gate, inclusive
PAIRS = (('head', 'base'), ('head', 'mi'), ('base', 'mi'), ('base_again', 'base'))
SCENARIOS = tuple(T.SCENARIOS)
ALLOWED_SCENARIOS = SCENARIOS + ('large_dense', 'vecgrow', 'realloc_x2_cold',
                                 'realloc_x2_warm', 'realloc_x1p25',
                                 'large_handoff')  # task #670: opt-in only
KEEP = ('checksum', 'end_rss', 'ns_per_op', 'ops', 'peak_rss', 'scale',
        'scenario', 'seed', 'smaps_errors', 'user_ms', 'kernel_ms', 'faults',
        'anon_huge_peak', 'anon_huge_end')
MEDIANS = ('peak_rss', 'end_rss', 'peak_commit', 'faults', 'kernel_ms',
           'user_ms', 'anon_huge_peak', 'anon_huge_end', 'cycles')
SPEC_SERIES = ('note', 'os', 'base_sha', 'head_sha', 'base_features',
               'head_features', 'scenarios', 'lock_a', 'lock_b', 'rustc')
JOB_FILES = ('machine.txt', 'spec.json', 'layouts.txt', 'order.txt',
             'raw.jsonl', 'diag.jsonl')


# ------------------------------------------------------------------- inputs
def check_ref(ref):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._/-]{0,199}', ref or '') \
            or '..' in ref or '//' in ref or ref.endswith(('/', '.', '.lock')):
        raise Invalid('ref %r is not a plain branch, tag or commit id' % ref)
    return ref


def check_features(text):
    """Cargo feature names, separated by spaces or commas; returns them joined
    by one space."""
    names = [n for n in re.split(r'[ ,]+', (text or '').strip()) if n]
    if not names or len(text) > 300 or any(
            not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_-]*', n) for n in names):
        raise Invalid('features %r: expected feature names' % text)
    if {'internals', 'bench-internals'} & set(names):
        raise Invalid('a timed build must not have internals features')
    return ' '.join(names)


def check_scenarios(text):
    names = [n for n in re.split(r'[ ,]+', (text or '').strip()) if n] \
        or list(SCENARIOS)
    bad = [n for n in names if n not in ALLOWED_SCENARIOS]
    if bad or len(set(names)) != len(names):
        raise Invalid('scenarios %r: allowed are %s, each once'
                      % (text, ', '.join(ALLOWED_SCENARIOS)))
    return [s for s in ALLOWED_SCENARIOS if s in names]


def _no_seed_fold_collision(values):
    """The judge folds its seed through `Rng(seed | 1)`
    (examples/g1_wild_judge/enabled.rs:277), so two seeds with the same
    s | 1 are the SAME workload: reject them."""
    seen = {}
    for s in values:
        if s | 1 in seen:
            raise Invalid('seeds %r: %d and %d collide under seed | 1'
                          % (values, seen[s | 1], s))
        seen[s | 1] = s
    return values


def check_seeds(text):
    """Workload seeds: distinct positive integers written without leading
    zeros, at most PER_ROUND of them, their count must divide PER_ROUND
    (equal representation), and no two may collide under seed | 1; sorted."""
    parts = [p for p in re.split(r'[ ,]+', (text or '').strip()) if p] \
        or list(map(str, DEFAULT_SEEDS))
    if [p for p in parts if not re.fullmatch(r'[1-9][0-9]{0,5}', p)] \
            or len(set(parts)) != len(parts) \
            or PER_ROUND % len(parts):
        raise Invalid('seeds %r: distinct positive integers without leading '
                      'zeros, at most %d, and the count must divide %d'
                      % (text, PER_ROUND, PER_ROUND))
    return _no_seed_fold_collision(sorted(int(p) for p in parts))


def seed_schedule(seeds, rd, occ):
    """The workload seed of the `occ`-th launch (1..PER_ROUND) of one arm in
    round `rd`: the seeds in equal contiguous blocks over that arm's launch
    sequence, the block order rotated by round, so every arm and every round
    carries each seed equally often. `occ` is the occurrence index of the arm
    within order_for_round(rd) — never the global launch position."""
    return seeds[((occ - 1) * len(seeds) // PER_ROUND + rd - 1) % len(seeds)]


def arm_occurrence(rd):
    """The 1-based occurrence index of each position of the round order: the
    launch at position pos is the `arm_occurrence(rd)[pos - 1]`-th launch of
    its arm within the round."""
    seen, out = {}, []
    for arm in order_for_round(rd):
        seen[arm] = seen.get(arm, 0) + 1
        out.append(seen[arm])
    return out


def spec_seeds(seeds):
    """The canonical spec.json form of the seeds: a strict JSON list of
    integers — booleans are not integers here — distinct, positive, ascending,
    each in 1..999999, whose count divides PER_ROUND, with no two colliding
    under seed | 1."""
    if type(seeds) is not list or not seeds \
            or any(type(s) is not int or type(s) is bool for s in seeds) \
            or any(not 1 <= s <= 999999 for s in seeds) \
            or seeds != sorted(set(seeds)) or PER_ROUND % len(seeds):
        raise Invalid('spec seeds %r: a strict ascending list of distinct '
                      'integers 1..999999 whose count divides %d'
                      % (seeds, PER_ROUND))
    return _no_seed_fold_collision(seeds)


def check_note(note):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._,:#()/+=-]{0,99}', note or '') \
            or note != note.strip():
        raise Invalid('note %r: 1 to 100 plain characters are required' % note)
    return note


def _git(cwd, *args):
    return subprocess.run(('git', '-C', str(cwd)) + args, capture_output=True,
                          text=True, check=True).stdout.strip()


def resolve(cwd, ref):
    """40-hex commit id of a branch, tag or commit id of the fetched clone."""
    check_ref(ref)
    if re.fullmatch('[0-9a-f]{40}', ref):
        names = (ref,)
    else:
        names = ('refs/remotes/origin/' + ref, 'refs/tags/' + ref)
    for name in names:
        p = subprocess.run(['git', '-C', str(cwd), 'rev-parse', '--verify',
                            '--quiet', '--end-of-options', name + '^{commit}'],
                           capture_output=True, text=True)
        if p.returncode == 0:
            return p.stdout.strip()
    raise Invalid('ref %r is not in this repository' % ref)


def plan(env, cwd):
    base_sha = resolve(cwd, env.get('IN_BASE_REF', ''))
    head_sha = resolve(cwd, env.get('IN_HEAD_REF', ''))
    hosts = env.get('IN_HOSTS', '')
    if not re.fullmatch('[1-9]|10', hosts):
        raise Invalid('hosts %r: 1 to 10' % hosts)
    runner = {'linux': 'ubuntu-latest', 'windows': 'windows-latest'}.get(
        env.get('IN_OS', ''))
    if not runner:
        raise Invalid('os must be linux or windows')
    check_note(env.get('IN_NOTE', ''))
    seeds = check_seeds(env.get('IN_SEEDS', ''))
    return {'base_sha': base_sha, 'head_sha': head_sha,
            'same': 'true' if base_sha == head_sha else 'false',
            'base_features': check_features(env.get('IN_BASE_FEATURES', '')),
            'head_features': check_features(env.get('IN_HEAD_FEATURES', '')),
            'scenarios': ' '.join(check_scenarios(env.get('IN_SCENARIOS', ''))),
            'seeds': ' '.join(map(str, seeds)),
            'hosts': json.dumps(list(range(1, int(hosts) + 1))),
            'runner': runner}


# ------------------------------------------------------------ job side files
def write(path, text):
    pathlib.Path(path).write_text(text, encoding='utf-8', newline='\n')


def machine(env, out):
    if env.get('RUN_ATTEMPT') != '1':
        raise Invalid('a re-run attempt is never evidence; dispatch a new run')
    if sys.platform == 'win32':
        import winreg
        with winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k:
            cpu = winreg.QueryValueEx(k, 'ProcessorNameString')[0]
    else:
        cpu = next((l.split(':', 1)[1] for l in
                    pathlib.Path('/proc/cpuinfo').read_text().splitlines()
                    if l.startswith('model name')), '')
    if not cpu.strip():
        raise Invalid('CPU model is empty; the CPU class is undefined')
    import platform
    rows = [('cpu_model', cpu.strip()), ('cpu_vcpus', os.cpu_count()),
            ('os', platform.platform()),
            ('runner_image', '%s/%s' % (env.get('ImageOS'),
                                        env.get('ImageVersion'))),
            ('run_id', env['RUN_ID']), ('run_attempt', env['RUN_ATTEMPT']),
            ('host', env['HOST']), ('dispatch_note', env['IN_NOTE'])]
    pathlib.Path(out).mkdir(parents=True, exist_ok=True)
    write(pathlib.Path(out) / 'machine.txt',
          ''.join('%s: %s\n' % r for r in rows))


def identity(env, base, head, out):
    if any(k.upper().startswith(('WJ_', 'G1_')) for k in env):
        raise Invalid('forbidden judge environment variable')
    spec = {'note': check_note(env['IN_NOTE']), 'os': env['IN_OS'],
            'base_ref': env['IN_BASE_REF'], 'head_ref': env['IN_HEAD_REF'],
            'base_features': check_features(env['BASE_FEATURES']),
            'head_features': check_features(env['HEAD_FEATURES']),
            'scenarios': check_scenarios(env['SCENARIOS'])}
    if env.get('SEEDS'):
        spec['seeds'] = check_seeds(env['SEEDS'])
    for side, tag, d in (('base', 'a', base), ('head', 'b', head)):
        if _git(d, 'status', '--porcelain'):
            raise Invalid('dirty %s checkout' % side)
        sha = _git(d, 'rev-parse', 'HEAD')
        if sha != env[side.upper() + '_SHA']:
            raise Invalid('%s checkout is at %s' % (side, sha))
        spec[side + '_sha'] = sha
        spec['lock_' + tag] = hashlib.sha256(
            (pathlib.Path(d) / 'Cargo.lock').read_bytes()).hexdigest()
    rustc = [subprocess.run(['rustc', '-Vv'], cwd=d, capture_output=True,
                            text=True, check=True).stdout for d in (base, head)]
    if rustc[0] != rustc[1]:
        raise Invalid('base and head select different compilers')
    spec['rustc'] = rustc[0]
    write(pathlib.Path(out) / 'spec.json', json.dumps(spec, indent=1,
                                                      sort_keys=True) + '\n')


def binary_label(arm, rd):
    return '%s%d' % (ARM_BUILD[arm], rd)


def order_for_round(r):
    """The balanced P645 order (8 launches per arm), with this file's names."""
    return tuple(ARMS[Q.ARMS.index(a)] for a in Q.order_for_round(r))


def grid(scenarios):
    return [(s, r, pos, arm) for s in scenarios for r in range(1, ROUNDS + 1)
            for pos, arm in enumerate(order_for_round(r), 1)]


def launch(command):
    """(status, stdout, stderr, counters or None) of one fresh process."""
    if sys.platform == 'win32':
        return Q.RUN.launch(command)
    env = {k: os.environ[k] for k in ('PATH', 'HOME') if k in os.environ}
    p = subprocess.run(command, env=env, stdin=subprocess.DEVNULL,
                       capture_output=True)
    return p.returncode, p.stdout, p.stderr, None


def run(bin_dir, out):
    """The whole grid; stops at the first failed launch. Every binary is first
    started once, untimed."""
    bin_dir, out = pathlib.Path(bin_dir), pathlib.Path(out)
    spec = json.loads((out / 'spec.json').read_text(encoding='utf-8'))
    suffix = '.exe' if sys.platform == 'win32' else ''
    for b in BUILDS:
        for rd in range(1, ROUNDS + 1):
            status, _o, err, _c = launch([str(bin_dir / (b + str(rd) + suffix)),
                                          'wild', 'sefer_default', '1', '0.001'])
            if status:
                raise Invalid('warm-up %s%d exit %d: %s'
                              % (b, rd, status, err[-2000:]))
    rows = grid(spec['scenarios'])
    seeds = spec.get('seeds')
    write(out / 'order.txt', ''.join('%s\t%d\t%d\t%s\n' % r for r in rows))
    occ = {}
    with open(out / 'launches.jsonl', 'w', encoding='utf-8', newline='\n') as f:
        for scenario, rd, pos, arm in rows:
            seed = seed_schedule(seeds, rd, occ.setdefault(
                rd, arm_occurrence(rd))[pos - 1]) if seeds else 1
            label = binary_label(arm, rd)
            status, stdout, err, c = launch(
                [str(bin_dir / (label + suffix)), scenario, JUDGE_ARM[arm],
                 str(seed), '1'])
            if status:
                raise Invalid('%s r%d p%d %s seed %s exit %d: %s'
                              % (scenario, rd, pos, arm, seed, status,
                                 err[-2000:]))
            f.write(json.dumps(dict(
                c or {}, scenario=scenario, round=rd, position=pos, arm=arm,
                binary=label, stdout=stdout.decode('utf-8'))) + '\n')
    print('p651 run ok: %d launches' % len(rows))


def _record(stdout):
    lines = [l for l in stdout.replace('\r\n', '\n').split('\n')
             if l.startswith('{')]
    if len(lines) != 1:
        raise Invalid('judge stdout must hold one JSON line, got %d' % len(lines))
    return T.P608.strict_json(lines[0])


def diag(out, build, binary):
    """Untimed records of the `internals` build: activation evidence. A failure
    is recorded, not fatal."""
    out = pathlib.Path(out)
    spec = json.loads((out / 'spec.json').read_text(encoding='utf-8'))
    with open(out / 'diag.jsonl', 'a', encoding='utf-8', newline='\n') as f:
        seeds = spec.get('seeds') or [1]
        for s in spec['scenarios']:
            for seed in seeds:
                row = {'build': build, 'scenario': s, 'record': None}
                if seeds != [1] or spec.get('seeds'):
                    row['seed'] = seed
                if binary:
                    status, stdout, err, _c = launch(
                        [str(binary), s, 'sefer_default', str(seed), '1'])
                    if status:
                        row['error'] = 'exit %d: %s' % (
                            status, err[-300:].decode('utf-8', 'replace'))
                    else:
                        row['record'] = _record(stdout.decode('utf-8'))
                else:
                    row['error'] = 'the diagnostic build failed'
                f.write(json.dumps(row, sort_keys=True) + '\n')


def collect_dir(d):
    """order.txt + launches.jsonl -> raw.jsonl; fail closed."""
    d = pathlib.Path(d)
    spec = json.loads((d / 'spec.json').read_text(encoding='utf-8'))
    want = grid(spec['scenarios'])
    launches = (d / 'launches.jsonl').read_text(encoding='utf-8').splitlines()
    if len(launches) != len(want):
        raise Invalid('launches.jsonl holds %d rows' % len(launches))
    lines = []
    for (scenario, rd, pos, arm), line in zip(want, launches):
        x = T.P608.strict_json(line)
        if (x['scenario'], x['round'], x['position'], x['arm']) \
                != (scenario, rd, pos, arm):
            raise Invalid('launch out of order at %s r%d p%d' % (scenario, rd, pos))
        rec = _record(x['stdout'])
        if rec.get('scenario') != scenario or rec.get('arm') != JUDGE_ARM[arm]:
            raise Invalid('record scenario/arm mismatch')
        out = {k: rec[k] for k in KEEP if k in rec}
        if isinstance(rec.get('compact_prefix'), dict):
            out['payload_start'] = rec['compact_prefix'].get('payload_start_bytes')
        if 'peak_ws' in x:          # Windows: the runner's counters
            out.update(peak_rss=x['peak_ws'], peak_commit=x['peak_commit'],
                       cycles=x['cycles'],
                       user_ms=(x['user_100ns'] + 5000) // 10000,
                       kernel_ms=(x['kernel_100ns'] + 5000) // 10000)
        out.update(arm=arm, round=rd, position=pos, binary=x['binary'])
        lines.append(json.dumps(out, separators=(',', ':'), sort_keys=True))
    write(d / 'raw.jsonl', '\n'.join(lines) + '\n')
    return len(lines)


# ------------------------------------------------------------------ one job
def check_layouts(d, windows):
    """Twelve distinct link orders per build."""
    rows = [l.split() for l in
            (d / 'layouts.txt').read_text(encoding='utf-8').splitlines()]
    want = [(b, str(s)) for b in BUILDS for s in range(1, ROUNDS + 1)]
    width = 8 if windows else 3
    if any(len(r) != width for r in rows) or [tuple(r[:2]) for r in rows] != want:
        raise Invalid('layouts.txt is not the 24-row build x seed grid')
    for b in BUILDS:
        mine = [r for r in rows if r[0] == b]
        for i in (2, 4) if windows else (2,):
            if len({r[i] for r in mine}) != ROUNDS:
                raise Void('two link orders of build %s are the same' % b)
    if windows:
        for r in rows:
            pairs, good = int(r[6]), int(r[7])
            if pairs < Q.LAYOUT.ORDER_MIN_PAIRS \
                    or good < Q.LAYOUT.ORDER_MIN_SHARE * pairs:
                raise Void('binary %s%s: the /MAP order does not follow the '
                           'section names' % (r[0], r[1]))


def load_rows(d, scenarios, seeds=None):
    """The records of one job, checked against the grid and each other."""
    rows = [T.P608.strict_json(l) for l in
            (d / 'raw.jsonl').read_text(encoding='utf-8').splitlines()]
    want = grid(scenarios)
    if len(rows) != len(want):
        raise Void('expected %d records, got %d' % (len(want), len(rows)))
    work = {}
    occ = {}
    for r, (scenario, rd, pos, arm) in zip(rows, want):
        where = '%s r%d p%d' % (scenario, rd, pos)
        if (r.get('scenario'), r.get('round'), r.get('position'), r.get('arm')) \
                != (scenario, rd, pos, arm):
            raise Invalid('record out of order at ' + where)
        if r.get('binary') != binary_label(arm, rd):
            raise Void('%s ran binary %r' % (where, r.get('binary')))
        want_seed = seed_schedule(seeds, rd, occ.setdefault(
            rd, arm_occurrence(rd))[pos - 1]) if seeds else 1
        if type(r.get('seed')) is not int or r.get('seed') != want_seed \
                or r.get('checksum') is None or r.get('scale') != 1 \
                or r.get('smaps_errors') != 0:
            raise Invalid('seed, checksum, scale or smaps_errors at ' + where)
        for key, low in (('ns_per_op', 0), ('peak_rss', 0), ('ops', 0),
                         ('end_rss', -1)):
            if type(r.get(key)) not in (int, float) or not r[key] > low:
                raise Invalid('%s is %r at %s' % (key, r.get(key), where))
        work.setdefault((scenario, want_seed), set()).add(
            (r['ops'], r.get('checksum')))
    for (s, seed), found in work.items():
        if len(found) != 1:
            raise Void('the arms did different work in %s seed %s '
                       '(ops, checksum): %s' % (s, seed, sorted(found)))
    return rows


def reduce_rows(rows, scenarios, seeds=None):
    """Per scenario: paired ratios with a 95 % t interval, the anchor, per-arm
    medians, slow launches and the memory rule head against base.

    With `seeds` (a spec that carries them), every (round, seed) cell counts
    with equal weight: the cell ratio is the mean of the paired launches on the
    identical workload. The published interval is over ROUNDS values — the
    geometric mean of the within-round cell ratios of each round (one value
    per round), not over the individual cells. Each seed also gets its own
    interval over its ROUNDS cell ratios, and its own control gate: the
    base_again/base point within SEED_CONTROL_WINDOW, inclusive; with seeds,
    `anchor_ok` holds only when every seed's gate passes."""
    out = {}
    for s in scenarios:
        mine = {a: [r for r in rows if r['scenario'] == s and r['arm'] == a]
                for a in ARMS}
        cells = ([(rd, seed) for rd in range(1, ROUNDS + 1)
                  for seed in (seeds or [1])]
                 if seeds else [(rd, 1) for rd in range(1, ROUNDS + 1)])

        def cell_ratio(num, den, cell):
            rd, seed = cell
            m = {a: statistics.mean(r['ns_per_op'] for r in mine[a]
                                    if r['round'] == rd
                                    and r.get('seed', 1) == seed)
                 for a in (num, den)}
            return m[num] / m[den]

        ratio = {}
        per_seed = {}
        for num, den in PAIRS:
            ratio['%s/%s' % (num, den)] = T.geom_ci(
                [statistics.geometric_mean(cell_ratio(num, den, c)
                                           for c in cells
                                           if c[0] == rd)
                 for rd in range(1, ROUNDS + 1)]
                if seeds else [cell_ratio(num, den, (rd, 1))
                               for rd in range(1, ROUNDS + 1)])
            for seed in (seeds or [1]):
                per_seed.setdefault(str(seed), {})['%s/%s' % (num, den)] = \
                    T.geom_ci([cell_ratio(num, den, (rd, seed))
                               for rd in range(1, ROUNDS + 1)])
        if seeds:
            seed_ok = {k: SEED_CONTROL_WINDOW[0] <= v['base_again/base'][0]
                       <= SEED_CONTROL_WINDOW[1]
                       for k, v in per_seed.items()}
            anchor_ok = all(seed_ok.values())
        else:
            seed_ok, anchor_ok = None, \
                T.CONTROL_WINDOW[0] <= ratio['base_again/base'][0] \
                <= T.CONTROL_WINDOW[1]
        x = {'ratio': ratio, 'per_seed': per_seed, 'seed_anchor_ok': seed_ok,
             'anchor_ok': anchor_ok, 'median': {}, 'slow': {}}
        for a in ARMS:
            for key in MEDIANS:
                v = [r[key] for r in mine[a] if type(r.get(key)) is int]
                if v:
                    x['median'].setdefault(key, {})[a] = statistics.median(v)
            limit = P.SLOW_FACTOR * statistics.median(
                r['ns_per_op'] for r in mine[a])
            x['slow'][a] = [sum(r['ns_per_op'] > limit for r in mine[a]),
                            len(mine[a])]
        mem = T.P608.memory([r['peak_rss'] for r in mine['head']],
                            [r['peak_rss'] for r in mine['base']])
        x['breach'] = bool(mem['breach'])
        out[s] = x
    return out


def load_job(d):
    d = pathlib.Path(d)
    for name in JOB_FILES:
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    spec = json.loads((d / 'spec.json').read_text(encoding='utf-8'))
    seeds = spec.get('seeds')
    if seeds is None and 'seeds' in spec:
        raise Invalid('spec seeds: null is not a seed list; omit the key')
    if seeds is not None:
        seeds = spec_seeds(seeds)
    check_layouts(d, spec['os'] == 'windows')
    rows = load_rows(d, spec['scenarios'], seeds)
    return {'spec': spec, 'direct': reduce_rows(rows, spec['scenarios'], seeds),
            'work': {s: {seed: next(((r['ops'], r['checksum'])
                                     for r in rows if r['scenario'] == s
                                     and r.get('seed', 1) == seed), None)
                         for seed in (seeds or [1])}
                     for s in spec['scenarios']},
            'diag': [T.P608.strict_json(l) for l in
                     (d / 'diag.jsonl').read_text(encoding='utf-8').splitlines()]}


def render_job(d):
    j = load_job(d)
    seeds = j['spec'].get('seeds')
    out = ['| scenario | ' + ' | '.join('%s/%s' % p for p in PAIRS)
           + ' | anchor | head/base peak memory |',
           '|---|' + '---|' * (len(PAIRS) + 2)]
    for s, x in j['direct'].items():
        peak = x['median']['peak_rss']
        out.append('| %s | %s | %s | %.3f%s |' % (
            s, ' | '.join(P._ci(x['ratio']['%s/%s' % p]) for p in PAIRS),
            'ok' if x['anchor_ok'] else 'FAILED', peak['head'] / peak['base'],
            ' BREACH' if x['breach'] else ''))
    if seeds:
        out += ['', 'Per-seed ratios (equal-weight cells within a seed); the '
                'control is the base_again/base point in [%.3f, %.3f], '
                'inclusive.' % SEED_CONTROL_WINDOW, '',
                '| scenario | seed | ' + ' | '.join('%s/%s' % p for p in PAIRS)
                + ' | control |', '|---|---|' + '---|' * (len(PAIRS) + 1)]
        for s, x in sorted(j['direct'].items()):
            for seed in map(str, seeds):
                ps = x['per_seed'][seed]
                out.append('| %s | %s | %s | %s |' % (
                    s, seed,
                    ' | '.join(P._ci(ps['%s/%s' % p]) for p in PAIRS),
                    'ok' if x['seed_anchor_ok'][seed] else 'FAILED'))
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    for n in ('plan', 'selftest'):
        sub.add_parser(n)
    sub.add_parser('machine').add_argument('--out', required=True)
    x = sub.add_parser('identity')
    for o in ('--base', '--head', '--out'):
        x.add_argument(o, required=True)
    x = sub.add_parser('diag')
    x.add_argument('--build', required=True, choices=BUILDS)
    x.add_argument('--out', required=True)
    x.add_argument('--bin')
    x = sub.add_parser('run')
    for o in ('--bin-dir', '--out'):
        x.add_argument(o, required=True)
    for n in ('collect', 'reduce'):
        sub.add_parser(n).add_argument('--dir', required=True)
    x = sub.add_parser('pack')
    for o in ('--art-root', '--out-dir'):
        x.add_argument(o, required=True)
    x = sub.add_parser('digest')
    x.add_argument('--results', required=True)
    for o in ('--write', '--check'):
        x.add_argument(o)
    a = ap.parse_args()
    try:
        if a.mode == 'selftest':
            return _instance('p651_selftest', HERE / 'p651_selftest.py').run()
        if a.mode == 'plan':
            text = ''.join('%s=%s\n' % kv
                           for kv in plan(os.environ, '.').items())
            target = os.environ.get('GITHUB_OUTPUT')
            if target:
                with open(target, 'a', encoding='utf-8') as f:
                    f.write(text)
            sys.stdout.write(text)
        elif a.mode == 'machine':
            machine(os.environ, a.out)
        elif a.mode == 'identity':
            identity(os.environ, a.base, a.head, a.out)
        elif a.mode == 'diag':
            diag(a.out, a.build, a.bin)
        elif a.mode == 'run':
            run(a.bin_dir, a.out)
        elif a.mode == 'collect':
            print('p651 collect ok: %d records' % collect_dir(a.dir))
        elif a.mode == 'reduce':
            sys.stdout.write(render_job(a.dir))
        else:
            report = _instance('p651_report', HERE / 'p651_report.py')
            me = sys.modules[__name__]
            if a.mode == 'pack':
                print('p651 pack ok: %d jobs'
                      % report.pack(me, a.art_root, a.out_dir))
                return 0
            text = report.render(me, report.load_package(me, a.results))
            if a.check:
                ok = pathlib.Path(a.check).read_bytes() == text.encode('utf-8')
                print('p651 digest --check: ' + ('PASS' if ok else 'FAIL'))
                return 0 if ok else 1
            if a.write:
                write(a.write, text)
            else:
                sys.stdout.write(text)
    except (Void, Invalid) as e:
        print('P651: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
