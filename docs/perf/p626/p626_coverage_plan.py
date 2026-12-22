#!/usr/bin/env python3
"""P626 coverage planner: exact preregistered coverage model + package plan.

Task #558; design docs/perf/P626_G1_STANDING_CPU_CLASS_DESIGN.md
(section 8). Standard library only; no cargo, no git, no measurement, no
network. One dispatch = one CI job = one host = one recorded CPU class (a
SINGLE class draw per dispatch; NOT two draws per dispatch as in P624).

Reuses, without reimplementing (importlib relative to this file):
  - p626_slot_tools.py: SCENARIOS, STOP_CLASSES, OPTIONAL_CLASSES,
    N_MIN = 3, M_MAX = 80.
  - p626_cells.py: stop_state / class_coverage / job_cell_row (the
    preregistered coverage and stop rules).
  - p626_pack_results.py: verify_package.
  - p626_results_digest.py: load_jobs (verify + oracle-validate a packed
    package into cell rows; never re-derived here).

All probabilities are computed EXACTLY with fractions.Fraction and converted
to float only for printing with %.6f.

CLI:
  --model              print the coverage model (default action)
  --results DIR        verify + load a packed package, print its plan
  --dispatches N       override counted dispatches used (>= 0)
  --selftest           temp/read-only checks; prints a PASS line
"""

import argparse
import importlib.util
import pathlib
import sys
import tempfile
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


TOOLS = _load('p626_slot_tools', HERE / 'p626_slot_tools.py')
CELLS = _load('p626_cells', HERE / 'p626_cells.py')
PACK = _load('p626_pack_results', HERE / 'p626_pack_results.py')
DIGEST = _load('p626_results_digest', HERE / 'p626_results_digest.py')

Invalid = TOOLS.Invalid
SCENARIOS = TOOLS.SCENARIOS
STOP_CLASSES = TOOLS.STOP_CLASSES
OPTIONAL_CLASSES = TOOLS.OPTIONAL_CLASSES
N_MIN = TOOLS.N_MIN
M_MAX = TOOLS.M_MAX

# Frozen preregistered class frequencies: k draws of each class among the 21
# archived P609/P615/P617 tasks (P624 design section 1.4); p = k/21.
CLASS_DRAWS = {
    'INTEL(R) XEON(R) PLATINUM 8573C': 7,
    'AMD EPYC 7763 64-Core Processor': 6,
    'AMD EPYC 9V74 80-Core Processor': 3,
    'Intel(R) Xeon(R) 6973P-C': 2,
    'Intel(R) Xeon(R) 6975P-C': 2,
    'AMD EPYC 9V45 96-Core Processor': 1,
}
TOTAL_DRAWS = 21
P_STOP = tuple(Fraction(CLASS_DRAWS[ck], TOTAL_DRAWS) for ck in STOP_CLASSES)
P_OPTIONAL = Fraction(CLASS_DRAWS[OPTIONAL_CLASSES[0]], TOTAL_DRAWS)
assert sum(P_STOP) + P_OPTIONAL == 1

# Cost model constants (INFERRED, from the design's P608 run 50292104770):
# one job of 392 records took 198 s wall (45 s build + 135 s serial
# collection + ~6 s overhead); a 504-record dispatch scales linearly.
P608_RUN = '50292104770'
P608_RECORDS = 392
DISPATCH_RECORDS = 504
P608_WALL_S = 198.0
P608_BUILD_S = 45.0
P608_SERIAL_S = 135.0
P608_OVERHEAD_S = 6.0

ASSUMPTIONS = (
    'Assumptions: all dispatched jobs are valid and i.i.d., one class draw per '
    'dispatch from the conditional multinomial over the five stop classes '
    '(p_i = k_i/21 from the class frequencies of the 21 archived '
    'P609/P615/P617 tasks, P624 design section 1.4); the remaining 1/21 is '
    'the optional class AMD EPYC 9V45 96-Core Processor, which is evaluated '
    'by the same verdict rules when it reaches n_min but never holds the '
    'stop condition and acts as a no-progress outcome; the frequencies are a '
    'NONSTATIONARY empirical estimate from 21 archived tasks, not a '
    'guarantee; a valid job contributes to all 7 scenarios; invalid (VOID) '
    'jobs consume a dispatch and contribute nothing.')


# ------------------------------------------------------------------ exact DP
def _step(dist, probs, n_min):
    """One dispatch: add 1 (capped at n_min) to one stop class with
    probability p_i, or leave the state unchanged with probability
    1 - sum(probs) (the optional-class / no-progress draw)."""
    left = Fraction(1) - sum(probs)
    out = {}
    for state, mass in dist.items():
        if left:
            out[state] = out.get(state, Fraction(0)) + mass * left
        for i, p in enumerate(probs):
            if not p:
                continue
            cnt = list(state)
            if cnt[i] < n_min:
                cnt[i] += 1
            ns = tuple(cnt)
            out[ns] = out.get(ns, Fraction(0)) + mass * p
    return out


def _dp_dist(probs, steps, n_min):
    dist = {tuple([0] * len(probs)): Fraction(1)}
    for _ in range(steps):
        dist = _step(dist, probs, n_min)
    return dist


def _covered_mass(dist, n_min):
    target = tuple([n_min] * len(dist and next(iter(dist))))
    return sum(m for s, m in dist.items() if s == target)


def coverage_prob(M, probs=None, n_min=None):
    probs = P_STOP if probs is None else probs
    n_min = N_MIN if n_min is None else n_min
    return _covered_mass(_dp_dist(probs, M, n_min), n_min)


def expected_dispatches(max_steps=400, probs=None, n_min=None):
    """sum_{m=0}^{max_steps-1} P(not covered after m dispatches), exact;
    the truncation tail bound is the last term and is negligible."""
    probs = P_STOP if probs is None else probs
    n_min = N_MIN if n_min is None else n_min
    dist = {tuple([0] * len(probs)): Fraction(1)}
    total = Fraction(0)
    last = Fraction(0)
    for _ in range(max_steps):
        last = Fraction(1) - _covered_mass(dist, n_min)
        total += last
        dist = _step(dist, probs, n_min)
    return total, last


# ----------------------------------------------------------------- binomials
def _binom_coef(n, k):
    from math import comb
    return Fraction(comb(n, k))


def shortfall_exact(p, M, n_min=N_MIN):
    """P(X < n_min) for X ~ Binomial(M, p), exact."""
    total = Fraction(0)
    q = Fraction(1) - p
    for j in range(n_min):
        total += _binom_coef(M, j) * p ** j * q ** (M - j)
    return total


def tail_ge3_exact(n, r):
    """P(Binomial(n, r) >= 3), exact (r = per-scenario time-valid prob)."""
    q = Fraction(1) - r
    return Fraction(1) - sum(_binom_coef(n, j) * r ** j * q ** (n - j)
                             for j in range(N_MIN))


def per_cell_coverage_prob(f, M=M_MAX):
    """Approximation of the simultaneous-scenario model with independent
    per-cell exclusion: every job is memory-valid everywhere; on each of the
    7 scenarios its time cell is independently valid with probability
    1 - f. A class is covered iff it drew >= N_MIN jobs (memory) and >= N_MIN
    time-valid jobs in every scenario (time). The joint class-count
    multinomial dependence is kept EXACT: a sequential DP over classes
    carries the partial products with the interleaving binomial factors."""
    r = Fraction(1) - f

    def g(n):
        return tail_ge3_exact(n, r) ** len(SCENARIOS) if n >= N_MIN \
            else Fraction(0)

    # F[s] = sum over counts n_1..n_k with s = n_1+..+n_k of
    # C(s; n_1..n_k) * prod p_i^{n_i} g(n_i)
    F = {0: Fraction(1)}
    for p in P_STOP:
        q = Fraction(1) - p
        G = {}
        for s, mass in F.items():
            for n in range(0, M - s + 1):
                add = mass * _binom_coef(M - s, n) * p ** n * g(n)
                if add:
                    G[s + n] = G.get(s + n, Fraction(0)) + add
        F = G
    p0 = Fraction(1) - sum(P_STOP)
    return sum(mass * p0 ** (M - s) for s, mass in F.items())


# -------------------------------------------------------------------- costs
def per_dispatch_seconds():
    scale = float(DISPATCH_RECORDS) / float(P608_RECORDS)
    collection = P608_SERIAL_S * scale
    return collection, P608_BUILD_S + collection + P608_OVERHEAD_S


def cost_lines(exp_disp):
    collection, per = per_dispatch_seconds()
    exp_hours = float(exp_disp) * per / 3600.0
    cap_hours = M_MAX * per / 3600.0
    return [
        'cost (INFERRED, not measured here): P608 run %s = one job, %d '
        'records, %.0f s wall (%.0f s build + %.0f s serial collection + '
        '~%.0f s overhead); linear launch scaling %d/%d = %.4f gives '
        'collection ~%.1f s and ~%.1f s per dispatch'
        % (P608_RUN, P608_RECORDS, P608_WALL_S, P608_BUILD_S, P608_SERIAL_S,
           P608_OVERHEAD_S, DISPATCH_RECORDS, P608_RECORDS,
           float(DISPATCH_RECORDS) / float(P608_RECORDS), collection, per),
        'expected cost = expected_dispatches x %.1f s = %.1f h; '
        'cap cost = %d x %.1f s = %.1f h' % (per, exp_hours, M_MAX, per,
                                             cap_hours),
    ]


# ------------------------------------------------------------------- --model
def render_model():
    L = ['P626 coverage plan model (computed exactly with Fractions; '
         'floats only for printing)', '']
    L.append(ASSUMPTIONS)
    L.append('M = %d; stop classes = %d; N_MIN = %d; 1 dispatch = 1 job = '
             '1 class draw' % (M_MAX, len(STOP_CLASSES), N_MIN))
    L.append('')
    L.append('per-class table (expected jobs = %d*p_i; shortfall = '
             'P(<%d valid jobs in %d), exact binomial sum):'
             % (M_MAX, N_MIN, M_MAX))
    for ck, p in zip(STOP_CLASSES, P_STOP):
        exp = M_MAX * p
        sf = shortfall_exact(p, M_MAX)
        L.append('- %s | %d/21 | %.1f | %.6f'
                 % (ck, CLASS_DRAWS[ck], float(exp), float(sf)))
    cov80 = coverage_prob(M_MAX)
    exp_disp, tail = expected_dispatches()
    L.append('')
    L.append('P(all 5 stop classes covered by M=%d) = %.6f' % (M_MAX,
                                                              float(cov80)))
    L.append('expected dispatches to coverage = %.4f (truncated at 400 '
             'steps; tail bound P(not covered after 400) = %.2e, negligible)'
             % (float(exp_disp), float(tail)))
    L.append('')
    L.append('invalid-job sensitivity (per-dispatch validity q; an invalid '
             'dispatch draws a class but adds nothing):')
    L.append('q | P(covered by M=80) | expected dispatches')
    for q in (Fraction(1), Fraction(95, 100), Fraction(90, 100),
              Fraction(80, 100)):
        probs = tuple(q * p for p in P_STOP)
        c = coverage_prob(M_MAX, probs=probs)
        e, _tail = expected_dispatches(probs=probs)
        L.append('%.2f | %.6f | %.4f' % (float(q), float(c), float(e)))
    L.append('')
    L.append('per-cell anchor-failure sensitivity (APPROXIMATION of the '
             'simultaneous-scenario model: each job is memory-valid '
             'everywhere and, independently per scenario and per job, '
             'time-valid with probability 1 - f; a class is time-covered in '
             'a scenario when >= %d of its jobs are time-valid there; '
             'scenario independence within a job is assumed):'
             % N_MIN)
    L.append('f | P(all 7 scenarios x 5 stop classes time+memory covered '
             'by M=80)')
    for f in (Fraction(0), Fraction(5, 100), Fraction(10, 100),
              Fraction(20, 100)):
        L.append('%.2f | %.6f' % (float(f), float(per_cell_coverage_prob(f))))
    L.append('')
    opt_sf = shortfall_exact(P_OPTIONAL, M_MAX)
    L.append('optional class %s: not part of the stop condition; probability '
             'it reaches >= %d valid jobs in %d dispatches = %.6f'
             % (OPTIONAL_CLASSES[0], N_MIN, M_MAX,
                float(Fraction(1) - opt_sf)))
    L.append('')
    L.extend(cost_lines(exp_disp))
    return '\n'.join(L) + '\n'


# ----------------------------------------------------------------- --results
def _deficit_str(d):
    parts = ['%s:%d' % (s, d[s]) for s in SCENARIOS if d[s] > 0]
    return ', '.join(parts) if parts else 'none'


def plan_text(jobs, used):
    if type(used) is not int or isinstance(used, bool) or used < 0:
        raise Invalid('--dispatches must be an int >= 0, got %r' % (used,))
    remaining = max(0, M_MAX - used)
    n_valid = sum(1 for j in jobs if j['status'] == 'VALID')
    n_void = len(jobs) - n_valid
    st = CELLS.stop_state(jobs, dispatches_used=used)
    L = ['P626 coverage plan: dispatches used=%d/%d, remaining=%d; jobs=%d '
         '(valid %d, void %d)'
         % (used, M_MAX, remaining, len(jobs), n_valid, n_void)]

    def row(ck, entry, extra=''):
        if entry['covered']:
            status = 'covered'
        else:
            mine = [j for j in jobs if j['status'] == 'VALID'
                    and j['class_key'] == ck]
            status = 'not observed' if not mine else 'missing n_min'
        L.append('- class: %s;%s status: %s; time deficits %s; memory '
                 'deficits %s' % (ck, extra, status,
                                  _deficit_str(entry['time_deficit']),
                                  _deficit_str(entry['memory_deficit'])))

    for ck in STOP_CLASSES:
        row(ck, st['stop_classes'][ck])
    for ck in OPTIONAL_CLASSES:
        row(ck, st['optional_classes'][ck],
            extra=' optional (evaluated, not stopping);')
    L.append('stop line: %s' % st['stop'])
    return '\n'.join(L) + '\n'


def plan_from_results(results_dir, dispatches_override=None):
    results_dir = pathlib.Path(results_dir)
    PACK.verify_package(results_dir)
    with tempfile.TemporaryDirectory(prefix='p626_cplan_') as td:
        manifest, jobs = DIGEST.load_jobs(results_dir, pathlib.Path(td))
    if dispatches_override is None:
        used = manifest['dispatches']
    else:
        used = dispatches_override
    return plan_text(jobs, used), manifest, jobs


# ----------------------------------------------------------------- --selftest
def _inclusion_exclusion_seen(probs, M, n_min=1):
    """Independent check: P(every class seen at least n_min times in M
    draws) restricted to n_min = 1 via inclusion-exclusion over subsets."""
    assert n_min == 1
    from math import comb
    total = Fraction(0)
    n = len(probs)
    for mask in range(1 << n):
        ps = [probs[i] for i in range(n) if mask & (1 << i)]
        term = (Fraction(1) - sum(ps)) ** M
        total += term if len(ps) % 2 == 0 else -term
    return total


def _synth_results():
    """A full reduce_job-shaped results dict (all-valid)."""
    out = {}
    for i, s in enumerate(SCENARIOS):
        gm = 1.0
        out[s] = {
            'time': {'gm': gm, 'ci_low': gm, 'ci_high': gm,
                     'ratios': [gm] * TOOLS.ROUNDS},
            'anchor': {'gm': 1.0, 'ci_low': 1.0, 'ci_high': 1.0,
                       'ratios': [1.0] * TOOLS.ROUNDS},
            'memory': {'a': 105.0, 'b': 100.0, 'ratio': 1.05,
                       'delta_bytes': 5 * TOOLS.MIB, 'breach': False},
            'time_pass': True, 'memory_pass': True, 'anchor_ok': True,
        }
    return out


def selftest():
    # 1. DP vs inclusion-exclusion with n_min = 1, M = 3.
    inc = _inclusion_exclusion_seen(P_STOP, 3, n_min=1)
    dp = coverage_prob(3, probs=P_STOP, n_min=1)
    assert inc == dp, (inc, dp)
    # and the DP with the frozen n_min = 3 is 0 at M = 5 (5 draws cannot
    # give 3 valid jobs in each of 5 classes)
    assert coverage_prob(5) == 0

    # 2. per-class shortfall vs an independently written binomial sum.
    p = P_STOP[2]
    M = 80
    from math import comb
    ref = sum(Fraction(comb(M, j)) * (p ** j)
              * ((Fraction(1) - p) ** (M - j)) for j in range(N_MIN))
    assert shortfall_exact(p, M) == ref

    # 3. monotonicity + sensitivity ordering.
    c10, c40, c80 = (coverage_prob(m) for m in (10, 40, 80))
    assert c10 < c40 < c80, (c10, c40, c80)
    q80 = tuple(Fraction(80, 100) * p for p in P_STOP)
    assert coverage_prob(M_MAX, probs=q80) < coverage_prob(M_MAX)
    e1, _ = expected_dispatches()
    e80, _ = expected_dispatches(probs=q80)
    assert e80 > e1, (e80, e1)

    # 4. the frozen printed numbers are stable: parse the model's own lines.
    text = render_model()
    cov_line = [l for l in text.splitlines()
                if l.startswith('P(all 5 stop classes covered by M=%d) = '
                                % M_MAX)]
    exp_line = [l for l in text.splitlines()
                if l.startswith('expected dispatches to coverage = ')]
    assert len(cov_line) == 1 and len(exp_line) == 1
    printed_cov = float(cov_line[0].rsplit('= ', 1)[1])
    printed_exp = float(exp_line[0].split('= ')[1].split(' ')[0])
    fresh_cov = float(coverage_prob(M_MAX))
    fresh_exp = float(expected_dispatches()[0])
    assert '%.6f' % printed_cov == '%.6f' % fresh_cov, (printed_cov, fresh_cov)
    assert '%.4f' % printed_exp == '%.4f' % fresh_exp, (printed_exp, fresh_exp)
    # per-cell model at f = 0 must equal the plain coverage probability
    assert per_cell_coverage_prob(Fraction(0)) == coverage_prob(M_MAX)

    # 5. committed fixtures package (read-only).
    fixtures = HERE / 'fixtures' / 'results'
    ftext, manifest, jobs = plan_from_results(fixtures)
    assert 'dispatches used=14/80, remaining=66; jobs=14 (valid 13, void 1)' \
        in ftext, ftext.splitlines()[0]
    covered = sorted(l.split(';')[0].split(': ', 1)[1]
                     for l in ftext.splitlines()
                     if l.startswith('- class: ') and 'status: covered' in l)
    assert covered == sorted(['AMD EPYC 9V74 80-Core Processor',
                              'Intel(R) Xeon(R) 6975P-C']), covered
    opt_line = [l for l in ftext.splitlines()
                if 'optional (evaluated, not stopping)' in l]
    assert len(opt_line) == 1 \
        and opt_line[0].startswith('- class: AMD EPYC 9V45 96-Core '
                                   'Processor') \
        and 'status: missing n_min' in opt_line[0] \
        and 'deficits grow64:1' in opt_line[0] \
        and opt_line[0].rstrip().endswith('phase:1'), opt_line
    assert 'status: not observed' in [
        l for l in ftext.splitlines()
        if l.startswith('- class: INTEL(R) XEON(R) PLATINUM 8573C')][0]
    stop_line = [l for l in ftext.splitlines() if l.startswith('stop line: ')]
    assert len(stop_line) == 1 and stop_line[0].startswith(
        'stop line: CONTINUE'), stop_line
    assert manifest['dispatches'] == 14 and len(jobs) == 14

    # 6. stop-state boundaries via in-memory job rows.
    results = _synth_results()

    def class_jobs(ck, n, first_rid):
        return [CELLS.job_cell_row('task-%d-%d' % (first_rid + i, i), ck,
                                   results, run_id=first_rid + i)
                for i in range(n)]

    full = []
    rid = 1
    for ck in STOP_CLASSES + OPTIONAL_CLASSES:
        full += class_jobs(ck, 3, rid)
        rid += 3
    t_full = plan_text(full, 15)
    assert 'stop line: STOP: all mandatory classes covered (early stop)' \
        in t_full, t_full.splitlines()[-1]
    hole = [j for j in full if j['class_key'] != STOP_CLASSES[0]]
    t_cap = plan_text(hole, 80)
    assert 'dispatches used=80/80, remaining=0' in t_cap
    assert 'stop line: STOP: M=80 dispatch cap reached' in t_cap
    t_over = plan_text(hole, 85)
    assert 'dispatches used=85/80, remaining=0' in t_over
    assert 'stop line: STOP: M=80 dispatch cap reached' in t_over

    print('P626 coverage plan selftest OK '
          '(frozen M=80 numbers: P(all 5 stop classes covered) = %.6f; '
          'expected dispatches to coverage = %.4f)'
          % (fresh_cov, fresh_exp))
    return 0


# ----------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(
        description='P626 coverage planner: exact coverage model and packed '
                    'package plan (never dispatches, never measures)')
    ap.add_argument('--model', action='store_true',
                    help='print the coverage model (default action)')
    ap.add_argument('--results', metavar='DIR',
                    help='packed results package to plan from')
    ap.add_argument('--dispatches', type=int,
                    help='override counted dispatches used (must be >= 0)')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    try:
        if args.selftest:
            return selftest()
        if args.results is not None:
            if args.dispatches is not None and args.dispatches < 0:
                raise Invalid('--dispatches must be >= 0, got %d'
                              % args.dispatches)
            text, _manifest, _jobs = plan_from_results(
                args.results, args.dispatches)
            sys.stdout.write(text)
            return 0
        sys.stdout.write(render_model())
        return 0
    except (Exception, SystemExit) as exc:
        print('p626_coverage_plan: FAIL: %s' % exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
