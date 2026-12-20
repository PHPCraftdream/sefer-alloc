#!/usr/bin/env python3
"""P619 decommit_cached_payload slot validator / reducer / selftest.

Task #538 (parent card 168); design
docs/perf/P619_LARGE_CACHE_PAYLOAD_DECOMMIT_FLAG_DESIGN.md (SS3); slot
docs/perf/p619/p619_slot.yml (manual-dispatch only; DOCS-TREE ONLY until an
owner copies it over a disposable workflow). Standard library only; no
cargo, no measurements, no network. Run with `python -B -I`. The frozen
estimator (GM of per-round block-mean log ratios with a 95% Student-t df=6
interval), the dual memory rule (ratio > 1.10 AND delta > 64 MiB), the
P613 substantiality rule (>= 10% AND >= 16 MiB), the exact-rational
median helpers and the fail-closed raw-file parser (parse_raw/absorb) are
IMPORTED VERBATIM from the frozen docs/perf/p613/p613_slot_tools.py and
docs/perf/p610/p610_slot_tools.py (which import the frozen P608 tools) -
nothing here re-derives or copies a formula.

Subcommands:
  validate --dir TARGET
      Fail-closed validation of one collected run directory. Checks the
      exact preregistered serial grid (6 scenarios x 7 rounds x 2
      comparators x 4 ABBA blocks x 4 records = 1344) plus the n=5
      diagnostic repeats per (sefer-family arm, scenario) = 120 records,
      record schema and finite numbers, the identity oracle (features
      EXACTLY `production internals bench-internals`), the compact-on
      payload start 8192 B oracle on EVERY sefer-family record, and the
      per-record `p619_stack` R26-4/R30-8 oracles on every sefer-family
      record (`sefer`, `sefer_control`, `sefer_decommit_on`,
      `sefer_cache_off`). Any oracle/identity/collection-contract failure
      is the design-SS3.4 letter Z' (the run is VOID, nothing is decided).
  reduce --dir TARGET
      Validate, then print the reduction: per scenario, per sefer-family
      arm, per comparator the frozen time GM [95% t interval, df=6] and
      dual memory rule medians vs BOTH sys and mi; the NEW on/off paired
      time for `sefer_decommit_on`/`sefer` with its UPPER bound decision
      edge; the memory substantiality check (>= 10% AND >= 16 MiB vs
      `sefer`); the control anchor `sefer_control`/`sefer` window
      [0.98, 1.02] with the SS8(a) procedure; and the outcome letter per
      design SS3.4 with precedence Z' > D > A/B/C.
  absorb --raw RAW --round R --block C --position I
      IMPORTED from the frozen p610 tools (the run-1 defect fix): parse one
      raw judge-output file and print the journal line.
  --emul
      Run docs/perf/p619/p619_slot_shell_emul.py: emulate the REAL yml
      collection + diagnostic-repeat blocks against synthetic judge
      outputs of all six arms.
  --selftest
      Substantiality / dual-rule / time-threshold exact-boundary checks
      (each threshold reachable from BOTH sides), diag-grid checks,
      strict-JSON rejection checks, the committed synthetic fixtures in
      fixtures/ run end to end (outcomes A / B / C / D, oracle VOID and
      identity Z', the closed-hole cases of design SS3.4), tampered-record
      rejection and the p619_slot.yml contract check.

Every deviation exits non-zero. Nothing here fabricates a missing value.
"""

import argparse
import json
import math
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
_P613_DIR = pathlib.Path(_HERE.parent / "p613")
_P610_DIR = pathlib.Path(_HERE.parent / "p610")
sys.path.insert(0, str(_P610_DIR))
sys.path.insert(0, str(_P613_DIR))
import p610_slot_tools as _p610  # noqa: E402  (frozen P610/P608 raw parser)
import p613_slot_tools as _p613  # noqa: E402  (frozen P613 estimator/rules)

# ---- preregistered constants (design SS3; frozen BEFORE any data) ----
SCENARIOS = _p610.SCENARIOS
SEFER_ARMS = ('sefer', 'sefer_control', 'sefer_decommit_on', 'sefer_cache_off')
OFF_ARM = 'sefer'
CONTROL_ARM = 'sefer_control'
ON_ARM = 'sefer_decommit_on'
BOUNDARY_ARM = 'sefer_cache_off'
COMPS = _p610.COMPS
ROUNDS = 7
BLOCKS_PER_COMP = len(SEFER_ARMS)                       # 4
RECORDS_PER_SCENARIO = ROUNDS * len(COMPS) * BLOCKS_PER_COMP * 4  # 224
N_RECORDS = RECORDS_PER_SCENARIO * len(SCENARIOS)       # 1344
DIAG_REPS = 5
N_DIAG = len(SCENARIOS) * len(SEFER_ARMS) * DIAG_REPS   # 120
LARGE_DEPOSIT_SCENARIOS = ('large', 'wild', 'phase')
NO_LARGE_SCENARIOS = ('growmix', 'regrow', 'grow1k')
HIT_CHURN_SCENARIOS = ('large', 'wild')
MIB = _p610.MIB
SUBSTANTIAL_RATIO = _p613.SUBSTANTIAL_RATIO             # 10% (design SS3.3a)
SUBSTANTIAL_DELTA = _p613.SUBSTANTIAL_DELTA             # 16 MiB noise guard
RATIO_MAX = _p610.RATIO_MAX                             # 1.10 dual rule p1
DELTA_MAX = _p610.DELTA_MAX                             # 64 MiB dual rule p2
TIME_ON_OFF_GUARD = 1.10        # on/off upper <= 1.10 = "not worse"
TIME_ON_OFF_IMPROVE = 0.90      # on/off upper <= 0.90 = improvement
TIME_MI_GUARD = 1.10            # owner goal: arm/mi upper <= 1.10
CONTROL_WINDOW = (0.98, 1.02)   # sefer_control/sefer (P607 SS8(a)/P615)
NOISE_BAND_BP = _p613.NOISE_BAND_BP  # 5 bp (0.05%), the P613 D tolerance
FEATURES = _p610.FEATURES                              # production internals bench-internals
PAYLOAD_START_COMPACT = _p610.PAYLOAD_START_COMPACT    # 8192
PAYLOAD_START_PRE566 = _p610.PAYLOAD_START_PRE566      # 270336
HEX40 = _p610.HEX40
HEX64 = _p610.HEX64
DIR_FILES = _p610.DIR_FILES
DIAG_FILES = ('diag.jsonl', 'diag_order.txt')

Invalid = _p610.Invalid
Void = _p610.Void
strict_json = _p610.strict_json
round_stats = _p610.round_stats
memory = _p610.memory
parse_raw = _p610.parse_raw
absorb_raw = _p610.absorb_raw
RAW_PREAMBLE = _p610.RAW_PREAMBLE
load_identity = _p610.load_identity
_read_text = _p610._read_text
substantial = _p613.substantial
_med = _p613._med
medf = _p613.medf

# ---- p619_stack oracle schema (must match examples/g1_wild_judge/p619_stack.rs) ----
P619_STACK_KEYS = ('arm', 'requested', 'resolved',
                   'decommit_platform_reclaims_and_zeroes',
                   'config_conflicts_delta', 'large_payload_decommits_delta',
                   'p381_large_cache_hits_delta', 'seg_reserved_delta',
                   'seg_released_delta')
REQUESTED_KEYS = ('decommit_cached_payload',)
RESOLVED_KEYS = ('decommit_cached_payload', 'saved_budget_bytes',
                 'headroom_bytes', 'cached_used_bytes')


# ------------------------------------------------------------------- grid
def grid_position(i):
    """Frozen serial grid (design SS3.1-3.2): per scenario, 7 rounds; per
    round two comparator groups of 16 records ((mi,sys) on even rounds,
    (sys,mi) on odd); per comparator the FOUR arm blocks in the fixed order
    (sefer, sefer_control, sefer_decommit_on, sefer_cache_off); each block
    is (arm, comp, comp, arm) with BLOCK-LOCAL positions 1..4. Returns
    (round, comparator, block_arm, position)."""
    in_scenario = i % RECORDS_PER_SCENARIO
    rd = in_scenario // (len(COMPS) * BLOCKS_PER_COMP * 4)
    rest = in_scenario % (len(COMPS) * BLOCKS_PER_COMP * 4)
    comps = ('mi', 'sys') if rd % 2 == 0 else ('sys', 'mi')
    comp = comps[rest // (BLOCKS_PER_COMP * 4)]
    pos_in = rest % (BLOCKS_PER_COMP * 4)
    block_arm = SEFER_ARMS[pos_in // 4]
    pos = (pos_in % 4) + 1
    return rd, comp, block_arm, pos


def order_line(i):
    rd, comp, block_arm, pos = grid_position(i)
    return chr(9).join([comp, str(rd), str(pos), block_arm])


def diag_grid_position(i):
    """Frozen diagnostic-repeat grid (design SS3.2): per scenario, per
    sefer-family arm block, n=5 repeats. Returns (scenario, arm, rep)."""
    per_scen = len(SEFER_ARMS) * DIAG_REPS
    scenario = SCENARIOS[i // per_scen]
    rest = i % per_scen
    arm = SEFER_ARMS[rest // DIAG_REPS]
    rep = rest % DIAG_REPS + 1
    return scenario, arm, rep


def diag_order_line(i):
    scenario, arm, rep = diag_grid_position(i)
    return chr(9).join([scenario, arm, str(rep)])


# -------------------------------------------------- frozen-rule comparators
def _gt_band(a, b, bp=NOISE_BAND_BP):
    """True iff exact median `a` exceeds exact median `b` by more than bp
    basis points (exact rational; the P613 D-form tolerance)."""
    an, ad = a
    bn, bd = b
    return (an * bd - bn * ad) * 10000 > bn * ad * bp


def paired_round_time(rows, scenario, a_arm, b_arm):
    """Paired per-round block-mean time ratio over the 7 rounds: per round
    the mean of the 4 ns_per_op samples of each arm (2 in the mi group + 2
    in the sys group), fed to the frozen P610 round_stats (GM of the ratios
    with the 95% Student-t df=6 interval)."""
    sr = [r for r in rows if r['scenario'] == scenario]
    av, bv = [], []
    for rd in range(ROUNDS):
        a = [x['ns_per_op'] for x in sr
             if x['arm'] == a_arm and x['round'] == rd]
        b = [x['ns_per_op'] for x in sr
             if x['arm'] == b_arm and x['round'] == rd]
        if len(a) != 4 or len(b) != 4:
            raise Invalid('paired time cardinality: %s %s/%s round %d (%d/%d)'
                          % (scenario, a_arm, b_arm, rd, len(a), len(b)))
        av.append(a)
        bv.append(b)
    return round_stats(av, bv)


def on_off_status(st):
    """Design SS3.3 on/off reading of one paired time interval: the UPPER
    bound is the decision edge; a point <= 1.10 with upper > 1.10 is
    'indicative, below the bar'."""
    return {
        'not_worse': st['ci_high'] <= TIME_ON_OFF_GUARD,
        'improvement': st['ci_high'] <= TIME_ON_OFF_IMPROVE,
        'indicative': (st['ci_high'] > TIME_ON_OFF_GUARD
                       and st['gm'] <= TIME_ON_OFF_GUARD),
    }


# --------------------------------------------------- per-record oracle
def _exact_keys(obj, keys, what):
    if not isinstance(obj, dict):
        raise Void(what + ' is not a JSON object')
    if set(obj) != set(keys):
        raise Void('%s keys mismatch: %r != %r' % (what, sorted(obj), sorted(keys)))


def _int_ge(v, what, minimum=0):
    if type(v) is not int or v < minimum:
        raise Void('%s must be an integer >= %d, got %r' % (what, minimum, v))


def _bool(v, what):
    if type(v) is not bool:
        raise Void('%s must be a boolean, got %r' % (what, v))


def _check_p619_oracle(r, lineno, scenario, arm):
    """Per-record R26-4 (requested/resolved decommit flag + conflicts==0) and
    R30-8 (LARGE_PAYLOAD_DECOMMITS / P381_LARGE_CACHE_HITS activation) oracle
    on a sefer-family record (design SS3.5)."""
    canonical = OFF_ARM if arm == CONTROL_ARM else arm
    p = r.get('p619_stack')
    what = 'record %d (%s/%s)' % (lineno, scenario, arm)
    if not isinstance(p, dict):
        raise Void('%s lacks the p619_stack oracle object (R26-4: a '
                   'sefer-family record without config evidence is not usable)'
                   % what)
    _exact_keys(p, P619_STACK_KEYS, what + '.p619_stack')
    if p['arm'] != canonical:
        raise Void('%s: p619_stack.arm %r != %r' % (what, p['arm'], canonical))
    req, res = p['requested'], p['resolved']
    _exact_keys(req, REQUESTED_KEYS, what + '.p619_stack.requested')
    _exact_keys(res, RESOLVED_KEYS, what + '.p619_stack.resolved')
    expect_flag = arm == ON_ARM
    _bool(req['decommit_cached_payload'], what + ' requested flag')
    _bool(res['decommit_cached_payload'], what + ' resolved flag')
    if req['decommit_cached_payload'] != expect_flag:
        raise Void('%s: REQUESTED decommit_cached_payload %r != %r (design SS3.1)'
                   % (what, req['decommit_cached_payload'], expect_flag))
    if res['decommit_cached_payload'] != expect_flag:
        raise Void('%s: RESOLVED decommit_cached_payload %r != %r (R26-4: the '
                   'arm did not run under its labelled config)'
                   % (what, res['decommit_cached_payload'], expect_flag))
    _int_ge(p['config_conflicts_delta'], what + ' config_conflicts_delta')
    if p['config_conflicts_delta'] != 0:
        raise Void('%s: nonzero config_conflicts_delta %r'
                   % (what, p['config_conflicts_delta']))
    _bool(p['decommit_platform_reclaims_and_zeroes'], what + ' platform flag')
    platform = p['decommit_platform_reclaims_and_zeroes']
    for key in ('large_payload_decommits_delta', 'p381_large_cache_hits_delta',
                'seg_reserved_delta', 'seg_released_delta'):
        _int_ge(p[key], what + ' ' + key)
    if type(res['headroom_bytes']) is not int or res['headroom_bytes'] < 0:
        raise Void('%s: resolved headroom_bytes missing' % what)
    _int_ge(res['cached_used_bytes'], what + ' resolved cached_used_bytes')
    if res['saved_budget_bytes'] is not None:
        _int_ge(res['saved_budget_bytes'], what + ' resolved saved_budget_bytes')
    dec = p['large_payload_decommits_delta']
    hits = p['p381_large_cache_hits_delta']
    if expect_flag:
        if scenario in LARGE_DEPOSIT_SCENARIOS:
            if platform and dec == 0:
                raise Void('%s: zero LARGE_PAYLOAD_DECOMMITS in %s (R30-8: the '
                           'deposit decommit never activated)' % (what, scenario))
            if not platform and dec != 0:
                raise Void('%s: %d LARGE_PAYLOAD_DECOMMITS on a query-false '
                           'platform' % (what, dec))
        if scenario in NO_LARGE_SCENARIOS and dec != 0:
            raise Void('%s: %d LARGE_PAYLOAD_DECOMMITS in %s (no Large '
                       'deposits exist there)' % (what, dec, scenario))
        if scenario in HIT_CHURN_SCENARIOS and hits == 0:
            raise Void('%s: zero P381_LARGE_CACHE_HITS in %s (R30-8: the '
                       'hit-side re-fault cost was never exercised)'
                       % (what, scenario))
    elif dec != 0:
        raise Void('%s: %d LARGE_PAYLOAD_DECOMMITS on an OFF arm (R30-8 inverse)'
                   % (what, dec))


def _check_schema(r, i, scenario, arm, block_arm):
    """Common per-record schema checks (schema/finite numbers + the compact
    payload-start oracle). `block_arm` selects the Void vs Invalid class of
    a compact-activation mismatch (design SS3.2: sefer-family builds are
    exact `production internals bench-internals`)."""
    if not isinstance(r, dict) or r.get('scenario') != scenario or r.get('arm') != arm:
        raise Invalid('arm/scenario mismatch at record %d' % (i + 1))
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
    want_cp = ('compact-on', True, True, PAYLOAD_START_COMPACT,
               PAYLOAD_START_COMPACT)
    if not isinstance(cp, dict) or (
            cp.get('binary_mode'), cp.get('feature_enabled'),
            cp.get('effective_compact'), cp.get('payload_start_bytes'),
            cp.get('expected_payload_start_bytes')) != want_cp:
        if block_arm in SEFER_ARMS:
            raise Void('compact activation mismatch at sefer-family record %d: '
                       'payload start %r, expected %d (a payload start of %d '
                       'means the arm was NOT built as the current default)'
                       % (i + 1, cp.get('payload_start_bytes')
                          if isinstance(cp, dict) else cp,
                          PAYLOAD_START_COMPACT, PAYLOAD_START_PRE566))
        raise Invalid('compact activation mismatch at record %d' % (i + 1))


# ------------------------------------------------------------- validation
def load_records(journal_lines, order_lines):
    """Grid + schema + oracle validation; returns ordered clean records."""
    if len(order_lines) != len(journal_lines):
        raise Invalid('order/journal row count mismatch: %d vs %d'
                      % (len(order_lines), len(journal_lines)))
    if len(journal_lines) != N_RECORDS:
        raise Void('expected %d records, got %d' % (N_RECORDS, len(journal_lines)))
    rows = []
    for i, line in enumerate(journal_lines):
        scenario = SCENARIOS[i // RECORDS_PER_SCENARIO]
        rd, comp, block_arm, pos = grid_position(i)
        if order_lines[i].split(chr(9)) != [comp, str(rd), str(pos), block_arm]:
            raise Invalid('expected block order at %s round %d: %s position %d %s'
                          % (scenario, rd, comp, pos, block_arm))
        expected_arm = block_arm if pos in (1, 4) else comp
        r = strict_json(line)
        _check_schema(r, i, scenario, expected_arm, block_arm)
        if r.get('round') != rd or r.get('block') != comp or r.get('position') != pos:
            raise Invalid('journal order mismatch at record %d' % (i + 1))
        if expected_arm in SEFER_ARMS:
            _check_p619_oracle(r, i + 1, scenario, expected_arm)
        rows.append(dict(r, _blk=block_arm))
    for scenario in SCENARIOS:
        sr = [x for x in rows if x['scenario'] == scenario]
        if len(sr) != RECORDS_PER_SCENARIO:
            raise Invalid('scenario cardinality: ' + scenario)
        for arm in SEFER_ARMS + COMPS:
            members = [x for x in sr if x['arm'] == arm]
            if not members:
                raise Invalid('missing arm records: %s/%s' % (scenario, arm))
            if len({x['ops'] for x in members}) != 1 or \
               len({x['checksum'] for x in members}) != 1:
                raise Invalid('ops/checksum disagreement within %s/%s' % (scenario, arm))
    return rows


def load_diag_records(diag_lines, diag_order_lines, clean_rows):
    """Diagnostic-repeat grid + schema + oracle validation (design SS3.2:
    n=5 repeats per (sefer-family arm, scenario); diagnostics are mechanism
    evidence, never timing evidence, and must replicate the clean
    workload's ops/checksum for the same scenario+arm)."""
    if len(diag_order_lines) != len(diag_lines):
        raise Invalid('diag order/journal row count mismatch: %d vs %d'
                      % (len(diag_order_lines), len(diag_lines)))
    if len(diag_lines) != N_DIAG:
        raise Void('expected %d diagnostic records, got %d'
                   % (N_DIAG, len(diag_lines)))
    ident = {}
    for x in clean_rows:
        ident.setdefault((x['scenario'], x['arm']), (x['ops'], x['checksum']))
    rows = []
    for i, line in enumerate(diag_lines):
        scenario, arm, rep = diag_grid_position(i)
        if diag_order_lines[i].split(chr(9)) != [scenario, arm, str(rep)]:
            raise Invalid('expected diagnostic order at %s %s rep %d' % (scenario, arm, rep))
        r = strict_json(line)
        _check_schema(r, i, scenario, arm, arm)
        if (r.get('round'), r.get('block'), r.get('position')) != (rep, 'diag', 0):
            raise Invalid('diagnostic order mismatch at record %d' % (i + 1))
        if (r.get('ops'), r.get('checksum')) != ident.get((scenario, arm)):
            raise Invalid('diag workload identity mismatch at %s/%s' % (scenario, arm))
        if arm in SEFER_ARMS:
            _check_p619_oracle(r, i + 1, scenario, arm)
        rows.append(r)
    return rows


def collect(d):
    d = pathlib.Path(d)
    ident = load_identity(d)
    journal = _read_text(d, 'journal.jsonl').splitlines()
    order = _read_text(d, 'order.txt').splitlines()
    rows = load_records(journal, order)
    for name in DIAG_FILES:
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    diag_lines = _read_text(d, 'diag.jsonl').splitlines()
    diag_order = _read_text(d, 'diag_order.txt').splitlines()
    diag = load_diag_records(diag_lines, diag_order, rows)
    return ident, rows, diag


# ---------------------------------------------------------------- reduce
def reduce_run(rows):
    out = {}
    for scenario in SCENARIOS:
        sr = [r for r in rows if r['scenario'] == scenario]
        cell = {'scenario': scenario}
        for arm in SEFER_ARMS:
            sub = {'arm': arm}
            for comp in COMPS:
                av, bv = [], []
                for rd in range(ROUNDS):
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
                a_rss = [x['peak_rss'] for x in sr
                         if x['arm'] == arm and x['block'] == comp]
                b_rss = [x['peak_rss'] for x in sr
                         if x['arm'] == comp and x['_blk'] == arm]
                if len(a_rss) != len(b_rss) != 14:
                    raise Invalid('arm cardinality: %s %s %s' % (scenario, arm, comp))
                sub[comp] = {'time': st, 'rss': memory(a_rss, b_rss)}
            vs = {}
            for comp in COMPS:
                arm_rss = [x['peak_rss'] for x in sr
                           if x['arm'] == arm and x['block'] == comp]
                sefer_rss = [x['peak_rss'] for x in sr
                             if x['arm'] == OFF_ARM and x['block'] == comp]
                vs[comp] = substantial(arm_rss, sefer_rss)
            vs['substantial'] = all(vs[c]['substantial'] for c in COMPS)
            sub['vs_sefer'] = vs
            cell[arm] = sub
        cell['on_off_time'] = paired_round_time(rows, scenario, ON_ARM, OFF_ARM)
        cell['control_time'] = paired_round_time(rows, scenario, CONTROL_ARM, OFF_ARM)
        cell['boundary_time'] = paired_round_time(rows, scenario, BOUNDARY_ARM, OFF_ARM)
        cell['_med'] = {arm: _med([x['peak_rss'] for x in sr if x['arm'] == arm])
                        for arm in SEFER_ARMS}
        out[scenario] = cell
    return out


# ------------------------------------------------------- outcome SS3.4
def contradictions(results):
    """Design SS3.4 letter D, WITHIN this run against its own sefer and
    sefer_cache_off blocks only: (a) the ON arm's memory reduction exceeds
    the boundary block's own reduction in the same scenario (its median
    peak sits BELOW the boundary's beyond the 5 bp noise band), or (b) the
    boundary block fails to reduce the `large`/`wild` peak relative to this
    run's own sefer beyond the noise band."""
    hits = []
    for s in SCENARIOS:
        m = results[s]['_med']
        if _gt_band(m[BOUNDARY_ARM], m[ON_ARM]):
            hits.append('D form (a): %s: ON median peak below the '
                        'sefer_cache_off boundary beyond the %d bp noise band'
                        % (s, NOISE_BAND_BP))
    for s in ('large', 'wild'):
        m = results[s]['_med']
        if not _gt_band(m[OFF_ARM], m[BOUNDARY_ARM]):
            hits.append('D form (b): %s: sefer_cache_off does NOT reduce the '
                        'median peak vs sefer beyond the %d bp noise band'
                        % (s, NOISE_BAND_BP))
    return hits


def control_status(results):
    st = {s: results[s]['control_time'] for s in SCENARIOS}
    trusted = {s: (t['ci_low'] >= CONTROL_WINDOW[0]
                   and t['ci_high'] <= CONTROL_WINDOW[1])
               for s, t in st.items()}
    return st, trusted


def outcome(results):
    """Design SS3.4 outcome letter from WITHIN-RUN data only. Precedence:
    Z' (validation-level Void, raised before this function) > D > A/B/C
    with C decided BEFORE A/B regardless of any time-guard violation."""
    d_hits = contradictions(results)
    sub_scen = [s for s in SCENARIOS
                if results[s][ON_ARM]['vs_sefer']['substantial']]
    _ctrl, trusted = control_status(results)
    timing_unknown = not all(trusted.values())
    on_off_guard_fail = [s for s in SCENARIOS
                         if results[s]['on_off_time']['ci_high'] > TIME_ON_OFF_GUARD]
    mi_guard_fail = [s for s in SCENARIOS
                     if results[s][ON_ARM]['mi']['time']['ci_high'] > TIME_MI_GUARD]
    new_breach = []
    for s in SCENARIOS:
        for comp in COMPS:
            if (results[s][ON_ARM][comp]['rss']['breach']
                    and not results[s][OFF_ARM][comp]['rss']['breach']):
                new_breach.append('%s vs %s' % (s, comp))
    info = {
        'substantial_scenarios': sub_scen,
        'd_hits': d_hits,
        'on_off_guard_fail': on_off_guard_fail,
        'mi_guard_fail': mi_guard_fail,
        'new_dual_rule_breach': new_breach,
        'control_trusted': trusted,
        'timing_unknown': timing_unknown,
    }
    if d_hits:
        return 'D', info
    if not sub_scen:
        return 'C', info
    if timing_unknown:
        return 'B', info
    if len(sub_scen) >= 2 and not (on_off_guard_fail or mi_guard_fail or new_breach):
        return 'A', info
    return 'B', info


# ---------------------------------------------------------------- render
def render(ident, results):
    lines = ['# P619 reduction (generated by p619_slot_tools.py; no result file touched)', '',
             'identity: commit %s tree %s features `%s` cargo-lock sha256 %s'
             % (ident['commit'], ident['tree'], ident['features'],
                ident['cargo_lock_sha256']),
             'oracle: sefer-family payload start %d B (compact-on) OK; per-record'
             % PAYLOAD_START_COMPACT,
             'p619_stack R26-4 requested/resolved + conflicts==0 and R30-8',
             'LARGE_PAYLOAD_DECOMMITS / P381_LARGE_CACHE_HITS oracles OK.',
             'Substantiality (design SS3.3a, frozen BEFORE data): per scenario and',
             'ON arm vs sefer, median peak lower by >= 10%% AND >= %d MiB.'
             % (SUBSTANTIAL_DELTA // MIB),
             'Dual memory rule vs sys/mi (> 1.10 AND > 64 MiB) is a breach',
             'indicator (SS3.3b); the time columns use the frozen slot estimator',
             '(GM of per-round block-mean log ratios, Student-t df=6).',
             'No outcome changes any default (design SS3.4).', '',
             '| scenario | arm | substantial vs sefer | sefer med / arm med (bytes) | ratio | delta (MiB) | mem rule vs sys | mem rule vs mi | time GM vs mi [95% CI] | time GM vs sys [95% CI] |',
             '|---|---|---|---|---:|---:|---|---|---|---|']
    for s in SCENARIOS:
        for arm in SEFER_ARMS:
            cell = results[s][arm]
            vs = cell['vs_sefer']
            fmt = lambda g: ('%.4f [%.4f, %.4f]' % (g['gm'], g['ci_low'], g['ci_high']))
            lines.append('| %s | %s | %s | %.0f / %.0f | %.4f | %+.1f | %s | %s | %s | %s |'
                         % (s, arm, 'YES' if vs['substantial'] else 'no',
                            vs['mi']['b'], vs['mi']['a'], vs['mi']['ratio'],
                            vs['mi']['delta_bytes'] / MIB,
                            'BREACH' if cell['sys']['rss']['breach'] else 'no breach',
                            'BREACH' if cell['mi']['rss']['breach'] else 'no breach',
                            fmt(cell['mi']['time']), fmt(cell['sys']['time'])))
    lines += ['', 'on/off time (sefer_decommit_on/sefer; UPPER bound is the '
              'decision edge, upper <= 1.10 not worse, upper <= 0.90 improvement):']
    for s in SCENARIOS:
        t = results[s]['on_off_time']
        st = on_off_status(t)
        lines.append('- %s: GM %.4f [%.4f, %.4f] -> not worse %s, improvement '
                     '%s%s' % (s, t['gm'], t['ci_low'], t['ci_high'],
                               'PASS' if st['not_worse'] else 'FAIL',
                               'YES' if st['improvement'] else 'no',
                               ' (indicative, below the bar)' if st['indicative'] else ''))
    lines += ['', 'control anchor (sefer_control/sefer; window [0.98, 1.02], '
              'P607 SS8(a) procedure):']
    _ctrl, trusted = control_status(results)
    for s in SCENARIOS:
        t = results[s]['control_time']
        lines.append('- %s: CI [%.4f, %.4f]: %s'
                     % (s, t['ci_low'], t['ci_high'],
                        'PASS' if trusted[s] else 'timing UNKNOWN'))
    if not all(trusted.values()):
        lines.append('SS8(a): re-dispatch THIS SAME slot definition up to two '
                     'additional repeats (same commit, same arm list) before any '
                     'verdict is written; after two failures the TIME axis is '
                     'UNKNOWN, every time guard is treated as unsatisfied (so '
                     'outcome A cannot fire) and the memory rule decides B vs C.')
    lines += ['', 'boundary time (sefer_cache_off/sefer; INFORMATIONAL, the '
              'upper bound of the flag time cost):']
    for s in SCENARIOS:
        t = results[s]['boundary_time']
        lines.append('- %s: GM %.4f [%.4f, %.4f]'
                     % (s, t['gm'], t['ci_low'], t['ci_high']))
    letter, info = outcome(results)
    lines += ['', 'outcome (design SS3.4): %s' % letter]
    lines.append('- ON substantial in: %s'
                 % (', '.join(info['substantial_scenarios']) or 'none'))
    for h in info['d_hits']:
        lines.append('- D contradiction: %s' % h)
    if info['on_off_guard_fail']:
        lines.append('- on/off time guard failed (> %.2f): %s'
                     % (TIME_ON_OFF_GUARD, ', '.join(info['on_off_guard_fail'])))
    if info['mi_guard_fail']:
        lines.append('- arm/mi time guard failed (> %.2f): %s'
                     % (TIME_MI_GUARD, ', '.join(info['mi_guard_fail'])))
    if info['new_dual_rule_breach']:
        lines.append('- NEW dual-rule breach vs mi/sys: %s'
                     % ', '.join(info['new_dual_rule_breach']))
    if info['timing_unknown']:
        lines.append('- time axis UNKNOWN (control anchor outside [0.98, 1.02])')
    if letter == 'A':
        lines.append('A: default ON justified subject to the owner final sign-off; '
                     'NO default was changed by this tool')
    elif letter == 'B':
        lines.append('B: memory better but not A; decision RETURNS TO THE OWNER, '
                     'default stays OFF; NO silent default-ON')
    elif letter == 'C':
        lines.append('C: no substantial memory win anywhere; flip cancelled, the '
                     'flag ships as documented opt-in')
    elif letter == 'D':
        lines.append('D: stop; reconcile the within-run contradiction before any '
                     'flag/default conclusion; the default is untouched')
    return chr(10).join(lines) + chr(10)


# ----------------------------------------------------------------- CLI
def run_validate(d):
    ident, rows, _diag = collect(d)
    results = reduce_run(rows)
    letter, _info = outcome(results)
    print('validate OK: %d clean records + %d diagnostic records, %d scenarios, '
          'features `%s`, sefer-family payload start %d B (compact-on), outcome %s'
          % (N_RECORDS, N_DIAG, len(SCENARIOS), ident['features'],
             PAYLOAD_START_COMPACT, letter))
    for s in SCENARIOS:
        vs = results[s][ON_ARM]['vs_sefer']
        print('  %-8s %-17s vs sefer: ratio %.4f delta %+.1f MiB -> %s'
              % (s, ON_ARM, vs['mi']['ratio'], vs['mi']['delta_bytes'] / MIB,
                 'SUBSTANTIAL' if vs['substantial'] else 'no'))
    return 0


# -------------------------------------------------------------- selftest
FIXTURES = _HERE / 'fixtures'


def fixture_rows(name):
    text = (FIXTURES / (name + '.jsonl')).read_bytes().decode('utf-8')
    lines = text.splitlines()
    return load_records(lines, [order_line(i) for i in range(len(lines))])


def _const_time(ratio):
    return round_stats([[1000.0 * ratio] * 4 for _ in range(ROUNDS)],
                       [[1000.0] * 4 for _ in range(ROUNDS)])


def _diag_from_fixture(rows):
    """Build a valid diagnostic-repeat journal from a clean fixture (the
    committed fixtures are clean journals only; the diag contract is the
    same record schema with round=rep, block=diag, position=0)."""
    by = {}
    for x in rows:
        by.setdefault((x['scenario'], x['arm']), x)
    lines, orders = [], []
    for i in range(N_DIAG):
        scenario, arm, rep = diag_grid_position(i)
        rec = dict(by[(scenario, arm)])
        rec['round'], rec['block'], rec['position'] = rep, 'diag', 0
        lines.append(json.dumps(rec, separators=(',', ':')))
        orders.append(diag_order_line(i))
    return lines, orders


def check_slot_yml_contract(path=None):
    """Fail-closed contract check of p619_slot.yml against this module's
    frozen constants: manual-only workflow_dispatch with `runner` and
    `seed` inputs, ONE job, ONE host, features EXACTLY
    `production internals bench-internals`, the frozen grid/arms/rounds,
    block-local positions 1..4 with order.txt carrying the block arm, the
    diag n=5 repeats, the absorbtion through this script, and no
    contradiction with the constants below."""
    p = pathlib.Path(path or (pathlib.Path(__file__).resolve().with_name(
        'p619_slot.yml')))
    raw = p.read_bytes()
    if b'\r' in raw:
        raise Invalid('CR byte in ' + p.name)
    text = raw.decode('utf-8')
    code = chr(10).join(l for l in text.splitlines()
                        if not l.lstrip().startswith('#'))
    def need(cond, why):
        if not cond:
            raise Invalid('p619_slot.yml contract: ' + why)
    need(text.startswith('# DOCS-TREE ONLY'), 'missing DOCS-TREE ONLY header')
    need('workflow_dispatch:' in code, 'workflow_dispatch trigger missing')
    need('pull_request' not in code and chr(10) + '  push:' not in code,
         'manual-only slot: pull_request/push trigger present')
    need('.github/' not in code, 'must not reference .github/ paths')
    need('      runner:' in code and '      seed:' in code,
         'workflow_dispatch inputs must be exactly runner and seed')
    jobs = code.split('jobs:', 1)[1]
    job_keys = [l for l in jobs.splitlines()
                if l.startswith('  ') and not l.startswith('   ')
                and l.rstrip().endswith(':')]
    need(len(job_keys) == 1, 'expected exactly ONE job, got %d' % len(job_keys))
    need(code.count('runs-on: ${{ inputs.runner }}') == 1,
         'expected ONE `runs-on: ${{ inputs.runner }}` (one host)')
    need('cargo build --release --example g1_wild_judge --features '
         'production,internals,bench-internals' in code,
         'features must be exactly production,internals,bench-internals')
    need("printf 'production internals bench-internals\\n' > target/p619/features.txt"
         in code, 'identity features.txt must be exactly the frozen string')
    need('scenarios=(%s)' % ' '.join(SCENARIOS) in code,
         'scenario list disagrees with SCENARIOS')
    need('for round in 0 1 2 3 4 5 6' in code, 'the grid must be 7 rounds')
    need('arms=(%s)' % ' '.join(SEFER_ARMS) in code,
         'arm list disagrees with SEFER_ARMS')
    need('if (( round % 2 == 0 )); then comps=(mi sys); else comps=(sys mi); fi'
         in code, 'comparator alternation line missing')
    need('pos=$(( (index - 1) % 4 + 1 ))' in code,
         'block-local position 1..4 formula missing')
    need('printf \'%s\\t%s\\t%s\\t%s\\n\' "$comparator" "$round" "$pos" "$block" '
         '>> "$out/order.txt"' in code,
         'order.txt must carry the comparator/round/position/block arm')
    need('python3 -B -I docs/perf/p619/p619_slot_tools.py absorb --raw "$raw" '
         '--round "$round" --block "$comparator" --position "$pos"' in code,
         'collection must absorb raw files via this script')
    need('test "$(wc -l < "$out/journal.jsonl")" -eq %d' % N_RECORDS in code,
         'clean record count check disagrees with N_RECORDS')
    need('for rep in 1 2 3 4 5' in code, 'diag repeats must be n=5')
    need('test "$(wc -l < "$out/diag.jsonl")" -eq %d' % N_DIAG in code,
         'diag record count check disagrees with N_DIAG')
    need('python3 -B -I docs/perf/p619/p619_slot_tools.py reduce --dir '
         'target/p619' in code, 'missing reduce invocation')
    for frozen in ('docs/perf/p607/', 'docs/perf/p610/', 'docs/perf/p613/',
                   'docs/perf/p615/'):
        need(frozen not in code, 'must not invoke frozen slot package ' + frozen)
    need('env -i PATH="$PATH" HOME="$HOME"' in code, 'env -i launch missing')
    return True


def selftest():
    # 1. frozen formula boundaries, each reachable from BOTH sides.
    assert substantial([110 * MIB] * 2, [100 * MIB])['substantial'] is False
    assert substantial([90 * MIB] * 2, [100 * MIB])['substantial'] is False, \
        '10% below but 16 MiB guard missed'
    assert substantial([1800 * MIB] * 2, [2000 * MIB])['substantial'] is True, \
        'exactly 10% below with 200 MiB: substantial'
    assert substantial([1800 * MIB + 1] * 2, [2000 * MIB])['substantial'] is False
    assert substantial([84 * MIB] * 2, [100 * MIB])['substantial'] is True
    assert not memory([1100 * MIB, 1100 * MIB], [1000 * MIB])['breach'], \
        'ratio exactly 1.10 is not > 1.10'
    assert memory([164 * MIB, 164 * MIB + 1], [100 * MIB, 100 * MIB])['breach']
    assert not memory([1000 * MIB + 64 * MIB, 1000 * MIB + 64 * MIB],
                      [1000 * MIB, 1000 * MIB])['breach'], \
        'delta exactly 64 MiB is not > 64 MiB'
    assert memory([1110 * MIB, 1110 * MIB], [1000 * MIB, 1000 * MIB])['breach']
    # 2. on/off time threshold on BOTH sides (upper bound is the edge).
    assert on_off_status(_const_time(1.10))['not_worse'] is True
    assert on_off_status(_const_time(1.101))['not_worse'] is False
    assert on_off_status(_const_time(0.90))['improvement'] is True
    assert on_off_status(_const_time(0.901))['improvement'] is False
    jitter = round_stats([[1000.0 * m] * 4 for m in (1.0, 1.0, 1.0, 1.05, 1.05, 1.2, 1.3)],
                         [[1000.0] * 4 for _ in range(ROUNDS)])
    st = on_off_status(jitter)
    assert (st['not_worse'] is False and st['indicative'] is True
            and jitter['gm'] <= TIME_ON_OFF_GUARD < jitter['ci_high']), jitter
    # 3. control anchor window on BOTH sides.
    for r, ok in ((1.02, True), (1.0204, False), (0.98, True), (0.9795, False)):
        t = _const_time(r)
        assert (CONTROL_WINDOW[0] <= t['ci_low'] <= t['ci_high'] <= CONTROL_WINDOW[1]) is ok, (r, t)
    # 4. exact medians and the D noise band on BOTH sides.
    assert medf([3, 1, 2]) == 2.0 and medf([4, 1, 3, 2]) == 2.5
    assert not _gt_band(_med([100 * MIB + 40 * 1024] * 2), _med([100 * MIB] * 2))
    assert not _gt_band(_med([100 * MIB + 50 * 1024] * 2), _med([100 * MIB] * 2))
    assert _gt_band(_med([100 * MIB + 60 * 1024] * 2), _med([100 * MIB] * 2))
    assert _gt_band(_med([101 * MIB] * 2), _med([100 * MIB] * 2))
    assert not _gt_band(_med([99 * MIB] * 2), _med([100 * MIB] * 2))
    # 5. grid monotonicity: every scenario/round/comp/block/position unique.
    seen = set()
    for i in range(N_RECORDS):
        key = (SCENARIOS[i // RECORDS_PER_SCENARIO],) + grid_position(i)
        assert key not in seen, key
        seen.add(key)
    assert len(seen) == N_RECORDS == 1344
    assert len({diag_grid_position(i) for i in range(N_DIAG)}) == N_DIAG == 120
    # 6. strict_json / parse_raw fail-closed contracts (imported frozen).
    strict_json(b'{"a": 1}')
    for bad in (b'{"a": 1, "a": 2}', b'{"a": NaN}', b'{"a": Infinity}',
                b'{"a": 1e999}', 'not json'):
        try:
            strict_json(bad)
            raise AssertionError('strict_json accepted: ' + repr(bad))
        except Invalid:
            pass
    assert parse_raw('RESULT elapsed_ns=1\n{"a":1}\n') == {'a': 1}
    for bad in ('', '{"a":1}', '{"a":1}\n{"b":2}\n',
                'RESULT k=v\n{"a":1}\nRESULT k2=v2\n', 'RESULT bad here\n{"a":1}\n'):
        try:
            parse_raw(bad)
            raise AssertionError('parse_raw accepted: ' + repr(bad))
        except Invalid:
            pass
    # 7. committed fixtures: each outcome letter + Z' reachable.
    ident = {'commit': '0' * HEX40, 'tree': '0' * HEX40,
             'features': FEATURES, 'cargo_lock_sha256': '0' * HEX64}
    res_a = reduce_run(fixture_rows('pass'))
    letter, info = outcome(res_a)
    assert letter == 'A' and not info['d_hits'], (letter, info)
    assert info['substantial_scenarios'] == ['large', 'wild'], info
    out_a = render(ident, res_a)
    assert 'outcome (design SS3.4): A' in out_a and 'BREACH' not in out_a
    res_one = reduce_run(fixture_rows('one_scenario'))
    letter, info = outcome(res_one)
    assert letter == 'B' and info['substantial_scenarios'] == ['large'], \
        (letter, info)
    assert not info['on_off_guard_fail'] and not info['mi_guard_fail']
    res_c = reduce_run(fixture_rows('breach'))
    letter, info = outcome(res_c)
    assert letter == 'C' and not info['substantial_scenarios'], (letter, info)
    assert info['on_off_guard_fail'] and info['mi_guard_fail'], info
    assert info['new_dual_rule_breach'], info
    assert 'BREACH' in render(ident, res_c)
    res_d = reduce_run(fixture_rows('outd'))
    letter, info = outcome(res_d)
    assert letter == 'D' and any('form (a)' in h for h in info['d_hits']), \
        (letter, info)
    assert len(info['substantial_scenarios']) >= 2, \
        'D must take precedence over a would-be A'
    # 8. closed-hole checks of design SS3.4 (in-memory mutations).
    import copy
    res = copy.deepcopy(res_a)
    for s in SCENARIOS:
        res[s]['control_time'] = {'ci_low': 1.05, 'ci_high': 1.05, 'gm': 1.05}
    letter, info = outcome(res)
    assert letter == 'B' and info['timing_unknown'], \
        'control failure -> time UNKNOWN -> A impossible -> B'
    res = copy.deepcopy(res_c)
    for s in SCENARIOS:
        res[s]['control_time'] = {'ci_low': 1.05, 'ci_high': 1.05, 'gm': 1.05}
    assert outcome(res)[0] == 'C', 'memory decides C even when time is UNKNOWN'
    # on/off guard mutation: one scenario slowed -> B (both guard lists fire).
    rows_guard = fixture_rows('pass')
    for x in rows_guard:
        if x['scenario'] == 'large' and x['arm'] == ON_ARM:
            x['ns_per_op'] = x['ns_per_op'] * 1.25
    res_g = reduce_run(rows_guard)
    letter, info = outcome(res_g)
    assert letter == 'B' and info['on_off_guard_fail'] == ['large'], (letter, info)
    # just inside the guard (1.05) stays A: the other side of 1.10.
    rows_ok = fixture_rows('pass')
    for x in rows_ok:
        if x['scenario'] == 'large' and x['arm'] == ON_ARM:
            x['ns_per_op'] = x['ns_per_op'] * 1.05
    assert outcome(reduce_run(rows_ok))[0] == 'A'
    # 9. diagnostic-repeat grid: valid from a fixture, tampered -> Void.
    pass_rows = fixture_rows('pass')
    lines, orders = _diag_from_fixture(pass_rows)
    diag = load_diag_records(lines, orders, pass_rows)
    assert len(diag) == N_DIAG
    bad_diag = [json.loads(l) for l in lines]
    bad_diag[0]['p619_stack']['large_payload_decommits_delta'] = 7
    try:
        load_diag_records([json.dumps(x, separators=(',', ':')) for x in bad_diag],
                          orders, pass_rows)
        raise AssertionError('tampered diag record accepted')
    except Void as e:
        assert 'OFF arm' in str(e), str(e)
    # 10. Z' (VOID) fixtures: oracle failure and identity/collection failure.
    try:
        fixture_rows('void')
        raise AssertionError('void fixture accepted: R30-8 oracle did not fire')
    except Void as e:
        assert 'LARGE_PAYLOAD_DECOMMITS' in str(e), str(e)
    try:
        fixture_rows('zprime')
        raise AssertionError('zprime fixture accepted: identity oracle did not fire')
    except Void as e:
        assert 'payload start' in str(e), str(e)
    # Z' precedence over D: a D-shaped fixture with an oracle failure is Z'.
    bad = [json.loads(l) for l in
           (FIXTURES / 'outd.jsonl').read_text(encoding='utf-8').splitlines()]
    for x in bad:
        if x.get('arm') == ON_ARM and x.get('scenario') == 'large':
            x['p619_stack']['large_payload_decommits_delta'] = 0
            break
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in bad],
                     [order_line(i) for i in range(len(bad))])
        raise AssertionError('Z-over-D fixture accepted')
    except Void:
        pass
    # 11. tampered-record rejections (R26-4 and schema).
    base = [json.loads(l) for l in
            (FIXTURES / 'pass.jsonl').read_text(encoding='utf-8').splitlines()]
    for mutate, needle in (
        (lambda p: p.update(resolved={**p['resolved'],
                                      'decommit_cached_payload': False}),
         'RESOLVED'),
        (lambda p: p.update(config_conflicts_delta=1), 'config_conflicts'),
        (lambda p: p.update(decommit_platform_reclaims_and_zeroes='yes'),
         'boolean'),
    ):
        bad = json.loads(json.dumps(base))
        for x in bad:
            if x.get('arm') == ON_ARM:
                mutate(x['p619_stack'])
                break
        try:
            load_records([json.dumps(x, separators=(',', ':')) for x in bad],
                         [order_line(i) for i in range(len(bad))])
            raise AssertionError('tampered record accepted: ' + needle)
        except Void as e:
            assert needle in str(e), (needle, str(e))
    bad = json.loads(json.dumps(base))
    for x in bad:
        if x.get('arm') == OFF_ARM:
            x['round'] = 99
            break
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in bad],
                     [order_line(i) for i in range(len(bad))])
        raise AssertionError('journal order mismatch accepted')
    except Invalid as e:
        assert 'order' in str(e), str(e)
    # 12. the yml has no contradictions with the frozen tool constants and
    # the emulator file LOADS by path (under -I the script dir is off
    # sys.path; the --emul CLI mode loads it the same way).
    assert check_slot_yml_contract(), 'p619_slot.yml contract failed'
    import importlib.util
    emu_path = pathlib.Path(__file__).resolve().with_name(
        'p619_slot_shell_emul.py')
    assert emu_path.is_file(), 'missing emulator file: %s' % emu_path.name
    spec = importlib.util.spec_from_file_location(
        'p619_slot_shell_emul_selftest', emu_path)
    emu = importlib.util.module_from_spec(spec)
    sys.modules.setdefault('p619_slot_tools', sys.modules[__name__])
    spec.loader.exec_module(emu)
    assert callable(emu.emul)
    print('P619 slot tools selftest OK')
    return 0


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
            import importlib.util
            sys.modules.setdefault('p619_slot_tools', sys.modules[__name__])
            emu_path = pathlib.Path(__file__).resolve().with_name(
                'p619_slot_shell_emul.py')
            spec = importlib.util.spec_from_file_location(
                'p619_slot_shell_emul', emu_path)
            emu = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(emu)
            return emu.emul()
        if a.mode == 'absorb':
            sys.stdout.buffer.write(
                (absorb_raw(a.raw, a.round, a.block, a.position)
                 + '\n').encode('ascii'))
            return 0
        if a.mode == 'validate':
            return run_validate(a.dir)
        if a.mode == 'reduce':
            ident, rows, _diag = collect(a.dir)
            sys.stdout.write(render(ident, reduce_run(rows)))
            return 0
        p.error('missing subcommand')
    except Void as e:
        print("P619 slot tools: VOID (design SS3.4 outcome Z' - nothing is "
              "decided): " + str(e), file=sys.stderr)
        return 3
    except Exception as e:
        print('P619 slot tools: ' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
