#!/usr/bin/env python3
"""P632: the rare slow mode of `production-fast` in scenario `phase`. Stdlib only.

repro    the claim, from the packed P627 and P630 records
rate     part A: many launches, address randomisation on
sweep    part B: `setarch -R`, the initial stack moved in 16 B steps
shift    part C: heap padding, mmap base, full scale, at the slow pads of B
perf     hardware counters at slow and fast pads, if the host has any
analyze  the decision rules of .github/workflows/p632-slow-mode.yml
--selftest
"""

import argparse
import collections
import gzip
import hashlib
import json
import math
import os
import pathlib
import platform
import random
import re
import statistics
import subprocess
import sys
import tarfile
import tempfile

THRESHOLD = 1.15  # slow: above this multiple of the group's baseline
PADS = 256  # 256 pads x 16 B = one page of stack offsets
SWEEP_SCALE = '0.5'
ROUNDS = 70
NEAR = 16  # bytes: tolerance when two stack offsets are compared
MAX_SET = 64  # more confirmed pads than this is not a narrow set
# binary codes, all of one length: argv[0] is on the stack
RATE_BINS = ('fa1', 'fa2', 'fa3')
RATE_OTHERS = ('pr1', 'np1', 'ng1', 'nw1', 'mg1', 'ln1')
SWEEP_BINS = ('fa1', 'fa2', 'np1', 'ng1', 'nw1', 'mg1', 'ln1', 'ss1')
KNOCKOUTS = ('np', 'ng', 'nw', 'mg', 'ln')
NAMES = {'fa': 'production-fast', 'pr': 'production', 'np': 'no issue prefetch',
         'ng': 'no grouped links', 'nw': 'no prefetchw at all', 'mg': '16-slot magazine',
         'ln': 'own-bank lane only', 'ss': 'HeapSlot moved by 2048 B'}
HEAP_PADS = (256, 512, 1024, 1536, 2048, 2560, 3072, 3584)
# KiB of RLIMIT_STACK: above 128 MiB each extra page moves the mmap base by one page
STACK_KIB = tuple(262144 + 4 * k for k in (0, 1, 2, 3, 5, 9, 17, 33)) + (524288,)
PERF_EVENTS = ('cycles', 'instructions', 'ld_blocks_partial.address_alias',
               'ld_blocks.store_forward', 'machine_clears.count',
               'machine_clears.memory_ordering', 'ls_bad_status2.stli_other',
               'L1-dcache-load-misses', 'dTLB-load-misses', 'branch-misses')
CHI2_CRIT = {1: 10.83, 3: 16.27, 7: 24.32, 15: 37.70}  # p = 0.001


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


# ---------------------------------------------------------------- collection

def launch(binary, scale, pad=0, heap_pad=0, stack_kib=0, aslr=True, pin=None, wrapper=()):
    """One process; the environment holds only the three P632 variables."""
    env = {'P632': '1', 'P632_HEAP_PAD': '%05d' % heap_pad, 'P632_PAD': 'x' * (16 * pad)}
    command = [str(binary), 'phase', 'sefer', '1', scale]
    if not aslr:
        command = ['/usr/bin/setarch', platform.machine(), '-R'] + command

    def prepare():
        if pin is not None:
            os.sched_setaffinity(0, {pin})
        if stack_kib:
            import resource
            hard = resource.getrlimit(resource.RLIMIT_STACK)[1]
            resource.setrlimit(resource.RLIMIT_STACK, (stack_kib * 1024, hard))

    record = {'bin': pathlib.Path(binary).name, 'scale': scale, 'pad': pad,
              'heap_pad': heap_pad, 'stack_kib': stack_kib}
    try:
        done = subprocess.run(list(wrapper) + command, env=env, capture_output=True,
                              text=True, timeout=180, preexec_fn=prepare)
    except (OSError, subprocess.SubprocessError) as error:
        record.update(rc=-1, error=type(error).__name__)
        return record
    record.update(parse_output(done.stdout, done.stderr), rc=done.returncode)
    return record


def parse_output(stdout, stderr):
    out = {}
    for line in stdout.splitlines():
        if line.startswith('{'):
            judge = json.loads(line)
            out.update(ns=judge['ns_per_op'], user_ms=judge['user_ms'],
                       kernel_ms=judge['kernel_ms'], faults=judge['faults'],
                       checksum=judge['checksum'], ops=judge['ops'])
            break
    for line in stderr.splitlines():
        if line.startswith('P632 '):
            out.update(json.loads(line[5:]))
            out['sp'] = out.pop('startstack')
    return out


class Sink:
    def __init__(self, directory, name):
        self.directory = pathlib.Path(directory)
        self.file = open(self.directory / name, 'a', encoding='utf-8', newline='\n')
        self.failed = self.total = 0

    def add(self, record, **extra):
        record.update(extra)
        self.total += 1
        if record.get('rc') != 0 or 'ns' not in record or 'sp' not in record:
            self.failed += 1
        self.file.write(json.dumps(record, sort_keys=True) + '\n')
        self.file.flush()
        return record

    def close(self):
        self.file.close()
        print('%d launches, %d failed' % (self.total, self.failed))
        if self.failed * 100 > self.total:
            sys.exit('more than 1% of the launches failed')


def rate(args):
    sink = Sink(args.out, 'raw.jsonl')
    items = list(RATE_BINS) + list(RATE_OTHERS) * 2
    for r in range(args.rounds):
        shift = r % len(items)
        order = items[shift:] + items[:shift]
        if r % 2:
            order.reverse()
        for position, code in enumerate(order):
            sink.add(launch(pathlib.Path(args.bins) / code, '1'),
                     part='A', round=r, position=position)
    sink.close()


def usable(records):
    return [r for r in records if r.get('rc') == 0 and 'ns' in r and 'sp' in r]


def flagged_pads(records):
    base = quantile([r['ns'] for r in records], 0.25)
    return [r['pad'] for r in records if r['ns'] > THRESHOLD * base], base


def one_cpu():
    cpus = sorted(os.sched_getaffinity(0))
    return cpus[len(cpus) // 2]


def sweep(args):
    """`fa1` picks the scale: full scale for every build if it shows nothing at 0.5."""
    sink = Sink(args.out, 'raw.jsonl')
    pin = one_cpu()

    def pass_over(code, scale):
        binary = pathlib.Path(args.bins) / code
        first = [sink.add(launch(binary, scale, pad=pad, aslr=False, pin=pin), part='B', rep=0)
                 for pad in range(PADS)]
        flagged, _ = flagged_pads(usable(first))
        # a wide flagged set is rerun on a sample only
        if len(flagged) > 48:
            flagged = flagged[::len(flagged) // 32]
        for rep in (1, 2, 3):
            for pad in flagged:
                sink.add(launch(binary, scale, pad=pad, aslr=False, pin=pin), part='B', rep=rep)
        print('%s scale %s: %d flagged pads' % (code, scale, len(flagged)), flush=True)
        return flagged

    scale = SWEEP_SCALE
    for code in SWEEP_BINS:
        if not pass_over(code, scale) and code == 'fa1' and pass_over(code, '1'):
            scale = '1'
    sink.close()


def confirmed(records):
    """B records of one (bin, scale): flagged count of the full pass, the pads
    rerun, and {pad: sp mod 4096} of the pads slow in 2 of 3 reruns."""
    first = [r for r in records if r['rep'] == 0]
    if not first:
        return 0, [], {}
    flagged, base = flagged_pads(first)
    again = collections.defaultdict(list)
    for r in records:
        if r['rep']:
            again[r['pad']].append(r['ns'] > THRESHOLD * base)
    sp = {r['pad']: r['sp'] % 4096 for r in first}
    rerun = [p for p in flagged if p in again]
    return len(flagged), rerun, {p: sp[p] for p in rerun if sum(again[p]) >= 2}


def sweep_sets(records, code):
    """The pass of `code` that was rerun: scale 1 replaces an empty scale 0.5 pass."""
    mine = [r for r in records if r['part'] == 'B' and r['bin'] == code]
    result = (0, [], {})
    for scale in (SWEEP_SCALE, '1'):
        here = [r for r in mine if r['scale'] == scale]
        if here and not result[0]:
            result = confirmed(here)
    return result


def read_records(directory):
    path = pathlib.Path(directory) / 'raw.jsonl'
    return usable([json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()])


def slow_and_fast_pads(records, count_slow, count_fast):
    _, flagged, slow = sweep_sets(records, 'fa1')
    pads = sorted(slow)
    pads = pads[::max(1, len(pads) // count_slow)][:count_slow]
    fast = [p for p in range(7, PADS, 41) if p not in flagged and p not in slow][:count_fast]
    return pads, fast


def shift(args):
    records = read_records(args.out)
    slow, fast = slow_and_fast_pads(records, 6, 2)
    sink = Sink(args.out, 'raw.jsonl')
    binary = pathlib.Path(args.bins) / 'fa1'
    pin = one_cpu()
    for pad in slow + fast:
        kind = 'slow' if pad in slow else 'fast'
        for rep in (1, 2, 3):
            sink.add(launch(binary, '1', pad=pad, aslr=False, pin=pin),
                     part='C', what='full', kind=kind, rep=rep)
        for heap_pad in HEAP_PADS:
            sink.add(launch(binary, '1', pad=pad, heap_pad=heap_pad, aslr=False, pin=pin),
                     part='C', what='heap', kind=kind, rep=0)
        for stack_kib in STACK_KIB:
            record = launch(binary, '1', pad=pad, stack_kib=stack_kib, aslr=False, pin=pin)
            if record.get('error'):
                print('stack limit %d KiB refused: skipped' % stack_kib)
                continue
            sink.add(record, part='C', what='mmap', kind=kind, rep=0)
    print('slow pads %s, fast pads %s' % (slow, fast))
    sink.close()


def perf_counts(text):
    counts = {}
    for line in text.splitlines():
        cells = line.split(';')
        if len(cells) > 2 and cells[0].replace('.', '').isdigit():
            counts[cells[2]] = float(cells[0])
    return counts


def perf(args):
    """Never fails the job: GitHub hosts often expose no PMU."""
    try:
        events = [e for e in PERF_EVENTS
                  if perf_counts(subprocess.run(['perf', 'stat', '-x', ';', '-e', e, '--', 'true'],
                                                capture_output=True, text=True).stderr)]
    except OSError:
        events = []
    if 'cycles' not in events:
        print('perf: no hardware counters on this host (supported: %s)' % events)
        return
    records = read_records(args.out)
    slow, fast = slow_and_fast_pads(records, 2, 2)
    pin = one_cpu()
    binary = pathlib.Path(args.bins) / 'fa1'
    target = {r['pad']: r['sp'] % 4096 for r in records
              if r['part'] == 'B' and r['bin'] == 'fa1'}
    out_file = pathlib.Path(args.out) / 'perf.txt'
    with open(pathlib.Path(args.out) / 'perf.jsonl', 'w', encoding='utf-8', newline='\n') as sink:
        for pad in slow + fast:
            wrapper = ['perf', 'stat', '-x', ';', '-o', str(out_file), '-e', ','.join(events), '--']
            # perf may add to the environment: move the pad back onto the sweep's offset
            probe = launch(binary, '1', pad=pad, aslr=False, pin=pin, wrapper=wrapper)
            if 'sp' not in probe:
                continue
            fixed = (pad + (probe['sp'] - target[pad]) // 16) % PADS
            for rep in range(3):
                record = launch(binary, '1', pad=fixed, aslr=False, pin=pin, wrapper=wrapper)
                record.update(kind='slow' if pad in slow else 'fast', sweep_pad=pad, rep=rep,
                              events=perf_counts(out_file.read_text(encoding='utf-8')))
                sink.write(json.dumps(record, sort_keys=True) + '\n')
                print(record['kind'], pad, record.get('ns'), record['events'])
    out_file.unlink(missing_ok=True)


# ---------------------------------------------------------------- decision rules

def near(a, others, tolerance=NEAR):
    return any(min((a - b) % 4096, (b - a) % 4096) <= tolerance for b in others)


def analyze_job(records):
    out = {'A': {}, 'B': {}}
    by_bin = collections.defaultdict(list)
    for r in records:
        if r['part'] == 'A':
            by_bin[r['bin']].append(r)
    for code, mine in by_bin.items():
        median = statistics.median(r['ns'] for r in mine)
        for r in mine:
            r['slow'] = r['ns'] > THRESHOLD * median
    for name in sorted({c[:2] for c in by_bin}):
        mine = [r for c in by_bin if c[:2] == name for r in by_bin[c]]
        out['A'][name] = mine
    for code in sorted({r['bin'] for r in records if r['part'] == 'B'}):
        out['B'][code] = sweep_sets(records, code)
    return out


def sets_of(job, name):
    """Over the link orders of one build: (most flagged pads in a pass, pads rerun,
    pads confirmed, their sp mod 4096)."""
    widest, tried, good, sp = 0, 0, 0, set()
    for code, (flagged, rerun, found) in job['B'].items():
        if code[:2] == name:
            widest = max(widest, flagged)
            tried += len(rerun)
            good += len(found)
            sp |= set(found.values())
    return widest, tried, good, sp


def fraction(records):
    return sum(r['slow'] for r in records) / len(records) if records else 0.0


def mode_of(job, records):
    """Verdict for production-fast in one job."""
    mine = job['A'].get('fa', [])
    widest, tried, good, sp = sets_of(job, 'fa')
    narrow = 0 < len(sp) and widest <= MAX_SET
    slow = [r for r in mine if r['slow']]
    fast = [r for r in mine if not r['slow']]
    recall = sum(near(r['sp'] % 4096, sp) for r in slow) / len(slow) if slow else None
    background = sum(near(r['sp'] % 4096, sp) for r in fast) / len(fast) if fast else None
    full = [r['ns'] for r in records if r['part'] == 'B' and r['bin'] == 'fa1'
            and r['scale'] == '1' and r['rep'] == 0]
    all_slow = bool(full and mine) and (
        statistics.median(full) > THRESHOLD * statistics.median(r['ns'] for r in mine))
    detail = 'A %d/%d slow; B %d rerun, %d confirmed; A recall %s, background %s' % (
        len(slow), len(mine), tried, good,
        '-' if recall is None else '%.2f' % recall,
        '-' if background is None else '%.2f' % background)
    if all_slow:
        return 'FIXED ADDRESS: slow at every stack offset without randomisation', detail
    if narrow and good >= 0.5 * tried:
        if len(slow) < 3:
            return 'STACK OFFSET in B, too few slow launches in A to compare', detail
        if recall >= 0.8 and background <= 0.3:
            return 'STACK OFFSET: B set explains A', detail
        return 'STACK OFFSET in B only, A not explained', detail
    if fraction(mine) < 0.015 and good == 0:
        return 'NOT REPRODUCED', detail
    if widest > MAX_SET:
        return 'WIDE: more than %d slow stack offsets in one pass' % MAX_SET, detail
    if tried and good < 0.5 * tried:
        return 'NOT ADDRESS-DETERMINED: flagged pads do not repeat', detail
    if not tried:
        return 'NOT SEEN without randomisation: not the stack offset', detail
    return 'INCONCLUSIVE', detail


def address_tables(mine):
    tables = {}
    for label, key, bucket, buckets in (
            ('sp mod 4096, 256 B buckets', 'sp', lambda v: v % 4096 // 256, 16),
            ('binary base bits 12-15', 'exe', lambda v: (v >> 12) & 15, 16),
            ('heap base bits 12-15', 'heap', lambda v: (v >> 12) & 15, 16),
            ('mmap base (libc) bits 12-15', 'libc', lambda v: (v >> 12) & 15, 16),
            ('mmap base (libc) bits 16-19', 'libc', lambda v: (v >> 16) & 15, 16),
            ('mmap base (libc) bits 20-23', 'libc', lambda v: (v >> 20) & 15, 16),
            ('libc minus binary, bits 12-15', None, None, 16),
            ('CPU at the end', 'processor', lambda v: v, 4)):
        cells = {}
        for r in mine:
            if key is None:
                value = ((r['libc'] - r['exe']) >> 12) & 15
            else:
                value = bucket(r[key])
            s, n = cells.get(value, (0, 0))
            cells[value] = (s + r['slow'], n + 1)
        stat, df = chi2(cells)
        crit = CHI2_CRIT[min((d for d in CHI2_CRIT if d >= df), default=15)]
        tables[label] = (stat, df, stat > crit, cells)
    return tables


def knockout_verdict(base, here, confirmed_pads):
    if base < 0.015:
        return 'no verdict: the mode is not there'
    if confirmed_pads or here >= base * 2 / 3:
        return 'keeps the slow mode'
    if here < base / 3:
        return 'removes it'
    return 'weakens it'


def knockout_verdicts(job):
    base = fraction(job['A'].get('fa', []))
    out = {}
    for name in KNOCKOUTS:
        here = fraction(job['A'].get(name, []))
        good = sets_of(job, name)[2]
        out[name] = (knockout_verdict(base, here, good), here, good)
    return out


def partner(job, records):
    """Where the other side of the collision lives, for a confirmed stack set."""
    sp = sets_of(job, 'fa')[3]
    moved = sets_of(job, 'ss')[3]
    lines = []
    if sp and moved:
        shifted = sum(near((s + 2048) % 4096, moved, 48) for s in sp) / len(sp)
        same = sum(near(s, moved, 48) for s in sp) / len(sp)
        verdict = ('in HeapSlot (magazine or HeapCore)' if shifted >= 0.75 and same < 0.25 else
                   'not in HeapSlot' if same >= 0.75 and shifted < 0.25 else 'unclear')
        lines.append('slot shift: %.2f of the set moved by 2048, %.2f stayed: partner %s'
                     % (shifted, same, verdict))
    part_c = [r for r in records if r['part'] == 'C']
    full = [r['ns'] for r in part_c if r['what'] == 'full']
    if not full:
        return lines
    base = min(full)
    for what, gone, kept in (
            ('full', 'the slow pads are not slow at full scale', 'slow at full scale'),
            ('heap', 'partner in the brk heap', 'partner not in the brk heap'),
            ('mmap', 'depends on address bits above 11', 'blind to page shifts of mmap')):
        for kind in ('slow', 'fast'):
            here = [r for r in part_c if r['what'] == what and r['kind'] == kind]
            if not here:
                continue
            count = sum(r['ns'] > THRESHOLD * base for r in here)
            line = 'part C %-4s at %s pads: %d/%d slow' % (what, kind, count, len(here))
            if kind == 'slow':
                share = count / len(here)
                line += ': ' + (gone if share < 0.25 else kept if share > 0.75 else 'unclear')
            if what == 'mmap':
                line += ' (%d mmap bases)' % len({r['libc'] for r in here})
            lines.append(line)
    return lines


def analyze(args):
    jobs = []
    for directory in args.dir:
        machine = (pathlib.Path(directory) / 'machine.txt').read_text(encoding='utf-8')
        cls = class_of(re.search(r'cpu_model: (.*)', machine).group(1))
        records = read_records(directory)
        jobs.append((pathlib.Path(directory).name, cls, records))
        sums = collections.defaultdict(set)
        for r in records:
            sums[r['scale']].add((r['checksum'], r['ops']))
        if any(len(v) != 1 for v in sums.values()):
            sys.exit('%s: the builds did not run the same workload' % directory)
    pooled = collections.defaultdict(lambda: collections.defaultdict(list))
    pads = collections.defaultdict(collections.Counter)
    for name, cls, records in jobs:
        job = analyze_job(records)
        verdict, detail = mode_of(job, records)
        print('== %s (%s)\n  VERDICT: %s\n  %s' % (name, cls, verdict, detail))
        for code, (flagged, rerun, found) in job['B'].items():
            print('  B %s (%s): flagged %d, rerun %d, confirmed sp mod 4096 %s' % (
                code, NAMES[code[:2]], flagged, len(rerun), sorted(found.values())))
            pads[cls][code[:2]] += len(found)
        for name2, mine in job['A'].items():
            pooled[cls][name2].extend(mine)
            slow = [r for r in mine if r['slow']]
            median = statistics.median(r['ns'] for r in mine)
            print('  A %-24s %3d/%-4d slow; median %.2f ns, slow/median %s' % (
                NAMES[name2], len(slow), len(mine), median,
                '%.2f' % (statistics.median(r['ns'] for r in slow) / median) if slow else '-'))
        for name2, (text, here, good) in knockout_verdicts(job).items():
            print('  knockout %-24s %s (A %.3f, confirmed pads %d)' % (NAMES[name2], text, here, good))
        for line in partner(job, records):
            print('  ' + line)
    for cls, builds in sorted(pooled.items()):
        fa, pr = fraction(builds.get('fa', [])), fraction(builds.get('pr', []))
        state = ('NOT REPRODUCED' if fa < 0.015 else
                 'REPRODUCED' if fa >= 0.03 and fa >= 3 * pr else 'INCONCLUSIVE')
        print('== class %s pooled: production-fast %.3f, production %.3f: %s' % (cls, fa, pr, state))
        for name, mine in sorted(builds.items()):
            print('  %-24s %d/%d, confirmed pads %d%s' % (
                NAMES[name], sum(r['slow'] for r in mine), len(mine), pads[cls][name],
                ': ' + knockout_verdict(fa, fraction(mine), pads[cls][name])
                if name in KNOCKOUTS else ''))
        if builds.get('fa'):
            for label, (stat, df, hit, cells) in address_tables(builds['fa']).items():
                print('  %-32s chi2 %6.1f on %2d df%s  %s' % (
                    label, stat, df, '  DEPENDS' if hit else '',
                    ' '.join('%d:%d/%d' % (k, *cells[k]) for k in sorted(cells)) if hit else ''))


# ---------------------------------------------------------------- selftest

def synthetic(kind, seed=1):
    """Records of one job under a known mechanism."""
    rng = random.Random(seed)
    bad = {1024, 1040, 1056, 1072, 1088, 1104, 1120, 1136, 1152, 1168, 1184, 1200}

    def one(code, part, sp, **extra):
        if kind == 'stack':
            moved = 2048 if code == 'ss1' else 0
            slow = code[:2] in ('fa', 'ss', 'mg') and (sp - moved) % 4096 in bad
        elif kind == 'random':
            slow = code[:2] == 'fa' and rng.random() < 0.08
        else:
            slow = False
        record = dict(bin=code, part=part, sp=sp, rc=0, ns=(17.0 if slow else 12.0) + rng.random() * 0.2,
                      scale='1' if part != 'B' else SWEEP_SCALE, exe=rng.randrange(1 << 20) << 12,
                      libc=rng.randrange(1 << 20) << 12, heap=rng.randrange(1 << 20) << 12,
                      processor=rng.randrange(4), checksum=1, ops=1, rep=0, pad=0)
        record.update(extra)
        return record

    records = []
    for code in RATE_BINS + RATE_OTHERS:
        records += [one(code, 'A', (1 << 40) + 16 * rng.randrange(1 << 12)) for _ in range(300)]
    for code in SWEEP_BINS:
        first = [one(code, 'B', (1 << 40) + 65536 - 16 * pad, pad=pad) for pad in range(PADS)]
        flagged, _ = flagged_pads(first)
        records += first
        for rep in (1, 2, 3):
            records += [one(code, 'B', (1 << 40) + 65536 - 16 * pad, pad=pad, rep=rep)
                        for pad in flagged]
    return records


def selftest():
    def check(cond, what):
        if not cond:
            sys.exit('selftest failed: ' + what)

    check(class_of('AMD EPYC 7763 64-Core Processor') == '7763', 'class')
    stat, df = chi2({0: (50, 100), 1: (0, 100)})
    check(df == 1 and stat > CHI2_CRIT[1], 'chi2 dependent')
    check(chi2({0: (5, 100), 1: (5, 100)})[0] == 0, 'chi2 independent')
    check(near(0, {4080}) and near(4080, {0}) and not near(0, {64}), 'circular distance')
    parsed = parse_output('{"ns_per_op":1.5,"user_ms":1,"kernel_ms":0,"faults":2,"checksum":3,"ops":4}\n',
                          'x\nP632 {"startstack":4096,"processor":1,"exe":1,"heap":2,"libc":3,"libm":4,"anon":5}\n')
    check(parsed['ns'] == 1.5 and parsed['sp'] == 4096 and 'startstack' not in parsed, 'parse')
    check(perf_counts('# x\n12;;cycles;1;100\n<not supported>;;foo;0\n') == {'cycles': 12.0}, 'perf parse')
    expected = {'stack': 'STACK OFFSET: B set explains A',
                'random': 'NOT ADDRESS-DETERMINED: flagged pads do not repeat',
                'none': 'NOT REPRODUCED'}
    for kind, want in expected.items():
        records = synthetic(kind)
        job = analyze_job(records)
        got, detail = mode_of(job, records)
        check(got == want, '%s: %s (%s)' % (kind, got, detail))
        if kind == 'stack':
            verdicts = knockout_verdicts(job)
            check(verdicts['mg'][0] == 'keeps the slow mode', 'knockout keeps')
            check(verdicts['np'][0] == 'removes it', 'knockout removes')
            check(any('partner in HeapSlot' in line for line in partner(job, records)), 'partner')
            check(address_tables(job['A']['fa'])['sp mod 4096, 256 B buckets'][2], 'sp table')
            check(not address_tables(job['A']['fa'])['CPU at the end'][2], 'cpu table')
            slow, fast = slow_and_fast_pads(records, 6, 2)
            check(len(slow) == 6 and len(fast) == 2 and not set(slow) & set(fast), 'pad choice')
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / 'machine.txt').write_text('cpu_model: Test 7763\n', encoding='utf-8')
        sink = Sink(root, 'raw.jsonl')
        for record in synthetic('stack'):
            record.pop('slow', None)
            sink.add(record)
        sink.close()
        analyze(argparse.Namespace(dir=[tmp]))
    print('selftest ok')


def digest(args):
    for path in sorted(pathlib.Path(args.bins).iterdir()):
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selftest', action='store_true')
    sub = parser.add_subparsers(dest='command')
    p = sub.add_parser('repro')
    p.add_argument('--p627', default='docs/perf/p627/results')
    p.add_argument('--p630', default='docs/perf/p630')
    for name in ('rate', 'sweep', 'shift', 'perf', 'hashes'):
        p = sub.add_parser(name)
        p.add_argument('--bins', required=True)
        p.add_argument('--out', default='.')
        if name == 'rate':
            p.add_argument('--rounds', type=int, default=ROUNDS)
    p = sub.add_parser('analyze')
    p.add_argument('--dir', action='append', required=True, help='one job directory; repeatable')
    args = parser.parse_args()
    if args.selftest:
        selftest()
    elif args.command:
        {'repro': repro, 'rate': rate, 'sweep': sweep, 'shift': shift, 'perf': perf,
         'hashes': digest, 'analyze': analyze}[args.command](args)
    else:
        parser.error('a command or --selftest is required')


if __name__ == '__main__':
    main()
