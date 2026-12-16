#!/usr/bin/env python3
"""P593 measurement-only evidence digest (stdlib only; run `python -B -I`).

Reads ONLY the committed repository archive
`docs/perf/p593/results/p593-standing-49698557636-49698603825.tar.gz` and its
manifest; derives every generated table from the archived raw records using the
P583 slot reducer semantics (docs/perf/p583/p583_slot_tools.py): per block two
`sefer` and two comparator runs; per-round ratio = mean(sefer ns_per_op) /
mean(comparator ns_per_op); geometric mean over the 7 round ratios with a 95%
Student-t interval on the log ratios (df=6, tcrit=2.447); RSS medians per arm
with the dual memory rule (ratio > 1.10 AND signed delta > 64 MiB). The
historical `ns_per_op_raw` value is never a decision input.

The two P593 runs are independent CI jobs on DIFFERENT hosts (AMD EPYC 9V74 vs
Intel Xeon 6973P-C); nothing in this digest pools them or interprets cross-host
differences causally.
"""
import argparse, hashlib, io, json, math, pathlib, re, statistics, sys, tarfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
RES = ROOT / 'docs/perf/p593/results'
ARCH, MAN = RES / 'p593-standing-49698557636-49698603825.tar.gz', RES / 'manifest.sha256.json'
REPORT = ROOT / 'docs/perf/P593_STANDING_COMPACT_RESULTS.md'
CSV = ROOT / 'docs/perf/P593_STANDING_COMPACT_RESULTS_summary.csv'
SCENARIOS = ('grow64', 'grow1k', 'growmix', 'regrow', 'large', 'wild', 'phase')
COMPS = ('mi', 'sys')
ARMS = {'mi': ('sefer', 'mi', 'mi', 'sefer'), 'sys': ('sefer', 'sys', 'sys', 'sefer')}
TCRIT_DF6, MIB, RATIO_MAX, DELTA_MAX = 2.447, 1024 * 1024, 1.10, 64 * 1024 * 1024
RUNS = {
    '49698557636': {'commit': 'b3645915ed968ad66a5a8de3056d04c8b2ef9ca4',
                    'tree': 'fe07e920dbbba7778d477847dae0f6683d93c11b',
                    'features': 'production', 'cpu': 'AMD EPYC 9V74 80-Core Processor',
                    'cargo_lock': 'd597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4'},
    '49698603825': {'commit': 'fef16b0c51eb57af52de6bb50f04d351f4f98329',
                    'tree': '2bc05c07a1b6d029088570c707378dadf61550dc',
                    'features': 'production+compact-segment-prefix', 'cpu': 'Intel(R) Xeon(R) 6973P-C',
                    'cargo_lock': 'd597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4'},
}
# PR 566 body citation to audit (verbatim numbers from the merged PR text).
PR566_STANDING_CLAIM = ('PR 566 body: "a standing run on another host (Intel Xeon 6973P-C) gave the same memory numbers" '
                        'as the P595 compact deltas grow64 +75.9 / growmix +64.5 / regrow +34.3 MiB')
WINPATH = re.compile(rb'(?<![A-Za-z0-9])[A-Za-z]:[/\\][A-Za-z]')


class Invalid(ValueError):
    def __init__(self, reason):
        super().__init__('Invalid: ' + reason)


def _pairs_no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise Invalid('duplicate JSON key: ' + k)
        d[k] = v
    return d


def strict_json(data):
    """Fail-closed JSON parse: rejects duplicate keys (at any depth), the
    NaN/Infinity/-Infinity literals, and any number that overflows to a
    nonfinite float."""
    try:
        v = json.loads(data, object_pairs_hook=_pairs_no_dupes,
                       parse_constant=lambda c: (_ for _ in ()).throw(
                           Invalid('nonfinite JSON constant: ' + c)))
    except Invalid:
        raise
    except (ValueError, UnicodeDecodeError) as e:
        raise Invalid('unreadable JSON: ' + str(e))

    def scan(x):
        if isinstance(x, float) and not math.isfinite(x):
            raise Invalid('nonfinite JSON number')
        if isinstance(x, dict):
            for y in x.values(): scan(y)
        elif isinstance(x, list):
            for y in x: scan(y)
    scan(v)
    return v


def lf(b): return b.replace(b'\r\n', b'\n')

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
        if 'stderr' in m.name or m.name.endswith('/g1_wild_judge'):
            raise Invalid('forbidden archive member: ' + m.name)
        names.add(m.name)
    return names


def verify_archive(archive=ARCH, manifest=MAN):
    archive, manifest = pathlib.Path(archive), pathlib.Path(manifest)
    if not archive.is_file():
        raise Invalid('missing archive')
    try:
        mf = strict_json(manifest.read_text(encoding='utf-8'))
    except (OSError, Invalid):
        raise Invalid('unreadable manifest')
    h = hashlib.sha256()
    with archive.open('rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    if h.hexdigest() != mf.get('_archive_sha256'):
        raise Invalid('archive sha256 mismatch')
    contents = {}
    with tarfile.open(archive, 'r:gz') as tf:
        names = safe_members(tf)
        want = set(mf['members'])
        if names != want:
            raise Invalid('member inventory mismatch: ' + sorted(names ^ want)[0])
        for run, idc in RUNS.items():
            for key, member in (('commit', run + '/commit.txt'), ('tree', run + '/tree.txt')):
                got = tf.extractfile(member).read().decode('ascii').strip()
                if got != idc[key]:
                    raise Invalid('slot %s mismatch in %s' % (key, member))
            lock = tf.extractfile(run + '/cargo-lock.sha256').read().decode('ascii').split()[0]
            if lock != idc['cargo_lock']:
                raise Invalid('cargo-lock sha256 mismatch: ' + run)
            passport = tf.extractfile(run + '/passport.txt').read().decode('utf-8')
            vals = dict(line.split('=', 1) for line in passport.splitlines() if '=' in line)
            if vals.get('tree_clean') != 'true' or vals.get('seed') != '1' or vals.get('scale') != '1':
                raise Invalid('passport protocol mismatch: ' + run)
            if vals.get('features') != idc['features']:
                raise Invalid('passport features mismatch: ' + run)
            cpu = tf.extractfile(run + '/lscpu.txt').read().decode('utf-8', 'replace')
            if idc['cpu'].split()[0] not in cpu:
                raise Invalid('lscpu CPU mismatch: ' + run)
        for name in sorted(names):
            data = tf.extractfile(name).read()
            if hashlib.sha256(data).hexdigest() != mf['members'][name]['member_sha256']:
                raise Invalid('member sha256 mismatch: ' + name)
            if WINPATH.search(data) or b'/home/runner/work/' in data:
                raise Invalid('machine path in archive member: ' + name)
            contents[name] = data
    for run in RUNS:
        if len([n for n in names if n.startswith(run + '/raw-')]) != 392:
            raise Invalid('raw member count mismatch: ' + run)
    return contents


# --------------------------------------------------------------- reduction
def load_records(contents, run):
    """P583 order/journal/raw validation; returns ordered clean records."""
    d = run + '/'
    order = contents[d + 'order.txt'].decode('utf-8').splitlines()
    journal = contents[d + 'journal.jsonl'].decode('utf-8').splitlines()
    if len(order) != len(journal) == 392:
        raise Invalid('expected 392 order rows and journal records: ' + run)
    rows = []
    for i, line in enumerate(journal):
        fields = order[i].split('\t')
        scenario = SCENARIOS[i // 56]
        rd, block_index, pos = (i % 56) // 8, (i % 8) // 4, (i % 4) + 1
        comp = (('mi', 'sys') if rd % 2 == 0 else ('sys', 'mi'))[block_index]
        arm = ARMS[comp][pos - 1]
        if fields != [comp, str(rd), str(pos), arm]:
            raise Invalid('expected block order at %s round %d: %s position %d %s' % (scenario, rd, comp, pos, arm))
        r = strict_json(line)
        if not isinstance(r, dict) or r.get('scenario') != scenario or r.get('arm') != arm:
            raise Invalid('arm/scenario mismatch at record %d' % (i + 1))
        if r.get('round') != rd or r.get('block') != comp or r.get('position') != pos:
            raise Invalid('journal order mismatch at record %d' % (i + 1))
        if r.get('seed') != 1 or r.get('scale') != 1:
            raise Invalid('seed/scale mismatch: ' + run)
        if type(r.get('ops')) is not int or r['ops'] <= 0:
            raise Invalid('invalid ops at record %d: %s' % (i + 1, run))
        ns = r.get('ns_per_op')
        if type(ns) not in (int, float) or not math.isfinite(ns) or ns <= 0:
            raise Invalid('invalid ns_per_op at record %d: %s' % (i + 1, run))
        if type(r.get('peak_rss')) is not int or r['peak_rss'] <= 0:
            raise Invalid('peak_rss must be positive integer at record %d: %s' % (i + 1, run))
        if type(r.get('smaps_errors')) is not int or r['smaps_errors'] != 0:
            raise Invalid('smaps_errors must be zero at record %d: %s' % (i + 1, run))
        cp = r.get('compact_prefix')
        want_cp = (('compact-on', True, True, 8192) if 'compact-segment-prefix' in RUNS[run]['features']
                   else ('compact-off', False, False, 270336))
        if not isinstance(cp, dict) or (cp.get('binary_mode'), cp.get('feature_enabled'),
                                        cp.get('effective_compact'), cp.get('payload_start_bytes'),
                                        cp.get('expected_payload_start_bytes')) != want_cp + (want_cp[3],):
            raise Invalid('compact activation mismatch at record %d: %s' % (i + 1, run))
        rawname = d + 'raw-%s-r%d-%s-%d.json' % (scenario, rd, comp, pos)
        raw = strict_json(contents[rawname].decode('utf-8'))
        if not isinstance(raw, dict) or r != dict(raw, round=rd, block=comp, position=pos):
            raise Invalid('journal/raw mismatch at record %d' % (i + 1))
        rows.append(r)
    for scenario in SCENARIOS:
        sr = [x for x in rows if x['scenario'] == scenario]
        if len({x['ops'] for x in sr}) != 1 or len({x['checksum'] for x in sr}) != 1:
            raise Invalid('ops/checksum disagreement across scenario: ' + scenario)
    return rows


def round_stats(a, b):
    """a/b: per-round mean(a)/mean(b), GM of 7, 95% t interval on log ratios (df=6)."""
    ratios = [sum(a[i]) / len(a[i]) / (sum(b[i]) / len(b[i])) for i in range(7)]
    logs = [math.log(x) for x in ratios]
    m = statistics.mean(logs)
    half = TCRIT_DF6 * statistics.stdev(logs) / math.sqrt(7)
    return {'ratios': ratios, 'gm': math.exp(m),
            'ci_low': math.exp(m - half), 'ci_high': math.exp(m + half),
            'median': statistics.median(ratios)}


def memory(a, b):
    """Dual rule on medians; even counts use the doubled-median exact form."""
    def med(xs):
        s = sorted(xs); n = len(s)
        return (s[n // 2], 1) if n % 2 else (s[n // 2 - 1] + s[n // 2], 2)
    an, ad, bn, bd = *med(a), *med(b)
    ratio = an * bd > 11 * bn * ad / 10
    delta = an * bd - bn * ad > DELTA_MAX * ad * bd
    return {'a': an / ad, 'b': bn / bd, 'ratio': an * bd / (bn * ad),
            'delta_bytes': (an * bd - bn * ad) / (ad * bd), 'breach': ratio and delta}


def reduce_run(rows):
    out = {}
    for scenario in SCENARIOS:
        sr = [r for r in rows if r['scenario'] == scenario]
        cell = {'scenario': scenario}
        for comp in COMPS:
            a = [x for x in sr if x['arm'] == 'sefer' and x['block'] == comp]
            b = [x for x in sr if x['arm'] == comp]
            if len(a) != len(b) == 14:
                raise Invalid('arm cardinality: %s %s' % (scenario, comp))
            av = [[x['ns_per_op'] for x in a if x['round'] == rd] for rd in range(7)]
            bv = [[x['ns_per_op'] for x in b if x['round'] == rd] for rd in range(7)]
            st = round_stats(av, bv)
            st['parity'] = st['ci_high'] <= 1.10
            mem = memory([x['peak_rss'] for x in a], [x['peak_rss'] for x in b])
            cell[comp] = {'time': st, 'rss': mem}
        out[scenario] = cell
    return out


def collect():
    contents = verify_archive()
    results = {run: reduce_run(load_records(contents, run)) for run in RUNS}
    return results


# ------------------------------------------------------------ PR566 audit
def pr566_audit(results):
    """Compare the PR 566 'same memory numbers' standing-run citation against
    the recomputed compact-run (49698603825, Intel Xeon 6973P-C) sefer-vs-mi
    signed deltas; PR 566 cites the P595 compact deltas +75.9/+64.5/+34.3 MiB."""
    claimed = {'grow64': +75.9, 'growmix': +64.5, 'regrow': +34.3}
    rows = []
    for s in ('grow64', 'growmix', 'regrow'):
        recomputed = results['49698603825'][s]['mi']['rss']['delta_bytes'] / MIB
        rows.append({'scenario': s, 'claimed': claimed[s], 'recomputed': recomputed,
                     'match': abs(recomputed - claimed[s]) <= 0.05})
    return rows


# ------------------------------------------------------------- generated
START, END = '<!-- P593-GENERATED-START -->', '<!-- P593-GENERATED-END -->'


def generated(results, audit):
    lines = [START, '',
             '### (a) Per-run, per-comparator corrected time, sefer over comparator (P583 semantics)', '',
             'Per-round ratio = mean(sefer `ns_per_op`) / mean(comparator `ns_per_op`) within the four-record ABBA block; geometric mean over the seven round ratios; 95% Student-t interval on the log ratios (df=6, tcrit=2.447). Historical `ns_per_op_raw` is never used. Parity predeclared as CI upper bound <= 1.10.', '',
             '| Run (features) | Scenario | Comparator | Point GM [95% CI] | Time verdict |',
             '|---|---|---|---|---|']
    for run, idc in RUNS.items():
        for s in SCENARIOS:
            for comp in COMPS:
                t = results[run][s][comp]['time']
                lines.append('| %s (%s) | %s | %s | %.4f [%.4f, %.4f] | %s |' % (
                    run, idc['features'], s, comp, t['gm'], t['ci_low'], t['ci_high'],
                    'parity' if t['parity'] else 'SLOWER'))
    lines += ['', '### (b) Peak RSS medians and dual rule (ratio > 1.10 AND signed delta > 64 MiB)', '',
              'Medians over the 14 per-arm records of each run; every ratio is numerator/denominator arm medians and every delta is signed numerator minus denominator, in MiB with both numerator and denominator stated.', '',
              '| Run (features) | Scenario | Comparator | sefer median RSS / comparator median RSS (bytes) | RSS ratio | Signed delta (MiB) | Memory verdict |',
              '|---|---|---|---|---:|---:|---|']
    for run, idc in RUNS.items():
        for s in SCENARIOS:
            for comp in COMPS:
                m = results[run][s][comp]['rss']
                lines.append('| %s (%s) | %s | %s | %.0f / %.0f | %.4f | %+.1f | %s |' % (
                    run, idc['features'], s, comp, m['a'], m['b'], m['ratio'],
                    m['delta_bytes'] / MIB, 'BREACH' if m['breach'] else 'no breach'))
    lines += ['', '### (c) PR 566 citation audit against the recomputed raw data', '',
              PR566_STANDING_CLAIM + '.', '',
              'PR 566 cites the P595 compact deltas as "the same memory numbers"; the recomputed standing compact-run deltas are:', '',
              '| Scenario | PR 566 cited delta (MiB) | Recomputed 49698603825 sefer/mi delta (MiB) | Match (±0.05 MiB) |',
              '|---|---:|---:|---|']
    for r in audit:
        lines.append('| %s | %+.1f | %+.1f | %s |' % (
            r['scenario'], r['claimed'], r['recomputed'], 'MATCH' if r['match'] else 'DISCREPANCY'))
    lines += ['', 'Identity: run 49698557636 slot commit %s tree %s Cargo.lock %s, host CPU %s; run 49698603825 slot commit %s tree %s Cargo.lock %s, host CPU %s. Both passports: tree_clean=true, seed=1, scale=1.' % (
        RUNS['49698557636']['commit'], RUNS['49698557636']['tree'], RUNS['49698557636']['cargo_lock'],
        RUNS['49698557636']['cpu'], RUNS['49698603825']['commit'], RUNS['49698603825']['tree'],
        RUNS['49698603825']['cargo_lock'], RUNS['49698603825']['cpu']), END]
    csv = ['run_id,slot_commit,slot_tree,cargo_lock_sha256,host_cpu,features,scenario,comparator,'
           'paired_gm,ci95_low,ci95_high,time_verdict,'
           'sefer_median_rss_bytes,comparator_median_rss_bytes,rss_ratio,signed_delta_mib,memory_verdict']
    for run, idc in RUNS.items():
        for s in SCENARIOS:
            for comp in COMPS:
                t, m = results[run][s][comp]['time'], results[run][s][comp]['rss']
                csv.append('%s,%s,%s,%s,%s,%s,%s,%s,%.12g,%.12g,%.12g,%s,%.0f,%.0f,%.12g,%.12g,%s' % (
                    run, idc['commit'], idc['tree'], idc['cargo_lock'], idc['cpu'], idc['features'], s, comp,
                    t['gm'], t['ci_low'], t['ci_high'], 'PARITY' if t['parity'] else 'SLOWER',
                    m['a'], m['b'], m['ratio'], m['delta_bytes'] / MIB,
                    'BREACH' if m['breach'] else 'NO BREACH'))
    return '\n'.join(lines) + '\n', '\n'.join(csv) + '\n'


def block_of(text):
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise Invalid('generated block markers missing, duplicated or misordered')
    return text[text.index(START):text.index(END) + len(END)]


TOL4, TOL1, TOLE = 5e-5, 0.05 + 1e-6, 1e-9  # rendered-table arithmetic tolerances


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


def _row3(tables, header, run, s, comp, ncols):
    name = '%s (%s)' % (run, RUNS[run]['features'])
    for r in tables[header]:
        if r[0] == name and r[1] == s and r[2] == comp and len(r) == ncols:
            return r
    raise Invalid('missing rendered row %s/%s/%s in %s' % (run, s, comp, header[:40]))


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


def validate_outputs(block, csv, results):
    """Arithmetic invariant assertions on the RENDERED rows/tables and CSV:
    printed ratios must equal the displayed numerator/denominator medians,
    deltas the signed median difference, breach/parity labels the dual rule or
    the CI upper <= 1.10 threshold, and the CSV the same recomputation."""
    t = _tables(block)
    ha, hb, hc = _hdr(t, '(a)'), _hdr(t, '(b)'), _hdr(t, '(c)')
    for run in RUNS:
        for s in SCENARIOS:
            for comp in COMPS:
                st, m = results[run][s][comp]['time'], results[run][s][comp]['rss']
                r = _row3(t, ha, run, s, comp, 5)
                gm = _num(r[3].split(' [')[0], 'GM ' + s)
                lo, hi = r[3][r[3].index('[') + 1:r[3].rindex(']')].split(', ')
                _near(gm, st['gm'], TOL4, 'GM ' + s)
                _near(_num(lo, 'CI low ' + s), st['ci_low'], TOL4, 'CI low ' + s)
                _near(_num(hi, 'CI high ' + s), st['ci_high'], TOL4, 'CI high ' + s)
                if not (st['ci_low'] < st['gm'] < st['ci_high']):
                    raise Invalid('CI ordering %s %s %s' % (run, s, comp))
                if st['parity'] != (st['ci_high'] <= 1.10):
                    raise Invalid('parity threshold mismatch %s %s %s' % (run, s, comp))
                if r[4] != ('parity' if st['parity'] else 'SLOWER'):
                    raise Invalid('time verdict cell %s %s %s' % (run, s, comp))
                r = _row3(t, hb, run, s, comp, 7)
                a, b = r[3].split(' / ')
                _near(_num(a, 'sefer bytes ' + s), m['a'], 0.5, 'sefer bytes ' + s)
                _near(_num(b, 'comp bytes ' + s), m['b'], 0.5, 'comp bytes ' + s)
                _near(_num(r[4], 'rss ratio ' + s), m['a'] / m['b'], TOL4, 'rss ratio ' + s)
                _near(_num(r[5], 'delta ' + s), m['delta_bytes'] / MIB, TOL1, 'delta ' + s)
                if m['breach'] != (m['ratio'] > RATIO_MAX and m['delta_bytes'] > DELTA_MAX):
                    raise Invalid('dual-rule label mismatch %s %s %s' % (run, s, comp))
                if r[6] != ('BREACH' if m['breach'] else 'no breach'):
                    raise Invalid('memory verdict cell %s %s %s' % (run, s, comp))
    want = {r['scenario']: r for r in pr566_audit(results)}
    got = {}
    for r in t[hc]:
        if len(r) == 4 and r[0] in want:
            got[r[0]] = r
    if len(got) != len(want):
        raise Invalid('audit row coverage %d of %d' % (len(got), len(want)))
    for s, e in want.items():
        r = got[s]
        if (r[1], r[2], r[3]) != ('%+.1f' % e['claimed'], '%+.1f' % e['recomputed'], 'MATCH' if e['match'] else 'DISCREPANCY'):
            raise Invalid('audit row mismatch ' + s)
    rows = [l.split(',') for l in csv.strip('\n').splitlines()[1:]]
    if len(rows) != len(RUNS) * len(SCENARIOS) * len(COMPS):
        raise Invalid('csv row count')
    for r in rows:
        if len(r) != 17:
            raise Invalid('csv column count')
        run, s, comp = r[0], r[6], r[7]
        st, m = results[run][s][comp]['time'], results[run][s][comp]['rss']
        for idx, key in ((8, 'gm'), (9, 'ci_low'), (10, 'ci_high')):
            _near(_num(r[idx], 'csv ' + key + ' ' + s), st[key], TOLE * max(1.0, abs(st[key])), 'csv ' + key + ' ' + s)
        if r[11] != ('PARITY' if st['parity'] else 'SLOWER'):
            raise Invalid('csv time verdict ' + s)
        for idx, key in ((12, 'a'), (13, 'b')):
            _near(_num(r[idx], 'csv bytes ' + s), m[key], 0.5, 'csv bytes ' + s)
        _near(_num(r[14], 'csv ratio ' + s), m['a'] / m['b'], TOLE, 'csv ratio ' + s)
        _near(_num(r[15], 'csv delta ' + s), m['delta_bytes'] / MIB, TOLE * max(1.0, abs(m['delta_bytes']) / MIB), 'csv delta ' + s)
        if r[16] != ('BREACH' if m['breach'] else 'NO BREACH'):
            raise Invalid('csv memory verdict ' + s)


def update(write=False):
    results = collect()
    block, csv = generated(results, pr566_audit(results))
    validate_outputs(block, csv, results)  # arithmetic invariants BEFORE return/write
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


# --------------------------------------------------------------- selftest
def selftest():
    # dual rule exact boundaries
    assert not memory([1100 * MIB, 1100 * MIB], [1000 * MIB])['breach'], 'ratio exactly 1.10 must not breach'
    assert memory([1100 * MIB, 1100 * MIB + 1], [1000 * MIB])['breach'], 'just above 1.10 must breach'
    assert not memory([164 * MIB, 164 * MIB], [100 * MIB, 100 * MIB])['breach'], 'delta exactly 64 MiB must not breach'
    assert memory([164 * MIB, 164 * MIB + 1], [100 * MIB, 100 * MIB])['breach'], 'just above 64 MiB must breach'
    # round statistics on a synthetic deck
    a = [[10.0 + rd] * 2 for rd in range(7)]
    b = [[10.0] * 2 for _ in range(7)]
    st = round_stats(a, b)
    assert abs(st['gm'] - math.exp(statistics.mean(math.log(1 + rd / 10) for rd in range(7)))) < 1e-12
    assert st['ci_low'] < st['gm'] < st['ci_high']
    b2 = [[(10.0 + rd) / 2] * 2 for rd in range(7)]
    assert abs(round_stats(a, b2)['gm'] - 2.0) < 1e-9
    for bad in ('x', START + END + START + END, END + START):
        try:
            block_of(bad); raise AssertionError('bad markers accepted')
        except Invalid:
            pass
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
    # tampered archives are rejected
    import gzip, io, tempfile
    # rendered-output arithmetic validation: real data, then synthetic known
    # values, then one mutated rendered cell (block) and one mutated CSV cell
    results = collect()
    block, csv = generated(results, pr566_audit(results))
    validate_outputs(block, csv, results)
    def synth_results():
        out = {}
        for run in RUNS:
            out[run] = {}
            for i, s in enumerate(SCENARIOS):
                out[run][s] = {}
                for comp in COMPS:
                    sefer = (1300 + i) * MIB
                    other = (1175 + i) * MIB if comp == 'mi' else (900 + i) * MIB
                    a = [[sefer / 1e3 + rd] * 2 for rd in range(7)]
                    b = [[other / 1e3 + rd] * 2 for rd in range(7)]
                    st = round_stats(a, b)
                    st['parity'] = st['ci_high'] <= 1.10
                    out[run][s][comp] = {'time': st, 'rss': memory([sefer] * 14, [other] * 14)}
        return out
    sr = synth_results()
    sb, sc = generated(sr, pr566_audit(sr))
    validate_outputs(sb, sc, sr)
    mut_cell = '| %.4f [%.4f, %.4f] |' % (sr['49698557636']['grow64']['mi']['time']['gm'],
                                          sr['49698557636']['grow64']['mi']['time']['ci_low'],
                                          sr['49698557636']['grow64']['mi']['time']['ci_high'])
    mutations = ((sb.replace(mut_cell, '| 9.9999 [9.9999, 9.9999] |', 1), sc, 'section-(a) mutated rendered GM cell'),
                 # a rendered TARGET output cell removed/emptied (not a whole
                 # missing row): the validator must still reject it via _num
                 (sb.replace(mut_cell, '|  |', 1), sc, 'section-(a) missing/empty rendered numeric cell'),
                 (sb.replace(mut_cell, '| nan [nan, nan] |', 1), sc, 'section-(a) rendered NaN cell'),
                 (sb.replace(mut_cell, '| inf [inf, inf] |', 1), sc, 'section-(a) rendered +Inf cell'),
                 (sb, sc.replace(',%d,' % sr['49698557636']['grow64']['mi']['rss']['a'],
                                 ',%d,' % (sr['49698557636']['grow64']['mi']['rss']['a'] + 1), 1),
                  'CSV mutated sefer median RSS bytes cell'))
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
            validate_outputs(mb, mc, sr)
            raise AssertionError('mutated output accepted: ' + want)
        except Invalid:
            pass
    for mb, mc, want in mutations:
        run_mutation(mb, mc, want)
    # nonfinite EXPECTED values (want side) must also be rejected, and a
    # missing rendered row must throw
    import copy
    for field, badval, want in (('gm', float('nan'), 'expected NaN accepted'),
                                ('ci_low', float('inf'), 'expected +Inf accepted')):
        bad = copy.deepcopy(sr)
        bad['49698557636']['grow64']['mi']['time'][field] = badval
        try:
            validate_outputs(sb, sc, bad); raise AssertionError(want)
        except Invalid:
            pass
    tb = _tables(sb)
    try:
        _row3(tb, _hdr(tb, '(a)'), '49698557636', 'no-such-scenario', 'mi', 5)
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
            q.write_bytes(__import__('gzip').compress(buf.getvalue(), mtime=0))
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
    # strict_json rejects duplicate keys and every nonfinite constant
    strict_json(b'{"a": 1}')
    strict_json('{"a": [1, {"b": null, "c": true}]}')
    for bad in (b'{"a": 1, "a": 2}', b'{"a": {"b": 1, "b": 2}}',
                b'{"a": NaN}', b'{"a": Infinity}', b'{"a": -Infinity}',
                b'{"a": 1e999}', 'not json'):
        try:
            strict_json(bad); raise AssertionError('strict_json accepted: ' + repr(bad))
        except Invalid:
            pass
    # record-level and cross-record validation rejects bad data
    c = verify_archive()
    pfx = '49698557636/'
    jkey = pfx + 'journal.jsonl'
    base = [json.loads(x) for x in c[jkey].decode().splitlines()]

    def load_bad(mut, want):
        rr = [dict(x) for x in base]
        mut(rr)
        bad = dict(c)
        bad[jkey] = ('\n'.join(json.dumps(x) for x in rr)).encode()
        for i, x in enumerate(rr):
            rd, bi, pos = (i % 56) // 8, (i % 8) // 4, (i % 4) + 1
            comp = (('mi', 'sys') if rd % 2 == 0 else ('sys', 'mi'))[bi]
            bad[pfx + 'raw-%s-r%d-%s-%d.json' % (x['scenario'], rd, comp, pos)] = json.dumps(x).encode()
        try:
            load_records(bad, '49698557636')
            raise AssertionError('bad record accepted: ' + want)
        except Invalid as e:
            assert want in str(e), str(e)
    load_bad(lambda rr: rr[0].update(ops=0), 'invalid ops')
    load_bad(lambda rr: rr[0].update(ns_per_op=0.0), 'invalid ns_per_op')
    load_bad(lambda rr: rr[0].update(ns_per_op=float('nan')), 'nonfinite JSON constant')
    load_bad(lambda rr: rr[0].update(ns_per_op=float('inf')), 'nonfinite JSON constant')
    load_bad(lambda rr: rr[0].update(peak_rss=0), 'peak_rss must be positive integer')
    load_bad(lambda rr: rr[0].update(smaps_errors=1), 'smaps_errors must be zero')
    load_bad(lambda rr: rr[56].update(ops=rr[0]['ops'] + 1), 'ops/checksum disagreement')
    load_bad(lambda rr: rr[56].update(checksum=rr[0]['checksum'] + 1), 'ops/checksum disagreement')
    load_bad(lambda rr: rr[0].update(compact_prefix=dict(rr[0]['compact_prefix'], binary_mode='compact-on')),
             'compact activation mismatch')
    load_bad(lambda rr: rr[0].update(compact_prefix=dict(rr[0]['compact_prefix'], feature_enabled=True)),
             'compact activation mismatch')
    print('P593 digest selftest OK')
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
            check(); print('P593 digest check OK')
        elif a.write:
            update(write=True); print('P593 report and CSV generated')
        elif a.print:
            print(update()[0], end='')
        return 0
    except Exception as e:
        print('P593 digest: ' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
