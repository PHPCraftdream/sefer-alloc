"""Report blocks and summary CSV of the P630 digest.

Every ratio comes from the functions of the two frozen scripts, run on the packaged data.
Stdlib only. Loaded by p630_digest.py, which passes the data module in as `D`.
"""
import csv, datetime, io, math, re

D = None   # p630_data, set by the loader

LEVERS = ('w', 'c', 'd')
# Commit times (UTC) of the two commits that hold the later variants; `git show -s --format=%cI <sha>`.
W23_COMMIT = ('0334843ee', '2026-12-22T07:41:48Z')
C2_COMMIT = ('934baabbd', '2026-12-22T08:12:29Z')
DEPOT_CLASSES = 18   # depot.rs: classes 0..8 (16..192 B) and 8..18 (240..1024 B)


# ---------------------------------------------------------------- helpers

def table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    out += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def ci(v):
    return '%.4f [%.4f; %.4f]' % v


def numbered(items):
    return '\n'.join('%d. %s' % (i, t) for i, t in enumerate(items, 1))


def cpu(text):
    return re.sub(r'^AMD | \d+-Core Processor$', '', text)


def short(stage, name):
    return name[len(D.STAGES[stage]['prefix']):]


def label(hosts, stage, name):
    return '%s, %s' % (short(stage, name), cpu(hosts[stage][name]['class']))


def when(text):
    return datetime.datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ')


# ---------------------------------------------------------------- verdicts

def levers(out):
    """Stage 1 lever rules: target condition, guard and verdict, checked against the printed verdict."""
    lines, ns, _ = out['stage1']
    hosts, H = ns['CPU'], ns['H']
    v = lambda h, s, a: ns['host'](h, s, a, 'm')
    cls = ns['cls']
    res = {}
    z = cls('9V74') + cls('7763')
    res['w'] = (all(v(h, 'phase', 'w')[0] <= .97 and v(h, 'phase', 'w')[2] < 1 and v(h, 'wild', 'w')[2] < 1
                    for h in z), any(v(h, 'phase', 'w')[0] > .985 for h in z), ('wild', 'phase'),
                '`phase` <= 0.97 and upper bounds of `phase`, `wild` < 1.00 on every 9V74 and 7763 host',
                '`phase` > 0.985 on any of them')
    res['c'] = (all(v(h, 'regrow', 'c')[0] <= .94 for h in cls('9V45'))
                and all(v(h, 'regrow', 'c')[0] <= .97 for h in cls('9V74')),
                any(v(h, 'regrow', 'c')[0] > .97 for h in cls('9V45')), ('regrow',),
                '`regrow` <= 0.94 on every 9V45 host and <= 0.97 on every 9V74 host',
                '`regrow` > 0.97 on any 9V45 host')
    rss = max(ns['RSS'][h][s, 'd'] / ns['RSS'][h][s, 'm'] for h in H for s in D.SCEN)
    res['d'] = (all(v(h, s, 'd')[0] <= .97 for h in H for s in ('phase', 'wild')) and rss <= 1.02,
                any(v(h, 'phase', 'd')[0] > .98 and v(h, 'wild', 'd')[0] > .98 for h in H), ('wild', 'phase'),
                '`phase` and `wild` <= 0.97 on every AMD host, median peak RSS up by <= 2 %',
                '`phase` and `wild` both > 0.98 on any AMD host')
    verdicts = {}
    for lever, (cont, dead, targets, cont_text, dead_text) in res.items():
        guard = ns['guard'](lever, 'm', targets)
        verdict = 'DEAD' if dead else 'CONTINUE' if cont and guard == 'ok' else 'OPEN'
        printed = 'lever %s guard %s -> %s' % (lever, guard, verdict)
        D.need(printed in lines, 'report', 'lever %s: restated rule gives %r' % (lever, printed))
        verdicts[lever] = dict(cont=cont, dead=dead, guard=guard, verdict=verdict, cont_text=cont_text,
                               dead_text=dead_text, hosts=len(hosts))
    return verdicts, rss


def cells_above(ns, arm):
    """(class, scenario, point, upper) of every class cell whose upper bound against mimalloc is > 1.10."""
    out = []
    for c, hs in sorted(ns['C'].items()):
        for s in D.SCEN:
            r = ns['ratio'](hs, s, arm, 'mi')
            if r[2] > 1.10:
                out.append((c, s, r[0], r[2]))
    D.need(len(out) == ns['V'][arm], 'report', 'V(%s) differs from the cell list' % arm)
    return out


def cells_text(items):
    return ', '.join('`%s` on %s (%.3f, upper %.3f)' % (s, cpu(c), p, u) for c, s, p, u in items)


def cost(pkg):
    """Per-heap metadata of lever-d from the type definitions in the stage 2 patch."""
    patch = (pkg / 'source_stage2.patch').read_text(encoding='utf-8')
    for text in ('TCACHE_CAP: usize = 16;', 'TCACHE_CAP: usize = 64;', 'DEPOT_K_MAX: u8 = 8;',
                 'DEPOT_K_MAX: u8 = 1;', 'magazine grows 6664 -> 25480 B'):
        D.need(text in patch, 'report', 'stage 2 patch lacks %r' % text)
    classes = 6664 // (8 + 16 * 8)
    D.need(classes * (8 + 16 * 8) == 6664 and classes * (8 + 64 * 8) == 25480, 'report', 'magazine arithmetic')
    mag = (6664, 25480)
    depot = (8 * 16 * 8 * DEPOT_CLASSES, 1 * 64 * 8 * DEPOT_CLASSES)
    net = (mag[1] - mag[0]) + (depot[1] - depot[0])
    D.need(net == 9600, 'report', 'net per-heap arithmetic is %d' % net)
    return classes, mag, depot, net


# ---------------------------------------------------------------- report blocks

def block_facts(pkg, hosts, out, lev, rss1):
    ns = out['stage2'][1]
    cur, V, G = ns['cur'], ns['V'], ns['G']
    D.need(cur == 'dcw' and 'CHOICE: dcw' in out['stage2'][0], 'report', 'the summary text assumes the choice dcw')
    n_cells = len(ns['C']) * len(D.SCEN)
    items = ['**Choice by the frozen stage 2 rules: `dcw`** (64-slot magazine `d`, grouped free-list links `c2`, '
             'write prefetch of the next block `w3`). It is a candidate for implementation (task #572, feature '
             '`small-lane-batch`), not a G1 verdict; G1 comes from the P627 series. `production` is unchanged.',
             'V, the number of (AMD class, scenario) cells whose upper bound against mimalloc is above 1.10, falls '
             'from %d of %d for `k` to %d of %d for `dcw`. Remaining: %s.'
             % (V['k'], n_cells, V[cur], n_cells, cells_text(cells_above(ns, cur)))]
    single = {a: ns['adm'](a) for a in ('c2', 'w2', 'w3')}
    D.need(all(single.values()), 'report', 'the summary text assumes c2, w2, w3 are not admissible')
    items.append('`c2`, `w2` and `w3` alone are not admissible: each breaks the guard against `k` (%s failed '
                 'conditions). `dw` reaches the same V=%d; `dcw` replaced it because G fell from %.4f to %.4f, '
                 'by %.4f (the rule asks for at least 0.01).'
                 % (', '.join('`%s` %d' % (a, len(w)) for a, w in single.items()), V['dw'], G('dw'), G('dcw'),
                    G('dw') - G('dcw')))
    D.need(V['dw'] == V['dcw'] and G('dw') - G('dcw') >= .01, 'report', 'dw/dcw step')
    items.append('`dcw/k`, all AMD hosts pooled: %s.'
                 % ', '.join('`%s` %.4f' % (s, ns['ratio'](ns['AMD'], s, 'dcw', 'k')[0]) for s in D.SCEN))
    items.append('Stage 1, each lever against `m` (memo compare, then the compact bank): `w` **%s**, `c` **%s**, '
                 '`d` **%s**. Lane choice of the same run: `%s`, which stage 2 builds on.'
                 % (lev['w']['verdict'], lev['c']['verdict'], lev['d']['verdict'],
                    min((a for a in 'km' if out['stage1'][1]['q'][a]), key=out['stage1'][1]['sc'])))
    counts = ', '.join('%d x %s' % (len(v), cpu(c)) for c, v in sorted(ns['C'].items()))
    items.append('Stage 2 took two attempts of the same run. All AMD hosts of both are pooled: %s. The frozen '
                 'rules do not mention a second attempt (section 2.2).' % counts)
    later, high = attempt2_case(out)
    items.append('**The choice depends on pooling the two attempts.** On attempt 2 alone, which has the two CPU classes '
                 'the rule asks for, the same script chooses `%s`: `dcw` is then not admissible, on one condition only, '
                 'the pooled upper bound of `dcw/k` in `grow64`, %.4f against a limit of 1.015 (post hoc; section 2.2).'
                 % (later['cur'], high))
    rss = max(ns['R'][h][s, 'dcw'] / ns['R'][h][s, 'k'] for h in ns['AMD'] for s in D.SCEN)
    _, _, _, net = cost(pkg)
    items.append('Cost of `d`: %s B (%.1f KiB) more per-heap metadata, **not yet accepted by the owner**; `HeapCore` '
                 'itself grows by 18,816 B and its size pin moves from 9,472 B to 32 KiB (section 7). Median peak '
                 'RSS of `dcw` over median peak RSS of `k`, largest over hosts and scenarios: %.4f; `d/m` in stage 1: '
                 '%.4f.' % (format(net, ','), net / 1024, rss, rss1))
    return numbered(items)


def block_hosts(hosts):
    rows = []
    for stage, s in D.STAGES.items():
        for name in sorted(hosts[stage]):
            h = hosts[stage][name]
            rows.append((s['label'], name, D.attempt(name), cpu(h['class']), h['kernel'],
                         re.sub(r' \(.*', '', h['rustc'].splitlines()[0]), s['records'], h['binaries']))
    return table(('stage', 'host directory', 'attempt', 'CPU', 'kernel', 'compiler', 'records',
                  'distinct binaries'), rows)


def block_attempts(hosts, jobs, out):
    rows = []
    for j in sorted(jobs['stage2'], key=lambda j: (j['attempt'], j['job'])):
        if not j['job'].startswith('time'):
            continue
        number = int(re.search(r'\d+', j['job']).group())
        name = 'p571b-time-%d%s' % (number, '-a2' if j['attempt'] == '2' else '')
        built = 'Build =success' in j['steps']
        rows.append((j['attempt'], j['job'], cpu(hosts['stage2'][name]['class']) if built else
                     'not AMD: build and run skipped', j['started'][11:19], j['completed'][11:19]))
    first = out['attempt1']
    D.need(first[2] == 'NO DECISION: classes' and len(first[0]) == 1, 'report',
           'attempt 1 alone should stop at the host classes')
    return (table(('attempt', 'job', 'host CPU', 'started (UTC)', 'completed (UTC)'), rows)
            + '\n\n`frozen/an2.py` on the attempt 1 hosts alone prints one line and stops:\n\n```text\n%s\n%s\n```'
            % (first[0][0], first[2]))


def block_order(hosts, jobs):
    done = sorted(j['completed'] for j in jobs['stage1'] if j['job'].startswith('time')
                  and 'Build =success' in j['steps'])
    D.need(when(W23_COMMIT[1]) < when(done[0]), 'report', 'w2/w3 commit is not before the first stage 1 timing')
    D.need(when(C2_COMMIT[1]) > when(done[-1]), 'report', 'c2 commit is not after stage 1 timing')
    rows = [('`w2`, `w3` committed (`%s`)' % W23_COMMIT[0], W23_COMMIT[1][11:19]),
            ('first stage 1 timing job completed', done[0][11:19]),
            ('last stage 1 timing job completed', done[-1][11:19]),
            ('`c2` and the combinations committed (`%s`)' % C2_COMMIT[0], C2_COMMIT[1][11:19])]
    return table(('event, 2026-12-22', 'UTC'), rows)


def block_rule_text(pkg, name):
    """The comment block above `name:` in the archived workflow, verbatim."""
    out = []
    for ln in (pkg / name).read_text(encoding='utf-8').splitlines():
        if not ln.startswith('#'):
            break
        out.append(ln[2:])
    D.need(any(t.startswith('Rules frozen before this data') for t in out), 'report', name + ': no rule comment')
    return '\n'.join(['```text'] + out + ['```'])


def block_levers(out, lev):
    ns = out['stage1'][1]
    rows = [('lane `%s`' % a, 'upper bound against `base` < 1.00 in `wild`, `growmix` on every AMD host: %s'
             % ('yes' if all(ns['host'](h, s, a, 'base')[2] < 1 for h in ns['H'] for s in ('wild', 'growmix'))
                else 'no'), ns['guard'](a, 'base', ('wild', 'growmix')),
             '**%s**, pooled geomean %.4f' % ('qualifies' if ns['q'][a] else 'does not qualify', ns['sc'](a)))
            for a in 'km']
    for name, v in lev.items():
        rows.append(('lever `%s`' % name, 'CONTINUE needs %s: %s. DEAD if %s: %s'
                     % (v['cont_text'], 'met' if v['cont'] else 'not met', v['dead_text'],
                        'yes' if v['dead'] else 'no'), v['guard'], '**%s**' % v['verdict']))
    return table(('arm', 'target condition', 'guard', 'verdict'), rows)


def block_s1_hosts(hosts, out):
    ns = out['stage1'][1]
    rows = [(label(hosts, 'stage1', h), s) + tuple(ci(ns['host'](h, s, a, 'm')) for a in LEVERS)
            for h in sorted(ns['H']) for s in D.SCEN]
    return table(('host, CPU', 'scenario', 'w/m', 'c/m', 'd/m'), rows)


def block_s1_pooled(out):
    ns = out['stage1'][1]
    pairs = [(a, 'm') for a in LEVERS] + [(a, 'mi') for a in ('m',) + LEVERS]
    rows = [(s,) + tuple(ci(ns['pool'](s, a, b)) for a, b in pairs) for s in D.SCEN]
    return table(('scenario',) + tuple('%s/%s' % p for p in pairs), rows)


def block_s2_pooled(out, arms):
    ns = out['stage2'][1]
    rows = [(s,) + tuple(ci(ns['ratio'](ns['AMD'], s, a, 'k')) for a in arms) for s in D.SCEN]
    return table(('scenario',) + tuple('%s/k' % a for a in arms), rows)


def block_walk(out):
    ns = out['stage2'][1]
    rows = []
    for a in ns['ORDER']:
        why = ns['adm'](a) if a != 'k' else []
        line = [t for t in out['stage2'][0] if t.startswith('%-4s V=' % a)]
        D.need(len(line) == 1, 'report', 'no verdict line for ' + a)
        rss = max(ns['R'][h][s, a] / ns['R'][h][s, 'k'] for h in ns['AMD'] for s in D.SCEN)
        rows.append((a, ns['V'][a], '%.4f' % ns['G'](a), '%.4f' % rss,
                     'yes' if not why else 'no (%d conditions)' % len(why),
                     'yes' if 'current choice' in line[0] else ''))
    return table(('arm, in order of size of change', 'V', 'G', 'max RSS ratio to k', 'admissible',
                  'became current choice'), rows)


def block_why(hosts, out):
    ns = out['stage2'][1]
    rows = []
    for a in ns['ORDER'][1:]:
        why = ns['adm'](a)
        if not why:
            continue
        pooled = ', '.join('`%s` %.4f' % (s, ns['ratio'](ns['AMD'], s, a, 'k')[2])
                           for s in why if s in D.SCEN) or 'none'
        single = []
        for item in why:
            if '@' in item:
                D.need(not item.startswith('rss '), 'report', 'the table has no row for RSS failures')
                s, h = item.split('@')
                single.append('`%s` %s %.4f' % (s, short('stage2', h), ns['ratio']([h], s, a, 'k')[1]))
        rows.append((a, pooled, '; '.join(single)))
    return table(('arm', 'pooled upper bound above 1.015', 'host lower bound above 1.01 (scenario, host, bound)'),
                 rows)


def block_cells(out):
    ns = out['stage2'][1]
    rows = []
    for c, hs in sorted(ns['C'].items()):
        for s in D.SCEN:
            cells = []
            for a in ns['ORDER']:
                r = ns['ratio'](hs, s, a, 'mi')
                cells.append(('**%.3f/%.3f**' if r[2] > 1.10 else '%.3f/%.3f') % (r[0], r[2]))
            rows.append(['%s (%d hosts)' % (cpu(c), len(hs)), s] + cells)
    return table(('CPU class', 'scenario') + tuple(ns['ORDER']), rows)


def block_s2_hosts(hosts, out):
    ns = out['stage2'][1]
    rows = [(label(hosts, 'stage2', h),) + tuple(ci(ns['ratio']([h], s, 'dcw', 'k')) for s in D.SCEN)
            for h in sorted(ns['H'])]
    return table(('host, CPU',) + D.SCEN, rows)


def attempt2_case(out):
    """Stage 2 on attempt 2 alone: its namespace and the upper bound that disqualifies `dcw` there."""
    ns = out['attempt2'][1]
    D.need(ns['cur'] == 'dc' and ns['adm']('dcw') == ['grow64'], 'report', 'attempt 2 alone changed')
    return ns, ns['ratio'](ns['AMD'], 'grow64', 'dcw', 'k')[2]


def block_attempt2(out):
    lines, ns, stop = out['attempt2']
    D.need(stop is None, 'report', 'attempt 2 alone stopped: %s' % stop)
    keep = [lines[0]] + [t for t in lines if re.match(r'\S+ +V=\d', t) or t.startswith('CHOICE')]
    keep = [re.sub(r' NOT admissible \[.*\]', ' NOT admissible', t).rstrip() for t in keep]
    return ('```text\n' + '\n'.join(keep) + '\n```\n\nHere `dcw` fails one condition: pooled upper bound of `dcw/k` in '
            '`grow64` %.4f, limit 1.015.' % attempt2_case(out)[1])


def block_activation(sim, rows):
    return table(('stage', 'condition of the frozen rule text', 'observed', 'met'),
                 [(D.STAGES[s]['label'], c, v, 'yes') for s, c, v in rows])


def block_prefetchw(prefetchw):
    rows = [(D.STAGES[s]['label'], a, n) for s, counts in prefetchw.items() for a, n in counts.items()]
    return table(('stage', 'binary', '`prefetchw` instructions in the disassembly'), rows)


def sim_keys(sim):
    return [(stage, s, a) for stage, st in D.STAGES.items() for s in D.SIM_SCEN for a in st['sim_arms']]


def block_sim(sim):
    rows = []
    for k in sim_keys(sim):
        v = sim[k]
        rows.append((D.STAGES[k[0]]['label'], k[1], k[2]) + tuple('{:,}'.format(v['tot'][e]) for e in D.EVENTS)
                    + ('{:,}'.format(v['calls']['refill_magazine_miss']), '{:,}'.format(v['drain'])))
    return table(('stage', 'scenario', 'arm') + D.EVENTS + ('refill_magazine_miss calls', 'drain D1mr'), rows)


def block_cost(pkg):
    classes, mag, depot, net = cost(pkg)
    rows = [('magazines inside `HeapCore` (`Tcache`)', '%d classes x (8 + 16 x 8)' % classes,
             '%d classes x (8 + 64 x 8)' % classes, '{:,}'.format(mag[0]), '{:,}'.format(mag[1]),
             '{:+,}'.format(mag[1] - mag[0])),
            ('depot floor of the slot (`Depot::mags`)', '%d classes x 8 entries x 16 x 8' % DEPOT_CLASSES,
             '%d classes x 1 entry x 64 x 8' % DEPOT_CLASSES, '{:,}'.format(depot[0]), '{:,}'.format(depot[1]),
             '{:+,}'.format(depot[1] - depot[0])),
            ('both', '', '', '{:,}'.format(mag[0] + depot[0]), '{:,}'.format(mag[1] + depot[1]),
             '{:+,}'.format(net))]
    return table(('part', 'without lever-d', 'with lever-d', 'bytes without', 'bytes with', 'difference'), rows)


def blocks(pkg, hosts, jobs, out, sim, prefetchw, activation):
    lev, rss1 = levers(out)
    return {'facts': block_facts(pkg, hosts, out, lev, rss1), 'hosts': block_hosts(hosts),
            'attempts': block_attempts(hosts, jobs, out), 'order': block_order(hosts, jobs),
            'rule_text_stage1': block_rule_text(pkg, 'workflow_stage1.yml'),
            'rule_text_stage2': block_rule_text(pkg, 'workflow_stage2.yml'),
            'levers': block_levers(out, lev), 's1_hosts': block_s1_hosts(hosts, out),
            's1_pooled': block_s1_pooled(out),
            's2_pooled_a': block_s2_pooled(out, ('ctl', 'w3', 'w2', 'c2')),
            's2_pooled_b': block_s2_pooled(out, ('d', 'dw', 'dc', 'dcw')), 'walk': block_walk(out),
            'why': block_why(hosts, out), 'cells': block_cells(out), 's2_hosts': block_s2_hosts(hosts, out),
            'attempt2': block_attempt2(out), 'activation': block_activation(sim, activation),
            'prefetchw': block_prefetchw(prefetchw), 'sim': block_sim(sim), 'cost': block_cost(pkg)}


# ---------------------------------------------------------------- summary CSV

HEAD = ('kind', 'stage', 'attempt', 'host', 'cpu_class', 'scenario', 'metric', 'samples', 'value', 'low',
        'high', 'verdict')


def summary_csv(pkg, hosts, out, sim, prefetchw, activation):
    text = io.StringIO()
    writer = csv.writer(text, lineterminator='\n')
    writer.writerow(HEAD)

    def add(kind, stage, host=None, **kw):
        row = dict(kind=kind, stage=stage, **kw)
        if host:
            row.update(host=host, cpu_class=hosts[stage][host]['class'], attempt=D.attempt(host))
        writer.writerow([row.get(k, '') for k in HEAD])

    def ratio(kind, stage, metric, r, samples, host=None, **kw):
        add(kind, stage, host, metric=metric, samples=samples, value='%.4f' % r[0], low='%.4f' % r[1],
            high='%.4f' % r[2], **kw)

    for stage, s in D.STAGES.items():
        for metric, value in (('run', s['run']), ('commit', s['commit']), ('tree', s['tree']),
                              ('entry_point', 'examples/g1_wild_judge: GlobalAlloc methods of a static '
                               'SeferAlloc (not an installed global allocator)')):
            add('source', stage, metric=metric, value=value)
        for arm, features in s['features'].items():
            add('source', stage, metric='features of ' + arm, value=features)

    lev, _ = levers(out)
    one, two = out['stage1'][1], out['stage2'][1]
    for h in sorted(one['H']):
        for s in D.SCEN:
            for a, b in [(a, 'm') for a in LEVERS]:
                ratio('host_ratio', 'stage1', '%s/%s' % (a, b), one['host'](h, s, a, b), 12, h, scenario=s)
    for s in D.SCEN:
        for a, b in [(a, 'm') for a in LEVERS] + [(a, 'mi') for a in ('m',) + LEVERS]:
            ratio('pooled_ratio', 'stage1', '%s/%s' % (a, b), one['pool'](s, a, b), 12 * len(one['H']), scenario=s)
    for name, v in lev.items():
        add('rule', 'stage1', metric='lever %s (guard %s)' % (name, v['guard']), verdict=v['verdict'])
    for a in 'km':
        add('rule', 'stage1', metric='lane %s' % a, value='%.4f' % one['sc'](a),
            verdict='qualifies' if one['q'][a] else 'does not qualify')

    others = ('ctl',) + tuple(two['ORDER'][1:])
    for h in sorted(two['H']):
        for s in D.SCEN:
            for a in others:
                ratio('host_ratio', 'stage2', '%s/k' % a, two['ratio']([h], s, a, 'k'), 12, h, scenario=s)
    for s in D.SCEN:
        for a in others:
            ratio('pooled_ratio', 'stage2', '%s/k' % a, two['ratio'](two['AMD'], s, a, 'k'),
                  12 * len(two['AMD']), scenario=s)
        for c, hs in sorted(two['C'].items()):
            for a in two['ORDER']:
                r = two['ratio'](hs, s, a, 'mi')
                ratio('class_ratio', 'stage2', '%s/mi' % a, r, 12 * len(hs), scenario=s, cpu_class=c,
                      verdict='above 1.10' if r[2] > 1.10 else '')
    for a in two['ORDER']:
        add('rule', 'stage2', metric='V of ' + a, value=two['V'][a])
        add('rule', 'stage2', metric='G of ' + a, value='%.4f' % two['G'](a))
        add('rule', 'stage2', metric='admissible ' + a, verdict='no' if a != 'k' and two['adm'](a) else 'yes')
    add('rule', 'stage2', metric='choice', verdict=two['cur'])
    add('rule', 'stage2', metric='attempt 1 alone', verdict=out['attempt1'][2])
    add('post_hoc', 'stage2', metric='choice on attempt 2 alone', verdict=out['attempt2'][1]['cur'])
    for stage, condition, value in activation:
        add('activation', stage, metric=condition.replace('`', ''), value=value.replace('`', ''), verdict='met')
    for stage, counts in prefetchw.items():
        for arm, n in counts.items():
            add('prefetchw', stage, metric=arm, value=n)
    for stage, s, a in sim_keys(sim):
        v = sim[stage, s, a]
        for metric, value in [(e, v['tot'][e]) for e in D.EVENTS] + [('drain D1mr', v['drain'])] + \
                             [(f + ' calls', v['calls'][f]) for f in D.COUNTED]:
            add('sim', stage, scenario=s, metric='%s: %s' % (a, metric), samples=1, value=value)
    add('cost', 'stage2', metric='lever-d per-heap metadata, bytes', value=cost(pkg)[3])
    return text.getvalue()
