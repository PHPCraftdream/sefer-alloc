#!/usr/bin/env python3
"""P611 C1 `flush-mix` pre-check shell emulator (task #559).

Runs the REAL `run: |` blocks of
`.github/workflows/p611-flush-mix-precheck.yml` (extracted from the yml
text verbatim, never retyped) under a real bash against a synthetic,
cargo-free stub toolchain, in a sandbox directory OUTSIDE the repo
(system temp). No cargo is ever invoked for real; the stub `cargo`
creates an executable stub judge at
`$CARGO_TARGET_DIR/release/examples/g1_wild_judge` (base stub prints a
judge JSON WITHOUT `p611_flush_mix`, and so does c1; the counter stub prints one WITH the counter
pair partition_events=1000 / hash_double_miss=7 / feature_enabled=true;
both carry `"not_data": true` because the stub `valgrind` writes
synthetic Callgrind profiles marked with the reserved creator constant
`callgrind-3.22-synthetic-fixture` and `desc: NOT DATA` — the judge
step therefore runs with `P611_FLUSH_MIX_EMUL_ALLOW_NOT_DATA=1`, which
the real workflow NEVER sets). Stub totals: base growmix 10,000,000 Ir,
c1 growmix 9,950,000 Ir (saving 50 Ir/event), wild/phase c1 == base;
base growmix carries an explicit `free_magazine_full` ->
`flush_class_internal` calls=1000 record and c1 profiles carry
`flush_class_mix` calls=1000, matching the counter pair.

After running the blocks in workflow order (clean check -> install
valgrind -> build -> identity -> measurement loop -> tool selftest ->
judge step): rc 0 and VERDICT: PASS on the stub data; 9 profiles and 9
judge JSONs exist; build_identity.json validates. Fail-closed negatives:
a dirty `git status` stub makes the clean-check block fail with rc != 0
and no `$OUT` directory exists afterwards (proving the clean check runs
before output creation); a stub judge emitting two JSON lines makes the
measurement block fail closed.

Usage:  python -B -I -X utf8 docs/perf/p611/p611_flush_mix_shell_emul.py
Optional env P611_EMUL_KEEP=1 keeps the sandbox. No cargo, no network,
no repo writes.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
YML = os.path.join(REPO, '.github', 'workflows',
                   'p611-flush-mix-precheck.yml')
TOOLS_NAME = 'p611_flush_mix_tools.py'
PARSER_NAME = 'p426_callgrind.py'

SCENARIOS = ('growmix', 'wild', 'phase')
HX40 = 'a' * 40
HX64 = 'b' * 64

STUB_JUDGE = r"""
import json, os, sys, zlib
mode, scenario, arm, seed, scale = sys.argv[1], sys.argv[2], sys.argv[3], \
    sys.argv[4], sys.argv[5]
out_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
bad = os.path.join(out_dir, 'stubs', 'emul_bad.txt')
two = False
if os.path.isfile(bad):
    two = open(bad, encoding='utf-8').read().strip() == 'twojson'
rec = {
    'scenario': scenario,
    'arm': arm,
    'seed': int(seed),
    'scale': float(scale),
    'ops': 100000,
    'checksum': zlib.crc32(scenario.encode()),
    'not_data': True,
}
if mode == 'counter':
    rec['p611_flush_mix'] = {
        'feature_enabled': True,
        'partition_events': 1000,
        'hash_double_miss': 7,
        'scope': 'per_thread_per_run_window',
    }
line = json.dumps(rec, separators=(',', ':'), allow_nan=False)
if two:
    sys.stdout.write(line + '\n')
sys.stdout.write(line + '\n')
"""

MKPROFILE = r"""
import sys
out, scenario, build = sys.argv[1], sys.argv[2], sys.argv[3]
calls = 1000
if scenario == 'growmix':
    base_ir, c1_ir = 10000000, 9950000
else:
    base_ir = c1_ir = 9000000
total = base_ir if build == 'base' else c1_ir
lines = [
    'version: 1',
    'creator: callgrind-3.22-synthetic-fixture',
    'pid: 4242',
    'cmd: stub-judge',
    'desc: NOT DATA - synthetic fixture (never real measurement data)',
    'positions: line',
    'events: Ir',
    'fn=free_magazine_full',
    '10 100',
]
if build != 'base':
    lines += [
        'cfn=alloc_core_small_flush_class_mix',
        'calls=%d 11' % calls,
        '20 4000000',
    ]
elif scenario == 'growmix':
    lines += [
        'cfn=flush_class_internal',
        'calls=%d 11' % calls,
        '20 5000000',
    ]
lines += [
    'fn=judge_main_other',
    '30 %d' % (total - 100),
    'summary: %d' % total,
]
with open(out, 'w', encoding='utf-8', newline='\n') as f:
    f.write('\n'.join(lines) + '\n')
"""


def yml_block(yml_path, step_name):
    """Extract the `run: |` shell body of one yml step verbatim."""
    lines = open(yml_path, encoding='utf-8', newline='\n').read().splitlines()
    hit = None
    for i, ln in enumerate(lines):
        if ln.startswith('      - name: ' + step_name):
            hit = i
            break
    assert hit is not None, 'yml: step not found: ' + step_name
    j = hit
    while 'run: |' not in lines[j]:
        j += 1
    body = []
    for ln in lines[j + 1:]:
        if ln.strip() and not ln.startswith(' ' * 10):
            break
        body.append(ln[10:] if len(ln) > 10 else '')
    while body and not body[-1].strip():
        body.pop()
    return body


def static_checks(clean, install, build, ident, measure, selftest_b, verdict):
    texts = [clean, install, build, ident, measure, selftest_b, verdict]
    joined = ['\n'.join(t) for t in texts]
    # clean check precedes any output-dir creation: the clean block is the
    # FIRST block and creates nothing; the first mkdir -p "$OUT" occurs later.
    assert not re.search(r'mkdir -p "\$OUT', joined[0]), \
        'clean-check block must not create the output directory'
    first_mkdir = None
    for i, t in enumerate(joined):
        if re.search(r'mkdir -p "\$OUT', t):
            first_mkdir = i
            break
    assert first_mkdir is not None and first_mkdir > 0, \
        'no output-dir creation after the clean-check block'
    assert 'git status --porcelain' in joined[0], 'clean check missing'
    assert 'grep -qE ' in joined[0] and 'WJ_|G1_' in joined[0]
    assert 'valgrind --version' in joined[1]
    assert 'cargo build --release --example g1_wild_judge --features ' \
        '"production"' in joined[2], \
        'base build features must match the tools constant'
    assert 'cargo build --release --example g1_wild_judge --features ' \
        '"production flush-mix"' in joined[2], \
        'c1 build features must match the tools constant'
    assert 'cargo build --release --example g1_wild_judge --features ' \
        '"production internals bench-internals flush-mix"' in joined[2], \
        'counter build features must match the tools constant'
    assert 'g1_wild_judge_base' in joined[2] and 'g1_wild_judge_c1' in joined[2]
    assert 'bin.sha256' in joined[2], 'sha256 of both binaries must be recorded'
    assert '--seed "$SEED" --scale "$SCALE"' in joined[3], \
        'identity must take the same seed/scale'
    launches = re.findall(r'^.*env -i PATH="\$PATH" HOME="\$HOME" valgrind .*$',
                          joined[4], re.M)
    # One verbatim launch line executed 3 scenarios x 3 builds = 9 times.
    assert len(launches) == 1, 'expected exactly 1 judge launch line, got %d' \
        % len(launches)
    assert 'for scenario in "${scenarios[@]}"' in joined[4] \
        and 'for build in base c1 counter;' in joined[4], \
        'launch must sit in the 3x3 scenario/build loop (=9 executions)'
    for ln in launches:
        assert 'g1_wild_judge_${build}' in ln, \
            'valgrind must receive each build binary'
        assert '"$SEED" "$SCALE"' in ln, \
            'every judge launch must take the same seed/scale'
    assert 'scenarios=(growmix wild phase)' in joined[4]
    for s in SCENARIOS:
        assert s in joined[4]
    assert 'grep -ac ' in joined[4] and "-eq 1" in joined[4], \
        'exactly one JSON stdout line required'
    assert '--selftest' in joined[5], 'selftest block missing'
    assert 'judge --dir "$OUT"' in joined[6], 'verdict block missing'
    assert not re.search(r'^(export )?(WJ_|G1_)\w+=', '\n'.join(joined), re.M), \
        'forbidden WJ_/G1_ env export in a workflow block'
    print('PASS yml static checks: clean-check first, both build feature '
          'sets, sha256 recorded, 9 env -i launches with the same '
          'seed/scale, one-JSON-line gate, no WJ_/G1_ exports')


STUB_CARGO = r"""#!/bin/sh
# Stub cargo: never compiles anything; writes an executable stub judge.
mix=""
prev=""
for a in "$@"; do
  if [ "$prev" = "--features" ]; then
    case "$a" in *bench-internals*flush-mix*) mix=counter;; *flush-mix*) mix=c1;; esac
  fi
  prev="$a"
done
dir="$CARGO_TARGET_DIR/release/examples"
mkdir -p "$dir" || exit 1
mode=base
[ -n "$mix" ] && mode=$mix
PYEXE="%(py)s"
JUDGE="%(judge)s"
{
  printf '#!/bin/sh\nexec '
  printf '"%%s" ' "$PYEXE" "$JUDGE" "$mode"
  printf '"$@"\n'
} > "$dir/g1_wild_judge" || exit 1
chmod +x "$dir/g1_wild_judge"
"""

STUB_GIT = r"""#!/bin/sh
d="$(dirname "$0")"
case "$1 $2" in
  "status --porcelain")
    if [ -f "$d/git-dirty" ]; then echo " M stub"; fi
    exit 0;;
esac
case "$1" in
  rev-parse)
    case "$2" in
      HEAD) echo "%(hx40)s";;
      'HEAD^{tree}') echo "%(hx40b)s";;
      *) exit 1;;
    esac;;
  *) exit 1;;
esac
"""

STUB_VALGRIND = r"""#!/bin/sh
if [ "$1" = "--version" ]; then echo "valgrind-3.22.0 (emul stub)"; exit 0; fi
out=""
bin=""
scenario=""
shift_args=""
for a in "$@"; do
  case "$a" in
    --callgrind-out-file=*) out="${a#*=}";;
    --tool=*|--compress-pos=yes) ;;
    *) if [ -z "$bin" ]; then bin="$a"; elif [ -z "$scenario" ]; then scenario="$a"; shift_args="$shift_args $a"; else shift_args="$shift_args $a"; fi;;
  esac
done
case "$bin" in
  *_base) build=base;;
  *_counter) build=counter;;
  *) build=c1;;
esac
"%(py3)s" "%(mkprofile)s" "$out" "$scenario" "$build" || exit 1
# shellcheck disable=SC2086
exec "$bin"$shift_args
"""

STUB_RUSTC = '#!/bin/sh\necho "rustc 1.90.0 (emul stub)"\n'


def write_sandbox(root):
    """Sandbox: a repo WITHOUT the workflow output dir (the clean-check
    step must be the first thing that could create `$OUT`), plus a
    separate `stubs` dir OUTSIDE the repo for the stub judge/profile
    generators."""
    repo = os.path.join(root, 'repo')
    stubs = os.path.join(root, 'stubs')
    p611 = os.path.join(repo, 'docs', 'perf', 'p611')
    p426d = os.path.join(repo, 'docs', 'perf', 'p426')
    os.makedirs(p611)
    os.makedirs(p426d)
    os.makedirs(os.path.join(repo, '.github', 'workflows'))
    os.makedirs(stubs)
    shutil.copyfile(os.path.join(HERE, TOOLS_NAME),
                    os.path.join(p611, TOOLS_NAME))
    shutil.copyfile(os.path.join(REPO, 'docs', 'perf', 'p426', PARSER_NAME),
                    os.path.join(p426d, PARSER_NAME))
    shutil.copyfile(YML, os.path.join(repo, '.github', 'workflows',
                                      os.path.basename(YML)))
    # NOTE: $OUT (= repo/target/p611-flush-mix-precheck) is deliberately
    # NOT created here; the build block's `mkdir -p "$OUT/bin"` must be
    # the first creation, after the clean check passed.
    out = os.path.join(repo, 'target', 'p611-flush-mix-precheck')
    judge_stub = os.path.join(stubs, 'stub_judge.py')
    mkprofile = os.path.join(stubs, 'stub_mkprofile.py')
    for path, text in ((judge_stub, STUB_JUDGE), (mkprofile, MKPROFILE)):
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
    return repo, out, judge_stub, mkprofile


def write_shims(root, repo, out, judge_stub, mkprofile):
    py = sys.executable.replace('\\', '/')
    py3 = '"%s"' % py
    bin_ = os.path.join(root, 'bin')
    os.makedirs(bin_)

    def put(name, text):
        path = os.path.join(bin_, name)
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(text)
        os.chmod(path, 0o755)
        return path

    put('python3', '#!/bin/sh\nexec "%s" "$@"\n' % py)
    put('git', STUB_GIT % {'hx40': HX40, 'hx40b': 'b' * 40})
    put('rustc', STUB_RUSTC)
    cargo = STUB_CARGO % {'py': py, 'judge': judge_stub.replace('\\', '/')}
    put('cargo', cargo)
    put('valgrind', STUB_VALGRIND % {
        'py3': py3, 'mkprofile': mkprofile.replace('\\', '/')})
    return bin_


def _msys(path):
    path = os.path.abspath(path).replace('\\', '/')
    if len(path) > 2 and path[1] == ':':
        return '/' + path[0].lower() + path[2:]
    return path


def _bash():
    cand = os.environ.get('P611_EMUL_BASH')
    cands = [cand] if cand else []
    for sub in (r'Git\usr\bin\bash.exe', r'Git\bin\bash.exe'):
        cands.append(os.path.join(os.environ.get('ProgramFiles', ''), sub))
    cands.append('bash')
    for c in cands:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return shutil.which(c) or c
    raise AssertionError('no bash found for the emulator')


def run_block(block, repo, bin_, out, tag, extra_env=None):
    script = os.path.join(repo, 'emul_block_%s.sh' % tag)
    env_exports = ''
    if extra_env:
        env_exports = ''.join('export %s=%s\n' % (k, v)
                              for k, v in sorted(extra_env.items()))
    with open(script, 'w', encoding='utf-8', newline='\n') as f:
        f.write('set -euo pipefail\nexport PATH="%s:$PATH"\nexport HOME="%s"\n'
                'export SEED=1\nexport SCALE=0.125\nexport OUT="%s"\n'
                'export RUNNER_TEMP="%s"\n%s'
                'cd "%s"\n%s\n'
                % (_msys(bin_), _msys(os.path.join(os.path.dirname(repo),
                                                   'home')),
                   _msys(out), _msys(os.path.join(os.path.dirname(repo),
                                                  'runnertemp')),
                   env_exports, repo.replace('\\', '/'), '\n'.join(block)))
    return subprocess.run([_bash(), os.path.abspath(script)],
                          capture_output=True, text=True, encoding='utf-8',
                          errors='replace', timeout=3600)


def expect_ok(p, what):
    assert p.returncode == 0, ('%s failed: rc=%d\n%s\n%s'
                               % (what, p.returncode, p.stdout[-2000:],
                                  p.stderr[-4000:]))


def emul():
    names = {
        'clean': 'Require clean checkout (before creating any output directory)',
        'install': 'Install valgrind',
        'build': 'Build base and C1 judge binaries',
        'identity': 'Record build identity',
        'measure': 'Callgrind profiles and judge records '
                   '(growmix, wild, phase; base and C1)',
        'selftest': 'Tool selftest',
        'verdict': 'Verdict (PASS / NO-GO / INVALID from raw profiles '
                   'and counters)',
    }
    blocks = {k: yml_block(YML, v) for k, v in names.items()}
    static_checks(blocks['clean'], blocks['install'], blocks['build'],
                  blocks['identity'], blocks['measure'], blocks['selftest'],
                  blocks['verdict'])
    root = tempfile.mkdtemp(prefix='p611_emul_')
    try:
        repo, out, judge_stub, mkprofile = write_sandbox(root)
        bin_ = write_shims(root, repo, out, judge_stub, mkprofile)
        for sub in ('home', 'runnertemp'):
            os.makedirs(os.path.join(root, sub))
        # Clean check passes on a clean stub tree and creates no output.
        expect_ok(run_block(blocks['clean'], repo, bin_, out, 'clean'),
                  'clean-check block')
        assert not os.path.exists(out), \
            'clean check must run before any $OUT creation'
        print('PASS clean-check block: rc=0, $OUT does not exist yet')
        # Negative: dirty git status stub fails the clean check; $OUT absent.
        with open(os.path.join(bin_, 'git-dirty'), 'w',
                  encoding='utf-8', newline='\n') as f:
            f.write('dirty\n')
        p = run_block(blocks['clean'], repo, bin_, out, 'clean_dirty')
        os.remove(os.path.join(bin_, 'git-dirty'))
        assert p.returncode != 0, 'clean-check accepted a dirty tree'
        assert not os.path.exists(out), \
            '$OUT must not exist after a failed clean check'
        print('PASS negative (dirty tree): clean-check rc!=0, no $OUT '
              'directory exists')
        expect_ok(run_block(blocks['install'], repo, bin_, out, 'install'),
                  'install-valgrind block')
        print('PASS install-valgrind block: stub valgrind --version ok')
        expect_ok(run_block(blocks['build'], repo, bin_, out, 'build'),
                  'build block')
        assert os.path.isdir(out), \
            'build block must have created $OUT (mkdir -p "$OUT/bin")'
        for b in ('base', 'c1', 'counter'):
            assert os.path.isfile(os.path.join(out, 'bin',
                                               'g1_wild_judge_' + b))
        sha = open(os.path.join(out, 'bin.sha256'), encoding='utf-8',
                   newline='\n').read().splitlines()
        assert len(sha) == 3, 'bin.sha256 must record all binaries'
        print('PASS build block: stub cargo produced the judge stubs, '
              '3 sha256 lines recorded')
        expect_ok(run_block(blocks['identity'], repo, bin_, out, 'identity'),
                  'identity block')
        ident = json.load(open(os.path.join(out, 'build_identity.json'),
                               encoding='utf-8'))
        assert ident['base_features'] == 'production'
        assert ident['c1_features'].endswith(' flush-mix')
        assert ident['seed'] == 1 and ident['scale'] == 0.125
        assert ident['base_binary_sha256'] != ident['c1_binary_sha256']
        assert ident['scenarios'] == list(SCENARIOS)
        print('PASS identity block: build_identity.json validates against '
              'the frozen constants')
        expect_ok(run_block(blocks['measure'], repo, bin_, out, 'measure'),
                  'measurement block')
        n_prof = len([f for f in os.listdir(out)
                      if re.match(r'callgrind_.*\.out$', f)])
        n_rec = len([f for f in os.listdir(out)
                     if f.startswith('judge_') and f.endswith('.json')])
        assert n_prof == 9 and n_rec == 9, (n_prof, n_rec)
        print('PASS measurement block: rc=0, 9 profiles + 9 judge JSONs')
        expect_ok(run_block(blocks['selftest'], repo, bin_, out, 'selftest'),
                  'tool selftest block')
        print('PASS tool selftest block (real tools --selftest inside the '
              'sandbox)')
        p = run_block(blocks['verdict'], repo, bin_, out, 'verdict',
                      extra_env={'P611_FLUSH_MIX_EMUL_ALLOW_NOT_DATA': '1'})
        expect_ok(p, 'judge/verdict block')
        assert 'VERDICT: PASS' in p.stdout, p.stdout[-2000:]
        verdict = open(os.path.join(out, 'verdict.txt'), encoding='utf-8',
                       newline='\n').read()
        assert 'VERDICT: PASS' in verdict
        print('PASS judge block: rc=0, VERDICT: PASS on the stub data '
              '(fixtures marked not data; emulator-only allow env set)')
        # Negative: two JSON stdout lines fail the measurement block.
        stubs = os.path.dirname(judge_stub)
        with open(os.path.join(stubs, 'emul_bad.txt'), 'w',
                  encoding='utf-8', newline='\n') as f:
            f.write('twojson\n')
        try:
            p = run_block(blocks['measure'], repo, bin_, out, 'measure_bad')
            assert p.returncode != 0, \
                'measurement block accepted two JSON stdout lines'
        finally:
            os.remove(os.path.join(stubs, 'emul_bad.txt'))
        print('PASS negative (two JSON lines): measurement block failed '
              'closed')
        print('P611 shell emulator OK')
        return 0
    finally:
        if os.environ.get('P611_EMUL_KEEP') != '1':
            shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(emul())
