#!/usr/bin/env python3
"""Build p629/raw/ from the downloaded artifacts of runs 50977295168 and 50984724482.

Stdlib only. `gh run download <run> -D <dir>` gives one directory per artifact; put the
Stage 0 artifacts in <in>/time and <in>/sim, the Stage 0c ones in <in>/timec and <in>/simc:

    python -B -I docs/perf/p629/p629_pack.py <in>

raw.jsonl is cut to the fields the digest reads; every other file is kept whole.
originals.sha256.json records size and sha256 of every input file.
"""
import gzip, hashlib, json, pathlib, sys

STAGES = (('stage0', 'time', 'sim'), ('stage0c', 'timec', 'simc'))
KEEP = ('scenario', 'arm', 'seed', 'scale', 'ops', 'ns_per_op', 'checksum', 'smaps_errors')
KEEP_PREFIX = ('effective_compact', 'payload_start_bytes')


def dump(value):
    """JSON text that keeps the number spelling of the source (parse_float=str)."""
    if isinstance(value, dict):
        return '{%s}' % ','.join('%s:%s' % (json.dumps(k), dump(v)) for k, v in value.items())
    return value if isinstance(value, Number) else json.dumps(value)


class Number(str):
    pass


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
    for stage, time_dir, sim_dir in STAGES:
        for kind, top in (('time', src / time_dir), ('sim', src / sim_dir)):
            files = sorted(p for p in top.rglob('*') if p.is_file())
            assert files, 'no files under %s' % top
            for p in files:
                rel = p.relative_to(top).as_posix()
                data = p.read_bytes()
                originals['%s/%s/%s' % (stage, kind, rel)] = [len(data), hashlib.sha256(data).hexdigest()]
                dest = pkg / 'raw' / stage / kind / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                if p.suffix == '.gz':
                    dest.write_bytes(data)
                    continue
                if p.name == 'raw.jsonl':
                    data = project(data)
                dest.with_name(dest.name + '.gz').write_bytes(gzip.compress(data, 9, mtime=0))
    text = json.dumps(originals, indent=1, sort_keys=True) + '\n'
    (pkg / 'originals.sha256.json').write_bytes(text.encode('utf-8'))
    print('packed %d input files' % len(originals))


if __name__ == '__main__':
    main()
