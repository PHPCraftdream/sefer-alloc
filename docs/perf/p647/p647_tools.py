#!/usr/bin/env python3
"""P647 gate tools for `class-run-records` (task #586); design
docs/perf/P647_CLASS_RUN_RECORDS_GATE_DESIGN.md.

  order        --judge g1|mt                      print the launch grid
  artifacts    --judge J --build B --seed N --messages FILE --out FILE
  activation   --cg-f F --rec-f F --cg-fr F --rec-fr F --out FILE
  oracle       --bin-dir DIR --out FILE           untimed p321 oracle launches
  collect      --judge g1|mt --bin-dir DIR --dir DIR   launch and record
  reduce       --dir DIR                          validate one job, print it
  pack         --art-root DIR --dispatches FILE --out-dir DIR
  digest       --results DIR [--write F | --check F] [--csv F]
  selftest                                        (p647_selftest.py)

`digest` reads DIR/dispatches.tsv, the unedited output of
  gh run list --workflow p647_slot.yml -L 200 \
    --json databaseId,headSha,status,displayTitle \
    --jq '.[] | [.databaseId, .headSha, .status, .displayTitle] | @tsv'

Standard library only; run with `python -B -I -X utf8` from the repository root.
"""
import argparse
import hashlib
import importlib.util
import json
import math
import pathlib
import statistics
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
PERF = HERE.parent


def _instance(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Private instances; the older tools stay intact.
P = _instance('p647_base_p638', PERF / 'p638' / 'p638_tools.py')
T, Invalid, Void = P.T, P.Invalid, P.Void
PKG = _instance('p647_pkg', PERF / 'p631' / 'p631_pkg.py')
SIM = _instance('p647_sim', PERF / 'p631' / 'frozen' / 'stage2' / 'p631_sim.py')
P323 = _instance('p647_p323', PERF / 'p323' / 'p323_driver.py')

# ---- preregistered constants (frozen before data) ----
BUILDS = {'f': 'production-fast',
          'fr': 'production-fast class-run-records',
          'p': 'production'}
SCENARIOS = T.SCENARIOS
ROUNDS, LAYOUTS = 5, 12
JUDGE_ARMS = {'g1': ('f', 'fr', 'ctl'), 'mt': ('f', 'fr', 'ctl', 'production', 'mi')}
JUDGE_BUILDS = {'g1': ('f', 'fr'), 'mt': ('f', 'fr', 'p')}
ARM_BUILD = {'f': 'f', 'fr': 'fr', 'ctl': 'f', 'production': 'p', 'mi': 'p'}
CELLS = tuple((shape, t) for shape in ('fixed64', 'mixed') for t in (2, 4))
CASE_NAME = {c: '%s-t%d' % c for c in CELLS}
PAYLOADS = 262144
GROW64_BLOCKS = 16777216
PROMOTIONS_F = 262144
REFILL_DROP_PER_BLOCK = 1.0     # was 2.5: design section 11
KEEP_G1 = ('arm', 'binary_mode', 'checksum', 'compact_prefix', 'end_rss',
           'kernel_ms', 'ns_per_op', 'ops', 'peak_rss', 'scale', 'scenario',
           'seed', 'smaps_errors', 'user_ms')
KEEP_MT = ('arm', 'case', 'variant', 'shape', 'T', 'seed', 'mode', 'timed_ns',
           'checksum', 'trace_hash', 'counts')
# files of a job directory that are packed
JOB_FILES = ('machine.txt', 'commit.txt', 'tree.txt', 'cargo-lock.sha256',
             'rustc.txt', 'cargo-feature-lines.txt', 'artifacts.txt',
             'binaries.txt', 'activation.json', 'oracle.jsonl', 'g1.jsonl',
             'mt.jsonl')


def grid(judge):
    """(case, round, layout, position, arm). One link order's arms run back to
    back; the start rotates with round + layout, even layouts run backwards."""
    arms = JUDGE_ARMS[judge]
    cases = SCENARIOS if judge == 'g1' else CELLS
    out = []
    for case in cases:
        for rd in range(1, ROUNDS + 1):
            for k in range(1, LAYOUTS + 1):
                shift = (rd + k) % len(arms)
                seq = arms[shift:] + arms[:shift]
                if k % 2 == 0:
                    seq = seq[::-1]
                out += [(case, rd, k, pos, a) for pos, a in enumerate(seq, 1)]
    return out


def case_label(case):
    return case if isinstance(case, str) else CASE_NAME[case]


def order_lines(judge):
    return ['%s\t%d\t%d\t%d\t%s' % ((case_label(c),) + tuple(rest))
            for c, *rest in grid(judge)]


def binary_name(judge, arm, layout):
    return '%s-%s-%d' % (judge, ARM_BUILD[arm], layout)


def cell_id(cell):
    shape, threads = cell
    raw = P323.canonical_json(P323.canonical_map('xmalloc', 'remote', shape,
                                                 threads, None))
    return hashlib.sha256(raw).hexdigest()


def mt_argv(cell, arm, mode):
    return ['--case', 'xmalloc', '--variant', 'remote', '--shape', cell[0],
            '--threads', str(cell[1]), '--arm', 'mi' if arm == 'mi' else 'sefer',
            '--seed', '1', '--mode', mode, '--cell-id', cell_id(cell)]


# ----------------------------------------------------------- launches (CI only)
def _clean_env():
    import os
    return {k: os.environ[k] for k in ('PATH', 'HOME') if k in os.environ}


def _launch(cmd):
    r = subprocess.run(cmd, env=_clean_env(), stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=600)
    if r.returncode != 0:
        raise Invalid('launch failed (%d): %s' % (r.returncode, cmd[-1]))
    lines = [l for l in r.stdout.decode('utf-8').splitlines()
             if l.startswith('{')]
    if len(lines) != 1:
        raise Invalid('a launch must print exactly one JSON line')
    return T.P608.strict_json(lines[0])


def collect(judge, bin_dir, out_dir):
    bin_dir, out_dir = pathlib.Path(bin_dir), pathlib.Path(out_dir)
    tmp = out_dir / 'time.tmp'
    with open(out_dir / (judge + '.jsonl'), 'w', encoding='utf-8',
              newline='\n') as f:
        for case, rd, k, pos, arm in grid(judge):
            name = binary_name(judge, arm, k)
            if judge == 'g1':
                rec = _launch([str(bin_dir / name), case, 'sefer_default', '1', '1'])
                out = {x: rec[x] for x in KEEP_G1 if x in rec}
                if isinstance(out.get('compact_prefix'), dict):
                    out['compact_prefix'] = {
                        x: out['compact_prefix'].get(x) for x in T.COMPACT_EXPECTED}
            else:
                # GNU time forks from a tiny process: its %M is the peak RSS of
                # the judge alone, not of this Python process.
                rec = _launch(['/usr/bin/time', '-o', str(tmp), '-f', '%M %U %S',
                               str(bin_dir / name)] + mt_argv(case, arm, 'time'))
                rss, user, system = tmp.read_text(encoding='utf-8').split()
                out = {x: rec[x] for x in KEEP_MT if x in rec}
                out.update(maxrss_kb=int(rss), user_s=float(user),
                           sys_s=float(system))
            out.update(judge_arm=out.get('arm'), arm=arm, case=case_label(case),
                       round=rd, layout=k, position=pos, binary=name)
            f.write(json.dumps(out, separators=(',', ':'), sort_keys=True) + '\n')
    if tmp.exists():
        tmp.unlink()
    return len(grid(judge))


def oracle(bin_dir, out):
    """One untimed oracle launch per arm and cell: the remote frees are counted
    at the dealloc call site."""
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        for cell in CELLS:
            for arm in ('f', 'fr', 'production', 'mi'):
                rec = _launch([str(pathlib.Path(bin_dir) / binary_name('mt', arm, 1))]
                              + mt_argv(cell, arm, 'oracle'))
                row = {'case': CASE_NAME[cell], 'arm': arm,
                       'oracle': rec.get('oracle'), 'counts': rec.get('counts'),
                       'checksum': rec.get('checksum')}
                f.write(json.dumps(row, separators=(',', ':'), sort_keys=True) + '\n')


def artifacts(judge, build, seed, messages, out):
    """Features cargo really gave the two crates of this build."""
    seen = {}
    for line in pathlib.Path(messages).read_text(encoding='utf-8').splitlines():
        if not line.startswith('{'):
            continue
        m = json.loads(line)
        if m.get('reason') != 'compiler-artifact':
            continue
        name = m['target']['name']
        if name in ('sefer_alloc', 'sefer_segment'):
            seen[name] = ','.join(sorted(m['features'])) or '-'
    if set(seen) != {'sefer_alloc', 'sefer_segment'}:
        raise Invalid('cargo messages lack sefer_alloc or sefer_segment: %s'
                      % sorted(seen))
    with open(out, 'a', encoding='utf-8', newline='\n') as f:
        for name in sorted(seen):
            f.write('%s %s %d %s %s\n' % (judge, build, seed, name, seen[name]))


def callgrind_counts(cg_text, rec_text):
    prof = SIM.parse(cg_text.splitlines())
    rec = next(json.loads(l) for l in rec_text.splitlines() if l.startswith('{'))
    return {'promote_calls': SIM.called(prof, SIM.is_promote),
            'refill_ir': SIM.inclusive(prof, SIM.IS_REFILL),
            'total_ir': prof['total']['Ir'],
            'ops': rec.get('ops'), 'checksum': rec.get('checksum')}


# ------------------------------------------------------------------ one job
def _text(d, name):
    path = d / name
    if not path.is_file():
        raise Invalid('missing run file: ' + name)
    return path.read_text(encoding='utf-8').strip()


def check_features(d):
    lines = dict(l.split(' = ', 1) for l in
                 _text(d, 'cargo-feature-lines.txt').splitlines() if ' = ' in l)
    if '"sefer-segment?/class-run-records"' not in lines.get('class-run-records', ''):
        raise Void('no class-run-records feature in Cargo.toml')
    for name in ('production', 'production-fast'):
        if name not in lines or 'class-run-records' in lines[name]:
            raise Void('%s is missing or already holds class-run-records' % name)
    if '"production"' not in lines['production-fast'] \
            or '"peak-retention"' not in lines['production-fast']:
        raise Void('production-fast is not production + peak-retention ...')


def check_artifacts(d):
    rows = [l.split() for l in _text(d, 'artifacts.txt').splitlines()]
    want = {(j, b, str(s), c) for j in JUDGE_BUILDS for b in JUDGE_BUILDS[j]
            for s in range(1, LAYOUTS + 1) for c in ('sefer_alloc', 'sefer_segment')}
    if any(len(r) != 5 for r in rows) or len(rows) != len(want) \
            or {tuple(r[:4]) for r in rows} != want:
        raise Invalid('artifacts.txt is not the full build x seed x crate grid')
    for judge, build, seed, crate, features in rows:
        have = set(features.split(','))
        label = '%s %s%s %s' % (judge, build, seed, crate)
        if ('class-run-records' in have) != (build == 'fr'):
            raise Void('class-run-records wrong in ' + label)
        if crate == 'sefer_alloc' and ('production' not in have or
                                       ('production-fast' in have) != (build != 'p')):
            raise Void('feature set wrong in ' + label)


def check_binaries(d):
    rows = [l.split() for l in _text(d, 'binaries.txt').splitlines()]
    want = {(j, b, str(s)) for j in JUDGE_BUILDS for b in JUDGE_BUILDS[j]
            for s in range(1, LAYOUTS + 1)}
    if any(len(r) != 4 for r in rows) or len(rows) != len(want) \
            or {tuple(r[:3]) for r in rows} != want:
        raise Invalid('binaries.txt is not the 60-row judge x build x seed grid')
    if len({r[3] for r in rows}) != len(rows):
        raise Void('two builds or link orders gave the same binary')


def check_activation(d):
    a = json.loads(_text(d, 'activation.json'))
    f, fr = a['f'], a['fr']
    for x in (f, fr):
        if x['ops'] != T.OPS['grow64'] or x['checksum'] != T.CHECKSUMS['grow64'] \
                or x['refill_ir'] <= 0:
            raise Void('Callgrind run of grow64 is not the grow64 workload')
    if f['promote_calls'] != PROMOTIONS_F:
        raise Void('leaf promotions in f: %d, expected %d'
                   % (f['promote_calls'], PROMOTIONS_F))
    if fr['promote_calls'] != 0:
        raise Void('leaf promotions in fr: %d, expected 0' % fr['promote_calls'])
    drop = (f['refill_ir'] - fr['refill_ir']) / GROW64_BLOCKS
    if not drop >= REFILL_DROP_PER_BLOCK:
        raise Void('refill in fr is %.3f instructions per block lower, need %.1f'
                   % (drop, REFILL_DROP_PER_BLOCK))


def check_oracle(d):
    rows = [T.P608.strict_json(l) for l in _text(d, 'oracle.jsonl').splitlines()]
    want = [(CASE_NAME[c], a) for c in CELLS for a in ('f', 'fr', 'production', 'mi')]
    if [(r.get('case'), r.get('arm')) for r in rows] != want:
        raise Invalid('oracle.jsonl grid')
    for r in rows:
        o = r.get('oracle') or {}
        if o.get('foreign_free_observed') != PAYLOADS \
                or o.get('foreign_free_consistent') is not True:
            raise Void('%s %s did not free %d blocks on another thread'
                       % (r['case'], r['arm'], PAYLOADS))


def load_records(d, judge):
    rows = [T.P608.strict_json(l)
            for l in _text(d, judge + '.jsonl').splitlines()]
    want = grid(judge)
    if len(rows) != len(want):
        raise Void('%s: expected %d records, got %d' % (judge, len(want), len(rows)))
    workload = {}
    for i, (r, (case, rd, k, pos, arm)) in enumerate(zip(rows, want)):
        where = '%s record %d' % (judge, i + 1)
        if (r.get('case'), r.get('round'), r.get('layout'), r.get('position'),
                r.get('arm')) != (case_label(case), rd, k, pos, arm):
            raise Invalid(where + ' is out of order')
        if r.get('binary') != binary_name(judge, arm, k):
            raise Void('%s ran binary %r' % (where, r.get('binary')))
        if judge == 'g1':
            if r.get('judge_arm') != 'sefer_default' or r.get('scenario') != case \
                    or r.get('seed') != 1 or r.get('scale') != 1:
                raise Invalid(where + ': wrong scenario, arm, seed or scale')
            if r.get('ops') != T.OPS[case] or r.get('checksum') != T.CHECKSUMS[case]:
                raise Void(where + ': ops or checksum oracle failed')
            if r.get('smaps_errors') != 0 or r.get('binary_mode') != 'feature_off':
                raise Invalid(where + ': smaps errors or wrong binary mode')
            T._check_compact(r, i)
            values = (r.get('ns_per_op'), r.get('peak_rss'), r.get('end_rss'))
        else:
            if r.get('judge_arm') != ('mi' if arm == 'mi' else 'sefer') \
                    or r.get('shape') != case[0] or r.get('T') != case[1] \
                    or r.get('mode') != 'time' or r.get('variant') != 'remote':
                raise Invalid(where + ': wrong cell, arm or mode')
            if r.get('counts', {}).get('remote_free') != PAYLOADS:
                raise Void(where + ': remote free count')
            workload.setdefault(case, set()).add((r['checksum'], r['trace_hash']))
            values = (r.get('timed_ns'), r.get('maxrss_kb'))
        if any(type(v) not in (int, float) or not math.isfinite(v) or v <= 0
               for v in values):
            raise Invalid(where + ': time or memory is not a positive number')
    if any(len(v) != 1 for v in workload.values()):
        raise Void('p321 checksum or trace differs between arms')
    return rows


def vendor(class_key):
    if 'AMD' in class_key:
        return 'AMD'
    if 'Intel' in class_key or 'INTEL' in class_key:
        return 'Intel'
    raise Void('unknown CPU vendor: ' + class_key)


def _by_case(rows, judge):
    cases = SCENARIOS if judge == 'g1' else CELLS
    out = {}
    for case in cases:
        for r in rows:
            if r['case'] == case_label(case):
                out.setdefault((case_label(case), r['arm'], r['layout']), []).append(r)
    return out


def host_value(x, case, num, den, key):
    """Mean over the link orders of log(minimum of the rounds, num / den)."""
    return statistics.fmean(
        math.log(min(r[key] for r in x[case, num, k])
                 / min(r[key] for r in x[case, den, k]))
        for k in range(1, LAYOUTS + 1))


def summarize(class_key, g1, mt):
    """One host: log ratios and per-arm medians."""
    h = {'class': class_key, 'vendor': vendor(class_key), 'ratio': {},
         'peak': {}, 'end': {}, 'cpu': {}}
    for judge, rows, key, pairs in (
            ('g1', g1, 'ns_per_op', (('fr', 'f'), ('ctl', 'f'))),
            ('mt', mt, 'timed_ns', (('fr', 'f'), ('ctl', 'f'), ('f', 'mi'),
                                    ('fr', 'mi'), ('production', 'mi'),
                                    ('f', 'production')))):
        x = _by_case(rows, judge)
        for case in (SCENARIOS if judge == 'g1' else CELLS):
            c = case_label(case)
            for num, den in pairs:
                h['ratio'][c, num, den] = host_value(x, c, num, den, key)
            for a in JUDGE_ARMS[judge]:
                arm = [r for k in range(1, LAYOUTS + 1) for r in x[c, a, k]]
                med = lambda f: statistics.median(f(r) for r in arm)  # noqa: E731
                if judge == 'g1':
                    h['peak'][c, a] = med(lambda r: r['peak_rss'])
                    h['end'][c, a] = med(lambda r: r['end_rss'])
                    h['cpu'][c, a] = med(lambda r: r['user_ms'] + r['kernel_ms'])
                else:
                    h['peak'][c, a] = med(lambda r: r['maxrss_kb'] * 1024)
                    h['cpu'][c, a] = med(lambda r: 1000 * (r['user_s'] + r['sys_s']))
    return h


def load_job(d):
    """Fail closed; no rule here reads a time or RSS value as a criterion."""
    d = pathlib.Path(d)
    ident = {}
    for key in ('commit', 'tree'):
        ident[key] = _text(d, key + '.txt')
        if len(ident[key]) != 40 or any(c not in '0123456789abcdef' for c in ident[key]):
            raise Invalid(key + '.txt is not a 40-hex git id')
    ident['cargo_lock'] = _text(d, 'cargo-lock.sha256').split()[0]
    ident['rustc'] = _text(d, 'rustc.txt')
    class_key = T.parse_machine_class(_text(d, 'machine.txt'))
    check_features(d)
    check_artifacts(d)
    check_binaries(d)
    check_activation(d)
    check_oracle(d)
    host = summarize(class_key, load_records(d, 'g1'), load_records(d, 'mt'))
    return host, ident


# ---------------------------------------------------------------------- pack
def pack(art_root, dispatches, out_dir):
    """art_root holds one directory per downloaded job artifact, named
    p647-<run_id>-<job>-<attempt>."""
    art_root, out_dir = pathlib.Path(art_root), pathlib.Path(out_dir)
    dirs = sorted(p for p in art_root.iterdir()
                  if p.is_dir() and p.name.startswith('p647-'))
    if not dirs:
        raise Invalid('no p647-* directory in ' + str(art_root))
    for d in dirs:
        if len(d.name.split('-')) != 4 \
                or not all(x.isdigit() for x in d.name.split('-')[1:]):
            raise Invalid('artifact name is not p647-<run>-<job>-<attempt>: ' + d.name)
        files = {n: PKG.scrub((d / n).read_bytes()) for n in JOB_FILES
                 if (d / n).is_file()}
        if 'machine.txt' not in files:
            raise Invalid(d.name + ' has no machine.txt')
        PKG.write_tar(out_dir / (d.name + '.tar.gz'), files)
    PKG.write(out_dir / 'dispatches.tsv',
              PKG.lf(pathlib.Path(dispatches).read_bytes()))
    PKG.write_manifest(out_dir)
    return len(dirs)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='mode', required=True)
    sub.add_parser('selftest')
    sub.add_parser('order').add_argument('--judge', required=True, choices=('g1', 'mt'))
    x = sub.add_parser('artifacts')
    x.add_argument('--judge', required=True, choices=('g1', 'mt'))
    x.add_argument('--build', required=True, choices=tuple(BUILDS))
    x.add_argument('--seed', required=True, type=int)
    x.add_argument('--messages', required=True)
    x.add_argument('--out', required=True)
    x = sub.add_parser('activation')
    for o in ('--cg-f', '--rec-f', '--cg-fr', '--rec-fr', '--out'):
        x.add_argument(o, required=True)
    x = sub.add_parser('oracle')
    x.add_argument('--bin-dir', required=True)
    x.add_argument('--out', required=True)
    x = sub.add_parser('collect')
    x.add_argument('--judge', required=True, choices=('g1', 'mt'))
    x.add_argument('--bin-dir', required=True)
    x.add_argument('--dir', required=True)
    sub.add_parser('reduce').add_argument('--dir', required=True)
    x = sub.add_parser('pack')
    for o in ('--art-root', '--dispatches', '--out-dir'):
        x.add_argument(o, required=True)
    x = sub.add_parser('digest')
    x.add_argument('--results', required=True)
    for o in ('--write', '--check', '--csv'):
        x.add_argument(o)
    a = ap.parse_args()
    sys.path.insert(0, str(HERE))
    try:
        if a.mode == 'selftest':
            import p647_selftest
            return p647_selftest.run(sys.modules[__name__])
        if a.mode == 'order':
            print('\n'.join(order_lines(a.judge)))
        elif a.mode == 'artifacts':
            artifacts(a.judge, a.build, a.seed, a.messages, a.out)
        elif a.mode == 'activation':
            read = lambda p: pathlib.Path(p).read_text(encoding='utf-8')  # noqa: E731
            out = {'f': callgrind_counts(read(a.cg_f), read(a.rec_f)),
                   'fr': callgrind_counts(read(a.cg_fr), read(a.rec_fr))}
            pathlib.Path(a.out).write_text(json.dumps(out, sort_keys=True) + '\n',
                                           encoding='utf-8', newline='\n')
            print('p647 activation: ' + json.dumps(out, sort_keys=True))
        elif a.mode == 'oracle':
            oracle(a.bin_dir, a.out)
        elif a.mode == 'collect':
            print('p647 collect %s: %d records'
                  % (a.judge, collect(a.judge, a.bin_dir, a.dir)))
        elif a.mode == 'pack':
            print('p647 pack ok: %d jobs' % pack(a.art_root, a.dispatches, a.out_dir))
        else:
            import p647_rules
            rules = p647_rules.bind(sys.modules[__name__])
            if a.mode == 'reduce':
                sys.stdout.write(rules.render_job(a.dir))
                return 0
            pkg = rules.load_package(a.results)
            text = rules.render(pkg)
            if a.csv:
                pathlib.Path(a.csv).write_text(rules.csv(pkg), encoding='utf-8',
                                               newline='\n')
            if a.check:
                ok = PKG.lf(pathlib.Path(a.check).read_bytes()) == text.encode('utf-8')
                print('p647 digest --check: ' + ('PASS' if ok else 'FAIL'))
                return 0 if ok else 1
            if a.write:
                pathlib.Path(a.write).write_text(text, encoding='utf-8', newline='\n')
            else:
                sys.stdout.write(text)
    except (Void, Invalid) as e:
        print('P647: %s: %s' % (type(e).__name__, e), file=sys.stderr)
        return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())
