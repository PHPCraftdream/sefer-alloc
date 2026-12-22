#!/usr/bin/env python3
"""P626 preregistered cell verdict rules (stdlib only; no cargo, no git).

Task #558; design docs/perf/P626_G1_STANDING_CPU_CLASS_DESIGN.md.
Loads p626_slot_tools (the single source of truth for the preregistered
constants and the reduced per-job results shape) via importlib relative to
this file, the same pattern p626_slot_fixtures.py uses. Standard library
only; no measurement, no network.

Provides:
  job_cell_row / void_job_row  one job's per-(scenario, axis) cell row
  order_jobs                   canonical (run_id, run_attempt, job, task_id) order
  evaluate_cell                N_MIN-of-first-3 fixed selection verdict per cell
  evaluate_all                 every class x scenario x axis
  class_coverage               >= N_MIN valid jobs per scenario per axis
  stop_state                   mandatory-stop-class coverage / M_MAX cap rule
  --selftest                   in-memory synthetic checks (no files)

Fail closed: every rule violation raises Invalid (ValueError). Run with
`python -B -I -X utf8`.
"""

import importlib.util
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent


def _load_tools():
    spec = importlib.util.spec_from_file_location(
        'p626_slot_tools', HERE / 'p626_slot_tools.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


T = _load_tools()

AXES = ('time', 'memory')
N_MIN = T.N_MIN
M_MAX = T.M_MAX
SCENARIOS = T.SCENARIOS
TIME_UPPER_MAX = T.TIME_UPPER_MAX
STOP_CLASSES = T.STOP_CLASSES
OPTIONAL_CLASSES = T.OPTIONAL_CLASSES
TARGET_CLASSES = T.TARGET_CLASSES


class Invalid(ValueError):
    """P626 cell-rule violation: fail closed."""


def _pos_int(x, what):
    if type(x) is not int or isinstance(x, bool) or x <= 0:
        raise Invalid('%s must be a positive int, got %r' % (what, x))
    return x


def _req_str(x, what):
    if not isinstance(x, str) or not x:
        raise Invalid('%s must be a nonempty string, got %r' % (what, x))
    return x


# ------------------------------------------------------------------- row API
def job_cell_row(task_id, class_key, results, run_id, run_attempt=1,
                 job='p626-slot'):
    """One VALID job row; validity comes from the oracles, never from the
    outcome: memory_valid True everywhere, time_valid = anchor gate per
    scenario (results[s]['anchor_ok'])."""
    _req_str(task_id, 'task_id')
    _req_str(class_key, 'class_key')
    _pos_int(run_id, 'run_id')
    _pos_int(run_attempt, 'run_attempt')
    _req_str(job, 'job')
    if not isinstance(results, dict):
        raise Invalid('results must be the reduce_job dict')
    cells = {}
    for s in SCENARIOS:
        if s not in results:
            raise Invalid('results missing scenario %s' % s)
        r = results[s]
        for key in ('anchor_ok', 'time_pass', 'memory_pass'):
            if key not in r:
                raise Invalid('results[%s] missing %s' % (s, key))
        for key in ('time', 'memory'):
            if key not in r:
                raise Invalid('results[%s] missing %s' % (s, key))
        for key in ('gm', 'ci_low', 'ci_high'):
            if key not in r['time']:
                raise Invalid('results[%s] missing time.%s' % (s, key))
        for key in ('ratio', 'delta_bytes'):
            if key not in r['memory']:
                raise Invalid('results[%s] missing memory.%s' % (s, key))
        cells[s] = {
            'time_valid': bool(r['anchor_ok']),
            'time_pass': bool(r['time_pass']),
            'time_gm': float(r['time']['gm']),
            'time_low': float(r['time']['ci_low']),
            'time_high': float(r['time']['ci_high']),
            'time_slower_proven': r['time']['ci_low'] > TIME_UPPER_MAX,
            'memory_valid': True,
            'memory_pass': bool(r['memory_pass']),
            'memory_ratio': float(r['memory']['ratio']),
            'memory_delta_bytes': int(r['memory']['delta_bytes']),
        }
    return {'task_id': task_id, 'class_key': class_key, 'run_id': run_id,
            'run_attempt': run_attempt, 'job': job, 'status': 'VALID',
            'reason': '', 'cells': cells}


def void_job_row(task_id, class_key, reason, run_id, run_attempt=1,
                 job='p626-slot'):
    """One VOID row; class_key may be None when the class was unparsable."""
    _req_str(task_id, 'task_id')
    _req_str(reason, 'reason')
    _pos_int(run_id, 'run_id')
    _pos_int(run_attempt, 'run_attempt')
    _req_str(job, 'job')
    if class_key is not None:
        _req_str(class_key, 'class_key')
    return {'task_id': task_id, 'class_key': class_key, 'run_id': run_id,
            'run_attempt': run_attempt, 'job': job, 'status': 'VOID',
            'reason': reason, 'cells': None}


# ------------------------------------------------------------------ ordering
def order_jobs(jobs):
    """Canonical fixed order (fixed before data, independent of outcomes)."""
    seen = set()
    for j in jobs:
        for key in ('run_id', 'run_attempt', 'job', 'task_id', 'status'):
            if key not in j:
                raise Invalid('job row missing field %s' % key)
        _pos_int(j['run_id'], 'run_id')
        _pos_int(j['run_attempt'], 'run_attempt')
        _req_str(j['job'], 'job')
        _req_str(j['task_id'], 'task_id')
        if j['status'] not in ('VALID', 'VOID'):
            raise Invalid('unknown job status: %r' % (j['status'],))
        k = (j['run_id'], j['run_attempt'], j['job'])
        if k in seen:
            raise Invalid('duplicate (run_id, run_attempt, job): %r' % (k,))
        seen.add(k)
    return sorted(jobs, key=lambda j: (j['run_id'], j['run_attempt'],
                                       j['job'], j['task_id']))


# ---------------------------------------------------------------- evaluation
def _outcome(j, scenario, axis):
    c = j['cells'][scenario]
    return bool(c['%s_pass' % axis]) if axis == 'time' \
        else bool(c['memory_pass'])


def evaluate_cell(jobs, class_key, scenario, axis):
    """Fixed first-N_MIN selection (in canonical order, before outcomes are
    read); descriptive rows beyond N_MIN never change the verdict. Class
    mixing is forbidden."""
    if axis not in AXES:
        raise Invalid('axis must be time or memory, got %r' % (axis,))
    if scenario not in SCENARIOS:
        raise Invalid('unknown scenario: %r' % (scenario,))
    _req_str(class_key, 'class_key')
    for j in jobs:
        ck = j.get('class_key')
        if ck is not None and ck != class_key:
            raise Invalid('class mixing is forbidden: job %s has class %r '
                          'but the cell class is %r; classes are never '
                          'pooled' % (j.get('task_id'), ck, class_key))
    ordered = order_jobs(jobs)
    seen_all = [j for j in ordered if j['status'] == 'VALID']
    valid = [j for j in seen_all
             if j['cells'][scenario]['%s_valid' % axis]]
    out = {'class_key': class_key, 'scenario': scenario, 'axis': axis,
           'n_seen': len(ordered), 'n_valid': len(valid), 'n_min': N_MIN}
    if len(valid) < N_MIN:
        out['verdict'] = 'insufficient data'
        out['selected'] = []
        out['descriptive'] = []
        out['n_descriptive_fail'] = 0
        if axis == 'time':
            out['n_selected_slower_proven'] = 0
        return out
    selected = valid[:N_MIN]
    descriptive = valid[N_MIN:]
    verdict = 'PASS' if all(_outcome(j, scenario, axis)
                            for j in selected) else 'FAIL'
    out['verdict'] = verdict
    sel_rows = []
    for j in selected:
        row = {'task_id': j['task_id'], 'run_id': j['run_id'],
               'run_attempt': j['run_attempt'], 'job': j['job'],
               'outcome': 'PASS' if _outcome(j, scenario, axis) else 'FAIL'}
        if axis == 'time':
            c = j['cells'][scenario]
            row.update({'time_low': c['time_low'], 'time_high': c['time_high'],
                        'time_gm': c['time_gm'],
                        'slower_proven': c['time_slower_proven']})
        else:
            row['slower_proven'] = None
        sel_rows.append(row)
    out['selected'] = sel_rows
    desc_rows = []
    for j in descriptive:
        outcome = 'PASS' if _outcome(j, scenario, axis) else 'FAIL'
        desc_rows.append({'task_id': j['task_id'], 'run_id': j['run_id'],
                          'outcome': outcome, 'differs': outcome != verdict})
    out['descriptive'] = desc_rows
    out['n_descriptive_fail'] = sum(1 for d in desc_rows
                                    if d['outcome'] == 'FAIL')
    if axis == 'time':
        out['n_selected_slower_proven'] = sum(
            1 for r in sel_rows if r['slower_proven'])
    return out


def _observed_classes(jobs):
    seen = set()
    for j in jobs:
        if j['status'] == 'VALID' and j.get('class_key') is not None:
            seen.add(j['class_key'])
    return seen


def class_coverage(jobs, class_key):
    """Per-scenario valid counts; covered iff every scenario has >= N_MIN
    valid jobs on BOTH axes. Only VALID jobs of class_key count."""
    _req_str(class_key, 'class_key')
    cov = {}
    for s in SCENARIOS:
        tv = mv = 0
        for j in jobs:
            if j['status'] != 'VALID' or j['class_key'] != class_key:
                continue
            if j['cells'][s]['time_valid']:
                tv += 1
            if j['cells'][s]['memory_valid']:
                mv += 1
        cov[s] = {'time_valid': tv, 'memory_valid': mv,
                  'time_covered': tv >= N_MIN, 'memory_covered': mv >= N_MIN}
    return {'class_key': class_key, 'scenarios': cov,
            'covered': all(cov[s]['time_covered'] and cov[s]['memory_covered']
                           for s in SCENARIOS)}


def evaluate_all(jobs, class_keys=None):
    """Evaluate every class x scenario x axis. Every class is evaluated from
    the jobs of THAT class only (evaluate_cell's class-mixing guard stays the
    enforced invariant; filtering here is explicit, never silent)."""
    if class_keys is not None:
        classes = list(class_keys)
    else:
        classes = list(TARGET_CLASSES) + sorted(
            _observed_classes(jobs) - set(TARGET_CLASSES))
    by_class = {}
    for ck in classes:
        mine = [j for j in jobs if j['class_key'] == ck]
        scen = {}
        for s in SCENARIOS:
            scen[s] = {'time': evaluate_cell(mine, ck, s, 'time'),
                       'memory': evaluate_cell(mine, ck, s, 'memory')}
        by_class[ck] = {'scenarios': scen,
                        'coverage': class_coverage(jobs, ck)}
    return {'rows': order_jobs(jobs), 'by_class': by_class,
            'classes': classes}


# ----------------------------------------------------------------- stop rule
def stop_state(jobs, dispatches_used=None):
    """Mandatory stop classes first; the optional class (9V45) never gates.
    VOID dispatches consumed a dispatch but validate nothing."""
    if dispatches_used is None:
        dispatches_used = len({j['run_id'] for j in jobs})
    _pos_int(dispatches_used, 'dispatches_used')
    remaining = max(0, M_MAX - dispatches_used)

    def deficits(jobs, ck):
        cov = class_coverage(jobs, ck)
        td = {s: max(0, N_MIN - cov['scenarios'][s]['time_valid'])
              for s in SCENARIOS}
        md = {s: max(0, N_MIN - cov['scenarios'][s]['memory_valid'])
              for s in SCENARIOS}
        return cov['covered'], td, md

    stop = {}
    all_covered = True
    for ck in STOP_CLASSES:
        covered, td, md = deficits(jobs, ck)
        stop[ck] = {'covered': covered, 'time_deficit': td,
                    'memory_deficit': md}
        all_covered = all_covered and covered
    optional = {}
    for ck in OPTIONAL_CLASSES:
        covered, td, md = deficits(jobs, ck)
        optional[ck] = {'covered': covered, 'time_deficit': td,
                        'memory_deficit': md}
    if all_covered:
        msg = 'STOP: all mandatory classes covered (early stop)'
    elif remaining == 0:
        msg = 'STOP: M=80 dispatch cap reached'
    else:
        msg = 'CONTINUE: dispatch more'
    return {'dispatches_used': dispatches_used, 'cap': M_MAX,
            'remaining': remaining, 'stop_classes': stop,
            'optional_classes': optional,
            'all_stop_classes_covered': all_covered, 'stop': msg}


# ------------------------------------------------------------------ selftest
def _synthetic_results(time_scale=1.0, fail_time=None, fail_memory=None,
                       anchor_bad=None):
    """A full reduce_job-shaped results dict without files."""
    out = {}
    for i, s in enumerate(SCENARIOS):
        base = 100.0 + i
        gm = 1.0 * time_scale
        out[s] = {
            'time': {'gm': gm, 'ci_low': gm, 'ci_high': gm, 'ratios': [gm] * 12},
            'anchor': {'gm': 1.0, 'ci_low': 1.0, 'ci_high': 1.0,
                       'ratios': [1.0] * 12},
            'memory': {'a': 105.0, 'b': 100.0, 'ratio': 1.05,
                       'delta_bytes': 5 * 1024 * 1024, 'breach': False},
            'time_pass': True,
            'memory_pass': True,
            'anchor_ok': True,
        }
    if fail_time:
        r = out[fail_time]
        r['time'] = {'gm': 1.12, 'ci_low': 1.12, 'ci_high': 1.12,
                     'ratios': [1.12] * 12}
        r['time_pass'] = False
    if fail_memory:
        r = out[fail_memory]
        r['memory'] = {'a': 112.0, 'b': 100.0, 'ratio': 1.12,
                       'delta_bytes': 12 * 1024 * 1024, 'breach': True}
        r['memory_pass'] = False
    if anchor_bad:
        r = out[anchor_bad]
        r['anchor'] = {'gm': 1.08, 'ci_low': 1.08, 'ci_high': 1.08,
                       'ratios': [1.08] * 12}
        r['anchor_ok'] = False
    return out


def selftest():
    results = _synthetic_results()
    ck = STOP_CLASSES[0]

    def row(i, res=None):
        return job_cell_row('task-%d' % i, ck,
                            res if res is not None else results,
                            run_id=i + 1)

    def shuffled(lst, seed):
        r = list(lst)
        random.Random(seed).shuffle(r)
        return r

    # a. PASS: 3 valid PASS jobs -> verdict PASS
    jobs3 = [row(0), row(1), row(2)]
    cell = evaluate_cell(jobs3, ck, 'grow64', 'time')
    assert cell['verdict'] == 'PASS' and cell['n_valid'] == 3, cell
    # g. ordering independent of input order
    for seed in (1, 2, 3):
        c2 = evaluate_cell(shuffled(jobs3, seed), ck, 'grow64', 'time')
        assert c2['verdict'] == cell['verdict'], seed
        assert [r['task_id'] for r in c2['selected']] == \
            [r['task_id'] for r in cell['selected']], seed

    # b. FAIL in one scenario of one job: that cell FAIL, others PASS;
    #    the FAIL job stays valid
    fail_jobs = [row(0), row(1),
                 row(2, _synthetic_results(fail_time='phase'))]
    c = evaluate_cell(fail_jobs, ck, 'phase', 'time')
    assert c['verdict'] == 'FAIL' and c['n_valid'] == 3, c
    assert c['n_selected_slower_proven'] == 1, c
    c = evaluate_cell(fail_jobs, ck, 'grow64', 'time')
    assert c['verdict'] == 'PASS' and c['n_valid'] == 3, c
    cm = evaluate_cell(fail_jobs, ck, 'phase', 'memory')
    assert cm['verdict'] == 'PASS', cm

    # i. memory axis: memory_valid stays True and memory FAIL stays valid
    mem_jobs = [row(0), row(1), row(2, _synthetic_results(
        fail_memory='wild'))]
    cm = evaluate_cell(mem_jobs, ck, 'wild', 'memory')
    assert cm['verdict'] == 'FAIL' and cm['n_valid'] == 3, cm
    assert all(r['slower_proven'] is None for r in cm['selected']), cm
    assert mem_jobs[2]['cells']['wild']['memory_valid'] is True

    # c. insufficient data: 2 valid jobs -> never PASS/FAIL
    c = evaluate_cell(jobs3[:2], ck, 'grow64', 'time')
    assert c['verdict'] == 'insufficient data' and c['n_min'] == N_MIN, c

    # d. anchor out of window in ONE scenario of ONE job: that scenario's
    #    time cell loses the job (2 valid -> insufficient data); memory and
    #    the other six time cells keep it (3 valid)
    anchor_jobs = [row(0), row(1), row(2, _synthetic_results(
        anchor_bad='regrow'))]
    assert anchor_jobs[2]['cells']['regrow']['time_valid'] is False
    c = evaluate_cell(anchor_jobs, ck, 'regrow', 'time')
    assert c['verdict'] == 'insufficient data' and c['n_valid'] == 2, c
    c = evaluate_cell(anchor_jobs, ck, 'grow1k', 'time')
    assert c['verdict'] == 'PASS' and c['n_valid'] == 3, c
    for s in SCENARIOS:
        cm = evaluate_cell(anchor_jobs, ck, s, 'memory')
        assert cm['n_valid'] == 3 and cm['verdict'] == 'PASS', (s, cm)

    # e. 4th job with a different outcome never changes the verdict
    three_pass = [row(0), row(1), row(2)]
    fourth_fail = row(3, _synthetic_results(fail_time='large'))
    c = evaluate_cell(three_pass + [fourth_fail], ck, 'large', 'time')
    assert c['verdict'] == 'PASS', c
    assert len(c['descriptive']) == 1 and c['descriptive'][0]['differs'] \
        is True, c
    assert c['n_descriptive_fail'] == 1, c
    three_fail = [row(0), row(1),
                  row(2, _synthetic_results(fail_time='large'))]
    fourth_pass = row(3)
    c = evaluate_cell(three_fail + [fourth_pass], ck, 'large', 'time')
    assert c['verdict'] == 'FAIL', c
    assert c['descriptive'][0]['outcome'] == 'PASS' \
        and c['descriptive'][0]['differs'] is True, c

    # f. class mixing is forbidden
    other = row(9)
    other['class_key'] = OPTIONAL_CLASSES[0]
    try:
        evaluate_cell(jobs3 + [other], ck, 'grow64', 'time')
        raise AssertionError('class mixing accepted')
    except Invalid as e:
        assert 'classes are never pooled' in str(e), str(e)
    # VOID rows with unparsed class (None) are ignored, not an error
    vrow = void_job_row('task-void', None, 'O5r unparsable cpu_model',
                        run_id=99)
    c = evaluate_cell(jobs3 + [vrow], ck, 'grow64', 'time')
    assert c['verdict'] == 'PASS' and c['n_seen'] == 4 \
        and c['n_valid'] == 3, c

    # ordering fail-closed checks
    bad = dict(jobs3[0])
    bad['run_id'] = 0
    try:
        order_jobs([bad])
        raise AssertionError('run_id 0 accepted')
    except Invalid:
        pass
    try:
        order_jobs([dict(jobs3[0], status='MAYBE')])
        raise AssertionError('unknown status accepted')
    except Invalid:
        pass
    dup = dict(jobs3[0])
    dup['task_id'] = 'other-task'
    try:
        order_jobs([jobs3[0], dup])
        raise AssertionError('duplicate dispatch accepted')
    except Invalid:
        pass
    try:
        order_jobs([dict(jobs3[0], run_id=True)])
        raise AssertionError('bool run_id accepted')
    except Invalid:
        pass

    # h. stop rule
    def class_jobs(ck, n, run_ids):
        return [job_cell_row('task-%s-%d' % (ck.split()[0], i), ck, results,
                             run_id=run_ids[i]) for i in range(n)]

    full_jobs = []
    rid = 0
    for cls in TARGET_CLASSES:
        rid += 1
        full_jobs += class_jobs(cls, 3, list(range(rid, rid + 3)))
        rid += 3
    st = stop_state(full_jobs, dispatches_used=40)
    assert st['all_stop_classes_covered'] and st['remaining'] == 40, st
    assert st['stop'] == 'STOP: all mandatory classes covered (early stop)', st
    # a 9V45-only shortfall does not prevent STOP
    no_9v45 = [j for j in full_jobs if j['class_key'] != OPTIONAL_CLASSES[0]]
    st = stop_state(no_9v45, dispatches_used=40)
    assert st['all_stop_classes_covered'] \
        and st['optional_classes'][OPTIONAL_CLASSES[0]]['covered'] is False \
        and st['stop'].startswith('STOP:'), st
    # missing one scenario of one stop class -> CONTINUE
    hole = class_jobs(STOP_CLASSES[0], 3, [900, 901, 902])
    hole[0] = dict(hole[0])
    hole[0]['cells'] = dict(hole[0]['cells'])
    hole[0]['cells']['phase'] = dict(
        hole[0]['cells']['phase'], time_valid=False, memory_valid=False)
    base_no_hole = [j for j in full_jobs
                    if j['class_key'] not in (OPTIONAL_CLASSES[0],
                                              STOP_CLASSES[0])]
    st = stop_state(base_no_hole + hole, dispatches_used=50)
    assert not st['all_stop_classes_covered'] \
        and st['stop'] == 'CONTINUE: dispatch more', st
    assert st['stop_classes'][STOP_CLASSES[0]]['time_deficit']['phase'] == 1 \
        and st['stop_classes'][STOP_CLASSES[0]]['memory_deficit']['phase'] == 1
    # cap: remaining == 0 with dispatches_used 80 -> STOP on cap
    st = stop_state(base_no_hole + hole, dispatches_used=M_MAX)
    assert st['remaining'] == 0 \
        and st['stop'] == 'STOP: M=80 dispatch cap reached', st
    # VOID jobs consume a dispatch but do not validate a cell
    vjobs = base_no_hole + hole + [void_job_row('task-v', ck, 'oracle void',
                                           run_id=999)]
    st = stop_state(vjobs)
    assert st['dispatches_used'] == 16, st
    c = evaluate_cell(hole + [void_job_row(
        'task-v', ck, 'oracle void', run_id=999)], ck, 'phase', 'time')
    assert c['n_valid'] == 2, c

    # job_cell_row fail-closed checks
    for bad_kwargs in ({'run_id': 0}, {'run_id': True}, {'run_id': 1.5},
                       {'run_attempt': -1}, {'job': ''}, {'task_id': None}):
        kw = {'run_id': 1, 'run_attempt': 1}
        kw.update(bad_kwargs)
        tid = kw.pop('task_id', 't')
        try:
            job_cell_row(tid, ck, results, **kw)
            raise AssertionError('accepted %r' % bad_kwargs)
        except Invalid:
            pass
    try:
        job_cell_row('t', ck, {'grow64': {}}, run_id=1)
        raise AssertionError('partial results accepted')
    except Invalid:
        pass
    try:
        void_job_row('t', ck, '', run_id=1)
        raise AssertionError('empty reason accepted')
    except Invalid:
        pass

    # evaluate_all shape
    allout = evaluate_all(jobs3 + [row(3, _synthetic_results(
        fail_time='grow64'))], class_keys=[ck])
    g64 = allout['by_class'][ck]['scenarios']['grow64']['time']
    assert g64['verdict'] == 'PASS' and g64['n_descriptive_fail'] == 1, g64
    assert allout['rows'][0]['task_id'] == 'task-0'
    cov = allout['by_class'][ck]['coverage']
    assert cov['covered'] is True, cov
    observed = evaluate_all(jobs3 + [dict(row(9), class_key='Some Other CPU')])
    assert 'Some Other CPU' in observed['classes'], observed['classes']
    # default class_keys: TARGET_CLASSES order preserved, extras appended
    assert observed['classes'][:len(TARGET_CLASSES)] == list(TARGET_CLASSES)
    print('P626 cells selftest OK (%d classes, N_MIN=%d, M_MAX=%d)'
          % (len(TARGET_CLASSES), N_MIN, M_MAX))
    return 0


def main():
    if len(sys.argv) == 2 and sys.argv[1] == '--selftest':
        return selftest()
    print('usage: p626_cells.py --selftest', file=sys.stderr)
    return 1


if __name__ == '__main__':
    sys.exit(main())
