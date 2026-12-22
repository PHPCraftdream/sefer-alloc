"""Data side of the P630 digest: layout, loaders, oracles, simulation parser, frozen scripts.

Stdlib only. Loaded by p630_digest.py.
"""
import collections, contextlib, datetime, gzip, hashlib, io, json, pathlib, re, sys, tempfile

LINKS = range(1, 13)
SCEN = ('wild', 'growmix', 'phase', 'regrow', 'grow64', 'grow1k', 'large')
SIM_SCEN = ('wild', 'growmix', 'phase', 'regrow', 'grow64')
LANE = 'production free-lane-own-bank own-bank-compact'
MEMO = 'production free-lane-memo-bank own-bank-compact'

STAGES = {
    'stage1': {
        'label': 'Stage 1', 'run': '50997173174', 'prefix': 'p571-time-', 'records': 2016, 'reps': 3,
        'commit': '127117b5524169414d6b75d08e41f3cf933f127c',
        'tree': '98f76ec7665334bb1277b2426193409902035ee7',
        'arms': ('base', 'k', 'm', 'ctl', 'w', 'c', 'd', 'mi'), 'built': ('base', 'k', 'm', 'w', 'c', 'd'),
        'sim_arms': ('base', 'k', 'm', 'w', 'c', 'd'), 'frozen': 'an.py', 'verdict': 'verdict_stage1.txt',
        'features': {'base': 'production (built from f73d07fe5)', 'ctl': 'the base binaries run again',
                     'k': LANE, 'm': MEMO, 'w': MEMO + ' lever-w', 'c': MEMO + ' lever-c',
                     'd': MEMO + ' lever-d', 'mi': 'mimalloc (base binary)'},
    },
    'stage2': {
        'label': 'Stage 2', 'run': '51009166138', 'prefix': 'p571b-time-', 'records': 2520, 'reps': 3,
        'commit': '934baabbde9a2141f8cafa9caeed18de11bc4401',
        'tree': 'b6e1c44d5381262a408c75ff052b2632eba686a3',
        'arms': ('k', 'd', 'ctl', 'c2', 'w2', 'mi', 'w3', 'dc', 'dw', 'dcw'),
        'built': ('k', 'd', 'c2', 'w2', 'w3', 'dc', 'dw', 'dcw'),
        'sim_arms': ('k', 'w2', 'w3', 'c2', 'd', 'dcw'), 'frozen': 'an2.py', 'verdict': 'verdict_stage2.txt',
        'features': {'k': LANE, 'ctl': 'the k binaries run again', 'd': LANE + ' lever-d',
                     'c2': LANE + ' lever-c2', 'w2': LANE + ' lever-w2', 'w3': LANE + ' lever-w3',
                     'dc': LANE + ' lever-d lever-c2', 'dw': LANE + ' lever-d lever-w3',
                     'dcw': LANE + ' lever-d lever-c2 lever-w3', 'mi': 'mimalloc (k binary)'},
    },
}

COUNTED = ('a_dealloc', 'lane_second_chance', 'lane_bank_chance', 'refill_magazine_miss')
DRAIN = 'drain_nonempty_freelist_batch'
EVENTS = ('Ir', 'D1mr', 'D1mw', 'DLmr', 'Bcm')


class CheckError(Exception):
    def __init__(self, category, message):
        super().__init__('%s: %s' % (category, message))
        self.category = category


def need(cond, category, message):
    if not cond:
        raise CheckError(category, message)


def gz_text(path):
    return gzip.decompress(path.read_bytes()).decode('utf-8', 'replace')


def lf_bytes(path):
    data = path.read_bytes()
    return data if path.suffix == '.gz' else data.replace(b'\r\n', b'\n')


def attempt(name):
    return 2 if name.endswith('-a2') else 1


# ---------------------------------------------------------------- manifest

def manifest_files(pkg):
    skip = {'manifest.sha256.json', 'README.md', 'p630_digest.py', 'p630_data.py', 'p630_render.py',
            'p630_pack.py'}
    return {p.relative_to(pkg).as_posix(): p for p in sorted(pkg.rglob('*'))
            if p.is_file() and p.name not in skip and '__pycache__' not in p.parts}


def build_manifest(pkg):
    return {k: hashlib.sha256(lf_bytes(p)).hexdigest() for k, p in manifest_files(pkg).items()}


def check_manifest(pkg):
    want = json.loads((pkg / 'manifest.sha256.json').read_text(encoding='utf-8'))
    have = build_manifest(pkg)
    need(sorted(want) == sorted(have), 'manifest', 'file set differs: %s' % sorted(set(want) ^ set(have)))
    bad = [k for k in want if want[k] != have[k]]
    need(not bad, 'manifest', 'sha256 differs: %s' % bad)


def check_originals(pkg):
    """Every file kept whole must be byte-identical to the input file (text copies: up to line ends)."""
    originals = json.loads((pkg / 'originals.sha256.json').read_text(encoding='utf-8'))
    seen, whole = set(), 0
    stored = list((pkg / 'raw').rglob('*.gz')) + [p for p in (pkg / 'frozen').iterdir() if p.is_file()]
    for p in stored:
        if p.suffix == '.gz' and 'raw' in p.relative_to(pkg).parts:
            rel = p.relative_to(pkg / 'raw').as_posix()
            data = p.read_bytes()
            if rel not in originals:
                rel, data = rel[:-3], gzip.decompress(data)
        else:
            rel, data = p.relative_to(pkg).as_posix(), lf_bytes(p)
        need(rel in originals, 'originals', rel + ': no original recorded')
        seen.add(rel)
        if not rel.endswith('raw.jsonl'):
            need([len(data), hashlib.sha256(data).hexdigest()] == originals[rel], 'originals',
                 rel + ': differs from the input file')
            whole += 1
    need(seen == set(originals), 'originals', 'file set differs: %s' % sorted(seen ^ set(originals)))
    return whole, len(originals) - whole


# ---------------------------------------------------------------- timing data

def schedule(stage, scen):
    """(v, round, slot, layout) in the order the workflow's loop runs them."""
    arms = STAGES[stage]['arms']
    n = len(arms)
    for r in range(3):
        for k in range(12):
            for j in range(n):
                if stage == 'stage1':
                    a = arms[(r + k + j) % n] if k % 2 == 0 else arms[(r + k + n - j) % n]
                else:
                    a = arms[(r * 3 + k + j) % n] if k % 2 == 0 else arms[(r * 3 + k + n - j) % n]
                yield scen, a, r, k, (r * 5 + k) % 12 + 1


def load_host(pkg, stage, name, work):
    s = STAGES[stage]
    d = pkg / 'raw' / stage / 'time' / name
    where = '%s %s' % (stage, name)
    host = {k: gz_text(d / (k + '.txt.gz')).strip()
            for k in ('class', 'commit', 'status', 'kernel', 'rustc', 'lscpu')}
    need(host['commit'] == s['commit'], 'identity', where + ': commit.txt differs')
    need(host['status'] == '', 'identity', where + ': the measured tree was not clean')
    need('AMD' in host['class'], 'identity', where + ': not an AMD host')
    shas, names = [], []
    for line in gz_text(d / 'binaries.sha256.gz').splitlines():
        sha, binary = line.split()
        shas.append(sha)
        names.append(binary.lstrip('*'))
    need(sorted(names) == sorted('%s-%d' % (a, i) for a in s['built'] for i in LINKS)
         and len(set(shas)) == len(shas), 'identity', where + ': binaries are not one distinct file per '
         'built arm and link order')
    host['binaries'] = len(shas)
    records = [json.loads(ln) for ln in gz_text(d / 'raw.jsonl.gz').splitlines() if ln.strip()]
    need(len(records) == s['records'], 'records', '%s: %d records, %d expected'
         % (where, len(records), s['records']))
    want = [row for scen in ('wild', 'phase', 'regrow', 'growmix', 'grow64', 'grow1k', 'large')
            for row in schedule(stage, scen)]
    got = [(r['rec']['scenario'], r['v'], r['round'], r['slot'], r['layout']) for r in records]
    need(got == want, 'records', where + ': record order differs from the workflow schedule')
    for r in records:
        q = r['rec']
        need(q['arm'] == ('mi' if r['v'] == 'mi' else 'sefer') and q['seed'] == 1 and q['scale'] == 1
             and q['smaps_errors'] == 0 and q['ns_per_op'] > 0, 'records', where + ': record config')
        need(q['compact_prefix'] == {'effective_compact': True, 'payload_start_bytes': 8192}, 'records',
             where + ': not the production segment layout')
        need(work.setdefault(q['scenario'], (q['ops'], q['checksum'])) == (q['ops'], q['checksum']),
             'records', '%s %s: ops or checksum differ' % (where, q['scenario']))
    return host


def load_time(pkg, work):
    hosts = {}
    for stage, s in STAGES.items():
        names = sorted(p.name for p in (pkg / 'raw' / stage / 'time').iterdir())
        need(all(n.startswith(s['prefix']) for n in names), 'records', stage + ': unexpected host directory')
        hosts[stage] = {n: load_host(pkg, stage, n, work) for n in names}
    return hosts


def load_jobs(pkg, hosts):
    """GitHub job lists. A timing job that built is exactly one host directory of that attempt."""
    jobs = {}
    for stage in STAGES:
        rows = [ln.split('\t') for ln in (pkg / ('jobs_%s.tsv' % stage)).read_text(encoding='utf-8').splitlines()
                if ln]
        jobs[stage] = [dict(zip(('attempt', 'job', 'conclusion', 'started', 'completed', 'commit', 'steps'), r))
                       for r in rows]
        need(all(STAGES[stage]['commit'].startswith(j['commit']) for j in jobs[stage]), 'identity',
             stage + ' jobs: commit differs')
        built = sorted((int(j['attempt']), int(re.search(r'\d+', j['job']).group()))
                       for j in jobs[stage] if j['job'].startswith('time') and 'Build =success' in j['steps'])
        dirs = sorted((attempt(n), int(n[len(STAGES[stage]['prefix']):].split('-')[0])) for n in hosts[stage])
        need(built == dirs, 'identity', '%s: jobs that built %s differ from host directories %s'
             % (stage, built, dirs))
    return jobs


def utc(text):
    return datetime.datetime.strptime(text, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)


def check_attempts(pkg, jobs):
    """Which attempt the packaged simulations and the later artifact list belong to."""
    for stage in STAGES:
        sim_jobs = {j['attempt']: j for j in jobs[stage] if j['job'] == 'sim'}
        first = sim_jobs['1']
        for p in (pkg / 'raw' / stage / 'sim').glob('*.out.gz'):
            stamp = int.from_bytes(p.read_bytes()[4:8], 'little')
            need(utc(first['started']).timestamp() <= stamp <= utc(first['completed']).timestamp(), 'identity',
                 '%s sim %s: gzip time is outside the attempt 1 simulation job' % (stage, p.name))
    second = min(j['started'] for j in jobs['stage2'] if j['attempt'] == '2')
    listed = [ln.split() for ln in (pkg / 'frozen' / 'arts.txt').read_text(encoding='utf-8').splitlines() if ln]
    built = sorted('p571b-time-%s' % re.search(r'\d+', j['job']).group() for j in jobs['stage2']
                   if j['attempt'] == '2' and 'Build =success' in j['steps'])
    need(sorted(r[1] for r in listed) == sorted(built + ['p571b-sim']) and all(r[2] > second for r in listed),
         'identity', 'the artifact list is not exactly the artifacts of attempt 2')


# ---------------------------------------------------------------- simulation

def parse_callgrind(path):
    names, events, totals, desc, cur, callee, skip, npos = {}, None, None, [], None, None, False, 1
    own, calls = {}, collections.Counter()
    for ln in gz_text(path).split('\n'):
        if ln.startswith('desc:'):
            desc.append(ln)
        elif ln.startswith('events:'):
            events = ln.split()[1:]
        elif ln.startswith('positions:'):
            npos = len(ln.split()) - 1
        elif ln.startswith('totals:'):
            totals = [int(x) for x in ln.split()[1:]]
        elif ln.startswith(('fn=', 'cfn=')):
            m = re.match(r'(c?fn)=\((\d+)\)(?: (.*))?$', ln)
            if m.group(3):
                names[m.group(2)] = m.group(3)
            if m.group(1) == 'cfn':
                callee = m.group(2)
            else:
                cur = m.group(2)
        elif ln.startswith('calls='):
            calls[callee] += int(ln[6:].split()[0])
            skip = True
        elif ln and (ln[0].isdigit() or ln[0] in '+-*'):
            if skip:   # inclusive cost of the call above, not self cost
                skip = False
                continue
            row = own.setdefault(cur, [0] * len(events))
            for i, v in enumerate(ln.split()[npos:]):
                row[i] += int(v)
    sums = [sum(r[i] for r in own.values()) for i in range(len(events))]
    by_name = collections.Counter()
    for num, count in calls.items():
        by_name[names[num].split('::')[-1]] += count
    drain = sum(r[events.index('D1mr')] for n, r in own.items() if names[n].split('::')[-1] == DRAIN)
    symbols = {n.split('::')[-1] for n in names.values()}
    return events, sums, by_name, drain, symbols, ' '.join(desc), totals


def load_sim(pkg, work):
    sim, prefetchw = {}, {}
    for stage, s in STAGES.items():
        d = pkg / 'raw' / stage / 'sim'
        need(gz_text(d / 'commit.txt.gz').strip() == s['commit'], 'identity', stage + ' sim: commit.txt differs')
        prefetchw[stage] = {a: int(n) for a, n in
                            (ln.split() for ln in gz_text(d / 'prefetchw.txt.gz').splitlines())}
        for scen in SIM_SCEN:
            for arm in s['sim_arms']:
                stem, where = '%s-%s' % (scen, arm), '%s sim %s-%s' % (stage, scen, arm)
                events, sums, calls, drain, symbols, desc, totals = parse_callgrind(d / (stem + '.out.gz'))
                for text in ('I1 cache: 32768 B, 64 B, 8-way', 'D1 cache: 32768 B, 64 B, 8-way',
                             'LL cache: 524288 B, 64 B, 8-way'):
                    need(text in desc, 'sim', where + ': cache model is not ' + text)
                m = re.search(r'Collected : ([\d ]+)', gz_text(d / (stem + '.err.gz')))
                need(m is not None and sums == [int(x) for x in m.group(1).split()] == totals, 'sim',
                     where + ': parsed totals differ from the Collected or totals line')
                q = json.loads(gz_text(d / (stem + '.json.gz')))
                need((q['ops'], q['checksum']) == work[scen], 'sim', where + ': workload differs from timing')
                sim[stage, scen, arm] = {'tot': dict(zip(events, sums)), 'drain': drain,
                                         'calls': {f: calls[f] for f in COUNTED}, 'symbols': symbols}
    return sim, prefetchw


def check_activation(sim, prefetchw):
    """The activation conditions of both frozen rule texts. Returns report rows."""
    rows = []

    def add(stage, condition, value, ok):
        need(ok, 'activation', '%s: %s: %s' % (stage, condition, value))
        rows.append((stage, condition, value))

    def calls(stage, scen, arm, fn):
        return sim[stage, scen, arm]['calls'][fn]

    def drain(stage, arm):
        return sim[stage, 'regrow', arm]['drain']

    p = prefetchw['stage1']
    add('stage1', '`prefetchw` in `w` and `c`, absent in `m` (instructions in the binary)',
        'w %d, c %d, m %d' % (p['w'], p['c'], p['m']), p['w'] > 0 and p['c'] > 0 and p['m'] == 0)
    m, d = (calls('stage1', 'phase', a, 'refill_magazine_miss') for a in 'md')
    add('stage1', 'refill calls of `phase`: about 1.08 M, below 0.3 M in `d`',
        '`refill_magazine_miss` m {:,}, d {:,}'.format(m, d), 1.0e6 < m < 1.2e6 and d < 0.3e6)
    add('stage1', 'D1 read misses of the free-list drain fall in `c` in `regrow`',
        '`%s` self D1mr m %s, c %s' % (DRAIN, format(drain('stage1', 'm'), ','), format(drain('stage1', 'c'), ',')),
        0 < drain('stage1', 'c') < drain('stage1', 'm'))
    old = sum(calls('stage1', s, a, f) for s in SIM_SCEN for a in 'km'
              for f in ('lane_second_chance', 'lane_bank_chance'))
    add('stage1', '`lane_second_chance` and `lane_bank_chance` not called in `k` and `m`',
        '%d calls in 5 scenarios' % old, old == 0)
    p = prefetchw['stage2']
    with_it = ('w2', 'w3', 'c2', 'dw', 'dc', 'dcw')
    add('stage2', '`prefetchw` in `w2`, `w3`, `c2`, `dw`, `dc`, `dcw`, absent in `k` and `d`',
        ', '.join('%s %d' % (a, p[a]) for a in with_it + ('k', 'd')),
        all(p[a] > 0 for a in with_it) and p['k'] == 0 and p['d'] == 0)
    base = sim['stage2', 'phase', 'k']['tot']['Bcm']
    for arm in ('w2', 'w3'):
        got = sim['stage2', 'phase', arm]['tot']['Bcm']
        add('stage2', 'branch mispredictions of `phase` in `%s` within 10 %% of `k`' % arm,
            'Bcm %s / %s = %.4f' % (format(got, ','), format(base, ','), got / base), abs(got / base - 1) <= 0.10)
    return rows


# ---------------------------------------------------------------- frozen scripts

def unpack(pkg, stage, dest, keep=lambda name: True):
    for d in sorted((pkg / 'raw' / stage / 'time').iterdir()):
        if keep(d.name):
            (dest / d.name).mkdir(parents=True)
            for item in ('class.txt', 'raw.jsonl'):
                (dest / d.name / item).write_bytes(gzip.decompress((d / (item + '.gz')).read_bytes()))


def run_frozen(script, data_dir):
    """Run a frozen digest unchanged; return (printed lines, its namespace, exit message or None)."""
    out, argv, ns, stop = io.StringIO(), sys.argv, {'__name__': 'frozen'}, None
    sys.argv = [script.name, str(data_dir)]
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(script.read_text(encoding='utf-8'), script.name, 'exec'), ns)
    except SystemExit as e:
        stop = str(e.code)
    finally:
        sys.argv = argv
    return out.getvalue().splitlines(), ns, stop


def frozen(pkg):
    """Both frozen digests on the packaged data, plus stage 2 on one attempt at a time."""
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        for stage, s in STAGES.items():
            unpack(pkg, stage, tmp / stage)
            out[stage] = run_frozen(pkg / 'frozen' / s['frozen'], tmp / stage)
            need(out[stage][2] is None, 'frozen', '%s stopped: %s' % (s['frozen'], out[stage][2]))
        for i in (1, 2):
            unpack(pkg, 'stage2', tmp / ('attempt%d' % i), lambda n: attempt(n) == i)
            out['attempt%d' % i] = run_frozen(pkg / 'frozen' / 'an2.py', tmp / ('attempt%d' % i))
    return out


def check_verdicts(pkg, out):
    """The frozen scripts must print the stored verdict files line for line."""
    total = 0
    for stage, s in STAGES.items():
        want = (pkg / 'frozen' / s['verdict']).read_text(encoding='utf-8').splitlines()
        got = out[stage][0]
        for i, (g, w) in enumerate(zip(got, want)):
            need(g == w, 'frozen', '%s line %d: verdict file %r, frozen script now %r' % (s['verdict'], i + 1, w, g))
        need(len(got) == len(want), 'frozen', '%s: %d lines, verdict file has %d'
             % (s['frozen'], len(got), len(want)))
        total += len(got)
    return total


def check_sim_script(pkg, sim):
    """Recorded mismatch: sim.py looks for a symbol substring that no simulation output contains."""
    text = (pkg / 'frozen' / 'sim.py').read_text(encoding='utf-8')
    need("'drain_freelist' in n" in text, 'frozen', 'sim.py: drain pattern changed')
    hits = sorted({n for v in sim.values() for n in v['symbols'] if 'drain_freelist' in n})
    need(not hits, 'frozen', "sim.py pattern 'drain_freelist' matches %s" % hits)
