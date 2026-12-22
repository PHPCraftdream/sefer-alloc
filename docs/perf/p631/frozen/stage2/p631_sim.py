"""P631 stage 2: activation evidence from the sim job; exit 1 if it fails.

python -B -I -X utf8 docs/perf/p631/p631_sim.py <sim output directory>
python -B -I -X utf8 docs/perf/p631/p631_sim.py --selftest
"""
import json
import pathlib
import re
import sys

# Callgrind runs (shipping binaries) and the arms whose disassembly is counted.
RUNS = tuple([('grow64', a) for a in ('q', 'qr', 'q2', 'all')]
             + [('wild', a) for a in ('q', 'qm', 'qz', 'all')])
PREFETCH_ARMS = ('fs', 'q', 'qr', 'qm', 'qz', 'q2', 'qc', 'all')
CARVE_SCENARIOS = ('grow64', 'growmix', 'regrow', 'wild', 'phase')
# Stage 1 (run 51145960456): 227 evictions under pressure in wild.
EVICTIONS_Q_AT_LEAST = 100
EVICTIONS_AT_MOST = 20
# q2 adds one u16 load, one address and one prefetchw per issue.
Q2_PER_ISSUE = (0.5, 3.5)


def plain(name):
    name = re.sub(r"(\.llvm\.\d+|\.cold|'\d+)+$", '', name)
    return re.sub(r'::h[0-9a-f]{16}$', '', name)


def is_fn(ident):
    def pred(name):
        name = plain(name)
        return name == ident or name.endswith('::' + ident) or re.search(
            r'\d+%s(17h[0-9a-f]{16}E)?$' % ident, name) is not None
    return pred


def is_promote(name):
    name = plain(name)
    return (re.search(r'ClassLeaves>?::promote$', name) is not None
            or re.search(r'11ClassLeaves7promote(?![A-Za-z_])', name) is not None)


IS_REFILL = is_fn('refill_magazine_miss')
IS_EVICT = is_fn('evict_oldest_noting_gone')
IS_POPULATE = is_fn('populate_for_copy')


def parse(lines):
    """Callgrind output: totals per event, inclusive Ir and incoming calls per function."""
    names, events, totals, npos = {}, [], [], 1
    incl, calls = {}, {}
    fn = callee = pending = None

    def resolve(value):
        m = re.match(r'\((\d+)\)(?: (.*))?$', value)
        if not m:
            return value
        if m.group(2) is not None:
            names[m.group(1)] = m.group(2)
        return names[m.group(1)]

    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line[0] in '0123456789+-*':
            tok = line.split()[npos:]
            ir = int(tok[0]) if tok else 0
            if pending is None:
                incl[fn] += ir
            else:
                target, count = pending
                calls[target] = calls.get(target, 0) + count
                if target != fn:
                    incl[fn] += ir
                pending = None
            continue
        head, sep, value = line.partition('=')
        if sep and head in ('fn', 'cfn', 'calls'):
            if head == 'fn':
                fn = resolve(value)
                incl.setdefault(fn, 0)
            elif head == 'cfn':
                callee = resolve(value)
            else:
                pending = (callee, int(value.split()[0]))
        elif line.startswith('events:'):
            events = line.split()[1:]
        elif line.startswith('positions:'):
            npos = len(line.split()) - 1
        elif line.startswith('totals:') or (line.startswith('summary:') and not totals):
            totals = [int(v) for v in line.split()[1:]]
    if not totals or events[:1] != ['Ir']:
        raise ValueError('not a complete Callgrind output')
    totals += [0] * (len(events) - len(totals))
    return {'total': dict(zip(events, totals)), 'incl': incl, 'calls': calls}


def executed(prof, pred):
    return any(map(pred, prof['incl'])) or any(n for f, n in prof['calls'].items() if pred(f))


def inclusive(prof, pred):
    return sum(v for f, v in prof['incl'].items() if pred(f))


def called(prof, pred):
    return sum(n for f, n in prof['calls'].items() if pred(f))


def carve_cost(prof):
    """The magazine refill, which holds the carve, without leaf promotion."""
    return inclusive(prof, IS_REFILL) - inclusive(prof, is_promote)


def checks(prof, records, prefetchw, qm_diag, qc_diag):
    """prof/records[scenario, arm], prefetchw[arm], diagnostic records; (name, ok, detail) rows."""
    out = []
    for arm, want in (('q', True), ('qr', False), ('all', False)):
        p = prof['grow64', arm]
        out.append(('grow64 %s: leaf promotion %s' % (arm, 'runs' if want else 'does not run'),
                    executed(p, is_promote) == want, '%d calls' % called(p, is_promote)))
    q, qr = prof['grow64', 'q'], prof['grow64', 'qr']
    allocs = records['grow64', 'q']['ops'] // 2
    a, b = carve_cost(q), carve_cost(qr)
    # q stores one class byte per carved block (an atomic store, never merged); qr does not.
    out.append(('grow64 qr: refill without promotion is at least 1 instruction per block below q',
                inclusive(q, IS_REFILL) > 0 and inclusive(qr, IS_REFILL) > 0 and a - b >= allocs,
                'q %d, qr %d, %d blocks, %.2f per block' % (a, b, allocs, (a - b) / allocs)))
    n = called(prof['wild', 'q'], IS_EVICT)
    out.append(('wild q: at least %d evictions under pressure' % EVICTIONS_Q_AT_LEAST,
                n >= EVICTIONS_Q_AT_LEAST, '%d' % n))
    for arm in ('qm', 'all'):
        n = called(prof['wild', arm], IS_EVICT)
        out.append(('wild %s: at most %d evictions under pressure' % (arm, EVICTIONS_AT_MOST),
                    n <= EVICTIONS_AT_MOST, '%d' % n))
    for arm, want in (('q', False), ('qz', True), ('all', True)):
        n = called(prof['wild', arm], IS_POPULATE)
        out.append(('wild %s: populate calls %s' % (arm, 'present' if want else 'absent'),
                    (n > 0) == want, '%d' % n))
    extra = (prof['grow64', 'q2']['total']['Ir'] - q['total']['Ir']) / allocs
    out.append(('grow64 q2: %.1f to %.1f instructions per issue above q' % Q2_PER_ISSUE,
                Q2_PER_ISSUE[0] <= extra <= Q2_PER_ISSUE[1], '%.2f' % extra))
    detail = ' '.join('%s=%d' % (v, prefetchw[v]) for v in PREFETCH_ARMS)
    out.append(('prefetchw sites: q below fs', 0 < prefetchw['q'] < prefetchw['fs'], detail))
    out.append(('prefetchw sites: q2 above q', prefetchw['q2'] > prefetchw['q'], detail))
    got = tuple(qm_diag.get(k) for k in
                ('p222_pool_res', 'p222_adaptive_ceiling_resolved', 'config_conflicts'))
    out.append(('qm: pool cap 256, ceiling 256, no config conflict', got == (256, 256, 0),
                'cap, ceiling, conflicts = %r' % (got,)))
    for s in CARVE_SCENARIOS:
        r = qc_diag[s]
        c = r.get('carve_first_counters') or {}
        blocks = c.get('carve_first_blocks_before_first_discovery')
        conflicts = c.get('carve_first_config_conflicts')
        out.append(('qc %s: carve-first serves blocks' % s,
                    r.get('carve_first_resolved') is True and bool(blocks) and conflicts == 0,
                    'resolved %r, blocks %r, conflicts %r'
                    % (r.get('carve_first_resolved'), blocks, conflicts)))
    work = {}
    for (s, _), r in records.items():
        work.setdefault(s, set()).add((r['checksum'], r['ops']))
    out += [('%s: one workload in every arm' % s, len(w) == 1, str(sorted(w)))
            for s, w in sorted(work.items())]
    return out


def record(path):
    """The judge's JSON line of one launch."""
    return json.loads(next(line for line in path.read_text().splitlines()
                           if line.startswith('{')))


def run(root):
    root = pathlib.Path(root)
    prof = {(s, a): parse((root / ('%s-%s.out' % (s, a))).read_text().splitlines())
            for s, a in RUNS}
    records = {(s, a): record(root / ('%s-%s.json' % (s, a))) for s, a in RUNS}
    prefetchw = {a: int(n) for a, n in
                 (line.split() for line in (root / 'prefetchw.txt').read_text().splitlines())}
    qm_diag = record(root / 'diag-qm.json')
    qc_diag = {s: record(root / ('diag-qc-%s.json' % s)) for s in CARVE_SCENARIOS}
    for s, a in RUNS:
        p = prof[s, a]
        print('%-6s %-3s' % (s, a), ' '.join('%s %d' % (e, p['total'][e])
                                             for e in ('Ir', 'D1mr', 'D1mw', 'DLmr', 'Bcm')),
              'carve %d evictions %d populate %d'
              % (carve_cost(p), called(p, IS_EVICT), called(p, IS_POPULATE)))
    rows = checks(prof, records, prefetchw, qm_diag, qc_diag)
    for name, ok, detail in rows:
        print('PASS' if ok else 'FAIL', name, '|', detail)
    return all(ok for _, ok, _ in rows)


# --- selftest -------------------------------------------------------------

PROMOTE = 'sefer_segment::x::leaf_classes::ClassLeaves::promote'
ALLOC = 'sefer_registry::x::<impl y::HeapCore>::refill_magazine_miss'
EVICT = '<sefer_alloc_core::x::AllocCore>::evict_oldest_noting_gone'
POPULATE = 'sefer_platform::os::populate_for_copy'


def synth(promote=False, refill=0, evict=0, populate=0, ir=100_000):
    """A small profile with name compression: main calls each present function."""
    text = ['events: Ir Dr Dw I1mr D1mr', 'positions: line', 'fn=(1) main', '1 5']
    callees = [(2, PROMOTE, 3 if promote else 0, 30), (3, ALLOC, 1 if refill else 0, refill),
               (4, EVICT, evict, 7), (5, POPULATE, populate, 9)]
    for num, name, count, cost in callees:
        if count:
            text += ['cfn=(%d) %s' % (num, name), 'calls=%d 7' % count, '+1 %d' % cost]
    for num, _, count, cost in callees:
        if count:
            text += ['fn=(%d)' % num, '9 %d' % cost]
    text += ['totals: %d' % ir]
    return parse(text)


def selftest():
    p = synth(promote=True, refill=500, evict=227, populate=2)
    assert inclusive(p, IS_REFILL) == 500 and carve_cost(p) == 470
    assert called(p, IS_EVICT) == 227 and called(p, IS_POPULATE) == 2
    assert executed(p, is_promote) and not executed(synth(), is_promote)
    assert is_promote('<a::leaf_classes::ClassLeaves>::promote')
    assert is_promote('_ZN3abc11ClassLeaves7promote17h0123456789abcdefE')
    assert not is_promote('a::ClassLeaves::prepare_leaf')
    assert not is_promote('a::ClassLeaves::promoted')
    assert IS_EVICT(EVICT + '::h0123456789abcdef') and not IS_EVICT(EVICT + '::{closure#0}')
    assert IS_REFILL('_ZN1x20refill_magazine_miss17h0123456789abcdefE')

    prof = {('grow64', 'q'): synth(promote=True, refill=2030),
            ('grow64', 'qr'): synth(refill=1000),
            ('grow64', 'q2'): synth(promote=True, refill=2030, ir=103_000),
            ('grow64', 'all'): synth(refill=1000),
            ('wild', 'q'): synth(evict=227),
            ('wild', 'qm'): synth(),
            ('wild', 'qz'): synth(evict=227, populate=40),
            ('wild', 'all'): synth(evict=5, populate=40)}
    records = {key: {'ops': 2000, 'checksum': 1} for key in RUNS}
    prefetchw = {'fs': 19, 'q': 11, 'qr': 11, 'qm': 11, 'qz': 11, 'q2': 19, 'qc': 11, 'all': 11}
    qm = {'p222_pool_res': 256, 'p222_adaptive_ceiling_resolved': 256, 'config_conflicts': 0}
    carve = {'carve_first_resolved': True, 'carve_first_counters': {
        'carve_first_blocks_before_first_discovery': 9, 'carve_first_config_conflicts': 0}}
    qc = {s: carve for s in CARVE_SCENARIOS}

    def failed(change=(), recs=None, w=None, m=None, c=None):
        rows = checks(prof | dict(change), recs or records, w or prefetchw,
                      m or qm, c or qc)
        return [n for n, ok, _ in rows if not ok]

    assert not failed(), failed()
    def one(key, value):
        return failed({key: value})

    assert one(('grow64', 'q'), synth(refill=2030))
    assert one(('grow64', 'qr'), synth(promote=True, refill=1030))
    assert one(('grow64', 'all'), synth(promote=True, refill=1030))
    # 1000 blocks: q - qr after promotion must be at least 1000
    assert one(('grow64', 'qr'), synth(refill=1001))
    assert not one(('grow64', 'qr'), synth(refill=1000))
    assert one(('grow64', 'qr'), synth())
    assert one(('wild', 'q'), synth(evict=99))
    assert not one(('wild', 'qm'), synth(evict=20))
    assert one(('wild', 'qm'), synth(evict=21))
    assert one(('wild', 'all'), synth(evict=21, populate=40))
    assert one(('wild', 'qz'), synth(evict=227))
    assert one(('wild', 'all'), synth(evict=5))
    assert one(('wild', 'q'), synth(evict=227, populate=1))
    for ir, ok in ((100_400, False), (100_500, True), (103_500, True), (103_600, False)):
        assert (not one(('grow64', 'q2'), synth(promote=True, refill=2030, ir=ir))) == ok, ir
    assert failed(w=dict(prefetchw, q=20, q2=25)) and failed(w=dict(prefetchw, q2=11))
    for key, value in (('p222_pool_res', 4), ('p222_adaptive_ceiling_resolved', 32),
                       ('config_conflicts', 1)):
        assert failed(m=dict(qm, **{key: value})), key
    for bad in ({'carve_first_resolved': False}, {'carve_first_counters': None},
                {'carve_first_counters': {'carve_first_blocks_before_first_discovery': 0,
                                          'carve_first_config_conflicts': 0}},
                {'carve_first_counters': {'carve_first_blocks_before_first_discovery': 9,
                                          'carve_first_config_conflicts': 1}}):
        assert failed(c=dict(qc, wild=dict(carve, **bad))), bad
    assert failed(recs=records | {('wild', 'qm'): {'ops': 2000, 'checksum': 2}})
    print('selftest ok')


def main():
    if sys.argv[1:] == ['--selftest']:
        selftest()
    elif len(sys.argv) == 2:
        sys.exit(0 if run(sys.argv[1]) else 1)
    else:
        raise SystemExit(__doc__)


if __name__ == '__main__':
    main()
