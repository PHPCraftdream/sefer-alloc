#!/usr/bin/env python3
"""The P632 report and its summary CSV, written from the packed data. Stdlib only.

  python -B -I -X utf8 docs/perf/p632/p632_report.py --write | --check | --selftest
"""
import argparse
import collections
import contextlib
import csv
import io
import json
import pathlib
import re
import statistics as st
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'p631'))
sys.path.insert(0, str(HERE))
import p631_pkg as K  # noqa: E402
import p632_text as P  # noqa: E402

REPORT = HERE.parent / 'P632_PRODUCTION_FAST_SLOW_MODE_RESULTS.md'
SUMMARY = HERE.parent / 'P632_PRODUCTION_FAST_SLOW_MODE_RESULTS_summary.csv'
FIELDS = ('stage', 'scope', 'part', 'condition', 'build', 'slow', 'launches')


def gather(work, edit=None):
    data, errors = {}, []
    for stage in ('stage1', 'stage2'):
        dirs = K.unpack(HERE / 'raw' / stage, work / stage)
        if edit:
            edit(stage, dirs)
        tool = K.module(HERE / 'frozen' / stage / 'p632_tools.py')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            tool.analyze(argparse.Namespace(dir=[str(d) for d in dirs]))
        errors += K.same_output(stage + ' verdict', out.getvalue(),
                                K.text(HERE / 'frozen' / stage / 'pooled.txt'))
        jobs = []
        for d in dirs:
            cpu = re.search(r'cpu_model: (.*)', (d / 'machine.txt').read_text('utf-8')).group(1)
            jobs.append((d, tool.class_of(cpu)))
        identity = {name: sorted({K.text(d / name).strip() for d in dirs})
                    for name in ('commit.txt', 'tree.txt', 'rustc.txt')}
        data[stage] = {'tool': tool, 'jobs': jobs, 'identity': identity}
    return data, errors


def stage1_classes(data):
    """{class: {build: records}}, {class: {build: confirmed pads}} as the tool pools them."""
    tool = data['stage1']['tool']
    pooled = collections.defaultdict(lambda: collections.defaultdict(list))
    pads = collections.defaultdict(collections.Counter)
    for d, cls in data['stage1']['jobs']:
        job = tool.analyze_job(tool.read_records(d))
        for name, records in job['A'].items():
            pooled[cls][name].extend(records)
        for code, (_, _, found) in job['B'].items():
            pads[cls][code[:2]] += len(found)
    return dict(sorted(pooled.items())), pads


def stage2_classes(data):
    """{class or 'pool': (cells, pads, values)}, {class: [job states]}."""
    tool = data['stage2']['tool']
    by_class = collections.defaultdict(lambda: ({}, {}, collections.defaultdict(list)))
    states = collections.defaultdict(list)
    for d, cls in data['stage2']['jobs']:
        cells, pads, _, groups = tool.job_data(tool.read_records(d))
        states[cls].append(tool.verdicts(cells, pads)[0])
        total, total_pads, values = by_class[cls]
        tool.add_cells(total, cells)
        for arm, found in pads.items():
            total_pads.setdefault(arm, set()).update(found)
        for key, group in groups.items():
            values[key].extend(group)
    out = dict(sorted(by_class.items()))
    total, total_pads, values = {}, {}, collections.defaultdict(list)
    for cls, (cells, pads, group) in out.items():
        if tool.verdicts(cells, pads)[0] != 'REPRODUCED':
            continue
        tool.add_cells(total, cells)
        for arm, found in pads.items():
            total_pads.setdefault(arm, set()).update(found)
        for key, g in group.items():
            values[key].extend(g)
    out['pool'] = (total, total_pads, values)
    return out, dict(states)


def summary(one, two):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(FIELDS)
    for cls, builds in one[0].items():
        for name, records in sorted(builds.items()):
            writer.writerow([1, cls, 'A', 'stage 1 set-up', name,
                             sum(r['slow'] for r in records), len(records)])
    for cls, (cells, _, _) in two[0].items():
        for (part, cond, arm), (slow, total) in sorted(cells.items()):
            writer.writerow([2, cls, part, cond, arm, slow, total])
    return out.getvalue()


def build(work, edit=None):
    data, errors = gather(work, edit)
    one, two = stage1_classes(data), stage2_classes(data)
    return P.render(data, one, two), summary(one, two), errors


def compare(made, have, name):
    return [] if made == have else ['%s differs from the data; run --write' % name]


def check_files(report, table, report_text, table_text):
    return (compare(report, report_text, REPORT.name)
            + compare(table, table_text, SUMMARY.name))


def inflate(stage, dirs):
    """One stage 2 job: one `production` launch of part A twice as slow."""
    if stage != 'stage2':
        return
    path = dirs[0] / 'raw.jsonl'
    out, n = [], 0
    for line in path.read_text(encoding='utf-8').splitlines():
        r = json.loads(line)
        if r['part'] == 'A' and r['bin'].startswith('p-'):
            n += 1
            if n == 1:
                r['rec']['ns_per_op'] *= 2
        out.append(json.dumps(r, separators=(',', ':')))
    path.write_text('\n'.join(out) + '\n', encoding='utf-8', newline='\n')


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        report, table, errors = build(pathlib.Path(tmp) / 'a')
        assert not errors, errors
        assert not check_files(report, table, report, table)
        digit = next(i for i in range(report.index('| '), len(report)) if report[i].isdigit())
        changed = report[:digit] + str((int(report[digit]) + 1) % 10) + report[digit + 1:]
        assert check_files(report, table, changed, table), 'a changed report number passed'
        assert check_files(report, table, report, table.replace('0', '1', 1)), 'CSV'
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
