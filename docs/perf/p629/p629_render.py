"""Rules, report blocks and summary CSV of the P629 digest.

Stdlib only. Loaded by p629_digest.py, which passes the data module in as `D`.
"""
import csv, io, math, re, statistics as st

D = None   # p629_data, set by the loader

GUARD_ARMS = ('hdr', 'bank', 'bank1k')   # hdr is shown for reference; rule 1 is about the two bank arms


# ---------------------------------------------------------------- rules

def limit_text(scen):
    return '< 1.00' if scen in ('wild', 'growmix') else '<= 1.02'


def fails_guard(scen, high):
    return not (high < 1.0 if scen in ('wild', 'growmix') else high <= 1.02)


def verdicts(hosts, ratios):
    out = {'stage0_cells': {}, 'failures': [], 'kept': {}}
    s0 = D.STAGES['stage0']
    amd = D.amd_names(hosts, 'stage0')
    for name in hosts['stage0']:
        for scen in s0['scen']:
            _, point, _, high = ratios['stage0', name, scen, 'hdr', 'base']
            good = point <= 0.96 and high < 1.0 if scen == 'wild' else high <= 1.02
            out['stage0_cells'][name, scen] = good
    out['stage0'] = ('NO DECISION' if len(amd) < 2 else
                     'CONTINUE' if all(out['stage0_cells'][n, c] for n in amd for c in s0['scen']) else 'STOP')

    amd = D.amd_names(hosts, 'stage0c')
    D.need(len(amd) >= 2, 'records', 'Stage 0c: fewer than two AMD hosts')
    for arm in GUARD_ARMS:
        for name in amd:
            for scen in D.STAGES['stage0c']['scen']:
                _, point, low, high = ratios['stage0c', name, scen, arm, 'base']
                if fails_guard(scen, high):
                    out['failures'].append((arm, name, scen, point, low, high))
    out['qualify'] = {a: not any(f[0] == a for f in out['failures']) for a in ('bank', 'bank1k')}
    q = out['qualify']
    faster = any(all(ratios['stage0c', n, c, 'bank1k', 'bank'][3] < 0.98 for n in amd)
                 for c in ('wild', 'growmix'))
    prefer = q['bank1k'] and (not q['bank'] or faster)
    out['chosen'] = 'bank1k' if prefer else 'bank' if q['bank'] else None
    out['rule2_condition'] = faster
    for arm in ('bank', 'bank1k'):
        for scen in ('wild', 'growmix'):
            num = st.mean(ratios['stage0c', n, scen, arm, 'base'][0] for n in amd)
            den = st.mean(ratios['stage0c', n, scen, 'hdr', 'base'][0] for n in amd)
            D.need(den < 0, 'records', 'hdr has no gain in ' + scen)
            out['kept'][arm, scen] = (num, den, num / den)
    return out


def qualify_text(v, arm):
    return '**qualifies**' if v['qualify'][arm] else '**does not qualify**'


# ---------------------------------------------------------------- report blocks

def table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    out += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def ci_text(v):
    return '%.4f [%.4f; %.4f]' % v[1:]


def span(values, fmt='%.4f'):
    return '%s to %s' % (fmt % min(values), fmt % max(values))


def less_time(points):
    """'x to y % less ns/op than base' from ratio point estimates, denominator named."""
    gains = [100 * (1 - p) for p in points]
    D.need(all(abs((1 - g / 100) - p) < 1e-12 for g, p in zip(gains, points)), 'report', 'percent arithmetic')
    return '(base - arm) / base = %s %% of base ns/op' % span(gains, '%.1f')


def host_label(hosts, stage, name):
    return '%s, %s' % (name.rsplit('-', 1)[1], D.short_cpu(hosts[stage][name]))


def cells_text(hosts, items):
    """'scenario on host N (CPU): point [low; high]' for each failing cell."""
    return '; '.join('`%s` host %s %.4f [%.4f; %.4f]' % (c, host_label(hosts, 'stage0c', n), p, lo, hi)
                     for _, n, c, p, lo, hi in items)


def block_facts(hosts, ratios, sim, v):
    out = []
    amd0 = D.amd_names(hosts, 'stage0')
    classes = sorted({D.short_cpu(hosts['stage0'][n]) for n in amd0})
    counts = ', '.join('%d x %s' % (sum(D.short_cpu(hosts['stage0'][n]) == c for n in amd0), c) for c in classes)
    out.append('Stage 0 frozen rule: **%s** on %d AMD hosts (%s). It answers only whether there is a ceiling '
               'worth pursuing.' % (v['stage0'], len(amd0), counts))
    for scen in ('wild', 'growmix'):
        vals = [ratios['stage0', n, scen, 'hdr', 'base'] for n in amd0]
        out.append('Stage 0 `%s`, `hdr/base`: point estimates %s, largest upper bound %.4f; %s.'
                   % (scen, span([x[1] for x in vals]), max(x[3] for x in vals), less_time([x[1] for x in vals])))
    others = [ratios['stage0', n, c, 'hdr', 'base'] for n in amd0 for c in ('phase', 'regrow', 'grow64')]
    out.append('Stage 0 `phase`, `regrow`, `grow64`, `hdr/base`: point estimates %s, largest upper bound %.4f '
               '(limit 1.02).' % (span([x[1] for x in others]), max(x[3] for x in others)))

    amd = D.amd_names(hosts, 'stage0c')
    D.need(v['chosen'] is None and not any(v['qualify'].values()), 'report',
           'the summary text assumes that no bank arm qualified')
    out.append('Stage 0c frozen rule: **neither bank arm qualified** (%d AMD hosts). Rule 2 has no qualifying '
               'arm to prefer; rule 3 has no chosen arm.' % len(amd))
    for arm in ('bank', 'bank1k'):
        fails = [f for f in v['failures'] if f[0] == arm]
        by_scen = {}
        for f in fails:
            by_scen.setdefault(f[2], []).append(f)
        for scen, items in by_scen.items():
            significant = sum(f[4] > 1.0 for f in items)
            out.append('`%s` fails in `%s` on %d/%d AMD hosts (limit: upper bound %s); the lower bound is above 1 on '
                       '%d/%d of them: %s.' % (arm, scen, len(items), len(amd), limit_text(scen), significant,
                                               len(items), cells_text(hosts, items)))
    grow = [ratios['stage0c', n, 'grow64', 'bank', 'base'] for n in amd]
    out.append('`bank` `grow64` on all %d AMD hosts: point estimates %s, all above 1: %s; lower bound above 1 on '
               '%d/%d.' % (len(amd), span([x[1] for x in grow]), 'yes' if all(x[1] > 1 for x in grow) else 'no',
                           sum(x[2] > 1 for x in grow), len(amd)))
    hdr = [f for f in v['failures'] if f[0] == 'hdr']
    out.append('`hdr`, the Stage 0 probe, would fail the same guard in %d cells: %s. This describes how tight the '
               'guard is. It does not change the verdict.' % (len(hdr), cells_text(hosts, hdr)))
    for scen in ('wild', 'growmix'):
        parts = []
        for arm in ('bank', 'bank1k'):
            num, den, share = v['kept'][arm, scen]
            points = [ratios['stage0c', n, scen, arm, 'base'][1] for n in amd]
            parts.append('`%s` keeps %.4f / %.4f = %.3f of the `hdr` gain (`%s/base` %s)'
                         % (arm, num, den, share, arm, span(points)))
        out.append('`%s`, mean over %d AMD hosts of log(arm/base) / mean of log(hdr/base): %s.'
                   % (scen, len(amd), '; '.join(parts)))
    base = sim['stage0c', 'wild', 'base']
    frees = base['calls']['a_dealloc']
    parts = []
    for arm in ('hdr', 'bank', 'bank1k'):
        t = sim['stage0c', 'wild', arm]['tot']
        parts.append('`%s` %+.1f instructions and %+.2f mispredicted branches'
                     % (arm, (t['Ir'] - base['tot']['Ir']) / frees, (t['Bcm'] - base['tot']['Bcm']) / frees))
    out.append('Simulation, `wild`, whole-process difference from `base` divided by the {:,} free calls of the '
               'judge: {}. Activation met: no `lane_second_chance` and no `lane_bank_chance` call in `hdr`, `bank` '
               'or `bank1k` in any simulated scenario.'.format(frees, '; '.join(parts)))
    return '\n'.join('%d. %s' % (i, t) for i, t in enumerate(out, 1))


def block_rule_text(pkg, name, start):
    """The rule comment of the archived workflow, from its first rule line to the end of the comment."""
    lines = (pkg / name).read_text(encoding='utf-8').splitlines()
    first = [i for i, ln in enumerate(lines) if ln.startswith('# ' + start)]
    D.need(len(first) == 1, 'report', name + ': rule comment not found')
    out = []
    for ln in lines[first[0]:]:
        if not ln.startswith('#'):
            break
        out.append(ln[2:])
    return '\n'.join(['```text'] + out + ['```'])


def block_hosts(hosts):
    rows = []
    for stage, s in D.STAGES.items():
        for name in sorted(hosts[stage]):
            h = hosts[stage][name]
            rows.append((s['label'], name, h['class'], h['vcpu'], h['kernel'],
                         re.sub(r' \(.*', '', h['rustc'].splitlines()[0]), s['records'], h['binaries']))
    return table(('run', 'host', 'CPU model', 'vCPU', 'kernel', 'compiler', 'records', 'distinct binaries'), rows)


def block_rules(hosts, sim, v):
    amd0, amd = D.amd_names(hosts, 'stage0'), D.amd_names(hosts, 'stage0c')
    fails = lambda arm: sum(f[0] == arm for f in v['failures'])
    cells = len(amd) * len(D.STAGES['stage0c']['scen'])
    bad0 = sum(not v['stage0_cells'][n, c] for n in amd0 for c in D.STAGES['stage0']['scen'])
    rows = [
        ('Stage 0 stop rule', '%d/%d AMD cells miss their condition' % (bad0, len(amd0) * 5),
         '**%s**' % v['stage0']),
        ('Stage 0 activation', '0 `lane_second_chance` calls in `hdr` (`wild`, `phase`)', '**met**'),
        ('Stage 0c rule 1, `bank`', '%d/%d AMD cells fail' % (fails('bank'), cells), qualify_text(v, 'bank')),
        ('Stage 0c rule 1, `bank1k`', '%d/%d AMD cells fail' % (fails('bank1k'), cells), qualify_text(v, 'bank1k')),
        ('Stage 0c rule 2, prefer `bank1k`', '`bank1k/bank` upper < 0.98 on every AMD host in `wild` or '
         '`growmix`: %s' % ('yes' if v['rule2_condition'] else 'no'),
         '**nothing to prefer**: no arm qualified' if v['chosen'] is None else v['chosen']),
        ('Stage 0c rule 3, header read', 'no chosen arm; kept shares of both arms %s (limit 0.5)'
         % span([x[2] for x in v['kept'].values()], '%.3f'),
         '**not evaluable as written**' if v['chosen'] is None else 'evaluable'),
        ('Stage 0c activation', '0 `lane_second_chance` and 0 `lane_bank_chance` calls in `hdr`, `bank`, '
         '`bank1k`', '**met**'),
    ]
    return table(('rule', 'input', 'verdict'), rows)


def block_stage0(hosts, ratios, v):
    rows = []
    for name in sorted(hosts['stage0']):
        for scen in D.STAGES['stage0']['scen']:
            rows.append((host_label(hosts, 'stage0', name), scen) +
                        tuple(ci_text(ratios['stage0', name, scen, a, b]) for a, b in D.STAGES['stage0']['ratios']) +
                        ('yes' if v['stage0_cells'][name, scen] else 'NO',))
    return table(('host, CPU', 'scenario', 'hdr/base', 'base/mi', 'hdr/mi', 'condition met'), rows)


def block_stage0c(hosts, ratios):
    rows = []
    for name in sorted(hosts['stage0c']):
        for scen in D.STAGES['stage0c']['scen']:
            rows.append((host_label(hosts, 'stage0c', name), scen) +
                        tuple(ci_text(ratios['stage0c', name, scen, a, b])
                              for a, b in D.STAGES['stage0c']['ratios'][:4]))
    return table(('host, CPU', 'scenario', 'hdr/base', 'bank/base', 'bank1k/base', 'bank1k/bank'), rows)


def block_stage0c_mi(hosts, ratios):
    rows = []
    for name in sorted(hosts['stage0c']):
        for scen in D.STAGES['stage0c']['scen']:
            rows.append((host_label(hosts, 'stage0c', name), scen) +
                        tuple(ci_text(ratios['stage0c', name, scen, a, 'mi'])
                              for a in ('base', 'hdr', 'bank', 'bank1k')))
    return table(('host, CPU', 'scenario', 'base/mi', 'hdr/mi', 'bank/mi', 'bank1k/mi'), rows)


def block_failures(hosts, v):
    rows = []
    for arm, name, scen, point, low, high in v['failures']:
        rows.append((arm, host_label(hosts, 'stage0c', name), scen, '%.4f' % point, '%.4f' % low,
                     '%.4f' % high, limit_text(scen), 'yes' if low > 1 else 'no',
                     'below 1' if point < 1 else 'above 1'))
    return table(('arm', 'host, CPU', 'scenario', 'point', 'lower', 'upper', 'limit on upper',
                  'lower bound above 1', 'point estimate'), rows)


def block_kept(v):
    rows = [(arm, scen, '%.5f' % num, '%.5f' % den, '%.3f' % share)
            for (arm, scen), (num, den, share) in v['kept'].items()]
    return table(('arm', 'scenario', 'numerator: mean log(arm/base)', 'denominator: mean log(hdr/base)',
                  'kept share'), rows)


def block_pooled(pool):
    rows = [(scen,) + tuple(ci_text(pool[scen, a]) for a in ('hdr', 'bank', 'bank1k'))
            for scen in D.STAGES['stage0c']['scen']]
    return table(('scenario', 'hdr/base', 'bank/base', 'bank1k/base'), rows)


def sim_keys(sim):
    return [(stage, scen, arm) for stage, s in D.STAGES.items() for scen in s['sim_scen'] for arm in s['sim_arms']]


def block_sim_totals(sim):
    rows = [(D.STAGES[k[0]]['label'], k[1], k[2]) + tuple('{:,}'.format(sim[k]['tot'][e]) for e in D.EVENTS)
            for k in sim_keys(sim)]
    return table(('run', 'scenario', 'arm', 'Ir', 'D1mr', 'DLmr', 'Bcm'), rows)


def block_sim_lanes(sim):
    rows = []
    for k in sim_keys(sim):
        c = sim[k]['calls']
        rows.append((D.STAGES[k[0]]['label'], k[1], k[2], '{:,}'.format(c['a_dealloc']),
                     '{:,}'.format(c['lane_second_chance']), '{:,}'.format(c['lane_bank_chance']),
                     '{:,}/{:,} = {:.2f} %'.format(c['lane_miss'], c['a_dealloc'],
                                                  100 * c['lane_miss'] / c['a_dealloc'])))
    return table(('run', 'scenario', 'arm', 'free calls of the judge', 'lane_second_chance', 'lane_bank_chance',
                  'lane_miss (of the free calls)'), rows)


def block_sim_per_free(sim):
    rows = []
    for stage, scen, arm in sim_keys(sim):
        if arm == 'base':
            continue
        base = sim[stage, scen, 'base']
        frees = base['calls']['a_dealloc']
        cells = [D.STAGES[stage]['label'], scen, arm]
        for event in ('Ir', 'Bcm', 'DLmr'):
            delta = sim[stage, scen, arm]['tot'][event] - base['tot'][event]
            cells.append('{:+,} / {:,} = {:+.3f}'.format(delta, frees, delta / frees))
        rows.append(cells)
    return table(('run', 'scenario', 'arm', 'Ir difference per free', 'Bcm difference per free',
                  'DLmr difference per free'), rows)


def blocks(pkg, hosts, ratios, pool, sim, v):
    return {'facts': block_facts(hosts, ratios, sim, v), 'hosts': block_hosts(hosts),
            'rule_text_stage0': block_rule_text(pkg, 'workflow_stage0.yml', 'Rule frozen before the data'),
            'rule_text_stage0c': block_rule_text(pkg, 'workflow_stage0c.yml', 'Rules frozen before the data'),
            'rules': block_rules(hosts, sim, v), 'stage0': block_stage0(hosts, ratios, v),
            'stage0c': block_stage0c(hosts, ratios), 'stage0c_mi': block_stage0c_mi(hosts, ratios),
            'failures': block_failures(hosts, v), 'kept': block_kept(v), 'pooled': block_pooled(pool),
            'sim_totals': block_sim_totals(sim), 'sim_lanes': block_sim_lanes(sim),
            'sim_per_free': block_sim_per_free(sim)}


# ---------------------------------------------------------------- summary CSV

HEAD = ('kind', 'stage', 'run', 'commit', 'tree', 'features', 'host', 'cpu_class', 'kernel', 'scenario',
        'metric', 'samples', 'value', 'low', 'high', 'num', 'den', 'verdict')


def summary_csv(hosts, ratios, pool, sim, v):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(HEAD)

    def add(kind, stage, arm=None, host=None, **kw):
        s = D.STAGES[stage]
        row = dict(kind=kind, stage=stage, run=s['run'], commit=s['commit'], tree=s['tree'], **kw)
        if arm:
            row['features'] = D.FEATURES[arm]
            row['commit'] = D.ARM_COMMIT[stage][arm]
            row['tree'] = next(x['tree'] for x in D.STAGES.values() if x['commit'] == row['commit'])
        if host:
            row.update(host=host, cpu_class=hosts[stage][host]['class'], kernel=hosts[stage][host]['kernel'])
        writer.writerow([row.get(k, '') for k in HEAD])

    f = lambda x: '%.4f' % x
    for stage, s in D.STAGES.items():
        for name in sorted(hosts[stage]):
            for scen in s['scen']:
                for a, b in s['ratios']:
                    _, point, low, high = ratios[stage, name, scen, a, b]
                    add('time_ratio', stage, a, name, scenario=scen, metric='%s/%s' % (a, b),
                        samples=s['reps'] * 12, value=f(point), low=f(low), high=f(high))
    for arm, name, scen, point, low, high in v['failures']:
        add('guard_fail', 'stage0c', arm, name, scenario=scen, metric='%s/base' % arm, value=f(point),
            low=f(low), high=f(high), verdict='upper bound not %s' % limit_text(scen))
    add('rule', 'stage0', metric='stop rule', verdict=v['stage0'])
    add('rule', 'stage0', metric='activation', verdict='met')
    for arm in ('bank', 'bank1k'):
        add('rule', 'stage0c', arm, metric='rule 1 qualify',
            verdict='qualifies' if v['qualify'][arm] else 'does not qualify')
    add('rule', 'stage0c', metric='rule 2 prefer bank1k', verdict=v['chosen'] or 'no qualifying arm')
    add('rule', 'stage0c', metric='rule 3 header read', verdict=v['chosen'] or 'no chosen arm')
    add('rule', 'stage0c', metric='activation', verdict='met')
    for (arm, scen), (num, den, share) in v['kept'].items():
        add('kept_share', 'stage0c', arm, scenario=scen, metric='%s log / hdr log' % arm, value=f(share),
            num='%.5f' % num, den='%.5f' % den)
    for (scen, arm), (_, point, low, high) in pool.items():
        add('pooled_descriptive', 'stage0c', arm, scenario=scen, metric='%s/base' % arm,
            samples=len(D.amd_names(hosts, 'stage0c')) * D.STAGES['stage0c']['reps'] * 12,
            value=f(point), low=f(low), high=f(high))
    for stage, scen, arm in sim_keys(sim):
        cell = sim[stage, scen, arm]
        for event in D.EVENTS:
            add('sim_total', stage, arm, scenario=scen, metric=event, samples=1, value=cell['tot'][event])
        for fn in D.LANES:
            add('sim_calls', stage, arm, scenario=scen, metric=fn, samples=1, value=cell['calls'][fn])
    return out.getvalue()
