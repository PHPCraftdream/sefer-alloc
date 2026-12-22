#!/usr/bin/env python3
"""Build docs/perf/p631/ from the artifacts of runs 51145960456 and 51163442026.

python -B -I -X utf8 docs/perf/p631/p631_pack.py <in>

<in> holds art/ and art2/ (the two `gh run download` trees), verdict.txt, verdict2.txt and
jobs_stage1.tsv, jobs_stage2.tsv (job list of each run from the GitHub API).
"""
import gzip
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import p631_pkg as K  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
BASE = 'c4ef09314'
SCRIPTS = ['docs/perf/p631/p631_an.py', 'docs/perf/p631/p631_sim.py']
WF = '.github/workflows/p631-levers2.yml'
STAGES = {'stage1': ('archive/p631-levers2-stage1', WF, SCRIPTS),
          'stage2': ('archive/p631-levers2-stage2', WF, SCRIPTS)}
KEEP = {'stage1': ('scenario', 'ns_per_op', 'peak_rss', 'checksum', 'ops'),
        'stage2': ('scenario', 'ns_per_op', 'peak_rss', 'end_rss', 'user_ms', 'kernel_ms',
                   'checksum', 'ops')}
def records(data, keep):
    out = []
    for line in data.decode('utf-8').splitlines():
        r = json.loads(line)
        r['rec'] = {k: r['rec'][k] for k in keep}
        out.append(json.dumps(r, separators=(',', ':')))
    return ('\n'.join(out) + '\n').encode()


def profile(data):
    """Callgrind output reduced to what p631_sim.parse reads: names, calls, Ir per function
    (self lines summed, instruction column only) and the totals of every event."""
    out, own, npos, call = [], 0, 1, False

    def flush():
        nonlocal own
        if own:
            out.append('%s %d' % (' '.join(['0'] * npos), own))
        own = 0

    for line in gzip.decompress(data).decode('utf-8').split('\n'):
        line = line.strip()
        if line[:1] and line[0] in '0123456789+-*':
            tok = line.split()[npos:]
            ir = int(tok[0]) if tok else 0
            if call:
                out.append('%s %d' % (' '.join(['0'] * npos), ir))
                call = False
            else:
                own += ir
        elif line.startswith(('fn=', 'cfn=', 'calls=')):
            if line.startswith('fn='):
                flush()
            call = line.startswith('calls=')
            out.append(line)
        elif line.startswith(('events:', 'positions:', 'totals:', 'summary:')):
            flush()
            if line.startswith('positions:'):
                npos = len(line.split()) - 1
            out.append(line)
    flush()
    return ('\n'.join(out) + '\n').encode()


def main():
    src = pathlib.Path(sys.argv[1])
    originals = {}
    for stage, sub in (('stage1', 'art'), ('stage2', 'art2')):
        parse = K.module_from_git(HERE, STAGES[stage][0], SCRIPTS[1]).parse
        for folder in sorted((src / sub).iterdir()):
            files = {}
            for path in sorted(folder.iterdir()):
                data = path.read_bytes()
                originals['%s/%s/%s' % (stage, folder.name, path.name)] = [len(data), K.sha(data)]
                if path.name == 'raw.jsonl':
                    files[path.name] = records(data, KEEP[stage])
                elif path.name.endswith('.out.gz'):
                    files[path.name[:-3]] = small = profile(data)
                    assert parse(small.decode().splitlines()) == parse(
                        gzip.decompress(data).decode().splitlines()), path.name
                elif path.suffix != '.err':
                    files[path.name] = K.scrub(K.lf(data))
            K.write_tar(HERE / 'raw' / stage / (folder.name + '.tar.gz'), files)
    for stage, name in (('stage1', 'verdict.txt'), ('stage2', 'verdict2.txt')):
        data = (src / name).read_bytes()
        originals['%s/%s' % (stage, name)] = [len(data), K.sha(data)]
        K.write(HERE / 'frozen' / stage / 'verdict.txt', K.lf(data))
        K.write(HERE / ('jobs_%s.tsv' % stage), K.lf((src / ('jobs_%s.tsv' % stage)).read_bytes()))
    K.git_files(HERE, STAGES, BASE)
    K.write_originals(HERE, originals)
    K.write_manifest(HERE)
    print('packed %d input files' % len(originals))


if __name__ == '__main__':
    main()
