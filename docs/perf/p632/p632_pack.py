#!/usr/bin/env python3
"""Build docs/perf/p632/ from the artifacts of runs 51146091392 and 51163041887.

python -B -I -X utf8 docs/perf/p632/p632_pack.py <in>

<in> holds art/ and art2/ (the two `gh run download` trees), pooled.txt, pooled2.txt and
jobs_stage1.tsv, jobs_stage2.tsv (job list of each run from the GitHub API).
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'p631'))
import p631_pkg as K  # noqa: E402

BASE = 'c4ef09314'
WF = '.github/workflows/p632-slow-mode.yml'
STAGES = {'stage1': ('archive/p632-slow-mode-stage1', WF, ['docs/perf/p632/p632_tools.py']),
          'stage2': ('archive/p632-slow-mode-stage2', WF,
                     ['docs/perf/p632/p632_tools.py', 'docs/perf/p632/p632_run.sh'])}
KEEP1 = ('part', 'bin', 'rc', 'ns', 'sp', 'exe', 'libc', 'heap', 'processor', 'scale', 'rep',
         'pad', 'checksum', 'ops', 'what', 'kind')
KEEP2 = ('scenario', 'ns_per_op', 'faults', 'checksum', 'ops')


def records(data, stage):
    out = []
    for line in data.decode('utf-8').splitlines():
        r = json.loads(line)
        if stage == 'stage1':
            r = {k: r[k] for k in KEEP1 if k in r}
        elif r['rec']:
            r['rec'] = {k: r['rec'][k] for k in KEEP2}
        out.append(json.dumps(r, separators=(',', ':')))
    return ('\n'.join(out) + '\n').encode()


def main():
    src = pathlib.Path(sys.argv[1])
    originals = {}
    for stage, sub in (('stage1', 'art'), ('stage2', 'art2')):
        for folder in sorted((src / sub).iterdir()):
            files = {}
            for path in sorted(folder.iterdir()):
                data = path.read_bytes()
                originals['%s/%s/%s' % (stage, folder.name, path.name)] = [len(data), K.sha(data)]
                files[path.name] = (records(data, stage) if path.name == 'raw.jsonl'
                                    else K.scrub(K.lf(data)))
            K.write_tar(HERE / 'raw' / stage / (folder.name + '.tar.gz'), files)
    for stage, name in (('stage1', 'pooled.txt'), ('stage2', 'pooled2.txt')):
        data = (src / name).read_bytes()
        originals['%s/%s' % (stage, name)] = [len(data), K.sha(data)]
        K.write(HERE / 'frozen' / stage / 'pooled.txt', K.lf(data))
        K.write(HERE / ('jobs_%s.tsv' % stage), K.lf((src / ('jobs_%s.tsv' % stage)).read_bytes()))
    K.git_files(HERE, STAGES, BASE)
    K.write_originals(HERE, originals)
    K.write_manifest(HERE)
    print('packed %d input files' % len(originals))


if __name__ == '__main__':
    main()
