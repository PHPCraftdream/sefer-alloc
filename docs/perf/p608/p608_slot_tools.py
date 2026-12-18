#!/usr/bin/env python3
"""P608 production-default remeasure slot validator / reducer / selftest.

Task #508 (parent #502); design docs/perf/P608_SMALL_RSS_PRODUCTION_REMEASURE_
DESIGN.md; slot docs/perf/p608/p608_slot.yml (manual-dispatch only; DOCS-TREE
ONLY until an owner copies it over a disposable workflow). Standard library
only; no cargo, no measurements, no network. Run with `python -B -I`.

Subcommands:
  validate --dir TARGET
      Fail-closed validation of one collected run directory (target/p608 on
      the slot runner, or any directory holding order.txt, journal.jsonl,
      features.txt, cargo-production-line.txt, commit.txt, tree.txt and
      cargo-lock.sha256). Checks the exact P583-shape serial ABBA grid
      (7 scenarios x 7 rounds x two blocks x 4 records = 392), record schema
      and finite numbers, and the design SS3.3 post-dispatch oracle: identity
      features must be exactly `production`, the Cargo.toml `production`
      bundle must include `compact-segment-prefix`, and EVERY sefer record
      must carry the compact-on payload start 8192 B. A payload start of
      270336 B means the arm was NOT built as the current default: the run is
      VOID and validation exits non-zero.
  reduce --dir TARGET
      Validate, then print the P583-semantics reduction: per-scenario,
      per-comparator time GM of per-round block-mean ratios with a 95%
      Student-t interval on the log ratios (df=6, tcrit=2.447) — reported
      INFORMATIONALLY only (design SS2.4: card 164 is a memory-only card) —
      plus RSS medians and the dual memory rule (breach iff median ratio
      > 1.10 AND median delta > 64 MiB, design SS2.3, exact rational
      comparison), the SS2.5 outcome letter (A/B/C) per the `mi` comparator
      (`sys` is context only and never gates). Time parity is NOT claimed.
  --selftest
      Dual-rule exact-boundary checks (both thresholds reachable from below
      and above), round-statistics checks, strict-JSON rejection checks, and
      the committed synthetic fixtures in fixtures/ run end to end: a passing
      run (outcome A), a breaching run (outcome B) and an oracle-void run
      (VOID), plus tampered-record rejection. Touches no repository result
      file and runs no binary.

Every deviation exits non-zero. Nothing here fabricates a missing value.
"""

import argparse
import json
import math
import pathlib
import re
import statistics
import sys

# ---- preregistered constants (design SS2; formulas match p593_results_digest
# ---- exactly; do not edit without a new preregistration) ----
SCENARIOS = ('grow64', 'grow1k', 'growmix', 'regrow', 'large', 'wild', 'phase')
COMPS = ('mi', 'sys')
ARMS = {'mi': ('sefer', 'mi', 'mi', 'sefer'), 'sys': ('sefer', 'sys', 'sys', 'sefer')}
RECORDS_PER_SCENARIO = 56          # 7 rounds x 2 blocks x 4 records
N_RECORDS = RECORDS_PER_SCENARIO * len(SCENARIOS)  # 392
TCRIT_DF6 = 2.447                  # 95% Student-t, df=6
MIB = 1024 * 1024
RATIO_MAX = 1.10                   # dual rule, part 1 (design SS2.3)
DELTA_MAX = 64 * 1024 * 1024       # dual rule, part 2, in bytes
# ---- design SS3.3 oracle constants ----
FEATURES = 'production'            # the only allowed identity feature string
COMPACT_FEATURE = 'compact-segment-prefix'   # must be inside Cargo.toml bundle
PAYLOAD_START_COMPACT = 8192       # compact-on sefer records (post-PR 566)
PAYLOAD_START_PRE566 = 270336      # pre-#566 default => run VOID
PREV_BREACHING_SCENARIOS = ('grow64', 'growmix', 'regrow')  # P419/P595/P593
HEX40 = 40
HEX64 = 64
WINPATH = re.compile(r'(?<![A-Za-z0-9])[A-Za-z]:[/\\][A-Za-z]')

DIR_FILES = ('order.txt', 'journal.jsonl', 'features.txt',
             'cargo-production-line.txt', 'commit.txt', 'tree.txt',
             'cargo-lock.sha256')


class Invalid(ValueError):
    def __init__(self, reason):
        super().__init__(reason)


class Void(Exception):
    """Design SS3.3 oracle failure: the run cannot prove its arm is the
    current default; every derived number is void."""


def _pairs_no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise Invalid('duplicate JSON key: ' + k)
        d[k] = v
    return d


def strict_json(data):
    """Fail-closed JSON parse: rejects duplicate keys at any depth, the
    NaN/Infinity/-Infinity literals, and numbers that overflow to nonfinite."""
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
            for y in x.values():
                scan(y)
        elif isinstance(x, list):
            for y in x:
                scan(y)
    scan(v)
    return v


# ------------------------------------------------------------------ identity
def _read_text(d, name):
    data = (d / name).read_bytes()
    if b'\r' in data:
        raise Invalid('CR byte in %s' % name)
    if WINPATH.search(data.decode('utf-8', 'replace')):
        raise Invalid('machine path in %s' % name)
    return data.decode('utf-8')


def load_identity(d):
    for name in DIR_FILES:
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    ident = {}
    ident['features'] = _read_text(d, 'features.txt').strip()
    if ident['features'] != FEATURES:
        raise Void('identity features %r != %r' % (ident['features'], FEATURES))
    line = _read_text(d, 'cargo-production-line.txt').strip()
    if not line.startswith('production = [') or not line.endswith(']'):
        raise Invalid('cargo-production-line.txt is not the verbatim '
                      '`production = [...]` line')
    if COMPACT_FEATURE not in line:
        raise Void('Cargo.toml production bundle lacks %s at the slot commit'
                   % COMPACT_FEATURE)
    ident['cargo_production_line'] = line
    for key, width in (('commit', HEX40), ('tree', HEX40)):
        val = _read_text(d, key + '.txt').strip()
        if len(val) != width or any(c not in '0123456789abcdef' for c in val):
            raise Invalid('%s.txt is not a %d-hex git id' % (key, width))
        ident[key] = val
    lock = _read_text(d, 'cargo-lock.sha256').split()
    if len(lock) != 2 or len(lock[0]) != HEX64 or any(
            c not in '0123456789abcdef' for c in lock[0]) or lock[1] != 'Cargo.lock':
        raise Invalid('cargo-lock.sha256 is not `sha256sum Cargo.lock` output')
    ident['cargo_lock_sha256'] = lock[0]
    return ident


# ------------------------------------------------------------------ records
def load_records(journal_lines, order_lines, features):
    """P583 order/journal validation; returns ordered clean records.
    `features` is the identity feature string; the design SS3.3 record-level
    oracle (compact-on payload start) is enforced for sefer records."""
    if len(order_lines) != len(journal_lines):
        raise Invalid('order/journal row count mismatch: %d vs %d'
                      % (len(order_lines), len(journal_lines)))
    if len(journal_lines) != N_RECORDS:
        raise Void('expected %d records, got %d' % (N_RECORDS, len(journal_lines)))
    want_cp = ('compact-on', True, True, PAYLOAD_START_COMPACT)
    if features != FEATURES:
        want_cp = ('compact-off', False, False, PAYLOAD_START_PRE566)
    rows = []
    for i, line in enumerate(journal_lines):
        fields = order_lines[i].split('\t')
        scenario = SCENARIOS[i // RECORDS_PER_SCENARIO]
        rd, block_index, pos = (i % 56) // 8, (i % 8) // 4, (i % 4) + 1
        comp = (('mi', 'sys') if rd % 2 == 0 else ('sys', 'mi'))[block_index]
        arm = ARMS[comp][pos - 1]
        if fields != [comp, str(rd), str(pos), arm]:
            raise Invalid('expected block order at %s round %d: %s position %d %s'
                          % (scenario, rd, comp, pos, arm))
        r = strict_json(line)
        if not isinstance(r, dict) or r.get('scenario') != scenario or r.get('arm') != arm:
            raise Invalid('arm/scenario mismatch at record %d' % (i + 1))
        if r.get('round') != rd or r.get('block') != comp or r.get('position') != pos:
            raise Invalid('journal order mismatch at record %d' % (i + 1))
        if r.get('seed') != 1 or r.get('scale') != 1:
            raise Invalid('seed/scale mismatch at record %d' % (i + 1))
        if type(r.get('ops')) is not int or r['ops'] <= 0:
            raise Invalid('invalid ops at record %d' % (i + 1))
        ns = r.get('ns_per_op')
        if type(ns) not in (int, float) or not math.isfinite(ns) or ns <= 0:
            raise Invalid('invalid ns_per_op at record %d' % (i + 1))
        if type(r.get('peak_rss')) is not int or r['peak_rss'] <= 0:
            raise Invalid('peak_rss must be positive integer at record %d' % (i + 1))
        if type(r.get('checksum')) is not int or r['checksum'] < 0:
            raise Invalid('invalid checksum at record %d' % (i + 1))
        if type(r.get('smaps_errors')) is not int or r['smaps_errors'] != 0:
            raise Invalid('smaps_errors must be zero at record %d' % (i + 1))
        cp = r.get('compact_prefix')
        if not isinstance(cp, dict) or (cp.get('binary_mode'), cp.get('feature_enabled'),
                                        cp.get('effective_compact'),
                                        cp.get('payload_start_bytes'),
                                        cp.get('expected_payload_start_bytes')) != want_cp + (want_cp[3],):
            if arm == 'sefer':
                raise Void('compact activation mismatch at sefer record %d: '
                           'payload start %r, expected %d (design SS3.3: a '
                           'payload start of %d means the arm was NOT built '
                           'as the current default)'
                           % (i + 1, cp.get('payload_start_bytes')
                              if isinstance(cp, dict) else cp,
                              PAYLOAD_START_COMPACT, PAYLOAD_START_PRE566))
            raise Invalid('compact activation mismatch at record %d' % (i + 1))
        rows.append(r)
    for scenario in SCENARIOS:
        sr = [x for x in rows if x['scenario'] == scenario]
        if len(sr) != RECORDS_PER_SCENARIO:
            raise Invalid('scenario cardinality: ' + scenario)
        for arm in ('sefer', 'mi', 'sys'):
            if len({x['ops'] for x in sr if x['arm'] == arm}) != 1 or \
               len({x['checksum'] for x in sr if x['arm'] == arm}) != 1:
                raise Invalid('ops/checksum disagreement within %s/%s' % (scenario, arm))
    return rows


# ------------------------------------------------------ reduction (P583 form)
def round_stats(a, b):
    """a/b: per-round mean(a)/mean(b), GM of 7, 95% t interval on log ratios
    (df=6). Verbatim P583/P593 estimator; time is informational only."""
    ratios = [sum(a[i]) / len(a[i]) / (sum(b[i]) / len(b[i])) for i in range(7)]
    logs = [math.log(x) for x in ratios]
    m = statistics.mean(logs)
    half = TCRIT_DF6 * statistics.stdev(logs) / math.sqrt(7)
    return {'ratios': ratios, 'gm': math.exp(m),
            'ci_low': math.exp(m - half), 'ci_high': math.exp(m + half),
            'median': statistics.median(ratios)}


def memory(a, b):
    """Dual rule on medians; even counts use the doubled-median exact form.
    Verbatim p593_results_digest.py formulas (exact rational comparison, no
    float threshold drift): breach iff median ratio > 1.10 AND signed median
    delta > 64 MiB."""
    def med(xs):
        s = sorted(xs)
        n = len(s)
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
            mem = memory([x['peak_rss'] for x in a], [x['peak_rss'] for x in b])
            cell[comp] = {'time': st, 'rss': mem}
        out[scenario] = cell
    return out


def outcome(results):
    """Design SS2.5 outcome letter, gated by `mi` ONLY (`sys` is context)."""
    breached = [s for s in SCENARIOS if results[s]['mi']['rss']['breach']]
    if not breached:
        return 'A', breached
    if all(s in breached for s in PREV_BREACHING_SCENARIOS):
        return 'B', breached
    return 'C', breached


# ----------------------------------------------------------------- rendering
def render(ident, results):
    letter, breached = outcome(results)
    lines = ['# P608 reduction (generated by p608_slot_tools.py; no result file touched)', '',
             'identity: commit %s tree %s features `%s` cargo-lock sha256 %s'
             % (ident['commit'], ident['tree'], ident['features'], ident['cargo_lock_sha256']),
             'oracle: sefer payload start %d B (compact-on, current default) OK' % PAYLOAD_START_COMPACT,
             'time columns are INFORMATIONAL ONLY (design SS2.4); the verdict is the',
             'dual memory rule on `mi` (ratio > 1.10 AND delta > 64 MiB, SS2.3);',
             '`sys` is context and never gates (SS2.3.1).', '',
             '| scenario | comparator | time GM [95% CI] (info) | sefer median RSS / comparator median RSS (bytes) | RSS ratio | delta (MiB) | memory verdict |',
             '|---|---|---|---|---:|---:|---|']
    for s in SCENARIOS:
        for comp in COMPS:
            t = results[s][comp]['time']
            m = results[s][comp]['rss']
            lines.append('| %s | %s | %.4f [%.4f, %.4f] | %.0f / %.0f | %.4f | %+.1f | %s |'
                         % (s, comp, t['gm'], t['ci_low'], t['ci_high'],
                            m['a'], m['b'], m['ratio'], m['delta_bytes'] / MIB,
                            'BREACH' if m['breach'] else 'no breach'))
    lines += ['', 'outcome (SS2.5): %s' % letter]
    if letter == 'A':
        lines.append('no scenario breaches the dual rule vs mi; the "current default violates" premise is FALSE post-#566 (design SS2.5 A).')
    elif letter == 'B':
        lines.append('current default violates in %s; proceed to #502 causal diagnostics scoped by design SS3.4; no code change (design SS2.5 B).' % ', '.join(breached))
    else:
        remitted = [s for s in PREV_BREACHING_SCENARIOS if s not in breached]
        lines.append('partial: breach in %s; remitted: %s; #502 scope shrinks to the breaching set (design SS2.5 C).' % (', '.join(breached), ', '.join(remitted) or 'none'))
    return '\n'.join(lines) + '\n'


# ----------------------------------------------------------------- CLI modes
def collect(d):
    d = pathlib.Path(d)
    ident = load_identity(d)
    journal = _read_text(d, 'journal.jsonl').splitlines()
    order = _read_text(d, 'order.txt').splitlines()
    rows = load_records(journal, order, ident['features'])
    return ident, reduce_run(rows)


def run_validate(d):
    ident, results = collect(d)
    letter, breached = outcome(results)
    print('validate OK: 392 records, 7 scenarios, features `%s`, '
          'sefer payload start %d B (compact-on)' % (ident['features'], PAYLOAD_START_COMPACT))
    for s in SCENARIOS:
        m = results[s]['mi']['rss']
        print('  %-8s mi: ratio %.4f delta %+.1f MiB -> %s'
              % (s, m['ratio'], m['delta_bytes'] / MIB,
                 'BREACH' if m['breach'] else 'no breach'))
    print('  sys recorded as context only (never gates)')
    print('outcome (SS2.5): %s' % letter)
    return 0


def run_reduce(d):
    ident, results = collect(d)
    sys.stdout.write(render(ident, results))
    return 0


# ------------------------------------------------------------------ selftest
FIXTURES = pathlib.Path(__file__).resolve().parent / 'fixtures'


def fixture_rows(name, features=FEATURES):
    text = (FIXTURES / (name + '.jsonl')).read_bytes().decode('utf-8')
    lines = text.splitlines()
    order = []
    for i in range(len(lines)):
        rd, block_index, pos = (i % 56) // 8, (i % 8) // 4, (i % 4) + 1
        comp = (('mi', 'sys') if rd % 2 == 0 else ('sys', 'mi'))[block_index]
        scenario = SCENARIOS[i // RECORDS_PER_SCENARIO]
        arm = ARMS[comp][pos - 1]
        order.append('\t'.join([comp, str(rd), str(pos), arm]))
    return load_records(lines, order, features)


def selftest():
    # dual rule exact boundaries: both constants reachable from below and above
    assert not memory([1100 * MIB, 1100 * MIB], [1000 * MIB])['breach'], \
        'ratio exactly 1.10 must not breach'
    assert memory([1100 * MIB, 1100 * MIB + 1], [1000 * MIB])['breach'], \
        'just above 1.10 must breach'
    assert not memory([164 * MIB, 164 * MIB], [100 * MIB, 100 * MIB])['breach'], \
        'delta exactly 64 MiB must not breach'
    assert memory([164 * MIB, 164 * MIB + 1], [100 * MIB, 100 * MIB])['breach'], \
        'just above 64 MiB must breach'
    # round statistics on a synthetic deck
    a = [[10.0 + rd] * 2 for rd in range(7)]
    b = [[10.0] * 2 for _ in range(7)]
    st = round_stats(a, b)
    assert abs(st['gm'] - math.exp(statistics.mean(math.log(1 + rd / 10)
               for rd in range(7)))) < 1e-12
    assert st['ci_low'] < st['gm'] < st['ci_high']
    b2 = [[(10.0 + rd) / 2] * 2 for rd in range(7)]
    assert abs(round_stats(a, b2)['gm'] - 2.0) < 1e-9
    # strict_json rejects duplicate keys and every nonfinite constant
    strict_json(b'{"a": 1}')
    strict_json('{"a": [1, {"b": null, "c": true}]}')
    for bad in (b'{"a": 1, "a": 2}', b'{"a": NaN}', b'{"a": Infinity}',
                b'{"a": -Infinity}', b'{"a": 1e999}', 'not json'):
        try:
            strict_json(bad)
            raise AssertionError('strict_json accepted: ' + repr(bad))
        except Invalid:
            pass
    # committed synthetic fixtures: outcomes A, B and VOID are all reachable
    ident_like = {'commit': '0' * HEX40, 'tree': '0' * HEX40,
                  'features': FEATURES, 'cargo_lock_sha256': '0' * HEX64}
    rows = fixture_rows('pass')
    res = reduce_run(rows)
    letter, breached = outcome(res)
    assert letter == 'A' and not breached, 'pass fixture must be outcome A'
    text = render(ident_like, res)
    assert 'outcome (SS2.5): A' in text and 'BREACH' not in text
    rows = fixture_rows('breach')
    res = reduce_run(rows)
    letter, breached = outcome(res)
    assert letter == 'B', 'breach fixture must be outcome B'
    assert set(breached) == set(PREV_BREACHING_SCENARIOS), breached
    text = render(ident_like, res)
    for s in PREV_BREACHING_SCENARIOS:
        assert res[s]['mi']['rss']['breach'] and res[s]['sys']['rss']['breach'] is not None
    assert 'outcome (SS2.5): B' in text
    # oracle VOID: identical records but payload start 270336 (pre-#566 default)
    try:
        fixture_rows('void')
        raise AssertionError('void fixture accepted: oracle did not fire')
    except Void as e:
        assert str(PAYLOAD_START_PRE566) in str(e), str(e)
    # outcome C reachability without a third fixture: breach in grow64 only
    rows_c = [dict(x) for x in fixture_rows('pass')]
    for x in rows_c:
        if x['scenario'] == 'grow64' and x['arm'] == 'sefer':
            x['peak_rss'] = int(x['peak_rss'] * 1.5)
    res = reduce_run(rows_c)
    letter, breached = outcome(res)
    assert letter == 'C' and breached == ['grow64'], (letter, breached)
    # tamper: a zero peak_rss record is rejected
    bad = [json.loads(l) for l in (FIXTURES / 'pass.jsonl').read_text(encoding='utf-8').splitlines()]
    bad[0]['peak_rss'] = 0
    try:
        load_records([json.dumps(x) for x in bad], _order_for(len(bad)), FEATURES)
        raise AssertionError('zero peak_rss accepted')
    except Invalid as e:
        assert 'peak_rss' in str(e), str(e)
    print('P608 slot tools selftest OK')
    return 0


def _order_for(n):
    order = []
    for i in range(n):
        rd, block_index, pos = (i % 56) // 8, (i % 8) // 4, (i % 4) + 1
        comp = (('mi', 'sys') if rd % 2 == 0 else ('sys', 'mi'))[block_index]
        arm = ARMS[comp][pos - 1]
        order.append('\t'.join([comp, str(rd), str(pos), arm]))
    return order


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--selftest', action='store_true')
    sub = p.add_subparsers(dest='mode')
    v = sub.add_parser('validate')
    v.add_argument('--dir', required=True)
    r = sub.add_parser('reduce')
    r.add_argument('--dir', required=True)
    a = p.parse_args()
    try:
        if a.selftest:
            return selftest()
        if a.mode == 'validate':
            return run_validate(a.dir)
        return run_reduce(a.dir)
    except Void as e:
        print('P608 slot tools: VOID (design SS3.3 oracle failed): ' + str(e),
              file=sys.stderr)
        return 3
    except Exception as e:
        print('P608 slot tools: ' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
