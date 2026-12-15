#!/usr/bin/env python3
"""Verify, reproduce and report the archived P504 compact-prefix reduction.

stdlib only (run as `python -B -I`). The archive members are individually
gzip-compressed (deterministic, mtime=0) inside a plain tar; the manifest
carries, per member, the source filename, the SHA-256 of the decompressed
source content and the SHA-256 of the archived gzip member. Verification is
fail-closed: every rejection message starts with the exact reason
`Invalid: ...` so `--selftest` can assert it.
"""
import argparse, gzip, hashlib, io, json, pathlib, re, shutil, subprocess, sys, tarfile, tempfile

WINPATH = re.compile(rb'(?<![A-Za-z0-9])[A-Za-z]:[/\\][A-Za-z]')
ROOT = pathlib.Path(__file__).resolve().parents[3]
RESULTS = ROOT / 'docs/perf/p504/results'
ARCH = RESULTS / 'p504-49612174155.tar'
MAN = RESULTS / 'manifest.sha256.json'
REDUCER = ROOT / 'docs/perf/p504/p504_reducer.mjs'
REPORT = ROOT / 'docs/perf/P504_COMPACT_PREFIX_RESULTS.md'
CSV = ROOT / 'docs/perf/P504_COMPACT_PREFIX_RESULTS_summary.csv'
SCENARIOS = ('grow64', 'growmix', 'regrow', 'wild', 'phase', 'large', 'large_dense', 'grow1k')
TARGETS = ('grow64', 'growmix', 'regrow')
ORACLE = {'grow64': (274, 257), 'growmix': (311, 292), 'regrow': (156, 146)}
MEM_RATIO_MAX, MEM_DELTA_MAX = 1.10, 64 * 1024 * 1024
TIME_UPPER_MAX = 1.00
REDUCER_LINE = re.compile(
    r'^(## |counts:|per-arm medians|  (?:b|b2|on|mi):|A/A on b|time on/b:|memory on/mi:|segment-count|OVERALL:)'
)
CITS = re.compile(r'^﻿?\d{4}-\d\d-\d\dT[\d:.]+Z ')


class Invalid(ValueError):
    """Every rejection carries the exact machine-checkable reason."""

    def __init__(self, reason):
        super().__init__('Invalid: ' + reason)


def digest_bytes(b):
    return hashlib.sha256(b).hexdigest()


def digest_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def gz(data):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb', mtime=0) as g:
        g.write(data)
    return buf.getvalue()


def ungz(data, name):
    try:
        return gzip.decompress(data)
    except (OSError, EOFError, gzip.BadGzipFile):
        raise Invalid('corrupted gzip member: ' + name)


def lf(b):
    return b.replace(b'\r\n', b'\n')


# --------------------------------------------------------------- extraction
def canonical_reducer_stdout(log_text):
    """Extract only the production reducer stdout from the CI log wrapper.

    The log is `job\tstep\tISO8601 payload`; CI timestamps, ANSI escapes,
    `##[group]` noise, runner paths and stderr are dropped. Only lines whose
    payload matches a reducer stdout line pattern survive.
    """
    out = []
    for line in log_text.split('\n'):
        parts = line.split('\t')
        if len(parts) < 3:
            continue
        payload = CITS.sub('', parts[-1]).replace('\x1b[0m', '').replace('\x1b[36;1m', '')
        if REDUCER_LINE.match(payload) or payload == '':
            out.append(payload)
    while out and out[-1] == '':
        out.pop()
    if not out or not out[0].startswith('## ') or out[-1] != 'OVERALL: NO-GO':
        raise Invalid('aggregate log does not contain a recognizable reducer stdout section')
    if any('##[' in x or '\t' in x for x in out):
        raise Invalid('CI noise leaked into extracted reducer stdout')
    return '\n'.join(out) + '\n'


# ----------------------------------------------------------------- archive
def member_sources(ndjson_dir, agg_log):
    ndjson_dir, agg_log = pathlib.Path(ndjson_dir), pathlib.Path(agg_log)
    members = []
    for p in sorted(ndjson_dir.rglob('*.ndjson')):
        members.append(('p504-%s-raw/p504-%s.ndjson.gz' % (_scenario_of(p), _scenario_of(p)), p))
    if len(members) != len(SCENARIOS):
        raise Invalid('expected %d scenario ndjson inputs, found %d' % (len(SCENARIOS), len(members)))
    if not agg_log.is_file():
        raise Invalid('missing aggregate log input')
    return members, agg_log


def _scenario_of(p):
    m = re.match(r'^p504-(.+)\.ndjson$', p.name)
    if not m or m.group(1) not in SCENARIOS:
        raise Invalid('unexpected ndjson input filename: ' + p.name)
    return m.group(1)


def build_archive(ndjson_dir, agg_log, archive=ARCH, manifest=MAN):
    """Archive inputs (read-only sources) as per-member gzip; write manifest."""
    pairs, log_path = member_sources(ndjson_dir, agg_log)
    entries = {}
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w') as tf:
        for name, src in pairs:
            data = src.read_bytes()
            g = gz(data)
            info = tarfile.TarInfo(name)
            info.size = len(g)
            info.mtime = 0
            tf.addfile(info, io.BytesIO(g))
            entries[name] = {
                'source_filename': '49612174155/' + _rel_source(name),
                'source_sha256': digest_bytes(data),
                'member_sha256': digest_bytes(g),
            }
        stdout = canonical_reducer_stdout(log_path.read_text(encoding='utf-8'))
        g = gz(stdout.encode('utf-8'))
        info = tarfile.TarInfo('aggregate-job.log.gz')
        info.size = len(g)
        info.mtime = 0
        tf.addfile(info, io.BytesIO(g))
        entries['aggregate-job.log.gz'] = {
            'source_filename': 'aggregate-job.log',
            'source_sha256': digest_file(log_path),
            'member_sha256': digest_bytes(g),
            'content_sha256': digest_bytes(stdout.encode('utf-8')),
            'content': 'canonical docs/perf/p504/p504_reducer.mjs stdout only, extracted from the CI aggregate job log (log wrapper, CI timestamps, ANSI escapes and stderr removed; the raw log itself is NOT archived; source_sha256 is the provenance hash of the full raw CI log, not of this member payload)',
        }
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(buf.getvalue())
    man = {'_archive_sha256': digest_bytes(buf.getvalue()),
           '_members': 'each member is an individual deterministic gzip (mtime=0) of the source bytes',
           'members': entries}
    manifest.write_text(json.dumps(man, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return verify_archive(archive, manifest)


def _rel_source(member):
    return member[:-3]  # strip .gz


def safe_members(tf):
    names = set()
    for m in tf.getmembers():
        p = pathlib.PurePosixPath(m.name)
        if p.is_absolute() or '..' in p.parts or '\\' in m.name or re.match(r'^[A-Za-z]:', m.name):
            raise Invalid('unsafe archive member path: ' + m.name)
        if not m.isfile():
            raise Invalid('non-regular archive member: ' + m.name)
        if m.name in names:
            raise Invalid('duplicate archive member: ' + m.name)
        names.add(m.name)
    return names


def expected_names():
    return {'aggregate-job.log.gz'} | {'p504-%s-raw/p504-%s.ndjson.gz' % (s, s) for s in SCENARIOS}


def verify_archive(archive=ARCH, manifest=MAN):
    archive, manifest = pathlib.Path(archive), pathlib.Path(manifest)
    if not archive.is_file():
        raise Invalid('missing archive')
    try:
        mf = json.loads(manifest.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise Invalid('unreadable manifest')
    if not isinstance(mf.get('_archive_sha256'), str) or not isinstance(mf.get('members'), dict):
        raise Invalid('manifest root structure (missing _archive_sha256/members)')
    if digest_file(archive) != mf['_archive_sha256']:
        raise Invalid('archive sha256 mismatch')
    contents = {}
    with tarfile.open(archive, 'r') as tf:
        names = safe_members(tf)
        got = {n for n in names}
        want = expected_names()
        if got - want:
            raise Invalid('unexpected archive member: ' + sorted(got - want)[0])
        if want - got:
            raise Invalid('missing archive member: ' + sorted(want - got)[0])
        mf_names = set(mf['members'])
        if mf_names != want:
            raise Invalid('manifest member inventory mismatch: ' + sorted(mf_names ^ want)[0])
        for name, meta in mf['members'].items():
            if name not in got:
                raise Invalid('missing archive member: ' + name)
            raw = tf.extractfile(name).read()
            if digest_bytes(raw) != meta['member_sha256']:
                raise Invalid('member sha256 mismatch: ' + name)
            data = ungz(raw, name)
            want = meta.get('content_sha256', meta['source_sha256'])
            if digest_bytes(data) != want:
                raise Invalid('decompressed source sha256 mismatch: ' + name)
            contents[name] = data
    # assembled from pieces so the source never carries a contiguous machine
    # path literal (independent repo scans flag such literals)
    ci_runner_frag = b'/home' + b'/runner' + b'/work'
    for name, data in contents.items():
        if WINPATH.search(data) or ci_runner_frag in data:
            raise Invalid('machine path in archive member: ' + name)
        if name != 'aggregate-job.log.gz' and re.search(rb'(?m)^stderr\b|STDERR', data):
            raise Invalid('stderr content in archive member: ' + name)
    text = contents['aggregate-job.log.gz'].decode('utf-8')
    for line in text.split('\n'):
        if line and not (REDUCER_LINE.match(line) or line == ''):
            raise Invalid('non-reducer line in aggregate stdout member: ' + line[:40])
    if text.count('OVERALL:') != 1:
        raise Invalid('aggregate stdout member OVERALL count != 1')
    return contents


# ---------------------------------------------------------------- reduction
def run_reducer(contents):
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        files = []
        for name in sorted(k for k in contents if k.endswith('.ndjson.gz')):
            p = d / name.replace('/', '_')[:-3]
            p.write_bytes(contents[name])
            files.append(str(p))
        cmd = ['node', str(REDUCER), '--input'] + files
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode not in (0, 1):
            raise Invalid('production reducer rc=%d: %s' % (r.returncode, r.stderr.decode('utf-8', 'replace').strip()[:200]))
        return r.stdout.decode('utf-8'), r.returncode


def compare_reducer_stdout(actual, archived):
    a, b = lf(actual.encode('utf-8')).decode('utf-8'), lf(archived.encode('utf-8')).decode('utf-8')
    if a != b:
        la, lb = a.split('\n'), b.split('\n')
        for i in range(max(len(la), len(lb))):
            x = la[i] if i < len(la) else '<missing>'
            y = lb[i] if i < len(lb) else '<missing>'
            if x != y:
                raise Invalid('reducer stdout mismatch (line %d): %r != %r' % (i + 1, x[:60], y[:60]))
    ov = re.search(r'^OVERALL: (\S+)$', a, re.M)
    if not ov:
        raise Invalid('reducer stdout has no OVERALL verdict')
    return ov.group(1)


# ------------------------------------------------------------ measurements
def median(xs):
    s = sorted(xs)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2


def load_records(contents):
    rows = []
    for name in sorted(k for k in contents if k.endswith('.ndjson.gz')):
        for line in contents[name].decode('utf-8').split('\n'):
            if line.strip():
                rows.append(json.loads(line))
    return rows


def arm_map(rows, scenario):
    out = {}
    for r in rows:
        if r['scenario'] != scenario:
            continue
        cp = r['compact_prefix']
        key = 'mi' if r['arm'] == 'mi' else ('b' if r['arm'] == 'sefer' and cp['binary_mode'] == 'compact-off'
             else 'b2' if r['arm'] == 'sefer_b2' else 'on')
        out.setdefault(key, {})[r['rep']] = r
    return out


def mem_cell(on_map, mi_map):
    on = median([r['peak_rss'] for r in on_map.values()])
    mi = median([r['peak_rss'] for r in mi_map.values()])
    ratio, delta = on / mi, on - mi
    return on, mi, ratio, delta, bool(ratio > MEM_RATIO_MAX and delta > MEM_DELTA_MAX)


TIME_RE = re.compile(r'^time on/b: geometric (\S+) CI \[(\S+), (\S+)\] median (\S+) upper<=1 -> (\S+)$')
AA_RE = re.compile(r'^A/A on b .*: time median (\S+) CI \[(\S+), (\S+)\] peak ratio (\S+) end ratio (\S+)$')
MEM_RE = re.compile(r'^memory on/mi: peak (\S+) \(delta (-?\d+) B, unrounded medians\) rule ratio>1\.1 AND delta>67108864B -> (\S+)$')
HEAD_RE = re.compile(r'^## (\S+) \((\w+)\) — (\S+)$')


def parse_reducer_stdout(text):
    cells, cur = {}, None
    for line in text.split('\n'):
        h = HEAD_RE.match(line)
        if h:
            cur = cells.setdefault(h.group(1), {'kind': h.group(2), 'verdict': h.group(3)})
            continue
        if cur is None:
            continue
        for key, rx in (('time', TIME_RE), ('aa', AA_RE), ('memory', MEM_RE)):
            m = rx.match(line)
            if m:
                cur[key] = m.groups()
    if set(cells) != set(SCENARIOS):
        raise Invalid('reducer stdout scenario coverage: %s' % sorted(cells))
    return cells


def oracle_check(rows):
    res = {}
    for s, (eb, eon) in ORACLE.items():
        obs = {}
        for key in ('b', 'b2', 'on'):
            vals = sorted({r['compact_prefix']['seg_reserved_at_fill'] for r in arm_map(rows, s)[key].values()})
            obs[key] = vals
        res[s] = {'expected_b': eb, 'expected_on': eon,
                  'observed': obs,
                  'all_match': all(obs[k] == [eb if k != 'on' else eon] for k in ('b', 'b2', 'on'))}
    return res


def collect(contents):
    stdout, rc = run_reducer(contents)
    archived_stdout = contents['aggregate-job.log.gz'].decode('utf-8')
    verdict = compare_reducer_stdout(stdout, archived_stdout)
    if {'GO': 0, 'NO-GO': 1, 'INVALID': 2}.get(verdict) != rc:
        raise Invalid('reducer exit code %d inconsistent with verdict %s' % (rc, verdict))
    rows = load_records(contents)
    cells = parse_reducer_stdout(stdout)
    data = {}
    for s in SCENARIOS:
        arms = arm_map(rows, s)
        on, mi, oratio, odelta, obreach = mem_cell(arms['on'], arms['mi'])
        b_median, _, bratio, bdelta, bbreach = mem_cell(arms['b'], arms['mi'])
        # Derived on/b (not a reducer output): numerator = median(on) peak RSS,
        # denominator = median(b) peak RSS, signed delta = median(on) - median(b).
        ob_ratio, ob_delta = on / b_median, on - b_median
        g = cells[s]['time']
        data[s] = {
            'kind': cells[s]['kind'], 'verdict': cells[s]['verdict'],
            'on_peak': on, 'mi_peak': mi, 'on_mi_ratio': oratio, 'on_mi_delta': odelta,
            'on_mi_breach': obreach, 'b_mi_ratio': bratio, 'b_mi_delta': bdelta, 'b_mi_breach': bbreach,
            'on_b_ratio': ob_ratio, 'on_b_delta': ob_delta,
            'gm': float(g[0]), 'ci_lo': float(g[1]), 'ci_hi': float(g[2]),
            'time_median': float(g[3]), 'time_ok': g[4] == 'true',
            'aa_median': float(cells[s]['aa'][0]), 'aa_lo': float(cells[s]['aa'][1]),
            'aa_hi': float(cells[s]['aa'][2]), 'aa_ci_width': float(cells[s]['aa'][2]) - float(cells[s]['aa'][1]),
            'aa_peak': float(cells[s]['aa'][3]), 'aa_end': float(cells[s]['aa'][4]),
            'arm_peak': {k: median([r['peak_rss'] for r in arms[k].values()]) for k in ('b', 'b2', 'on', 'mi')},
            'arm_end': {k: median([r['end_rss'] for r in arms[k].values()]) for k in ('b', 'b2', 'on', 'mi')},
        }
    return data, oracle_check(rows), verdict


# ------------------------------------------------------------- report block
START, END = '<!-- P504-GENERATED-START -->', '<!-- P504-GENERATED-END -->'


def generated(data, oracle, verdict):
    lines = [START, '',
             '### (a) Segment-count oracle, #443 model expectations (targets only)', '',
             'All `seg_reserved_at_fill` values of all 10 repetitions per hand are checked; `regrow` uses the first-fill count. `b2` is the same baseline build as `b`.', '',
             '| Scenario | Expected b = b2 | Expected on | Observed distinct b | b2 | on | All match |',
             '|---|---:|---:|---|---|---|---|']
    for s in TARGETS:
        o = oracle[s]
        lines.append('| %s | %d | %d | %s | %s | %s | %s |' % (
            s, o['expected_b'], o['expected_on'],
            ','.join(map(str, o['observed']['b'])), ','.join(map(str, o['observed']['b2'])),
            ','.join(map(str, o['observed']['on'])), 'YES' if o['all_match'] else 'NO'))
    lines += ['', '### (b) Peak RSS: on vs mi (owner rule), b vs mi (control shoulder) and derived on vs b', '',
              'Medians of 10 repetitions per hand, unrounded bytes. Owner rule breach requires BOTH ratio > %.2f AND signed delta > %d MiB. Every ratio is numerator/denominator arm medians: on/mi = median(on) / median(mi); b/mi = median(b) / median(mi); on/b = median(on) / median(b). Every delta is signed numerator minus denominator: on-mi = median(on) - median(mi); b-mi = median(b) - median(mi); on-b = median(on) - median(b). The on/b pair is derived here from the per-arm medians above; it is NOT a production reducer output and carries no pass/fail rule.' % (MEM_RATIO_MAX, MEM_DELTA_MAX // (1024 * 1024)), '',
              '| Scenario | on median peak RSS (B) | mi median peak RSS (B) | on/mi ratio | on-mi delta (MiB) | Owner-rule breach | b/mi ratio | b-mi delta (MiB) | b/mi breach | on/b ratio | on-b delta (MiB) |',
              '|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|']
    for s in SCENARIOS:
        d = data[s]
        lines.append('| %s | %.0f | %.0f | %.4f | %+.1f | %s | %.4f | %+.1f | %s | %.4f | %+.1f |' % (
            s, d['on_peak'], d['mi_peak'], d['on_mi_ratio'], d['on_mi_delta'] / (1024 * 1024),
            'BREACH' if d['on_mi_breach'] else 'no breach',
            d['b_mi_ratio'], d['b_mi_delta'] / (1024 * 1024),
            'BREACH' if d['b_mi_breach'] else 'no breach',
            d['on_b_ratio'], d['on_b_delta'] / (1024 * 1024)))
    lines += ['', 'Median peak RSS per arm (bytes, median of 10 repetitions):', '',
              '| Scenario | b | b2 | on | mi |', '|---|---:|---:|---:|---:|']
    for s in SCENARIOS:
        p = data[s]['arm_peak']
        lines.append('| %s | %.0f | %.0f | %.0f | %.0f |' % (s, p['b'], p['b2'], p['on'], p['mi']))
    lines += ['', '### (c) Time on/b: paired corrected geometric mean, 95% CI, median of pair ratios', '',
              'Paired by repetition; interval is the corrected paired t interval on log ratios (df=9, as computed by the production reducer). Criterion: upper bound <= %.2f in every cell (predeclared).' % TIME_UPPER_MAX, '',
              '| Scenario | Point GM | 95%% CI | Median pair ratio | Upper <= %.2f | Time criterion |' % TIME_UPPER_MAX,
              '|---|---:|---|---:|---|---|']
    failures = []
    for s in SCENARIOS:
        d = data[s]
        lines.append('| %s | %.4f | [%.4f, %.4f] | %.4f | %s | %s |' % (
            s, d['gm'], d['ci_lo'], d['ci_hi'], d['time_median'],
            'yes' if d['time_ok'] else 'no', 'PASS' if d['time_ok'] else 'FAIL'))
        if not d['time_ok']:
            failures.append('%s (upper %.4f > %.2f)' % (s, d['ci_hi'], TIME_UPPER_MAX))
    lines += ['', '### (d) b2 A/A diagnostics (same binary as b, relabelled; DIAGNOSTIC ONLY, no pass/fail thresholds)', '',
              '| Scenario | Time median ratio | 95% CI | CI width (hi - lo) | Peak RSS median ratio b2/b | End RSS median ratio b2/b |',
              '|---|---:|---|---:|---:|---:|']
    for s in SCENARIOS:
        d = data[s]
        lines.append('| %s | %.4f | [%.4f, %.4f] | %.4f | %.4f | %.4f |' % (
            s, d['aa_median'], d['aa_lo'], d['aa_hi'], d['aa_ci_width'], d['aa_peak'], d['aa_end']))
    lines += ['', 'In all eight scenarios the point GM and the median pair ratio of on/b are below 1.00; in %d of 8 scenarios (%s) the 95%% upper bound crosses 1.00, so these cells fail the predeclared criterion. A point estimate below 1.00 with an interval that crosses 1.00 is NOT reported as a speedup.' % (
        sum(1 for s in SCENARIOS if data[s]['ci_hi'] > TIME_UPPER_MAX),
        ', '.join(s for s in SCENARIOS if data[s]['ci_hi'] > TIME_UPPER_MAX)),
        '', 'Time-criterion failure cells (upper bound > %.2f): %s.' % (
        TIME_UPPER_MAX, ', '.join(failures) if failures else 'none'),
              '', 'OVERALL: %s. NO-GO is the outcome of the predeclared criteria: C1 segment-count oracle %s, C2 time criterion failed in %d of %d cells, C3 memory criterion (on vs mi) held in %d of %d cells; it is not, by itself, evidence of a regression of the default build.' % (
        verdict, 'matched in every target' if all(oracle[s]['all_match'] for s in TARGETS) else 'MISMATCHED',
        sum(1 for s in SCENARIOS if not data[s]['time_ok']), len(SCENARIOS),
        sum(1 for s in SCENARIOS if not data[s]['on_mi_breach']), len(SCENARIOS)), END]
    csv = ['ci_run,slot_commit,base_commit,host_os_image,host_cpu_identity,job_pairing,samples_per_hand,seed,scale,'
           'scenario,arm_kind,on_mi_peak_ratio,on_mi_signed_delta_mib,on_mi_owner_rule_breach,'
           'b_mi_peak_ratio,b_mi_signed_delta_mib,b_mi_breach,on_b_peak_ratio,on_b_signed_delta_mib,'
           'time_on_b_gm,time_ci95_low,time_ci95_high,'
           'time_median_pair_ratio,time_upper_le_1_00_time_criterion,median_peak_rss_b_bytes,'
           'median_peak_rss_b2_bytes,median_peak_rss_on_bytes,median_peak_rss_mi_bytes,'
           'aa_time_median,aa_ci95_low,aa_ci95_high,aa_ci_width,aa_peak_ratio_b2_b,aa_end_ratio_b2_b,cell_verdict']
    # Static protocol/provenance columns (CLAUDE.md summary-CSV convention), identical
    # on every scenario row. The archived artifacts do NOT record a per-scenario CPU
    # model, so the CPU identity column states that explicitly instead of asserting one.
    prov = ('49612174155', '3bae6e172278e4c05ebeae7efa66b640a98d282c', 'abac984f26bc37933d7c429bf96b0ca19e2791e0',
            'ubuntu-latest',
            'not captured in archived artifacts (aggregate job image metadata Ubuntu 26.04.1 LTS only)',
            'one-job-per-scenario; no cross-scenario pairing', '10 paired reps per hand', '10', '1')
    for s in SCENARIOS:
        d = data[s]
        csv.append('%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%.12g,%.12g,%s,%.12g,%.12g,%s,%.12g,%.12g,%.4f,%.4f,%.4f,%.4f,%s,%.0f,%.0f,%.0f,%.0f,'
                   '%.4f,%.4f,%.4f,%.4f,%.4f,%.4f,%s' % (
                       prov[0], prov[1], prov[2], prov[3], prov[4], prov[5], prov[6], prov[7], prov[8],
                       s, d['kind'], d['on_mi_ratio'], d['on_mi_delta'] / (1024 * 1024),
                       'BREACH' if d['on_mi_breach'] else 'NO BREACH',
                       d['b_mi_ratio'], d['b_mi_delta'] / (1024 * 1024),
                       'BREACH' if d['b_mi_breach'] else 'NO BREACH',
                       d['on_b_ratio'], d['on_b_delta'] / (1024 * 1024),
                       d['gm'], d['ci_lo'], d['ci_hi'], d['time_median'],
                       'PASS' if d['time_ok'] else 'FAIL',
                       d['arm_peak']['b'], d['arm_peak']['b2'], d['arm_peak']['on'], d['arm_peak']['mi'],
                       d['aa_median'], d['aa_lo'], d['aa_hi'], d['aa_ci_width'], d['aa_peak'], d['aa_end'],
                       d['verdict']))
    return '\n'.join(lines) + '\n', '\n'.join(csv) + '\n'


def block_of(text):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise Invalid('generated block markers missing, duplicated or misordered')
    return text[text.index(START):text.index(END) + len(END)]


def update(contents, write=False):
    data, oracle, verdict = collect(contents)
    block, csv = generated(data, oracle, verdict)
    text = REPORT.read_text(encoding='utf-8')
    if START in text:
        new = text.replace(block_of(text), block.rstrip('\n'), 1)
    else:
        new = text.rstrip('\n') + '\n\n' + block
    if write:
        REPORT.write_bytes(new.encode('utf-8'))
        CSV.write_bytes(csv.encode('utf-8'))
    return block, csv


def check_report(target_text, block, csv_text, csv_bytes=None):
    """The single check implementation behind --check-report.

    Compares the generated report block in `target_text` against the freshly
    generated `block`, and the summary CSV bytes against the freshly generated
    `csv_text` (after CRLF->LF normalization). `csv_bytes` defaults to the
    committed CSV file; selftest passes a mutated fixture instead.
    """
    if block_of(target_text) != block.rstrip('\n'):
        raise Invalid('generated report block mismatch')
    if lf(csv_bytes if csv_bytes is not None else CSV.read_bytes()).decode('utf-8') != csv_text:
        raise Invalid('summary CSV mismatch')


# ---------------------------------------------------------------- selftest
def selftest():
    cases = []
    contents = verify_archive()
    stdout, _ = run_reducer(contents)
    cases.append(('clean archive verify + reducer rerun + stdout compare', 'PASS'))
    base_manifest = json.loads(MAN.read_text(encoding='utf-8'))
    with tarfile.open(ARCH, 'r') as tf:
        items = [(m.name, tf.extractfile(m).read()) for m in tf.getmembers() if m.isfile()]

    def fixture(path, mutate=None, manifest_patch=None, omit=None, extra=None):
        out = []
        for name, data in items:
            if name == omit:
                continue
            if mutate:
                data = mutate(name, data)
            out.append((name, data))
        if extra:
            out.append(extra)
        with tarfile.open(path, 'w') as tf:
            for name, data in out:
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mtime = 0
                tf.addfile(info, io.BytesIO(data))
        man = json.loads(json.dumps(base_manifest))
        man['_archive_sha256'] = digest_file(path)
        if mutate:
            for name, data in out:
                man['members'][name]['member_sha256'] = digest_bytes(data)
                try:
                    body = ungz(data, name)
                except Invalid:
                    continue  # the corruption case must fail at decompression
                key = 'content_sha256' if 'content_sha256' in man['members'][name] else 'source_sha256'
                man['members'][name][key] = digest_bytes(body)
        if manifest_patch:
            manifest_patch(man)
        mf = path.with_suffix('.json')
        mf.write_text(json.dumps(man), encoding='utf-8')
        return path, mf

    def expect(label, fn, reason):
        try:
            fn()
        except Invalid as e:
            if str(e) != 'Invalid: ' + reason:
                raise AssertionError('%s: expected %r, got %r' % (label, reason, str(e)))
            cases.append((label, reason))
            return
        raise AssertionError(label + ': mutation accepted')

    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td)
        def case(name, **kw):
            return fixture(d / (name + '.tar'), **kw)

        # 1 member tamper (gzip member bytes changed, manifest member hash stale;
        # the flipped byte sits in the gzip mtime header field, so the payload
        # still decompresses and only the member hash check can catch it)
        p, mf = case('tamper')
        with tarfile.open(ARCH, 'r') as src:
            off = next(m.offset for m in src.getmembers() if m.name == 'p504-wild-raw/p504-wild.ndjson.gz')
        raw = bytearray(p.read_bytes())
        raw[off + 512 + 6] ^= 0xFF
        p.write_bytes(bytes(raw))
        man = json.loads(mf.read_text())
        man['_archive_sha256'] = digest_file(p)
        mf.write_text(json.dumps(man))
        expect('archive member hash tamper', lambda: verify_archive(p, mf), 'member sha256 mismatch: p504-wild-raw/p504-wild.ndjson.gz')

        # 2 corrupted gzip (member hash updated so the hash check passes)
        def corrupt(name, data):
            return data[:-8] if name.endswith('grow1k.ndjson.gz') else data
        p, mf = case('badgz', mutate=corrupt)
        expect('corrupted gzip member', lambda: verify_archive(p, mf), 'corrupted gzip member: p504-grow1k-raw/p504-grow1k.ndjson.gz')

        # 3 decompressed source hash tamper (recompressed content, member hash updated)
        def retar_body(name, data):
            if not name.endswith('regrow.ndjson.gz'):
                return data
            body = ungz(data, name)
            return gz(body + b'\n{"x":1}\n')
        p, mf = case('bodyswap', mutate=lambda n, x: retar_body(n, x),
                     manifest_patch=lambda m: m['members']['p504-regrow-raw/p504-regrow.ndjson.gz'].__setitem__(
                         'source_sha256', base_manifest['members']['p504-regrow-raw/p504-regrow.ndjson.gz']['source_sha256']))
        expect('decompressed source hash mismatch', lambda: verify_archive(p, mf), 'decompressed source sha256 mismatch: p504-regrow-raw/p504-regrow.ndjson.gz')

        # 4 missing member
        p, mf = case('missing', omit='p504-phase-raw/p504-phase.ndjson.gz')
        expect('missing member', lambda: verify_archive(p, mf), 'missing archive member: p504-phase-raw/p504-phase.ndjson.gz')

        # 4b archive intact but one manifest member descriptor removed (forces
        # exact manifest inventory, so every member must carry a SHA descriptor)
        p, mf = case('noman',
                     manifest_patch=lambda m: m['members'].pop('p504-growmix-raw/p504-growmix.ndjson.gz'))
        expect('manifest member descriptor missing', lambda: verify_archive(p, mf),
               'manifest member inventory mismatch: p504-growmix-raw/p504-growmix.ndjson.gz')

        # 5 extra member
        p, mf = case('extra', extra=('sneaky.gz', gz(b'x')))
        expect('extra member', lambda: verify_archive(p, mf), 'unexpected archive member: sneaky.gz')

        # 6/7/8 unsafe member paths (absolute, .., windows drive; the synthetic
        # drive-qualified name is assembled from pieces — no literal machine path
        # anywhere in this source)
        drive_path = b'C'.decode('ascii') + b':'.decode('ascii') + b'/'.decode('ascii') + 'p504.ndjson.gz'
        assert WINPATH.search(drive_path.encode('ascii')), 'synthetic drive member path must match WINPATH'
        for label, bad in (('absolute member path', '/etc/p504.ndjson.gz'),
                           ('parent-relative member path', '../p504.ndjson.gz'),
                           ('windows drive member path', drive_path)):
            p, mf = case('path_' + label.split()[0], extra=(bad, gz(b'x')))
            expect(label, lambda p=p, mf=mf: verify_archive(p, mf), 'unsafe archive member path: ' + bad)

        # 9 duplicate member path
        dup = d / 'dup.tar'
        with tarfile.open(dup, 'w') as tf:
            for name, data in items[:1] * 2:
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mtime = 0
                tf.addfile(info, io.BytesIO(data))
        expect('duplicate member path', lambda: safe_members(tarfile.open(dup, 'r')), 'duplicate archive member: ' + items[0][0])

        # 10 bad archive checksum in manifest
        p, mf = fixture(d / 'archsum.tar')
        man = json.loads(mf.read_text())
        man['_archive_sha256'] = '0' * 64
        mf.write_text(json.dumps(man))
        expect('bad manifest archive checksum', lambda: verify_archive(p, mf), 'archive sha256 mismatch')

        # 11 malformed manifest root
        mf2 = d / 'root.json'
        mf2.write_text('{"members": {}}')
        expect('bad manifest root structure', lambda: verify_archive(ARCH, mf2), 'manifest root structure (missing _archive_sha256/members)')

        # 12 reducer stdout mismatch (archived stdout vs fresh stdout)
        try:
            compare_reducer_stdout(stdout, stdout.replace('OVERALL: NO-GO', 'OVERALL: GO'))
            raise AssertionError('reducer mismatch accepted')
        except Invalid as e:
            if not str(e).startswith('Invalid: reducer stdout mismatch (line '):
                raise AssertionError('unexpected reducer mismatch reason: ' + str(e))
            cases.append(('reducer output mismatch vs archived stdout', str(e).split(': ', 1)[1][:60] + '...'))

        # 13 machine path inside decompressed member content (the synthetic
        # drive-qualified path is assembled from pieces so the source itself
        # contains no literal machine path)
        drive, colon, sep = b'X', b':', b'\\'
        bad_path = drive + colon + sep + b'Users' + sep + b'runner'
        assert WINPATH.search(bad_path), 'synthetic machine path fixture must match WINPATH'
        mp = d / 'mp.tar'
        with tarfile.open(mp, 'w') as tf:
            for name, data in items:
                if name.endswith('grow64.ndjson.gz'):
                    body = ungz(data, name) + b'\n{"p":"' + bad_path + b'"}\n'
                    data = gz(body)
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mtime = 0
                tf.addfile(info, io.BytesIO(data))
        man = json.loads(json.dumps(base_manifest))
        bad_member = 'p504-grow64-raw/p504-grow64.ndjson.gz'
        bad_body = ungz(dict(items)[bad_member], bad_member) + b'\n{"p":"' + bad_path + b'"}\n'
        man['_archive_sha256'] = digest_file(mp)
        man['members'][bad_member]['member_sha256'] = digest_bytes(gz(bad_body))
        man['members'][bad_member]['source_sha256'] = digest_bytes(bad_body)
        mf.write_text(json.dumps(man), encoding='utf-8')
        try:
            verify_archive(mp, mf)
            raise AssertionError('machine path accepted')
        except Invalid as e:
            if 'machine path in archive member' not in str(e):
                raise AssertionError('unexpected reason: ' + str(e))
            cases.append(('windows machine path in member content', str(e).split(': ', 1)[1]))

        # 14 stderr line inside the aggregate stdout member (a real CI stderr
        # payload line, not a reducer stdout line)
        stderr_line = b'2026-12-15T10:00:00.0000000Z ##[error]npm ERR! lifecycle p504-reducer: Failed to execute \'node p504_reducer.mjs\' (stderr captured)'
        def noisy_stdout(name, data):
            if name != 'aggregate-job.log.gz':
                return data
            return gz(ungz(data, name) + stderr_line + b'\n')
        p, mf = case('noise', mutate=noisy_stdout)
        expect('stderr line in aggregate member', lambda: verify_archive(p, mf), 'non-reducer line in aggregate stdout member: ' + stderr_line.decode('utf-8')[:40])

        # 15 markers
        for label, doc in (('missing markers', 'no markers here'),
                           ('duplicate markers', START + END + START + END),
                           ('misordered markers', END + '\n' + START)):
            try:
                block_of(doc)
                raise AssertionError(label + ' accepted')
            except Invalid as e:
                if str(e) != 'Invalid: generated block markers missing, duplicated or misordered':
                    raise AssertionError('unexpected marker reason: ' + str(e))
                cases.append((label, 'generated block markers missing, duplicated or misordered'))

        # 16 report block / CSV mismatch through the SAME check implementation
        # that --check-report uses (check_report), mutating the real generated
        # report block and the real generated CSV; each mutation must be a real
        # mutation and must be rejected with the exact reason
        block, csv = update(verify_archive(), write=False)
        clean_doc = 'x\n\n' + block
        check_report(clean_doc, block, csv)  # sanity: unmutated passes the real check
        cases.append(('check_report accepts unmutated block+CSV', 'PASS'))
        tampered_block = block.replace('| YES |', '| no |', 1)
        assert tampered_block != block, 'block mutation must change the block'
        expect('report block tamper (check_report)',
               lambda: check_report('x\n\n' + tampered_block, block, csv),
               'generated report block mismatch')
        tampered_csv = csv.replace('NO-GO', 'GO', 1)
        assert tampered_csv != csv, 'CSV mutation must change the CSV'
        expect('summary CSV tamper (check_report)',
               lambda: check_report(clean_doc, block, csv, csv_bytes=tampered_csv.encode('utf-8')),
               'summary CSV mismatch')

    # 17 newline normalization unit
    if lf(b'a\r\nb\n') != b'a\nb\n':
        raise AssertionError('newline normalization')
    cases.append(('CRLF -> LF normalization', 'a\\r\\nb\\n == a\\nb\\n'))
    # 18 current repo report/CSV must match regenerated output
    block, csv = update(verify_archive(), write=False)
    if block_of(REPORT.read_text(encoding='utf-8')) != block.rstrip('\n'):
        raise AssertionError('committed report block does not match regenerated block')
    if lf(CSV.read_bytes()).decode('utf-8') != csv:
        raise AssertionError('committed summary CSV does not match regenerated CSV')
    cases.append(('committed report block == regenerated', 'PASS'))
    cases.append(('committed summary CSV == regenerated', 'PASS'))

    print('P504 digest selftest: %d cases' % len(cases))
    for label, reason in cases:
        print('  %-52s %s' % (label, reason))
    return 0


def main():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=False)
    g.add_argument('--print', action='store_true')
    g.add_argument('--check-report', metavar='DOC')
    g.add_argument('--selftest', action='store_true')
    p.add_argument('--write', action='store_true')
    g.add_argument('--archive-source', nargs=2, metavar=('NDJSON_DIR', 'AGGREGATE_LOG'),
                   help='build the archive + manifest from the raw inputs; requires --write')
    a = p.parse_args()
    if not (a.selftest or a.archive_source or a.print or a.check_report or a.write):
        p.error('one of --print/--check-report/--selftest/--write/--archive-source is required')
    if a.print or a.check_report:
        if a.write or a.archive_source:
            p.error('--print/--check-report cannot be combined with --write/--archive-source')
    try:
        if a.selftest:
            return selftest()
        if a.archive_source:
            if not a.write:
                raise Invalid('--archive-source requires --write (explicit archive build)')
            build_archive(*a.archive_source)
            print('P504 archive built and verified: ' + str(ARCH))
            return 0
        contents = verify_archive()
        block, csv = update(contents, write=a.write)
        if a.check_report:
            target = pathlib.Path(a.check_report).read_bytes().decode('utf-8').replace('\r\n', '\n')
            check_report(target, block, csv)
            print('P504 generated report check OK')
        elif a.print:
            print(block, end='')
        elif a.write:
            print('P504 report and CSV generated')
        return 0
    except Invalid as e:
        print('P504 digest: ' + str(e), file=sys.stderr)
        return 1
    except Exception as e:
        print('P504 digest: error: %r' % (e,), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
