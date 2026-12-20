#!/usr/bin/env python3
"""P610 lean-arm slot validator / reducer / selftest.

Task #521 (parent #502); design docs/perf/P610_MEMORY_RETURN_KNOBS_VS_SYSTEM_
DESIGN.md (SS4); slot docs/perf/p610/p610_slot.yml (manual-dispatch only;
DOCS-TREE ONLY until an owner copies it over a disposable workflow). Standard
library only; no cargo, no measurements, no network. Run with `python -B -I`.
Estimator and dual-memory rule are IMPORTED VERBATIM from the frozen
`docs/perf/p608/p608_slot_tools.py` (P583 form); p609 and its tooling are NOT
on this branch's base (its slot branch was not merged), so nothing imports
from there.

Subcommands:
  validate --dir TARGET
      Fail-closed validation of one collected run directory. Checks the exact
      preregistered serial grid (6 scenarios x 7 rounds x 2 comparators x
      3 ABBA blocks x 4 records = 1008), record schema and finite numbers,
      the identity oracle (features EXACTLY `production internals
      bench-internals` — the SS4.3 R26-4/R30-8 readbacks are compiled only
      under internals + bench-internals; this is a preregistered deviation
      from the pure-`production` P608 build, see the slot yml header and the
      README) with the Cargo.toml `production` bundle still carrying
      `compact-segment-prefix`, the compact-on payload start 8192 B oracle on
      EVERY sefer-family record, and the per-record R26-4/R30-8 oracles on
      every lean record (`p610_stack` requested/resolved/conflicts==0;
      lean_large large-cache hits delta > 0 in `large`/`wild`).
  reduce --dir TARGET
      Validate, then print the reduction: per scenario, per sefer-family arm,
      per comparator, the P583 time GM [95% t interval, df=6] (INFORMATIONAL
      ONLY — with the estimator caveat the design itself records) and the
      dual memory rule medians vs BOTH comparators, plus the SS4.4 outcome
      letter per lean arm.
  absorb --raw RAW --round R --block C --position I
      Parse one raw judge-output file (RESULT preamble + exactly one final
      JSON line; fail-closed) and print the journal line with round/block/
      position attached. The slot yml collection step calls this per record.
  --emul
      Run docs/perf/p610/p610_slot_shell_emul.py: emulate the REAL yml
      collection block against synthetic judge outputs of all five arms.
  --selftest
      Dual-rule exact-boundary checks, grid checks, strict-JSON rejection
      checks and the committed synthetic fixtures in fixtures/ run end to
      end: a passing run (outcome A per lean arm), a breaching run (B) and an
      oracle-void run (VOID), plus tampered-record rejection. Touches no
      repository result file and runs no binary.

Every deviation exits non-zero. Nothing here fabricates a missing value.
"""

import argparse
import json
import math
import pathlib
import re
import statistics
import sys

_HERE = pathlib.Path(__file__).resolve().parent
_P608 = pathlib.Path(_HERE.parent / "p608")
sys.path.insert(0, str(_P608))
import p608_slot_tools as _p608  # noqa: E402  (frozen P608/P583 estimator)

# ---- preregistered constants (design SS4; frozen BEFORE any data) ----
SCENARIOS = ('growmix', 'regrow', 'large', 'wild', 'phase', 'grow1k')
BREACHING_SCENARIOS = ('growmix', 'regrow', 'large', 'wild', 'phase')
SCENARIO_ARMS = ('sefer', 'sefer_lean_pool', 'sefer_lean_large')
SEFER_FAMILY = ('sefer', 'sefer_lean_pool', 'sefer_lean_large')
LEAN_ARMS = ('sefer_lean_pool', 'sefer_lean_large')
COMPS = ('mi', 'sys')
BLOCKS_PER_COMP = len(SCENARIO_ARMS)          # 3
RECORDS_PER_SCENARIO = 7 * len(COMPS) * BLOCKS_PER_COMP * 4  # 168
N_RECORDS = RECORDS_PER_SCENARIO * len(SCENARIOS)            # 1008
TCRIT_DF6 = _p608.TCRIT_DF6                   # 2.447, 95% Student-t df=6
MIB = _p608.MIB
RATIO_MAX = _p608.RATIO_MAX                   # 1.10 (dual rule part 1)
DELTA_MAX = _p608.DELTA_MAX                   # 64 MiB (dual rule part 2)
TIME_GUARD_UPPER = 1.10                       # SS4.4 time guard (INFORMATIVE)
# ---- identity oracle constants (see the module docstring deviation note) ----
FEATURES = 'production internals bench-internals'
COMPACT_FEATURE = _p608.COMPACT_FEATURE       # 'compact-segment-prefix'
PAYLOAD_START_COMPACT = _p608.PAYLOAD_START_COMPACT  # 8192
PAYLOAD_START_PRE566 = _p608.PAYLOAD_START_PRE566    # 270336
# ---- design SS4.1 arm constants (must match examples/g1_wild_judge/p610_stack.rs) ----
LEAN_POOL_SEGMENTS = 4
LEAN_POOL_BYTE_CAP_BYTES = 16 << 20           # 16777216
LEAN_BUDGET_BYTES = 64 << 20                  # 67108864
LEAN_HEADROOM_BYTES = 64 << 20                # 67108864
HEX40 = _p608.HEX40
HEX64 = _p608.HEX64
WINPATH = _p608.WINPATH

DIR_FILES = ('order.txt', 'journal.jsonl', 'features.txt',
             'cargo-production-line.txt', 'commit.txt', 'tree.txt',
             'cargo-lock.sha256')

RAW_PREAMBLE = re.compile(r'\ARESULT [A-Za-z0-9_]+=\S*\Z')

Invalid = _p608.Invalid
Void = _p608.Void
strict_json = _p608.strict_json
round_stats = _p608.round_stats
memory = _p608.memory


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
    # binary.sha256 is optional at validation time (the slot always writes it):
    # sha256sum prints the FULL build path, so compare by basename only (the
    # P609 lesson - a full-path comparison would mark every honest run VOID).
    bs = d / 'binary.sha256'
    if bs.is_file():
        fields = _read_text(d, 'binary.sha256').split()
        if (len(fields) != 2 or len(fields[0]) != HEX64
                or any(c not in '0123456789abcdef' for c in fields[0])
                or fields[1].rsplit('/', 1)[-1].rsplit('\\', 1)[-1] != 'g1_wild_judge'):
            raise Invalid('binary.sha256 is not `sha256sum <...>/g1_wild_judge` '
                          'output (basename expected: %r)' % fields[1:])
    return ident


# ------------------------------------------------------- raw absorb (P730 fix)
def parse_raw(text):
    """Fail-closed parse of ONE raw judge-output file (the run-1 defect fix):
    zero or more preamble lines, each EXACTLY `RESULT <key>=<value>` (the
    judge's diagnostics gated behind internals + bench-internals +
    alloc-decommit; `examples/g1_wild_judge/result_lines.rs`), then EXACTLY
    ONE final line carrying the JSON record, parsed with strict_json as
    before. Fail-closed rejections: empty file, a preamble line of any other
    shape, a JSON line that is not the last one (i.e. two JSON lines),
    a missing trailing newline, a CR byte, duplicate JSON keys and
    NaN/Infinity. The raw file itself is kept as evidence by the slot; only
    the JSON record reaches the journal."""
    if '\r' in text:
        raise Invalid('CR byte in raw file')
    if not text.endswith('\n'):
        raise Invalid('raw file has no trailing newline')
    lines = text.split('\n')[:-1]
    if not lines:
        raise Invalid('empty raw file')
    for ln in lines[:-1]:
        if not RAW_PREAMBLE.match(ln):
            raise Invalid('raw preamble line is not `RESULT key=value`: %r' % ln)
    obj = strict_json(lines[-1])
    if not isinstance(obj, dict):
        raise Invalid('raw JSON record is not a JSON object')
    return obj


def absorb_raw(path, rd, block, position):
    """Parse one raw file, attach round/block/position, return the single
    compact journal line (the ONLY thing written to journal.jsonl)."""
    obj = parse_raw(pathlib.Path(path).read_text(encoding='utf-8'))
    if type(rd) is not int or type(position) is not int:
        raise Invalid('round/position must be integers')
    if not block or any(c in block for c in '\t\n\r'):
        raise Invalid('invalid block name')
    obj['round'] = rd
    obj['block'] = block
    obj['position'] = position
    return json.dumps(obj, separators=(',', ':'), allow_nan=False)


# ------------------------------------------------------------------- grid
def grid_position(i):
    """Frozen serial grid: per scenario, 7 rounds; per round two comparator
    groups of 12 records ((mi,sys) on even rounds, (sys,mi) on odd); per
    comparator the three arm blocks in fixed order
    (sefer, sefer_lean_pool, sefer_lean_large); each block is
    (arm, comp, comp, arm) numbered positions 1..12 WITHIN the
    round+comparator group, so a comparator record's block is decodable from
    its position and the arm/comparator pairing per block is unambiguous.
    Returns (round, comparator, block_arm, position)."""
    in_scenario = i % RECORDS_PER_SCENARIO
    rd = in_scenario // (len(COMPS) * BLOCKS_PER_COMP * 4)
    rest = in_scenario % (len(COMPS) * BLOCKS_PER_COMP * 4)
    comps = ('mi', 'sys') if rd % 2 == 0 else ('sys', 'mi')
    comp = comps[rest // (BLOCKS_PER_COMP * 4)]
    pos_in = rest % (BLOCKS_PER_COMP * 4)
    block_arm = SCENARIO_ARMS[pos_in // 4]
    pos = (pos_in % 4) + 1
    return rd, comp, block_arm, pos


def order_line(i):
    rd, comp, block_arm, pos = grid_position(i)
    return '\t'.join([comp, str(rd), str(pos), block_arm])


def load_records(journal_lines, order_lines):
    """Grid + schema + oracle validation; returns ordered clean records."""
    if len(order_lines) != len(journal_lines):
        raise Invalid('order/journal row count mismatch: %d vs %d'
                      % (len(order_lines), len(journal_lines)))
    if len(journal_lines) != N_RECORDS:
        raise Void('expected %d records, got %d' % (N_RECORDS, len(journal_lines)))
    want_cp = ('compact-on', True, True, PAYLOAD_START_COMPACT)
    rows = []
    for i, line in enumerate(journal_lines):
        scenario = SCENARIOS[i // RECORDS_PER_SCENARIO]
        rd, comp, block_arm, pos = grid_position(i)
        if order_lines[i].split('\t') != [comp, str(rd), str(pos), block_arm]:
            raise Invalid('expected block order at %s round %d: %s position %d %s'
                          % (scenario, rd, comp, pos, block_arm))
        expected_arm = block_arm if pos in (1, 4) else comp
        r = strict_json(line)
        if not isinstance(r, dict) or r.get('scenario') != scenario or r.get('arm') != expected_arm:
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
            if block_arm in SEFER_FAMILY:
                raise Void('compact activation mismatch at sefer-family record %d: '
                           'payload start %r, expected %d (a payload start of %d '
                           'means the arm was NOT built as the current default)'
                           % (i + 1, cp.get('payload_start_bytes')
                              if isinstance(cp, dict) else cp,
                              PAYLOAD_START_COMPACT, PAYLOAD_START_PRE566))
            raise Invalid('compact activation mismatch at record %d' % (i + 1))
        if expected_arm in LEAN_ARMS:
            _check_p610_oracle(r, i + 1, scenario)
        # the decoded block identity: lean/default arms belong to their own
        # block; comparator records belong to the block their position decodes
        # to — this is what makes the per-block arm/comparator pairing exact.
        rows.append(dict(r, _blk=block_arm))
    for scenario in SCENARIOS:
        sr = [x for x in rows if x['scenario'] == scenario]
        if len(sr) != RECORDS_PER_SCENARIO:
            raise Invalid('scenario cardinality: ' + scenario)
        for arm in SCENARIO_ARMS + COMPS:
            members = [x for x in sr if x['arm'] == arm]
            if not members:
                continue
            if len({x['ops'] for x in members}) != 1 or \
               len({x['checksum'] for x in members}) != 1:
                raise Invalid('ops/checksum disagreement within %s/%s' % (scenario, arm))
    return rows


def _check_p610_oracle(r, lineno, scenario):
    """Per-record R26-4 (requested/resolved/conflicts==0) and R30-8 (mechanism)
    oracles on a lean record (design SS4.3)."""
    p = r.get('p610_stack')
    arm = r['arm']
    if not isinstance(p, dict) or p.get('arm') != arm:
        raise Void('lean record %d lacks a matching p610_stack oracle object '
                   '(R26-4: a lean arm without config evidence is not usable)' % lineno)
    if p.get('config_conflicts_delta') != 0:
        raise Void('lean record %d: nonzero config_conflicts_delta %r'
                   % (lineno, p.get('config_conflicts_delta')))
    req, res = p.get('requested'), p.get('resolved')
    if not isinstance(req, dict) or not isinstance(res, dict):
        raise Void('lean record %d: p610_stack requested/resolved objects missing' % lineno)
    if arm == 'sefer_lean_pool':
        if (req.get('pool_segments'), req.get('pool_byte_cap_bytes'),
                req.get('adaptive_pool_segments'),
                req.get('adaptive_pool_byte_cap_bytes')) != (
                LEAN_POOL_SEGMENTS, LEAN_POOL_BYTE_CAP_BYTES,
                LEAN_POOL_SEGMENTS, LEAN_POOL_BYTE_CAP_BYTES):
            raise Void('lean_pool record %d: requested pool config disagrees with '
                       'design SS4.1 arm 2' % lineno)
        if (res.get('pool_cap_segments'), res.get('adaptive_pool_ceiling_segments')) != (
                LEAN_POOL_SEGMENTS, LEAN_POOL_SEGMENTS):
            raise Void('lean_pool record %d: RESOLVED pool cap/ceiling disagrees '
                       'with design SS4.1 arm 2' % lineno)
        if type(p.get('small_pool_reuses_delta')) is not int or p['small_pool_reuses_delta'] < 0:
            raise Void('lean_pool record %d: small_pool_reuses_delta missing' % lineno)
    else:
        if (req.get('budget_bytes'), req.get('headroom_bytes')) != (
                LEAN_BUDGET_BYTES, LEAN_HEADROOM_BYTES):
            raise Void('lean_large record %d: requested budget/headroom disagrees '
                       'with design SS4.1 arm 3' % lineno)
        if (res.get('saved_budget_bytes'), res.get('headroom_bytes')) != (
                LEAN_BUDGET_BYTES, LEAN_HEADROOM_BYTES):
            raise Void('lean_large record %d: RESOLVED budget/headroom disagrees '
                       'with design SS4.1 arm 3' % lineno)
        hits = p.get('p381_large_cache_hits_delta')
        if type(hits) is not int or hits < 0:
            raise Void('lean_large record %d: p381_large_cache_hits_delta missing' % lineno)
        if scenario in ('large', 'wild') and hits == 0:
            raise Void('lean_large record %d: zero large-cache hits in %s '
                       '(R30-8: the reduced-retention cache path did not activate)'
                       % (lineno, scenario))
    for key in ('seg_reserved_delta', 'seg_released_delta'):
        if type(p.get(key)) is not int or p[key] < 0:
            raise Void('lean record %d: %s missing' % (lineno, key))


# -------------------------------------------------- reduction (P583 form)
def reduce_run(rows):
    out = {}
    for scenario in SCENARIOS:
        sr = [r for r in rows if r['scenario'] == scenario]
        cell = {'scenario': scenario}
        for arm in SCENARIO_ARMS:
            sub = {'arm': arm}
            for comp in COMPS:
                # Exact per-block pairing: within each (round, block) the arm
                # contributes 2 records (positions 1 and 4 of its block) and
                # the comparator 2 (positions 2 and 3 of the SAME block) —
                # the P583 ABBA block-mean form, extended to three arm blocks.
                av, bv = [], []
                for rd in range(7):
                    a = [x for x in sr if x['arm'] == arm and x['block'] == comp
                         and x['round'] == rd]
                    b = [x for x in sr if x['arm'] == comp and x['round'] == rd
                         and x['_blk'] == arm]
                    if len(a) != len(b) == 2:
                        raise Invalid('block cardinality: %s %s %s round %d'
                                      % (scenario, arm, comp, rd))
                    av.append([x['ns_per_op'] for x in a])
                    bv.append([x['ns_per_op'] for x in b])
                st = round_stats(av, bv)
                a_rss = [x['peak_rss'] for x in sr if x['arm'] == arm and x['block'] == comp]
                b_rss = [x['peak_rss'] for x in sr if x['arm'] == comp and x['_blk'] == arm]
                if len(a_rss) != len(b_rss) != 14:
                    raise Invalid('arm cardinality: %s %s %s' % (scenario, arm, comp))
                mem = memory(a_rss, b_rss)
                sub[comp] = {'time': st, 'rss': mem}
            cell[arm] = sub
        out[scenario] = cell
    return out


def outcome(results, arm):
    """Design SS4.4 outcome letter for ONE lean arm. A lean arm CLOSES sys in
    scenario S iff (memory vs sys) no dual-rule breach (ratio <= 1.10 OR
    delta <= 64 MiB). A additionally requires: no mi breach in ANY measured
    scenario, and the time guard (GM vs mi upper <= 1.10) in each of the five
    breaching scenarios. B = closes sys in at least one breaching scenario
    (list which; per-scenario flag recommendation). C = closes in none. No
    outcome authorizes a default change (design SS4.4)."""
    closes = [s for s in BREACHING_SCENARIOS
              if not results[s][arm]['sys']['rss']['breach']]
    mi_breached = [s for s in SCENARIOS if results[s][arm]['mi']['rss']['breach']]
    time_guard_fail = [s for s in BREACHING_SCENARIOS
                       if results[s][arm]['mi']['time']['ci_high'] > TIME_GUARD_UPPER]
    if len(closes) == len(BREACHING_SCENARIOS) and not mi_breached and not time_guard_fail:
        return 'A', closes, mi_breached, time_guard_fail
    if closes:
        return 'B', closes, mi_breached, time_guard_fail
    return 'C', closes, mi_breached, time_guard_fail


# ----------------------------------------------------------------- rendering
def render(ident, results):
    lines = ['# P610 reduction (generated by p610_slot_tools.py; no result file touched)', '',
             'identity: commit %s tree %s features `%s` cargo-lock sha256 %s'
             % (ident['commit'], ident['tree'], ident['features'], ident['cargo_lock_sha256']),
             'oracle: sefer-family payload start %d B (compact-on) OK; per-record'
             % PAYLOAD_START_COMPACT,
             'R26-4 requested/resolved + conflicts==0 and R30-8 mechanism oracles OK.',
             'Memory rule (design SS4.4): breach iff median ratio > 1.10 AND median',
             'delta > 64 MiB, applied to BOTH sys and mi. Time columns are',
             'INFORMATIONAL ONLY: the interval is the slot estimator (GM of per-round',
             'block-mean log ratios, Student-t df=6), NOT the owner\'s pairwise',
             'wording — the design states this discrepancy and does not reconcile it.',
             'The time guard (upper <= 1.10) feeds the outcome letter per SS4.4 only.',
             'No outcome authorizes a default change (design SS4.4).', '',
             '| scenario | arm | time GM vs comp [95% CI] (info) | arm median RSS / comp median RSS (bytes) | RSS ratio | delta (MiB) | memory verdict |',
             '|---|---|---|---|---:|---:|---|']
    for s in SCENARIOS:
        for arm in SCENARIO_ARMS:
            for comp in COMPS:
                t = results[s][arm][comp]['time']
                m = results[s][arm][comp]['rss']
                lines.append('| %s | %s vs %s | %.4f [%.4f, %.4f] | %.0f / %.0f | %.4f | %+.1f | %s |'
                             % (s, arm, comp, t['gm'], t['ci_low'], t['ci_high'],
                                m['a'], m['b'], m['ratio'], m['delta_bytes'] / MIB,
                                'BREACH' if m['breach'] else 'no breach'))
    lines += ['', 'outcome (SS4.4) per lean arm:']
    for arm in LEAN_ARMS:
        letter, closes, mi_breached, tg = outcome(results, arm)
        body = ('closes sys in %s' % (', '.join(closes) or 'none'))
        if mi_breached:
            body += '; mi breach in %s' % ', '.join(mi_breached)
        if tg:
            body += '; time-guard upper > 1.10 in %s' % ', '.join(tg)
        lines.append('- %s: %s — %s' % (arm, letter, body))
    return '\n'.join(lines) + '\n'


# ----------------------------------------------------------------- CLI modes
def collect(d):
    d = pathlib.Path(d)
    ident = load_identity(d)
    journal = _read_text(d, 'journal.jsonl').splitlines()
    order = _read_text(d, 'order.txt').splitlines()
    rows = load_records(journal, order)
    return ident, reduce_run(rows)


def run_validate(d):
    ident, results = collect(d)
    print('validate OK: %d records, %d scenarios, features `%s`, '
          'sefer-family payload start %d B (compact-on)'
          % (N_RECORDS, len(SCENARIOS), ident['features'], PAYLOAD_START_COMPACT))
    for s in SCENARIOS:
        for arm in LEAN_ARMS:
            ms = results[s][arm]['sys']['rss']
            mm = results[s][arm]['mi']['rss']
            print('  %-8s %-18s sys: ratio %.4f delta %+.1f MiB -> %s | mi: %s'
                  % (s, arm, ms['ratio'], ms['delta_bytes'] / MIB,
                     'closes' if not ms['breach'] else 'BREACH',
                     'BREACH' if mm['breach'] else 'no breach'))
    for arm in LEAN_ARMS:
        letter, closes, mi_breached, tg = outcome(results, arm)
        print('  outcome (%s): %s' % (arm, letter))
    return 0


def run_reduce(d):
    ident, results = collect(d)
    sys.stdout.write(render(ident, results))
    return 0


# ------------------------------------------------------------------ selftest
FIXTURES = _HERE / 'fixtures'


def fixture_rows(name):
    text = (FIXTURES / (name + '.jsonl')).read_bytes().decode('utf-8')
    lines = text.splitlines()
    return load_records(lines, [order_line(i) for i in range(len(lines))])


def selftest():
    # dual rule exact boundaries (imported estimator, both thresholds reachable)
    assert not memory([1100 * MIB, 1100 * MIB], [1000 * MIB])['breach'], \
        'ratio exactly 1.10 must not breach'
    assert memory([1100 * MIB, 1100 * MIB + 1], [1000 * MIB])['breach'], \
        'just above 1.10 must breach'
    assert not memory([164 * MIB, 164 * MIB], [100 * MIB, 100 * MIB])['breach'], \
        'delta exactly 64 MiB must not breach'
    assert memory([164 * MIB, 164 * MIB + 1], [100 * MIB, 100 * MIB])['breach'], \
        'just above 64 MiB must breach'
    # round statistics on a synthetic deck (imported P583 estimator)
    a = [[10.0 + rd] * 2 for rd in range(7)]
    b = [[10.0] * 2 for _ in range(7)]
    st = round_stats(a, b)
    assert abs(st['gm'] - math.exp(statistics.mean(math.log(1 + rd / 10)
               for rd in range(7)))) < 1e-12
    assert st['ci_low'] < st['gm'] < st['ci_high']
    b2 = [[(10.0 + rd) / 2] * 2 for rd in range(7)]
    assert abs(round_stats(a, b2)['gm'] - 2.0) < 1e-9
    # grid monotonicity: every scenario/round/comp/block/position decodes uniquely
    seen = set()
    for i in range(N_RECORDS):
        key = (SCENARIOS[i // RECORDS_PER_SCENARIO],) + grid_position(i)
        assert key not in seen, key
        seen.add(key)
    assert len(seen) == N_RECORDS
    # strict_json rejects duplicate keys and every nonfinite constant
    strict_json(b'{"a": 1}')
    for bad in (b'{"a": 1, "a": 2}', b'{"a": NaN}', b'{"a": Infinity}',
                b'{"a": -Infinity}', b'{"a": 1e999}', 'not json'):
        try:
            strict_json(bad)
            raise AssertionError('strict_json accepted: ' + repr(bad))
        except Invalid:
            pass
    # committed synthetic fixtures: outcomes A and B and VOID are reachable
    rows = fixture_rows('pass')
    res = reduce_run(rows)
    for arm in LEAN_ARMS:
        letter, closes, mi_breached, tg = outcome(res, arm)
        assert letter == 'A' and not mi_breached and not tg and \
            len(closes) == len(BREACHING_SCENARIOS), (arm, letter, closes, mi_breached, tg)
    text = render({'commit': '0' * HEX40, 'tree': '0' * HEX40,
                   'features': FEATURES, 'cargo_lock_sha256': '0' * HEX64}, res)
    assert 'BREACH' not in text
    rows = fixture_rows('breach')
    res = reduce_run(rows)
    letters = {}
    for arm in LEAN_ARMS:
        letters[arm] = outcome(res, arm)[0]
    assert letters == {'sefer_lean_pool': 'C', 'sefer_lean_large': 'B'}, letters
    # void: oracle failure on a lean record (resolved ceiling 32 instead of 4)
    rows_void = [json.loads(l) for l in (FIXTURES / 'void.jsonl').read_text(encoding='utf-8').splitlines()]
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in rows_void],
                     [order_line(i) for i in range(len(rows_void))])
        raise AssertionError('void fixture accepted: oracle did not fire')
    except Void as e:
        assert 'RESOLVED' in str(e), str(e)
    # tamper: a lean record with a conflicting config delta is rejected
    bad = [json.loads(l) for l in (FIXTURES / 'pass.jsonl').read_text(encoding='utf-8').splitlines()]
    for x in bad:
        if isinstance(x.get('p610_stack'), dict):
            x['p610_stack']['config_conflicts_delta'] = 1
            break
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in bad],
                     [order_line(i) for i in range(len(bad))])
        raise AssertionError('nonzero conflicts delta accepted')
    except Void as e:
        assert 'config_conflicts_delta' in str(e), str(e)
    # tamper: a lean record WITHOUT the p610_stack object is rejected
    bad2 = [json.loads(l) for l in (FIXTURES / 'pass.jsonl').read_text(encoding='utf-8').splitlines()]
    for x in bad2:
        if isinstance(x.get('p610_stack'), dict):
            del x['p610_stack']
            break
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in bad2],
                     [order_line(i) for i in range(len(bad2))])
        raise AssertionError('lean record without oracle accepted')
    except Void as e:
        assert 'p610_stack' in str(e), str(e)
    # outcome A strictly requires the time guard: push lean_large vs mi above 1.10
    res3 = reduce_run(_mut_rows(fixture_rows('pass'),
                                lambda x: x['arm'] == 'sefer_lean_large',
                                lambda x: {'ns_per_op': x['ns_per_op'] * 2.0}))
    letter, _, _, tg = outcome(res3, 'sefer_lean_large')
    assert letter != 'A' and tg, (letter, tg)
    # ---- raw-file absorb contract (run-1 defect fix): preamble + ONE JSON line
    pre = 'RESULT run_seg_reserved_delta=291\nRESULT seg_released=0\n'
    ok = pre + '{"scenario":"growmix","arm":"sefer","seed":1,"scale":1,"ops":1,' + \
        '"ns_per_op":1.0,"peak_rss":1,"checksum":0,"smaps_errors":0}\n'
    obj = parse_raw(ok)
    assert obj['scenario'] == 'growmix' and obj['arm'] == 'sefer'
    # a raw file with NO preamble stays valid (a build without the diagnostic
    # features would print none)
    parse_raw('{"a": 1}\n')
    for bad, why in (
            ('', 'empty'),
            ('{"a": 1}', 'no trailing newline'),
            ('{"a": 1}\n\n', 'blank line after JSON'),
            ('{"a": 1}\n{"b": 2}\n', 'two JSON lines'),
            ('RESULT k=v\nRESULT k2=v2\n{"a": 1}\nRESULT k3=v3\n',
             'JSON not last'),
            ('result k=v\n{"a": 1}\n', 'lowercase preamble'),
            ('RESULT k\n{"a": 1}\n', 'preamble without ='),
            ('RESULT =1\n{"a": 1}\n', 'preamble without key'),
            ('RESULT k=v w\n{"a": 1}\n', 'preamble with space in value'),
            ('RESULT k-v=1\n{"a": 1}\n', 'preamble key with dash'),
            ('RESULT k=v extra\n{"a": 1}\n', 'preamble with extra token'),
            ('\r\n{"a": 1}\n', 'CR byte'),
            ('RESULT k=v\n{"a": 1, "a": 2}\n', 'duplicate JSON key'),
            ('RESULT k=v\n{"a": NaN}\n', 'nonfinite JSON'),
    ):
        try:
            parse_raw(bad)
            raise AssertionError('parse_raw accepted %s raw: %r' % (why, bad))
        except Invalid:
            pass
    # absorb_raw attaches round/block/position exactly once
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        rp = pathlib.Path(td) / 'raw.json'
        rp.write_text(ok, encoding='utf-8', newline='\n')
        line = absorb_raw(str(rp), 3, 'mi', 7)
        back = json.loads(line)
        assert (back['round'], back['block'], back['position']) == (3, 'mi', 7)
        assert back['scenario'] == 'growmix' and back['arm'] == 'sefer'
    # the emulator file exists and LOADS by path (no full 1008-record run:
    # that belongs to --emul); under -I the script dir is off sys.path, so
    # the emul CLI mode must resolve it the same way
    import importlib.util
    emu_path = pathlib.Path(__file__).resolve().with_name(
        'p610_slot_shell_emul.py')
    assert emu_path.is_file(), 'missing emulator file: %s' % emu_path.name
    spec = importlib.util.spec_from_file_location(
        'p610_slot_shell_emul_selftest', emu_path)
    emu = importlib.util.module_from_spec(spec)
    sys.modules.setdefault('p610_slot_tools', sys.modules[__name__])
    spec.loader.exec_module(emu)
    assert callable(emu.emul)
    print('P610 slot tools selftest OK')
    return 0


def _mut_rows(rows, pred, mut):
    out = []
    for x in rows:
        x = dict(x)
        if pred(x):
            x.update(mut(x))
        out.append(x)
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--selftest', action='store_true')
    sub = p.add_subparsers(dest='mode')
    v = sub.add_parser('validate')
    v.add_argument('--dir', required=True)
    r = sub.add_parser('reduce')
    r.add_argument('--dir', required=True)
    b = sub.add_parser('absorb')
    b.add_argument('--raw', required=True)
    b.add_argument('--round', required=True, type=int)
    b.add_argument('--block', required=True)
    b.add_argument('--position', required=True, type=int)
    p.add_argument('--emul', action='store_true')
    a = p.parse_args()
    try:
        if a.selftest:
            return selftest()
        if a.emul:
            # Load the emulator BY PATH next to this script: under `python
            # -I` the script directory is NOT on sys.path, so a plain
            # `import p610_slot_shell_emul` fails. The emulator itself does
            # `import p610_slot_tools` by name; bind this running module
            # under that name so no second (re-)import happens.
            import importlib.util
            sys.modules.setdefault('p610_slot_tools', sys.modules[__name__])
            emu_path = pathlib.Path(__file__).resolve().with_name(
                'p610_slot_shell_emul.py')
            spec = importlib.util.spec_from_file_location(
                'p610_slot_shell_emul', emu_path)
            emu = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(emu)
            return emu.emul()
        if a.mode == 'absorb':
            # binary write: the journal must stay LF on any host OS
            sys.stdout.buffer.write(
                (absorb_raw(a.raw, a.round, a.block, a.position)
                 + '\n').encode('ascii'))
            return 0
        if a.mode == 'validate':
            return run_validate(a.dir)
        return run_reduce(a.dir)
    except Void as e:
        print('P610 slot tools: VOID (SS4.3 oracle failed): ' + str(e),
              file=sys.stderr)
        return 3
    except Exception as e:
        print('P610 slot tools: ' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
