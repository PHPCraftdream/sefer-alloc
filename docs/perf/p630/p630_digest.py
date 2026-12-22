#!/usr/bin/env python3
"""P630 digest: allocation levers on the compact own-segment bank, runs 50997173174 and 51009166138.

Stdlib only. Run from the repository root:

    python -B -I docs/perf/p630/p630_digest.py --check
    python -B -I docs/perf/p630/p630_digest.py --selftest
    python -B -I docs/perf/p630/p630_digest.py --write            # report blocks and CSV
    python -B -I docs/perf/p630/p630_digest.py --write-manifest
"""
import argparse, gzip, hashlib, importlib.util, json, pathlib, re, shutil, sys, tempfile

REPORT = 'P630_ALLOCATION_LEVERS_RESULTS.md'
SUMMARY = 'P630_ALLOCATION_LEVERS_RESULTS_summary.csv'


def load_module(name):
    # -I keeps the script directory off sys.path, so siblings are loaded by path.
    spec = importlib.util.spec_from_file_location(name, pathlib.Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


D = load_module('p630_data')
R = load_module('p630_render')
R.D = D


def marker(name):
    return '<!-- BEGIN p630:%s -->' % name, '<!-- END p630:%s -->' % name


def apply_blocks(text, rendered):
    names = re.findall(r'<!-- BEGIN p630:(\w+) -->', text)
    D.need(sorted(names) == sorted(rendered), 'report', 'block set differs: %s' % sorted(set(names) ^ set(rendered)))
    for name, body in rendered.items():
        begin, end = marker(name)
        D.need(text.count(begin) == 1 and text.count(end) == 1, 'report', name + ': marker count')
        head, rest = text.split(begin)
        _, tail = rest.split(end)
        text = head + begin + '\n' + body + '\n' + end + tail
    return text


def compute(pkg):
    work = {}
    hosts = D.load_time(pkg, work)
    jobs = D.load_jobs(pkg, hosts)
    D.check_attempts(pkg, jobs)
    sim, prefetchw = D.load_sim(pkg, work)
    activation = D.check_activation(sim, prefetchw)
    D.check_sim_script(pkg, sim)
    out = D.frozen(pkg)
    lines = D.check_verdicts(pkg, out)
    args = (pkg, hosts, out, sim, prefetchw, activation)
    return (R.blocks(pkg, hosts, jobs, out, sim, prefetchw, activation), R.summary_csv(*args),
            (len(sim), lines, out['stage2'][1]['cur']))


def check(perf):
    pkg = perf / 'p630'
    D.check_manifest(pkg)
    whole, cut = D.check_originals(pkg)
    rendered, table, (sims, lines, choice) = compute(pkg)
    report = (perf / REPORT).read_text(encoding='utf-8')
    D.need(apply_blocks(report, rendered) == report, 'report', 'generated blocks differ from the raw data')
    D.need((perf / SUMMARY).read_text(encoding='utf-8') == table, 'csv', 'summary CSV differs from the raw data')
    return ('%d files identical to the input, %d raw.jsonl cut to fields; %d simulation outputs; both verdict '
            'files reproduced line for line (%d lines); choice %s' % (whole, cut, sims, lines, choice))


def write(perf):
    rendered, table, _ = compute(perf / 'p630')
    path = perf / REPORT
    path.write_bytes(apply_blocks(path.read_text(encoding='utf-8'), rendered).encode('utf-8'))
    (perf / SUMMARY).write_bytes(table.encode('utf-8'))


def write_manifest(pkg):
    text = json.dumps(D.build_manifest(pkg), indent=1, sort_keys=True) + '\n'
    (pkg / 'manifest.sha256.json').write_bytes(text.encode('utf-8'))


# ---------------------------------------------------------------- selftest

def edit_gz(path, fn):
    stamp = int.from_bytes(path.read_bytes()[4:8], 'little')   # keep the header time: it is checked
    path.write_bytes(gzip.compress(fn(D.gz_text(path)).encode('utf-8'), 9, mtime=stamp))


def raw_path(perf):
    return perf / 'p630' / 'raw' / 'stage2' / 'time' / 'p571b-time-2-a2' / 'raw.jsonl.gz'


def rehash_original(perf, path):
    """Accept a damaged file as if it had been the input, so the next check has to catch it."""
    pkg = perf / 'p630'
    originals = json.loads((pkg / 'originals.sha256.json').read_text(encoding='utf-8'))
    rel = path.relative_to(pkg / 'raw').as_posix()
    data = path.read_bytes()
    if rel not in originals:
        rel, data = rel[:-3], gzip.decompress(data)
    originals[rel] = [len(data), hashlib.sha256(data).hexdigest()]
    (pkg / 'originals.sha256.json').write_bytes((json.dumps(originals, indent=1, sort_keys=True) + '\n').encode())
    write_manifest(pkg)


def corrupt_bytes(perf):
    data = bytearray(raw_path(perf).read_bytes())
    data[len(data) // 2] ^= 0xFF
    raw_path(perf).write_bytes(bytes(data))


def change_value(perf):
    def scale(text):
        out, hits = [], 0
        for ln in text.splitlines():
            r = json.loads(ln)
            if r['v'] == 'dcw' and r['rec']['scenario'] == 'grow64':
                r['rec']['ns_per_op'] = round(r['rec']['ns_per_op'] * 0.9, 3)
                hits += 1
                ln = json.dumps(r, separators=(',', ':'))
            out.append(ln)
        assert hits == 36, hits
        return '\n'.join(out) + '\n'
    edit_gz(raw_path(perf), scale)
    write_manifest(perf / 'p630')


def missing_record(perf):
    edit_gz(raw_path(perf), lambda text: '\n'.join(text.splitlines()[:-1]) + '\n')
    write_manifest(perf / 'p630')


def chain_call(perf):
    path = perf / 'p630' / 'raw' / 'stage1' / 'sim' / 'wild-k.out.gz'
    edit_gz(path, lambda t: t + 'cfn=(999999) x::lane_second_chance\ncalls=1 0\n0 0\n')
    rehash_original(perf, path)


def no_prefetch(perf):
    path = perf / 'p630' / 'raw' / 'stage2' / 'sim' / 'prefetchw.txt.gz'
    edit_gz(path, lambda t: t.replace('w3 16', 'w3 0'))
    rehash_original(perf, path)


def changed_verdict(perf):
    path = perf / 'p630' / 'frozen' / 'verdict_stage2.txt'
    text = path.read_text(encoding='utf-8')
    assert 'CHOICE: dcw' in text
    path.write_bytes(text.replace('CHOICE: dcw', 'CHOICE: dw').encode('utf-8'))
    originals = perf / 'p630' / 'originals.sha256.json'
    data = D.lf_bytes(path)
    entry = '"frozen/verdict_stage2.txt": [%d, "%s"' % (len(data), hashlib.sha256(data).hexdigest())
    originals.write_bytes(re.sub(r'"frozen/verdict_stage2\.txt": \[\s*\d+,\s*"[0-9a-f]{64}"', entry,
                                 originals.read_text(encoding='utf-8')).encode('utf-8'))
    write_manifest(perf / 'p630')


def change_row(perf):
    path = perf / REPORT
    text = path.read_text(encoding='utf-8')
    row = text.split(marker('walk')[0])[1].split('\n')[3]
    cells = row.split('|')
    cells[3] = ' 0.0000 '
    assert '|'.join(cells) != row
    path.write_bytes(text.replace(row, '|'.join(cells), 1).encode('utf-8'))


def change_csv(perf):
    path = perf / SUMMARY
    text = path.read_text(encoding='utf-8')
    assert ',choice,' in text
    path.write_bytes(text.replace(',,,,dcw\n', ',,,,dw\n', 1).encode('utf-8'))
    assert path.read_text(encoding='utf-8') != text


def selftest(perf):
    cases = (('corrupted raw file', corrupt_bytes, 'manifest'),
             ('changed raw values, manifest rewritten', change_value, 'frozen'),
             ('missing record, manifest rewritten', missing_record, 'records'),
             ('old-lane call in arm k, hashes rewritten', chain_call, 'activation'),
             ('prefetchw absent from w3, hashes rewritten', no_prefetch, 'activation'),
             ('changed verdict file, hashes rewritten', changed_verdict, 'frozen'),
             ('changed table row', change_row, 'report'),
             ('changed CSV row', change_csv, 'csv'))
    check(perf)
    print('selftest ok: untouched package passes')
    for name, damage, category in cases:
        with tempfile.TemporaryDirectory() as tmp:
            copy = pathlib.Path(tmp)
            shutil.copytree(perf / 'p630', copy / 'p630', ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copy(perf / REPORT, copy / REPORT)
            shutil.copy(perf / SUMMARY, copy / SUMMARY)
            damage(copy)
            try:
                check(copy)
            except D.CheckError as e:
                assert e.category == category, '%s: failed as %s, %s expected (%s)' % (name, e.category, category, e)
                print('selftest ok: %s fails (%s)' % (name, category))
            else:
                raise AssertionError(name + ': check passed on damaged data')


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    for m in ('--check', '--selftest', '--write', '--write-manifest'):
        mode.add_argument(m, action='store_true')
    args = ap.parse_args()
    perf = pathlib.Path(__file__).resolve().parent.parent
    try:
        if args.check:
            print('p630 check ok: ' + check(perf))
        elif args.selftest:
            selftest(perf)
        elif args.write:
            write(perf)
            print('p630 wrote report blocks and CSV')
        else:
            write_manifest(perf / 'p630')
            print('p630 wrote manifest')
    except D.CheckError as e:
        print('p630 FAIL ' + str(e))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
