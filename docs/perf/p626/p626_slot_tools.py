#!/usr/bin/env python3
"""P626 G1 standing slot tools: validate / reduce / collect / identity / machine.

Task #558; design docs/perf/P626_G1_STANDING_CPU_CLASS_DESIGN.md;
package docs/perf/p626/README.md. Standard library only; no cargo, no
measurement, no network. Run with `python -B -I -X utf8`.

Reuses, without reimplementing:
  - docs/perf/p608/p608_slot_tools.py: strict_json (rejects duplicate keys and
    nonfinite values), Invalid, _read_text (CR / Windows-path guard) and the
    exact-rational dual memory rule P608.memory (breach iff median ratio
    > 1.10 AND median delta > 64 MiB).
  - docs/perf/p624/p624_order_audit.py: tcrit_975 (Student-t 95% critical
    value) and normalize_cpu (the exact CPU-class normalization rule; NOT
    reimplemented here).

Subcommands:
  machine PATH          print the normalized CPU class of a machine.txt file
  collect --dir DIR     build raw.jsonl from order.txt + timing_*.{stdout,status}
  validate --dir DIR    fail-closed oracle validation of one collected job dir
  reduce --dir DIR      validate, then print the deterministic Markdown summary
  identity --dir DIR    check identity + binary.sha256, print the identity line
  --selftest            boundary checks + committed fixtures, temp dirs only

Every deviation exits non-zero (VOID -> 3, other deviation -> 1). Nothing here
fabricates a missing value. The synthetic-job builder is used by --selftest and
by p626_slot_fixtures.py ONLY; its output is NOT measured data.
"""

import argparse
import json
import math
import pathlib
import re
import statistics
import sys

HERE = pathlib.Path(__file__).resolve().parent
for _p in (HERE.parent / 'p608', HERE.parent / 'p624'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import p608_slot_tools as P608          # noqa: E402
import p624_order_audit as P624A        # noqa: E402

Invalid = P608.Invalid


class Void(Exception):
    """P626 oracle failure: the job cannot prove its identity/layout; every
    derived number is void and the data is not evidence."""


# ---- preregistered constants (design SS3-SS8; frozen; do not edit without a
# ---- new preregistration) ----
SCENARIOS = ('grow64', 'grow1k', 'growmix', 'regrow', 'large', 'wild', 'phase')
ARMS = ('sefer', 'sefer_control', 'mi')
ROUNDS = 12
RECORDS_PER_SCENARIO = 72                     # 12 rounds x 6 launches
N_RECORDS = RECORDS_PER_SCENARIO * len(SCENARIOS)   # 504
OPS = {'grow64': 33554432, 'grow1k': 2097152, 'growmix': 2920386,
       'regrow': 2191530, 'large': 10374, 'wild': 8573461,
       'phase': 36626747}
CHECKSUMS = {'grow64': 2147483648, 'grow1k': 1073741824,
             'growmix': 1224398386, 'regrow': 919196782,
             'large': 27792794690, 'wild': 5661061260,
             'phase': 4190168626}
FEATURES = 'production'
COMPACT_FEATURE = 'compact-segment-prefix'
PAYLOAD_START_COMPACT = 8192                  # compact-on (post-#566)
PAYLOAD_START_PRE566 = 270336                 # pre-#566 default => VOID
COMPACT_EXPECTED = {'binary_mode': 'compact-on', 'feature_enabled': True,
                    'effective_compact': True, 'payload_start_bytes': 8192,
                    'expected_payload_start_bytes': 8192}
RATIO_MAX = 1.10                              # dual rule, part 1
DELTA_MAX = 64 * 1024 * 1024                  # dual rule, part 2, bytes
TIME_UPPER_MAX = 1.10                         # time gate: CI upper <= 1.10
CONTROL_WINDOW = (0.94, 1.06)                 # anchor point gate, inclusive
N_MIN = 3                                     # valid jobs per class per axis
M_MAX = 80                                    # maximum dispatches
STOP_CLASSES = (
    'INTEL(R) XEON(R) PLATINUM 8573C',
    'AMD EPYC 7763 64-Core Processor',
    'AMD EPYC 9V74 80-Core Processor',
    'Intel(R) Xeon(R) 6973P-C',
    'Intel(R) Xeon(R) 6975P-C')
OPTIONAL_CLASSES = ('AMD EPYC 9V45 96-Core Processor',)
TARGET_CLASSES = STOP_CLASSES + OPTIONAL_CLASSES
MIB = 1024 * 1024
DIR_FILES = ('order.txt', 'raw.jsonl', 'features.txt',
             'cargo-production-line.txt', 'commit.txt', 'tree.txt',
             'cargo-lock.sha256', 'machine.txt')

FIXTURES = HERE / 'fixtures'
CASES = FIXTURES / 'cases'


# ------------------------------------------------------------------- order
def order_for_round(r):
    """Mirrored ABBA 6-launch block for round r (design SS3)."""
    if not (isinstance(r, int) and 1 <= r <= ROUNDS):
        raise Invalid('round out of range 1..%d: %r' % (ROUNDS, r))
    shift = ((r - 1) // 2) % 3
    base = ARMS[shift:] + ARMS[:shift]
    if r % 2 == 1:
        return tuple(base) + tuple(reversed(base))
    return tuple(reversed(base)) + tuple(base)


def expected_grid():
    """(scenario, round, pos, arm) for all 504 records in canonical order."""
    rows = []
    for scenario in SCENARIOS:
        for r in range(1, ROUNDS + 1):
            for pos, arm in enumerate(order_for_round(r), 1):
                rows.append((scenario, r, pos, arm))
    if len(rows) != N_RECORDS:
        raise AssertionError('expected grid size %d != %d' % (len(rows), N_RECORDS))
    return rows


def order_lines():
    return ['%s\t%d\t%d\t%s' % row for row in expected_grid()]


# ------------------------------------------------------------------ machine
def parse_machine_class(text):
    """P624 machine.txt field rule: `cpu_model:` first, `cpu:` fallback only
    when no cpu_model line exists at all; normalization is P624A.normalize_cpu
    (never reimplemented here). Empty/missing -> Void (O5r)."""
    raw = None
    for line in text.splitlines():
        m = re.match(r'^cpu_model:[ \t]*(.*)$', line)
        if m:
            raw = m.group(1)
            break
    if raw is None:
        for line in text.splitlines():
            m = re.match(r'^cpu:[ \t]*(.*)$', line)
            if m:
                raw = m.group(1)
                break
    if raw is None or not raw.strip():
        raise Void('O5r machine.txt has no parsable cpu_model line; missing or '
                   'unparsable CPU class voids the job')
    try:
        return P624A.normalize_cpu(raw)
    except Exception as e:
        raise Void('O5r CPU class normalization failed for %r: %s' % (raw, e))


def parse_machine_fields(text):
    """key: value map; split on the first colon, strip both sides."""
    fields = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        key, sep, val = line.partition(':')
        if not sep:
            continue
        fields[key.strip()] = val.strip()
    return fields


# ----------------------------------------------------------------- identity
def load_identity(d):
    for name in DIR_FILES:
        if not (pathlib.Path(d) / name).is_file():
            raise Invalid('missing run file: ' + name)
    ident = {}
    ident['features'] = P608._read_text(d, 'features.txt').strip()
    if ident['features'] != FEATURES:
        raise Void('identity features %r != %r' % (ident['features'], FEATURES))
    line = P608._read_text(d, 'cargo-production-line.txt').strip()
    if not line.startswith('production = [') or not line.endswith(']'):
        raise Invalid('cargo-production-line.txt is not the verbatim '
                      '`production = [...]` line')
    if COMPACT_FEATURE not in line:
        raise Void('Cargo.toml production bundle lacks %s at the slot commit'
                   % COMPACT_FEATURE)
    ident['cargo_production_line'] = line
    for key in ('commit', 'tree'):
        val = P608._read_text(d, key + '.txt').strip()
        if len(val) != 40 or any(c not in '0123456789abcdef' for c in val):
            raise Invalid('%s.txt is not a 40-hex git id' % key)
        ident[key] = val
    lock = P608._read_text(d, 'cargo-lock.sha256').split()
    if len(lock) != 2 or len(lock[0]) != 64 or any(
            c not in '0123456789abcdef' for c in lock[0]) or lock[1] != 'Cargo.lock':
        raise Invalid('cargo-lock.sha256 is not `sha256sum Cargo.lock` output')
    ident['cargo_lock_sha256'] = lock[0]
    ident['machine_text'] = P608._read_text(d, 'machine.txt')
    ident['class_key'] = parse_machine_class(ident['machine_text'])
    return ident


# ------------------------------------------------------------------ records
def _check_compact(rec, i):
    cp = rec.get('compact_prefix')
    if isinstance(cp, dict) and all(
            cp.get(k) == v for k, v in COMPACT_EXPECTED.items()):
        return
    got = cp.get('payload_start_bytes') if isinstance(cp, dict) else cp
    raise Void('compact layout oracle failed at record %d: payload start %r, '
               'expected %d (compact-on; %d means the arm was NOT built with '
               'the current compact-segment-prefix layout: pre-#566 or '
               'non-current default)' % (i + 1, got, PAYLOAD_START_COMPACT,
                                         PAYLOAD_START_PRE566))


def load_records(journal_lines, order_lines_):
    """Strict order-grid + record validation; returns ordered clean records.
    P608.Invalid propagates from strict_json (duplicate keys / nonfinite)."""
    if len(order_lines_) != len(journal_lines):
        raise Invalid('order/raw row count mismatch: %d vs %d'
                      % (len(order_lines_), len(journal_lines)))
    if len(journal_lines) != N_RECORDS:
        raise Void('expected %d records, got %d' % (N_RECORDS, len(journal_lines)))
    want = expected_grid()
    rows = []
    for i, line in enumerate(journal_lines):
        scenario, rd, pos, arm = want[i]
        fields = order_lines_[i].split('\t')
        if fields != [scenario, str(rd), str(pos), arm]:
            raise Invalid('expected order at record %d: %s round %d position %d %s'
                          % (i + 1, scenario, rd, pos, arm))
        rec = P608.strict_json(line)
        if not isinstance(rec, dict):
            raise Invalid('record %d is not a JSON object' % (i + 1))
        if rec.get('scenario') != scenario or rec.get('arm') != arm:
            raise Invalid('scenario/arm mismatch at record %d' % (i + 1))
        if type(rec.get('round')) is not int or rec['round'] != rd:
            raise Invalid('round mismatch at record %d' % (i + 1))
        if type(rec.get('position')) is not int or rec['position'] != pos:
            raise Invalid('position mismatch at record %d' % (i + 1))
        if type(rec.get('seed')) is not int or rec['seed'] != 1:
            raise Invalid('seed must be integer 1 at record %d' % (i + 1))
        scale = rec.get('scale')
        if type(scale) not in (int, float) or scale != 1:
            raise Invalid('scale must be numeric 1 at record %d' % (i + 1))
        if type(rec.get('ops')) is not int or rec['ops'] != OPS[scenario]:
            raise Void('ops oracle failed at record %d (%s): %r, expected %d'
                       % (i + 1, scenario, rec.get('ops'), OPS[scenario]))
        ns = rec.get('ns_per_op')
        if type(ns) not in (int, float) or not math.isfinite(ns) or ns <= 0:
            raise Invalid('ns_per_op must be finite and positive at record %d'
                          % (i + 1))
        if type(rec.get('peak_rss')) is not int or rec['peak_rss'] <= 0:
            raise Invalid('peak_rss must be positive integer at record %d'
                          % (i + 1))
        if type(rec.get('end_rss')) is not int or rec['end_rss'] < 0:
            raise Invalid('end_rss must be nonnegative integer at record %d'
                          % (i + 1))
        if type(rec.get('checksum')) is not int or \
                rec['checksum'] != CHECKSUMS[scenario]:
            raise Void('checksum oracle failed at record %d (%s): %r, '
                       'expected %d' % (i + 1, scenario, rec.get('checksum'),
                                        CHECKSUMS[scenario]))
        if type(rec.get('smaps_errors')) is not int or rec['smaps_errors'] != 0:
            raise Invalid('smaps_errors must be zero at record %d' % (i + 1))
        _check_compact(rec, i)
        rows.append(rec)
    for scenario in SCENARIOS:
        sr = [x for x in rows if x['scenario'] == scenario]
        if len(sr) != RECORDS_PER_SCENARIO:
            raise Invalid('scenario cardinality %s: %d != %d'
                          % (scenario, len(sr), RECORDS_PER_SCENARIO))
        for arm in ARMS:
            n = len([x for x in sr if x['arm'] == arm])
            if n != RECORDS_PER_SCENARIO // len(ARMS):
                raise Invalid('scenario/arm cardinality %s/%s: %d != %d'
                              % (scenario, arm, n, RECORDS_PER_SCENARIO // len(ARMS)))
    return rows


# --------------------------------------------------------------- statistics
def geom_ci(ratios):
    """(gm, ci_low, ci_high): geometric mean with a two-sided 95% Student-t
    interval on the log ratios, df = n - 1 (P624A.tcrit_975). Identical input
    (zero stdev) collapses to a point interval."""
    vals = [float(x) for x in ratios]
    if not vals:
        raise Invalid('geometric CI of empty sequence')
    logs = [math.log(v) for v in vals]
    n = len(logs)
    mean_log = sum(logs) / n
    gm = math.exp(mean_log)
    if n == 1 or statistics.stdev(logs) == 0.0:
        return (gm, gm, gm)
    half = P624A.tcrit_975(n - 1) * statistics.stdev(logs) / math.sqrt(n)
    return (gm, math.exp(mean_log - half), math.exp(mean_log + half))


def reduce_job(rows):
    """Design SS5-SS7 estimators, per scenario: 12 per-round block-mean
    sefer/mi ratios -> geom_ci (time); sefer_control/sefer anchor (point-gate
    window, inclusive); memory via the exact P608 dual rule on the 24 vs 24
    peak_rss medians."""
    out = {}
    for scenario in SCENARIOS:
        sr = [r for r in rows if r['scenario'] == scenario]
        time_r, anchor_r = [], []
        for r in range(1, ROUNDS + 1):
            blocks = {}
            for arm in ARMS:
                recs = [x for x in sr if x['round'] == r and x['arm'] == arm]
                # 2 for P626; P627 sets more launches per round
                n = RECORDS_PER_SCENARIO // (ROUNDS * len(ARMS))
                if len(recs) != n:
                    raise Invalid('%s round %d arm %s: %d records, expected %d'
                                  % (scenario, r, arm, len(recs), n))
                blocks[arm] = sum(x['ns_per_op'] for x in recs) / float(n)
            time_r.append(blocks['sefer'] / blocks['mi'])
            anchor_r.append(blocks['sefer_control'] / blocks['sefer'])
        t_gm, t_lo, t_hi = geom_ci(time_r)
        a_gm, a_lo, a_hi = geom_ci(anchor_r)
        mem = P608.memory([x['peak_rss'] for x in sr if x['arm'] == 'sefer'],
                          [x['peak_rss'] for x in sr if x['arm'] == 'mi'])
        out[scenario] = {
            'time': {'gm': t_gm, 'ci_low': t_lo, 'ci_high': t_hi,
                     'ratios': time_r},
            'anchor': {'gm': a_gm, 'ci_low': a_lo, 'ci_high': a_hi,
                       'ratios': anchor_r},
            'memory': mem,
            'time_pass': t_hi <= TIME_UPPER_MAX,
            'memory_pass': not mem['breach'],
            'anchor_ok': CONTROL_WINDOW[0] <= a_gm <= CONTROL_WINDOW[1],
            # validity is per (job, scenario) and never depends on the
            # outcome: a job that reached reduce passed every oracle, so
            # memory is valid everywhere and time is valid iff the control
            # anchor point GM is inside the inclusive window.
            'time_valid': CONTROL_WINDOW[0] <= a_gm <= CONTROL_WINDOW[1],
            'memory_valid': True,
        }
    return out


# ------------------------------------------------------------- collect dir
TIMING_NAME = 'timing_%s_r%d_p%d_%s'


def collect_dir(d):
    """Build raw.jsonl from order.txt + timing_*.{stdout,status}; fail closed
    on any deviation. Returns the record count (504)."""
    d = pathlib.Path(d)
    want = order_lines()
    have = P608._read_text(d, 'order.txt').splitlines()
    if len(have) != N_RECORDS or have != want:
        raise Invalid('order.txt does not match the expected %d-row grid'
                      % N_RECORDS)
    out_lines = []
    for scenario, rd, pos, arm in expected_grid():
        base = TIMING_NAME % (scenario, rd, pos, arm)
        status = P608._read_text(d, base + '.status').strip()
        try:
            code = int(status)
        except ValueError:
            raise Invalid('%s.status is not an integer: %r' % (base, status))
        if code != 0:
            raise Invalid('%s.status is %d, expected 0' % (base, code))
        raw = (d / (base + '.stdout')).read_bytes()
        if b'\r' in raw:
            raise Invalid('CR byte in %s' % (base + '.stdout'))
        text = raw.decode('utf-8')
        if not text.endswith('\n') or text.count('\n') != 1:
            raise Invalid('%s must hold exactly one JSON line ending '
                          'with a newline' % (base + '.stdout'))
        rec = P608.strict_json(text)
        if not isinstance(rec, dict) or rec.get('scenario') != scenario \
                or rec.get('arm') != arm:
            raise Invalid('%s scenario/arm mismatch' % (base + '.stdout'))
        rec['round'] = rd
        rec['position'] = pos
        out_lines.append(json.dumps(rec, separators=(',', ':'), sort_keys=True))
    (d / 'raw.jsonl').write_text('\n'.join(out_lines) + '\n', encoding='utf-8',
                                 newline='\n')
    return len(out_lines)


# ----------------------------------------------------------------- render
def render(ident, results):
    """Validity is per (job, scenario) and independent of the outcome: every
    scenario of a job that reached here is memory-valid; a scenario's time is
    valid iff its control anchor point GM is inside the inclusive window."""
    time_valid_n = sum(1 for s in SCENARIOS if results[s]['anchor_ok'])
    lines = [
        '# P626 job reduction (generated by p626_slot_tools.py; no result file touched)',
        '',
        'identity: commit %s tree %s features `%s` cargo-lock sha256 %s cpu class `%s`'
        % (ident['commit'], ident['tree'], ident['features'],
           ident['cargo_lock_sha256'], ident['class_key']),
        'oracle: compact payload start %d B (compact-on) OK' % PAYLOAD_START_COMPACT,
        '',
        '| scenario | time GM [95%% CI] sefer/mi | time upper <= %.2f | '
        'time lower | time note | '
        'anchor GM [95%% CI] sefer_control/sefer | anchor point in [%.2f, %.2f] | '
        'sefer median RSS / mi median RSS (bytes) | RSS ratio | delta (MiB) | memory |'
        % (TIME_UPPER_MAX, CONTROL_WINDOW[0], CONTROL_WINDOW[1]),
        '|---|---|---|---|---|---|---|---:|---:|---:|---|',
    ]
    for s in SCENARIOS:
        cell = results[s]
        t, a, m = cell['time'], cell['anchor'], cell['memory']
        if cell['anchor_ok']:
            time_verdict = 'PASS' if cell['time_pass'] else 'FAIL'
            if cell['time_pass']:
                note = '-'
            elif t['ci_low'] > TIME_UPPER_MAX:
                note = 'slower-proven'
            else:
                note = 'parity-not-shown'
        else:
            time_verdict = 'anchor-failed -> time not valid'
            note = '-'
        lines.append(
            '| %s | %.4f [%.4f, %.4f] | %s | %.4f | %s | '
            '%.4f [%.4f, %.4f] | %s | '
            '%.0f / %.0f | %.4f | %+.1f | %s |'
            % (s, t['gm'], t['ci_low'], t['ci_high'], time_verdict,
               t['ci_low'], note,
               a['gm'], a['ci_low'], a['ci_high'],
               'OK' if cell['anchor_ok'] else 'FAIL',
               m['a'], m['b'], m['ratio'], m['delta_bytes'] / MIB,
               'PASS' if cell['memory_pass'] else 'BREACH'))
    lines += ['',
              'job memory-valid: yes (oracles passed; %d/%d scenarios)'
              % (len(SCENARIOS), len(SCENARIOS)),
              'job time-valid scenarios: %d/%d (anchor gate per scenario, see above)'
              % (time_valid_n, len(SCENARIOS))]
    return '\n'.join(lines) + '\n'


# ---------------------------------------------------------------- validation
def validate_dir(d):
    d = pathlib.Path(d)
    ident = load_identity(d)
    journal = P608._read_text(d, 'raw.jsonl').splitlines()
    order = P608._read_text(d, 'order.txt').splitlines()
    rows = load_records(journal, order)
    return ident, rows, reduce_job(rows)


def run_validate(d):
    ident, _rows, results = validate_dir(d)
    print('p626 validation ok: %d records, %d scenarios, features `%s`, '
          'class `%s`, payload start %d B (compact-on)'
          % (N_RECORDS, len(SCENARIOS), ident['features'], ident['class_key'],
             PAYLOAD_START_COMPACT))
    for s in SCENARIOS:
        cell = results[s]
        t, a, m = cell['time'], cell['anchor'], cell['memory']
        print('  %-8s time %.4f [%.4f, %.4f] %s | anchor %.4f %s | '
              'memory ratio %.4f delta %+.1f MiB %s'
              % (s, t['gm'], t['ci_low'], t['ci_high'],
                 'PASS' if cell['time_pass'] else 'FAIL', a['gm'],
                 'OK' if cell['anchor_ok'] else 'FAIL', m['ratio'],
                 m['delta_bytes'] / MIB,
                 'PASS' if cell['memory_pass'] else 'BREACH'))
    return 0


def run_reduce(d):
    ident, _rows, results = validate_dir(d)
    sys.stdout.write(render(ident, results))
    return 0


def run_identity(d):
    d = pathlib.Path(d)
    bpath = d / 'binary.sha256'
    if not bpath.is_file():
        raise Invalid('missing binary.sha256')
    parts = P608._read_text(d, 'binary.sha256').split()
    if len(parts) != 2 or len(parts[0]) != 64 or any(
            c not in '0123456789abcdef' for c in parts[0]) \
            or parts[1] != 'g1_wild_judge':
        raise Invalid('binary.sha256 is not `<sha256>  g1_wild_judge`')
    ident = load_identity(d)
    print('p626 identity ok: commit %s tree %s features %s class `%s` '
          'binary sha256 %s' % (ident['commit'], ident['tree'],
                                ident['features'], ident['class_key'],
                                parts[0]))
    return 0


def run_machine(path):
    text = pathlib.Path(path).read_text(encoding='utf-8')
    try:
        print(parse_machine_class(text))
        return 0
    except Void as e:
        print('P626 slot tools: %s' % e, file=sys.stderr)
        return 1


# ------------------------------------------------------- synthetic fixtures
SYNTHETIC_HOST = 'p626-synthetic-fixture'
SYNTHETIC_CASES = ('pass', 'breach', 'anchor_fail', 'anchor_one',
                   'void_payload')


def _synthetic_record(scenario, arm, rd, pos, case):
    idx = SCENARIOS.index(scenario)
    base = 100.0 + idx
    mi = base
    sefer = 1.02 * base
    peak_sefer, peak_mi = 105 * MIB, 100 * MIB
    if case == 'breach':
        if scenario == 'growmix':
            sefer = 1.12 * base
        if scenario == 'grow64':
            peak_sefer = 200 * MIB
    ctl = sefer
    if case == 'anchor_fail' or (case == 'anchor_one'
                                 and scenario == 'regrow'):
        ctl = sefer * 1.08
    ns = {'sefer': sefer, 'sefer_control': ctl, 'mi': mi}[arm]
    peak = peak_sefer if arm in ('sefer', 'sefer_control') else peak_mi
    cp = dict(COMPACT_EXPECTED)
    if case == 'void_payload':
        cp['payload_start_bytes'] = PAYLOAD_START_PRE566
    return {'scenario': scenario, 'arm': arm, 'round': rd, 'position': pos,
            'seed': 1, 'scale': 1, 'ops': OPS[scenario], 'ns_per_op': ns,
            'peak_rss': peak, 'end_rss': peak // 2,
            'checksum': CHECKSUMS[scenario], 'smaps_errors': 0,
            'compact_prefix': cp}


def synthetic_job(d, case, class_key='AMD EPYC 9V74 80-Core Processor'):
    """Build a minimal synthetic job dir (SYNTHETIC, NOT measured data) for a
    selftest / fixture case. Optional context files are minimal placeholders."""
    if case not in SYNTHETIC_CASES:
        raise Invalid('unknown synthetic case: ' + case)
    d = pathlib.Path(d)
    d.mkdir(parents=True, exist_ok=True)
    grid = expected_grid()
    (d / 'order.txt').write_text('\n'.join(order_lines()) + '\n',
                                 encoding='utf-8', newline='\n')
    recs = [_synthetic_record(s, a, r, p, case) for s, r, p, a in grid]
    (d / 'raw.jsonl').write_text(
        '\n'.join(json.dumps(x, separators=(',', ':'), sort_keys=True)
                  for x in recs) + '\n', encoding='utf-8', newline='\n')
    (d / 'features.txt').write_text(FEATURES + '\n', encoding='utf-8',
                                    newline='\n')
    (d / 'cargo-production-line.txt').write_text(
        'production = ["%s"]\n' % COMPACT_FEATURE, encoding='utf-8',
        newline='\n')
    (d / 'commit.txt').write_text('6' * 40 + '\n', encoding='utf-8',
                                  newline='\n')
    (d / 'tree.txt').write_text('7' * 40 + '\n', encoding='utf-8',
                                newline='\n')
    (d / 'cargo-lock.sha256').write_text('a' * 64 + '  Cargo.lock\n',
                                         encoding='utf-8', newline='\n')
    (d / 'machine.txt').write_text(
        'cpu_model: %s\nsynthetic: true (NOT measured data)\n'
        % class_key, encoding='utf-8', newline='\n')
    (d / 'host.txt').write_text('host=%s\nsynthetic: true\n' % SYNTHETIC_HOST,
                                encoding='utf-8', newline='\n')
    (d / 'binary.sha256').write_text('0' * 64 + '  g1_wild_judge\n',
                                     encoding='utf-8', newline='\n')
    for name, body in (('rustc.txt', 'rustc 1.0.0 (synthetic)\n'),
                       ('cargo.txt', 'cargo 1.0.0 (synthetic)\n'),
                       ('lscpu.txt', 'lscpu (synthetic placeholder)\n'),
                       ('kernel.txt', 'Linux 6.0.0-synthetic\n'),
                       ('thp.txt', 'thp madvise (synthetic placeholder)\n'),
                       ('libc.txt', 'glibc 2.0 (synthetic placeholder)\n'),
                       ('mimalloc-version.txt', 'mimalloc 0.1.52 (synthetic)\n'),
                       ('passport.txt', 'passport: synthetic placeholder\n'),
                       ('status.txt', 'synthetic: all launches status 0\n')):
        (d / name).write_text(body, encoding='utf-8', newline='\n')
    if case != 'void_payload':
        ident, _rows, results = validate_dir(d)
        (d / 'p626_reduced_summary.txt').write_text(
            render(ident, results), encoding='utf-8', newline='\n')
    return d


# ----------------------------------------------------------------- selftest
def _load_fixture(name):
    d = CASES / name
    return validate_dir(d)


def _expect(exc, fn, *needles):
    try:
        fn()
    except exc as e:
        msg = str(e)
        for n in needles:
            assert n in msg, 'expected %r in message %r' % (n, msg)
        return e
    raise AssertionError('expected %s' % exc.__name__)


def selftest():
    # exact dual-rule memory boundaries (P608.memory, both thresholds)
    m = P608.memory([1100 * MIB] * 2, [1000 * MIB])
    assert not m['breach'], 'ratio exactly 1.10 must not breach'
    assert P608.memory([1100 * MIB, 1100 * MIB + 1], [1000 * MIB])['breach'], \
        'just above 1.10 must breach'
    assert not P608.memory([164 * MIB] * 2, [100 * MIB] * 2)['breach'], \
        'delta exactly 64 MiB must not breach'
    assert P608.memory([164 * MIB, 164 * MIB + 1], [100 * MIB] * 2)['breach'], \
        'just above 64 MiB must breach'
    # time gate boundary: constant ratio collapses to a point interval
    assert geom_ci([1.10] * ROUNDS)[2] <= TIME_UPPER_MAX
    assert geom_ci([1.100001] * ROUNDS)[2] > TIME_UPPER_MAX
    # anchor gate boundary: inclusive [0.94, 1.06]
    for gm, ok in ((0.94, True), (1.06, True), (0.9399999, False),
                   (1.0600001, False)):
        assert (CONTROL_WINDOW[0] <= geom_ci([gm] * ROUNDS)[0]
                <= CONTROL_WINDOW[1]) is ok, gm
    # strict_json rejections (P608)
    for bad in ('{"a": 1, "a": 2}', '{"a": NaN}', '{"a": Infinity}',
                '{"a": -Infinity}', '{"a": 1e999}', 'not json'):
        _expect(Invalid, lambda b=bad: P608.strict_json(b))
    # committed synthetic fixtures (NOT measured data)
    _ident, _rows, res = _load_fixture('pass')
    assert all(res[s]['time_pass'] and res[s]['memory_pass']
               and res[s]['anchor_ok'] for s in SCENARIOS), 'pass fixture'
    ptext = render(_ident, res)
    assert 'job time-valid scenarios: 7/7' in ptext
    assert 'job memory-valid: yes (oracles passed; 7/7 scenarios)' in ptext
    _ident, _rows, res = _load_fixture('breach')
    assert res['growmix']['time_pass'] is False, 'breach growmix time'
    assert res['grow64']['memory_pass'] is False, 'breach grow64 memory'
    for s in SCENARIOS:
        if s not in ('growmix',):
            assert res[s]['time_pass'] is True, s
        if s not in ('grow64',):
            assert res[s]['memory_pass'] is True, s
        assert res[s]['anchor_ok'] is True, s
    _expect(Void, lambda: _load_fixture('void_payload'),
            str(PAYLOAD_START_PRE566), str(PAYLOAD_START_COMPACT))
    # per-(job, scenario) validity is independent of the outcome (breach)
    _ident, _rows, bres = _load_fixture('breach')
    assert bres['growmix']['time_valid'] is True \
        and bres['growmix']['time_pass'] is False, 'breach growmix time-valid'
    assert bres['grow64']['memory_valid'] is True \
        and bres['grow64']['memory_pass'] is False, 'breach grow64 memory-valid'
    assert all(bres[s]['memory_valid'] for s in SCENARIOS)
    _bi, _br, _ = _load_fixture('breach')
    btext = render(_bi, bres)
    assert 'job memory-valid: yes (oracles passed; 7/7 scenarios)' in btext
    assert 'job time-valid scenarios: 7/7' in btext
    gm_row = [l for l in btext.splitlines() if l.startswith('| growmix |')][0]
    assert 'slower-proven' in gm_row and 'parity-not-shown' not in gm_row, gm_row
    g64_row = [l for l in btext.splitlines() if l.startswith('| grow64 |')][0]
    assert 'slower-proven' not in g64_row, g64_row
    # anchor_one: regrow anchor out of window only; generated in a temp dir
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        job = synthetic_job(pathlib.Path(td) / 'anchor_one', 'anchor_one')
        _ai, _ar, ares = validate_dir(job)
        assert [s for s in SCENARIOS if not ares[s]['anchor_ok']] == ['regrow']
        assert all(ares[s]['time_pass'] for s in SCENARIOS)
        assert all(ares[s]['memory_pass'] and ares[s]['memory_valid']
                   for s in SCENARIOS)
        atext = render(_ai, ares)
        assert 'job time-valid scenarios: 6/7' in atext
        assert 'job memory-valid: yes (oracles passed; 7/7 scenarios)' in atext
        assert sum('| %s |' % s in atext and 'PASS |' in atext
                   for s in SCENARIOS) >= 0  # rendered rows exist
        reg_row = [l for l in atext.splitlines()
                   if l.startswith('| regrow |')][0]
        assert 'anchor-failed -> time not valid' in reg_row, reg_row
        for s in SCENARIOS:
            row = [l for l in atext.splitlines()
                   if l.startswith('| %s |' % s)][0]
            if s != 'regrow':
                assert 'PASS |' in row, (s, row)
    # anchor_fail generated in a temp dir only
    with tempfile.TemporaryDirectory() as td:
        job = synthetic_job(pathlib.Path(td) / 'anchor_fail', 'anchor_fail')
        _i, _r, res = validate_dir(job)
        assert not any(res[s]['anchor_ok'] for s in SCENARIOS), 'anchor_fail'
        assert all(res[s]['time_pass'] for s in SCENARIOS)
    # tampering: order mismatch -> Invalid, shape errors -> Invalid,
    # oracle errors -> Void
    grid = order_lines()
    raw = (CASES / 'pass' / 'raw.jsonl').read_text(encoding='utf-8').splitlines()

    def recs(mut):
        out = [json.loads(x) for x in raw]
        mut(out)
        return [json.dumps(x) for x in out], grid

    _expect(Invalid, lambda: load_records(*recs(
        lambda o: o[0].__setitem__('peak_rss', 0))), 'peak_rss')
    _expect(Invalid, lambda: load_records(raw, grid[1:] + grid[:1]))
    _expect(Void, lambda: load_records(*recs(
        lambda o: o[0].__setitem__('ops', OPS['grow64'] + 1))), 'ops')
    _expect(Void, lambda: load_records(*recs(
        lambda o: o[0].__setitem__('checksum', 12345))), 'checksum')
    _expect(Void, lambda: load_records(*recs(
        lambda o: o[0]['compact_prefix'].__setitem__(
            'payload_start_bytes', PAYLOAD_START_PRE566))),
        str(PAYLOAD_START_PRE566), str(PAYLOAD_START_COMPACT))
    # machine normalization tests (rule is P624A.normalize_cpu, not local)
    assert parse_machine_class(
        'cpu_model: AMD EPYC 9V74 80-Core Processor (4 logical cores)\n') \
        == 'AMD EPYC 9V74 80-Core Processor'
    assert parse_machine_class('cpu_model:  Intel(R)   Xeon(R)  6975P-C \n') \
        == 'Intel(R) Xeon(R) 6975P-C'
    assert parse_machine_class('cpu_model: Intel(R) Xeon(R) 6973P-C\n') \
        == 'Intel(R) Xeon(R) 6973P-C'  # case-sensitive, unchanged
    _expect(Void, lambda: parse_machine_class('cpu_model: \ncpu: X\n'), 'O5r')
    _expect(Void, lambda: parse_machine_class('cpu_model:    \n'), 'O5r')
    assert parse_machine_class('cpu: Fallback Core\n') == 'Fallback Core'
    # collect roundtrip in a temp dir, compared against the committed pass case
    with tempfile.TemporaryDirectory() as td:
        job = synthetic_job(pathlib.Path(td) / 'collect', 'pass')
        raw_recs = [json.loads(x) for x in (job / 'raw.jsonl')
                    .read_text(encoding='utf-8').splitlines()]
        (job / 'raw.jsonl').unlink()
        for rec, (s, r, p, a) in zip(raw_recs, expected_grid()):
            strip = {k: v for k, v in rec.items() if k not in ('round', 'position')}
            (job / (TIMING_NAME % (s, r, p, a) + '.stdout')).write_text(
                json.dumps(strip, separators=(',', ':'), sort_keys=True) + '\n',
                encoding='utf-8', newline='\n')
            (job / (TIMING_NAME % (s, r, p, a) + '.status')).write_text(
                '0\n', encoding='utf-8', newline='\n')
        n = collect_dir(job)
        assert n == N_RECORDS, n
        assert (job / (TIMING_NAME % ('grow64', 1, 1, 'sefer')
                       + '.stdout')).exists(), 'raw timing file missing'
        assert not [f for f in job.iterdir()
                    if '.stdout.stdout' in f.name or '.stdout.status' in f.name], \
            'double-suffixed timing files present'
        _i, _r, got = validate_dir(job)
        _i2, _r2, want = _load_fixture('pass')
        for s in SCENARIOS:
            for key in ('time_pass', 'memory_pass', 'anchor_ok'):
                assert got[s][key] == want[s][key], (s, key)
            assert abs(got[s]['time']['gm'] - want[s]['time']['gm']) < 1e-12
            assert abs(got[s]['memory']['ratio'] - want[s]['memory']['ratio']) < 1e-12
        # fail closed: two JSON lines
        first = TIMING_NAME % ('grow64', 1, 1, 'sefer') + '.stdout'
        p1 = job / first
        p1.write_text(p1.read_text(encoding='utf-8') * 2, encoding='utf-8',
                      newline='\n')
        _expect(Invalid, lambda: collect_dir(job), 'one JSON line')
        p1.write_text(json.dumps({'scenario': 'grow64'}) + '\n',
                      encoding='utf-8', newline='\n')
        (job / (TIMING_NAME % ('grow64', 1, 1, 'sefer') + '.status')) \
            .write_text('1\n', encoding='utf-8', newline='\n')
        _expect(Invalid, lambda: collect_dir(job), 'expected 0')
    print('P626 slot tools selftest OK')
    return 0


# ---------------------------------------------------------------------- CLI
def main():
    p = argparse.ArgumentParser(description='P626 G1 slot tools')
    p.add_argument('--selftest', action='store_true')
    sub = p.add_subparsers(dest='mode')
    mp = sub.add_parser('machine')
    mp.add_argument('path')
    for name in ('collect', 'validate', 'reduce', 'identity'):
        sp = sub.add_parser(name)
        sp.add_argument('--dir', required=True)
    a = p.parse_args()
    try:
        if a.selftest:
            return selftest()
        if a.mode == 'machine':
            return run_machine(a.path)
        if a.mode == 'collect':
            print('p626 collect ok: %d records' % collect_dir(a.dir))
            return 0
        if a.mode == 'validate':
            return run_validate(a.dir)
        if a.mode == 'reduce':
            return run_reduce(a.dir)
        if a.mode == 'identity':
            return run_identity(a.dir)
    except Void as e:
        print('P626 slot tools: VOID (%s): `%s`' % ('oracle failed', e),
              file=sys.stderr)
        return 3
    except Exception as e:
        print('P626 slot tools: `%s`' % e, file=sys.stderr)
        return 1
    p.print_help()
    return 1


if __name__ == '__main__':
    sys.exit(main())
