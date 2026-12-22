"""P631: activation evidence from the sim job (Callgrind and disassembly); exit 1 if it fails.

python -B -I -X utf8 docs/perf/p631/p631_sim.py <sim output directory>
python -B -I -X utf8 docs/perf/p631/p631_sim.py --selftest
"""
import json
import pathlib
import re
import sys

SCENARIOS = ('grow64', 'regrow', 'wild', 'phase')
ARMS = ('p', 'pn', 'f', 'fs', 'fsq', 'fsx', 'fsqn')
HALF = 'free_magazine_half_at_root'
HALF_LIMIT = 220_000_000
# About 403 M in f: the same saving expressed on the program total.
HALF_SAVING = 183_000_000


def plain(name):
    name = re.sub(r"(\.llvm\.\d+|\.cold|'\d+)+$", '', name)
    return re.sub(r'::h[0-9a-f]{16}$', '', name)


def is_half(name):
    name = plain(name)
    return name.endswith(HALF) or re.search(r'\d+%s(17h[0-9a-f]{16}E)?$' % HALF, name) is not None


def is_promote(name):
    name = plain(name)
    return (re.search(r'ClassLeaves>?::promote$', name) is not None
            or re.search(r'11ClassLeaves7promote(?![A-Za-z_])', name) is not None)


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


def checks(prof, prefetchw):
    """prof[scenario, arm], prefetchw[arm]; returns (name, ok, detail) rows."""
    out = []
    for arm, want in (('p', True), ('f', True), ('pn', False), ('fsqn', False)):
        p = prof['grow64', arm]
        got = executed(p, is_promote)
        n = sum(n for f, n in p['calls'].items() if is_promote(f))
        out.append(('grow64 %s: leaf promotion %s' % (arm, 'runs' if want else 'does not run'),
                    got == want, '%d calls' % n))
    f, fs = prof['grow64', 'f'], prof['grow64', 'fs']
    if executed(f, is_half):
        a, b = inclusive(f, is_half), inclusive(fs, is_half)
        out.append(('grow64 fs: inclusive Ir of %s <= %d' % (HALF, HALF_LIMIT),
                    executed(fs, is_half) and b <= HALF_LIMIT, 'fs %d, f %d' % (b, a)))
        out.append(('grow64 f: the same bound does not hold', a > HALF_LIMIT, 'f %d' % a))
    else:
        a, b = f['total']['Ir'], fs['total']['Ir']
        out.append(('grow64 fs: total Ir <= f - %d (%s is inlined)' % (HALF_SAVING, HALF),
                    b <= a - HALF_SAVING, 'fs %d, f %d' % (b, a)))
    a, b = prof['regrow', 'f']['total']['D1mr'], prof['regrow', 'fs']['total']['D1mr']
    out.append(('regrow fs: D1 read misses within 5 % of f', abs(b - a) <= 0.05 * a,
                'fs %d, f %d' % (b, a)))
    detail = ' '.join('%s=%d' % (v, prefetchw[v]) for v in ARMS)
    for arm in ('f', 'fs', 'fsq'):
        out.append(('prefetchw present in ' + arm, prefetchw[arm] > 0, detail))
    for arm in ('p', 'pn'):
        out.append(('prefetchw absent in ' + arm, prefetchw[arm] == 0, detail))
    # fsx keeps the prefetches of the grouped free-list reader, which is not the issue prefetch.
    out.append(('prefetchw sites: fsx < fsq < fs',
                prefetchw['fsx'] < prefetchw['fsq'] < prefetchw['fs'], detail))
    return out


def run(root):
    root = pathlib.Path(root)
    prof, work = {}, {}
    for s in SCENARIOS:
        for v in ARMS:
            rec = json.loads((root / ('%s-%s.json' % (s, v))).read_text())
            work.setdefault(s, set()).add((rec['checksum'], rec['ops']))
            prof[s, v] = parse((root / ('%s-%s.out' % (s, v))).read_text().splitlines())
    prefetchw = {a: int(n) for a, n in
                 (line.split() for line in (root / 'prefetchw.txt').read_text().splitlines())}
    for s in SCENARIOS:
        for v in ARMS:
            t = prof[s, v]['total']
            print('%-6s %-4s' % (s, v), ' '.join('%s %d' % (e, t[e])
                                                 for e in ('Ir', 'D1mr', 'D1mw', 'DLmr', 'Bcm')),
                  'half_at_root %d' % inclusive(prof[s, v], is_half))
    rows = checks(prof, prefetchw)
    rows += [('%s: one workload in every arm' % s, len(w) == 1, str(sorted(w)))
             for s, w in work.items()]
    for name, ok, detail in rows:
        print('PASS' if ok else 'FAIL', name, '|', detail)
    return all(ok for _, ok, _ in rows)


# --- selftest -------------------------------------------------------------

PROMOTE = 'sefer_segment::x::leaf_classes::ClassLeaves::promote'
HALF_NAME = 'sefer_registry::x::<impl y::HeapCore>::free_magazine_half_at_root'


def synth(promote=True, half=100, d1mr=1000, ir=10_000):
    """A small profile with name compression: main calls promote and half, which calls a leaf."""
    text = ['events: Ir Dr Dw I1mr D1mr', 'positions: line', 'fn=(1) main', '1 5']
    if promote:
        text += ['cfn=(2) ' + PROMOTE, 'calls=3 7', '2 30']
    if half is not None:
        text += ['cfn=(3) ' + HALF_NAME, 'calls=2 9', '+1 %d 1' % half,
                 'fn=(3)', '9 40', 'cfn=(4) leaf', 'calls=1 1', '* %d' % (half - 40),
                 'fn=(4)', '1 %d' % (half - 40)]
    if promote:
        text += ['fn=(2)', '7 30']
    text += ['totals: %d 0 0 0 %d' % (ir, d1mr)]
    return parse(text)


def selftest():
    p = synth(half=500)
    assert inclusive(p, is_half) == 500 and executed(p, is_promote)
    assert not executed(synth(promote=False), is_promote)
    assert is_promote('<a::leaf_classes::ClassLeaves>::promote')
    assert is_promote('_ZN3abc11ClassLeaves7promote17h0123456789abcdefE')
    assert not is_promote('a::ClassLeaves::prepare_leaf') and not is_promote('a::ClassLeaves::promoted')
    assert is_half(HALF_NAME + '::h0123456789abcdef') and not is_half(HALF_NAME + '::{closure#0}')

    big = 403_000_000
    good = {(s, v): synth(promote=v not in ('pn', 'fsqn'), half=big if v == 'f' else 200_000_000)
            for s in SCENARIOS for v in ARMS}
    good_w = {'p': 0, 'pn': 0, 'f': 35, 'fs': 35, 'fsq': 19, 'fsx': 3, 'fsqn': 19}

    def failed(prof=None, w=None):
        rows = checks(dict(good, **{}) if prof is None else prof, good_w if w is None else w)
        return [n for n, ok, _ in rows if not ok]

    assert not failed(), failed()

    def with_(key, value):
        prof = dict(good)
        prof[key] = value
        return failed(prof)

    for arm, promote in (('p', False), ('f', False), ('pn', True), ('fsqn', True)):
        half = big if arm == 'f' else 200_000_000
        assert len(with_(('grow64', arm), synth(promote=promote, half=half))) == 1, arm
    assert with_(('grow64', 'fs'), synth(half=230_000_000))
    assert with_(('grow64', 'fs'), synth(half=None))
    assert with_(('grow64', 'f'), synth(half=210_000_000))
    assert with_(('regrow', 'fs'), synth(d1mr=1060))
    assert not with_(('regrow', 'fs'), synth(d1mr=1049))
    # inlined symbol: the bound moves to the program total
    for fs_ir, ok in ((800_000_000, True), (900_000_000, False)):
        prof = dict(good)
        prof['grow64', 'f'] = synth(half=None, ir=1_000_000_000)
        prof['grow64', 'fs'] = synth(half=None, ir=fs_ir)
        assert (not failed(prof)) == ok
    for arm, n in (('f', 0), ('fs', 19), ('fsq', 0), ('p', 1), ('pn', 1), ('fsx', 19)):
        assert failed(w=dict(good_w, **{arm: n})), arm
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
