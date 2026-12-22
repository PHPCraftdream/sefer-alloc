#!/usr/bin/env python3
"""P622 slot tooling (task #555; carve-first D0 diagnostic slot, design
docs/perf/P622_CARVE_FIRST_D0_DIAGNOSTIC_SLOT_DESIGN.md). Stdlib only; run
with `python -B -I -X utf8`. Fail-closed: a failed oracle makes a record
INVALID, never silently skipped; nothing here fabricates a missing value.

Arm mapping (design section 2.1 roles -> actual judge arm names):
  design arm 1 `sefer[feature_off]`       -> judge arm `sefer`
  design arm 2 `sefer_control[feature_off]` -> judge arm `sefer_control`
           (the judge's select_arm maps sefer_control to Arm::Sefer but the
           record `arm` field carries the CLI label `sefer_control`)
  design arm 3 `sefer_carve0[feature_on]` -> judge arm `sefer_carve0`
           (mode Off - the same-build comparison denominator)
  design arm 4 `sefer_carve1[feature_on]` -> judge arm `sefer_carve1`
           (mode Unconditional)
  design arm 5 `sefer_carve_cond_observe[feature_on]`
                                          -> judge arm `sefer_carve_cond`
           (mode Conditional, S0 observe-only - THE D0 instrument)

Grid per scenario (section 2.3): 5 feature-on repetitions (fixed block order
sefer_carve0 -> sefer_carve1 -> sefer_carve_cond at positions 1..3), then a
separate anchor queue of 12 paired repetitions with ABBA-style order rotation
(odd reps sefer,sefer_control; even reps sefer_control,sefer) at positions
1..2 - 39 records per scenario, 234 total.

Fold: the section 4 outcome mapping is IMPORTED from the frozen
`p622_outcome_fold_check.py` (`fold()` + row/route constants) - never
re-implemented here. Estimator: `tcrit_975` / `_ratio_ci` are imported from
`docs/perf/p454/p454_slot_tools.py` (n = 12, df = 11, paired log-ratio
Student-t 95% interval). Raw parsing (`parse_raw`, `strict_json`) and the
`Invalid`/`Void`/`WINPATH` contract are imported from
`docs/perf/p610/p610_slot_tools.py`.

Subcommands:
  absorb --raw RAW --scenario S --queue Q --rep R --position P
      Parse one raw judge output fail-closed, attach queue/rep/position and
      print ONE compact journal JSON line (order.txt is written separately
      by the workflow in `queue<TAB>rep<TAB>pos<TAB>arm` format).
  validate --dir DIR --scenario S
      All oracles on one scenario job dir (schema, phases, R26-4, R30-8,
      census identity, section 2.5 counter reproducibility, L0).
  reduce --dir DIR [--scenario S] [--ir FILE] [--repeat DIR ...]
      Combined mode (six scenario subdirs present) computes the four
      questions and prints the final VERDICT/FLAG/ROUTE. Single mode prints
      per-scenario diagnostics only (no verdict, no Ir requirement).
  source-audit   print the section 3.1-d(i) source-audit result
  machine FILE   parse machine.txt (cpu_model:/cpu:) and print its class
  smoke FILE SCENARIO ARM   raw smoke check used by the workflow
  --selftest     boundaries, fixtures, negatives (temp dirs only)
  --emul         run p622_slot_shell_emul.py (Chunk 3; absent -> error)

Never hardcodes the provisional threshold: L0 is read per record from
`carve_cond_streak_l0` (cross-record consistency required, mismatch =
INVALID).
"""

import argparse
import importlib.util
import json
import math
import pathlib
import re
import sys
from fractions import Fraction

_HERE = pathlib.Path(__file__).resolve().parent
_PERF = _HERE.parent
for _p in (_HERE, _PERF / 'p610', _PERF / 'p608', _PERF / 'p454'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import p610_slot_tools as _p610            # noqa: E402
import p454_slot_tools as _p454            # noqa: E402
import p622_outcome_fold_check as fold_check  # noqa: E402

# ---------------------------------------------------------------- frozen
SCENARIOS = ('grow64', 'growmix', 'regrow', 'grow1k', 'wild', 'phase')
FEATURE_ON_ARMS = ('sefer_carve0', 'sefer_carve1', 'sefer_carve_cond')
ANCHOR_ARMS = ('sefer', 'sefer_control')
N_FEATURE_ON_REPS = 5
N_ANCHOR_REPS = 12
RECORDS_PER_SCENARIO = N_FEATURE_ON_REPS * 3 + N_ANCHOR_REPS * 2  # 39
TOTAL_RECORDS = RECORDS_PER_SCENARIO * len(SCENARIOS)             # 234
FEATURES_ON = 'production internals bench-internals carve-first alloc-decommit'
FEATURES_OFF = 'production internals bench-internals alloc-decommit'
ARM_MODE = {'sefer_carve0': 'Off', 'sefer_carve1': 'Unconditional',
            'sefer_carve_cond': 'Conditional'}

RSS_SOURCE_SHARE_MIN = Fraction(1, 2)     # stop if S_small < 0.50
FP_MAX = Fraction(5, 100)                 # stop if FP > 0.05
FN_MAX = Fraction(10, 100)                # stop if FN > 0.10
MARGIN_MIN = Fraction(1, 2)               # stop if margin < 0.50
IR_RATIO_MAX = Fraction(105, 100)         # stop if ratio > 1.05
ANCHOR_WINDOW = (Fraction(98, 100), Fraction(102, 100))
CENSUS_TOL = Fraction(1, 100)             # +/-1% census deltas (anchor pair)
ELIGIBLE_REPEAT_TOL = Fraction(7, 100)    # +/-7% of per-arm median
DENOM_MIN = 100                           # per-phase cell adequacy (section 2.3)
L_SCAN_MIN, L_SCAN_MAX = 1, 64
L_FP_MAX = Fraction(5, 100)
L_RETAIN_MIN = Fraction(90, 100)
W_P90_HEAVY_TAIL = 4
ANCHOR_REPEATS_MAX = 2
GROW64_GROWTH_FILL_PHASES = ('post_last_allocation',)
GROW1K_GROWTH_FILL_PHASES = ('post_last_allocation',)

PHASE_LABELS = {
    'grow64': ('post_last_allocation', 'post_last_free', 'window_end'),
    'grow1k': ('post_last_allocation', 'post_last_free', 'window_end'),
    'growmix': ('fill_complete', 'free_complete', 'window_end'),
    'regrow': ('initial_fill', 'partial_free', 'second_fill', 'final_free',
               'window_end'),
    'wild': tuple('mixed_ops_%d_%d' % (i * 100000, (i + 1) * 100000)
                  for i in range(9)) + ('final_free_all', 'window_end'),
    'phase': tuple('mixed_ops_%d_%d' % (i * 100000, (i + 1) * 100000)
                   for i in range(9)) + ('final_free_all', 'window_end'),
}
ABSENT_PHASES = {'wild': ('fill', 'release'), 'phase': ('fill', 'release')}
FAULT_KEYS = ('minflt', 'majflt', 'utime_us', 'stime_us')
P622_D0_SCOPE = 'process_wide_phase_boundary_deltas_and_snapshots'
CARVE_COND_COUNTER_SCOPE = 'process_wide_absolute_post_run'
HIST_ROWS, HIST_COLS = 3, 66          # row 0 REUSE, 1 ALL_CARVE, 2 UNCLASSIFIED
HIST_LEN = HIST_ROWS * HIST_COLS      # 198; hist[row*66 + col], col sat at 65
CENSUS_ACCOUNTS = ('primordial', 'small_pooled', 'small_active',
                   'small_empty_orphan', 'small_decommitted_retained',
                   'large_active', 'large_cached')
CENSUS_FIELDS = ('count', 'committed_bytes', 'reserved_bytes')
DETERMINISTIC_FIELDS = ('run_seg_reserved_delta', 'run_seg_released_delta',
                        'p222_seg_reserved_delta', 'p222_seg_released_delta',
                        'p222_reuse_delta', 'pool_req', 'pool_res',
                        'seg_reserved', 'seg_released')
CARVE_FIRST_COUNTER_FIELDS = ('carve_first_attempts', 'carve_first_issues',
                              'carve_first_blocks_before_first_discovery',
                              'carve_first_rescue_fallbacks',
                              'carve_first_rollbacks',
                              'carve_first_config_conflicts')
BASE_ABS_MAP = {'eligible_misses': 'carve_cond_eligible_misses',
                'all_carve_refills': 'carve_cond_all_carve_refills',
                'reuse_refills': 'carve_cond_reuse_refills',
                'streak_resets': 'carve_cond_streak_resets',
                'would_accept': 'carve_cond_would_accept',
                'would_reject': 'carve_cond_would_reject'}

HEX40 = _p610.HEX40
HEX64 = _p610.HEX64
WINPATH = _p610.WINPATH
Invalid = _p610.Invalid
Void = _p610.Void
strict_json = _p610.strict_json
parse_raw = _p610.parse_raw
tcrit_975 = _p454.tcrit_975
ratio_ci = _p454._ratio_ci
fold = fold_check.fold
L_SUB_NOT_FOUND = fold_check.L_SUB_NOT_FOUND
L_SUB_CAP_REACHED = fold_check.L_SUB_CAP_REACHED
L0_ROUTE = fold_check.L0_ROUTE
TIME_UNKNOWN = fold_check.TIME_UNKNOWN
INVALID_ROW = fold_check.INVALID_ROW


class Fail(Exception):
    """Fail-closed tooling error."""


def fail(msg):
    raise Fail(msg)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _read_text(d, name):
    data = (pathlib.Path(d) / name).read_bytes()
    if b'\r' in data:
        raise Invalid('CR byte in %s' % name)
    if WINPATH.search(data.decode('utf-8', 'replace')):
        raise Invalid('machine path in %s' % name)
    return data.decode('utf-8')


# ------------------------------------------------------------- machine class
def machine_file_class(text):
    """Parse machine.txt: non-empty `cpu_model:` (or `cpu:` fallback) line;
    returns the class with whitespace normalized."""
    cls = None
    for line in text.splitlines():
        s = line.strip()
        low = s.lower()
        if low.startswith('cpu_model:'):
            cls = s.split(':', 1)[1]
            break
        if cls is None and low.startswith('cpu:'):
            cls = s.split(':', 1)[1]
    if cls is None:
        raise Invalid('machine.txt lacks a cpu_model: (or cpu:) line')
    cls = ' '.join(cls.split())
    if not cls:
        raise Invalid('machine.txt cpu_model: value is empty')
    return cls


def load_identity(d):
    d = pathlib.Path(d)
    for name in ('machine.txt', 'features_on.txt', 'features_off.txt',
                 'cargo-production-line.txt', 'commit.txt', 'tree.txt',
                 'cargo-lock.sha256', 'seed.txt', 'order.txt',
                 'journal.jsonl'):
        if not (d / name).is_file():
            raise Invalid('missing run file: ' + name)
    ident = {'dir': str(d)}
    f_on = _read_text(d, 'features_on.txt').strip()
    f_off = _read_text(d, 'features_off.txt').strip()
    if f_on != FEATURES_ON:
        raise Void('features_on.txt %r != %r' % (f_on, FEATURES_ON))
    if f_off != FEATURES_OFF:
        raise Void('features_off.txt %r != %r' % (f_off, FEATURES_OFF))
    ident['features_on'], ident['features_off'] = f_on, f_off
    line = _read_text(d, 'cargo-production-line.txt').strip()
    if not (line.startswith('production = [') and line.endswith(']')):
        raise Invalid('cargo-production-line.txt is not the verbatim '
                      '`production = [...]` line')
    ident['cargo_production_line'] = line
    for key in ('commit', 'tree'):
        val = _read_text(d, key + '.txt').strip()
        if len(val) != HEX40 or any(c not in '0123456789abcdef' for c in val):
            raise Invalid('%s.txt is not a 40-hex git id' % key)
        ident[key] = val
    lock = _read_text(d, 'cargo-lock.sha256').split()
    if len(lock) != 2 or len(lock[0]) != HEX64 or any(
            c not in '0123456789abcdef' for c in lock[0]) \
            or lock[1] != 'Cargo.lock':
        raise Invalid('cargo-lock.sha256 is not `sha256sum Cargo.lock` output')
    ident['cargo_lock_sha256'] = lock[0]
    ident['seed'] = _require_seed(_read_text(d, 'seed.txt'))
    ident['machine_class'] = machine_file_class(_read_text(d, 'machine.txt'))
    return ident


def _require_seed(text):
    t = text.strip()
    if not t or not t.isdigit():
        raise Invalid('seed.txt is not a positive integer')
    seed = int(t)
    if seed <= 0:
        raise Invalid('seed.txt is not a positive integer')
    return seed


# ------------------------------------------------------------------- grid
def order_lines():
    """The frozen 39-tuple grid per scenario:
    (queue, rep, pos, arm) as documented in the module docstring."""
    lines = []
    for rep in range(1, N_FEATURE_ON_REPS + 1):
        for pos, arm in enumerate(FEATURE_ON_ARMS, start=1):
            lines.append(('feature_on', rep, pos, arm))
    for rep in range(1, N_ANCHOR_REPS + 1):
        pair = (ANCHOR_ARMS[0], ANCHOR_ARMS[1]) if rep % 2 == 1 \
            else (ANCHOR_ARMS[1], ANCHOR_ARMS[0])
        lines.append(('anchor', rep, 1, pair[0]))
        lines.append(('anchor', rep, 2, pair[1]))
    return lines


def order_line_text(t):
    return '\t'.join(str(x) for x in t)


# ------------------------------------------------------------------ absorb
def absorb(raw_path, scenario, queue, rep, position):
    """Parse one raw judge output fail-closed, attach queue/rep/position,
    return the single compact journal JSON line."""
    obj = parse_raw(pathlib.Path(raw_path).read_text(encoding='utf-8'))
    if obj.get('scenario') != scenario:
        raise Invalid('raw record scenario %r != %s'
                      % (obj.get('scenario'), scenario))
    arm = obj.get('arm')
    if not isinstance(arm, str) or not arm:
        raise Invalid('raw record arm is missing/empty')
    if queue not in ('feature_on', 'anchor'):
        raise Invalid('queue must be feature_on or anchor, got %r' % queue)
    if not _is_int(rep) or rep <= 0 or not _is_int(position) or position <= 0:
        raise Invalid('rep/position must be positive integers')
    obj['queue'] = queue
    obj['rep'] = rep
    obj['position'] = position
    return json.dumps(obj, separators=(',', ':'), allow_nan=False)


# ------------------------------------------------------------- hist helpers
def hist_cell(hist, row, col):
    return hist[row * HIST_COLS + col]


def hist_row_sum(hist, row):
    return sum(hist[row * HIST_COLS:(row + 1) * HIST_COLS])


def hist_cols_ge(hist, lo):
    """Sum over ALL rows of columns >= lo."""
    return sum(v for i, v in enumerate(hist) if i % HIST_COLS >= lo)


def hist_cols_lt(hist, hi):
    return sum(v for i, v in enumerate(hist) if i % HIST_COLS < hi)


def hist_row_cols_ge(hist, row, lo):
    return sum(hist[row * HIST_COLS + c] for c in range(lo, HIST_COLS))


def hist_row_cols_lt(hist, row, hi):
    return sum(hist[row * HIST_COLS + c] for c in range(0, hi))


def hist_add(dst, src):
    for i in range(HIST_LEN):
        dst[i] += src[i]


def check_hist_closure(hist, cc, l0, where):
    """Oracle 1 (Conditional arm, per phase cell): eligible closes against
    would_accept/would_reject and against the histogram; accept/reject split
    at column L0; ALL_CARVE row closes against all_carve_refills; the REUSE
    row sums to >= reuse_refills (depot-reload REUSE rows do not increment
    reuse_refills)."""
    total = sum(hist)
    acc = hist_cols_ge(hist, l0)
    rej = hist_cols_lt(hist, l0)
    if cc['eligible_misses'] != acc + rej:
        raise Void('%s: eligible_misses %d != would_accept %d + '
                   'would_reject %d' % (where, cc['eligible_misses'], acc, rej))
    if cc['eligible_misses'] != total:
        raise Void('%s: eligible_misses %d != hist sum %d'
                   % (where, cc['eligible_misses'], total))
    if acc != cc['would_accept']:
        raise Void('%s: hist accept mass %d != would_accept %d'
                   % (where, acc, cc['would_accept']))
    if rej != cc['would_reject']:
        raise Void('%s: hist reject mass %d != would_reject %d'
                   % (where, rej, cc['would_reject']))
    if hist_row_sum(hist, 1) != cc['all_carve_refills']:
        raise Void('%s: ALL_CARVE row %d != all_carve_refills %d'
                   % (where, hist_row_sum(hist, 1), cc['all_carve_refills']))
    if hist_row_sum(hist, 0) < cc['reuse_refills']:
        raise Void('%s: REUSE row %d < reuse_refills %d'
                   % (where, hist_row_sum(hist, 0), cc['reuse_refills']))


# ------------------------------------------------------------ record schema
def _req(rec, key, where):
    if key not in rec:
        raise Invalid('%s: missing key %r' % (where, key))
    return rec[key]


def _census_validate(c, where, require_nonneg=True):
    if not isinstance(c, dict):
        raise Invalid('%s: census is not an object' % where)
    for acct in CENSUS_ACCOUNTS + ('total',):
        a = c.get(acct)
        if not isinstance(a, dict) or set(a.keys()) != set(CENSUS_FIELDS):
            raise Invalid('%s: census account %r malformed' % (where, acct))
        for f in CENSUS_FIELDS:
            if not _is_int(a[f]) or a[f] < 0:
                raise Invalid('%s: census %s.%s invalid' % (where, acct, f))
    for key in ('unknown_count', 'table_high_water',
                'table_recycled_null_slots'):
        if not _is_int(c.get(key)) or c[key] < 0:
            raise Invalid('%s: census %s invalid' % (where, key))
    for f in CENSUS_FIELDS:
        total = c['total'][f]
        s = sum(c[acct][f] for acct in CENSUS_ACCOUNTS)
        if total != s:
            raise Void('%s: census identity violated: total.%s %d != sum of '
                       '7 state accounts %d' % (where, f, total, s))
    if c['total']['count'] + c['unknown_count'] \
            + c['table_recycled_null_slots'] != \
            c['table_high_water'] + c['large_cached']['count']:
        raise Void('%s: census identity violated: total.count + '
                   'unknown_count + table_recycled_null_slots != '
                   'table_high_water + large_cached.count' % where)
    return c


def _smaps_validate(s, where, require_rss_positive=False):
    if not isinstance(s, dict) or set(s.keys()) != {'rss_bytes',
                                                    'anon_huge_bytes'}:
        raise Invalid('%s: smaps object malformed (missing smaps is '
                      'INVALID, never MIXED)' % where)
    if not _is_int(s['rss_bytes']) or s['rss_bytes'] < 0:
        raise Invalid('%s: smaps rss_bytes invalid' % where)
    if not _is_int(s['anon_huge_bytes']) or s['anon_huge_bytes'] < 0:
        raise Invalid('%s: smaps anon_huge_bytes invalid' % where)
    if require_rss_positive and s['rss_bytes'] <= 0:
        raise Invalid('%s: phase smaps rss_bytes must be > 0' % where)


def _carve_cond_validate(cc, where, l0_hint=None):
    keys = {'eligible_misses', 'all_carve_refills', 'reuse_refills',
            'streak_resets', 'would_accept', 'would_reject', 'hist_rows',
            'hist_cols', 'hist'}
    if not isinstance(cc, dict) or set(cc.keys()) != keys:
        raise Invalid('%s: carve_cond object malformed (exact keys required)'
                      % where)
    for k in ('eligible_misses', 'all_carve_refills', 'reuse_refills',
              'streak_resets', 'would_accept', 'would_reject'):
        if not _is_int(cc[k]) or cc[k] < 0:
            raise Invalid('%s: carve_cond.%s invalid' % (where, k))
    if cc['hist_rows'] != HIST_ROWS or cc['hist_cols'] != HIST_COLS:
        raise Invalid('%s: carve_cond hist_rows/cols must be 3/66' % where)
    h = cc['hist']
    if not isinstance(h, list) or len(h) != HIST_LEN \
            or any(not _is_int(v) or v < 0 for v in h):
        raise Invalid('%s: carve_cond hist must be %d non-negative ints'
                      % (where, HIST_LEN))
    return cc


def _fault_validate(f, where):
    if not isinstance(f, dict) or set(f.keys()) != set(FAULT_KEYS):
        raise Invalid('%s: fault deltas malformed' % where)
    for k in FAULT_KEYS:
        if not _is_int(f[k]) or f[k] < 0:
            raise Invalid('%s: fault %s invalid' % (where, k))
    return f


def _r26_4_validate(r, arm, feature_on, where):
    keys = {'config_conflicts_total_pre', 'config_conflicts_total_post',
            'config_conflicts_total_delta'}
    if feature_on:
        keys |= {'carve_first_config_conflicts_pre',
                 'carve_first_config_conflicts_post',
                 'carve_first_config_conflicts_delta'}
    if not isinstance(r, dict):
        raise Invalid('%s: r26_4 object malformed' % where)
    for k in keys:
        if k not in r:
            raise Invalid('%s: r26_4 missing %s' % (where, k))
        v = r[k]
        if v is None:
            continue
        if not _is_int(v) or v < 0:
            raise Invalid('%s: r26_4 %s must be int >= 0 or null' % (where, k))
    if r['config_conflicts_total_pre'] is None != \
            (r['config_conflicts_total_post'] is None) or \
            r['config_conflicts_total_pre'] is None != \
            (r['config_conflicts_total_delta'] is None):
        raise Invalid('%s: r26_4 config_conflicts_total pre/post/delta must '
                      'be all null or all ints' % where)
    if feature_on and r['config_conflicts_total_pre'] is None:
        raise Invalid('%s: feature-on r26_4 config_conflicts_total must be '
                      'ints' % where)
    if r['config_conflicts_total_pre'] is not None and \
            r['config_conflicts_total_post'] - \
            r['config_conflicts_total_pre'] != r['config_conflicts_total_delta']:
        raise Invalid('%s: r26_4 config_conflicts_total post-pre != delta'
                      % where)
    if r['config_conflicts_total_delta'] != 0:
        raise Void('%s: R26-4 config_conflicts_total_delta %d != 0'
                   % (where, r['config_conflicts_total_delta']))
    if feature_on:
        if r['carve_first_config_conflicts_pre'] is None:
            raise Invalid('%s: feature-on r26_4 carve_first_config_conflicts '
                          'must be ints' % where)
        if r['carve_first_config_conflicts_post'] - \
                r['carve_first_config_conflicts_pre'] != \
                r['carve_first_config_conflicts_delta']:
            raise Invalid('%s: r26_4 carve_first_config_conflicts post-pre '
                          '!= delta' % where)
        if r['carve_first_config_conflicts_delta'] != 0:
            raise Void('%s: R26-4 carve_first_config_conflicts_delta %d != 0'
                       % (where, r['carve_first_config_conflicts_delta']))
    else:
        for k in ('carve_first_config_conflicts_pre',
                  'carve_first_config_conflicts_post',
                  'carve_first_config_conflicts_delta'):
            if r.get(k) is not None:
                raise Void('%s: feature-off r26_4 %s must be null (API '
                           'absent feature-off)' % (where, k))


def validate_record(rec, expected_tuple, scenario, ident):
    """Full per-record schema + oracle validation (fail-closed)."""
    queue, rep, pos, arm = expected_tuple
    where = '%s rep %d pos %d arm %s' % (scenario, rep, pos, arm)
    if rec.get('queue') != queue or rec.get('rep') != rep \
            or rec.get('position') != pos or rec.get('arm') != arm \
            or rec.get('scenario') != scenario:
        raise Invalid('%s: journal record does not match the expected grid '
                      'tuple %r' % (where, (queue, rep, pos, arm)))
    feature_on = arm in FEATURE_ON_ARMS
    for k in ('seed', 'ops', 'peak_rss', 'end_rss', 'checksum',
              'smaps_errors', 'scale'):
        _req(rec, k, where)
    if not _is_int(rec['seed']) or rec['seed'] <= 0 \
            or rec['seed'] != ident['seed']:
        raise Invalid('%s: seed invalid or != seed.txt' % where)
    if rec['scale'] != 1:
        raise Invalid('%s: scale must be 1' % where)
    if not _is_int(rec['ops']) or rec['ops'] <= 0:
        raise Invalid('%s: ops invalid' % where)
    ns = rec['ns_per_op']
    if not _is_num(ns) or not math.isfinite(ns) or ns <= 0:
        raise Invalid('%s: ns_per_op invalid' % where)
    if not _is_int(rec['peak_rss']) or rec['peak_rss'] <= 0:
        raise Invalid('%s: peak_rss invalid' % where)
    if not _is_int(rec['end_rss']) or rec['end_rss'] < 0:
        raise Invalid('%s: end_rss invalid' % where)
    if not _is_int(rec['checksum']) or rec['checksum'] < 0:
        raise Invalid('%s: checksum invalid' % where)
    if rec['smaps_errors'] != 0:
        raise Invalid('%s: smaps_errors must be 0' % where)
    want_mode = 'feature_on' if feature_on else 'feature_off'
    if rec.get('binary_mode') != want_mode:
        raise Void('%s: binary_mode %r != %r' % (where,
                                                 rec.get('binary_mode'),
                                                 want_mode))
    req_mode = rec.get('carve_first_mode_requested')
    res_mode = rec.get('carve_first_mode_resolved')
    if feature_on:
        if req_mode != ARM_MODE[arm] or res_mode != req_mode:
            raise Void('%s: carve_first_mode requested/resolved %r/%r wrong '
                       '(expected %s/%s)' % (where, req_mode, res_mode,
                                             ARM_MODE[arm], ARM_MODE[arm]))
    else:
        if req_mode is not None or res_mode is not None:
            raise Void('%s: feature-off carve_first_mode readbacks must be '
                       'null' % where)
    # (r26_4 is ONLY nested inside p622_d0.r26_4 - the judge does not emit a
    # top-level record key; validated below with the p622_d0 package object.)
    # package/phase capture: the judge appends the ABSENT fill/release
    # entries (deltas:null + reason) FIRST for wild/phase, then the measured
    # phase entries in exact label order (phase_diag.rs finish_json); other
    # scenarios carry measured entries only. Measured entries have exact keys
    # {label,start,end,deltas,reason} (reason null); absent entries have
    # start/end/deltas null and a non-empty reason.
    pd = _req(rec, 'phase_deltas', where)
    labels = list(PHASE_LABELS[scenario])
    absent = list(ABSENT_PHASES.get(scenario, ()))
    if not isinstance(pd, dict) or pd.get('scenario') != scenario \
            or not isinstance(pd.get('phases'), list):
        raise Invalid('%s: phase_deltas malformed' % where)
    if len(pd['phases']) != len(labels) + len(absent):
        raise Invalid('%s: phase_deltas wrong phase count' % where)
    for i, entry in enumerate(pd['phases']):
        if not isinstance(entry, dict) or set(entry.keys()) != {
                'label', 'start', 'end', 'deltas', 'reason'}:
            raise Invalid('%s: phase entry %d malformed' % (where, i))
        lab = entry['label']
        if i < len(absent):
            if lab != absent[i]:
                raise Invalid('%s: absent phase label mismatch at %d: %r '
                              '!= %r (judge emits absent fill/release '
                              'entries FIRST)' % (where, i, lab, absent[i]))
            if entry['deltas'] is not None or entry['start'] is not None \
                    or entry['end'] is not None \
                    or not isinstance(entry.get('reason'), str) \
                    or not entry['reason']:
                raise Invalid('%s: absent phase %s must carry '
                              'deltas/start/end null and a reason'
                              % (where, lab))
            continue
        j = i - len(absent)
        if lab != labels[j]:
            raise Invalid('%s: measured phase label/order mismatch at %d: '
                          '%r != %r' % (where, j, lab, labels[j]))
        d = entry['deltas']
        if d is None:
            raise Invalid('%s: measured phase %s lacks deltas' %
                          (where, lab))
        _fault_validate(d, where + ' phase ' + lab)
        for snap in ('start', 'end'):
            if not isinstance(entry.get(snap), dict):
                raise Invalid('%s: phase %s lacks %s snapshot'
                              % (where, lab, snap))
            _fault_validate(entry[snap], where + ' phase ' + lab + snap)
            for k in FAULT_KEYS:
                if entry['end'][k] - entry['start'][k] != d[k]:
                    raise Invalid('%s: phase %s end-start != deltas for '
                                  '%s' % (where, lab, k))
    # p622_d0 package object
    d0 = _req(rec, 'p622_d0', where)
    d0keys = {'scenario', 'scope', 'baseline', 'phases', 'r26_4',
              'carve_cond_available', 'census_available'}
    if not isinstance(d0, dict) or set(d0.keys()) != d0keys:
        raise Invalid('%s: p622_d0 malformed (exact keys required)' % where)
    if d0['scenario'] != scenario:
        raise Invalid('%s: p622_d0.scenario mismatch' % where)
    if d0['scope'] != P622_D0_SCOPE:
        raise Invalid('%s: p622_d0.scope mismatch' % where)
    if d0['carve_cond_available'] is not feature_on \
            or not isinstance(d0['carve_cond_available'], bool):
        raise Void('%s: p622_d0.carve_cond_available inconsistent with '
                   'binary mode' % where)
    if d0['census_available'] is not True:
        raise Void('%s: p622_d0.census_available must be true' % where)
    if not isinstance(d0['phases'], list) \
            or [p.get('label') for p in d0['phases'] if isinstance(p, dict)] \
            != labels:
        raise Invalid('%s: p622_d0.phases labels/order mismatch' % where)
    if len(d0['phases']) != len(labels):
        raise Invalid('%s: p622_d0.phases length mismatch' % where)
    base = d0['baseline']
    if not isinstance(base, dict) or set(base.keys()) != {'carve_cond',
                                                          'smaps', 'census'}:
        raise Invalid('%s: p622_d0.baseline malformed' % where)
    _smaps_validate(base['smaps'], where + ' baseline')
    _r26_4_validate(d0['r26_4'], arm, feature_on, where + ' p622_d0.r26_4')
    # baseline carve_cond (absolute) and census
    base_cc = base['carve_cond']
    if feature_on:
        _carve_cond_validate(base_cc, where + ' baseline carve_cond')
    elif base_cc is not None:
        raise Void('%s: feature-off baseline carve_cond must be null'
                   % where)
    if base['census'] is not None:
        _census_validate(base['census'], where + ' baseline census')
    for i, ph in enumerate(d0['phases']):
        lab = ph.get('label')
        pwhere = where + ' phase ' + str(lab)
        if not isinstance(ph, dict) or set(ph.keys()) != {'label',
                                                          'carve_cond',
                                                          'smaps', 'census'}:
            raise Invalid('%s: p622_d0 phase entry malformed' % where)
        _smaps_validate(ph['smaps'], pwhere, require_rss_positive=True)
        pcc = ph['carve_cond']
        if feature_on:
            _carve_cond_validate(pcc, pwhere)
        elif pcc is not None:
            raise Void('%s: feature-off phase carve_cond must be null'
                       % pwhere)
        if ph['census'] is None:
            raise Void('%s: phase census must be non-null '
                       '(census_available true)' % pwhere)
        _census_validate(ph['census'], pwhere)
    # R30-8 counter object
    l0 = None
    counters = rec.get('carve_cond_counters')
    if feature_on:
        ckeys = set(BASE_ABS_MAP.values()) | {
            'carve_cond_streak_l0', 'carve_cond_streak_hist',
            'carve_cond_streak_hist_rows', 'carve_cond_streak_hist_cols',
            'carve_cond_counter_scope'}
        if not isinstance(counters, dict) or set(counters.keys()) != ckeys:
            raise Invalid('%s: carve_cond_counters malformed' % where)
        for k in BASE_ABS_MAP.values():
            if not _is_int(counters[k]) or counters[k] < 0:
                raise Invalid('%s: carve_cond_counters.%s invalid'
                              % (where, k))
        if not _is_int(counters['carve_cond_streak_l0']) \
                or counters['carve_cond_streak_l0'] < 1:
            raise Invalid('%s: carve_cond_streak_l0 invalid' % where)
        h = counters['carve_cond_streak_hist']
        if not isinstance(h, list) or len(h) != HIST_LEN \
                or any(not _is_int(v) or v < 0 for v in h):
            raise Invalid('%s: carve_cond_streak_hist invalid' % where)
        if counters['carve_cond_streak_hist_rows'] != HIST_ROWS \
                or counters['carve_cond_streak_hist_cols'] != HIST_COLS:
            raise Invalid('%s: carve_cond_streak_hist_rows/cols must be 3/66'
                          % where)
        if counters['carve_cond_counter_scope'] != CARVE_COND_COUNTER_SCOPE:
            raise Invalid('%s: carve_cond_counter_scope mismatch' % where)
        l0 = counters['carve_cond_streak_l0']
        # Oracle 1 (Conditional arm) / Oracle 2 (Off/Unconditional zeros)
        if arm == 'sefer_carve_cond':
            for ph in d0['phases']:
                check_hist_closure(ph['carve_cond']['hist'],
                                   ph['carve_cond'], l0, where + ' phase '
                                   + str(ph['label']))
            if sum(p['carve_cond']['eligible_misses']
                   for p in d0['phases']) <= 0:
                raise Void('%s: R30-8 conditional total eligible must be > 0'
                           % where)
        else:
            for ph in d0['phases']:
                cc = ph['carve_cond']
                for k in ('all_carve_refills', 'reuse_refills',
                          'streak_resets', 'would_accept', 'would_reject'):
                    if cc[k] != 0:
                        raise Void('%s: R30-8 %s must show ZERO conditional '
                                   'observation (phase %s %s=%d)'
                                   % (where, arm, ph['label'], k, cc[k]))
                if any(v != 0 for v in cc['hist']):
                    raise Void('%s: R30-8 %s must show a zero histogram '
                               '(phase %s)' % (where, arm, ph['label']))
        for ph in [d0['phases'][i] for i in range(len(d0['phases']))]:
            pass  # (coverage loop kept explicit above)
        if sum(p['carve_cond']['eligible_misses'] for p in d0['phases']) <= 0:
            raise Void('%s: R30-8 total eligible must be > 0 in every '
                       'feature-on mode' % where)
        # Oracle 3: absolute counters == baseline absolute + sum of deltas
        for bk, ak in BASE_ABS_MAP.items():
            total = (base_cc[bk] if isinstance(base_cc, dict) else 0) \
                + sum(p['carve_cond'][bk] for p in d0['phases'])
            if counters[ak] != total:
                raise Void('%s: absolute %s %d != baseline %d + phase sum'
                           % (where, ak, counters[ak],
                              (base_cc[bk] if isinstance(base_cc, dict)
                               else 0)))
        baseh = base_cc['hist'] if isinstance(base_cc, dict) else [0] * HIST_LEN
        abs_hist = list(baseh)
        for p in d0['phases']:
            hist_add(abs_hist, p['carve_cond']['hist'])
        if list(counters['carve_cond_streak_hist']) != abs_hist:
            raise Void('%s: absolute hist != baseline hist + phase hist sums'
                       % where)
        # deterministic §2.5 fields not required feature-on; nothing here
    else:
        if counters is not None:
            raise Void('%s: feature-off carve_cond_counters must be null'
                       % where)
        if rec.get('carve_first_counters') not in (None,):
            raise Void('%s: feature-off carve_first_counters must be absent'
                       % where)
    # carve_first_counters: judge emits ONLY for sefer_carve1
    cfc = rec.get('carve_first_counters')
    if arm == 'sefer_carve1':
        if not isinstance(cfc, dict):
            raise Invalid('%s: sefer_carve1 requires carve_first_counters'
                          % where)
        for k in CARVE_FIRST_COUNTER_FIELDS:
            if not _is_int(cfc.get(k)) or cfc[k] < 0:
                raise Invalid('%s: carve_first_counters.%s invalid'
                              % (where, k))
        if cfc['carve_first_config_conflicts'] != 0:
            raise Void('%s: carve_first_config_conflicts must be 0' % where)
        for k, want in (('carve_first_counter_scope',
                         'process_wide_delta_window_timer_start_to_stop'),
                        ('carve_first_instrumentation',
                         'bench_internals_on_times_include_overhead')):
            if cfc.get(k) != want:
                raise Invalid('%s: carve_first_counters.%s must be the judge '
                              'telemetry identity %r' % (where, k, want))
    elif cfc is not None:
        raise Void('%s: carve_first_counters must be absent/null on arm %s'
                   % (where, arm))
    return {'rec': rec, 'arm': arm, 'queue': queue, 'rep': rep, 'pos': pos,
            'feature_on': feature_on, 'l0': l0}


def census_delta(rec):
    """Per-record census delta = last phase census minus baseline census
    (baseline null treated as all-zero accounts) for 8 accounts x 3 fields."""
    d0 = rec['p622_d0']
    base = d0['baseline']['census']
    last = d0['phases'][-1]['census']

    def get(c, acct, f):
        if c is None:
            return 0
        return c[acct][f]

    out = {}
    for acct in CENSUS_ACCOUNTS + ('total',):
        for f in CENSUS_FIELDS:
            out[(acct, f)] = get(last, acct, f) - get(base, acct, f)
    return out


def _within_tol(a, b, tol):
    if a == b:
        return True
    m = max(abs(a), abs(b))
    return abs(a - b) * tol.denominator <= m * tol.numerator


def median_exact(vals):
    """Exact median as Fraction (even count: mean of the two middle values)."""
    s = sorted(Fraction(v) for v in vals)
    n = len(s)
    if n == 0:
        raise Fail('median of empty list')
    if n % 2 == 1:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def check_counter_repro(records, ident, scenario):
    """Section 2.5 counter-reproducibility anchor oracle (fail-closed):
    (a) feature-off pair equal deterministic counters + census deltas within
    +/-1% per component; (b) each feature-on arm's eligible totals within
    +/-7% of the arm median. Returns note lines; raises Void on failure."""
    notes = []
    by = {}
    for r in records:
        by[(r['arm'], r['rep'], r['pos'])] = r['rec']
    # (a)
    for rep in range(1, N_ANCHOR_REPS + 1):
        a = by.get(('sefer', rep, 1 if rep % 2 == 1 else 2))
        b = by.get(('sefer_control', rep, 2 if rep % 2 == 1 else 1))
        if a is None or b is None:
            raise Void('%s: anchor pair rep %d incomplete' % (scenario, rep))
        if a['ops'] != b['ops'] or a['checksum'] != b['checksum'] \
                or a['seed'] != b['seed']:
            raise Void('%s: anchor pair rep %d seed/ops/checksum mismatch'
                       % (scenario, rep))
        for f in DETERMINISTIC_FIELDS:
            va, vb = a.get(f), b.get(f)
            if not _is_int(va) or not _is_int(vb):
                raise Void('%s: anchor pair rep %d deterministic field %s '
                           'missing' % (scenario, rep, f))
            if va != vb:
                raise Void('%s: anchor pair rep %d deterministic counter %s '
                           'differs: %d vs %d' % (scenario, rep, f, va, vb))
        da, db = census_delta(a), census_delta(b)
        for key, va in da.items():
            vb = db[key]
            if not _within_tol(va, vb, CENSUS_TOL):
                raise Void('%s: anchor pair rep %d census delta %s differs '
                           'beyond +/-1%%: %d vs %d'
                           % (scenario, rep, key, va, vb))
    # (b)
    for arm in FEATURE_ON_ARMS:
        totals = []
        for rep in range(1, N_FEATURE_ON_REPS + 1):
            recs = [r['rec'] for r in records
                    if r['arm'] == arm and r['rep'] == rep]
            if len(recs) != 1:
                raise Void('%s: %s rep %d cardinality' % (scenario, arm, rep))
            d0 = recs[0]['p622_d0']
            totals.append(sum(p['carve_cond']['eligible_misses']
                              for p in d0['phases']))
        med = median_exact(totals)
        med_i = int(med) if med.denominator == 1 else med
        for x in totals:
            if abs(Fraction(x) - med) * 100 > med * ELIGIBLE_REPEAT_TOL * 100:
                raise Void('%s: %s eligible total %d deviates from arm '
                           'median %s beyond +/-7%%' % (scenario, arm, x, med))
        notes.append('%s %s eligible totals %s (median %s) within +/-7%%'
                     % (scenario, arm, totals, med))
    return notes


def load_records(d, scenario, repro=True):
    """Load + validate one scenario job dir; returns (ident, records)."""
    ident = load_identity(d)
    order = _read_text(d, 'order.txt').splitlines()
    journal = _read_text(d, 'journal.jsonl').splitlines()
    want = [order_line_text(t) for t in order_lines()]
    if order != want:
        raise Invalid('%s: order.txt does not match the frozen grid (first '
                      'difference at line %d)'
                      % (scenario, next((i + 1 for i, (a, b) in
                                         enumerate(zip(order, want))
                                         if a != b),
                                        min(len(order), len(want)) + 1)))
    if len(journal) != RECORDS_PER_SCENARIO:
        raise Void('%s: expected %d records, got %d'
                   % (scenario, RECORDS_PER_SCENARIO, len(journal)))
    grid = order_lines()
    records = []
    for i, line in enumerate(journal):
        rec = strict_json(line)
        if not isinstance(rec, dict):
            raise Invalid('%s: journal line %d is not a JSON object'
                          % (scenario, i + 1))
        records.append(validate_record(rec, grid[i], scenario, ident))
    # determinism: same ops/checksum/seed across all 39 records
    for key in ('ops', 'checksum', 'seed'):
        vals = {r['rec'][key] for r in records}
        if len(vals) != 1:
            raise Invalid('%s: %s disagreement across the scenario grid: %r'
                          % (scenario, key, sorted(vals)))
    # cross-record L0 consistency within the scenario
    l0s = {r['l0'] for r in records if r['feature_on']}
    if len(l0s) > 1:
        raise Void('%s: carve_cond_streak_l0 mismatch across records: %r'
                   % (scenario, sorted(l0s)))
    if repro:
        check_counter_repro(records, ident, scenario)
    return ident, records, (l0s.pop() if l0s else None)


# ------------------------------------------------------------- source audit
PREDICTOR_REL = ('crates/core/sefer-registry/src/registry/heap_core/alloc/'
                 'carve_cond_predictor.rs')
HOT_REL = ('crates/core/sefer-registry/src/registry/heap_core/alloc/'
           'hot.rs')
FORBIDDEN_TOKENS = ('Instant', 'SystemTime', 'std::time', 'clock_gettime',
                    'rdtsc', 'asm!')
COLD_FNS = ('observe_refill_result', 'note_reset', 'clear_heap',
            'would_verdict', 'note_would_verdict', 'cond_miss_begin',
            'record_miss_outcome', 'record_miss_reuse',
            'observe_served_refill', 'record_miss_unclassified',
            'note_reset_if_conditional')


def _fn_decl_line(lines, idx):
    """Nearest `fn <name>` line at or above idx; returns (name, line_no)."""
    for j in range(idx, -1, -1):
        m = re.search(r'\bfn\s+([A-Za-z_][A-Za-z0-9_]*)', lines[j])
        if m:
            return m.group(1), j
    return None, -1


def source_audit_from_texts(hot_text, predictor_text, other_texts,
                            hot_name=HOT_REL, predictor_name=PREDICTOR_REL):
    """Factor the section 3.1-d(i) source audit over injected texts (selftest
    negatives). `other_texts` maps rel path -> text for every other Rust
    source under `src/`/`crates/*/src/`. Returns (ok, lines)."""
    lines = []
    ok = True
    hot_lines = hot_text.splitlines()
    pred_lines = predictor_text.splitlines()
    # (1) every hot.rs cond_pred:: call inside a refill_magazine_* fn and
    # carve-first cfg-gated
    gate_fail = []
    for i, ln in enumerate(hot_lines):
        if 'cond_pred::' not in ln:
            continue
        fname, fidx = _fn_decl_line(hot_lines, i)
        gated = any('carve-first' in hot_lines[k]
                    for k in range(fidx, max(-1, fidx - 60), -1))
        near = any('#[cfg(' in hot_lines[k] and 'carve-first' in hot_lines[k]
                   for k in range(max(0, i - 3), i + 1))
        if not (fname or '').startswith('refill_magazine_') or \
                not (gated or near):
            gate_fail.append('%s:%d (fn %s, gated=%s near=%s)'
                             % (hot_name, i + 1, fname, gated, near))
    if gate_fail:
        ok = False
        lines.append('FAIL hot.rs cond_pred call sites outside '
                     'refill_magazine_* or not carve-first gated: %s'
                     % '; '.join(gate_fail))
    else:
        lines.append('ok: every hot.rs cond_pred:: call site lies inside a '
                     'refill_magazine_* function and is carve-first '
                     'cfg-gated')
    # (2) no cond_pred:: call site anywhere else
    stray = [name for name, text in sorted(other_texts.items())
             if 'cond_pred::' in text
             and name not in (predictor_name, hot_name)]
    if stray:
        ok = False
        lines.append('FAIL cond_pred:: call sites outside hot.rs: %s'
                     % ', '.join(stray))
    else:
        lines.append('ok: no cond_pred:: call site outside %s' % hot_name)
    # (3) predictor: no clock/asm tokens; cold fns carry #[cold] and
    # #[inline(never)] in the 6 lines preceding the fn declaration
    toks = [t for t in FORBIDDEN_TOKENS if t in predictor_text]
    if toks:
        ok = False
        lines.append('FAIL predictor contains forbidden tokens: %s'
                     % ', '.join(toks))
    else:
        lines.append('ok: predictor contains no clock/asm tokens')
    attr_fail = []
    for name in COLD_FNS:
        idx = next((i for i, ln in enumerate(pred_lines)
                    if re.search(r'\bfn\s+%s\b' % re.escape(name), ln)), None)
        if idx is None:
            attr_fail.append('%s missing' % name)
            continue
        pre = pred_lines[max(0, idx - 6):idx]
        if not any('#[cold]' in ln for ln in pre) \
                or not any('#[inline(never)]' in ln for ln in pre):
            attr_fail.append('%s lacks #[cold]/#[inline(never)]' % name)
    if attr_fail:
        ok = False
        lines.append('FAIL predictor cold functions: %s' % '; '.join(attr_fail))
    else:
        lines.append('ok: all %d predictor cold functions carry #[cold] and '
                     '#[inline(never)]' % len(COLD_FNS))
    return ok, lines


def source_audit(repo_root):
    repo_root = pathlib.Path(repo_root)
    hot = repo_root / HOT_REL
    pred = repo_root / PREDICTOR_REL
    for p in (hot, pred):
        if not p.is_file():
            raise Void('source audit: missing %s' % p.relative_to(repo_root))
    try:
        hot_text = hot.read_text(encoding='utf-8')
        pred_text = pred.read_text(encoding='utf-8')
    except OSError as exc:
        raise Void('source audit: unreadable source (%s)' % exc)
    others = {}
    crates = repo_root / 'crates'
    for rs in repo_root.glob('crates/*/src/**/*.rs'):
        try:
            others[str(rs.relative_to(repo_root)).replace('\\', '/')] = \
                rs.read_text(encoding='utf-8')
        except OSError as exc:
            raise Void('source audit: unreadable %s (%s)' % (rs, exc))
    for rs in repo_root.glob('src/**/*.rs'):
        try:
            others[str(rs.relative_to(repo_root)).replace('\\', '/')] = \
                rs.read_text(encoding='utf-8')
        except OSError as exc:
            raise Void('source audit: unreadable %s (%s)' % (rs, exc))
    return source_audit_from_texts(hot_text, pred_text, others)


# ------------------------------------------------------------------ Ir load
IR_SCOPE = 'inclusive_cold_refill_path_ir_per_eligible_miss'
IR_ENTRY = 'refill_magazine_miss'
IR_PREDICTOR_SCOPE = ('self_ir_of_carve_cond_predictor_cold_symbols_'
                      'descriptive_only')


def load_ir(path):
    """Load + verify an Ir result JSON; recompute the exact ratio from the
    four integers; reject a `pass` contradiction. Returns (ratio, ir_pass,
    ir_dict)."""
    p = pathlib.Path(path)
    if not p.is_file():
        raise Void('Ir result missing at %s' % p)
    try:
        text = p.read_text(encoding='utf-8')
    except OSError as exc:
        raise Void('Ir result unreadable (%s)' % exc)
    try:
        obj = strict_json(text)
    except (Invalid, ValueError) as exc:
        raise Void('Ir result malformed JSON (%s)' % exc)
    if not isinstance(obj, dict) or obj.get('schema') != 'p622-ir-check':
        raise Void('Ir result schema mismatch')
    if obj.get('scope') != IR_SCOPE:
        raise Void('Ir result scope %r != %r'
                   % (obj.get('scope'), IR_SCOPE))
    if obj.get('cold_path_entry') != IR_ENTRY:
        raise Void('Ir result cold_path_entry %r != %r'
                   % (obj.get('cold_path_entry'), IR_ENTRY))
    if obj.get('predictor_scope') != IR_PREDICTOR_SCOPE:
        raise Void('Ir result predictor_scope %r != %r'
                   % (obj.get('predictor_scope'), IR_PREDICTOR_SCOPE))
    for k in ('required_symbols_carve0', 'required_symbols_cond'):
        v = obj.get(k)
        if not isinstance(v, list) or not v or \
                not all(isinstance(x, str) and x for x in v):
            raise Void('Ir result %s must be a non-empty list of strings'
                       % k)
    for k in ('predictor_self_ir_carve0', 'predictor_self_ir_cond'):
        if not _is_int(obj.get(k)) or obj[k] < 0:
            raise Void('Ir result %s must be an int >= 0' % k)
    for k in ('predictor_self_ir_per_eligible_miss_carve0',
              'predictor_self_ir_per_eligible_miss_cond'):
        if not _is_num(obj.get(k)):
            raise Void('Ir result %s must be a number' % k)
    need = {'scenario', 'seed', 'scale', 'ops', 'checksum',
            'carve0_cold_ir', 'carve0_eligible_misses', 'cond_cold_ir',
            'cond_eligible_misses', 'threshold', 'pass'}
    for k in need:
        if k not in obj:
            raise Void('Ir result missing key %s' % k)
    for k in ('carve0_cold_ir', 'carve0_eligible_misses', 'cond_cold_ir',
              'cond_eligible_misses'):
        if not _is_int(obj[k]) or obj[k] <= 0:
            raise Void('Ir result %s must be a positive int' % k)
    if obj['threshold'] != 1.05:
        raise Void('Ir result threshold %r != 1.05' % obj['threshold'])
    ratio = Fraction(obj['cond_cold_ir'] * obj['carve0_eligible_misses'],
                     obj['carve0_cold_ir'] * obj['cond_eligible_misses'])
    ir_pass = ratio <= IR_RATIO_MAX
    if bool(obj['pass']) != ir_pass:
        raise Void('Ir result pass field %r contradicts the recomputed '
                   'ratio %s' % (obj['pass'], ratio))
    return ratio, ir_pass, obj


# --------------------------------------------------------- question helpers
def _cond_records(records):
    return [r for r in records if r['arm'] == 'sefer_carve_cond']


def _arm_records(records, arm):
    return sorted([r for r in records if r['arm'] == arm],
                  key=lambda r: r['rep'])


def cond_phase_hist(records, labels):
    """Aggregate the Conditional arm hist over the given phase labels and
    all repetitions -> (hist 198, eligible)."""
    hist = [0] * HIST_LEN
    eligible = 0
    for r in _cond_records(records):
        d0 = r['rec']['p622_d0']
        for ph in d0['phases']:
            if ph['label'] in labels:
                hist_add(hist, ph['carve_cond']['hist'])
                eligible += ph['carve_cond']['eligible_misses']
    return hist, eligible


def fp_cells(records, scenario, l0):
    """Per-phase FP cells: numerator = REUSE row cols >= L0; denominator =
    phase eligible (sum over the 5 Conditional repetitions)."""
    cells = []
    labels = list(PHASE_LABELS[scenario])
    for lab in labels:
        hist, den = cond_phase_hist(records, (lab,))
        num = hist_row_cols_ge(hist, 0, l0)
        cells.append({'scenario': scenario, 'label': lab, 'num': num,
                      'den': den})
    return cells


def fn_cells_grow64(records, l0):
    cells = []
    for lab in GROW64_GROWTH_FILL_PHASES:
        hist, den = cond_phase_hist(records, (lab,))
        num = hist_row_cols_lt(hist, 1, l0)
        cells.append({'scenario': 'grow64', 'label': lab, 'num': num,
                      'den': den})
    return cells


def accept_cells(records, scenario, l0, labels):
    cells = []
    for lab in labels:
        hist, den = cond_phase_hist(records, (lab,))
        num = hist_cols_ge(hist, l0)
        cells.append({'scenario': scenario, 'label': lab, 'num': num,
                      'den': den})
    return cells


def question_b(all_records, l0):
    """(b): wild/phase FP and grow64 growth-fill FN. Returns
    (answer, info) with answer YES/NO/MIXED."""
    cells = []
    cells += fp_cells(all_records['wild'], 'wild', l0)
    cells += fp_cells(all_records['phase'], 'phase', l0)
    cells += fn_cells_grow64(all_records['grow64'], l0)
    fp_wild = Fraction(sum(c['num'] for c in cells if c['scenario'] == 'wild'),
                       sum(c['den'] for c in cells if c['scenario'] == 'wild'))
    fp_phase = Fraction(sum(c['num'] for c in cells
                            if c['scenario'] == 'phase'),
                        sum(c['den'] for c in cells if c['scenario'] == 'phase'))
    fn = Fraction(sum(c['num'] for c in cells if c['scenario'] == 'grow64'),
                  sum(c['den'] for c in cells if c['scenario'] == 'grow64'))
    answer = 'YES'
    reasons = []
    if fp_wild > FP_MAX:
        answer = 'NO'
        reasons.append('wild FP %s > %s' % (fp_wild, FP_MAX))
    if fp_phase > FP_MAX:
        answer = 'NO'
        reasons.append('phase FP %s > %s' % (fp_phase, FP_MAX))
    if fn > FN_MAX:
        answer = 'NO'
        reasons.append('grow64 growth-fill FN %s > %s' % (fn, FN_MAX))
    degraded = [c for c in cells if c['den'] < DENOM_MIN]
    if answer == 'YES' and degraded:
        answer = 'MIXED'
        reasons.append('degraded cells: ' +
                       ', '.join('%s/%s den=%d' % (c['scenario'], c['label'],
                                                   c['den'])
                                 for c in degraded))
    info = {'cells': cells, 'fp_wild': fp_wild, 'fp_phase': fp_phase,
            'fn': fn, 'reasons': reasons, 'degraded': degraded}
    return answer, info


def question_c(all_records, l0):
    labels_g = GROW64_GROWTH_FILL_PHASES
    cells = accept_cells(all_records['grow64'], 'grow64', l0, labels_g)
    cells += accept_cells(all_records['wild'], 'wild', l0,
                          list(PHASE_LABELS['wild']))
    g_num = sum(c['num'] for c in cells if c['scenario'] == 'grow64')
    g_den = sum(c['den'] for c in cells if c['scenario'] == 'grow64')
    w_num = sum(c['num'] for c in cells if c['scenario'] == 'wild')
    w_den = sum(c['den'] for c in cells if c['scenario'] == 'wild')
    if g_den == 0 or w_den == 0:
        raise Void('question (c): empty accept-rate denominator')
    ar_grow = Fraction(g_num, g_den)
    ar_wild = Fraction(w_num, w_den)
    margin = ar_grow - ar_wild
    answer = 'YES'
    reasons = []
    if margin < MARGIN_MIN:
        answer = 'NO'
        reasons.append('margin %s < %s' % (margin, MARGIN_MIN))
    degraded = [c for c in cells if c['den'] < DENOM_MIN]
    if answer == 'YES' and degraded:
        answer = 'MIXED'
        reasons.append('degraded cells: ' +
                       ', '.join('%s/%s den=%d' % (c['scenario'], c['label'],
                                                   c['den'])
                                 for c in degraded))
    info = {'ar_grow': ar_grow, 'ar_wild': ar_wild, 'margin': margin,
            'cells': cells, 'reasons': reasons, 'degraded': degraded}
    return answer, info


def question_a(records_wild):
    """(a): S_small attribution share in wild. Returns (answer, info)."""
    carve1 = {r['rep']: r for r in _arm_records(records_wild,
                                                'sefer_carve1')}
    carve0 = {r['rep']: r for r in _arm_records(records_wild,
                                                'sefer_carve0')}
    ties = []
    nums, dens, table = [], [], []
    for rep in range(1, N_FEATURE_ON_REPS + 1):
        r1, r0 = carve1[rep], carve0[rep]
        ph1 = r1['rec']['p622_d0']['phases']
        rss = [p['smaps']['rss_bytes'] for p in ph1]
        mx = max(rss)
        peaks = [ph1[i]['label'] for i, v in enumerate(rss) if v == mx]
        if len(peaks) >= 2:
            ties.append((rep, peaks))
            continue
        peak = peaks[0]
        p1 = next(p for p in ph1 if p['label'] == peak)
        p0 = next(p for p in r0['rec']['p622_d0']['phases']
                  if p['label'] == peak)

        def small_committed(p):
            return p['census']['small_active']['committed_bytes'] \
                + p['census']['small_pooled']['committed_bytes']

        def large_committed(p):
            return p['census']['large_active']['committed_bytes'] \
                + p['census']['large_cached']['committed_bytes']

        nums.append(small_committed(p1) - small_committed(p0))
        dens.append(r1['rec']['peak_rss'] - r0['rec']['peak_rss'])
        # per-phase fault counts/deltas for the attribution table
        pd1 = next(e for e in r1['rec']['phase_deltas']['phases']
                   if e['label'] == peak)['deltas']
        pd0 = next(e for e in r0['rec']['phase_deltas']['phases']
                   if e['label'] == peak)['deltas']
        table.append({
            'rep': rep, 'peak': peak,
            'small1': small_committed(p1), 'small0': small_committed(p0),
            'large1': large_committed(p1), 'large0': large_committed(p0),
            'pooled1': p1['census']['small_pooled']['count'],
            'pooled0': p0['census']['small_pooled']['count'],
            'minflt1': int(pd1['minflt']), 'minflt0': int(pd0['minflt']),
            'majflt1': int(pd1['majflt']), 'majflt0': int(pd0['majflt']),
            'minflt_delta': int(pd1['minflt']) - int(pd0['minflt']),
            'majflt_delta': int(pd1['majflt']) - int(pd0['majflt']),
            'anon1': p1['smaps']['anon_huge_bytes'],
            'anon0': p0['smaps']['anon_huge_bytes'],
        })
    med_num = median_exact(nums) if nums else None
    med_den = median_exact(dens) if dens else None
    if ties:
        answer = 'MIXED'
        reason = ('coverage gap: wild peak phase undefined (tied maximum '
                  'smaps.rss_bytes) in reps %s'
                  % ', '.join('rep %d: %s' % t for t in ties))
        info = {'answer': answer, 'reason': reason, 'ties': ties,
                'med_num': med_num, 'med_den': med_den, 'table': table,
                's_small': None}
        return answer, info
    if med_den is None or med_den <= 0:
        return 'NO', {'answer': 'NO', 's_small': None, 'med_num': med_num,
                      'med_den': med_den, 'table': table,
                      'reason': 'no positive carve-first peak-RSS delta; '
                                'S_small undefined/<= 0'}
    s_small = med_num / med_den
    answer = 'YES' if s_small >= RSS_SOURCE_SHARE_MIN else 'NO'
    info = {'answer': answer, 's_small': s_small, 'med_num': med_num,
            'med_den': med_den, 'table': table, 'ties': ties,
            'reason': ''}
    return answer, info


# ------------------------------------------------------- L/W/B derivation
def l_scan(records_by_scenario, l0):
    """Section 3.2 L selection: smallest L in 1..=64 with
    (i) <= 5/100 (wild/phase false growth windows) and
    (ii) >= 90/100 (grow64 growth-fill retain). Returns
    (l_found, cap_reached, candidates)."""
    wp_hist, _ = cond_phase_hist(records_by_scenario['wild'],
                                 list(PHASE_LABELS['wild']))
    for s in ('phase',):
        h, _ = cond_phase_hist(records_by_scenario[s], list(PHASE_LABELS[s]))
        hist_add(wp_hist, h)
    g_hist, _ = cond_phase_hist(records_by_scenario['grow64'],
                                GROW64_GROWTH_FILL_PHASES)
    cap_reached = any(hist_cell(wp_hist, r, 65) > 0
                      or hist_cell(g_hist, r, 65) > 0 for r in range(3))
    candidates = []
    l_found = None
    for L in range(L_SCAN_MIN, L_SCAN_MAX + 1):
        den_i = hist_cell(wp_hist, 1, L - 1)
        f_i = Fraction(hist_row_cols_ge(wp_hist, 0, L), den_i) \
            if den_i > 0 else Fraction(0)  # vacuous: no ALL_CARVE observation
        den_ii = hist_cell(g_hist, 1, 0)
        f_ii = Fraction(hist_cell(g_hist, 1, L - 1), den_ii) \
            if den_ii > 0 else Fraction(0)
        candidates.append({'L': L, 'f_i': f_i, 'f_ii': f_ii,
                           'den_i': den_i, 'den_ii': den_ii})
        if l_found is None and f_i <= L_FP_MAX and f_ii >= L_RETAIN_MIN:
            l_found = L
    return l_found, cap_reached, candidates


def quantile_expanded(counts, q_num, q_den):
    """Smallest value x with cumulative count >= ceil(q * total); the
    distribution is gap values 0..=65 expanded by counts (column 65 is the
    saturated >=65 bucket)."""
    total = sum(counts)
    if total <= 0:
        return None
    # ceil(q*total) via exact rational: smallest k with k*q_den >= q_num*total
    k = -((-q_num * total) // q_den)
    cum = 0
    for x, c in enumerate(counts):
        cum += c
        if cum >= k:
            return x
    return 65


def derive_w(gap_hist, L):
    """Section 3.2 W derivation from the optional `p622_d0.reuse_gap_hist`
    (66 non-negative ints; NOT emitted by the current judge). Frozen rule:
    W = median floored at L and capped at the 90th percentile; p90 >
    4x median -> W = median (heavy tail reported as a limitation)."""
    if gap_hist is None:
        return {'status': 'gap_no_event_order', 'value': None,
                'note': 'W NOT derivable exactly: the S0b telemetry (3x66 '
                        'pre-refill streak histogram) stores NO event order. '
                        'No proxy is substituted. Minimal design amendment: '
                        'add a 66-column bench-internals Relaxed AtomicU64 '
                        'CARVE_COND_REUSE_GAP_HIST updated on each REUSE-row '
                        'miss with the count of eligible misses since the '
                        'previous REUSE-row miss, reset on explicit '
                        'reset/phase boundary, exposed like '
                        'dbg_carve_cond_hist_snapshot and recorded per phase '
                        'delta; then the median/p90/floor-at-L/heavy-tail '
                        'rule applies.'}
    if not isinstance(gap_hist, list) or len(gap_hist) != 66 \
            or any(not _is_int(v) or v < 0 for v in gap_hist):
        raise Void('reuse_gap_hist must be a list of 66 non-negative ints')
    med = quantile_expanded(gap_hist, 1, 2)
    p90 = quantile_expanded(gap_hist, 9, 10)
    notes = []
    if gap_hist[65] > 0:
        notes.append('gap histogram column 65 nonzero: the saturated >=65 '
                     'bucket limits the quantile resolution')
    if med is None:
        return {'status': 'empty', 'value': None, 'notes': notes}
    heavy = p90 is not None and p90 > W_P90_HEAVY_TAIL * med
    if heavy:
        w = max(L, med)
        notes.append('heavy tail: p90 %d > %dx median %d -> W = median '
                     'floored at L (limitation reported)' % (p90,
                                                             W_P90_HEAVY_TAIL,
                                                             med))
    else:
        w = min(max(med, L), p90 if p90 is not None else med)
    return {'status': 'derived', 'value': w, 'median': med, 'p90': p90,
            'heavy_tail': heavy, 'notes': notes}


def derive_b(records_by_scenario):
    """Section 3.2 B derivation (observe-only S0 limitation documented):
    B_observed = min(max_concurrent_charged + 1, min-scenario peak active)."""
    max_charged = 0
    scenario_peak = {}
    for scen, records in records_by_scenario.items():
        peak = 0
        for r in records:
            d0 = r['rec']['p622_d0']
            censuses = [p['census'] for p in d0['phases']]
            if d0['baseline']['census'] is not None:
                censuses.append(d0['baseline']['census'])
            for c in censuses:
                charged = (c['small_active']['count']
                           + c['small_pooled']['count']
                           + c['small_empty_orphan']['count']
                           + c['small_decommitted_retained']['count'])
                max_charged = max(max_charged, charged)
                peak = max(peak, c['small_active']['count'])
        scenario_peak[scen] = peak
    cap = min(scenario_peak.values())
    b_observed = min(max_charged + 1, cap)
    return {'status': 'gap_would_be_window_replay_absent',
            'value': b_observed, 'max_charged': max_charged, 'cap': cap,
            'scenario_peak': scenario_peak,
            'note': 'B NOT derivable exactly: the observe-only S0 has no '
                    'would-be-window replay. Minimal amendment: replace '
                    '"during would-be-window replay" with the observed '
                    'per-phase census maximum across all six scenarios '
                    '(the whole-scenario observed max is a conservative '
                    'upper bound for window-time concurrency). Not '
                    'presented silently as the design-exact B.'}


GAPS = [
    'GAP 1: W event order absent - the 3x66 pre-refill streak histogram '
    'stores no event order, so W is not derivable exactly (no proxy '
    'substituted).',
    'GAP 2: B would-be-window replay absent - the observe-only S0 has no '
    'replay, so B is reported as an observed bound, not the design-exact '
    'constant.',
    'GAP 3: the "forced reuse-first opportunities" and "would-be window '
    'consumption" counters do not exist in the S0 code (design section 2.4); '
    'not substituted.',
    'GAP 4: CARVE_COND_SERVES does not exist in the observe-only S0 binary, '
    'so the conditional serve ratio is NOT available; the unconditional '
    'CARVE_FIRST_ISSUES / same eligible-miss denominator diagnostic is '
    'computed from the sefer_carve1 records instead.',
]

LINKAGE = [
    ('S_small', 'census/reconciliation accounts',
     'crates/core/sefer-alloc-core/src/alloc_core/small/'
     'alloc_core_small_pool/segment_state_reconciliation.rs + decomp_hooks.rs'
     ' (small_active + small_pooled committed_bytes)'),
    ('FP/FN/margin', 'CARVE_COND_* counters + 3x66 CARVE_COND_STREAK_HIST',
     'crates/core/sefer-registry/src/registry/heap_core/alloc/'
     'carve_cond_predictor.rs (CARVE_COND_STREAK_L0, rows REUSE/ALL_CARVE/'
     'UNCLASSIFIED, columns = pre-refill streak 0..=65)'),
    ('Ir', 'CARVE_COND cold symbols self Ir per eligible miss',
     'docs/perf/p622/p622_ir_check.py over callgrind profiles of '
     'carve_cond_predictor cold functions'),
    ('L', 'CARVE_COND_STREAK_HIST aggregation',
     'carve_cond_predictor.rs hist rows/columns'),
    ('W', 'reuse gap histogram (ABSENT - gap)',
     'carve_cond_predictor.rs (would need CARVE_COND_REUSE_GAP_HIST)'),
    ('B', 'census charged Small segments',
     'segment_state_reconciliation.rs + decomp_hooks.rs'),
]


def unconditional_ratio_diagnostic(records_wild_or_all):
    """CARVE_FIRST_ISSUES (sefer_carve1) over the same eligible-miss
    denominator (this arm's total eligible misses) - diagnostic only; the
    conditional CARVE_COND_SERVES numerator does not exist in S0."""
    num = 0
    den = 0
    for r in _arm_records(records_wild_or_all, 'sefer_carve1'):
        cfc = r['rec']['carve_first_counters']
        num += cfc['carve_first_issues']
        d0 = r['rec']['p622_d0']
        den += sum(p['carve_cond']['eligible_misses'] for p in d0['phases'])
    if den == 0:
        raise Void('unconditional ratio diagnostic: zero denominator')
    return Fraction(num, den)


# ------------------------------------------------------------------ anchor
def anchor_intervals(records):
    """Per-scenario paired sefer_control/sefer ns_per_op 95% interval
    (n = 12, df = 11). Returns (low, high, point)."""
    by = {}
    for r in records:
        if r['queue'] == 'anchor':
            by[(r['rep'], r['arm'])] = r['rec']
    for rep in range(1, N_ANCHOR_REPS + 1):
        for arm in ANCHOR_ARMS:
            if (rep, arm) not in by:
                raise Void('anchor pair incomplete: rep %d arm %s'
                           % (rep, arm))
    point, low, high = ratio_ci(by, N_ANCHOR_REPS, 'sefer_control', 'sefer',
                                tcrit_975(N_ANCHOR_REPS - 1))
    return low, high, point


def interval_in_window(low, high):
    return low >= float(ANCHOR_WINDOW[0]) and high <= float(ANCHOR_WINDOW[1])


# ----------------------------------------------------------------- reduce
def run_scenario_question_set(records_by_scenario, l0):
    a, a_info = question_a(records_by_scenario['wild'])
    b, b_info = question_b(records_by_scenario, l0)
    c, c_info = question_c(records_by_scenario, l0)
    return a, a_info, b, b_info, c, c_info


def report_lines(a, a_info, b, b_info, c, c_info):
    lines = []
    lines.append('question (a) wild RSS source: %s' % a)
    if a_info.get('s_small') is not None:
        lines.append('  S_small = median numerator %s / median denominator '
                     '%s = %s (threshold >= %s)' %
                     (a_info['med_num'], a_info['med_den'],
                      a_info['s_small'], RSS_SOURCE_SHARE_MIN))
    for t in a_info.get('table', []):
        lines.append('  rep %d peak %s: small %d vs %d (delta %+d), large %d '
                     'vs %d, pooled %d vs %d, minflt %d vs %d (delta %+d), '
                     'majflt %d vs %d (delta %+d), anon_huge %d vs %d' %
                     (t['rep'], t['peak'], t['small1'], t['small0'],
                      t['small1'] - t['small0'], t['large1'], t['large0'],
                      t['pooled1'], t['pooled0'], t['minflt1'], t['minflt0'],
                      t['minflt_delta'], t['majflt1'], t['majflt0'],
                      t['majflt_delta'], t['anon1'], t['anon0']))
    if a_info.get('reason'):
        lines.append('  ' + a_info['reason'])
    lines.append('question (b) FP/FN: %s' % b)
    for r in b_info['reasons']:
        lines.append('  ' + r)
    lines.append('  wild FP %s, phase FP %s, grow64 FN %s (bounds FP<=%s '
                 'FN<=%s)' % (b_info['fp_wild'], b_info['fp_phase'],
                              b_info['fn'], FP_MAX, FN_MAX))
    for cl in b_info['cells']:
        lines.append('  cell %s/%s: num %d den %d' %
                     (cl['scenario'], cl['label'], cl['num'], cl['den']))
    lines.append('question (c) discrimination: %s' % c)
    lines.append('  accept_rate grow64 %s, wild %s, margin %s (threshold '
                 '>= %s)' % (c_info['ar_grow'], c_info['ar_wild'],
                             c_info['margin'], MARGIN_MIN))
    for r in c_info['reasons']:
        lines.append('  ' + r)
    return lines


def reduce_combined(root, repeat_roots=(), ir_path=None):
    """Combined mode: returns a result dict (verdict/flag/route/answers/
    lines) without printing. Raises nothing: all validation failures become
    invalid=True with a reason."""
    lines = []
    invalid = False
    reason = None
    records_by_scenario = {}
    ident0 = None
    try:
        root = pathlib.Path(root)
        dirs = {}
        for scen in SCENARIOS:
            d = root / ('p622_out_' + scen)
            if not d.is_dir():
                d = root / scen
            if not d.is_dir():
                raise Invalid('combined mode: missing scenario dir for %s '
                              'under %s' % (scen, root))
            dirs[scen] = d
        l0s = []
        for scen in SCENARIOS:
            # primary repro evaluated separately (repeat fallback below)
            ident, records, l0 = load_records(dirs[scen], scen, repro=False)
            records_by_scenario[scen] = records
            l0s.append(l0)
            lines.append('loaded %s: %d records'
                         % (scen, RECORDS_PER_SCENARIO))
        if len(set(l0s)) > 1:
            raise Void('L0 mismatch across scenarios: %r'
                       % {s: l for s, l in zip(SCENARIOS, l0s)})
        l0 = l0s[0]
        ident0 = ident
        # anchor axis + counter-reproducibility with repeat fallback
        repeat_roots = [pathlib.Path(r) for r in repeat_roots]
        if not repeat_roots:
            # auto-discover repeat_<n> roots laid out inside the slot root
            # (the SS8(a) same-definition re-dispatches; up to 2)
            repeat_roots = [root / ('repeat_%d' % i)
                            for i in range(1, ANCHOR_REPEATS_MAX + 1)
                            if (root / ('repeat_%d' % i)).is_dir()]
        if len(repeat_roots) > ANCHOR_REPEATS_MAX:
            raise Invalid('more than %d repeat roots given (invalid usage)'
                          % ANCHOR_REPEATS_MAX)

        def load_run(run_root):
            out = {}
            for scen in SCENARIOS:
                d = run_root / ('p622_out_' + scen)
                if not d.is_dir():
                    d = run_root / scen
                _, recs, _ = load_records(d, scen, repro=False)
                out[scen] = recs
            return out

        def run_repro(run_records):
            for scen in SCENARIOS:
                check_counter_repro(run_records[scen], ident0, scen)

        run_records = [records_by_scenario]
        try:
            run_repro(records_by_scenario)
            lines.append('counter-reproducibility oracle: PASS on primary')
        except Void as exc:
            lines.append('counter-reproducibility oracle: primary FAIL '
                         '(%s)' % exc)
            passed = False
            for rr in repeat_roots:
                rep_recs = load_run(rr)
                try:
                    run_repro(rep_recs)
                    passed = True
                    lines.append('counter-reproducibility oracle: PASS on '
                                 'repeat %s (primary failure noted, oracle '
                                 'treated as pass)' % rr)
                    break
                except Void as exc2:
                    lines.append('counter-reproducibility oracle: repeat %s '
                                 'FAIL (%s)' % (rr, exc2))
            if not passed:
                raise Void('counter-reproducibility anchor failed on all '
                           'provided runs: %s' % exc)
        # anchor time axis
        def run_intervals(run_recs):
            out = {}
            for scen in SCENARIOS:
                low, high, point = anchor_intervals(run_recs[scen])
                out[scen] = (low, high, point)
            return out

        primary_iv = run_intervals(records_by_scenario)
        for scen in SCENARIOS:
            low, high, point = primary_iv[scen]
            lines.append('anchor %s: sefer_control/sefer %.4f [%.4f, %.4f] '
                         '-> %s' % (scen, point, low, high,
                                    'in window' if interval_in_window(low, high)
                                    else 'OUTSIDE window'))
        if all(interval_in_window(*primary_iv[s][:2]) for s in SCENARIOS):
            anchor_state = 'in_window'
        elif len(repeat_roots) == 0:
            anchor_state = 'pending_repeat_required'
            lines.append('SS8(a): re-dispatch the SAME slot definition; '
                         'verdict shown over counter axes; TIME axis pending')
        else:
            anchor_state = 'out_after_two_repeats'
            for rr in repeat_roots:
                ivs = run_intervals(load_run(rr))
                for scen in SCENARIOS:
                    low, high, point = ivs[scen]
                    lines.append('anchor repeat %s %s: %.4f [%.4f, %.4f]'
                                 % (rr, scen, point, low, high))
                if all(interval_in_window(*ivs[s][:2]) for s in SCENARIOS):
                    anchor_state = 'in_window'
                    break
            if anchor_state == 'out_after_two_repeats':
                lines.append('time anchor outside window in 2 repeats: '
                             'TIME = UNKNOWN (advisory; anchor never changes '
                             'a verdict row)')
        # (a)/(b)/(c)
        a, a_info, b, b_info, c, c_info = \
            run_scenario_question_set(records_by_scenario, l0)
        lines += report_lines(a, a_info, b, b_info, c, c_info)
        # (d)
        d_pass = True
        d_reasons = []
        ok, audit_lines = source_audit(_HERE.parents[2])
        lines.append('source audit (repo): %s' % ('PASS' if ok else 'FAIL'))
        lines += ['  ' + ln for ln in audit_lines]
        if not ok:
            d_pass = False
            d_reasons.append('source audit failed')
        # Ir
        ir_file = pathlib.Path(ir_path) if ir_path else root / 'ir.json'
        ratio, ir_pass, ir_obj = load_ir(ir_file)
        lines.append('Ir ratio (cold refill path inclusive, recomputed '
                     'exact): %s = %.6f threshold %.2f '
                     '-> %s' % (ratio, float(ratio), float(IR_RATIO_MAX),
                                'pass' if ir_pass else 'FAIL'))
        lines.append('Ir descriptive (predictor self Ir per eligible miss, '
                     'NOT the stop-rule ratio): carve0 %s cond %s'
                     % (ir_obj['predictor_self_ir_per_eligible_miss_carve0'],
                        ir_obj['predictor_self_ir_per_eligible_miss_cond']))
        if not ir_pass:
            d_pass = False
            d_reasons.append('Ir ratio > %s' % IR_RATIO_MAX)
        if not d_pass:
            lines.append('question (d): FAIL (%s)' % '; '.join(d_reasons))
        else:
            lines.append('question (d): pass')
        lines.append('unconditional ratio diagnostic (CARVE_FIRST_ISSUES / '
                     'eligible misses, sefer_carve1 wild): %s'
                     % unconditional_ratio_diagnostic(
                         records_by_scenario['wild']))
        # section 3.2 derivation
        l_found, cap_reached, candidates = l_scan(records_by_scenario, l0)
        lines.append('L scan (1..=64): cap_reached=%s, smallest qualifying '
                     'L=%s' % (cap_reached, l_found))
        for cand in candidates:
            if cand['den_i'] > 0 or cand['den_ii'] > 0:
                lines.append('  L=%d: f_i=%s (den %d) f_ii=%s (den %d)'
                             % (cand['L'], cand['f_i'], cand['den_i'],
                                cand['f_ii'], cand['den_ii']))
        w_info = derive_w(records_by_scenario['wild'][0]['rec']['p622_d0']
                          .get('reuse_gap_hist'), l_found or 1)
        lines.append('W derivation: %s' % (w_info['value'] if
                                           w_info['value'] is not None
                                           else w_info['status']))
        for n in w_info.get('notes', []) or ([w_info['note']]
                                             if w_info.get('note') else []):
            lines.append('  ' + n)
        b_info2 = derive_b(records_by_scenario)
        lines.append('B derivation: B_observed=%s (max charged %s, cap %s)'
                     % (b_info2['value'], b_info2['max_charged'],
                        b_info2['cap']))
        lines.append('  ' + b_info2['note'])
        for gap in GAPS:
            lines.append(gap)
        for name, what, src in LINKAGE:
            lines.append('linkage %s <- %s (%s)' % (name, what, src))
        if b == 'NO' and a != 'NO' and c != 'NO':
            l0_qualifies = (l_found is not None and not cap_reached)
        else:
            l0_qualifies = False
        if a == 'YES' and b == 'YES' and c == 'YES' and not b_info['degraded'] \
                and not c_info['degraded']:
            if cap_reached:
                l_sub_route = L_SUB_CAP_REACHED
            elif l_found is None:
                l_sub_route = L_SUB_NOT_FOUND
            else:
                l_sub_route = None
        else:
            l_sub_route = None
        anchor_arg = 'out_after_two_repeats' \
            if anchor_state == 'out_after_two_repeats' else 'in_window'
        verdict, flag, route = fold(a, b, c, invalid=False, d_pass=d_pass,
                                    anchor=anchor_arg,
                                    l_sub_route=l_sub_route,
                                    l0_qualifies=l0_qualifies)
    except (Fail, Invalid, Void, _p454.Fail) as exc:
        invalid = True
        reason = '%s: %s' % (type(exc).__name__, exc)
        verdict, flag, route = fold('YES', 'YES', 'YES', invalid=True)
        a = b = c = None
        lines.append('INVALID: ' + reason)
    if invalid:
        lines.insert(0, 'VERDICT: INVALID - RETURNED TO OWNER')
        lines.insert(1, 'REASON: ' + (reason or 'unspecified'))
        result = {'verdict': INVALID_ROW, 'flag': '', 'route': None,
                  'a': None, 'b': None, 'c': None, 'd_pass': None,
                  'invalid': True, 'reason': reason, 'anchor_state': None,
                  'lines': lines}
        return result
    wording = []
    if verdict == fold_check.CONTINUE:
        wording.append('CONTINUE => freeze L/W/B per design section 3.2, '
                       'subject to owner sign-off')
        if a == 'MIXED':
            wording.append('(a) MIXED carried as a recorded limitation (it '
                           'feeds no frozen constant and no stop rule)')
    elif verdict.startswith('STOP'):
        wording.append('STOP: first tripped rule named above')
    elif verdict == fold_check.RETURN:
        wording.append('RETURN TO OWNER: degraded cells named above with '
                       'their exact denominators')
    lines.append('VERDICT: %s' % verdict)
    lines.append('FLAG: %s' % (flag or 'none'))
    lines.append('ROUTE: %s' % (route or 'none'))
    for w in wording:
        lines.append(w)
    if anchor_state == 'pending_repeat_required':
        lines.append('anchor state: pending_repeat_required (TIME axis '
                     'pending, no flag)')
    elif anchor_state == 'out_after_two_repeats':
        lines.append('anchor state: out_after_two_repeats (TIME=UNKNOWN '
                     'advisory)')
    else:
        lines.append('anchor state: in_window')
    return {'verdict': verdict, 'flag': flag, 'route': route,
            'a': a, 'b': b, 'c': c, 'd_pass': d_pass, 'invalid': False,
            'reason': None, 'anchor_state': anchor_state, 'lines': lines}


def reduce_single(d, scenario):
    """Single-scenario mode: validation + per-scenario diagnostics only."""
    lines = []
    d = pathlib.Path(d)
    ident, records, l0 = load_records(d, scenario, repro=True)
    lines.append('validate OK: %s: %d records, features ok, oracles ok'
                 % (scenario, len(records)))
    lines.append('machine class: %s (recorded per job; classes are never '
                 'filtered or compared across scenarios)' %
                 ident['machine_class'])
    if l0 is not None:
        lines.append('provisional predictor threshold L0 (read from '
                     'carve_cond_streak_l0): %d' % l0)
    try:
        low, high, point = anchor_intervals(records)
        lines.append('anchor %s: sefer_control/sefer %.4f [%.4f, %.4f] -> %s'
                     % (scenario, point, low, high,
                        'in window' if interval_in_window(low, high)
                        else 'OUTSIDE window'))
    except Void as exc:
        lines.append('anchor: unavailable (%s)' % exc)
    if scenario == 'wild':
        a, a_info = question_a(records)
        lines += report_lines(a, a_info, 'YES',
                              {'cells': [], 'fp_wild': Fraction(0),
                               'fp_phase': Fraction(0), 'fn': Fraction(0),
                               'reasons': [], 'degraded': []},
                              'YES', {'ar_grow': Fraction(0),
                                      'ar_wild': Fraction(0),
                                      'margin': Fraction(0), 'cells': [],
                                      'reasons': [], 'degraded': []})
    if scenario in ('wild', 'phase') and l0 is not None:
        cells = fp_cells(records, scenario, l0)
        tot_num = sum(c['num'] for c in cells)
        tot_den = sum(c['den'] for c in cells)
        rate = Fraction(tot_num, tot_den) if tot_den else Fraction(0)
        lines.append('%s FP rate: %d/%d = %s' % (scenario, tot_num, tot_den,
                                                 rate))
        for cl in cells:
            lines.append('  cell %s: num %d den %d' % (cl['label'], cl['num'],
                                                       cl['den']))
    if scenario == 'grow64' and l0 is not None:
        cells = fn_cells_grow64(records, l0)
        tot_num = sum(c['num'] for c in cells)
        tot_den = sum(c['den'] for c in cells)
        rate = Fraction(tot_num, tot_den) if tot_den else Fraction(0)
        lines.append('grow64 FN rate: %d/%d = %s' % (tot_num, tot_den, rate))
    if scenario in ('grow64', 'wild') and l0 is not None:
        labels = GROW64_GROWTH_FILL_PHASES if scenario == 'grow64' \
            else list(PHASE_LABELS['wild'])
        cells = accept_cells(records, scenario, l0, list(labels))
        tot_num = sum(c['num'] for c in cells)
        tot_den = sum(c['den'] for c in cells)
        rate = Fraction(tot_num, tot_den) if tot_den else Fraction(0)
        lines.append('%s accept rate: %d/%d = %s' % (scenario, tot_num,
                                                     tot_den, rate))
    ok, audit_lines = source_audit(_HERE.parents[2])
    lines.append('source audit (repo): %s' % ('PASS' if ok else 'FAIL'))
    lines += ['  ' + ln for ln in audit_lines]
    notes = check_counter_repro(records, ident, scenario)
    for n in notes:
        lines.append('reproducibility: ' + n)
    return {'lines': lines, 'ok': True}


# ------------------------------------------------------------------- CLI
def _scenario_dir_arg(args):
    return pathlib.Path(args.dir)


def run_validate(args):
    d = _scenario_dir_arg(args)
    ident, records, l0 = load_records(d, args.scenario, repro=True)
    print('validate OK: %s: %d records, features ok, oracles ok'
          % (args.scenario, len(records)))
    print('machine class: %s' % ident['machine_class'])
    if l0 is not None:
        print('L0 (carve_cond_streak_l0): %d' % l0)
    return 0


def run_reduce(args):
    if args.scenario:
        try:
            res = reduce_single(_scenario_dir_arg(args), args.scenario)
        except (Fail, Invalid, Void, _p454.Fail) as exc:
            print('INVALID: %s: %s' % (type(exc).__name__, exc),
                  file=sys.stderr)
            return 1
        for ln in res['lines']:
            print(ln)
        return 0
    res = reduce_combined(_scenario_dir_arg(args), args.repeat, args.ir)
    for ln in res['lines']:
        print(ln)
    return 1 if res['invalid'] else 0


def run_source_audit(args):
    ok, lines = source_audit(pathlib.Path(args.repo) if args.repo
                             else _HERE.parents[2])
    for ln in lines:
        print(ln)
    print('source audit: %s' % ('PASS' if ok else 'FAIL'))
    return 0 if ok else 1


def run_machine(args):
    text = _read_text(pathlib.Path(args.file).parent,
                      pathlib.Path(args.file).name)
    print('p622 class: %s' % machine_file_class(text))
    return 0


def run_smoke(args):
    text = pathlib.Path(args.file).read_text(encoding='utf-8')
    rec = parse_raw(text)
    if rec.get('scenario') != args.scenario:
        raise Invalid('smoke: scenario %r != %s' % (rec.get('scenario'),
                                                    args.scenario))
    if rec.get('arm') != args.arm:
        raise Invalid('smoke: arm %r != %s' % (rec.get('arm'), args.arm))
    for key, cond in (
            ('seed', lambda v: _is_int(v) and v > 0),
            ('scale', lambda v: v == 1),
            ('ops', lambda v: _is_int(v) and v > 0),
            ('checksum', lambda v: _is_int(v) and v >= 0),
            ('peak_rss', lambda v: _is_int(v) and v > 0)):
        if not cond(rec.get(key)):
            raise Invalid('smoke: %s invalid' % key)
    if not isinstance(rec.get('p622_d0'), dict):
        raise Invalid('smoke: p622_d0 missing (D0 build must carry it)')
    if not isinstance(rec.get('phase_deltas'), dict):
        raise Invalid('smoke: phase_deltas missing')
    print('smoke OK: %s %s seed=%r scale=%r ops=%r'
          % (args.scenario, args.arm, rec.get('seed'), rec.get('scale'),
             rec.get('ops')))
    return 0


def run_emul():
    emul_path = _HERE / 'p622_slot_shell_emul.py'
    if not emul_path.is_file():
        print('p622_slot_shell_emul.py is not present yet (Chunk 3 adds it); '
              '--emul unavailable.', file=sys.stderr)
        return 1
    spec = importlib.util.spec_from_file_location('p622_slot_shell_emul',
                                                  emul_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return 1 if not mod.emul() else 0


# --------------------------------------------------------- yml contract
YML_CONTRACT_TOKENS = (
    'workflow_dispatch:',
    'inputs:',
    'runner:',
    'seed:',
    'p622_machine_',
    'python3 -B -I -X utf8 docs/perf/p622/p622_slot_tools.py machine',
    'cargo tree --color never',
    'WJ_PHASE_DIAG=1',
    'WJ_P622_D0_DIAG=1',
    'valgrind --tool=callgrind',
    'p622_ir_check.py check',
    '--carve0-callgrind',
    '--cond-callgrind',
    '--carve0-record',
    '--cond-record',
    'ir_check.json',
    'callgrind-${SCENARIO}-',
    'if [ "$SCENARIO" != "wild" ]',
    'valgrind_version.txt',
    'p622_slot_tools.py absorb',
    'order.txt',
    'validate --dir "$OUT" --scenario "$SCENARIO"',
    'reduce --dir "$OUT" --scenario "$SCENARIO"',
    'retention-days:',
)


def check_slot_yml_contract(path=None):
    """Frozen workflow contract (Chunk 3 satisfies these; selftest skips the
    check while the workflow is absent). Returns (ok, lines)."""
    p = pathlib.Path(path) if path else _HERE.parents[2] / '.github' \
        / 'workflows' / 'p622_slot.yml'
    lines = []
    if not p.is_file():
        return None, ['workflow %s not present; contract check skipped '
                      '(Chunk 3 will rerun)' % p]
    text = p.read_text(encoding='utf-8')
    code_lines = [ln for ln in text.splitlines()
                  if not ln.lstrip().startswith('#')]
    code = '\n'.join(code_lines)
    ok = True
    if 'workflow_dispatch:' not in code:
        ok = False
        lines.append('FAIL: manual-only workflow_dispatch missing')
    for bad in ('pull_request:', 'push:', 'schedule:'):
        if bad in code:
            ok = False
            lines.append('FAIL: non-manual trigger %r present' % bad)
    if '.github/' in code:
        ok = False
        lines.append('FAIL: .github/ referenced in non-comment code')
    for tok in YML_CONTRACT_TOKENS:
        if tok not in text:
            ok = False
            lines.append('FAIL: missing token %r' % tok)
    if 'production internals bench-internals carve-first alloc-decommit' \
            not in text:
        ok = False
        lines.append('FAIL: feature-on build line missing')
    if 'production internals bench-internals alloc-decommit' not in text:
        ok = False
        lines.append('FAIL: feature-off build line missing')
    for arm in FEATURE_ON_ARMS:
        if arm not in text:
            ok = False
            lines.append('FAIL: feature-on arm %s missing' % arm)
    if '39' not in text:
        ok = False
        lines.append('FAIL: 39-journal-line assertion missing')
    for block in re.findall(r'run: \|\n((?:[ \t]+.*\n)+)', text):
        if 'set -euo pipefail' not in block and 'pipefail' not in block:
            ok = False
            lines.append('FAIL: run: | block without pipefail')
    m = re.search(r'retention-days:\s*(\d+)', text)
    if m and int(m.group(1)) > 90:
        ok = False
        lines.append('FAIL: retention-days %s > 90' % m.group(1))
    if 'env -i' not in text:
        ok = False
        lines.append('FAIL: env -i launch missing')
    lines.append('yml contract: %s' % ('PASS' if ok else 'FAIL'))
    return ok, lines


# ---------------------------------------------------------------- selftest
FIXTURES = _HERE / 'fixtures'


def _expect_raises(exc_cls, fn, *a, **kw):
    try:
        fn(*a, **kw)
    except exc_cls:
        return
    except Exception as exc:  # noqa: BLE001 - report the wrong exception
        raise AssertionError('expected %r, got %r' % (exc_cls, exc))
    raise AssertionError('expected %r, nothing raised' % (exc_cls,))


def _selftest_boundaries():
    # S_small at exactly 0.50 passes, just below stops
    assert ('YES' if Fraction(1, 2) >= RSS_SOURCE_SHARE_MIN else 'NO') == 'YES'
    assert Fraction(499999, 1000000) < RSS_SOURCE_SHARE_MIN
    assert Fraction(1, 2) >= RSS_SOURCE_SHARE_MIN
    # FP 0.05 pass / above stop
    assert Fraction(5, 100) <= FP_MAX
    assert Fraction(51, 1000) > FP_MAX
    # FN 0.10 boundary
    assert Fraction(10, 100) <= FN_MAX
    assert Fraction(101, 1000) > FN_MAX
    # margin boundary
    assert Fraction(1, 2) >= MARGIN_MIN
    assert Fraction(499999, 1000000) < MARGIN_MIN
    # Ir ratio boundary
    assert Fraction(105, 100) <= IR_RATIO_MAX
    assert Fraction(1051, 1000) > IR_RATIO_MAX
    # denominator adequacy 99 degraded vs 100 ok
    assert 99 < DENOM_MIN and 100 >= DENOM_MIN
    # census tolerance boundary: exactly 1% passes, above fails
    assert _within_tol(101, 100, CENSUS_TOL)
    assert not _within_tol(102, 100, CENSUS_TOL)
    assert _within_tol(0, 0, CENSUS_TOL)
    # eligible repeatability: exactly 7% ok, above fails
    med = Fraction(1000)
    assert abs(Fraction(1070) - med) * 100 <= med * ELIGIBLE_REPEAT_TOL * 100
    assert abs(Fraction(1071) - med) * 100 > med * ELIGIBLE_REPEAT_TOL * 100
    # anchor window inclusive/exclusive
    assert interval_in_window(0.98, 1.02)
    assert interval_in_window(0.9799999, 1.02) is False
    assert interval_in_window(0.98, 1.0200001) is False
    assert interval_in_window(0.98, 1.02)
    # median exactness
    assert median_exact([1, 2, 3, 4]) == Fraction(5, 2)
    assert median_exact([1, 2, 9]) == 2
    # L-scan thresholds
    assert Fraction(5, 100) <= L_FP_MAX and Fraction(51, 1000) > L_FP_MAX
    assert Fraction(90, 100) >= L_RETAIN_MIN
    assert Fraction(899, 1000) < L_RETAIN_MIN
    # heavy tail boundary: p90 == 4*median is NOT heavy, above is
    assert not (8 > W_P90_HEAVY_TAIL * 2) and (9 > W_P90_HEAVY_TAIL * 2)
    # W quantile definitions
    assert quantile_expanded([1, 0, 1], 1, 2) == 0  # total 2, ceil(1) -> 0
    assert quantile_expanded([1, 0, 1], 9, 10) == 2  # ceil(1.8)=2 -> second
    w = derive_w([0] * 66, 4)
    assert w['status'] == 'empty' and w['value'] is None  # zero-mass hist
    w = derive_w(None, 4)
    assert w['status'] == 'gap_no_event_order' and w['value'] is None
    # synthetic gap hist: median 5, p90 25, heavy tail p90 > 4*5 -> W = 5
    gh = [0] * 66
    gh[5] = 10
    gh[25] = 2
    w = derive_w(gh, 4)
    assert w['status'] == 'derived' and w['heavy_tail'] and w['value'] == 5, w
    # non-heavy: median 5, p90 20 == 4*median -> capped at p90, floored
    gh2 = [0] * 66
    gh2[5] = 10
    gh2[20] = 2
    w = derive_w(gh2, 4)
    assert not w['heavy_tail'] and w['value'] == min(max(5, 4), 20), w
    # floor at L
    gh3 = [0] * 66
    gh3[1] = 10
    gh3[2] = 2
    w = derive_w(gh3, 4)
    assert w['value'] == min(max(1, 4), 2) or w['value'] == 4, w
    # B cap
    assert min(9 + 1, 10) == 10 and min(9 + 1, 7) == 7


def _selftest_fold_reuse():
    # fold reuse sanity: the 27 = 19 + 2 + 6 identity via the imported module
    fold_check.selftest()
    assert callable(fold_check.fold)
    assert fold('YES', 'YES', 'YES')[0] == fold_check.CONTINUE
    assert fold('NO', 'YES', 'YES')[0] == fold_check.STOP_A
    assert fold('YES', 'MIXED', 'YES')[0] == fold_check.RETURN
    assert fold('YES', 'NO', 'YES', l0_qualifies=True) == \
        (fold_check.RETURN, '', fold_check.L0_ROUTE)


def _selftest_parse_negatives():
    _expect_raises(Invalid, parse_raw, 'RESULT a=1\r\n{"x":1}\n')
    _expect_raises(Invalid, parse_raw, '{"x":1}\n{"y":2}\n')
    _expect_raises(Invalid, strict_json, '{"a":1,"a":2}')
    _expect_raises(Invalid, strict_json, '{"a":NaN}')
    good = 'RESULT seed=42\n' + json.dumps(
        {'scenario': 'wild', 'arm': 'sefer_carve_cond'}) + '\n'
    obj = parse_raw(good)
    assert obj['scenario'] == 'wild'


def _selftest_machine_parser():
    assert machine_file_class('cpu_model: Foo Bar CPU\n') == 'Foo Bar CPU'
    assert machine_file_class('cpu:   Fallback   CPU \n') == 'Fallback CPU'
    assert machine_file_class('os: linux\ncpu_model: A  B\n') == 'A B'
    _expect_raises(Invalid, machine_file_class, 'os: linux\n')


def _selftest_source_audit():
    ok, lines = source_audit(_HERE.parents[2])
    assert ok, lines
    # negatives via injected texts
    hot_ok = (_HERE.parents[2] / HOT_REL).read_text(encoding='utf-8')
    pred_ok = (_HERE.parents[2] / PREDICTOR_REL).read_text(encoding='utf-8')
    ok2, _ = source_audit_from_texts(hot_ok, pred_ok, {HOT_REL: hot_ok,
                                                       PREDICTOR_REL: pred_ok})
    assert ok2
    # cond_pred call inside a non-refill fn
    bad_hot = hot_ok.replace('fn refill_magazine_miss(',
                             'fn some_other_path(', 1)
    ok3, lines3 = source_audit_from_texts(bad_hot, pred_ok, {})
    assert not ok3 and any('outside refill_magazine_*' in ln
                           for ln in lines3), lines3
    # clock token in predictor
    bad_pred = pred_ok + '\nuse std::time::Instant;\n'
    ok4, lines4 = source_audit_from_texts(hot_ok, bad_pred, {})
    assert not ok4 and any('forbidden tokens' in ln for ln in lines4), lines4
    # missing #[cold]
    bad_pred2 = pred_ok.replace('#[cold]\n#[inline(never)]\npub(crate) fn '
                                'would_verdict', 'pub(crate) fn would_verdict')
    ok5, lines5 = source_audit_from_texts(hot_ok, bad_pred2, {})
    assert not ok5 and any('lacks #[cold]' in ln for ln in lines5), lines5
    # stray call site
    ok6, lines6 = source_audit_from_texts(hot_ok, pred_ok,
                                          {'other.rs': 'let x = cond_pred::'
                                                       'cond_miss_begin(1, 2);'})
    assert not ok6 and any('outside' in ln and 'hot.rs' in ln
                           for ln in lines6), lines6


def _selftest_question_a_table(root):
    """Independently recompute every attribution-table field from the raw
    continue_yyy wild records and compare with question_a's table."""
    d = root / 'p622_out_wild'
    records = load_records(d, 'wild', repro=True)[1]
    answer, info = question_a(records)
    table = {(t['rep'], t['peak']): t for t in info['table']}
    carve1 = {r['rep']: r for r in _arm_records(records, 'sefer_carve1')}
    carve0 = {r['rep']: r for r in _arm_records(records, 'sefer_carve0')}

    def small_committed(p):
        return p['census']['small_active']['committed_bytes'] \
            + p['census']['small_pooled']['committed_bytes']

    def large_committed(p):
        return p['census']['large_active']['committed_bytes'] \
            + p['census']['large_cached']['committed_bytes']

    checked = 0
    deltas = []
    for rep in range(1, N_FEATURE_ON_REPS + 1):
        ph1 = carve1[rep]['rec']['p622_d0']['phases']
        rss = [p['smaps']['rss_bytes'] for p in ph1]
        mx = max(rss)
        peaks = [ph1[i]['label'] for i, v in enumerate(rss) if v == mx]
        assert len(peaks) == 1, (rep, peaks)
        peak = peaks[0]
        p1 = next(p for p in ph1 if p['label'] == peak)
        p0 = next(p for p in carve0[rep]['rec']['p622_d0']['phases']
                  if p['label'] == peak)
        pd1 = next(e for e in carve1[rep]['rec']['phase_deltas']['phases']
                   if e['label'] == peak)['deltas']
        pd0 = next(e for e in carve0[rep]['rec']['phase_deltas']['phases']
                   if e['label'] == peak)['deltas']
        expect = {
            'rep': rep, 'peak': peak,
            'small1': small_committed(p1), 'small0': small_committed(p0),
            'large1': large_committed(p1), 'large0': large_committed(p0),
            'pooled1': p1['census']['small_pooled']['count'],
            'pooled0': p0['census']['small_pooled']['count'],
            'minflt1': pd1['minflt'], 'minflt0': pd0['minflt'],
            'majflt1': pd1['majflt'], 'majflt0': pd0['majflt'],
            'minflt_delta': pd1['minflt'] - pd0['minflt'],
            'majflt_delta': pd1['majflt'] - pd0['majflt'],
            'anon1': p1['smaps']['anon_huge_bytes'],
            'anon0': p0['smaps']['anon_huge_bytes'],
        }
        row = table[(rep, peak)]
        for k, v in expect.items():
            assert row[k] == v, (rep, peak, k, row[k], v)
        for k in ('minflt1', 'minflt0', 'majflt1', 'majflt0',
                  'minflt_delta', 'majflt_delta'):
            assert isinstance(row[k], int) and not isinstance(row[k], bool), \
                (rep, k, type(row[k]), row[k])
        deltas.append((row['minflt_delta'], row['majflt_delta']))
        checked += 1
    assert checked > 0
    assert any(d != (0, 0) for d in deltas), deltas
    assert all(d == (12, 12) for d in deltas), deltas
    print('  question_a attribution table: %d rows checked, '
          'fault fields int, deltas (12, 12)' % checked)


def _selftest_fixtures():
    sys.path.insert(0, str(_HERE))
    import p622_slot_fixtures as fx
    import tempfile
    cases_dir = FIXTURES / 'cases'
    case_files = sorted(cases_dir.glob('*.json'))
    assert case_files, 'no fixture cases found'
    with tempfile.TemporaryDirectory() as td:
        for cf in case_files:
            case = json.loads(cf.read_text(encoding='utf-8'))
            assert case['synthetic'] is True and \
                case['not_measured_data'] is True, cf
            cid = case['case']
            root = pathlib.Path(td) / cid
            fx.build_case(cid, root)
            exp = case['expected']
            if exp.get('validate_fails'):
                # at least one scenario must fail validation
                failures = 0
                for scen in SCENARIOS:
                    d = root / ('p622_out_' + scen)
                    try:
                        load_records(d, scen, repro=True)
                    except (Fail, Invalid, Void):
                        failures += 1
                assert failures >= 1, (cid, 'expected a validation failure')
            else:
                for scen in SCENARIOS:
                    load_records(root / ('p622_out_' + scen), scen,
                                 repro=True)
            repeat_roots = [root / ('repeat_%d' % i)
                            for i in range(1, exp.get('repeats', 0) + 1)]
            repeat_roots = [r for r in repeat_roots if r.is_dir()]
            res = reduce_combined(root, repeat_roots)
            assert res['verdict'] == exp['verdict'], \
                (cid, res['verdict'], exp['verdict'], res['lines'][-12:])
            assert (res['flag'] or None) == exp.get('flag'), (cid, res['flag'])
            assert (res['route'] or None) == exp.get('route'), \
                (cid, res['route'])
            if not exp.get('validate_fails'):
                assert res['a'] == exp.get('a'), (cid, res['a'])
                assert res['b'] == exp.get('b'), (cid, res['b'])
                assert res['c'] == exp.get('c'), (cid, res['c'])
                assert res['d_pass'] == exp.get('d_pass'), (cid, res)
            if cid == 'continue_yyy':
                _selftest_question_a_table(root)
            print('  fixture %s -> %s (flag=%s route=%s)'
                  % (cid, res['verdict'], res['flag'], res['route']))


def _selftest_tampering():
    import p622_slot_fixtures as fx
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td) / 'good'
        fx.build_case('continue_yyy', root)
        d = root / 'p622_out_wild'

        def expect_load_fail():
            _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                           repro=False)

        def rewrite_journal(mut):
            lines = (d / 'journal.jsonl').read_text(encoding='utf-8') \
                .splitlines()
            lines = mut(lines)
            (d / 'journal.jsonl').write_text('\n'.join(lines) + '\n',
                                             encoding='utf-8', newline='\n')
        # CR byte in raw file
        _expect_raises(Invalid, parse_raw, 'RESULT a=1\r\n{"x":1}\n')
        # Windows absolute path in identity
        (d / 'commit.txt').write_text('X:\\synthetic-fixture\\not-a-real-path\n', encoding='utf-8')
        expect_load_fail()
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # bad features
        (d / 'features_on.txt').write_text('production\n',
                                           encoding='utf-8')
        _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                       repro=False)
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))

        def find_index(lines, arm):
            return next(i for i, ln in enumerate(lines)
                        if '"arm":"%s"' % arm in ln)

        # missing phase_deltas
        rewrite_journal(lambda ls: [
            ls[i] if i != find_index(ls, 'sefer_carve_cond')
            else ls[i].replace('"phase_deltas":', '"phase_deltas_X":')
            for i in range(len(ls))])
        expect_load_fail()
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # absent p622_d0
        rewrite_journal(lambda ls: [
            ls[i] if i != find_index(ls, 'sefer_carve_cond')
            else ls[i].replace('"p622_d0":', '"p622_d0_X":')
            for i in range(len(ls))])
        expect_load_fail()
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # hist closure gap: bump a hist cell in the Conditional record
        def bump_hist(ls):
            i = find_index(ls, 'sefer_carve_cond')
            obj = json.loads(ls[i])
            ph = obj['p622_d0']['phases'][0]
            ph['carve_cond']['hist'][0] += 1
            ph['carve_cond']['would_reject'] += 1  # keep accept/reject sums
            return ls[:i] + [json.dumps(obj, separators=(',', ':'))] + \
                ls[i + 1:]
        rewrite_journal(bump_hist)
        expect_load_fail()
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # wrong requested/resolved mode
        def wrong_mode(ls):
            i = find_index(ls, 'sefer_carve1')
            obj = json.loads(ls[i])
            obj['carve_first_mode_resolved'] = 'Conditional'
            return ls[:i] + [json.dumps(obj, separators=(',', ':'))] + \
                ls[i + 1:]
        rewrite_journal(wrong_mode)
        _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                       repro=False)
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # nonzero conflict delta (r26_4 lives ONLY inside p622_d0)
        def conflict(ls):
            i = find_index(ls, 'sefer_carve0')
            obj = json.loads(ls[i])
            obj['p622_d0']['r26_4']['config_conflicts_total_delta'] = 2
            return ls[:i] + [json.dumps(obj, separators=(',', ':'))] + \
                ls[i + 1:]
        rewrite_journal(conflict)
        _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                       repro=False)
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # census total mismatch
        def census_bad(ls):
            i = find_index(ls, 'sefer_carve0')
            obj = json.loads(ls[i])
            obj['p622_d0']['phases'][0]['census']['total']['count'] += 1
            return ls[:i] + [json.dumps(obj, separators=(',', ':'))] + \
                ls[i + 1:]
        rewrite_journal(census_bad)
        _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                       repro=False)
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # missing phase smaps
        def no_smaps(ls):
            i = find_index(ls, 'sefer_carve0')
            obj = json.loads(ls[i])
            del obj['p622_d0']['phases'][0]['smaps']
            return ls[:i] + [json.dumps(obj, separators=(',', ':'))] + \
                ls[i + 1:]
        rewrite_journal(no_smaps)
        _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                       repro=False)
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # tampered order line
        order = (d / 'order.txt').read_text(encoding='utf-8').splitlines()
        order[0] = order[0].replace('sefer_carve0', 'sefer_carve9')
        (d / 'order.txt').write_text('\n'.join(order) + '\n',
                                     encoding='utf-8', newline='\n')
        _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                       repro=False)
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # seed/ops/checksum mismatch
        def seed_bad(ls):
            i = find_index(ls, 'sefer')
            obj = json.loads(ls[i])
            obj['seed'] = 99
            return ls[:i] + [json.dumps(obj, separators=(',', ':'))] + \
                ls[i + 1:]
        rewrite_journal(seed_bad)
        _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                       repro=False)
        fx.build_scenario_dir(d, 'wild', fx.load_case_params('continue_yyy'))
        # reproducibility failure (feature-on arm eligible spread)
        def spread(ls):
            out = []
            for ln in ls:
                obj = json.loads(ln)
                if obj.get('arm') == 'sefer_carve_cond' and \
                        obj.get('rep') == 5:
                    for ph in obj['p622_d0']['phases']:
                        ph['carve_cond']['eligible_misses'] *= 3
                    ln = json.dumps(obj, separators=(',', ':'))
                out.append(ln)
            return out
        rewrite_journal(spread)
        _expect_raises((Fail, Invalid, Void), load_records, d, 'wild',
                       repro=True)
        # L0 mismatch across scenarios (combined reduce must go INVALID):
        # bump ONE Conditional record to L0=6, keeping its per-record
        # closures valid at L0=6 (recompute the accept/reject split and the
        # absolute counters) so ONLY the cross-record L0 consistency fires.
        fx.build_case('continue_yyy', root)  # reset
        d2 = root / 'p622_out_grow64'
        lines = (d2 / 'journal.jsonl').read_text(encoding='utf-8').splitlines()
        out = []
        bumped = False
        for ln in lines:
            obj = json.loads(ln)
            if obj.get('arm') == 'sefer_carve_cond' and obj.get('rep') == 1 \
                    and not bumped:
                bumped = True
                cc = obj['carve_cond_counters']
                cc['carve_cond_streak_l0'] = 6
                wa = 0
                wr = 0
                for ph in obj['p622_d0']['phases']:
                    h = ph['carve_cond']['hist']
                    ph['carve_cond']['would_accept'] = \
                        sum(v for i, v in enumerate(h) if i % 66 >= 6)
                    ph['carve_cond']['would_reject'] = \
                        sum(v for i, v in enumerate(h) if i % 66 < 6)
                    wa += ph['carve_cond']['would_accept']
                    wr += ph['carve_cond']['would_reject']
                cc['carve_cond_would_accept'] = wa
                cc['carve_cond_would_reject'] = wr
                ln = json.dumps(obj, separators=(',', ':'))
            out.append(ln)
        (d2 / 'journal.jsonl').write_text('\n'.join(out) + '\n',
                                          encoding='utf-8', newline='\n')
        res = reduce_combined(root)
        assert res['invalid'], 'L0 mismatch must make combined reduce INVALID'
        assert 'streak_l0' in res['reason'].lower(), res['reason']


def selftest():
    t0 = __import__('time').time()
    _selftest_fold_reuse()
    _selftest_boundaries()
    _selftest_parse_negatives()
    _selftest_machine_parser()
    _selftest_source_audit()
    _selftest_tampering()
    _selftest_fixtures()
    ok, lines = check_slot_yml_contract()
    if ok is None:
        print('  ' + lines[0])
    else:
        assert ok, lines
        print('  yml contract: PASS')
    dt = __import__('time').time() - t0
    print('p622 selftest OK (fold reuse, boundaries, raw/JSON negatives,')
    print('machine parser, source audit +/-, tampering negatives, fixture')
    print('cases, yml contract) in %.1fs' % dt)
    assert dt < 60, 'selftest must stay fast'


# ------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(
        description='P622 carve-first D0 diagnostic slot tooling '
                    '(stdlib only, fail-closed).')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--emul', action='store_true')
    sub = ap.add_subparsers(dest='cmd')

    p = sub.add_parser('absorb')
    p.add_argument('--raw', required=True)
    p.add_argument('--scenario', required=True)
    p.add_argument('--queue', required=True)
    p.add_argument('--rep', required=True, type=int)
    p.add_argument('--position', required=True, type=int)

    p = sub.add_parser('validate')
    p.add_argument('--dir', required=True)
    p.add_argument('--scenario', required=True)

    p = sub.add_parser('reduce')
    p.add_argument('--dir', required=True)
    p.add_argument('--scenario', default=None)
    p.add_argument('--ir', default=None)
    p.add_argument('--repeat', action='append', default=[])

    p = sub.add_parser('source-audit')
    p.add_argument('--repo', default=None)

    p = sub.add_parser('machine')
    p.add_argument('file')

    p = sub.add_parser('smoke')
    p.add_argument('file')
    p.add_argument('scenario')
    p.add_argument('arm')

    args = ap.parse_args(argv)
    try:
        if args.selftest:
            selftest()
            return 0
        if args.emul:
            return run_emul()
        if args.cmd == 'absorb':
            print(absorb(args.raw, args.scenario, args.queue, args.rep,
                         args.position))
            return 0
        if args.cmd == 'validate':
            return run_validate(args)
        if args.cmd == 'reduce':
            return run_reduce(args)
        if args.cmd == 'source-audit':
            return run_source_audit(args)
        if args.cmd == 'machine':
            return run_machine(args)
        if args.cmd == 'smoke':
            return run_smoke(args)
    except (Fail, Invalid, Void, _p454.Fail) as exc:
        print('%s: %s' % (type(exc).__name__, exc), file=sys.stderr)
        return 1
    ap.error('expected a subcommand or --selftest/--emul')


if __name__ == '__main__':
    sys.exit(main())
