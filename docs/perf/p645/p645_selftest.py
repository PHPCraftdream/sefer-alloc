#!/usr/bin/env python3
"""Selftest of the P645 tools: one case per rule that fails when the rule is
broken. Objects and jobs are SYNTHETIC (not measured data) and live in a
temporary directory. Run as `p645_tools.py selftest`.
"""
import json
import os
import pathlib
import struct
import sys
import tempfile

SHA = '6' * 40
NS = {'prod': 1.02, 'prod_control': 1.02, 'fast': 0.90, 'mi': 1.0}
END = {'prod': 300, 'prod_control': 300, 'fast': 1000, 'mi': 500}
CPU = ('CPU X', 'CPU Y', 'CPU Z')


def expect(exc, fn, needle=''):
    try:
        fn()
    except exc as e:
        assert needle in str(e), (needle, str(e))
        return
    raise AssertionError('expected %s %r' % (exc.__name__, needle))


def put(d, name, text):
    (d / name).write_text(text, encoding='utf-8', newline='\n')


# ------------------------------------------------------- synthetic objects
def coff(sections, bigobj=False):
    """sections: [(name, function symbol, is_code)] -> object bytes; names
    longer than 8 bytes go to the string table."""
    strings, symbols, heads = bytearray(4), [], []

    def field(name, symbol):
        raw = name.encode()
        if len(raw) <= 8:
            return raw.ljust(8, b'\0')
        off = len(strings)
        strings.extend(raw + b'\0')
        return struct.pack('<II', 0, off) if symbol else (b'/%d' % off).ljust(8, b'\0')

    entry = '<8sIiHBB' if bigobj else '<8sIhHBB'
    for i, (name, func, code) in enumerate(sections, 1):
        heads.append(field(name, False) + bytes(28)
                     + struct.pack('<I', 0x20 if code else 0x40))
        symbols.append(struct.pack(entry, field(name, True), 0, i, 0, 3, 1))
        symbols.append(bytes(20 if bigobj else 18))
        symbols.append(struct.pack(entry, field(func, True), 0, i, 0x20, 2, 0))
    struct.pack_into('<I', strings, 0, len(strings))
    start = (56 if bigobj else 20) + 40 * len(heads)
    if bigobj:
        head = struct.pack('<HHHHI', 0, 0xFFFF, 2, 0x8664, 0) \
            + bytes.fromhex('c7a1bad1eebaa94baf20faf66aa4dcb8') + bytes(16) \
            + struct.pack('<III', len(sections), start, len(symbols))
    else:
        head = struct.pack('<HHIIIHH', 0x8664, len(sections), 0, start,
                           len(symbols), 0, 0)
    return bytes(head) + b''.join(heads) + b''.join(symbols) + bytes(strings)


def archive(members):
    out = bytearray(b'!<arch>\n')
    for name, body in members:
        out += b'%-16s%-12d%-6d%-6d%-8d%-10d`\n' % (name.encode(), 0, 0, 0, 0, len(body))
        out += body + (b'\n' if len(body) & 1 else b'')
    return bytes(out)


def names(data, bigobj=False):
    base = 56 if bigobj else 20
    n = struct.unpack_from('<I', data, 44)[0] if bigobj else \
        struct.unpack_from('<H', data, 2)[0]
    return [bytes(data[base + 40 * i:base + 40 * i + 8]).rstrip(b'\0').decode()
            for i in range(n)]


def check_patch(L):
    sections = [('.text', 'a_rather_long_function_name', True), ('.text$mn', 'f2', True),
                ('.text$x', 'funclet', True), ('.rdata', 'r', False),
                ('.text.unlikely.', 'cold', True)]
    for big in (False, True):
        data = bytearray(coff(sections, big))
        stats, buckets = {'renamed': 0, 'kept': {}}, {}
        L.patch_file(data, 3, 'o.o', stats, buckets)
        got = names(data, big)
        xy = L.bucket(3, 'a_rather_long_function_name')
        assert got[0] == '.text$' + xy and len(got[0]) == 8, got
        assert got[1] == '.text$' + L.bucket(3, 'f2')
        assert got[2:4] == ['.text$x', '.rdata'] and got[4].startswith('.text$')
        assert stats == {'renamed': 3, 'kept': {'.text$x': 1}}, stats
        assert buckets['a_rather_long_function_name'] == xy
        assert len(data) == len(coff(sections, big))
        assert data.count(got[0].encode()) == 2     # header and section symbol
        again = bytearray(coff(sections, big))
        L.patch_file(again, 3, 'o.o', {'renamed': 0, 'kept': {}}, {})
        assert again == data
        other = bytearray(coff(sections, big))
        L.patch_file(other, 4, 'o.o', {'renamed': 0, 'kept': {}}, {})
        assert other != data
    body = coff(sections)
    rlib = bytearray(archive([('/', b'idx'), ('lib.rmeta', b'rust\0meta-data-bytes'),
                              ('a.o/', body), ('b.o/', body)]))
    stats = {'renamed': 0, 'kept': {}}
    L.patch_file(rlib, 1, 'x.rlib', stats, {})
    assert stats['renamed'] == 6 and len(rlib) == len(archive(
        [('/', b'idx'), ('lib.rmeta', b'rust\0meta-data-bytes'),
         ('a.o/', body), ('b.o/', body)]))
    assert b'rust\0meta-data-bytes' in rlib
    bitcode = bytearray(b'BC\xc0\xde' + bytes(40))
    L.patch_file(bitcode, 1, 'lto.o', stats, {})
    assert stats['bitcode'] == 1 and bitcode == b'BC\xc0\xde' + bytes(40)


def check_map(L):
    head = ' 0001:00000000 00000100H .text$aa  CODE\n'
    rows = ''.join(' 0001:%08x       %s %016x f   lib:%s\n' % (a, n, 0x140001000 + a, o)
                   for a, n, o in ((0, 'f1', 'a.o'), (16, 'f2', 'a.o'),
                                   (32, 'mi_x', 'liblibmimalloc_sys:m.o'),
                                   (48, 'f3', 'a.o')))
    symbols = L.parse_map(head + rows + ' 0002:00000000  data 0000000140009000  a.o\n')
    assert [s[1] for s in symbols] == ['f1', 'f2', 'mi_x', 'f3']
    _h, pairs, good = L.order_evidence(symbols, {'f1': 'aa', 'f2': 'bb', 'f3': 'cc'})
    assert (pairs, good) == (2, 2)
    _h, pairs, good = L.order_evidence(symbols, {'f1': 'cc', 'f2': 'bb', 'f3': 'aa'})
    assert (pairs, good) == (2, 0)
    asm = ('  0000000140001010: prefetchw           byte ptr [rcx]\n'
           '  0000000140001022: prefetchw           byte ptr [rcx]\n'
           '  0000000140001030: mov                 rax,rcx\n')
    assert L.prefetch_symbols(asm, symbols) == ['f2']   # mimalloc's is left out


def check_capture(L, td):
    src = td / 'target'
    src.mkdir()
    for n in ('a.o', 'n.lib'):
        (src / n).write_bytes(b'x')
    rsp = td / 'args'
    L.write_response(rsp, ['/LIBPATH:%s' % src, str(src / 'a.o'), 'n.lib',
                           'kernel32.lib', '/OUT:%s' % (src / 'z.exe'), 'q "w"'])
    args = L.read_args(['@%s' % rsp])
    assert args[-1] == 'q "w"'
    rows = L.capture(args, td / 'cap')
    assert [r[2] for r in rows] == [None, 'in/1/a.o', 'in/2/n.lib', None, None, None]
    assert (td / 'cap' / 'in/2/n.lib').read_bytes() == b'x'


def check_counters(R):
    """Real Windows counters of an exited trivial process."""
    if os.name != 'nt':
        print('p645 selftest: process counters skipped (not Windows)')
        return
    status, out, _e, c = R.launch([sys.executable, '-I', '-c', 'print(1)'])
    assert status == 0 and out.strip() == b'1'
    assert c['peak_ws'] > 1 << 20 and c['peak_commit'] > 1 << 20 and c['cycles'] > 0, c


# ------------------------------------------------------------ synthetic jobs
def launches(Q, ns=None, peak=None):
    out = []
    for s, r, p, a in Q.T.expected_grid():
        ws = (peak or {}).get(a, 100) * Q.T.MIB
        factor = (ns or {}).get(a, NS[a])
        if a == 'fast' and s == 'phase' and p <= 4:
            factor *= 2.0
        rec = {'scenario': s, 'arm': Q.JUDGE_ARM[a], 'seed': 1, 'scale': 1,
               'ops': Q.T.OPS[s], 'checksum': Q.T.CHECKSUMS[s],
               'ns_per_op': 100.0 * factor, 'smaps_errors': 0,
               'end_rss': END[a] * Q.T.MIB, 'peak_rss': ws - Q.T.MIB,
               'user_ms': 1, 'kernel_ms': 1, 'binary_mode': 'feature_off',
               'compact_prefix': dict(Q.T.COMPACT_EXPECTED)}
        out.append({'scenario': s, 'round': r, 'position': p, 'arm': a,
                    'binary': Q.binary_label(a, r), 'stdout': json.dumps(rec) + '\n',
                    'peak_ws': ws, 'peak_commit': 2 * ws, 'cycles': 1000000,
                    'user_100ns': 1000000, 'kernel_100ns': 200000})
    return out


def layouts(prefetch=lambda b: 0 if b == 'A' else 2, good=900, same_order=False):
    return ''.join('%s %d %064x %d %064x 3000 900 %d\n' % (
        b, i, i + 100 * k, prefetch(b),
        1 if same_order else i + 100 * k, good)
        for k, b in enumerate('AB') for i in range(1, 13))


def synthetic(Q, d, cls=CPU[0], run=1, note='', commit=SHA, **kw):
    """A collected job directory."""
    d.mkdir(parents=True)
    put(d, 'order.txt', '\n'.join(Q.T.order_lines()) + '\n')
    put(d, 'launches.jsonl', ''.join(json.dumps(x) + '\n' for x in launches(Q, **kw)))
    Q.collect_dir(d)
    (d / 'launches.jsonl').unlink()
    put(d, 'features.txt', 'production\n')
    put(d, 'features_b.txt', 'production-fast\n')
    put(d, 'cargo-production-line.txt', 'production = ["compact-segment-prefix"]\n')
    put(d, 'cargo-fast-lines.txt',
        'small-lane-batch = ["free-lane-own-bank"]\n'
        'peak-retention = ["large-cache-adaptive"]\n'
        'production-fast = ["production", "small-lane-batch", "peak-retention"]\n')
    put(d, 'commit.txt', commit + '\n')
    put(d, 'tree.txt', '7' * 40 + '\n')
    put(d, 'cargo-lock.sha256', 'a' * 64 + '  Cargo.lock\n')
    put(d, 'machine.txt', 'cpu_model: %s\nrun_id: %d\nrun_attempt: 1\n'
        'dispatch_note: %s\nsynthetic: NOT measured data\n' % (cls, run, note))
    put(d, 'rustc.txt', 'rustc (synthetic)\n')
    put(d, 'layouts.txt', layouts())
    put(d, 'activation.jsonl', ''.join(json.dumps(
        {'scenario': s, 'arm': 'sefer_default', 'ops': Q.T.OPS[s],
         'checksum': Q.T.CHECKSUMS[s], 'config_conflicts': 0,
         'p637': {'on': True, 'pool_limit_segments': 256, 'pool_share_bytes': share,
                  'budget_bytes': Q.P.BUDGET}}) + '\n'
        for s, share in (('grow64', 32 * Q.T.MIB), ('wild', 0))))
    return d


def check_order(Q):
    assert len(Q.T.order_lines()) == 2688 == len(Q.T.expected_grid())
    for r in range(1, Q.ROUNDS + 1):
        o = Q.T.order_for_round(r)
        inside = [(o[i], o[i + 1]) for i in range(31) if i % 4 != 3]
        assert len(set(inside)) == 12 and all(inside.count(p) == 2 for p in inside)
        assert all(x != y for x, y in zip(o, o[1:])), 'an arm follows itself'
        for a in Q.ARMS:
            for p in range(4):
                assert sum(x == a for x in o[p::4]) == 2


def check_job(Q, td):
    j = Q.load_job(synthetic(Q, td / 'ok', peak={'fast': 180}))
    for s in Q.SCENARIOS:
        assert abs(j['results']['prod'][s]['time']['gm'] - 1.02) < 1e-9
        assert j['results']['prod'][s]['memory_pass']
        assert not j['results']['fast'][s]['memory_pass']      # 180 over 100 MiB
        assert j['direct'][s]['commit']['fast'] == 360 * Q.T.MIB
        assert j['direct'][s]['cpu']['mi'] == 120
    assert j['direct']['phase']['slow']['fast'][0] == 12
    assert 'ABOVE' not in Q.render_job(td / 'ok')
    for name, text, needle in (
            ('layouts.txt', layouts(good=500), 'order does not follow'),
            ('layouts.txt', layouts(same_order=True), 'same symbol order'),
            ('layouts.txt', layouts(prefetch=lambda b: 2), 'prefetchw'),
            ('layouts.txt', layouts(prefetch=lambda b: 0), 'prefetchw'),
            ('features_b.txt', 'production\n', 'build B')):
        good = (td / 'ok' / name).read_text(encoding='utf-8')
        put(td / 'ok', name, text)
        expect(Q.Void, lambda: Q.load_job(td / 'ok'), needle)
        put(td / 'ok', name, good)
    rows = launches(Q)
    rows[0]['peak_ws'] = 1
    put(td / 'ok', 'launches.jsonl', ''.join(json.dumps(x) + '\n' for x in rows))
    expect(Q.Invalid, lambda: Q.collect_dir(td / 'ok'), 'below the judge value')


def check_series(Q, td):
    """Census, ledger, stop rule and both verdicts, through the packer."""
    res = td / 'results'
    res.mkdir()
    art = td / 'art'
    for run in range(1, 11):
        d = art / ('c%d' % run)
        d.mkdir(parents=True)
        cls = CPU[0] if run <= 5 else CPU[1] if run <= 9 else CPU[2]
        put(d, 'machine.txt', 'cpu_model: %s\nos_build: 1\nrunner_image: w\n'
            'run_id: %d\nrun_attempt: 1\ndispatch_note: census\n' % (cls, run))
    put(res, 'census.tsv', Q.census_rows(art))
    assert Q.stop_classes(res, [100]) == (CPU[0], CPU[1])    # one of ten is out
    expect(Q.Invalid, lambda: Q.stop_classes(res, [10]), 'later than')
    tasks, ledger = [], ['%d\t%s\tcompleted\tp645 census' % (r, SHA)
                         for r in range(1, 11)]
    for i, run in enumerate(range(101, 108)):
        cls = CPU[0] if i < 4 else CPU[1]
        note = 'trial' if run == 101 else ''
        name = 'j%d' % run
        synthetic(Q, art / name, cls=cls, run=run, note=note,
                  ns={'fast': 0.9, 'prod': 1.2, 'prod_control': 1.2})
        tasks.append({'task_id': name, 'dir': name, 'run_id': run, 'run_attempt': 1,
                      'job': 'p645-slot', 'artifact_name': name})
        ledger.append('%d\t%s\tcompleted\tp645 %s' % (run, SHA, note))
    tj = td / 'tasks.json'
    tj.write_bytes(json.dumps(tasks).encode())
    put(res, 'dispatches.tsv', '\n'.join(ledger) + '\n')
    Q.PACK.build_package(art, tj, res)
    pkg = Q.load_package(res)
    text = Q.render(pkg)
    assert pkg['used'] == 6 and pkg['trials'] == [101], (pkg['used'], pkg['trials'])
    assert 'stop rule: STOP' in text
    assert 'production (`sefer_default`) against mimalloc: NOT MET' in text
    assert 'production-fast (`sefer_default`) against mimalloc: MET' in text
    assert 'strictly faster in 12 of 14' in text, text       # phase is noisy
    pkg['jobs'] = pkg['jobs'][:4]
    pkg['used'] = 3
    assert 'pending' in Q.render(pkg)


def run(Q):
    check_order(Q)
    check_patch(Q.LAYOUT)
    check_map(Q.LAYOUT)
    check_counters(Q.RUN)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        check_capture(Q.LAYOUT, td)
        check_job(Q, td)
        check_series(Q, td)
    print('p645 selftest ok')
    return 0
