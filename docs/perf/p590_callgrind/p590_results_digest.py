#!/usr/bin/env python3
"""Pack, verify and reduce the archived P590 production Callgrind profiles (stdlib only).

The archive holds the raw Callgrind outputs of GitHub Actions run 49584144241
(`docs/perf/p590_callgrind/p590_slot.yml`, scale 0.125, seed 1) with machine paths
normalised. Every table in the P590 report and its summary CSV is derived here
from those raw `cg-*.out` files and `raw-*.json` records; nothing is typed by
hand.

  --pack DIR            build the archive and manifest from a downloaded artifact dir
  --print               print the generated report block
  --write               write the generated block into the report and the CSV
  --check-report FILE   verify the report block and the CSV against the archive
  --selftest            corruption, unsafe-path, parser and marker checks
"""
import argparse, gzip, hashlib, io, json, pathlib, re, shutil, sys, tarfile, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
RUN_ID = '49584144241'
ARCH = ROOT / ('docs/perf/p590_callgrind/results/p590-%s.tar.gz' % RUN_ID)
MAN = ROOT / 'docs/perf/p590_callgrind/results/manifest.sha256.json'
REPORT = ROOT / 'docs/perf/P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS.md'
CSV = ROOT / 'docs/perf/P590_PRODUCTION_CALLGRIND_PROFILE_RESULTS_summary.csv'
START = '<!-- P590-GENERATED-START -->'
END = '<!-- P590-GENERATED-END -->'

SCENARIOS = ('grow64', 'growmix', 'regrow')
ARMS = ('sefer', 'mi')
PASSPORT = ('commit.txt', 'tree.txt', 'build.txt', 'binary.sha256', 'rustc.txt', 'cargo.txt',
            'valgrind.txt', 'lscpu.txt', 'kernel.txt', 'thp.txt', 'ci-SHA256SUMS.txt')
REQUIRED = set(PASSPORT) | {'%s-%s-%s.%s' % (k, s, a, e) for s in SCENARIOS for a in ARMS
                            for k, e in (('cg', 'out'), ('raw', 'json'), ('vg', 'log'))}
# Derived annotate texts are regenerable from cg-*.out with callgrind_annotate; not archived.
DROP = re.compile(r'^(lines|self|incl)-.*\.txt$')
NORMALISE = ((b'/home/runner/work/sefer-alloc/sefer-alloc/', b''),
             (b'/home/runner/.cargo/registry/', b'CARGO_REGISTRY/'),
             (b'/home/runner/.rustup/', b'RUSTUP/'))
MACHINE = re.compile(rb'/home/runner|/Users/|(?<![A-Za-z0-9])[A-Za-z]:[/\\][A-Za-z]')

# (label, exact demangled function name). Inclusive Ir and incoming call counts are read
# for each; a function absent from a profile is reported as absent, never as zero.
COMMON = (
    ('Run::alloc', '<g1_wild_judge::enabled::run::Run>::alloc'),
    ('Run::free', '<g1_wild_judge::enabled::run::Run>::free'),
    ('a_alloc', 'g1_wild_judge::enabled::dispatch::a_alloc'),
    ('a_dealloc', 'g1_wild_judge::enabled::dispatch::a_dealloc'),
)
HC = '<sefer_registry::registry::heap_core::core::HeapCore>::'
AC = '<sefer_alloc_core::alloc_core::alloc_core::alloc_core_impl::AllocCore>::'
PER_ARM = {
    'sefer': (
        ('refill_magazine_miss', HC + 'refill_magazine_miss'),
        ('refill_magazine_slow', HC + 'refill_magazine_slow'),
        ('find_segment_with_free_impl', AC + 'find_segment_with_free_impl'),
        ('try_carve_batch', AC + 'try_carve_batch'),
        ('drain_large_sidecar_ingress_hot_bounded', HC + 'drain_large_sidecar_ingress_hot_bounded'),
        ('free_magazine_full_fast', HC + 'free_magazine_full_fast'),
        ('flush_class_internal', AC + 'flush_class_internal'),
    ),
    'mi': (
        ('mi_malloc_aligned', 'mi_malloc_aligned'),
        ('_mi_malloc_generic', '_mi_malloc_generic'),
        ('mi_find_page', 'mi_find_page'),
        ('mi_page_extend_free', 'mi_page_extend_free.isra.0'),
        ('mi_free', 'mi_free'),
    ),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def normalise(data):
    for old, new in NORMALISE:
        data = data.replace(old, new)
    return data


def deterministic_targz(members):
    """members: dict name -> bytes. Sorted names, zero mtimes/owners, gzip mtime 0."""
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', compresslevel=9, mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode='w', format=tarfile.PAX_FORMAT) as tf:
            for name in sorted(members):
                data = members[name]
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mtime = 0
                info.mode = 0o644
                info.uid = info.gid = 0
                info.uname = info.gname = ''
                tf.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def pack(artifact_dir):
    src = pathlib.Path(artifact_dir)
    members = {}
    for p in sorted(src.iterdir()):
        if not p.is_file() or DROP.match(p.name):
            continue
        if p.name == 'g1_wild_judge':
            raise ValueError('refusing to archive a binary')
        data = p.read_bytes()
        name = p.name
        if name.endswith('.out.gz'):
            data, name = gzip.decompress(data), name[:-3]
        if name == 'SHA256SUMS.txt':
            name = 'ci-SHA256SUMS.txt'  # sums of the original, un-normalised CI files
        members[name] = normalise(data)
    missing = REQUIRED - set(members)
    if missing:
        raise ValueError('artifact lacks: ' + ','.join(sorted(missing)))
    for name, data in members.items():
        if MACHINE.search(data):
            raise ValueError('machine path survives normalisation in ' + name)
    blob = deterministic_targz(members)
    ARCH.parent.mkdir(parents=True, exist_ok=True)
    ARCH.write_bytes(blob)
    manifest = {'_archive_sha256': sha(blob)}
    manifest.update({n: sha(members[n]) for n in sorted(members)})
    MAN.write_text(json.dumps(manifest, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return manifest


def safe_members(tf):
    names = set()
    for m in tf.getmembers():
        p = pathlib.PurePosixPath(m.name)
        if p.is_absolute() or '..' in p.parts or '\\' in m.name or len(p.parts) != 1 or not m.isfile():
            raise ValueError('unsafe archive member: ' + m.name)
        if m.name in names:
            raise ValueError('duplicate archive member: ' + m.name)
        names.add(m.name)
    return names


def load_archive(path=ARCH, manifest=MAN):
    """Verify the archive and return its members as name -> bytes."""
    if not path.is_file():
        raise ValueError('missing archive')
    mf = json.loads(manifest.read_text(encoding='utf-8'))
    if sha(path.read_bytes()) != mf.get('_archive_sha256'):
        raise ValueError('archive sha256 mismatch')
    with tarfile.open(path, 'r:gz') as tf:
        names = safe_members(tf)
        if not REQUIRED.issubset(names):
            raise ValueError('missing archive member: ' + ','.join(sorted(REQUIRED - names)))
        members = {n: tf.extractfile(n).read() for n in names}
    listed = {k for k in mf if not k.startswith('_')}
    if listed != names:
        raise ValueError('manifest and archive member sets differ')
    for name, data in members.items():
        if sha(data) != mf[name]:
            raise ValueError('member checksum mismatch: ' + name)
        if MACHINE.search(data):
            raise ValueError('machine path in archive member ' + name)
        if name == 'g1_wild_judge':
            raise ValueError('forbidden archive member')
    return members


NAME_SPACE = {'fn': 'fn', 'cfn': 'fn', 'ob': 'ob', 'cob': 'ob',
              'fl': 'fl', 'fi': 'fl', 'fe': 'fl', 'cfl': 'fl', 'cfi': 'fl', 'cfe': 'fl'}
COMPRESSED = re.compile(r'^\((\d+)\)(?: (.*))?$')


def parse_callgrind(text):
    """Return (summary, self_ir, incl_extra, calls_in) keyed by demangled function name.

    Supports the subset Callgrind writes with `--tool=callgrind` defaults: one event (Ir),
    `positions: line`, name compression, and `calls=` lines followed by one inclusive cost
    line. Inclusive Ir of a function = its self Ir + the inclusive Ir of its calls,
    excluding direct self-recursion.
    """
    names = {}
    self_ir, call_ir, calls_in = {}, {}, {}
    summary = None
    events = None
    fn = cfn = None
    pending = None
    for raw in text.splitlines():
        line = raw.strip()
        if pending is not None:
            parts = line.split()
            if len(parts) != 2:
                raise ValueError('bad call cost line: ' + raw)
            target, count = pending
            calls_in[target] = calls_in.get(target, 0) + count
            if target != fn:
                call_ir[fn] = call_ir.get(fn, 0) + int(parts[1])
            pending = None
            continue
        if not line or line.startswith('#'):
            continue
        key, sep, val = line.partition('=')
        if sep and key in NAME_SPACE:
            space = NAME_SPACE[key]
            m = COMPRESSED.match(val)
            if m:
                if m.group(2) is not None:
                    names[(space, m.group(1))] = m.group(2)
                val = names[(space, m.group(1))]
            if key == 'fn':
                fn = val
            elif key == 'cfn':
                cfn = val
            continue
        if sep and key == 'calls':
            if cfn is None or fn is None:
                raise ValueError('calls= outside a function')
            pending = (cfn, int(val.split()[0]))
            continue
        if sep and key in ('jump', 'jcnd'):
            raise ValueError('jump collection is not supported')
        if line.startswith('events:'):
            events = line.split(':', 1)[1].split()
            continue
        if line.startswith('summary:'):
            summary = int(line.split(':', 1)[1])
            continue
        if line[0].isdigit() or line[0] in '+-*':
            parts = line.split()
            if len(parts) == 2:
                if fn is None:
                    raise ValueError('cost line outside a function')
                self_ir[fn] = self_ir.get(fn, 0) + int(parts[1])
            elif len(parts) > 2:
                raise ValueError('more than one event per cost line: ' + raw)
    if events != ['Ir']:
        raise ValueError('expected exactly the Ir event, got %r' % (events,))
    if summary is None or sum(self_ir.values()) != summary:
        raise ValueError('self costs do not add up to the summary')
    return summary, self_ir, call_ir, calls_in


def profile(members, scenario, arm):
    summary, self_ir, call_ir, calls_in = parse_callgrind(
        members['cg-%s-%s.out' % (scenario, arm)].decode('utf-8'))
    rec = json.loads(members['raw-%s-%s.json' % (scenario, arm)].decode('utf-8'))
    if (rec['scenario'], rec['arm'], rec['seed'], rec['scale']) != (scenario, arm, 1, 0.125):
        raise ValueError('raw record identity mismatch for %s/%s' % (scenario, arm))
    rows = []
    for label, name in COMMON + PER_ARM[arm]:
        if name in self_ir or name in call_ir:
            incl = self_ir.get(name, 0) + call_ir.get(name, 0)
            calls = calls_in.get(name, 0)
            rows.append((label, incl, calls))
        else:
            rows.append((label, None, None))
    return {'total': summary, 'ops': rec['ops'], 'peak_rss': rec['peak_rss'], 'rows': rows}


def ratio(a, b):
    r = a / b
    assert abs(r * b - a) <= 1e-9 * max(1, abs(a)), 'ratio arithmetic'
    return r


def generated(members):
    commit = members['commit.txt'].decode('ascii').strip()
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('commit.txt does not hold a full SHA')
    md = [START, '']
    csv = ['slot_commit,scenario,arm,function,inclusive_ir,calls,ir_per_call,program_total_ir,ops,peak_rss_bytes']
    md += ['### Program totals (whole run, Ir)', '',
           '| Scenario | Sefer Ir | mi Ir | Sefer / mi | Sefer allocator layer Ir (a_alloc + a_dealloc) | mi allocator layer Ir (a_alloc + a_dealloc) | Sefer − mi (allocator layer Ir) | Sefer / mi (allocator layer) |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    profs = {(s, a): profile(members, s, a) for s in SCENARIOS for a in ARMS}
    for s in SCENARIOS:
        ps, pm = profs[(s, 'sefer')], profs[(s, 'mi')]
        ls = sum(r[1] for r in ps['rows'] if r[0] in ('a_alloc', 'a_dealloc'))
        lm = sum(r[1] for r in pm['rows'] if r[0] in ('a_alloc', 'a_dealloc'))
        md.append('| %s | %d | %d | %.4f (%d / %d) | %d | %d | %+d | %.4f (%d / %d) |' % (
            s, ps['total'], pm['total'], ratio(ps['total'], pm['total']), ps['total'], pm['total'],
            ls, lm, ls - lm, ratio(ls, lm), ls, lm))
    md.append('')
    for s in SCENARIOS:
        for a in ARMS:
            p = profs[(s, a)]
            md += ['### %s, arm `%s` (program total %d Ir, %d ops, peak RSS %d bytes)' % (
                s, a, p['total'], p['ops'], p['peak_rss']), '',
                '| Function | Inclusive Ir | Share of program total | Calls | Ir per call |',
                '|---|---:|---:|---:|---:|']
            for label, incl, calls in p['rows']:
                if incl is None:
                    md.append('| `%s` | absent | — | — | — |' % label)
                    csv.append('%s,%s,%s,%s,,,,%d,%d,%d' % (commit, s, a, label, p['total'], p['ops'], p['peak_rss']))
                    continue
                per = '%.1f (%d / %d)' % (ratio(incl, calls), incl, calls) if calls else '—'
                share = '%.2f%% (%d / %d)' % (100 * ratio(incl, p['total']), incl, p['total'])
                md.append('| `%s` | %d | %s | %d | %s |' % (label, incl, share, calls, per))
                csv.append('%s,%s,%s,%s,%d,%d,%s,%d,%d,%d' % (
                    commit, s, a, label, incl, calls, ('%.6f' % (incl / calls)) if calls else '',
                    p['total'], p['ops'], p['peak_rss']))
            md.append('')
    md.append(END)
    return '\n'.join(md) + '\n', '\n'.join(csv) + '\n'


def lf(b):
    return b.replace(b'\r\n', b'\n')


def block_of(text):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError('generated block markers missing, duplicated or misordered')
    return text[text.index(START):text.index(END) + len(END)]


NUMBER = re.compile(r'(?<![\w.])\d[\d,]*(?:\.\d+)?')
# Numbers the prose may use that are not measurements: the magazine refill batch.
PROSE_CONSTANTS = {'16'}


def prose_numbers_checked(text, block):
    """Every number in the Observations section must appear in the generated block."""
    if '## Observations' not in text:
        raise ValueError('Observations section missing')
    section = text.split('## Observations', 1)[1].split('\n## ', 1)[0]
    section = re.sub(r'(?m)^\s*\d+\.\s', '', section)  # list numbering
    known = {t.replace(',', '') for t in NUMBER.findall(block)} | PROSE_CONSTANTS
    unknown = sorted({t for t in NUMBER.findall(section) if t.replace(',', '') not in known})
    if unknown:
        raise ValueError('Observations cite numbers absent from the generated block: ' + ', '.join(unknown))


def update(write=False):
    block, csv = generated(load_archive())
    if write:
        text = REPORT.read_text(encoding='utf-8')
        REPORT.write_bytes(text.replace(block_of(text), block.rstrip(), 1).encode('utf-8'))
        CSV.write_bytes(csv.encode('utf-8'))
    return block, csv


SAMPLE = """version: 1
positions: line
events: Ir
summary: 60
fl=(1) a.rs
fn=(1) outer
10 5
cfn=(2) inner
calls=3 20
11 40
cfn=(1)
calls=1 10
12 99
fn=(2)
20 40
+1 15
"""


def selftest():
    summary, self_ir, call_ir, calls_in = parse_callgrind(SAMPLE)
    assert summary == 60 and self_ir == {'outer': 5, 'inner': 55}, 'parser self costs'
    assert call_ir == {'outer': 40} and calls_in == {'inner': 3, 'outer': 1}, 'parser call costs'
    for bad in (SAMPLE.replace('summary: 60', 'summary: 61'), SAMPLE.replace('events: Ir', 'events: Ir Dr')):
        try:
            parse_callgrind(bad)
            raise AssertionError('bad profile accepted')
        except ValueError:
            pass
    if normalise(b'/home/runner/.cargo/registry/x /home/runner/work/sefer-alloc/sefer-alloc/y') != b'CARGO_REGISTRY/x y':
        raise AssertionError('normalisation')
    members = load_archive()
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        original = json.loads(MAN.read_text(encoding='utf-8'))
        bad = d / 'bad.tar.gz'
        bad.write_bytes(ARCH.read_bytes() + b'x')
        try:
            load_archive(bad, MAN)
            raise AssertionError('corruption accepted')
        except (ValueError, tarfile.TarError):
            pass
        for case in ('member', 'missing', 'machine'):
            m = dict(members)
            if case == 'member':
                m['commit.txt'] = m['commit.txt'] + b'x'
            elif case == 'missing':
                del m['commit.txt']
            else:
                m['kernel.txt'] = m['kernel.txt'] + b'/home/runner/x'
            q = d / (case + '.tar.gz')
            q.write_bytes(deterministic_targz(m))
            mm = dict(original)
            mm['_archive_sha256'] = sha(q.read_bytes())
            if case == 'machine':
                mm['kernel.txt'] = sha(m['kernel.txt'])
            mf = d / (case + '.json')
            mf.write_text(json.dumps(mm))
            expected = {'member': 'checksum mismatch', 'missing': 'missing archive member',
                        'machine': 'machine path'}[case]
            try:
                load_archive(q, mf)
                raise AssertionError(case + ' archive accepted')
            except ValueError as e:
                if expected not in str(e):
                    raise
        unsafe = d / 'unsafe.tar.gz'
        with tarfile.open(unsafe, 'w:gz') as t:
            info = tarfile.TarInfo('../escape')
            info.size = 1
            t.addfile(info, io.BytesIO(b'x'))
        try:
            with tarfile.open(unsafe) as t:
                safe_members(t)
            raise AssertionError('unsafe path accepted')
        except ValueError:
            pass
    if deterministic_targz(members) != ARCH.read_bytes():
        raise AssertionError('archive is not reproducible from its own members')
    for bad in ('x', START + END + START + END, END + START):
        try:
            block_of(bad)
            raise AssertionError('bad markers accepted')
        except ValueError:
            pass
    prose_numbers_checked('## Observations\n\n1. ratio 1.4350 and 1,271.7\n\n## Next', '| 1.4350 | 1271.7 |')
    try:
        prose_numbers_checked('## Observations\n\n1. ratio 1.4351\n', '| 1.4350 |')
        raise AssertionError('mistyped prose number accepted')
    except ValueError:
        pass
    print('P590 digest selftest OK')
    return 0


def main():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--pack')
    g.add_argument('--print', action='store_true')
    g.add_argument('--write', action='store_true')
    g.add_argument('--check-report')
    g.add_argument('--selftest', action='store_true')
    a = p.parse_args()
    try:
        if a.pack:
            m = pack(a.pack)
            print('P590 archive packed: %d members, sha256 %s' % (len(m) - 1, m['_archive_sha256']))
            return 0
        if a.selftest:
            return selftest()
        block, csv = update(write=a.write)
        if a.check_report:
            target = pathlib.Path(a.check_report).read_bytes().decode('utf-8').replace('\r\n', '\n')
            if block_of(target) != block.rstrip():
                raise ValueError('generated report block mismatch')
            if lf(CSV.read_bytes()) != csv.encode('utf-8'):
                raise ValueError('summary CSV mismatch')
            prose_numbers_checked(target, block)
            print('P590 generated report check OK')
        elif a.print:
            print(block, end='')
        else:
            print('P590 report and CSV generated')
        return 0
    except Exception as e:  # report one line, non-zero exit
        print('P590 digest: %s' % e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
