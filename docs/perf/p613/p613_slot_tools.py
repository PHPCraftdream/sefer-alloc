#!/usr/bin/env python3
"""P613 boundary-arm slot validator / reducer / selftest.

Task #524 (parent #502); design docs/perf/P613_PEAK_RSS_RETENTION_SHARE_
DESIGN.md (SS2-SS3); slot docs/perf/p613/p613_slot.yml (manual-dispatch
only; DOCS-TREE ONLY until an owner copies it over a disposable workflow).
Standard library only; no cargo, no measurements, no network. Run with
`python -B -I`. The estimator (GM of per-round block-mean log ratios with a
95% Student-t df=6 interval), the dual memory rule and the fail-closed
raw-file parser (parse_raw/absorb) are IMPORTED VERBATIM from the frozen
`docs/perf/p610/p610_slot_tools.py` (which itself imports the frozen P608
tools) - nothing here re-derives or copies a formula.

Subcommands:
  validate --dir TARGET
      Fail-closed validation of one collected run directory. Checks the
      exact preregistered serial grid (6 scenarios x 7 rounds x 2
      comparators x 6 ABBA blocks x 4 records = 2016), record schema and
      finite numbers, the identity oracle (features EXACTLY `production
      internals bench-internals`; the preregistered P610 deviation), the
      compact-on payload start 8192 B oracle on EVERY sefer-family record,
      the per-record `p610_stack` R26-4/R30-8 oracles on every lean anchor
      record, and the per-record `p613_stack` oracles on every boundary
      record (R26-4 requested/resolved + conflicts == 0; INVERTED R30-8:
      cache arms hits == 0 and resolved cached_used == 0; pool arms reuses
      == 0 and resolved pool cap == 0 / adaptive ceiling == 0; live_bytes
      > 0).
  reduce --dir TARGET
      Validate, then print the reduction: per scenario, per sefer-family
      arm, per comparator, the time GM [95% t interval, df=6] (INFORMATIONAL
      ONLY), the dual memory rule medians vs BOTH sys and mi (informative),
      the design-SS3 substantiality check vs sefer (>= 10% AND >= 16 MiB,
      exact rational), the sefer-minus-sys gap-closure share, and the
      outcome letter per design SS3 (A/B/C/D; D checked WITHIN the run
      against the two P610 anchor blocks).
  absorb --raw RAW --round R --block C --position I
      IMPORTED from the frozen p610 tools (the run-1 defect fix): parse one
      raw judge-output file and print the journal line.
  --emul
      Run docs/perf/p613/p613_slot_shell_emul.py: emulate the REAL yml
      collection block against synthetic judge outputs of all six arms.
  --selftest
      Substantiality-rule exact-boundary checks, grid checks, strict-JSON
      rejection checks and the committed synthetic fixtures in fixtures/
      run end to end (outcomes A / B / C / D, a dual-rule breach display
      and an oracle VOID), plus tampered-record rejection. Touches no
      repository result file and runs no binary.

Every deviation exits non-zero. Nothing here fabricates a missing value.
"""

import argparse
import json
import math
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
_P610 = pathlib.Path(_HERE.parent / "p610")
sys.path.insert(0, str(_P610))
import p610_slot_tools as _p610  # noqa: E402  (frozen P610/P608 estimator + raw parser)

# ---- preregistered constants (design SS2-SS3; frozen BEFORE any data) ----
SCENARIOS = _p610.SCENARIOS
BREACHING_SCENARIOS = _p610.BREACHING_SCENARIOS
ANCHOR_ARMS = ('sefer_lean_pool', 'sefer_lean_large')       # design SS2.1
BOUNDARY_ARMS = ('sefer_cache_off', 'sefer_pool_off', 'sefer_floor')
SCENARIO_ARMS = ('sefer',) + ANCHOR_ARMS + BOUNDARY_ARMS    # fixed block order
SEFER_FAMILY = SCENARIO_ARMS
COMPS = _p610.COMPS
BLOCKS_PER_COMP = len(SCENARIO_ARMS)                        # 6
RECORDS_PER_SCENARIO = 7 * len(COMPS) * BLOCKS_PER_COMP * 4  # 336
N_RECORDS = RECORDS_PER_SCENARIO * len(SCENARIOS)           # 2016
TCRIT_DF6 = _p610.TCRIT_DF6
MIB = _p610.MIB
RATIO_MAX = _p610.RATIO_MAX        # 1.10 (dual rule part 1, informative here)
DELTA_MAX = _p610.DELTA_MAX        # 64 MiB (dual rule part 2, informative here)
TIME_GUARD_UPPER = 1.10            # informative time column only
# ---- design SS3 substantiality rule (frozen BEFORE data) ----
SUBSTANTIAL_RATIO = 10             # >= 10% lower median peak vs sefer
SUBSTANTIAL_DELTA = 16 * MIB       # AND >= 16 MiB (noise guard only)
# ---- identity oracle constants (the preregistered P610 deviation) ----
FEATURES = _p610.FEATURES
COMPACT_FEATURE = _p610.COMPACT_FEATURE
PAYLOAD_START_COMPACT = _p610.PAYLOAD_START_COMPACT
PAYLOAD_START_PRE566 = _p610.PAYLOAD_START_PRE566
# ---- design SS2.1 arm constants (must match p613_stack.rs) ----
OFF_BYTES = 0                                  # budget_bytes(0) = Some(0)
DEFAULT_HEADROOM_BYTES = 256 * MIB             # resolver default (256 MiB)
POOL_OFF_SEGMENTS = 0
POOL_OFF_BYTE_CAP_BYTES = 0
# outcome-D axis anchors (design SS3): a boundary contradicts the P610
# reading if it is substantial where its SAME-AXIS anchor is not.
AXIS_ANCHOR = {'sefer_cache_off': 'sefer_lean_large',
               'sefer_pool_off': 'sefer_lean_pool',
               'sefer_floor': None}

Invalid = _p610.Invalid
Void = _p610.Void
strict_json = _p610.strict_json
round_stats = _p610.round_stats
memory = _p610.memory
parse_raw = _p610.parse_raw
absorb_raw = _p610.absorb_raw
RAW_PREAMBLE = _p610.RAW_PREAMBLE
HEX40 = _p610.HEX40
HEX64 = _p610.HEX64

DIR_FILES = _p610.DIR_FILES
_read_text = _p610._read_text
load_identity = _p610.load_identity
_check_p610_oracle = _p610._check_p610_oracle


# ------------------------------------------------------------------- grid
def grid_position(i):
    """Frozen serial grid (design SS2.2): per scenario, 7 rounds; per round
    two comparator groups of 24 records ((mi,sys) on even rounds,
    (sys,mi) on odd); per comparator the SIX arm blocks in the fixed order
    (sefer, sefer_lean_pool, sefer_lean_large, sefer_cache_off,
    sefer_pool_off, sefer_floor); each block is (arm, comp, comp, arm)
    numbered positions 1..24 WITHIN the round+comparator group, so a
    comparator record's block is decodable from its position and the
    arm/comparator pairing per block is unambiguous. Returns
    (round, comparator, block_arm, position)."""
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
    return chr(9).join([comp, str(rd), str(pos), block_arm])


# --------------------------------------------------- substantiality (SS3)
def _med(xs):
    """Exact-rational median as an integer numerator/denominator pair (the
    doubled-median form for even counts); correct for ANY size."""
    s = sorted(xs)
    n = len(s)
    if n == 0:
        raise Invalid('median of an empty population')
    return (s[n // 2], 1) if n % 2 else (s[n // 2 - 1] + s[n // 2], 2)


def medf(xs):
    """Float median (the exact rational evaluated); unit-testable on any
    population size including odd."""
    n, d = _med(xs)
    return n / d


# design SS3 outcome D, second form: sefer_floor WORSE (higher median peak)
# than a single-axis boundary. The design names no numeric tolerance, so
# "worse" is anything OUTSIDE the observed arm-to-arm noise band of
# +-0.05% (P610 SS4: ~0.3-0.6 MiB at these peaks, the same band the 16 MiB
# noise guard is calibrated against) — a floor median above a single-axis
# median by more than 0.05% is a contradiction, inside it is
# indistinguishable.
NOISE_BAND_BP = 5  # 0.05% in basis points


def worse_than(floor_rss, arm_rss):
    """True iff the floor median exceeds the single-axis median by strictly
    more than the 0.05% noise band (exact rational)."""
    fn, fd = _med(floor_rss)
    an, ad = _med(arm_rss)
    return (fn * ad - an * fd) * 10000 > an * fd * NOISE_BAND_BP


def substantial(a_rss, b_rss):
    """Design SS3 substantiality: the candidate arm `a`'s median peak is
    lower than `sefer`'s (`b`) by >= 10% AND >= 16 MiB. Exact rational
    comparison, no float threshold drift (the P583/P608 dual-rule form,
    inverted direction). Returns a dict with both medians, the exact ratio
    and delta, and the `substantial` verdict."""
    an, ad = _med(a_rss)
    bn, bd = _med(b_rss)
    # rel: 1 - a/b >= 1/10  <=>  10*(b - a) >= b
    rel = 10 * (bn * ad - an * bd) >= bn * ad
    # abs: b - a >= 16 MiB
    delta = bn * ad - an * bd >= SUBSTANTIAL_DELTA * ad * bd
    return {'a': an / ad, 'b': bn / bd,
            'ratio': an * bd / (bn * ad),
            'delta_bytes': (an * bd - bn * ad) / (ad * bd),
            'substantial': bool(rel and delta)}


# ------------------------------------------------- per-record p613 oracle
def _check_p613_oracle(r, lineno, scenario):
    """Per-record R26-4 (requested/resolved/conflicts==0) and INVERTED R30-8
    (the off-arm must PROVE the reduced-retention behavior) oracles on a
    boundary record (design SS2.3)."""
    p = r.get('p613_stack')
    arm = r['arm']
    if not isinstance(p, dict) or p.get('arm') != arm:
        raise Void('boundary record %d lacks a matching p613_stack oracle '
                   'object (R26-4: a boundary arm without config evidence is '
                   'not usable)' % lineno)
    if p.get('config_conflicts_delta') != 0:
        raise Void('boundary record %d: nonzero config_conflicts_delta %r'
                   % (lineno, p.get('config_conflicts_delta')))
    req, res_cache, res_pool = (p.get('requested'), p.get('resolved_cache'),
                                p.get('resolved_pool'))
    if not isinstance(req, dict):
        raise Void('boundary record %d: p613_stack requested object missing'
                   % lineno)
    is_cache = arm in ('sefer_cache_off', 'sefer_floor')
    is_pool = arm in ('sefer_pool_off', 'sefer_floor')
    if is_cache:
        # a cache-only arm keeps the baseline pool (4 segments); the floor
        # arm additionally carries the pool-off zeros (its pool branch below
        # checks them).
        if (req.get('budget_bytes') != OFF_BYTES
                or req.get('pool_segments') != (0 if is_pool else 4)):
            raise Void('%s record %d: requested config disagrees with design '
                       'SS2.1 (baseline chain + budget_bytes(0))'
                       % (arm, lineno))
        if req.get('headroom_bytes') != DEFAULT_HEADROOM_BYTES:
            raise Void('%s record %d: requested headroom %r != the resolver '
                       'default %d (drift)'
                       % (arm, lineno, req.get('headroom_bytes'),
                          DEFAULT_HEADROOM_BYTES))
        if not isinstance(res_cache, dict):
            raise Void('%s record %d: resolved_cache object missing' % (arm, lineno))
        if res_cache.get('saved_budget_bytes') != OFF_BYTES:
            raise Void('%s record %d: RESOLVED saved_budget_bytes %r != 0 '
                       '(Some(0) = cache disabled)'
                       % (arm, lineno, res_cache.get('saved_budget_bytes')))
        if res_cache.get('cached_used_bytes') != 0:
            raise Void('%s record %d: freed Large retained (cached_used_bytes '
                       '%r != 0)' % (arm, lineno, res_cache.get('cached_used_bytes')))
        hits = p.get('p381_large_cache_hits_delta')
        if type(hits) is not int or hits < 0:
            raise Void('%s record %d: p381_large_cache_hits_delta missing'
                       % (arm, lineno))
        if hits != 0:
            raise Void('%s record %d: %d large-cache hits (INVERTED R30-8: '
                       'the cache is off; reduced-retention behavior not shown)'
                       % (arm, lineno, hits))
    elif arm == 'sefer_pool_off':
        # positive bind evidence: the pool readbacks are 0 both for "pool
        # off" and for "no bound heap", so the SAME-heap cache runtime
        # config readback must exist and carry the RESOLVER-DEFAULT budget
        # (the pool arm keeps the cache enabled).
        if not isinstance(res_cache, dict):
            raise Void('%s record %d: resolved_cache object missing (the '
                       'positive bind evidence for a pool-only arm)'
                       % (arm, lineno))
        if res_cache.get('saved_budget_bytes') != DEFAULT_HEADROOM_BYTES:
            raise Void('%s record %d: RESOLVED saved_budget_bytes %r != the '
                       'resolver default %d (positive bind evidence)'
                       % (arm, lineno, res_cache.get('saved_budget_bytes'),
                          DEFAULT_HEADROOM_BYTES))
    if is_pool:
        if (req.get('pool_segments'), req.get('pool_byte_cap_bytes')) != (
                POOL_OFF_SEGMENTS, POOL_OFF_BYTE_CAP_BYTES):
            raise Void('%s record %d: requested pool config disagrees with '
                       'design SS2.1 (pool_segments(0) + pool_byte_cap(0))'
                       % (arm, lineno))
        if not isinstance(res_pool, dict):
            raise Void('%s record %d: resolved_pool object missing' % (arm, lineno))
        if res_pool.get('pool_cap_segments') != POOL_OFF_SEGMENTS:
            raise Void('%s record %d: RESOLVED pool cap %r != 0'
                       % (arm, lineno, res_pool.get('pool_cap_segments')))
        if res_pool.get('adaptive_pool_ceiling_segments') != POOL_OFF_SEGMENTS:
            raise Void('%s record %d: RESOLVED adaptive pool ceiling %r != 0'
                       % (arm, lineno, res_pool.get('adaptive_pool_ceiling_segments')))
        reuses = p.get('small_pool_reuses_delta')
        if type(reuses) is not int or reuses < 0:
            raise Void('%s record %d: small_pool_reuses_delta missing'
                       % (arm, lineno))
        if reuses != 0:
            raise Void('%s record %d: %d small-pool reuses (INVERTED R30-8: '
                       'the pool is off; reduced-retention behavior not shown)'
                       % (arm, lineno, reuses))
    else:
        if res_pool is not None:
            raise Void('%s record %d: resolved_pool must be JSON null'
                       % (arm, lineno))
    live = p.get('live_bytes')
    if type(live) is not int or live <= 0:
        raise Void('boundary record %d: live_bytes missing or not positive '
                   '(design SS2.3 live-bytes publication)' % lineno)
    for key in ('seg_reserved_delta', 'seg_released_delta'):
        if type(p.get(key)) is not int or p[key] < 0:
            raise Void('boundary record %d: %s missing' % (lineno, key))


# ------------------------------------------------------------- validation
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
        if order_lines[i].split(chr(9)) != [comp, str(rd), str(pos), block_arm]:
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
        if expected_arm in ANCHOR_ARMS:
            _check_p610_oracle(r, i + 1, scenario)
        if expected_arm in BOUNDARY_ARMS:
            _check_p613_oracle(r, i + 1, scenario)
        rows.append(dict(r, _blk=block_arm))
    for scenario in SCENARIOS:
        sr = [x for x in rows if x['scenario'] == scenario]
        if len(sr) != RECORDS_PER_SCENARIO:
            raise Invalid('scenario cardinality: ' + scenario)
        for arm in SCENARIO_ARMS + COMPS:
            members = [x for x in sr if x['arm'] == arm]
            if not members:
                raise Invalid('missing arm records: %s/%s' % (scenario, arm))
            if len({x['ops'] for x in members}) != 1 or                len({x['checksum'] for x in members}) != 1:
                raise Invalid('ops/checksum disagreement within %s/%s' % (scenario, arm))
    return rows


# ---------------------------------------------------------------- reduce
def reduce_run(rows):
    out = {}
    for scenario in SCENARIOS:
        sr = [r for r in rows if r['scenario'] == scenario]
        cell = {'scenario': scenario}
        for arm in SCENARIO_ARMS:
            sub = {'arm': arm}
            for comp in COMPS:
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
                sub[comp] = {'time': st, 'rss': memory(a_rss, b_rss)}
            # design-SS3 substantiality vs sefer, per comparator; substantial
            # iff the dual bar holds in BOTH comparator block pairs.
            vs = {}
            for comp in COMPS:
                arm_rss = [x['peak_rss'] for x in sr
                           if x['arm'] == arm and x['block'] == comp]
                sefer_rss = [x['peak_rss'] for x in sr
                             if x['arm'] == 'sefer' and x['block'] == comp]
                vs[comp] = substantial(arm_rss, sefer_rss)
            vs['substantial'] = all(vs[c]['substantial'] for c in COMPS)
            sub['vs_sefer'] = vs
            cell[arm] = sub
        # gap-closure share: (sefer_med - arm_med) / (sefer_med - sys_med),
        # per comparator, exact rationals.
        # the sys reference exists only inside sys blocks, so the gap and
        # its closure are computed on the pooled sys-block population, with
        # exact medians (numerator/denominator, any population size).
        sys_med = medf([x['peak_rss'] for x in sr if x['arm'] == 'sys'])
        sefer_med_sys_blk = medf([x['peak_rss'] for x in sr
                                  if x['arm'] == 'sefer' and x['block'] == 'sys'])
        for arm in SCENARIO_ARMS:
            closure = {}
            arm_med = medf([x['peak_rss'] for x in sr
                            if x['arm'] == arm and x['block'] == 'sys'])
            denom = sefer_med_sys_blk - sys_med
            closure['sys'] = ((sefer_med_sys_blk - arm_med) / denom) if denom > 0 else None
            closure['mi'] = None  # no sys reference inside mi blocks
            cell[arm]['gap_closure'] = closure
        # raw sys-block peak populations per arm (outcome D form (b), the
        # floor-worse-than-a-single-axis-boundary comparison)
        cell['_rss'] = {arm: [x['peak_rss'] for x in sr
                              if x['arm'] == arm and x['block'] == 'sys']
                        for arm in SCENARIO_ARMS}
        out[scenario] = cell
    return out


# ---------------------------------------------------- outcome letters (SS3)
def outcome(results):
    """Design SS3 outcome letter, computed from WITHIN-RUN data only.
    Per boundary arm: substantial scenarios = breaching scenarios where
    vs_sefer.substantial holds. A/B/C per the K=2 rule (>= 2 scenarios, or
    1 scenario + the OTHER axis substantial somewhere); D overrides when a
    boundary arm is substantial somewhere its SAME-AXIS anchor is not
    (contradiction with the P610 reading, reconciled in its own task)."""
    sub_scen = {arm: [s for s in BREACHING_SCENARIOS
                      if results[s][arm]['vs_sefer']['substantial']]
                for arm in BOUNDARY_ARMS}
    anchor_sub = {anchor: [s for s in BREACHING_SCENARIOS
                           if results[s][anchor]['vs_sefer']['substantial']]
                  for anchor in AXIS_ANCHOR.values() if anchor}
    d_hits = []
    for arm in BOUNDARY_ARMS:
        anchor = AXIS_ANCHOR[arm]
        if anchor and any(s not in anchor_sub[anchor] for s in sub_scen[arm]):
            d_hits.append('%s substantial in %s but %s is not'
                          % (arm, ', '.join(sub_scen[arm]), anchor))
    # outcome D, second form (design SS3): sefer_floor is WORSE (higher
    # median peak, outside the 0.05% noise band) than a single-axis
    # boundary in ANY scenario.
    floor_worse = []
    for s in BREACHING_SCENARIOS:
        for axis in ('sefer_cache_off', 'sefer_pool_off'):
            if worse_than(results[s]['_rss']['sefer_floor'],
                          results[s]['_rss'][axis]):
                floor_worse.append('%s: floor median above %s (outside the '
                                   '0.05%% noise band)' % (s, axis))
    d_hits += ['D form (b): ' + h for h in floor_worse]
    if d_hits:
        return 'D', sub_scen, d_hits
    # Only the two single-axis boundary arms carry a mechanism; sefer_floor
    # is the COMBINED ceiling of both axes and never counts as a second
    # mechanism of its own (design SS3: the second mechanism is the other
    # axis). Its substantiality is still reported per scenario.
    axis_arms = ('sefer_cache_off', 'sefer_pool_off')
    substantial_axes = [arm for arm in axis_arms
                        if len(sub_scen[arm]) >= 2
                        or (len(sub_scen[arm]) == 1
                            and any(len(sub_scen[o]) >= 1
                                    for o in axis_arms if o != arm))]
    if substantial_axes:
        return 'A', sub_scen, d_hits
    single = [arm for arm in axis_arms if len(sub_scen[arm]) == 1]
    if single:
        return 'B', sub_scen, d_hits
    return 'C', sub_scen, d_hits


# ---------------------------------------------------------------- render
def render(ident, results):
    lines = ['# P613 reduction (generated by p613_slot_tools.py; no result file touched)', '',
             'identity: commit %s tree %s features `%s` cargo-lock sha256 %s'
             % (ident['commit'], ident['tree'], ident['features'], ident['cargo_lock_sha256']),
             'oracle: sefer-family payload start %d B (compact-on) OK; per-record'
             % PAYLOAD_START_COMPACT,
             'R26-4 requested/resolved + conflicts==0, INVERTED R30-8 off-arm',
             'activation and live_bytes oracles OK.',
             'Substantiality (design SS3, frozen BEFORE data): per scenario and',
             'boundary arm vs sefer, median peak lower by >= 10%% AND >= %d MiB.'
             % (SUBSTANTIAL_DELTA // MIB,),
             'The dual memory rule vs sys/mi (> 1.10 AND > 64 MiB) is shown',
             'INFORMATIVELY. Time columns are INFORMATIONAL ONLY: the interval',
             'is the slot estimator (GM of per-round block-mean log ratios,',
             'Student-t df=6), NOT the owner pairwise wording; the',
             'sefer_cache_off time column is an UPPER bound of the SS3.7.1 flag',
             'cost (the arm also destroys slot reuse).',
             'No outcome changes any default (design SS3).', '',
             '| scenario | arm | substantial vs sefer | sefer med / arm med (bytes) | ratio | delta (MiB) | mem rule vs sys | mem rule vs mi | time GM vs mi [95% CI] (info) | time GM vs sys [95% CI] (info) | gap closure of sefer-sys (sys blocks) |',
             '|---|---|---|---|---:|---:|---|---|---|---|---|']
    for s in SCENARIOS:
        for arm in SCENARIO_ARMS:
            cell = results[s][arm]
            vs = cell['vs_sefer']
            mem_sys = cell['sys']['rss']
            mem_mi = cell['mi']['rss']
            t_mi = cell['mi']['time']
            t_sys = cell['sys']['time']
            gc = cell['gap_closure']
            fmt = lambda g: ('%.3f' % g) if g is not None else 'n/a'
            lines.append('| %s | %s | %s | %.0f / %.0f | %.4f | %+.1f | %s | %s | %.4f [%.4f, %.4f] | %.4f [%.4f, %.4f] | %s |'
                         % (s, arm, 'YES' if vs['substantial'] else 'no',
                            vs['mi']['b'], vs['mi']['a'], vs['mi']['ratio'],
                            vs['mi']['delta_bytes'] / MIB,
                            'BREACH' if mem_sys['breach'] else 'no breach',
                            'BREACH' if mem_mi['breach'] else 'no breach',
                            t_mi['gm'], t_mi['ci_low'], t_mi['ci_high'],
                            t_sys['gm'], t_sys['ci_low'], t_sys['ci_high'],
                            fmt(gc['sys'])))
    letter, sub_scen, d_hits = outcome(results)
    lines += ['', 'outcome (design SS3): %s' % letter]
    # H3 artifact guard (design SS1.1 H3): grow1k is the structural control;
    # a boundary arm that LOWERS its peak has reduced structure, not
    # retention. WARNING only — the design does not make it an outcome.
    h3 = [arm for arm in BOUNDARY_ARMS
          if results['grow1k'][arm]['vs_sefer']['substantial']]
    for arm in h3:
        lines.append('- WARNING (H3 artifact guard): %s lowers the grow1k '
                     'control peak — a structural artifact, not retention'
                     % arm)
    if not h3:
        lines.append('- H3 artifact guard: no boundary arm lowers the grow1k '
                     'control (OK)')
    for arm in BOUNDARY_ARMS:
        lines.append('- %s substantial in: %s'
                     % (arm, ', '.join(sub_scen[arm]) or 'none'))
    for arm in ANCHOR_ARMS:
        lines.append('- anchor %s substantial in: %s (within-run reference only; '
                     'no new conclusion about this arm)'
                     % (arm, ', '.join(s for s in BREACHING_SCENARIOS
                                       if results[s][arm]['vs_sefer']['substantial']) or 'none'))
    for h in d_hits:
        lines.append('- D contradiction: %s' % h)
    return chr(10).join(lines) + chr(10)


# ----------------------------------------------------------------- CLI
def collect(d):
    d = pathlib.Path(d)
    ident = load_identity(d)
    journal = _read_text(d, 'journal.jsonl').splitlines()
    order = _read_text(d, 'order.txt').splitlines()
    rows = load_records(journal, order)
    return ident, reduce_run(rows)


def run_validate(d):
    ident, results = collect(d)
    letter, sub_scen, d_hits = outcome(results)
    print('validate OK: %d records, %d scenarios, features `%s`, '
          'sefer-family payload start %d B (compact-on), outcome %s'
          % (N_RECORDS, len(SCENARIOS), ident['features'],
             PAYLOAD_START_COMPACT, letter))
    for s in SCENARIOS:
        for arm in BOUNDARY_ARMS:
            vs = results[s][arm]['vs_sefer']
            print('  %-8s %-16s vs sefer: ratio %.4f delta %+.1f MiB -> %s'
                  % (s, arm, vs['mi']['ratio'], vs['mi']['delta_bytes'] / MIB,
                     'SUBSTANTIAL' if vs['substantial'] else 'no'))
    return 0


def run_reduce(d):
    ident, results = collect(d)
    sys.stdout.write(render(ident, results))
    return 0


# -------------------------------------------------------------- selftest
FIXTURES = _HERE / 'fixtures'


def fixture_rows(name):
    text = (FIXTURES / (name + '.jsonl')).read_bytes().decode('utf-8')
    lines = text.splitlines()
    return load_records(lines, [order_line(i) for i in range(len(lines))])


def selftest():
    # design-SS3 substantiality exact boundaries (this rule is P613's own;
    # the frozen dual rule below re-checks the imported import stays live)
    assert substantial([110 * MIB] * 2, [100 * MIB])['substantial'] is False, \
        'a peak HIGHER by 10% is never substantial (direction check)'
    assert substantial([90 * MIB] * 2, [100 * MIB])['substantial'] is False, \
        'exactly 10% below but the 16 MiB guard missed (10 MiB < 16 MiB)'
    assert substantial([1800 * MIB] * 2, [2000 * MIB])['substantial'] is True, \
        'exactly 10% below with the delta guard met (200 MiB): substantial'
    assert substantial([1800 * MIB + 1] * 2, [2000 * MIB])['substantial'] \
        is False, 'just under 10% below: not substantial'
    assert substantial([84 * MIB] * 2, [100 * MIB])['substantial'] is True, \
        '16% below and 16 MiB: substantial'
    assert substantial([100 * MIB] * 2, [100 * MIB])['substantial'] is False
    assert substantial([120 * MIB] * 2, [100 * MIB])['substantial'] is False, \
        'higher peak never substantial'
    # exact medians (counterfactual: odd and even population sizes)
    assert medf([3, 1, 2]) == 2.0 and medf([4, 1, 3, 2]) == 2.5
    assert medf([7]) == 7.0
    # outcome D form (b): floor worse than a single-axis boundary
    assert not worse_than([100 * MIB] * 2, [100 * MIB]), 'equal: not worse'
    assert not worse_than([100 * MIB + 1000] * 2, [100 * MIB]), \
        'inside the 0.05% noise band: not worse'
    assert worse_than([101 * MIB] * 2, [100 * MIB]), \
        '1% above: outside the band: worse'
    assert not worse_than([99 * MIB] * 2, [100 * MIB]), \
        'floor below the axis arm: never worse'
    # frozen dual rule still reachable through the import
    assert not memory([1100 * MIB, 1100 * MIB], [1000 * MIB])['breach']
    assert memory([164 * MIB, 164 * MIB + 1], [100 * MIB, 100 * MIB])['breach']
    # round statistics on a synthetic deck (imported P583 estimator)
    a = [[10.0 + rd] * 2 for rd in range(7)]
    b = [[10.0] * 2 for _ in range(7)]
    st = round_stats(a, b)
    assert st['ci_low'] < st['gm'] < st['ci_high']
    # grid monotonicity: every scenario/round/comp/block/position unique
    seen = set()
    for i in range(N_RECORDS):
        key = (SCENARIOS[i // RECORDS_PER_SCENARIO],) + grid_position(i)
        assert key not in seen, key
        seen.add(key)
    assert len(seen) == N_RECORDS
    # strict_json rejects duplicate keys and every nonfinite constant
    strict_json(b'{"a": 1}')
    for bad in (b'{"a": 1, "a": 2}', b'{"a": NaN}', b'{"a": Infinity}',
                b'{"a": 1e999}', 'not json'):
        try:
            strict_json(bad)
            raise AssertionError('strict_json accepted: ' + repr(bad))
        except Invalid:
            pass
    # committed synthetic fixtures: outcomes A / B / C / D reachable
    rows = fixture_rows('pass')
    res = reduce_run(rows)
    letter, sub_scen, d_hits = outcome(res)
    assert letter == 'A' and not d_hits, (letter, d_hits)
    assert sub_scen['sefer_cache_off'] == ['large', 'wild'], sub_scen
    assert sub_scen['sefer_pool_off'] == [], sub_scen
    assert 'BREACH' not in render({'commit': '0' * HEX40, 'tree': '0' * HEX40,
                                   'features': FEATURES,
                                   'cargo_lock_sha256': '0' * HEX64}, res)
    rows = fixture_rows('breach')
    letter, sub_scen, d_hits = outcome(reduce_run(rows))
    assert letter == 'C' and not d_hits, (letter, d_hits)
    rows = fixture_rows('outb')
    letter, sub_scen, d_hits = outcome(reduce_run(rows))
    assert letter == 'B' and not d_hits, (letter, d_hits)
    assert sub_scen['sefer_cache_off'] == ['large'], sub_scen
    rows = fixture_rows('outd')
    letter, sub_scen, d_hits = outcome(reduce_run(rows))
    assert letter == 'D' and d_hits, (letter, d_hits)
    assert all(h.startswith('D form (a)') or 'substantial in' in h
               for h in d_hits), d_hits
    # outcome D form (b): floor worse than a single-axis boundary
    res_f = reduce_run(fixture_rows('outd_floor'))
    letter, sub_scen, d_hits = outcome(res_f)
    assert letter == 'D' and any('form (b)' in h for h in d_hits), \
        (letter, d_hits)
    assert any('form (a)' not in h for h in d_hits if h.startswith('D')), \
        'outd_floor must be reachable WITHOUT the form-(a) contradiction'
    # counterfactual: with the floor equal to the axis arm (pass), no form (b)
    res_p = reduce_run(fixture_rows('pass'))
    _, _, d_hits_p = outcome(res_p)
    assert not any('form (b)' in h for h in d_hits_p), d_hits_p
    # counterfactual for the noise band: floor 0.04% above is NOT worse
    assert not worse_than([100 * MIB + 40 * 1024] * 2, [100 * MIB])
    # void: oracle failure on a boundary record (resolved budget 256 MiB
    # instead of Some(0): the record claims the off config but did not run
    # under it)
    rows_void = [json.loads(l) for l in
                 (FIXTURES / 'void.jsonl').read_text(encoding='utf-8').splitlines()]
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in rows_void],
                     [order_line(i) for i in range(len(rows_void))])
        raise AssertionError('void fixture accepted: oracle did not fire')
    except Void as e:
        assert 'saved_budget_bytes' in str(e), str(e)
    # tamper: a boundary record with a conflicting config delta is rejected
    bad = [json.loads(l) for l in
           (FIXTURES / 'pass.jsonl').read_text(encoding='utf-8').splitlines()]
    for x in bad:
        if isinstance(x.get('p613_stack'), dict):
            x['p613_stack']['config_conflicts_delta'] = 1
            break
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in bad],
                     [order_line(i) for i in range(len(bad))])
        raise AssertionError('nonzero conflicts delta accepted')
    except Void as e:
        assert 'config_conflicts_delta' in str(e), str(e)
    # tamper: a boundary record with live_bytes == 0 is rejected
    bad2 = [json.loads(l) for l in
            (FIXTURES / 'pass.jsonl').read_text(encoding='utf-8').splitlines()]
    for x in bad2:
        if isinstance(x.get('p613_stack'), dict):
            x['p613_stack']['live_bytes'] = 0
            break
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in bad2],
                     [order_line(i) for i in range(len(bad2))])
        raise AssertionError('zero live_bytes accepted')
    except Void as e:
        assert 'live_bytes' in str(e), str(e)
    # tamper: a boundary record WITHOUT the p613_stack object is rejected
    bad3 = [json.loads(l) for l in
            (FIXTURES / 'pass.jsonl').read_text(encoding='utf-8').splitlines()]
    for x in bad3:
        if isinstance(x.get('p613_stack'), dict):
            del x['p613_stack']
            break
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in bad3],
                     [order_line(i) for i in range(len(bad3))])
        raise AssertionError('boundary record without oracle accepted')
    except Void as e:
        assert 'p613_stack' in str(e), str(e)
    # tamper: a boundary cache record with a hit is rejected (inverted R30-8)
    bad4 = [json.loads(l) for l in
            (FIXTURES / 'pass.jsonl').read_text(encoding='utf-8').splitlines()]
    for x in bad4:
        if isinstance(x.get('p613_stack'), dict) and \
                x['p613_stack']['arm'] == 'sefer_cache_off':
            x['p613_stack']['p381_large_cache_hits_delta'] = 3
            break
    try:
        load_records([json.dumps(x, separators=(',', ':')) for x in bad4],
                     [order_line(i) for i in range(len(bad4))])
        raise AssertionError('cache-off record with hits accepted')
    except Void as e:
        assert 'INVERTED R30-8' in str(e), str(e)
    # raw-file absorb contract: imported verbatim from the frozen p610 tools
    ok = 'RESULT elapsed_ns=204602361\n{"scenario":"growmix","arm":"sefer",' \
         '"seed":1,"scale":1,"ops":1,"ns_per_op":1.0,"peak_rss":1,' \
         '"checksum":0,"smaps_errors":0}\n'
    obj = parse_raw(ok)
    assert obj['scenario'] == 'growmix' and obj['arm'] == 'sefer'
    for bad, why in (
            ('', 'empty'),
            ('{"a": 1}', 'no trailing newline'),
            ('{"a": 1}\n{"b": 2}\n', 'two JSON lines'),
            ('RESULT k=v\n{"a": 1}\nRESULT k2=v2\n', 'JSON not last'),
            ('RESULT broken value here\n{"a": 1}\n', 'bad preamble'),
    ):
        try:
            parse_raw(bad)
            raise AssertionError('parse_raw accepted %s raw: %r' % (why, bad))
        except Invalid:
            pass
    # the emulator file exists and LOADS by path (under -I the script dir is
    # off sys.path; the emul CLI mode must resolve it the same way)
    import importlib.util
    emu_path = pathlib.Path(__file__).resolve().with_name(
        'p613_slot_shell_emul.py')
    assert emu_path.is_file(), 'missing emulator file: %s' % emu_path.name
    spec = importlib.util.spec_from_file_location(
        'p613_slot_shell_emul_selftest', emu_path)
    emu = importlib.util.module_from_spec(spec)
    sys.modules.setdefault('p613_slot_tools', sys.modules[__name__])
    spec.loader.exec_module(emu)
    assert callable(emu.emul)
    print('P613 slot tools selftest OK')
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
            sys.modules.setdefault('p613_slot_tools', sys.modules[__name__])
            emu_path = pathlib.Path(__file__).resolve().with_name(
                'p613_slot_shell_emul.py')
            spec = importlib.util.spec_from_file_location(
                'p613_slot_shell_emul', emu_path)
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
        return run_reduce(a.dir)
    except Void as e:
        print('P613 slot tools: VOID (SS3 oracle failed): ' + str(e),
              file=sys.stderr)
        return 3
    except Exception as e:
        print('P613 slot tools: ' + str(e), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
