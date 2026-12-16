#!/usr/bin/env python3
"""P594 measurement-only evidence digest (stdlib only; run `python -B -I`).

P594 is a repeat of the P504 slot protocol on a pre-PR566 main slot (run
49699640972, slot tag `archive/p594-p504-main-20261216`, commit
4589752e4a823f7cf64bbf3ca3f6276b4534ea75, tree
c78bd2134c01ae36bf74ab695af832efa2e5c325). Read-only git ancestry (checked
2026-12-16): the slot commit's parent is the PR 565 merge 4315151 and it
PREDATES the PR 566 merge 3c16a95c (2026-12-16T04:37Z), so production at this
slot did NOT yet include `compact-segment-prefix`; the `on` arm enables the
feature explicitly via `--features`, it is not the production default here. The digest reads ONLY the committed
repository archive `docs/perf/p594/results/p594-49699640972.tar.gz` and its
manifest; it does NOT invoke Node/the production reducer and does NOT touch
`.rush/data`. Every generated table is derived from the archived raw NDJSON
records with the P504 protocol: 10 repetitions per hand (b, b2, on, mi); paired
t interval on the log ratios `on_i/b_i` (df=9, t95=2.262); median peak RSS per
arm with the dual memory rule (ratio > 1.10 AND signed delta > 64 MiB); the
#443 segment-count model targets grow64 274/257, growmix 311/292, regrow
156/146 checked on every repetition.

The P504 slot yaml runs the eight scenarios as an EIGHT-job matrix, each
measurement job on `ubuntu-latest`. The archive contains NO `host`/`lscpu`
member and no per-scenario host identity, so every CPU identity is UNKNOWN
from the archived artifact: the eight scenario cells are eight separate jobs,
not one host, and are never pooled or treated as sharing a CPU.
"""
import argparse, hashlib, json, math, pathlib, re, statistics, sys, tarfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
RES = ROOT / 'docs/perf/p594/results'
ARCH, MAN = RES / 'p594-49699640972.tar.gz', RES / 'manifest.sha256.json'
REPORT = ROOT / 'docs/perf/P594_P504_RERUN_RESULTS.md'
CSV = ROOT / 'docs/perf/P594_P504_RERUN_RESULTS_summary.csv'
SCENARIOS = ('grow64', 'grow1k', 'growmix', 'regrow', 'large', 'large_dense', 'wild', 'phase')
TARGETS = ('grow64', 'growmix', 'regrow')
ORACLE = {'grow64': (274, 257), 'growmix': (311, 292), 'regrow': (156, 146)}
RUN_ID, SLOT_COMMIT, SLOT_TREE = ('49699640972', '4589752e4a823f7cf64bbf3ca3f6276b4534ea75',
                                  'c78bd2134c01ae36bf74ab695af832efa2e5c325')
CARGO_LOCK = 'd597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4'
MIB, TCRIT_DF9, RATIO_MAX, DELTA_MAX = 1024 * 1024, 2.262, 1.10, 64 * 1024 * 1024
REPS = 10
TOL4, TOL1, TOLE = 5e-5, 0.05 + 1e-6, 1e-9  # rendered-table arithmetic tolerances
# Original P504 slot (run 49612174155) cells whose 95% upper bound crossed
# 1.00, transcribed from the COMMITTED P504 report table
# (docs/perf/P504_COMPACT_PREFIX_RESULTS.md, generated criterion section).
P504_CROSSES = ('grow64', 'wild', 'phase', 'large', 'large_dense')
WINPATH = re.compile(rb'(?<![A-Za-z0-9])[A-Za-z]:[/\\][A-Za-z]')


class Invalid(ValueError):
    def __init__(self, reason):
        super().__init__('Invalid: ' + reason)


def lf(b): return b.replace(b'\r\n', b'\n')

def _no_dup(pairs):
    seen = set()
    for k, _ in pairs:
        if k in seen:
            raise Invalid('duplicate JSON key: ' + k)
        seen.add(k)
    return dict(pairs)

def _reject_const(name):
    raise Invalid('non-finite JSON constant: ' + name)

def strict_json(text, what):
    """JSON that fails closed on duplicate keys and NaN/Infinity literals."""
    try:
        return json.loads(text, object_pairs_hook=_no_dup, parse_constant=_reject_const)
    except Invalid:
        raise
    except ValueError as e:
        raise Invalid('malformed JSON in %s: %s' % (what, e))

def median(xs):
    s = sorted(xs); n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2

def safe_members(tf):
    names = set()
    for m in tf.getmembers():
        p = pathlib.PurePosixPath(m.name)
        if p.is_absolute() or '..' in p.parts or '\\' in m.name:
            raise Invalid('unsafe archive member path: ' + m.name)
        if not m.isfile():
            raise Invalid('non-regular archive member: ' + m.name)
        if m.name in names:
            raise Invalid('duplicate archive member: ' + m.name)
        if 'stderr' in m.name:
            raise Invalid('forbidden archive member: ' + m.name)
        names.add(m.name)
    return names


def verify_archive(archive=ARCH, manifest=MAN):
    archive, manifest = pathlib.Path(archive), pathlib.Path(manifest)
    if not archive.is_file():
        raise Invalid('missing archive')
    try:
        mf = strict_json(manifest.read_text(encoding='utf-8'), 'manifest')
    except Invalid:
        raise
    except (OSError, ValueError):
        raise Invalid('unreadable manifest')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != mf.get('_archive_sha256'):
        raise Invalid('archive sha256 mismatch')
    ident = mf.get('identity', {})
    if not isinstance(ident, dict) or \
       (ident.get('run_id'), ident.get('slot_commit'), ident.get('slot_tree'),
        ident.get('cargo_lock_sha256')) != (RUN_ID, SLOT_COMMIT, SLOT_TREE, CARGO_LOCK):
        raise Invalid('manifest identity mismatch')
    contents = {}
    with tarfile.open(archive, 'r:gz') as tf:
        names = safe_members(tf)
        want = {'p504-%s-raw/p504-%s.ndjson' % (s, s) for s in SCENARIOS}
        if names != want:
            raise Invalid('member inventory mismatch: ' + sorted(names ^ want)[0])
        for name in sorted(names):
            data = tf.extractfile(name).read()
            if hashlib.sha256(data).hexdigest() != mf['members'][name]['member_sha256']:
                raise Invalid('member sha256 mismatch: ' + name)
            if WINPATH.search(data) or b'/home/runner/work/' in data:
                raise Invalid('machine path in archive member: ' + name)
            contents[name] = data
    return contents


def load_records(contents):
    rows = {}
    for name, data in sorted(contents.items()):
        scenario = name.split('/')[0][len('p504-'):-len('-raw')]
        recs = [strict_json(line, name + ' line %d' % (i + 1))
                for i, line in enumerate(data.decode('utf-8').splitlines()) if line.strip()]
        if len(recs) != 4 * REPS:
            raise Invalid('expected %d records: %s' % (4 * REPS, name))
        hands = {}
        for r in recs:
            if not isinstance(r, dict):
                raise Invalid('record must be a JSON object: ' + name)
            if type(r.get('rep')) is not int or not 0 <= r['rep'] < REPS:
                raise Invalid('rep must be an integer 0..%d: %s' % (REPS - 1, name))
            if type(r.get('ops')) is not int or r['ops'] <= 0:
                raise Invalid('ops must be a positive integer: ' + name)
            if type(r.get('checksum')) is not int:
                raise Invalid('checksum must be an integer: ' + name)
            ns = r.get('ns_per_op')
            if type(ns) not in (int, float) or not math.isfinite(ns) or ns <= 0:
                raise Invalid('ns_per_op must be a positive finite number: ' + name)
            if type(r.get('peak_rss')) is not int or r['peak_rss'] <= 0:
                raise Invalid('peak_rss must be a positive integer: ' + name)
            if r['scenario'] != scenario or r['seed'] != 10 or r['scale'] != 1:
                raise Invalid('scenario/seed/scale mismatch: ' + name)
            arm = r['arm']
            if arm == 'mi':
                key = 'mi'
            elif arm == 'sefer_b2':
                key = 'b2'
            elif arm == 'sefer':
                cp = r['compact_prefix']
                key = 'b' if cp['binary_mode'] == 'compact-off' and not cp['feature_enabled'] else 'on'
                if key == 'on' and not (cp['binary_mode'] == 'compact-on' and cp['feature_enabled']
                                        and cp['payload_start_bytes'] == cp['expected_payload_start_bytes'] == 8192):
                    raise Invalid('unexpected on-arm compact_prefix: ' + name)
                if key == 'b' and not (cp['payload_start_bytes'] == cp['expected_payload_start_bytes'] == 270336):
                    raise Invalid('unexpected b-arm compact_prefix: ' + name)
            else:
                raise Invalid('unknown arm: ' + name)
            hands.setdefault(key, []).append(r)
        if sorted(hands) != ['b', 'b2', 'mi', 'on'] or any(len(v) != REPS for v in hands.values()):
            raise Invalid('hand cardinality: ' + name)
        for k, v in hands.items():
            if sorted(x['rep'] for x in v) != list(range(REPS)):
                raise Invalid('rep ids must be exactly 0..%d: %s hand %s' % (REPS - 1, name, k))
        if len({(x['seed'], x['ops'], x['checksum']) for x in recs}) != 1:
            raise Invalid('seed/ops/checksum disagreement across hands/reps: ' + name)
        rows[scenario] = hands
    if set(rows) != set(SCENARIOS):
        raise Invalid('scenario coverage: ' + str(sorted(rows)))
    return rows


def paired_t(a, b):
    """Paired t on log(a_i/b_i), df=9, tcrit=2.262; returns GM and CI."""
    if len(a) != len(b) == REPS:
        raise Invalid('paired sample size')
    logs = [math.log(x / y) for x, y in zip(a, b)]
    m = statistics.mean(logs)
    half = TCRIT_DF9 * statistics.stdev(logs) / math.sqrt(REPS)
    return {'gm': math.exp(m), 'ci_low': math.exp(m - half), 'ci_high': math.exp(m + half),
            'median': statistics.median([x / y for x, y in zip(a, b)])}


def mem_cell(a, b):
    am, bm = median([x['peak_rss'] for x in a]), median([x['peak_rss'] for x in b])
    ratio, delta = am / bm, am - bm
    return {'a': am, 'b': bm, 'ratio': ratio, 'delta_bytes': delta,
            'breach': ratio > RATIO_MAX and delta > DELTA_MAX}


def oracle(rows, scenario):
    eb, eon = ORACLE[scenario]
    out = {}
    for key in ('b', 'b2', 'on'):
        vals = sorted({r['compact_prefix']['seg_reserved_at_fill'] for r in rows[scenario][key]})
        exp = eb if key in ('b', 'b2') else eon
        out[key] = {'observed': vals, 'expected': exp, 'match': vals == [exp]}
    return out


def collect():
    contents = verify_archive()
    rows = load_records(contents)
    data = {}
    for s in SCENARIOS:
        hands = rows[s]
        on_by_rep = {r['rep']: r['ns_per_op'] for r in hands['on']}
        b_by_rep = {r['rep']: r['ns_per_op'] for r in hands['b']}
        pairs = [(rep, on_by_rep[rep], b_by_rep[rep]) for rep in range(REPS)]
        t = paired_t([x[1] for x in pairs], [x[2] for x in pairs])
        on_mi, b_mi = mem_cell(hands['on'], hands['mi']), mem_cell(hands['b'], hands['mi'])
        on_b = {'ratio': on_mi['a'] / median([x['peak_rss'] for x in hands['b']]),
                'delta_bytes': on_mi['a'] - median([x['peak_rss'] for x in hands['b']])}
        data[s] = {'time': t, 'on_mi': on_mi, 'b_mi': b_mi, 'on_b': on_b,
                   'records': {k: len(hands[k]) for k in hands},
                   'oracle': oracle(rows, s) if s in ORACLE else None,
                   'peaks': {k: median([x['peak_rss'] for x in hands[k]]) for k in ('b', 'b2', 'on', 'mi')}}
    return data


def _crosses(data):
    """Scenarios whose 95% CI upper bound crosses 1.00 (criterion C2 axis)."""
    return [s for s in SCENARIOS if data[s]['time']['ci_high'] > 1.0]


# ------------------------------------------------------------- generated
START, END = '<!-- P594-GENERATED-START -->', '<!-- P594-GENERATED-END -->'


def generated(data):
    lines = [START, '',
             '### (a) Segment-count oracle (#443 model targets) — checked on all %d repetitions per hand' % REPS, '',
             '| Scenario | Expected b = b2 | Expected on | Observed b | b2 | on | All match |',
             '|---|---:|---:|---|---|---|---|']
    for s in TARGETS:
        o = data[s]['oracle']
        lines.append('| %s | %d | %d | %s | %s | %s | %s |' % (
            s, o['b']['expected'], o['on']['expected'],
            ','.join(map(str, o['b']['observed'])), ','.join(map(str, o['b2']['observed'])),
            ','.join(map(str, o['on']['observed'])),
            'YES' if all(o[k]['match'] for k in ('b', 'b2', 'on')) else 'NO'))
    lines += ['', '### (b) Peak RSS medians: on/mi (owner rule), b/mi (control), derived on/b', '',
              'Medians of %d repetitions per hand; every ratio is numerator/denominator arm medians and every delta is signed numerator minus denominator, in MiB with both arms stated. Owner-rule breach requires BOTH ratio > %.2f AND delta > %d MiB. on/b is derived here, not a production output.' % (REPS, RATIO_MAX, DELTA_MAX // (1024 * 1024)), '',
              '| Scenario | on/mi ratio | on-mi (MiB) | on/mi breach | b/mi ratio | b-mi (MiB) | b/mi breach | on/b ratio | on-b (MiB) |',
              '|---|---:|---:|---|---:|---:|---|---:|---:|']
    for s in SCENARIOS:
        d = data[s]
        lines.append('| %s | %.4f | %+.1f | %s | %.4f | %+.1f | %s | %.4f | %+.1f |' % (
            s, d['on_mi']['ratio'], d['on_mi']['delta_bytes'] / MIB, 'BREACH' if d['on_mi']['breach'] else 'no breach',
            d['b_mi']['ratio'], d['b_mi']['delta_bytes'] / MIB, 'BREACH' if d['b_mi']['breach'] else 'no breach',
            d['on_b']['ratio'], d['on_b']['delta_bytes'] / MIB))
    lines += ['', 'Median peak RSS per arm (bytes, median of %d repetitions):' % REPS, '',
              '| Scenario | b | b2 | on | mi |', '|---|---:|---:|---:|---:|']
    for s in SCENARIOS:
        p = data[s]['peaks']
        lines.append('| %s | %.0f | %.0f | %.0f | %.0f |' % (s, p['b'], p['b2'], p['on'], p['mi']))
    lines += ['', '### (c) Time on/b: paired corrected `ns_per_op`, geometric mean, 95%% paired-t CI on log ratios (df=9, t95=2.262)', '',
              '| Scenario | Point GM | 95% CI | Median pair ratio |',
              '|---|---:|---|---:|']
    for s in SCENARIOS:
        t = data[s]['time']
        lines.append('| %s | %.4f | [%.4f, %.4f] | %.4f |' % (s, t['gm'], t['ci_low'], t['ci_high'], t['median']))
    crosses = _crosses(data)
    lines += ['', '### (d) Repeat time-criterion count vs the original P504 slot (labels only, no verdict replacement)', '',
              'Predeclared P504 criterion C2: 95%% paired-t upper bound <= 1.00 per cell. Counts are labelled per run and neither run replaces the other.', '',
              '| Scenario | Point GM | 95%% CI upper | Upper > 1.00 |',
              '|---|---:|---:|---|']
    for s in SCENARIOS:
        t = data[s]['time']
        lines.append('| %s | %.4f | %.4f | %s |' % (s, t['gm'], t['ci_high'], 'CROSSES' if s in crosses else 'no'))
    lines += ['', 'This repeat run %s: **%d of %d** cells cross upper > 1.00 (%s).' % (
        RUN_ID, len(crosses), len(SCENARIOS), ', '.join(crosses) if crosses else 'none'),
        'Original P504 slot (run 49612174155, committed report `docs/perf/P504_COMPACT_PREFIX_RESULTS.md`): **5 of 8** cells (%s).' % ', '.join(P504_CROSSES),
        'The original P504 predeclared NO-GO verdict is NOT replaced, revised or re-opened by this repeat; no GO/NO-GO decision is made here.',
        'Matrix/host note: the P504 slot yaml runs the eight scenarios as EIGHT separate jobs, each on `ubuntu-latest`; the archive has no `host`/`lscpu` member and no per-scenario host identity, so every CPU identity is UNKNOWN from the archived artifact and the eight cells are not one host.',
        'Source data accounting: %d archived NDJSON records (%d scenario files x 4 hands x %d repetitions); every rendered row above is derived from exactly those records; none dropped, none imputed.' % (len(SCENARIOS) * 4 * REPS, len(SCENARIOS), REPS),
        'Gate-output note: the archive contains no CI job log, so the warning count of the full gate output is not recorded and cannot be verified from the archived bytes.',
        '', 'Identity: run %s; immutable slot tag `archive/p594-p504-main-20261216`; slot commit %s; slot tree %s; Cargo.lock SHA-256 %s (recovered read-only via `git show archive/p594-p504-main-20261216:Cargo.lock | sha256sum`). Host/CPU are not captured in the archived artifacts: each of the eight scenario jobs ran on `ubuntu-latest` and its CPU identity is unknown from the archive; the eight cells are never pooled as one host.' % (
        RUN_ID, SLOT_COMMIT, SLOT_TREE, CARGO_LOCK), END]
    csv = ['ci_run,slot_commit,slot_tree,cargo_lock_sha256,host,samples_per_hand,seed,scale,scenario,'
           'on_mi_peak_ratio,on_mi_signed_delta_mib,on_mi_owner_rule_breach,'
           'b_mi_peak_ratio,b_mi_signed_delta_mib,b_mi_breach,on_b_peak_ratio,on_b_signed_delta_mib,'
           'time_on_b_gm,time_ci95_low,time_ci95_high,time_median_pair_ratio,'
           'median_peak_rss_b_bytes,median_peak_rss_b2_bytes,median_peak_rss_on_bytes,median_peak_rss_mi_bytes,'
           'seg_oracle_match']
    for s in SCENARIOS:
        d = data[s]
        om = 'MATCH' if d['oracle'] and all(d['oracle'][k]['match'] for k in ('b', 'b2', 'on')) else (
            'n/a' if not d['oracle'] else 'MISMATCH')
        csv.append('%s,%s,%s,%s,%s,%s,10,1,%s,%.12g,%.12g,%s,%.12g,%.12g,%s,%.12g,%.12g,'
                   '%.12g,%.12g,%.12g,%.12g,%.0f,%.0f,%.0f,%.0f,%s' % (
                       RUN_ID, SLOT_COMMIT, SLOT_TREE, CARGO_LOCK,
                       'not captured in archived artifacts', '%d paired reps per hand' % REPS, s,
                       d['on_mi']['ratio'], d['on_mi']['delta_bytes'] / MIB,
                       'BREACH' if d['on_mi']['breach'] else 'NO BREACH',
                       d['b_mi']['ratio'], d['b_mi']['delta_bytes'] / MIB,
                       'BREACH' if d['b_mi']['breach'] else 'NO BREACH',
                       d['on_b']['ratio'], d['on_b']['delta_bytes'] / MIB,
                       d['time']['gm'], d['time']['ci_low'], d['time']['ci_high'], d['time']['median'],
                       d['peaks']['b'], d['peaks']['b2'], d['peaks']['on'], d['peaks']['mi'], om))
    return '\n'.join(lines) + '\n', '\n'.join(csv) + '\n'


def block_of(text):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise Invalid('generated block markers missing, duplicated or misordered')
    return text[text.index(START):text.index(END) + len(END)]


def _tables(block):
    out, header = {}, None
    for line in block.splitlines():
        if line.startswith('### '):
            header = line[4:]
        elif line.startswith('|') and header and not set(line) <= set('|-: \t'):
            out.setdefault(header, []).append([c.strip() for c in line[1:-1].split('|')])
    return out


def _hdr(tables, prefix):
    for h in tables:
        if h.startswith(prefix):
            return h
    raise Invalid('missing generated section: ' + prefix)


def _cell(tables, header, name, ncols):
    for r in tables[header]:
        if r[0] == name and len(r) == ncols:
            return r
    raise Invalid('missing rendered row %r (%d cols) in %s' % (name, ncols, header[:40]))


def _num(x, what):
    try:
        v = float(x)
    except ValueError:
        raise Invalid('non-numeric rendered cell %s: %r' % (what, x))
    if not math.isfinite(v):
        raise Invalid('non-finite rendered cell %s: %r' % (what, x))
    return v


def _near(got, want, tol, what):
    # fail closed: got, want and tol must ALL be finite numbers; tol >= 0.
    # A NaN got/want/tol or +/-Inf anywhere must never silently pass
    # (abs(NaN - x) > tol is False in Python).
    if type(got) not in (int, float) or type(want) not in (int, float) \
            or not math.isfinite(got) or not math.isfinite(want) \
            or type(tol) not in (int, float) or not math.isfinite(tol) or tol < 0:
        raise Invalid('invalid numeric inputs to _near %s: %r vs %r tol %r' % (what, got, want, tol))
    if abs(got - want) > tol:
        raise Invalid('rendered %s: %r vs recomputed %r' % (what, got, want))


def validate_outputs(block, csv, data):
    """Arithmetic invariant assertions on the RENDERED rows/tables and CSV:
    every printed ratio must equal the displayed numerator/denominator medians,
    every delta the signed median difference, every breach/verdict label the
    dual rule or CI threshold, and every CSV cell the same recomputation."""
    t = _tables(block)
    ha, hb, hc, hd = _hdr(t, '(a)'), _hdr(t, '(b)'), _hdr(t, '(c)'), _hdr(t, '(d)')
    # section (a) segment-count oracle: EVERY rendered cell (expected b/on,
    # observed b/b2/on, All-match label) must match the recomputation
    for s in TARGETS:
        o = data[s]['oracle']
        r = _cell(t, ha, s, 7)
        _near(_num(r[1], 'oracle expected b ' + s), o['b']['expected'], 0.0, 'oracle expected b ' + s)
        _near(_num(r[2], 'oracle expected on ' + s), o['on']['expected'], 0.0, 'oracle expected on ' + s)
        for idx, key in ((3, 'b'), (4, 'b2'), (5, 'on')):
            if r[idx] != ','.join(map(str, o[key]['observed'])):
                raise Invalid('oracle observed cells %s %s: %r' % (s, key, r[idx]))
        if r[6] != ('YES' if all(o[k]['match'] for k in ('b', 'b2', 'on')) else 'NO'):
            raise Invalid('oracle all-match label ' + s)
    for s in SCENARIOS:
        d = data[s]; p = d['peaks']
        med = _cell(t, hb, s, 5)
        for i, k in enumerate(('b', 'b2', 'on', 'mi'), 1):
            _near(_num(med[i], 'median ' + k + ' ' + s), p[k], 0.5, 'median ' + k + ' ' + s)
        r = _cell(t, hb, s, 9)
        # printed ratio vs the DISPLAYED numerator/denominator medians
        _near(_num(r[1], 'on/mi ratio ' + s), p['on'] / p['mi'], TOL4, 'on/mi ratio ' + s)
        _near(_num(r[4], 'b/mi ratio ' + s), p['b'] / p['mi'], TOL4, 'b/mi ratio ' + s)
        _near(_num(r[7], 'on/b ratio ' + s), p['on'] / p['b'], TOL4, 'on/b ratio ' + s)
        for idx, obj, lab in ((2, d['on_mi'], 'on-mi'), (5, d['b_mi'], 'b-mi'), (8, d['on_b'], 'on-b')):
            _near(_num(r[idx], lab + ' delta ' + s), obj['delta_bytes'] / MIB, TOL1, lab + ' delta ' + s)
        for idx, obj in ((3, d['on_mi']), (6, d['b_mi'])):
            if obj['breach'] != (obj['ratio'] > RATIO_MAX and obj['delta_bytes'] > DELTA_MAX):
                raise Invalid('dual-rule label mismatch ' + s)
            if r[idx] != ('BREACH' if obj['breach'] else 'no breach'):
                raise Invalid('breach cell mismatch ' + s)
        tt = d['time']
        if not (tt['ci_low'] < tt['gm'] < tt['ci_high']):
            raise Invalid('CI ordering ' + s)
        r = _cell(t, hc, s, 4)
        lo, hi = r[2][1:-1].split(', ')
        for cellv, want, what in ((r[1], tt['gm'], 'GM'), (lo, tt['ci_low'], 'CI low'),
                                  (hi, tt['ci_high'], 'CI high'), (r[3], tt['median'], 'median pair ratio')):
            _near(_num(cellv, what + ' ' + s), want, TOL4, what + ' ' + s)
    crosses = _crosses(data)
    for s in SCENARIOS:
        r = _cell(t, hd, s, 4)
        # section (d): BOTH the point GM cell and the CI upper cell must match
        # the recomputation (not just the upper bound)
        _near(_num(r[1], 'repeat GM ' + s), data[s]['time']['gm'], TOL4, 'repeat GM ' + s)
        _near(_num(r[2], 'CI upper ' + s), data[s]['time']['ci_high'], TOL4, 'CI upper ' + s)
        if r[3] != ('CROSSES' if s in crosses else 'no'):
            raise Invalid('crosses label mismatch ' + s)
    want_count = 'This repeat run %s: **%d of %d** cells cross upper > 1.00 (%s).' % (
        RUN_ID, len(crosses), len(SCENARIOS), ', '.join(crosses) if crosses else 'none')
    if want_count not in block:
        raise Invalid('repeat count line mismatch: expected ' + want_count)
    if ('**5 of 8** cells (%s).' % ', '.join(P504_CROSSES)) not in block:
        raise Invalid('P504 original count line mismatch')
    # CSV: same recomputation, strict (12 significant digits)
    rows = [l.split(',') for l in csv.strip('\n').splitlines()[1:]]
    if len(rows) != len(SCENARIOS):
        raise Invalid('csv row count')
    for r in rows:
        if len(r) != 26:
            raise Invalid('csv column count')
        s = r[8]; d = data[s]; p = d['peaks']; tt = d['time']
        for idx, want, what in ((9, p['on'] / p['mi'], 'on_mi ratio'), (10, d['on_mi']['delta_bytes'] / MIB, 'on_mi delta'),
                                (12, p['b'] / p['mi'], 'b_mi ratio'), (13, d['b_mi']['delta_bytes'] / MIB, 'b_mi delta'),
                                (15, p['on'] / p['b'], 'on_b ratio'), (16, d['on_b']['delta_bytes'] / MIB, 'on_b delta'),
                                (17, tt['gm'], 'gm'), (18, tt['ci_low'], 'ci low'), (19, tt['ci_high'], 'ci high'),
                                (20, tt['median'], 'median')):
            _near(_num(r[idx], 'csv ' + what + ' ' + s), want, TOLE * max(1.0, abs(want)), 'csv ' + what + ' ' + s)
        for idx, k in ((21, 'b'), (22, 'b2'), (23, 'on'), (24, 'mi')):
            _near(_num(r[idx], 'csv median ' + k + ' ' + s), p[k], 0.5, 'csv median ' + k + ' ' + s)
        if r[11] != ('BREACH' if d['on_mi']['breach'] else 'NO BREACH') or \
           r[14] != ('BREACH' if d['b_mi']['breach'] else 'NO BREACH'):
            raise Invalid('csv breach label ' + s)
        om = 'MATCH' if d['oracle'] and all(d['oracle'][k]['match'] for k in ('b', 'b2', 'on')) else (
            'n/a' if not d['oracle'] else 'MISMATCH')
        if r[25] != om:
            raise Invalid('csv oracle cell ' + s)


def update(write=False):
    data = collect()
    block, csv = generated(data)
    validate_outputs(block, csv, data)  # arithmetic invariants BEFORE return/write
    text = REPORT.read_text(encoding='utf-8')
    new = text.replace(block_of(text), block.rstrip('\n'), 1) if START in text else text.rstrip('\n') + '\n\n' + block
    if write:
        REPORT.write_bytes(new.encode('utf-8'))
        CSV.write_bytes(csv.encode('utf-8'))
    return block, csv


def check():
    block, csv = update()
    if block_of(REPORT.read_bytes().decode('utf-8').replace('\r\n', '\n')) != block.rstrip('\n'):
        raise Invalid('generated report block mismatch')
    if lf(CSV.read_bytes()).decode('utf-8') != csv:
        raise Invalid('summary CSV mismatch')


def selftest():
    assert not mem_cell([{'peak_rss': 1100 * MIB}] * 2, [{'peak_rss': 1000 * MIB}])['breach']
    assert mem_cell([{'peak_rss': 1100 * MIB}, {'peak_rss': 1100 * MIB + 1}], [{'peak_rss': 1000 * MIB}])['breach']
    assert not mem_cell([{'peak_rss': 164 * MIB}] * 2, [{'peak_rss': 100 * MIB}] * 2)['breach']
    assert mem_cell([{'peak_rss': 164 * MIB}, {'peak_rss': 164 * MIB + 1}], [{'peak_rss': 100 * MIB}] * 2)['breach']
    t = paired_t([10 + i for i in range(10)], [10.0] * 10)
    assert abs(t['gm'] - math.exp(statistics.mean(math.log(1 + i / 10) for i in range(10)))) < 1e-12
    assert t['ci_low'] < t['gm'] < t['ci_high']
    assert abs(paired_t([2 * i + 10 for i in range(10)], [i + 5 for i in range(10)])['gm'] - 2.0) < 1e-9
    for bad in ('x', START + END + START + END, END + START):
        try:
            block_of(bad); raise AssertionError('bad markers accepted')
        except Invalid:
            pass
    for bad in ('{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}', '{"a": -Infinity}'):
        try:
            strict_json(bad, 'selftest'); raise AssertionError('strict_json accepted ' + bad)
        except Invalid:
            pass
    # load_records rejects bad data; pairing joins on rep, not array order
    def rec(arm, rep, cp=None, **kw):
        r = {'scenario': 'grow64', 'seed': 10, 'scale': 1, 'arm': arm, 'rep': rep,
             'ops': 100, 'checksum': 5, 'ns_per_op': 1.0, 'peak_rss': 100 * MIB}
        if cp:
            r['compact_prefix'] = cp
        r.update(kw)
        return r
    cp_b = {'binary_mode': 'compact-off', 'feature_enabled': False,
            'payload_start_bytes': 270336, 'expected_payload_start_bytes': 270336}
    cp_on = {'binary_mode': 'compact-on', 'feature_enabled': True,
             'payload_start_bytes': 8192, 'expected_payload_start_bytes': 8192}

    def synth(shuffle=False, mut=None):
        base = []
        for rep in range(REPS):
            base.append(rec('sefer', rep, cp_on, ns_per_op=2 * (rep + 1)))
            base.append(rec('sefer', rep, cp_b, ns_per_op=rep + 1))
            base.append(rec('sefer_b2', rep))
            base.append(rec('mi', rep))
        contents = {}
        for s in SCENARIOS:
            rs = [dict(r, scenario=s) for r in base]
            if shuffle:
                rs = [r for group in zip(rs[2::4], rs[3::4], rs[0::4], rs[1::4]) for r in group]
            if mut:
                mut(rs)
            contents['p504-%s-raw/p504-%s.ndjson' % (s, s)] = ('\n'.join(json.dumps(r) for r in rs)).encode()
        return contents
    def reject(mut, want):
        try:
            load_records(synth(mut=mut)); raise AssertionError('bad data accepted: ' + want)
        except Invalid as e:
            assert want in str(e), str(e)
    # _num rejects every nonfinite output token; _near fails closed on NaN/Inf
    # got, NaN/Inf want, nonfinite or negative tolerance, non-numeric types,
    # and on an actual value mismatch
    for bad in ('nan', 'NaN', 'inf', '+inf', '-inf', 'Infinity', '1e999'):
        try:
            _num(bad, 'selftest'); raise AssertionError('_num accepted ' + bad)
        except Invalid:
            pass
    _near(1.0, 1.0, 0.0, 'selftest')
    for args in ((float('nan'), 1.0, 1.0, 'selftest'), (1.0, float('nan'), 1.0, 'selftest'),
                 (float('inf'), 1.0, 1.0, 'selftest'), (1.0, float('inf'), 1.0, 'selftest'),
                 (1.0, 1.0, float('nan'), 'selftest'), (1.0, 1.0, float('inf'), 'selftest'),
                 (1.0, 1.0, -1.0, 'selftest'), ('1', 1.0, 1.0, 'selftest'),
                 (1.0, 2.0, 0.0, 'selftest')):
        try:
            _near(*args); raise AssertionError('_near accepted %r' % (args,))
        except Invalid:
            pass
    reject(lambda rs: rs[0].update(rep=9), 'rep ids')
    reject(lambda rs: rs[1].update(rep=-1), 'rep must be an integer')
    reject(lambda rs: rs[0].update(rep=0.0), 'rep must be an integer')
    reject(lambda rs: rs[3].update(ops=101), 'seed/ops/checksum disagreement')
    reject(lambda rs: rs[3].update(checksum=6), 'seed/ops/checksum disagreement')
    reject(lambda rs: rs[0].update(ops=0), 'ops must be a positive integer')
    reject(lambda rs: rs[0].update(ops=True), 'ops must be a positive integer')
    reject(lambda rs: rs[0].update(checksum=5.0), 'checksum must be an integer')
    reject(lambda rs: rs[0].update(ns_per_op=0.0), 'ns_per_op must be a positive finite number')
    reject(lambda rs: rs[0].update(ns_per_op=-1.0), 'ns_per_op must be a positive finite number')
    reject(lambda rs: rs[0].update(ns_per_op='1.0'), 'ns_per_op must be a positive finite number')
    reject(lambda rs: rs[0].update(peak_rss=0), 'peak_rss must be a positive integer')
    reject(lambda rs: rs[0].update(peak_rss=100.0 * MIB), 'peak_rss must be a positive integer')
    # JSON-level fail-closed: duplicate keys and NaN/Infinity never parse
    def text_reject(mk, want):
        contents = synth()
        key = 'p504-grow64-raw/p504-grow64.ndjson'
        lines = contents[key].decode().splitlines()
        contents[key] = ('\n'.join(mk(lines))).encode()
        try:
            load_records(contents); raise AssertionError('bad raw JSON accepted: ' + want)
        except Invalid as e:
            assert want in str(e), str(e)
    text_reject(lambda L: [L[0].replace('{', '{"dup": 1, "dup": 2,', 1)] + L[1:], 'duplicate JSON key')
    text_reject(lambda L: [L[0].replace('"ns_per_op": 2', '"ns_per_op": NaN', 1)] + L[1:], 'non-finite JSON constant')
    text_reject(lambda L: [L[0].replace('"ns_per_op": 2', '"ns_per_op": Infinity', 1)] + L[1:], 'non-finite JSON constant')
    # even with on/b records interleaved in a scrambled file order, pairing by rep
    # must reproduce ns_on = 2 x ns_b for every rep
    for shuffled in (False, True):
        hands = load_records(synth(shuffle=shuffled))['grow64']
        on_by = {r['rep']: r['ns_per_op'] for r in hands['on']}
        b_by = {r['rep']: r['ns_per_op'] for r in hands['b']}
        assert all(abs(on_by[rep] / b_by[rep] - 2.0) < 1e-12 for rep in range(REPS)), 'rep pairing'
    import gzip, io, tempfile
    # rendered-output arithmetic validation: real data, then synthetic known
    # values, then one mutated rendered cell (block) and one mutated CSV cell
    data = collect()
    block, csv = generated(data)
    validate_outputs(block, csv, data)
    def synth_data():
        out = {}
        for i, s in enumerate(SCENARIOS):
            on, b, mi = (2000 + i) * MIB, (1000 + i) * MIB, 900 * MIB
            om = mem_cell([{'peak_rss': on}] * REPS, [{'peak_rss': mi}] * REPS)
            bm = mem_cell([{'peak_rss': b}] * REPS, [{'peak_rss': mi}] * REPS)
            t = paired_t([2.0 + rep * 0.01 for rep in range(REPS)], [1.0] * REPS)
            out[s] = {'time': t, 'on_mi': om, 'b_mi': bm,
                      'on_b': {'ratio': on / b, 'delta_bytes': on - b},
                      'oracle': ({k: {'observed': [], 'expected': 0, 'match': True}
                                  for k in ('b', 'b2', 'on')} if s in ORACLE else None),
                      'peaks': {'b': b, 'b2': b, 'on': on, 'mi': mi}}
        return out
    sd = synth_data()
    sb, sc = generated(sd)
    validate_outputs(sb, sc, sd)
    mut_ratio = '| %.4f |' % sd['grow64']['on_mi']['ratio']
    # section (d) grow64 row: mutate the point GM cell by locating the exact
    # row, building a copy of that row with ONLY its GM cell changed, then
    # replacing exactly that line BY INDEX in the generated block and
    # rejoining with the block's own newline convention (no whole-block
    # substring replace)
    d_rows = [l for l in sb.splitlines() if l.startswith('| grow64 |') and l.endswith(('| CROSSES |', '| no |'))]
    assert len(d_rows) == 1, 'section (d) grow64 row not found'
    d_lines = sb.split('\n')
    d_idx = d_lines.index(d_rows[0])
    d_cells = d_rows[0].split('|')
    d_lines[d_idx] = '|'.join(d_cells[:2] + [' 9.9999 '] + d_cells[3:])
    d_mutblock = '\n'.join(d_lines)
    mutations = ((sb.replace(mut_ratio, '| 9.9999 |', 1), sc, 'section-(b) mutated rendered on/mi ratio cell'),
                 (d_mutblock, sc, 'section-(d) mutated rendered point GM cell'),
                 (sb.replace(mut_ratio, '| nan |', 1), sc, 'section-(b) rendered NaN cell'),
                 (sb.replace(mut_ratio, '| inf |', 1), sc, 'section-(b) rendered +Inf cell'),
                 (sb, sc.replace(',%d,' % sd['grow64']['peaks']['on'], ',%d,' % (sd['grow64']['peaks']['on'] + 1), 1),
                  'CSV mutated median peak-RSS cell'))
    # section (c) C2 time table: EVERY rendered numeric field (point GM, both
    # CI bounds, median pair ratio) must be checked — a wrong finite value in
    # ANY of the four columns, a rendered NaN, or an absent/empty cell must
    # each fail through validate_outputs
    t4 = sd['grow64']['time']
    crow = '| grow64 | %.4f | [%.4f, %.4f] | %.4f |' % (t4['gm'], t4['ci_low'], t4['ci_high'], t4['median'])
    def crmut(gm, lo, hi, med):
        s = crow.replace('%.4f' % t4['gm'], gm, 1)
        s = s.replace('%.4f' % t4['ci_low'], lo, 1)
        s = s.replace('%.4f' % t4['ci_high'], hi, 1)
        return s.replace('%.4f' % t4['median'], med, 1)
    mutations += (
        (sb.replace(crow, crmut('9.9999', '%.4f' % t4['ci_low'], '%.4f' % t4['ci_high'], '%.4f' % t4['median']), 1),
         sc, 'section-(c) wrong point GM'),
        (sb.replace(crow, crmut('%.4f' % t4['gm'], '9.9999', '%.4f' % t4['ci_high'], '%.4f' % t4['median']), 1),
         sc, 'section-(c) wrong CI low'),
        (sb.replace(crow, crmut('%.4f' % t4['gm'], '%.4f' % t4['ci_low'], '9.9999', '%.4f' % t4['median']), 1),
         sc, 'section-(c) wrong CI high'),
        (sb.replace(crow, crmut('%.4f' % t4['gm'], '%.4f' % t4['ci_low'], '%.4f' % t4['ci_high'], '9.9999'), 1),
         sc, 'section-(c) wrong median pair ratio'),
        (sb.replace(crow, crmut('nan', '%.4f' % t4['ci_low'], '%.4f' % t4['ci_high'], '%.4f' % t4['median']), 1),
         sc, 'section-(c) rendered NaN GM'),
        (sb.replace(crow, crmut('inf', '%.4f' % t4['ci_low'], '%.4f' % t4['ci_high'], '%.4f' % t4['median']), 1),
         sc, 'section-(c) rendered +Inf GM'),
        (sb.replace(crow, crmut('', '%.4f' % t4['ci_low'], '%.4f' % t4['ci_high'], '%.4f' % t4['median']), 1),
         sc, 'section-(c) missing/empty GM cell'))
    # section (a) oracle table: a wrong expected value, a wrong/NaN/empty
    # observed cell, or a wrong All-match label must each fail
    ta = _tables(sb)
    haa = _hdr(ta, '(a)')
    arow = next(r for r in ta[haa] if r[0] == 'grow64')
    aline = '| ' + ' | '.join(arow) + ' |'
    def ormut(exp_b, exp_on, obs_b, obs_b2, obs_on, lab):
        return '| grow64 | %s | %s | %s | %s | %s | %s |' % (exp_b, exp_on, obs_b, obs_b2, obs_on, lab)
    mutations += (
        (sb.replace(aline, ormut('1', arow[2], arow[3], arow[4], arow[5], arow[6]), 1),
         sc, 'section-(a) wrong oracle expected b'),
        (sb.replace(aline, ormut('nan', arow[2], arow[3], arow[4], arow[5], arow[6]), 1),
         sc, 'section-(a) NaN oracle expected b'),
        (sb.replace(aline, ormut(arow[1], arow[2], '9.9999', arow[4], arow[5], arow[6]), 1),
         sc, 'section-(a) wrong oracle observed b'),
        (sb.replace(aline, ormut(arow[1], arow[2], 'nan', arow[4], arow[5], arow[6]), 1),
         sc, 'section-(a) NaN oracle observed b'),
        (sb.replace(aline, ormut('', arow[2], arow[3], arow[4], arow[5], arow[6]), 1),
         sc, 'section-(a) missing/empty oracle expected b'),
        (sb.replace(aline, ormut(arow[1], arow[2], arow[3], arow[4], arow[5], 'NO'), 1),
         sc, 'section-(a) wrong oracle all-match label'))
    # CSV oracle cell: a wrong seg_oracle_match value must fail too
    sc_lines = sc.split('\n')
    grow_csv = next(l for l in sc_lines if ',grow64,' in l and l.endswith(',MATCH'))
    mutations += ((sb, sc.replace(grow_csv, grow_csv[:-len('MATCH')] + 'MISMATCH', 1),
                   'CSV mutated seg_oracle_match cell'),)
    # mutation checks: output changed, exactly ONE line differs, and the
    # changed line lies in the section named by the mutation label (section
    # bounds determined by the generated `### (a)`-style headings); a CSV
    # mutation must leave the generated block untouched and differ in exactly
    # one CSV line, and its label must name the CSV
    def line_sec(lines, idx):
        cur = None
        for i, l in enumerate(lines):
            if l.startswith('### '):
                if i > idx:
                    break
                cur = l[4:].split(')')[0] + ')'
        return cur
    def run_mutation(mb, mc, want):
        assert (mb, mc) != (sb, sc), 'mutation did not land: ' + want
        assert (mb != sb) != (mc != sc), 'exactly one output differs: ' + want
        if mc != sc:
            assert 'CSV' in want, 'CSV mutation label must name CSV: ' + want
            assert mb == sb, 'generated block unchanged for CSV mutation: ' + want
            cl, ml = sc.splitlines(), mc.splitlines()
            assert len(cl) == len(ml), want
            diff = [i for i in range(len(cl)) if cl[i] != ml[i]]
            assert len(diff) == 1, 'exactly one CSV line differs: ' + want
        else:
            assert 'section-(' in want, 'block mutation label must name its section: ' + want
            bl, ml = sb.splitlines(), mb.splitlines()
            assert len(bl) == len(ml), want
            diff = [i for i in range(len(bl)) if bl[i] != ml[i]]
            assert len(diff) == 1, 'exactly one line differs: ' + want
            sec = line_sec(bl, diff[0])
            assert 'section-' + sec in want, 'label %r must name section %s' % (want, sec)
        try:
            validate_outputs(mb, mc, sd)
            raise AssertionError('mutated output accepted: ' + want)
        except Invalid:
            pass
    for mb, mc, want in mutations:
        run_mutation(mb, mc, want)
    # nonfinite EXPECTED values (want side) must also be rejected, and a
    # missing rendered row must throw
    import copy
    for field, badval, want in (('gm', float('nan'), 'expected NaN accepted'),
                                ('ci_high', float('inf'), 'expected +Inf accepted')):
        bad = copy.deepcopy(sd)
        bad['grow64']['time'][field] = badval
        try:
            validate_outputs(sb, sc, bad); raise AssertionError(want)
        except Invalid:
            pass
    tb = _tables(sb)
    try:
        _cell(tb, _hdr(tb, '(c)'), 'no-such-scenario', 4)
        raise AssertionError('missing rendered row accepted')
    except Invalid:
        pass
    with tempfile.TemporaryDirectory() as td:
        with tarfile.open(ARCH, 'r:gz') as src:
            items = [(m.name, src.extractfile(m).read()) for m in src.getmembers()]
        mf = json.loads(MAN.read_text(encoding='utf-8'))
        for case, omit, corrupt in (('member', None, items[0][0]), ('missing', items[0][0], None)):
            q = pathlib.Path(td) / (case + '.tar.gz')
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode='w') as t:
                for name, data in items:
                    if name == omit:
                        continue
                    if name == corrupt:
                        data += b'corrupt'
                    info = tarfile.TarInfo(name); info.size = len(data); info.mtime = 0
                    t.addfile(info, io.BytesIO(data))
            q.write_bytes(gzip.compress(buf.getvalue(), mtime=0))
            mm = dict(mf); mm['_archive_sha256'] = hashlib.sha256(q.read_bytes()).hexdigest()
            mp = pathlib.Path(td) / (case + '.json'); mp.write_text(json.dumps(mm))
            try:
                verify_archive(q, mp); raise AssertionError(case + ' tamper accepted')
            except Invalid as e:
                want = 'member sha256 mismatch' if case == 'member' else 'member inventory mismatch'
                assert want in str(e), str(e)
        unsafe = pathlib.Path(td) / 'unsafe.tar.gz'
        with tarfile.open(unsafe, 'w:gz') as t:
            info = tarfile.TarInfo('../escape'); info.size = 1
            t.addfile(info, io.BytesIO(b'x'))
        try:
            with tarfile.open(unsafe) as t: safe_members(t)
            raise AssertionError('unsafe path accepted')
        except Invalid:
            pass
    print('P594 digest selftest OK')
    return 0


def main():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--print', action='store_true')
    g.add_argument('--write', action='store_true')
    g.add_argument('--check', action='store_true')
    g.add_argument('--selftest', action='store_true')
    a = p.parse_args()
    try:
        if a.selftest:
            return selftest()
        if a.check:
            check(); print('P594 digest check OK')
        elif a.write:
            update(write=True); print('P594 report and CSV generated')
        elif a.print:
            print(update()[0], end='')
        return 0
    except Exception as e:
        print('P594 digest: ' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
