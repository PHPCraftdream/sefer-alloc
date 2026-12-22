"""Data side of the P629 digest: package layout, loaders, oracles, statistics, frozen digests.

Stdlib only. Loaded by p629_digest.py.
"""
import collections, contextlib, gzip, hashlib, io, json, math, os, pathlib, re
import runpy, statistics as st, sys, tempfile

T11 = 2.200985   # two-sided 95 % Student t, 11 degrees of freedom (12 link orders)
T59 = 2.001      # pooled description only, as written in frozen/pooled.py
LINKS = range(1, 13)

FEATURES = {
    'base': 'production',
    'hdr': 'production free-lane-header-owner',
    'bank': 'production free-lane-own-bank',
    'bank1k': 'production free-lane-own-bank own-bank-compact',
    'mi': 'production (same binary as base; the judge calls mimalloc)',
}
ARM_COMMIT = {'stage0': {}, 'stage0c': {}}   # filled below

STAGES = {
    'stage0': {
        'label': 'Stage 0', 'run': '50977295168',
        'commit': 'f73d07fe57500102a40288f9bab3fe3c6cce5d50',
        'tree': '780c48f1e14772cb83e23662a63ce81936a5be93',
        'prefix': 'p567-time-', 'records': 1080, 'reps': 6,
        'scen': ('wild', 'phase', 'growmix', 'regrow', 'grow64'),
        'arms': ('base', 'hdr', 'mi'),
        'ratios': (('hdr', 'base'), ('base', 'mi'), ('hdr', 'mi')),
        'sim_scen': ('wild', 'phase'), 'sim_arms': ('base', 'hdr'),
    },
    'stage0c': {
        'label': 'Stage 0c', 'run': '50984724482',
        'commit': '6ca69a35074a62b3281a0c68106d555d64add77f',
        'tree': '9a070a5634279fb6eebaa759ab12ffa2acc66c7f',
        'prefix': 'p567c-time-', 'records': 2100, 'reps': 5,
        'scen': ('wild', 'growmix', 'phase', 'regrow', 'grow64', 'grow1k', 'large'),
        'arms': ('base', 'hdr', 'bank', 'bank1k', 'mi'),
        'ratios': (('hdr', 'base'), ('bank', 'base'), ('bank1k', 'base'), ('bank1k', 'bank'),
                   ('base', 'mi'), ('hdr', 'mi'), ('bank', 'mi'), ('bank1k', 'mi')),
        'sim_scen': ('wild', 'growmix', 'phase'), 'sim_arms': ('base', 'hdr', 'bank', 'bank1k'),
    },
}
for _name, _stage in STAGES.items():
    for _arm in _stage['arms']:
        ARM_COMMIT[_name][_arm] = _stage['commit']
for _arm in ('base', 'hdr', 'mi'):   # Stage 0c built these two from the Stage 0 commit
    ARM_COMMIT['stage0c'][_arm] = STAGES['stage0']['commit']


class CheckError(Exception):
    def __init__(self, category, message):
        super().__init__('%s: %s' % (category, message))
        self.category = category


def need(cond, category, message):
    if not cond:
        raise CheckError(category, message)


def gz_text(path):
    return gzip.decompress(path.read_bytes()).decode('utf-8', 'replace')


def stored_bytes(path):
    data = path.read_bytes()
    return data if path.suffix == '.gz' else data.replace(b'\r\n', b'\n')


# ---------------------------------------------------------------- manifest

def manifest_files(pkg):
    skip = {'manifest.sha256.json', 'README.md', 'p629_digest.py', 'p629_data.py', 'p629_render.py',
            'p629_pack.py'}
    return {p.relative_to(pkg).as_posix(): p for p in sorted(pkg.rglob('*'))
            if p.is_file() and p.name not in skip and '__pycache__' not in p.parts}


def build_manifest(pkg):
    return {k: hashlib.sha256(stored_bytes(p)).hexdigest() for k, p in manifest_files(pkg).items()}


def check_manifest(pkg):
    want = json.loads((pkg / 'manifest.sha256.json').read_text(encoding='utf-8'))
    have = build_manifest(pkg)
    need(sorted(want) == sorted(have), 'manifest', 'file set differs: %s' % sorted(set(want) ^ set(have)))
    bad = [k for k in want if want[k] != have[k]]
    need(not bad, 'manifest', 'sha256 differs: %s' % bad)


def check_originals(pkg):
    """Every file kept whole must be byte-identical to the downloaded artifact file."""
    originals = json.loads((pkg / 'originals.sha256.json').read_text(encoding='utf-8'))
    seen, whole = set(), 0
    for p in (pkg / 'raw').rglob('*.gz'):
        rel = p.relative_to(pkg / 'raw').as_posix()
        data = p.read_bytes()
        if rel not in originals:
            rel = rel[:-3]
            data = gzip.decompress(data)
        need(rel in originals, 'originals', rel + ': no original recorded')
        seen.add(rel)
        if not rel.endswith('raw.jsonl'):
            need([len(data), hashlib.sha256(data).hexdigest()] == originals[rel], 'originals',
                 rel + ': differs from the artifact file')
            whole += 1
    need(seen == set(originals), 'originals', 'file set differs: %s' % sorted(seen ^ set(originals)))
    return whole, len(originals) - whole


# ---------------------------------------------------------------- timing data

def load_host(pkg, stage, name):
    s = STAGES[stage]
    d = pkg / 'raw' / stage / 'time' / name
    host = {k: gz_text(d / (k + '.txt.gz')).strip()
            for k in ('class', 'commit', 'status', 'kernel', 'rustc', 'lscpu')}
    where = '%s %s' % (stage, name)
    need(host['commit'] == s['commit'], 'identity', where + ': commit.txt differs')
    need(host['status'] == '', 'identity', where + ': the measured tree was not clean')
    host['vcpu'] = int(re.search(r'^CPU\(s\):\s+(\d+)', host['lscpu'], re.M).group(1))
    shas, names = [], []
    for line in gz_text(d / 'binaries.sha256.gz').splitlines():
        sha, binary = line.split()
        shas.append(sha)
        names.append(binary.lstrip('*'))
    sep = '' if stage == 'stage0' else '-'
    want = sorted('%s%s%d' % (a, sep, i) for a in s['arms'] if a != 'mi' for i in LINKS)
    need(sorted(names) == want and len(set(shas)) == len(shas), 'identity',
         where + ': binaries are not one distinct file per arm and link order')
    host['binaries'] = len(shas)
    records = [json.loads(ln) for ln in gz_text(d / 'raw.jsonl.gz').splitlines() if ln.strip()]
    need(len(records) == s['records'], 'records', '%s: %d records, %d expected'
         % (where, len(records), s['records']))
    cells, slots, work = collections.defaultdict(list), set(), {}
    for r in records:
        q = r['rec']
        key = (q['scenario'], r['v'], r['layout'])
        cells[key].append(q['ns_per_op'])
        slots.add((q['scenario'], r['v'], r['round'], r['slot']))
        need(r['layout'] == (r['round'] * 5 + r['slot']) % 12 + 1, 'records', where + ': link order schedule')
        need(q['arm'] == ('mi' if r['v'] == 'mi' else 'sefer') and q['seed'] == 1 and q['scale'] == 1
             and q['smaps_errors'] == 0 and q['ns_per_op'] > 0, 'records', '%s %s: config' % (where, key))
        need(q['compact_prefix'] == {'effective_compact': True, 'payload_start_bytes': 8192}, 'records',
             '%s %s: not the production segment layout' % (where, key))
        need(work.setdefault(q['scenario'], (q['ops'], q['checksum'])) == (q['ops'], q['checksum']),
             'records', '%s %s: ops or checksum differ' % (where, key))
    cell_keys = {(c, a, i) for c in s['scen'] for a in s['arms'] for i in LINKS}
    need(set(cells) == cell_keys and all(len(v) == s['reps'] for v in cells.values()), 'records',
         '%s: a cell is not %d records' % (where, s['reps']))
    need(len(slots) == len(records), 'records', where + ': a slot ran twice')
    host['cells'], host['work'] = dict(cells), work
    return host


def load_time(pkg, oracle):
    hosts = {}
    for stage, s in STAGES.items():
        hosts[stage] = {}
        for i in range(1, 7):
            name = s['prefix'] + str(i)
            host = load_host(pkg, stage, name)
            for scen, work in host['work'].items():
                need(oracle.setdefault(scen, work) == work, 'records',
                     '%s %s %s: workload differs between hosts or runs' % (stage, name, scen))
            hosts[stage][name] = host
    return hosts


def is_amd(host):
    return 'AMD' in host['class']


def amd_names(hosts, stage):
    return [n for n in sorted(hosts[stage]) if is_amd(hosts[stage][n])]


def short_cpu(host):
    return re.sub(r'^AMD | \d+-Core Processor$|^Intel\(R\) Xeon\(R\) ', '', host['class'])


def logs(host, scen, a, b):
    """Per link order: log of (median of the arm's records / median of the base arm's records)."""
    x = host['cells']
    return [math.log(st.median(x[scen, a, k]) / st.median(x[scen, b, k])) for k in LINKS]


def interval(values, t=T11):
    """(mean log, geometric mean, low, high) with a t interval on the logs."""
    m = st.mean(values)
    half = t * st.stdev(values) / math.sqrt(len(values))
    return m, math.exp(m), math.exp(m - half), math.exp(m + half)


def time_ratios(hosts):
    return {(stage, name, scen, a, b): interval(logs(host, scen, a, b))
            for stage, s in STAGES.items() for name, host in hosts[stage].items()
            for scen in s['scen'] for a, b in s['ratios']}


def pooled(hosts):
    """Descriptive: all AMD hosts x 12 link orders of Stage 0c in one interval."""
    names = amd_names(hosts, 'stage0c')
    return {(scen, a): interval([v for n in names for v in logs(hosts['stage0c'][n], scen, a, 'base')], T59)
            for scen in STAGES['stage0c']['scen'] for a in ('hdr', 'bank', 'bank1k')}


# ---------------------------------------------------------------- simulation

LANES = ('a_dealloc', 'lane_second_chance', 'lane_bank_chance', 'lane_miss')
EVENTS = ('Ir', 'D1mr', 'DLmr', 'Bcm')


def parse_callgrind(path):
    names, events, totals, desc, callee, skip, npos = {}, None, None, [], None, False, 1
    sums, calls = None, collections.Counter()
    for ln in gz_text(path).split('\n'):
        if ln.startswith('desc:'):
            desc.append(ln)
        elif ln.startswith('events:'):
            events = ln.split()[1:]
            sums = [0] * len(events)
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
        elif ln.startswith('calls='):
            calls[callee] += int(ln[6:].split()[0])
            skip = True
        elif ln and (ln[0].isdigit() or ln[0] in '+-*'):
            if skip:   # inclusive cost of the call above, not self cost
                skip = False
                continue
            for i, v in enumerate(ln.split()[npos:]):
                sums[i] += int(v)
    by_name = collections.Counter()
    for num, count in calls.items():
        by_name[names[num].split('::')[-1]] += count
    return events, sums, by_name, ' '.join(desc), totals


def load_sim(pkg, oracle):
    sim = {}
    for stage, s in STAGES.items():
        d = pkg / 'raw' / stage / 'sim'
        need(gz_text(d / 'commit.txt.gz').strip() == s['commit'], 'identity', stage + ' sim: commit.txt differs')
        for scen in s['sim_scen']:
            for arm in s['sim_arms']:
                stem, where = '%s-%s' % (scen, arm), '%s sim %s-%s' % (stage, scen, arm)
                events, sums, calls, desc, totals = parse_callgrind(d / (stem + '.out.gz'))
                for text in ('I1 cache: 32768 B, 64 B, 8-way', 'D1 cache: 32768 B, 64 B, 8-way',
                             'LL cache: 524288 B, 64 B, 8-way'):
                    need(text in desc, 'sim', where + ': cache model is not ' + text)
                m = re.search(r'Collected : ([\d ]+)', gz_text(d / (stem + '.err.gz')))
                need(m is not None and sums == [int(x) for x in m.group(1).split()] == totals, 'sim',
                     where + ': parsed totals differ from the Collected or totals line')
                q = json.loads(gz_text(d / (stem + '.json.gz')))
                need((q['ops'], q['checksum']) == oracle[scen], 'sim',
                     where + ': workload differs from the timing runs')
                sim[stage, scen, arm] = {'tot': dict(zip(events, sums)), 'calls': {f: calls[f] for f in LANES}}
    return sim


def check_activation(sim):
    """Frozen activation conditions: no chain-lane call in a new arm; the base arm does use the chain."""
    for (stage, scen, arm), v in sim.items():
        chain = v['calls']['lane_second_chance'], v['calls']['lane_bank_chance']
        where = '%s %s %s' % (stage, scen, arm)
        if arm == 'base':
            need(min(chain) > 0, 'activation', where + ': the base arm did not use the lookup chain')
        else:
            need(chain == (0, 0), 'activation', where + ': the new lane still calls the lookup chain')
        need(v['calls']['a_dealloc'] == sim[stage, scen, 'base']['calls']['a_dealloc'] > 0, 'activation',
             where + ': free count differs from the base arm')


# ---------------------------------------------------------------- frozen digests

def unpack(pkg, stage, dest):
    for name in sorted(p.name for p in (pkg / 'raw' / stage / 'time').iterdir()):
        d = dest / name
        d.mkdir(parents=True)
        for item in ('class.txt', 'raw.jsonl'):
            (d / item).write_bytes(gzip.decompress((pkg / 'raw' / stage / 'time' / name / (item + '.gz'))
                                                   .read_bytes()))


def run_script(script, args, cwd=None):
    out, argv, old = io.StringIO(), sys.argv, os.getcwd()
    sys.argv = [script.name] + args
    try:
        if cwd:
            os.chdir(cwd)
        with contextlib.redirect_stdout(out):
            runpy.run_path(str(script))
    finally:
        sys.argv = argv
        os.chdir(old)
    return out.getvalue().splitlines()


def frozen_outputs(pkg):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        unpack(pkg, 'stage0', tmp / 'time')
        unpack(pkg, 'stage0c', tmp / 'timec')
        return (run_script(pkg / 'frozen' / 'an.py', [str(tmp / 'time')]),
                run_script(pkg / 'frozen' / 'an_c.py', [str(tmp / 'timec')]),
                run_script(pkg / 'frozen' / 'pooled.py', [], cwd=tmp))


def compare_lines(label, got, want):
    for i, (g, w) in enumerate(zip(got, want)):
        need(g == w, 'frozen', '%s line %d: frozen digest says %r, this digest %r' % (label, i + 1, g, w))
    need(len(got) == len(want), 'frozen', '%s: %d lines, %d expected' % (label, len(got), len(want)))


def check_frozen(pkg, hosts, ratios, pool, verdicts):
    """The three frozen scripts, run on the packaged data, must print exactly what this digest computes."""
    an, an_c, pooled_out = frozen_outputs(pkg)
    cell = lambda key: '%.4f [%.4f; %.4f]' % ratios[key][1:]

    want = []
    for name in sorted(hosts['stage0']):
        want.append('===== %s %s' % (name, hosts['stage0'][name]['class']))
        for scen in STAGES['stage0']['scen']:
            text = ' | '.join('%s/%s %s' % (a, b, cell(('stage0', name, scen, a, b)))
                              for a, b in STAGES['stage0']['ratios'])
            want.append('%-8s %s %s' % (scen, text, 'ok' if verdicts['stage0_cells'][name, scen] else 'FAILS RULE'))
    want.append('AMD hosts %d -> %s' % (len(amd_names(hosts, 'stage0')), verdicts['stage0']))
    compare_lines('an.py', an, want)

    want = []
    for name in sorted(hosts['stage0c']):
        want.append('===== %s %s' % (name, hosts['stage0c'][name]['class']))
        for scen in STAGES['stage0c']['scen']:
            text = ' | '.join('%s/%s %s' % (a, b, cell(('stage0c', name, scen, a, b)))
                              for a, b in STAGES['stage0c']['ratios'][:4])
            mi = ' '.join('%s %.4f' % (a, ratios['stage0c', name, scen, a, 'mi'][1])
                          for a in ('base', 'hdr', 'bank', 'bank1k'))
            want.append('%-8s %s || /mi %s' % (scen, text, mi))
    want.append('AMD hosts %d' % len(amd_names(hosts, 'stage0c')))
    want.append('qualify %s -> chosen %s' % (verdicts['qualify'], verdicts['chosen']))
    for arm in ('bank', 'bank1k'):
        shares = {scen: round(verdicts['kept'][arm, scen][2], 3) for scen in ('wild', 'growmix')}
        want.append('%s kept share of the hdr gain %s' % (arm, shares))
    compare_lines('an_c.py', an_c, want)

    want = ['%-8s %s' % (scen, ' | '.join('%s %.4f [%.4f; %.4f]' % ((a,) + pool[scen, a][1:])
                                         for a in ('hdr', 'bank', 'bank1k')))
            for scen in STAGES['stage0c']['scen']]
    compare_lines('pooled.py', pooled_out, want)
    return len(an) + len(an_c) + len(pooled_out)
