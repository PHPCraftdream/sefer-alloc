#!/usr/bin/env python3
"""P622 SYNTHETIC fixture generator (task #555, chunk 2).

ALL DATA PRODUCED BY THIS MODULE IS SYNTHETIC - NOT MEASURED DATA. It
materializes complete, oracle-valid (or intentionally oracle-breaking) six-
scenario slot trees under a caller-supplied directory for `p622_slot_tools.py
--selftest` and the later shell emulator (chunk 3). It is deterministic (no
randomness) and never touches the repository results.

See fixtures/README.md and fixtures/cases/*.json (each tagged
"synthetic": true / "not_measured_data": true).

API (used by the selftest and later by the shell emulator):
  load_case_params(case_id)      -> the case JSON's params dict
  build_case(case_id, out_root)  -> materializes out_root with six
                                    p622_out_<scenario> dirs + ir.json
                                    (and repeat_<n> roots when the case
                                    asks for anchor repeats)
  build_scenario_dir(dir, scenario, cfg)  -> one complete scenario job dir
                                    (identity files + order.txt + journal)
  synthetic_record(scenario, arm, rep, queue, position, cfg) -> one record
  build_stub_response(scenario, arm, seed) -> a raw RESULT-preamble judge
                                    response for a valid baseline record
                                    (used by the emulator's absorb path)

Shapes (per rep, Conditional arm; Off/Unconditional arms share the eligible
denominator with a zero histogram per R30-8):
  default grow64 growth-fill: ALL_CARVE col0=19, cols 4..12 = 17 each
    (f_ii passes ONLY at L=1), REUSE cols 0..3 = 6 each -> eligible 196,
    FN = 19/196 <= 0.10, accept = 153/196.
  default wild/phase: REUSE cols 0..3 (57) + UNCLASSIFIED col1 (3) ->
    eligible 60 per phase, FP = 0, accept = 0.
  variants per case (fp_high, fn_high, margin_low, cap, l_not_found,
  l0_suspect, low_den) - see the shape table below and fixtures/README.md.
"""

import json
import pathlib
import sys

_HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(_HERE))

import p622_slot_tools as t  # noqa: E402

CASES_DIR = _HERE / 'fixtures' / 'cases'

HIST_ROWS, HIST_COLS = t.HIST_ROWS, t.HIST_COLS
L0 = 4  # fixture constant (never hardcoded in the analysis module)

MB = 1 << 20
SEED = 42
OPS = 1000000
CHECKSUM = 12345
FEATURE_ON_ARMS = t.FEATURE_ON_ARMS
ANCHOR_ARMS = t.ANCHOR_ARMS

DETERMINISTIC = {f: 81604378 + i * 101 for i, f in
                 enumerate(t.DETERMINISTIC_FIELDS)}


def _sparse(rows):
    hist = [0] * (HIST_ROWS * HIST_COLS)
    for (r, c), n in rows.items():
        hist[r * HIST_COLS + c] = n
    return hist


# ---- Conditional-arm histogram shapes: {(row, col): count} ----
# row 0 REUSE, row 1 ALL_CARVE, row 2 UNCLASSIFIED
S_GROW64_DEFAULT = {**{(0, c): 6 for c in range(4)},
                    (1, 0): 19,
                    **{(1, c): 17 for c in range(4, 13)}}
S_GROW64_FN_HIGH = {**{(0, c): 6 for c in range(4)},
                    (1, 0): 60,
                    **{(1, c): 17 for c in range(4, 13)}}
S_GROW64_MARGIN_LOW = {**{(0, c): 10 for c in (1, 2, 3)}, (0, 0): 140,
                       (1, 4): 20, (1, 5): 10}
S_GROW64_CAP = {**{(0, c): 6 for c in range(4)},
                (1, 0): 19,
                **{(1, c): 17 for c in range(4, 13)},
                (1, 65): 9}
S_GROW64_LNF = {**{(0, c): 6 for c in range(4)},
                (1, 0): 20,
                **{(1, c): 5 for c in range(4, 40)}}
S_GROW64_LOW_DEN = {(1, 4): 2, (1, 5): 2, (1, 6): 2, (1, 7): 2, (1, 8): 2}
S_GROW64_OTHER = {**{(0, c): 3 for c in range(4)}, (1, 4): 4, (1, 5): 4}
S_WILD_DEFAULT = {**{(0, c): n for c, n in
                     zip(range(4), (20, 15, 10, 12))}, (2, 1): 3}
S_WILD_FP_HIGH = {**{(0, c): n for c, n in
                     zip(range(5), (14, 11, 10, 9, 12))},
                  (1, 0): 3, (2, 1): 1}
S_WILD_L0SUSPECT = {**{(0, c): n for c, n in
                       zip(range(5), (20, 14, 8, 0, 12))}, (2, 1): 6}
S_WILD_LNF = {**{(0, c): n for c, n in zip(range(1, 4), (24, 22, 8))},
              (1, 0): 3, (2, 1): 3}
S_WILD_LOW_DEN = {(0, 0): 7, (0, 1): 3}
S_MISC = {**{(0, c): n for c, n in zip(range(4), (10, 10, 10, 6))},
          (1, 5): 4}
S_SMALL_WILD = {(0, 0): 15, (0, 1): 4, (1, 5): 1}  # final_free_all/window_end

GROW64_SHAPES = {'default': S_GROW64_DEFAULT, 'fn_high': S_GROW64_FN_HIGH,
                 'margin_low': S_GROW64_MARGIN_LOW, 'cap': S_GROW64_CAP,
                 'l_not_found': S_GROW64_LNF, 'low_den': S_GROW64_LOW_DEN}
WILD_SHAPES = {'default': S_WILD_DEFAULT, 'fp_high': S_WILD_FP_HIGH,
               'l0_suspect': S_WILD_L0SUSPECT, 'l_not_found': S_WILD_LNF,
               'low_den': S_WILD_LOW_DEN}

STREAK_RESETS = 5


def cond_shape(scenario, label, cfg):
    """Sparse hist shape + eligibility for the Conditional arm at one phase;
    the eligibility is shared with the Off/Unconditional arms (R30-8)."""
    deg = cfg.get('degraded_phase')
    if deg and deg['scenario'] == scenario and deg['label'] == label:
        rows = S_WILD_LOW_DEN if scenario == 'wild' else S_GROW64_LOW_DEN
        return rows, sum(rows.values())
    if scenario in ('wild', 'phase'):
        if label.startswith('mixed_ops'):
            rows = WILD_SHAPES[cfg.get('wild_shape', 'default')]
        else:
            rows = S_SMALL_WILD
    elif scenario == 'grow64':
        if label in t.GROW64_GROWTH_FILL_PHASES:
            rows = GROW64_SHAPES[cfg.get('grow64_shape', 'default')]
        elif scenario == 'grow64' and cfg.get('degraded_phase', {}) and \
                deg and deg['scenario'] == 'grow64' and deg['label'] == label:
            rows = S_GROW64_LOW_DEN
        else:
            rows = S_GROW64_OTHER
    elif scenario == 'grow1k':
        rows = S_GROW64_DEFAULT if label == 'post_last_allocation' \
            else S_MISC
    else:
        rows = S_MISC
    return rows, sum(rows.values())


def hist_from_shape(rows, l0):
    hist = _sparse(rows)
    total = sum(hist)
    accept = t.hist_cols_ge(hist, l0)
    reject = t.hist_cols_lt(hist, l0)
    cc = {'eligible_misses': total,
          'all_carve_refills': t.hist_row_sum(hist, 1),
          'reuse_refills': t.hist_row_sum(hist, 0),
          'streak_resets': STREAK_RESETS,
          'would_accept': accept,
          'would_reject': reject,
          'hist_rows': HIST_ROWS, 'hist_cols': HIST_COLS,
          'hist': hist}
    return cc


def zero_cc():
    return {'eligible_misses': 0, 'all_carve_refills': 0, 'reuse_refills': 0,
            'streak_resets': 0, 'would_accept': 0, 'would_reject': 0,
            'hist_rows': HIST_ROWS, 'hist_cols': HIST_COLS,
            'hist': [0] * (HIST_ROWS * HIST_COLS)}


# ------------------------------------------------------------------ census
def mk_census(small_active, small_pooled, small_orphan=2,
              small_retained=1, large_active=(3, 40 * MB, 80 * MB),
              large_cached=(2, 20 * MB, 40 * MB), primordial=(4, 0, 0),
              unknown=0, recycled=0):
    """Build a census object satisfying both identity oracles. Args are
    (count, committed_bytes, reserved_bytes) tuples per account."""
    accts = {'primordial': primordial, 'small_pooled': small_pooled,
             'small_active': small_active,
             'small_empty_orphan': (small_orphan, 0, 0),
             'small_decommitted_retained': (small_retained, 0, 0),
             'large_active': large_active, 'large_cached': large_cached}
    for a in accts.values():
        assert len(a) == 3
    total = tuple(sum(accts[name][i] for name in accts) for i in range(3))
    hw = total[0] + unknown + recycled - large_cached[0]
    assert hw >= 0
    out = {name: {'count': accts[name][0], 'committed_bytes': accts[name][1],
                  'reserved_bytes': accts[name][2]} for name in accts}
    out['total'] = {'count': total[0], 'committed_bytes': total[1],
                    'reserved_bytes': total[2]}
    out['unknown_count'] = unknown
    out['table_high_water'] = hw
    out['table_recycled_null_slots'] = recycled
    return out


CENSUS_OFF = mk_census((30, 90 * MB, 180 * MB), (6, 12 * MB, 24 * MB))
CENSUS_ON_BASE = mk_census((10, 8 * MB, 16 * MB), (2, 0, 0))


def phase_census(scenario, arm, rep, label, cfg):
    if arm in t.ANCHOR_ARMS:
        return dict(CENSUS_OFF)
    if arm == 'sefer_carve0':
        return mk_census((30, 90 * MB, 180 * MB), (6, 12 * MB, 24 * MB))
    if arm == 'sefer_carve1':
        small = 92 * MB if cfg.get('ssmall') == 'low' else 130 * MB
        return mk_census((40, small, 220 * MB), (8, 16 * MB, 32 * MB))
    return mk_census((24, 60 * MB, 120 * MB), (4, 8 * MB, 16 * MB))


def phase_smaps(scenario, arm, rep, label, cfg):
    """Per-phase smaps rss/anon; the wild carve1 curve has a UNIQUE maximum
    (unless the case injects a tie -> question (a) MIXED)."""
    if scenario == 'wild':
        idx = int(label.split('_')[2]) // 100000 \
            if label.startswith('mixed_ops') else -1
        if arm == 'sefer_carve1':
            if idx >= 0:
                rss = (150 + idx * 4) * MB
                if cfg.get('tie_rep') == rep and idx in (7, 8):
                    rss = (150 + 8 * 4) * MB  # tied maximum at two phases
                return {'rss_bytes': rss, 'anon_huge_bytes': 32 * MB}
            return {'rss_bytes': 90 * MB, 'anon_huge_bytes': 16 * MB}
        if arm == 'sefer_carve0':
            if idx >= 0:
                return {'rss_bytes': (100 + idx * 2) * MB,
                        'anon_huge_bytes': 24 * MB}
            return {'rss_bytes': 60 * MB, 'anon_huge_bytes': 8 * MB}
    return {'rss_bytes': (60 + len(label)) * MB, 'anon_huge_bytes': 8 * MB}


def record_peak_rss(scenario, arm, cfg):
    if scenario == 'wild' and arm == 'sefer_carve1':
        return 200 * MB
    if scenario == 'wild' and arm == 'sefer_carve0':
        return 128 * MB
    return 100 * MB


# ------------------------------------------------------------------ records
# deterministic per-arm offset so arm-vs-arm fault deltas are non-zero
ARM_FAULT_OFFSET = {'sefer': 0, 'sefer_control': 0, 'sefer_carve0': 5,
                    'sefer_carve1': 17, 'sefer_carve_cond': 23}


def _phase_faults(scenario, arm, rep, label):
    base = 1000 + len(label)
    off = ARM_FAULT_OFFSET[arm]
    d = {'minflt': base + off + rep, 'majflt': off + rep,
         'utime_us': base + 7 * rep, 'stime_us': rep * 3}
    return d


def fault_entry(scenario, arm, rep, label, cfg):
    d = _phase_faults(scenario, arm, rep, label)
    return {'label': label, 'deltas': d,
            'start': {k: 0 for k in d}, 'end': dict(d), 'reason': None}


def absent_entry(label):
    return {'label': label, 'start': None, 'end': None, 'deltas': None,
            'reason': 'absent: fill/release windows are not instrumented in '
                      'this scenario (design section 2 phase capture)'}


def build_r26_4(feature_on):
    if feature_on:
        return {'config_conflicts_total_pre': 100,
                'config_conflicts_total_post': 100,
                'config_conflicts_total_delta': 0,
                'carve_first_config_conflicts_pre': 3,
                'carve_first_config_conflicts_post': 3,
                'carve_first_config_conflicts_delta': 0}
    return {'config_conflicts_total_pre': 100,
            'config_conflicts_total_post': 100,
            'config_conflicts_total_delta': 0,
            'carve_first_config_conflicts_pre': None,
            'carve_first_config_conflicts_post': None,
            'carve_first_config_conflicts_delta': None}


def synthetic_record(scenario, arm, rep, queue, position, cfg):
    """One full, oracle-valid record (or an intentionally broken one when
    cfg['break'] says so). Deterministic; no randomness."""
    feature_on = arm in FEATURE_ON_ARMS
    labels = list(t.PHASE_LABELS[scenario])
    absent = list(t.ABSENT_PHASES.get(scenario, ()))
    l0 = cfg.get('l0', L0)

    phases_d0 = []
    pd_phases = []
    # judge order (phase_diag.rs finish_json): absent fill/release entries
    # FIRST for wild/phase, then the measured phase entries in label order
    for lab in absent:
        pd_phases.append(absent_entry(lab))
    base_cc = zero_cc()
    abs_hist = [0] * (HIST_ROWS * HIST_COLS)
    absolutes = dict.fromkeys(t.BASE_ABS_MAP.values(), 0)
    spread = (cfg.get('break') == 'eligible_spread' and arm ==
              'sefer_carve_cond' and rep == 5)
    for lab in labels:
        smaps = phase_smaps(scenario, arm, rep, lab, cfg)
        census = phase_census(scenario, arm, rep, lab, cfg)
        if feature_on:
            rows, elig = cond_shape(scenario, lab, cfg)
            if arm == 'sefer_carve_cond':
                cc = hist_from_shape(rows, l0)
                if spread:
                    for k in ('eligible_misses', 'all_carve_refills',
                              'reuse_refills', 'streak_resets',
                              'would_accept', 'would_reject'):
                        cc[k] *= 3
                    cc['hist'] = [v * 3 for v in cc['hist']]
            else:
                cc = zero_cc()
                cc['eligible_misses'] = elig
            for k, ak in t.BASE_ABS_MAP.items():
                absolutes[ak] += cc[k]
            hist_add = cc['hist']
            for i in range(HIST_ROWS * HIST_COLS):
                abs_hist[i] += hist_add[i]
            phases_d0.append({'label': lab, 'carve_cond': cc,
                              'smaps': smaps, 'census': census})
        else:
            phases_d0.append({'label': lab, 'carve_cond': None,
                              'smaps': smaps, 'census': census})
        pd_phases.append(fault_entry(scenario, arm, rep, lab, cfg))

    rec = {
        'scenario': scenario, 'arm': arm, 'queue': queue, 'rep': rep,
        'position': position, 'seed': SEED, 'scale': 1, 'ops': OPS,
        'ns_per_op': _ns_per_op(arm, cfg), 'peak_rss':
            record_peak_rss(scenario, arm, cfg),
        'end_rss': record_peak_rss(scenario, arm, cfg) // 2,
        'checksum': CHECKSUM, 'smaps_errors': 0,
        'binary_mode': 'feature_on' if feature_on else 'feature_off',
        'carve_first_mode_requested': t.ARM_MODE[arm] if feature_on else None,
        'carve_first_mode_resolved': t.ARM_MODE[arm] if feature_on else None,
        'phase_deltas': {'scenario': scenario, 'phases': pd_phases},
        'p622_d0': {
            'scenario': scenario,
            'scope': t.P622_D0_SCOPE,
            'baseline': {
                'carve_cond': dict(base_cc) if feature_on else None,
                'smaps': {'rss_bytes': 40 * MB, 'anon_huge_bytes': 4 * MB},
                'census': dict(CENSUS_ON_BASE) if feature_on else None,
            },
            'phases': phases_d0,
            'r26_4': build_r26_4(feature_on),
            'carve_cond_available': feature_on,
            'census_available': True,
        },
    }
    if cfg.get('break') == 'drop_phase_deltas':
        if arm == 'sefer_carve0' and scenario == 'growmix' and rep == 1:
            del rec['phase_deltas']
    if cfg.get('break') == 'conflict_delta':
        if arm == 'sefer_carve0' and scenario == 'growmix' and rep == 1:
            rec['p622_d0']['r26_4']['config_conflicts_total_delta'] = 2
    if cfg.get('break') == 'closure':
        if arm == 'sefer_carve_cond' and scenario == 'growmix' and rep == 3:
            rec['p622_d0']['phases'][0]['carve_cond']['hist'][0] += 1
            rec['p622_d0']['phases'][0]['carve_cond']['would_reject'] += 1
    for k, v in DETERMINISTIC.items():
        rec[k] = v
    if feature_on:
        counters = {ak: absolutes[ak] for ak in t.BASE_ABS_MAP.values()}
        counters.update({
            'carve_cond_streak_l0': l0,
            'carve_cond_streak_hist': abs_hist,
            'carve_cond_streak_hist_rows': HIST_ROWS,
            'carve_cond_streak_hist_cols': HIST_COLS,
            'carve_cond_counter_scope': t.CARVE_COND_COUNTER_SCOPE,
        })
        rec['carve_cond_counters'] = counters
        if cfg.get('break') == 'closure' and arm == 'sefer_carve_cond' \
                and scenario == 'growmix' and rep == 3:
            # keep oracle 3 exact with the injected closure break
            counters['carve_cond_would_reject'] += 1
            counters['carve_cond_streak_hist'][0] += 1
    if arm == 'sefer_carve1':
        rec['carve_first_counters'] = {
            'carve_first_attempts': 5000, 'carve_first_issues': 800,
            'carve_first_blocks_before_first_discovery': 3000,
            'carve_first_rescue_fallbacks': 10, 'carve_first_rollbacks': 5,
            'carve_first_config_conflicts': 0,
            'carve_first_counter_scope':
                'process_wide_delta_window_timer_start_to_stop',
            'carve_first_instrumentation':
                'bench_internals_on_times_include_overhead'}
    return rec


def _ns_per_op(arm, cfg):
    if arm == 'sefer':
        return 100.0
    if arm == 'sefer_control':
        return 100.0 if cfg.get('anchor', 'in') == 'in' else 105.0
    return {'sefer_carve0': 110.0, 'sefer_carve1': 120.0,
            'sefer_carve_cond': 130.0}[arm]


# ------------------------------------------------------------ dir building
def build_scenario_dir(d, scenario, cfg):
    d = pathlib.Path(d)
    d.mkdir(parents=True, exist_ok=True)
    ident = {
        'machine.txt': 'os: linux\ncores: 4\ncpu_model: Synthetic Fixture '
                       'CPU @ 2.00GHz\nsynthetic_fixture: true\n',
        'features_on.txt': t.FEATURES_ON + '\n',
        'features_off.txt': t.FEATURES_OFF + '\n',
        'cargo-production-line.txt': 'production = ["sefer-alloc", '
                                     '"synthetic-fixture-not-data"]\n',
        'commit.txt': 'a' * 39 + '1' + '\n',
        'tree.txt': 'b' * 39 + '2' + '\n',
        'cargo-lock.sha256': 'c' * 63 + 'd' + '  Cargo.lock\n',
        'seed.txt': '%d\n' % SEED,
    }
    for name, text in ident.items():
        (d / name).write_text(text, encoding='utf-8', newline='\n')
    grid = t.order_lines()
    (d / 'order.txt').write_text(
        '\n'.join(t.order_line_text(x) for x in grid) + '\n',
        encoding='utf-8', newline='\n')
    journal = []
    for queue, rep, pos, arm in grid:
        rec = synthetic_record(scenario, arm, rep, queue, position=pos,
                               cfg=cfg)
        journal.append(json.dumps(rec, separators=(',', ':'),
                                  allow_nan=False))
    (d / 'journal.jsonl').write_text('\n'.join(journal) + '\n',
                                     encoding='utf-8', newline='\n')


def build_ir(cfg, scenario='wild'):
    if cfg.get('ir') == 'high':
        cond_cold = 110000
    else:
        cond_cold = 100000
    elig = _wild_eligible(cfg)
    return {'schema': 'p622-ir-check', 'synthetic': True,
            'scope': 'inclusive_cold_refill_path_ir_per_eligible_miss',
            'cold_path_entry': 'refill_magazine_miss',
            'required_symbols_carve0': ['refill_magazine_miss',
                                        'cond_miss_begin'],
            'required_symbols_cond': ['refill_magazine_miss',
                                      'cond_miss_begin',
                                      'note_would_verdict',
                                      'refill_magazine_slow_conditional_'
                                      'observe'],
            'predictor_scope': 'self_ir_of_carve_cond_predictor_cold_'
                               'symbols_descriptive_only',
            'scenario': scenario, 'seed': SEED, 'scale': 1, 'ops': OPS,
            'checksum': CHECKSUM,
            'carve0_path_symbol': 'sefer_registry::registry::heap_core::'
                                  'alloc::hot::refill_magazine_miss',
            'cond_path_symbol': 'sefer_registry::registry::heap_core::'
                                'alloc::hot::refill_magazine_miss',
            'carve0_cold_ir': 100000, 'carve0_eligible_misses': elig,
            'cond_cold_ir': cond_cold, 'cond_eligible_misses': elig,
            'threshold': 1.05,
            'pass': cond_cold * elig <= 100000 * elig,
            'predictor_self_ir_carve0': 12,
            'predictor_self_ir_cond': 9012,
            'predictor_self_ir_per_eligible_miss_carve0':
                float(12) / elig if elig else 0.0,
            'predictor_self_ir_per_eligible_miss_cond':
                float(9012) / elig if elig else 0.0}


def _wild_eligible(cfg):
    total = 0
    for lab in t.PHASE_LABELS['wild']:
        _, elig = cond_shape('wild', lab, cfg)
        total += elig
    return total


def build_case(case_id, out_root):
    """Materialize a complete synthetic slot root: six p622_out_<scenario>
    dirs + ir.json (+ repeat_<n> roots for anchor-repeat cases)."""
    cfg = load_case_params(case_id)
    out_root = pathlib.Path(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    for scenario in t.SCENARIOS:
        build_scenario_dir(out_root / ('p622_out_' + scenario), scenario, cfg)
    (out_root / 'ir.json').write_text(
        json.dumps(build_ir(cfg), indent=1, sort_keys=True) + '\n',
        encoding='utf-8', newline='\n')
    for i in range(1, int(cfg.get('repeats', 0)) + 1):
        rr = out_root / ('repeat_%d' % i)
        for scenario in t.SCENARIOS:
            build_scenario_dir(rr / ('p622_out_' + scenario), scenario, cfg)
    return out_root


def load_case_params(case_id):
    path = CASES_DIR / (case_id + '.json')
    case = json.loads(path.read_text(encoding='utf-8'))
    assert case['synthetic'] is True and case['not_measured_data'] is True, \
        path
    return dict(case.get('params', {}))


def build_stub_response(scenario, arm, seed=SEED):
    """A valid baseline raw judge response (RESULT preamble + one JSON line)
    for the emulator's absorb path - a SMOKE-level record, not a full
    validated D0 record (the smoke oracle only checks scenario/arm/seed/
    scale/ops/checksum/peak_rss/p622_d0/phase_deltas presence)."""
    rec = {'scenario': scenario, 'arm': arm, 'seed': seed, 'scale': 1,
           'ops': OPS, 'checksum': CHECKSUM, 'peak_rss': 100 * MB,
           'p622_d0': {'scenario': scenario}, 'phase_deltas': {
               'scenario': scenario, 'phases': []}}
    lines = ['RESULT seed=%d' % seed, 'RESULT scenario=%s' % scenario,
             json.dumps(rec, separators=(',', ':'))]
    return '\n'.join(lines) + '\n'
