#!/usr/bin/env python3
"""P627 slot tools (task #564, amended by task #569); design
docs/perf/P627_G1_LAYOUT_RANDOMIZED_STANDING_DESIGN.md, section 8.

The P626 record oracles, estimators, cell rules and packer are reused; this file
adds the five arms, one link order per round, the activation and series-identity
checks and the frozen decision rules.

  order                   print the 2100-row launch grid
  collect  --dir DIR      timing_* files -> raw.jsonl (projected records)
  prefetch-exec --build B|C --binary-name N --disasm FILE --callgrind FILE --out FILE
  reduce   --dir DIR      validate one job, print its table
  pack     --art-root DIR --tasks-json FILE --out-dir DIR
  digest   --results DIR [--write FILE | --check FILE] [--csv FILE]
  --selftest              (p627_selftest.py)

`digest` reads DIR/dispatches.tsv, the unedited output of
  gh run list --workflow p627_slot.yml -L 200 \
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
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
P626 = HERE.parent / 'p626'
for _p in (HERE.parent / 'p608', HERE.parent / 'p624', P626):
    sys.path.insert(0, str(_p))


def _instance(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Private instances: their constants are replaced, P626's own stay intact.
T = _instance('p627_base_tools', P626 / 'p626_slot_tools.py')
import p626_cells as CELLS            # noqa: E402
PACK = _instance('p627_base_pack', P626 / 'p626_pack_results.py')

# ---- preregistered constants (frozen before data) ----
ARMS = ('sefer', 'sefer_control', 'sefer_fast', 'sefer_fast_carve1', 'mi')
ARM_BUILD = {'sefer': 'A', 'sefer_control': 'A', 'sefer_fast': 'B',
             'sefer_fast_carve1': 'C', 'mi': 'A'}
# the judge has no arm of its own for builds B and C
JUDGE_ARM = {'sefer_fast': 'sefer', 'sefer_fast_carve1': 'sefer_carve1'}
BUILDS = {'A': 'production', 'B': 'production-fast',
          'C': 'production-fast carve-first'}
ROUNDS, N_MIN, M_MAX = 12, 3, 40
SCENARIOS = T.SCENARIOS
STOP_CLASSES = ('AMD EPYC 7763 64-Core Processor',
                'AMD EPYC 9V74 80-Core Processor',
                'AMD EPYC 9V45 96-Core Processor',
                'Intel(R) Xeon(R) 6975P-C')
ACTIVATION = ('grow64', 'growmix', 'regrow', 'wild', 'phase')
PRIMARY = 'sefer_fast'
CANDIDATES = (PRIMARY, 'sefer', 'sefer_fast_carve1')
DIRECT = (('sefer_fast', 'sefer'), ('sefer_fast_carve1', 'sefer_fast'))
TRIAL_RUNS = (50993948062,)         # dispatched before the amendment
LEDGER = 'dispatches.tsv'
# record fields kept in raw.jsonl: a full judge record would push a job past
# the packer's per-file limit
KEEP = ('anon_huge_end', 'anon_huge_peak', 'arm', 'binary_mode',
        'carve_first_resolved', 'checksum', 'compact_prefix', 'end_rss',
        'faults', 'kernel_ms', 'ns_per_op', 'ns_per_op_raw', 'ops', 'peak_rss',
        'sampling_ns', 'scale', 'scenario', 'seed', 'smaps_errors', 'user_ms')
assert (T.ROUNDS, T.N_MIN, CELLS.N_MIN) == (ROUNDS, N_MIN, N_MIN)

Invalid, Void = T.Invalid, T.Void


def order_for_round(r):
    """Five blocks of five: a Latin square, so inside each round every arm
    holds every block position once. Even rounds run the cycle backwards."""
    n = len(ARMS)
    base = ARMS if r % 2 else ARMS[::-1]
    out = ()
    for block in range(n):
        k = (r - 1 + block) % n
        out += base[k:] + base[:k]
    return out


T.ARMS = ARMS
T.RECORDS_PER_SCENARIO = ROUNDS * len(ARMS) * len(ARMS)
T.N_RECORDS = T.RECORDS_PER_SCENARIO * len(SCENARIOS)
T.order_for_round = order_for_round

PACK.MANIFEST_SCHEMA = 'p627-results-manifest.v1'
PACK.ALLOWED_EXTRA_FILES = PACK.ALLOWED_EXTRA_FILES + (LEDGER,)
PACK.archive_name = lambda run_id, attempt: 'p627-r%d-a%d.tar.gz' % (run_id, attempt)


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
        if read(d, base + '.status').strip() != '0':
            raise Invalid('%s.status is not 0' % base)
        ran = read(d, base + '.bin').strip()
        if ran != binary_label(arm, rd):
            raise Void('%s ran binary %r, expected %s'
                       % (base, ran, binary_label(arm, rd)))
        text = read(d, base + '.stdout')
        if not text.endswith('\n') or text.count('\n') != 1:
            raise Invalid('%s.stdout must hold exactly one JSON line' % base)
        rec = T.P608.strict_json(text)
        if not isinstance(rec, dict) or rec.get('scenario') != scenario \
                or rec.get('arm') != JUDGE_ARM.get(arm, arm):
            raise Invalid('%s.stdout scenario/arm mismatch' % base)
        out = {k: rec[k] for k in KEEP if k in rec}
        out.update(arm=arm, round=rd, position=pos, binary=ran)
        lines.append(json.dumps(out, separators=(',', ':'), sort_keys=True))
    blob = ('\n'.join(lines) + '\n').encode('utf-8')
    if len(blob) >= PACK.MAX_UNCOMPRESSED:
        raise Invalid('raw.jsonl is %d bytes, above the packer limit %d'
                      % (len(blob), PACK.MAX_UNCOMPRESSED))
    (d / 'raw.jsonl').write_bytes(blob)
    return len(lines)


# -------------------------------------------------------- activation evidence
_PREFETCHW = re.compile(r'^\s*([0-9a-f]+):\s.*\bprefetchw\b')


def prefetch_executed(disasm_text, callgrind_text, binary_name):
    """(sites, count): `prefetchw` instructions of the binary that callgrind
    (--dump-instr=yes --dump-line=no --compress-pos=no --compress-strings=no)
    saw execute, and their summed Ir."""
    sites = {int(m.group(1), 16) for m in map(_PREFETCHW.match,
                                              disasm_text.splitlines()) if m}
    mine, call, hit = False, False, {}
    for line in callgrind_text.splitlines():
        if line.startswith('ob='):
            mine = pathlib.PurePosixPath(line[3:].strip()).name == binary_name
        elif line.startswith('calls='):
            call = True             # the next cost line is inclusive call cost
        elif line.startswith('0x'):
            parts = line.split()
            addr = int(parts[0], 16)
            if not call and mine and addr in sites and len(parts) > 1:
                hit[addr] = hit.get(addr, 0) + int(parts[1])
            call = False
    hit = {a: n for a, n in hit.items() if n > 0}
    return len(hit), sum(hit.values())


# ------------------------------------------------------------------ one job
def check_layouts(d):
    """36 link orders: builds A, B, C x seeds 1..12, all binaries distinct;
    the small-lane write prefetch is in every B and C binary and in no A."""
    rows = [l.split() for l in
            (d / 'layouts.txt').read_text(encoding='utf-8').splitlines()]
    want = [(b, str(s)) for b in BUILDS for s in range(1, ROUNDS + 1)]
    if any(len(r) != 4 or not r[3].isdigit() for r in rows) \
            or [tuple(r[:2]) for r in rows] != want:
        raise Invalid('layouts.txt is not the 36-row build x seed grid')
    if len({r[2] for r in rows}) != len(rows):
        raise Void('two link orders gave the same binary')
    for build, seed, _sha, count in rows:
        if (int(count) == 0) != (build == 'A'):
            raise Void('binary %s%s holds %s prefetchw instructions'
                       % (build, seed, count))


def check_exec(d):
    rows = [l.split() for l in
            (d / 'exec.txt').read_text(encoding='utf-8').splitlines()]
    if [r[0] for r in rows if len(r) == 3] != ['B', 'C'] or len(rows) != 2:
        raise Invalid('exec.txt must hold one row each for B and C')
    for build, sites, count in rows:
        if int(sites) <= 0 or int(count) <= 0:
            raise Void('the small-lane write prefetch did not run in build '
                       + build)


def check_activation(d):
    lines = (d / 'activation.jsonl').read_text(encoding='utf-8').splitlines()
    recs = [T.P608.strict_json(l) for l in lines]
    if [r.get('scenario') for r in recs] != list(ACTIVATION):
        raise Invalid('activation.jsonl scenarios')
    for r in recs:
        c = r.get('carve_first_counters') or {}
        n = c.get('carve_first_blocks_before_first_discovery')
        if r.get('arm') != 'sefer_carve1' or type(n) is not int or n <= 0 \
                or r.get('carve_first_resolved') is not True:
            raise Void('carve-first did not run in ' + r['scenario'])


def check_features(d):
    def text(name):
        return (d / name).read_text(encoding='utf-8').strip()
    for name, build in (('features_b.txt', 'B'), ('features_c.txt', 'C')):
        if text(name) != BUILDS[build]:
            raise Void('build %s features' % build)
    lines = dict(l.split(' = ', 1) for l in
                 text('cargo-fast-lines.txt').splitlines() if ' = ' in l)
    fast, lane = lines.get('production-fast', ''), lines.get('small-lane-batch', '')
    if '"production"' not in fast or '"small-lane-batch"' not in fast \
            or '"free-lane-own-bank"' not in lane:
        raise Void('production-fast is not production + small-lane-batch')
    if any(f in text('cargo-production-line.txt') for f in
           ('small-lane-batch', 'free-lane-own-bank', 'carve-first')):
        raise Void('plain production already holds a candidate feature')


def view(rows, arm):
    """The P626 reduction with `arm` in the place of `sefer`."""
    if arm == 'sefer':
        return T.reduce_job(rows)
    swap = {arm: 'sefer', 'sefer': arm}
    return T.reduce_job([dict(r, arm=swap.get(r['arm'], r['arm'])) for r in rows])


def load_job(d):
    d = pathlib.Path(d)
    ident = T.load_identity(d)
    for name in ('layouts.txt', 'exec.txt', 'activation.jsonl', 'features_b.txt',
                 'features_c.txt', 'cargo-fast-lines.txt', 'rustc.txt'):
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    check_features(d)
    check_layouts(d)
    check_exec(d)
    check_activation(d)
    rows = T.load_records(
        (d / 'raw.jsonl').read_text(encoding='utf-8').splitlines(),
        (d / 'order.txt').read_text(encoding='utf-8').splitlines())
    for r in rows:
        if r.get('binary') != binary_label(r['arm'], r['round']):
            raise Void('arm %s round %d ran binary %r'
                       % (r['arm'], r['round'], r.get('binary')))
        want = 'feature_on' if ARM_BUILD[r['arm']] == 'C' else 'feature_off'
        if r.get('binary_mode') != want:
            raise Void('arm %s ran in binary %r' % (r['arm'], r.get('binary_mode')))
    res = {a: view(rows, a) for a in CANDIDATES}
    for a in CANDIDATES:    # the anchor judges the host, not a candidate
        for s in SCENARIOS:
            res[a][s]['anchor_ok'] = res['sefer'][s]['anchor_ok']
    direct = {}
    for num, den in DIRECT:
        for s in SCENARIOS:
            ratios = []
            for rd in range(1, ROUNDS + 1):
                m = {a: statistics.mean(r['ns_per_op'] for r in rows
                                        if (r['scenario'], r['round'], r['arm'])
                                        == (s, rd, a)) for a in (num, den)}
                ratios.append(m[num] / m[den])
            rss = {a: statistics.median(r['peak_rss'] for r in rows
                                        if (r['scenario'], r['arm']) == (s, a))
                   for a in (num, den)}
            direct[num, s] = (T.geom_ci(ratios), rss[num] / rss[den],
                              (rss[num] - rss[den]) / T.MIB)
    build = {k: ident[k] for k in ('commit', 'tree', 'cargo_lock_sha256')}
    build['rustc'] = (d / 'rustc.txt').read_text(encoding='utf-8')
    return {'class_key': ident['class_key'], 'results': res, 'direct': direct,
            'build': build}


# --------------------------------------------------------------- aggregation
def _ci(t):
    return '%.4f [%.4f; %.4f]' % tuple(t)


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
        runs[run] = {'sha': parts[1], 'trial': run in TRIAL_RUNS
                     or parts[3].startswith('p627 trial')}
    return runs


def load_package(results):
    """Void reasons never depend on a result: attempt, trial, cap, source."""
    results = pathlib.Path(results)
    runs = load_ledger(results / LEDGER)
    series = sorted(r for r, v in runs.items() if not v['trial'])
    if not series:
        raise Invalid('no series dispatch in %s' % LEDGER)
    counted = set(series[:M_MAX])
    commit = runs[series[0]]['sha']
    jobs, reference = [], None
    with tempfile.TemporaryDirectory() as td:
        pkg = PACK.load_package(results, pathlib.Path(td))
        for t in pkg['tasks']:      # sorted by (run_id, run_attempt)
            run, attempt = t['run_id'], t['run_attempt']
            if run not in runs:
                raise Invalid('packed run %d is not in %s' % (run, LEDGER))
            trial = runs[run]['trial']
            m = T.parse_machine_fields((pathlib.Path(t['extract_dir'])
                                        / 'machine.txt').read_text(encoding='utf-8'))
            if (m.get('run_id'), m.get('run_attempt')) != (str(run), str(attempt)):
                raise Invalid('machine.txt identity mismatch in ' + t['task_id'])
            if trial != (run in TRIAL_RUNS
                         or m.get('dispatch_note', '').startswith('trial')):
                raise Invalid('run %d: dispatch note and title disagree' % run)
            reason, job = None, None
            if attempt != 1:
                reason = 're-run attempt %d: only attempt 1 is evidence' % attempt
            elif trial:
                reason = 'trial dispatch'
            elif run not in counted:
                reason = 'beyond the cap of %d series dispatches' % M_MAX
            else:
                try:
                    job = load_job(t['extract_dir'])
                except (Void, Invalid) as e:
                    reason = str(e)
            if job:
                if job['class_key'] != t['class_key']:
                    raise Invalid('class mismatch in ' + t['task_id'])
                if job['build']['commit'] != commit or runs[run]['sha'] != commit:
                    reason = 'not the series commit ' + commit
                elif reference and job['build'] != reference:
                    reason = 'tree, lock file or rustc differ from the first valid job'
                else:
                    reference = job['build']
            base = (t['task_id'], t['class_key'])
            tail = (run, attempt, t['job'])
            if reason:
                row = CELLS.void_job_row(*base, reason, *tail)
                jobs.append({'cells': {a: row for a in CANDIDATES}, 'direct': None})
            else:
                jobs.append({'cells': {a: CELLS.job_cell_row(
                    *base, job['results'][a], *tail) for a in CANDIDATES},
                    'direct': job['direct']})
    packed = {t['run_id'] for t in pkg['tasks']}
    return {'jobs': jobs, 'commit': commit, 'used': len(counted),
            'trials': sorted(r for r, v in runs.items() if v['trial']),
            'no_data': [r for r in series if r not in packed]}


def evaluate(jobs, arm):
    rows = [j['cells'][arm] for j in jobs]
    extra = sorted({r['class_key'] for r in rows if r['status'] == 'VALID'}
                   - set(STOP_CLASSES))
    return CELLS.evaluate_all(rows, list(STOP_CLASSES) + extra)


def _verdict(ev, cls, scenario, axis):
    return ev['by_class'][cls]['scenarios'][scenario][axis]['verdict']


def goal_verdict(ev):
    """NOT MET: any F in any evaluated class. MET: no F and every cell of the
    four stop classes is P. Otherwise NOT SHOWN."""
    cells = [(c, s, x) for c in ev['classes'] for s in SCENARIOS
             for x in CELLS.AXES]
    if any(_verdict(ev, *k) == 'FAIL' for k in cells):
        return 'NOT MET'
    if all(_verdict(ev, c, s, x) == 'PASS' for c, s, x in cells
           if c in STOP_CLASSES):
        return 'MET'
    return 'NOT SHOWN'


def carve_rule(fast, carve, covered):
    """(joins, gained cells, harmed cells), both axes, every evaluated class."""
    gain, harm = [], []
    for c in fast['classes']:
        for s in SCENARIOS:
            for x in CELLS.AXES:
                pair = (_verdict(fast, c, s, x), _verdict(carve, c, s, x))
                if pair == ('FAIL', 'PASS'):
                    gain.append((c, s, x))
                elif pair[0] == 'PASS' and pair[1] != 'PASS':
                    harm.append((c, s, x))
    return covered and bool(gain) and not harm, gain, harm


def carve_work_closed(fast):
    return all(_verdict(fast, c, 'grow64', 'time') == 'PASS'
               for c in STOP_CLASSES)


MARK = {'PASS': 'P', 'FAIL': 'F', 'insufficient data': 'ID'}


def answers(ev, covered):
    joins, gain, harm = carve_rule(ev[PRIMARY], ev['sefer_fast_carve1'], covered)

    def cells(found):
        return ', '.join('%s %s %s' % k for k in found) or 'none'
    return [
        '- production-fast against mimalloc (primary): ' + goal_verdict(ev[PRIMARY]),
        '- production against mimalloc (reported): ' + goal_verdict(ev['sefer']),
        '- carve-first joins production-fast: %s (F to P: %s; P lost: %s; stop '
        'classes %s)' % ('YES' if joins else 'NO', cells(gain), cells(harm),
                         'covered' if covered else 'not all covered'),
        '- conditional carve-first work (P621 S1/S2, P622 D0): '
        + ('CLOSED' if carve_work_closed(ev[PRIMARY]) else 'stays OPEN')]


def render(pkg):
    jobs = pkg['jobs']
    ev = {a: evaluate(jobs, a) for a in CANDIDATES}
    direct = {(j['cells'][PRIMARY]['run_id'], j['cells'][PRIMARY]['run_attempt']):
              j['direct'] for j in jobs}
    void = [j['cells'][PRIMARY] for j in jobs
            if j['cells'][PRIMARY]['status'] == 'VOID']
    cov = {c: CELLS.class_coverage([j['cells'][PRIMARY] for j in jobs], c)['covered']
           for c in STOP_CLASSES}
    out = ['# P627 results (GENERATED by p627_tools.py from the packed raw records)', '',
           'Series commit %s. Series dispatches %d of %d; void jobs %d.'
           % (pkg['commit'], pkg['used'], M_MAX, len(void)), '']
    out += ['- trial run, not evidence: %d' % r for r in pkg['trials']]
    out += ['- series run without job data: %d' % r for r in pkg['no_data']]
    out += ['- void: run %d attempt %d: %s'
            % (v['run_id'], v['run_attempt'], v['reason']) for v in void]
    out += ['- stop class `%s`: %s' % (c, 'covered' if ok else 'NOT covered')
            for c, ok in cov.items()]
    covered = all(cov.values())
    stop = covered or pkg['used'] >= M_MAX
    out += ['- stop rule: ' + ('STOP' if stop else 'CONTINUE'), '', '## Answers', '']
    out += answers(ev, covered) if stop else ['pending: the stop rule is not reached']
    out += ['', 'P: the upper bound is at most 1.10 (time) or there is no '
            'violation (memory) in all of the first three valid jobs. F: it is '
            'not. ID: fewer than three valid jobs.', '']
    for a in CANDIDATES:
        for axis in ('time', 'memory'):
            out += ['## %s against mi: %s' % (a, axis), '',
                    '| class | ' + ' | '.join(SCENARIOS) + ' |',
                    '|---|' + '---|' * len(SCENARIOS)]
            out += ['| %s | %s |' % (c, ' | '.join(
                MARK[_verdict(ev[a], c, s, axis)] for s in SCENARIOS))
                for c in ev[a]['classes']]
            out.append('')
    for c in ev[PRIMARY]['classes']:
        sel = {(a, s): ev[a]['by_class'][c]['scenarios'][s]['time']['selected']
               for a in CANDIDATES for s in SCENARIOS}
        if not any(sel.values()):
            continue
        out += ['## ' + c, '',
                '| scenario | ' + ' | '.join('%s/mi time' % a for a in CANDIDATES)
                + ' | ' + ' | '.join('%s/%s time | %s/%s peak RSS (delta MiB)'
                                     % (n, d, n, d) for n, d in DIRECT) + ' |',
                '|---|' + '---|' * (len(CANDIDATES) + 2 * len(DIRECT))]
        for s in SCENARIOS:
            col = ['<br>'.join(_ci((r['time_gm'], r['time_low'], r['time_high']))
                               for r in sel[a, s]) or '-' for a in CANDIDATES]
            for n, _d in DIRECT:
                d = [direct[r['run_id'], r['run_attempt']][n, s]
                     for r in sel[n, s]]
                col.append('<br>'.join(_ci(x[0]) for x in d) or '-')
                col.append('<br>'.join('%.3f (%+.1f)' % x[1:] for x in d) or '-')
            out.append('| %s | %s |' % (s, ' | '.join(col)))
        out.append('')
    return '\n'.join(out).rstrip('\n') + '\n'


def csv(jobs):
    out = ['run_id,run_attempt,cpu_class,scenario,arm,time_gm,time_low,time_high,'
           'time_valid,memory_ratio,memory_delta_bytes,memory_pass']
    for j in jobs:
        for a in CANDIDATES:
            c = j['cells'][a]
            for s in SCENARIOS if c['status'] == 'VALID' else ():
                x = c['cells'][s]
                out.append('%d,%d,%s,%s,%s,%.6f,%.6f,%.6f,%s,%.6f,%d,%s' % (
                    c['run_id'], c['run_attempt'], c['class_key'], s, a,
                    x['time_gm'], x['time_low'], x['time_high'], x['time_valid'],
                    x['memory_ratio'], x['memory_delta_bytes'], x['memory_pass']))
    return '\n'.join(out) + '\n'


def render_job(d):
    j = load_job(d)
    out = ['class: ' + j['class_key'],
           '| scenario | ' + ' | '.join('%s/mi' % a for a in CANDIDATES) + ' | '
           + ' | '.join('%s/%s' % p for p in DIRECT) + ' | anchor |',
           '|---|' + '---|' * (len(CANDIDATES) + len(DIRECT) + 1)]
    for s in SCENARIOS:
        t = [j['results'][a][s]['time'] for a in CANDIDATES]
        out.append('| %s | %s | %s | %s |' % (
            s, ' | '.join(_ci((x['gm'], x['ci_low'], x['ci_high'])) for x in t),
            ' | '.join(_ci(j['direct'][n, s][0]) for n, _d in DIRECT),
            'ok' if j['results']['sefer'][s]['anchor_ok'] else 'FAILED'))
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    sub = ap.add_subparsers(dest='mode')
    sub.add_parser('order')
    for n in ('collect', 'reduce'):
        sub.add_parser(n).add_argument('--dir', required=True)
    x = sub.add_parser('prefetch-exec')
    x.add_argument('--build', required=True, choices=('B', 'C'))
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
        if a.selftest:
            sys.path.insert(0, str(HERE))
            import p627_selftest
            return p627_selftest.run(sys.modules[__name__])
        if a.mode == 'order':
            print('\n'.join(T.order_lines()))
        elif a.mode == 'collect':
            print('p627 collect ok: %d records' % collect_dir(a.dir))
        elif a.mode == 'prefetch-exec':
            sites, count = prefetch_executed(
                pathlib.Path(a.disasm).read_text(encoding='utf-8'),
                pathlib.Path(a.callgrind).read_text(encoding='utf-8'),
                a.binary_name)
            with open(a.out, 'a', encoding='utf-8', newline='\n') as f:
                f.write('%s %d %d\n' % (a.build, sites, count))
            print('p627 prefetch-exec %s: %d sites, %d executions'
                  % (a.build, sites, count))
        elif a.mode == 'reduce':
            sys.stdout.write(render_job(a.dir))
        elif a.mode == 'pack':
            man = PACK.build_package(a.art_root, a.tasks_json, a.out_dir)
            print('p627 pack ok: %d jobs' % len(man['tasks']))
        elif a.mode == 'digest':
            pkg = load_package(a.results)
            text = render(pkg)
            if a.csv:
                pathlib.Path(a.csv).write_text(csv(pkg['jobs']), encoding='utf-8',
                                               newline='\n')
            if a.check:
                ok = pathlib.Path(a.check).read_bytes() == text.encode('utf-8')
                print('p627 digest --check: ' + ('PASS' if ok else 'FAIL'))
                return 0 if ok else 1
            if a.write:
                pathlib.Path(a.write).write_text(text, encoding='utf-8', newline='\n')
            else:
                sys.stdout.write(text)
        else:
            ap.print_help()
            return 1
    except (Void, Invalid) as e:
        print('P627: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
