#!/usr/bin/env python3
"""P627 slot tools (task #564); design docs/perf/P627_G1_LAYOUT_RANDOMIZED_STANDING_DESIGN.md.

The P626 record oracles, estimators, cell rules and packer are reused; this file
adds the fourth arm, one link order per round, and the second verdict.

  order                   print the 672-row launch grid
  collect  --dir DIR      timing_* files -> raw.jsonl (P626 collector)
  reduce   --dir DIR      validate one job, print its table
  pack     --art-root DIR --tasks-json FILE --out-dir DIR
  digest   --results DIR [--write FILE | --check FILE] [--csv FILE]
  --selftest

Standard library only; run with `python -B -I -X utf8` from the repository root.
"""
import argparse
import importlib.util
import json
import pathlib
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


# A private instance: its arm constants are replaced, P626's own stay intact.
T = _instance('p627_base_tools', P626 / 'p626_slot_tools.py')
import p626_cells as CELLS            # noqa: E402
import p626_pack_results as PACK      # noqa: E402

# ---- preregistered constants (frozen before data) ----
ARMS = ('sefer', 'sefer_control', 'sefer_carve1', 'mi')
ROUNDS, N_MIN, M_MAX = 12, 3, 40
SCENARIOS = T.SCENARIOS
STOP_CLASSES = ('AMD EPYC 7763 64-Core Processor',
                'AMD EPYC 9V74 80-Core Processor',
                'AMD EPYC 9V45 96-Core Processor',
                'Intel(R) Xeon(R) 6975P-C')
ACTIVATION = ('grow64', 'growmix', 'regrow', 'wild', 'phase')
CANDIDATES = ('sefer', 'sefer_carve1')
assert (T.ROUNDS, T.N_MIN, CELLS.N_MIN) == (ROUNDS, N_MIN, N_MIN)

Invalid, Void = T.Invalid, T.Void


def order_for_round(r):
    k = (r - 1) % len(ARMS)
    base = ARMS[k:] + ARMS[:k]
    return base + tuple(reversed(base))


T.ARMS = ARMS
T.RECORDS_PER_SCENARIO = ROUNDS * 2 * len(ARMS)
T.N_RECORDS = T.RECORDS_PER_SCENARIO * len(SCENARIOS)
T.order_for_round = order_for_round


# ------------------------------------------------------------------ one job
def check_layouts(d):
    """24 link orders: builds A and B, seeds 1..12, all binaries distinct."""
    rows = [l.split() for l in
            (d / 'layouts.txt').read_text(encoding='utf-8').splitlines()]
    want = [(b, str(s)) for b in 'AB' for s in range(1, ROUNDS + 1)]
    if [tuple(r[:2]) for r in rows] != want or any(len(r) != 3 for r in rows):
        raise Invalid('layouts.txt is not the 24-row A/B x seed grid')
    if len({r[2] for r in rows}) != len(rows):
        raise Void('two link orders gave the same binary')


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


def view(rows, arm):
    """The P626 reduction with `arm` in the place of `sefer`."""
    if arm == 'sefer':
        return T.reduce_job(rows)
    out = []
    for r in rows:
        if r['arm'] == arm:
            out.append(dict(r, arm='sefer'))
        elif r['arm'] == 'sefer':
            out.append(dict(r, arm=arm))
        else:
            out.append(r)
    return T.reduce_job(out)


def load_job(d):
    d = pathlib.Path(d)
    ident = T.load_identity(d)
    for name in ('layouts.txt', 'activation.jsonl', 'features_b.txt', 'rustc.txt'):
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    if (d / 'features_b.txt').read_text(encoding='utf-8').strip() \
            != 'production carve-first':
        raise Void('build B features')
    check_layouts(d)
    check_activation(d)
    rows = T.load_records(
        (d / 'raw.jsonl').read_text(encoding='utf-8').splitlines(),
        (d / 'order.txt').read_text(encoding='utf-8').splitlines())
    for r in rows:
        want = 'feature_on' if r['arm'] == 'sefer_carve1' else 'feature_off'
        if r.get('binary_mode') != want:
            raise Void('arm %s ran in binary %r' % (r['arm'], r.get('binary_mode')))
    res = {a: view(rows, a) for a in CANDIDATES}
    for s in SCENARIOS:     # the anchor judges the host, not a candidate
        res['sefer_carve1'][s]['anchor_ok'] = res['sefer'][s]['anchor_ok']
    direct = {}
    for s in SCENARIOS:
        ratios = []
        for rd in range(1, ROUNDS + 1):
            m = {a: statistics.mean(r['ns_per_op'] for r in rows
                                    if (r['scenario'], r['round'], r['arm'])
                                    == (s, rd, a)) for a in CANDIDATES}
            ratios.append(m['sefer_carve1'] / m['sefer'])
        rss = {a: statistics.median(r['peak_rss'] for r in rows
                                    if (r['scenario'], r['arm']) == (s, a))
               for a in CANDIDATES}
        direct[s] = (T.geom_ci(ratios), rss['sefer_carve1'] / rss['sefer'],
                     (rss['sefer_carve1'] - rss['sefer']) / T.MIB)
    build = (ident['tree'], ident['cargo_lock_sha256'],
             (d / 'rustc.txt').read_text(encoding='utf-8'))
    return {'class_key': ident['class_key'], 'results': res, 'direct': direct,
            'build': build}


# --------------------------------------------------------------- aggregation
def _ci(t):
    return '%.4f [%.4f; %.4f]' % tuple(t)


def load_package(results):
    jobs, builds = [], []
    with tempfile.TemporaryDirectory() as td:
        pkg = PACK.load_package(results, pathlib.Path(td))
        for t in pkg['tasks']:
            base = (t['task_id'], t['class_key'])
            tail = (t['run_id'], t['run_attempt'], t['job'])
            try:
                j = load_job(t['extract_dir'])
            except (Void, Invalid) as e:
                row = CELLS.void_job_row(*base, str(e), *tail)
                jobs.append({'cells': {a: row for a in CANDIDATES}, 'direct': None})
                continue
            if j['class_key'] != t['class_key']:
                raise Invalid('class mismatch in ' + t['task_id'])
            builds.append(j['build'])
            jobs.append({'cells': {a: CELLS.job_cell_row(*base, j['results'][a], *tail)
                                   for a in CANDIDATES}, 'direct': j['direct']})
    if len(set(builds)) > 1:
        raise Invalid('jobs of different builds must not be mixed')
    return jobs


def render(jobs):
    ev = {a: CELLS.evaluate_all([j['cells'][a] for j in jobs]) for a in CANDIDATES}
    direct = {j['cells']['sefer']['run_id']: j['direct'] for j in jobs}
    void = [j['cells']['sefer'] for j in jobs if j['cells']['sefer']['status'] == 'VOID']
    used = len({j['cells']['sefer']['run_id'] for j in jobs})
    cov = {c: CELLS.class_coverage([j['cells']['sefer'] for j in jobs], c)['covered']
           for c in STOP_CLASSES}
    out = ['# P627 results (GENERATED by p627_tools.py from the packed raw records)', '',
           'Dispatches %d of %d; void jobs %d.' % (used, M_MAX, len(void)), '']
    out += ['- void: run %d: %s' % (v['run_id'], v['reason']) for v in void]
    out += ['- stop class `%s`: %s' % (c, 'covered' if ok else 'NOT covered')
            for c, ok in cov.items()]
    stop = 'STOP' if all(cov.values()) or used >= M_MAX else 'CONTINUE'
    out += ['- stop rule: ' + stop, '',
            'P: the upper bound is at most 1.10 in all of the first three valid '
            'jobs. F: it is not. ID: fewer than three valid jobs.', '']
    mark = {'PASS': 'P', 'FAIL': 'F', 'insufficient data': 'ID'}
    for a in CANDIDATES:
        for axis in ('time', 'memory'):
            out += ['## %s against mi: %s' % (a, axis), '',
                    '| class | ' + ' | '.join(SCENARIOS) + ' |',
                    '|---|' + '---|' * len(SCENARIOS)]
            for c in ev[a]['classes']:
                cells = ev[a]['by_class'][c]['scenarios']
                out.append('| %s | %s |' % (c, ' | '.join(
                    mark[cells[s][axis]['verdict']] for s in SCENARIOS)))
            out.append('')
    for c in ev['sefer']['classes']:
        sel = {(a, s): ev[a]['by_class'][c]['scenarios'][s]['time']['selected']
               for a in CANDIDATES for s in SCENARIOS}
        if not any(sel.values()):
            continue
        out += ['## ' + c, '',
                '| scenario | sefer/mi time | carve1/mi time | carve1/sefer time | '
                'carve1/sefer peak RSS (delta MiB) |', '|---|---|---|---|---|']
        for s in SCENARIOS:
            runs = [r['run_id'] for r in sel[('sefer', s)]]
            col = ['<br>'.join(_ci((r['time_gm'], r['time_low'], r['time_high']))
                               for r in sel[(a, s)]) or '-' for a in CANDIDATES]
            d = [direct[r][s] for r in runs]
            out.append('| %s | %s | %s | %s | %s |' % (
                s, col[0], col[1], '<br>'.join(_ci(x[0]) for x in d) or '-',
                '<br>'.join('%.3f (%+.1f)' % x[1:] for x in d) or '-'))
        out.append('')
    return '\n'.join(out).rstrip('\n') + '\n'


def csv(jobs):
    out = ['run_id,cpu_class,scenario,arm,time_gm,time_low,time_high,time_valid,'
           'memory_ratio,memory_delta_bytes,memory_pass']
    for j in jobs:
        for a in CANDIDATES:
            c = j['cells'][a]
            for s in SCENARIOS if c['status'] == 'VALID' else ():
                x = c['cells'][s]
                out.append('%d,%s,%s,%s,%.6f,%.6f,%.6f,%s,%.6f,%d,%s' % (
                    c['run_id'], c['class_key'], s, a, x['time_gm'], x['time_low'],
                    x['time_high'], x['time_valid'], x['memory_ratio'],
                    x['memory_delta_bytes'], x['memory_pass']))
    return '\n'.join(out) + '\n'


def render_job(d):
    j = load_job(d)
    out = ['class: ' + j['class_key'],
           '| scenario | sefer/mi | carve1/mi | carve1/sefer | anchor |',
           '|---|---|---|---|---|']
    for s in SCENARIOS:
        t = [j['results'][a][s]['time'] for a in CANDIDATES]
        out.append('| %s | %s | %s | %s | %s |' % (
            s, *(_ci((x['gm'], x['ci_low'], x['ci_high'])) for x in t),
            _ci(j['direct'][s][0]),
            'ok' if j['results']['sefer'][s]['anchor_ok'] else 'FAILED'))
    return '\n'.join(out) + '\n'


# ------------------------------------------------------------------ selftest
def synthetic(d, cls=STOP_CLASSES[0], sefer=1.02, carve=0.95, control=None,
              rss=100, act=5, same_layout=False, swap=False):
    """A SYNTHETIC job directory (NOT measured data), temp directories only."""
    d.mkdir(parents=True)

    def put(name, text):
        (d / name).write_text(text, encoding='utf-8', newline='\n')
    grid = T.expected_grid()
    put('order.txt', '\n'.join(T.order_lines()) + '\n')
    ns = {'sefer': 100 * sefer, 'sefer_carve1': 100 * carve, 'mi': 100.0,
          'sefer_control': 100 * sefer * (control or 1.0)}
    recs = []
    for s, r, p, a in grid:
        on = (a == 'sefer_carve1') != swap
        recs.append(json.dumps({
            'scenario': s, 'arm': a, 'round': r, 'position': p, 'seed': 1,
            'scale': 1, 'ops': T.OPS[s], 'checksum': T.CHECKSUMS[s],
            'ns_per_op': ns[a], 'end_rss': 1, 'smaps_errors': 0,
            'peak_rss': (rss if a == 'sefer_carve1' else 100) * T.MIB,
            'binary_mode': 'feature_on' if on else 'feature_off',
            'compact_prefix': dict(T.COMPACT_EXPECTED)}))
    put('raw.jsonl', '\n'.join(recs) + '\n')
    put('features.txt', 'production\n')
    put('features_b.txt', 'production carve-first\n')
    put('cargo-production-line.txt', 'production = ["compact-segment-prefix"]\n')
    put('commit.txt', '6' * 40 + '\n')
    put('tree.txt', '7' * 40 + '\n')
    put('cargo-lock.sha256', 'a' * 64 + '  Cargo.lock\n')
    put('machine.txt', 'cpu_model: %s\nsynthetic: NOT measured data\n' % cls)
    put('rustc.txt', 'rustc (synthetic)\n')
    put('layouts.txt', ''.join('%s %d %s\n' % (b, i, '0' * 64 if same_layout
                                               else '%064x' % (i + 100 * k))
                               for k, b in enumerate('AB') for i in range(1, 13)))
    put('activation.jsonl', ''.join(json.dumps({
        'scenario': s, 'arm': 'sefer_carve1', 'carve_first_resolved': True,
        'carve_first_counters': {'carve_first_blocks_before_first_discovery': act}})
        + '\n' for s in ACTIVATION))
    return d


def selftest():
    grid = T.expected_grid()
    assert len(grid) == 672
    for a in ARMS:      # every arm holds every position equally often
        pos = [p for s, _r, p, x in grid if x == a and s == 'wild']
        assert sorted(set(pos)) == list(range(1, 9)), pos
        assert len({pos.count(p) for p in range(1, 9)}) == 1, a
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        j = load_job(synthetic(td / 'ok'))
        for s in SCENARIOS:
            assert abs(j['results']['sefer'][s]['time']['gm'] - 1.02) < 1e-9
            assert abs(j['results']['sefer_carve1'][s]['time']['gm'] - 0.95) < 1e-9
            assert abs(j['direct'][s][0][0] - 0.95 / 1.02) < 1e-9
        for name, kw, exc in (('act', {'act': 0}, Void), ('swap', {'swap': True}, Void),
                              ('layout', {'same_layout': True}, Void)):
            try:
                load_job(synthetic(td / name, **kw))
            except exc:
                pass
            else:
                raise AssertionError(name + ' accepted')
        # packed campaign: sefer fails time, carve1 passes; carve1 breaches memory
        art, tasks = td / 'art', []
        specs = [dict(sefer=1.2, rss=200)] * 3 + [dict(sefer=1.0, carve=1.3)] \
            + [dict(cls=STOP_CLASSES[1], control=1.2)] * 3
        for i, kw in enumerate(specs, 1):
            synthetic(art / ('j%d' % i), **kw)
            tasks.append({'task_id': 'j%d' % i, 'dir': 'j%d' % i, 'run_id': i,
                          'run_attempt': 1, 'job': 'p627-slot', 'artifact_name': 'j%d' % i})
        (td / 'tasks.json').write_text(json.dumps(tasks), encoding='utf-8')
        PACK.build_package(art, td / 'tasks.json', td / 'results')
        jobs = load_package(td / 'results')
        text = render(jobs)

        def cell(section, cls):
            sec = text.split('## %s\n' % section)[1].split('\n## ')[0]
            return [l for l in sec.splitlines() if l.startswith('| ' + cls)][0]
        assert cell('sefer against mi: time', STOP_CLASSES[0]).count('| F') == 7
        assert cell('sefer_carve1 against mi: time', STOP_CLASSES[0]).count('| P') == 7
        assert cell('sefer against mi: memory', STOP_CLASSES[0]).count('| P') == 7
        assert cell('sefer_carve1 against mi: memory', STOP_CLASSES[0]).count('| F') == 7
        # a failed anchor removes the time cell of both candidates, not memory
        for a in CANDIDATES:
            assert cell(a + ' against mi: time', STOP_CLASSES[1]).count('| ID') == 7
            assert cell(a + ' against mi: memory', STOP_CLASSES[1]).count('| P') == 7
        assert 'stop rule: CONTINUE' in text
        assert csv(jobs).count('\n') == 1 + 7 * 7 * 2
    print('P627 tools selftest OK')
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--selftest', action='store_true')
    sub = ap.add_subparsers(dest='mode')
    sub.add_parser('order')
    for n in ('collect', 'reduce'):
        sub.add_parser(n).add_argument('--dir', required=True)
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
            return selftest()
        if a.mode == 'order':
            print('\n'.join(T.order_lines()))
        elif a.mode == 'collect':
            print('p627 collect ok: %d records' % T.collect_dir(a.dir))
        elif a.mode == 'reduce':
            sys.stdout.write(render_job(a.dir))
        elif a.mode == 'pack':
            man = PACK.build_package(a.art_root, a.tasks_json, a.out_dir)
            print('p627 pack ok: %d jobs' % len(man['tasks']))
        elif a.mode == 'digest':
            jobs = load_package(a.results)
            text = render(jobs)
            if a.csv:
                pathlib.Path(a.csv).write_text(csv(jobs), encoding='utf-8', newline='\n')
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
