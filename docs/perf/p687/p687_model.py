"""P687 (task #637): models of the P675 judge's `large_dense` and of where each
Large block goes on Windows, in `production-fast` and in mimalloc 3.3.2. They
count first-touched 4 KiB pages, which is what the fault counter shows there.
A model, not data. Used by `p687_tables.py`.

The random stream, the cache policy and the region map come from
`docs/perf/p646/p646_replay.py`. Not modelled for our allocator: blocks of
253 KiB and below, decay and purge (the runs are shorter than one second).
"""
import heapq
import importlib.util
import pathlib
import random

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    'p646_replay', HERE.parent / 'p646' / 'p646_replay.py')
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)

KIB, MIB = 1 << 10, 1 << 20
PAGE, SLOT = 4096, 65536
LO, HI = 64 * KIB, 32 * MIB            # block sizes of the judge
NEW_PAGE_COST = 20                     # a first touch, in later page writes


# ---------------------------------------------------------------- the judge
def stream_seed(t):
    """`P678_THREAD` + thread number -> seed (`examples/p675_mt_g1.rs`)."""
    return 0x9E3779B97F4A7C15 ^ ((t + 1) << 32)


class Pages:
    """Pages first touched, resident now and at the peak, given back."""

    def __init__(self):
        self.new = self.resident = self.peak = self.released = 0

    def add(self, n):
        self.new += n
        self.resident += n
        self.peak = max(self.peak, self.resident)

    def sub(self, n):
        self.resident -= n
        self.released += n


class Thread:
    """One thread of the judge; every step yields its modelled duration."""

    def __init__(self, t, heap, heap_mib, rnd, cost, demand):
        self.r = R.Rng(stream_seed(t))
        self.t, self.heap, self.limit = t, heap, heap_mib * MIB
        self.rnd, self.cost, self.demand = rnd, cost, demand
        self.v, self.live, self.live_peak, self.n = [], 0, 0, 0

    def take(self):
        size = self.r.log_size(LO, HI)
        self.n += 1
        block = ((self.t, self.n), size)
        before = self.heap.pages.new
        self.heap.alloc(block[0], size)
        self.live += size
        self.live_peak = max(self.live_peak, self.live)
        self.demand.grow(size)
        fresh = self.heap.pages.new - before
        step = size / PAGE + 20 + self.cost * fresh
        return block, step * self.rnd.uniform(.7, 1.3)

    def give(self, block):
        self.heap.free(block[0])
        self.live -= block[1]
        self.demand.grow(-block[1])

    def fill(self):
        while self.live < self.limit:
            block, step = self.take()
            self.v.append(block)
            yield step

    def churn(self, ops):
        for _ in range(ops):
            k = self.r.below(len(self.v))
            self.give(self.v[k])
            self.v[k], step = self.take()
            yield step

    def drain(self):
        for block in self.v:
            self.give(block)
            yield 1


class Demand:
    """Live bytes of all threads together."""

    def __init__(self):
        self.live = self.peak = 0

    def grow(self, size):
        self.live += size
        self.peak = max(self.peak, self.live)


def together(steps):
    """Run the generators side by side in modelled time."""
    queue = [(0.0, i) for i in range(len(steps))]
    while queue:
        at, i = heapq.heappop(queue)
        step = next(steps[i], None)
        if step is not None:
            heapq.heappush(queue, (at + step, i))


class Result:
    """One modelled process."""


def judge(make, streams, heap_mib=256, ops=1250, warm=0, interleaving=0,
          cost=NEW_PAGE_COST, before_churn=None):
    """`large_dense` with one thread per entry of `streams`. `make(pages, n)`
    returns the heaps of the n threads."""
    pages, demand = Pages(), Demand()
    heaps = make(pages, len(streams))
    rnd = random.Random(interleaving)
    threads = [Thread(t, heaps[i], heap_mib, rnd, cost, demand)
               for i, t in enumerate(streams)]
    out = Result()
    together([x.fill() for x in threads])
    out.fill, out.filled = pages.new, demand.live
    together([x.churn(warm) for x in threads])
    out.warm = pages.new - out.fill
    if before_churn:
        before_churn(heaps)
    together([x.churn(ops) for x in threads])
    out.churn = pages.new - out.fill - out.warm
    out.peak_mib = pages.peak * PAGE // MIB
    out.released = pages.released
    out.shares = [getattr(h, 'grant', 0) for h in heaps]
    together([x.drain() for x in threads])
    out.drained = pages.released - out.released
    out.kept_mib = pages.resident * PAGE // MIB
    out.demand_peak = demand.peak
    out.own_peaks = sum(x.live_peak for x in threads)
    out.heaps = heaps
    return out


class Reuse:
    """Distance, in page writes, between two writes of one 64 KiB slot."""

    def __init__(self):
        self.clock, self.last, self.seen = 0, {}, []
        self.held = []                 # keeps spans alive, so ids stay unique

    def write(self, key):
        if key in self.last:
            self.seen.append(self.clock - self.last[key])
        self.last[key] = self.clock
        self.clock += SLOT // PAGE


# ------------------------------------------------- production-fast, Windows
def windows_large_span(needed):
    """`windows_large_span` of `alloc_core_large.rs` for a fresh block."""
    today = (needed + R.SPAN - 1) // R.SPAN * R.SPAN
    step = max((1 << (needed.bit_length() - 1)) // 8, SLOT)
    return min((needed + step - 1) // step * step, today)


class Budget:
    """`PeakRetentionBudget`: one per process."""

    def __init__(self, mib):
        self.limit, self.taken = mib * MIB, 0


class Cache(R.Today):
    """The Large cache of one heap. `factor`: reuse a span of at most this many
    times the request. `depot`: evicted and refused spans go there first.
    `private`: keep at most these bytes, first in first out, no share."""

    def __init__(self, pages, budget, factor=2, depot=None, private=None):
        super().__init__(peak=True)
        self.pages, self.budget, self.factor = pages, budget, factor
        self.depot, self.private = depot, private
        self.large = self.tail_pages = 0
        self.reuse = self.misses = None
        self.peers = ()

    def fits(self, spans, need):
        return [(m.usable, i) for i, m in spans
                if need <= m.usable <= self.factor * need]

    def spans(self):
        return [(slot, m) for slot, (_, m) in self.cache.items()]

    def took(self, m):
        if self.ext:
            self.live += m.usable
            self.peak = max(self.peak, self.live)

    def alloc(self, bid, size, dense=True):
        if size <= R.SMALL_MAX:
            return
        self.large += 1
        need = windows_large_span(PAGE + size)
        best = min(self.fits(self.spans(), need), default=None)
        fresh = best is None
        if best:
            m = self.take(best[1])
            self.hits += 1
            self.took(m)
        else:
            m = self.depot and self.depot.take(self, need)
            if m:
                self.took(m)
            else:
                m = R.Mapping(need, 0)
                self.note_miss(need)
                self.reserved += 1
        new = self.touch(m, size, dense)
        self.pages.add(new)
        if fresh and self.misses is not None:
            self.misses.append((new, need, self.idle_view(need)))
        elif not fresh:
            self.tail_pages += new
        self.live_maps[bid] = m

    def touch(self, m, size, dense):
        if not dense:                  # the sparse scenarios: three pages
            new = {p for p in (0, 1, 1 + (size - 1) // PAGE) if p not in m.pages}
            m.pages |= new
            return len(new)
        end = 1 + (size + PAGE - 1) // PAGE
        if self.large > 2:             # the gate is open: 64 KiB pages
            end = min((end + 15) // 16 * 16, m.usable // PAGE)
        new = max(0, end - m.prefix)
        m.prefix = max(m.prefix, end)
        if self.reuse:
            for slot in range((size + PAGE + SLOT - 1) // SLOT):
                self.reuse.write((id(m), slot))
            self.reuse.held.append(m)
        return new

    def idle_view(self, need):
        """What lay idle at a miss: own bytes, bytes of all heaps, whether the
        own cache had a larger span, whether another heap had a fitting one."""
        others = [s for p in self.peers if p is not self for s in p.spans()]
        return (self.used, self.used + sum(m.usable for _, m in others),
                any(m.usable > self.factor * need for _, m in self.spans()),
                bool(self.fits(others, need)))

    def note_miss(self, usable):
        if not self.ext:
            return
        self.live += usable
        self.peak = max(self.peak, self.live)
        for i, (gone, at) in enumerate(self.gone):
            if usable <= gone <= self.factor * usable:
                distance = max(self.given_back - at + gone, 1)
                self.gone[i] = (0, 0)
                bucket = min(distance.bit_length() - 1, R.BUCKETS - 1)
                self.hist[bucket] += R.UNIT
                self.extra = self.learned_extra(max(self.peak - R.HEADROOM, 0))
                break

    def release(self, m):
        if self.depot and self.depot.put(m):
            return
        self.released += 1
        self.pages.sub(m.prefix + len(m.pages))

    def admits(self, slot, usable):
        if not self.ext:
            return True
        if not self.seeded:
            others = sum(m.usable for m in self.live_maps.values())
            self.seeded, self.live = True, others
            self.peak = max(self.peak, others + usable)
        opened = R.BASE_SLOTS + self.active
        if slot < opened or (self.try_grow(usable)
                             and slot < R.BASE_SLOTS + self.active):
            return True
        if self.used + usable > max(R.HEADROOM + self.extra, self.peak):
            return False
        need = self.held + usable
        if need > self.grant:
            steps = (need - self.grant + R.SHARE_STEP - 1) // R.SHARE_STEP
            add = steps * R.SHARE_STEP
            if self.budget.taken + add > self.budget.limit:
                return False
            self.grant += add
            self.budget.taken += add
        self.held = need
        self.charged.add(slot)
        return True

    def free(self, bid):
        if bid not in self.live_maps:
            return
        if self.private is None:
            super().free(bid)
            return
        m = self.live_maps.pop(bid)
        if self.ext:
            self.live = max(self.live - m.usable, 0)
        while self.cache and self.used + m.usable > self.private:
            self.release(self.take(min(self.cache, key=lambda s: self.cache[s][0])))
        if m.usable > self.private:
            self.release(m)
            return
        slot = next(i for i in range(256) if i not in self.cache)
        self.ext = self.ext or slot >= R.BASE_SLOTS
        self.cache[slot] = (self.seq, m)
        self.seq += 1
        self.used += m.usable


class Depot:
    """Candidate 3a: idle spans of all heaps, the oldest leaves first."""

    def __init__(self, pages, mib):
        self.pages, self.limit, self.used, self.idle = pages, mib * MIB, 0, []

    def put(self, m):
        if m.usable > self.limit:
            return False
        while self.idle and (self.used + m.usable > self.limit
                             or len(self.idle) >= 256):
            old = self.idle.pop(0)
            self.used -= old.usable
            self.pages.sub(old.prefix + len(old.pages))
        self.idle.append(m)
        self.used += m.usable
        return True

    def take(self, cache, need):
        fit = min(cache.fits(enumerate(self.idle), need), default=None)
        if fit is None:
            return None
        self.used -= fit[0]
        return self.idle.pop(fit[1])


class Regions(R.Regions):
    """Candidates 2 and 3b: the region map of `large-region` with memory
    counted in 64 KiB pages. `limit=False`: no idle limit."""

    def __init__(self, pages, limit=True):
        super().__init__(limit=limit)
        self.pages, self.touched, self.reuse = pages, {}, None

    def alloc(self, bid, size, dense=True):
        if size > R.SMALL_MAX:
            super().alloc(bid, size, dense)

    def free(self, bid):
        if bid in self.live_blocks:
            super().free(bid)

    def map_of(self, region):
        return self.touched.setdefault(region, bytearray(self.n))

    def touch(self, region, start, size, dense):
        n, seen = self.units(size), self.map_of(region)
        self.pages.add(seen.count(0, start, start + n) * (SLOT // PAGE))
        seen[start:start + n] = b'\1' * n
        for slot in range(start, start + n) if self.reuse else ():
            self.reuse.write((region, slot))

    def purge(self, limit):
        for region, (used, dirty) in enumerate(self.maps):
            seen = self.map_of(region)
            for slot in range(self.n):
                if self.idle <= limit:
                    return
                if dirty[slot] and not used[slot]:
                    dirty[slot] = 0
                    self.idle -= self.unit
                    if seen[slot]:
                        seen[slot] = 0
                        self.pages.sub(SLOT // PAGE)


def cache(factor=2, budget=768):
    def make(pages, n):
        shared = Budget(budget)
        heaps = [Cache(pages, shared, factor) for _ in range(n)]
        for heap in heaps:
            heap.peers = heaps
        return heaps
    return make


def hand_over(mib, factor=2):
    """3a: only what the cache gives up goes to the depot."""
    def make(pages, n):
        shared, depot = Budget(768), Depot(pages, mib)
        return [Cache(pages, shared, factor, depot) for _ in range(n)]
    return make


def depot_first(private_mib, mib):
    """A depot that takes all idle spans above a small private part."""
    def make(pages, n):
        depot = Depot(pages, mib)
        return [Cache(pages, Budget(0), 2, depot, private_mib * MIB)
                for _ in range(n)]
    return make


def regions():
    return lambda pages, n: [Regions(pages) for _ in range(n)]


def region_shared():
    return lambda pages, n: [Regions(pages, limit=False)] * n


# ------------------------------------------------------- mimalloc 3.3.2
CHUNK, ARENA_CHUNKS = 512, 32          # 64 KiB slices per chunk, 1 GiB arena
ALL_FREE = (1 << CHUNK) - 1
SMALL, OTHER, MEDIUM, LARGE, HUGE, NONE = range(6)   # `mi_chunkbin_t`
INFO_SLICES = 36                       # assumed size of the arena's own data
MEDIUM_MAX = (512 * KIB - PAGE) // 6   # above it: 4 MiB pages
SINGLE_MIN = 512 * KIB                 # above it: a page per block


def find_run(bits, n):
    """First index of n set bits in a row, or -1."""
    have = 1
    while have < n and bits:
        step = min(have, n - have)
        bits &= bits >> step
        have += step
    return (bits & -bits).bit_length() - 1 if bits else -1


def find_byte(bits):
    return next((i for i in range(0, CHUNK, 8) if bits >> i & 255 == 255), -1)


class MiArena:
    """`slices_free` of one arena: first fit in chunks kept per size kind; a
    thread starts at its own chunk but visits all used chunks before new ones
    (`arena.c`, `bitmap.c`)."""

    def __init__(self):
        self.free = [ALL_FREE] * ARENA_CHUNKS
        self.free[0] &= ~((1 << INFO_SLICES) - 1)
        self.kind = [NONE] * ARENA_CHUNKS
        self.used_max = 0
        self.touched = bytearray(ARENA_CHUNKS * CHUNK * SLOT // PAGE)

    def order(self, kind, thread):
        chunks = [c for c in range(ARENA_CHUNKS)
                  if self.kind[c] == kind and self.free[c]]
        cycle = 1 + self.used_max
        start = thread % cycle
        first = [c for c in chunks if start <= c < cycle]
        return first + [c for c in chunks if not start <= c < cycle]

    def alloc(self, n, thread):
        if n > CHUNK:                  # 32 MiB blocks: two whole chunks
            for c in range(ARENA_CHUNKS - 1):
                if self.free[c] == self.free[c + 1] == ALL_FREE:
                    self.free[c] = 0
                    self.free[c + 1] &= ~((1 << (n - CHUNK)) - 1)
                    self.kind[c] = self.kind[c + 1] = HUGE
                    return c * CHUNK
            return -1
        kind = {1: SMALL, 8: MEDIUM, 64: LARGE}.get(n, OTHER)
        for look in [*range(kind + 1), NONE]:
            for c in self.order(look, thread):
                i = find_byte(self.free[c]) if n == 8 else find_run(self.free[c], n)
                if i < 0:
                    continue
                self.free[c] &= ~(((1 << n) - 1) << i)
                if i == 0 and look == NONE:
                    self.kind[c] = kind
                return c * CHUNK + i
        return -1

    def release(self, index, n):
        c, i = divmod(index, CHUNK)
        while n > 0:
            part = min(n, CHUNK - i)
            self.free[c] |= ((1 << part) - 1) << i
            if self.free[c] == ALL_FREE:
                self.kind[c] = NONE
            self.used_max = max(self.used_max, c)
            n, i, c = n - part, 0, c + 1


class MiProcess:
    """The arenas and the abandoned pages all threads of a process share."""

    def __init__(self, pages):
        self.pages, self.arenas, self.abandoned = pages, [], {}

    def alloc(self, n, thread):
        for a, arena in enumerate(self.arenas):
            i = arena.alloc(n, thread)
            if i >= 0:
                return a, i
        self.arenas.append(MiArena())
        return len(self.arenas) - 1, self.arenas[-1].alloc(n, thread)


class MiPage:
    """A page with several blocks of one size."""

    def __init__(self, arena, index, slices, block, owner):
        self.arena, self.index, self.slices = arena, index, slices
        self.block, self.owner = block, owner
        self.reserved = slices * SLOT // block
        self.capacity = self.used = self.expire = 0
        self.free, self.local, self.mapped = [], [], False


def good_size(size):
    """`_mi_os_good_alloc_size`."""
    for bound, step in ((512 * KIB, PAGE), (2 * MIB, SLOT),
                        (8 * MIB, 256 * KIB), (32 * MIB, MIB)):
        if size < bound:
            return (size + step - 1) // step * step
    return (size + 4 * MIB - 1) // (4 * MIB) * 4 * MIB


def bin_size(size):
    """Block size of `_mi_bin`: four per power of two."""
    words = (size + 7) // 8 - 1
    b = words.bit_length() - 1
    return ((5 + (words >> (b - 2) & 3)) << (b - 2)) * 8


class MiHeap:
    """One thread's heap (`page.c`, `free.c`)."""

    def __init__(self, process, thread):
        self.p, self.thread, self.pages = process, thread, process.pages
        self.queues, self.live, self.retired, self.reuse = {}, {}, [], None

    def touch(self, arena, start, size):
        seen = self.p.arenas[arena].touched
        a, b = start // PAGE, (start + size + PAGE - 1) // PAGE
        self.pages.add(seen.count(0, a, b))
        seen[a:b] = b'\1' * (b - a)
        if self.reuse:
            for slot in range(start // SLOT, (start + size + SLOT - 1) // SLOT):
                self.reuse.write((arena, slot))

    def give_slices(self, page):
        self.p.arenas[page.arena].release(page.index, page.slices)

    def collect_retired(self):
        for page in self.retired[:]:
            page.expire -= 1
            if page.used or page.expire == 0:
                self.retired.remove(page)
                if not page.used:
                    self.queues[page.block].remove(page)
                    self.give_slices(page)
                page.expire = 0

    def alloc(self, bid, size):
        if size > SINGLE_MIN:
            n = (good_size(size) + 128 + SLOT - 1) // SLOT
            arena, index = self.p.alloc(n, self.thread)
            self.live[bid] = (None, arena, index, n)
            self.touch(arena, index * SLOT, size)
            return
        block = bin_size(size)
        page = self.page_with_room(block)
        if page in self.retired:
            self.retired.remove(page)
            page.expire = 0
        if not page.free:
            if page.local:
                page.free, page.local = page.local, []
            else:
                page.free.append(page.capacity)
                page.capacity += 1
        i = page.free.pop()
        page.used += 1
        self.live[bid] = (page, i)
        if page.used == page.reserved:  # full: no owner until a block is freed
            self.queues[block].remove(page)
            page.owner = None
        self.touch(page.arena, page.index * SLOT + i * block, size)

    def page_with_room(self, block):
        queue = self.queues.setdefault(block, [])
        for page in queue:
            if page.free or page.local or page.capacity < page.reserved:
                return page
        self.collect_retired()
        waiting = self.p.abandoned.get(block)
        if waiting:
            page = waiting.pop(0)
            page.mapped, page.owner = False, self
        else:
            n = 8 if block <= MEDIUM_MAX else 64
            page = MiPage(*self.p.alloc(n, self.thread), n, block, self)
        queue.insert(0, page)
        return page

    def free(self, bid):
        page, *where = self.live.pop(bid)
        if page is None:               # a block above 512 KiB: free for all
            arena, index, n = where
            self.p.arenas[arena].release(index, n)
            return
        page.local.append(where[0])
        page.used -= 1
        if page.owner is None:
            self.free_abandoned(page)
        elif page.used == 0:
            queue = page.owner.queues[page.block]
            if len(queue) == 1:
                page.expire = 4
                page.owner.retired.append(page)
            else:
                queue.remove(page)
                self.give_slices(page)

    def free_abandoned(self, page):
        if page.used == 0:
            if page.mapped:
                self.p.abandoned[page.block].remove(page)
            self.give_slices(page)
        elif page.block <= MEDIUM_MAX:
            if not page.mapped:
                page.owner = self
                self.queues[page.block].append(page)
        elif not page.mapped and page.reserved - page.used > page.reserved // 8:
            page.mapped = True
            self.p.abandoned.setdefault(page.block, []).append(page)


def mimalloc(first_thread=1):
    """All threads share the arenas; the worker threads count from 1."""
    def make(pages, n):
        process = MiProcess(pages)
        return [MiHeap(process, first_thread + i) for i in range(n)]
    return make
