#!/usr/bin/env python3
"""P629 digest: the block-to-segment lookup of the own-thread small free, runs 50977295168 and 50984724482.

Stdlib only. Run from the repository root:

    python -B -I docs/perf/p629/p629_digest.py --check
    python -B -I docs/perf/p629/p629_digest.py --selftest
    python -B -I docs/perf/p629/p629_digest.py --write            # report blocks and CSV
    python -B -I docs/perf/p629/p629_digest.py --write-manifest
"""
import argparse, gzip, hashlib, importlib.util, json, pathlib, re, shutil, sys, tempfile

REPORT = 'P629_FREE_LANE_SEGMENT_LOOKUP_RESULTS.md'
SUMMARY = 'P629_FREE_LANE_SEGMENT_LOOKUP_RESULTS_summary.csv'


def load_module(name):
    # -I keeps the script directory off sys.path, so siblings are loaded by path.
    spec = importlib.util.spec_from_file_location(name, pathlib.Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


D = load_module('p629_data')
R = load_module('p629_render')
R.D = D


def marker(name):
    return '<!-- BEGIN p629:%s -->' % name, '<!-- END p629:%s -->' % name


def apply_blocks(text, rendered):
    names = re.findall(r'<!-- BEGIN p629:(\w+) -->', text)
    D.need(sorted(names) == sorted(rendered), 'report',
           'block set differs: %s' % sorted(set(names) ^ set(rendered)))
    for name, body in rendered.items():
        begin, end = marker(name)
        D.need(text.count(begin) == 1 and text.count(end) == 1, 'report', name + ': marker count')
        head, rest = text.split(begin)
        _, tail = rest.split(end)
        text = head + begin + '\n' + body + '\n' + end + tail
    return text


def compute(pkg):
    oracle = {}
    hosts = D.load_time(pkg, oracle)
    sim = D.load_sim(pkg, oracle)
    D.check_activation(sim)
    ratios = D.time_ratios(hosts)
    return hosts, ratios, D.pooled(hosts), sim, R.verdicts(hosts, ratios)


def check(perf):
    pkg = perf / 'p629'
    D.check_manifest(pkg)
    whole, cut = D.check_originals(pkg)
    hosts, ratios, pool, sim, v = compute(pkg)
    lines = D.check_frozen(pkg, hosts, ratios, pool, v)
    report = (perf / REPORT).read_text(encoding='utf-8')
    D.need(apply_blocks(report, R.blocks(pkg, hosts, ratios, pool, sim, v)) == report, 'report',
           'generated blocks differ from the raw data')
    D.need((perf / SUMMARY).read_text(encoding='utf-8') == R.summary_csv(hosts, ratios, pool, sim, v), 'csv',
           'summary CSV differs from the raw data')
    return ('%d files identical to the artifacts, %d raw.jsonl cut to fields; %d simulation outputs; '
            '%d frozen-digest lines reproduced exactly; Stage 0 %s; Stage 0c qualify %s, chosen %s'
            % (whole, cut, len(sim), lines, v['stage0'], v['qualify'], v['chosen']))


def write(perf):
    hosts, ratios, pool, sim, v = compute(perf / 'p629')
    path = perf / REPORT
    text = apply_blocks(path.read_text(encoding='utf-8'), R.blocks(perf / 'p629', hosts, ratios, pool, sim, v))
    path.write_bytes(text.encode('utf-8'))
    (perf / SUMMARY).write_bytes(R.summary_csv(hosts, ratios, pool, sim, v).encode('utf-8'))


def write_manifest(pkg):
    text = json.dumps(D.build_manifest(pkg), indent=1, sort_keys=True) + '\n'
    (pkg / 'manifest.sha256.json').write_bytes(text.encode('utf-8'))


# ---------------------------------------------------------------- selftest

def edit_gz(path, fn):
    path.write_bytes(gzip.compress(fn(D.gz_text(path)).encode('utf-8'), 9, mtime=0))


def raw_path(perf):
    return perf / 'p629' / 'raw' / 'stage0c' / 'time' / 'p567c-time-2' / 'raw.jsonl.gz'


def corrupt_bytes(perf):
    data = bytearray(raw_path(perf).read_bytes())
    data[len(data) // 2] ^= 0xFF
    raw_path(perf).write_bytes(bytes(data))


def change_value(perf):
    def scale(text):
        out, hits = [], 0
        for ln in text.splitlines():
            r = json.loads(ln)
            if r['v'] == 'bank' and r['rec']['scenario'] == 'grow64':
                r['rec']['ns_per_op'] = round(r['rec']['ns_per_op'] * 0.9, 3)
                hits += 1
                ln = json.dumps(r, separators=(',', ':'))
            out.append(ln)
        assert hits == 60, hits
        return '\n'.join(out) + '\n'
    edit_gz(raw_path(perf), scale)
    write_manifest(perf / 'p629')


def change_row(perf):
    path = perf / REPORT
    text = path.read_text(encoding='utf-8')
    row = text.split(marker('stage0c')[0])[1].split('\n')[3]
    cells = row.split('|')
    cells[4] = ' 1.0000 [1.0000; 1.0000] '
    assert '|'.join(cells) != row
    path.write_bytes(text.replace(row, '|'.join(cells), 1).encode('utf-8'))


def change_csv(perf):
    path = perf / SUMMARY
    text = path.read_text(encoding='utf-8')
    assert 'does not qualify' in text
    path.write_bytes(text.replace('does not qualify', 'qualifies', 1).encode('utf-8'))


def missing_record(perf):
    edit_gz(raw_path(perf), lambda text: '\n'.join(text.splitlines()[:-1]) + '\n')
    write_manifest(perf / 'p629')


def chain_call(perf):
    path = perf / 'p629' / 'raw' / 'stage0c' / 'sim' / 'wild-bank.out.gz'
    edit_gz(path, lambda t: t + 'cfn=(999999) x::lane_second_chance\ncalls=1 0\n0 0\n')
    (perf / 'p629' / 'originals.sha256.json').write_bytes(
        re.sub(rb'"stage0c/sim/wild-bank\.out\.gz": \[\s*\d+,\s*"[0-9a-f]{64}"',
               lambda m: original_entry(path), (perf / 'p629' / 'originals.sha256.json').read_bytes()))
    write_manifest(perf / 'p629')


def original_entry(path):
    data = path.read_bytes()
    return ('"stage0c/sim/wild-bank.out.gz": [%d, "%s"' % (len(data), hashlib.sha256(data).hexdigest())).encode()


def selftest(perf):
    cases = (('corrupted raw file', corrupt_bytes, 'manifest'),
             ('changed raw values, manifest rewritten', change_value, 'report'),
             ('changed table row', change_row, 'report'),
             ('changed CSV row', change_csv, 'csv'),
             ('missing record, manifest rewritten', missing_record, 'records'),
             ('chain-lane call in a bank arm, hashes rewritten', chain_call, 'activation'))
    check(perf)
    print('selftest ok: untouched package passes')
    for name, damage, category in cases:
        with tempfile.TemporaryDirectory() as tmp:
            copy = pathlib.Path(tmp)
            shutil.copytree(perf / 'p629', copy / 'p629', ignore=shutil.ignore_patterns('__pycache__'))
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
            print('p629 check ok: ' + check(perf))
        elif args.selftest:
            selftest(perf)
        elif args.write:
            write(perf)
            print('p629 wrote report blocks and CSV')
        else:
            write_manifest(perf / 'p629')
            print('p629 wrote manifest')
    except D.CheckError as e:
        print('p629 FAIL ' + str(e))
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
