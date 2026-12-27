"""P687 (task #637): the computed tables of the research report, and the
predictions the run is compared with.

  python -B -I -X utf8 docs/perf/p687/p687_tables.py [--sparse]
  python -B -I -X utf8 docs/perf/p687/p687_tables.py --predictions FILE

`--predictions` writes only the predictions of report section 3 as JSON.
`--sparse` adds the memory check of candidate 1 (minutes).
"""
import importlib.util
import json
import pathlib
import statistics as st
import sys

HERE = pathlib.Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


M, L = load('p687_model'), load('p687_logs')
MIB = M.MIB
JUDGE = (0, 1, 2, 3)                   # the streams of `four256`
SMALL_FAULTS = 4500                    # per four threads: blocks below 253 KiB
FAST = 'production-fast'


def four(first):
    return tuple(range(first, first + 4))


def of_judge(make, **kw):
    """The four recorded streams, median of five interleavings."""
    runs = [M.judge(make, JUDGE, interleaving=i, **kw) for i in range(5)]
    return runs, lambda f: st.median(getattr(r, f) for r in runs)


def recorded(cell, build, stream, field):
    """Median of one process of `proc4`."""
    return st.median(r[stream]['churn'][field] for r in L.rounds('Windows', cell, build))


def streams_table():
    print('Report 2, one heap per process: model / recorded')
    for t in JUDGE:
        r = M.judge(M.cache(), (t,))
        real = recorded('proc4', FAST, t, L.FAULTS)
        print(f'  stream {t}: cache hits {r.heaps[0].hits}, share {r.shares[0] // MIB} MiB, '
              f'churn faults {r.churn} / {real:.0f} ({100 * r.churn / real - 100:+.1f} %)')


def mimalloc_table():
    print('Report 1.3, mimalloc: model / recorded')
    for t in JUDGE:
        r = M.judge(M.mimalloc(), (t,))
        print(f'  stream {t}: churn faults {r.churn} / {recorded("proc4", "mi", t, L.FAULTS):.0f}')
    apart = sum(M.judge(M.mimalloc(), (t,)).churn for t in JUDGE)
    runs = [M.judge(M.mimalloc(), JUDGE, interleaving=i, cost=c).churn
            for c in (0, 20, 40) for i in range(9)]
    print(f'  four threads, one arena: {min(runs)} to {max(runs)}, median {st.median(runs):.0f}; '
          f'an arena each: {apart}')


def parts_table():
    print('Report 2, the parts of our churn faults, four threads')
    limited, get = of_judge(M.cache())
    _, free = of_judge(M.cache(budget=3072))
    _, merged = of_judge(M.regions())
    fill = limited[0].filled
    pages = lambda b: (b - fill) / 4096
    own = pages(limited[0].own_peaks)
    real = L.middle('Windows', 'four256', FAST, 'churn', L.FAULTS)
    real_free = L.middle('Windows', 'four256', 'budget', 'churn', L.FAULTS)
    rows = {'own live peaks above the fill': own,
            'fragmentation with merging': merged('churn') - own,
            'spans cannot be split or merged': free('churn') - merged('churn'),
            'the budget (recorded)': real - real_free,
            'small blocks, headers': real_free - free('churn')}
    assert abs(sum(rows.values()) - real) < 1
    for name, faults in {**rows, 'sum = recorded': real}.items():
        print(f'  {name:34}{faults:9.0f} {faults / 5000:6.1f}')
    # mimalloc's own timing decides how the live peaks of its threads meet.
    summed = sorted(M.judge(M.mimalloc(), JUDGE, interleaving=i, cost=c).demand_peak
                    for c in (0, 20, 40) for i in range(5))
    together = st.median(summed)
    mi = L.middle('Windows', 'four256', 'mi', 'churn', L.FAULTS) / 5000
    apart = sum(recorded('proc4', 'mi', t, L.FAULTS) for t in JUDGE) / 5000
    print(f'  live MiB: fill {fill / MIB:.0f}, sum of own peaks {limited[0].own_peaks / MIB:.0f}, '
          f'peak of the sum {together / MIB:.0f} [{summed[0] / MIB:.0f}, {summed[-1] / MIB:.0f}]')
    print(f'  mimalloc per replacement: one process {mi:.1f} = {pages(together) / 5000:.1f} + '
          f'{mi - pages(together) / 5000:.1f}, four {apart:.1f} = {own / 5000:.1f} + '
          f'{apart - own / 5000:.1f}')
    print(f'  model of today: churn {get("churn"):.0f}, final frees {get("drained"):.0f} pages')


def misses_table():
    def watch(heaps):
        for h in heaps:
            h.misses, h.base = [], (h.large, h.tail_pages)
    r = M.judge(M.cache(), JUDGE, before_churn=watch)
    misses = [m for h in r.heaps for m in h.misses]
    pages = sum(m[0] for m in misses)
    mean = lambda f: sum(m[0] * f(m) for m in misses) / pages
    print('Report 2, cache misses in churn')
    print(f'  Large allocations {sum(h.large - h.base[0] for h in r.heaps)}, misses {len(misses)}, '
          f'{100 * pages / r.churn:.0f} % of the churn faults')
    print(f'  weighted by pages: own idle {mean(lambda m: m[2][0]) / MIB:.0f} MiB, all heaps '
          f'{mean(lambda m: m[2][1]) / MIB:.0f} MiB; own idle bytes enough '
          f'{100 * mean(lambda m: m[2][0] >= m[1]):.0f} %, a span above twice the size idle '
          f'{100 * mean(lambda m: m[2][2]):.0f} %, a fitting span in another heap '
          f'{100 * mean(lambda m: m[2][3]):.0f} %')


def spread(make, streams):
    """Churn faults over nine interleavings at each of three costs of a fault:
    smallest, median, largest."""
    runs = sorted(M.judge(make, streams, interleaving=i, cost=c).churn
                  for c in (0, 20, 40) for i in range(9))
    return [runs[0], st.median(runs), runs[-1]]


def predictions():
    """Churn faults per `P678_THREAD`, in whole thousands: ours, mimalloc's, and
    mimalloc's if every thread had an arena of its own. 0 is recorded (P678)."""
    out = {}
    for first in (0, 4, 8, 12, 16):
        out[first] = {
            'ours': [x + SMALL_FAULTS for x in spread(M.cache(), four(first))],
            'mi': spread(M.mimalloc(), four(first)),
            'mi_apart': sum(M.judge(M.mimalloc(), (t,)).churn for t in four(first))}
    for name, build in (('ours', FAST), ('mi', 'mi')):
        runs = sorted(r[0]['churn'][L.FAULTS] for r in L.rounds('Windows', 'four256', build))
        out[0][name] = [runs[0], st.median(runs), runs[-1]]
    thousands = lambda x: round(x / 1000) * 1000
    return {k: {n: thousands(x) if n == 'mi_apart' else list(map(thousands, x))
                for n, x in v.items()} for k, v in out.items()}


def predictions_table():
    print('Report 3, predictions: smallest to largest (median)')
    for first, p in predictions().items():
        ours, mi = p['ours'], p['mi']
        print(f'  {first:2}: ours {ours[0]} to {ours[2]} ({ours[1]}), mimalloc {mi[0]} to {mi[2]} '
              f'({mi[1]}), ratio of the medians {ours[1] / mi[1]:.1f}; '
              f'mimalloc with separate arenas {p["mi_apart"]}')


CANDIDATES = {
    'today': M.cache(), '1 wider reuse': M.cache(factor=4),
    '2 regions per heap': M.regions(), '3a hand over 512 MiB': M.hand_over(512),
    '3b one region set': M.region_shared(), 'depot, 32 MiB private': M.depot_first(32, 1024)}


def candidates_table():
    print('Report 4, candidates: churn faults of the judge, of 10 other sets of four heaps, of 40')
    print('  other heaps of 256 MiB (fewer than today in), of 6 heaps of 1 GiB; peak and kept MiB')
    base = one = None
    result = {}
    for name, make in CANDIDATES.items():
        _, get = of_judge(make)
        _, warm = of_judge(make, ops=5000, warm=2500)
        sets = [M.judge(make, four(4 + 4 * i), interleaving=4 + 4 * i).churn for i in range(10)]
        singles = [M.judge(make, (t,)).churn for t in range(4, 44)]
        big = [M.judge(make, (t,), 1024, 5000).churn for t in range(4, 10)]
        base, one = base or st.mean(sets), one or singles
        fewer = sum(a < b for a, b in zip(singles, one))
        result[name] = (get('churn'), get('drained'), warm('churn'))
        print(f'  {name:22}{get("churn"):8.0f} |{st.mean(sets):8.0f} ({100 * st.mean(sets) / base - 100:+.0f} %)'
              f' |{st.mean(singles):8.0f} ({fewer:2}) |{st.mean(big):8.0f} | peak {get("peak_mib"):.0f}, '
              f'kept {get("kept_mib"):.0f}')
    return result


def time_table(result):
    """Recorded time of `four256` plus the change in faults at the fitted price
    per page (or 60 % of it) and the change in the final frees."""
    print('Report 4, estimated time / mimalloc: cold (at 60 % of the page price), machines, warm')
    churn0, drain0, warm0 = result['today']

    def of(build, cell, host, f):
        return st.median(f(r[0]) for r in L.rounds('Windows', cell, build, host))

    wall, warm_us = (lambda r: r['wall_us']), (lambda r: r['churn'][L.US])
    for name, (churn, drain, warm) in result.items():
        cold, cheap, hot = [], [], []
        for h in L.HOSTS:
            price, _ = L.page_price('four256', 'four256warm', FAST, h)
            frees = of(FAST, 'four256', h, lambda r: r['drain'][L.US]) * (drain / drain0 - 1)
            for share, out in ((1, cold), (.6, cheap)):
                out.append((of(FAST, 'four256', h, wall) + (churn - churn0) / 4 * price * share
                            + frees) / of('mi', 'four256', h, wall))
            hot.append((of(FAST, 'four256warm', h, warm_us) + (warm - warm0) / 4 * price)
                       / of('mi', 'four256warm', h, warm_us))
        print(f'  {name:22}{L.gmean(cold):.2f} ({L.gmean(cheap):.2f}), '
              f'{" ".join(f"{x:.2f}" for x in cold)}, {L.gmean(hot):.2f}')
    price, _ = L.page_price('four256', 'four256warm', FAST, '2')
    over = of(FAST, 'four256', '2', wall) - 1.10 * of('mi', 'four256', '2', wall)
    frees = of(FAST, 'four256', '2', lambda r: r['drain'][L.US])
    print(f'  machine 2 to 1.10: {over * 4 / price:.0f} faults fewer, or {(over - frees) * 4 / price:.0f}'
          ' without the final frees')


def reuse_table():
    print('Report 1.5 and 4, warm cell: median distance between two writes of a slot, in pages, '
          'and the share below 131072')
    for name, make in (('ours', M.cache()), ('mimalloc', M.mimalloc()), ('regions', M.regions())):
        row = []
        for t in JUDGE:
            def watch(heaps):
                heaps[0].reuse = M.Reuse()
            r = M.judge(make, (t,), ops=5000, warm=2500, before_churn=watch)
            seen = sorted(r.heaps[0].reuse.seen)
            row.append(f'{seen[len(seen) // 2]} {sum(d < 131072 for d in seen) / len(seen):.2f}')
        print(f'  {name:10}', ' | '.join(row))


def linux_table():
    """Regions in 2 MiB pages. Price of one huge fault in wall time per thread:
    what mimalloc gains from sharing over what it saves."""
    def huge(make):
        out = []
        for i in range(9):
            heaps = []

            def build(pages, n):
                heaps[:] = make(n)
                for h in heaps:
                    h.pages = pages
                return heaps
            M.judge(build, JUDGE, interleaving=i,
                    before_churn=lambda _: heaps.append(sum({id(h): h.f.huge for h in heaps}.values())))
            before = heaps.pop()
            out.append(sum({id(h): h.f.huge for h in heaps}.values()) - before)
        return sorted(out)

    class Huge(M.R.Regions):
        def alloc(self, bid, size):
            if size > M.R.SMALL_MAX:
                super().alloc(bid, size, True)

        def free(self, bid):
            if bid in self.live_blocks:
                super().free(bid)
    apart = huge(lambda n: [Huge() for _ in range(n)])
    shared = huge(lambda n: [Huge(limit=False)] * n)
    saved = apart[4] - shared[4]
    prices, now, then = [], [], []
    for h in L.HOSTS:
        us = lambda b, c, f=L.US: L.middle('Linux', c, b, 'churn', f, hosts=h)
        fewer = us('mi', 'proc4', L.FAULTS) - us('mi', 'four256', L.FAULTS) / 4
        prices.append((us('mi', 'proc4') - us('mi', 'four256')) / fewer)
    for h in L.HOSTS:
        ours, theirs = (st.median(r[0]['wall_us'] for r in L.rounds('Linux', 'four256', b, h))
                        for b in (FAST, 'mi'))
        now.append(ours / theirs)
        then.append([(ours - saved / 4 * p) / theirs for p in (min(prices), max(prices))])
    print(f'Report 4, Linux, 2 MiB faults in churn: a set per heap {apart[4]}, one set {shared[4]} '
          f'[{shared[0]}, {shared[-1]}]')
    print(f'  price {min(prices):.0f} to {max(prices):.0f} us; time / mimalloc {L.gmean(now):.3f} now, '
          f'{L.gmean([t[1] for t in then]):.2f} to {L.gmean([t[0] for t in then]):.2f} with one set')


def sparse_table():
    print('Report 4, candidate 1 without the gate, sparse G1 scenarios: peak resident Large MiB')
    for scenario in ('large', 'wild', 'phase'):
        for seed in (1, 3, 5):
            peaks = []
            for factor in (2, 4):
                pages = M.Pages()
                heap = M.Cache(pages, M.Budget(768), factor)
                M.R.replay(scenario, seed, {'heap': heap})
                peaks.append(pages.peak * 4096 / MIB)
            print(f'  {scenario} {seed}: {peaks[0]:.1f}, factor 4 {peaks[1]:.1f}', flush=True)


def main(argv):
    if argv[:1] == ['--predictions']:
        text = json.dumps(predictions(), indent=1) + '\n'
        pathlib.Path(argv[1]).write_text(text, encoding='utf-8', newline='\n')
        return
    streams_table()
    mimalloc_table()
    parts_table()
    misses_table()
    predictions_table()
    time_table(candidates_table())
    reuse_table()
    linux_table()
    if '--sparse' in argv:
        sparse_table()


if __name__ == '__main__':
    main(sys.argv[1:])
