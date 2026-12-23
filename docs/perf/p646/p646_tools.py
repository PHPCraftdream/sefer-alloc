#!/usr/bin/env python3
"""P646 stage 0 tools (task #589); design
docs/perf/P646_LARGE_REGION_STAGE0_DESIGN.md.

Strict JSON, the grid, the compact-layout oracle, CPU class, Student-t interval
and the packer are those of P638 / P626, imported as private instances.

  order                   print the 960-row launch grid
  collect  --dir DIR      timing_* files -> raw.jsonl (projected records)
  reduce   --dir DIR      validate one job, print its table
  pack     --art-root DIR --tasks-json FILE --out-dir DIR
  digest   --results DIR [--write FILE | --check FILE]
  selftest                (p646_selftest.py)

`digest` reads DIR/dispatches.tsv, the unedited output of
  gh run list --workflow p646_slot.yml -L 40 \
    --json databaseId,headSha,status,displayTitle \
    --jq '.[] | [.databaseId, .headSha, .status, .displayTitle] | @tsv'

Standard library only; run with `python -B -I -X utf8` from the repository root.
"""
import argparse
import importlib.util
import json
import math
import pathlib
import re
import statistics
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def _instance(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Private instance: its constants are replaced, P638's files stay intact.
P = _instance('p646_base_p638', HERE.parent / 'p638' / 'p638_tools.py')
T, PACK = P.T, P.PACK
Invalid, Void = P.Invalid, P.Void

# ---- preregistered constants (frozen before data) ----
ARMS = ('prod', 'prod_control', 'fast', 'fast_adv', 'r64', 'r64g', 'r4m', 'mi')
ARM_BUILD = {a: 'A' if a in ('prod', 'prod_control', 'mi') else 'B' for a in ARMS}
JUDGE_ARM = {'prod': 'sefer_default', 'prod_control': 'sefer_default',
             'fast': 'sefer_default', 'fast_adv': 'sefer_fast_adv',
             'r64': 'region_r64', 'r64g': 'region_r64g', 'r4m': 'region_r4m',
             'mi': 'mi'}
BUILDS = {'A': 'production', 'B': 'production-fast'}
REGION_ARMS = ('r64', 'r64g', 'r4m')
SCENARIOS = ('large_dense', 'large', 'wild', 'phase')
PRIMARY, OTHERS = 'large_dense', ('large', 'wild', 'phase')
ROUNDS = 12
# launches of each arm per round
BLOCKS = {'large_dense': 4, 'large': 2, 'wild': 2, 'phase': 2}
M_MAX, N_JOBS, VENDORS = 12, 3, ('AMD', 'Intel')
GO_TIME, GO_PEAK, R4M_TIME, GATE_TIME = 0.98, 0.95, 0.98, 1.00
MODEL_RATIO, MODEL_TOL = 0.91, 0.06     # r64/mi outside this: cost model wrong
HUGE_SHARE_MIN = 0.95                   # r64, large_dense
CONTROL_WINDOW = (0.94, 1.06)
UNIT = {'r64': 64 << 10, 'r64g': 64 << 10, 'r4m': 4 << 20}
LARGE_MIN = 258752
# seed 1 (round 1) of the three scenarios that have frozen judge oracles
FROZEN = {s: (T.OPS[s], T.CHECKSUMS[s]) for s in OTHERS}
LEDGER = P.LEDGER
KEEP = ('anon_huge_end', 'anon_huge_peak', 'arm', 'binary_mode', 'checksum',
        'compact_prefix', 'end_rss', 'faults', 'kernel_ms', 'ns_per_op', 'ops',
        'peak_rss', 'region', 'scale', 'scenario', 'seed', 'smaps_errors',
        'user_ms')
PREDICTIONS = HERE / 'p646_predictions.json'


def seed_of(rd):
    return 2 * rd - 1


def order_for(scenario, rd):
    """Blocks of the eight arms as a Latin square; even rounds run backwards."""
    base = ARMS if rd % 2 else ARMS[::-1]
    out = ()
    for block in range(BLOCKS[scenario]):
        k = (rd - 1 + block) % len(ARMS)
        out += base[k:] + base[:k]
    return out


def expected_grid():
    return [(s, r, pos, arm) for s in SCENARIOS for r in range(1, ROUNDS + 1)
            for pos, arm in enumerate(order_for(s, r), 1)]


P.ARMS, P.ARM_BUILD, P.ROUNDS = ARMS, ARM_BUILD, ROUNDS
T.ARMS, T.SCENARIOS, T.ROUNDS = ARMS, SCENARIOS, ROUNDS
T.expected_grid = expected_grid        # T.order_lines reads it
T.N_RECORDS = ROUNDS * len(ARMS) * sum(BLOCKS.values())
PACK.MANIFEST_SCHEMA = 'p646-results-manifest.v1'
PACK.archive_name = lambda run_id, attempt: 'p646-r%d-a%d.tar.gz' % (run_id, attempt)
binary_label = P.binary_label


# ------------------------------------------------------------------- collect
def collect_dir(d):
    """order.txt + timing_*.{stdout,status,bin} -> raw.jsonl; fail closed."""
    d = pathlib.Path(d)
    read = T.P608._read_text
    if read(d, 'order.txt').splitlines() != T.order_lines():
        raise Invalid('order.txt does not match the %d-row grid' % T.N_RECORDS)
    lines = []
    for scenario, rd, pos, arm in T.expected_grid():
        base = T.TIMING_NAME % (scenario, rd, pos, arm)
        if not (d / (base + '.stdout')).is_file():
            raise Invalid('missing launch ' + base)
        if read(d, base + '.status').strip() != '0':
            raise Invalid('%s.status is not 0' % base)
        ran = read(d, base + '.bin').strip()
        if ran != binary_label(arm, rd):
            raise Void('%s ran binary %r, expected %s'
                       % (base, ran, binary_label(arm, rd)))
        text = read(d, base + '.stdout')
        records = [l for l in text.splitlines() if l.startswith('{')]
        if not text.endswith('\n') or len(records) != 1 or text.count('\n') != 1:
            raise Invalid('%s.stdout must hold exactly one JSON line' % base)
        rec = T.P608.strict_json(records[0])
        if rec.get('scenario') != scenario or rec.get('arm') != JUDGE_ARM[arm]:
            raise Invalid('%s.stdout scenario/arm mismatch' % base)
        out = {k: rec[k] for k in KEEP if k in rec}
        if isinstance(out.get('compact_prefix'), dict):
            out['compact_prefix'] = {k: out['compact_prefix'].get(k)
                                     for k in T.COMPACT_EXPECTED}
        out.update(arm=arm, round=rd, position=pos, binary=ran)
        lines.append(json.dumps(out, separators=(',', ':'), sort_keys=True))
    blob = ('\n'.join(lines) + '\n').encode('utf-8')
    if len(blob) >= PACK.MAX_UNCOMPRESSED:
        raise Invalid('raw.jsonl is %d bytes, above the packer limit %d'
                      % (len(blob), PACK.MAX_UNCOMPRESSED))
    (d / 'raw.jsonl').write_bytes(blob)
    return len(lines)


# ------------------------------------------------------------------ one job
def check_region(rec, arm, where):
    """The region arm ran the region (R30-8): its own counters."""
    g = rec.get('region')
    if arm not in REGION_ARMS:
        if g is not None:
            raise Void('%s: a region record on a non-region arm' % where)
        return
    if not isinstance(g, dict) or g.get('unit') != UNIT[arm] \
            or g.get('large_min') != LARGE_MIN or g.get('region_bytes') != 256 << 20 \
            or g.get('idle_base') != 256 << 20 or g.get('share_cap') != 768 << 20:
        raise Void('%s: resolved region settings' % where)
    if g.get('refused') != 0 or g.get('regions_advised') != g.get('regions_created'):
        raise Void('%s: region refused a block or the huge advice' % where)
    if (g.get('gate') is None) != (arm != 'r64g'):
        raise Void('%s: gate record' % where)
    if arm != 'r64g' and min(g.get('regions_created', 0), g.get('runs_carved', 0),
                             g.get('runs_merged', 0)) <= 0:
        raise Void('%s: no regions created, runs carved or merged' % where)


def check_record(rec, scenario, rd, arm, i):
    where = 'record %d (%s %s)' % (i + 1, scenario, arm)
    if rec.get('seed') != seed_of(rd) or rec.get('scale') != 1:
        raise Invalid('%s: seed or scale' % where)
    ns = rec.get('ns_per_op')
    if type(ns) not in (int, float) or not math.isfinite(ns) or ns <= 0:
        raise Invalid('%s: ns_per_op' % where)
    for k in ('ops', 'checksum', 'peak_rss', 'end_rss', 'anon_huge_peak',
              'faults', 'kernel_ms', 'user_ms'):
        if type(rec.get(k)) is not int or rec[k] < 0:
            raise Invalid('%s: %s' % (where, k))
    if rec['peak_rss'] <= 0 or rec.get('smaps_errors') != 0:
        raise Invalid('%s: peak_rss or smaps_errors' % where)
    if rd == 1 and scenario in FROZEN \
            and (rec['ops'], rec['checksum']) != FROZEN[scenario]:
        raise Void('%s: seed 1 ops/checksum oracle' % where)
    if rec.get('binary') != binary_label(arm, rd):
        raise Void('%s ran binary %r' % (where, rec.get('binary')))
    if rec.get('binary_mode') != 'feature_off':
        raise Void('%s ran in binary %r' % (where, rec.get('binary_mode')))
    T._check_compact(rec, i)
    check_region(rec, arm, where)


def load_records(journal, order):
    if len(journal) != T.N_RECORDS or len(order) != T.N_RECORDS:
        raise Void('expected %d records' % T.N_RECORDS)
    rows, same = [], {}
    for i, ((scenario, rd, pos, arm), line, o) in enumerate(
            zip(T.expected_grid(), journal, order)):
        if o.split('\t') != [scenario, str(rd), str(pos), arm]:
            raise Invalid('expected order at record %d' % (i + 1))
        rec = T.P608.strict_json(line)
        if (rec.get('scenario'), rec.get('arm'), rec.get('round'),
                rec.get('position')) != (scenario, arm, rd, pos):
            raise Invalid('grid mismatch at record %d' % (i + 1))
        check_record(rec, scenario, rd, arm, i)
        key = (scenario, rd)
        got = (rec['ops'], rec['checksum'])
        if same.setdefault(key, got) != got:
            raise Void('arms disagree on ops/checksum in %s round %d' % key)
        rows.append(rec)
    return rows


def _text(d, name):
    return (d / name).read_text(encoding='utf-8').strip()


def check_layouts(d):
    """24 link orders: builds A, B x seeds 1..12, all binaries distinct."""
    rows = [l.split() for l in _text(d, 'layouts.txt').splitlines()]
    want = [(b, str(s)) for b in BUILDS for s in range(1, ROUNDS + 1)]
    if any(len(r) != 3 for r in rows) or [tuple(r[:2]) for r in rows] != want:
        raise Invalid('layouts.txt is not the 24-row build x seed grid')
    if len({r[2] for r in rows}) != len(rows):
        raise Void('two link orders gave the same binary')


def check_activation(d):
    """Diagnostic build of B: retention on in `fast`, resolved settings of
    `fast_adv`, no config conflicts."""
    recs = [T.P608.strict_json(l)
            for l in _text(d, 'activation.jsonl').splitlines()]
    if [r.get('arm') for r in recs] != ['sefer_default', 'sefer_fast_adv']:
        raise Invalid('activation.jsonl arms')
    for r in recs:
        if r.get('scenario') != PRIMARY or r.get('config_conflicts') != 0:
            raise Void('activation: scenario or config conflicts')
    p = recs[0].get('p637')
    if not isinstance(p, dict) or p.get('on') is not True:
        raise Void('activation: peak retention is not active in fast')
    a = recs[1].get('fast_adv')
    if not isinstance(a, dict) or a.get('mode') != 'Always' \
            or a.get('min_bytes') != LARGE_MIN + 1 \
            or a.get('extent') != 'UsablePrefix' or a.get('process_matches') is not True \
            or a.get('tuple_conflicts') != 0 or not a.get('advised_bytes', 0) > 0:
        raise Void('activation: fast_adv settings or no advice taken')


def _by(rows, scenario, arm):
    return [r for r in rows if r['scenario'] == scenario and r['arm'] == arm]


def _median(rows, key):
    return statistics.median(r[key] for r in rows)


def reduce_rows(rows):
    out = {}
    for s in SCENARIOS:
        x = {'ratio': {}, 'peak': {}, 'faults': {}, 'kernel_ms': {}, 'huge': {}}
        means = {a: [statistics.mean(r['ns_per_op'] for r in _by(rows, s, a)
                                     if r['round'] == rd)
                     for rd in range(1, ROUNDS + 1)] for a in ARMS}
        for a in ARMS:
            arm = _by(rows, s, a)
            for key, col in (('peak', 'peak_rss'), ('faults', 'faults'),
                             ('kernel_ms', 'kernel_ms')):
                x[key][a] = _median(arm, col)
            x['huge'][a] = statistics.median(
                r['anon_huge_peak'] / r['peak_rss'] for r in arm)
            if a != 'mi':
                x['ratio'][a] = T.geom_ci(
                    [n / d for n, d in zip(means[a], means['mi'])])
        anchor = T.geom_ci([n / d for n, d in zip(means['prod_control'],
                                                  means['prod'])])[0]
        x['anchor'] = anchor
        x['anchor_ok'] = CONTROL_WINDOW[0] <= anchor <= CONTROL_WINDOW[1]
        out[s] = x
    out['gate'] = {s: [r['region']['gate']['opened']
                       for r in _by(rows, s, 'r64g')] for s in SCENARIOS}
    return out


def vendor_of(cls):
    return next((v for v in VENDORS if v.lower() in cls.lower()), None)


def load_job(d):
    d = pathlib.Path(d)
    ident = T.load_identity(d)
    for name in ('layouts.txt', 'activation.jsonl', 'features_b.txt', 'rustc.txt'):
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    if _text(d, 'features_b.txt') != BUILDS['B']:
        raise Void('build B features')
    thp = T.parse_machine_fields(ident['machine_text']).get('THP enabled', '')
    if not re.search(r'\[(always|madvise)\]', thp):
        raise Void('THP is not available on this host: %r' % thp)
    check_layouts(d)
    check_activation(d)
    rows = load_records((d / 'raw.jsonl').read_text(encoding='utf-8').splitlines(),
                        (d / 'order.txt').read_text(encoding='utf-8').splitlines())
    res = reduce_rows(rows)
    if not res[PRIMARY]['anchor_ok']:
        raise Void('anchor prod_control/prod of %s is %.3f, outside %.2f..%.2f'
                   % ((PRIMARY, res[PRIMARY]['anchor']) + CONTROL_WINDOW))
    share = res[PRIMARY]['huge']['r64']
    if share < HUGE_SHARE_MIN:
        raise Void('huge-page share of r64 is %.3f, below %.2f'
                   % (share, HUGE_SHARE_MIN))
    vendor = vendor_of(ident['class_key'])
    if vendor is None:
        raise Void('CPU class %r is neither AMD nor Intel' % ident['class_key'])
    build = {k: ident[k] for k in ('commit', 'tree', 'cargo_lock_sha256')}
    build['rustc'] = _text(d, 'rustc.txt')
    return {'class_key': ident['class_key'], 'vendor': vendor, 'res': res,
            'build': build}


# ------------------------------------------------------------------- series
def load_ledger(path):
    """run id -> {sha, trial}; the unedited `gh run list` output."""
    if not path.is_file():
        raise Invalid('missing %s in the results dir' % LEDGER)
    runs = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        parts = line.split('\t')
        if len(parts) != 4 or not parts[0].isdigit() \
                or not re.fullmatch('[0-9a-f]{40}', parts[1]):
            raise Invalid('%s line is not `id sha status title`: %r' % (LEDGER, line))
        run = int(parts[0])
        if run in runs:
            raise Invalid('%s lists run %d twice' % (LEDGER, run))
        if parts[2] != 'completed':
            raise Invalid('run %d is not completed; wait for it' % run)
        runs[run] = {'sha': parts[1], 'trial': parts[3].startswith('p646 trial')}
    return runs


def load_package(results):
    """Void reasons never depend on a result of the rules."""
    results = pathlib.Path(results)
    runs = load_ledger(results / LEDGER)
    series = sorted(r for r, v in runs.items() if not v['trial'])
    if not series:
        raise Invalid('no series dispatch in %s' % LEDGER)
    commit, counted = runs[series[0]]['sha'], set(series[:M_MAX])
    jobs, void, reference = [], [], None
    with tempfile.TemporaryDirectory() as td:
        pkg = PACK.load_package(results, pathlib.Path(td))
        for t in pkg['tasks']:
            run, attempt = t['run_id'], t['run_attempt']
            if run not in runs:
                raise Invalid('packed run %d is not in %s' % (run, LEDGER))
            m = T.parse_machine_fields((pathlib.Path(t['extract_dir'])
                                        / 'machine.txt').read_text(encoding='utf-8'))
            if (m.get('run_id'), m.get('run_attempt')) != (str(run), str(attempt)):
                raise Invalid('machine.txt identity mismatch in ' + t['task_id'])
            if runs[run]['trial'] != (m.get('dispatch_note') == 'trial'):
                raise Invalid('run %d: dispatch note and title disagree' % run)
            if runs[run]['trial']:
                continue
            reason, job = None, None
            if attempt != 1:
                reason = 're-run attempt %d: only attempt 1 is evidence' % attempt
            elif run not in counted:
                reason = 'beyond the cap of %d series dispatches' % M_MAX
            else:
                try:
                    job = load_job(t['extract_dir'])
                except (Void, Invalid) as e:
                    reason = str(e)
            if job and (job['build']['commit'] != commit or runs[run]['sha'] != commit
                        or (reference and job['build'] != reference)):
                reason, job = 'commit, tree, lock file or rustc differ', None
            if job:
                reference = job['build']
                jobs.append(dict(job, run=run))
            else:
                void.append((run, reason))
    packed = {t['run_id'] for t in pkg['tasks']}
    selected = {v: [j for j in sorted(jobs, key=lambda j: j['run'])
                    if j['vendor'] == v][:N_JOBS] for v in VENDORS}
    return {'commit': commit, 'jobs': jobs, 'selected': selected, 'void': void,
            'used': len(counted), 'trials': sorted(r for r in runs if runs[r]['trial']),
            'no_data': [r for r in series if r not in packed]}


# ------------------------------------------------------------------- verdict
def verdict(six):
    """The frozen rules on the six selected jobs -> (flags, decision text)."""
    d = [j['res'] for j in six]

    def upper(arm):
        return max(x[PRIMARY]['ratio'][arm][2] for x in d)

    def peak(arm):
        return max(x[PRIMARY]['peak'][arm] / x[PRIMARY]['peak']['mi'] for x in d)

    pooled = math.exp(statistics.mean(
        math.log(x[PRIMARY]['ratio']['r64'][0]) for x in d))
    opens = all(min(x['gate'][PRIMARY]) >= 1 for x in d)
    shut = all(max(x['gate'][s]) == 0 for x in d for s in OTHERS)
    f = {'r64_pooled': pooled, 'model_ok': abs(pooled - MODEL_RATIO) <= MODEL_TOL,
         'go': upper('r64') <= GO_TIME and peak('r64') <= GO_PEAK,
         'r4m': upper('r4m') <= R4M_TIME, 'gate_opens': opens, 'gate_shut': shut,
         'gate_time': upper('r64g') <= GATE_TIME}
    gate = opens and shut and f['gate_time']
    if not f['model_ok']:
        text = 'STOP: r64/mi is outside 0.85..0.97, the cost model is wrong.'
    elif not f['go']:
        text = 'NO-GO: r64 misses the time or the peak bound. No region.'
    else:
        unit = 'r4m (4 MiB units, pointer lookup unchanged)' if f['r4m'] \
            else 'r64 (64 KiB units)'
        how = 'behind the density gate (the r64g rule)' if gate \
            else 'as a separate switch, not in production-fast (the gate failed)'
        text = 'GO: take %s %s.' % (unit, how)
    return f, text


def render(pkg):
    out = ['# P646 stage 0 results (GENERATED by p646_tools.py from the packed raw records)',
           '', 'Arms are throwaway code in the judge; no product verdict follows.',
           'Series commit %s. Series dispatches %d of %d.' % (pkg['commit'], pkg['used'], M_MAX),
           '']
    out += ['- trial run, not evidence: %d' % r for r in pkg['trials']]
    out += ['- series run without job data: %d' % r for r in pkg['no_data']]
    out += ['- void: run %d: %s' % v for v in pkg['void']]
    six = [j for v in VENDORS for j in pkg['selected'][v]]
    out += ['- valid %s jobs: %d of %d' % (v, len(pkg['selected'][v]), N_JOBS)
            for v in VENDORS]
    done = len(six) == 2 * N_JOBS
    out += ['', '## Verdict', '']
    if not done:
        out.append('pending: insufficient data' if pkg['used'] < M_MAX
                   else 'NOT SHOWN: fewer than three valid jobs of a vendor in 12 dispatches')
    else:
        flags, text = verdict(six)
        out += [text, ''] + ['- %s: %s' % (k, '%.4f' % v if isinstance(v, float)
                                           else 'yes' if v else 'NO')
                             for k, v in flags.items()]
    pred = json.loads(PREDICTIONS.read_text(encoding='utf-8')) \
        if PREDICTIONS.is_file() else None
    for j in sorted(pkg['jobs'], key=lambda j: j['run']):
        x = j['res']
        out += ['', '## run %d, %s' % (j['run'], j['class_key']), '']
        for s in SCENARIOS:
            y = x[s]
            out += ['### %s (anchor %.3f, gate opened %d..%d)'
                    % (s, y['anchor'], min(x['gate'][s]), max(x['gate'][s])), '',
                    '| arm | time over mi [95 % CI] | peak over mi | faults | kernel ms '
                    '| huge share |', '|---|---|---|---|---|---|']
            for a in ARMS:
                ratio = '%.4f [%.4f; %.4f]' % y['ratio'][a] if a != 'mi' else '1'
                out.append('| %s | %s | %.3f | %d | %d | %.3f |' % (
                    a, ratio, y['peak'][a] / y['peak']['mi'], y['faults'][a],
                    y['kernel_ms'][a], y['huge'][a]))
            out.append('')
        if pred:
            out += ['Replay prediction of large_dense faults (huge + small, median of '
                    'the 12 seeds) against the measured median:', '']
            out += ['- %s: predicted %d, measured %d'
                    % (a, pred['faults'][a], x[PRIMARY]['faults'][a])
                    for a in ARMS if a in pred['faults']]
    return '\n'.join(out).rstrip('\n') + '\n'


def render_job(d):
    j = load_job(d)
    x = j['res']
    out = ['class: ' + j['class_key'],
           '| scenario | ' + ' | '.join(a for a in ARMS if a != 'mi')
           + ' | anchor |', '|' + '---|' * (len(ARMS) + 1)]
    for s in SCENARIOS:
        out.append('| %s | %s | %.3f |' % (s, ' | '.join(
            '%.3f' % x[s]['ratio'][a][0] for a in ARMS if a != 'mi'),
            x[s]['anchor']))
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    sub.add_parser('order')
    sub.add_parser('selftest')
    for n in ('collect', 'reduce'):
        sub.add_parser(n).add_argument('--dir', required=True)
    p = sub.add_parser('pack')
    for o in ('--art-root', '--tasks-json', '--out-dir'):
        p.add_argument(o, required=True)
    g = sub.add_parser('digest')
    g.add_argument('--results', required=True)
    g.add_argument('--write')
    g.add_argument('--check')
    a = ap.parse_args()
    try:
        if a.mode == 'selftest':
            sys.path.insert(0, str(HERE))
            import p646_selftest
            return p646_selftest.run(sys.modules[__name__])
        if a.mode == 'order':
            print('\n'.join(T.order_lines()))
        elif a.mode == 'collect':
            print('p646 collect ok: %d records' % collect_dir(a.dir))
        elif a.mode == 'reduce':
            sys.stdout.write(render_job(a.dir))
        elif a.mode == 'pack':
            man = PACK.build_package(a.art_root, a.tasks_json, a.out_dir)
            print('p646 pack ok: %d jobs' % len(man['tasks']))
        else:
            text = render(load_package(a.results))
            if a.check:
                ok = pathlib.Path(a.check).read_bytes() == text.encode('utf-8')
                print('p646 digest --check: ' + ('PASS' if ok else 'FAIL'))
                return 0 if ok else 1
            if a.write:
                pathlib.Path(a.write).write_text(text, encoding='utf-8', newline='\n')
            else:
                sys.stdout.write(text)
    except (Void, Invalid) as e:
        print('P646: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
