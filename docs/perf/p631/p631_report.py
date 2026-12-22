#!/usr/bin/env python3
"""The P631 report and its summary CSV, written from the packed data. Stdlib only.

  python -B -I -X utf8 docs/perf/p631/p631_report.py --write | --check | --selftest
"""
import contextlib
import csv
import io
import pathlib
import statistics as st
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import p631_pkg as K  # noqa: E402
import p631_text as P  # noqa: E402

REPORT = HERE.parent / 'P631_PRODUCTION_FAST_LEVERS_RESULTS.md'
SUMMARY = HERE.parent / 'P631_PRODUCTION_FAST_LEVERS_RESULTS_summary.csv'
FIELDS = ('stage', 'table', 'group', 'scenario', 'arm', 'reference', 'value', 'low', 'high')
MIB = 1 << 20


def captured(function, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = function(*args)
    return result, out.getvalue()


def gather(work, edit=None):
    """Unpack, run the frozen scripts, and compare their output with the frozen text."""
    data, errors = {}, []
    for stage, prefix in (('stage1', 'p631-'), ('stage2', 'p631b-')):
        root = work / stage
        dirs = K.unpack(HERE / 'raw' / stage, root)
        if edit:
            edit(stage, root)
        an = K.module(HERE / 'frozen' / stage / 'p631_an.py')
        sim = K.module(HERE / 'frozen' / stage / 'p631_sim.py')
        if stage == 'stage1':
            hosts, excluded = an.load(str(root))
            _, verdict = captured(an.report, hosts, excluded)
            ignored, commits = [], []
        else:
            hosts, excluded, ignored, commits = an.load([str(root)])
            _, verdict = captured(an.report, hosts, excluded, ignored, commits)
        errors += K.same_output(stage + ' verdict', verdict,
                                K.text(HERE / 'frozen' / stage / 'verdict.txt'))
        sim_dir = root / (prefix + 'sim-a1')
        passed, activation = captured(sim.run, str(sim_dir))
        errors += K.same_output(stage + ' activation', activation,
                                K.text(sim_dir / 'activation.txt'))
        identity = {name: sorted({K.text(d / name).strip() for d in dirs
                                  if '-time-' in d.name and (d / name).exists()})
                    for name in ('commit.txt', 'tree.txt', 'rustc.txt', 'kernel.txt')}
        data[stage] = {'an': an, 'sim': sim, 'hosts': hosts, 'excluded': excluded,
                       'root': root, 'passed': passed, 'activation': activation,
                       'identity': identity}
    return data, errors


def jobs(stage):
    lines = K.text(HERE / ('jobs_%s.tsv' % stage)).splitlines()
    head = lines[0].split('\t')
    return [dict(zip(head, line.split('\t'))) for line in lines[1:]]


def summary(data):
    rows = []

    def add(stage, table, group, scenario, arm, ref, value, low='', high=''):
        rows.append([stage, table, group, scenario, arm, ref]
                    + ['%.4f' % v if v != '' else '' for v in (value, low, high)])

    one, two = data['stage1'], data['stage2']
    an = one['an']
    amd, intel, cls = an.pools(one['hosts'])
    groups = [('AMD pool', amd), ('Intel pool', intel)] + list(cls.items())
    pairs = [('ctl', 'f')] + [(a, b) for a, b, _ in an.LEVERS] + [('fsqn', 'fsq')]
    for name, hs in groups:
        for s in an.S:
            for a, b in pairs:
                add(1, 'time ratio', name, s, a, b, *an.ratio(hs, s, a, b))
            for a in an.ARMS[:-1]:
                add(1, 'time ratio', name, s, a, 'mi', *an.ratio(hs, s, a, 'mi'))
    an = two['an']
    hosts = two['hosts']
    groups = [(n, hs) for n, hs in an.pools(hosts) if hs] + list(an.classes(hosts).items())
    for name, hs in groups:
        for s in an.S:
            for a, b in (('ctl', 'fs'),) + an.COMPARE + (('fs', 'p'), ('q', 'p')):
                add(2, 'time ratio, min of rounds', name, s, a, b, *an.ratio(hs, s, a, b))
            for a in an.SEFER:
                add(2, 'time ratio, mean of rounds', name, s, a, 'mi',
                    *an.ratio(hs, s, a, 'mi', 'mean'))
    for name, hs in an.classes(hosts).items():
        for s in an.S:
            for a in ('p', 'q', 'qm', 'mi'):
                for key, table, scale in (('end', 'end RSS, MiB', MIB),
                                          ('rss', 'peak RSS, MiB', MIB),
                                          ('cpu_ms', 'process CPU time, ms', 1)):
                    add(2, table, name, s, a, '', st.median(h[key][s, a] for h in hs) / scale)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows(rows)
    return out.getvalue()


def build(work, edit=None):
    data, errors = gather(work, edit)
    return P.render(data, jobs), summary(data), errors


def compare(made, have, name):
    return [] if made == have else ['%s differs from the data; run --write' % name]


def check_files(report, table, report_text, table_text):
    return (compare(report, report_text, REPORT.name)
            + compare(table, table_text, SUMMARY.name))


def inflate(stage, root):
    """One stage 2 host: every `p` launch 1.5 times slower."""
    if stage != 'stage2':
        return
    path = sorted(root.glob('p631b-time-*'))[0] / 'raw.jsonl'
    out = []
    for line in path.read_text(encoding='utf-8').splitlines():
        r = K.json.loads(line)
        if r['v'] == 'p':
            r['rec']['ns_per_op'] *= 1.5
        out.append(K.json.dumps(r, separators=(',', ':')))
    path.write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        report, table, errors = build(pathlib.Path(tmp) / 'a')
        assert not errors, errors
        assert not check_files(report, table, report, table)
        digit = next(i for i in range(report.index('| CPU class'), len(report)) if report[i].isdigit())
        changed = report[:digit] + str((int(report[digit]) + 1) % 10) + report[digit + 1:]
        assert check_files(report, table, changed, table), 'a changed report number passed'
        assert check_files(report, table, report, table.replace('1.0', '1.1', 1)), 'CSV'
        other, other_table, errors = build(pathlib.Path(tmp) / 'b', inflate)
        assert check_files(other, other_table, report, table), 'a changed raw number passed'
        assert errors, 'the frozen output did not notice the changed raw number'
        copy = pathlib.Path(tmp) / 'c'
        copy.mkdir()
        (copy / 'x.txt').write_bytes(b'1\n')
        K.write_manifest(copy)
        assert not K.manifest_errors(copy)
        (copy / 'x.txt').write_bytes(b'2\n')
        assert K.manifest_errors(copy), 'a changed packed file passed'
    print('selftest ok: changed report, CSV, raw record and packed file each fail')


def main():
    if sys.argv[1:] == ['--selftest']:
        selftest()
        return
    if sys.argv[1:] not in (['--write'], ['--check']):
        raise SystemExit(__doc__)
    with tempfile.TemporaryDirectory() as tmp:
        report, table, errors = build(pathlib.Path(tmp))
    if sys.argv[1] == '--write':
        if errors:
            raise SystemExit('\n'.join(errors))
        REPORT.write_bytes(report.encode('utf-8'))
        SUMMARY.write_bytes(table.encode('utf-8'))
        K.write_manifest(HERE)
        print('wrote %s and %s' % (REPORT.name, SUMMARY.name))
        return
    errors += K.manifest_errors(HERE)
    errors += check_files(report, table, K.text(REPORT), K.text(SUMMARY))
    if errors:
        raise SystemExit('\n'.join(errors))
    print('check ok: manifest, frozen outputs, report and summary CSV match the data')


if __name__ == '__main__':
    main()
