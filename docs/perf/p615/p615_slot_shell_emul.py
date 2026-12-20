#!/usr/bin/env python3
"""P615 slot collection emulator (the P610 pattern; task #525).

Runs the REAL `run: |` shell blocks of `p615_slot.yml` (extracted from the
yml text, never retyped) under a real bash against a synthetic, cargo-free
STUB judge, so the whole per-scenario series — 4 scenarios x (20 clean +
15 diag) reps x 7 arms = 980 raw files/order lines per scenario set — is
exercised end to end WITHOUT any Rust toolchain: the ABBA journal emission,
the clean/diag launch loops (order.txt block journal, WJ_P615_LABEL marker,
per-launch .stdout/.status files), and the fail-closed `collect` step
(p615_slot_tools.py collect: p610.parse_raw raw contract + block-local
order.txt decoding). After collection, the REAL `p615_slot_tools.py
reduce` must exit 0 on the collected directory.

The stub judge emits, for EVERY arm (sefer, sefer_control, p606_u256k,
p615_a, p615_b, p615_ab, mi): a `RESULT key=value` preamble (the diag-build
shape; the stub reads its own argv[0] to tell vj-clean from vj-diag), then
exactly one final JSON record built by the SAME p615_slot_tools
synthetic_record the committed fixtures use (no drift). Everything runs in
a sandbox directory OUTSIDE the repo (system temp); no cargo, no network,
no repo writes. Fail-closed negatives: a malformed RESULT preamble line, a
second JSON line, a corrupted order.txt block journal.

Usage:  python -B -I docs/perf/p615/p615_slot_shell_emul.py   (or via
        `p615_slot_tools.py --emul`). Optional env P615_EMUL_KEEP=1 keeps
        the sandbox.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
YML = os.path.join(HERE, 'p615_slot.yml')
TOOLS = os.path.join(HERE, 'p615_slot_tools.py')
sys.path.insert(0, HERE)
import p615_slot_tools as tools  # noqa: E402

SCENARIOS = tools.SCENARIOS
ARMS = tools.ARMS
CLEAN_REPS, DIAG_REPS = tools.CLEAN_REPS, tools.DIAG_REPS

# The frozen python module chain the tools import (copied into the sandbox
# preserving the docs/perf layout).
MODULE_DIRS = ('p426', 'p427', 'p600', 'p601', 'p606', 'p607', 'p608', 'p610', 'p615')
MODULE_FILES = {
    'p606': ('p606_digest_rules.py',),
    'p607': ('p607_slot_tools.py', 'p607_digest_rules.py'),
    'p608': ('p608_slot_tools.py',),
    'p610': ('p610_slot_tools.py',),
    'p615': ('p615_slot_tools.py', 'p615_slot.yml'),
}
STUB = r'''
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))), "docs", "perf", "p615"))
import p615_slot_tools as t
# the shim prepends the series marker (exec replaces argv[0], so the stub
# cannot see the vj-clean/vj-diag binary name it was launched through)
series = sys.argv[1]
scenario, arm, seed = sys.argv[2], sys.argv[3], int(sys.argv[4])
label = os.environ.get("WJ_P615_LABEL", arm)
diag = series == "diag"
sys.stdout.write("RESULT stub=true\nRESULT fake_judge=true\n")
rec = t.synthetic_record(scenario, label, seed, diag)
sys.stdout.write(json.dumps(rec, separators=(",", ":")) + "\n")
'''


# ---------------------------------------------------------------- yml blocks
def step_block(yml_path, step_name):
    lines = open(yml_path, encoding='utf-8').read().splitlines()
    hit = None
    marker = '- name: ' + step_name
    for i, ln in enumerate(lines):
        if ln.strip() == marker:
            hit = i
            break
    assert hit is not None, 'yml: step not found: ' + step_name
    j = hit
    while 'run: |' not in lines[j]:
        j += 1
    # the block body indent: the first non-empty line after `run: |`
    indent = None
    k = j + 1
    while indent is None:
        if lines[k].strip():
            indent = len(lines[k]) - len(lines[k].lstrip())
        k += 1
    body = []
    for ln in lines[j + 1:]:
        if ln.strip() and (len(ln) - len(ln.lstrip())) < indent:
            break
        body.append(ln[indent:] if len(ln) > indent else '')
    while body and not body[-1].strip():
        body.pop()
    return body


def static_checks():
    clean = step_block(YML, 'Clean launches')
    diag = step_block(YML, 'Diag launches')
    coll = step_block(YML, 'Normalize collect')
    text = '\n'.join(clean + diag + coll)
    assert 'WJ_P615_LABEL="$lab"' in text, 'launch marker missing'
    assert not re.search(r'^export (WJ_|G1_)', text, re.M), 'forbidden judge env var set in block'
    assert 'printf \'clean\\t%s\\t%s\\t%s\\n\'' in '\n'.join(clean), 'clean order.txt block journal missing'
    assert 'printf \'diag\\t%s\\t%s\\t%s\\n\'' in '\n'.join(diag), 'diag order.txt block journal missing'
    assert 'p615_slot_tools.py collect "$SCENARIO" "$OUT"' in text, 'collect call missing'
    jrn = '\n'.join(step_block(YML, 'Emit ABBA journals'))
    assert '--arms "sefer,sefer_control,p606_u256k,p615_a,p615_b,p615_ab,mi"' in jrn
    assert '--clean-reps 20' in jrn and '--diag-reps 15' in jrn
    print('PASS yml static checks: launch marker, order.txt block journals, '
          'collect call, frozen 7-arm journals clean=20/diag=15')


# ------------------------------------------------------------------ sandbox
def write_sandbox(root):
    repo = os.path.join(root, 'repo')
    for d in MODULE_DIRS:
        os.makedirs(os.path.join(repo, 'docs', 'perf', d))
        for name in MODULE_FILES.get(d, ()):
            shutil.copyfile(os.path.join(REPO, 'docs', 'perf', d, name),
                            os.path.join(repo, 'docs', 'perf', d, name))
    # the whole frozen python chain some modules import from p600/p426/p427
    for d in ('p426', 'p427', 'p600', 'p601'):
        for name in os.listdir(os.path.join(REPO, 'docs', 'perf', d)):
            if name.endswith('.py') and name not in os.listdir(os.path.join(repo, 'docs', 'perf', d)):
                shutil.copyfile(os.path.join(REPO, 'docs', 'perf', d, name),
                                os.path.join(repo, 'docs', 'perf', d, name))
    out = os.path.join(repo, 'target', 'p615')
    os.makedirs(out)
    with open(os.path.join(out, 'stub.py'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(STUB)
    # the real slot writes host.txt in its "Source identity and host" step
    with open(os.path.join(out, 'host.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('emul-host; cpu=synthetic; kernel=synthetic\n')
    return repo, out


def write_shims(root, repo, out):
    py = sys.executable.replace('\\', '/')
    bin_ = os.path.join(root, 'bin')
    os.makedirs(bin_)
    for name in ('python3', 'python'):
        shim = os.path.join(bin_, name)
        with open(shim, 'w', encoding='utf-8', newline='\n') as f:
            f.write('#!/bin/sh\nexec "%s" "$@"\n' % py)
        os.chmod(shim, 0o755)
    stubpy = os.path.join(out, 'stub.py').replace('\\', '/')
    for name in ('vj-clean', 'vj-diag'):
        judge = os.path.join(out, name)
        with open(judge, 'w', encoding='utf-8', newline='\n') as f:
            f.write('#!/bin/sh\nexec "%s" "%s" %s "$@"\n'
                    % (py, stubpy, 'diag' if name == 'vj-diag' else 'clean'))
        os.chmod(judge, 0o755)
    return bin_


def _msys(path):
    path = os.path.abspath(path).replace('\\', '/')
    if len(path) > 2 and path[1] == ':':
        return '/' + path[0].lower() + path[2:]
    return path


def _bash():
    cand = os.environ.get('P615_EMUL_BASH')
    cands = [cand] if cand else []
    for sub in (r'Git\usr\bin\bash.exe', r'Git\bin\bash.exe'):
        cands.append(os.path.join(os.environ.get('ProgramFiles', ''), sub))
    cands.append('bash')
    for c in cands:
        if c and (os.path.isfile(c) or shutil.which(c)):
            return shutil.which(c) or c
    raise AssertionError('no bash found for the emulator')


def run_step(step, repo, bin_, home, out, scenario, extra_env=None):
    block = step_block(YML, step)
    script = os.path.join(repo, 'emul_%s.sh' % re.sub(r'\W+', '_', step))
    env_exports = ''
    if extra_env:
        env_exports = ''.join("export %s=%s\n" % (k, v) for k, v in extra_env.items())
    with open(script, 'w', encoding='utf-8', newline='\n') as f:
        f.write('set -euo pipefail\nexport PATH="%s:$PATH"\nexport HOME="%s"\ncd "%s"\n'
                'export OUT="%s"\nexport BASE_SEED=1000\nexport SCENARIO="%s"\n%s%s\n'
                % (_msys(bin_), _msys(home), repo.replace('\\', '/'),
                   _msys(out), scenario, env_exports, '\n'.join(block)))
    p = subprocess.run([_bash(), os.path.abspath(script)], capture_output=True,
                       text=True, encoding='utf-8', errors='replace', timeout=3600)
    return p


def run_tools(mode, repo, out, scenario, extra=()):
    args = [sys.executable, '-B', '-I',
            os.path.join(repo, 'docs', 'perf', 'p615', 'p615_slot_tools.py')]
    if mode == 'reduce':
        args += ['reduce', '--clean', os.path.join(out, 'clean.jsonl'),
                 '--diag', os.path.join(out, 'diag.jsonl'),
                 '--scenario', scenario, '--host-file', os.path.join(out, 'host.txt')]
    else:
        args += [mode, '--dir', out]
    args += list(extra)
    return subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                          errors='replace', cwd=repo, timeout=600)


# --------------------------------------------------------------------- emul
def emul():
    static_checks()
    root = tempfile.mkdtemp(prefix='p615_emul_')
    try:
        repo, out = write_sandbox(root)
        bin_ = write_shims(root, repo, out)
        home = os.path.join(root, 'home')
        os.makedirs(home)
        for scenario in SCENARIOS:
            for step in ('Emit ABBA journals', 'Clean launches', 'Diag launches'):
                p = run_step(step, repo, bin_, home, out, scenario)
                assert p.returncode == 0, ('step failed: %s rc=%d\n%s\n%s'
                                           % (step, p.returncode, p.stdout[-1500:], p.stderr[-4000:]))
            n_launches = (CLEAN_REPS + DIAG_REPS) * len(ARMS)
            order = open(os.path.join(out, 'order.txt'), encoding='utf-8', newline='\n').read().splitlines()
            assert len(order) == n_launches, (len(order), n_launches)
            p = run_step('Normalize collect', repo, bin_, home, out, scenario)
            assert p.returncode == 0, ('collect failed rc=%d\n%s\n%s'
                                       % (p.returncode, p.stdout[-1500:], p.stderr[-4000:]))
            for series, reps in (('clean', CLEAN_REPS), ('diag', DIAG_REPS)):
                rows = [json.loads(l)
                        for l in open(os.path.join(out, series + '.jsonl'), encoding='utf-8')]
                assert len(rows) == reps * len(ARMS), (series, len(rows))
            r = run_tools('reduce', repo, out, scenario)
            assert r.returncode == 0, r.stdout + r.stderr
            assert 'RESULT UNDER FLAG' in r.stdout and 'control CI=' in r.stdout
            print('PASS %s: 245 launches -> collect (P610 raw contract + block '
                  'order.txt) -> reduce rc=0' % scenario)
            # reset for the next scenario
            for name in os.listdir(out):
                if name.endswith(('.stdout', '.status', '.jsonl', '.stderr')):
                    os.remove(os.path.join(out, name))
        # negatives on the last scenario's sandbox (large_dense re-collected)
        scenario = SCENARIOS[0]
        for step in ('Emit ABBA journals', 'Clean launches', 'Diag launches'):
            run_step(step, repo, bin_, home, out, scenario)
        def negative(mutate, why):
            mutate(out)
            p = run_step('Normalize collect', repo, bin_, home, out, scenario)
            assert p.returncode != 0, why + ': collect accepted bad input'
            print('PASS negative (%s): collect failed closed' % why)
        def bad_preamble(out_dir):
            path = os.path.join(out_dir, 'clean_%s_p615_a_rep1.stdout' % scenario)
            with open(path, 'a', encoding='utf-8', newline='\n') as f:
                f.write('result broken=1\n')
        negative(bad_preamble, 'malformed RESULT preamble line')
        # regenerate, then two JSON lines
        run_step('Clean launches', repo, bin_, home, out, scenario)
        def two_json(out_dir):
            path = os.path.join(out_dir, 'diag_%s_mi_rep1.stdout' % scenario)
            with open(path, 'a', encoding='utf-8', newline='\n') as f:
                f.write('{"second": true}\n')
        negative(two_json, 'two JSON lines')
        run_step('Diag launches', repo, bin_, home, out, scenario)
        def corrupt_block(out_dir):
            path = os.path.join(out_dir, 'order.txt')
            lines = open(path, encoding='utf-8', newline='\n').read().splitlines()
            lines[5] = 'clean\t1\t7\tmi'
            with open(path, 'w', encoding='utf-8', newline='\n') as f:
                f.write(''.join(l + '\n' for l in lines))
        negative(corrupt_block, 'corrupted order.txt block journal')
        print('P615 collection emulator OK')
        return 0
    finally:
        if os.environ.get('P615_EMUL_KEEP') != '1':
            shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    sys.exit(emul())
