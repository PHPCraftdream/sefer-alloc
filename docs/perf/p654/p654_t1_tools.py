#!/usr/bin/env python3
"""P654 T1 tools (task #589): does the product's shared Large region keep the
speed of the P646 emulator? Preregistration docs/perf/P654_T1_PREREG.md.

The grid, collect, record checks, ledger and selection logic are those of
P646 (and through it P638 / P626), imported as a private instance; this file
sets the five arms, the product's activation checks and the T1 rules.

  order                              print the 600-row launch grid
  mimalloc-features --out FILE       resolved mimalloc features, two builds
  collect  --dir DIR                 timing_* files -> raw.jsonl
  reduce   --dir DIR                 validate one job, print its table
  pack     --art-root DIR --out-dir DIR
  digest   --results DIR [--repeat] [--write FILE | --check FILE]
  selftest                           (p654_t1_selftest.py)

Standard library only; run with `python -B -I -X utf8`.
"""
import argparse
import importlib.util
import json
import math
import pathlib
import re
import statistics
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent


def _instance(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Private instance: its constants are replaced, P646's files stay intact.
M = _instance('p654_p646', HERE.parent / 'p646' / 'p646_tools.py')
P, T, PACK, Invalid, Void = M.P, M.T, M.PACK, M.Invalid, M.Void

# ---- preregistered constants (frozen before data) ----
ARMS = ('r64', 'product', 'prod', 'prod_control', 'mi')
JUDGE_ARM = {'r64': 'region_r64', 'product': 'sefer_region_always',
             'prod': 'sefer_default', 'prod_control': 'sefer_default', 'mi': 'mi'}
LABEL = {'r64': 'region_r64', 'product': 'sefer_region_always',
         'prod': 'sefer_default', 'prod_control': 'sefer_default (anchor)',
         'mi': 'mi'}
BUILDS = {'B': 'production-fast large-region'}
SCENARIOS, PRIMARY = M.SCENARIOS, M.PRIMARY
ROUNDS, N_JOBS, VENDORS, M_MAX = M.ROUNDS, M.N_JOBS, M.VENDORS, M.M_MAX
TIME_BOUND, PEAK_BOUND = 1.025, 0.95   # product/r64; product peak over mi
HUGE_SHARE_MIN = M.HUGE_SHARE_MIN
CONTROL_WINDOW = M.CONTROL_WINDOW
REQUESTED = ('LargeRegionConfig { mode: Some(Always), region_bytes: None, '
             'max_bytes: None, max_block_bytes: None, idle_bytes: None }')
RESOLVED = ('ResolvedLargeRegion { mode: Always, region_shift: 28, max_regions: 16, '
            'uses_share: true, max_block_slots: 512, idle_chunks: 128 }')
NO_REFUSAL = ('map_refused', 'purge_refused')       # share_refused: reported
TRIAL_TITLE = 'p654-t1 trial'
MIMALLOC = ('libmimalloc-sys', 'mimalloc')
MIMALLOC_BUILDS = ('production', BUILDS['B'])

# The P646 instance runs on these.
M.ARMS, M.JUDGE_ARM, M.BUILDS = ARMS, JUDGE_ARM, BUILDS
M.BLOCKS = {'large_dense': 4, 'large': 2, 'wild': 2, 'phase': 2}
M.ARM_BUILD = {a: 'B' for a in ARMS}
M.KEEP = M.KEEP + ('large_region',)
P.ARMS, P.ARM_BUILD = ARMS, M.ARM_BUILD
T.ARMS = ARMS
T.N_RECORDS = ROUNDS * len(ARMS) * sum(M.BLOCKS.values())
PACK.MANIFEST_SCHEMA = 'p654-t1-results-manifest.v1'
PACK.archive_name = lambda run_id, attempt: 'p654t1-r%d-a%d.tar.gz' % (run_id, attempt)

_p646_check_region, _p646_load_ledger = M.check_region, M.load_ledger
order_for, expected_grid = M.order_for, M.expected_grid
binary_label, seed_of = M.binary_label, M.seed_of
_by, _text = M._by, M._text


def check_region(rec, arm, where):
    """Per launch: the emulator ran its region (P646 rule); the product arm ran
    the requested and resolved configuration (R26-4)."""
    _p646_check_region(rec, arm, where)
    lr = rec.get('large_region')
    if arm != 'product':
        if lr is not None:
            raise Void('%s: a large_region record on a non-product arm' % where)
        return
    if not isinstance(lr, dict) or lr.get('requested') != REQUESTED \
            or lr.get('resolved') != RESOLVED:
        raise Void('%s: requested or resolved large_region' % where)
    if lr.get('in_force', 0) is not None:
        raise Void('%s: a timed build with diagnostic counters' % where)


M.check_region = check_region


# ------------------------------------------------------------------ one job
def check_activation(d):
    """Diagnostic build of the same source (no timing): the product arm's
    values in force and region counters; peak retention in sefer_default."""
    recs = [T.P608.strict_json(l)
            for l in _text(d, 'activation.jsonl').splitlines()]
    if [r.get('arm') for r in recs] != [JUDGE_ARM['product'], JUDGE_ARM['prod']]:
        raise Invalid('activation.jsonl arms')
    for r in recs:
        if r.get('scenario') != PRIMARY or r.get('config_conflicts') != 0:
            raise Void('activation: scenario or config conflicts')
    lr = recs[0].get('large_region')
    g = lr.get('in_force') if isinstance(lr, dict) else None
    if not isinstance(g, dict) or lr.get('requested') != REQUESTED \
            or lr.get('resolved') != RESOLVED or g.get('config') != RESOLVED:
        raise Void('activation: requested, resolved or in-force large_region')
    if min(g.get('regions_created', 0), g.get('runs_carved', 0)) <= 0:
        raise Void('activation: no regions created or runs carved')
    if g.get('advice_refused') is not False \
            or any(g.get(k) != 0 for k in NO_REFUSAL):
        raise Void('activation: a region, advice or purge was refused')
    p = recs[1].get('p637')
    if not isinstance(p, dict) or p.get('on') is not True:
        raise Void('activation: peak retention is not active in sefer_default')
    return g


def mimalloc_features(metadata):
    """Resolved features of the mimalloc crates in one `cargo metadata`."""
    names = {p['id']: p['name'] for p in metadata['packages']}
    got = {names[n['id']]: sorted(n['features'])
           for n in metadata['resolve']['nodes'] if names[n['id']] in MIMALLOC}
    if sorted(got) != sorted(MIMALLOC):
        raise Invalid('cargo metadata lacks a mimalloc crate')
    return json.dumps(got, sort_keys=True, separators=(',', ':'))


def write_mimalloc_features(out):
    rows = []
    for features in MIMALLOC_BUILDS:
        p = subprocess.run(['cargo', 'metadata', '--format-version', '1', '--locked',
                            '--features', features], capture_output=True, check=True)
        rows.append('%s\t%s\n' % (features, mimalloc_features(json.loads(p.stdout))))
    pathlib.Path(out).write_text(''.join(rows), encoding='utf-8', newline='\n')


def check_mimalloc(d):
    """`mi` comes from the one build: it must compile the mimalloc a `production`
    build compiles."""
    rows = [l.split('\t') for l in _text(d, 'mimalloc.txt').splitlines()]
    if [r[0] for r in rows] != list(MIMALLOC_BUILDS) or any(len(r) != 2 for r in rows):
        raise Invalid('mimalloc.txt rows')
    if rows[0][1] != rows[1][1]:
        raise Void('mimalloc features differ between the two builds')


def round_ratio(rows, scenario, num, den):
    """(point, low, high) of the per-link-order ratios of mean ns_per_op."""
    out = []
    for rd in range(1, ROUNDS + 1):
        m = [statistics.mean(r['ns_per_op'] for r in _by(rows, scenario, a)
                             if r['round'] == rd) for a in (num, den)]
        out.append(m[0] / m[1])
    return T.geom_ci(out)


def reduce_rows(rows):
    out = {}
    for s in SCENARIOS:
        x = {'ratio': {a: round_ratio(rows, s, a, 'mi') for a in ARMS if a != 'mi'},
             'r64': round_ratio(rows, s, 'product', 'r64'),
             'default': round_ratio(rows, s, 'product', 'prod'),
             'anchor': round_ratio(rows, s, 'prod_control', 'prod')[0]}
        x['anchor_ok'] = CONTROL_WINDOW[0] <= x['anchor'] <= CONTROL_WINDOW[1]
        for key, col in (('peak', 'peak_rss'), ('faults', 'faults'),
                         ('ns', 'ns_per_op')):
            x[key] = {a: M._median(_by(rows, s, a), col) for a in ARMS}
        x['huge'] = {a: statistics.median(
            r['anon_huge_peak'] / r['peak_rss'] for r in _by(rows, s, a))
            for a in ARMS}
        out[s] = x
    return out


def load_job(d):
    d = pathlib.Path(d)
    ident = T.load_identity(d)
    for name in ('layouts.txt', 'activation.jsonl', 'features_b.txt', 'rustc.txt',
                 'mimalloc.txt'):
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    if _text(d, 'features_b.txt') != BUILDS['B']:
        raise Void('build features')
    thp = T.parse_machine_fields(ident['machine_text']).get('THP enabled', '')
    if not re.search(r'\[(always|madvise)\]', thp):
        raise Void('THP is not available on this host: %r' % thp)
    check_mimalloc(d)
    M.check_layouts(d)
    active = check_activation(d)
    rows = M.load_records(
        (d / 'raw.jsonl').read_text(encoding='utf-8').splitlines(),
        (d / 'order.txt').read_text(encoding='utf-8').splitlines())
    res = reduce_rows(rows)
    x = res[PRIMARY]
    if not x['anchor_ok']:
        raise Void('anchor sefer_default twice of %s is %.3f, outside %.2f..%.2f'
                   % ((PRIMARY, x['anchor']) + CONTROL_WINDOW))
    for a in ('r64', 'product'):
        if x['huge'][a] < HUGE_SHARE_MIN:
            raise Void('huge-page share of %s is %.3f, below %.2f'
                       % (LABEL[a], x['huge'][a], HUGE_SHARE_MIN))
    vendor = M.vendor_of(ident['class_key'])
    if vendor is None:
        raise Void('CPU class %r is neither AMD nor Intel' % ident['class_key'])
    build = {k: ident[k] for k in ('commit', 'tree', 'cargo_lock_sha256')}
    build['rustc'] = _text(d, 'rustc.txt')
    return {'class_key': ident['class_key'], 'vendor': vendor, 'res': res,
            'build': build, 'active': active}


# ------------------------------------------------------------------- series
def load_ledger(path):
    """P646's ledger rules; only the title of a trial differs."""
    runs = _p646_load_ledger(path)
    for line in path.read_text(encoding='utf-8').splitlines():
        run, _sha, _status, title = line.split('\t')
        runs[int(run)]['trial'] = title.startswith(TRIAL_TITLE)
    return runs


M.load_ledger, M.load_job = load_ledger, load_job
load_package = M.load_package


def pack(art_root, out_dir):
    """Every complete job directory under `art_root`; incomplete ones are named
    and left out (the digest then lists their runs as without data)."""
    art_root = pathlib.Path(art_root)
    tasks, skipped = [], []
    for d in sorted(p for p in art_root.iterdir() if p.is_dir()):
        if not all((d / n).is_file() for n in T.DIR_FILES) \
                or not (d / 'raw.jsonl').stat().st_size:
            skipped.append(d.name)
            continue
        m = T.parse_machine_fields((d / 'machine.txt').read_text(encoding='utf-8'))
        tasks.append({'task_id': d.name, 'dir': d.name, 'run_id': int(m['run_id']),
                      'run_attempt': int(m['run_attempt']), 'job': 'p654-t1-slot',
                      'artifact_name': d.name})
    if not tasks:
        raise Invalid('no complete job directory under --art-root')
    with tempfile.TemporaryDirectory() as td:
        listing = pathlib.Path(td) / 'tasks.json'
        listing.write_text(json.dumps(tasks), encoding='utf-8', newline='\n')
        man = PACK.build_package(art_root, listing, out_dir)
    return len(man['tasks']), skipped


# ------------------------------------------------------------------- verdict
def verdict(six, repeat=False):
    """The frozen T1 rules on the six selected jobs -> (numbers, decision)."""
    point, low, high = T.geom_ci([j['res'][PRIMARY]['r64'][0] for j in six])
    peak = max(j['res'][PRIMARY]['peak']['product']
               / j['res'][PRIMARY]['peak']['mi'] for j in six)
    f = {'point': point, 'low': low, 'high': high, 'worst_peak_over_mi': peak}
    if point > TIME_BOUND or peak > PEAK_BOUND:
        text = 'STOP: the pooled point of product/region_r64 is above %.3f or a ' \
               'peak over mi is above %.2f.' % (TIME_BOUND, PEAK_BOUND)
    elif high <= TIME_BOUND:
        text = 'GO: the product keeps the speed of the emulator.'
    elif repeat:
        text = 'STOP: still undecided after the one allowed repeat.'
    else:
        text = 'UNDECIDED: one profile-guided fix and one repeat of the whole ' \
               'series, then stop.'
    return f, text


def _pooled(six, fn):
    return '%.4f [%.4f; %.4f]' % T.geom_ci([fn(j['res']) for j in six])


def _ci(v):
    return '%.4f [%.4f; %.4f]' % v


def render(pkg, repeat=False):
    out = ['# P654 T1 results (GENERATED by p654_t1_tools.py from the packed raw records)',
           '', 'Product arm: `GlobalAlloc` of a static `SeferAlloc::with_config`, mode '
           '`Always`, the layer a program gets as `#[global_allocator]`.',
           'Series commit %s. Series dispatches %d of %d.%s'
           % (pkg['commit'], pkg['used'], M_MAX,
              ' This is the one repeat series.' if repeat else ''), '']
    out += ['- trial run, not evidence: %d' % r for r in pkg['trials']]
    out += ['- series run without job data: %d' % r for r in pkg['no_data']]
    out += ['- void: run %d: %s' % v for v in pkg['void']]
    six = [j for v in VENDORS for j in pkg['selected'][v]]
    out += ['- valid %s jobs: %d of %d' % (v, len(pkg['selected'][v]), N_JOBS)
            for v in VENDORS]
    out += ['', '## Verdict', '']
    if len(six) != 2 * N_JOBS:
        out.append('pending: insufficient data' if pkg['used'] < M_MAX else
                   'NOT SHOWN: fewer than three valid jobs of a vendor in 12 dispatches')
    else:
        f, text = verdict(six, repeat)
        out += [text, '',
                '- product/region_r64, large_dense, pooled over six jobs: %.4f '
                '[%.4f; %.4f], bound %.3f' % (f['point'], f['low'], f['high'],
                                              TIME_BOUND),
                '- highest product peak over mi in large_dense: %.3f, bound %.2f'
                % (f['worst_peak_over_mi'], PEAK_BOUND),
                '', '## Pooled over the six jobs (reported, no rule)', '',
                '| scenario | product/mi | product/sefer_default | product/region_r64 |',
                '|---|---|---|---|']
        out += ['| %s | %s | %s | %s |' % (
            s, _pooled(six, lambda x: x[s]['ratio']['product'][0]),
            _pooled(six, lambda x: x[s]['default'][0]),
            _pooled(six, lambda x: x[s]['r64'][0])) for s in SCENARIOS]
    for j in sorted(pkg['jobs'], key=lambda j: j['run']):
        g = j['active']
        out += ['', '## run %d, %s' % (j['run'], j['class_key']), '',
                'Diagnostic build, large_dense: regions created %d, runs carved %d, '
                'share refused %d, map refused %d, purge refused %d, advice refused %s.'
                % (g['regions_created'], g['runs_carved'], g.get('share_refused', 0),
                   g['map_refused'], g['purge_refused'], g['advice_refused'])]
        for s in SCENARIOS:
            y = j['res'][s]
            out += ['', '### %s (anchor %.3f)' % (s, y['anchor']), '',
                    'product/region_r64 %s; product/sefer_default %s.'
                    % (_ci(y['r64']), _ci(y['default'])), '',
                    '| arm | ns/op median | time over mi [95 % CI] | peak MiB | peak '
                    'over mi | faults | huge share |', '|---|---|---|---|---|---|---|']
            out += ['| %s | %.1f | %s | %.0f | %.3f | %d | %.3f |' % (
                LABEL[a], y['ns'][a], _ci(y['ratio'][a]) if a != 'mi' else '1',
                y['peak'][a] / (1 << 20), y['peak'][a] / y['peak']['mi'],
                y['faults'][a], y['huge'][a]) for a in ARMS]
    return '\n'.join(out).rstrip('\n') + '\n'


def render_job(d):
    j = load_job(d)
    out = ['class: ' + j['class_key'],
           '| scenario | product/r64 | product/mi | product/default | r64/mi '
           '| product peak/mi | anchor |', '|' + '---|' * 7]
    for s in SCENARIOS:
        x = j['res'][s]
        out.append('| %s | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f |' % (
            s, x['r64'][0], x['ratio']['product'][0], x['default'][0],
            x['ratio']['r64'][0], x['peak']['product'] / x['peak']['mi'],
            x['anchor']))
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    sub.add_parser('order')
    sub.add_parser('selftest')
    sub.add_parser('mimalloc-features').add_argument('--out', required=True)
    for n in ('collect', 'reduce'):
        sub.add_parser(n).add_argument('--dir', required=True)
    p = sub.add_parser('pack')
    for o in ('--art-root', '--out-dir'):
        p.add_argument(o, required=True)
    g = sub.add_parser('digest')
    g.add_argument('--results', required=True)
    g.add_argument('--repeat', action='store_true')
    g.add_argument('--write')
    g.add_argument('--check')
    a = ap.parse_args()
    try:
        if a.mode == 'selftest':
            test = _instance('p654_t1_selftest', HERE / 'p654_t1_selftest.py')
            return test.run(sys.modules[__name__])
        if a.mode == 'order':
            print('\n'.join(T.order_lines()))
        elif a.mode == 'mimalloc-features':
            write_mimalloc_features(a.out)
        elif a.mode == 'collect':
            print('p654-t1 collect ok: %d records' % M.collect_dir(a.dir))
        elif a.mode == 'reduce':
            sys.stdout.write(render_job(a.dir))
        elif a.mode == 'pack':
            n, skipped = pack(a.art_root, a.out_dir)
            print('p654-t1 pack ok: %d jobs' % n)
            for name in skipped:
                print('left out, incomplete: ' + name)
        else:
            text = render(load_package(a.results), a.repeat)
            if a.check:
                ok = pathlib.Path(a.check).read_bytes() == text.encode('utf-8')
                print('p654-t1 digest --check: ' + ('PASS' if ok else 'FAIL'))
                return 0 if ok else 1
            if a.write:
                pathlib.Path(a.write).write_text(text, encoding='utf-8', newline='\n')
            else:
                sys.stdout.write(text)
    except (Void, Invalid) as e:
        print('P654-T1: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
