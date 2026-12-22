#!/usr/bin/env python3
"""P628 digest: phase timers and Callgrind simulation of sefer against mimalloc.

Stdlib only. Run from the repository root:

    python -B -I docs/perf/p628/p628_digest.py --check
    python -B -I docs/perf/p628/p628_digest.py --selftest
    python -B -I docs/perf/p628/p628_digest.py --write            # report blocks and CSV
    python -B -I docs/perf/p628/p628_digest.py --write-manifest
"""
import argparse, collections, contextlib, gzip, hashlib, io, json, math, pathlib, re
import runpy, shutil, statistics as st, sys, tempfile

REPORT = 'P628_G1_AMD_GAP_ATTRIBUTION_RESULTS.md'
SUMMARY = 'P628_G1_AMD_GAP_ATTRIBUTION_RESULTS_summary.csv'
TIME_COMMIT = '37222ba67a08d0ab2c5e55725cbe6b20319183e1'
SIM_COMMIT = '841f03f0d4a29e930bcc8ebefbdb827c02bac236'
FEATURES = 'production'
HOSTS = range(1, 7)
SCEN = ('wild', 'phase', 'regrow', 'burst')
SIM_SCEN = ('wild', 'phase', 'burst')
ARMS = ('sefer', 'mi')
BUCKETS = ('burst_alloc', 'burst_free', 'large_alloc', 'large_free', 'large_realloc',
           'small_realloc', 'teardown')
ROWS = ('wall',) + BUCKETS + ('rest', 'sampler', 'rest_ex', 'wall_ex')
ROW_NAMES = {'wall': 'whole run', 'rest': 'rest', 'sampler': 'sampler (inside rest)',
             'rest_ex': 'rest without sampler', 'wall_ex': 'whole run without sampler'}
T11 = 2.200985  # two-sided 95 % Student t, 11 degrees of freedom
CLASSES = (('AMD EPYC 7763 64-Core Processor', 'EPYC 7763'),
           ('Intel(R) Xeon(R) 6975P-C', 'Xeon 6975P-C'),
           ('INTEL(R) XEON(R) PLATINUM 8573C', 'Xeon 8573C'),
           ('Intel(R) Xeon(R) 6973P-C', 'Xeon 6973P-C'))
AMD = 'AMD EPYC 7763 64-Core Processor'

# (label, function suffix, source file suffix, line, events shown)
LINES = (
    ('memo compare (memo-hit path)', 'a_dealloc', 'free/dealloc_fast.rs', 41),
    ('kind byte read (memo-hit path)', 'a_dealloc', 'ptr/mod.rs', 1758),
    ('magazine-full compare (memo-hit path)', 'a_dealloc', 'free/dealloc_fast.rs', 90),
    ('own_cache compare', 'lane_second_chance', 'impl_group/hash.rs', 38),
    ('kind byte read', 'lane_second_chance', 'ptr/mod.rs', 1758),
    ('payload-start compare on the kind', 'lane_second_chance', 'free/dealloc_fast.rs', 177),
    ('magazine-full compare', 'lane_second_chance', 'free/dealloc_fast.rs', 213),
    ('bank compare', 'lane_bank_chance', 'impl_group/hash.rs', 115),
    ('kind byte read', 'lane_bank_chance', 'ptr/mod.rs', 1758),
    ('payload-start compare on the kind', 'lane_bank_chance', 'free/dealloc_fast.rs', 177),
    ('magazine-full compare', 'lane_bank_chance', 'free/dealloc_fast.rs', 213),
    ('magazine-empty compare', 'a_alloc', 'alloc/hot.rs', 204),
)
SOURCE_MARKERS = {
    ('free/dealloc_fast.rs', 41): 'memo_key != key',
    ('free/dealloc_fast.rs', 53): 'kind_byte_at(root)',
    ('free/dealloc_fast.rs', 90): 'cnt >= FREE_PARK_CAP[c]',
    ('free/dealloc_fast.rs', 176): 'kind_byte_at(root)',
    ('free/dealloc_fast.rs', 177): 'off < LANE_PS[kind]',
    ('free/dealloc_fast.rs', 213): 'cnt >= FREE_PARK_CAP[c]',
    ('impl_group/hash.rs', 38): 'cached_key == key',
    ('impl_group/hash.rs', 115): 'stored == !key',
    ('alloc/hot.rs', 204): 'cnt > 0',
    ('ptr/mod.rs', 1758): 'read_via_copy',
}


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
    skip = {'manifest.sha256.json', 'README.md', 'p628_digest.py'}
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


# ---------------------------------------------------------------- timing data

def load_host(pkg, h):
    d = pkg / 'raw' / 'time' / ('host%d' % h)
    host = {k: gz_text(d / (k + '.txt.gz')).strip() for k in ('class', 'kernel', 'rustc', 'lscpu')}
    shas = [ln.split()[0] for ln in gz_text(d / 'binaries.sha256.gz').splitlines() if ln.strip()]
    need(len(shas) == 12 and len(set(shas)) == 12, 'records', 'host%d: not 12 distinct binaries' % h)
    recs = [json.loads(ln) for ln in gz_text(d / 'raw.jsonl.gz').splitlines() if ln.strip()]
    need(len(recs) == 192, 'records', 'host%d: %d records, 192 expected' % (h, len(recs)))
    cells = collections.defaultdict(list)
    for r in recs:
        q = r['rec']
        cells[(q['scenario'], q['arm'], r['round'])].append(q)
    want = {(s, a, r) for s in SCEN for a in ARMS for r in range(12)}
    need(set(cells) == want, 'records', 'host%d: cell set differs' % h)
    need(all(len(v) == 2 for v in cells.values()), 'records', 'host%d: a cell is not 2 records' % h)
    for (s, a, r), v in cells.items():
        for q in v:
            where = 'host%d %s %s round %d' % (h, s, a, r)
            need(q['scale'] == 1 and q['seed'] == 1 and q['smaps_errors'] == 0, 'records', where + ': config')
            need(abs(q['ns_per_op'] * q['ops'] - (q['wall_ns'] - q['sampling_ns'])) < 0.001 * q['ops'],
                 'records', where + ': ns_per_op is not (wall - sampling) / ops')
    host['cells'] = cells
    return host


def check_workload(hosts):
    oracle = {}
    for h, host in hosts.items():
        for (s, a, r), v in host['cells'].items():
            for q in v:
                key = (q['ops'], q['checksum']) + tuple(q['prof'][b][1] for b in BUCKETS)
                need(oracle.setdefault(s, key) == key, 'records',
                     'host%d %s %s: ops, checksum or bucket counts differ' % (h, s, a))
    for s in ('wild', 'phase', 'burst'):
        need(oracle[s][2] > 0 and oracle[s][3] > 0, 'records', s + ': no bursts ran')
    need(oracle['regrow'][2 + BUCKETS.index('teardown')] > 0, 'records', 'regrow: no teardown ran')
    return oracle


def record_ms(q):
    ms = {b: q['prof'][b][0] / 1e6 for b in BUCKETS}
    ms['wall'] = q['wall_ns'] / 1e6
    ms['rest'] = ms['wall'] - sum(ms[b] for b in BUCKETS)
    ms['sampler'] = q['sampling_ns'] / 1e6
    ms['rest_ex'] = ms['rest'] - ms['sampler']
    ms['wall_ex'] = ms['wall'] - ms['sampler']
    ms['bursts'] = ms['burst_alloc'] + ms['burst_free']
    ms['large_rest'] = ms['large_alloc'] + ms['large_free'] + ms['large_realloc'] + ms['rest']
    ms['large_rest_ex'] = ms['large_rest'] - ms['sampler']
    ms['user'] = q['user_ms']
    ms['kernel'] = q['kernel_ms']
    return ms


def series(host, s, a, b):
    """Per link order (round) mean of the two records."""
    return [st.mean(record_ms(q)[b] for q in host['cells'][(s, a, r)]) for r in range(12)]


def mean(host, s, a, b):
    return st.mean(series(host, s, a, b))


def diff(host, s, b):
    return mean(host, s, 'sefer', b) - mean(host, s, 'mi', b)


def ratio(host, s, b):
    """(GM, low, high) of sefer/mi over the 12 link orders, or None."""
    se, mi = series(host, s, 'sefer', b), series(host, s, 'mi', b)
    if min(min(se), min(mi)) <= 0:
        return None
    v = [math.log(p / q) for p, q in zip(se, mi)]
    m = st.mean(v)
    half = T11 * st.stdev(v) / math.sqrt(12)
    return math.exp(m), math.exp(m - half), math.exp(m + half)


def present(host, s, b):
    return max(abs(mean(host, s, 'sefer', b)), abs(mean(host, s, 'mi', b))) >= 0.05


# ---------------------------------------------------------------- frozen digest cross-check

def check_frozen(pkg, hosts):
    with tempfile.TemporaryDirectory() as tmp:
        for h in HOSTS:
            d = pathlib.Path(tmp) / ('p565-%d' % h)
            d.mkdir()
            (d / 'class.txt').write_text(hosts[h]['class'] + '\n', encoding='utf-8')
            (d / 'raw.jsonl').write_text(gz_text(pkg / 'raw' / 'time' / ('host%d' % h) / 'raw.jsonl.gz'),
                                         encoding='utf-8')
        out, argv = io.StringIO(), sys.argv
        sys.argv = ['p565', tmp]
        try:
            with contextlib.redirect_stdout(out):
                runpy.run_path(str(pkg / 'p565_frozen_digest.py'))
        finally:
            sys.argv = argv
    h = s = None
    rows = 0
    for ln in out.getvalue().splitlines():
        if ln.startswith('===== '):
            h = int(ln.split()[1].split('-')[1])
        elif not ln.startswith('  '):
            s = ln.split()[0]
        else:
            left, right = ln.split('|')[0].split(), ln.split('|')[-1].split()
            b = left[0]
            got = (float(left[1]), float(left[2]), float(left[3]), float(right[-1]))
            d = diff(hosts[h], s, b)
            want = (mean(hosts[h], s, 'sefer', b), mean(hosts[h], s, 'mi', b), d, d / diff(hosts[h], s, 'wall'))
            need(all(abs(x - y) <= 0.0051 for x, y in zip(got, want)), 'frozen',
                 'host%d %s %s: frozen digest %s, this digest %s' % (h, s, b, got, want))
            rows += 1
    expected = sum(1 for h in HOSTS for s in SCEN for b in ('wall',) + BUCKETS + ('rest',)
                   if max(mean(hosts[h], s, 'sefer', b), mean(hosts[h], s, 'mi', b)) >= 0.05)
    need(rows == expected, 'frozen', 'frozen digest printed %d rows, %d expected' % (rows, expected))
    return rows


# ---------------------------------------------------------------- simulation

def parse_callgrind(path):
    names, files, fn, cur_file, skip, events, npos = {}, {}, None, None, False, None, 1
    agg = collections.defaultdict(lambda: [0] * 16)
    last = [0, 0]
    desc, totals = [], None
    for ln in gz_text(path).split('\n'):
        if ln.startswith('desc:'):
            desc.append(ln)
            continue
        if ln.startswith('events:'):
            events = ln.split()[1:]
            continue
        if ln.startswith('positions:'):
            npos = len(ln.split()) - 1
            continue
        if ln.startswith('totals:'):
            totals = [int(x) for x in ln.split()[1:]]
            continue
        m = re.match(r'(fl|fi|fe|cfi|cfl|cob|ob|fn|cfn)=\((\d+)\)(?: (.*))?$', ln)
        if m:
            kind, num, name = m.group(1), m.group(2), m.group(3)
            if kind in ('fn', 'cfn'):
                if name:
                    names[num] = name
                if kind == 'fn':
                    fn = names[num]
            elif kind in ('fl', 'fi', 'fe', 'cfi', 'cfl'):
                if name:
                    files[num] = name
                if kind in ('fl', 'fi', 'fe'):
                    cur_file = files[num]
            continue
        if ln.startswith('calls='):
            skip = True
            continue
        if ln and (ln[0].isdigit() or ln[0] in '+-*'):
            p = ln.split()
            for i in range(npos):
                t = p[i]
                if t == '*':
                    continue
                if t[0] in '+-':
                    last[i] += int(t)
                else:
                    last[i] = int(t, 0)
            if skip:  # inclusive cost of the call above, not self cost
                skip = False
                continue
            c = agg[(fn, cur_file, last[npos - 1])]
            for i, v in enumerate(p[npos:]):
                c[i] += int(v)
    return events, agg, desc, totals


def load_sim(pkg, oracle):
    d = pkg / 'raw' / 'sim'
    need(gz_text(d / 'commit.txt.gz').strip() == SIM_COMMIT, 'sim', 'commit.txt differs')
    sim = {}
    for s in SIM_SCEN:
        for a in ARMS:
            where = '%s-%s' % (s, a)
            events, agg, desc, totals = parse_callgrind(d / (where + '.out.gz'))
            caches = ' '.join(desc)
            for text in ('I1 cache: 32768 B, 64 B, 8-way', 'D1 cache: 32768 B, 64 B, 8-way',
                         'LL cache: 524288 B, 64 B, 8-way'):
                need(text in caches, 'sim', where + ': cache model is not ' + text)
            tot = {e: sum(v[i] for v in agg.values()) for i, e in enumerate(events)}
            err = gz_text(d / (where + '.err.gz'))
            m = re.search(r'Collected : ([\d ]+)', err)
            need(m is not None, 'sim', where + ': no Collected line')
            collected = [int(x) for x in m.group(1).split()]
            need([tot[e] for e in events] == collected == totals, 'sim',
                 where + ': parsed totals differ from the Collected or totals line')
            q = json.loads(gz_text(d / (where + '.json.gz')))
            need((q['ops'], q['checksum']) == oracle[s][:2], 'sim', where + ': workload differs from the timing runs')
            fns = collections.defaultdict(collections.Counter)
            lines = collections.defaultdict(collections.Counter)
            for (fn, f, line), v in agg.items():
                short = fn.split('::')[-1]
                for i, e in enumerate(events):
                    fns[short][e] += v[i]
                    lines[(short, f or '', line)][e] += v[i]
            sim[(s, a)] = {'tot': tot, 'fns': fns, 'lines': lines, 'sampler_ms': q['sampling_ns'] / 1e6}
    return sim


def line_cost(sim, s, fn, suffix, line):
    c = collections.Counter()
    for (f_fn, path, ln), v in sim[(s, 'sefer')]['lines'].items():
        if f_fn == fn and ln == line and path.endswith(suffix):
            c.update(v)
    return c


def check_lines(pkg, sim):
    text = (pkg / 'source_lines.txt').read_text(encoding='utf-8').splitlines()
    for (suffix, line), marker in SOURCE_MARKERS.items():
        hit = [t for t in text if t.split('\t')[0].endswith('%s:%d' % (suffix, line))]
        need(len(hit) == 1 and marker in hit[0], 'sim', '%s:%d is not %r' % (suffix, line, marker))
    for s in ('wild', 'phase'):
        for label, fn, suffix, line in LINES:
            c = line_cost(sim, s, fn, suffix, line)
            need(c['Dr'] + c['Bc'] > 0, 'sim', '%s %s %s: line did not execute' % (s, fn, label))
        for fn in ('lane_second_chance', 'lane_bank_chance'):
            read = line_cost(sim, s, fn, 'ptr/mod.rs', 1758)['Dr']
            used = line_cost(sim, s, fn, 'free/dealloc_fast.rs', 177)['Bc']
            need(read == used, 'sim', '%s %s: kind reads %d != kind compares %d' % (s, fn, read, used))


# ---------------------------------------------------------------- rules

def rule_rows(hosts):
    """Frozen rules of p565_frozen_digest.py. Each row: (rule, host, inputs, verdict, inputs_ex, verdict_ex)."""
    rows = []
    amd = [h for h in HOSTS if hosts[h]['class'] == AMD]
    need(len(amd) == 1, 'records', 'expected exactly one AMD host')
    a = amd[0]
    for h in HOSTS:
        if h == a:
            continue
        cells = []
        for key in ('large_rest', 'large_rest_ex'):
            intel = -diff(hosts[h], 'wild', key)
            red = -diff(hosts[a], 'wild', key)
            shift = intel - red
            cells += ['Intel %+.2f - AMD %+.2f = %+.2f ms' % (intel, red, shift),
                      'refuted' if shift < 10 else 'not refuted']
        rows.append(('1 zeroing', h) + tuple(cells))
    for h in HOSTS:
        host = hosts[h]
        wild, burst = ratio(host, 'wild', 'burst_free')[0], ratio(host, 'burst', 'burst_free')[0]
        cells = []
        for key in ('wall', 'wall_ex'):
            num, den = diff(host, 'wild', 'burst_free'), diff(host, 'wild', key)
            text = 'ratio wild %.3f, burst %.3f' % (wild, burst)
            bad = wild <= burst
            if h == a:
                need(den > 0, 'records', 'AMD wild gap is not positive')
                text = 'share %.2f/%.2f = %.3f (< 1/3 refutes); %s' % (num, den, num / den, text)
                bad = bad or num / den < 1 / 3
            cells += [text, 'refuted' if bad else 'not refuted']
        rows.append(('2 other segment', h) + tuple(cells))
    for h in HOSTS:
        host = hosts[h]
        bf, pb = ratio(host, 'burst', 'burst_free'), ratio(host, 'phase', 'bursts')
        text = ('burst_free in burst %.3f [%.3f; %.3f] (<= 1.03 and) phase bursts %.3f [%.3f; %.3f] (> 1.10)'
                % (bf + pb))
        verdict = 'refuted' if bf[0] <= 1.03 and pb[0] > 1.10 else 'not refuted'
        rows.append(('3 per-free cost', h, text, verdict, text, verdict))
    placed = [h for h in HOSTS if re.search(r'9V45|9V74', hosts[h]['class'])]
    need(not placed, 'records', 'a 9V45/9V74 host exists: rule 4 must be evaluated')
    rows.append(('4 placement', 0, 'no 9V45 or 9V74 host in the run', 'not evaluable',
                 'no 9V45 or 9V74 host in the run', 'not evaluable'))
    return rows


def hosts_of(hosts, cls):
    return [h for h in HOSTS if hosts[h]['class'] == cls]


def class_stats(hosts, hs, s, b):
    se = st.mean(mean(hosts[h], s, 'sefer', b) for h in hs)
    mi = st.mean(mean(hosts[h], s, 'mi', b) for h in hs)
    rs = [ratio(hosts[h], s, b) for h in hs]
    if any(r is None for r in rs):
        gm = None
    elif len(rs) == 1:
        gm = rs[0]
    else:
        gm = (math.exp(st.mean(math.log(r[0]) for r in rs)), min(r[0] for r in rs), max(r[0] for r in rs))
    return se, mi, se - mi, gm


# ---------------------------------------------------------------- rendering

def count_share(num, den):
    return '{:,}/{:,} = {:.1f} %'.format(num, den, 100 * num / den)


def table(head, rows):
    out = ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
    out += ['| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def share_text(num, den):
    if den <= 0:
        return '%.2f/%.2f (gap not positive)' % (num, den)
    return '%.2f/%.2f = %.0f %%' % (num, den, 100 * num / den)


def block_hosts(hosts):
    rows = []
    for h in HOSTS:
        x = hosts[h]
        cpus = re.search(r'^CPU\(s\):\s+(\d+)', x['lscpu'], re.M).group(1)
        rows.append((h, x['class'], cpus, x['kernel'], x['rustc'].splitlines()[0], 192))
    return table(('host', 'CPU model', 'vCPU', 'kernel', 'compiler', 'records'), rows)


def block_phase(hosts, s):
    rows = []
    for cls, short in CLASSES:
        hs = hosts_of(hosts, cls)
        gap = class_stats(hosts, hs, s, 'wall')[2]
        gap_ex = class_stats(hosts, hs, s, 'wall_ex')[2]
        for b in ROWS:
            if not any(present(hosts[h], s, b) for h in hs):
                continue
            se, mi, d, gm = class_stats(hosts, hs, s, b)
            if gm is None:
                r = '-'
            else:
                r = '%.3f [%.3f; %.3f]' % gm if len(hs) == 1 else '%.3f (hosts %.3f to %.3f)' % gm
            frozen = '-' if b in ('sampler', 'rest_ex', 'wall_ex') else share_text(d, gap)
            ex = '-' if b in ('wall', 'rest', 'sampler') else share_text(d, gap_ex)
            label = '%s (%d host%s)' % (short, len(hs), '' if len(hs) == 1 else 's')
            rows.append((label, ROW_NAMES.get(b, b), '%.2f' % se, '%.2f' % mi, '%+.2f' % d, r, frozen, ex))
    return table(('CPU class', 'phase', 'sefer ms', 'mi ms', 'sefer - mi ms', 'sefer/mi',
                  'share of gap, as frozen (ms/ms)', 'share of gap without sampler (ms/ms)'), rows)


def block_sampler(hosts):
    rows = []
    for h in HOSTS:
        for s in ('wild', 'phase'):
            host = hosts[h]
            se, mi = mean(host, s, 'sefer', 'sampler'), mean(host, s, 'mi', 'sampler')
            ex = ratio(host, s, 'wall_ex')
            huge = ['%.0f' % (st.median(q['anon_huge_peak'] for r in range(12) for q in host['cells'][(s, a, r)])
                              / 2 ** 20) for a in ARMS]
            rows.append((h, host['class'], s, huge[0], huge[1], '%.2f' % se, '%.2f' % mi, '%+.2f' % (se - mi),
                         share_text(se - mi, diff(host, s, 'wall')), '%+.2f' % diff(host, s, 'wall'),
                         '%+.2f' % diff(host, s, 'wall_ex'), '%.3f' % ratio(host, s, 'wall')[0],
                         '%.3f [%.3f; %.3f]' % ex))
    return table(('host', 'CPU model', 'scenario', 'huge pages sefer MiB', 'huge pages mi MiB', 'sampler sefer ms', 'sampler mi ms', 'sefer - mi ms',
                  'sampler part of the gap (ms/ms)', 'gap ms', 'gap without sampler ms',
                  'sefer/mi', 'sefer/mi without sampler'), rows)


def block_rules(hosts):
    rows = []
    for rule, h, text, verdict, text_ex, verdict_ex in rule_rows(hosts):
        label = 'all' if h == 0 else '%d, %s' % (h, hosts[h]['class'])
        rows.append((rule, label, text, '**%s**' % verdict, text_ex, verdict_ex))
    return table(('rule', 'host', 'inputs as frozen', 'verdict (frozen)',
                  'inputs without sampler', 'without sampler (post-hoc)'), rows)


def block_sim_totals(sim):
    rows = []
    for s in SIM_SCEN:
        for e in ('Ir', 'DLmr', 'Bcm'):
            se, mi = sim[(s, 'sefer')]['tot'][e], sim[(s, 'mi')]['tot'][e]
            rows.append((s, e, '{:,}'.format(se), '{:,}'.format(mi), '{:+,}'.format(se - mi), '%.3f' % (se / mi)))
    return table(('scenario', 'event', 'sefer', 'mi', 'sefer - mi', 'sefer/mi'), rows)


def block_sim_functions(sim):
    rows = []
    for s in ('wild', 'phase'):
        tot = sim[(s, 'sefer')]['tot']
        for fn in ('a_dealloc', 'lane_second_chance', 'lane_bank_chance', 'lane_miss', 'a_alloc'):
            c = sim[(s, 'sefer')]['fns'][fn]
            cells = [s, '`%s`' % fn, '{:,}'.format(c['Ir'])]
            for e in ('DLmr', 'Bcm'):
                cells.append(count_share(c[e], tot[e]))
            rows.append(cells)
    return table(('scenario', 'function (sefer)', 'Ir', 'DLmr (of the run total)', 'Bcm (of the run total)'), rows)


def block_sim_lines(sim):
    rows = []
    for s in ('wild', 'phase'):
        tot = sim[(s, 'sefer')]['tot']
        for label, fn, suffix, line in LINES:
            c = line_cost(sim, s, fn, suffix, line)
            name = suffix.split('/')[-1] if suffix != 'ptr/mod.rs' else 'core ptr/mod.rs'
            rows.append((s, '`%s`' % fn, label, '%s:%d' % (name, line), '{:,}'.format(c['Dr']),
                         '{:,}'.format(c['Bc']),
                         count_share(c['Bcm'], tot['Bcm']), count_share(c['DLmr'], tot['DLmr'])))
    return table(('scenario', 'function', 'what the line does', 'source line', 'Dr', 'Bc',
                  'Bcm (of the run total)', 'DLmr (of the run total)'), rows)


def block_facts(hosts, sim):
    a = [h for h in HOSTS if hosts[h]['class'] == AMD][0]
    x = hosts[a]
    out = []
    for s in ('wild', 'phase'):
        gap, gap_ex = diff(x, s, 'wall'), diff(x, s, 'wall_ex')
        out.append('EPYC 7763 `%s`, as the frozen digest counts it: sefer %.2f ms, mi %.2f ms, gap %.2f ms; '
                   '`rest` %s of it, `burst_alloc` %s, `burst_free` %s.'
                   % (s, mean(x, s, 'sefer', 'wall'), mean(x, s, 'mi', 'wall'), gap,
                      share_text(diff(x, s, 'rest'), gap), share_text(diff(x, s, 'burst_alloc'), gap),
                      share_text(diff(x, s, 'burst_free'), gap)))
        large = sum(diff(x, s, b) for b in ('large_alloc', 'large_free', 'large_realloc'))
        bursts = diff(x, s, 'burst_alloc') + diff(x, s, 'burst_free')
        out.append('The same run without the sampler: gap %.2f ms; `burst_alloc` + `burst_free` %s, '
                   'large blocks %+.2f ms, `rest` %+.2f ms, teardown %+.2f ms. Sampler: sefer %.2f ms, mi %.2f ms.'
                   % (gap_ex, share_text(bursts, gap_ex), large, diff(x, s, 'rest_ex'), diff(x, s, 'teardown'),
                      mean(x, s, 'sefer', 'sampler'), mean(x, s, 'mi', 'sampler')))
    for s in ('wild', 'phase'):
        out.append('EPYC 7763 `%s`: of the frozen `rest` difference, the sampler is %s.'
                   % (s, share_text(diff(x, s, 'sampler'), diff(x, s, 'rest'))))
    for s in ('wild', 'phase'):
        se, mi = sim[(s, 'sefer')]['tot'], sim[(s, 'mi')]['tot']
        out.append('Simulation, `%s`: Bcm sefer %.2f M against mi %.2f M; DLmr %.2f M against %.2f M; '
                   'Ir %.0f M against %.0f M.'
                   % (s, se['Bcm'] / 1e6, mi['Bcm'] / 1e6, se['DLmr'] / 1e6, mi['DLmr'] / 1e6,
                      se['Ir'] / 1e6, mi['Ir'] / 1e6))
    for s in ('wild', 'phase'):
        tot = sim[(s, 'sefer')]['tot']
        cost = [(line_cost(sim, s, fn, suffix, line), label, fn, suffix, line) for label, fn, suffix, line in LINES]
        compares = [x for x in cost if x[3] != 'ptr/mod.rs']
        top = max(compares, key=lambda x: x[0]['Bcm'])
        reads = sum(x[0]['DLmr'] for x in cost if x[3] == 'ptr/mod.rs' and x[2].startswith('lane_'))
        out.append('Simulation lines, sefer `%s`: the listed compares hold Bcm %s; the largest is the %s in '
                   '`%s` with %s. The two kind byte reads in the lane functions hold DLmr %s.'
                   % (s, count_share(sum(x[0]['Bcm'] for x in compares), tot['Bcm']), top[1], top[2],
                      count_share(top[0]['Bcm'], tot['Bcm']), count_share(reads, tot['DLmr'])))
    return '\n'.join('%d. %s' % (i, text) for i, text in enumerate(out, 1))


def blocks(hosts, sim):
    b = {'facts': block_facts(hosts, sim), 'hosts': block_hosts(hosts)}
    for s in SCEN:
        b['phase_' + s] = block_phase(hosts, s)
    b.update({'sampler': block_sampler(hosts), 'rules': block_rules(hosts),
              'sim_totals': block_sim_totals(sim), 'sim_functions': block_sim_functions(sim),
              'sim_lines': block_sim_lines(sim)})
    return b


def summary_csv(hosts, sim, oracle):
    head = ('kind', 'commit', 'features', 'host', 'cpu_class', 'kernel', 'scenario', 'metric', 'samples',
            'sefer', 'mi', 'diff', 'ratio', 'ratio_low', 'ratio_high', 'share_num', 'share_den', 'verdict')
    rows = [head]

    def add(**kw):
        rows.append(tuple(str(kw.get(k, '')) for k in head))

    def f(v):
        return '%.4f' % v

    for h in HOSTS:
        x = hosts[h]
        base = dict(commit=TIME_COMMIT, features=FEATURES, host=h, cpu_class=x['class'], kernel=x['kernel'])
        for s in SCEN:
            for b in ROWS:
                if not present(x, s, b):
                    continue
                r = ratio(x, s, b)
                den = diff(x, s, 'wall_ex' if b in ('sampler', 'rest_ex', 'wall_ex') else 'wall')
                add(kind='phase', scenario=s, metric=b + '_ms', samples=24, sefer=f(mean(x, s, 'sefer', b)),
                    mi=f(mean(x, s, 'mi', b)), diff=f(diff(x, s, b)), ratio=f(r[0]) if r else '',
                    ratio_low=f(r[1]) if r else '', ratio_high=f(r[2]) if r else '',
                    share_num=f(diff(x, s, b)), share_den=f(den), **base)
    for rule, h, text, verdict, text_ex, verdict_ex in rule_rows(hosts):
        base = dict(commit=TIME_COMMIT, features=FEATURES, host=h or 'all',
                    cpu_class=hosts[h]['class'] if h else '', scenario='rule')
        add(kind='rule_frozen', metric=rule, verdict=verdict, **base)
        add(kind='rule_without_sampler_posthoc', metric=rule, verdict=verdict_ex, **base)
    base = dict(commit=SIM_COMMIT, features=FEATURES, samples=1)
    for s in SIM_SCEN:
        for e in ('Ir', 'DLmr', 'Bcm'):
            se, mi = sim[(s, 'sefer')]['tot'][e], sim[(s, 'mi')]['tot'][e]
            add(kind='sim_total', scenario=s, metric=e, sefer=se, mi=mi, diff=se - mi, ratio=f(se / mi), **base)
    for s in ('wild', 'phase'):
        for label, fn, suffix, line in LINES:
            c = line_cost(sim, s, fn, suffix, line)
            for e in ('Dr', 'Bc', 'Bcm', 'DLmr'):
                extra = {}
                if e in ('Bcm', 'DLmr'):
                    extra = dict(share_num=c[e], share_den=sim[(s, 'sefer')]['tot'][e])
                add(kind='sim_line', scenario=s, metric='%s / %s:%d / %s' % (fn, suffix, line, e),
                    sefer=c[e], **dict(base, **extra))
    out = io.StringIO()
    for r in rows:
        out.write(','.join('"%s"' % c if ',' in c else c for c in r) + '\n')
    return out.getvalue()


def marker(name):
    return '<!-- BEGIN p628:%s -->' % name, '<!-- END p628:%s -->' % name


def apply_blocks(text, rendered):
    names = re.findall(r'<!-- BEGIN p628:(\w+) -->', text)
    need(sorted(names) == sorted(rendered), 'report',
         'block set differs: %s' % sorted(set(names) ^ set(rendered)))
    for name, body in rendered.items():
        begin, end = marker(name)
        need(text.count(begin) == 1 and text.count(end) == 1, 'report', name + ': marker count')
        head, rest = text.split(begin)
        _, tail = rest.split(end)
        text = head + begin + '\n' + body + '\n' + end + tail
    return text


def compute(pkg):
    hosts = {h: load_host(pkg, h) for h in HOSTS}
    oracle = check_workload(hosts)
    sim = load_sim(pkg, oracle)
    check_lines(pkg, sim)
    return hosts, oracle, sim


def check(perf):
    pkg = perf / 'p628'
    check_manifest(pkg)
    hosts, oracle, sim = compute(pkg)
    rows = check_frozen(pkg, hosts)
    report = (perf / REPORT).read_text(encoding='utf-8')
    need(apply_blocks(report, blocks(hosts, sim)) == report, 'report', 'generated blocks differ from the raw data')
    need((perf / SUMMARY).read_text(encoding='utf-8') == summary_csv(hosts, sim, oracle), 'csv',
         'summary CSV differs from the raw data')
    return rows


def write(perf):
    hosts, oracle, sim = compute(perf / 'p628')
    path = perf / REPORT
    text = apply_blocks(path.read_text(encoding='utf-8'), blocks(hosts, sim))
    path.write_bytes(text.encode('utf-8'))
    (perf / SUMMARY).write_bytes(summary_csv(hosts, sim, oracle).encode('utf-8'))


def write_manifest(pkg):
    text = json.dumps(build_manifest(pkg), indent=1, sort_keys=True) + '\n'
    (pkg / 'manifest.sha256.json').write_bytes(text.encode('utf-8'))


# ---------------------------------------------------------------- selftest

def edit_raw(pkg, fn):
    path = pkg / 'raw' / 'time' / 'host2' / 'raw.jsonl.gz'
    lines = gz_text(path).splitlines()
    path.write_bytes(gzip.compress(('\n'.join(fn(lines)) + '\n').encode('utf-8'), 9, mtime=0))


def replace_once(path, old, new):
    text = path.read_text(encoding='utf-8')
    assert old in text, old
    path.write_bytes(text.replace(old, new, 1).encode('utf-8'))


def corrupt_bytes(perf):
    path = perf / 'p628' / 'raw' / 'time' / 'host2' / 'raw.jsonl.gz'
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0xFF
    path.write_bytes(bytes(data))


def change_value(perf):
    def bump(lines):
        for i, ln in enumerate(lines):
            r = json.loads(ln)
            if r['rec']['scenario'] == 'wild' and r['rec']['arm'] == 'sefer':
                r['rec']['prof']['burst_free'][0] += 5_000_000
                lines[i] = json.dumps(r, separators=(',', ':'))
                return lines
        raise AssertionError('no wild record')
    edit_raw(perf / 'p628', bump)
    write_manifest(perf / 'p628')


def change_row(perf):
    path = perf / REPORT
    row = path.read_text(encoding='utf-8').split(marker('phase_wild')[0])[1].split('\n')[3]
    cells = row.split('|')
    cells[3] = ' 0.00 '
    replace_once(path, row, '|'.join(cells))


def change_csv(perf):
    replace_once(perf / SUMMARY, 'rule_frozen', 'rule_frozen_edited')


def missing_record(perf):
    edit_raw(perf / 'p628', lambda lines: lines[:-1])
    write_manifest(perf / 'p628')


def selftest(perf):
    cases = (('corrupted raw file', corrupt_bytes, 'manifest'),
             ('changed raw value, manifest rewritten', change_value, 'report'),
             ('changed table row', change_row, 'report'),
             ('changed CSV row', change_csv, 'csv'),
             ('missing record, manifest rewritten', missing_record, 'records'))
    check(perf)
    print('selftest ok: untouched package passes')
    for name, damage, category in cases:
        with tempfile.TemporaryDirectory() as tmp:
            copy = pathlib.Path(tmp)
            shutil.copytree(perf / 'p628', copy / 'p628', ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copy(perf / REPORT, copy / REPORT)
            shutil.copy(perf / SUMMARY, copy / SUMMARY)
            damage(copy)
            try:
                check(copy)
            except CheckError as e:
                assert e.category == category, '%s: failed as %s, %s expected (%s)' % (name, e.category, category, e)
                print('selftest ok: %s fails (%s)' % (name, category))
            else:
                raise AssertionError(name + ': check passed on damaged data')


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    for m in ('--check', '--selftest', '--write', '--write-manifest'):
        mode.add_argument(m, action='store_true')
    args = ap.parse_args()
    perf = pathlib.Path(__file__).resolve().parent.parent
    try:
        if args.check:
            rows = check(perf)
            print('p628 check ok: manifest, records, simulation totals, %d frozen-digest rows, report, CSV' % rows)
        elif args.selftest:
            selftest(perf)
        elif args.write:
            write(perf)
            print('p628 wrote report blocks and CSV')
        else:
            write_manifest(perf / 'p628')
            print('p628 wrote manifest')
    except CheckError as e:
        print('p628 FAIL ' + str(e))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
