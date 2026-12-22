#!/usr/bin/env python3
"""Build p630/raw/ and p630/frozen/ from the artifacts of runs 50997173174 and 51009166138.

Stdlib only. <in> holds: sim/ and time/p571-time-*/ (stage 1), stage2/p571b-sim/ and
time2/p571b-time-*/ (stage 2; attempt 2 directories end in -a2), and the frozen scripts,
verdict files and artifact list an.py, an2.py, sim.py, verdict_stage1.txt, verdict_stage2.txt,
arts.txt:

    python -B -I docs/perf/p630/p630_pack.py <in>

raw.jsonl is cut to the fields the digest reads; every other file is kept whole (text copies in
frozen/ with LF line ends). originals.sha256.json records size and sha256 of every input file.
"""
import gzip, hashlib, json, pathlib, sys

SOURCES = (('stage1', 'time', 'time'), ('stage1', 'sim', 'sim'),
           ('stage2', 'time', 'time2'), ('stage2', 'sim', 'stage2/p571b-sim'))
FROZEN = ('an.py', 'an2.py', 'sim.py', 'verdict_stage1.txt', 'verdict_stage2.txt', 'arts.txt')
KEEP = ('scenario', 'arm', 'seed', 'scale', 'ops', 'ns_per_op', 'checksum', 'peak_rss', 'smaps_errors')
KEEP_PREFIX = ('effective_compact', 'payload_start_bytes')


class Number(str):
    pass


def dump(value):
    """JSON text that keeps the number spelling of the source (parse_float=Number)."""
    if isinstance(value, dict):
        return '{%s}' % ','.join('%s:%s' % (json.dumps(k), dump(v)) for k, v in value.items())
    return value if isinstance(value, Number) else json.dumps(value)


def project(data):
    out = []
    for line in data.decode('utf-8').splitlines():
        r = json.loads(line, parse_float=Number)
        q = r['rec']
        rec = {k: q[k] for k in KEEP}
        rec['compact_prefix'] = {k: q['compact_prefix'][k] for k in KEEP_PREFIX}
        out.append(dump({'v': r['v'], 'layout': r['layout'], 'round': r['round'], 'slot': r['slot'], 'rec': rec}))
    return ('\n'.join(out) + '\n').encode('utf-8')


def main():
    src = pathlib.Path(sys.argv[1])
    pkg = pathlib.Path(__file__).resolve().parent
    originals = {}

    def record(rel, data):
        originals[rel] = [len(data), hashlib.sha256(data).hexdigest()]

    for stage, kind, sub in SOURCES:
        top = src / sub
        files = sorted(p for p in top.rglob('*') if p.is_file())
        assert files, 'no files under %s' % top
        for p in files:
            rel = p.relative_to(top).as_posix()
            data = p.read_bytes()
            record('%s/%s/%s' % (stage, kind, rel), data)
            dest = pkg / 'raw' / stage / kind / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if p.suffix == '.gz':
                dest.write_bytes(data)
                continue
            if p.name == 'raw.jsonl':
                data = project(data)
            dest.with_name(dest.name + '.gz').write_bytes(gzip.compress(data, 9, mtime=0))
    (pkg / 'frozen').mkdir(exist_ok=True)
    for name in FROZEN:
        data = (src / name).read_bytes().replace(b'\r\n', b'\n')
        record('frozen/' + name, data)
        (pkg / 'frozen' / name).write_bytes(data)
    text = json.dumps(originals, indent=1, sort_keys=True) + '\n'
    (pkg / 'originals.sha256.json').write_bytes(text.encode('utf-8'))
    print('packed %d input files' % len(originals))


if __name__ == '__main__':
    main()
