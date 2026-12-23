#!/usr/bin/env python3
"""P646 stage 0 replay (task #589): the judge's random stream, then a model of
where each Large block goes and which pages fault. Output = the predictions the
measurement is compared with. A model, not data.

  python -B -I -X utf8 docs/perf/p646/p646_replay.py [--seeds 1,2,3] [--check]

--check verifies the replay against the judge's frozen ops and checksum oracles.
Not modelled: blocks of 253 KiB and below, decay (runs are under 1 s), and for
`wild`/`phase` anything but the Large blocks.
"""
import argparse
import json
import math
import statistics
import sys

M64 = (1 << 64) - 1
KIB, MIB, GIB = 1 << 10, 1 << 20, 1 << 30
PAGE, HUGE = 4 * KIB, 2 * MIB
SMALL_MAX = 258752                     # SegmentLayout::SMALL_MAX
SPAN = 4 * MIB
ADVISE_MIN = 8 * MIB                   # shipped huge-page threshold
HEADROOM = 256 * MIB
BASE_SLOTS, EXT_SLOTS, SLOT_STEP = 8, 248, 8
GONE_N, BUCKETS, UNIT, COVER_PCT = 256, 48, 1 << 8, 90
SHARE_BUDGET, SHARE_STEP = 768 * MIB, 32 * MIB
# plan section 1.4: time = user ms + huge faults * a + small faults * b (ms)
HOSTS = {'EPYC 9V45': (68.0, 0.086, 0.00137), 'Xeon 6975P-C': (128.0, 0.209, 0.00103)}
MEASURED_MI = {'EPYC 9V45': 146, 'Xeon 6975P-C': 320}   # plan section 1.2
MEASURED_MI_PEAK = 1810   # MiB, large_dense seed 1 (P601/P606/P607 raw records)
# the judge oracles of seed 1 (p626_slot_tools.py)
OPS = {'large': 10374, 'wild': 8573461, 'phase': 36626747}
CHECKSUMS = {'large': 27792794690, 'wild': 5661061260, 'phase': 4190168626}
SCENARIOS = ('large_dense', 'large', 'wild', 'phase')


class Rng:
    def __init__(self, seed):
        self.s = seed & M64

    def next(self):
        x = self.s
        x ^= x >> 12
        x = (x ^ (x << 25)) & M64
        x ^= x >> 27
        self.s = x
        return (x * 0x2545F4914F6CDD1D) & M64

    def below(self, n):
        return ((self.next() >> 32) * n) >> 32

    def log_size(self, lo, hi):
        a, b = math.log(lo), math.log(hi)
        u = (self.next() >> 11) / (1 << 53)
        return min(max(int(math.exp(a + (b - a) * u)), lo), hi)


class Run:
    """Drives allocator models with the judge's workload."""

    def __init__(self, models):
        self.models = models
        self.ops = self.sum = self.live = 0
        self.next_id = 0
        self.peak_large_live = 0
        self.large_live = 0
        self.large_allocs = 0

    def alloc(self, size, dense=False):
        self.ops += 1
        self.live += size
        self.sum = (self.sum + size) & M64
        self.next_id += 1
        bid = self.next_id
        first = size & 0xFF
        if size > SMALL_MAX:
            self.large_allocs += 1
            self.large_live += size
            self.peak_large_live = max(self.peak_large_live, self.large_live)
            for m in self.models:
                m.alloc(bid, size, dense)
        if dense:
            pages = (size + PAGE - 1) // PAGE
            first = 0                  # page 0 is rewritten with index 0
            self.sum = (self.sum + page_sum(pages)) & M64
        return (bid, size, first)

    def free(self, b):
        bid, size, first = b
        self.sum = (self.sum + first) & M64
        self.ops += 1
        self.live -= size
        if size > SMALL_MAX:
            self.large_live -= size
            for m in self.models:
                m.free(bid)

    def realloc(self, b, new):
        bid, old, first = b
        self.ops += 1
        self.live += new - old
        self.next_id += 1
        nid = self.next_id
        if old > SMALL_MAX:
            self.large_live -= old
        if new > SMALL_MAX:
            self.large_live += new
            self.peak_large_live = max(self.peak_large_live, self.large_live)
        for m in self.models:
            if old > SMALL_MAX and new > SMALL_MAX:
                m.realloc(bid, nid, new)
            elif old > SMALL_MAX:
                m.free(bid)
            elif new > SMALL_MAX:
                m.alloc(nid, new, False)
        return (nid, new, first)


def page_sum(pages):
    full, rest = divmod(pages, 256)
    return full * (255 * 256 // 2) + rest * (rest - 1) // 2


def large(run, r, dense):
    v = []
    while run.live < GIB:
        v.append(run.alloc(r.log_size(64 * KIB, 32 * MIB), dense))
    for _ in range(5000):
        k = r.below(len(v))
        run.free(v[k])
        v[k] = run.alloc(r.log_size(64 * KIB, 32 * MIB), dense)
    for b in v:
        run.free(b)


def wild(run, r, phased):
    slots, ops, cap = 50_000, 1_000_000, 256 * MIB
    v = [None] * slots
    log_size, below = r.log_size, r.below

    def size(phase):
        if phased:
            if phase % 3 == 0:
                return log_size(8, 64)
            if phase % 3 == 1:
                return log_size(KIB, 16 * KIB)
            return log_size(64 * KIB, MIB)
        x = below(100)
        if x < 70:
            return log_size(8, 256)
        if x < 90:
            return log_size(256, 32 * KIB)
        if x < 99:
            return log_size(32 * KIB, MIB)
        return log_size(MIB, 4 * MIB)

    for i in range(ops):
        phase = i // 100_000
        k = below(slots)
        op = 70 if run.live > cap else below(100)
        if op <= 44:
            if v[k]:
                run.free(v[k])
            v[k] = run.alloc(size(phase))
        elif op <= 64:
            if not v[k]:
                v[k] = run.alloc(size(phase))
        elif op <= 84:
            if v[k]:
                run.free(v[k])
                v[k] = None
        elif op <= 94:
            if v[k]:
                v[k] = run.realloc(v[k], size(phase))
        else:
            burst(run, r)
    for b in v:
        if b:
            run.free(b)


def burst(run, r):
    """1..1000 small blocks allocated, then freed in reverse: ops and sum only."""
    n = 1 + r.below(1000)
    total = first = 0
    for _ in range(n):
        s = r.log_size(8, 128)
        total += s
        first += s & 0xFF
    run.ops += 2 * n
    run.sum = (run.sum + total + first) & M64


# ------------------------------------------------------------------- models
class Faults:
    def __init__(self):
        self.huge = self.small = 0
        self.resident = self.peak = 0

    def add(self, huge=0, small=0):
        self.huge += huge
        self.small += small
        self.resident += huge * HUGE + small * PAGE
        self.peak = max(self.peak, self.resident)


class Mapping:
    """One Large reservation of today's scheme; `adv` = advised prefix bytes."""

    def __init__(self, usable, adv):
        self.usable, self.adv = usable, adv
        self.pages = set()
        self.prefix = 0                  # pages [0, prefix) resident (dense)
        self.chunks = set()

    def touch(self, f, size, dense):
        if dense:
            n = 1 + (size + PAGE - 1) // PAGE
            if n <= self.prefix:
                return
            for c in range(self.prefix // 512, (n - 1) // 512 + 1):
                lo, hi = max(self.prefix, c * 512), min(n, (c + 1) * 512)
                if (c + 1) * HUGE <= self.adv:
                    if c not in self.chunks:
                        self.chunks.add(c)
                        f.add(huge=1)
                else:
                    f.add(small=sum(p not in self.pages for p in range(lo, hi)))
            self.prefix = n
            return
        for p in (0, 1, 1 + (size - 1) // PAGE):
            if p < self.prefix or p in self.pages:
                continue
            c = p // 512
            if (c + 1) * HUGE <= self.adv:
                if c not in self.chunks:
                    self.chunks.add(c)
                    f.add(huge=1)
            else:
                self.pages.add(p)
                f.add(small=1)

    def bytes(self):
        tail = max(0, self.prefix - self.adv // PAGE) * PAGE
        sparse = sum(PAGE for p in self.pages if p >= self.prefix)
        return len(self.chunks) * HUGE + tail + sparse


class Today:
    """Large cache of `production` (adaptive) or `production-fast`
    (`peak=True`), with the shipped huge-page advice or advice on all blocks."""

    def __init__(self, peak=False, advise_all=False):
        self.peak_on, self.advise_all = peak, advise_all
        self.f = Faults()
        self.live_maps = {}
        self.cache = {}                  # slot -> (seq, mapping)
        self.seq = self.used = 0
        self.ext = False
        self.active = 0
        self.gone = [(0, 0)] * GONE_N
        self.gone_next = self.given_back = 0
        self.hist = [0] * BUCKETS
        self.extra = self.live = self.peak = 0
        self.grant = self.held = 0
        self.charged = set()
        self.seeded = False
        self.reserved = self.released = self.hits = 0

    def usable(self, size):
        return (PAGE + size + SPAN - 1) // SPAN * SPAN

    def learning(self):
        return any(self.hist)

    def learned_extra(self, cap):
        total = sum(self.hist)
        if not total:
            return 0
        acc = 0
        for b, w in enumerate(self.hist):
            acc += w
            if acc * 100 >= total * COVER_PCT:
                return min(1 << (b + 1), cap)
        return cap

    def note_gone(self, usable):
        if self.ext:
            self.given_back += usable
            self.gone[self.gone_next] = (usable, self.given_back)
            self.gone_next = (self.gone_next + 1) % GONE_N

    def note_miss(self, usable):
        if not self.ext:
            return
        self.live += usable
        self.peak = max(self.peak, self.live)
        for i, (g, at) in enumerate(self.gone):
            if usable <= g <= 2 * usable:
                d = max(self.given_back - at + g, 1)
                self.gone[i] = (0, 0)
                self.hist[min(d.bit_length() - 1, BUCKETS - 1)] += UNIT
                self.extra = self.learned_extra(max(self.peak - HEADROOM, 0))
                break

    def alloc(self, bid, size, dense):
        need = self.usable(size)
        best = None
        for slot, (_, m) in self.cache.items():
            if need <= m.usable <= 2 * need and (
                    best is None or (m.usable, slot) < (best[0], best[1])):
                best = (m.usable, slot)
        if best:
            m = self.take(best[1])
            self.hits += 1
            if self.ext:
                self.live += m.usable
                self.peak = max(self.peak, self.live)
        else:
            self.note_miss(need)
            end = PAGE + size
            if self.advise_all:
                adv = need // HUGE * HUGE
            else:
                adv = end // HUGE * HUGE if size >= ADVISE_MIN else 0
            m = Mapping(need, adv)
            self.reserved += 1
        m.touch(self.f, size, dense)
        self.live_maps[bid] = m

    def take(self, slot):
        _, m = self.cache.pop(slot)
        self.used -= m.usable
        if slot in self.charged:
            self.charged.discard(slot)
            self.held -= m.usable
        return m

    def release(self, m):
        self.released += 1
        self.f.resident -= m.bytes()

    def free_slot(self):
        for i in range(BASE_SLOTS):
            if i not in self.cache:
                return i
        self.ext = True
        bound = BASE_SLOTS + (EXT_SLOTS if self.peak_on else self.active)
        for i in range(BASE_SLOTS, bound):
            if i not in self.cache:
                return i
        return None

    def try_grow(self, usable):
        if not self.ext or not self.learning() or \
                self.used + usable > HEADROOM + self.extra or self.active >= EXT_SLOTS:
            return False
        self.active = min(self.active + SLOT_STEP, EXT_SLOTS)
        return True

    def admits(self, slot, usable):
        if not self.peak_on or not self.ext:
            return True
        if not self.seeded:
            others = sum(m.usable for m in self.live_maps.values())
            self.seeded, self.live = True, others
            self.peak = max(self.peak, others + usable)
        if slot < BASE_SLOTS + self.active or (
                self.try_grow(usable) and slot < BASE_SLOTS + self.active):
            return True
        if self.used + usable > max(HEADROOM + self.extra, self.peak):
            return False
        need = self.held + usable
        if need > self.grant:
            add = (need - self.grant + SHARE_STEP - 1) // SHARE_STEP * SHARE_STEP
            if self.grant + add > SHARE_BUDGET:
                return False
            self.grant += add
        self.held = need
        self.charged.add(slot)
        return True

    def free(self, bid):
        m = self.live_maps.pop(bid)
        usable = m.usable
        if self.ext:
            self.live = max(self.live - usable, 0)
        while True:
            slot = self.free_slot()
            if slot is not None:
                if self.admits(slot, usable):
                    self.cache[slot] = (self.seq, m)
                    self.seq += 1
                    self.used += usable
                    return
            elif self.try_grow(usable):
                continue
            if not self.cache:
                break
            victim = min(self.cache, key=lambda s: self.cache[s][0])
            v = self.take(victim)
            self.note_gone(v.usable)
            self.release(v)
        self.note_gone(usable)
        self.release(m)

    def realloc(self, old, new_id, size):
        m = self.live_maps[old]
        if PAGE + size <= m.usable:
            self.live_maps[new_id] = self.live_maps.pop(old)
            m.touch(self.f, size, False)
            return
        self.alloc(new_id, size, False)
        self.free(old)

    def summary(self):
        return {'reserved': self.reserved, 'released': self.released,
                'hits': self.hits, 'huge': self.f.huge, 'small': self.f.small,
                'peak_mib': self.f.peak / MIB}


class Regions:
    """Shared regions: best fit and merging over units, whole-region advice.
    `header=0, skip=False` is the mimalloc model (64 KiB slices)."""
    REGION = 256 * MIB

    def __init__(self, unit=64 * KIB, header=PAGE, skip=True, limit=True):
        self.unit, self.header, self.limit = unit, header, limit
        self.n = self.REGION // unit
        self.skip = SPAN // unit if skip and unit < SPAN else 0
        self.maps = []                   # [used bytearray, dirty bytearray]
        self.live_blocks = {}
        self.resident = set()            # (region, 2 MiB chunk)
        self.f = Faults()
        self.live = self.recent = self.idle = 0
        self.carved = self.merged = self.purged = 0

    def runs(self, used):
        i = 0
        while True:
            s = used.find(0, i)
            if s < 0:
                return
            e = used.find(1, s)
            e = self.n if e < 0 else e
            yield s, e
            i = e

    def place(self, need):
        best = None
        for ri, (used, _) in enumerate(self.maps):
            for s, e in self.runs(used):
                start = s + 1 if self.skip and s % self.skip == 0 else s
                if start + need <= e and (best is None or e - s < best[0]):
                    best = (e - s, ri, start)
        if best:
            return best[1], best[2]
        self.maps.append((bytearray(self.n), bytearray(self.n)))
        return len(self.maps) - 1, 1 if self.skip else 0

    def touch(self, ri, start, size, dense):
        base = start * self.unit
        if dense:
            end = base + self.header + size
            chunks = range(base // HUGE, (end - 1) // HUGE + 1)
        else:
            chunks = {base // HUGE, (base + self.header) // HUGE,
                      (base + self.header + size - 1) // HUGE}
        for c in chunks:
            if (ri, c) not in self.resident:
                self.resident.add((ri, c))
                self.f.add(huge=1)

    def take(self, ri, start, n):
        used, dirty = self.maps[ri]
        used[start:start + n] = b'\1' * n
        self.idle -= dirty.count(1, start, start + n) * self.unit
        dirty[start:start + n] = b'\1' * n
        self.live += n * self.unit
        self.recent = max(self.recent, self.live)

    def give(self, ri, start, n):
        used = self.maps[ri][0]
        self.merged += (start > 0 and not used[start - 1]) or (
            start + n < self.n and not used[start + n])
        used[start:start + n] = bytes(n)
        self.live -= n * self.unit
        self.idle += n * self.unit
        limit = 256 * MIB + min(self.recent, SHARE_BUDGET)
        if self.limit and self.idle > limit:
            self.purge(limit)

    def purge(self, limit):
        per = max(self.unit, HUGE) // self.unit
        for ri, (used, dirty) in enumerate(self.maps):
            for c in range(self.n // per):
                if self.idle <= limit:
                    return
                a, b = c * per, (c + 1) * per
                k = dirty.count(1, a, b)
                if k and not used.count(1, a, b):
                    dirty[a:b] = bytes(per)
                    self.idle -= k * self.unit
                    self.purged += 1
                    for h in range(a * self.unit // HUGE, b * self.unit // HUGE):
                        if (ri, h) in self.resident:
                            self.resident.discard((ri, h))
                            self.f.resident -= HUGE

    def units(self, size):
        return (self.header + size + self.unit - 1) // self.unit

    def alloc(self, bid, size, dense):
        n = self.units(size)
        ri, start = self.place(n)
        self.take(ri, start, n)
        self.carved += 1
        self.live_blocks[bid] = (ri, start, n)
        self.touch(ri, start, size, dense)

    def free(self, bid):
        self.give(*self.live_blocks.pop(bid))

    def realloc(self, old, new_id, size):
        ri, start, cur = self.live_blocks[old]
        n = self.units(size)
        used = self.maps[ri][0]
        if n <= cur or (start + n <= self.n and not used.count(1, start + cur, start + n)):
            if n > cur:
                self.take(ri, start + cur, n - cur)
            elif n < cur:
                self.give(ri, start + n, cur - n)
            self.live_blocks[new_id] = (ri, start, n)
            del self.live_blocks[old]
            self.touch(ri, start, size, False)
            return
        self.alloc(new_id, size, False)
        self.free(old)

    def summary(self):
        return {'reserved': len(self.maps), 'released': 0, 'hits': self.carved,
                'huge': self.f.huge, 'small': self.f.small,
                'peak_mib': self.f.peak / MIB, 'merged': int(self.merged),
                'purged_chunks': self.purged}


class Gated:
    """`r64g`: on a dense load the first two Large allocations and the checks
    (after 64, 128, ... 1024, 1024 more) take the old path, the rest the region.
    The model does not simulate residency: it assumes the gate opens at the
    third Large allocation of a dense load, never closes, and never opens on a
    sparse one."""

    def __init__(self):
        self.old, self.new = Today(peak=True), Regions()
        self.where = {}
        self.n = self.calls = 0
        self.period = 64

    def pick(self, dense):
        self.n += dense
        if not dense or self.n <= 2:
            return self.old
        self.calls += 1
        if self.calls < self.period:
            return self.new
        self.calls, self.period = 0, min(2 * self.period, 1024)
        return self.old

    def alloc(self, bid, size, dense):
        m = self.pick(dense)
        self.where[bid] = m
        m.alloc(bid, size, dense)

    def free(self, bid):
        self.where.pop(bid).free(bid)

    def realloc(self, old, new_id, size):
        m = self.where.pop(old)
        self.where[new_id] = m
        m.realloc(old, new_id, size)

    def summary(self):
        a, b = self.old.summary(), self.new.summary()
        return {k: a.get(k, 0) + b.get(k, 0)
                for k in ('reserved', 'released', 'hits', 'huge', 'small', 'peak_mib')}


def arms():
    """Arm name -> model; `prod` and `prod_control` are one model."""
    return {'prod': Today(), 'fast': Today(peak=True),
            'fast_adv': Today(peak=True, advise_all=True), 'r64': Regions(),
            'r64g': Gated(), 'r4m': Regions(unit=SPAN),
            'mi': Regions(header=0, skip=False)}


def replay(scenario, seed, models):
    run = Run(list(models.values()))
    r = Rng(seed | 1)              # enabled.rs
    if scenario in ('large', 'large_dense'):
        large(run, r, scenario == 'large_dense')
    else:
        wild(run, r, scenario == 'phase')
    return run


def report(scenario, seed, run, models, out):
    out.append('## %s seed %d: ops %d, Large allocations %d, peak live Large %.0f MiB'
               % (scenario, seed, run.ops, run.large_allocs, run.peak_large_live / MIB))
    out.append('| arm | reservations | released | huge faults | small faults | peak MiB '
               + ''.join('| %s ms ' % h for h in HOSTS) + '|')
    out.append('|---' * (6 + len(HOSTS)) + '|')
    for name, m in models.items():
        s = m.summary()
        row = '| %s | %d | %d | %d | %d | %.0f ' % (
            name, s['reserved'], s['released'], s['huge'], s['small'], s['peak_mib'])
        for user, a, b in HOSTS.values():
            row += '| %.0f ' % (user + s['huge'] * a + s['small'] * b) \
                if scenario == 'large_dense' else '| - '
        out.append(row + '|')
    if scenario == 'large_dense':
        out.append('')
        out.append('Predicted time over `mi`:')
        for host, (user, a, b) in HOSTS.items():
            t = {n: user + m.summary()['huge'] * a + m.summary()['small'] * b
                 for n, m in models.items()}
            out.append('- %s: ' % host + ', '.join(
                '%s %.2f' % (n, t[n] / t['mi']) for n in t if n != 'mi'))
            out.append('- %s, over the measured mi %d ms: ' % (host, MEASURED_MI[host])
                       + ', '.join('%s %.2f' % (n, t[n] / MEASURED_MI[host]) for n in t))
    if scenario == 'large_dense' and seed == 1:
        out.append('Peak memory over the measured mi %d MiB: ' % MEASURED_MI_PEAK
                   + ', '.join('%s %.2f' % (n, m.summary()['peak_mib'] / MEASURED_MI_PEAK)
                               for n, m in models.items()))
    out.append('Peak memory over `mi`: ' + ', '.join(
        '%s %.2f' % (n, m.summary()['peak_mib'] / models['mi'].summary()['peak_mib'])
        for n, m in models.items() if n != 'mi'))
    out.append('')


def write_predictions(path):
    """Medians over the judge's seeds 2r - 1, r = 1..12."""
    runs = []
    for r in range(1, 13):
        models = arms()
        replay('large_dense', 2 * r - 1, models)
        runs.append({n: m.summary() for n, m in models.items()})

    def med(key):
        return {n: round(statistics.median(x[n][key] for x in runs))
                for n in runs[0]}
    data = {'faults': {n: round(statistics.median(x[n]['huge'] + x[n]['small']
                                                  for x in runs)) for n in runs[0]},
            'huge': med('huge'), 'peak_mib': med('peak_mib'),
            'reserved': med('reserved'), 'released': med('released')}
    data['faults']['prod_control'] = data['faults']['prod']
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=1, sort_keys=True)
        f.write('\n')
    print(json.dumps(data, sort_keys=True))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--seeds', default='1')
    ap.add_argument('--scenarios', default=','.join(SCENARIOS))
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--json', metavar='FILE',
                    help='large_dense predictions, median over the measured seeds')
    a = ap.parse_args()
    if a.json:
        write_predictions(a.json)
        return 0
    out, bad = [], 0
    for scenario in a.scenarios.split(','):
        for seed in map(int, a.seeds.split(',')):
            models = arms() if not a.check else {}
            run = replay(scenario, seed, models)
            if a.check:
                key = 'large' if scenario.startswith('large') else scenario
                want = (OPS[key], CHECKSUMS[key]) if scenario != 'large_dense' else (OPS[key], None)
                ok = seed != 1 or (run.ops == want[0] and want[1] in (None, run.sum))
                bad += not ok
                out.append('%s seed %d: ops %d checksum %d %s' % (
                    scenario, seed, run.ops, run.sum, 'OK' if ok else 'MISMATCH'))
            else:
                report(scenario, seed, run, models, out)
    print('\n'.join(out))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
