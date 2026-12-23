#!/usr/bin/env python3
"""P638 slot tools (task #581); design
docs/perf/P638_G1_PRODUCTION_FAST_CONFIRMATION_DESIGN.md.

Record oracles, estimators, cell rules, ledger/selection logic and the packer
are those of P626 and P627, imported as private instances; this file sets the
four arms, their activation checks and the reported-only numbers.

  order                   print the 2688-row launch grid
  collect  --dir DIR      timing_* files -> raw.jsonl (projected records)
  prefetch-exec --binary-name N --disasm FILE --callgrind FILE --out FILE
  reduce   --dir DIR      validate one job, print its table
  pack     --art-root DIR --tasks-json FILE --out-dir DIR
  digest   --results DIR [--write FILE | --check FILE] [--csv FILE]
  selftest                (p638_selftest.py)

`digest` reads DIR/dispatches.tsv, the unedited output of
  gh run list --workflow p638_slot.yml -L 200 \
    --json databaseId,headSha,status,displayTitle \
    --jq '.[] | [.databaseId, .headSha, .status, .displayTitle] | @tsv'

Standard library only; run with `python -B -I -X utf8` from the repository root.
"""
import argparse
import importlib.util
import json
import pathlib
import re
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent


def _instance(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Private instances: constants are replaced here, the P626/P627 files stay intact.
H = _instance('p638_base_p627', HERE.parent / 'p627' / 'p627_tools.py')
R = _instance('p638_reducer', HERE.parent / 'p626' / 'p626_slot_tools.py')
T, PACK, CELLS = H.T, H.PACK, H.CELLS
Invalid, Void = H.Invalid, H.Void

# ---- preregistered constants (frozen before data) ----
ARMS = ('prod', 'prod_control', 'fast', 'mi')
ARM_BUILD = {'prod': 'A', 'prod_control': 'A', 'fast': 'B', 'mi': 'A'}
JUDGE_ARM = {'prod': 'sefer_default', 'prod_control': 'sefer_default',
             'fast': 'sefer_default', 'mi': 'mi'}
BUILDS = {'A': 'production', 'B': 'production-fast'}
ROUNDS, BLOCKS = 12, 8
LAUNCHES = BLOCKS                       # per arm and round
SCENARIOS, STOP_CLASSES, M_MAX = H.SCENARIOS, H.STOP_CLASSES, H.M_MAX
CANDIDATE = 'fast'
PAIRS = (('fast', 'mi'), ('prod', 'mi'), ('fast', 'prod'))
RETENTION_SCENARIOS = ('grow64', 'wild')
END_RSS_MIN_RATIO = 1.5                 # fast / prod, grow64, median end RSS
POOL_LIMIT, BUDGET = 256, 768 * T.MIB   # P637: peak pool limit, process budget
SLOW_FACTOR, SLOW_SCENARIOS, SLOW_TRIGGER = 1.15, ('phase', 'wild'), 0.05
LEDGER = H.LEDGER
KEEP = ('arm', 'binary_mode', 'checksum', 'compact_prefix', 'end_rss',
        'kernel_ms', 'ns_per_op', 'ops', 'peak_rss', 'scale', 'scenario',
        'seed', 'smaps_errors', 'user_ms')
ROLE = {'prod': 'sefer', 'prod_control': 'sefer_control', 'fast': 'fast',
        'mi': 'mi'}                     # the names the P626 reducer reads


def order_for_round(r):
    """Eight blocks of four: two Latin squares, so every arm holds every block
    position twice per round. Even rounds run the cycle backwards."""
    n = len(ARMS)
    base = ARMS if r % 2 else ARMS[::-1]
    out = ()
    for block in range(BLOCKS):
        k = (r - 1 + block) % n
        out += base[k:] + base[:k]
    return out


T.ARMS = ARMS
T.RECORDS_PER_SCENARIO = ROUNDS * len(ARMS) * LAUNCHES
T.N_RECORDS = T.RECORDS_PER_SCENARIO * len(SCENARIOS)
T.order_for_round = order_for_round

PACK.MANIFEST_SCHEMA = 'p638-results-manifest.v1'
PACK.archive_name = lambda run_id, attempt: 'p638-r%d-a%d.tar.gz' % (run_id, attempt)


def binary_label(arm, rd):
    return '%s%d' % (ARM_BUILD[arm], rd)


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
        if not text.endswith('\n') or len(records) != 1 \
                or text.count('\n') != 1:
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
def _text(d, name):
    return (d / name).read_text(encoding='utf-8').strip()


def check_features(d):
    if _text(d, 'features_b.txt') != BUILDS['B']:
        raise Void('build B features')
    lines = dict(l.split(' = ', 1) for l in
                 _text(d, 'cargo-fast-lines.txt').splitlines() if ' = ' in l)
    fast = lines.get('production-fast', '')
    if not all('"%s"' % f in fast for f in
               ('production', 'small-lane-batch', 'peak-retention')) \
            or '"free-lane-own-bank"' not in lines.get('small-lane-batch', '') \
            or 'peak-retention' not in lines:
        raise Void('production-fast is not production + small-lane-batch + '
                   'peak-retention')
    if any(f in _text(d, 'cargo-production-line.txt') for f in
           ('small-lane-batch', 'free-lane-own-bank', 'peak-retention',
            'carve-first')):
        raise Void('plain production already holds a candidate feature')


def check_layouts(d):
    """24 link orders: builds A, B x seeds 1..12, all binaries distinct;
    the write prefetch is in every B binary and in no A binary."""
    rows = [l.split() for l in _text(d, 'layouts.txt').splitlines()]
    want = [(b, str(s)) for b in BUILDS for s in range(1, ROUNDS + 1)]
    if any(len(r) != 4 or not r[3].isdigit() for r in rows) \
            or [tuple(r[:2]) for r in rows] != want:
        raise Invalid('layouts.txt is not the 24-row build x seed grid')
    if len({r[2] for r in rows}) != len(rows):
        raise Void('two link orders gave the same binary')
    for build, seed, _sha, count in rows:
        if (int(count) == 0) != (build == 'A'):
            raise Void('binary %s%s holds %s prefetchw instructions'
                       % (build, seed, count))


def check_exec(d):
    rows = [l.split() for l in _text(d, 'exec.txt').splitlines()]
    if len(rows) != 1 or len(rows[0]) != 3 or rows[0][0] != 'B':
        raise Invalid('exec.txt must hold one row for B')
    if int(rows[0][1]) <= 0 or int(rows[0][2]) <= 0:
        raise Void('the write prefetch did not run in build B')


def check_retention(d):
    """The diagnostic build of B: policy on in grow64 and wild; a pool share in
    grow64, the one scenario the design expects it in."""
    recs = [T.P608.strict_json(l) for l in
            _text(d, 'activation.jsonl').splitlines()]
    if [r.get('scenario') for r in recs] != list(RETENTION_SCENARIOS):
        raise Invalid('activation.jsonl scenarios')
    for r in recs:
        s, p = r['scenario'], r.get('p637')
        if r.get('arm') != 'sefer_default' or r.get('ops') != T.OPS[s] \
                or r.get('checksum') != T.CHECKSUMS[s] \
                or r.get('config_conflicts') != 0:
            raise Void('retention diagnostic record of ' + s)
        if not isinstance(p, dict) or p.get('on') is not True \
                or p.get('pool_limit_segments') != POOL_LIMIT \
                or p.get('budget_bytes') != BUDGET:
            raise Void('peak retention is not active in ' + s)
        if s == 'grow64' and not p.get('pool_share_bytes', 0) > 0:
            raise Void('peak retention holds no pool share in grow64')


def _median(rows, key):
    return statistics.median(key(r) for r in rows)


def _by(rows, scenario, arm):
    return [r for r in rows if r['scenario'] == scenario and r['arm'] == arm]


def reduce_rows(rows, launches=LAUNCHES):
    """P626 estimators for `fast` and `prod` against mi; the anchor is
    prod_control/prod. Returns (results by candidate, reported numbers)."""
    res = {}
    R.ARMS = ('sefer', 'sefer_control', 'other', 'mi')
    R.RECORDS_PER_SCENARIO = ROUNDS * len(R.ARMS) * launches
    for cand, other in (('prod', 'fast'), ('fast', 'prod')):
        role = dict(ROLE)
        role[cand], role[other] = 'sefer', 'other'
        res[cand] = R.reduce_job([dict(r, arm=role[r['arm']]) for r in rows])
    stats = {}
    for s in SCENARIOS:
        ok = res['prod'][s]['anchor_ok']    # the anchor judges the host
        res['fast'][s]['anchor_ok'] = ok
        ratio = {}
        for num, den in PAIRS:
            per_round = []
            for rd in range(1, ROUNDS + 1):
                m = {a: statistics.mean(r['ns_per_op'] for r in _by(rows, s, a)
                                        if r['round'] == rd) for a in (num, den)}
                per_round.append(m[num] / m[den])
            ratio[num, den] = T.geom_ci(per_round)
        x = {'anchor_ok': ok, 'ratio': ratio, 'end': {}, 'peak': {}, 'cpu': {},
             'slow': {}}
        for a in ARMS:
            arm = _by(rows, s, a)
            x['end'][a] = _median(arm, lambda r: r['end_rss'])
            x['peak'][a] = _median(arm, lambda r: r['peak_rss'])
            x['cpu'][a] = _median(
                arm, lambda r: r.get('user_ms', 0) + r.get('kernel_ms', 0))
            limit = SLOW_FACTOR * _median(arm, lambda r: r['ns_per_op'])
            x['slow'][a] = (sum(r['ns_per_op'] > limit for r in arm), len(arm))
        stats[s] = x
    return res, stats


def check_end_rss(stats):
    end = stats['grow64']['end']
    if not end['fast'] >= END_RSS_MIN_RATIO * end['prod']:
        raise Void('end RSS of fast in grow64 is below %.1f x prod: retention '
                   'is not active in the timed binaries' % END_RSS_MIN_RATIO)


def load_job(d):
    d = pathlib.Path(d)
    ident = T.load_identity(d)
    for name in ('layouts.txt', 'exec.txt', 'activation.jsonl', 'features_b.txt',
                 'cargo-fast-lines.txt', 'rustc.txt'):
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    check_features(d)
    check_layouts(d)
    check_exec(d)
    check_retention(d)
    rows = T.load_records(
        (d / 'raw.jsonl').read_text(encoding='utf-8').splitlines(),
        (d / 'order.txt').read_text(encoding='utf-8').splitlines())
    for r in rows:
        if r.get('binary') != binary_label(r['arm'], r['round']):
            raise Void('arm %s round %d ran binary %r'
                       % (r['arm'], r['round'], r.get('binary')))
        if r.get('binary_mode') != 'feature_off':
            raise Void('arm %s ran in binary %r' % (r['arm'], r.get('binary_mode')))
        if type(r.get('user_ms')) is not int or type(r.get('kernel_ms')) is not int:
            raise Invalid('record without process CPU time')
    res, stats = reduce_rows(rows)
    check_end_rss(stats)
    build = {k: ident[k] for k in ('commit', 'tree', 'cargo_lock_sha256')}
    build['rustc'] = (d / 'rustc.txt').read_text(encoding='utf-8')
    return {'class_key': ident['class_key'], 'results': res, 'direct': stats,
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
        runs[run] = {'sha': parts[1], 'trial': parts[3].startswith('p638 trial')}
    return runs


# H.load_package is P627's selection and VOID logic; these are its inputs.
H.CANDIDATES = (CANDIDATE,)
H.TRIAL_RUNS = ()
H.load_ledger = load_ledger
H.load_job = load_job


def load_package(results):
    H.M_MAX = M_MAX
    return H.load_package(results)


# ------------------------------------------------------------------- render
def _ci(t):
    return '%.4f [%.4f; %.4f]' % tuple(t)


def pooled(jobs, scenario, pair):
    """Geometric mean of the job ratios over the anchor-valid jobs, with the
    t interval over jobs; (None, 0) without one."""
    v = [j[scenario]['ratio'][pair][0] for j in jobs if j[scenario]['anchor_ok']]
    return (T.geom_ci(v) if v else None), len(v)


def _pooled_text(jobs, scenario, pair):
    ci, n = pooled(jobs, scenario, pair)
    if not n:
        return '-'
    return _ci(ci) if n > 1 else '%.4f (1 job)' % ci[0]


def slow_counts(jobs, scenario, arm):
    return tuple(sum(j[scenario]['slow'][arm][i] for j in jobs) for i in (0, 1))


def slow_row(label, jobs, scenario):
    (a, n), (b, m) = (slow_counts(jobs, scenario, x) for x in ('fast', 'prod'))
    diff = a / n - b / m
    return '| %s | %s | %d/%d (%.1f %%) | %d/%d (%.1f %%) | %+.1f | %s |' % (
        label, scenario, a, n, 100 * a / n, b, m, 100 * b / m, 100 * diff,
        'REACHED' if diff > SLOW_TRIGGER else 'not reached')


def report_classes(ev, pkg):
    by_class = {}
    for j in pkg['jobs']:
        if j['direct'] is not None:
            by_class.setdefault(j['cells'][CANDIDATE]['class_key'], []).append(j)
    order = [c for c in ev['classes'] if c in by_class]
    stats = {c: [j['direct'] for j in by_class[c]] for c in order}
    every = [x for c in order for x in stats[c]]
    out = []
    for c in order:
        out += ['## ' + c, '',
                'Time. Selected jobs are the first three valid ones; pooled is over '
                'all %d valid jobs of the class.' % len(by_class[c]), '',
                '| scenario | fast/mi, selected jobs | fast/mi pooled '
                '| prod/mi pooled | fast/prod pooled | fast/mi peak RSS, selected '
                '(delta MiB) |', '|---|---|---|---|---|---|']
        for s in SCENARIOS:
            sel = ev['by_class'][c]['scenarios'][s]
            jobs = '<br>'.join(_ci((r['time_gm'], r['time_low'], r['time_high']))
                               for r in sel['time']['selected']) or '-'
            ids = [r['run_id'] for r in sel['memory']['selected']]
            mem = '<br>'.join(
                '%.3f (%+.1f)' % (x['memory_ratio'], x['memory_delta_bytes'] / T.MIB)
                for x in (j['cells'][CANDIDATE]['cells'][s] for j in by_class[c]
                          if j['cells'][CANDIDATE]['run_id'] in ids)) or '-'
            out.append('| %s | %s | %s | %s |' % (s, jobs, ' | '.join(
                _pooled_text(stats[c], s, p) for p in PAIRS), mem))
        out.append('')
    if not every:
        return out
    out += ['## Slow launches (above %.2f x the median of job, scenario and arm), '
            'all valid jobs' % SLOW_FACTOR, '',
            'P632 trigger: fast above prod by more than %d percentage points.'
            % round(100 * SLOW_TRIGGER), '',
            '| class | scenario | fast | prod | difference, points | trigger |',
            '|---|---|---|---|---|---|']
    for s in SLOW_SCENARIOS:
        out += [slow_row(c, stats[c], s) for c in order]
        out.append(slow_row('all', every, s))
    out += ['', '## End RSS, peak RSS and process CPU time (user + kernel)', '',
            'Range of the job medians over all valid jobs.', '',
            '| scenario | arm | end RSS, MiB | peak RSS, MiB | CPU, ms |',
            '|---|---|---|---|---|']
    for s in SCENARIOS:
        for a in ARMS:
            col = []
            for key, div in (('end', T.MIB), ('peak', T.MIB), ('cpu', 1)):
                v = [x[s][key][a] / div for x in every]
                col.append('%.1f..%.1f' % (min(v), max(v)))
            out.append('| %s | %s | %s |' % (s, a, ' | '.join(col)))
    return out + ['']


def render(pkg):
    jobs = pkg['jobs']
    ev = H.evaluate(jobs, CANDIDATE)
    void = [j['cells'][CANDIDATE] for j in jobs
            if j['cells'][CANDIDATE]['status'] == 'VOID']
    cov = {c: CELLS.class_coverage([j['cells'][CANDIDATE] for j in jobs], c)['covered']
           for c in STOP_CLASSES}
    out = ['# P638 results (GENERATED by p638_tools.py from the packed raw records)',
           '', 'Series commit %s. Series dispatches %d of %d; void jobs %d.'
           % (pkg['commit'], pkg['used'], M_MAX, len(void)), '']
    out += ['- trial run, not evidence: %d' % r for r in pkg['trials']]
    out += ['- series run without job data: %d' % r for r in pkg['no_data']]
    out += ['- void: run %d attempt %d: %s'
            % (v['run_id'], v['run_attempt'], v['reason']) for v in void]
    out += ['- stop class `%s`: %s' % (c, 'covered' if ok else 'NOT covered')
            for c, ok in cov.items()]
    stop = all(cov.values()) or pkg['used'] >= M_MAX
    out += ['- stop rule: ' + ('STOP' if stop else 'CONTINUE'), '', '## Verdict', '']
    if not stop:
        out.append('pending: the stop rule is not reached')
        return '\n'.join(out) + '\n'
    verdict = H.goal_verdict(ev)
    out.append('- production-fast (`sefer_default`) against mimalloc: ' + verdict)
    if verdict == 'NOT MET':
        out.append('- no new round of lever search: the failing cells and the '
                   'options go to the owner')
    bad = [(c, s, x) for c in ev['classes'] for s in SCENARIOS for x in CELLS.AXES
           if H._verdict(ev, c, s, x) == 'FAIL']
    out += ['- failing cells: ' + (', '.join('%s %s %s' % k for k in bad) or 'none'),
            '', 'P: the upper bound is at most 1.10 (time) or there is no violation '
            '(memory) in all of the first three valid jobs. F: it is not. ID: fewer '
            'than three valid jobs.', '']
    for axis in CELLS.AXES:
        out += ['## fast against mi: ' + axis, '',
                '| class | ' + ' | '.join(SCENARIOS) + ' |',
                '|---|' + '---|' * len(SCENARIOS)]
        out += ['| %s | %s |' % (c, ' | '.join(
            H.MARK[H._verdict(ev, c, s, axis)] for s in SCENARIOS))
            for c in ev['classes']]
        out.append('')
    out += ['Everything below is reported without a verdict.', '']
    out += report_classes(ev, pkg)
    return '\n'.join(out).rstrip('\n') + '\n'


def render_job(d):
    j = load_job(d)
    out = ['class: ' + j['class_key'],
           '| scenario | ' + ' | '.join('%s/%s' % p for p in PAIRS)
           + ' | anchor | fast/prod end RSS |', '|---|---|---|---|---|---|']
    for s in SCENARIOS:
        x = j['direct'][s]
        out.append('| %s | %s | %s | %.3f |' % (
            s, ' | '.join(_ci(x['ratio'][p]) for p in PAIRS),
            'ok' if x['anchor_ok'] else 'FAILED', x['end']['fast'] / x['end']['prod']
            if x['end']['prod'] else 0.0))
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    sub = ap.add_subparsers(dest='mode')
    sub.add_parser('order')
    sub.add_parser('selftest')
    for n in ('collect', 'reduce'):
        sub.add_parser(n).add_argument('--dir', required=True)
    x = sub.add_parser('prefetch-exec')
    for o in ('--binary-name', '--disasm', '--callgrind', '--out'):
        x.add_argument(o, required=True)
    p = sub.add_parser('pack')
    for o in ('--art-root', '--tasks-json', '--out-dir'):
        p.add_argument(o, required=True)
    g = sub.add_parser('digest')
    g.add_argument('--results', required=True)
    for o in ('--write', '--check', '--csv'):
        g.add_argument(o)
    a = ap.parse_args()
    try:
        if a.selftest or a.mode == 'selftest':
            sys.path.insert(0, str(HERE))
            import p638_selftest
            return p638_selftest.run(sys.modules[__name__])
        if a.mode == 'order':
            print('\n'.join(T.order_lines()))
        elif a.mode == 'collect':
            print('p638 collect ok: %d records' % collect_dir(a.dir))
        elif a.mode == 'prefetch-exec':
            sites, count = H.prefetch_executed(
                pathlib.Path(a.disasm).read_text(encoding='utf-8'),
                pathlib.Path(a.callgrind).read_text(encoding='utf-8'),
                a.binary_name)
            with open(a.out, 'a', encoding='utf-8', newline='\n') as f:
                f.write('B %d %d\n' % (sites, count))
            print('p638 prefetch-exec B: %d sites, %d executions' % (sites, count))
        elif a.mode == 'reduce':
            sys.stdout.write(render_job(a.dir))
        elif a.mode == 'pack':
            man = PACK.build_package(a.art_root, a.tasks_json, a.out_dir)
            print('p638 pack ok: %d jobs' % len(man['tasks']))
        elif a.mode == 'digest':
            pkg = load_package(a.results)
            text = render(pkg)
            if a.csv:
                pathlib.Path(a.csv).write_text(H.csv(pkg['jobs']), encoding='utf-8',
                                               newline='\n')
            if a.check:
                ok = pathlib.Path(a.check).read_bytes() == text.encode('utf-8')
                print('p638 digest --check: ' + ('PASS' if ok else 'FAIL'))
                return 0 if ok else 1
            if a.write:
                pathlib.Path(a.write).write_text(text, encoding='utf-8', newline='\n')
            else:
                sys.stdout.write(text)
        else:
            ap.print_help()
            return 1
    except (Void, Invalid) as e:
        print('P638: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
