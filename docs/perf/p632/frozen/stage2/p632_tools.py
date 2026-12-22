#!/usr/bin/env python3
"""P632: the rare slow mode of `production-fast` in scenario `phase`. Stdlib only.

repro     the claim, from the packed P627 and P630 records
schedule  stage 2: the launch list of one part (the workflow's shell loop runs it)
one       stage 2: one launch through a python parent, as stage 1 did it
analyze   the decision rules of .github/workflows/p632-slow-mode.yml
--selftest
"""

import argparse
import collections
import gzip
import json
import math
import os
import pathlib
import random
import re
import statistics
import subprocess
import sys
import tarfile
import tempfile

THRESHOLD = 1.15  # slow: above this multiple of the group's baseline


def class_of(cpu_model):
    for key in ('7763', '9V74', '9V45', '6975P-C', '8573C', '8370C'):
        if key in cpu_model:
            return key
    return cpu_model.strip()


def quantile(values, q):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def chi2(cells):
    """cells: {bucket: (slow, total)}; (statistic, degrees of freedom)."""
    slow = sum(s for s, _ in cells.values())
    total = sum(n for _, n in cells.values())
    if not slow or slow == total or len(cells) < 2:
        return 0.0, max(len(cells) - 1, 1)
    p = slow / total
    stat = sum((s - n * p) ** 2 / (n * p * (1 - p)) for s, n in cells.values())
    return stat, len(cells) - 1


# ---------------------------------------------------------------- step 1: reproduction

def load_p627(results):
    records = []
    for path in sorted(pathlib.Path(results).glob('*.tar.gz')):
        with tarfile.open(path) as archive:
            members = {m.name.split('/')[-1]: m for m in archive.getmembers()}

            def text(name):
                return archive.extractfile(members[name]).read().decode('utf-8')

            cls = class_of(re.search(r'cpu_model: (.*)', text('machine.txt')).group(1))
            job = path.name.split('-')[1]
            for line in text('raw.jsonl').splitlines():
                record = json.loads(line)
                record.update(job=job, cls=cls)
                records.append(record)
    return records


def with_ratio(records, keys):
    groups = collections.defaultdict(list)
    for record in records:
        groups[tuple(record[k] for k in keys)].append(record)
    for group in groups.values():
        median = statistics.median(r['ns_per_op'] for r in group)
        for r in group:
            r['ratio'] = r['ns_per_op'] / median
    return groups


def repro(args):
    records = load_p627(args.p627)
    groups = with_ratio(records, ('job', 'scenario', 'arm'))
    arms = ('sefer', 'sefer_control', 'sefer_fast', 'sefer_fast_carve1', 'mi')
    classes = sorted({r['cls'] for r in records})
    print('P627: records above 1.10 / 1.15 / 1.20 of the (job, scenario, arm) median')
    for cls in classes:
        for scenario in sorted({r['scenario'] for r in records}):
            cells = []
            for arm in arms:
                v = [r for r in records
                     if (r['cls'], r['scenario'], r['arm']) == (cls, scenario, arm)]
                counts = '/'.join(str(sum(r['ratio'] > t for r in v)) for t in (1.10, 1.15, 1.20))
                cells.append('%s=%s of %d' % (arm, counts, len(v)))
            print('  %-8s %-8s %s' % (cls, scenario, '; '.join(cells)))
    print('claim check (phase, threshold %.2f):' % THRESHOLD)
    for cls, want in (('6975P-C', (12, 0, 0)), ('8573C', (21, 1, 0))):
        got = tuple(sum(r['ratio'] > THRESHOLD for r in records
                        if (r['cls'], r['scenario'], r['arm']) == (cls, 'phase', arm))
                    for arm in ('sefer_fast', 'sefer', 'sefer_fast_carve1'))
        print('  %s claimed %s, found %s: %s' % (cls, want, got,
                                                  'match' if got == want else 'MISMATCH'))
    print('ratio histogram, bins of 0.04 (lower edge:count)')
    for cls in classes:
        for scenario in ('phase', 'wild'):
            for arm in ('sefer_fast', 'sefer'):
                h = collections.Counter(int(r['ratio'] * 25) / 25 for r in records
                                        if (r['cls'], r['scenario'], r['arm']) == (cls, scenario, arm))
                print('  %-8s %-5s %-10s %s' % (cls, scenario, arm,
                                              ' '.join('%.2f:%d' % kv for kv in sorted(h.items()))))
    print('slow launches per binary and round (5 launches each), sefer_fast, against binomial')
    for cls in classes:
        for scenario in ('phase', 'wild'):
            per = collections.defaultdict(list)
            for r in records:
                if (r['cls'], r['scenario'], r['arm']) == (cls, scenario, 'sefer_fast'):
                    per[(r['job'], r['round'])].append(r['ratio'] > THRESHOLD)
            n = len(per)
            p = sum(map(sum, per.values())) / sum(map(len, per.values()))
            got = collections.Counter(sum(v) for v in per.values())
            want = [n * math.comb(5, k) * p ** k * (1 - p) ** (5 - k) for k in range(4)]
            print('  %-8s %-5s found %s; binomial %s' % (
                cls, scenario, dict(sorted(got.items())), ' '.join('%.1f' % w for w in want)))
    affected = [r for r in records if r['arm'] == 'sefer_fast'
                and r['scenario'] in ('phase', 'wild') and r['cls'] in ('6975P-C', '8573C', '9V74')]
    for key in ('round', 'position', 'job'):
        cells = {}
        for r in affected:
            s, n = cells.get(r[key], (0, 0))
            cells[r[key]] = (s + (r['ratio'] > THRESHOLD), n + 1)
        stat, df = chi2(cells)
        print('clustering by %s (6975P-C, 8573C, 9V74): chi2 %.1f on %d df; %s' % (
            key, stat, df, ' '.join('%s:%d/%d' % (k, *cells[k]) for k in sorted(cells))))
    print('field minus the (job, scenario, arm) median: median [min, max], sefer_fast')
    fields = ('user_ms', 'kernel_ms', 'faults', 'peak_rss', 'end_rss', 'anon_huge_peak',
              'sampling_ns', 'ops', 'checksum')
    for cls in ('6975P-C', '8573C', '9V74'):
        for scenario in ('phase', 'wild'):
            for label, slow in (('fast', False), ('slow', True)):
                delta = collections.defaultdict(list)
                for (_, s, arm), group in groups.items():
                    if (s, arm) != (scenario, 'sefer_fast') or group[0]['cls'] != cls:
                        continue
                    base = {f: statistics.median(r[f] for r in group) for f in fields}
                    for r in group:
                        if (r['ratio'] > THRESHOLD) == slow:
                            for f in fields:
                                delta[f].append(r[f] - base[f])
                if delta:
                    print('  %-8s %-5s %s n=%d %s' % (
                        cls, scenario, label, len(delta['ops']),
                        '; '.join('%s %+.0f [%+.0f, %+.0f]' % (
                            f, statistics.median(delta[f]), min(delta[f]), max(delta[f]))
                            for f in fields)))
    repro_p630(args.p630)


def repro_p630(package):
    print('P630: records above %.2f of the (host, scenario, arm) median' % THRESHOLD)
    for stage in ('stage1', 'stage2'):
        tally = collections.defaultdict(collections.Counter)
        total = collections.defaultdict(collections.Counter)
        for host in sorted((pathlib.Path(package) / 'raw' / stage / 'time').iterdir()):
            def text(name):
                return gzip.decompress((host / name).read_bytes()).decode('utf-8')

            cls = class_of(text('class.txt.gz'))
            groups = collections.defaultdict(list)
            for line in text('raw.jsonl.gz').splitlines():
                r = json.loads(line)
                if r['rec']['scenario'] in ('phase', 'wild'):
                    groups[(r['rec']['scenario'], r['v'])].append(r['rec']['ns_per_op'])
            for (scenario, arm), values in groups.items():
                median = statistics.median(values)
                tally[(scenario, cls)][arm] += sum(x > THRESHOLD * median for x in values)
                total[(scenario, cls)][arm] += len(values)
        for key in sorted(tally):
            print('  %s %-5s %-5s %s' % (stage, key[0], key[1], ' '.join(
                '%s=%d/%d' % (a, tally[key][a], total[key][a]) for a in total[key])))


# ---------------------------------------------------------------- stage 2: launches

LINK_ORDERS = 12  # section orders of f, fs, p, fp, as P631 linked them
ROUNDS = 120  # part A rounds; a round runs every entry of A_ITEMS once
A0_RUNS = 150  # f before any other load
WARM_RUNS = 324  # `wild` launches, as many as P631 ran before `phase`
PADS = 256  # 256 pads x 16 B = one page of stack offsets
MAX_RERUN = 48  # a wider flagged set is rerun on a sample
MAX_KNOCK_PADS = 8
# (condition, build); the builds under S appear twice: they carry the main question
A_ITEMS = (('S', 'f'), ('S', 'fs'), ('S', 'p'), ('E', 'f'), ('L', 'f'), ('P', 'fp'),
           ('PE', 'fp'), ('ALL', 'fp'), ('S', 'f'), ('S', 'fs'), ('S', 'p'))
FACTORS = (('E', 'f', 'environment block of stage 1'), ('L', 'f', 'python launcher'),
           ('P', 'fp', 'probe code in the judge'), ('PE', 'fp', 'probe code, probe environment'),
           ('ALL', 'fp', 'the whole stage 1 set-up'))
SWEEP_BINS = ('f-1', 'f-2', 'fs-1', 'fs-2')
# knockout binaries have names as long as `f-1`: argv[0] is on the stack
KNOCK = {'n': 'no issue prefetch', 'g': 'no grouped links', 'w': 'no prefetchw at all',
         'm': '16-slot magazine', 'l': 'own-bank lane only', 't': 'HeapSlot moved by 2048 B'}
PROBE_ENV = {'P632': '1', 'P632_HEAP_PAD': '00000', 'P632_PAD': ''}


def line(part, cond, binary, pad=0, scale='1', scenario='phase', rep=0):
    return '%s %s %s %d %s %s %d' % (part, cond, binary, pad, scale, scenario, rep)


def schedule_a0():
    return [line('A0', 'S', 'f-%d' % (i % LINK_ORDERS + 1), rep=i) for i in range(A0_RUNS)]


def schedule_warm():
    return [line('W', 'S', 'f-%d' % (i % LINK_ORDERS + 1), scenario='wild', rep=i)
            for i in range(WARM_RUNS)]


def schedule_a():
    out = []
    for r in range(ROUNDS):
        shift = r // LINK_ORDERS % len(A_ITEMS)
        items = A_ITEMS[shift:] + A_ITEMS[:shift]
        if r % 2:
            items = items[::-1]
        out += [line('A', c, '%s-%d' % (b, r % LINK_ORDERS + 1), rep=r) for c, b in items]
    return out


def schedule_sweep():
    return [line('B', 'R', code, pad) for code in SWEEP_BINS for pad in range(PADS)]


def pass_of(records, code):
    """(baseline, flagged pads) of the first pass of a binary."""
    first = [r for r in records if r['part'] == 'B' and r['bin'] == code and r['rep'] == 0]
    if not first:
        return None, []
    base = quantile([r['ns'] for r in first], 0.25)
    return base, [r['pad'] for r in first if r['ns'] > THRESHOLD * base]


def confirmed_pads(records, code):
    """Flagged pads that are slow in all three reruns."""
    base, flagged = pass_of(records, code)
    again = collections.defaultdict(list)
    for r in records:
        if r['part'] == 'B' and r['bin'] == code and r['rep']:
            again[r['pad']].append(r['ns'] > THRESHOLD * base)
    return sorted(p for p in flagged if len(again.get(p, ())) == 3 and all(again[p]))


def schedule_rerun(records):
    out = []
    for code in SWEEP_BINS:
        flagged = pass_of(records, code)[1]
        if len(flagged) > MAX_RERUN:
            flagged = flagged[::len(flagged) // 32]
        out += [line('B', 'R', code, pad, rep=rep) for rep in (1, 2, 3) for pad in flagged]
    return out


def knock_pads(records):
    pads = sorted(set(confirmed_pads(records, 'f-1')) | set(confirmed_pads(records, 'f-2')))
    return pads[::max(1, len(pads) // MAX_KNOCK_PADS)][:MAX_KNOCK_PADS]


def schedule_knock(records):
    """Empty when `f` has no deterministic slow setting."""
    out = []
    pads = knock_pads(records)
    for rep in (1, 2, 3):
        for pad in pads:
            for code in ['f-1'] + ['%s-1' % k for k in KNOCK]:
                out.append(line('K', 'R', code, pad, rep=rep))
            # the slot shift predicts the set 2048 B = 128 pads away
            out.append(line('K', 'R', 't-1', (pad + 128) % PADS, rep=rep))
    return out


def schedule(args):
    fixed = {'a0': schedule_a0, 'warm': schedule_warm, 'a': schedule_a, 'sweep': schedule_sweep}
    if args.part in fixed:
        lines = fixed[args.part]()
    else:
        build = schedule_rerun if args.part == 'rerun' else schedule_knock
        lines = build(read_records(args.out))
    sys.stdout.reconfigure(newline='\n')  # the shell reads these lines
    sys.stdout.write(''.join(x + '\n' for x in lines))


def one(args):
    """A launch from a python parent, as stage 1 made it (fork, not posix_spawn)."""
    env = (PROBE_ENV if args.env == 'probe' else
           {'PATH': os.environ['PATH'], 'HOME': os.environ['HOME']})
    done = subprocess.run([args.binary, args.scenario, 'sefer', '1', args.scale], env=env,
                          capture_output=True, text=True, timeout=180,
                          preexec_fn=(lambda: None) if os.name == 'posix' else None)
    for text in done.stdout.splitlines():
        if text.startswith('{'):
            print(text)
            break
    sys.exit(done.returncode)


# ---------------------------------------------------------------- stage 2: decision rules

def read_records(directory):
    out, failed, total = [], 0, 0
    path = pathlib.Path(directory) / 'raw.jsonl'
    for text in path.read_text(encoding='utf-8').splitlines():
        r = json.loads(text)
        total += 1
        judge = r.pop('rec')
        if r.pop('rc') != 0 or not judge:
            failed += 1
            continue
        r.update(ns=judge['ns_per_op'], faults=judge['faults'],
                 work=(judge['scenario'], judge['ops'], judge['checksum']),
                 arm=r['bin'].rsplit('-', 1)[0])
        out.append(r)
    if failed * 100 > total:
        sys.exit('%s: %d of %d launches failed' % (directory, failed, total))
    work = collections.defaultdict(set)
    for r in out:
        work[(r['work'][0], r['scale'])].add(r['work'])
    if any(len(v) != 1 for v in work.values()):
        sys.exit('%s: the builds did not run the same workload' % directory)
    return out


def mark_slow(records):
    """P631's reading: above THRESHOLD x the median of (part, condition, build)."""
    groups = collections.defaultdict(list)
    for r in records:
        if r['part'] in ('A0', 'A'):
            groups[(r['part'], r['cond'], r['arm'])].append(r)
    for group in groups.values():
        median = statistics.median(r['ns'] for r in group)
        for r in group:
            r['slow'] = r['ns'] > THRESHOLD * median
    return groups


def fisher_less(k1, n1, k2, n2):
    """One-sided p that rate 1 is this far below rate 2 by chance."""
    slow, total = k1 + k2, n1 + n2
    low = max(0, slow - n2)
    ways = sum(math.comb(slow, i) * math.comb(total - slow, n1 - i) for i in range(low, k1 + 1))
    return ways / math.comb(total, n1)


def rate_of(cell):
    return cell[0] / cell[1] if cell[1] else 0.0


def baseline_state(f, p):
    if rate_of(f) < 0.015:
        return 'NOT REPRODUCED'
    if rate_of(f) >= 0.03 and fisher_less(p[0], p[1], f[0], f[1]) < 0.01:
        return 'REPRODUCED'
    return 'INCONCLUSIVE'


def gone(x, f, p):
    """x is far below f and no higher than production."""
    return (rate_of(x) <= rate_of(f) / 3 and fisher_less(x[0], x[1], f[0], f[1]) < 0.001
            # fisher_less(p, x) is the chance that x is this far ABOVE production
            and fisher_less(p[0], p[1], x[0], x[1]) >= 0.01)


def factor_state(x, f, p):
    if not x[1]:
        return 'no data'
    if gone(x, f, p):
        return 'SWITCHES THE MODE OFF'
    if rate_of(x) >= rate_of(f) * 2 / 3:
        return 'no effect'
    return 'partial or unclear'


def overlaps(a, b):
    """Same stack offset, allowing one 16 B step (the path of fs is one byte longer)."""
    return any(min((x - y) % PADS, (y - x) % PADS) <= 1 for x in a for y in b)


def fs_state(f, fs, p, f_pads, fs_pads):
    if fs_pads or rate_of(fs) >= rate_of(f) * 2 / 3:
        if fs_pads and f_pads and not overlaps(f_pads, fs_pads):
            return 'fs does NOT remove the mode: it MOVES it (other stack offsets)'
        if fs_pads and f_pads:
            return 'fs does NOT remove the mode: it keeps it at the same stack offsets'
        return 'fs does NOT remove the mode'
    if gone(fs, f, p):
        return 'fs REMOVES the mode'
    return 'fs reduces the mode; removal is not shown'


def knock_state(slow, total):
    if not total:
        return 'no data'
    if slow * 3 >= total * 2:
        return 'slow there: kept'
    if slow * 10 <= total:
        return 'not slow there: removed or moved'
    return 'unclear'


def job_data(records):
    groups = mark_slow(records)
    cells = {(part, cond, arm): (sum(r['slow'] for r in g), len(g))
             for (part, cond, arm), g in groups.items()}
    pads = {}
    for code in SWEEP_BINS:
        arm = code.rsplit('-', 1)[0]
        pads.setdefault(arm, set()).update(confirmed_pads(records, code))
    knock = collections.defaultdict(lambda: [0, 0])
    base = pass_of(records, 'f-1')[0]
    chosen = set(knock_pads(records))
    for r in records:
        if r['part'] == 'K':
            name = r['arm']
            if name == 't' and r['pad'] not in chosen:
                name = 't+2048'
            knock[name][0] += r['ns'] > THRESHOLD * base
            knock[name][1] += 1
    return cells, pads, {k: tuple(v) for k, v in knock.items()}, groups


def add_cells(into, cells):
    for key, (k, n) in cells.items():
        a, b = into.get(key, (0, 0))
        into[key] = (a + k, b + n)


def verdicts(cells, pads):
    """The lines of one job, one class or the pool of reproduced classes."""
    def cell(part, cond, arm):
        return cells.get((part, cond, arm), (0, 0))

    f, fs, p = cell('A', 'S', 'f'), cell('A', 'S', 'fs'), cell('A', 'S', 'p')
    state = baseline_state(f, p)
    out = ['baseline (P631 launch): f %d/%d, fs %d/%d, production %d/%d: %s'
           % (f + fs + p + (state,))]
    if state != 'REPRODUCED':
        out.append('no factor or fs verdict without a reproduced baseline')
    for cond, arm, name in FACTORS:
        x = cell('A', cond, arm)
        out.append('%-32s %d/%d (p %.1e)%s' % (
            name, x[0], x[1], fisher_less(x[0], x[1], f[0], f[1]) if x[1] and f[1] else 1.0,
            ': ' + factor_state(x, f, p) if state == 'REPRODUCED' else ''))
    x = cell('A0', 'S', 'f')
    out.append('%-32s %d/%d%s' % (
        'before any other load', x[0], x[1],
        ': ' + factor_state(x, f, p) if state == 'REPRODUCED' else ''))
    out.append('confirmed stack pads: f %s; fs %s'
               % (sorted(pads.get('f', ())), sorted(pads.get('fs', ()))))
    if state == 'REPRODUCED':
        out.append(fs_state(f, fs, p, pads.get('f', set()), pads.get('fs', set())))
    return state, out


def knock_lines(knock):
    if not knock:
        return ['knockouts not run: f has no deterministic slow setting']
    names = dict(KNOCK, f='production-fast (reference)')
    names['t+2048'] = 'slot shift, pads moved by 2048 B'
    out = ['%-34s %d/%d slow: %s' % (names[k], s, n, knock_state(s, n))
           for k, (s, n) in sorted(knock.items())]
    same = knock_state(*knock.get('t', (0, 0)))
    moved = knock_state(*knock.get('t+2048', (0, 0)))
    if same.startswith('not') and moved.startswith('slow'):
        out.append('partner of the stack access: in HeapSlot (magazine or HeapCore)')
    elif same.startswith('slow'):
        out.append('partner of the stack access: not in HeapSlot')
    return out


def analyze(args):
    by_class = collections.defaultdict(lambda: ({}, {}, collections.defaultdict(list)))
    for directory in args.dir:
        machine = (pathlib.Path(directory) / 'machine.txt').read_text(encoding='utf-8')
        cls = class_of(re.search(r'cpu_model: (.*)', machine).group(1))
        cells, pads, knock, groups = job_data(read_records(directory))
        print('== %s (%s)' % (pathlib.Path(directory).name, cls))
        for text in verdicts(cells, pads)[1] + knock_lines(knock):
            print('  ' + text)
        pooled, pooled_pads, values = by_class[cls]
        add_cells(pooled, cells)
        for arm, found in pads.items():
            pooled_pads.setdefault(arm, set()).update(found)
        for key, group in groups.items():
            values[key].extend(group)
    total, total_pads, reproduced = {}, {}, []
    for cls, (cells, pads, values) in sorted(by_class.items()):
        state, lines = verdicts(cells, pads)
        print('== class %s pooled' % cls)
        for text in lines:
            print('  ' + text)
        print('  observed per (part, condition, build): median ns, slow/median, median faults')
        for key in sorted(values):
            group = values[key]
            median = statistics.median(r['ns'] for r in group)
            slow = [r['ns'] for r in group if r['slow']]
            print('    %-2s %-3s %-2s %6.2f %s %d' % (
                key + (median, '%.2f' % (statistics.median(slow) / median) if slow else '-',
                       statistics.median(r['faults'] for r in group))))
        if state == 'REPRODUCED':
            reproduced.append(cls)
            add_cells(total, cells)
            for arm, found in pads.items():
                total_pads.setdefault(arm, set()).update(found)
    print('== pool of the reproduced classes: %s' % (', '.join(reproduced) or 'none'))
    if reproduced:
        for text in verdicts(total, total_pads)[1]:
            print('  ' + text)


# ---------------------------------------------------------------- selftest

def synthetic(kind, seed=1):
    """raw.jsonl lines of one job under a known behaviour, via the real schedules."""
    rng = random.Random(seed)
    f_pads, moved = set(range(40, 58)), set(range(140, 158))

    def result(text):
        part, cond, binary, pad, scale, scenario, rep = text.split()
        arm, pad, rep = binary.rsplit('-', 1)[0], int(pad), int(rep)
        f_like = arm in ('f', 'fp', 'm') or (kind == 'moved' and arm == 'fs')
        if cond == 'R':
            where = ({(x + 128) % PADS for x in f_pads} if arm == 't' else
                     moved if kind == 'moved' and arm == 'fs' else f_pads)
            slow = kind != 'none' and (f_like or arm == 't') and pad in where
        else:
            off = {'probe': cond in ('P', 'PE', 'ALL'), 'moved': cond == 'E',
                   'none': True}[kind]
            slow = f_like and not off and rng.random() < 0.08
            slow = slow or (arm in ('p', 'fs') and rng.random() < 0.005)
        judge = {'ns_per_op': (17.0 if slow else 12.0) + rng.random() * 0.2, 'faults': 1,
                 'scenario': scenario, 'ops': 1, 'checksum': 1}
        return json.dumps({'part': part, 'cond': cond, 'bin': binary, 'pad': pad,
                           'scale': scale, 'rep': rep, 'rc': 0, 'rec': judge})

    def run(lines, into):
        with open(into / 'raw.jsonl', 'a', encoding='utf-8', newline='\n') as sink:
            sink.write(''.join(result(x) + '\n' for x in lines))

    def job(into):
        (into / 'machine.txt').write_text('cpu_model: Test 8573C\n', encoding='utf-8')
        for build in (schedule_a0, schedule_warm, schedule_a, schedule_sweep):
            run(build(), into)
        run(schedule_rerun(read_records(into)), into)
        run(schedule_knock(read_records(into)), into)

    return job


def selftest():
    def check(cond, what):
        if not cond:
            sys.exit('selftest failed: ' + what)

    check(class_of('AMD EPYC 7763 64-Core Processor') == '7763', 'class')
    check(fisher_less(0, 240, 17, 240) < 1e-4, 'fisher small')
    check(0.4 < fisher_less(10, 100, 10, 100) < 0.7, 'fisher equal')
    check(overlaps({0}, {255}) and not overlaps({0}, {5}), 'pad overlap')
    a = [x.split() for x in schedule_a()]
    counts = collections.Counter((x[1], x[2].rsplit('-', 1)[0]) for x in a)
    check(counts[('S', 'f')] == 2 * ROUNDS and counts[('S', 'fs')] == 2 * ROUNDS
          and counts[('S', 'p')] == 2 * ROUNDS and counts[('ALL', 'fp')] == ROUNDS, 'round balance')
    check(factor_state((2, 120), (19, 240), (4, 240)) != 'SWITCHES THE MODE OFF', 'weak off')
    check(factor_state((0, 360), (52, 720), (10, 360)) == 'SWITCHES THE MODE OFF', 'off')
    check(factor_state((10, 360), (52, 720), (0, 720)) != 'SWITCHES THE MODE OFF', 'noise floor')
    orders = collections.Counter(x[2] for x in a if x[1] == 'L')
    check(len(orders) == LINK_ORDERS and len(set(orders.values())) == 1, 'link order balance')
    check(len(schedule_sweep()) == len(SWEEP_BINS) * PADS, 'sweep size')
    check(schedule_knock([]) == [] and schedule_rerun([]) == [], 'empty knockouts')
    want = {
        'probe': ('REPRODUCED', ('environment block of stage 1', 'no effect'),
                  ('python launcher', 'no effect'), ('probe code in the judge', 'OFF'),
                  ('the whole stage 1 set-up', 'OFF'), ('fs REMOVES', 'REMOVES')),
        'moved': ('REPRODUCED', ('environment block of stage 1', 'OFF'),
                  ('python launcher', 'no effect'), ('probe code in the judge', 'no effect'),
                  ('MOVES it', 'MOVES')),
        'none': ('NOT REPRODUCED', ('no factor or fs verdict', 'without')),
    }
    for kind, expected in want.items():
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            synthetic(kind)(root)
            cells, pads, knock, _ = job_data(read_records(root))
            state, lines = verdicts(cells, pads)
            check(state == expected[0], '%s: %s %s' % (kind, state, lines))
            for start, word in expected[1:]:
                found = [x for x in lines if x.startswith(start) or start in x]
                check(found and word in found[0], '%s: %s -> %s' % (kind, start, found))
            if kind == 'probe':
                text = '\n'.join(knock_lines(knock))
                check(pads['f'] == set(range(40, 58)) and not pads['fs'], 'confirmed pads')
                check(knock_state(*knock['n']).startswith('not'), 'knockout removes')
                check(knock_state(*knock['m']).startswith('slow'), 'knockout keeps')
                check('in HeapSlot' in text and 'not in HeapSlot' not in text, 'partner')
                analyze(argparse.Namespace(dir=[tmp]))
            if kind == 'none':
                check(knock == {} and 'not run' in knock_lines(knock)[0], 'no knockouts')
    print('selftest ok')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selftest', action='store_true')
    sub = parser.add_subparsers(dest='command')
    p = sub.add_parser('repro')
    p.add_argument('--p627', default='docs/perf/p627/results')
    p.add_argument('--p630', default='docs/perf/p630')
    p = sub.add_parser('schedule')
    p.add_argument('part', choices=('a0', 'warm', 'a', 'sweep', 'rerun', 'knock'))
    p.add_argument('--out', default='.')
    p = sub.add_parser('one')
    p.add_argument('env', choices=('p631', 'probe'))
    p.add_argument('binary')
    p.add_argument('scenario')
    p.add_argument('scale')
    p = sub.add_parser('analyze')
    p.add_argument('--dir', action='append', required=True, help='one job directory; repeatable')
    args = parser.parse_args()
    if args.selftest:
        selftest()
    elif args.command:
        {'repro': repro, 'schedule': schedule, 'one': one, 'analyze': analyze}[args.command](args)
    else:
        parser.error('a command or --selftest is required')


if __name__ == '__main__':
    main()
