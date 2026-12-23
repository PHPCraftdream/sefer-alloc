#!/usr/bin/env python3
"""P645 slot tools (task #590); design
docs/perf/P645_WINDOWS_G1_STANDING_DESIGN.md.

Estimators, cell rules, ledger and VOID logic, packer and activation checks are
those of P638, P627 and P626, imported as private instances; this file sets the
Windows launch order, the runner's counters, the census rule and the report.

  order                      print the 2688-row launch grid
  identity --out DIR         job identity files (clean checkout)
  run      --bin-dir DIR --out DIR
  collect  --dir DIR         launches.jsonl -> raw.jsonl
  reduce   --dir DIR         validate one job, print its table
  census   --art-root DIR    census.tsv rows from downloaded census artifacts
  pack     --art-root DIR --tasks-json FILE --out-dir DIR
  digest   --results DIR [--write FILE | --check FILE] [--csv FILE]
  selftest                   (p645_selftest.py)

`digest` reads DIR/census.tsv and DIR/dispatches.tsv, the unedited output of
  gh run list --workflow p645_slot.yml -L 200 \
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


# A private instance of P638 (which holds private instances of P627 and P626).
P = _instance('p645_base_p638', HERE.parent / 'p638' / 'p638_tools.py')
RUN = _instance('p645_runner', HERE / 'p645_runner.py')
LAYOUT = _instance('p645_layout', HERE / 'p645_layout.py')
H, T, PACK, CELLS = P.H, P.T, P.PACK, P.CELLS
Invalid, Void = P.Invalid, P.Void

# ---- preregistered constants (frozen before data) ----
ARMS, JUDGE_ARM, BUILDS = P.ARMS, P.JUDGE_ARM, P.BUILDS
ROUNDS, BLOCKS = P.ROUNDS, P.BLOCKS
SCENARIOS, binary_label = P.SCENARIOS, P.binary_label
CANDIDATES = ('prod', 'fast')
NAMES = {'prod': 'production', 'fast': 'production-fast'}
M_MAX = 40
CENSUS_JOBS, CENSUS_SHARE = 10, 0.20
FASTER, HALF_WIDTH_MAX = 1.00, 0.05
CENSUS = 'census.tsv'
# 4x4 Williams square: inside it every arm follows every other arm once; taken
# twice per round, no arm follows itself at a row boundary either.
WILLIAMS = ((0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1))


def order_for_round(r):
    k = (r - 1) % len(ARMS)
    labels = ARMS[k:] + ARMS[:k]
    return tuple(labels[i] for row in WILLIAMS * 2 for i in row)


T.order_for_round = order_for_round
PACK.MANIFEST_SCHEMA = 'p645-results-manifest.v1'
PACK.ALLOWED_EXTRA_FILES = PACK.ALLOWED_EXTRA_FILES + (CENSUS,)
PACK.archive_name = lambda run_id, attempt: 'p645-r%d-a%d.tar.gz' % (run_id, attempt)


# ------------------------------------------------------------------- collect
def collect_dir(d):
    """order.txt + launches.jsonl -> raw.jsonl; fail closed."""
    d = pathlib.Path(d)
    read = T.P608._read_text
    if read(d, 'order.txt').splitlines() != T.order_lines():
        raise Invalid('order.txt does not match the %d-row grid' % T.N_RECORDS)
    launches = (d / 'launches.jsonl').read_text(encoding='utf-8').splitlines()
    grid = T.expected_grid()
    if len(launches) != len(grid):
        raise Invalid('launches.jsonl holds %d rows' % len(launches))
    lines = []
    for (scenario, rd, pos, arm), line in zip(grid, launches):
        x = T.P608.strict_json(line)
        if (x['scenario'], x['round'], x['position'], x['arm']) \
                != (scenario, rd, pos, arm):
            raise Invalid('launch out of order at %s r%d p%d' % (scenario, rd, pos))
        if x['binary'] != binary_label(arm, rd):
            raise Void('%s r%d p%d ran binary %r' % (scenario, rd, pos, x['binary']))
        text = x['stdout'].replace('\r\n', '\n')
        records = [l for l in text.splitlines() if l.startswith('{')]
        if not text.endswith('\n') or len(records) != 1 or text.count('\n') != 1:
            raise Invalid('stdout of %s r%d p%d must hold one JSON line'
                          % (scenario, rd, pos))
        rec = T.P608.strict_json(records[0])
        if rec.get('scenario') != scenario or rec.get('arm') != JUDGE_ARM[arm]:
            raise Invalid('record scenario/arm mismatch')
        for key in ('peak_ws', 'peak_commit', 'cycles'):
            if type(x[key]) is not int or x[key] <= 0:
                raise Invalid('runner counter %s is %r' % (key, x[key]))
        inner = rec.get('peak_rss')
        if type(inner) is not int or x['peak_ws'] < inner:
            raise Invalid('peak working set after exit is below the judge value')
        out = {k: rec[k] for k in P.KEEP if k in rec}
        if isinstance(out.get('compact_prefix'), dict):
            out['compact_prefix'] = {k: out['compact_prefix'].get(k)
                                     for k in T.COMPACT_EXPECTED}
        out.update(arm=arm, round=rd, position=pos, binary=x['binary'],
                   peak_rss=x['peak_ws'], judge_peak_rss=inner,
                   peak_commit=x['peak_commit'], cycles=x['cycles'],
                   user_ms=(x['user_100ns'] + 5000) // 10000,
                   kernel_ms=(x['kernel_100ns'] + 5000) // 10000)
        lines.append(json.dumps(out, separators=(',', ':'), sort_keys=True))
    blob = ('\n'.join(lines) + '\n').encode('utf-8')
    if len(blob) >= PACK.MAX_UNCOMPRESSED:
        raise Invalid('raw.jsonl is %d bytes, above the packer limit' % len(blob))
    (d / 'raw.jsonl').write_bytes(blob)
    return len(lines)


# ------------------------------------------------------------------ one job
def check_layouts(d):
    """24 relinks: all binaries and all /MAP orders distinct, the order follows
    the section names, prefetchw outside mimalloc only and always in B."""
    rows = [l.split() for l in P._text(d, 'layouts.txt').splitlines()]
    want = [(b, str(s)) for b in BUILDS for s in range(1, ROUNDS + 1)]
    if any(len(r) != 8 or not all(r[i].isdigit() for i in (3, 5, 6, 7))
           for r in rows) or [tuple(r[:2]) for r in rows] != want:
        raise Invalid('layouts.txt is not the 24-row build x seed grid')
    for i, what in ((2, 'binary'), (4, 'symbol order')):
        if len({r[i] for r in rows}) != len(rows):
            raise Void('two link orders gave the same ' + what)
    for r in rows:
        build, seed, count, pairs, good = r[0], r[1], int(r[3]), int(r[6]), int(r[7])
        if (count == 0) != (build == 'A'):
            raise Void('binary %s%s holds %d prefetchw instructions'
                       % (build, seed, count))
        if pairs < LAYOUT.ORDER_MIN_PAIRS or good < LAYOUT.ORDER_MIN_SHARE * pairs:
            raise Void('binary %s%s: the /MAP order does not follow the section '
                       'names (%d of %d)' % (build, seed, good, pairs))


def reduce_rows(rows):
    """P638 estimators for both candidates, plus commit and cycles medians."""
    res, stats = P.reduce_rows(rows)
    for s in SCENARIOS:
        for key, field in (('commit', 'peak_commit'), ('cycles', 'cycles')):
            stats[s][key] = {a: statistics.median(
                r[field] for r in P._by(rows, s, a)) for a in ARMS}
    return res, stats


def load_job(d):
    d = pathlib.Path(d)
    ident = T.load_identity(d)
    for name in ('layouts.txt', 'activation.jsonl', 'features_b.txt',
                 'cargo-fast-lines.txt', 'rustc.txt'):
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    P.check_features(d)
    check_layouts(d)
    P.check_retention(d)
    rows = T.load_records(
        (d / 'raw.jsonl').read_text(encoding='utf-8').splitlines(),
        (d / 'order.txt').read_text(encoding='utf-8').splitlines())
    for r in rows:
        if r.get('binary') != binary_label(r['arm'], r['round']):
            raise Void('arm %s round %d ran binary %r'
                       % (r['arm'], r['round'], r.get('binary')))
        if r.get('binary_mode') != 'feature_off':
            raise Void('arm %s ran in binary %r' % (r['arm'], r.get('binary_mode')))
        for key in ('peak_commit', 'cycles'):
            if type(r.get(key)) is not int or r[key] <= 0:
                raise Invalid('record without runner counter ' + key)
    res, stats = reduce_rows(rows)
    P.check_end_rss(stats)
    build = {k: ident[k] for k in ('commit', 'tree', 'cargo_lock_sha256')}
    build['rustc'] = (d / 'rustc.txt').read_text(encoding='utf-8')
    return {'class_key': ident['class_key'], 'results': res, 'direct': stats,
            'build': build}


# ------------------------------------------------------------------- census
def census_rows(art_root):
    """One row per downloaded census artifact directory (its machine.txt)."""
    out = []
    for f in pathlib.Path(art_root).glob('*/machine.txt'):
        text = f.read_text(encoding='utf-8')
        m = T.parse_machine_fields(text)
        if m.get('dispatch_note', '').startswith('census') \
                and m.get('run_attempt') == '1':
            out.append((int(m['run_id']), T.parse_machine_class(text),
                        m.get('os_build', ''), m.get('runner_image', '')))
    return ''.join('%d\t%s\t%s\t%s\n' % r for r in sorted(out))


def stop_classes(results, series):
    """CPU classes with at least 20 % of the first ten census jobs."""
    path = pathlib.Path(results) / CENSUS
    if not path.is_file():
        raise Invalid('missing %s in the results dir' % CENSUS)
    rows = sorted((int(l.split('\t')[0]), l.split('\t')[1])
                  for l in path.read_text(encoding='utf-8').splitlines())
    if len(rows) < CENSUS_JOBS or len({r for r, _c in rows}) != len(rows):
        raise Invalid('the census needs %d distinct runs' % CENSUS_JOBS)
    rows = rows[:CENSUS_JOBS]
    if series and rows[-1][0] >= min(series):
        raise Invalid('a census run is later than the first series dispatch')
    classes = [c for _r, c in rows]
    found = sorted({c for c in classes
                    if classes.count(c) >= CENSUS_SHARE * CENSUS_JOBS})
    if not found:
        raise Invalid('no CPU class reaches the census share')
    return tuple(found)


# ------------------------------------------------------------------- series
def load_ledger(path):
    """run id -> {sha, trial}; census and trial runs are never evidence."""
    if not path.is_file():
        raise Invalid('missing %s in the results dir' % P.LEDGER)
    runs = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        parts = line.split('\t')
        if len(parts) != 4 or not parts[0].isdigit() \
                or not re.fullmatch('[0-9a-f]{40}', parts[1]):
            raise Invalid('%s line is not `id sha status title`: %r' % (P.LEDGER, line))
        run = int(parts[0])
        if run in runs:
            raise Invalid('%s lists run %d twice' % (P.LEDGER, run))
        if parts[2] != 'completed':
            raise Invalid('run %d is not completed; wait for it' % run)
        census = parts[3].startswith('p645 census')
        runs[run] = {'sha': parts[1], 'census': census,
                     'trial': census or parts[3].startswith('p645 trial')}
    return runs


H.CANDIDATES = CANDIDATES
H.TRIAL_RUNS = ()
H.load_ledger = load_ledger
H.load_job = load_job


def load_package(results):
    H.M_MAX = M_MAX
    pkg = H.load_package(results)
    runs = load_ledger(pathlib.Path(results) / P.LEDGER)
    pkg['trials'] = [r for r in pkg['trials'] if not runs[r]['census']]
    pkg['stop_classes'] = stop_classes(
        results, [r for r, v in runs.items() if not v['trial']])
    H.STOP_CLASSES = pkg['stop_classes']
    return pkg


# ------------------------------------------------------------------- render
def strictly_faster(ev, cls, scenario):
    sel = ev['by_class'][cls]['scenarios'][scenario]['time']['selected']
    return len(sel) == CELLS.N_MIN and all(r['time_high'] < FASTER for r in sel)


def stopped(pkg):
    covered = all(CELLS.class_coverage(
        [j['cells']['fast'] for j in pkg['jobs']], c)['covered']
        for c in pkg['stop_classes'])
    return covered or pkg['used'] >= M_MAX


def report_class(pkg, ev, c):
    mine = [j for j in pkg['jobs'] if j['direct'] is not None
            and j['cells']['fast']['class_key'] == c]
    if not mine:
        return []
    stats = [j['direct'] for j in mine]
    out = ['## ' + c, '',
           'Time. Selected jobs are the first three valid ones; pooled is over '
           'all %d valid jobs of the class.' % len(mine), '',
           '| scenario | prod/mi, selected jobs | fast/mi, selected jobs '
           '| prod/mi pooled | fast/mi pooled | fast/prod pooled |',
           '|---|---|---|---|---|---|']
    for s in SCENARIOS:
        sel = ['<br>'.join(P._ci((r['time_gm'], r['time_low'], r['time_high']))
                           for r in ev[a]['by_class'][c]['scenarios'][s]['time']
                           ['selected']) or '-' for a in CANDIDATES]
        out.append('| %s | %s | %s |' % (s, ' | '.join(sel), ' | '.join(
            P._pooled_text(stats, s, p) for p in
            (('prod', 'mi'), ('fast', 'mi'), ('fast', 'prod')))))
    out += ['', 'Memory in the selected jobs: peak working set (verdict) with '
            'peak commit (no verdict), arm over mi, delta in MiB.', '',
            '| scenario | arm | peak working set | peak commit |', '|---|---|---|---|']
    for s in SCENARIOS:
        for a in CANDIDATES:
            ids = [r['run_id'] for r in
                   ev[a]['by_class'][c]['scenarios'][s]['memory']['selected']]
            col = []
            for key in ('peak', 'commit'):
                col.append('<br>'.join('%.3f (%+.1f)' % (
                    j['direct'][s][key][a] / j['direct'][s][key]['mi'],
                    (j['direct'][s][key][a] - j['direct'][s][key]['mi']) / T.MIB)
                    for j in mine if j['cells'][a]['run_id'] in ids) or '-')
            out.append('| %s | %s | %s |' % (s, a, ' | '.join(col)))
    return out + ['']


def render(pkg):
    jobs = pkg['jobs']
    H.STOP_CLASSES = pkg['stop_classes']
    ev = {a: H.evaluate(jobs, a) for a in CANDIDATES}
    void = [j['cells']['fast'] for j in jobs if j['cells']['fast']['status'] == 'VOID']
    cov = {c: CELLS.class_coverage([j['cells']['fast'] for j in jobs], c)['covered']
           for c in pkg['stop_classes']}
    out = ['# P645 results (GENERATED by p645_tools.py from the packed raw records)',
           '', 'Series commit %s. Series dispatches %d of %d; void jobs %d.'
           % (pkg['commit'], pkg['used'], M_MAX, len(void)), '']
    out += ['- trial run, not evidence: %d' % r for r in pkg['trials']]
    out += ['- series run without job data: %d' % r for r in pkg['no_data']]
    out += ['- void: run %d attempt %d: %s'
            % (v['run_id'], v['run_attempt'], v['reason']) for v in void]
    out += ['- stop class from the census `%s`: %s'
            % (c, 'covered' if ok else 'NOT covered') for c, ok in cov.items()]
    stop = stopped(pkg)
    out += ['- stop rule: ' + ('STOP' if stop else 'CONTINUE'), '', '## Verdicts', '']
    if not stop:
        out.append('pending: the stop rule is not reached')
        return '\n'.join(out) + '\n'
    for a in CANDIDATES:
        faster = ['%s %s' % (c, s) for c in pkg['stop_classes'] for s in SCENARIOS
                  if strictly_faster(ev[a], c, s)]
        bad = ['%s %s %s' % (c, s, x) for c in ev[a]['classes'] for s in SCENARIOS
               for x in CELLS.AXES if H._verdict(ev[a], c, s, x) == 'FAIL']
        out += ['- %s (`sefer_default`) against mimalloc: %s'
                % (NAMES[a], H.goal_verdict(ev[a])),
                '  - failing cells: ' + (', '.join(bad) or 'none'),
                '  - strictly faster in %d of %d stop-class scenarios: %s'
                % (len(faster), len(SCENARIOS) * len(pkg['stop_classes']),
                   ', '.join(faster) or 'none')]
    out += ['', 'P: the upper bound is at most 1.10 (time) or there is no violation '
            '(memory) in all of the first three valid jobs. F: it is not. ID: fewer '
            'than three valid jobs.', '']
    for a in CANDIDATES:
        for axis in CELLS.AXES:
            out += ['## %s against mi: %s' % (a, axis), '',
                    '| class | ' + ' | '.join(SCENARIOS) + ' |',
                    '|---|' + '---|' * len(SCENARIOS)]
            out += ['| %s | %s |' % (c, ' | '.join(
                H.MARK[H._verdict(ev[a], c, s, axis)] for s in SCENARIOS))
                for c in ev[a]['classes']]
            out.append('')
    out += ['Everything below is reported without a verdict.', '']
    classes = ev['fast']['classes']
    for c in classes:
        out += report_class(pkg, ev, c)
    every = [j['direct'] for j in jobs if j['direct'] is not None]
    if every:
        out += ['## Slow launches (above %.2f x the median of job, scenario and '
                'arm), all valid jobs' % P.SLOW_FACTOR, '',
                '| class | scenario | fast | prod | difference, points | trigger |',
                '|---|---|---|---|---|---|']
        out += [P.slow_row('all', every, s) for s in P.SLOW_SCENARIOS]
        out += ['', '## Process CPU time and cycles, working set at the end', '',
                'Range of the job medians over all valid jobs.', '',
                '| scenario | arm | CPU, ms | cycles, 10^6 | end working set, MiB |',
                '|---|---|---|---|---|']
        for s in SCENARIOS:
            for a in ARMS:
                col = []
                for key, div in (('cpu', 1), ('cycles', 1e6), ('end', T.MIB)):
                    v = [x[s][key][a] / div for x in every]
                    col.append('%.1f..%.1f' % (min(v), max(v)))
                out.append('| %s | %s | %s |' % (s, a, ' | '.join(col)))
    return '\n'.join(out).rstrip('\n') + '\n'


def render_job(d):
    j = load_job(d)
    pairs = (('prod', 'mi'), ('fast', 'mi'), ('fast', 'prod'))
    out = ['class: ' + j['class_key'],
           '| scenario | ' + ' | '.join('%s/%s' % p for p in pairs)
           + ' | anchor | half-width of prod/mi, fast/mi |', '|---|---|---|---|---|---|']
    for s in SCENARIOS:
        x = j['direct'][s]
        half = [(x['ratio'][p][2] - x['ratio'][p][1]) / 2 / x['ratio'][p][0]
                for p in pairs[:2]]
        out.append('| %s | %s | %s | %.1f %%, %.1f %%%s |' % (
            s, ' | '.join(P._ci(x['ratio'][p]) for p in pairs),
            'ok' if x['anchor_ok'] else 'FAILED', 100 * half[0], 100 * half[1],
            ' ABOVE 5 %' if max(half) > HALF_WIDTH_MAX else ''))
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    sub.add_parser('order')
    sub.add_parser('selftest')
    sub.add_parser('identity').add_argument('--out', required=True)
    r = sub.add_parser('run')
    for o in ('--bin-dir', '--out'):
        r.add_argument(o, required=True)
    for n in ('collect', 'reduce'):
        sub.add_parser(n).add_argument('--dir', required=True)
    sub.add_parser('census').add_argument('--art-root', required=True)
    p = sub.add_parser('pack')
    for o in ('--art-root', '--tasks-json', '--out-dir'):
        p.add_argument(o, required=True)
    g = sub.add_parser('digest')
    g.add_argument('--results', required=True)
    for o in ('--write', '--check', '--csv'):
        g.add_argument(o)
    a = ap.parse_args()
    try:
        if a.mode == 'selftest':
            sys.path.insert(0, str(HERE))
            import p645_selftest
            return p645_selftest.run(sys.modules[__name__])
        if a.mode == 'order':
            print('\n'.join(T.order_lines()))
        elif a.mode == 'identity':
            RUN.identity(a.out)
        elif a.mode == 'run':
            RUN.run(sys.modules[__name__], a.bin_dir, a.out)
        elif a.mode == 'collect':
            print('p645 collect ok: %d records' % collect_dir(a.dir))
        elif a.mode == 'reduce':
            sys.stdout.write(render_job(a.dir))
        elif a.mode == 'census':
            sys.stdout.write(census_rows(a.art_root))
        elif a.mode == 'pack':
            man = PACK.build_package(a.art_root, a.tasks_json, a.out_dir)
            print('p645 pack ok: %d jobs' % len(man['tasks']))
        else:
            pkg = load_package(a.results)
            text = render(pkg)
            if a.csv:
                pathlib.Path(a.csv).write_text(H.csv(pkg['jobs']), encoding='utf-8',
                                               newline='\n')
            if a.check:
                ok = pathlib.Path(a.check).read_bytes() == text.encode('utf-8')
                print('p645 digest --check: ' + ('PASS' if ok else 'FAIL'))
                return 0 if ok else 1
            if a.write:
                pathlib.Path(a.write).write_text(text, encoding='utf-8', newline='\n')
            else:
                sys.stdout.write(text)
    except (Void, Invalid) as e:
        print('P645: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
