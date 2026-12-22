#!/usr/bin/env python3
"""P626 results digest: deterministic Markdown report from a packed package.

Task #558 sibling of p626_slot_fixtures.py. Standard library
only; no cargo, no git, no measurement, no network. Run with
`python -B -I -X utf8 docs/perf/p626/p626_results_digest.py ...`.

Loads (without reimplementing), relative to this file:
  - p626_slot_tools.py: validate_dir, constants; brings p608/p608_slot_tools
    (strict_json, Invalid) and p624/p624_order_audit along.
  - p626_cells.py: job_cell_row / void_job_row / evaluate_cell / evaluate_all
    / class_coverage / stop_state (the preregistered verdict rules).
  - p626_pack_results.py: load_package / verify_package / MANIFEST_NAME.

Every number in the report is derived from the packed raw records; nothing is
hand-entered. No timestamps, no hostnames, no absolute paths.

CLI:
  --results DIR          print the report (default: the committed fixtures
                         package docs/perf/p626/fixtures/results)
  --write-report FILE    write the report bytes (LF; fail if a CR would be
                         produced)
  --check-report FILE    recompute, require no CR byte and byte equality,
                         print the report and a final PASS line
  --selftest             assert the derived verdicts of the COMMITTED fixtures
                         package (never hand numbers) in a temp dir
"""

import argparse
import importlib.util
import pathlib
import sys
import tempfile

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

P608 = TOOLS.P608
Invalid = P608.Invalid
Void = TOOLS.Void
SCENARIOS = TOOLS.SCENARIOS
STOP_CLASSES = TOOLS.STOP_CLASSES
OPTIONAL_CLASSES = TOOLS.OPTIONAL_CLASSES
N_MIN = TOOLS.N_MIN
M_MAX = TOOLS.M_MAX
MIB = TOOLS.MIB
AXES = CELLS.AXES
DEFAULT_RESULTS = 'docs/perf/p626/fixtures/results'


# ------------------------------------------------------------------ loading
def check_same_build(builds):
    """Every valid job must come from one source tree, lock file and rustc;
    builds is [(task_id, (tree, cargo_lock_sha256, rustc_text)), ...]."""
    if not builds:
        return
    first_id, first = builds[0]
    for task_id, build in builds[1:]:
        for what, a, b in zip(('source tree', 'Cargo.lock', 'rustc'),
                              first, build):
            if a != b:
                raise Invalid('jobs of different builds must not be mixed: '
                              '%s differs between tasks %s and %s'
                              % (what, first_id, task_id))


def load_jobs(results_dir, tmpdir):
    """Load and reduce every manifest task of a verified packed package.

    Returns (manifest, jobs). A job that fails validation (Void or Invalid,
    including P608.Invalid) becomes a VOID row and never aborts the digest;
    a manifest class_key that disagrees with the class parsed from the
    archived machine.txt fails closed.
    """
    pkg = PACK.load_package(results_dir, tmpdir)
    jobs, builds = [], []
    for task in pkg['tasks']:
        try:
            ident, _rows, results = TOOLS.validate_dir(task['extract_dir'])
        except (Void, Invalid) as e:
            jobs.append(CELLS.void_job_row(
                task['task_id'], task['class_key'], str(e),
                task['run_id'], task['run_attempt'], task['job']))
            continue
        if ident['class_key'] != task['class_key']:
            raise Invalid(
                'manifest class_key %r != class parsed from the archived '
                'machine.txt %r for task %s; failing closed'
                % (task['class_key'], ident['class_key'], task['task_id']))
        rustc = pathlib.Path(task['extract_dir']) / 'rustc.txt'
        if not rustc.is_file():
            raise Invalid('task %s has no rustc.txt' % task['task_id'])
        builds.append((task['task_id'], (
            ident['tree'], ident['cargo_lock_sha256'],
            rustc.read_text(encoding='utf-8'))))
        jobs.append(CELLS.job_cell_row(
            task['task_id'], ident['class_key'], results,
            task['run_id'], task['run_attempt'], task['job']))
    check_same_build(builds)
    return pkg['manifest'], jobs


# ------------------------------------------------------------------ helpers
def _fmt4(x):
    return '%.4f' % float(x)


def _mib(delta_bytes):
    return '%+.1f' % (delta_bytes / MIB)


def _join(parts):
    return '; '.join(parts) if parts else '-'


def _observed_classes(jobs):
    seen = set()
    for j in jobs:
        if j.get('class_key') is not None:
            seen.add(j['class_key'])
    return seen


def _class_order(jobs):
    observed = _observed_classes(jobs)
    return list(STOP_CLASSES) + list(OPTIONAL_CLASSES) + sorted(
        observed - set(STOP_CLASSES) - set(OPTIONAL_CLASSES))


def _matrix_cell(verdict):
    if verdict == 'PASS':
        return 'P'
    if verdict == 'FAIL':
        return 'F'
    return 'ID'


# ------------------------------------------------------------------ render
RULES = (
    'Preregistered rules: per (class, scenario, axis) cell the verdict comes '
    'from EXACTLY the first N_MIN=%d valid jobs in numeric (run_id, '
    'run_attempt, job, task_id) order; PASS iff all three PASS, FAIL iff at '
    'least one FAIL; later valid jobs are descriptive only; classes are '
    'never pooled; validity is per (job, scenario): memory-valid = oracles '
    'passed, time-valid = oracles passed AND the control anchor point GM in '
    '[0.94, 1.06]; time FAIL means the upper bound of the paired 95%% '
    'interval > 1.10 (parity not shown); a `slower-proven` mark means the '
    'lower bound > 1.10.' % N_MIN)


def render_report(manifest, jobs):
    """Deterministic Markdown (LF) derived only from manifest + packed raws."""
    L = []
    L.append('# P626 results digest (GENERATED from packed raw records; '
             'no hand-entered numbers)')
    L.append('')
    L.append(RULES)
    L.append('')
    n_valid = sum(1 for j in jobs if j['status'] == 'VALID')
    n_void = len(jobs) - n_valid
    dispatches = manifest['dispatches']
    L.append('dispatches used: %d/%d; remaining: %d; jobs: %d '
             '(valid %d, void %d)'
             % (dispatches, M_MAX, max(0, M_MAX - dispatches),
                len(jobs), n_valid, n_void))
    L.append('')
    voids = [j for j in jobs if j['status'] == 'VOID']
    L.append('VOID jobs:')
    if voids:
        for j in CELLS.order_jobs(voids):
            L.append('- %s (run_id %d, class `%s`): %s'
                     % (j['task_id'], j['run_id'],
                        j['class_key'] if j['class_key'] else 'unparsable',
                        j['reason']))
    else:
        L.append('- none')
    L.append('')
    missing = [ck for ck in STOP_CLASSES
               if ck not in _observed_classes(jobs)]
    L.append('mandatory stop classes not observed in any job: %s'
             % (', '.join('`%s`' % ck for ck in missing) if missing
                else 'none'))
    L.append('')
    st = CELLS.stop_state(jobs, dispatches_used=dispatches)

    def deficits(kind, entry):
        d = entry[kind]
        parts = ['%s:%d' % (s, d[s]) for s in SCENARIOS if d[s] > 0]
        return ', '.join(parts) if parts else 'none'

    for ck in STOP_CLASSES:
        e = st['stop_classes'][ck]
        if e['covered']:
            L.append('stop class `%s`: covered' % ck)
        else:
            L.append('stop class `%s`: NOT covered (time deficits: %s; '
                     'memory deficits: %s)'
                     % (ck, deficits('time_deficit', e),
                        deficits('memory_deficit', e)))
    for ck in OPTIONAL_CLASSES:
        e = st['optional_classes'][ck]
        if e['covered']:
            L.append('optional class `%s` (evaluated, not stopping): covered'
                     % ck)
        else:
            L.append('optional class `%s` (evaluated, not stopping): '
                     'not covered (time deficits: %s; memory deficits: %s)'
                     % (ck, deficits('time_deficit', e),
                        deficits('memory_deficit', e)))
    L.append('stop line: %s' % st['stop'])
    L.append('')

    evals = CELLS.evaluate_all(jobs, class_keys=_class_order(jobs))
    for ck in evals['classes']:
        mine = [j for j in jobs if j['class_key'] == ck]
        nv = sum(1 for j in mine if j['status'] == 'VALID')
        nb = len(mine) - nv
        L.append('## Class `%s`' % ck)
        L.append('')
        if not mine:
            L.append('not observed (0 jobs)')
            L.append('')
            continue
        L.append('valid jobs: %d; void jobs: %d' % (nv, nb))
        L.append('')
        L.append('| scenario | time verdict | time GM [95% CI] | time lower '
                 '| slower-proven (selected) | selected task_ids (time) | '
                 'descriptive (time) | memory verdict | memory ratio | '
                 'memory delta MiB | selected task_ids (memory) | '
                 'descriptive (memory) |')
        L.append('|---|---|---|---|---|---|---|---|---|---|---|---|')
        scen = evals['by_class'][ck]['scenarios']
        for s in SCENARIOS:
            tc = scen[s]['time']
            mc = scen[s]['memory']
            if tc['verdict'] == 'insufficient data':
                t_verdict = 'insufficient data (%d/%d)' % (tc['n_valid'], N_MIN)
                t_gm = t_low = t_sp = t_sel = t_desc = '-'
            else:
                t_verdict = tc['verdict']
                t_gm = _join('%s [%.4f, %.4f]'
                             % (_fmt4(r['time_gm']), r['time_low'],
                                r['time_high']) for r in tc['selected'])
                t_low = _join(_fmt4(r['time_low']) for r in tc['selected'])
                t_sp = '%d/%d' % (tc['n_selected_slower_proven'], N_MIN)
                t_sel = _join(r['task_id'] for r in tc['selected'])
                t_desc = _join(
                    '%s %s%s' % (d['task_id'], d['outcome'],
                                 ' differs' if d['differs'] else '')
                    for d in tc['descriptive'])
            if mc['verdict'] == 'insufficient data':
                m_verdict = 'insufficient data (%d/%d)' % (mc['n_valid'], N_MIN)
                m_ratio = m_delta = m_sel = m_desc = '-'
            else:
                m_verdict = mc['verdict']
                by_task = {j['task_id']: j for j in mine
                           if j['status'] == 'VALID'}
                m_ratio = _join(_fmt4(by_task[r['task_id']]
                                      ['cells'][s]['memory_ratio'])
                                for r in mc['selected'])
                m_delta = _join(_mib(by_task[r['task_id']]['cells'][s]
                                     ['memory_delta_bytes'])
                                for r in mc['selected'])
                m_sel = _join(r['task_id'] for r in mc['selected'])
                m_desc = _join(
                    '%s %s%s' % (d['task_id'], d['outcome'],
                                 ' differs' if d['differs'] else '')
                    for d in mc['descriptive'])
            L.append('| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s '
                     '| %s |' % (s, t_verdict, t_gm, t_low, t_sp, t_sel,
                                 t_desc, m_verdict, m_ratio, m_delta, m_sel,
                                 m_desc))
        L.append('')

    L.append('## Matrix')
    L.append('')
    legend = ('Legend: P = PASS, F = FAIL, ID = insufficient data, '
              'NR = class not observed.')
    for axis in AXES:
        L.append('%s axis' % axis)
        L.append('')
        L.append(legend)
        L.append('')
        L.append('| class | %s |' % ' | '.join(SCENARIOS))
        L.append('|---|' + '---|' * len(SCENARIOS))
        for ck in evals['classes']:
            if not [j for j in jobs if j['class_key'] == ck]:
                cells = ['NR'] * len(SCENARIOS)
            else:
                cells = [_matrix_cell(evals['by_class'][ck]['scenarios'][s]
                                      [axis]['verdict'])
                         for s in SCENARIOS]
            L.append('| `%s` | %s |' % (ck, ' | '.join(cells)))
        L.append('')
    return '\n'.join(L) + '\n'


# ----------------------------------------------------------------- selftest
FIXTURES_RESULTS = HERE / 'fixtures' / 'results'


def selftest():
    same = ('t' * 40, 'l' * 64, 'rustc 1')
    check_same_build([])
    check_same_build([('a', same), ('b', same)])
    for i in range(3):
        other = list(same)
        other[i] += 'x'
        try:
            check_same_build([('a', same), ('b', tuple(other))])
        except Invalid as e:
            assert 'must not be mixed' in str(e), e
        else:
            raise AssertionError('mixed builds accepted: field %d' % i)
    import json
    with tempfile.TemporaryDirectory() as td:
        manifest, jobs = load_jobs(FIXTURES_RESULTS, pathlib.Path(td) / 'x')

        def ck_jobs(ck):
            return [j for j in jobs if j['class_key'] == ck]

        def cell(ck, s, axis):
            return CELLS.evaluate_cell(ck_jobs(ck), ck, s, axis)

        # a. counters and the VOID job
        assert manifest['dispatches'] == 14, manifest['dispatches']
        assert len(jobs) == 14, len(jobs)
        valid = [j for j in jobs if j['status'] == 'VALID']
        voids = [j for j in jobs if j['status'] == 'VOID']
        assert len(valid) == 13 and len(voids) == 1, (len(valid), len(voids))
        v = voids[0]
        assert v['task_id'] == 'r90000000014-a1', v['task_id']
        assert v['class_key'] == 'Intel(R) Xeon(R) 6973P-C', v['class_key']
        assert 'payload' in v['reason'], v['reason']

        C974 = 'AMD EPYC 9V74 80-Core Processor'
        C6975 = 'Intel(R) Xeon(R) 6975P-C'
        C7763 = 'AMD EPYC 7763 64-Core Processor'
        C9V45 = 'AMD EPYC 9V45 96-Core Processor'

        # b. 9V74: all PASS; 4th job descriptive with differs on the breach
        for s in SCENARIOS:
            tc = cell(C974, s, 'time')
            mc = cell(C974, s, 'memory')
            assert tc['verdict'] == 'PASS' and mc['verdict'] == 'PASS', s
            assert [r['task_id'] for r in tc['selected']] == \
                ['r90000000001-a1', 'r90000000002-a1', 'r90000000003-a1'], s
        for s, axis in (('growmix', 'time'), ('grow64', 'memory')):
            c = cell(C974, s, axis)
            assert c['verdict'] == 'PASS', (s, axis, c)
            assert len(c['descriptive']) == 1, c
            assert c['descriptive'][0]['task_id'] == 'r90000000004-a1', c
            assert c['descriptive'][0]['differs'] is True, c
            assert c['descriptive'][0]['outcome'] == 'FAIL', c
        for s in SCENARIOS:
            for axis in AXES:
                if (s, axis) in (('growmix', 'time'), ('grow64', 'memory')):
                    continue
                c = cell(C974, s, axis)
                assert c['verdict'] == 'PASS' and c['n_valid'] == 4, \
                    (s, axis, c)
                assert all(not d['differs'] for d in c['descriptive']), \
                    (s, axis, c)

        # c. 6975P-C: growmix time FAIL, grow64 memory FAIL; 4th descriptive
        tc = cell(C6975, 'growmix', 'time')
        assert tc['verdict'] == 'FAIL', tc
        assert 'r90000000005-a1' in [r['task_id'] for r in tc['selected']], tc
        assert [r['outcome'] for r in tc['selected']] == \
            ['FAIL', 'PASS', 'PASS'], tc
        assert tc['n_selected_slower_proven'] == 1, tc
        mc = cell(C6975, 'grow64', 'memory')
        assert mc['verdict'] == 'FAIL' \
            and [r['outcome'] for r in mc['selected']] == \
            ['FAIL', 'PASS', 'PASS'], mc
        d8 = [d for d in tc['descriptive'] if d['task_id'] == 'r90000000008-a1']
        assert len(d8) == 1 and d8[0]['differs'] is True \
            and d8[0]['outcome'] == 'PASS', tc['descriptive']
        d8m = [d for d in mc['descriptive']
               if d['task_id'] == 'r90000000008-a1']
        assert len(d8m) == 1 and d8m[0]['differs'] is True \
            and d8m[0]['outcome'] == 'PASS', mc['descriptive']
        for s in SCENARIOS:
            for axis in AXES:
                if (s, axis) in (('growmix', 'time'), ('grow64', 'memory')):
                    continue
                assert cell(C6975, s, axis)['verdict'] == 'PASS', (s, axis)

        # d. 7763: anchor_one job fails the regrow time anchor only
        tc = cell(C7763, 'regrow', 'time')
        assert tc['verdict'] == 'insufficient data' \
            and tc['n_valid'] == 2, tc
        assert 'r90000000009-a1' in [j['task_id'] for j in ck_jobs(C7763)]
        row9 = [j for j in ck_jobs(C7763)
                if j['task_id'] == 'r90000000009-a1'][0]
        assert row9['cells']['regrow']['time_valid'] is False, row9
        for s in SCENARIOS:
            if s == 'regrow':
                continue
            assert cell(C7763, s, 'time')['verdict'] == 'PASS', s
            assert cell(C7763, s, 'time')['n_valid'] == 3, s
        for s in SCENARIOS:
            mc = cell(C7763, s, 'memory')
            assert mc['verdict'] == 'PASS' and mc['n_valid'] == 3, s

        # e. 9V45: 2 valid jobs everywhere -> insufficient; 8573C unobserved
        for s in SCENARIOS:
            for axis in AXES:
                c = cell(C9V45, s, axis)
                assert c['verdict'] == 'insufficient data' \
                    and c['n_valid'] == 2, (s, axis, c)
        assert not ck_jobs('INTEL(R) XEON(R) PLATINUM 8573C')

        # f. stop state
        st = CELLS.stop_state(jobs, dispatches_used=manifest['dispatches'])
        covered = sorted(ck for ck, e in st['stop_classes'].items()
                         if e['covered'])
        assert covered == sorted([C974, C6975]), covered
        assert len(st['stop_classes']) == 5
        assert st['all_stop_classes_covered'] is False, st
        assert st['dispatches_used'] == 14 and st['remaining'] == 66, st
        assert st['stop'].startswith('CONTINUE'), st

        # g. classes are never pooled
        mixed = ck_jobs(C974)[:1] + ck_jobs(C6975)[:1]
        try:
            CELLS.evaluate_cell(mixed, C974, 'grow64', 'time')
            raise AssertionError('class mixing accepted')
        except CELLS.Invalid as e:
            assert 'classes are never pooled' in str(e), str(e)

        # h. report content
        report = render_report(manifest, jobs)
        assert '## Matrix' in report
        assert 'time axis' in report and 'memory axis' in report
        assert b'\r' not in report.encode('utf-8')
        sec7763 = report.split('## Class `%s`' % C7763)[1].split('## Class')[0]
        regrow = [l for l in sec7763.splitlines()
                  if l.startswith('| regrow |')][0]
        tv = regrow.split('|')[2].strip()
        assert tv.startswith('insufficient data'), tv
        assert 'PASS' not in tv and 'FAIL' not in tv, tv
        sec9v45 = report.split('## Class `%s`' % C9V45)[1].split('## Class')[0]
        for l in sec9v45.splitlines():
            if l.startswith('|') and l.startswith(('| grow', '| large',
                                                   '| wild', '| phase')):
                cells = [c.strip() for c in l.split('|')]
                for idx in (2, 8):      # time verdict, memory verdict
                    assert cells[idx].startswith('insufficient data'), l
                    assert 'PASS' not in cells[idx] \
                        and 'FAIL' not in cells[idx], l

        # i. --check-report round-trip
        rf = pathlib.Path(td) / 'report.md'
        rf.write_text(report, encoding='utf-8', newline='\n')
        assert main(['--check-report', str(rf)]) == 0
        rf.write_text(report + 'extra line\n', encoding='utf-8', newline='\n')
        assert main(['--check-report', str(rf)]) != 0
        crlf = report.replace('\n', '\r\n', 1)
        rf.write_text(crlf, encoding='utf-8', newline='')
        assert main(['--check-report', str(rf)]) != 0
        assert json.loads((FIXTURES_RESULTS / PACK.MANIFEST_NAME)
                          .read_text(encoding='utf-8'))['dispatches'] == 14
    print('P626 results digest selftest OK')
    return 0


# ---------------------------------------------------------------------- CLI
def summary_csv(jobs):
    """One row per (job, scenario), in canonical job order."""
    rows = ['run_id,run_attempt,cpu_class,scenario,time_gm,time_low,time_high,'
            'time_valid,time_pass,memory_ratio,memory_delta_bytes,memory_pass']
    for j in CELLS.order_jobs(jobs):
        if j['status'] != 'VALID':
            continue
        assert ',' not in j['class_key'], j['class_key']
        for s in SCENARIOS:
            c = j['cells'][s]
            rows.append('%d,%d,%s,%s,%.6f,%.6f,%.6f,%s,%s,%.6f,%d,%s' % (
                j['run_id'], j['run_attempt'], j['class_key'], s,
                c['time_gm'], c['time_low'], c['time_high'],
                c['time_valid'], c['time_pass'], c['memory_ratio'],
                c['memory_delta_bytes'], c['memory_pass']))
    return '\n'.join(rows) + '\n'


def _write_report(path, text):
    blob = text.encode('utf-8')
    if b'\r' in blob:
        raise Invalid('report would contain a CR byte; refusing to write')
    pathlib.Path(path).write_bytes(blob)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description='P626 results digest: deterministic Markdown from a '
                    'packed package')
    ap.add_argument('--results', default=DEFAULT_RESULTS,
                    help='packed results dir (default: %(default)s)')
    ap.add_argument('--write-report', metavar='FILE')
    ap.add_argument('--check-report', metavar='FILE')
    ap.add_argument('--write-csv', metavar='FILE')
    ap.add_argument('--selftest', action='store_true')
    args = ap.parse_args(argv)
    try:
        if args.selftest:
            return selftest()
        if args.write_csv:
            with tempfile.TemporaryDirectory() as td:
                _manifest, jobs = load_jobs(args.results, pathlib.Path(td))
            _write_report(args.write_csv, summary_csv(jobs))
            return 0
        if args.write_report:
            with tempfile.TemporaryDirectory() as td:
                _manifest, jobs = load_jobs(args.results, pathlib.Path(td))
                text = render_report(_manifest, jobs)
            _write_report(args.write_report, text)
            return 0
        if args.check_report:
            fp = pathlib.Path(args.check_report)
            if not fp.is_file():
                print('P626 results digest: --check-report file does not '
                      'exist: %s' % args.check_report, file=sys.stderr)
                return 1
            with tempfile.TemporaryDirectory() as td:
                _manifest, jobs = load_jobs(args.results, pathlib.Path(td))
                text = render_report(_manifest, jobs)
            blob = text.encode('utf-8')
            disk = fp.read_bytes()
            if b'\r' in disk or disk != blob:
                print('P626 results digest: --check-report mismatch (CR '
                      'byte or byte difference)', file=sys.stderr)
                return 1
            sys.stdout.write(text)
            print('P626 results digest --check: PASS (%d jobs, %d valid, '
                  '%d void, report %d bytes)'
                  % (len(jobs), sum(1 for j in jobs if j['status'] == 'VALID'),
                     sum(1 for j in jobs if j['status'] == 'VOID'),
                     len(blob)))
            return 0
        # default: print the report
        with tempfile.TemporaryDirectory() as td:
            _manifest, jobs = load_jobs(args.results, pathlib.Path(td))
            text = render_report(_manifest, jobs)
        sys.stdout.write(text)
        return 0
    except (Void, Invalid) as e:
        print('P626 results digest: %s' % e, file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
