#!/usr/bin/env python3
"""P651 results package and digest (task #590); used through p651_tools.py.
`B` below is the p651_tools module."""
import json
import pathlib
import re
import statistics

SCHEMA = 'p651-results-manifest.v1'
MANIFEST, LEDGER, PREREG = 'manifest.sha256.json', 'dispatches.tsv', 'prereg.json'
MIN_JOBS = 3
PREREG_DEFAULT = {'note': None, 'kind': 'runtime', 'os': None, 'target': [],
                  'target_ratio': 'head/base', 'target_bound': 1.00,
                  'others_bound': 1.015, 'memory': 'guard', 'max_runs': 2,
                  'class_warnings': False, 'seeded_control': None}
# O-8/O-9 fix (task #659): a prereg over seeded jobs must also name the exact
# workload seeds and the CPU classes it is judged on; one run only.
NEW_PREREG_KEYS = frozenset(('seeds', 'cpu_classes'))
# record counters that only say how long something took
TIMING_KEYS = re.compile(r'(_ns|_ms|ns_per_op|_rss|_kib)(_raw)?$|^faults$')


def archive_name(run, attempt, host):
    return 'p651-r%d-a%d-h%d.tar.gz' % (run, attempt, host)


def pack(B, art_root, out_dir):
    """One deterministic tar.gz per job directory; adds to an existing package."""
    pack_tools = B.P.PACK
    art_root, out_dir = pathlib.Path(art_root), pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mp = out_dir / MANIFEST
    archives = json.loads(mp.read_text(encoding='utf-8'))['archives'] \
        if mp.is_file() else {}
    jobs = sorted(d for d in art_root.iterdir() if (d / 'machine.txt').is_file())
    if not jobs:
        raise B.Invalid('no job directory under --art-root')
    for d in jobs:
        m = B.T.parse_machine_fields(
            (d / 'machine.txt').read_text(encoding='utf-8'))
        name = archive_name(int(m['run_id']), int(m['run_attempt']),
                            int(m['host']))
        if name in archives:
            raise B.Invalid('%s is already packed' % name)
        # EXTRA_JOB_FILES (task #668 exchange oracle.jsonl) are packed when
        # the job carries them
        blobs = {f: (d / f).read_bytes()
                 for f in B.JOB_FILES + B.EXTRA_JOB_FILES if (d / f).is_file()}
        big = [f for f, v in blobs.items() if len(v) >= pack_tools.MAX_UNCOMPRESSED]
        if big:
            raise B.Invalid('%s is above the packer limit' % big[0])
        blobs[pack_tools.MEMBERS_FILE] = ''.join(
            '%s  %s\n' % (pack_tools.sha256_hex(blobs[f]), f)
            for f in sorted(blobs)).encode('utf-8')
        pack_tools._write_tar(out_dir / name, blobs, sorted(blobs))
        archives[name] = pack_tools.sha256_hex((out_dir / name).read_bytes())
    B.write(mp, json.dumps({'schema': SCHEMA, 'archives': archives},
                           indent=1, sort_keys=True) + '\n')
    return len(jobs)


def load_prereg(B, results):
    path = results / PREREG
    if not path.is_file():
        return None
    given = json.loads(path.read_text(encoding='utf-8'))
    unknown = set(given) - set(PREREG_DEFAULT) - set(NEW_PREREG_KEYS)
    if unknown:
        raise B.Invalid('unknown prereg keys: %s' % ', '.join(sorted(unknown)))
    pre = dict(PREREG_DEFAULT, **given)
    if NEW_PREREG_KEYS & set(given):
        if not NEW_PREREG_KEYS <= set(given):
            raise B.Invalid('prereg.json: a seeded prereg needs seeds and '
                            'cpu_classes together')
        pre['seeds'] = B.spec_seeds(pre['seeds'])
        classes = pre['cpu_classes']
        if not isinstance(classes, list) or not classes or any(
                type(x) is not str or not x or x != x.strip() for x in classes) \
                or len(set(classes)) != len(classes):
            raise B.Invalid('prereg.json: cpu_classes must be a nonempty list '
                            'of distinct nonempty exact class strings')
        if 'max_runs' not in given:
            pre['max_runs'] = 1
        if type(pre['max_runs']) is not int or pre['max_runs'] != 1:
            raise B.Invalid('prereg.json: a seeded prereg counts exactly one '
                            'run; max_runs must be 1 (the seeded default)')
    if 'seeded_control' in given:
        if pre['seeded_control'] != 'job-geomean':
            raise B.Invalid("prereg.json: seeded_control must be "
                            "'job-geomean' when present")
        if 'seeds' not in pre:
            raise B.Invalid('prereg.json: seeded_control needs seeds')
    if pre['kind'] not in ('runtime', 'opt-in') \
            or pre['memory'] not in ('guard', 'reported') \
            or pre['target_ratio'] not in ('head/base', 'head/mi') \
            or not isinstance(pre['class_warnings'], bool) \
            or not pre['note'] or pre['os'] not in ('linux', 'windows'):
        raise B.Invalid('prereg.json: note, os, kind, memory or target_ratio')
    if pre['kind'] == 'opt-in' and ('target_bound' not in given
                                    or not pre['target']):
        raise B.Invalid('prereg.json: opt-in needs target and target_bound')
    return pre


def load_ledger(B, path):
    """run id -> {title}; the unedited `gh run list` output."""
    if not path.is_file():
        raise B.Invalid('missing %s in the results dir' % LEDGER)
    runs = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        parts = line.split('\t')
        if len(parts) != 4 or not parts[0].isdigit():
            raise B.Invalid('%s line is not `id sha status title`: %r'
                            % (LEDGER, line))
        runs[int(parts[0])] = {'status': parts[2], 'title': parts[3]}
    return runs


def load_package(B, results):
    """Void reasons never depend on a time result."""
    pack_tools = B.P.PACK
    results = pathlib.Path(results)
    man = json.loads((results / MANIFEST).read_text(encoding='utf-8'))
    on_disk = {p.name for p in results.glob('*.tar.gz')}
    if man['schema'] != SCHEMA or set(man['archives']) != on_disk:
        raise B.Invalid('manifest and archives do not match')
    packed = []
    for name, sha in man['archives'].items():
        if pack_tools.sha256_hex((results / name).read_bytes()) != sha:
            raise B.Invalid('archive %s sha256 mismatch' % name)
        data, _m, _t, _x = pack_tools._read_archive(results / name)
        m = B.T.parse_machine_fields(data['machine.txt'].decode('utf-8'))
        key = (int(m['run_id']), int(m['run_attempt']), int(m['host']))
        if name != archive_name(*key):
            raise B.Invalid('archive name %s does not match machine.txt' % name)
        packed.append((key, m.get('dispatch_note', ''), data))
    packed.sort(key=lambda p: p[0])
    pre = load_prereg(B, results)
    runs = load_ledger(B, results / LEDGER)
    notes = [n for _k, n, _d in packed if not n.startswith('trial')]
    note = pre['note'] if pre else (notes[0] if notes else None)
    series = sorted(r for r, v in runs.items()
                    if note and v['title'] == 'p651 ' + note
                    and not note.startswith('trial'))
    job_control = bool(pre and pre['seeded_control'])
    counted = series[:(pre or PREREG_DEFAULT)['max_runs']]
    for r in (series[:1] if job_control else series):
        if runs[r]['status'] != 'completed':
            raise B.Invalid('run %d is not completed; wait for it' % r)
    jobs, voids, reference, work = [], [], None, None

    def select_top_up():
        counts = {c: sum(j['cls'] == c for j in jobs)
                  for c in pre['cpu_classes']}
        eligible = bool(series) and any(n < MIN_JOBS for n in counts.values())
        second = series[1] if len(series) > 1 else None
        if eligible and second is not None:
            if runs[second]['status'] != 'completed':
                raise B.Invalid('run %d is not completed; wait for it'
                                % second)
            counted.append(second)
        return {'first': series[0] if series else None, 'counts': counts,
                'eligible': eligible, 'second': second}

    top_up = None
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        for (run, attempt, host), job_note, data in packed:
            if job_control and series and top_up is None and run > series[0]:
                top_up = select_top_up()
            label = 'run %d host %d' % (run, host)
            if run not in runs:
                raise B.Invalid('packed %s is not in %s' % (label, LEDGER))
            if runs[run]['title'] != 'p651 ' + job_note:
                raise B.Invalid('%s: dispatch note and title disagree' % label)
            d = pathlib.Path(td) / ('%d-%d-%d' % (run, attempt, host))
            d.mkdir()
            for f, blob in data.items():
                (d / f).write_bytes(blob)
            try:
                if attempt != 1:
                    raise B.Void('re-run attempt: only attempt 1 is evidence')
                if job_note.startswith('trial'):
                    raise B.Void('trial dispatch')
                if job_note != note:
                    raise B.Void('another decision: note %r' % job_note)
                if run not in counted:
                    if job_control and top_up is not None \
                            and run == top_up['second']:
                        raise B.Void('top-up refused: every preregistered '
                                     'CPU class completed at least 3 jobs '
                                     'in the first run')
                    raise B.Void('beyond the preregistered number of runs')
                j = B.load_job(d, job_control=job_control)
                key = {k: j['spec'][k] for k in B.SPEC_SERIES}
                key['seeds'] = j['spec'].get('seeds')
                key['order_schema'] = j['spec'].get('order_schema', B.LEGACY_ORDER_SCHEMA)
                seeds = B.spec_seeds(j['spec']['seeds']) \
                    if 'seeds' in j['spec'] else None
                if pre and 'seeds' in pre:
                    if seeds is None:
                        raise B.Void('the preregistered workload seeds are '
                                     'missing')
                    if seeds != pre['seeds']:
                        raise B.Void('not the preregistered workload seeds: %s'
                                     % seeds)
                if pre and key['os'] != pre['os']:
                    raise B.Void('not the preregistered system')
                if reference and key != reference:
                    raise B.Void('differs from the first valid job: ' + ', '.join(
                        k for k in key if key[k] != reference[k]))
                if work and j['work'] != work:
                    raise B.Void('ops or checksum differ from the first valid job')
                reference, work = key, j['work']
                j.update(run=run, host=host,
                         cls=B.T.parse_machine_class(
                             data['machine.txt'].decode('utf-8')))
                jobs.append(j)
            except (B.Void, B.Invalid) as e:
                voids.append('%s: %s' % (label, e))
    if pre and 'seeds' not in pre and any(
            'seeds' in j['spec'] for j in jobs):
        raise B.Invalid('a prereg without seeds cannot judge seeded jobs')
    if job_control and top_up is None:
        top_up = select_top_up()
    have = {k[0] for k, _n, _d in packed}
    return {'jobs': jobs, 'voids': voids, 'prereg': pre, 'note': note,
            'spec': jobs[0]['spec'] if jobs else None,
            'runs': counted, 'no_data': [r for r in series if r not in have],
            'top_up': top_up}


# ------------------------------------------------------------------ numbers
def pooled(B, jobs, scenario, pair):
    """Geometric mean of the job ratios over the anchor-valid jobs with the
    t interval over jobs; (None, 0) without one."""
    v = [j['direct'][scenario]['ratio'][pair][0] for j in jobs
         if j['direct'][scenario]['anchor_ok']]
    return (B.T.geom_ci(v) if v else None), len(v)


def _pooled(B, jobs, scenario, pair):
    ci, n = pooled(B, jobs, scenario, pair)
    if not n:
        return '-'
    return B.P._ci(ci) if n > 1 else '%.4f (1 job)' % ci[0]


def rules(pre, names):
    """(scenario, pair, bound, limit of the point) of every judged scenario."""
    for s in names:
        target = s in pre['target']
        if pre['kind'] == 'opt-in' and not target:
            continue
        pair = pre['target_ratio'] if target else 'head/base'
        bound = pre['target_bound'] if target else pre['others_bound']
        yield s, pair, bound, \
            bound if pre['kind'] == 'opt-in' else pre['others_bound']


def class_warnings(B, pkg):
    """CPU classes above a limit that the pool of all classes keeps. Printed
    only for a prereg with `class_warnings`; never changes the verdict."""
    out = []
    jobs = pkg['jobs']
    for s, pair, bound, worst in rules(pkg['prereg'], pkg['spec']['scenarios']):
        ci, n = pooled(B, jobs, s, pair)
        if n < MIN_JOBS or ci[0] > worst or ci[2] > bound:
            continue
        for c in sorted({j['cls'] for j in jobs}):
            own, k = pooled(B, [j for j in jobs if j['cls'] == c], s, pair)
            if k >= MIN_JOBS and own[0] > worst:
                out.append('- WARNING: %s, %s %s point %.4f above %.3f (%d jobs); '
                           'the pool keeps the limit' % (c, s, pair, own[0],
                                                         worst, k))
    return out


def seed_verdict(B, pkg):
    """(word, reasons) for a seeded prereg: the existing rule applied to each
    preregistered CPU class separately, with the memory rule only reported
    there; the memory guard is applied once across all classes. Any NO-GO
    dominates, GO only when every class passes; every class outcome is printed
    even when the overall word is already fixed. Breach lines belong to the
    global guard and are never repeated per class."""
    pre, jobs, spec = pkg['prereg'], pkg['jobs'], pkg['spec']
    one = {k: v for k, v in pre.items() if k != 'seeds'}
    one['memory'] = 'reported'
    out, bad, open_ = [], [], []
    for c in pre['cpu_classes']:
        word, why = verdict(B, {'prereg': one, 'spec': spec,
                                'jobs': [j for j in jobs if j['cls'] == c]})
        why = [r for r in why if not r.startswith('memory rule broken')]
        lines = ['%s: %s' % (c, word)] \
            + ['%s: %s' % (c, r) for r in why]
        out += lines
        if word == 'NO-GO':
            bad += lines
        elif word == 'UNDECIDED':
            open_ += lines
    # breaches of every valid job, required classes or not, listed once per
    # scenario in every outcome; under `guard` they decide, under
    # `reported` they never change the timing word
    breach = ['memory rule broken in %s (all classes)' % s
              for s in (spec['scenarios'] if jobs else [])
              if any(j['direct'][s]['breach'] for j in jobs)]
    if pre['memory'] == 'guard' and breach:
        return 'NO-GO', breach + out
    if bad:
        return 'NO-GO', breach + out
    if open_:
        return 'UNDECIDED', breach + out
    return 'GO', breach + out


def verdict(B, pkg):
    """(word, reasons) by the preregistered rule."""
    pre, jobs = pkg['prereg'], pkg['jobs']
    if pre and 'seeds' in pre:
        return seed_verdict(B, pkg)
    if not jobs:
        return 'UNDECIDED', ['no valid job']
    names = pkg['spec']['scenarios']
    missing = [s for s in pre['target'] if s not in names]
    if missing:
        raise B.Invalid('target scenario was not run: ' + ', '.join(missing))
    bad, open_, breach = [], [], []
    for s in names:
        if any(j['direct'][s]['breach'] for j in jobs):
            breach.append('memory rule broken in ' + s)
    for s, pair, bound, worst in rules(pre, names):
        ci, n = pooled(B, jobs, s, pair)
        if n < MIN_JOBS:
            open_.append('%s: %d anchor-valid jobs, %d needed' % (s, n, MIN_JOBS))
            continue
        if ci[0] > worst:
            bad.append('%s %s point %.4f above %.3f' % (s, pair, ci[0], worst))
        elif ci[2] > bound:
            open_.append('%s %s upper bound %.4f above %.3f'
                         % (s, pair, ci[2], bound))
    if breach and pre['memory'] == 'guard':
        bad += breach
    if bad:
        return 'NO-GO', bad + open_
    if open_:
        return 'UNDECIDED', open_
    return 'GO', breach


def _range(values, div):
    v = [x / div for x in values]
    return '%.1f' % statistics.median(v) if v else '-'


def _counter(jobs, scenario, key, arm):
    return [j['direct'][scenario]['median'][key][arm] for j in jobs
            if key in j['direct'][scenario]['median']]


def class_report(B, title, jobs, spec, job_control=False):
    names = spec['scenarios']
    out = ['## ' + title, '', '%d valid jobs.' % len(jobs), '',
           '| scenario | head/base per job (run.host) | head/base pooled '
           '| head/mi pooled | base/mi pooled | base_again/base pooled |',
           '|---|---|---|---|---|---|']
    for s in names:
        per = '<br>'.join('%d.%d %s%s' % (
            j['run'], j['host'], B.P._ci(j['direct'][s]['ratio']['head/base']),
            '' if j['direct'][s]['anchor_ok'] else ' (anchor failed, not pooled)')
            for j in jobs)
        out.append('| %s | %s | %s |' % (s, per, ' | '.join(
            _pooled(B, jobs, s, p) for p in
            ('head/base', 'head/mi', 'base/mi', 'base_again/base'))))
    seeds = B.spec_seeds(spec['seeds']) if spec.get('seeds') else None
    if seeds:
        if job_control:
            out += ['', 'Per-seed head/base, pooled over the jobs above (equal '
                    'weight per seed); under the seeded-control amendment the '
                    'control is the job-level base_again/base geometric mean '
                    'over seeds and rounds in [%.3f, %.3f], inclusive, and the '
                    'per-seed values decide nothing.' % B.SEED_CONTROL_WINDOW, '']
        else:
            out += ['', 'Per-seed head/base, pooled over the jobs above (equal '
                    'weight per seed, only jobs whose own control passed); the '
                    'control is the base_again/base point in [%.3f, %.3f], '
                    'inclusive per seed.' % B.SEED_CONTROL_WINDOW, '']
        out += ['| scenario | seed | head/base pooled | control ok |',
                '|---|---|---|---|'] if not job_control else \
            ['| scenario | seed | head/base pooled |', '|---|---|---|']
        for s in names:
            for seed in map(str, seeds):
                ok_jobs = jobs if job_control else \
                    [j for j in jobs
                     if j['direct'][s]['seed_anchor_ok'][seed]]
                pts = [j['direct'][s]['per_seed'][seed]['head/base'][0]
                       for j in ok_jobs]
                cell = '-' if not pts else \
                    (B.P._ci(B.T.geom_ci(pts)) if len(pts) > 1
                     else '%.4f (1 job)' % pts[0])
                if job_control:
                    # amendment: per-seed control decides nothing, so the
                    # per-seed table carries no control column
                    out.append('| %s | %s | %s |' % (s, seed, cell))
                else:
                    out.append('| %s | %s | %s | %d/%d |' % (
                        s, seed, cell, len(ok_jobs), len(jobs)))
        if job_control:
            # amendment: the seed-level control points are diagnostic only;
            # every job is listed, no filtering on a seed
            out += ['', 'Seed-level base_again/base control points per job '
                    '(run.host, diagnostic only; they decide nothing).', '',
                    '| scenario | seed | ' + ' | '.join(
                        '%d.%d' % (j['run'], j['host']) for j in jobs) + ' |',
                    '|---|---|' + '---|' * len(jobs)]
            lo, hi = B.SEED_CONTROL_WINDOW
            for s in names:
                for seed in map(str, seeds):
                    cells = ['%.4f%s' % (
                        j['direct'][s]['per_seed'][seed]['base_again/base'][0],
                        '' if lo <= j['direct'][s]['per_seed'][seed]
                        ['base_again/base'][0] <= hi else ' *')
                        for j in jobs]
                    out.append('| %s | %s | %s |' % (s, seed, ' | '.join(cells)))
            out += ['', '* outside [%.3f, %.3f]; diagnostic only.' % (lo, hi)]
    mib = B.T.MIB
    windows = spec['os'] == 'windows'
    columns = [('peak working set, MiB' if windows else 'peak RSS, MiB',
                'peak_rss', mib),
               ('end working set, MiB' if windows else 'end RSS, MiB',
                'end_rss', mib)]
    if windows:
        columns += [('peak commit, MiB', 'peak_commit', mib),
                    ('cycles, 10^6', 'cycles', 1e6)]
    columns += [('faults', 'faults', 1), ('kernel, ms', 'kernel_ms', 1),
                ('user, ms', 'user_ms', 1)]
    if not windows:
        columns.append(('THP peak, MiB', 'anon_huge_peak', mib))
    out += ['', 'Median over the jobs of the job medians.', '',
            '| scenario | arm | ' + ' | '.join(c[0] for c in columns) + ' |',
            '|---|---|' + '---|' * len(columns)]
    for s in names:
        for a in ('base', 'head', 'mi'):
            out.append('| %s | %s | %s |' % (s, a, ' | '.join(
                _range(_counter(jobs, s, key, a), div)
                for _n, key, div in columns)))
    out += ['', 'Slow launches (above %.2f x the median of job, scenario and arm).'
            % B.P.SLOW_FACTOR, '', '| scenario | ' + ' | '.join(B.ARMS) + ' |',
            '|---|' + '---|' * len(B.ARMS)]
    for s in names:
        col = []
        for a in B.ARMS:
            n, m = (sum(j['direct'][s]['slow'][a][i] for j in jobs) for i in (0, 1))
            col.append('%d/%d (%.1f %%)' % (n, m, 100 * n / m))
        out.append('| %s | %s |' % (s, ' | '.join(col)))
    return out + ['']


def _flat(value, prefix=''):
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            out.update(_flat(v, prefix + k + '.'))
        return out
    return {prefix[:-1]: value}


def activation(jobs):
    """Counters of the untimed `internals` builds that differ, first valid job;
    per workload seed when the diag rows carry one (a row is one (build,
    scenario, seed) cell, never overwritten)."""
    first = jobs[0]
    seeds = first['spec'].get('seeds') or None
    per_seed = bool(seeds)
    cells = {(r['build'], r['scenario'], r.get('seed')): r
             for r in first['diag']}
    out = ['## Activation evidence: untimed `internals` builds, one run each, '
           'first valid job', '',
           '| scenario | seed | counter | base | head |' if per_seed
           else '| scenario | counter | base | head |',
           '|' + '---|' * (5 if per_seed else 4)]
    for s in first['spec']['scenarios']:
        for seed in (seeds if per_seed else [None]):
            a, b = cells.get(('A', s, seed), {}), cells.get(('B', s, seed), {})
            lead = ('| %s | %s |' % (s, seed) if per_seed else '| %s |' % s)
            if not a.get('record') or not b.get('record'):
                errs = tuple(str(x.get('error', 'ok')).splitlines()[0]
                             .replace('|', '/') for x in (a, b))
                out.append(lead + ' (no record) | %s | %s |' % errs)
                continue
            x, y = _flat(a['record']), _flat(b['record'])
            diff = [k for k in sorted(set(x) | set(y))
                    if x.get(k) != y.get(k)
                    and not TIMING_KEYS.search(k.split('.')[-1])]
            out += [lead + ' %s | %s | %s |' % (k, x.get(k, '-'), y.get(k, '-'))
                    for k in diff] or [lead + ' (no counter differs) | | |']
    return out + ['']


def render(B, pkg):
    spec = pkg['spec']
    out = ['# P651 pair digest (GENERATED by p651_tools.py from the packed raw '
           'records)', '', 'Note: %s. Counted runs: %s.' % (
               pkg['note'] or '-', ', '.join(map(str, pkg['runs'])) or 'none')]
    if spec:
        out += ['', '- system: ' + spec['os'],
                '- base: %s (%s), features `%s`' % (
                    spec['base_ref'], spec['base_sha'], spec['base_features']),
                '- head: %s (%s), features `%s`' % (
                    spec['head_ref'], spec['head_sha'], spec['head_features'])]
    out += ['', '- valid jobs: %d' % len(pkg['jobs'])]
    out += ['- void: ' + v for v in pkg['voids']]
    out += ['- run without job data: %d' % r for r in pkg['no_data']]
    out += ['', 'A ratio below 1 means the first arm is faster. Per job: 95 % '
            'interval over twelve link orders; pooled: over jobs.', '']
    pre = pkg['prereg']
    amended = bool(pre and pre.get('seeded_control'))
    if amended:
        out += ['', 'Amended control (task #694): a scenario holds when the '
                'job base_again/base geometric mean over all seeds and rounds '
                'is in [%.3f, %.3f]. The per-seed values are printed and '
                'decide nothing.' % B.SEED_CONTROL_WINDOW]
        tu = pkg.get('top_up')
        if tu is not None:
            first_line = '- counted first run: %s' % (
                tu['first'] if tu['first'] is not None else 'none')
            if tu['first'] is None:
                tu_line = '- top-up: not evaluated: no first run'
            else:
                tu_line = '- top-up: %s' % (
                    'counted (run %s)' % tu['second']
                    if tu['second'] is not None and tu['eligible'] else
                    'refused: every preregistered CPU class completed at '
                    'least %d jobs in the first run' % MIN_JOBS
                    if not tu['eligible'] else
                    'eligible but no second run')
            out += [first_line,
                    '- first-run jobs per preregistered CPU class: %s' % (
                        ', '.join('%s: %d' % (c, n)
                                  for c, n in sorted(tu['counts'].items()))
                        or 'none'),
                    tu_line]
    if pre:
        word, why = verdict(B, pkg)
        rule = \
            ('Rule: kind %s, seeds %s, control base_again/base job geometric '
             'mean over all seeds and rounds in [%.3f, %.3f] inclusive, '
             'target %s (%s at most %.3f), others %.3f, memory %s, one run '
             'plus one optional top-up when a preregistered CPU class has '
             'fewer than %d completed jobs, judged per preregistered CPU '
             'class: %s. Pooling all classes is descriptive only.' % (
                 pre['kind'], ' '.join(map(str, pre['seeds'])),
                 B.SEED_CONTROL_WINDOW[0], B.SEED_CONTROL_WINDOW[1],
                 ', '.join(pre['target']) or 'none', pre['target_ratio'],
                 pre['target_bound'], pre['others_bound'], pre['memory'],
                 MIN_JOBS, ', '.join(pre['cpu_classes']))) \
            if amended else \
            ('Rule: kind %s, seeds %s, per-seed control base_again/base point '
             'in [%.3f, %.3f] inclusive, target %s (%s at most %.3f), others '
             '%.3f, memory %s, one run, judged per preregistered CPU class: '
             '%s. Pooling all classes is descriptive only.' % (
                 pre['kind'], ' '.join(map(str, pre['seeds'])),
                 B.SEED_CONTROL_WINDOW[0], B.SEED_CONTROL_WINDOW[1],
                 ', '.join(pre['target']) or 'none', pre['target_ratio'],
                 pre['target_bound'], pre['others_bound'], pre['memory'],
                 ', '.join(pre['cpu_classes']))) \
            if 'seeds' in pre else \
            ('Rule: kind %s, target %s (%s at most %.3f), others %.3f, '
             'memory %s, all valid jobs of all CPU classes.' % (
                 pre['kind'], ', '.join(pre['target']) or 'none',
                 pre['target_ratio'], pre['target_bound'],
                 pre['others_bound'], pre['memory']))
        out += ['## Verdict: ' + word, '', rule, '']
        out += ['- ' + w for w in why] + ([''] if why else [])
        warnings = class_warnings(B, pkg) \
            if pre['class_warnings'] and spec else []
        out += warnings + ([''] if warnings else [])
    jobs = pkg['jobs']
    if jobs:
        all_title = 'All CPU classes'
        if pre and 'seeds' in pre:
            all_title += ' (descriptive pooling; the verdict is per CPU class)'
        out += class_report(B, all_title, jobs, spec, job_control=amended)
        for c in sorted({j['cls'] for j in jobs}):
            out += class_report(B, c, [j for j in jobs if j['cls'] == c],
                                spec, job_control=amended)
        out += activation(jobs)
    return '\n'.join(out).rstrip('\n') + '\n'
