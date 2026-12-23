"""P647 series rules: which runs and hosts count, the estimator, the frozen
GO / NO-GO table of P641 section 5.5 and the report. Bound to p647_tools."""
import math
import pathlib
import re
import statistics
import tempfile
import types

# ---- preregistered constants (frozen before data) ----
M_MAX = 4                    # series dispatches: 3 to reach the host minimum, +1
MIN_AMD, MIN_AMD_CLASSES, MIN_INTEL = 8, 2, 2
LEDGER = 'dispatches.tsv'
OTHERS = ('wild', 'phase', 'regrow', 'grow1k', 'large')
# scenario: GO upper bound, NO-GO point (AMD)
TIME_AMD = {'grow64': (0.975, 0.985), 'growmix': (0.985, 0.995)}
TIME_AMD.update({s: (1.015, 1.015) for s in OTHERS})
INTEL_POINT = 1.010          # GO only, the five other scenarios
FOREIGN = 1.03               # threaded cells, AMD: GO upper, NO-GO point
PEAK_DROP = {'grow64': 55, 'growmix': 12}     # MiB, at least this much lower
RSS_SLACK = 1                                 # MiB, other scenarios, plus
SIDECAR = 8 / 4096      # the design's 8 KiB of sidecar per 4 MiB (design section 11)
WINDOW_JUDGE, WINDOW_MT = (0.99, 1.01), (0.98, 1.02)
MIB = 1 << 20


def bind(P):
    """The functions below, with the tool module's names."""
    T, Invalid, Void = P.T, P.Invalid, P.Void
    cells = [P.CASE_NAME[c] for c in P.CELLS]

    def pool(hosts, vendor):
        return [h for h in hosts if h['vendor'] == vendor]

    def ci(hosts, case, num, den):
        return T.geom_ci([math.exp(h['ratio'][case, num, den]) for h in hosts])

    def shortfall(hosts):
        amd, intel = pool(hosts, 'AMD'), pool(hosts, 'Intel')
        have = (len(amd), len({h['class'] for h in amd}), len(intel))
        need = (MIN_AMD, MIN_AMD_CLASSES, MIN_INTEL)
        return [('%s %d of %d' % (n, a, b)) for n, a, b in
                zip(('AMD hosts', 'AMD classes', 'Intel hosts'), have, need) if a < b]

    def validity(hosts):
        """ctl/f by pool and case, only where the pool carries a time rule."""
        out = []
        for vendor, cases, (lo, hi) in (
                ('AMD', P.SCENARIOS, WINDOW_JUDGE), ('Intel', OTHERS, WINDOW_JUDGE),
                ('AMD', cells, WINDOW_MT)):
            for c in cases:
                g = ci(pool(hosts, vendor), c, 'ctl', 'f')[0]
                out.append((vendor, c, g, lo <= g <= hi))
        return out

    def memory(hosts):
        """(scenario, key, worst delta in MiB, limit, ok) over every host."""
        out = []
        for s, drop in PEAK_DROP.items():
            worst = max(h['peak'][s, 'fr'] - h['peak'][s, 'f'] for h in hosts) / MIB
            out.append((s, 'peak', worst, -drop, worst <= -drop))
        for s in OTHERS:
            for key in ('peak', 'end'):
                worst, limit = max(
                    (((h[key][s, 'fr'] - h[key][s, 'f']) / MIB,
                      RSS_SLACK + SIDECAR * h[key][s, 'f'] / MIB) for h in hosts),
                    key=lambda x: x[0] - x[1])
                out.append((s, key, worst, limit, worst <= limit))
        return out

    def time_rules(hosts):
        """(label, ratio triple, go_ok, nogo)."""
        out = []
        amd, intel = pool(hosts, 'AMD'), pool(hosts, 'Intel')
        for s in P.SCENARIOS:
            r = ci(amd, s, 'fr', 'f')
            up, point = TIME_AMD[s]
            out.append(('AMD ' + s, r, r[2] <= up, r[0] > point))
        for s in OTHERS:
            r = ci(intel, s, 'fr', 'f')
            out.append(('Intel ' + s, r, r[0] <= INTEL_POINT, False))
        for c in cells:
            r = ci(amd, c, 'fr', 'f')
            out.append(('AMD ' + c, r, r[2] <= FOREIGN, r[0] > FOREIGN))
        return out

    def evaluate(hosts):
        """GO, NO-GO or UNDECIDED for a host set that meets the minimum."""
        if not all(v[3] for v in validity(hosts)):
            return 'UNDECIDED'
        t, m = time_rules(hosts), memory(hosts)
        if any(x[3] for x in t) or not all(x[4] for x in m):
            return 'NO-GO'
        return 'GO' if all(x[2] for x in t) else 'UNDECIDED'

    def decide(batches):
        """batches: the valid hosts of each series dispatch, in run-id order.
        Returns (status, number of dispatches used, hosts used)."""
        batches = batches[:M_MAX]
        hosts, first = [], None
        for n, batch in enumerate(batches, 1):
            hosts = hosts + batch
            if first is None:
                if n <= M_MAX - 1 and not shortfall(hosts):
                    first = n
                    verdict = evaluate(hosts)
                    if verdict != 'UNDECIDED':
                        return verdict, n, hosts
            else:       # the one extension batch: final
                verdict = evaluate(hosts)
                if verdict == 'UNDECIDED':
                    verdict = 'UNDECIDED (final): stays opt-in'
                return verdict, n, hosts
        if first is not None:
            return 'PENDING: dispatch one more batch (undecided)', len(batches), hosts
        if len(batches) >= M_MAX - 1:
            return ('UNDECIDED (final): host minimum not met: stays opt-in',
                    len(batches), hosts)
        return 'PENDING: dispatch one more batch (hosts)', len(batches), hosts

    def load_ledger(path):
        if not path.is_file():
            raise Invalid('missing ' + LEDGER)
        runs = {}
        for line in path.read_text(encoding='utf-8').splitlines():
            parts = line.split('\t')
            if len(parts) != 4 or not parts[0].isdigit() \
                    or not re.fullmatch('[0-9a-f]{40}', parts[1]):
                raise Invalid('%s line is not `id sha status title`: %r' % (LEDGER, line))
            run = int(parts[0])
            if run in runs:
                raise Invalid('%s lists run %d twice' % (LEDGER, run))
            if parts[2] != 'completed':
                raise Invalid('run %d is not completed; wait for it' % run)
            runs[run] = {'sha': parts[1], 'trial': parts[3].startswith('p647 trial')}
        return runs

    def load_package(results):
        """Void reasons never depend on a time or memory value."""
        results = pathlib.Path(results)
        errors = P.PKG.manifest_errors(results)
        if errors:
            raise Invalid('; '.join(errors))
        runs = load_ledger(results / LEDGER)
        series = sorted(r for r, v in runs.items() if not v['trial'])
        if not series:
            raise Invalid('no series dispatch in ' + LEDGER)
        counted = series[:M_MAX]
        commit = runs[counted[0]]['sha']
        jobs, reference = [], None
        with tempfile.TemporaryDirectory() as td:
            dirs = P.PKG.unpack(results, pathlib.Path(td))
            dirs.sort(key=lambda d: [int(x) for x in d.name.split('-')[1:]])
            for d in dirs:
                run, job, attempt = (int(x) for x in d.name.split('-')[1:])
                if run not in runs:
                    raise Invalid('packed run %d is not in %s' % (run, LEDGER))
                m = T.parse_machine_fields((d / 'machine.txt').read_text(encoding='utf-8'))
                if (m.get('run_id'), m.get('job'), m.get('run_attempt')) \
                        != (str(run), str(job), str(attempt)):
                    raise Invalid('machine.txt identity mismatch in ' + d.name)
                if runs[run]['trial'] != (m.get('trial') == 'true'):
                    raise Invalid('run %d: trial input and title disagree' % run)
                host, reason = None, None
                if attempt != 1:
                    reason = 're-run attempt %d: only attempt 1 is evidence' % attempt
                elif runs[run]['trial']:
                    reason = 'trial dispatch'
                elif run not in counted:
                    reason = 'beyond the cap of %d series dispatches' % M_MAX
                else:
                    try:
                        host, ident = P.load_job(d)
                    except (Void, Invalid) as e:
                        reason = str(e)
                if host:
                    if ident['commit'] != commit or runs[run]['sha'] != commit:
                        host, reason = None, 'not the series commit ' + commit
                    elif reference and ident != reference:
                        host, reason = None, ('tree, lock file or rustc differ from '
                                              'the first valid job')
                    else:
                        reference = ident
                jobs.append({'run': run, 'job': job, 'host': host, 'reason': reason})
        return {'jobs': jobs, 'commit': commit, 'series': counted,
                'trials': sorted(r for r, v in runs.items() if v['trial'])}

    def _r(r):
        return '%.4f [%.4f; %.4f]' % tuple(r)

    def render(pkg):
        batches = [[j['host'] for j in pkg['jobs'] if j['run'] == run and j['host']]
                   for run in pkg['series']]
        status, used, hosts = decide(batches)
        out = ['# P647 results (GENERATED by p647_tools.py from the packed records)', '',
               'Series commit %s. Series dispatches %d of at most %d; used by the '
               'decision: %d.' % (pkg['commit'], len(pkg['series']), M_MAX, used), '']
        out += ['- trial run, not evidence: %d' % r for r in pkg['trials']]
        out += ['- void: run %d job %d: %s' % (j['run'], j['job'], j['reason'])
                for j in pkg['jobs'] if j['reason'] and j['run'] in pkg['series']]
        classes = {}
        for h in hosts:
            classes[h['class']] = classes.get(h['class'], 0) + 1
        out += ['- hosts: ' + (', '.join('%s x%d' % x for x in sorted(classes.items()))
                               or 'none')]
        out += ['- host minimum missing: ' + (', '.join(shortfall(hosts)) or 'nothing'),
                '', '## Decision', '', status, '']
        if shortfall(hosts):
            return '\n'.join(out).rstrip('\n') + '\n'
        out += ['## Validity (ctl / f, geometric mean over the hosts of the pool)', '',
                '| pool | case | ratio | inside |', '|---|---|---|---|']
        out += ['| %s | %s | %.4f | %s |' % (v, c, g, 'yes' if ok else 'NO')
                for v, c, g, ok in validity(hosts)]
        out += ['', '## Time, fr / f (95 % interval over hosts)', '',
                '| pool and case | ratio | GO rule | NO-GO rule |', '|---|---|---|---|']
        out += ['| %s | %s | %s | %s |' % (label, _r(r), 'met' if go else 'not met',
                                           'HIT' if nogo else '-')
                for label, r, go, nogo in time_rules(hosts)]
        out += ['', '## Memory, fr - f (worst host, MiB)', '',
                '| scenario | RSS | worst delta | limit | ok |', '|---|---|---|---|---|']
        out += ['| %s | %s | %+.2f | %+.2f | %s |' % (s, k, w, lim, 'yes' if ok else 'NO')
                for s, k, w, lim, ok in memory(hosts)]
        out += ['', '## Reported without a verdict: threaded cells', '',
                '| pool | cell | f/mi | fr/mi | production/mi | f/production |',
                '|---|---|---|---|---|---|']
        for vendor in ('AMD', 'Intel'):
            for c in cells:
                out.append('| %s | %s | %s |' % (vendor, c, ' | '.join(
                    _r(ci(pool(hosts, vendor), c, n, d)) for n, d in
                    (('f', 'mi'), ('fr', 'mi'), ('production', 'mi'),
                     ('f', 'production')))))
        out += ['', '## Reported: peak RSS and CPU time, range of the host medians', '',
                '| case | arm | peak RSS, MiB | end RSS, MiB | CPU, ms |',
                '|---|---|---|---|---|']
        for c in list(P.SCENARIOS) + cells:
            for a in P.JUDGE_ARMS['mt' if c in cells else 'g1']:
                col = []
                for key, div in (('peak', MIB), ('end', MIB), ('cpu', 1)):
                    v = [h[key][c, a] / div for h in hosts if (c, a) in h[key]]
                    col.append('%.1f..%.1f' % (min(v), max(v)) if v else '-')
                out.append('| %s | %s | %s |' % (c, a, ' | '.join(col)))
        return '\n'.join(out) + '\n'

    def csv(pkg):
        out = ['run_id,job,cpu_class,case,num,den,ratio']
        for j in pkg['jobs']:
            h = j['host']
            for (c, n, d), v in sorted((h['ratio'] if h else {}).items()):
                out.append('%d,%d,%s,%s,%s,%s,%.6f' % (j['run'], j['job'], h['class'],
                                                       c, n, d, math.exp(v)))
        return '\n'.join(out) + '\n'

    def render_job(d):
        h, _ident = P.load_job(d)
        out = ['class: ' + h['class'], '| case | fr/f | ctl/f |', '|---|---|---|']
        out += ['| %s | %.4f | %.4f |' % (c, math.exp(h['ratio'][c, 'fr', 'f']),
                                         math.exp(h['ratio'][c, 'ctl', 'f']))
                for c in list(P.SCENARIOS) + cells]
        return '\n'.join(out) + '\n'

    return types.SimpleNamespace(
        ci=ci, shortfall=shortfall, validity=validity, memory=memory,
        time_rules=time_rules, evaluate=evaluate, decide=decide,
        load_package=load_package, render=render, csv=csv, render_job=render_job)
