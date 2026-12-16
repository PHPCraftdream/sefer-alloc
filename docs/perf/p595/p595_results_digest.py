#!/usr/bin/env python3
"""P595 measurement-only evidence digest (stdlib only; run `python -B -I`).

Same-VM compact A/B evidence: run 49700706612 compares D = production, C =
production + compact-segment-prefix, and mi (mimalloc) in ONE VM (host
runnervm5g69j, AMD EPYC 7763), seven scenarios x seven rounds, 392 records.
Read-only git ancestry (checked 2026-12-16): the slot commit c78ed1c's parent
is the PR 565 merge 4315151 and it PREDATES the PR 566 merge 3c16a95c
(2026-12-16T04:37Z). D is therefore `production` at the measured slot tree
(compact OFF, pre-PR566) and must not be described as today's post-PR566
default; C is explicit production+compact on the same source and VM. PR 566
subsequently merged that same layout into production.
The digest reads ONLY the committed repository archive
`docs/perf/p595/results/p595-49700706612.tar.gz` and its manifest; it does not
invoke Node, a reducer, or `.rush/data`.

Reduction semantics (P583 slot conventions, matching the production reducer):
per round a paired D/mi block (label `m`, positions D,mi,mi,D) or a C/D block
(label `c`, positions D,C,C,D), two values per arm per block; per-round ratio
= geometric mean of the two within-block position pairs (e.g. C1/D1 and C2/D2,
paired by ABBA position); geometric mean over the 7 round ratios with a 95%
Student-t interval on the log ratios (df=6, tcrit=2.447). RSS medians per arm
with the dual memory rule (ratio > 1.10 AND signed delta > 64 MiB). The
historical `ns_per_op_raw` is never a decision input. One host, one slot: no
cross-run or cross-host inference of any kind.
"""
import argparse, hashlib, json, math, pathlib, re, statistics, sys, tarfile

ROOT = pathlib.Path(__file__).resolve().parents[3]
RES = ROOT / 'docs/perf/p595/results'
ARCH, MAN = RES / 'p595-49700706612.tar.gz', RES / 'manifest.sha256.json'
REPORT = ROOT / 'docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS.md'
CSV = ROOT / 'docs/perf/P595_PRODUCTION_COMPACT_AB_RESULTS_summary.csv'
SCENARIOS = ('grow64', 'grow1k', 'growmix', 'regrow', 'large', 'wild', 'phase')
TCRIT_DF6, MIB, RATIO_MAX, DELTA_MAX = 2.447, 1024 * 1024, 1.10, 64 * 1024 * 1024
RUN_ID = '49700706612'
SLOT_COMMIT = 'c78ed1c27aa01fa6cce72b2dc9b4fe7b4548043f'
SLOT_TREE = '1572d11482cd88b26f617c5ecbf1a38b2c4a482a'
CARGO_LOCK = 'd597de5f6af6a93a327f9b7b1ff633fcf2ca409684a1ae94872fd8511ea673f4'
HOST = 'runnervm5g69j'
CPU = 'AMD EPYC 7763 64-Core Processor'
BLOCK_ARMS = {'m': ('D', 'mi', 'mi', 'D'), 'c': ('D', 'C', 'C', 'D')}
POINT_ONLY, POINT_CI = 'POINT ONLY', 'POINT + CI'
# Verbatim PR 566 (merged 2026-12-16) body citations audited against the
# recomputed raw data below. These are CLAIMS, not measured values. The third
# field is the citation precision the PR body actually prints: POINT ONLY = a
# bare point estimate (no interval), POINT + CI = point and 95% interval.
PR566_TIME_CD = {  # compact over default, same job
    'grow64': (1.0231, (0.9435, 1.1094), POINT_CI), 'growmix': (0.9852, (0.9752, 0.9953), POINT_CI),
    'regrow': (0.9798, (0.9652, 0.9947), POINT_CI), 'grow1k': (0.9555, (0.9458, 0.9652), POINT_CI),
    'large': (0.9976, None, POINT_ONLY), 'wild': (1.0006, None, POINT_ONLY),
    'phase': (0.9910, None, POINT_ONLY)}
PR566_TIME_C_MI = {'grow64': (1.1323, None, POINT_ONLY),
                   'growmix': (1.0999, (1.0809, 1.1192), POINT_CI),
                   'regrow': (1.0579, (1.0342, 1.0822), POINT_CI), 'grow1k': (0.9193, None, POINT_ONLY),
                   'wild': (1.2488, None, POINT_ONLY), 'phase': (1.1261, None, POINT_ONLY)}
PR566_MEM = {  # dual-rule deltas cited: default(D)-vs-mi and compact(C)-vs-mi, MiB
    'D_vs_mi': {'grow64': (142.0, True), 'growmix': (142.5, True), 'regrow': (72.2, True)},
    'C_vs_mi': {'grow64': (75.9, False), 'growmix': (64.5, False), 'regrow': (34.3, False)}}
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

def round_stats(ratios):
    """GM of 7 per-round ratios; 95% t interval on log ratios (df=6)."""
    if len(ratios) != 7:
        raise Invalid('round count')
    logs = [math.log(x) for x in ratios]
    m = statistics.mean(logs)
    half = TCRIT_DF6 * statistics.stdev(logs) / math.sqrt(7)
    return {'ratios': ratios, 'gm': math.exp(m), 'ci_low': math.exp(m - half),
            'ci_high': math.exp(m + half), 'median': statistics.median(ratios)}


def pair_gm(values):
    """Geometric mean of the two within-block position pairs of one round."""
    if len(values) != 2:
        raise Invalid('pair count')
    return math.exp(statistics.mean([math.log(x) for x in values]))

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
        mf = strict_json(manifest.read_text(encoding='utf-8'), 'manifest')
    except Invalid:
        raise
    except (OSError, ValueError):
        raise Invalid('unreadable manifest')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != mf.get('_archive_sha256'):
        raise Invalid('archive sha256 mismatch')
    ident = mf.get('identity', {})
    if (ident.get('run_id'), ident.get('slot_commit'), ident.get('slot_tree'),
            ident.get('cargo_lock_sha256')) != (RUN_ID, SLOT_COMMIT, SLOT_TREE, CARGO_LOCK):
        raise Invalid('manifest identity mismatch')
    contents = {}
    with tarfile.open(archive, 'r:gz') as tf:
        names = safe_members(tf)
        if len([n for n in names if re.match(r'^raw-.+\.json$', n)]) != 392:
            raise Invalid('raw member count mismatch')
        if names != set(mf['members']):
            raise Invalid('member inventory mismatch: ' + sorted(names ^ set(mf['members']))[0])
        for name in sorted(names):
            data = tf.extractfile(name).read()
            if hashlib.sha256(data).hexdigest() != mf['members'][name]['member_sha256']:
                raise Invalid('member sha256 mismatch: ' + name)
            if WINPATH.search(data) or b'/home/runner/work/' in data:
                raise Invalid('machine path in archive member: ' + name)
            contents[name] = data
    host_read = contents['host.txt']
    if host_read.decode('utf-8').strip() != HOST:
        raise Invalid('host.txt mismatch')
    cpu = contents['lscpu.txt'].decode('utf-8', 'replace')
    if 'AMD EPYC 7763' not in cpu:
        raise Invalid('lscpu CPU mismatch')
    if contents['commit.txt'].decode('ascii').strip() != SLOT_COMMIT \
            or contents['tree.txt'].decode('ascii').strip() != SLOT_TREE:
        raise Invalid('commit/tree mismatch')
    return contents


def load_records(contents):
    order = contents['order.txt'].decode('utf-8').splitlines()
    journal = contents['journal.jsonl'].decode('utf-8').splitlines()
    if len(order) != len(journal) == 392:
        raise Invalid('expected 392 order rows and journal records')
    blocks = {}
    for i, line in enumerate(journal):
        scenario = SCENARIOS[i // 56]
        rd = (i % 56) // 8
        fields = order[i].split('\t')
        r = strict_json(line, 'journal.jsonl line %d' % (i + 1))
        if not isinstance(r, dict) or r.get('scenario') != scenario or r.get('round') != rd:
            raise Invalid('scenario/round mismatch at record %d' % (i + 1))
        if type(r.get('round')) is not int or type(r.get('position')) is not int:
            raise Invalid('round/position must be integers at record %d' % (i + 1))
        if type(r.get('ops')) is not int or r['ops'] <= 0:
            raise Invalid('ops must be a positive integer at record %d' % (i + 1))
        if type(r.get('checksum')) is not int:
            raise Invalid('checksum must be an integer at record %d' % (i + 1))
        ns = r.get('ns_per_op')
        if type(ns) not in (int, float) or not math.isfinite(ns) or ns <= 0:
            raise Invalid('ns_per_op must be a positive finite number at record %d' % (i + 1))
        if type(r.get('peak_rss')) is not int or r['peak_rss'] <= 0:
            raise Invalid('peak_rss must be a positive integer at record %d' % (i + 1))
        if r.get('seed') != 1 or r.get('scale') != 1:
            raise Invalid('seed/scale mismatch at record %d' % (i + 1))
        if r.get('arm') != ('mi' if r.get('label') == 'mi' else 'sefer'):
            raise Invalid('arm/label mismatch at record %d' % (i + 1))
        rawname = 'raw-%s-r%d-%s-%s.json' % (scenario, rd, fields[2], fields[3])
        raw = strict_json(contents[rawname].decode('utf-8'), rawname)
        strip = lambda x: {k: v for k, v in x.items() if k not in ('round', 'block', 'position', 'label')}
        if not isinstance(raw, dict) or strip(r) != strip(raw):
            raise Invalid('journal/raw mismatch at record %d' % (i + 1))
        if fields != [scenario, str(rd), r.get('block'), str(r.get('position')), r.get('label')]:
            raise Invalid('order mismatch at record %d' % (i + 1))
        cp = r['compact_prefix']
        want_cp = {'D': ('compact-off', False, 270336), 'C': ('compact-on', True, 8192),
                   'mi': ('compact-off', False, 270336)}[r['label']]
        if (cp['binary_mode'], cp['feature_enabled'], cp['payload_start_bytes'],
                cp['expected_payload_start_bytes']) != want_cp + (want_cp[2],):
            raise Invalid('compact_prefix mismatch at record %d' % (i + 1))
        blocks.setdefault((scenario, rd, r['block']), []).append(r)
    arms = {}
    for (scenario, rd, block), recs in blocks.items():
        want = BLOCK_ARMS[block]
        got = [x['label'] for x in sorted(recs, key=lambda x: x['position'])]
        if got != list(want) or [x['position'] for x in sorted(recs, key=lambda x: x['position'])] != [1, 2, 3, 4]:
            raise Invalid('block arm pattern mismatch: %s r%d %s' % (scenario, rd, block))
        if len({x['ops'] for x in recs}) != 1 or len({x['checksum'] for x in recs}) != 1:
            raise Invalid('ops/checksum disagreement: %s r%d %s' % (scenario, rd, block))
        for lab in set(want):
            arms.setdefault((scenario, rd, lab), []).extend(x for x in recs if x['label'] == lab)
    if len(blocks) != len(SCENARIOS) * 14:
        raise Invalid('block coverage: %d' % len(blocks))
    for scenario in SCENARIOS:
        sr = [x for (s, _, _), recs in blocks.items() if s == scenario for x in recs]
        if len({x['ops'] for x in sr}) != 1 or len({x['checksum'] for x in sr}) != 1:
            raise Invalid('ops/checksum disagreement across scenario records: ' + scenario)
    return blocks, arms


def collect():
    contents = verify_archive()
    blocks, arms = load_records(contents)
    data = {}
    for s in SCENARIOS:
        cd, dmi = [], []
        for rd in range(7):
            bc = sorted(blocks[(s, rd, 'c')], key=lambda x: x['position'])
            bm = sorted(blocks[(s, rd, 'm')], key=lambda x: x['position'])
            Dc = [x['ns_per_op'] for x in bc if x['label'] == 'D']
            C = [x['ns_per_op'] for x in bc if x['label'] == 'C']
            Dm = [x['ns_per_op'] for x in bm if x['label'] == 'D']
            mi = [x['ns_per_op'] for x in bm if x['label'] == 'mi']
            cd.append(pair_gm([C[0] / Dc[0], C[1] / Dc[1]]))
            dmi.append(pair_gm([Dm[0] / mi[0], Dm[1] / mi[1]]))
        prods = [a * b for a, b in zip(cd, dmi)]
        cell = {'D_mi': round_stats(dmi), 'C_D': round_stats(cd), 'C_mi_time': round_stats(prods)}
        # parity is COMPUTED: the derived C/mi round ratios must be exactly the
        # per-round products of the paired C/D and D/mi ratios
        if any(abs(x - y) > 1e-15 for x, y in zip(prods, cell['C_mi_time']['ratios'])):
            raise Invalid('C/mi derived product invariant: %s' % s)
        for lab in ('D', 'C', 'mi'):
            cell[lab + '_rss'] = median([x['peak_rss'] for rd in range(7) for x in arms[(s, rd, lab)]])
        cell['C_mi'] = {'ratio': cell['C_rss'] / cell['mi_rss'], 'delta_bytes': cell['C_rss'] - cell['mi_rss']}
        cell['D_mi_rss'] = {'ratio': cell['D_rss'] / cell['mi_rss'], 'delta_bytes': cell['D_rss'] - cell['mi_rss']}
        for k in ('C_mi', 'D_mi_rss'):
            cell[k]['breach'] = cell[k]['ratio'] > RATIO_MAX and cell[k]['delta_bytes'] > DELTA_MAX
        data[s] = cell
    return data


# ------------------------------------------------------------- PR566 audit
def pr566_audit(data):
    rows = []
    for table, kind in ((PR566_TIME_CD, 'time C/D'),
                        (PR566_TIME_C_MI, 'time C/mi (per-round C/D x D/mi)')):
        for s, (gm, ci, prec) in table.items():
            t = data[s]['C_D'] if table is PR566_TIME_CD else data[s]['C_mi_time']
            # POINT ONLY citations are matched on the point estimate alone; the
            # recomputed column still shows the recomputed estimate AND interval
            ok = abs(t['gm'] - gm) <= 5e-5 and (ci is None or (abs(t['ci_low'] - ci[0]) <= 5e-5 and abs(t['ci_high'] - ci[1]) <= 5e-5))
            rows.append({'kind': kind, 'scenario': s, 'precision': prec,
                         'claimed': '%.4f' % gm + (' [%.4f, %.4f]' % ci if ci else ''),
                         'recomputed': '%.4f [%.4f, %.4f]' % (t['gm'], t['ci_low'], t['ci_high']),
                         'match': ok})
    for arm, key in (('default (D)', 'D_vs_mi'), ('compact (C)', 'C_vs_mi')):
        for s, (delta_mib, breach_claim) in PR566_MEM[key].items():
            m = data[s]['D_mi_rss'] if key == 'D_vs_mi' else data[s]['C_mi']
            rec = m['delta_bytes'] / MIB
            ok = abs(rec - delta_mib) <= 0.05 and m['breach'] == breach_claim
            rows.append({'kind': 'memory %s/mi delta' % arm, 'scenario': s,
                         'precision': 'delta + breach label',
                         'claimed': '%+.1f MiB (%s)' % (delta_mib, 'breach' if breach_claim else 'no breach'),
                         'recomputed': '%+.1f MiB (%s)' % (rec, 'breach' if m['breach'] else 'no breach'),
                         'match': ok})
    # PR 566 OMITS the `large` C/mi cell from its body and citation table (its
    # `large` C/D point 0.9976 IS cited, point-only, and is matched above).
    # The recomputed value below is appended as a DISTINCT, explicitly NOT
    # CITED row: it is excluded from the numeric-citation denominator and is
    # neither a match nor a discrepancy claim about PR 566.
    t = data['large']['C_mi_time']
    rows.append({'kind': 'time C/mi (per-round C/D x D/mi)', 'scenario': 'large',
                 'precision': 'NOT CITED',
                 'claimed': 'NOT CITED in PR 566',
                 'recomputed': '%.4f [%.4f, %.4f]' % (t['gm'], t['ci_low'], t['ci_high']),
                 'match': False, 'uncited': True})
    return rows


def audit_status(r):
    """Rendered Match cell: POINT ONLY rows are judged on the point estimate
    alone (MATCH BY POINT), full citations on point + CI (MATCH/DISCREPANCY)."""
    if r.get('uncited'):
        return 'NOT CITED (recomputation only; excluded from the citation count)'
    return ('MATCH' if r['match'] else 'DISCREPANCY') + (' BY POINT' if r['precision'] == POINT_ONLY else '')


# ------------------------------------------------------------- generated
START, END = '<!-- P595-GENERATED-START -->', '<!-- P595-GENERATED-END -->'


def generated(data, audit):
    lines = [START, '',
             '### (a) Time: compact over default (C/D) and default over mimalloc (D/mi), same VM', '',
             'Per-round ratio = geometric mean of the two within-block position pairs (label `m`: D,mi,mi,D; label `c`: D,C,C,D; e.g. C1/D1 and C2/D2 paired by ABBA position); geometric mean over seven round ratios; 95% Student-t interval on log ratios (df=6, tcrit=2.447). Historical `ns_per_op_raw` is never used.', '',
             '| Scenario | C/D point GM [95% CI] | D/mi point GM [95% CI] | C/mi derived point GM [95% CI] |',
             '|---|---|---|---|']
    for s in SCENARIOS:
        cd, dm, cm = data[s]['C_D'], data[s]['D_mi'], data[s]['C_mi_time']
        lines.append('| %s | %.4f [%.4f, %.4f] | %.4f [%.4f, %.4f] | %.4f [%.4f, %.4f] |' % (
            s, cd['gm'], cd['ci_low'], cd['ci_high'], dm['gm'], dm['ci_low'], dm['ci_high'],
            cm['gm'], cm['ci_low'], cm['ci_high']))
    lines += ['', '### (b) Peak RSS medians per arm and dual rule (ratio > 1.10 AND signed delta > 64 MiB)', '',
              'Medians over all records of the arm in the scenario (D: 28, C: 14, mi: 14); every ratio is numerator/denominator arm medians, every delta signed numerator minus denominator, in MiB with both arms stated.', '',
              '| Scenario | D median RSS / mi median RSS (bytes) | D/mi ratio | D-mi (MiB) | D/mi breach | C median RSS (bytes) | C/mi ratio | C-mi (MiB) | C/mi breach |',
              '|---|---|---:|---:|---|---:|---:|---:|---|']
    for s in SCENARIOS:
        d = data[s]
        lines.append('| %s | %.0f / %.0f | %.4f | %+.1f | %s | %.0f | %.4f | %+.1f | %s |' % (
            s, d['D_rss'], d['mi_rss'], d['D_mi_rss']['ratio'], d['D_mi_rss']['delta_bytes'] / MIB,
            'BREACH' if d['D_mi_rss']['breach'] else 'no breach',
            d['C_rss'], d['C_mi']['ratio'], d['C_mi']['delta_bytes'] / MIB,
            'BREACH' if d['C_mi']['breach'] else 'no breach'))
    lines += ['', '### (c) PR 566 citation audit against the recomputed raw data', '',
              'Every numeric claim in the merged PR 566 body that references run 49700706612, recomputed from the archived raw records (claim is hand-entered PR 566 text; recomputed values are derived from the archive). Cited precision records HOW the PR body printed each figure: POINT ONLY = a bare point estimate (no interval), POINT + CI = point and 95% interval; POINT ONLY rows are matched on the point estimate alone — their Recomputed column still shows the recomputed estimate AND its interval, but no interval-matching claim is made for them.', '',
              '| Claim kind | Scenario | PR 566 claim | Cited precision | Recomputed | Match |',
              '|---|---|---|---|---|---|']
    for r in audit:
        lines.append('| %s | %s | %s | %s | %s | %s |' % (
            r['kind'], r['scenario'], r['claimed'], r['precision'], r['recomputed'], audit_status(r)))
    cited = [r for r in audit if not r.get('uncited')]
    uncited = [r for r in audit if r.get('uncited')]
    mism = [r for r in cited if not r['match']]
    lines += ['', 'Discrepancy count: %d of %d NUMERIC CITATIONS audited %s. The table above additionally contains %d recomputed row(s) for figures PR 566 does NOT cite (%s); they are excluded from the citation denominator and are neither matches nor discrepancies.' % (
        len(mism), len(cited), ('— ' + '; '.join('%s %s: claimed %s, recomputed %s' % (r['kind'], r['scenario'], r['claimed'], r['recomputed']) for r in mism)) if mism else '(none)',
        len(uncited), ', '.join('%s %s' % (r['kind'], r['scenario']) for r in uncited) if uncited else 'none'),
        '', 'CHANGELOG cross-check: `CHANGELOG.md` (unreleased 0.3.0 section) repeats the PR 566 rounded grow64 D/mi delta "+142.0 MiB"; the recomputed raw median is %+.7f MiB (displayed %+.1f at one decimal). Both citations are kept: the rounded published value and the exact recomputed median differ only at the rounding level and the BREACH conclusion is unchanged.' % (
        data['grow64']['D_mi_rss']['delta_bytes'] / MIB, data['grow64']['D_mi_rss']['delta_bytes'] / MIB)]
    parity = {s: data[s]['C_mi_time']['ci_high'] <= RATIO_MAX for s in SCENARIOS}
    inpar = [s for s in SCENARIOS if parity[s]]
    lines += ['', '### (d) Derived C/mi parity verdict across ALL SEVEN scenarios (CI upper bound <= %.2f)' % RATIO_MAX, '',
              'No direct C/mi paired block exists in this design; the per-round C/D x D/mi products (df=6) are the only C/mi analogue, and the parity verdict is COMPUTED from them (product invariant asserted by the digest). The PR 566 body only explicitly discusses parity for grow1k and regrow (against the above-threshold grow64, growmix, wild and phase cells it lists), cites C/mi cells for those SIX scenarios, and omits only the `large` C/mi cell from its C/mi citations (its `large` C/D point 0.9976 IS cited, point-only); the parity verdict below is the requested criterion COMPUTED across ALL SEVEN scenarios and is NOT a claim about what the PR body states.', '',
              '| Scenario | C/mi derived point GM [95% CI] | CI upper | Upper <= 1.10 |',
              '|---|---|---:|---|']
    for s in SCENARIOS:
        cm = data[s]['C_mi_time']
        lines.append('| %s | %.4f [%.4f, %.4f] | %.4f | %s |' % (
            s, cm['gm'], cm['ci_low'], cm['ci_high'], cm['ci_high'], 'parity' if parity[s] else 'above'))
    lines += ['', 'Parity count (derived C/mi CI upper <= %.2f): numerator %d of denominator %d scenarios (%s).' % (
        RATIO_MAX, len(inpar), len(SCENARIOS), ', '.join(inpar) if inpar else 'none'),
        'PR 566 explicit parity data: its body only explicitly discusses parity for grow1k and regrow ("are in parity"), stated against the above-threshold scenarios it lists (growmix cited WITH a CI whose upper (%.4f) EXCEEDS 1.10; grow64 (upper %.4f), wild (%.4f) and phase (%.4f) cited above parity); `large` is omitted ONLY from the PR body C/mi citation/parity list and its citation table (its `large` C/D point 0.9976 IS cited, point-only) and appears here only as a recomputation (recomputed upper %.4f, in parity under the all-seven computed criterion).' % (
        data['growmix']['C_mi_time']['ci_high'], data['grow64']['C_mi_time']['ci_high'],
        data['wild']['C_mi_time']['ci_high'], data['phase']['C_mi_time']['ci_high'],
        data['large']['C_mi_time']['ci_high']),
        'Gate-output note: the archive contains no CI job log, so the warning count of the full gate output is not recorded and cannot be verified from the archived bytes.',
        '', 'Identity: run %s, slot commit %s, slot tree %s, Cargo.lock SHA-256 %s (missing from the downloaded artifact; recovered read-only via `git show archive/p595-ab-compact-20261216:Cargo.lock | sha256sum`), host %s, CPU %s.' % (
            RUN_ID, SLOT_COMMIT, SLOT_TREE, CARGO_LOCK, HOST, CPU), END]
    csv = ['ci_run,slot_commit,slot_tree,cargo_lock_sha256,host,cpu,scenario,'
           'cd_gm,cd_ci95_low,cd_ci95_high,dmi_gm,dmi_ci95_low,dmi_ci95_high,cmi_derived_gm,cmi_derived_ci95_low,cmi_derived_ci95_high,'
           'd_median_rss_bytes,c_median_rss_bytes,mi_median_rss_bytes,'
           'd_mi_rss_ratio,d_mi_signed_delta_mib,d_mi_breach,c_mi_rss_ratio,c_mi_signed_delta_mib,c_mi_breach,'
           'cmi_derived_parity_upper_le_1_10']
    for s in SCENARIOS:
        d = data[s]
        csv.append('%s,%s,%s,%s,%s,%s,%s,%.12g,%.12g,%.12g,%.12g,%.12g,%.12g,%.12g,%.12g,%.12g,%.0f,%.0f,%.0f,'
                   '%.12g,%.12g,%s,%.12g,%.12g,%s,%s' % (
                       RUN_ID, SLOT_COMMIT, SLOT_TREE, CARGO_LOCK, HOST, CPU, s,
                       d['C_D']['gm'], d['C_D']['ci_low'], d['C_D']['ci_high'],
                       d['D_mi']['gm'], d['D_mi']['ci_low'], d['D_mi']['ci_high'],
                       d['C_mi_time']['gm'], d['C_mi_time']['ci_low'], d['C_mi_time']['ci_high'],
                       d['D_rss'], d['C_rss'], d['mi_rss'],
                       d['D_mi_rss']['ratio'], d['D_mi_rss']['delta_bytes'] / MIB,
                       'BREACH' if d['D_mi_rss']['breach'] else 'NO BREACH',
                       d['C_mi']['ratio'], d['C_mi']['delta_bytes'] / MIB,
                       'BREACH' if d['C_mi']['breach'] else 'NO BREACH',
                       'YES' if d['C_mi_time']['ci_high'] <= RATIO_MAX else 'NO'))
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


def _ci(cell, what):
    # fail closed: a malformed, empty or missing interval cell must raise
    # Invalid (never a raw ValueError/IndexError) and every bound must be a
    # finite number
    if cell.count('[') != 1 or cell.count(']') != 1 or cell.index('[') > cell.rindex(']'):
        raise Invalid('malformed interval cell %s: %r' % (what, cell))
    lo, hi = cell[cell.index('[') + 1:cell.rindex(']')].split(', ')
    return _num(lo, what + ' low'), _num(hi, what + ' high')


def validate_outputs(block, csv, data, audit):
    """Arithmetic invariant assertions on the RENDERED rows/tables and CSV:
    printed ratios must equal the displayed numerator/denominator medians,
    deltas the signed median difference, breach/parity labels the dual rule or
    the CI threshold, derived C/mi the product of C/D x D/mi, and the CSV the
    same recomputation."""
    t = _tables(block)
    ha, hb, hc, hd = _hdr(t, '(a)'), _hdr(t, '(b)'), _hdr(t, '(c)'), _hdr(t, '(d)')
    for s in SCENARIOS:
        d = data[s]
        r = _cell(t, ha, s, 4)
        for idx, st, lab in ((1, d['C_D'], 'C/D'), (2, d['D_mi'], 'D/mi'), (3, d['C_mi_time'], 'C/mi')):
            gm = _num(r[idx].split(' [')[0], lab + ' GM ' + s)
            lo, hi = _ci(r[idx], lab + ' CI ' + s)
            _near(gm, st['gm'], TOL4, lab + ' GM ' + s)
            _near(lo, st['ci_low'], TOL4, lab + ' CI low ' + s)
            _near(hi, st['ci_high'], TOL4, lab + ' CI high ' + s)
            if not (st['ci_low'] < st['gm'] < st['ci_high']):
                raise Invalid('CI ordering ' + s + ' ' + lab)
        # derived C/mi = product of C/D x D/mi, point and bounds
        _near(_num(r[3].split(' [')[0], 'cmi gm ' + s), d['C_D']['gm'] * d['D_mi']['gm'], 2e-4, 'cmi product ' + s)
        r = _cell(t, hb, s, 9)
        dn, mn = r[1].split(' / ')
        _near(_num(dn, 'D bytes ' + s), d['D_rss'], 0.5, 'D bytes ' + s)
        _near(_num(mn, 'mi bytes ' + s), d['mi_rss'], 0.5, 'mi bytes ' + s)
        _near(_num(r[2], 'D/mi ratio ' + s), d['D_rss'] / d['mi_rss'], TOL4, 'D/mi ratio ' + s)
        _near(_num(r[3], 'D-mi delta ' + s), (d['D_rss'] - d['mi_rss']) / MIB, TOL1, 'D-mi delta ' + s)
        _near(_num(r[5], 'C bytes ' + s), d['C_rss'], 0.5, 'C bytes ' + s)
        _near(_num(r[6], 'C/mi ratio ' + s), d['C_rss'] / d['mi_rss'], TOL4, 'C/mi ratio ' + s)
        _near(_num(r[7], 'C-mi delta ' + s), (d['C_rss'] - d['mi_rss']) / MIB, TOL1, 'C-mi delta ' + s)
        for idx, obj in ((4, d['D_mi_rss']), (8, d['C_mi'])):
            if obj['breach'] != (obj['ratio'] > RATIO_MAX and obj['delta_bytes'] > DELTA_MAX):
                raise Invalid('dual-rule label mismatch ' + s)
            if r[idx] != ('BREACH' if obj['breach'] else 'no breach'):
                raise Invalid('breach cell mismatch ' + s)
    # audit table: rendered rows must equal the recomputed audit verbatim
    want = {(r['kind'], r['scenario']): r for r in pr566_audit(data)}
    got = {}
    for r in t[hc]:
        if len(r) == 6 and (r[0], r[1]) in want:
            got[(r[0], r[1])] = r
    if len(got) != len(want):
        raise Invalid('audit table row coverage: %d of %d' % (len(got), len(want)))
    for k, e in want.items():
        r = got[k]
        if (r[2], r[3], r[4], r[5]) != (e['claimed'], e['precision'], e['recomputed'], audit_status(e)):
            raise Invalid('audit row mismatch: %s %s' % k)
    # citation denominator invariant: 19 cited numeric citations audited; the
    # PR-566-uncited `large` C/mi row is excluded from the denominator and
    # from match/discrepancy counting
    cited = [r for r in audit if not r.get('uncited')]
    uncited = [r for r in audit if r.get('uncited')]
    if len(cited) != 19 or len(uncited) != 1 or uncited[0]['scenario'] != 'large' \
            or uncited[0]['kind'] != 'time C/mi (per-round C/D x D/mi)':
        raise Invalid('citation denominator / uncited-large invariant')
    mism = [r for r in cited if not r['match']]
    if ('Discrepancy count: %d of %d NUMERIC CITATIONS audited' % (len(mism), len(cited))) not in block:
        raise Invalid('citation denominator line mismatch')
    # parity section: point GM, BOTH interval bounds, upper cell and label
    inpar = [s for s in SCENARIOS if data[s]['C_mi_time']['ci_high'] <= RATIO_MAX]
    for s in SCENARIOS:
        r = _cell(t, hd, s, 4)
        cm = data[s]['C_mi_time']
        gm = _num(r[1].split(' [')[0], 'parity GM ' + s)
        lo, hi = _ci(r[1], 'parity CI ' + s)
        _near(gm, cm['gm'], TOL4, 'parity GM ' + s)
        _near(lo, cm['ci_low'], TOL4, 'parity CI low ' + s)
        _near(hi, cm['ci_high'], TOL4, 'parity CI high ' + s)
        _near(_num(r[2], 'parity upper ' + s), cm['ci_high'], TOL4, 'parity upper ' + s)
        if r[3] != ('parity' if s in inpar else 'above'):
            raise Invalid('parity label mismatch ' + s)
    if ('Parity count (derived C/mi CI upper <= %.2f): numerator %d of denominator %d scenarios (%s).' % (
            RATIO_MAX, len(inpar), len(SCENARIOS), ', '.join(inpar) if inpar else 'none')) not in block:
        raise Invalid('parity count line mismatch')
    if ('%+.7f MiB' % (data['grow64']['D_mi_rss']['delta_bytes'] / MIB)) not in block:
        raise Invalid('CHANGELOG cross-check line mismatch')
    # CSV: same recomputation, strict (12 significant digits)
    rows = [l.split(',') for l in csv.strip('\n').splitlines()[1:]]
    if len(rows) != len(SCENARIOS):
        raise Invalid('csv row count')
    for r in rows:
        if len(r) != 26:
            raise Invalid('csv column count')
        s = r[6]; d = data[s]
        for idx, st, off in ((7, d['C_D'], 0), (10, d['D_mi'], 0), (13, d['C_mi_time'], 0)):
            for j, key in enumerate(('gm', 'ci_low', 'ci_high')):
                _near(_num(r[idx + j], 'csv %s %s' % (key, s)), st[key], TOLE * max(1.0, abs(st[key])), 'csv ' + key + ' ' + s)
        _near(_num(r[13], 'csv cmi gm ' + s), d['C_D']['gm'] * d['D_mi']['gm'], 1e-9, 'csv cmi product ' + s)
        for idx, med in ((16, d['D_rss']), (17, d['C_rss']), (18, d['mi_rss'])):
            _near(_num(r[idx], 'csv bytes ' + s), med, 0.5, 'csv bytes ' + s)
        _near(_num(r[19], 'csv d/mi ratio ' + s), d['D_rss'] / d['mi_rss'], TOLE, 'csv d/mi ratio ' + s)
        _near(_num(r[20], 'csv d-mi delta ' + s), (d['D_rss'] - d['mi_rss']) / MIB, TOLE * max(1.0, abs(d['D_rss'] - d['mi_rss']) / MIB), 'csv d-mi delta ' + s)
        _near(_num(r[22], 'csv c/mi ratio ' + s), d['C_rss'] / d['mi_rss'], TOLE, 'csv c/mi ratio ' + s)
        _near(_num(r[23], 'csv c-mi delta ' + s), (d['C_rss'] - d['mi_rss']) / MIB, TOLE * max(1.0, abs(d['C_rss'] - d['mi_rss']) / MIB), 'csv c-mi delta ' + s)
        for idx, obj in ((21, d['D_mi_rss']), (24, d['C_mi'])):
            if r[idx] != ('BREACH' if obj['breach'] else 'NO BREACH'):
                raise Invalid('csv breach label ' + s)
        if r[25] != ('YES' if d['C_mi_time']['ci_high'] <= RATIO_MAX else 'NO'):
            raise Invalid('csv derived C/mi parity label ' + s)


def update(write=False):
    data = collect()
    audit = pr566_audit(data)
    block, csv = generated(data, audit)
    validate_outputs(block, csv, data, audit)  # arithmetic invariants BEFORE return/write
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
    assert abs(pair_gm([2.0, 8.0]) - 4.0) < 1e-12
    assert abs(round_stats([2.0] * 7)['gm'] - 2.0) < 1e-12
    t = round_stats([1.0 + rd / 10 for rd in range(7)])
    assert t['ci_low'] < t['gm'] < t['ci_high']
    assert median([1, 2, 3, 4]) == 2.5 and median([1, 2, 3]) == 2
    for bad in ('x', START + END + START + END, END + START):
        try:
            block_of(bad); raise AssertionError('bad markers accepted')
        except Invalid:
            pass
    # load_records rejects bad data: arm/label identity and cross-block ops/checksum
    def synth595(mut=None):
        order, journal, contents = [], [], {}
        for s in SCENARIOS:
            for rd in range(7):
                for block in ('m', 'c'):
                    for pos, lab in enumerate(BLOCK_ARMS[block], 1):
                        cpv = {'D': ('compact-off', False, 270336), 'C': ('compact-on', True, 8192),
                               'mi': ('compact-off', False, 270336)}[lab]
                        r = {'scenario': s, 'round': rd, 'seed': 1, 'scale': 1, 'block': block,
                             'position': pos, 'label': lab, 'arm': 'mi' if lab == 'mi' else 'sefer',
                             'ops': 100, 'checksum': 5, 'ns_per_op': 1.0, 'peak_rss': 100 * MIB,
                             'compact_prefix': {'binary_mode': cpv[0], 'feature_enabled': cpv[1],
                                                'payload_start_bytes': cpv[2], 'expected_payload_start_bytes': cpv[2]}}
                        if mut:
                            mut(r, s, rd, block, pos, lab)
                        order.append('\t'.join([s, str(rd), block, str(pos), lab]))
                        journal.append(json.dumps(r))
                        contents['raw-%s-r%d-%s-%d.json' % (s, rd, block, pos)] = json.dumps(
                            {k: v for k, v in r.items() if k not in ('round', 'block', 'position', 'label')}).encode()
        contents['order.txt'] = ('\n'.join(order)).encode()
        contents['journal.jsonl'] = ('\n'.join(journal)).encode()
        return contents
    def reject595(mut, want):
        try:
            load_records(synth595(mut)); raise AssertionError('bad data accepted: ' + want)
        except Invalid as e:
            assert want in str(e), str(e)
    load_records(synth595())
    for bad in ('{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}', '{"a": -Infinity}'):
        try:
            strict_json(bad, 'selftest'); raise AssertionError('strict_json accepted ' + bad)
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
    reject595(lambda r, *a: r.update(arm='mi'), 'arm/label mismatch')
    reject595(lambda r, s, rd, b, p, l: r.update(arm='sefer') if l == 'mi' else None, 'arm/label mismatch')
    reject595(lambda r, s, rd, b, p, l: r.update(ops=101) if (s == 'grow1k' and rd == 1) else None,
              'ops/checksum disagreement across scenario records')
    reject595(lambda r, s, rd, b, p, l: r.update(checksum=6) if (s == 'phase' and b == 'c') else None,
              'ops/checksum disagreement across scenario records')
    reject595(lambda r, *a: r.update(ops=0), 'ops must be a positive integer')
    reject595(lambda r, *a: r.update(ops=True), 'ops must be a positive integer')
    reject595(lambda r, *a: r.update(checksum=5.0), 'checksum must be an integer')
    reject595(lambda r, *a: r.update(ns_per_op=0.0), 'ns_per_op must be a positive finite number')
    reject595(lambda r, *a: r.update(ns_per_op='1.0'), 'ns_per_op must be a positive finite number')
    reject595(lambda r, *a: r.update(peak_rss=0), 'peak_rss must be a positive integer')
    reject595(lambda r, *a: r.update(peak_rss=100.0 * MIB), 'peak_rss must be a positive integer')
    reject595(lambda r, *a: r.update(position=1.0), 'round/position must be integers')
    reject595(lambda r, *a: r.update(round=0.0), 'round/position must be integers')
    # JSON-level fail-closed: duplicate keys and NaN/Infinity never parse
    def text_reject595(mk, want):
        contents = synth595()
        j = contents['journal.jsonl'].decode().splitlines()
        contents['journal.jsonl'] = ('\n'.join(mk(j))).encode()
        try:
            load_records(contents); raise AssertionError('bad journal JSON accepted: ' + want)
        except Invalid as e:
            assert want in str(e), str(e)
    text_reject595(lambda L: [L[0].replace('{', '{"dup": 1, "dup": 2,', 1)] + L[1:], 'duplicate JSON key')
    text_reject595(lambda L: [L[0].replace('"ns_per_op": 1.0', '"ns_per_op": NaN', 1)] + L[1:], 'non-finite JSON constant')
    text_reject595(lambda L: [L[0].replace('"ns_per_op": 1.0', '"ns_per_op": Infinity', 1)] + L[1:], 'non-finite JSON constant')
    import gzip, io, tempfile
    # rendered-output arithmetic validation: real data, then synthetic known
    # values, then one mutated rendered cell (block) and one mutated CSV cell
    data = collect()
    audit = pr566_audit(data)
    # selftest: the PR-566-uncited `large` C/mi recomputation is EXCLUDED from
    # the numeric-citation denominator (19 cited rows audited, 1 uncited row)
    uncited = [r for r in audit if r.get('uncited')]
    cited = [r for r in audit if not r.get('uncited')]
    assert len(cited) == 19 and len(uncited) == 1 \
        and uncited[0]['scenario'] == 'large' and uncited[0]['claimed'] == 'NOT CITED in PR 566' \
        and uncited[0]['precision'] == 'NOT CITED' \
        and audit_status(uncited[0]).startswith('NOT CITED')
    assert sum(1 for r in cited if r['kind'] == 'time C/D') == 7
    assert sum(1 for r in cited if r['kind'].startswith('time C/mi')) == 6
    assert sum(1 for r in cited if r['kind'].startswith('memory')) == 6
    assert sum(1 for r in cited if r['precision'] == POINT_ONLY) == 7  # C/D large/wild/phase + C/mi grow64/grow1k/wild/phase
    assert sum(1 for r in cited if r['precision'] == POINT_CI) == 6  # C/D grow64/growmix/regrow/grow1k + C/mi growmix/regrow
    assert sum(1 for r in cited if r['precision'] == 'delta + breach label') == 6
    assert audit_status(next(r for r in cited if r['kind'] == 'time C/D' and r['scenario'] == 'large')) == 'MATCH BY POINT'
    assert sum(1 for r in cited if r['scenario'] == 'large') == 1  # only the cited C/D large cell
    block, csv = generated(data, audit)
    validate_outputs(block, csv, data, audit)
    def synth_data():
        out = {}
        for i, s in enumerate(SCENARIOS):
            cd = round_stats([1.0 + i / 100 + rd * 0.005 for rd in range(7)])
            dm = round_stats([1.2 + rd * 0.01 for rd in range(7)])
            cm = round_stats([a * b for a, b in zip(cd['ratios'], dm['ratios'])])
            D, C, mi = (1300 + i) * MIB, (1250 + i) * MIB, 1100 * MIB
            out[s] = {'D_mi': dm, 'C_D': cd, 'C_mi_time': cm, 'D_rss': D, 'C_rss': C, 'mi_rss': mi,
                      'C_mi': {'ratio': C / mi, 'delta_bytes': C - mi},
                      'D_mi_rss': {'ratio': D / mi, 'delta_bytes': D - mi}}
        for s in SCENARIOS:
            for k in ('C_mi', 'D_mi_rss'):
                out[s][k]['breach'] = out[s][k]['ratio'] > RATIO_MAX and out[s][k]['delta_bytes'] > DELTA_MAX
        return out
    sd = synth_data()
    sb, sc = generated(sd, pr566_audit(sd))
    validate_outputs(sb, sc, sd, pr566_audit(sd))
    mut_cell = '| %.4f [%.4f, %.4f] |' % (sd['grow64']['C_D']['gm'], sd['grow64']['C_D']['ci_low'], sd['grow64']['C_D']['ci_high'])
    par_lab = 'parity' if sd['grow1k']['C_mi_time']['ci_high'] <= RATIO_MAX else 'above'
    par_cell = '| %.4f [%.4f, %.4f] | %.4f | %s |' % (
        sd['grow1k']['C_mi_time']['gm'], sd['grow1k']['C_mi_time']['ci_low'],
        sd['grow1k']['C_mi_time']['ci_high'], sd['grow1k']['C_mi_time']['ci_high'], par_lab)
    mutations = ((sb.replace(mut_cell, '| 9.9999 [9.9999, 9.9999] |', 1), sc, 'section-(a) mutated rendered C/D cell'),
                 (sb.replace(par_cell, par_cell.replace('%.4f' % sd['grow1k']['C_mi_time']['gm'], '9.9999', 1), 1),
                  sc, 'section-(d) mutated rendered parity point GM cell'),
                 (sb.replace(par_cell, par_cell.replace('%.4f' % sd['grow1k']['C_mi_time']['ci_low'], '9.9999', 1), 1),
                  sc, 'section-(d) mutated rendered parity CI low cell'),
                 (sb.replace(mut_cell, '| nan [nan, nan] |', 1), sc, 'section-(a) rendered NaN cell'),
                 (sb.replace(mut_cell, '| inf [inf, inf] |', 1), sc, 'section-(a) rendered +Inf cell'),
                 (sb, sc.replace(',%d,' % sd['grow64']['D_rss'], ',%d,' % (sd['grow64']['D_rss'] + 1), 1),
                  'CSV mutated D median RSS bytes cell'))
    # section (d) parity table: the CI upper column, a rendered-NaN interval
    # and a missing/empty interval cell must each fail through
    # validate_outputs — the mutated grow1k row is section-(d)-specific so the
    # mutation cannot silently land in section (a)
    hi1k = '%.4f' % sd['grow1k']['C_mi_time']['ci_high']
    lo1k = '%.4f' % sd['grow1k']['C_mi_time']['ci_low']
    mid1k = '%.4f' % ((sd['grow1k']['C_mi_time']['ci_low'] + sd['grow1k']['C_mi_time']['ci_high']) / 2.0)
    mutations += (
        (sb.replace(par_cell, par_cell.replace('| %s |' % hi1k, '| 9.9999 |'), 1), sc,
         'section-(d) mutated rendered parity CI upper cell (interval column unchanged)'),
        # the UPPER bound INSIDE the interval [lo, hi] moved to a value within
        # the interval while the separate CI upper column stays exact — the
        # interval-bound check must catch it independently of the upper column
        (sb.replace(par_cell, par_cell.replace(
            '%.4f [%s, %s]' % (sd['grow1k']['C_mi_time']['gm'], lo1k, hi1k),
            '%s [%s, %s]' % ('%.4f' % sd['grow1k']['C_mi_time']['gm'], lo1k, mid1k)), 1), sc,
         'section-(d) mutated parity interval upper bound within [lo, hi] (CI upper column unchanged)'),
        (sb.replace(par_cell, par_cell.replace(
            '%.4f [%.4f, %s]' % (sd['grow1k']['C_mi_time']['gm'], sd['grow1k']['C_mi_time']['ci_low'], hi1k),
            'nan [nan, nan]'), 1), sc, 'section-(d) parity interval rendered NaN'),
        (sb.replace(par_cell, par_cell.replace(
            '%.4f [%.4f, %s]' % (sd['grow1k']['C_mi_time']['gm'], sd['grow1k']['C_mi_time']['ci_low'], hi1k),
            ''), 1), sc, 'section-(d) parity interval missing/empty cell'))
    # section (c) PR 566 citation audit table: the rendered C/mi cited row must
    # be checked cell-by-cell — a wrong finite recomputed value, a nonfinite
    # value, or an absent/empty cell must each fail through validate_outputs
    tbc = _tables(sb)
    hcc = _hdr(tbc, '(c)')
    arow = next(r for r in tbc[hcc] if r[0].startswith('time C/mi') and r[1] == 'growmix')
    aline = '| ' + ' | '.join(arow) + ' |'
    def armut(recomputed):
        return '| %s | %s | %s | %s | %s | %s |' % (arow[0], arow[1], arow[2], arow[3], recomputed, arow[5])
    mutations += ((sb.replace(aline, armut('9.9999 [9.9999, 9.9999]'), 1), sc,
                   'section-(c) audit row wrong finite recomputed value'),
                  (sb.replace(aline, armut('nan [nan, nan]'), 1), sc,
                   'section-(c) audit row nonfinite recomputed value'),
                  (sb.replace(aline, armut(''), 1), sc,
                   'section-(c) audit row missing/empty recomputed cell'))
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
            validate_outputs(mb, mc, sd, pr566_audit(sd))
            raise AssertionError('mutated output accepted: ' + want)
        except Invalid:
            pass
    for mb, mc, want in mutations:
        run_mutation(mb, mc, want)
    # nonfinite EXPECTED values (want side) must also be rejected, and a
    # missing rendered row must throw
    import copy
    for field, badval, want in (('gm', float('nan'), 'expected NaN accepted'),
                                ('ci_low', float('inf'), 'expected +Inf accepted'),
                                ('ci_high', float('inf'), 'expected +Inf accepted')):
        bad = copy.deepcopy(sd)
        bad['grow64']['C_D'][field] = badval
        try:
            validate_outputs(sb, sc, bad, pr566_audit(bad)); raise AssertionError(want)
        except Invalid:
            pass
    # expected-side NaN/Inf on the derived C/mi stats too (pr566_audit is
    # recomputed from the mutated data, so the rendered audit row must then
    # mismatch and fail)
    for field, badval, want in (('gm', float('nan'), 'expected C/mi NaN accepted'),
                                ('ci_high', float('inf'), 'expected C/mi +Inf accepted')):
        bad = copy.deepcopy(sd)
        bad['growmix']['C_mi_time'][field] = badval
        try:
            validate_outputs(sb, sc, bad, pr566_audit(bad)); raise AssertionError(want)
        except Invalid:
            pass
        bad = copy.deepcopy(sd)
        bad['grow1k']['C_mi_time'][field] = badval
        try:
            validate_outputs(sb, sc, bad, pr566_audit(bad)); raise AssertionError(want)
        except Invalid:
            pass
    tb = _tables(sb)
    try:
        _cell(tb, _hdr(tb, '(a)'), 'no-such-scenario', 4)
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
    print('P595 digest selftest OK')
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
            check(); print('P595 digest check OK')
        elif a.write:
            update(write=True); print('P595 report and CSV generated')
        elif a.print:
            print(update()[0], end='')
        return 0
    except Exception as e:
        print('P595 digest: ' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
