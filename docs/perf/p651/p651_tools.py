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
import itertools
import json
import os
import pathlib
import re
import shutil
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
# Task #668: the P647 cell identity (canonical JSON map -> sha256), reused so
# the exchange launches carry the exact P647 `p321_mt_judge` cell ids.
P323 = _instance('p651_p323', HERE.parent / 'p323' / 'p323_driver.py')
T, Invalid, Void = P.T, P.Invalid, P.Void

# Used for new jobs. The slowdown after `mi` lasts several launches, so the
# three compared arms trade places over the rounds.
ORDER_SCHEMA = 'role-rotated'
PAIR_ORDER_SCHEMA = 'transition-balanced'  # T710-T712 only: places were fixed
LEGACY_ORDER_SCHEMA = 'p645-williams'
COPY_SCHEMAS = (ORDER_SCHEMA, PAIR_ORDER_SCHEMA)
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
                                 'large_handoff',  # task #670: opt-in only
                                 'aligned_128', 'aligned_64k',  # task #671
                                 'small_handoff',  # task #671: opt-in only
                                 'frag_mix',  # task #671: opt-in only
                                 # task #668: the P647 p321_mt_judge xmalloc
                                 # remote cells, opt-in only; a dispatch is
                                 # either all G1 or all exchange. Task #671
                                 # adds the 8- and 16-thread cells.
                                 'exchange_fixed64_t2', 'exchange_fixed64_t4',
                                 'exchange_fixed64_t8', 'exchange_fixed64_t16',
                                 'exchange_mixed_t2', 'exchange_mixed_t4',
                                 'exchange_mixed_t8', 'exchange_mixed_t16')
EXCHANGE_CELLS = (('exchange_fixed64_t2', ('fixed64', 2)),
                  ('exchange_fixed64_t4', ('fixed64', 4)),
                  ('exchange_fixed64_t8', ('fixed64', 8)),    # task #671
                  ('exchange_fixed64_t16', ('fixed64', 16)),  # task #671
                  ('exchange_mixed_t2', ('mixed', 2)),
                  ('exchange_mixed_t4', ('mixed', 4)),
                  ('exchange_mixed_t8', ('mixed', 8)),        # task #671
                  ('exchange_mixed_t16', ('mixed', 16)))      # task #671
EXCHANGE = dict(EXCHANGE_CELLS)
MT_PAYLOADS = 262144             # the P647 xmalloc fixed-work plan
# p321_mt_judge CLI arms (JUDGE_ARM's sefer_default is a g1_wild_judge arm).
JUDGE_ARM_MT = {'base': 'sefer', 'base_again': 'sefer', 'head': 'sefer',
                'mi': 'mi'}
KEEP_MT = ('case', 'cell_id', 'checksum', 'counts', 'mode', 'shape', 'T',
           'timed_ns', 'trace_hash', 'variant')
# (build, judge arm) pairs the timed grid actually runs — base, base_again and
# head are the same sefer judge arm; mi runs on the A build. The exchange
# oracle evidence covers exactly these, never a timed arm that does not exist.
MT_ORACLE_ARMS = (('A', 'sefer'), ('B', 'sefer'), ('A', 'mi'))
KEEP = ('checksum', 'end_rss', 'ns_per_op', 'ops', 'peak_rss', 'scale',
        'scenario', 'seed', 'smaps_errors', 'user_ms', 'kernel_ms', 'faults',
        'anon_huge_peak', 'anon_huge_end')
JOB_FILES = ('machine.txt', 'spec.json', 'layouts.txt', 'order.txt',
             'raw.jsonl', 'diag.jsonl')
# packed beside the G1 job files when present (task #668 exchange evidence)
EXTRA_JOB_FILES = ('oracle.jsonl',)
MEDIANS = ('peak_rss', 'end_rss', 'peak_commit', 'faults', 'kernel_ms',
           'user_ms', 'anon_huge_peak', 'anon_huge_end', 'cycles')
SPEC_SERIES = ('note', 'os', 'base_sha', 'head_sha', 'base_features',
               'head_features', 'scenarios', 'lock_a', 'lock_b', 'rustc')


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
    if any(n in EXCHANGE for n in names) \
            and any(n not in EXCHANGE for n in names):
        raise Invalid('scenarios %r: exchange scenarios run on p321_mt_judge '
                      'and must not be mixed with G1 scenarios in one '
                      'dispatch' % text)
    return [s for s in ALLOWED_SCENARIOS if s in names]


def is_exchange(scenarios):
    """True when every scenario of the dispatch is a p321 exchange cell."""
    return bool(scenarios) and all(s in EXCHANGE for s in scenarios)


def mt_cell_id(scenario):
    """The exact P647 cell id (p647_tools.cell_id) of the scenario's cell."""
    shape, threads = EXCHANGE[scenario]
    return hashlib.sha256(P323.canonical_json(P323.canonical_map(
        'xmalloc', 'remote', shape, threads, None))).hexdigest()


def mt_argv(scenario, judge_arm, seed, mode):
    """The P647 argv conventions (p647_tools.mt_argv), with this file's seed
    schedule and the P651 arms (sefer for base/base_again/head, mi for mi)."""
    shape, threads = EXCHANGE[scenario]
    return ['--case', 'xmalloc', '--variant', 'remote', '--shape', shape,
            '--threads', str(threads), '--arm', judge_arm, '--seed', str(seed),
            '--mode', mode, '--cell-id', mt_cell_id(scenario)]


def mt_identity_error(rec, scenario, judge_arm, seed, mode):
    """None, or why `rec` is not the exact expected exchange cell (task #668
    round 2): the native P321 record identity (case, variant, shape, T,
    cell_id, arm, mode, seed) must match the launch, and the trace_hash must
    be a nonempty non-whitespace string — never None (whose equality used to
    slip through the work-identity comparison). Shared by collect_dir, the
    live oracle acceptance in run() and the archived check_oracle_rows."""
    th = rec.get('trace_hash')
    if type(th) is not str or not th.strip():
        return 'trace_hash'
    shape, threads = EXCHANGE[scenario]
    if (rec.get('case'), rec.get('variant'), rec.get('shape'),
            rec.get('T'), rec.get('cell_id'), rec.get('mode'),
            rec.get('arm'), rec.get('seed')) \
            != ('xmalloc', 'remote', shape, threads, mt_cell_id(scenario),
                mode, judge_arm, str(seed)):
        return 'cell identity'
    return None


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


def arm_occurrence(rd, order_schema=LEGACY_ORDER_SCHEMA):
    """The 1-based occurrence index of each position of the round order: the
    launch at position pos is the `arm_occurrence(rd)[pos - 1]`-th launch of
    its arm within the round."""
    seen, out = {}, []
    for arm in order_for_round(rd, order_schema):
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
    scenarios = check_scenarios(env.get('IN_SCENARIOS', ''))
    seeds = check_seeds(env.get('IN_SEEDS', ''))
    if is_exchange(scenarios):
        # p321_mt_judge accepts only the odd seeds 1..=31 (seed_index =
        # (seed-1)/2, so distinct odd seeds are distinct workloads).
        bad = [s for s in seeds if s > 31 or s % 2 == 0]
        if bad:
            raise Invalid('seeds %r: p321_mt_judge accepts only the odd '
                          'seeds 1..31' % bad)
    return {'base_sha': base_sha, 'head_sha': head_sha,
            'same': 'true' if base_sha == head_sha else 'false',
            'base_features': check_features(env.get('IN_BASE_FEATURES', '')),
            'head_features': check_features(env.get('IN_HEAD_FEATURES', '')),
            'scenarios': ' '.join(scenarios),
            'seeds': ' '.join(map(str, seeds)),
            'example': 'p321_mt_judge' if is_exchange(scenarios)
                       else 'g1_wild_judge',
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
            'order_schema': ORDER_SCHEMA,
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


def binary_label(arm, rd, order_schema=LEGACY_ORDER_SCHEMA):
    if order_schema in COPY_SCHEMAS:
        return arm + str(rd)
    if order_schema != LEGACY_ORDER_SCHEMA:
        raise Invalid('unsupported order schema')
    return '%s%d' % (ARM_BUILD[arm], rd)


def order_for_round(r, order_schema=LEGACY_ORDER_SCHEMA):
    if order_schema in COPY_SCHEMAS:
        roles = ARMS
        if order_schema == ORDER_SCHEMA:
            perms = tuple(itertools.permutations(ARMS[:3]))
            roles = perms[(r - 1) % len(perms)] + ARMS[3:]
        return tuple(roles[i] for i in (3, 0, 0, 1, 0, 2, 0, 3,
                                        1, 1, 2, 1, 3, 2, 2, 3)) * 2
    if order_schema != LEGACY_ORDER_SCHEMA:
        raise Invalid('unsupported order schema')
    return tuple(ARMS[Q.ARMS.index(a)] for a in Q.order_for_round(r))


def grid(scenarios, order_schema=LEGACY_ORDER_SCHEMA):
    return [(s, r, pos, arm) for s in scenarios for r in range(1, ROUNDS + 1)
            for pos, arm in enumerate(order_for_round(r, order_schema), 1)]


def launch(command):
    """(status, stdout, stderr, counters or None) of one fresh process."""
    if sys.platform == 'win32':
        return Q.RUN.launch(command)
    env = {k: os.environ[k] for k in ('PATH', 'HOME') if k in os.environ}
    p = subprocess.run(command, env=env, stdin=subprocess.DEVNULL,
                       capture_output=True)
    return p.returncode, p.stdout, p.stderr, None


def launch_mt(command):
    """One fresh exchange launch, with memory counters. Linux: GNU time forks
    from a tiny process, so its %M is the peak RSS of the judge alone (the
    P647 convention, p647_tools.collect); Windows: the existing P645 runner
    counters (peak working set, commit, cycles, user/kernel)."""
    if sys.platform == 'win32':
        return Q.RUN.launch(command)
    env = {k: os.environ[k] for k in ('PATH', 'HOME') if k in os.environ}
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td) / 'time.txt'
        p = subprocess.run(
            ['/usr/bin/time', '-o', str(tmp), '-f', '%M %U %S'] + list(command),
            env=env, stdin=subprocess.DEVNULL, capture_output=True)
        counters = None
        if p.returncode == 0:
            try:
                rss, user, system = tmp.read_text(
                    encoding='utf-8').split()
                counters = {'maxrss_kb': int(rss), 'user_s': float(user),
                            'sys_s': float(system)}
            except (OSError, ValueError):
                counters = None
    return p.returncode, p.stdout, p.stderr, counters


def run(bin_dir, out):
    """The whole grid; stops at the first failed launch. Every binary is first
    started once, untimed."""
    bin_dir, out = pathlib.Path(bin_dir), pathlib.Path(out)
    spec = json.loads((out / 'spec.json').read_text(encoding='utf-8'))
    ex = is_exchange(spec['scenarios'])
    suffix = '.exe' if sys.platform == 'win32' else ''
    # The timed records of seed 1, kept for the oracle cross-check below
    # (identity, checksum and trace of the untimed oracle launches).
    timed_one = {}
    order_schema = spec.get('order_schema', LEGACY_ORDER_SCHEMA)
    rows = grid(spec['scenarios'], order_schema)
    if order_schema in COPY_SCHEMAS:
        for arm in ARMS:
            for rd in range(1, ROUNDS + 1):
                src = bin_dir / (ARM_BUILD[arm] + str(rd) + suffix)
                dst = bin_dir / (binary_label(arm, rd, order_schema) + suffix)
                with src.open('rb') as source, dst.open('xb') as target:
                    shutil.copyfileobj(source, target)
                shutil.copymode(src, dst)
    for b in (ARMS if order_schema in COPY_SCHEMAS else BUILDS):
        for rd in range(1, ROUNDS + 1):
            if ex:
                # Untimed oracle launch: the warm-up of every binary doubles
                # as the remote-free evidence (P647 oracle convention), on the
                # sefer arm (the mi arm shares the A build).
                cmd = [str(bin_dir / (b + str(rd) + suffix))] \
                    + mt_argv(spec['scenarios'][0], 'sefer', 1, 'oracle')
            else:
                cmd = [str(bin_dir / (b + str(rd) + suffix)),
                       'wild', 'sefer_default', '1', '0.001']
            status, stdout, err, _c = launch(cmd)
            if status:
                raise Invalid('warm-up %s%d exit %d: %s'
                              % (b, rd, status, err[-2000:]))
            if ex:
                rec = _record(stdout.decode('utf-8'))
                oracle = rec.get('oracle') or {}
                counts = rec.get('counts') or {}
                if oracle.get('foreign_free_observed') != MT_PAYLOADS \
                        or oracle.get('foreign_free_consistent') is not True \
                        or counts.get('remote_free') != MT_PAYLOADS:
                    raise Invalid('warm-up %s%d did not free %d blocks on '
                                  'another thread (oracle)' % (b, rd, MT_PAYLOADS))
    seeds = spec.get('seeds')
    write(out / 'order.txt', ''.join('%s\t%d\t%d\t%s\n' % r for r in rows))
    occ = {}
    with open(out / 'launches.jsonl', 'w', encoding='utf-8', newline='\n') as f:
        for scenario, rd, pos, arm in rows:
            seed = seed_schedule(seeds, rd, occ.setdefault(
                rd, arm_occurrence(rd, order_schema))[pos - 1]) if seeds else 1
            label = binary_label(arm, rd, order_schema)
            if ex:
                cmd = [str(bin_dir / (label + suffix))] + mt_argv(
                    scenario, JUDGE_ARM_MT[arm], seed, 'time')
                status, stdout, err, c = launch_mt(cmd)
            else:
                cmd = [str(bin_dir / (label + suffix)), scenario,
                       JUDGE_ARM[arm], str(seed), '1']
                status, stdout, err, c = launch(cmd)
            if status:
                raise Invalid('%s r%d p%d %s seed %s exit %d: %s'
                              % (scenario, rd, pos, arm, seed, status,
                                 err[-2000:]))
            if ex and seed == (seeds or [1])[0]:
                timed_one.setdefault((ARM_BUILD[arm], scenario,
                                      JUDGE_ARM_MT[arm]),
                                     _record(stdout.decode('utf-8')))
            f.write(json.dumps(dict(
                c or {}, scenario=scenario, round=rd, position=pos, arm=arm,
                binary=label, stdout=stdout.decode('utf-8'))) + '\n')
    if ex:
        # The untimed oracle evidence (P647 convention, p647_tools.oracle):
        # one launch per cell for every (build, judge arm) pair the timed
        # grid actually runs, on the first-seed layout-1 binary, saved to
        # oracle.jsonl. Time-mode counts are the fixed-work PLAN
        # (examples/p321_mt_judge/report.rs:186), never observed, so the
        # observed remote frees are proven only here; the oracle checksum and
        # trace_hash must equal the timed record of the same build, cell and
        # judge arm on the oracle seed (identical workload).
        oracle_seed = (seeds or [1])[0]
        with open(out / 'oracle.jsonl', 'w', encoding='utf-8',
                  newline='\n') as f:
            for b, judge_arm in MT_ORACLE_ARMS:
                for scenario in spec['scenarios']:
                    cmd = [str(bin_dir / (b + '1' + suffix))] + mt_argv(
                        scenario, judge_arm, oracle_seed, 'oracle')
                    status, stdout, err, _c = launch(cmd)
                    if status:
                        raise Invalid('oracle %s %s %s exit %d: %s'
                                      % (b, scenario, judge_arm, status,
                                         err[-2000:]))
                    rec = _record(stdout.decode('utf-8'))
                    oracle = rec.get('oracle') or {}
                    counts = rec.get('counts') or {}
                    if oracle.get('foreign_free_observed') != MT_PAYLOADS \
                            or oracle.get('foreign_free_consistent') \
                            is not True \
                            or counts.get('remote_free') != MT_PAYLOADS:
                        raise Invalid('oracle %s %s %s did not free %d '
                                      'blocks on another thread'
                                      % (b, scenario, judge_arm, MT_PAYLOADS))
                    err = mt_identity_error(rec, scenario, judge_arm,
                                            oracle_seed, 'oracle')
                    if rec.get('seed') != str(oracle_seed) or err:
                        raise Invalid('oracle %s %s %s is not the exact '
                                      'expected cell (%s)'
                                      % (b, scenario, judge_arm,
                                         err or 'seed'))
                    ref = timed_one.get((b, scenario, judge_arm))
                    if ref is None or (rec.get('checksum'),
                                       rec.get('trace_hash')) != \
                                       (ref.get('checksum'),
                                        ref.get('trace_hash')):
                        raise Invalid('oracle %s %s %s checksum or trace '
                                      'differs from the timed seed-%d '
                                      'record' % (b, scenario, judge_arm,
                                                  oracle_seed))
                    ident = {k: rec[k] for k in
                             ('case', 'variant', 'shape', 'T', 'cell_id',
                              'arm', 'mode', 'seed')}
                    f.write(json.dumps(dict(
                        build=b, scenario=scenario, oracle=oracle,
                        counts=counts, checksum=rec.get('checksum'),
                        trace_hash=rec.get('trace_hash'), **ident),
                        separators=(',', ':'), sort_keys=True) + '\n')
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
        if is_exchange(spec['scenarios']):
            # The exchange judge p321_mt_judge has no g1 activation launch;
            # the required diag file still carries one row per cell.
            for s in spec['scenarios']:
                for seed in seeds:
                    f.write(json.dumps(
                        {'build': build, 'scenario': s, 'seed': seed,
                         'record': None, 'error': 'skipped: an exchange '
                         'dispatch has no g1 activation launch'},
                        sort_keys=True) + '\n')
            return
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
    ex = is_exchange(spec['scenarios'])
    seeds = spec.get('seeds')
    order_schema = spec.get('order_schema', LEGACY_ORDER_SCHEMA)
    want = grid(spec['scenarios'], order_schema)
    launches = (d / 'launches.jsonl').read_text(encoding='utf-8').splitlines()
    if len(launches) != len(want):
        raise Invalid('launches.jsonl holds %d rows' % len(launches))
    lines = []
    occ = {}
    for (scenario, rd, pos, arm), line in zip(want, launches):
        x = T.P608.strict_json(line)
        if (x['scenario'], x['round'], x['position'], x['arm']) \
                != (scenario, rd, pos, arm):
            raise Invalid('launch out of order at %s r%d p%d' % (scenario, rd, pos))
        want_seed = seed_schedule(seeds, rd, occ.setdefault(
            rd, arm_occurrence(rd, order_schema))[pos - 1]) if seeds else 1
        rec = _record(x['stdout'])
        if ex:
            if rec.get('seed') != str(want_seed):
                raise Invalid('judge seed %r at %s r%d p%d'
                              % (rec.get('seed'), scenario, rd, pos))
            if mt_identity_error(rec, scenario, JUDGE_ARM_MT[arm],
                                 want_seed, 'time') == 'trace_hash':
                raise Invalid('missing or empty trace_hash at %s r%d p%d'
                              % (scenario, rd, pos))
            shape, threads = EXCHANGE[scenario]
            if (rec.get('case'), rec.get('variant'), rec.get('shape'),
                    rec.get('T'), rec.get('mode'), rec.get('cell_id')) \
                    != ('xmalloc', 'remote', shape, threads, 'time',
                        mt_cell_id(scenario)) \
                    or rec.get('arm') != JUDGE_ARM_MT[arm]:
                raise Invalid('record cell, arm or mode mismatch at '
                              '%s r%d p%d' % (scenario, rd, pos))
            counts = rec.get('counts') or {}
            if counts.get('remote_free') != MT_PAYLOADS:
                raise Invalid('remote free count at %s r%d p%d'
                              % (scenario, rd, pos))
            units, timed = counts.get('work_units'), rec.get('timed_ns')
            if type(units) is not int or units <= 0 \
                    or type(timed) not in (int, float) or not timed > 0:
                raise Invalid('work units or timed_ns at %s r%d p%d'
                              % (scenario, rd, pos))
            out = {k: rec[k] for k in KEEP_MT if k in rec}
            out['scenario'] = scenario
            out['seed'] = want_seed    # the judge record's seed is a string
            out['ops'] = units
            out['ns_per_op'] = timed / units
            if 'peak_ws' in x:         # Windows: the runner's counters
                out.update(peak_rss=x['peak_ws'], peak_commit=x['peak_commit'],
                           cycles=x['cycles'],
                           user_ms=(x['user_100ns'] + 5000) // 10000,
                           kernel_ms=(x['kernel_100ns'] + 5000) // 10000)
            elif x.get('maxrss_kb'):   # Linux: GNU time %M of the judge alone
                out['peak_rss'] = x['maxrss_kb'] * 1024
                out['user_ms'] = int(round(x['user_s'] * 1000))
                out['kernel_ms'] = int(round(x['sys_s'] * 1000))
            if type(out.get('peak_rss')) is not int or not out['peak_rss'] > 0:
                raise Invalid('peak_rss at %s r%d p%d' % (scenario, rd, pos))
        else:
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


def load_rows(d, scenarios, seeds=None, order_schema=LEGACY_ORDER_SCHEMA):
    """The records of one job, checked against the grid and each other."""
    rows = [T.P608.strict_json(l) for l in
            (d / 'raw.jsonl').read_text(encoding='utf-8').splitlines()]
    ex = is_exchange(scenarios)
    want = grid(scenarios, order_schema)
    if len(rows) != len(want):
        raise Void('expected %d records, got %d' % (len(want), len(rows)))
    work = {}
    occ = {}
    for r, (scenario, rd, pos, arm) in zip(rows, want):
        where = '%s r%d p%d' % (scenario, rd, pos)
        if (r.get('scenario'), r.get('round'), r.get('position'), r.get('arm')) \
                != (scenario, rd, pos, arm):
            raise Invalid('record out of order at ' + where)
        if r.get('binary') != binary_label(arm, rd, order_schema):
            raise Void('%s ran binary %r' % (where, r.get('binary')))
        want_seed = seed_schedule(seeds, rd, occ.setdefault(
            rd, arm_occurrence(rd, order_schema))[pos - 1]) if seeds else 1
        # The exchange record carries no `scale` or `smaps_errors` (the judge
        # has no smaps and no scale), so the seed/work checks differ.
        if (type(r.get('seed')) is not int or r.get('seed') != want_seed
                or r.get('checksum') is None
                or (not ex and (r.get('scale') != 1
                                or r.get('smaps_errors') != 0))):
            raise Invalid('seed, checksum, scale or smaps_errors at ' + where)
        for key, low in (('ns_per_op', 0), ('peak_rss', 0), ('ops', 0)) \
                + (() if ex else (('end_rss', -1),)):
            if type(r.get(key)) not in (int, float) or not r[key] > low:
                raise Invalid('%s is %r at %s' % (key, r.get(key), where))
        # task #668 round 2: the timed rows are revalidated at archived load
        # too — collect_dir saw them, but the archive is checked on its own.
        if ex:
            shape, threads = EXCHANGE[scenario]
            th = r.get('trace_hash')
            if (r.get('case'), r.get('variant'), r.get('shape'), r.get('T'),
                    r.get('cell_id'), r.get('mode')) \
                    != ('xmalloc', 'remote', shape, threads,
                        mt_cell_id(scenario), 'time') \
                    or type(th) is not str or not th.strip():
                raise Invalid('timed record cell or trace at ' + where)
        work.setdefault((scenario, want_seed), set()).add(
            (r['ops'], r['checksum'], r.get('trace_hash'))
            if ex else (r['ops'], r.get('checksum')))
    for (s, seed), found in work.items():
        if len(found) != 1:
            raise Void('the arms did different work in %s seed %s '
                       '(ops, checksum): %s' % (s, seed, sorted(found)))
    return rows


def reduce_rows(rows, scenarios, seeds=None, *, job_control=False):
    """Per scenario: paired ratios with a 95 % t interval, the anchor, per-arm
    medians, slow launches and the memory rule head against base.

    With `seeds` (a spec that carries them), every (round, seed) cell counts
    with equal weight: the cell ratio is the mean of the paired launches on the
    identical workload. The published interval is over ROUNDS values — the
    geometric mean of the within-round cell ratios of each round (one value
    per round), not over the individual cells. Each seed also gets its own
    interval over its ROUNDS cell ratios, and its own control gate: the
    base_again/base point within SEED_CONTROL_WINDOW, inclusive. By default
    with seeds, `anchor_ok` holds only when every seed's gate passes; with
    `job_control` (task #694, the seeded-control amendment) the job-level
    base_again/base point in SEED_CONTROL_WINDOW decides instead, like the
    no-seed gate."""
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
            anchor_ok = (SEED_CONTROL_WINDOW[0]
                         <= ratio['base_again/base'][0]
                         <= SEED_CONTROL_WINDOW[1]) if job_control \
                else all(seed_ok.values())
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


def check_oracle_rows(d, spec, rows):
    """The packed exchange oracle evidence (task #668): full build x cell x
    judge-arm grid, the observed remote frees, and checksum/trace equal to
    the timed record of the same cell and judge arm on the oracle seed."""
    want = [(b, s, a) for b, a in MT_ORACLE_ARMS for s in spec['scenarios']]
    got = [T.P608.strict_json(l) for l in
           (d / 'oracle.jsonl').read_text(encoding='utf-8').splitlines()]
    if [(r.get('build'), r.get('scenario'), r.get('arm')) for r in got] != want:
        raise Invalid('oracle.jsonl is not the build x cell x arm grid')
    oracle_seed = str((spec.get('seeds') or [1])[0])
    for r in got:
        # task #668 round 2: the archived row keeps the native record identity
        # validated live by run(); revalidate it here — exact expected cell,
        # oracle mode, the oracle seed, the judge arm and a nonempty trace.
        err = mt_identity_error(r, r['scenario'], r['arm'], oracle_seed,
                                'oracle')
        if err:
            raise Void('oracle %s %s %s is not the exact expected cell (%s)'
                       % (r['build'], r['scenario'], r['arm'], err))
        o = r.get('oracle') or {}
        if o.get('foreign_free_observed') != MT_PAYLOADS \
                or o.get('foreign_free_consistent') is not True \
                or (r.get('counts') or {}).get('remote_free') != MT_PAYLOADS:
            raise Void('oracle %s %s %s did not free %d blocks on another '
                       'thread' % (r['build'], r['scenario'], r['arm'],
                                   MT_PAYLOADS))
        ref = next((x for x in rows if x['scenario'] == r['scenario']
                    and JUDGE_ARM_MT[x['arm']] == r['arm']
                    and ARM_BUILD[x['arm']] == r['build']
                    and str(x.get('seed')) == oracle_seed), None)
        if ref is None or (r.get('checksum'), r.get('trace_hash')) != \
                (ref.get('checksum'), ref.get('trace_hash')):
            raise Void('oracle %s %s %s checksum or trace differs from the '
                       'timed seed-%s record'
                       % (r['build'], r['scenario'], r['arm'], oracle_seed))


def load_job(d, *, job_control=False):
    d = pathlib.Path(d)
    for name in JOB_FILES:
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    spec = json.loads((d / 'spec.json').read_text(encoding='utf-8'))
    if is_exchange(spec['scenarios']):
        for name in EXTRA_JOB_FILES:
            if not (d / name).is_file():
                raise Invalid('missing run file: ' + name)
    seeds = spec.get('seeds')
    if seeds is None and 'seeds' in spec:
        raise Invalid('spec seeds: null is not a seed list; omit the key')
    if seeds is not None:
        seeds = spec_seeds(seeds)
    check_layouts(d, spec['os'] == 'windows')
    order_schema = spec.get('order_schema', LEGACY_ORDER_SCHEMA)
    rows = load_rows(d, spec['scenarios'], seeds, order_schema)
    if is_exchange(spec['scenarios']):
        check_oracle_rows(d, spec, rows)
    return {'spec': spec, 'direct': reduce_rows(rows, spec['scenarios'], seeds,
                                                job_control=job_control),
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
